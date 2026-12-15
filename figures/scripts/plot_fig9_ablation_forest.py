"""Fig. 9: Two-regime ablation horizontal forest plot (Stage 33 Plan A+, 648 runs).

Unified Okabe-Ito encoding matching manuscript Fig. 4-8:
  - 60 CPU s  : #e66100 filled circle (mean) + horizontal 95% CI + open diamond (median)
  - 120 CPU s : #303030 filled square (mean) + horizontal 95% CI + open diamond (median)
Positive values indicate complete ST-DFSO outperforms the ablated variant.
"""
import os
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_v] = "1"

import argparse
import csv
from pathlib import Path
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np

from common_style import apply_plot_style, save_figure

LABELS = {
    "no_wave_init": "−Initial trials",
    "no_early_insp": "−Periodic check",
    "no_early_both": "−Both early",
    "no_LL": "−LL",
    "no_AV": "−AV",
    "no_FG": "−FG",
    "no_ER": "−ER",
    "CORE": "CORE (all 4 off)",
    "no_personal": "−Personal pref.",
    "no_shared": "−Shared pref.",
}


def load_summary(csv_path: Path):
    data = {}
    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if not r.get("mean_paired_pct"):
                continue
            data[(r["variant"], r["goal"], int(r["cpu_s"]))] = (
                float(r["mean_paired_pct"]),
                float(r["median_cell_pct"]),
                float(r["ci95_low"]),
                float(r["ci95_high"]),
                f"{r['wins']}/{r['ties']}/{r['losses']}",
            )
    return data


def _draw_forest(ax, rows, data, xlim, xlabel, title):
    """rows: list of (variant_key, goal_key, display_label)."""
    ax.axvline(0.0, color="#333333", lw=0.9, ls="--", zorder=1)
    y = np.arange(len(rows), dtype=float)
    for idx, (var, g, _) in enumerate(rows):
        # 60 s slightly above, 120 s slightly below
        for dy, cap, col, mk, mfc in (
            (-0.15, 60, "#e66100", "o", "#e66100"),
            (+0.15, 120, "#303030", "s", "#303030"),
        ):
            rec = data.get((var, g, cap))
            if not rec:
                continue
            mn, med, lo, hi, _ = rec
            yi = idx + dy
            ax.plot([lo, hi], [yi, yi], color=col, lw=1.6, zorder=3)
            ax.plot([lo, lo], [yi - 0.06, yi + 0.06], color=col, lw=1.2, zorder=3)
            ax.plot([hi, hi], [yi - 0.06, yi + 0.06], color=col, lw=1.2, zorder=3)
            ax.scatter([mn], [yi], marker=mk, s=34, color=col, edgecolors=col, zorder=5)
            ax.scatter([med], [yi], marker="D", s=24, facecolors="white", edgecolors=col, lw=1.0, zorder=4)
            # Flag CI strictly > 0 with clean '+' annotation? Actually highlight background strip or label
            if lo > 0:
                ax.axhspan(idx - 0.42, idx + 0.42, color="#FFF3E8", alpha=0.35, zorder=0)

    ax.set_yticks(y)
    ax.set_yticklabels([r[2] for r in rows], fontsize=8.5)
    ax.invert_yaxis()
    ax.set_xlim(*xlim)
    ax.set_xlabel(xlabel, fontsize=8.8)
    ax.set_title(title, loc="left", pad=6, fontweight="bold", fontsize=9.3)
    ax.grid(True, axis="x", alpha=0.5)
    for sep_y in [i - 0.5 for i in range(1, len(rows)) if rows[i][1] != rows[i - 1][1]]:
        ax.axhline(sep_y, color="#CCCCCC", lw=0.7, ls="-", zorder=0.5)


def plot_fig9(summary_csv: Path, out_dir: Path, stem: str = "Preview_Fig9_Ablation_forest"):
    apply_plot_style()
    data = load_summary(summary_csv)

    rows_a = [
        ("no_wave_init", "MMC", r"$\mathit{MMC}$: −Initial trials"),
        ("no_early_insp", "MMC", r"$\mathit{MMC}$: −Periodic check"),
        ("no_early_both", "MMC", r"$\mathit{MMC}$: −Both early"),
        ("no_wave_init", "CEV", r"$\mathit{CEV}$: −Initial trials"),
        ("no_early_insp", "CEV", r"$\mathit{CEV}$: −Periodic check"),
        ("no_early_both", "CEV", r"$\mathit{CEV}$: −Both early"),
        ("no_wave_init", "CC", r"$\mathit{CC}$: −Initial trials"),
        ("no_early_insp", "CC", r"$\mathit{CC}$: −Periodic check"),
        ("no_early_both", "CC", r"$\mathit{CC}$: −Both early"),
    ]
    rows_b = [
        ("no_wave_init", "VT", r"$\mathit{VT}$: −Initial trials"),
        ("no_early_insp", "VT", r"$\mathit{VT}$: −Periodic check"),
        ("no_wave_init", "EC", r"$\mathit{EC}$: −Initial trials"),
        ("no_early_insp", "EC", r"$\mathit{EC}$: −Periodic check"),
    ]
    rows_c = [(v, "VT", LABELS[v]) for v in ("no_LL", "no_AV", "no_FG", "no_ER", "CORE", "no_personal", "no_shared")]
    rows_d = [(v, "EC", LABELS[v]) for v in ("no_LL", "no_AV", "no_FG", "no_ER", "CORE", "no_personal", "no_shared")]

    fig = plt.figure(figsize=(11.6, 8.6))
    gs = fig.add_gridspec(2, 2, height_ratios=[1.18, 1.0], hspace=0.33, wspace=0.32, left=0.14, right=0.97, top=0.90, bottom=0.07)
    ax_a = fig.add_subplot(gs[0, 0])
    ax_b = fig.add_subplot(gs[0, 1])
    ax_c = fig.add_subplot(gs[1, 0])
    ax_d = fig.add_subplot(gs[1, 1])

    _draw_forest(ax_a, rows_a, data, (-1.8, 22.0), "Complete ST-DFSO advantage (%)", r"(a) Early local operators — $\mathit{MMC}$, $\mathit{CEV}$, $\mathit{CC}$")
    _draw_forest(ax_b, rows_b, data, (-0.7, 0.7), "Complete ST-DFSO advantage (%)", r"(b) Early local operators — $\mathit{VT}$, $\mathit{EC}$")
    _draw_forest(ax_c, rows_c, data, (-0.7, 1.9), "Complete ST-DFSO advantage (%)", r"(c) Multi-iteration swarm & Eq. (7) — $\mathit{VT}$")
    _draw_forest(ax_d, rows_d, data, (-0.7, 1.9), "Complete ST-DFSO advantage (%)", r"(d) Multi-iteration swarm & Eq. (7) — $\mathit{EC}$")

    handles = [
        Line2D([0], [0], color="#e66100", marker="o", ms=5.8, lw=1.6, mfc="#e66100", label="60 CPU s: mean & 95% CI"),
        Line2D([0], [0], color="#303030", marker="s", ms=5.5, lw=1.6, mfc="#303030", label="120 CPU s: mean & 95% CI"),
        Line2D([0], [0], color="#444444", marker="D", ms=4.8, lw=0, mfc="white", label="Median (open diamond)"),
        mpl.patches.Patch(facecolor="#FFF3E8", edgecolor="#e66100", lw=0.6, label="Shaded row: 95% CI > 0"),
    ]
    fig.legend(handles=handles, loc="upper center", ncol=4, frameon=False, bbox_to_anchor=(0.54, 0.975), fontsize=8.5, columnspacing=1.2)
    return save_figure(fig, out_dir, stem)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "ablation_summary_csv",
        type=Path,
        nargs="?",
        default=Path(__file__).resolve().parents[2] / "data" / "ablation_summary.csv",
    )
    p.add_argument("--out-dir", type=Path, required=True)
    p.add_argument("--stem", default="Figure_9_Ablation_forest")
    args = p.parse_args()
    p_png, p_pdf = plot_fig9(args.ablation_summary_csv, args.out_dir, args.stem)
    print("OK:", p_png, p_pdf)


if __name__ == "__main__":
    main()
