"""Recreate result panels from the public tables and the native two-case bundle.

Run without options for all supported figures. No simulation, download or database
is needed. The geographical trajectory plates require separate archive inputs.
"""

import argparse
import csv
from pathlib import Path

import matplotlib as mpl

mpl.use("Agg")

from common_style import DATA, S2, open_csv
from generate_stage32_official import cross_objectives
from plot_fig3_budget_curves import plot_fig3
from plot_fig7_dual_case import DEFAULT_BUNDLE, plot_fig7
from plot_fig9_ablation_forest import plot_fig9
from plot_mmc_panels import make as mmc_panels
from plot_route_summary import make as route_summary


def cross_data(source):
    """Use each case's single input route for all matched seeds."""
    aliases = {"ST-DFSO": "CB", "window ILS": "ILS"}
    rows, inputs, keys = [], {}, set()
    with open_csv(source) as handle:
        for row in csv.DictReader(handle):
            case = row["case_id"]
            if row["arm"] == "Input":
                if case in inputs:
                    raise ValueError(f"More than one input route for {case}")
                inputs[case] = row
            elif row["cpu_s"] in ("60", "120"):
                row["arm"] = aliases.get(row["arm"], row["arm"])
                key = (case, row["seed"], row["goal"], row["arm"], row["cpu_s"])
                if row["observation_status"] != "verified" or key in keys:
                    raise ValueError(f"Missing or duplicate observation for {key}")
                keys.add(key)
                rows.append(row)
    if len(inputs) != 72 or len(rows) != 14400 or inputs.keys() != {k[0] for k in keys}:
        raise ValueError(
            "Expected 72 input routes and 14,400 observations across 60 and 120 CPU s."
        )
    return rows, inputs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=Path("work/figures"))
    parser.add_argument("--csv", type=Path, default=S2, help="S2 in .csv or .csv.gz format")
    parser.add_argument(
        "--figure",
        choices=("all", "4", "5", "7", "8", "9", "summary"),
        default="all",
        help="5 includes S1 and 8 includes S2",
    )
    args = parser.parse_args()
    out = args.out_dir
    tasks = {
        "4": lambda: plot_fig3(DATA / "comparison_summary.csv", out, "Figure_4"),
        "5": lambda: mmc_panels(args.csv, out),
        "7": lambda: plot_fig7(DEFAULT_BUNDLE, out, "Figure_7"),
        "8": lambda: cross_objectives(
            *cross_data(args.csv), out, out, stems=("Figure_8", "Figure_S2")
        ),
        "9": lambda: plot_fig9(DATA / "ablation_summary.csv", out, "Figure_9"),
        "summary": lambda: route_summary(args.csv, out),
    }
    for name, render in tasks.items():
        if args.figure in ("all", name):
            print("Rendering", name, flush=True)
            with mpl.rc_context():
                render()
    print(f"PNG and PDF figures saved in {out}")


if __name__ == "__main__":
    main()
