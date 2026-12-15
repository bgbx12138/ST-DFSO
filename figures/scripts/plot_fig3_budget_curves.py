"""CPU budget curves (Figure 4): Paired percentage improvement of ST-DFSO over ACO, IAFSA and window ILS across 10-120 CPU s."""
import argparse
import csv
from pathlib import Path
import matplotlib.pyplot as plt
import numpy as np

from common_style import CAPS, CONTROL_STYLE, GOAL_LABELS, GOALS, apply_plot_style, save_figure


def load_summary(csv_path: Path):
    rows = {}
    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            key = (r["goal"], r["reference"], int(r["cpu_s"]))
            rows[key] = {
                "mean": float(r["mean_paired_pct"]) if r["mean_paired_pct"] else np.nan,
                "lo": float(r["crossed_ci95_low"]) if r.get("crossed_ci95_low") else np.nan,
                "hi": float(r["crossed_ci95_high"]) if r.get("crossed_ci95_high") else np.nan,
                "usable": int(r["usable_cells"]),
            }
    return rows


def plot_fig3(summary_csv: Path, out_dir: Path, stem: str = "Figure_3_Budget_performance"):
    apply_plot_style()
    data = load_summary(summary_csv)

    fig, axes = plt.subplots(1, 5, figsize=(13.2, 3.0), sharex=True)
    x_pos = np.arange(len(CAPS))
    offsets = {"ILS": 0.0, "IAFSA": -0.07, "ACO": 0.07}

    for idx, (ax, goal) in enumerate(zip(axes, GOALS)):
        ax.axhline(0.0, color="#333333", lw=0.8, ls="-", zorder=1)
        ax.axvline(2.0, color="#BBBBBB", lw=0.8, ls="--", zorder=0)  # 60 CPU s primary mark

        for ref in ("ACO", "IAFSA", "ILS"):
            st = CONTROL_STYLE[ref]
            xs = x_pos + offsets[ref]
            ys = np.array([data.get((goal, ref, c), {}).get("mean", np.nan) for c in CAPS], dtype=float)
            los = np.array([data.get((goal, ref, c), {}).get("lo", np.nan) for c in CAPS], dtype=float)
            his = np.array([data.get((goal, ref, c), {}).get("hi", np.nan) for c in CAPS], dtype=float)

            ax.plot(
                xs, ys,
                label=st["label"] if idx == 0 else None,
                color=st["color"], linestyle=st["ls"], marker=st["marker"],
                markersize=st["ms"], linewidth=st["lw"],
                markerfacecolor=st["mfc"], markeredgecolor=st["mec"],
                zorder=4 if ref == "ILS" else 3,
            )
            valid_ci = np.isfinite(ys) & np.isfinite(los) & np.isfinite(his)
            if np.any(valid_ci):
                yerr = np.vstack([np.maximum(0.0, ys[valid_ci] - los[valid_ci]),
                                  np.maximum(0.0, his[valid_ci] - ys[valid_ci])])
                ax.errorbar(
                    xs[valid_ci], ys[valid_ci], yerr=yerr,
                    fmt="none", ecolor=st["color"], elinewidth=0.9, capsize=2.5, alpha=0.85, zorder=2
                )

        title = f"({chr(97 + idx)}) {GOAL_LABELS[goal]}"
        if goal == "MMC":
            title += " (primary)"
        ax.set_title(title, pad=6)
        ax.set_xticks(x_pos)
        ax.set_xticklabels([str(c) for c in CAPS])
        ax.set_xlabel("CPU budget (s)")
        ax.grid(True, axis="y")

    axes[0].set_ylabel("Mean paired gain (%)")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=3, frameon=False, bbox_to_anchor=(0.5, 1.08))
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    return save_figure(fig, out_dir, stem)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("summary_csv", type=Path)
    p.add_argument("--out-dir", type=Path, required=True)
    p.add_argument("--stem", default="Figure_3_Budget_performance")
    args = p.parse_args()
    png, pdf = plot_fig3(args.summary_csv, args.out_dir, args.stem)
    print(f"Saved: {png} and {pdf}")


if __name__ == "__main__":
    main()
