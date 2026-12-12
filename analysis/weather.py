"""Real November 3-10, 1965 meteorological forcing from Open-Meteo ERA5 & NOAA NCEP/NCAR R1."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Dict, Tuple

import numpy as np
import pandas as pd

from analysis.fetch import CACHE, ERA5_GRID_POINTS
from analysis.geomag import MS_TO_KT


@dataclass
class ERA5Field:
    """Spatially varying hourly surface & 100 m wind/storm field for 1965-11-03..10 UTC."""

    names: Tuple[str, ...]
    lats: np.ndarray  # (P,)
    lons: np.ndarray  # (P,)
    hours: np.ndarray  # (T,) hours since 1965-11-03 00:00Z
    u10: np.ndarray  # (P, T) eastward wind m/s (blowing TOWARD east)
    v10: np.ndarray  # (P, T) northward wind m/s (blowing TOWARD north)
    u100: np.ndarray  # (P, T)
    v100: np.ndarray  # (P, T)
    precip_mm: np.ndarray  # (P, T)
    cloud_pct: np.ndarray  # (P, T)
    msl_hpa: np.ndarray  # (P, T)
    gust10_ms: np.ndarray  # (P, T)

    def wind10_uv(self, lat: np.ndarray, lon: np.ndarray, hour_utc: float) -> Tuple[np.ndarray, np.ndarray]:
        """Inverse-distance-weighted spatial + linear temporal interpolation of 10 m wind (m/s)."""
        lat_a = np.asarray(lat, dtype=float)
        lon_a = np.asarray(lon, dtype=float)
        h = float(np.clip(hour_utc, self.hours[0], self.hours[-1]))
        idx = int(np.searchsorted(self.hours, h, side="right")) - 1
        idx = int(np.clip(idx, 0, len(self.hours) - 2))
        frac = (h - self.hours[idx]) / (self.hours[idx + 1] - self.hours[idx])
        u_t = (1.0 - frac) * self.u10[:, idx] + frac * self.u10[:, idx + 1]
        v_t = (1.0 - frac) * self.v10[:, idx] + frac * self.v10[:, idx + 1]

        # Vectorized IDW (power=2) in degrees
        dlat = lat_a[..., None] - self.lats[None, ...]
        dlon = (lon_a[..., None] - self.lons[None, ...]) * np.cos(np.radians(9.5))
        d2 = dlat * dlat + dlon * dlon + 1e-6
        w = 1.0 / d2
        w /= w.sum(axis=-1, keepdims=True)
        return np.sum(w * u_t, axis=-1), np.sum(w * v_t, axis=-1)


@dataclass
class NCEPUpperAir:
    """6-hourly NCEP/NCAR Reanalysis 1 upper-air wind & vertical velocity (1965-11-03..10)."""

    hours: np.ndarray  # (T,) hours since 1965-11-03 00:00Z
    levels_hpa: np.ndarray  # (L,) [1000, 925, 850, 700, 600, 500]
    lats: np.ndarray  # (Y,) ascending
    lons: np.ndarray  # (X,) west-negative
    uwnd: np.ndarray  # (T, L, Y, X) m/s
    vwnd: np.ndarray  # (T, L, Y, X) m/s
    omega: np.ndarray | None  # (T_om, L, Y, X) Pa/s

    def wind_at(self, lat: float, lon: float, level_hpa: float, hour_utc: float) -> Tuple[float, float, float, float]:
        """Return (u_ms, v_ms, speed_kt, dir_from_deg_true) via multilinear interpolation."""
        h = float(np.clip(hour_utc, self.hours[0], self.hours[-1]))
        ti = int(np.clip(np.searchsorted(self.hours, h, side="right") - 1, 0, len(self.hours) - 2))
        tf = (h - self.hours[ti]) / (self.hours[ti + 1] - self.hours[ti])

        li = int(np.argmin(np.abs(self.levels_hpa - level_hpa)))
        yi = int(np.clip(np.searchsorted(self.lats, lat, side="right") - 1, 0, len(self.lats) - 2))
        yf = float(np.clip((lat - self.lats[yi]) / (self.lats[yi + 1] - self.lats[yi]), 0.0, 1.0))
        xi = int(np.clip(np.searchsorted(self.lons, lon, side="right") - 1, 0, len(self.lons) - 2))
        xf = float(np.clip((lon - self.lons[xi]) / (self.lons[xi + 1] - self.lons[xi]), 0.0, 1.0))

        def _interp(arr: np.ndarray) -> float:
            s0 = arr[ti, li]
            s1 = arr[ti + 1, li]
            s = (1.0 - tf) * s0 + tf * s1
            c00 = s[yi, xi]
            c10 = s[yi + 1, xi]
            c01 = s[yi, xi + 1]
            c11 = s[yi + 1, xi + 1]
            c0 = c00 * (1.0 - yf) + c10 * yf
            c1 = c01 * (1.0 - yf) + c11 * yf
            return float(c0 * (1.0 - xf) + c1 * xf)

        u = _interp(self.uwnd)
        v = _interp(self.vwnd)
        spd_kt = float(np.hypot(u, v) * MS_TO_KT)
        dir_from = float((np.degrees(np.arctan2(-u, -v))) % 360.0)
        return u, v, spd_kt, dir_from

    def omega_at(self, lat: float, lon: float, level_hpa: float, hour_utc: float) -> float:
        """Interpolate vertical pressure velocity omega (Pa/s; negative = deep convective ascent)."""
        if self.omega is None:
            return float("nan")
        nt_om = self.omega.shape[0]
        om_hours = self.hours[:nt_om]
        h = float(np.clip(hour_utc, om_hours[0], om_hours[-1]))
        ti = int(np.clip(np.searchsorted(om_hours, h, side="right") - 1, 0, max(nt_om - 2, 0)))
        tf = (h - om_hours[ti]) / (om_hours[ti + 1] - om_hours[ti]) if nt_om > 1 else 0.0
        li = int(np.argmin(np.abs(self.levels_hpa - level_hpa)))
        yi = int(np.clip(np.searchsorted(self.lats, lat, side="right") - 1, 0, len(self.lats) - 2))
        yf = float(np.clip((lat - self.lats[yi]) / (self.lats[yi + 1] - self.lats[yi]), 0.0, 1.0))
        xi = int(np.clip(np.searchsorted(self.lons, lon, side="right") - 1, 0, len(self.lons) - 2))
        xf = float(np.clip((lon - self.lons[xi]) / (self.lons[xi + 1] - self.lons[xi]), 0.0, 1.0))
        s = (1.0 - tf) * self.omega[ti, li] + tf * self.omega[min(ti + 1, nt_om - 1), li]
        c0 = s[yi, xi] * (1.0 - yf) + s[yi + 1, xi] * yf
        c1 = s[yi, xi + 1] * (1.0 - yf) + s[yi + 1, xi + 1] * yf
        return float(c0 * (1.0 - xf) + c1 * xf)


def _met_to_uv(speed_ms: np.ndarray, dir_from_deg: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """Convert meteorological wind (speed, direction FROM) into Cartesian (u_east, v_north)."""
    rad = np.radians(dir_from_deg)
    u = -speed_ms * np.sin(rad)
    v = -speed_ms * np.cos(rad)
    return u, v


def load_era5() -> ERA5Field:
    raw = json.loads((CACHE / "era5_1965_grid.json").read_text(encoding="utf-8"))
    if isinstance(raw, dict):
        raw = [raw]
    n_pts = len(raw)
    t_str = raw[0]["hourly"]["time"]
    n_t = len(t_str)
    hours = np.arange(n_t, dtype=float)

    lats = np.array([r["latitude"] for r in raw], dtype=float)
    lons = np.array([r["longitude"] for r in raw], dtype=float)
    u10 = np.zeros((n_pts, n_t))
    v10 = np.zeros((n_pts, n_t))
    u100 = np.zeros((n_pts, n_t))
    v100 = np.zeros((n_pts, n_t))
    precip = np.zeros((n_pts, n_t))
    cloud = np.zeros((n_pts, n_t))
    msl = np.zeros((n_pts, n_t))
    gust = np.zeros((n_pts, n_t))

    for i, r in enumerate(raw):
        h = r["hourly"]
        s10 = np.asarray(h["wind_speed_10m"], dtype=float)
        d10 = np.asarray(h["wind_direction_10m"], dtype=float)
        u10[i], v10[i] = _met_to_uv(s10, d10)
        s100 = np.asarray(h["wind_speed_100m"], dtype=float)
        d100 = np.asarray(h["wind_direction_100m"], dtype=float)
        u100[i], v100[i] = _met_to_uv(s100, d100)
        precip[i] = np.asarray(h["precipitation"], dtype=float)
        cloud[i] = np.asarray(h["cloud_cover"], dtype=float)
        msl[i] = np.asarray(h["pressure_msl"], dtype=float)
        gust[i] = np.asarray(h["wind_gusts_10m"], dtype=float)

    names = tuple(pt[0] for pt in ERA5_GRID_POINTS[:n_pts])
    return ERA5Field(
        names=names,
        lats=lats,
        lons=lons,
        hours=hours,
        u10=u10,
        v10=v10,
        u100=u100,
        v100=v100,
        precip_mm=precip,
        cloud_pct=cloud,
        msl_hpa=msl,
        gust10_ms=gust,
    )


def _parse_opendap_4d(text: str, var_name: str) -> Tuple[np.ndarray, Dict[str, np.ndarray]]:
    """Parse NOAA PSL OPeNDAP .ascii 4D grid response into (array[T,L,Y,X], coords)."""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    row_re = re.compile(r"^\[(\d+)\]\[(\d+)\]\[(\d+)\],\s*(.+)$")
    coord_re = re.compile(rf"^{re.escape(var_name)}\.(time|level|lat|lon)\[\d+\]$")
    rows = []
    coords: Dict[str, np.ndarray] = {}
    i = 0
    while i < len(lines):
        m = row_re.match(lines[i])
        if m:
            t_i, l_i, y_i = int(m.group(1)), int(m.group(2)), int(m.group(3))
            vals = [float(x.strip()) for x in m.group(4).split(",") if x.strip()]
            rows.append((t_i, l_i, y_i, vals))
        else:
            mc = coord_re.match(lines[i])
            if mc and i + 1 < len(lines):
                key = mc.group(1)
                coords[key] = np.array([float(x.strip()) for x in lines[i + 1].split(",") if x.strip()], dtype=float)
                i += 1
        i += 1

    if not rows:
        raise ValueError(f"Could not parse OPeNDAP ASCII grid for variable {var_name}")
    missing_coords = {"time", "level", "lat", "lon"} - set(coords)
    if missing_coords:
        raise ValueError(f"Missing OPeNDAP coordinate vector(s) for {var_name}: {sorted(missing_coords)}")

    nt = max(r[0] for r in rows) + 1
    nl = max(r[1] for r in rows) + 1
    ny = max(r[2] for r in rows) + 1
    nx = len(coords["lon"])
    if nx <= 0 or nt != len(coords["time"]) or nl != len(coords["level"]) or ny != len(coords["lat"]):
        raise ValueError(
            f"OPeNDAP shape mismatch for {var_name}: grid={(nt, nl, ny, nx)} "
            f"vs coords={(len(coords['time']), len(coords['level']), len(coords['lat']), len(coords['lon']))}"
        )
    arr = np.full((nt, nl, ny, nx), np.nan, dtype=float)
    seen = set()
    for t_i, l_i, y_i, vals in rows:
        if len(vals) != nx:
            raise ValueError(
                f"Malformed OPeNDAP row [{t_i}][{l_i}][{y_i}] for {var_name}: expected {nx} values, got {len(vals)}"
            )
        key = (t_i, l_i, y_i)
        if key in seen:
            raise ValueError(f"Duplicate OPeNDAP row {key} for {var_name}")
        seen.add(key)
        arr[t_i, l_i, y_i, :] = vals
    expected_rows = nt * nl * ny
    if len(seen) != expected_rows or np.isnan(arr).any():
        raise ValueError(
            f"Incomplete OPeNDAP grid for {var_name}: parsed {len(seen)}/{expected_rows} rows"
        )
    return arr, coords


def load_ncep_upper_air() -> NCEPUpperAir:
    u_arr, u_coords = _parse_opendap_4d((CACHE / "ncep_r1_uwnd_1965.ascii").read_text(encoding="utf-8"), "uwnd")
    v_arr, _ = _parse_opendap_4d((CACHE / "ncep_r1_vwnd_1965.ascii").read_text(encoding="utf-8"), "vwnd")
    om_path = CACHE / "ncep_r1_omega_1965.ascii"
    om_arr = None
    if om_path.exists():
        om_arr, _ = _parse_opendap_4d(om_path.read_text(encoding="utf-8"), "omega")

    lats = u_coords["lat"]
    lons = u_coords["lon"] - 360.0
    levels = u_coords["level"]
    hours = u_coords["time"] - u_coords["time"][0]

    # Flip latitude to ascending order
    if lats[0] > lats[-1]:
        lats = lats[::-1].copy()
        u_arr = u_arr[:, :, ::-1, :].copy()
        v_arr = v_arr[:, :, ::-1, :].copy()
        if om_arr is not None:
            om_arr = om_arr[:, :, ::-1, :].copy()

    return NCEPUpperAir(
        hours=hours,
        levels_hpa=levels,
        lats=lats,
        lons=lons,
        uwnd=u_arr,
        vwnd=v_arr,
        omega=om_arr,
    )


def summarize_nov3_weather(era5: ERA5Field, ncep: NCEPUpperAir) -> pd.DataFrame:
    """Summarize real Nov 3, 1965 weather at key corridor points for reporting."""
    rows = []
    for idx, name in enumerate(era5.names):
        p24 = float(era5.precip_mm[idx, :24].sum())
        p_flight = float(era5.precip_mm[idx, 11:15].mean())
        c_flight = float(era5.cloud_pct[idx, 11:15].mean())
        w10_kt = float(np.hypot(era5.u10[idx, 12], era5.v10[idx, 12]) * MS_TO_KT)
        d10 = float(np.degrees(np.arctan2(-era5.u10[idx, 12], -era5.v10[idx, 12])) % 360.0)
        _, _, w850_kt, d850 = ncep.wind_at(float(era5.lats[idx]), float(era5.lons[idx]), 850.0, 12.0)
        _, _, w700_kt, d700 = ncep.wind_at(float(era5.lats[idx]), float(era5.lons[idx]), 700.0, 12.0)
        om500 = ncep.omega_at(float(era5.lats[idx]), float(era5.lons[idx]), 500.0, 12.0)
        rows.append(
            {
                "station": name,
                "lat": float(era5.lats[idx]),
                "lon": float(era5.lons[idx]),
                "nov3_rain_mm": p24,
                "flight_rain_mm_hr": p_flight,
                "flight_cloud_pct": c_flight,
                "wind10_12z_kt": w10_kt,
                "wind10_12z_from_deg": d10,
                "wind850_12z_kt": w850_kt,
                "wind850_12z_from_deg": d850,
                "wind700_12z_kt": w700_kt,
                "wind700_12z_from_deg": d700,
                "omega500_12z_pa_s": om500,
            }
        )
    return pd.DataFrame(rows)
