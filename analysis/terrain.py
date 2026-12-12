"""Bathymetry (GMRT GridServer & ETOPO 2022 15s), land polygons, and NOAA NCEI multibeam tracks."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import List, Tuple

import numpy as np
from PIL import Image
from scipy.interpolate import RegularGridInterpolator
from scipy.io import netcdf_file
from shapely.geometry import box, shape
from shapely.ops import unary_union
from shapely.prepared import prep

from analysis.fetch import CACHE
from analysis.geomag import geodesic_inv, geodesic_line


@dataclass
class ElevationGrid:
    """Regular lat/lon relief grid (meters; negative = ocean depth, positive = land elevation)."""

    lats: np.ndarray  # ascending (ny,)
    lons: np.ndarray  # ascending (nx,)
    z: np.ndarray  # (ny, nx) float32 meters
    _interp: RegularGridInterpolator

    @classmethod
    def from_arrays(cls, lats: np.ndarray, lons: np.ndarray, z: np.ndarray) -> "ElevationGrid":
        if lats[0] > lats[-1]:
            lats = lats[::-1].copy()
            z = z[::-1, :].copy()
        if lons[0] > lons[-1]:
            lons = lons[::-1].copy()
            z = z[:, ::-1].copy()
        interp = RegularGridInterpolator(
            (lats, lons),
            z.astype(np.float64),
            method="linear",
            bounds_error=False,
            fill_value=np.nan,
        )
        return cls(lats=lats, lons=lons, z=z.astype(np.float32), _interp=interp)

    def sample(self, lat: np.ndarray | float, lon: np.ndarray | float) -> np.ndarray | float:
        scalar = np.ndim(lat) == 0 and np.ndim(lon) == 0
        lat_a, lon_a = np.broadcast_arrays(np.asarray(lat, dtype=float), np.asarray(lon, dtype=float))
        pts = np.column_stack([lat_a.ravel(), lon_a.ravel()])
        vals = self._interp(pts).reshape(lat_a.shape)
        return float(vals) if scalar else vals

    def profile(
        self, lat1: float, lon1: float, lat2: float, lon2: float, n: int = 400
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """Return (dist_nm, lats, lons, elev_m) along the WGS-84 geodesic."""
        _, _, total_nm = geodesic_inv(lat1, lon1, lat2, lon2)
        lats, lons = geodesic_line(lat1, lon1, lat2, lon2, n=n)
        dist_nm = np.linspace(0.0, total_nm, len(lats))
        elev = np.asarray(self.sample(lats, lons), dtype=float)
        return dist_nm, lats, lons, elev


def load_etopo() -> ElevationGrid:
    """Load OceanWatch ETOPO 2022 15-arcsec (~464 m) NetCDF3 Classic grid."""
    with netcdf_file(str(CACHE / "etopo2022_15s.nc"), "r", mmap=False) as nc:
        lat = np.asarray(nc.variables["latitude"][:], dtype=np.float64).copy()
        lon = np.asarray(nc.variables["longitude"][:], dtype=np.float64).copy()
        if lon.max() > 180.0:
            lon = lon - 360.0
        z = np.asarray(nc.variables["z"][:], dtype=np.float32).copy()
    return ElevationGrid.from_arrays(lat, lon, z)


def load_gmrt() -> ElevationGrid:
    """Load Lamont-Doherty GMRT GridServer (~245 m) float32 GeoTIFF using Pillow (zero GDAL)."""
    Image.MAX_IMAGE_PIXELS = None
    with Image.open(CACHE / "gmrt_tc48_med.tif") as im:
        z = np.asarray(im, dtype=np.float32)
        scale = im.tag_v2[33550]  # ModelPixelScaleTag (dx, dy, dz)
        tie = im.tag_v2[33922]  # ModelTiepointTag (i, j, k, x0, y0, z0)
    dx, dy = float(scale[0]), float(scale[1])
    x0, y0 = float(tie[3]), float(tie[4])
    ny, nx = z.shape
    lons = x0 + (np.arange(nx) + 0.5) * dx
    lats = y0 - (np.arange(ny) + 0.5) * dy
    return ElevationGrid.from_arrays(lats, lons, z)


def load_land_geometry(bbox: Tuple[float, float, float, float] = (-85.0, 7.5, -78.5, 12.5)):
    """Load Natural Earth 10m land polygons clipped to SW Caribbean / Central America."""
    clip = box(*bbox)
    gj = json.loads((CACHE / "ne_10m_land.geojson").read_text(encoding="utf-8"))
    geoms = []
    for feat in gj["features"]:
        g = shape(feat["geometry"])
        if g.intersects(clip):
            inter = g.intersection(clip)
            if not inter.is_empty:
                geoms.append(inter)
    merged = unary_union(geoms)
    return merged, prep(merged)


def load_ncei_multibeam() -> List[dict]:
    """Load NOAA NCEI multibeam sonar trackline features intersecting the SW Caribbean."""
    gj = json.loads((CACHE / "ncei_multibeam_sw_carib.geojson").read_text(encoding="utf-8"))
    out = []
    for feat in gj.get("features", []):
        props = feat.get("properties", {})
        geom = shape(feat["geometry"])
        out.append({"properties": props, "geometry": geom})
    return out
