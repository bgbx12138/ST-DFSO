"""Optional route overview: Route x seasonal-window paired MMC improvement over window ILS at 60 s and 120 s."""
import argparse
import csv
from pathlib import Path
import matplotlib.pyplot as plt
import numpy as np

from common_style import PERIOD_LABELS, PERIODS, ROUTES, apply_plot_style, save_figure

WINDOWS = [(p, w) for p in PERIODS for w in ("A", "B", "C")]


def load_route_events(csv_path: Path, goal="MMC", ref="ILS"):
    grid = {60: {}, 120: {}}
    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if r["goal"] == goal and r["reference"] == ref:
                cap = int(r["cpu_s"])
                if cap in grid and r["mean_paired_pct"]:
                    grid[cap][(r["route_id"], r["period"], r["window"])] = float(r["mean_paired_pct"])
    return grid


def plot_fig4(route_event_csv: Path, out_dir: Path, stem: str = "Figure_4_Route_season_matrix"):
    apply_plot_style()
    grid = load_route_events(route_event_csv, goal="MMC", ref="ILS")

    mats = {}
    for cap in (60, 120):
        mat = np.full((len(ROUTES), len(WINDOWS)), np.nan)
        for i, rt in enumerate(ROUTES):
            for j, (per, win) in enumerate(WINDOWS):
                val = grid[cap].get((rt, per, win))
                if val is not None:
                    mat[i, j] = val
        mats[cap] = mat

    vmax = np.nanmax(np.abs(np.concatenate([mats[60].ravel(), mats[120].ravel()])))
    vmax = max(10.0, float(np.ceil(vmax / 5.0) * 5.0)) if np.isfinite(vmax) else 25.0

    fig, axes = plt.subplots(2, 1, figsize=(10.6, 5.4), sharex=True, gridspec_kw={"hspace": 0.24})
    # BrBG / RdBu_r: clear luminance progression + printed cell values ensure full B&W readability
    cmap = plt.get_cmap("RdBu_r").copy()
    cmap.set_bad(color="#F0F0F0")

    for ax, cap, panel in zip(axes, (60, 120), ("(a) 60 CPU s (primary budget)", "(b) 120 CPU s")):
        mat = mats[cap]
        im = ax.imshow(mat, cmap=cmap, vmin=-vmax, vmax=vmax, aspect="auto")
        ax.set_yticks(np.arange(len(ROUTES)))
        ax.set_yticklabels(ROUTES)
        ax.set_ylabel("Corridor")
        ax.set_title(panel, loc="left", pad=5)

        # Period dividers
        for sep in (2.5, 5.5, 8.5):
            ax.axvline(sep, color="#222222", lw=0.9)

        for i in range(len(ROUTES)):
            for j in range(len(WINDOWS)):
                v = mat[i, j]
                if not np.isfinite(v):
                    continue
                txt_color = "white" if abs(v) > 0.55 * vmax else "#111111"
                weight = "bold" if v < 0 else "normal"
                label = f"{v:+.1f}" if abs(v) >= 0.05 else f"{v:+.2f}"
                ax.text(j, i, label, ha="center", va="center", fontsize=7.5, color=txt_color, fontweight=weight)
                # Mark sign reversals between 60 s and 120 s on panel (b)
                if cap == 120 and np.isfinite(mats[60][i, j]) and (mats[60][i, j] * v < 0):
                    rect = plt.Rectangle((j - 0.48, i - 0.48), 0.96, 0.96, fill=False,
                                         edgecolor="#111111", linewidth=1.4, linestyle="--")
                    ax.add_patch(rect)

    xlabels = [f"{PERIOD_LABELS[p].split()[0]}\n{w}" for p, w in WINDOWS]
    axes[1].set_xticks(np.arange(len(WINDOWS)))
    axes[1].set_xticklabels(xlabels)
    axes[1].set_xlabel("Departure period and window")

    cbar = fig.colorbar(im, ax=axes.ravel().tolist(), pad=0.02, aspect=28, shrink=0.92)
    cbar.set_label(r"Mean paired $\mathit{MMC}$ gain vs window ILS (%)")

    return save_figure(fig, out_dir, stem)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("route_event_csv", type=Path)
    p.add_argument("--out-dir", type=Path, required=True)
    p.add_argument("--stem", default="Figure_4_Route_season_matrix")
    args = p.parse_args()
    png, pdf = plot_fig4(args.route_event_csv, args.out_dir, args.stem)
    print(f"Saved: {png} and {pdf}")


if __name__ == "__main__":
    main()
