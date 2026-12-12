"""C-54G aerodynamics (AN 01-40NU-1), Mike 5 audit, radar/VHF horizons, and Monte Carlo flight tracks."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Tuple

import numpy as np
import pandas as pd

from analysis.fetch import DATA
from analysis.geomag import (
    FT_TO_M,
    KT_TO_MS,
    M_TO_FT,
    M_TO_NM,
    MS_TO_KT,
    NM_TO_M,
    cross_track_and_along_track_nm,
    declination_1965,
    geodesic_fwd,
    geodesic_inv,
    radio_horizon_nm,
)
from analysis.terrain import ElevationGrid
from analysis.weather import ERA5Field, NCEPUpperAir

def _load_waypoints() -> Dict[str, Tuple[float, float]]:
    """Load verified WGS-84 coordinates directly from data/waypoints_1965.csv (single source of truth)."""
    df = pd.read_csv(DATA / "waypoints_1965.csv")
    return {str(r["id"]): (float(r["lat"]), float(r["lon"])) for _, r in df.iterrows()}


_WP = _load_waypoints()
HOWARD = _WP["MBHO"]
TABOGA = _WP["TBG"]
SEMAPHORE = _WP["SEMAPHORE"]  # FAA radar 870 ft ASL
M5_REAL = _WP["M5_REAL"]  # 09°16'N 81°00'W (1962/1965 USAF/USN FLIP & USS John R. Pierce)
M5_MYTH = _WP["M5_MYTH"]  # 09°40'N 81°30'W (Panorama Jan 1968 secondary error)
ESCUDO = _WP["ESCUDO"]
BOCAS = _WP["MPBO"]
SIXAOLA = _WP["SIXAOLA"]
LIMON = _WP["MRLM"]
EL_COCO = _WP["MROC"]
MIAMI = (25.79590, -80.28700)
MATAMA = _WP["MATAMA"]
CHIRRIPO = _WP["CHIRRIPO"]


def _load_upstream_debris() -> Tuple[Tuple[float, float], Tuple[float, float]]:
    df = pd.read_csv(DATA / "sar_recoveries_1965.csv").set_index("id")
    return (
        (float(df.loc["A1", "lat"]), float(df.loc["A1", "lon"])),
        (float(df.loc["A0", "lat"]), float(df.loc["A0", "lon"])),
    )


# Westernmost Nov 7 airborne SAR debris sightings (JT Report OBJETOS AVISTADOS)
DEBRIS_A1, DEBRIS_A0 = _load_upstream_debris()


def mike5_audit() -> pd.DataFrame:
    """Quantify real 1965 FLIP Mike 5 (09°16'N 81°00'W) vs discredited 1968 Panorama (09°40'N 81°30'W)."""
    rows = []
    for label, pt in [
        ("Real 1965 FLIP M-5 (09°16'N 81°00'W)", M5_REAL),
        ("Discredited 1968 Panorama M-5 (09°40'N 81°30'W)", M5_MYTH),
    ]:
        az_tbg, _, d_tbg = geodesic_inv(*TABOGA, *pt)
        az_how, _, d_how = geodesic_inv(*HOWARD, *pt)
        az_lim, _, d_lim = geodesic_inv(*pt, *LIMON)
        decl_tbg = declination_1965(*TABOGA, alt_km=2.0)
        decl_m5 = declination_1965(*pt, alt_km=2.0)
        mag_tbg = (az_tbg - 0.5 * (decl_tbg + decl_m5)) % 360.0
        mag_lim = (az_lim - 0.5 * (decl_m5 + declination_1965(*LIMON, alt_km=2.0))) % 360.0

        xt_a1, at_a1 = cross_track_and_along_track_nm(*pt, *LIMON, *DEBRIS_A1)
        xt_a0, at_a0 = cross_track_and_along_track_nm(*pt, *LIMON, *DEBRIS_A0)
        _, _, gap_m5 = geodesic_inv(*M5_REAL, *pt)

        rows.append(
            {
                "definition": label,
                "lat": pt[0],
                "lon": pt[1],
                "offset_from_flip_nm": gap_m5,
                "dist_taboga_nm": d_tbg,
                "flip_chart_taboga_nm": 90.0,
                "bearing_taboga_mag_deg": mag_tbg,
                "flip_chart_taboga_mag_deg": 286.0,
                "dist_howard_nm": d_how,
                "t43_34min_avg_gs_kt": d_how / (34.0 / 60.0),
                "tc48_38min_avg_gs_kt": d_how / (38.0 / 60.0),
                "tc48_47min_avg_gs_kt": d_how / (47.0 / 60.0),
                "dist_to_limon_nm": d_lim,
                "flip_chart_limon_nm": 127.0,
                "bearing_to_limon_true_deg": az_lim,
                "bearing_to_limon_mag_deg": mag_lim,
                "flip_chart_limon_mag_deg": 285.0,
                "declination_1965_deg_e": decl_m5,
                "debris_A1_crosstrack_nm": xt_a1,
                "debris_A0_crosstrack_nm": xt_a0,
                "debris_A1_alongtrack_nm": at_a1,
                "debris_A0_alongtrack_nm": at_a0,
            }
        )
    return pd.DataFrame(rows)


def semaphore_radar_cutoff() -> Dict[str, float]:
    """Compute FAA Semaphore Hill radar geometry at 110 NM from Taboga on Mike Route."""
    _, _, d_tbg_m5 = geodesic_inv(*TABOGA, *M5_REAL)
    dist_past_m5 = 110.0 - d_tbg_m5
    az_m5_lim, _, _ = geodesic_inv(*M5_REAL, *LIMON)
    lat_110, lon_110 = geodesic_fwd(*M5_REAL, az_m5_lim, dist_past_m5)
    _, _, dist_sem_nm = geodesic_inv(*SEMAPHORE, lat_110, lon_110)
    # Standard 4/3 Earth radar horizon: d_nm = 1.229 * (sqrt(h_radar) + sqrt(h_ac))
    # Solve for minimum aircraft altitude visible at dist_sem_nm from h_radar=870 ft
    coeff = radio_horizon_nm(1.0, 0.0)
    rem = max(dist_sem_nm / coeff - np.sqrt(870.0), 0.0)
    h_los_ft = rem * rem
    # With 0.25 deg minimum antenna tilt/sea clutter beam elevation (typical ARSR-1/AN/FPS-20)
    h_clutter_ft = h_los_ft + dist_sem_nm * NM_TO_M * np.tan(np.radians(0.25)) * M_TO_FT
    return {
        "lat_110nm": lat_110,
        "lon_110nm": lon_110,
        "dist_from_semaphore_nm": dist_sem_nm,
        "dist_past_m5_nm": dist_past_m5,
        "min_alt_geometric_43_ft": float(h_los_ft),
        "min_alt_with_025deg_tilt_ft": float(h_clutter_ft),
    }


def lacsa_616_position(
    minutes_after_1230z: float,
    ncep: NCEPUpperAir,
    route_mode: str = "direct_miami",
    tas_kt: float = 155.0,
) -> Tuple[float, float, float]:
    """Estimate LACSA Flight 616 (Curtiss C-46 TI-1008C) position after 12:30Z departure from El Coco.

    Returns (lat, lon, altitude_ft). Climb takes ~12 min at 115 kt avg TAS from 3,021 ft to 9,500 ft.
    """
    if route_mode == "direct_miami":
        az_track, _, _ = geodesic_inv(*EL_COCO, *MIAMI)  # ~014.4°T
    elif route_mode == "via_bluefields":
        # Coastal airway slightly east of direct great circle (~024°T toward Bluefields / Swan Island)
        az_track = 24.0
    else:
        raise ValueError(f"Unknown route_mode: {route_mode}")

    # Step 1-minute increments with real Nov 3 12Z 700 hPa wind
    lat, lon = EL_COCO
    alt_ft = 3021.0
    n_steps = max(int(round(minutes_after_1230z)), 0)
    for m in range(n_steps):
        if m < 12:
            spd_tas = 115.0 + (tas_kt - 115.0) * (m / 12.0)
            alt_ft = 3021.0 + (9500.0 - 3021.0) * ((m + 1) / 12.0)
            lvl = 850.0 if alt_ft < 7000.0 else 700.0
        else:
            spd_tas = tas_kt
            alt_ft = 9500.0
            lvl = 700.0
        u_w, v_w, _, _ = ncep.wind_at(lat, lon, lvl, 12.5 + m / 60.0)
        # Aircraft crabbed to hold az_track; compute groundspeed along az_track
        u_w_kt, v_w_kt = u_w * MS_TO_KT, v_w * MS_TO_KT
        ux, uy = np.sin(np.radians(az_track)), np.cos(np.radians(az_track))
        tailwind = u_w_kt * ux + v_w_kt * uy
        crosswind = -u_w_kt * uy + v_w_kt * ux
        gs = np.sqrt(max(spd_tas**2 - crosswind**2, 50.0**2)) + tailwind
        lat, lon = geodesic_fwd(lat, lon, az_track, gs / 60.0)
    return lat, lon, alt_ft


@dataclass
class FlightSimulationResult:
    """Outputs of the 12,000-trajectory aerodynamic Monte Carlo."""

    end_lat: np.ndarray
    end_lon: np.ndarray
    end_alt_ft: np.ndarray
    end_time_min_after_1236: np.ndarray
    branch_id: np.ndarray  # 0=Early_Albrook, 1=TwoEng_Protti, 2=ThreeEng_Protti
    impact_mode: np.ndarray  # 0=sea_ditch, 1=land_cfit, 2=reached_limon_vicinity
    pos_1305_lat: np.ndarray
    pos_1305_lon: np.ndarray
    pos_1305_alt_ft: np.ndarray
    sample_tracks: list  # subset of trajectories for plotting


def simulate_c54_trajectories(
    ncep: NCEPUpperAir,
    era5: ERA5Field,
    dem: ElevationGrid,
    n_per_branch: int = 4000,
    seed: int = 19651103,
) -> FlightSimulationResult:
    """Run vectorized 12,000-trajectory C-54G emergency Monte Carlo from 12:36Z fire declaration.

    Incorporates:
      - Real Nov 3, 1965 NCEP R1 upper-air winds (850/700 hPa) & ERA5 surface winds
      - Real IGRF-14 1965 geomagnetic declination (+3.7° to +4.3°E)
      - AN 01-40NU-1 C-54G weight/propulsion limits (67,000-78,000 lb; 3-eng vs 2-eng sink 150-240 fpm)
      - Failing ADF/NDB & instrument-only heading drift under ENE cross-tailwind
      - Real ETOPO 2022 terrain clearance checking against Cordillera de Talamanca
    """
    rng = np.random.default_rng(seed)
    n_total = n_per_branch * 3
    dt_min = 1.0
    max_steps = 52  # up to 13:28Z

    # Anchor M-5 -> Limon true course (289.3°T)
    az_mike, _, _ = geodesic_inv(*M5_REAL, *LIMON)

    # Branch assignments
    branch_id = np.repeat(np.array([0, 1, 2], dtype=np.int32), n_per_branch)

    # Initial state at 12:36Z (fire declaration on 5619 kHz):
    # Archival tension: M-5 passage logged at 12:27Z (03/0755/rc -> ~24 NM past M-5 by 12:36Z,
    # matching 110 NM from TBG radar loss!) vs 12:36Z "pasando M5" (031430 MBLBZR -> 0-8 NM past M-5).
    along_m5_nm = np.empty(n_total)
    # Branch 0 (Early Albrook): 5 to 26 NM past M-5
    along_m5_nm[:n_per_branch] = rng.uniform(4.0, 26.0, n_per_branch)
    # Branch 1 (2-eng Protti) & Branch 2 (3-eng Protti): mixture of 12:27Z (18-27 NM past M-5) & 12:32-12:36Z (0-14 NM past M-5)
    for b_idx in (1, 2):
        sl = slice(b_idx * n_per_branch, (b_idx + 1) * n_per_branch)
        mix = rng.random(n_per_branch) < 0.65  # 65% weight on 12:27Z-12:30Z M-5 (consistent with 12:45Z 75 NM from Limon!)
        along_m5_nm[sl] = np.where(
            mix,
            rng.normal(22.0, 4.5, n_per_branch),
            rng.normal(7.0, 4.5, n_per_branch),
        )
        along_m5_nm[sl] = np.clip(along_m5_nm[sl], -4.0, 34.0)

    # Cross-track offset at 12:36Z (SD ~4 NM around Mike Route; slightly south bias from ENE wind)
    xt_nm = rng.normal(-2.5, 4.5, n_total)

    # Convert initial (along, xt) from M5_REAL along az_mike to (lat, lon)
    cos_lat0 = np.cos(np.radians(9.45))
    rad_mike = np.radians(az_mike)
    rad_right = np.radians((az_mike + 90.0) % 360.0)
    d_north_nm = along_m5_nm * np.cos(rad_mike) + xt_nm * np.cos(rad_right)
    d_east_nm = along_m5_nm * np.sin(rad_mike) + xt_nm * np.sin(rad_right)
    lat = M5_REAL[0] + d_north_nm / 60.0
    lon = M5_REAL[1] + d_east_nm / (60.0 * cos_lat0)
    alt_ft = rng.normal(6400.0, 350.0, n_total)

    # Aircraft parameters per branch
    tas_kt = np.empty(n_total)
    sink_fpm = np.empty(n_total)
    # Time of terminal structural/fire failure (if aircraft doesn't hit sea/terrain earlier)
    t_catastrophic = np.empty(n_total)
    # Target diversion choice: 0=Puerto Limon (primary), 1=El Coco (initial intent at 12:45Z / inland), 2=Uncorrected magnetic heading (ADF failed!)
    nav_mode = np.zeros(n_total, dtype=np.int32)

    # Branch 0: Early catastrophic fire / wing failure near M-5 / Escudo (12:38Z-12:55Z)
    sl0 = slice(0, n_per_branch)
    tas_kt[sl0] = rng.normal(148.0, 14.0, n_per_branch)
    sink_fpm[sl0] = rng.uniform(220.0, 550.0, n_per_branch)
    t_catastrophic[sl0] = rng.uniform(3.0, 22.0, n_per_branch)
    nav_mode[sl0] = rng.choice([0, 2, 1], size=n_per_branch, p=[0.50, 0.35, 0.15])

    # Branch 1: 2-engine inoperative (#3 fire severs #4 controls via missing B.S.55)
    # AN 01-40NU-1 + Dominicana Carvair: TAS 122-144 kt, forced sink 155-235 fpm at 68-73k lb
    sl1 = slice(n_per_branch, 2 * n_per_branch)
    tas_kt[sl1] = rng.normal(134.0, 9.0, n_per_branch)
    sink_fpm[sl1] = rng.normal(188.0, 32.0, n_per_branch)
    sink_fpm[sl1] = np.clip(sink_fpm[sl1], 110.0, 290.0)
    # Can fly until forced ditching or secondary fire failure (26-48 min after 12:36Z -> 13:02Z-13:24Z)
    t_catastrophic[sl1] = rng.uniform(28.0, 52.0, n_per_branch)
    nav_mode[sl1] = rng.choice([0, 2, 1], size=n_per_branch, p=[0.45, 0.42, 0.13])

    # Branch 2: 3-engine flight (#3 feathered, #4 working -> can hold alt or descend slowly until sudden loss/CFIT)
    sl2 = slice(2 * n_per_branch, 3 * n_per_branch)
    tas_kt[sl2] = rng.normal(158.0, 12.0, n_per_branch)
    sink_fpm[sl2] = rng.normal(85.0, 45.0, n_per_branch)
    sink_fpm[sl2] = np.clip(sink_fpm[sl2], -20.0, 210.0)
    t_catastrophic[sl2] = rng.uniform(28.0, 46.0, n_per_branch)
    nav_mode[sl2] = rng.choice([0, 2, 1], size=n_per_branch, p=[0.40, 0.35, 0.25])

    # Random heading bias representing ADF failure / compass error / turbulence (deg)
    hdg_bias_deg = rng.normal(0.0, 7.5, n_total)
    # Fixed magnetic heading if nav_mode == 2 (flying 285°M Mike Route without wind-drift crab after ADF fails!)
    mag_hdg_285 = 285.0 + rng.normal(0.0, 5.0, n_total)

    # Pre-sample spatially averaged 12:30Z-13:15Z NCEP 850 hPa wind across the corridor
    # (grid is 2.5 deg; bilinear gradient from -81W to -83W is smooth & fast)
    u850_e, v850_e, _, _ = ncep.wind_at(9.5, -81.0, 850.0, 12.8)
    u850_w, v850_w, _, _ = ncep.wind_at(9.8, -83.0, 850.0, 12.8)

    alive = np.ones(n_total, dtype=bool)
    impact_mode = np.zeros(n_total, dtype=np.int32)
    end_lat = lat.copy()
    end_lon = lon.copy()
    end_alt_ft = alt_ft.copy()
    end_time = np.full(n_total, float(max_steps))

    pos_1305_lat = np.full(n_total, np.nan)
    pos_1305_lon = np.full(n_total, np.nan)
    pos_1305_alt_ft = np.full(n_total, np.nan)

    # Record up to 36 representative tracks for plotting
    sample_idx = np.concatenate([
        rng.choice(np.arange(0, n_per_branch), min(10, n_per_branch), replace=False),
        rng.choice(np.arange(n_per_branch, 2 * n_per_branch), min(16, n_per_branch), replace=False),
        rng.choice(np.arange(2 * n_per_branch, 3 * n_per_branch), min(10, n_per_branch), replace=False),
    ])
    sample_hist = {int(i): [(float(lat[i]), float(lon[i]), float(alt_ft[i]))] for i in sample_idx}

    decl_mean = float(declination_1965(9.5, -82.0, alt_km=1.5))  # ~+3.9°E

    for step in range(1, max_steps + 1):
        t_min = float(step) * dt_min
        idx = np.where(alive)[0]
        if idx.size == 0:
            break

        la = lat[idx]
        lo = lon[idx]
        al = alt_ft[idx]

        # Local wind (smoothly blends 850 hPa -> ERA5 10 m below 2,500 ft)
        w_frac = np.clip((-lo - 81.0) / 2.0, 0.0, 1.0)
        u_hi = (1.0 - w_frac) * u850_e + w_frac * u850_w
        v_hi = (1.0 - w_frac) * v850_e + w_frac * v850_w
        u_lo, v_lo = era5.wind10_uv(la, lo, 12.6 + t_min / 60.0)
        alt_blend = np.clip(al / 3500.0, 0.0, 1.0)
        u_w_kt = ((1.0 - alt_blend) * u_lo + alt_blend * u_hi) * MS_TO_KT + rng.normal(0.0, 3.0, idx.size)
        v_w_kt = ((1.0 - alt_blend) * v_lo + alt_blend * v_hi) * MS_TO_KT + rng.normal(0.0, 3.0, idx.size)

        # Compute true heading based on navigation mode & timing
        # Note: between 12:36Z and 12:47Z (t <= 11 min), before Protti's Limón advice, some tried El Coco!
        nm = nav_mode[idx]
        # True bearing to Puerto Limon
        dlat_lim = LIMON[0] - la
        dlon_lim = (LIMON[1] - lo) * np.cos(np.radians(la))
        brg_lim = np.degrees(np.arctan2(dlon_lim, dlat_lim)) % 360.0

        # True bearing to El Coco
        dlat_sjo = EL_COCO[0] - la
        dlon_sjo = (EL_COCO[1] - lo) * np.cos(np.radians(la))
        brg_sjo = np.degrees(np.arctan2(dlon_sjo, dlat_sjo)) % 360.0

        hdg_true = np.where(
            nm == 0,
            brg_lim + hdg_bias_deg[idx],
            np.where(
                nm == 1,
                brg_sjo + hdg_bias_deg[idx],
                # nav_mode == 2: Flying 285°M (+1965 decl -> ~289°T) WITHOUT wind drift correction (ADF failed!)
                (mag_hdg_285[idx] + decl_mean) % 360.0,
            ),
        )
        # During t <= 11 min (12:36-12:47Z), prior to Protti's Limón diversion confirmation,
        # Limón-bound aircraft continue along the Mike Route heading with reduced heading noise.
        if t_min <= 11.0:
            hdg_true = np.where(nm == 0, (az_mike + hdg_bias_deg[idx] * 0.5) % 360.0, hdg_true)

        # Airspeed vector + wind vector -> ground velocity (kt)
        rad_h = np.radians(hdg_true)
        vg_e = tas_kt[idx] * np.sin(rad_h) + u_w_kt
        vg_n = tas_kt[idx] * np.cos(rad_h) + v_w_kt

        # Update position (local tangent-plane approximation) & altitude (with turbulence noise)
        la_new = la + (vg_n * (dt_min / 60.0)) / 60.0
        lo_new = lo + (vg_e * (dt_min / 60.0)) / (60.0 * np.cos(np.radians(la)))
        sink_step = sink_fpm[idx] + rng.normal(0.0, 25.0, idx.size)
        al_new = al - sink_step * dt_min

        lat[idx] = la_new
        lon[idx] = lo_new
        alt_ft[idx] = al_new

        # Record 13:05Z snapshot (t = 29 min after 12:36Z)
        if step == 29:
            pos_1305_lat[idx] = la_new
            pos_1305_lon[idx] = lo_new
            pos_1305_alt_ft[idx] = al_new

        # Check terrain/sea impact using real ETOPO 2022 elevation
        elev_m = np.asarray(dem.sample(la_new, lo_new), dtype=float)
        elev_ft = np.where(np.isnan(elev_m), 0.0, np.maximum(elev_m, 0.0) * M_TO_FT)
        is_sea = np.where(np.isnan(elev_m), True, elev_m < 0.0)

        # Check if reached Puerto Limon runway vicinity (< 2.5 NM & alt >= 0)
        dist_lim_nm = np.hypot((la_new - LIMON[0]) * 60.0, (lo_new - LIMON[1]) * 60.0 * np.cos(np.radians(la_new)))
        reached_lim = (dist_lim_nm < 2.5) & (al_new > 0.0)

        hit_ground = al_new <= elev_ft
        cat_fail = t_min >= t_catastrophic[idx]

        # Terminate any struck, failed, or arrived aircraft
        done = hit_ground | cat_fail | reached_lim
        if np.any(done):
            d_idx = idx[done]
            d_sea = is_sea[done]
            d_lim = reached_lim[done]
            end_lat[d_idx] = lat[d_idx]
            end_lon[d_idx] = lon[d_idx]
            end_alt_ft[d_idx] = np.maximum(alt_ft[d_idx], 0.0)
            end_time[d_idx] = t_min
            # Mode: 2=reached_limon, 0=sea_ditch, 1=land_cfit
            modes = np.where(d_lim, 2, np.where(d_sea, 0, 1))
            impact_mode[d_idx] = modes
            alive[d_idx] = False

        for s_i in sample_idx:
            if alive[s_i] or end_time[s_i] == t_min:
                sample_hist[int(s_i)].append((float(lat[s_i]), float(lon[s_i]), float(alt_ft[s_i])))

    # Any still alive at max_steps
    rem = np.where(alive)[0]
    if rem.size > 0:
        elev_m = np.asarray(dem.sample(lat[rem], lon[rem]), dtype=float)
        is_sea = np.where(np.isnan(elev_m), True, elev_m < 0.0)
        end_lat[rem] = lat[rem]
        end_lon[rem] = lon[rem]
        end_alt_ft[rem] = np.maximum(alt_ft[rem], 0.0)
        end_time[rem] = float(max_steps)
        impact_mode[rem] = np.where(is_sea, 0, 1)

    sample_tracks = [
        {"branch": int(branch_id[i]), "mode": int(impact_mode[i]), "pts": sample_hist[int(i)]}
        for i in sample_idx
    ]
    return FlightSimulationResult(
        end_lat=end_lat,
        end_lon=end_lon,
        end_alt_ft=end_alt_ft,
        end_time_min_after_1236=end_time,
        branch_id=branch_id,
        impact_mode=impact_mode,
        pos_1305_lat=pos_1305_lat,
        pos_1305_lon=pos_1305_lon,
        pos_1305_alt_ft=pos_1305_alt_ft,
        sample_tracks=sample_tracks,
    )


def summarize_flight_outcomes(flight: FlightSimulationResult, dem: ElevationGrid) -> pd.DataFrame:
    """Export branch-by-branch Monte Carlo outcomes, reporting BOTH all-land >=400 m and interior Talamanca."""
    rows = []
    specs = [
        (0, "Early_Albrook", "Albrook temprana (12:36–12:55Z)"),
        (1, "TwoEng_Protti", "2 motores fuera (Protti + B.S.55)"),
        (2, "ThreeEng_Protti", "3 motores (solo #3 en bandera)"),
    ]
    for bid, code, label in specs:
        m = flight.branch_id == bid
        elev = np.asarray(dem.sample(flight.end_lat[m], flight.end_lon[m]), dtype=float)
        sea_pct = 100.0 * float((flight.impact_mode[m] == 0).mean())
        limon_pct = 100.0 * float((flight.impact_mode[m] == 2).mean())
        land_all = flight.impact_mode[m] == 1
        land_pct = 100.0 * float(land_all.mean())
        all_gt400_pct = 100.0 * float((land_all & (elev >= 400.0)).mean())
        # Interior Cordillera de Talamanca / Fila de Matama search sector (lon <= -83.10W, elev >= 400 m)
        int_gt400_pct = 100.0 * float((land_all & (flight.end_lon[m] <= -83.10) & (elev >= 400.0)).mean())
        lowland_pct = land_pct - all_gt400_pct
        rows.append(
            {
                "branch_id": bid,
                "branch_code": code,
                "label": label,
                "n_flights": int(m.sum()),
                "sea_impact_pct": sea_pct,
                "coastal_lowland_lt400m_pct": lowland_pct,
                "all_land_gt400m_pct": all_gt400_pct,
                "interior_talamanca_gt400m_pct": int_gt400_pct,
                "limon_arrival_pct": limon_pct,
                "median_end_lat": float(np.median(flight.end_lat[m])),
                "median_end_lon": float(np.median(flight.end_lon[m])),
            }
        )
    return pd.DataFrame(rows)
