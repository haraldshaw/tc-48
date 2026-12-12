"""Bathymetric, track-offset, and posterior-coverage gap audit of Fundacion TC-48 (2015-2018) & NOAA NCEI sonar."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
from pyproj import Geod
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union
from shapely.prepared import prep

from analysis.fetch import DATA
from analysis.geomag import cross_track_and_along_track_nm
from analysis.kinematics import LIMON, M5_REAL
from analysis.terrain import ElevationGrid, load_ncei_multibeam

GEOD = Geod(ellps="WGS84")


@dataclass
class ExpeditionBox:
    exp_id: str
    label: str
    year: int
    color: str
    hypothesis: str
    published_ha: float
    measured_ha: float
    polygon: Polygon  # lon, lat WGS84


def load_expedition_boxes() -> Tuple[List[ExpeditionBox], Dict[str, dict]]:
    """Load 16-GCP calibrated (113.2 m RMS) Fundacion TC-48 sonar polygons and track lines."""
    raw = json.loads((DATA / "expedition_polygons.json").read_text(encoding="utf-8"))
    exps = raw["expeditions"]
    boxes: List[ExpeditionBox] = []

    # Expedition 1 has two adjoining sub-boxes (1A NW, 1B SE)
    e1 = exps["expedition_1"]
    p1a = Polygon(e1["sub_polygons"][0]["vertices_wgs84_lonlat"])
    p1b = Polygon(e1["sub_polygons"][1]["vertices_wgs84_lonlat"])
    boxes.append(
        ExpeditionBox(
            exp_id="Exp1",
            label="Exp. 1 (2015 — Cahuita)",
            year=2015,
            color="#e040fb",
            hypothesis=e1["hypothesis"],
            published_ha=float(e1["published_area_ha"]),
            measured_ha=float(e1["measured_total_area_homography_ha"]),
            polygon=unary_union([p1a, p1b]),
        )
    )

    for key, eid, lbl, col in [
        ("expedition_2", "Exp2", "Exp. 2 (2016 — Sixaola)", "#ffd740"),
        ("expedition_3", "Exp3", "Exp. 3 (2017 — Changuinola–Bocas)", "#ff9100"),
        ("expedition_4", "Exp4", "Exp. 4 (2018 — Limón–Cahuita)", "#ff5252"),
    ]:
        e = exps[key]
        poly = Polygon(e["polygon"]["vertices_wgs84_lonlat"])
        boxes.append(
            ExpeditionBox(
                exp_id=eid,
                label=lbl,
                year=int(e["year"]),
                color=col,
                hypothesis=e["hypothesis"],
                published_ha=float(e["published_area_ha"]),
                measured_ha=float(e["polygon"]["area_wgs84_homography_ha"]),
                polygon=poly,
            )
        )

    return boxes, raw.get("track_lines_from_MRLM", {})


def polygon_depth_stats(poly: Polygon, gmrt: ElevationGrid) -> Dict[str, float]:
    """Sample GMRT GridServer (~245 m) depths strictly inside a WGS84 polygon."""
    minx, miny, maxx, maxy = poly.bounds
    la_mask = (gmrt.lats >= miny) & (gmrt.lats <= maxy)
    lo_mask = (gmrt.lons >= minx) & (gmrt.lons <= maxx)
    sub_lats = gmrt.lats[la_mask]
    sub_lons = gmrt.lons[lo_mask]
    sub_z = gmrt.z[np.ix_(la_mask, lo_mask)]

    pp = prep(poly)
    depths = []
    for yi, la in enumerate(sub_lats):
        for xi, lo in enumerate(sub_lons):
            if pp.contains(Point(float(lo), float(la))):
                zv = float(sub_z[yi, xi])
                if np.isfinite(zv) and zv < 0.0:
                    depths.append(-zv)
    arr = np.asarray(depths, dtype=float)
    if arr.size == 0:
        return {"n_cells": 0, "min_m": np.nan, "median_m": np.nan, "p90_m": np.nan, "p95_m": np.nan, "max_m": np.nan, "pct_lt_200m": np.nan}
    return {
        "n_cells": int(arr.size),
        "min_m": float(np.min(arr)),
        "median_m": float(np.median(arr)),
        "p90_m": float(np.percentile(arr, 90)),
        "p95_m": float(np.percentile(arr, 95)),
        "max_m": float(np.max(arr)),
        "pct_lt_200m": 100.0 * float(np.mean(arr <= 200.0)),
    }


def audit_sonar_coverage(
    boxes: List[ExpeditionBox],
    gmrt: ElevationGrid,
    grid_lats: np.ndarray,
    grid_lons: np.ndarray,
    posterior_sea: np.ndarray,
) -> pd.DataFrame:
    """Compute bathymetry, Mike-Route offset, and captured posterior probability for Expeditions 1-4."""
    rows = []
    # Precompute pixel-in-union mask for combined total
    glon, glat = np.meshgrid(grid_lons, grid_lats)
    total_post = float(np.sum(posterior_sea))
    dlat = float(grid_lats[1] - grid_lats[0])
    dlon = float(grid_lons[1] - grid_lons[0])
    offs = (-1.0 / 3.0, 0.0, 1.0 / 3.0)

    def _capture_for_poly(poly) -> float:
        if poly is None or poly.is_empty:
            return 0.0
        pp = prep(poly)
        minx, miny, maxx, maxy = poly.bounds
        lat_i = np.where((grid_lats >= miny - dlat) & (grid_lats <= maxy + dlat))[0]
        lon_i = np.where((grid_lons >= minx - dlon) & (grid_lons <= maxx + dlon))[0]
        cap_val = 0.0
        for yi in lat_i:
            for xi in lon_i:
                la0, lo0 = float(grid_lats[yi]), float(grid_lons[xi])
                hits = 0
                for oy in offs:
                    for ox in offs:
                        if pp.contains(Point(lo0 + ox * dlon, la0 + oy * dlat)):
                            hits += 1
                if hits > 0:
                    cap_val += float(posterior_sea[yi, xi]) * (hits / 9.0)
        return 100.0 * cap_val / max(total_post, 1e-12)

    for b in boxes:
        dstat = polygon_depth_stats(b.polygon, gmrt)
        cen = b.polygon.centroid
        xt_nm, at_nm = cross_track_and_along_track_nm(*M5_REAL, *LIMON, cen.y, cen.x)
        cap_pct = _capture_for_poly(b.polygon)

        rows.append(
            {
                "expedition": b.exp_id,
                "label": b.label,
                "year": b.year,
                "published_ha": b.published_ha,
                "georef_polygon_ha": b.measured_ha,
                "centroid_lat": float(cen.y),
                "centroid_lon": float(cen.x),
                "crosstrack_from_mike_route_nm": xt_nm,
                "alongtrack_from_m5_nm": at_nm,
                "depth_min_m": dstat["min_m"],
                "depth_median_m": dstat["median_m"],
                "depth_p90_m": dstat["p90_m"],
                "depth_max_m": dstat["max_m"],
                "pct_area_under_200m": dstat["pct_lt_200m"],
                "captured_posterior_pct": cap_pct,
            }
        )

    # Combined union of all expeditions (integrated directly on union_poly to prevent overlap double-counting)
    if boxes:
        union_poly = unary_union([b.polygon for b in boxes])
        u_stat = polygon_depth_stats(union_poly, gmrt)
        total_cap = _capture_for_poly(union_poly)
        rows.append(
            {
                "expedition": "ALL_EXP_1_4",
                "label": "Total Fundación TC-48 (2015–2018)",
                "year": 2018,
                "published_ha": sum(b.published_ha for b in boxes),
                "georef_polygon_ha": sum(b.measured_ha for b in boxes),
                "centroid_lat": float(union_poly.centroid.y),
                "centroid_lon": float(union_poly.centroid.x),
                "crosstrack_from_mike_route_nm": np.nan,
                "alongtrack_from_m5_nm": np.nan,
                "depth_min_m": u_stat["min_m"],
                "depth_median_m": u_stat["median_m"],
                "depth_p90_m": u_stat["p90_m"],
                "depth_max_m": u_stat["max_m"],
                "pct_area_under_200m": u_stat["pct_lt_200m"],
                "captured_posterior_pct": total_cap,
            }
        )

    # Also summarize NOAA NCEI multibeam surveys clipped strictly to our SW Caribbean study box
    from shapely.geometry import box as shapely_box

    study_clip = shapely_box(-83.5, 8.7, -79.5, 10.5)
    mb = load_ncei_multibeam()
    for feat in mb:
        p = feat["properties"]
        g_clip = feat["geometry"].intersection(study_clip)
        if g_clip.is_empty:
            continue
        cen = g_clip.centroid
        # Skip Pacific-only clipped transits
        if cen.y < 9.10 and cen.x > -80.2:
            continue
        rows.append(
            {
                "expedition": f"NCEI_{p.get('SURVEY_ID', 'UNK')}",
                "label": f"NOAA NCEI Multibeam {p.get('SURVEY_ID')} ({p.get('PLATFORM')})",
                "year": int(p.get("SURVEY_YEAR") or 0),
                "published_ha": np.nan,
                "georef_polygon_ha": np.nan,
                "centroid_lat": float(cen.y),
                "centroid_lon": float(cen.x),
                "crosstrack_from_mike_route_nm": cross_track_and_along_track_nm(*M5_REAL, *LIMON, cen.y, cen.x)[0],
                "alongtrack_from_m5_nm": cross_track_and_along_track_nm(*M5_REAL, *LIMON, cen.y, cen.x)[1],
                "depth_min_m": np.nan,
                "depth_median_m": np.nan,
                "depth_p90_m": np.nan,
                "depth_max_m": np.nan,
                "pct_area_under_200m": np.nan,
                "captured_posterior_pct": 0.0,  # Hull-mounted deep multibeam ~25-60m footprint cannot detect C-54 wreckage
            }
        )

    return pd.DataFrame(rows)
