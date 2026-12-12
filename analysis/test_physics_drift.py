"""Behavioral physics, weather parser, advection, and Monte Carlo execution tests."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from analysis.coverage import audit_sonar_coverage, load_expedition_boxes, polygon_depth_stats
from analysis.drift import (
    _is_caribbean,
    benchmark_drifters,
    classify_drogue_status,
    load_aoml_drifters,
    load_november_currents,
    load_primary_dodge_coords,
    load_recovery_anchors,
    run_drift_inversion,
    summarize_drifter_dataset,
)
from analysis.fetch import DATA, TC48_2017_DRIFTER_IDS
from analysis.kinematics import simulate_c54_trajectories, summarize_flight_outcomes
from analysis.synthesis import build_bayesian_synthesis
from analysis.terrain import load_etopo, load_gmrt
from analysis.weather import _met_to_uv, _parse_opendap_4d, load_era5, load_ncep_upper_air


def test_met_wind_vector_convention():
    u, v = _met_to_uv(np.array([10.0]), np.array([0.0]))
    assert abs(u[0]) < 1e-9 and abs(v[0] + 10.0) < 1e-9
    u, v = _met_to_uv(np.array([10.0]), np.array([90.0]))
    assert abs(u[0] + 10.0) < 1e-9 and abs(v[0]) < 1e-9


def test_opendap_parser_rejects_malformed_truncated_sparse_and_missing_coords():
    with pytest.raises(ValueError, match="Could not parse OPeNDAP"):
        _parse_opendap_4d("GARBAGE HEADER\nNO DATA HERE", "uwnd")

    with pytest.raises(ValueError, match="Missing OPeNDAP coordinate"):
        _parse_opendap_4d("[0][0][0], 1.0, 2.0\n", "uwnd")

    truncated = (
        "[0][0][0], 1.0, 2.0\n"
        "[0][0][1], 1.0\n"
        "uwnd.time[1]\n0.0\n"
        "uwnd.level[1]\n850.0\n"
        "uwnd.lat[2]\n10.0, 7.5\n"
        "uwnd.lon[2]\n275.0, 277.5\n"
    )
    with pytest.raises(ValueError, match="Malformed OPeNDAP row"):
        _parse_opendap_4d(truncated, "uwnd")

    # Missing interior row [0][0][1] must fail closed instead of leaving NaN holes
    sparse = (
        "[0][0][0], 1.0, 2.0\n"
        "[0][0][2], 3.0, 4.0\n"
        "uwnd.time[1]\n0.0\n"
        "uwnd.level[1]\n850.0\n"
        "uwnd.lat[3]\n12.5, 10.0, 7.5\n"
        "uwnd.lon[2]\n275.0, 277.5\n"
    )
    with pytest.raises(ValueError, match="Incomplete OPeNDAP grid"):
        _parse_opendap_4d(sparse, "uwnd")


def test_classify_drogue_status_handles_noaa_1970_uncertain_sentinel():
    """NOAA AOML epoch 0 (1970-01-01T00:00:00Z) means uncertain from beginning, NOT undrogued."""
    times = pd.Series([
        "1998-11-25T06:00:00Z",
        "2017-11-05T12:00:00Z",
        "2017-11-05T12:00:00Z",
        "2017-12-18T06:00:00Z",
    ])
    dlds = pd.Series([
        "1970-01-01T00:00:00Z",  # NOAA sentinel: uncertain from beginning
        None,  # _FillValue: still attached
        "2017-11-10T00:00:00Z",  # lost later -> drogued at time
        "2017-06-24T00:00:00Z",  # lost earlier -> confirmed undrogued
    ])
    got = list(classify_drogue_status(times, dlds))
    assert got == ["uncertain", "drogued", "drogued", "undrogued"]


def test_real_1965_era5_and_ncep_weather():
    era5 = load_era5()
    ncep = load_ncep_upper_air()
    assert era5.u10.shape[0] == 12
    assert era5.u10.shape[1] >= 192
    assert np.all(np.isfinite(era5.u10))
    assert era5.precip_mm[1:5, :24].sum(axis=1).mean() > 40.0
    assert era5.cloud_pct[1:5, 11:15].mean() > 95.0

    u, v, spd_kt, dir_from = ncep.wind_at(9.75, -82.45, 850.0, 12.0)
    assert u < 0 and v < 0
    assert 12.0 < spd_kt < 22.0
    assert 45.0 < dir_from < 85.0
    assert ncep.omega_at(9.75, -82.45, 500.0, 12.0) < -0.05


def test_gmrt_and_etopo_relief_sanity():
    etopo = load_etopo()
    gmrt = load_gmrt()
    assert etopo.sample(9.484, -83.489) > 3000.0
    assert gmrt.sample(9.750, -82.333) < -1000.0
    assert gmrt.sample(9.517, -81.833) < -1800.0
    assert abs(etopo.sample(9.958, -83.022)) < 30.0


def test_expedition_polygons_depth_trap():
    boxes, tracks = load_expedition_boxes()
    gmrt = load_gmrt()
    assert len(boxes) == 4
    d1 = polygon_depth_stats(boxes[0].polygon, gmrt)
    d4 = polygon_depth_stats(boxes[3].polygon, gmrt)
    assert d1["pct_lt_200m"] > 99.0
    assert d4["pct_lt_200m"] > 99.0
    assert d1["median_m"] < 50.0
    assert d4["median_m"] < 60.0
    assert "green" in tracks and "magenta" in tracks


def test_recovery_anchors_loaded_directly_from_csv(tmp_path: Path):
    """Mutating sar_recoveries_1965.csv must directly change anchor coordinates and exact UTC hours."""
    df = pd.read_csv(DATA / "sar_recoveries_1965.csv")
    df.loc[df["id"] == "DC_PEREYRA", "lat"] = 9.25000
    df.loc[df["id"] == "DC_PEREYRA", "utc"] = "1965-11-08T20:00:00Z"
    tmp_csv = tmp_path / "sar_recoveries_1965.csv"
    df.to_csv(tmp_csv, index=False)

    anchors = {a[0]: a for a in load_recovery_anchors(tmp_csv)}
    assert len(anchors) == 6
    assert abs(anchors["DC_PEREYRA_Nov8"][1] - 9.25000) < 1e-9
    assert abs(anchors["DC_PEREYRA_Nov8"][3] - 140.0) < 1e-9
    pereyra, _ = load_primary_dodge_coords(tmp_csv)
    assert abs(pereyra[0] - 9.25000) < 1e-9


def test_noaa_drifters_sentinel_grid_bounds_and_benchmark():
    df6, df1 = load_aoml_drifters()
    assert bool(np.all(_is_caribbean(df6["latitude"].to_numpy(), df6["longitude"].to_numpy())))
    assert set(TC48_2017_DRIFTER_IDS) == set(df1["ID"].unique())

    # Sentinel buoys (1970-01-01T00:00:00Z) MUST be classified as "uncertain", never "undrogued"
    assert set(df6.loc[df6["ID"] == "9730688", "drogue_status"]) == {"uncertain"}
    assert set(df6.loc[df6["ID"] == "145555", "drogue_status"]) == {"undrogued"}

    ds = summarize_drifter_dataset(df6, df1).iloc[0]
    assert ds["caribbean_drifters_total"] == ds["historical_drifters_excl_tc48"] + ds["tc48_2017_drifters"]
    assert ds["valid_velocity_obs_assimilated"] > 3500
    assert ds["nearshore_oct_dec_uncertain_n"] == 56
    assert ds["nearshore_oct_dec_confirmed_undrogued_n"] == 27
    assert ds["nearshore_oct_dec_confirmed_undrogued_median_ve_ms"] > ds["nearshore_oct_dec_drogued_median_ve_ms"]

    bench = benchmark_drifters(df6, df1)
    tc = bench[bench["category"] == "TC48_Oct31_2017_NOAA_Drifter"]
    hist = bench[bench["category"] == "Historical_AOML_W_to_E"].set_index("drifter_id")
    assert len(tc) == 3
    assert tc["drogued_at_125h"].all()
    assert hist["drogued_at_125h"].isna().all()
    assert hist.loc["9730688", "drogue_status_transit"] == "uncertain"
    assert hist.loc["145555", "drogue_status_transit"] == "undrogued"

    currents = load_november_currents(df6)
    # Exact documented 0.125° grid coverage [8.25..11.75N, -83.75..-79.25W] (no negative np.arange truncation!)
    assert currents.lats[0] == 8.25 and currents.lats[-1] == 11.75 and len(currents.lats) == 29
    assert currents.lons[0] == -83.75 and currents.lons[-1] == -79.25 and len(currents.lons) == 37
    u_jet, _ = currents.uv(np.array([9.55, 9.65, 9.45]), np.array([-82.2, -82.4, -81.8]))
    assert np.all(u_jet > 0.25)

    # Nearest-edge clamping invariant east of -79.25°W
    u_edge, v_edge = currents.uv(np.array([9.5]), np.array([-79.25]))
    u_oob, v_oob = currents.uv(np.array([9.5]), np.array([-77.5]))
    assert np.allclose(u_oob, u_edge, atol=1e-12)
    assert np.allclose(v_oob, v_edge, atol=1e-12)


def test_small_n_kinematics_drift_coverage_and_bayesian_end_to_end():
    """Directly exercise core simulation, exact grid dimensions, overlap unioning, and empty-box edge case."""
    era5 = load_era5()
    ncep = load_ncep_upper_air()
    etopo = load_etopo()
    gmrt = load_gmrt()
    df6, _ = load_aoml_drifters()
    currents = load_november_currents(df6)
    boxes, _ = load_expedition_boxes()

    fl_tiny = simulate_c54_trajectories(ncep, era5, etopo, n_per_branch=10, seed=7)
    assert len(fl_tiny.end_lat) == 30

    fl = simulate_c54_trajectories(ncep, era5, etopo, n_per_branch=150, seed=42)
    out = summarize_flight_outcomes(fl, etopo).set_index("branch_code")
    assert out.loc["TwoEng_Protti", "sea_impact_pct"] > out.loc["ThreeEng_Protti", "sea_impact_pct"]
    assert out.loc["TwoEng_Protti", "interior_talamanca_gt400m_pct"] <= out.loc["TwoEng_Protti", "all_land_gt400m_pct"]
    assert out.loc["ThreeEng_Protti", "all_land_gt400m_pct"] > out.loc["TwoEng_Protti", "all_land_gt400m_pct"]

    dr = run_drift_inversion(currents, era5, etopo, n_per_anchor=120, seed=42)
    sm = dr.backward_regime == "surface_debris"
    assert float((dr.backward_coastal_contact_frac[sm] >= 0.50).mean()) < 0.05
    fv = dr.forward_validation
    assert np.allclose(fv["stranded_pct"] + fv["floating_pct"], 100.0, atol=1e-6)
    mw = fv[fv["regime"] == "MaeWest_1965"].set_index("candidate_zone")
    assert mw.loc["Exp2_3_Sixaola_Bocas_Shelf", "stranded_pct"] > mw.loc["Corridor_A_MikeRoute_Off_Sixaola_Bocas", "stranded_pct"]

    syn = build_bayesian_synthesis(fl, dr, boxes, etopo, gmrt, ncep)
    # Exact documented 81 x 161 operational grid (no negative np.arange truncation!)
    assert syn.z_m.shape == (81, 161)
    assert syn.lats[0] == 8.70 and syn.lats[-1] == 10.30
    assert syn.lons[0] == -83.60 and syn.lons[-1] == -80.40

    cov = audit_sonar_coverage(boxes, gmrt, syn.lats, syn.lons, syn.posterior_sea_baseline)
    assert abs(float(syn.posterior_sea_baseline.sum()) - 1.0) < 1e-6
    assert abs(float(syn.posterior_land_only.sum()) - 1.0) < 1e-6
    cap_cov = float(cov.loc[cov["expedition"] == "ALL_EXP_1_4", "captured_posterior_pct"].iloc[0])
    cap_syn = float(syn.sensitivity_table.iloc[0]["captured_by_2015_2018_sonar_pct"])
    assert abs(cap_cov - cap_syn) < 0.05
    assert float(syn.priority_boxes["posterior_mass_pct"].sum()) + cap_syn <= 100.05

    # Duplicated overlapping boxes must NOT double-count ALL_EXP_1_4 captured posterior
    dup_cov = audit_sonar_coverage([boxes[0], boxes[0]], gmrt, syn.lats, syn.lons, syn.posterior_sea_baseline)
    single_cap = float(dup_cov.iloc[0]["captured_posterior_pct"])
    union_cap = float(dup_cov.loc[dup_cov["expedition"] == "ALL_EXP_1_4", "captured_posterior_pct"].iloc[0])
    assert abs(union_cap - single_cap) < 1e-6

    # Empty boxes input must succeed cleanly without NameError
    empty_cov = audit_sonar_coverage([], gmrt, syn.lats, syn.lons, syn.posterior_sea_baseline)
    assert "ALL_EXP_1_4" not in set(empty_cov["expedition"])
