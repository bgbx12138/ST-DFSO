"""Run the plotting scripts for the supplied formal export, case bundle and ablation CSV."""
import argparse
import csv
import json
import tempfile
from pathlib import Path
import numpy as np

from common_style import CAPS, GOALS, PERIODS, ROUTES
from plot_fig3_budget_curves import plot_fig3
from plot_fig4_route_season_matrix import plot_fig4
from plot_fig5_dual_case_physics import plot_fig5
from plot_fig6_cross_objective_physics import plot_fig6
from plot_fig7_ablation import VARIANTS, plot_fig7


def run_demo_synthetic(out_dir: Path):
    rng = np.random.default_rng(42)
    with tempfile.TemporaryDirectory() as tmp:
        tdir = Path(tmp)
        # 1. Synthetic comparison_summary.csv
        sum_csv = tdir / "comparison_summary.csv"
        with sum_csv.open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["goal", "reference", "cpu_s", "mean_paired_pct",
                                              "crossed_ci95_low", "crossed_ci95_high", "usable_cells"])
            w.writeheader()
            for g in GOALS:
                base = {"VT": 0.6, "EC": 0.6, "MMC": 7.0, "CEV": 6.5, "CC": 5.5}[g]
                for ref, scale in (("ILS", 1.0), ("IAFSA", 1.15), ("ACO", 1.3)):
                    for cap in CAPS:
                        m = base * scale * (0.75 + 0.0025 * cap)
                        w.writerow(dict(goal=g, reference=ref, cpu_s=cap, mean_paired_pct=f"{m:.3f}",
                                        crossed_ci95_low=f"{m-1.1:.3f}", crossed_ci95_high=f"{m+1.1:.3f}", usable_cells=72))

        # 2. Synthetic route_event_means.csv
        re_csv = tdir / "route_event_means.csv"
        with re_csv.open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["goal", "reference", "cpu_s", "route_id", "period", "window", "mean_paired_pct"])
            w.writeheader()
            for cap in (60, 120):
                for rt in ROUTES:
                    for per in PERIODS:
                        for win in ("A", "B", "C"):
                            val = rng.normal(7.0 if rt != "R02" else 0.15, 4.5 if rt != "R02" else 0.35)
                            w.writerow(dict(goal="MMC", reference="ILS", cpu_s=cap, route_id=rt, period=per,
                                            window=win, mean_paired_pct=f"{val:.3f}"))

        # 3. Synthetic case_bundle.json for Fig 5
        bundle = {"cases": []}
        for title, lon_b, lat_b, delta in (
            ("(a) Strong-advantage corridor (demo R05)", [-81, -68], [24, 41], -0.45),
            ("(b) Near-tie corridor (demo R03)", [121, 133], [14, 33], +0.02),
        ):
            t = np.linspace(0, 1, 25)
            lon0 = np.linspace(lon_b[0] + 1.5, lon_b[1] - 1.5, 25)
            lat0 = np.linspace(lat_b[0] + 1.5, lat_b[1] - 1.5, 25)
            hm0 = 1.8 + 1.4 * np.outer(np.sin(np.linspace(0, np.pi, 30)), np.cos(np.linspace(-1, 1, 30)))
            dist = np.linspace(0, 1050, 25)
            roll0 = 1.6 + 0.9 * np.sin(np.pi * t)
            bundle["cases"].append({
                "title": title, "lon_bounds": lon_b, "lat_bounds": lat_b, "hm0_grid": hm0.tolist(),
                "tracks": {
                    "initial": np.column_stack([lon0, lat0]).tolist(),
                    "ILS": np.column_stack([lon0 + 0.4 * np.sin(np.pi * t), lat0]).tolist(),
                    "CB": np.column_stack([lon0 + 0.9 * np.sin(np.pi * t), lat0]).tolist(),
                },
                "profiles": {
                    "initial": {"cum_nm": dist.tolist(), "roll_sd_deg": roll0.tolist(), "hm0_m": (2.5 + 0.8 * np.sin(np.pi * t)).tolist()},
                    "ILS": {"cum_nm": dist.tolist(), "roll_sd_deg": (roll0 - 0.15).tolist(), "hm0_m": (2.4 + 0.7 * np.sin(np.pi * t)).tolist()},
                    "CB": {"cum_nm": dist.tolist(), "roll_sd_deg": (roll0 - 0.15 + delta).tolist(), "hm0_m": (2.2 + 0.6 * np.sin(np.pi * t)).tolist()},
                }
            })
        b_json = tdir / "demo_cases.json"
        b_json.write_text(json.dumps(bundle), encoding="utf-8")

        # 4. Synthetic paired_differences.csv & route_observations.csv for Fig 6
        obs_csv = tdir / "route_observations.csv"
        pair_csv = tdir / "paired_differences.csv"
        with obs_csv.open("w", encoding="utf-8-sig", newline="") as fo, pair_csv.open("w", encoding="utf-8-sig", newline="") as fp:
            wo = csv.DictWriter(fo, fieldnames=["case_id", "seed", "goal", "arm", "kind", "cpu_s", "observation_status",
                                                "time_h", "energy_GJ", "MMC", "CEV", "CC", "distance_nm"])
            wp = csv.DictWriter(fp, fieldnames=["case_id", "seed", "goal", "arm", "reference", "cpu_s", "method_status",
                                                "reference_status", "difference_time_h", "difference_energy_GJ",
                                                "difference_MMC", "difference_CEV", "difference_CC", "difference_distance_nm",
                                                "difference_roll_SD_deg", "difference_yaw_SD_deg", "difference_time_min"])
            wo.writeheader()
            wp.writeheader()
            for c in ("R01_JUL25_A", "R03_DEC25_B", "R05_JUL25_B"):
                for g in GOALS:
                    wo.writerow(dict(case_id=c, seed=1, goal=g, arm="ILS", kind="budget", cpu_s=60,
                                     observation_status="verified", time_h=58.0, energy_GJ=2100.0, MMC=0.35,
                                     CEV=360.0, CC=480.0, distance_nm=1050.0))
                    wp.writerow(dict(case_id=c, seed=1, goal=g, arm="CB", reference="ILS", cpu_s=60,
                                     method_status="verified", reference_status="verified",
                                     difference_time_h=-0.2 if g in ("VT", "EC") else 0.03,
                                     difference_energy_GJ=-8.0 if g in ("VT", "EC") else 1.2,
                                     difference_MMC=-0.025 if g in ("MMC", "CEV", "CC") else -0.002,
                                     difference_CEV=-26.0 if g in ("MMC", "CEV", "CC") else -2.0,
                                     difference_CC=-24.0, difference_distance_nm=-0.5 if g in ("VT", "EC") else 1.1,
                                     difference_roll_SD_deg=float(rng.normal(-0.09, 0.04)),
                                     difference_yaw_SD_deg=float(rng.normal(-0.04, 0.02)),
                                     difference_time_min=float(rng.normal(1.5, 4.0))))

        # 5. Synthetic ablation_summary.csv for Fig 7
        ab_csv = tdir / "ablation_summary.csv"
        with ab_csv.open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["variant", "goal", "cpu_s", "mean_paired_pct", "ci95_low", "ci95_high"])
            w.writeheader()
            for v in VARIANTS:
                for g in GOALS:
                    for cap in (60, 120):
                        m = float(rng.uniform(0.3, 4.5))
                        w.writerow(dict(variant=v, goal=g, cpu_s=cap, mean_paired_pct=f"{m:.2f}",
                                        ci95_low=f"{m-0.7:.2f}", ci95_high=f"{m+0.7:.2f}"))

        for fn, args in (
            (plot_fig3, (sum_csv, out_dir, "DEMO_Fig3")),
            (plot_fig4, (re_csv, out_dir, "DEMO_Fig4")),
            (plot_fig5, (b_json, out_dir, "DEMO_Fig5")),
            (plot_fig6, (pair_csv, obs_csv, out_dir, 60, "DEMO_Fig6")),
            (plot_fig7, (ab_csv, out_dir, "DEMO_Fig7")),
        ):
            png, pdf = fn(*args)
            print("Demo OK:", png.name, "|", pdf.name)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--export-dir", type=Path, help="formal_export directory from export_routes.py --replay --final")
    p.add_argument("--case-bundle", type=Path, help="JSON bundle for Fig. 5 dual-case physical breakdown")
    p.add_argument("--ablation-csv", type=Path, help="Summary CSV for Fig. 7 unified stage-29 ablation")
    p.add_argument("--out-dir", type=Path, required=True)
    p.add_argument("--demo-synthetic", action="store_true", help="Smoke-test all 5 scripts on synthetic CSVs")
    args = p.parse_args()

    if args.demo_synthetic:
        run_demo_synthetic(args.out_dir)
        return

    if args.export_dir:
        stats_dir = args.export_dir / "statistics"
        plot_fig3(stats_dir / "comparison_summary.csv", args.out_dir)
        plot_fig4(stats_dir / "route_event_means.csv", args.out_dir)
        plot_fig6(args.export_dir / "paired_differences.csv", args.export_dir / "route_observations.csv", args.out_dir, cpu_s=60)
    if args.case_bundle:
        plot_fig5(args.case_bundle, args.out_dir)
    if args.ablation_csv:
        plot_fig7(args.ablation_csv, args.out_dir)


if __name__ == "__main__":
    main()
