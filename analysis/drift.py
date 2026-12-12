"""Real NOAA AOML GDP drifter benchmark (incl. TC-48's 2017 drifters) & 1965 Lagrangian drift inversion."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
from scipy.interpolate import RegularGridInterpolator

from analysis.fetch import CACHE, DATA, TC48_2017_DRIFTER_IDS
from analysis.geomag import MS_TO_KT, geodesic_inv
from analysis.terrain import ElevationGrid
from analysis.weather import ERA5Field

# Anchor time: Nov 3, 1965 00:00Z = hour 0.0
CRASH_HOUR_UTC = 13.15  # ~13:09Z (nominal mean between 13:05Z final call and 13:20Z missed ETA)


def _is_caribbean(lat: np.ndarray, lon: np.ndarray) -> np.ndarray:
    """Exact Isthmus of Panama continental divide separator (excludes Pacific Ocean fixes)."""
    # Piecewise linear ridge across Costa Rica -> Panama isthmus separating Caribbean (N) from Pacific (S)
    ridge_lon = np.array([-84.5, -83.5, -82.8, -82.2, -81.5, -80.8, -80.1, -79.6, -79.0])
    ridge_lat = np.array([9.6, 9.4, 9.0, 8.75, 8.55, 8.60, 8.75, 9.05, 9.20])
    divide = np.interp(lon, ridge_lon, ridge_lat)
    return lat > divide


_NOAA_UNCERTAIN_DROGUE_EPOCH = pd.Timestamp("1970-01-01T00:00:00Z")


def classify_drogue_status(times: pd.Series, drogue_lost_dates: pd.Series) -> pd.Series:
    """Classify NOAA AOML GDP drogue state per ERDDAP schema.

    Per NOAA AOML `drifter_6hour_qc.das`:
      - `_FillValue` (NaT) -> drogue still attached ("drogued")
      - `0` (`1970-01-01T00:00:00Z`) -> drogue status uncertain from beginning ("uncertain")
      - valid timestamp > 1970-01-01 -> "drogued" if time < drogue_lost_date else "undrogued"
    """
    t = pd.to_datetime(times, utc=True, errors="coerce")
    dld = pd.to_datetime(drogue_lost_dates, utc=True, errors="coerce")
    is_uncertain = dld == _NOAA_UNCERTAIN_DROGUE_EPOCH
    is_drogued = dld.isna() | ((~is_uncertain) & (t < dld))
    status = np.where(is_uncertain, "uncertain", np.where(is_drogued, "drogued", "undrogued"))
    return pd.Series(status, index=times.index, dtype="object")


def load_aoml_drifters() -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Load NOAA AOML 6-hour QC Caribbean drifters + 1-hour QC TC-48 Oct 31, 2017 drifters."""
    df6 = pd.read_csv(CACHE / "aoml_drifter_6hour_qc.csv", skiprows=[1], low_memory=False)
    df6["ID"] = df6["ID"].astype(str)
    df6["time"] = pd.to_datetime(df6["time"], utc=True)
    for c in ("latitude", "longitude", "ve", "vn", "sst"):
        df6[c] = pd.to_numeric(df6[c], errors="coerce")
    bad_vel6 = (df6["ve"].abs() > 10.0) | (df6["vn"].abs() > 10.0)
    df6.loc[bad_vel6, ["ve", "vn"]] = np.nan
    df6 = df6[_is_caribbean(df6["latitude"].to_numpy(), df6["longitude"].to_numpy())].copy()
    df6["drogue_status"] = classify_drogue_status(df6["time"], df6["drogue_lost_date"])
    df6["month"] = df6["time"].dt.month

    df1 = pd.read_csv(CACHE / "aoml_drifter_tc48_2017_hourly.csv", skiprows=[1], low_memory=False)
    df1["ID"] = df1["ID"].astype(str)
    df1["time"] = pd.to_datetime(df1["time"], utc=True)
    for c in ("latitude", "longitude", "ve", "vn"):
        df1[c] = pd.to_numeric(df1[c], errors="coerce")
    bad_vel1 = (df1["ve"].abs() > 10.0) | (df1["vn"].abs() > 10.0)
    df1.loc[bad_vel1, ["ve", "vn"]] = np.nan
    df1 = df1[df1["ID"].isin(TC48_2017_DRIFTER_IDS)].sort_values(["ID", "time"]).copy()
    df1["drogue_status"] = classify_drogue_status(df1["time"], df1["drogue_lost_date"])
    return df6, df1


_EPOCH_1965 = pd.Timestamp("1965-11-03T00:00:00Z")

_INVERSION_ANCHOR_SPEC: Tuple[Tuple[str, str, str], ...] = (
    ("DC_VEST", "DC_VEST_Nov8", "mae_west"),
    ("DC_PEREYRA", "DC_PEREYRA_Nov8", "uniform"),
    ("N3", "N3_Vests_Nov8", "mae_west"),
    ("N4", "N4_Lining_Nov8", "mae_west"),
    ("N1", "N1_MariaRosa_Nov7", "mae_west"),
    ("N2", "N2_Cocle_Nov7", "mae_west"),
)


def load_recovery_anchors(
    csv_path: Path | None = None,
) -> List[Tuple[str, float, float, float, str]]:
    """Load the 6 dated Nov 7–8, 1965 recovery anchors directly from data/sar_recoveries_1965.csv."""
    path = csv_path or (DATA / "sar_recoveries_1965.csv")
    df = pd.read_csv(path).set_index("id")
    anchors: List[Tuple[str, float, float, float, str]] = []
    for csv_id, anchor_label, obj_type in _INVERSION_ANCHOR_SPEC:
        if csv_id not in df.index:
            raise KeyError(f"Required recovery anchor '{csv_id}' missing from {path}")
        row = df.loc[csv_id]
        t_hr = (pd.Timestamp(row["utc"]) - _EPOCH_1965).total_seconds() / 3600.0
        anchors.append((anchor_label, float(row["lat"]), float(row["lon"]), float(t_hr), obj_type))
    return anchors


def load_primary_dodge_coords(
    csv_path: Path | None = None,
) -> Tuple[Tuple[float, float], Tuple[float, float]]:
    """Return ((pereyra_lat, pereyra_lon), (vest_lat, vest_lon)) from data/sar_recoveries_1965.csv."""
    path = csv_path or (DATA / "sar_recoveries_1965.csv")
    df = pd.read_csv(path).set_index("id")
    p = df.loc["DC_PEREYRA"]
    v = df.loc["DC_VEST"]
    return (float(p["lat"]), float(p["lon"])), (float(v["lat"]), float(v["lon"]))


def benchmark_drifters(df6: pd.DataFrame, df1: pd.DataFrame) -> pd.DataFrame:
    """Benchmark Fundación TC-48's 3 Oct 31, 2017 NOAA drifters & all W->E Caribbean drifters."""
    dodge_pereyra, dodge_vest = load_primary_dodge_coords()
    rows = []

    # 1. High-resolution benchmark of the 3 Oct 31, 2017 TC-48 drifters
    for did in TC48_2017_DRIFTER_IDS:
        sub = df1[df1["ID"] == did].sort_values("time")
        if sub.empty:
            continue
        t0 = sub["time"].iloc[0]
        la0, lo0 = float(sub["latitude"].iloc[0]), float(sub["longitude"].iloc[0])
        elap_hr = (sub["time"] - t0).dt.total_seconds() / 3600.0
        sub = sub.assign(elap_hr=elap_hr)

        def _pos_at(target_hr: float) -> Tuple[float, float, float]:
            i = int(np.argmin(np.abs(sub["elap_hr"].to_numpy() - target_hr)))
            return (
                float(sub["latitude"].iloc[i]),
                float(sub["longitude"].iloc[i]),
                float(sub["elap_hr"].iloc[i]),
            )

        la96, lo96, h96 = _pos_at(96.0)
        la125, lo125, h125 = _pos_at(125.0)
        la_end, lo_end, h_end = float(sub["latitude"].iloc[-1]), float(sub["longitude"].iloc[-1]), float(sub["elap_hr"].iloc[-1])

        # Check time to reach Pereyra longitude (-80.55) and Vest longitude (-80.18)
        hit_p = sub[sub["longitude"] >= -80.55]
        hr_to_pereyra = float(hit_p["elap_hr"].iloc[0]) if not hit_p.empty else np.nan
        hit_v = sub[sub["longitude"] >= -80.18]
        hr_to_vest = float(hit_v["elap_hr"].iloc[0]) if not hit_v.empty else np.nan

        _, _, dist_125_to_pereyra_nm = geodesic_inv(la125, lo125, *dodge_pereyra)
        _, _, dist_125_to_vest_nm = geodesic_inv(la125, lo125, *dodge_vest)
        mean_ve_kt = float(sub["ve"].dropna().mean() * MS_TO_KT)

        # Compute actual 3-state drogue status at 125h checkpoint and across tracked transit
        dld_series = pd.to_datetime(sub["drogue_lost_date"], utc=True, errors="coerce")
        dld_val = dld_series.dropna().iloc[0] if dld_series.notna().any() else pd.NaT
        t_125 = t0 + pd.Timedelta(hours=125.0)
        if pd.notna(dld_val) and dld_val == _NOAA_UNCERTAIN_DROGUE_EPOCH:
            drogued_125: object = pd.NA
            transit_status = "uncertain"
        else:
            drogued_125 = bool(pd.isna(dld_val) or (t_125 < dld_val))
            transit_status = "drogued" if float((sub["drogue_status"] == "drogued").mean()) >= 0.5 else "undrogued"
        rows.append(
            {
                "category": "TC48_Oct31_2017_NOAA_Drifter",
                "drifter_id": did,
                "start_utc": t0.strftime("%Y-%m-%dT%H:%MZ"),
                "start_lat": la0,
                "start_lon": lo0,
                "drogued_at_125h": drogued_125,
                "drogue_status_transit": transit_status,
                "pos_96h_lat": la96,
                "pos_96h_lon": lo96,
                "pos_125h_lat": la125,
                "pos_125h_lon": lo125,
                "actual_hr_at_125h_check": h125,
                "dist_at_125h_to_pereyra_nm": dist_125_to_pereyra_nm,
                "dist_at_125h_to_vest_nm": dist_125_to_vest_nm,
                "hours_to_reach_80_55W": hr_to_pereyra,
                "hours_to_reach_80_18W": hr_to_vest,
                "end_lat": la_end,
                "end_lon": lo_end,
                "total_hours_tracked": h_end,
                "mean_eastward_kt": mean_ve_kt,
            }
        )

    # 2. All historical W->E transiting drifters (lon <= -81.8 -> lon >= -80.55)
    for did, grp in df6.groupby("ID"):
        if did in TC48_2017_DRIFTER_IDS:
            continue
        grp = grp.sort_values("time")
        west = grp[grp["longitude"] <= -81.8]
        if west.empty:
            continue
        t_start = west["time"].iloc[0]
        after = grp[grp["time"] >= t_start]
        east = after[after["longitude"] >= -80.55]
        if east.empty:
            continue
        t_arr = east["time"].iloc[0]
        dt_hr = (t_arr - t_start).total_seconds() / 3600.0
        if dt_hr <= 12.0 or dt_hr > 480.0:
            continue
        seg = after[after["time"] <= t_arr]
        if (seg["drogue_status"] == "uncertain").all():
            hist_status = "uncertain"
        elif float((seg["drogue_status"] == "drogued").mean()) >= 0.5:
            hist_status = "drogued"
        else:
            hist_status = "undrogued"
        rows.append(
            {
                "category": "Historical_AOML_W_to_E",
                "drifter_id": did,
                "start_utc": t_start.strftime("%Y-%m-%dT%H:%MZ"),
                "start_lat": float(west["latitude"].iloc[0]),
                "start_lon": float(west["longitude"].iloc[0]),
                "drogued_at_125h": pd.NA,
                "drogue_status_transit": hist_status,
                "pos_96h_lat": np.nan,
                "pos_96h_lon": np.nan,
                "pos_125h_lat": np.nan,
                "pos_125h_lon": np.nan,
                "actual_hr_at_125h_check": np.nan,
                "dist_at_125h_to_pereyra_nm": np.nan,
                "dist_at_125h_to_vest_nm": np.nan,
                "hours_to_reach_80_55W": float(dt_hr),
                "hours_to_reach_80_18W": np.nan,
                "end_lat": float(east["latitude"].iloc[0]),
                "end_lon": float(east["longitude"].iloc[0]),
                "total_hours_tracked": float(dt_hr),
                "mean_eastward_kt": float(seg["ve"].dropna().mean() * MS_TO_KT),
            }
        )

    return pd.DataFrame(rows)


def summarize_drifter_dataset(df6: pd.DataFrame, df1: pd.DataFrame) -> pd.DataFrame:
    """Compute exact dynamic summary statistics of the loaded NOAA AOML Caribbean drifter dataset."""
    valid = df6[df6["ve"].notna() & df6["vn"].notna()].copy()
    n_total_ids = int(df6["ID"].nunique())
    n_tc48_ids = int(df1["ID"].nunique())
    n_hist_ids = int(df6[~df6["ID"].isin(TC48_2017_DRIFTER_IDS)]["ID"].nunique())

    # Explicit nearshore SW Caribbean box (8.5-10.5N, 83.5-79.5W) separating confirmed vs uncertain drogue states
    near_od = valid[
        (valid["month"].isin([10, 11, 12]))
        & (valid["latitude"] >= 8.5)
        & (valid["latitude"] <= 10.5)
        & (valid["longitude"] >= -83.5)
        & (valid["longitude"] <= -79.5)
    ]
    od_drog = near_od[near_od["drogue_status"] == "drogued"]
    od_undrog = near_od[near_od["drogue_status"] == "undrogued"]
    od_uncert = near_od[near_od["drogue_status"] == "uncertain"]

    # Golfo de los Mosquitos coastal embayment (8.5-9.2N, 83.2-79.8W) all-year & Oct-Dec
    embay = valid[(valid["latitude"] >= 8.5) & (valid["latitude"] <= 9.2) & (valid["longitude"] >= -83.2) & (valid["longitude"] <= -79.8)]
    jet_core = valid[(valid["latitude"] > 9.2) & (valid["latitude"] <= 9.7) & (valid["longitude"] >= -83.2) & (valid["longitude"] <= -79.8)]

    row = {
        "caribbean_drifters_total": n_total_ids,
        "historical_drifters_excl_tc48": n_hist_ids,
        "tc48_2017_drifters": n_tc48_ids,
        "caribbean_rows_total": int(len(df6)),
        "valid_velocity_obs_assimilated": int(len(valid)),
        "year_min": int(df6["time"].dt.year.min()),
        "year_max": int(df6["time"].dt.year.max()),
        "nearshore_oct_dec_drogued_n": int(len(od_drog)),
        "nearshore_oct_dec_drogued_buoys": int(od_drog["ID"].nunique()),
        "nearshore_oct_dec_drogued_median_ve_ms": float(od_drog["ve"].median()),
        "nearshore_oct_dec_confirmed_undrogued_n": int(len(od_undrog)),
        "nearshore_oct_dec_confirmed_undrogued_buoys": int(od_undrog["ID"].nunique()),
        "nearshore_oct_dec_confirmed_undrogued_median_ve_ms": float(od_undrog["ve"].median()),
        "nearshore_oct_dec_uncertain_n": int(len(od_uncert)),
        "nearshore_oct_dec_uncertain_buoys": int(od_uncert["ID"].nunique()),
        "nearshore_oct_dec_uncertain_median_ve_ms": float(od_uncert["ve"].median()),
        "confirmed_undrogued_over_drogued_pct": 100.0 * (float(od_undrog["ve"].median()) / float(od_drog["ve"].median()) - 1.0),
        "embayment_85_92N_all_year_median_ve_ms": float(embay["ve"].median()),
        "embayment_85_92N_oct_dec_median_ve_ms": float(embay[embay["month"].isin([10, 11, 12])]["ve"].median()),
        "jet_core_92_97N_all_year_median_ve_ms": float(jet_core["ve"].median()),
    }
    return pd.DataFrame([row])


@dataclass
class OceanCurrentField:
    """Assimilated 0.125° November surface current field (NOAA AOML GDP climatology + 6h drifters)."""

    lats: np.ndarray
    lons: np.ndarray
    u: np.ndarray  # (ny, nx) m/s eastward
    v: np.ndarray  # (ny, nx) m/s northward
    _iu: RegularGridInterpolator
    _iv: RegularGridInterpolator
    sigma_u: float  # empirical Lagrangian velocity std (m/s) from real SW Caribbean drifters
    sigma_v: float

    def uv(self, lat: np.ndarray, lon: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        # Clamp strictly to the assimilated grid bounds to prevent unbounded linear extrapolation
        la = np.clip(np.asarray(lat, dtype=float), float(self.lats[0]), float(self.lats[-1]))
        lo = np.clip(np.asarray(lon, dtype=float), float(self.lons[0]), float(self.lons[-1]))
        pts = np.column_stack([la.ravel(), lo.ravel()])
        u = self._iu(pts).reshape(la.shape)
        v = self._iv(pts).reshape(la.shape)
        return np.nan_to_num(u, nan=0.0), np.nan_to_num(v, nan=0.0)


def load_november_currents(df6: pd.DataFrame) -> OceanCurrentField:
    """Build empirically calibrated November SW Caribbean current field from NOAA AOML GDP.

    Fuses the NOAA AOML 0.25° Oct-Dec climatology prior with direct Gaussian-kernel
    assimilation of all real NOAA AOML 6-hour Caribbean drifter velocity fixes (3,000+ obs;
    Oct-Dec weighted 2.5x). This preserves the observed slow Golfo de los Mosquitos
    embayment (~0.20 m/s in 8.5-9.2°N) while capturing the ~0.50-0.65 m/s Panama-Colombia
    Countercurrent core along 9.2-9.9°N.
    """
    raw = pd.read_csv(CACHE / "aoml_drifter_monthly_oct_dec.csv", skiprows=[1])
    lats_c = np.sort(raw["latitude"].unique())
    lons_c = np.sort(raw["longitude"].unique())
    w_sum = np.zeros((len(lats_c), len(lons_c)))
    u_acc = np.zeros_like(w_sum)
    v_acc = np.zeros_like(w_sum)
    lat_idx = {v: i for i, v in enumerate(lats_c)}
    lon_idx = {v: i for i, v in enumerate(lons_c)}
    for m, w in ((9, 0.20), (10, 0.60), (11, 0.20)):
        sub = raw[raw["ClimatologicalMonth"] == m]
        for r in sub.itertuples():
            if np.isfinite(r.U) and np.isfinite(r.V):
                yi, xi = lat_idx[r.latitude], lon_idx[r.longitude]
                u_acc[yi, xi] += w * r.U
                v_acc[yi, xi] += w * r.V
                w_sum[yi, xi] += w
    u_clim = np.where(w_sum > 0, u_acc / np.maximum(w_sum, 1e-9), np.nan)
    v_clim = np.where(w_sum > 0, v_acc / np.maximum(w_sum, 1e-9), np.nan)

    from scipy.ndimage import distance_transform_edt

    nan_mask = np.isnan(u_clim)
    if np.any(nan_mask) and not np.all(nan_mask):
        inds = distance_transform_edt(nan_mask, return_distances=False, return_indices=True)
        u_clim = u_clim[tuple(inds)]
        v_clim = v_clim[tuple(inds)]
    else:
        u_clim = np.nan_to_num(u_clim, nan=0.35)
        v_clim = np.nan_to_num(v_clim, nan=-0.05)

    iu_prior = RegularGridInterpolator((lats_c, lons_c), u_clim, bounds_error=False, fill_value=None)
    iv_prior = RegularGridInterpolator((lats_c, lons_c), v_clim, bounds_error=False, fill_value=None)

    # Fine 0.125° analysis grid on exact [8.25..11.75N, -83.75..-79.25W] assimilated with real NOAA AOML 6h drifters
    lats = np.round(np.linspace(8.25, 11.75, 29), 4)
    lons = np.round(np.linspace(-83.75, -79.25, 37), 4)
    glon, glat = np.meshgrid(lons, lats)
    gpts = np.column_stack([glat.ravel(), glon.ravel()])
    u_pr = iu_prior(gpts).reshape(glat.shape)
    v_pr = iv_prior(gpts).reshape(glat.shape)

    obs = df6[df6["ve"].notna() & df6["vn"].notna()].copy()
    o_lat = obs["latitude"].to_numpy()
    o_lon = obs["longitude"].to_numpy()
    o_u = obs["ve"].to_numpy()
    o_v = obs["vn"].to_numpy()
    # Up-weight Oct-Dec observations 2.5x to reflect peak late-rainy-season countercurrent
    o_w = np.where(obs["month"].isin([10, 11, 12]), 2.5, 1.0)

    # Gaussian optimal interpolation (length scale 0.28° ~ 31 km; prior weight equivalent to 2.0 obs)
    u_grid = np.empty_like(u_pr)
    v_grid = np.empty_like(v_pr)
    prior_wt = 2.0
    sigma_deg2 = 0.28**2
    for yi in range(len(lats)):
        for xi in range(len(lons)):
            d2 = (o_lat - lats[yi]) ** 2 + (o_lon - lons[xi]) ** 2
            k = o_w * np.exp(-0.5 * d2 / sigma_deg2)
            ksum = float(k.sum())
            u_grid[yi, xi] = (prior_wt * u_pr[yi, xi] + float(np.dot(k, o_u))) / (prior_wt + ksum)
            v_grid[yi, xi] = (prior_wt * v_pr[yi, xi] + float(np.dot(k, o_v))) / (prior_wt + ksum)

    iu = RegularGridInterpolator((lats, lons), u_grid, bounds_error=False, fill_value=np.nan)
    iv = RegularGridInterpolator((lats, lons), v_grid, bounds_error=False, fill_value=np.nan)

    # Empirical residual velocity variability from Oct-Dec real NOAA drifters in SW Caribbean
    oct_dec = obs[(obs["month"].isin([10, 11, 12])) & (obs["latitude"] <= 10.6)]
    pts = np.column_stack([oct_dec["latitude"].to_numpy(), oct_dec["longitude"].to_numpy()])
    u_fit = iu(pts)
    v_fit = iv(pts)
    sigma_u = float(np.clip(np.nanstd(oct_dec["ve"].to_numpy() - u_fit), 0.16, 0.28))
    sigma_v = float(np.clip(np.nanstd(oct_dec["vn"].to_numpy() - v_fit), 0.15, 0.26))

    return OceanCurrentField(
        lats=lats,
        lons=lons,
        u=u_grid,
        v=v_grid,
        _iu=iu,
        _iv=iv,
        sigma_u=sigma_u,
        sigma_v=sigma_v,
    )


def _advect_particles(
    lat0: np.ndarray,
    lon0: np.ndarray,
    t_start_hr: float,
    t_end_hr: float,
    currents: OceanCurrentField,
    era5: ERA5Field,
    dem: ElevationGrid,
    leeway_pct: np.ndarray,
    leeway_angle_deg: np.ndarray,
    current_scale: np.ndarray,
    rng: np.random.Generator,
    dt_hr: float = 0.5,
    t_decorr_hr: float = 24.0,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Forward or backward Ornstein-Uhlenbeck Lagrangian advection with real 1965 ERA5 winds.

    Automatically handles forward (t_end_hr > t_start_hr) or backward (t_end_hr < t_start_hr)
    integration, with shallow-shelf friction scaling (coastal boundary layer slowing inside <200 m)
    and coastal beaching (forward) or tangential sliding (backward).
    Returns (final_lat, final_lon, stranded_mask, sample_tracks_3d, coastal_contact_frac).
    """
    n = len(lat0)
    lat = lat0.astype(float).copy()
    lon = lon0.astype(float).copy()
    direction = 1.0 if t_end_hr >= t_start_hr else -1.0
    n_steps = max(int(round(abs(t_end_hr - t_start_hr) / dt_hr)), 1)
    dt_s = dt_hr * 3600.0

    # Ornstein-Uhlenbeck correlated eddy velocity per particle
    phi = np.exp(-dt_hr / t_decorr_hr)
    noise_scale = np.sqrt(max(1.0 - phi * phi, 1e-6))
    u_eddy = rng.normal(0.0, currents.sigma_u, n)
    v_eddy = rng.normal(0.0, currents.sigma_v, n)
    stranded = np.zeros(n, dtype=bool)
    coastal_hits = np.zeros(n, dtype=np.int32)

    n_rec = min(40, n)
    rec = np.zeros((n_steps + 1, n_rec, 2), dtype=float)
    rec[0, :, 0] = lat[:n_rec]
    rec[0, :, 1] = lon[:n_rec]

    cos_a = np.cos(np.radians(leeway_angle_deg))
    sin_a = np.sin(np.radians(leeway_angle_deg))

    for k in range(n_steps):
        t_cur = t_start_hr + direction * (k + 0.5) * dt_hr
        active = ~stranded
        if not np.any(active):
            rec[k + 1] = rec[k]
            continue

        la = lat[active]
        lo = lon[active]

        # Shallow-shelf boundary layer attenuation: inside <200 m water depth, coastal bottom friction
        # reduces the geostrophic Panama-Colombia jet (capped strictly at 1.00 in deep water).
        depth_m = -np.asarray(dem.sample(la, lo), dtype=float)
        shelf_factor = np.where(
            np.isnan(depth_m),
            1.0,
            np.clip(0.55 + 0.45 * (depth_m / 200.0), 0.45, 1.00),
        )

        uc, vc = currents.uv(la, lo)
        u_eddy[active] = phi * u_eddy[active] + noise_scale * rng.normal(0.0, currents.sigma_u, la.size)
        v_eddy[active] = phi * v_eddy[active] + noise_scale * rng.normal(0.0, currents.sigma_v, la.size)

        uw, vw = era5.wind10_uv(la, lo, t_cur)
        lw = leeway_pct[active]
        ul = lw * (uw * cos_a[active] - vw * sin_a[active])
        vl = lw * (uw * sin_a[active] + vw * cos_a[active])

        u_tot = (uc * current_scale[active] + u_eddy[active]) * shelf_factor + ul
        v_tot = (vc * current_scale[active] + v_eddy[active]) * shelf_factor + vl

        dlat = direction * (v_tot * dt_s) / 111195.0
        dlon = direction * (u_tot * dt_s) / (111195.0 * np.cos(np.radians(la)))

        la_next = la + dlat
        lo_next = lo + dlon

        z_next = np.asarray(dem.sample(la_next, lo_next), dtype=float)
        hit_land = (z_next >= 0.0) | (~_is_caribbean(la_next, lo_next))

        if direction > 0:
            # Forward drift: particles hitting shore strand there (matching beach recoveries like Rio Cocle O2 tank!)
            lat[active] = np.where(hit_land, la, la_next)
            lon[active] = np.where(hit_land, lo, lo_next)
            idx_act = np.where(active)[0]
            stranded[idx_act[hit_land]] = True
        else:
            # Backward drift: true component-wise tangential sliding along the coastline + gentle offshore
            # nudge into deeper water on concave bay corners so particles never stall artificially on shore.
            la_upd = la_next.copy()
            lo_upd = lo_next.copy()
            if np.any(hit_land):
                h_idx = np.where(hit_land)[0]
                idx_act = np.where(active)[0]
                coastal_hits[idx_act[h_idx]] += 1

                la_h = la[h_idx]
                lo_h = lo[h_idx]
                dlat_h = dlat[h_idx]
                dlon_h = dlon[h_idx]

                # Candidate 1: slide along longitude (keep lat)
                z_lon = np.asarray(dem.sample(la_h, lo_h + dlon_h), dtype=float)
                ok_lon = (z_lon < 0.0) & _is_caribbean(la_h, lo_h + dlon_h)
                # Candidate 2: slide along latitude (keep lon)
                z_lat = np.asarray(dem.sample(la_h + dlat_h, lo_h), dtype=float)
                ok_lat = (z_lat < 0.0) & _is_caribbean(la_h + dlat_h, lo_h)
                # Candidate 3: diagonal offshore slip (northward/seaward in Caribbean + tangential lon)
                la_off = la_h + abs(dlat_h) + 0.008
                lo_off = lo_h + dlon_h * 0.85
                z_off = np.asarray(dem.sample(la_off, lo_off), dtype=float)
                ok_off = (z_off < 0.0) & _is_caribbean(la_off, lo_off)

                # Pick valid tangential slide; prioritize larger valid component, fallback to offshore slip
                choose_lon = ok_lon & ((~ok_lat) | (np.abs(dlon_h) >= np.abs(dlat_h)))
                choose_lat = ok_lat & (~choose_lon)
                choose_off = (~choose_lon) & (~choose_lat) & ok_off

                la_fix = np.where(choose_lat, la_h + dlat_h, np.where(choose_off, la_off, la_h))
                lo_fix = np.where(choose_lon, lo_h + dlon_h, np.where(choose_off, lo_off, lo_h))
                la_upd[h_idx] = la_fix
                lo_upd[h_idx] = lo_fix

            lat[active] = la_upd
            lon[active] = lo_upd

        rec[k + 1, :, 0] = lat[:n_rec]
        rec[k + 1, :, 1] = lon[:n_rec]

    return lat, lon, stranded, rec, coastal_hits / float(n_steps)


@dataclass
class DriftInversionResult:
    """Outputs of backward + forward 1965 Lagrangian drift inversion."""

    backward_origins_lat: np.ndarray
    backward_origins_lon: np.ndarray
    backward_anchor_id: np.ndarray
    backward_regime: np.ndarray  # "surface_debris" vs "drogued_10m"
    backward_coastal_contact_frac: np.ndarray
    backward_sample_tracks: Dict[str, np.ndarray]
    forward_validation: pd.DataFrame


def run_drift_inversion(
    currents: OceanCurrentField,
    era5: ERA5Field,
    dem: ElevationGrid,
    n_per_anchor: int = 1600,
    seed: int = 19651108,
) -> DriftInversionResult:
    """Invert Nov 7-8, 1965 USS Dodge County & USAF recoveries back to Nov 3 13:09Z + forward validate."""
    rng = np.random.default_rng(seed)

    # Primary geolocated 1965 recovery anchors loaded directly from data/sar_recoveries_1965.csv
    anchors = load_recovery_anchors()
    dodge_pereyra, dodge_vest = load_primary_dodge_coords()

    all_lat, all_lon, all_aid, all_reg, all_cf = [], [], [], [], []
    sample_tracks: Dict[str, np.ndarray] = {}

    for aid, la, lo, t_rec, obj_type in anchors:
        lat0 = la + rng.normal(0.0, 0.015, n_per_anchor)
        lon0 = lo + rng.normal(0.0, 0.015, n_per_anchor)
        if obj_type == "mae_west":
            lw = rng.uniform(0.018, 0.036, n_per_anchor)
            ang = rng.normal(0.0, 18.0, n_per_anchor)
            cscale = rng.normal(1.00, 0.12, n_per_anchor)
        else:
            lw = rng.uniform(0.008, 0.020, n_per_anchor)
            ang = rng.normal(0.0, 14.0, n_per_anchor)
            cscale = rng.normal(1.00, 0.12, n_per_anchor)

        olat, olon, _, rec, cfrac = _advect_particles(
            lat0, lon0, t_rec, CRASH_HOUR_UTC, currents, era5, dem, lw, ang, cscale, rng
        )
        all_lat.append(olat)
        all_lon.append(olon)
        all_aid.append(np.full(n_per_anchor, aid))
        all_reg.append(np.full(n_per_anchor, "surface_debris"))
        all_cf.append(cfrac)
        if aid in ("DC_VEST_Nov8", "DC_PEREYRA_Nov8", "N1_MariaRosa_Nov7"):
            sample_tracks[aid] = rec

        if aid in ("DC_VEST_Nov8", "DC_PEREYRA_Nov8"):
            n_d = n_per_anchor // 2
            lat0_d = la + rng.normal(0.0, 0.015, n_d)
            lon0_d = lo + rng.normal(0.0, 0.015, n_d)
            lw_d = rng.uniform(0.000, 0.003, n_d)
            ang_d = rng.normal(0.0, 10.0, n_d)
            cscale_d = rng.normal(0.92, 0.12, n_d)
            olat_d, olon_d, _, _, cfrac_d = _advect_particles(
                lat0_d, lon0_d, t_rec, CRASH_HOUR_UTC, currents, era5, dem, lw_d, ang_d, cscale_d, rng
            )
            all_lat.append(olat_d)
            all_lon.append(olon_d)
            all_aid.append(np.full(n_d, aid))
            all_reg.append(np.full(n_d, "drogued_10m"))
            all_cf.append(cfrac_d)

    # Forward validation from 6 distinct candidate crash zones -> report STRICTLY SEPARATED
    # floating-only vs stranded statistics (never mixing beached & floating medians!).
    candidates = [
        ("Exp4_Limon_Cahuita_Shelf", 9.91, -82.90, 0.05, "Scanned shallow shelf (<100 m)"),
        ("Exp1_Cahuita_Shelf", 9.81, -82.83, 0.04, "Scanned shallow shelf (<100 m)"),
        ("Exp2_3_Sixaola_Bocas_Shelf", 9.53, -82.46, 0.06, "Scanned shallow shelf (<120 m)"),
        ("Corridor_A_MikeRoute_Off_Sixaola_Bocas", 9.75, -82.35, 0.08, "Unscanned slope/deep (400-1500 m) near A1"),
        ("Corridor_B_MikeRoute_Bocas_Escudo", 9.52, -81.85, 0.08, "Unscanned deep (800-1800 m) near A0"),
        ("Corridor_C_Mike5_Radar_Loss", 9.35, -81.30, 0.08, "Unscanned deep (1000-2000 m) near 110 NM TBG"),
    ]
    fwd_rows = []
    n_fwd = 1200
    for cname, cla, clo, rad, desc in candidates:
        for reg_name, lw_lo, lw_hi, cs in [("MaeWest_1965", 0.018, 0.036, 1.00), ("Drogued_10m", 0.000, 0.003, 0.92)]:
            la0 = cla + rng.normal(0.0, rad, n_fwd)
            lo0 = clo + rng.normal(0.0, rad, n_fwd)
            z0 = np.asarray(dem.sample(la0, lo0), dtype=float)
            bad = (z0 >= -5.0) | np.isnan(z0)
            la0[bad] = cla
            lo0[bad] = clo
            lw = rng.uniform(lw_lo, lw_hi, n_fwd)
            ang = rng.normal(0.0, 16.0, n_fwd)
            cscale = rng.normal(cs, 0.12, n_fwd)
            fla, flo, strand, _, _ = _advect_particles(
                la0, lo0, CRASH_HOUR_UTC, 120.0 + 17.0, currents, era5, dem, lw, ang, cscale, rng
            )
            fl_mask = ~strand
            in_dodge_belt = fl_mask & (fla >= 8.85) & (fla <= 9.60) & (flo >= -80.95) & (flo <= -79.95)
            d_per = np.hypot((fla - dodge_pereyra[0]) * 60.0, (flo - dodge_pereyra[1]) * 60.0 * np.cos(np.radians(dodge_pereyra[0])))
            d_vst = np.hypot((fla - dodge_vest[0]) * 60.0, (flo - dodge_vest[1]) * 60.0 * np.cos(np.radians(dodge_vest[0])))
            near_primary = fl_mask & (np.minimum(d_per, d_vst) <= 25.0)

            if np.any(fl_mask):
                fl_med_lat = float(np.median(fla[fl_mask]))
                fl_med_lon = float(np.median(flo[fl_mask]))
                _, _, fl_d_per_nm = geodesic_inv(fl_med_lat, fl_med_lon, *dodge_pereyra)
                _, _, fl_d_vst_nm = geodesic_inv(fl_med_lat, fl_med_lon, *dodge_vest)
                fl_d_per_km = fl_d_per_nm * 1.852
                fl_d_vst_km = fl_d_vst_nm * 1.852
            else:
                fl_med_lat = fl_med_lon = fl_d_per_km = fl_d_vst_km = float("nan")

            fwd_rows.append(
                {
                    "candidate_zone": cname,
                    "zone_type": desc,
                    "regime": reg_name,
                    "start_lat": cla,
                    "start_lon": clo,
                    "stranded_pct": 100.0 * float(strand.mean()),
                    "floating_pct": 100.0 * float(fl_mask.mean()),
                    "in_nov8_recovery_belt_pct": 100.0 * float(in_dodge_belt.mean()),
                    "within_25nm_dodge_log_pct": 100.0 * float(near_primary.mean()),
                    "floating_median_nov8_lat": fl_med_lat,
                    "floating_median_nov8_lon": fl_med_lon,
                    "floating_dist_to_pereyra_km": fl_d_per_km,
                    "floating_dist_to_vest_km": fl_d_vst_km,
                }
            )

    return DriftInversionResult(
        backward_origins_lat=np.concatenate(all_lat),
        backward_origins_lon=np.concatenate(all_lon),
        backward_anchor_id=np.concatenate(all_aid),
        backward_regime=np.concatenate(all_reg),
        backward_coastal_contact_frac=np.concatenate(all_cf),
        backward_sample_tracks=sample_tracks,
        forward_validation=pd.DataFrame(fwd_rows),
    )
