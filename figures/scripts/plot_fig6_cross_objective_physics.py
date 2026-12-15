"""Optional response comparison: Cross-objective trade-offs and natural physical-unit differences at 60 CPU s.

Reads paired_differences.csv produced by analysis/export_routes.py --replay --final.
Panel (a): 5x6 cross-objective paired percentage difference (ST-DFSO vs window ILS) across VT, EC, MMC, CEV, CC, Distance.
Panel (b): Natural physical-unit paired differences (ST-DFSO minus window ILS) for MMC-optimised routes:
           roll SD (deg), yaw SD (deg), voyage time (min), energy (GJ), and route length (nm).
"""
import argparse
import csv
from collections import defaultdict
from pathlib import Path
from statistics import mean
import matplotlib.pyplot as plt
import numpy as np

from common_style import GOAL_LABELS, GOALS, apply_plot_style, save_figure

CROSS_METRICS = [
    ("VT", "difference_time_h", "time_h", r"$\mathit{VT}$"),
    ("EC", "difference_energy_GJ", "energy_GJ", r"$\mathit{EC}$"),
    ("MMC", "difference_MMC", "MMC", r"$\mathit{MMC}$"),
    ("CEV", "difference_CEV", "CEV", r"$\mathit{CEV}$"),
    ("CC", "difference_CC", "CC", r"$\mathit{CC}$"),
    ("DIST", "difference_distance_nm", "distance_nm", "Dist."),
]


def load_cross_and_physical(paired_csv: Path, obs_csv: Path, cpu_s: int = 60, reference: str = "ILS"):
    # Index reference absolute values from route_observations.csv so relative % cross-objective diffs are exact
    ref_vals = {}
    with obs_csv.open("r", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if r["kind"] == "budget" and int(r["cpu_s"]) == cpu_s and r["arm"] == reference and r["observation_status"] == "verified":
                k = (r["case_id"], int(r["seed"]), r["goal"])
                ref_vals[k] = {m_col: float(r[m_col]) for _, _, m_col, _ in CROSS_METRICS}

    cross_cells = defaultdict(list)  # (opt_goal, eval_code, case_id) -> list of % gains (positive = CB lower)
    phys_cells = defaultdict(list)   # (field, case_id) -> list of (CB - ref) under MMC

    phys_fields = ("difference_roll_SD_deg", "difference_yaw_SD_deg", "difference_time_min",
                   "difference_energy_GJ", "difference_distance_nm")

    with paired_csv.open("r", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if r["arm"] != "CB" or r["reference"] != reference or int(r["cpu_s"]) != cpu_s:
                continue
            if r["method_status"] != "verified" or r["reference_status"] != "verified":
                continue
            k = (r["case_id"], int(r["seed"]), r["goal"])
            rv = ref_vals.get(k)
            if rv is None:
                continue
            for code, diff_col, abs_col, _ in CROSS_METRICS:
                diff = float(r[diff_col])  # CB - ref
                base = rv[abs_col]
                if base > 0:
                    cross_cells[(r["goal"], code, r["case_id"])].append(-100.0 * diff / base)
            if r["goal"] == "MMC":
                for pf in phys_fields:
                    phys_cells[(pf, r["case_id"])].append(float(r[pf]))

    # Equal-weight mean across cases (matching registered estimand)
    mat = np.full((len(GOALS), len(CROSS_METRICS)), np.nan)
    for i, g in enumerate(GOALS):
        for j, (code, _, _, _) in enumerate(CROSS_METRICS):
            c_means = [mean(vs) for (og, ec, _), vs in cross_cells.items() if og == g and ec == code and vs]
            if c_means:
                mat[i, j] = mean(c_means)

    phys_case_means = {}
    for pf in phys_fields:
        phys_case_means[pf] = [mean(vs) for (f_name, _), vs in phys_cells.items() if f_name == pf and vs]
    return mat, phys_case_means


def plot_fig6(paired_csv: Path, obs_csv: Path, out_dir: Path, cpu_s: int = 60, stem: str = "Figure_6_Cross_objective_physics"):
    apply_plot_style()
    mat, phys = load_cross_and_physical(paired_csv, obs_csv, cpu_s=cpu_s, reference="ILS")

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 4.3), gridspec_kw={"width_ratios": [1.22, 1.0], "wspace": 0.62})

    vmax = np.nanmax(np.abs(mat))
    vmax = max(5.0, float(np.ceil(vmax / 2.0) * 2.0)) if np.isfinite(vmax) else 10.0
    cmap = plt.get_cmap("RdBu_r").copy()
    cmap.set_bad(color="#F0F0F0")

    im = ax1.imshow(mat, cmap=cmap, vmin=-vmax, vmax=vmax, aspect="auto")
    ax1.set_xticks(np.arange(len(CROSS_METRICS)))
    ax1.set_xticklabels([x[3] for x in CROSS_METRICS])
    ax1.set_yticks(np.arange(len(GOALS)))
    ax1.set_yticklabels([GOAL_LABELS[g] for g in GOALS])
    ax1.set_xlabel("Evaluated voyage measure")
    ax1.set_ylabel("Optimised objective")
    ax1.set_title(f"(a) Cross-objective gain vs window ILS at {cpu_s} CPU s (%)", loc="left", pad=6)

    for i in range(len(GOALS)):
        for j in range(len(CROSS_METRICS)):
            v = mat[i, j]
            if not np.isfinite(v):
                continue
            txt_color = "white" if abs(v) > 0.55 * vmax else "#111111"
            ax1.text(j, i, f"{v:+.2f}%", ha="center", va="center", fontsize=8.0, color=txt_color)
            if i == j:
                rect = plt.Rectangle((j - 0.48, i - 0.48), 0.96, 0.96, fill=False, edgecolor="#111111", lw=1.4)
                ax1.add_patch(rect)
    cbar = fig.colorbar(im, ax=ax1, pad=0.03, fraction=0.046)
    cbar.set_label("Positive favours ST-DFSO (%)")

    # Panel (b): Natural-unit case-mean distributions under MMC (CB - window ILS; negative = lower motion/time/energy)
    items = [
        ("difference_roll_SD_deg", "Roll SD (°)"),
        ("difference_yaw_SD_deg", "Yaw SD (°)"),
        ("difference_time_min", "Voyage time (min)"),
        ("difference_energy_GJ", "Energy (GJ)"),
        ("difference_distance_nm", "Route length (nm)"),
    ]
    y_pos = np.arange(len(items))
    means = []
    iqr_lo = []
    iqr_hi = []
    for key, _ in items:
        vals = np.asarray(phys[key], dtype=float)
        if len(vals):
            m = float(np.mean(vals))
            q25, q75 = np.percentile(vals, [25, 75])
        else:
            m = q25 = q75 = np.nan
        means.append(m)
        iqr_lo.append(q25)
        iqr_hi.append(q75)

    # Normalise bar visual scale to z-like or annotate exact values cleanly on a table-style horizontal lollipop
    ax2.axvline(0.0, color="#333333", lw=0.9)
    # Plot standardised horizontal position with exact natural-unit annotations so heterogeneous units read cleanly
    for idx, (key, lbl) in enumerate(items):
        vals = np.asarray(phys[key], dtype=float)
        if not len(vals):
            continue
        scale = max(np.max(np.abs(vals)), 1e-9)
        ax2.plot([iqr_lo[idx] / scale, iqr_hi[idx] / scale], [idx, idx], color="#1B365D", lw=3.2, alpha=0.45)
        ax2.scatter([means[idx] / scale], [idx], color="#1B365D", s=42, zorder=4)
        ax2.text(
            1.08, idx,
            f"{means[idx]:+.3f}" if abs(means[idx]) < 1 else f"{means[idx]:+.1f}",
            va="center", ha="left", fontsize=8.5, color="#111111"
        )
    ax2.set_yticks(y_pos)
    ax2.set_yticklabels([x[1] for x in items])
    ax2.set_xlim(-1.15, 1.48)
    ax2.set_xticks([-1.0, 0.0, 1.0])
    ax2.set_xticklabels(["Lower\n(ST-DFSO)", "0", "Higher\n(ST-DFSO)"])
    ax2.set_title(f"(b) Physical diff. under $\\mathit{{MMC}}$ (mean & IQR)", loc="left", pad=6)
    ax2.grid(True, axis="x")

    fig.subplots_adjust(left=0.07, right=0.96, top=0.90, bottom=0.14, wspace=0.62)
    return save_figure(fig, out_dir, stem)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("paired_csv", type=Path)
    p.add_argument("obs_csv", type=Path)
    p.add_argument("--out-dir", type=Path, required=True)
    p.add_argument("--cpu-s", type=int, default=60)
    p.add_argument("--stem", default="Figure_6_Cross_objective_physics")
    args = p.parse_args()
    png, pdf = plot_fig6(args.paired_csv, args.obs_csv, args.out_dir, args.cpu_s, args.stem)
    print(f"Saved: {png} and {pdf}")


if __name__ == "__main__":
    main()
