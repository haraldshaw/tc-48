"""Unit, sign/symmetry, and archival-invariant tests for geodesy, IGRF-14 1965, and Mike 5."""

from __future__ import annotations

from analysis.geomag import (
    cross_track_and_along_track_nm,
    declination_1965,
    geodesic_fwd,
    geodesic_inv,
    radio_horizon_nm,
)
from analysis.kinematics import (
    DEBRIS_A0,
    DEBRIS_A1,
    HOWARD,
    LIMON,
    M5_MYTH,
    M5_REAL,
    mike5_audit,
    semaphore_radar_cutoff,
)


def test_igrf14_1965_declination_range():
    """Verify IGRF-14 Nov 3, 1965 declination matches verified NOAA DGRF 1965/1970 values."""
    d_how = declination_1965(*HOWARD, alt_km=0.0)
    d_lim = declination_1965(*LIMON, alt_km=0.0)
    assert 2.6 < d_how < 3.1
    assert 4.1 < d_lim < 4.5
    assert d_lim > d_how


def test_geodesic_roundtrip():
    lat2, lon2 = geodesic_fwd(*M5_REAL, 289.18, 126.75)
    az, _, dist = geodesic_inv(*M5_REAL, lat2, lon2)
    assert abs(dist - 126.75) < 1e-4
    assert abs(az - 289.18) < 1e-3


def test_real_mike5_matches_1965_flip_chart():
    """Real FLIP M-5 (09°16'N 81°00'W) must match printed 1965 chart (90 NM @ 286M; 127 NM @ 285M)."""
    df = mike5_audit()
    real = df.iloc[0]
    myth = df.iloc[1]

    assert abs(real["dist_taboga_nm"] - 90.0) < 0.5
    assert abs(real["bearing_taboga_mag_deg"] - 286.0) < 1.0
    assert abs(real["dist_to_limon_nm"] - 127.0) < 0.5
    assert abs(real["bearing_to_limon_mag_deg"] - 285.0) < 1.0
    assert real["t43_34min_avg_gs_kt"] < 165.0

    # Discredited 1968 Panorama M-5 fails every independent check
    assert myth["offset_from_flip_nm"] > 38.0
    assert myth["t43_34min_avg_gs_kt"] > 205.0
    assert abs(real["debris_A0_crosstrack_nm"]) < 2.5
    assert abs(real["debris_A1_crosstrack_nm"]) < 2.0
    assert abs(myth["debris_A0_crosstrack_nm"]) > 10.0


def test_cross_track_sign_and_antisymmetry():
    """Verify explicit right(+), left(-) sign and exact antisymmetry under reversed track."""
    # Going WNW from M5_REAL to LIMON: A1 lies slightly north (RIGHT = positive), A0 slightly south (LEFT = negative)
    xt_a1, at_a1 = cross_track_and_along_track_nm(*M5_REAL, *LIMON, *DEBRIS_A1)
    xt_a0, at_a0 = cross_track_and_along_track_nm(*M5_REAL, *LIMON, *DEBRIS_A0)
    assert 0.0 < at_a0 < at_a1 < 127.0
    assert xt_a1 > 0.0 and xt_a0 < 0.0
    assert abs(xt_a1) < 2.0 and abs(xt_a0) < 2.5

    # Reversing track direction (LIMON -> M5_REAL) MUST negate cross-track sign identically
    xt_a1_rev, _ = cross_track_and_along_track_nm(*LIMON, *M5_REAL, *DEBRIS_A1)
    xt_a0_rev, _ = cross_track_and_along_track_nm(*LIMON, *M5_REAL, *DEBRIS_A0)
    assert abs(xt_a1 + xt_a1_rev) < 0.05
    assert abs(xt_a0 + xt_a0_rev) < 0.05


def test_radio_and_radar_horizon_physics():
    assert abs(radio_horizon_nm(100.0, 0.0) - 12.29) < 0.15
    assert abs(radio_horizon_nm(9500.0, 1500.0) - 167.4) < 2.0
    rad = semaphore_radar_cutoff()
    assert 95.0 < rad["dist_from_semaphore_nm"] < 105.0
    assert abs(rad["dist_past_m5_nm"] - (110.0 - 90.0394)) < 0.05
    assert 2000.0 < rad["min_alt_geometric_43_ft"] < 3500.0
    assert rad["min_alt_with_025deg_tilt_ft"] > rad["min_alt_geometric_43_ft"]
