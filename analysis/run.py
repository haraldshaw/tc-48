"""Single-command reproducible forensic pipeline for TC-48 (November 3, 1965)."""

from __future__ import annotations

import argparse
import sys

from analysis import figures
from analysis.coverage import audit_sonar_coverage, load_expedition_boxes
from analysis.drift import (
    benchmark_drifters,
    load_aoml_drifters,
    load_november_currents,
    run_drift_inversion,
    summarize_drifter_dataset,
)
from analysis.fetch import RESULTS, SOURCES, UpstreamDriftError, prepare, read_manifest, verify_manifest, write_manifest
from analysis.kinematics import (
    mike5_audit,
    semaphore_radar_cutoff,
    simulate_c54_trajectories,
    summarize_flight_outcomes,
)
from analysis.synthesis import build_bayesian_synthesis
from analysis.terrain import load_etopo, load_gmrt, load_land_geometry
from analysis.weather import load_era5, load_ncep_upper_air, summarize_nov3_weather
from analysis.web_export import export_web_bundle


def main(argv: list[str] | None = None) -> None:
    if not __debug__:
        raise RuntimeError("Run with assertions enabled to verify published research outputs.")

    parser = argparse.ArgumentParser(description="Reproducible forensic pipeline for TC-48 (1965).")
    parser.add_argument(
        "--update-manifest",
        action="store_true",
        help="Recompute and overwrite results/sources.sha256 from current cache instead of verifying against it.",
    )
    parser.add_argument(
        "--allow-upstream-drift",
        action="store_true",
        help="Warn rather than abort if a live public dataset changed relative to results/sources.sha256.",
    )
    args = parser.parse_args(argv)

    RESULTS.mkdir(parents=True, exist_ok=True)
    manifest_path = RESULTS / "sources.sha256"
    # Fail fast on missing, empty, duplicate, or incomplete manifest BEFORE any network download
    if not args.update_manifest:
        expected = read_manifest(manifest_path)
        if not expected:
            raise RuntimeError(
                "Input manifest is empty (fail-closed verification requires hashes for all active inputs)."
            )
        missing_from_manifest = sorted(set(SOURCES) - set(expected))
        unexpected_in_manifest = sorted(set(expected) - set(SOURCES))
        if missing_from_manifest or unexpected_in_manifest:
            raise RuntimeError(
                "Input manifest coverage mismatch (fail-closed verification aborted): "
                f"missing_from_manifest={missing_from_manifest}, unexpected_in_manifest={unexpected_in_manifest}"
            )

    paths = prepare()
    if args.update_manifest:
        write_manifest(paths, manifest_path)
    else:
        try:
            verify_manifest(paths, manifest_path)
        except UpstreamDriftError as exc:
            if args.allow_upstream_drift:
                print(f"WARNING (--allow-upstream-drift): {exc}", file=sys.stderr)
            else:
                raise

    era5 = load_era5()
    ncep = load_ncep_upper_air()
    etopo = load_etopo()
    gmrt = load_gmrt()
    land_geom, _ = load_land_geometry()
    df6, df1 = load_aoml_drifters()
    currents = load_november_currents(df6)
    boxes, _ = load_expedition_boxes()

    # 1. Geodesy & Mike 5 audit
    mike_df = mike5_audit()
    mike_df.to_csv(RESULTS / "mike5_comparison.csv", index=False, float_format="%.4f")
    assert abs(mike_df.iloc[0]["dist_taboga_nm"] - 90.04) < 0.25
    assert abs(mike_df.iloc[0]["dist_to_limon_nm"] - 126.75) < 0.35
    assert abs(mike_df.iloc[1]["offset_from_flip_nm"] - 38.07) < 0.35

    # 2. Real Nov 3, 1965 weather summary (including 500 hPa vertical velocity omega)
    wx_df = summarize_nov3_weather(era5, ncep)
    wx_df.to_csv(RESULTS / "weather_nov3_1965.csv", index=False, float_format="%.3f")

    # 3. NOAA AOML Drifter dataset summary & benchmark (incl. TC-48's 3 Oct 31, 2017 drifters)
    drifter_summary = summarize_drifter_dataset(df6, df1)
    drifter_summary.to_csv(RESULTS / "drifter_dataset_summary.csv", index=False, float_format="%.4f")
    bench_df = benchmark_drifters(df6, df1)
    bench_df.to_csv(RESULTS / "drifter_benchmark.csv", index=False, float_format="%.4f")
    assert (bench_df["category"] == "TC48_Oct31_2017_NOAA_Drifter").sum() == 3

    # 4. C-54G Aerodynamic Monte Carlo (12,000 trajectories) & branch outcomes
    flight = simulate_c54_trajectories(ncep, era5, etopo, n_per_branch=4000, seed=19651103)
    flight_outcomes = summarize_flight_outcomes(flight, etopo)
    flight_outcomes.to_csv(RESULTS / "flight_branch_outcomes.csv", index=False, float_format="%.4f")

    # 5. 1965 Lagrangian Drift Inversion & Forward Validation (floating-only & stranded separated)
    drift = run_drift_inversion(currents, era5, etopo, n_per_anchor=1600, seed=19651108)
    drift.forward_validation.to_csv(RESULTS / "drift_forward_validation.csv", index=False, float_format="%.4f")

    # 6. Joint Bayesian Synthesis, Sensitivity & Disjoint Priority Boxes
    syn = build_bayesian_synthesis(flight, drift, boxes, etopo, gmrt, ncep)
    cov_df = audit_sonar_coverage(boxes, gmrt, syn.lats, syn.lons, syn.posterior_sea_baseline)
    cov_df.to_csv(RESULTS / "sonar_coverage_audit.csv", index=False, float_format="%.4f")
    syn.priority_boxes.to_csv(RESULTS / "priority_search_boxes.csv", index=False, float_format="%.4f")
    syn.sensitivity_table.to_csv(RESULTS / "model_sensitivity.csv", index=False, float_format="%.4f")

    # Strict cross-table consistency assertions
    cap_cov = float(cov_df.loc[cov_df["expedition"] == "ALL_EXP_1_4", "captured_posterior_pct"].iloc[0])
    cap_syn = float(syn.sensitivity_table.iloc[0]["captured_by_2015_2018_sonar_pct"])
    assert abs(cap_cov - cap_syn) < 0.05, f"Coverage mismatch: {cap_cov:.3f}% vs {cap_syn:.3f}%"
    assert syn.priority_boxes["posterior_mass_pct"].sum() + cap_syn <= 100.01

    # 7. Render all 6 publication figures dynamically from verified dataframes
    figs = [
        figures.plate_01_mike5(mike_df, etopo, land_geom),
        figures.plate_02_timeline_kinematics(flight_outcomes, etopo),
        figures.plate_03_weather_drifters(era5, ncep, df6, df1, bench_df, drifter_summary, land_geom),
        figures.plate_04_drift_inversion(drift, syn, currents, drifter_summary, land_geom),
        figures.plate_05_bathymetry_gaps(boxes, cov_df, gmrt, syn, land_geom),
        figures.plate_06_bayesian_targets(syn, boxes, land_geom),
    ]

    # 8. Export pipeline-verified interactive web bundle into docs/data/
    web_json = export_web_bundle(
        mike_df=mike_df,
        wx_df=wx_df,
        era5=era5,
        ncep=ncep,
        drifter_summary=drifter_summary,
        bench_df=bench_df,
        df1=df1,
        flight_outcomes=flight_outcomes,
        drift=drift,
        syn=syn,
        boxes=boxes,
        cov_df=cov_df,
        etopo=etopo,
        gmrt=gmrt,
        land_geom=land_geom,
    )

    print(f"Verified radar cutoff: {semaphore_radar_cutoff()}")
    print(f"Total 2015-2018 sonar captured posterior: {cap_cov:.2f}% (missed: {100.0 - cap_cov:.2f}%)")
    print(f"Top 3 disjoint priority boxes capture: {syn.priority_boxes.iloc[:3]['posterior_mass_pct'].sum():.2f}%")
    print(f"Generated {len(figs)} figures, 9 verified tables in {RESULTS}, and web bundle {web_json}.")


if __name__ == "__main__":
    main()
