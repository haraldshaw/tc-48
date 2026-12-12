"""Joint Bayesian Sea vs. Land spatial posterior, sensitivity analysis, and ranked unscanned search boxes."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
from scipy.ndimage import gaussian_filter
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union
from shapely.prepared import prep

from analysis.coverage import ExpeditionBox
from analysis.drift import DriftInversionResult, _is_caribbean
from analysis.geomag import NM_TO_M, geodesic_inv, radio_horizon_nm
from analysis.kinematics import (
    BOCAS,
    DEBRIS_A0,
    DEBRIS_A1,
    FlightSimulationResult,
    LIMON,
    M5_REAL,
    MATAMA,
    lacsa_616_position,
)
from analysis.terrain import ElevationGrid
from analysis.weather import NCEPUpperAir


@dataclass
class BayesianResult:
    lats: np.ndarray  # (ny,)
    lons: np.ndarray  # (nx,)
    z_m: np.ndarray  # (ny, nx) elevation/bathymetry meters
    sea_mask: np.ndarray  # (ny, nx) bool Caribbean ocean
    scanned_mask: np.ndarray  # (ny, nx) bool Fundacion TC-48 2015-2018
    scanned_frac: np.ndarray  # (ny, nx) float 0..1 fractional sonar overlap
    p_flight: np.ndarray  # (ny, nx) normalized
    p_drift: np.ndarray  # (ny, nx) normalized on sea
    p_radio: np.ndarray  # (ny, nx) soft VHF/Protti likelihood
    posterior_sea_baseline: np.ndarray  # (ny, nx) joint Sea posterior (sums to 1)
    posterior_land_only: np.ndarray  # (ny, nx) Land-only sensitivity posterior (sums to 1)
    lacsa_1305: Tuple[float, float, float]
    priority_boxes: pd.DataFrame
    sensitivity_table: pd.DataFrame
    scenario_grids: Dict[str, np.ndarray] = field(default_factory=dict)


def _kde_2d(
    pts_lat: np.ndarray,
    pts_lon: np.ndarray,
    grid_lats: np.ndarray,
    grid_lons: np.ndarray,
    sigma_cells: float = 2.5,
    weights: np.ndarray | None = None,
) -> np.ndarray:
    dlat = float(grid_lats[1] - grid_lats[0])
    dlon = float(grid_lons[1] - grid_lons[0])
    lat_edges = np.concatenate([[grid_lats[0] - 0.5 * dlat], grid_lats + 0.5 * dlat])
    lon_edges = np.concatenate([[grid_lons[0] - 0.5 * dlon], grid_lons + 0.5 * dlon])
    h, _, _ = np.histogram2d(pts_lat, pts_lon, bins=[lat_edges, lon_edges], weights=weights)
    sm = gaussian_filter(h.astype(float), sigma=sigma_cells, mode="constant")
    s = float(sm.sum())
    return sm / s if s > 0 else sm


def build_bayesian_synthesis(
    flight: FlightSimulationResult,
    drift: DriftInversionResult,
    boxes: List[ExpeditionBox],
    etopo: ElevationGrid,
    gmrt: ElevationGrid,
    ncep: NCEPUpperAir,
) -> BayesianResult:
    """Fuse C-54G aerodynamics, VHF/radar horizons, 1965 Lagrangian drift, and sonar coverage."""
    lats = np.round(np.linspace(8.70, 10.30, 81), 4)  # 81 rows (~2.22 km)
    lons = np.round(np.linspace(-83.60, -80.40, 161), 4)  # 161 cols (~2.19 km)
    glon, glat = np.meshgrid(lons, lats)

    # Sample ETOPO 2022 across full domain (refined by GMRT where available)
    z_m = np.asarray(etopo.sample(glat, glon), dtype=float)
    z_gmrt = np.asarray(gmrt.sample(glat, glon), dtype=float)
    z_m = np.where(np.isfinite(z_gmrt), z_gmrt, z_m)

    carib = _is_caribbean(glat, glon)
    sea_mask = (z_m < 0.0) & carib
    land_mask = (z_m >= 0.0) & (glon <= -81.0) & (glat >= 8.9)

    # Rasterize Fundacion TC-48 scanned union with 3x3 sub-cell fractional area overlap
    # (matches coverage.py exactly so sonar_coverage_audit.csv and model_sensitivity.csv agree to 0.01%!)
    union_poly = unary_union([b.polygon for b in boxes])
    pp_scan = prep(union_poly)
    scanned_frac = np.zeros_like(sea_mask, dtype=float)
    minx, miny, maxx, maxy = union_poly.bounds
    dlat_g = float(lats[1] - lats[0])
    dlon_g = float(lons[1] - lons[0])
    offs = (-1.0 / 3.0, 0.0, 1.0 / 3.0)
    cy, cx = np.where((glat >= miny - dlat_g) & (glat <= maxy + dlat_g) & (glon >= minx - dlon_g) & (glon <= maxx + dlon_g))
    for yi, xi in zip(cy, cx):
        la0, lo0 = float(lats[yi]), float(lons[xi])
        hits = 0
        for oy in offs:
            for ox in offs:
                if pp_scan.contains(Point(lo0 + ox * dlon_g, la0 + oy * dlat_g)):
                    hits += 1
        if hits > 0:
            scanned_frac[yi, xi] = hits / 9.0
    scanned_mask = scanned_frac >= 0.5

    # 1. LACSA 616 position at 13:05Z (35 min after 12:30Z El Coco departure)
    lacsa_1305 = lacsa_616_position(35.0, ncep, route_mode="via_bluefields", tas_kt=155.0)
    # Compute distance (NM) from LACSA 616 at 13:05Z to every grid point
    d_lacsa_nm = np.hypot(
        (glat - lacsa_1305[0]) * 60.0,
        (glon - lacsa_1305[1]) * 60.0 * np.cos(np.radians(0.5 * (glat + lacsa_1305[0]))),
    )
    # 4/3 Earth VHF horizon for LACSA @ 9,500 ft + TC-48 @ 1,500 ft = 167 NM; Protti stated <=100 statute mi (~87 NM)
    # Use smooth logistic attenuation reflecting realistic VHF fringe reception between 85 and 165 NM
    vhf_prob = 1.0 / (1.0 + np.exp((d_lacsa_nm - 145.0) / 18.0))
    # Distance to Bocas del Toro / Mike Route corridor ("a un lado de Bocas del Toro" + 13:05Z->13:20Z ETA)
    d_bocas_nm = np.hypot((glat - BOCAS[0]) * 60.0, (glon - BOCAS[1]) * 60.0 * np.cos(np.radians(9.4)))
    bocas_like = 0.25 + 0.75 * np.exp(-0.5 * (d_bocas_nm / 45.0) ** 2)
    p_radio = vhf_prob * bocas_like

    # 2. Flight likelihood layers per branch (excluding planes that landed safely at Limon!)
    lost = flight.impact_mode != 2
    b0 = lost & (flight.branch_id == 0)  # Early Albrook (12:36-12:55Z)
    b1 = lost & (flight.branch_id == 1)  # 2-engine forced descent (Protti + B.S.55)
    b2 = lost & (flight.branch_id == 2)  # 3-engine extended flight

    k_b0 = _kde_2d(flight.end_lat[b0], flight.end_lon[b0], lats, lons, sigma_cells=3.0)
    k_b1 = _kde_2d(flight.end_lat[b1], flight.end_lon[b1], lats, lons, sigma_cells=3.0)
    k_b2 = _kde_2d(flight.end_lat[b2], flight.end_lon[b2], lats, lons, sigma_cells=3.0)

    # Baseline aerodynamic mixture: 20% Early Albrook, 55% 2-Engine Forced Descent (best explains "volando bajo" + missing B.S.55), 25% 3-Engine
    p_flight = 0.20 * k_b0 + 0.55 * k_b1 + 0.25 * k_b2
    p_flight /= p_flight.sum()

    # 3. 1965 Lagrangian reverse-drift likelihood (surface debris regime vs drogued control)
    surf_m = drift.backward_regime == "surface_debris"
    drog_m = drift.backward_regime == "drogued_10m"
    # Weight USS Dodge County primary deck-log anchors 2x vs secondary JT Report arcminute anchors
    surf_w = np.where(
        np.isin(drift.backward_anchor_id[surf_m], ["DC_VEST_Nov8", "DC_PEREYRA_Nov8"]),
        2.0,
        1.0,
    )
    k_drift_surf = _kde_2d(
        drift.backward_origins_lat[surf_m],
        drift.backward_origins_lon[surf_m],
        lats,
        lons,
        sigma_cells=3.5,
        weights=surf_w,
    )
    k_drift_surf *= sea_mask
    k_drift_surf /= max(float(k_drift_surf.sum()), 1e-12)

    k_drift_drog = _kde_2d(
        drift.backward_origins_lat[drog_m],
        drift.backward_origins_lon[drog_m],
        lats,
        lons,
        sigma_cells=3.5,
    )
    k_drift_drog *= sea_mask
    k_drift_drog /= max(float(k_drift_drog.sum()), 1e-12)

    # Small upstream Nov 7 airborne debris evidence boost around A1 (09°45'N 82°20'W) & A0 (09°31'N 81°50'W)
    d_a1 = np.hypot((glat - DEBRIS_A1[0]) * 60.0, (glon - DEBRIS_A1[1]) * 60.0 * np.cos(np.radians(9.75)))
    d_a0 = np.hypot((glat - DEBRIS_A0[0]) * 60.0, (glon - DEBRIS_A0[1]) * 60.0 * np.cos(np.radians(9.52)))
    upstream_sighting_boost = 0.55 + 0.45 * np.maximum(
        np.exp(-0.5 * (d_a1 / 18.0) ** 2),
        np.exp(-0.5 * (d_a0 / 18.0) ** 2),
    )

    # 4. Joint Sea Posterior (Baseline): Flight x Drift(1965 surface debris) x Radio x Upstream Sightings x SeaMask
    # Add gentle floor (3% of max) on drift so no single current-model assumption zeroes out physically reachable zones
    def _combine_sea(fl_grid: np.ndarray, dr_grid: np.ndarray, use_radio: bool = True, use_sightings: bool = True) -> np.ndarray:
        dr_soft = dr_grid + 0.03 * float(dr_grid.max())
        post = fl_grid * dr_soft * sea_mask
        if use_radio:
            post = post * (0.25 + 0.75 * p_radio)
        if use_sightings:
            post = post * upstream_sighting_boost
        s = float(post.sum())
        return post / s if s > 0 else post

    posterior_sea = _combine_sea(p_flight, k_drift_surf, use_radio=True, use_sightings=True)

    # 5. Land-Only Sensitivity Posterior (explicitly setting P(sea recoveries authentic) = 0!)
    # Combines land-impacting C-54G aerodynamics + early/coastal & inland witness corridor
    post_land = p_flight * land_mask
    # Weight gently by proximity to the Valle La Estrella / Sixaola / Fila Matama corridor (without hiding terrain blocks!)
    d_matama = np.hypot((glat - MATAMA[0]) * 60.0, (glon - MATAMA[1]) * 60.0 * np.cos(np.radians(9.7)))
    d_sixaola = np.hypot((glat - 9.57) * 60.0, (glon - (-82.65)) * 60.0 * np.cos(np.radians(9.6)))
    wit_land = 0.35 + 0.65 * np.maximum(np.exp(-0.5 * (d_matama / 25.0) ** 2), np.exp(-0.5 * (d_sixaola / 22.0) ** 2))
    post_land = post_land * wit_land
    if post_land.sum() > 0:
        post_land /= post_land.sum()

    # 6. Define & score operational UNSCANNED Priority Search Boxes (excluding Exp 1-4 pixels!)
    # Cell area in km²: dlat(0.02 deg)=2.224 km, dlon(0.02 deg)*cos(lat)=2.193 km -> ~4.877 km²
    cell_area_km2 = (0.02 * 111.195) * (0.02 * 111.195 * np.cos(np.radians(glat)))
    unscanned_frac = np.where(sea_mask, 1.0 - scanned_frac, 0.0)

    # Mutually disjoint longitude bands covering the entire unscanned Caribbean corridor from Limon to M-5!
    # Strict half-open west/east boundaries guarantee zero cell overlap across priority boxes.
    box_specs = [
        (
            "P1_Deep_MikeRoute_Sixaola_Bocas",
            "Corridor P1: Unscanned Mike Route Slope & Basin (Off Sixaola–Bocas / A1)",
            9.48,
            9.96,
            -82.60,
            -82.06,
            "Deep-tow SSS / 2,000 m AUV (HUGIN / REMUS 6000)",
        ),
        (
            "P2_Nearshore_Slope_Limon_PtoViejo",
            "Corridor P2: Unscanned Slope & Gap (Off Limón–Cahuita–Puerto Viejo–Manzanillo)",
            9.60,
            10.04,
            -83.00,
            -82.60,
            "Mid-depth AUV (200–1,400 m) + Shallow Gap SSS (<200 m)",
        ),
        (
            "P3_Deep_MikeRoute_Bocas_Escudo",
            "Corridor P3: Unscanned Mike Route Mid-Corridor (Bocas–Escudo / A0)",
            9.24,
            9.74,
            -82.06,
            -81.50,
            "Deep-tow SSS / 2,500 m AUV",
        ),
        (
            "P4_Mike5_Radar_Cutoff_Basin",
            "Corridor P4: Radar-Loss & Real M-5 Basin (110 NM TBG / Escudo–M-5)",
            9.02,
            9.52,
            -81.50,
            -80.94,
            "Deep-tow SSS / 2,500 m AUV",
        ),
    ]
    p_rows = []
    for bid, blabel, la1, la2, lo1, lo2, asset in box_specs:
        in_rect = (glat >= la1) & (glat < la2) & (glon >= lo1) & (glon < lo2)
        u_wt = np.where(in_rect, unscanned_frac, 0.0)
        in_box = u_wt > 0.0
        prob_pct = 100.0 * float(np.sum(posterior_sea * u_wt))
        area_km2 = float(np.sum(cell_area_km2 * u_wt))
        depths = -z_m[in_box]
        depths = depths[np.isfinite(depths) & (depths > 0)]
        # Peak probability point inside unscanned part of box
        sub_p = np.where(in_box & (u_wt >= 0.5), posterior_sea, -1.0)
        py, px = np.unravel_index(int(np.argmax(sub_p)), sub_p.shape)
        p_rows.append(
            {
                "box_id": bid,
                "label": blabel,
                "lat_min": la1,
                "lat_max": la2,
                "lon_min": lo1,
                "lon_max": lo2,
                "peak_lat": float(lats[py]),
                "peak_lon": float(lons[px]),
                "unscanned_area_km2": area_km2,
                "unscanned_area_ha": area_km2 * 100.0,
                "depth_min_m": float(np.min(depths)) if depths.size else np.nan,
                "depth_median_m": float(np.median(depths)) if depths.size else np.nan,
                "depth_p90_m": float(np.percentile(depths, 90)) if depths.size else np.nan,
                "depth_max_m": float(np.max(depths)) if depths.size else np.nan,
                "pct_over_200m_depth": 100.0 * float(np.mean(depths > 200.0)) if depths.size else np.nan,
                "posterior_mass_pct": prob_pct,
                "prob_density_pct_per_100km2": 100.0 * prob_pct / max(area_km2, 1.0),
                "required_asset_class": asset,
            }
        )
    priority_df = pd.DataFrame(p_rows).sort_values("posterior_mass_pct", ascending=False).reset_index(drop=True)

    # 7. Comprehensive Model Sensitivity Table (radical transparency across ALL archival tensions!)
    def _stats_for(name: str, post_grid: np.ndarray, is_land_only: bool = False) -> dict:
        w = post_grid / max(float(post_grid.sum()), 1e-12)
        c_lat = float(np.sum(w * glat))
        c_lon = float(np.sum(w * glon))
        med_d = float(-np.sum(w * np.where(z_m < 0, z_m, 0.0))) if not is_land_only else float(np.sum(w * np.maximum(z_m, 0.0)))
        sea_pct = 100.0 * float(w[sea_mask].sum())
        land_pct = 100.0 * float(w[land_mask].sum())
        scan_pct = 100.0 * float(np.sum(w * scanned_frac))
        over_200_pct = 100.0 * float(w[sea_mask & (z_m < -200.0)].sum())
        _, _, dist_lim = geodesic_inv(c_lat, c_lon, *LIMON)
        _, _, dist_m5 = geodesic_inv(c_lat, c_lon, *M5_REAL)
        return {
            "scenario": name,
            "centroid_lat": c_lat,
            "centroid_lon": c_lon,
            "dist_from_limon_nm": dist_lim,
            "dist_from_real_m5_nm": dist_m5,
            "mean_depth_or_elev_m": med_d,
            "sea_mass_pct": sea_pct,
            "land_mass_pct": land_pct,
            "captured_by_2015_2018_sonar_pct": scan_pct,
            "missed_by_2015_2018_sonar_pct": 100.0 - scan_pct,
            "deep_water_gt200m_pct": over_200_pct,
        }

    # Unconstrained aerodynamic sea vs land split per branch (both all-flight and lost-flight shares)
    all_b0 = flight.branch_id == 0
    all_b1 = flight.branch_id == 1
    all_b2 = flight.branch_id == 2
    raw_b0_sea = 100.0 * float((flight.impact_mode[all_b0] == 0).mean())
    raw_b1_sea = 100.0 * float((flight.impact_mode[all_b1] == 0).mean())
    raw_b2_sea = 100.0 * float((flight.impact_mode[all_b2] == 0).mean())
    lost_b0_sea = 100.0 * float((flight.impact_mode[b0] == 0).mean())
    lost_b1_sea = 100.0 * float((flight.impact_mode[b1] == 0).mean())
    lost_b2_sea = 100.0 * float((flight.impact_mode[b2] == 0).mean())

    grid_s2 = _combine_sea(k_b1, k_drift_surf, True, True)
    grid_s3 = _combine_sea(k_b2, k_drift_surf, True, True)
    grid_s4 = _combine_sea(k_b0, k_drift_surf, False, False)
    grid_s5 = _combine_sea(p_flight, k_drift_drog, True, True)

    sens_rows = [
        _stats_for("S1_Baseline_Joint (20% Early + 55% 2-Eng + 25% 3-Eng + 1965 Drift + Radio)", posterior_sea),
        _stats_for("S2_TwoEngine_Protti_Only (1965 MaeWest Drift + Radio)", grid_s2),
        _stats_for("S3_ThreeEngine_Protti_Only (1965 MaeWest Drift + Radio)", grid_s3),
        _stats_for("S4_Early_Albrook_RadarLoss (1965 Drift, No 13:05Z Radio)", grid_s4),
        _stats_for("S5_Drogued_10m_Drift_Control (No Windage, Baseline Flight)", grid_s5),
        _stats_for("S6_Aerodynamics_Only_No_Drift_Prior (Sea+Land Unconditioned)", p_flight),
        _stats_for("S7_Land_Only_Sensitivity (Assuming 0% Sea-Recovery Authenticity)", post_land, is_land_only=True),
    ]
    sens_df = pd.DataFrame(sens_rows)
    sens_df.loc[sens_df["scenario"].str.startswith("S2"), "notes"] = (
        f"All-flight sea impact: {raw_b1_sea:.2f}% (excl. Limón arrivals: {lost_b1_sea:.1f}%)"
    )
    sens_df.loc[sens_df["scenario"].str.startswith("S3"), "notes"] = (
        f"All-flight sea impact: {raw_b2_sea:.2f}% (excl. Limón arrivals: {lost_b2_sea:.1f}%)"
    )
    sens_df.loc[sens_df["scenario"].str.startswith("S4"), "notes"] = (
        f"All-flight sea impact: {raw_b0_sea:.2f}% (excl. Limón arrivals: {lost_b0_sea:.1f}%)"
    )
    sens_df["notes"] = sens_df["notes"].fillna("")

    return BayesianResult(
        lats=lats,
        lons=lons,
        z_m=z_m,
        sea_mask=sea_mask,
        scanned_mask=scanned_mask,
        scanned_frac=scanned_frac,
        p_flight=p_flight,
        p_drift=k_drift_surf,
        p_radio=p_radio,
        posterior_sea_baseline=posterior_sea,
        posterior_land_only=post_land,
        lacsa_1305=lacsa_1305,
        priority_boxes=priority_df,
        sensitivity_table=sens_df,
        scenario_grids={
            "S1": posterior_sea,
            "S2": grid_s2,
            "S3": grid_s3,
            "S4": grid_s4,
            "S5": grid_s5,
            "S6": p_flight,
            "S7": post_land,
        },
    )
