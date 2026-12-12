"""Download, cache, and cryptographically verify all active public geophysical inputs."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Dict, Tuple

import numpy as np
import requests
from scipy.io import netcdf_file

ROOT = Path(__file__).resolve().parent.parent
CACHE = Path(os.environ.get("TC48_CACHE") or (ROOT / "cache"))
DATA = ROOT / "data"
RESULTS = ROOT / "results"
FIGURES = ROOT / "figures"
DOCS_DATA = ROOT / "docs" / "data"

USER_AGENT = "TC48-Forensic-Reconstruction/1.0"

# 12-point spatial grid along the SW Caribbean corridor for real Nov 3-10, 1965 ERA5 winds
ERA5_GRID_POINTS: Tuple[Tuple[str, float, float], ...] = (
    ("limon_offshore", 10.00, -83.00),
    ("cahuita_shelf", 9.85, -82.75),
    ("sixaola_slope", 9.75, -82.45),
    ("bocas_offshore", 9.60, -82.15),
    ("mid_mosquitos_w", 9.45, -81.80),
    ("escudo_north", 9.35, -81.50),
    ("mike5_real", 9.27, -81.00),
    ("veraguas_coast", 8.95, -80.95),
    ("cocle_offshore", 9.15, -80.55),
    ("lagarto_drift", 9.30, -80.20),
    ("colon_offshore", 9.45, -79.90),
    ("howard_panama", 8.92, -79.60),
)

_LATS = ",".join(f"{lat:.2f}" for _, lat, _ in ERA5_GRID_POINTS)
_LONS = ",".join(f"{lon:.2f}" for _, _, lon in ERA5_GRID_POINTS)

# Official NOAA GDP IDs of the 3 drifters launched by Fundacion TC-48 / NOAA on Oct 31, 2017
TC48_2017_DRIFTER_IDS = ("300234064016400", "300234064016420", "300234064906870")

# Every single file listed here is actively parsed and consumed by the analysis pipeline.
# Archival reference documents (USS Dodge County PDF, Protti declaration JPG, Expedition 4 Map JPG)
# are documented in METHODOLOGY.md rather than fetched redundantly at runtime.
SOURCES: Dict[str, str] = {
    "era5_1965_grid.json": (
        "https://archive-api.open-meteo.com/v1/archive"
        f"?latitude={_LATS}&longitude={_LONS}"
        "&start_date=1965-11-03&end_date=1965-11-10"
        "&hourly=wind_speed_10m,wind_direction_10m,wind_speed_100m,wind_direction_100m,"
        "pressure_msl,precipitation,cloud_cover,wind_gusts_10m"
        "&wind_speed_unit=ms&timezone=UTC"
    ),
    "ncep_r1_uwnd_1965.ascii": (
        "https://psl.noaa.gov/thredds/dodsC/Datasets/ncep.reanalysis/pressure/"
        "uwnd.1965.nc.ascii?uwnd[1224:1:1255][0:1:5][30:1:34][110:1:113]"
    ),
    "ncep_r1_vwnd_1965.ascii": (
        "https://psl.noaa.gov/thredds/dodsC/Datasets/ncep.reanalysis/pressure/"
        "vwnd.1965.nc.ascii?vwnd[1224:1:1255][0:1:5][30:1:34][110:1:113]"
    ),
    "ncep_r1_omega_1965.ascii": (
        "https://psl.noaa.gov/thredds/dodsC/Datasets/ncep.reanalysis/pressure/"
        "omega.1965.nc.ascii?omega[1224:1:1231][0:1:5][30:1:34][110:1:113]"
    ),
    "aoml_drifter_6hour_qc.csv": (
        "https://erddap.aoml.noaa.gov/gdp/erddap/tabledap/drifter_6hour_qc.csv"
        "?ID,time,latitude,longitude,ve,vn,sst,drogue_lost_date,typedeath"
        "&latitude>=8.2&latitude<=11.8&longitude>=-83.8&longitude<=-79.2"
    ),
    "aoml_drifter_tc48_2017_hourly.csv": (
        "https://erddap.aoml.noaa.gov/gdp/erddap/tabledap/drifter_hourly_qc.csv"
        "?ID,time,latitude,longitude,ve,vn,drogue_lost_date"
        "&time>=2017-10-30T00:00:00Z&time<=2017-11-15T00:00:00Z"
        "&latitude>=8.5&latitude<=10.5&longitude>=-83.5&longitude<=-79.2"
    ),
    "aoml_drifter_monthly_oct_dec.csv": (
        "https://erddap.aoml.noaa.gov/gdp/erddap/griddap/drifter_monthlymeans.csv"
        "?U[(9):1:(11)][(-84.5):1:(-79.0)][(8.0):1:(12.0)],"
        "V[(9):1:(11)][(-84.5):1:(-79.0)][(8.0):1:(12.0)],"
        "eU[(9):1:(11)][(-84.5):1:(-79.0)][(8.0):1:(12.0)],"
        "eV[(9):1:(11)][(-84.5):1:(-79.0)][(8.0):1:(12.0)]"
    ),
    "etopo2022_15s.nc": (
        "https://oceanwatch.pifsc.noaa.gov/erddap/griddap/ETOPO_2022_v1_15s.nc"
        "?z[(8.0):1:(12.0)][(275.5):1:(281.0)]"
    ),
    "gmrt_tc48_med.tif": (
        "https://www.gmrt.org/services/GridServer"
        "?north=10.5&west=-83.5&east=-79.5&south=8.7"
        "&layer=topo&format=geotiff&resolution=med"
    ),
    "ncei_multibeam_sw_carib.geojson": (
        "https://gis.ngdc.noaa.gov/arcgis/rest/services/web_mercator/"
        "multibeam_dynamic/MapServer/0/query"
        "?geometry=-83.5,8.7,-79.5,10.5&geometryType=esriGeometryEnvelope"
        "&inSR=4326&outSR=4326&spatialRel=esriSpatialRelIntersects"
        "&outFields=SURVEY_ID,PLATFORM,SURVEY_YEAR,SOURCE,INSTRUMENT,TRACK_LENGTH"
        "&returnGeometry=true&geometryPrecision=4&f=geojson"
    ),
    "ne_10m_land.geojson": (
        "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/"
        "master/geojson/ne_10m_land.geojson"
    ),
}


def sha256_file(path: Path) -> str:
    """Raw file SHA-256 hex digest."""
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def canonical_sha256(name: str, path: Path) -> str:
    """Compute deterministic payload SHA-256, stripping volatile API request timestamps.

    - era5_1965_grid.json: strips per-request `generationtime_ms` float from Open-Meteo JSON.
    - etopo2022_15s.nc: hashes exact little-endian `(latitude, longitude, z)` numerical arrays,
      excluding ERDDAP's per-download UTC timestamp in the NetCDF global `history` attribute.
    - All other inputs: hashes raw file bytes verbatim.
    """
    if name == "era5_1965_grid.json":
        obj = json.loads(path.read_text(encoding="utf-8"))
        items = obj if isinstance(obj, list) else [obj]
        cleaned = [{k: v for k, v in it.items() if k != "generationtime_ms"} for it in items]
        payload = json.dumps(cleaned, sort_keys=True, separators=(",", ":")).encode("utf-8")
        return hashlib.sha256(payload).hexdigest()

    if name == "etopo2022_15s.nc":
        h = hashlib.sha256()
        with netcdf_file(str(path), "r", mmap=False) as nc:
            for key in ("latitude", "longitude", "z"):
                arr = np.ascontiguousarray(nc.variables[key][:]).astype("<f8" if key != "z" else "<f4")
                h.update(key.encode("ascii"))
                h.update(str(arr.shape).encode("ascii"))
                h.update(arr.tobytes())
        return h.hexdigest()

    return sha256_file(path)


def fetch_one(name: str, url: str, force: bool = False, timeout: int = 90) -> Path:
    CACHE.mkdir(parents=True, exist_ok=True)
    dest = CACHE / name
    if dest.exists() and dest.stat().st_size > 0 and not force:
        return dest
    headers = {"User-Agent": USER_AGENT, "Accept": "*/*"}
    r = requests.get(url, headers=headers, timeout=timeout, allow_redirects=True)
    r.raise_for_status()
    if not r.content:
        raise RuntimeError(f"Empty response for {name} ({url})")
    tmp = dest.with_suffix(dest.suffix + ".part")
    tmp.write_bytes(r.content)
    tmp.replace(dest)
    return dest


def prepare(force: bool = False) -> Dict[str, Path]:
    """Download all active public datasets if missing and return path map."""
    paths: Dict[str, Path] = {}
    for name, url in SOURCES.items():
        paths[name] = fetch_one(name, url, force=force)
    return paths


def read_manifest(manifest_path: Path | None = None) -> Dict[str, str]:
    """Parse committed results/sources.sha256 into {filename: canonical_sha256}."""
    mpath = manifest_path or (RESULTS / "sources.sha256")
    if not mpath.exists():
        raise FileNotFoundError(f"Reference manifest not found: {mpath}")
    out: Dict[str, str] = {}
    for line in mpath.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        digest, name = line.split("  ", 1)
        if name in out:
            raise ValueError(f"Duplicate manifest entry for {name} in {mpath}")
        out[name] = digest
    return out


class UpstreamDriftError(RuntimeError):
    """Raised exclusively when a cached dataset's canonical SHA-256 differs from sources.sha256."""


def verify_manifest(
    paths: Dict[str, Path] | None = None,
    manifest_path: Path | None = None,
) -> Dict[str, str]:
    """Fail-closed cryptographic verification of cached inputs against committed sources.sha256."""
    expected = read_manifest(manifest_path)
    if paths is None:
        paths = {name: CACHE / name for name in SOURCES}
    if not expected:
        raise RuntimeError(
            "Input manifest is empty (fail-closed verification requires hashes for all active inputs)."
        )
    missing_from_manifest = sorted(set(paths) - set(expected))
    unexpected_in_manifest = sorted(set(expected) - set(paths))
    if missing_from_manifest or unexpected_in_manifest:
        raise RuntimeError(
            "Input manifest coverage mismatch (fail-closed verification aborted): "
            f"missing_from_manifest={missing_from_manifest}, unexpected_in_manifest={unexpected_in_manifest}"
        )
    missing = [name for name in sorted(expected) if not paths[name].exists()]
    if missing:
        raise FileNotFoundError(
            f"Missing cached input(s): {missing}. Run `./scripts/py.sh -m analysis.run` to populate cache."
        )
    mismatches = []
    actual: Dict[str, str] = {}
    for name, exp_digest in sorted(expected.items()):
        got = canonical_sha256(name, paths[name])
        actual[name] = got
        if got != exp_digest:
            mismatches.append(f"  {name}: expected {exp_digest[:16]}... got {got[:16]}...")
    if mismatches:
        raise UpstreamDriftError(
            "Input payload SHA-256 verification FAILED against results/sources.sha256:\n"
            + "\n".join(mismatches)
            + "\nIf upstream public catalogues legitimately updated, re-run with `--update-manifest`."
        )
    return actual


def write_manifest(paths: Dict[str, Path] | None = None, manifest_path: Path | None = None) -> Path:
    """Write canonical payload SHA-256 manifest of all active inputs to results/sources.sha256."""
    RESULTS.mkdir(parents=True, exist_ok=True)
    if paths is None:
        paths = {name: CACHE / name for name in SOURCES}
    lines = [
        "# Canonical payload SHA-256 digests (strips volatile request timestamps in ERA5 JSON & ETOPO NetCDF).",
    ]
    for name in sorted(paths):
        lines.append(f"{canonical_sha256(name, paths[name])}  {name}")
    mpath = manifest_path or (RESULTS / "sources.sha256")
    mpath.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return mpath


if __name__ == "__main__":
    p = prepare()
    m = write_manifest(p)
    for k in sorted(p):
        sz = p[k].stat().st_size
        print(f"OK  {k:<36}  {sz:>10,d} B  {canonical_sha256(k, p[k])[:16]}...")
    print(f"Canonical manifest written to {m}")
