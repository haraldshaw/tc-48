"""Export compact, pipeline-verified JSON + RGBA overlay rasters for the interactive web explorable."""

from __future__ import annotations

import base64
import json
from pathlib import Path
from typing import Dict, List

import contourpy
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap
from PIL import Image
from shapely.geometry import LineString, MultiPolygon, Polygon, box as shapely_box

from analysis.coverage import ExpeditionBox
from analysis.drift import DriftInversionResult
from analysis.fetch import DATA, DOCS_DATA, TC48_2017_DRIFTER_IDS
from analysis.geomag import M_TO_FT, MS_TO_KT, declination_1965, geodesic_inv, geodesic_line
from analysis.kinematics import (
    BOCAS,
    CHIRRIPO,
    DEBRIS_A0,
    DEBRIS_A1,
    EL_COCO,
    ESCUDO,
    HOWARD,
    LIMON,
    M5_MYTH,
    M5_REAL,
    MATAMA,
    SEMAPHORE,
    SIXAOLA,
    TABOGA,
    semaphore_radar_cutoff,
)
from analysis.synthesis import BayesianResult
from analysis.terrain import ElevationGrid
from analysis.weather import ERA5Field, NCEPUpperAir


def _clean_val(v):
    if isinstance(v, (np.floating, float)):
        return None if not np.isfinite(v) else round(float(v), 4)
    if isinstance(v, (np.integer, int)):
        return int(v)
    if isinstance(v, (np.bool_, bool)):
        return bool(v)
    if pd.isna(v):
        return None
    return v


def _df_records(df: pd.DataFrame) -> List[dict]:
    out = []
    for row in df.to_dict(orient="records"):
        out.append({k: _clean_val(v) for k, v in row.items()})
    return out


def _poly_to_latlon_rings(geom) -> List[List[List[float]]]:
    polys = list(geom.geoms) if isinstance(geom, MultiPolygon) else [geom]
    rings = []
    for p in polys:
        if not isinstance(p, Polygon) or p.is_empty:
            continue
        coords = [[round(float(y), 5), round(float(x), 5)] for x, y in p.exterior.coords]
        rings.append(coords)
    return rings


def _extract_isobath_lines(gmrt: ElevationGrid, depth_m: float, simplify_deg: float = 0.0025, min_pts: int = 12) -> List[List[List[float]]]:
    """Extract simplified bathymetric contour lines (lat, lon) directly from GMRT (~245 m)."""
    la_m = (gmrt.lats >= 8.72) & (gmrt.lats <= 10.42)
    lo_m = (gmrt.lons >= -83.48) & (gmrt.lons <= -79.55)
    lats = gmrt.lats[la_m]
    lons = gmrt.lons[lo_m]
    z = gmrt.z[np.ix_(la_m, lo_m)]
    depth = np.where(np.isfinite(z) & (z < 0.0), -z, 0.0)
    cg = contourpy.contour_generator(x=lons, y=lats, z=depth)
    raw_lines = cg.lines(depth_m)
    out = []
    for seg in raw_lines:
        if len(seg) < min_pts:
            continue
        ls = LineString([(float(x), float(y)) for x, y in seg]).simplify(simplify_deg, preserve_topology=False)
        coords = list(ls.coords)
        if len(coords) < 4:
            continue
        out.append([[round(float(y), 4), round(float(x), 4)] for x, y in coords])
    return out


def _render_scenario_overlay(grid: np.ndarray, out_path: Path, land_style: bool = False) -> None:
    """Render an exact WGS-84 transparent RGBA heatmap PNG (upsampled 2x for smooth web display)."""
    g = np.asarray(grid, dtype=float)
    peak = max(float(np.nanmax(g)), 1e-12)
    norm = np.clip(g / peak, 0.0, 1.0)

    if land_style:
        cmap = LinearSegmentedColormap.from_list(
            "tc48_land",
            [(0.0, "#eef2e6"), (0.25, "#99b898"), (0.62, "#2a6f4e"), (1.0, "#0f3825")],
        )
        thresh = 0.04
    else:
        cmap = LinearSegmentedColormap.from_list(
            "tc48_sea",
            [(0.0, "#f5e38c"), (0.28, "#f09943"), (0.62, "#c2412d"), (1.0, "#5c1122")],
        )
        thresh = 0.03

    rgba = cmap(norm)
    # Smooth alpha ramp starting cleanly at threshold so low-density periphery fades naturally
    scaled = np.maximum((norm - thresh) / (1.0 - thresh), 0.0)
    alpha = np.where(norm <= thresh, 0.0, np.clip((scaled ** 0.72) * 0.86 + 0.10, 0.0, 0.88))
    rgba[..., 3] = alpha
    # Flip vertically so row 0 is north (Leaflet ImageOverlay expects north-up image!)
    img_arr = np.round(rgba[::-1, :, :] * 255.0).astype(np.uint8)
    im = Image.fromarray(img_arr, mode="RGBA")
    im = im.resize((img_arr.shape[1] * 3, img_arr.shape[0] * 3), resample=Image.Resampling.BILINEAR)
    im.save(out_path, optimize=True)


def _elevation_profile_data(etopo: ElevationGrid) -> dict:
    """Exact M-5 -> Sixaola -> Fila Matama -> El Coco elevation profile matching Plate 02."""
    def _sample_leg(a, b, n_pts):
        las, los = geodesic_line(*a, *b, n_pts)
        _, _, dist_nm = geodesic_inv(*a, *b)
        d = np.linspace(0.0, dist_nm, n_pts)
        z_ft = np.asarray(etopo.sample(las, los), dtype=float) * M_TO_FT
        return d, z_ft

    d1, z1 = _sample_leg(M5_REAL, SIXAOLA, 75)
    d2, z2 = _sample_leg(SIXAOLA, MATAMA, 50)
    d3, z3 = _sample_leg(MATAMA, EL_COCO, 55)

    d_all = np.concatenate([d1, d1[-1] + d2[1:], d1[-1] + d2[-1] + d3[1:]])
    z_all = np.concatenate([z1, z2[1:], z3[1:]])
    return {
        "dist_nm": [round(float(x), 2) for x in d_all],
        "elev_ft": [round(float(x), 1) for x in z_all],
        "d_start_emergency_nm": 20.0,
        "alt_start_ft": 6500.0,
        "d_sixaola_nm": round(float(d1[-1]), 2),
        "d_matama_nm": round(float(d1[-1] + d2[-1]), 2),
        "d_el_coco_nm": round(float(d_all[-1]), 2),
        "matama_etopo_ft": round(float(etopo.sample(*MATAMA) * M_TO_FT), 0),
        "gs_2eng_kt": 146.0,
        "sink_2eng_lo_fpm": 155.0,
        "sink_2eng_hi_fpm": 220.0,
    }


def _depth_histogram_data(syn: BayesianResult) -> List[dict]:
    """Exact 100 m depth bins (0..2800 m) of the baseline maritime posterior matching Plate 05."""
    sea_depths = np.where(syn.sea_mask, -syn.z_m, np.nan)
    flat_d = sea_depths.ravel()
    flat_w = syn.posterior_sea_baseline.ravel()
    valid = np.isfinite(flat_d) & (flat_d > 0) & (flat_w > 0)
    bins = np.arange(0, 2900, 100)
    hist, edges = np.histogram(flat_d[valid], bins=bins, weights=flat_w[valid] * 100.0)
    return [
        {
            "depth_min_m": int(edges[i]),
            "depth_max_m": int(edges[i + 1]),
            "pct": round(float(hist[i]), 3),
            "over_200m": bool(edges[i] >= 200),
        }
        for i in range(len(hist))
    ]


def export_web_bundle(
    *,
    mike_df: pd.DataFrame,
    wx_df: pd.DataFrame,
    era5: ERA5Field,
    ncep: NCEPUpperAir,
    drifter_summary: pd.DataFrame,
    bench_df: pd.DataFrame,
    df1: pd.DataFrame,
    flight_outcomes: pd.DataFrame,
    drift: DriftInversionResult,
    syn: BayesianResult,
    boxes: List[ExpeditionBox],
    cov_df: pd.DataFrame,
    etopo: ElevationGrid,
    gmrt: ElevationGrid,
    land_geom,
    out_dir: Path | None = None,
) -> Path:
    """Write docs/data/tc48_web.json and docs/data/overlay_S1..S7.png from verified pipeline objects."""
    target = out_dir or DOCS_DATA
    target.mkdir(parents=True, exist_ok=True)

    # 1. Render all 7 RGBA scenario overlays (S1-S6 sea, S7 land-only)
    scenario_keys = ["S1", "S2", "S3", "S4", "S5", "S6", "S7"]
    for sk in scenario_keys:
        _render_scenario_overlay(
            syn.scenario_grids[sk],
            target / f"overlay_{sk}.png",
            land_style=(sk == "S7"),
        )

    # 2. Compact 81x161 base64 inspector rasters (elevation/depth m, S1 normalized 0..255, scanned % 0..100)
    z_i16 = np.clip(np.round(np.nan_to_num(syn.z_m, nan=0.0)), -32000, 32000).astype("<i2")
    s1_peak = max(float(syn.posterior_sea_baseline.max()), 1e-12)
    s1_u8 = np.clip(np.round(255.0 * syn.posterior_sea_baseline / s1_peak), 0, 255).astype(np.uint8)
    scan_u8 = np.clip(np.round(100.0 * syn.scanned_mask.astype(float)), 0, 100).astype(np.uint8)

    dlat = float(syn.lats[1] - syn.lats[0])
    dlon = float(syn.lons[1] - syn.lons[0])
    overlay_bounds = [
        [round(float(syn.lats[0] - 0.5 * dlat), 4), round(float(syn.lons[0] - 0.5 * dlon), 4)],
        [round(float(syn.lats[-1] + 0.5 * dlat), 4), round(float(syn.lons[-1] + 0.5 * dlon), 4)],
    ]

    # 3. Geodesic route lines
    la_r1, lo_r1 = geodesic_line(*TABOGA, *M5_REAL, 45)
    la_r2, lo_r2 = geodesic_line(*M5_REAL, *LIMON, 65)
    la_m1, lo_m1 = geodesic_line(*HOWARD, *M5_MYTH, 45)
    la_m2, lo_m2 = geodesic_line(*M5_MYTH, *LIMON, 45)

    # 4. Expeditions with polygons + exact coverage metrics
    cov_map = cov_df.set_index("expedition")
    exp_list = []
    for b in boxes:
        r = cov_map.loc[b.exp_id]
        exp_list.append(
            {
                "id": b.exp_id,
                "label": b.label,
                "year": int(b.year),
                "color": b.color,
                "hypothesis": b.hypothesis,
                "published_ha": round(float(r["published_ha"]), 1),
                "georef_polygon_ha": round(float(r["georef_polygon_ha"]), 1),
                "centroid": [round(float(r["centroid_lat"]), 4), round(float(r["centroid_lon"]), 4)],
                "crosstrack_nm": round(float(r["crosstrack_from_mike_route_nm"]), 2),
                "depth_min_m": round(float(r["depth_min_m"]), 1),
                "depth_median_m": round(float(r["depth_median_m"]), 1),
                "depth_p90_m": round(float(r["depth_p90_m"]), 1),
                "depth_max_m": round(float(r["depth_max_m"]), 1),
                "pct_lt_200m": round(float(r["pct_area_under_200m"]), 1),
                "captured_pct": round(float(r["captured_posterior_pct"]), 2),
                "rings": _poly_to_latlon_rings(b.polygon),
            }
        )

    # 5. All 3 Oct 31, 2017 NOAA drifters hourly tracks
    bench_tc = bench_df[bench_df["category"] == "TC48_Oct31_2017_NOAA_Drifter"].set_index("drifter_id")
    drifter_meta = {
        "300234064016400": {"short": "#400", "site_es": "Sixaola (talud)", "site_en": "Sixaola (slope)", "color": "#f2dc69"},
        "300234064016420": {"short": "#420", "site_es": "Puerto Viejo", "site_en": "Puerto Viejo", "color": "#ffa374"},
        "300234064906870": {"short": "#870", "site_es": "Cahuita", "site_en": "Cahuita", "color": "#d58cff"},
    }
    drifters_2017 = []
    for did in TC48_2017_DRIFTER_IDS:
        sub = df1[df1["ID"] == did].sort_values("time")
        t0 = sub["time"].iloc[0]
        elap = (sub["time"] - t0).dt.total_seconds() / 3600.0
        spd_kt = np.hypot(sub["ve"].fillna(0.0), sub["vn"].fillna(0.0)) * MS_TO_KT
        br = bench_tc.loc[did]
        pts = [
            [round(float(h), 1), round(float(la), 4), round(float(lo), 4), round(float(sp), 2)]
            for h, la, lo, sp in zip(elap, sub["latitude"], sub["longitude"], spd_kt)
        ]
        drifters_2017.append(
            {
                "id": did,
                **drifter_meta[did],
                "start_utc": str(br["start_utc"]),
                "pos_125h": [round(float(br["pos_125h_lat"]), 4), round(float(br["pos_125h_lon"]), 4)],
                "dist_125h_pereyra_nm": round(float(br["dist_at_125h_to_pereyra_nm"]), 1),
                "dist_125h_vest_nm": round(float(br["dist_at_125h_to_vest_nm"]), 1),
                "hours_to_80_55W": _clean_val(br["hours_to_reach_80_55W"]),
                "hours_to_80_18W": _clean_val(br["hours_to_reach_80_18W"]),
                "total_hours": round(float(br["total_hours_tracked"]), 1),
                "mean_eastward_kt": round(float(br["mean_eastward_kt"]), 2),
                "points": pts,
            }
        )

    # 6. Representative 1965 backward drift sample plumes (decimated every 6 steps = 3h)
    plumes: Dict[str, List[List[List[float]]]] = {}
    for aid in ("DC_VEST_Nov8", "DC_PEREYRA_Nov8"):
        rec = drift.backward_sample_tracks[aid]
        tracks = []
        for j in range(min(12, rec.shape[1])):
            seg = rec[::6, j, :]
            if not np.allclose(seg[-1], rec[-1, j, :]):
                seg = np.vstack([seg, rec[-1, j, :]])
            tracks.append([[round(float(p[0]), 4), round(float(p[1]), 4)] for p in seg])
        plumes[aid] = tracks

    # 7. SAR recoveries + GMRT depth at each maritime point
    rec_df = pd.read_csv(DATA / "sar_recoveries_1965.csv")
    recoveries = []
    for r in rec_df.itertuples():
        z_g = float(gmrt.sample(r.lat, r.lon))
        if not np.isfinite(z_g):
            z_g = float(etopo.sample(r.lat, r.lon))
        recoveries.append(
            {
                "id": r.id,
                "utc": r.utc,
                "panama_est": r.panama_est,
                "event_type": r.event_type,
                "lat": round(float(r.lat), 5),
                "lon": round(float(r.lon), 5),
                "unit": r.unit,
                "category": r.item_category,
                "items": r.items,
                "tier": r.drift_tier,
                "source": r.source,
                "depth_m": round(-z_g, 0) if z_g < 0 else 0,
            }
        )

    # 8. Natural Earth 10m clipped fallback coastline polygons
    clip_coast = shapely_box(-84.4, 8.35, -79.2, 10.65)
    coast_clip = land_geom.intersection(clip_coast).simplify(0.004, preserve_topology=True)
    coast_rings = _poly_to_latlon_rings(coast_clip)

    # 9. ERA5 Nov 3-9 hourly series over Cahuita-Bocas corridor (stations 1..3)
    rain_hr = era5.precip_mm[1:4, :168].mean(axis=0)
    spd10_kt = np.hypot(era5.u10[1:4, :168].mean(axis=0), era5.v10[1:4, :168].mean(axis=0)) * MS_TO_KT
    _, _, w850_kt, d850_deg = ncep.wind_at(9.75, -82.45, 850.0, 12.0)
    _, _, w700_kt, d700_deg = ncep.wind_at(9.75, -82.45, 700.0, 12.0)
    om500 = ncep.omega_at(9.75, -82.45, 500.0, 12.0)

    # 10. Backward surface drift summary metrics
    surf_m = drift.backward_regime == "surface_debris"
    bwd_lat = drift.backward_origins_lat[surf_m]
    bwd_lon = drift.backward_origins_lon[surf_m]
    bwd_cf = drift.backward_coastal_contact_frac[surf_m]

    all_exp_row = cov_map.loc["ALL_EXP_1_4"]
    s1_row = syn.sensitivity_table.iloc[0]
    rad = semaphore_radar_cutoff()

    bundle = {
        "meta": {
            "total_captured_pct": round(float(all_exp_row["captured_posterior_pct"]), 2),
            "total_missed_pct": round(100.0 - float(all_exp_row["captured_posterior_pct"]), 2),
            "top3_priority_pct": round(float(syn.priority_boxes.iloc[:3]["posterior_mass_pct"].sum()), 2),
            "deep_gt200m_pct": round(float(s1_row["deep_water_gt200m_pct"]), 2),
            "exp_median_depth_m": round(float(all_exp_row["depth_median_m"]), 1),
            "exp_pct_lt200m": round(float(all_exp_row["pct_area_under_200m"]), 1),
            "exp_published_ha": round(float(all_exp_row["published_ha"]), 0),
            "exp_georef_ha": round(float(all_exp_row["georef_polygon_ha"]), 1),
            "decl_howard_deg": round(float(declination_1965(*HOWARD, alt_km=0.0)), 2),
            "decl_limon_deg": round(float(declination_1965(*LIMON, alt_km=0.0)), 2),
            "mike5_offset_nm": round(float(mike_df.iloc[1]["offset_from_flip_nm"]), 2),
            "mike5_offset_km": round(float(mike_df.iloc[1]["offset_from_flip_nm"]) * 1.852, 1),
            "n_flights_mc": int(flight_outcomes["n_flights"].sum()),
            "n_backward_surface": int(surf_m.sum()),
            "bwd_median_lat": round(float(np.median(bwd_lat)), 4),
            "bwd_median_lon": round(float(np.median(bwd_lon)), 4),
            "bwd_iqr_lon": [round(float(np.percentile(bwd_lon, 25)), 2), round(float(np.percentile(bwd_lon, 75)), 2)],
            "bwd_coastal_stall_gt50_pct": round(float((bwd_cf >= 0.5).mean() * 100.0), 2),
            "bwd_coastal_mean_pct": round(float(bwd_cf.mean() * 100.0), 2),
            "overlay_bounds": overlay_bounds,
            "radar_cutoff": {k: round(float(v), 2) for k, v in rad.items()},
        },
        "waypoints": {
            "HOWARD": [round(HOWARD[0], 5), round(HOWARD[1], 5)],
            "TABOGA": [round(TABOGA[0], 5), round(TABOGA[1], 5)],
            "M5_REAL": [round(M5_REAL[0], 5), round(M5_REAL[1], 5)],
            "M5_MYTH": [round(M5_MYTH[0], 5), round(M5_MYTH[1], 5)],
            "LIMON": [round(LIMON[0], 5), round(LIMON[1], 5)],
            "BOCAS": [round(BOCAS[0], 5), round(BOCAS[1], 5)],
            "ESCUDO": [round(ESCUDO[0], 5), round(ESCUDO[1], 5)],
            "SEMAPHORE": [round(SEMAPHORE[0], 5), round(SEMAPHORE[1], 5)],
            "SIXAOLA": [round(SIXAOLA[0], 5), round(SIXAOLA[1], 5)],
            "MATAMA": [round(MATAMA[0], 5), round(MATAMA[1], 5)],
            "CHIRRIPO": [round(CHIRRIPO[0], 5), round(CHIRRIPO[1], 5)],
            "EL_COCO": [round(EL_COCO[0], 5), round(EL_COCO[1], 5)],
            "DEBRIS_A1": [round(DEBRIS_A1[0], 5), round(DEBRIS_A1[1], 5)],
            "DEBRIS_A0": [round(DEBRIS_A0[0], 5), round(DEBRIS_A0[1], 5)],
            "RADAR_110NM": [round(float(rad["lat_110nm"]), 5), round(float(rad["lon_110nm"]), 5)],
        },
        "routes": {
            "mike_real_tbg_m5": [[round(float(la), 4), round(float(lo), 4)] for la, lo in zip(la_r1, lo_r1)],
            "mike_real_m5_limon": [[round(float(la), 4), round(float(lo), 4)] for la, lo in zip(la_r2, lo_r2)],
            "mike_myth": [[round(float(la), 4), round(float(lo), 4)] for la, lo in zip(np.concatenate([la_m1, la_m2[1:]]), np.concatenate([lo_m1, lo_m2[1:]]))],
        },
        "mike5_comparison": _df_records(mike_df),
        "timeline": _df_records(pd.read_csv(DATA / "archive_timeline.csv")),
        "flight_outcomes": _df_records(flight_outcomes),
        "elevation_profile": _elevation_profile_data(etopo),
        "expeditions": exp_list,
        "priority_boxes": _df_records(syn.priority_boxes),
        "sensitivity": [
            {"key": f"S{i + 1}", **row} for i, row in enumerate(_df_records(syn.sensitivity_table))
        ],
        "depth_histogram": _depth_histogram_data(syn),
        "recoveries": recoveries,
        "witnesses": _df_records(pd.read_csv(DATA / "witnesses_1965.csv")),
        "drifter_summary": _df_records(drifter_summary)[0],
        "drifters_2017": drifters_2017,
        "drift_forward": _df_records(drift.forward_validation),
        "backward_plumes": plumes,
        "weather": {
            "stations": _df_records(wx_df),
            "cahuita_bocas_hourly": {
                "hours": [int(i) for i in range(168)],
                "rain_mm_hr": [round(float(x), 2) for x in rain_hr],
                "wind10_kt": [round(float(x), 2) for x in spd10_kt],
            },
            "upper_air_nov3_12z": {
                "w850_kt": round(float(w850_kt), 1),
                "d850_deg": round(float(d850_deg), 0),
                "w700_kt": round(float(w700_kt), 1),
                "d700_deg": round(float(d700_deg), 0),
                "omega500_pa_s": round(float(om500), 3),
            },
        },
        "isobaths": {
            "d200m": _extract_isobath_lines(gmrt, 200.0, simplify_deg=0.0025, min_pts=10),
            "d1000m": _extract_isobath_lines(gmrt, 1000.0, simplify_deg=0.0035, min_pts=10),
        },
        "coastline_fallback": coast_rings,
        "inspector_grid": {
            "nrows": int(len(syn.lats)),
            "ncols": int(len(syn.lons)),
            "lat_min": float(syn.lats[0]),
            "lat_max": float(syn.lats[-1]),
            "lon_min": float(syn.lons[0]),
            "lon_max": float(syn.lons[-1]),
            "dlat": round(dlat, 4),
            "dlon": round(dlon, 4),
            "z_m_i16_b64": base64.b64encode(z_i16.tobytes()).decode("ascii"),
            "s1_u8_b64": base64.b64encode(s1_u8.tobytes()).decode("ascii"),
            "scan_u8_b64": base64.b64encode(scan_u8.tobytes()).decode("ascii"),
        },
    }

    out_json = target / "tc48_web.json"
    out_json.write_text(json.dumps(bundle, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return out_json
