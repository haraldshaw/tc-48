"""WGS-84 geodesy and IGRF-14 geomagnetic declination for November 3, 1965."""

from __future__ import annotations

from datetime import datetime
from typing import Tuple

import numpy as np
import ppigrf
from pyproj import Geod

GEOD = Geod(ellps="WGS84")
NM_TO_M = 1852.0
M_TO_NM = 1.0 / NM_TO_M
KT_TO_MS = 1852.0 / 3600.0
MS_TO_KT = 3600.0 / 1852.0
FT_TO_M = 0.3048
M_TO_FT = 1.0 / FT_TO_M

ACCIDENT_DATE = datetime(1965, 11, 3, 12, 36, 0)


def declination_1965(lat: float | np.ndarray, lon: float | np.ndarray, alt_km: float = 2.0) -> np.ndarray | float:
    """Compute IGRF-14 magnetic declination (degrees East positive) on 1965-11-03.

    Uses ppigrf (IGRF-14 definitive DGRF 1965.0 / 1970.0 interpolation).
    """
    scalar = np.ndim(lat) == 0 and np.ndim(lon) == 0
    lat_a = np.atleast_1d(np.asarray(lat, dtype=float))
    lon_a = np.atleast_1d(np.asarray(lon, dtype=float))
    Be, Bn, _Bu = ppigrf.igrf(lon_a, lat_a, alt_km, ACCIDENT_DATE)
    decl = np.degrees(np.arctan2(np.asarray(Be).ravel(), np.asarray(Bn).ravel()))
    return float(decl[0]) if scalar else decl.reshape(np.broadcast(lat_a, lon_a).shape)


def geodesic_inv(lat1: float, lon1: float, lat2: float, lon2: float) -> Tuple[float, float, float]:
    """Return (fwd_azimuth_deg_true, back_azimuth_deg_true, distance_nm) on WGS-84."""
    az12, az21, dist_m = GEOD.inv(lon1, lat1, lon2, lat2)
    return az12 % 360.0, az21 % 360.0, dist_m * M_TO_NM


def geodesic_fwd(lat: float, lon: float, az_deg_true: float, dist_nm: float) -> Tuple[float, float]:
    """Project forward from (lat, lon) along true azimuth by dist_nm; return (lat2, lon2)."""
    lon2, lat2, _ = GEOD.fwd(lon, lat, az_deg_true, dist_nm * NM_TO_M)
    return float(lat2), float(lon2)


def geodesic_line(lat1: float, lon1: float, lat2: float, lon2: float, n: int = 200) -> Tuple[np.ndarray, np.ndarray]:
    """Sample n points along the WGS-84 geodesic from (lat1, lon1) to (lat2, lon2)."""
    pts = GEOD.npts(lon1, lat1, lon2, lat2, max(n - 2, 1))
    lons = np.array([lon1] + [p[0] for p in pts] + [lon2], dtype=float)
    lats = np.array([lat1] + [p[1] for p in pts] + [lat2], dtype=float)
    return lats, lons


def cross_track_and_along_track_nm(
    lat_a: float,
    lon_a: float,
    lat_b: float,
    lon_b: float,
    lat_p: float,
    lon_p: float,
) -> Tuple[float, float]:
    """Compute signed cross-track (right of track positive) and along-track distance in NM.

    Uses spherical-earth approximation anchored to WGS-84 initial bearing and range
    (accurate to <0.02 NM over 150 NM legs).
    """
    az_ab, _, _ = geodesic_inv(lat_a, lon_a, lat_b, lon_b)
    az_ap, _, d_ap_nm = geodesic_inv(lat_a, lon_a, lat_p, lon_p)
    r_nm = 3440.065  # mean Earth radius in NM
    delta = d_ap_nm / r_nm
    theta = np.radians((az_ap - az_ab + 180.0) % 360.0 - 180.0)
    xt = np.arcsin(np.clip(np.sin(delta) * np.sin(theta), -1.0, 1.0)) * r_nm
    at = np.arccos(np.clip(np.cos(delta) / np.cos(xt / r_nm), -1.0, 1.0)) * r_nm
    if np.cos(theta) < 0:
        at = -at
    return float(xt), float(at)


def radio_horizon_nm(h1_ft: float, h2_ft: float, k_eff: float = 4.0 / 3.0) -> float:
    """Standard VHF/radar line-of-sight horizon in nautical miles with refraction factor k_eff.

    For standard 4/3 Earth refraction, coefficient is ~1.23 NM / sqrt(ft).
    """
    coeff = np.sqrt(2.0 * k_eff * 6371000.0 * FT_TO_M) * M_TO_NM
    return float(coeff * (np.sqrt(max(h1_ft, 0.0)) + np.sqrt(max(h2_ft, 0.0))))
