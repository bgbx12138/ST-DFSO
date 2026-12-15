"""Optional ablation comparison: Two-group ablation effects (Plan A+, 648 runs) at 60 and 120 CPU s.

Expected CSV columns: variant, goal, cpu_s, mean_paired_pct, ci95_low, ci95_high
Positive values indicate that the complete ST-DFSO outperforms the ablated variant.
"""
import argparse
import csv
from pathlib import Path
import matplotlib.gridspec as gridspec
import matplotlib.pyplot as plt
import numpy as np

from common_style import GOAL_LABELS, GOALS, apply_plot_style, save_figure

EARLY_VARIANTS_ALL = ("no_wave_init", "no_early_insp")
EARLY_VARIANTS_HYDRO = ("no_wave_init", "no_early_insp", "no_early_both")
SWARM_VARIANTS = ("no_LL", "no_AV", "no_FG", "no_ER", "CORE", "no_personal", "no_shared")

VARIANT_LABELS = {
    "no_wave_init": "−Initial trials",
    "no_early_insp": "−Periodic check",
    "no_early_both": "−Both early",
    "no_LL": "−LL",
    "no_AV": "−AV",
    "no_FG": "−FG",
    "no_ER": "−ER",
    "CORE": "CORE",
    "no_personal": "−Personal",
    "no_shared": "−Shared",
}


def load_ablation(csv_path: Path):
    data = {}
    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if not r.get("mean_paired_pct"):
                continue
            data[(r["variant"], r["goal"], int(r["cpu_s"]))] = (
                float(r["mean_paired_pct"]),
                float(r["ci95_low"]) if r.get("ci95_low") else np.nan,
                float(r["ci95_high"]) if r.get("ci95_high") else np.nan,
            )
    return data


def _draw_bars(ax, variants, goal, data, show_legend=False):
    x = np.arange(len(variants))
    width = 0.35
    ax.axhline(0.0, color="#222222", lw=0.8)
    for offset, cap, color, hatch, lbl in (
        (-width / 2, 60, "#1B365D", None, "60 CPU s"),
        (+width / 2, 120, "#D9D9D9", "///", "120 CPU s"),
    ):
        vals = np.array([data.get((v, goal, cap), (np.nan, np.nan, np.nan))[0] for v in variants])
        los = np.array([data.get((v, goal, cap), (np.nan, np.nan, np.nan))[1] for v in variants])
        his = np.array([data.get((v, goal, cap), (np.nan, np.nan, np.nan))[2] for v in variants])
        ax.bar(
            x + offset, vals, width=width,
            color=color, edgecolor="#1B365D", linewidth=0.8, hatch=hatch,
            label=lbl if show_legend else None, zorder=3,
        )
        valid = np.isfinite(vals) & np.isfinite(los) & np.isfinite(his)
        if np.any(valid):
            yerr = np.vstack([
                np.maximum(0.0, vals[valid] - los[valid]),
                np.maximum(0.0, his[valid] - vals[valid]),
            ])
            ax.errorbar(
                x[valid] + offset, vals[valid], yerr=yerr, fmt="none",
                ecolor="#111111", elinewidth=0.8, capsize=2.0, zorder=4,
            )
    ax.set_xticks(x)
    ax.set_xticklabels([VARIANT_LABELS[v] for v in variants], rotation=28, ha="right")
    ax.grid(True, axis="y")


def plot_fig7(ablation_csv: Path, out_dir: Path, stem: str = "Figure_7_Ablation"):
    apply_plot_style()
    data = load_ablation(ablation_csv)

    fig = plt.figure(figsize=(12.6, 6.2))
    outer = gridspec.GridSpec(2, 1, height_ratios=[1.0, 1.0], hspace=0.52)

    # Row 1: Early local search variants across all 5 objectives (width proportional to bar count)
    gs_top = gridspec.GridSpecFromSubplotSpec(1, 5, subplot_spec=outer[0], width_ratios=[2.2, 2.2, 3.0, 3.0, 3.0], wspace=0.34)
    top_axes = []
    for idx, goal in enumerate(GOALS):
        ax = fig.add_subplot(gs_top[0, idx])
        variants = EARLY_VARIANTS_ALL if goal in ("VT", "EC") else EARLY_VARIANTS_HYDRO
        _draw_bars(ax, variants, goal, data, show_legend=(idx == 0))
        ax.set_title(f"({chr(97 + idx)}) {GOAL_LABELS[goal]}", pad=5)
        top_axes.append(ax)
    top_axes[0].set_ylabel("Complete ST-DFSO gain (%)")

    # Row 2: Iterative swarm & Eq. (7) route-record variants on VT and EC
    gs_bot = gridspec.GridSpecFromSubplotSpec(1, 2, subplot_spec=outer[1], wspace=0.22)
    bot_axes = []
    for idx, goal in enumerate(("VT", "EC")):
        ax = fig.add_subplot(gs_bot[0, idx])
        _draw_bars(ax, SWARM_VARIANTS, goal, data, show_legend=False)
        ax.set_title(f"({chr(102 + idx)}) {GOAL_LABELS[goal]} — iterative swarm and route-record preferences", pad=5)
        bot_axes.append(ax)
    bot_axes[0].set_ylabel("Complete ST-DFSO gain (%)")

    handles, labels = top_axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=2, frameon=False, bbox_to_anchor=(0.5, 0.995))
    fig.subplots_adjust(left=0.065, right=0.985, top=0.90, bottom=0.12)
    return save_figure(fig, out_dir, stem)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("ablation_csv", type=Path)
    p.add_argument("--out-dir", type=Path, required=True)
    p.add_argument("--stem", default="Figure_7_Ablation")
    args = p.parse_args()
    png, pdf = plot_fig7(args.ablation_csv, args.out_dir, args.stem)
    print(f"Saved: {png} and {pdf}")


if __name__ == "__main__":
    main()
