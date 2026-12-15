"""Render Figs. 5 and S1 from the S2 table, using unrounded route/date means.
Windows A, B and C follow the three dates in each period. Dashed outlines require a
strict reversal under the paper's tie rule. A previous tie is not a reversal.
Python 3.9+, NumPy, Matplotlib. No simulation or network access.
"""

from pathlib import Path
from statistics import mean
import argparse, csv
import numpy as np
import matplotlib as mpl

mpl.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle
from common_style import S2, open_csv

PERIODS = ("JUL25", "SEP25", "DEC25", "MAR26")
MONTHS = ("Jul 2025", "Sep 2025", "Dec 2025", "Mar 2026")
ROUTES = tuple(f"R{i:02}" for i in range(1, 7))
REFS = ("ACO", "IAFSA", "window ILS")
TIE = 1e-8
COLOUR = LinearSegmentedColormap.from_list("diverging", ["#505050", "#ffffff", "#e66100"])
NORM = TwoSlopeNorm(vmin=-4, vcenter=0, vmax=24)
STYLE = {
    "ACO": ("#009e73", "-.", "D", -0.155),
    "IAFSA": ("#0072b2", "--", "^", 0),
    "window ILS": ("#303030", "-", "s", 0.155),
}


def matrices(csvfile):
    """Use full-precision S2 observations or the corresponding table of case means."""
    with open_csv(csvfile) as source:
        reader = csv.DictReader(source)
        use_means = "mean_paired_pct" in reader.fieldnames
        rows = [r for r in reader if r["goal"] == "MMC" and r["cpu_s"] in ("60", "120")]
    if use_means:
        values = {
            (r["reference"], r["cpu_s"], r["route_id"], r["period"], r["window"]): float(
                r["mean_paired_pct"]
            )
            for r in rows
        }
        if len(rows) != len(values) or len(values) != 432:
            raise ValueError("Expected one MMC value for each of 432 comparisons.")

        def cell(arm, cap, route, period, window):
            ref = "ILS" if arm == "window ILS" else arm
            return values[ref, str(cap), route, period, window]

    else:
        costs = {
            (r["case_id"], r["arm"], r["cpu_s"], r["seed"]): float(r["objective_cost"])
            for r in rows
        }
        if len(rows) != len(costs) or len(costs) != 2880:
            raise ValueError("Expected 2,880 unique MMC observations at 60 and 120 CPU s.")

        def cell(arm, cap, route, period, window):
            case_id = "_".join((route, period, window))
            gains = []
            for seed in range(53211001, 53211006):
                x, y = (costs[case_id, a, str(cap), str(seed)] for a in ("ST-DFSO", arm))
                gains.append(100 * (y - x) / y)
            return mean(gains)

    return {
        (arm, cap): np.array(
            [[cell(arm, cap, r, p, w) for p in PERIODS for w in "ABC"] for r in ROUTES]
        )
        for arm in REFS
        for cap in (60, 120)
    }


def compact(v):
    if abs(v) <= TIE:
        return "0"
    precision = 3 if abs(v) < 0.01 else 2 if abs(v) < 1 else 1
    s = f"{v:+.{precision}f}".replace("-", "−")
    assert float(s.replace("−", "-")) * v > 0
    return s


def signs(arr):
    return np.where(abs(arr) <= TIE, 0, np.sign(arr)).astype(int)


def panel(ax, mat, title, top=False, earlier=None):
    art = ax.imshow(mat, cmap=COLOUR, norm=NORM, aspect="auto", interpolation="none")
    ax.set_yticks(range(6), labels=ROUTES)
    ax.set_ylabel("Route")
    ax.set_title(title, loc="left", pad=22 if top else 7, fontweight="bold")
    ax.tick_params(axis="both", length=2.4)
    ax.spines["left"].set_visible(False)
    ax.spines["bottom"].set_visible(False)
    if top:
        for j, name in enumerate(MONTHS):
            ax.text(j * 3 + 1, -0.79, name, ha="center", va="center", weight="bold", fontsize=10.4)
    else:
        ax.set_xticks(range(12), labels=list("ABC") * 4)
        ax.set_xlabel("Departure within each period")
    for gap in (2.5, 5.5, 8.5):
        ax.axvline(gap, color="#263238", lw=0.8)
    for i, row in enumerate(mat):
        for j, v in enumerate(row):
            col = "#141414" if v < 17 else "#0B0B0B"
            ax.text(
                j,
                i,
                compact(v),
                fontsize=10.0,
                color=col,
                ha="center",
                va="center",
                fontweight="bold" if v < -TIE else "normal",
            )
            if earlier is not None and signs(earlier)[i, j] * signs(mat)[i, j] == -1:
                ax.add_patch(
                    Rectangle(
                        (j - 0.453, i - 0.433),
                        0.906,
                        0.866,
                        fill=False,
                        edgecolor="#111111",
                        lw=1.24,
                        ls=(0, (3, 2)),
                        zorder=6,
                    )
                )
    return art


def writeout(fig, stem, out):
    fig.savefig(out / (stem + ".png"), dpi=600, metadata={"Software": "Matplotlib"})
    fig.savefig(
        out / (stem + ".pdf"),
        metadata={"Author": "", "Creator": "Matplotlib", "CreationDate": None, "ModDate": None},
    )
    plt.close(fig)
    return out / (stem + ".png"), out / (stem + ".pdf")


@mpl.rc_context()
def make(csvfile, out, si_out=None, stems=("Figure_5", "Figure_S1")):
    mpl.rcdefaults()
    si_out = out if si_out is None else si_out
    si_out.mkdir(exist_ok=True, parents=True)
    out.mkdir(exist_ok=True, parents=True)
    mpl.rcParams.update(
        {
            "font.family": "serif",
            "font.serif": ["Times New Roman", "DejaVu Serif"],
            "mathtext.fontset": "stix",
            "font.size": 11,
            "axes.titlesize": 12,
            "axes.labelsize": 11,
            "xtick.labelsize": 10,
            "ytick.labelsize": 10,
            "axes.linewidth": 0.8,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "grid.color": "#ccc",
            "grid.linestyle": ":",
            "grid.linewidth": 0.65,
            "savefig.dpi": 600,
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
        }
    )
    mats = matrices(csvfile)
    f = plt.figure(figsize=(11.2, 8.94))
    top = f.add_axes([0.069, 0.691, 0.846, 0.225])
    ab = f.add_axes([0.069, 0.365, 0.846, 0.218])
    ac = f.add_axes([0.069, 0.076, 0.846, 0.218], sharex=ab)
    top.axvline(5.5, ymax=0.825, color="#263238", lw=0.9)
    top.axhline(0, color="#777", lw=0.75)
    for a in REFS:
        col, ls, mk, off = STYLE[a]
        for b in (60, 120):
            mat = mats[a, b]
            y = np.r_[mat.mean(axis=1), mat.reshape(6, 4, 3).mean(axis=(0, 2))]
            x = np.arange(len(y)) + off
            for sl in (slice(0, 6), slice(6, None)):
                top.plot(
                    x[sl],
                    y[sl],
                    color=col,
                    ls=ls if b == 60 else ":",
                    marker=mk,
                    ms=5.6 if b == 60 else 4.8,
                    mfc=col if b == 60 else "white",
                    mec=col,
                    lw=1.7 if b == 60 else 1.3,
                    zorder=5 if b == 60 else 4,
                )
    top.set_xticks(range(10), labels=ROUTES + MONTHS)
    top.set_xlim(-0.5, 9.5)
    top.set_ylim(-1, 21.5)
    top.set_yticks([0, 5, 10, 15])
    top.set_title(
        r"(a) Mean reduction in $\mathit{MMC}$ by route and departure period",
        loc="left",
        pad=10,
        weight="bold",
    )
    top.set_ylabel(r"Mean reduction in $\mathit{MMC}$ (%)")
    top.grid(True, axis="y")
    legend = [
        Line2D(
            [0],
            [0],
            label=a + " at 60 s",
            color=STYLE[a][0],
            marker=STYLE[a][2],
            ls=STYLE[a][1],
            lw=1.55,
            ms=5.3,
        )
        for a in reversed(REFS)
    ]
    legend.append(
        Line2D(
            [0],
            [0],
            color="#444",
            marker="o",
            lw=1.3,
            ms=5,
            mfc="white",
            ls=":",
            label="Open markers at 120 s",
        )
    )
    top.legend(
        handles=legend,
        loc="upper left",
        ncol=4,
        frameon=False,
        fontsize=10.1,
        handlelength=2.65,
        columnspacing=1.45,
        handletextpad=0.6,
        bbox_to_anchor=(0, 1.03),
    )
    x, y = mats["window ILS", 60], mats["window ILS", 120]
    im = panel(
        ab, x, r"(b) Reduction in $\mathit{MMC}$ relative to window ILS at 60 CPU s", top=True
    )
    ab.tick_params(axis="x", labelbottom=False, bottom=False)
    panel(ac, y, r"(c) Reduction in $\mathit{MMC}$ relative to window ILS at 120 CPU s", earlier=x)
    assert len(ac.patches) == int((signs(x) * signs(y) < 0).sum())
    cb = f.colorbar(im, cax=f.add_axes([0.928, 0.076, 0.014, 0.507]), extend="both")
    cb.set_ticks([-4, 0, 6, 12, 18, 24])
    cb.ax.tick_params(labelsize=9)
    cb.set_label("Reduction (%)", labelpad=3)
    print(
        "Strict reversals",
        [
            (ROUTES[i], PERIODS[j // 3], "ABC"[j % 3])
            for i, j in zip(*np.where(signs(x) * signs(y) < 0))
        ],
    )
    print(
        "Ties becoming losses",
        [
            (ROUTES[i], PERIODS[j // 3], "ABC"[j % 3])
            for i, j in zip(*np.where((signs(x) == 0) & (signs(y) < 0)))
        ],
    )
    main = writeout(f, stems[0], out)
    f = plt.figure(figsize=(11, 6.12))
    ab = f.add_axes([0.07, 0.547, 0.841, 0.328])
    ac = f.add_axes([0.07, 0.11, 0.841, 0.328], sharex=ab)
    for i, (ax, a) in enumerate(zip([ab, ac], ["ACO", "IAFSA"])):
        v = mats[a, 60]
        s = signs(v)
        totals = [int((s == x).sum()) for x in (1, 0, -1)]
        print(a, "better/tied/worse:", totals)
        title = "(" + ("ab"[i]) + r") Reduction in $\mathit{MMC}$ relative to " + a + " at 60 CPU s"
        im = panel(ax, v, title, top=i == 0)
    ab.tick_params(axis="x", labelbottom=False, bottom=False)
    cb = f.colorbar(im, cax=f.add_axes([0.926, 0.11, 0.014, 0.765]), extend="both")
    cb.set_ticks([-4, 0, 6, 12, 18, 24])
    cb.ax.tick_params(labelsize=9)
    cb.set_label("Reduction (%)", labelpad=3)
    return main, writeout(f, stems[1], si_out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--csv", type=Path, default=S2)
    ap.add_argument("--out", "--out-dir", type=Path, required=True)
    ns = ap.parse_args()
    make(ns.csv, ns.out)
