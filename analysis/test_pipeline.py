"""Cryptographic verification, fail-closed tamper rejection, CLI, all-figure smoke, and output consistency tests."""

from __future__ import annotations

import base64
import json
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from PIL import Image
from scipy.io import netcdf_file
from shapely.geometry import box as shapely_box

from analysis import fetch, figures, run
from analysis.coverage import audit_sonar_coverage, load_expedition_boxes
from analysis.drift import (
    benchmark_drifters,
    load_aoml_drifters,
    load_november_currents,
    run_drift_inversion,
    summarize_drifter_dataset,
)
from analysis.fetch import DOCS_DATA, FIGURES, RESULTS, ROOT, SOURCES, UpstreamDriftError, canonical_sha256, read_manifest, verify_manifest
from analysis.kinematics import mike5_audit, simulate_c54_trajectories, summarize_flight_outcomes
from analysis.synthesis import build_bayesian_synthesis
from analysis.terrain import load_etopo, load_gmrt, load_land_geometry
from analysis.weather import load_era5, load_ncep_upper_air
from analysis.web_export import export_web_bundle, format_priority_geojson, format_priority_kml


def test_manifest_verifies_cached_files_fail_closed():
    """Committed results/sources.sha256 must verify cleanly against active cached inputs."""
    manifest = RESULTS / "sources.sha256"
    assert manifest.exists(), "Missing results/sources.sha256"
    actual = verify_manifest(manifest_path=manifest)
    assert set(actual) == set(SOURCES)


def test_verify_manifest_rejects_empty_and_truncated_manifests(tmp_path: Path):
    """Empty, comment-only, or incomplete manifests MUST fail closed with non-drift RuntimeError."""
    empty_m = tmp_path / "empty.sha256"
    empty_m.write_text("# comment only\n\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="manifest is empty") as exc_empty:
        verify_manifest(manifest_path=empty_m)
    assert not isinstance(exc_empty.value, UpstreamDriftError)

    full_lines = [
        ln for ln in (RESULTS / "sources.sha256").read_text(encoding="utf-8").splitlines()
        if ln and not ln.startswith("#")
    ]
    trunc_m = tmp_path / "truncated.sha256"
    trunc_m.write_text(full_lines[0] + "\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="coverage mismatch") as exc_trunc:
        verify_manifest(manifest_path=trunc_m)
    assert not isinstance(exc_trunc.value, UpstreamDriftError)


def test_run_main_fails_closed_on_missing_empty_and_truncated_manifests_even_with_drift_flag(
    tmp_path: Path, monkeypatch
):
    """Missing, empty, duplicate, or truncated manifests MUST fail fast BEFORE any network prepare()."""
    prepare_calls = 0

    def _forbidden_prepare(*args, **kwargs):
        nonlocal prepare_calls
        prepare_calls += 1
        raise AssertionError("prepare() must not execute when manifest pre-validation fails")

    monkeypatch.setattr(run, "RESULTS", tmp_path)
    monkeypatch.setattr(fetch, "RESULTS", tmp_path)
    monkeypatch.setattr(run, "prepare", _forbidden_prepare)

    # 1. Missing manifest -> FileNotFoundError in both default and --allow-upstream-drift modes
    with pytest.raises(FileNotFoundError, match="Reference manifest not found"):
        run.main([])
    with pytest.raises(FileNotFoundError, match="Reference manifest not found"):
        run.main(["--allow-upstream-drift"])
    assert not (tmp_path / "sources.sha256").exists()

    # 2. Empty manifest -> RuntimeError even with --allow-upstream-drift
    (tmp_path / "sources.sha256").write_text("# empty\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="manifest is empty"):
        run.main(["--allow-upstream-drift"])

    # 3. Truncated manifest -> RuntimeError even with --allow-upstream-drift
    full_lines = [
        ln for ln in (RESULTS / "sources.sha256").read_text(encoding="utf-8").splitlines()
        if ln and not ln.startswith("#")
    ]
    (tmp_path / "sources.sha256").write_text(full_lines[0] + "\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="coverage mismatch"):
        run.main(["--allow-upstream-drift"])

    # 4. Duplicate manifest entry -> ValueError
    dup_m = tmp_path / "dup.sha256"
    dup_m.write_text("0" * 64 + "  aoml_drifter_6hour_qc.csv\n" + "\n".join(full_lines) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Duplicate manifest entry"):
        read_manifest(dup_m)

    assert prepare_calls == 0


def test_canonical_hash_strips_volatile_era5_generationtime_and_catches_tampering(tmp_path: Path):
    """Volatile request timing metadata must not alter digest, whereas data tampering MUST fail closed."""
    sample = [{"latitude": 9.5, "longitude": -82.0, "generationtime_ms": 1.234, "hourly": {"wind_speed_10m": [5.0, 6.0]}}]
    p1 = tmp_path / "era5_1965_grid.json"
    p2 = tmp_path / "era5_1965_grid_reordered.json"
    p3 = tmp_path / "era5_1965_grid_tampered.json"

    p1.write_text(json.dumps(sample), encoding="utf-8")
    sample_diff_time = [{**sample[0], "generationtime_ms": 98.765}]
    p2.write_text(json.dumps(sample_diff_time), encoding="utf-8")
    sample_tampered = [{**sample[0], "hourly": {"wind_speed_10m": [5.0, 99.0]}}]
    p3.write_text(json.dumps(sample_tampered), encoding="utf-8")

    d1 = canonical_sha256("era5_1965_grid.json", p1)
    d2 = canonical_sha256("era5_1965_grid.json", p2)
    d3 = canonical_sha256("era5_1965_grid.json", p3)
    assert d1 == d2
    assert d1 != d3

    mpath = tmp_path / "sources.sha256"
    mpath.write_text(f"{d1}  era5_1965_grid.json\n", encoding="utf-8")
    assert verify_manifest({"era5_1965_grid.json": p2}, manifest_path=mpath)["era5_1965_grid.json"] == d1
    with pytest.raises(UpstreamDriftError, match="SHA-256 verification FAILED"):
        verify_manifest({"era5_1965_grid.json": p3}, manifest_path=mpath)

    with pytest.raises(FileNotFoundError, match="Missing cached input"):
        verify_manifest({"era5_1965_grid.json": tmp_path / "nonexistent.json"}, manifest_path=mpath)


def test_canonical_hash_netcdf_strips_history_and_catches_z_tampering(tmp_path: Path):
    """Changing NetCDF3 global history timestamp preserves canonical hash; altering z array changes it."""
    def _write_nc(path: Path, history: str, z_val: float) -> None:
        with netcdf_file(str(path), "w") as nc:
            nc.history = history
            nc.createDimension("latitude", 2)
            nc.createDimension("longitude", 2)
            la = nc.createVariable("latitude", "d", ("latitude",))
            lo = nc.createVariable("longitude", "d", ("longitude",))
            z = nc.createVariable("z", "f", ("latitude", "longitude"))
            la[:] = np.array([9.0, 10.0], dtype="float64")
            lo[:] = np.array([277.0, 278.0], dtype="float64")
            z[:] = np.array([[z_val, -100.0], [-200.0, -300.0]], dtype="float32")

    nc1 = tmp_path / "etopo1.nc"
    nc2 = tmp_path / "etopo2.nc"
    nc3 = tmp_path / "etopo3.nc"
    _write_nc(nc1, "2026-01-01T00:00:00Z ERDDAP download A", -50.0)
    _write_nc(nc2, "2026-12-12T16:00:00Z ERDDAP download B", -50.0)
    _write_nc(nc3, "2026-01-01T00:00:00Z ERDDAP download A", -51.0)

    assert canonical_sha256("etopo2022_15s.nc", nc1) == canonical_sha256("etopo2022_15s.nc", nc2)
    assert canonical_sha256("etopo2022_15s.nc", nc1) != canonical_sha256("etopo2022_15s.nc", nc3)


def test_all_six_figures_render_cleanly_into_tmp_dir(tmp_path: Path, monkeypatch):
    """Render all 6 plates in analysis/figures.py into tmp_path without modifying tracked figures/."""
    monkeypatch.setattr(figures, "FIGURES", tmp_path)
    era5 = load_era5()
    ncep = load_ncep_upper_air()
    etopo = load_etopo()
    gmrt = load_gmrt()
    land_geom, _ = load_land_geometry()
    df6, df1 = load_aoml_drifters()
    currents = load_november_currents(df6)
    boxes, _ = load_expedition_boxes()

    mike_df = mike5_audit()
    ds = summarize_drifter_dataset(df6, df1)
    bench = benchmark_drifters(df6, df1)
    fl = simulate_c54_trajectories(ncep, era5, etopo, n_per_branch=60, seed=11)
    fl_out = summarize_flight_outcomes(fl, etopo)
    dr = run_drift_inversion(currents, era5, etopo, n_per_anchor=60, seed=11)
    syn = build_bayesian_synthesis(fl, dr, boxes, etopo, gmrt, ncep)
    cov = audit_sonar_coverage(boxes, gmrt, syn.lats, syn.lons, syn.posterior_sea_baseline)

    rendered = [
        figures.plate_01_mike5(mike_df, etopo, land_geom),
        figures.plate_02_timeline_kinematics(fl_out, etopo),
        figures.plate_03_weather_drifters(era5, ncep, df6, df1, bench, ds, land_geom),
        figures.plate_04_drift_inversion(dr, syn, currents, ds, land_geom),
        figures.plate_05_bathymetry_gaps(boxes, cov, gmrt, syn, land_geom),
        figures.plate_06_bayesian_targets(syn, boxes, land_geom),
    ]
    assert len(rendered) == 6
    for p in rendered:
        assert p.parent == tmp_path
        assert p.exists() and p.stat().st_size > 80_000


def test_all_six_tracked_figures_exist_and_nonempty():
    expected = [
        "01-mike5-airway-audit.png",
        "02-timeline-vhf-kinematics.png",
        "03-1965-weather-and-drifters.png",
        "04-reverse-drift-inversion.png",
        "05-sonar-bathymetry-gaps.png",
        "06-bayesian-priority-targets.png",
    ]
    for fn in expected:
        p = FIGURES / fn
        assert p.exists(), f"Missing figure: {p}"
        assert p.stat().st_size > 80_000, f"Figure suspiciously small: {p}"


def test_tables_consistent_disjoint_and_probability_conserved():
    cov = pd.read_csv(RESULTS / "sonar_coverage_audit.csv")
    prio = pd.read_csv(RESULTS / "priority_search_boxes.csv")
    sens = pd.read_csv(RESULTS / "model_sensitivity.csv")
    fl = pd.read_csv(RESULTS / "flight_branch_outcomes.csv")
    ds = pd.read_csv(RESULTS / "drifter_dataset_summary.csv")
    fv = pd.read_csv(RESULTS / "drift_forward_validation.csv")

    cap_cov = float(cov.loc[cov["expedition"] == "ALL_EXP_1_4", "captured_posterior_pct"].iloc[0])
    cap_sens = float(sens.loc[sens["scenario"].str.startswith("S1_"), "captured_by_2015_2018_sonar_pct"].iloc[0])
    assert abs(cap_cov - cap_sens) < 0.05

    total_prio = float(prio["posterior_mass_pct"].sum())
    assert 75.0 < total_prio <= (100.0 - cap_cov + 0.1)

    rects = [shapely_box(r.lon_min, r.lat_min, r.lon_max, r.lat_max) for r in prio.itertuples()]
    for i in range(len(rects)):
        for j in range(i + 1, len(rects)):
            assert rects[i].intersection(rects[j]).area == 0.0

    maritime = sens[sens["scenario"].str.match(r"^S[1-5]_")]
    assert (maritime["missed_by_2015_2018_sonar_pct"] > 80.0).all()

    s7 = sens[sens["scenario"].str.startswith("S7_")].iloc[0]
    assert s7["sea_mass_pct"] == 0.0
    assert s7["land_mass_pct"] > 99.0

    assert len(fl) == 3
    assert len(ds) == 1
    assert "nearshore_oct_dec_confirmed_undrogued_n" in ds.columns
    assert "nearshore_oct_dec_uncertain_n" in ds.columns
    assert "floating_median_nov8_lon" in fv.columns
    assert "median_nov8_lon" not in fv.columns


def test_web_bundle_exists_and_matches_verified_tables():
    """Interactive docs/ web assets, overlays, inspector rasters, KML XML, and tables must stay synced."""
    docs = ROOT / "docs"
    for fn in ("index.html", "styles.css", "app.js", ".nojekyll"):
        p = docs / fn
        assert p.exists(), f"Missing web asset: {p}"

    bundle_path = DOCS_DATA / "tc48_web.json"
    assert bundle_path.exists() and bundle_path.stat().st_size > 50_000
    bundle = json.loads(bundle_path.read_text(encoding="utf-8"))

    # Verify all 7 scenario RGBA PNGs are valid 483x243 images with transparency
    for sk in ("S1", "S2", "S3", "S4", "S5", "S6", "S7"):
        ov = DOCS_DATA / f"overlay_{sk}.png"
        assert ov.exists() and ov.stat().st_size > 5_000
        with Image.open(ov) as im:
            assert im.mode == "RGBA" and im.size == (483, 243)

    # Full table parity against committed CSVs
    cov = pd.read_csv(RESULTS / "sonar_coverage_audit.csv")
    prio = pd.read_csv(RESULTS / "priority_search_boxes.csv")
    sens = pd.read_csv(RESULTS / "model_sensitivity.csv")
    fl = pd.read_csv(RESULTS / "flight_branch_outcomes.csv")
    fv = pd.read_csv(RESULTS / "drift_forward_validation.csv")
    cap_cov = float(cov.loc[cov["expedition"] == "ALL_EXP_1_4", "captured_posterior_pct"].iloc[0])
    top3 = float(prio.iloc[:3]["posterior_mass_pct"].sum())
    assert abs(bundle["meta"]["total_captured_pct"] - cap_cov) < 0.02
    assert abs(bundle["meta"]["top3_priority_pct"] - top3) < 0.02
    assert bundle["meta"]["exp_georef_union_ha"] < bundle["meta"]["exp_georef_sum_ha"]
    assert abs(
        (bundle["meta"]["exp_georef_sum_ha"] - bundle["meta"]["exp_georef_diff_ha"])
        - bundle["meta"]["exp_georef_union_ha"]
    ) < 0.05
    assert len(bundle["drifters_2017"]) == 3
    assert len(bundle["expeditions"]) == 4
    assert len(bundle["priority_boxes"]) == len(prio)
    assert len(bundle["sensitivity"]) == len(sens)
    assert len(bundle["flight_outcomes"]) == len(fl)
    assert len(bundle["drift_forward"]) == len(fv)
    for b_row, csv_row in zip(bundle["priority_boxes"], prio.itertuples()):
        assert abs(b_row["posterior_mass_pct"] - float(csv_row.posterior_mass_pct)) < 0.01

    # Verify inspector raster buffer lengths & fractional scanning
    ig = bundle["inspector_grid"]
    ncells = ig["nrows"] * ig["ncols"]
    assert (ig["nrows"], ig["ncols"]) == (81, 161)
    assert len(base64.b64decode(ig["z_m_i16_b64"])) == ncells * 2
    assert len(base64.b64decode(ig["s1_u8_b64"])) == ncells
    assert len(base64.b64decode(ig["scan_u8_b64"])) == ncells
    assert len(base64.b64decode(ig["sea_u8_b64"])) == ncells
    scan_vals = set(base64.b64decode(ig["scan_u8_b64"]))
    assert any(0 < v < 100 for v in scan_vals), "Expected fractional scanned cells in inspector_grid"
    assert abs(sum(b["pct"] for b in bundle["depth_histogram"]) - 100.0) < 0.15

    # Validate actual shipped KML 2.2 artifact (P1-P3 contain '&' and '<200 m' and MUST parse as strict XML)
    kml_path = DOCS_DATA / "tc48-priority-corridors-P1-P3.kml"
    assert kml_path.exists() and kml_path.stat().st_size > 500
    root_xml = ET.fromstring(kml_path.read_text(encoding="utf-8"))
    ns = "{http://www.opengis.net/kml/2.2}"
    placemarks = root_xml.findall(f".//{ns}Placemark")
    assert len(placemarks) == 3
    for pm, csv_row in zip(placemarks, prio.iloc[:3].itertuples()):
        bid = str(csv_row.box_id).split("_")[0]
        assert bid in (pm.findtext(f"{ns}name") or "")
        coords_tokens = (pm.findtext(f".//{ns}coordinates") or "").strip().split()
        assert len(coords_tokens) == 5 and coords_tokens[0] == coords_tokens[-1]

    # Validate actual shipped GeoJSON FeatureCollection artifact (ring closure, coords, properties)
    gj_path = DOCS_DATA / "tc48-priority-corridors-P1-P3.geojson"
    assert gj_path.exists() and gj_path.stat().st_size > 500
    gj = json.loads(gj_path.read_text(encoding="utf-8"))
    assert gj["type"] == "FeatureCollection" and len(gj["features"]) == 3
    for feat, csv_row in zip(gj["features"], prio.iloc[:3].itertuples()):
        assert feat["type"] == "Feature" and feat["geometry"]["type"] == "Polygon"
        ring = feat["geometry"]["coordinates"][0]
        assert len(ring) == 5 and ring[0] == ring[-1]
        assert ring[0] == [float(csv_row.lon_min), float(csv_row.lat_min)]
        assert ring[2] == [float(csv_row.lon_max), float(csv_row.lat_max)]
        assert feat["properties"]["box_id"] == csv_row.box_id
        assert abs(feat["properties"]["posterior_mass_pct"] - float(csv_row.posterior_mass_pct)) < 0.01

    # Verify docs/index.html directly links both pipeline-generated artifacts
    index_html = (docs / "index.html").read_text(encoding="utf-8")
    assert 'href="data/tc48-priority-corridors-P1-P3.kml"' in index_html
    assert 'href="data/tc48-priority-corridors-P1-P3.geojson"' in index_html

    # Edge-case regression: XML metachars + None/NaN depths + empty list must NOT crash KML/GeoJSON export
    edge_box = {
        "box_id": "P9_Edge",
        "label": "A & B <200 m> \"quoted\" 'tag'",
        "lat_min": 9.1,
        "lat_max": 9.2,
        "lon_min": -82.1,
        "lon_max": -82.0,
        "posterior_mass_pct": 1.25,
        "unscanned_area_km2": None,
        "depth_median_m": None,
        "pct_over_200m_depth": float("nan"),
        "peak_lat": None,
        "peak_lon": None,
        "required_asset_class": "AUV <200 m & >50 m",
    }
    edge_kml = ET.fromstring(format_priority_kml([edge_box]))
    assert "N/A" in (edge_kml.findtext(f".//{ns}description") or "")
    edge_gj = json.loads(format_priority_geojson([edge_box]))
    assert edge_gj["features"][0]["properties"]["depth_median_m"] is None
    assert ET.fromstring(format_priority_kml([])).findall(f".//{ns}Placemark") == []
    assert json.loads(format_priority_geojson([]))["features"] == []


def test_export_web_bundle_executes_cleanly_including_empty_boxes(tmp_path: Path):
    """Directly exercise analysis/web_export.py into tmp_path with empty boxes=[]."""
    era5 = load_era5()
    ncep = load_ncep_upper_air()
    etopo = load_etopo()
    gmrt = load_gmrt()
    land_geom, _ = load_land_geometry()
    df6, df1 = load_aoml_drifters()
    currents = load_november_currents(df6)
    boxes, _ = load_expedition_boxes()

    mike_df = mike5_audit()
    ds = summarize_drifter_dataset(df6, df1)
    bench = benchmark_drifters(df6, df1)
    fl = simulate_c54_trajectories(ncep, era5, etopo, n_per_branch=40, seed=19)
    fl_out = summarize_flight_outcomes(fl, etopo)
    dr = run_drift_inversion(currents, era5, etopo, n_per_anchor=40, seed=19)
    syn = build_bayesian_synthesis(fl, dr, boxes, etopo, gmrt, ncep)
    cov_empty = audit_sonar_coverage([], gmrt, syn.lats, syn.lons, syn.posterior_sea_baseline)

    out_empty = export_web_bundle(
        mike_df=mike_df,
        drifter_summary=ds,
        bench_df=bench,
        df1=df1,
        flight_outcomes=fl_out,
        drift=dr,
        syn=syn,
        boxes=[],
        cov_df=cov_empty,
        etopo=etopo,
        gmrt=gmrt,
        land_geom=land_geom,
        out_dir=tmp_path,
    )
    assert out_empty.exists()
    data = json.loads(out_empty.read_text(encoding="utf-8"))
    assert data["meta"]["total_captured_pct"] == 0.0
    assert data["expeditions"] == []
    assert (tmp_path / "overlay_S7.png").exists()
    assert ET.fromstring((tmp_path / "tc48-priority-corridors-P1-P3.kml").read_text(encoding="utf-8")) is not None
    assert json.loads((tmp_path / "tc48-priority-corridors-P1-P3.geojson").read_text(encoding="utf-8"))["type"] == "FeatureCollection"
