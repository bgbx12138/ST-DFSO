"""Plot opening and final gains plus time allowances from the 120 CPU s rows of S2.

Use --csv for an uncompressed copy and --out-dir to choose the output directory.
"""

from pathlib import Path
import csv, argparse
from statistics import mean
import numpy as np
import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import PercentFormatter, FixedLocator
from matplotlib.patches import Patch
from matplotlib.font_manager import fontManager
from common_style import S2, open_csv

GOALS = ("VT", "EC", "MMC", "CEV", "CC")
FIELDS = ("time_h", "energy_GJ", "MMC", "CEV", "CC")
GOAL_TEXT = (
    "Voyage time",
    "Energy consumption",
    "Mean motion cost",
    "Cumulative exposure",
    "Composite cost",
)
TIE = 1e-8


def summarise(csv_file):
    with open_csv(csv_file) as src:
        data = [
            r
            for r in csv.DictReader(src)
            if r["arm"] == "Input"
            or (r["cpu_s"] == "120" and r["arm"] in ("ST-DFSO", "window ILS"))
        ]
    assert len(data) == 3672
    base = {r["case_id"]: r for r in data if r["arm"] == "Input"}
    comp = {
        (r["case_id"], r["seed"]): r
        for r in data
        if r["goal"] == "MMC" and r["arm"] == "window ILS"
    }
    opening = []
    end = []
    later = []
    delays = [[], []]
    for goal, field in zip(GOALS, FIELDS):
        selected = [r for r in data if r["goal"] == goal and r["arm"] == "ST-DFSO"]
        assert len({(r["case_id"], r["seed"]) for r in selected}) == 360
        v0, v1 = [], []
        unit = 1e9 if goal == "EC" else 1.0
        for row in selected:
            input_row = base[row["case_id"]]
            original = float(input_row[field]) * unit
            trial = float(row["best_opening_cost"])
            final = float(row["objective_cost"])
            v0.append(100 * (original - trial) / original)
            v1.append(100 * (original - final) / original)
            if goal == "MMC":
                for dest, other in zip(delays, (input_row, comp[row["case_id"], row["seed"]])):
                    if 100 * (1 - float(row["MMC"]) / float(other["MMC"])) > TIE:
                        dest.append(60 * (float(row["time_h"]) - float(other["time_h"])))
        opening.append(mean(v0))
        end.append(mean(v1))
        later.append(sum(r["later_gain"] == "1" for r in selected))
    assert later == [358, 358, 0, 0, 0]
    assert [len(k) for k in delays] == [320, 294]
    assert [int(np.sum(np.array(k) <= 30)) for k in delays] == [87, 170]
    return np.array(opening), np.array(end), delays


@mpl.rc_context()
def make(csv_file, out):
    mpl.rcdefaults()
    start, totals, delays = summarise(csv_file)
    out.mkdir(exist_ok=True, parents=True)
    family = "Arial" if any(f.name == "Arial" for f in fontManager.ttflist) else "DejaVu Sans"
    mpl.rcParams.update(
        {
            "font.family": family,
            "font.size": 10,
            "font.weight": "normal",
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
            "axes.unicode_minus": True,
            "svg.fonttype": "none",
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.spines.left": False,
            "axes.spines.bottom": False,
            "axes.grid": False,
            "xtick.major.size": 0,
            "ytick.major.size": 0,
            "axes.titlepad": 5,
            "axes.axisbelow": True,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
        }
    )
    ink = "#102E46"
    teal = "#12786F"
    orange = "#E89536"
    blue = "#23538B"
    rust = "#A04E27"
    shade = "#496170"
    grid = "#D9E2E5"
    bg = "#FFFFFF"
    fig = plt.figure(figsize=(10, 4), facecolor=bg)

    def label(x, y, s, size=10, color=ink, bold=False, **kw):
        return fig.text(
            x,
            y,
            s,
            fontsize=size,
            weight="bold" if bold else "normal",
            color=color,
            va="center",
            **kw,
        )

    def line(x1, y1, x2, y2, color, width=0.7):
        fig.add_artist(Line2D([x1, x2], [y1, y2], transform=fig.transFigure, color=color, lw=width))

    label(0.025, 0.920, "Improving existing ship routes with ST-DFSO", 18, ink, True)
    label(0.975, 0.918, "120 CPU seconds", 12, teal, True, ha="right")
    line(0.025, 0.842, 0.975, 0.842, ink, 1.0)
    line(0.522, 0.802, 0.522, 0.139, grid, 0.9)
    label(0.025, 0.783, "Where did the gains arise?", 13, ink, True)
    label(0.025, 0.719, "Mean reduction relative to the input route", 10.7, shade)
    label(0.550, 0.783, "How many routes fit the schedule?", 13, ink, True)
    label(0.550, 0.719, "Pairs with lower mean motion cost, out of 360", 10.7, shade)
    # First eight local trials include periodic checks interleaved with these trials.
    la = fig.add_axes([0.193, 0.206, 0.302, 0.378])
    la.set_xlim(0, 12.55)
    la.set_ylim(-0.54, 4.54)
    la.set_xticks([0, 5, 10])
    la.xaxis.set_major_formatter(PercentFormatter(100, decimals=0))
    la.tick_params(axis="x", labelcolor=shade, pad=4, labelsize=9)
    la.tick_params(axis="y", labelcolor=ink, pad=6, labelsize=10)
    la.grid(axis="x", color=grid, lw=0.7)
    ys = np.arange(4, -1, -1)
    la.set_yticks(ys, labels=GOAL_TEXT)
    la.barh(ys, start, height=0.55, color=teal, zorder=2)
    la.barh(ys, np.maximum(0, totals - start), left=start, height=0.55, color=orange, zorder=2)
    for y, v in zip(ys, totals):
        la.text(
            v + 0.20,
            y,
            f"{v:.2f}%",
            ha="left",
            va="center",
            fontsize=10.3,
            color=ink,
            fontweight="bold",
        )
    fig.legend(
        handles=[
            Patch(facecolor=teal, label="Initial trials and checks"),
            Patch(facecolor=orange, label="Later search"),
        ],
        ncol=2,
        loc="center left",
        bbox_to_anchor=(0.025, 0.647),
        borderaxespad=0,
        borderpad=0,
        frameon=False,
        handlelength=1.1,
        handletextpad=0.45,
        columnspacing=1.6,
        fontsize=10,
        labelcolor=ink,
    )
    ra = fig.add_axes([0.600, 0.242, 0.359, 0.331])
    ra.set_xlim(0, 120)
    ra.set_ylim(0, 360)
    ra.xaxis.set_major_locator(FixedLocator([0, 30, 60, 90, 120]))
    ra.yaxis.set_major_locator(FixedLocator([0, 90, 180, 270, 360]))
    ra.grid(axis="y", color=grid, lw=0.7)
    ra.tick_params(axis="both", labelcolor=shade, labelsize=9, pad=4)
    ra.set_xlabel("Extra voyage time allowed (min)", fontsize=10, color=ink, labelpad=3)
    ra.axvline(30, color="#76858F", ls=(0, (2.4, 2)), lw=1, zorder=1)
    handles = []
    for idx, (seq, color, style, arm, marker) in enumerate(
        zip(delays, (blue, rust), ("-", "--"), ("Input route", "Window ILS"), ("o", "s"))
    ):
        seq = np.sort(np.asarray(seq))
        steps = np.unique(np.r_[0, seq[(seq > 0) & (seq < 120)], 120])
        counts = np.searchsorted(seq, steps, side="right")
        value = np.searchsorted(seq, 30, side="right")
        ra.step(steps, counts, where="post", lw=1.9, color=color, ls=style, zorder=2)
        ra.plot(30, value, ms=6.5, mec="white", mew=0.85, color=color, marker=marker, zorder=4)
        dx, dy = (-8, 10) if idx == 1 else (9, -10)
        ra.annotate(
            str(value),
            xy=(30, value),
            xytext=(dx, dy),
            textcoords="offset points",
            ha="right" if idx == 1 else "left",
            va="center",
            fontsize=11,
            color=color,
            weight="bold",
            bbox=dict(facecolor="white", edgecolor="none", pad=0.45),
            zorder=5,
        )
        handles.append(
            Line2D([0], [0], label=arm, lw=1.9, color=color, ls=style, marker=marker, ms=5)
        )
    label(0.550, 0.647, "Compared with", 9.8, shade)
    fig.legend(
        handles=handles,
        ncol=2,
        bbox_to_anchor=(0.660, 0.647),
        loc="center left",
        borderpad=0,
        borderaxespad=0,
        frameon=False,
        handlelength=1.6,
        handletextpad=0.45,
        columnspacing=1.25,
        fontsize=10,
        labelcolor=ink,
    )
    line(0.025, 0.104, 0.975, 0.104, grid, 0.8)
    label(
        0.025,
        0.053,
        "6 multi-day routes   ×   12 departure dates   ×   5 matched seeds",
        10,
        ink,
        True,
    )
    label(0.975, 0.053, "Each objective was optimised separately.", 10, shade, ha="right")
    fig.canvas.draw()
    bounds = fig.bbox
    for artist in fig.findobj(match=mpl.text.Text):
        if not artist.get_visible() or not artist.get_text():
            continue
        box = artist.get_window_extent()
        if box.width <= 1:
            continue
        if box.xmin < 0 or box.xmax > bounds.xmax or box.ymin < 0 or box.ymax > bounds.ymax:
            raise ValueError(f"Text outside canvas: {artist.get_text()}")
    name = out / "Graphical_Abstract"
    fig.savefig(
        name.with_suffix(".pdf"),
        metadata=dict(
            Title="Improving existing ship routes with ST-DFSO",
            Creator="Matplotlib",
            Author="",
            CreationDate=None,
            ModDate=None,
        ),
    )
    fig.savefig(name.with_suffix(".png"), dpi=600, metadata={"Software": "Matplotlib"})
    plt.close(fig)
    print("Opening gains, %:", start.round(4), "Total, %:", totals.round(4))
    print("Time allowance (min): 0, 15, 30, 60, 90, 120, no limit")
    for tag, group in zip(["Input route", "Window ILS"], delays):
        print(tag, np.searchsorted(sorted(group), [0, 15, 30, 60, 90, 120, np.inf], side="right"))


if __name__ == "__main__":
    opts = argparse.ArgumentParser(description=__doc__)
    opts.add_argument("--csv", type=Path, default=S2)
    opts.add_argument("--out", "--out-dir", type=Path, default=Path("work/figures"))
    args = opts.parse_args()
    make(args.csv, args.out)
