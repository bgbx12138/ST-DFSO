"""Official Stage 32 figure generator for Applied Ocean Research (Manuscript Fig. 4-6, 8 & SI Fig. S1-S8).

Strict single-threaded execution from verified Stage 32 formal_export data + local ETOPO terrain_cache,
using the unified Okabe-Ito colorblind-safe palette approved for all manuscript tracks and plots:
  - ST-DFSO (CB): #e66100
  - window ILS  : #303030
  - IAFSA       : #0072b2
  - ACO         : #009e73
  - Initial     : #cc79a7
"""
import os
for _var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_var] = "1"

import argparse
import csv
import json
import math
import sqlite3
from functools import lru_cache
from pathlib import Path
from statistics import mean

import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, PowerNorm, TwoSlopeNorm
from matplotlib.lines import Line2D
from matplotlib.ticker import MaxNLocator
import numpy as np
from scipy.io import netcdf_file

from common_style import ARM_STYLE, CONTROL_STYLE, GOAL_LABELS, GOALS, PERIODS, PERIOD_LABELS, ROUTES, apply_aor_style, save_figure
from plot_fig3_budget_curves import plot_fig3

SCRIPTS = Path(__file__).resolve().parent
EXP = EXPORT = MS_OUT = SI_OUT = None
CACHE = SCRIPTS / "terrain_cache"

CMAP_DIV = LinearSegmentedColormap.from_list("charcoal_white_orange", ["#505050", "#ffffff", "#e66100"])
CMAP_OCEAN = LinearSegmentedColormap.from_list("ocean_bathy", ["#ffffff", "#eaf3fb", "#d3e6f5", "#bbd9ec", "#8abcd9", "#74add0"])
NORM_OCEAN = PowerNorm(0.4, vmin=0, vmax=4000)

CORRIDOR_NAMES = {
    "R01": "R01 Eastern N. Atlantic",
    "R02": "R02 SW Indian Ocean",
    "R03": "R03 Western N. Pacific",
    "R04": "R04 Eastern N. Pacific",
    "R05": "R05 Western N. Atlantic",
    "R06": "R06 SW Pacific",
}
WINDOWS = [(p, w) for p in PERIODS for w in ("A", "B", "C")]



def load_route_events(goal="MMC"):
    grid = {}
    with (EXPORT / "statistics" / "route_event_means.csv").open("r", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if r["goal"] == goal and r["cpu_s"] in ("60", "120") and r["mean_paired_pct"]:
                grid[(r["reference"], int(r["cpu_s"]), r["route_id"], r["period"], r["window"])] = float(r["mean_paired_pct"])
    return grid


def draw_72_panel(ax, mat, title, norm, mat60_for_rev=None):
    im = ax.imshow(mat, cmap=CMAP_DIV, norm=norm, aspect="auto")
    ax.set_yticks(np.arange(len(ROUTES)))
    ax.set_yticklabels(ROUTES)
    ax.set_ylabel("Corridor")
    ax.set_title(title, loc="left", pad=5, fontweight="bold")
    for sep in (2.5, 5.5, 8.5):
        ax.axvline(sep, color="#222222", lw=0.85)
    for i in range(len(ROUTES)):
        for j in range(len(WINDOWS)):
            v = mat[i, j]
            if not np.isfinite(v):
                continue
            txt_color = "white" if v >= 14.0 or v <= -7.0 else "#111111"
            weight = "bold" if v < -0.005 else "normal"
            lbl = "0.0" if abs(v) < 0.005 else (f"{v:+.2f}" if abs(v) < 0.05 else f"{v:+.1f}")
            ax.text(j, i, lbl, ha="center", va="center", fontsize=7.2, color=txt_color, fontweight=weight)
            if mat60_for_rev is not None and np.isfinite(mat60_for_rev[i, j]) and (mat60_for_rev[i, j] * v < 0):
                ax.add_patch(plt.Rectangle((j - 0.48, i - 0.48), 0.96, 0.96, fill=False, edgecolor="#111111", lw=1.3, ls="--"))
    return im


def make_fig4_budget():
    return plot_fig3(EXPORT / "statistics" / "comparison_summary.csv", MS_OUT, "Figure_4_CPU_budget_performance")


def make_fig5_and_s1():
    apply_aor_style()
    grid = load_route_events("MMC")

    fig = plt.figure(figsize=(11.2, 8.8))
    gs_top = fig.add_gridspec(1, 1, left=0.07, right=0.89, top=0.93, bottom=0.70)
    gs_bot = fig.add_gridspec(2, 1, left=0.07, right=0.89, top=0.58, bottom=0.07, hspace=0.32)
    ax_top = fig.add_subplot(gs_top[0, 0])
    ax_60 = fig.add_subplot(gs_bot[0, 0])
    ax_120 = fig.add_subplot(gs_bot[1, 0], sharex=ax_60)

    cats = [("R", rt) for rt in ROUTES] + [("P", p) for p in PERIODS]
    xlabels_top = list(ROUTES) + [PERIOD_LABELS[p] for p in PERIODS]
    x = np.arange(len(cats))
    ax_top.axvline(5.5, color="#222222", lw=1.0, ls="-")
    ax_top.axhline(0.0, color="#666666", lw=0.7)

    offsets = {"ACO": -0.18, "IAFSA": 0.0, "ILS": 0.18}
    for ref in ("ACO", "IAFSA", "ILS"):
        st = CONTROL_STYLE[ref]
        y60, y120 = [], []
        for kind, key in cats:
            if kind == "R":
                v60 = [grid[(ref, 60, key, p, w)] for p, w in WINDOWS]
                v120 = [grid[(ref, 120, key, p, w)] for p, w in WINDOWS]
            else:
                v60 = [grid[(ref, 60, rt, key, w)] for rt in ROUTES for w in ("A", "B", "C")]
                v120 = [grid[(ref, 120, rt, key, w)] for rt in ROUTES for w in ("A", "B", "C")]
            y60.append(mean(v60))
            y120.append(mean(v120))
        xs = x + offsets[ref]
        ax_top.plot(xs, y60, color=st["color"], ls=st["ls"], marker=st["marker"], ms=4.8, mfc=st["mfc"], mec=st["mec"], lw=1.6, zorder=4)
        ax_top.plot(xs, y120, color=st["color"], ls=":", marker=st["marker"], ms=4.0, mfc="white", mec=st["color"], lw=1.1, alpha=0.82, zorder=3)

    handles = [
        Line2D([0], [0], color=CONTROL_STYLE["ILS"]["color"], marker=CONTROL_STYLE["ILS"]["marker"], ls="-", lw=1.6, mfc=CONTROL_STYLE["ILS"]["color"], label="vs window ILS (60 s)"),
        Line2D([0], [0], color=CONTROL_STYLE["IAFSA"]["color"], marker=CONTROL_STYLE["IAFSA"]["marker"], ls="--", lw=1.5, mfc="white", label="vs IAFSA (60 s)"),
        Line2D([0], [0], color=CONTROL_STYLE["ACO"]["color"], marker=CONTROL_STYLE["ACO"]["marker"], ls="-.", lw=1.5, mfc="white", label="vs ACO (60 s)"),
        Line2D([0], [0], color="#444444", ls=":", marker="o", ms=4.0, mfc="white", lw=1.1, label="Hollow dotted: 120 s"),
    ]
    ax_top.legend(handles=handles, loc="upper left", ncol=4, frameon=False, fontsize=8.3, bbox_to_anchor=(0.0, 1.03))
    ax_top.set_xticks(x)
    ax_top.set_xticklabels(xlabels_top)
    ax_top.set_ylim(-1.0, 19.5)
    ax_top.set_ylabel(r"Mean $\mathit{MMC}$ gain (%)")
    ax_top.set_title(r"(a) Corridor & seasonal $\mathit{MMC}$ gains against all three comparators (60 and 120 CPU s)", loc="left", pad=16, fontweight="bold")
    ax_top.grid(True, axis="y")

    def build_mat(ref, cap):
        mat = np.full((len(ROUTES), len(WINDOWS)), np.nan)
        for i, rt in enumerate(ROUTES):
            for j, (p, w) in enumerate(WINDOWS):
                mat[i, j] = grid.get((ref, cap, rt, p, w), np.nan)
        return mat

    norm = TwoSlopeNorm(vmin=-4.0, vcenter=0.0, vmax=24.0)
    m60 = build_mat("ILS", 60)
    m120 = build_mat("ILS", 120)
    im = draw_72_panel(ax_60, m60, r"(b) Primary comparator vs window ILS at 60 CPU s ($\mathit{MMC}$, 72 combinations)", norm)
    ax_60.set_title(r"(b) Primary comparator vs window ILS at 60 CPU s ($\mathit{MMC}$, 72 combinations)", loc="left", pad=19, fontweight="bold")
    draw_72_panel(ax_120, m120, r"(c) Primary comparator vs window ILS at 120 CPU s ($\mathit{MMC}$, dashed box = sign change from 60 s)", norm, mat60_for_rev=m60)

    plt.setp(ax_60.get_xticklabels(), visible=False)
    ax_120.set_xticks(np.arange(len(WINDOWS)))
    ax_120.set_xticklabels([f"{w}" for _, w in WINDOWS])
    ax_120.set_xlabel("Seasonal departure window (Jul 2025 | Sep 2025 | Dec 2025 | Mar 2026)")
    for g_idx, per in enumerate(PERIODS):
        ax_60.text(g_idx * 3 + 1, -0.72, PERIOD_LABELS[per], ha="center", va="center", fontsize=8.5, fontweight="bold", color="#222222")

    # Note: gs_top/gs_bot already position axes cleanly; avoid overwriting with subplots_adjust.
    cax = fig.add_axes([0.905, 0.07, 0.016, 0.51])
    cbar = fig.colorbar(im, cax=cax, extend="both")
    cbar.set_label(r"Paired $\mathit{MMC}$ gain vs window ILS (%)")
    out5 = save_figure(fig, MS_OUT, "Figure_5_Route_season_robustness")

    fig_s1, axes_s1 = plt.subplots(2, 1, figsize=(11.0, 6.2), sharex=True, sharey=True)
    im_aco = draw_72_panel(axes_s1[0], build_mat("ACO", 60), r"(a) vs ACO at 60 CPU s ($\mathit{MMC}$, 72 combinations; 69 wins, 3 ties, 0 losses)", norm)
    axes_s1[0].set_title(r"(a) vs ACO at 60 CPU s ($\mathit{MMC}$, 72 combinations; 69 wins, 3 ties, 0 losses)", loc="left", pad=19, fontweight="bold")
    draw_72_panel(axes_s1[1], build_mat("IAFSA", 60), r"(b) vs IAFSA at 60 CPU s ($\mathit{MMC}$, 72 combinations; 57 wins, 0 ties, 15 losses)", norm)
    axes_s1[1].set_xticks(np.arange(len(WINDOWS)))
    axes_s1[1].set_xticklabels([f"{w}" for _, w in WINDOWS])
    axes_s1[1].set_xlabel("Seasonal departure window (Jul 2025 | Sep 2025 | Dec 2025 | Mar 2026)")
    for g_idx, per in enumerate(PERIODS):
        axes_s1[0].text(g_idx * 3 + 1, -0.72, PERIOD_LABELS[per], ha="center", va="center", fontsize=8.5, fontweight="bold", color="#222222")
    fig_s1.subplots_adjust(left=0.07, right=0.89, top=0.88, bottom=0.10, hspace=0.25)
    cax_s1 = fig_s1.add_axes([0.905, 0.10, 0.016, 0.78])
    cbar_s1 = fig_s1.colorbar(im_aco, cax=cax_s1, extend="both")
    cbar_s1.set_label(r"Paired $\mathit{MMC}$ gain (%)")
    outs1 = save_figure(fig_s1, SI_OUT, "Figure_S1_ACO_IAFSA_72cells")
    return out5, outs1


@lru_cache(maxsize=6)
def _load_etopo(rid: str):
    with netcdf_file(str(CACHE / f"{rid}_ETOPO2022_15s_stride4.nc"), "r", mmap=False) as nc:
        lon_b = np.array(nc.variables["longitude"].data, dtype=float)
        lon_b = np.where(lon_b > 180.0, lon_b - 360.0, lon_b)
        lat_b = np.array(nc.variables["latitude"].data, dtype=float)
        z_b = np.array(nc.variables["z"].data, dtype=float)
    depth = np.ma.masked_where(z_b >= 0, -z_b)
    land = np.where(z_b >= 0, 1.0, np.nan)
    return lon_b, lat_b, depth, land


def _plot_track_panel(ax, rid, ob, tracks_xy, add_legend=False, add_inset=True, title="", title_loc="left", info_xlabel="Longitude"):
    a = ob["area"]
    west, east, south, north = a["lonMin"], a["lonMax"], a["latMin"], a["latMax"]
    all_pts = np.vstack(list(tracks_xy.values()))
    lon0, lat0 = all_pts.min(axis=0)
    lon1, lat1 = all_pts.max(axis=0)
    lat_span = max(lat1 - lat0, 1.0)
    cos_mid = math.cos(math.radians(0.5 * (lat0 + lat1)))
    pad_y = 0.06 * lat_span
    lon_mid = 0.5 * (lon0 + lon1)
    half_lon = max(0.5 * (lon1 - lon0) + 0.18 * (lon1 - lon0), 0.30 * lat_span / cos_mid)
    bw0, bw1 = max(west, lon_mid - half_lon), min(east, lon_mid + half_lon)
    if bw1 - bw0 < 2.0 * half_lon:
        if bw0 <= west + 1e-6:
            bw1 = min(east, bw0 + 2.0 * half_lon)
        elif bw1 >= east - 1e-6:
            bw0 = max(west, bw1 - 2.0 * half_lon)
    bs0, bs1 = max(south, lat0 - pad_y), min(north, lat1 + pad_y)

    lon_b, lat_b, depth, land = _load_etopo(rid)
    xm = (lon_b >= bw0 - 0.5) & (lon_b <= bw1 + 0.5)
    ym = (lat_b >= bs0 - 0.5) & (lat_b <= bs1 + 0.5)
    lx, ly = lon_b[xm], lat_b[ym]
    dp_sub, ld_sub = depth[np.ix_(ym, xm)], land[np.ix_(ym, xm)]
    ax.pcolormesh(lx, ly, dp_sub, cmap=CMAP_OCEAN, norm=NORM_OCEAN, shading="auto", rasterized=True, zorder=1)
    ax.pcolormesh(lx, ly, ld_sub, cmap=mpl.colors.ListedColormap(["#C9C9C9"]), shading="auto", rasterized=True, zorder=2)

    for key in ("initial", "ACO", "IAFSA", "ILS", "CB"):
        if key not in tracks_xy:
            continue
        xy = tracks_xy[key]
        st = ARM_STYLE[key]
        lw_use = 1.38 if key == "CB" else 1.12
        ax.plot(xy[:, 0], xy[:, 1], color=st["color"], ls=st["ls"], lw=lw_use, alpha=0.95,
                label=st["label"] if add_legend else None, zorder=3 + ("initial", "ACO", "IAFSA", "ILS", "CB").index(key))

    xy_i = tracks_xy["initial"]
    ax.scatter([xy_i[0, 0]], [xy_i[0, 1]], marker="^", s=40, c="white", edgecolors="#111111", lw=0.9, zorder=8, label="Start" if add_legend else None)
    ax.scatter([xy_i[-1, 0]], [xy_i[-1, 1]], marker="s", s=34, c="#111111", edgecolors="#111111", lw=0.8, zorder=8, label="Destination" if add_legend else None)

    ax.set_xlim(bw0, bw1)
    ax.set_ylim(bs0, bs1)
    ax.set_aspect(1.0 / math.cos(math.radians(0.5 * (bs0 + bs1))), adjustable="box")
    ax.xaxis.set_major_locator(MaxNLocator(2 if (bw1 - bw0) < 7.5 else 3, steps=[1, 2, 4, 5]))
    ax.yaxis.set_major_locator(MaxNLocator(4))
    ax.xaxis.set_major_formatter(mpl.ticker.FuncFormatter(lambda v, _: f"{abs(v):.0f}°{'W' if v < 0 else ('E' if v > 0 else '')}"))
    ax.yaxis.set_major_formatter(mpl.ticker.FuncFormatter(lambda v, _: f"{abs(v):.0f}°{'S' if v < 0 else ('N' if v > 0 else '')}"))

    if add_inset and "CB" in tracks_xy and "ILS" in tracks_xy:
        xy_cb, xy_ils = tracks_xy["CB"], tracks_xy["ILS"]
        d_ils = np.min((xy_cb[:, 0:1] - xy_ils[:, 0]) ** 2 + (xy_cb[:, 1:2] - xy_ils[:, 1]) ** 2, axis=1)
        peak_pt = xy_cb[int(np.argmax(d_ils))]
        zh_lat = max(0.095 * (bs1 - bs0), 0.75)
        zh_lon = zh_lat / cos_mid
        zx0 = min(max(peak_pt[0] - zh_lon, bw0 + 0.05), bw1 - 2.0 * zh_lon - 0.05)
        zy0 = min(max(peak_pt[1] - zh_lat, bs0 + 0.05), bs1 - 2.0 * zh_lat - 0.05)
        zx1, zy1 = zx0 + 2.0 * zh_lon, zy0 + 2.0 * zh_lat
        rect_samples = np.array([[zx0, zy0], [zx1, zy0], [zx0, zy1], [zx1, zy1], [0.5 * (zx0 + zx1), 0.5 * (zy0 + zy1)]])
        avoid_pts = np.vstack([all_pts, rect_samples])
        norm_pts = np.column_stack([(avoid_pts[:, 0] - bw0) / (bw1 - bw0), (avoid_pts[:, 1] - bs0) / (bs1 - bs0)])
        iw, ih = 0.36, 0.27
        best_c = max([(0.03, 0.70), (0.61, 0.70), (0.03, 0.03), (0.61, 0.03)], key=lambda c: float(np.min(np.maximum(
            np.maximum(c[0] - norm_pts[:, 0], norm_pts[:, 0] - (c[0] + iw)),
            np.maximum(c[1] - norm_pts[:, 1], norm_pts[:, 1] - (c[1] + ih)),
        ))))
        axins = ax.inset_axes([best_c[0], best_c[1], iw, ih], zorder=9)
        ixm = (lon_b >= zx0 - 0.3) & (lon_b <= zx1 + 0.3)
        iym = (lat_b >= zy0 - 0.3) & (lat_b <= zy1 + 0.3)
        axins.pcolormesh(lon_b[ixm], lat_b[iym], depth[np.ix_(iym, ixm)], cmap=CMAP_OCEAN, norm=NORM_OCEAN, shading="auto", rasterized=True, zorder=1)
        axins.pcolormesh(lon_b[ixm], lat_b[iym], land[np.ix_(iym, ixm)], cmap=mpl.colors.ListedColormap(["#C9C9C9"]), shading="auto", rasterized=True, zorder=2)
        for key in ("initial", "ACO", "IAFSA", "ILS", "CB"):
            xy = tracks_xy[key]
            st = ARM_STYLE[key]
            axins.plot(xy[:, 0], xy[:, 1], color=st["color"], ls=st["ls"], lw=1.55 if key == "CB" else 1.25, alpha=0.95, zorder=3 + ("initial", "ACO", "IAFSA", "ILS", "CB").index(key))
        axins.set_xlim(zx0, zx1)
        axins.set_ylim(zy0, zy1)
        axins.set_xticks([])
        axins.set_yticks([])
        for sp in axins.spines.values():
            sp.set_visible(True)
            sp.set_edgecolor("#333333")
            sp.set_linewidth(0.85)
        ax.add_patch(mpl.patches.Rectangle((zx0, zy0), zx1 - zx0, zy1 - zy0, fill=False, ec="#333333", lw=0.8, ls="--", zorder=7))

    if title:
        ax.set_title(title, loc=title_loc, pad=5, fontweight="bold", fontsize=9.2)
    ax.set_xlabel(info_xlabel, fontsize=8.1, labelpad=3)
    ax.grid(True, alpha=0.45, zorder=0.5)


def make_fig6_routes():
    apply_aor_style()
    PICKS = [
        ("R01_JUL25_C", 53211005),
        ("R02_SEP25_B", 53211003),
        ("R06_DEC25_B", 53211004),
        ("R03_JUL25_A", 53211005),
        ("R04_JUL25_C", 53211004),
        ("R05_JUL25_B", 53211005),
    ]
    want = {(c, s) for c, s in PICKS}
    obs_map, init_map = {}, {}
    with (EXPORT / "route_observations.csv").open("r", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            cs = (r["case_id"], int(r["seed"]))
            if cs not in want or r["goal"] != "MMC":
                continue
            if r["kind"] == "initial" and r["arm"] == "CB":
                init_map[cs] = (r["context"], r["route_sha"])
            elif r["kind"] == "budget" and r["cpu_s"] == "60":
                obs_map[(r["case_id"], int(r["seed"]), r["arm"])] = (r["context"], r["route_sha"], float(r["MMC"]), float(r["max_turn_deg"]), int(r["turns_over_90"]))

    con = sqlite3.connect(f"file:{EXPORT / 'fixed_route_evidence.sqlite3'}?mode=ro", uri=True, timeout=15)
    cur = con.cursor()
    needed = {init_map[cs] for cs in PICKS} | {obs_map[(c, s, arm)][:2] for c, s in PICKS for arm in ("ACO", "IAFSA", "ILS", "CB")}
    path_pts = {k: json.loads(cur.execute("SELECT points FROM paths WHERE ctx=? AND route=?", k).fetchone()[0]) for k in needed}
    con.close()

    fig, axes = plt.subplots(2, 3, figsize=(13.2, 8.6))
    for idx, (ax, (cid, seed)) in enumerate(zip(axes.flat, PICKS)):
        rid = cid[:3]
        ob = json.loads((EXP / "inputs" / "cases" / cid / "environment" / cid / "obstacle_map.json").read_text(encoding="utf-8"))
        a, grid = ob["area"], ob["gridXY"]
        step = np.array([(a["lonMax"] - a["lonMin"]) / (grid["nx"] - 1), (a["latMax"] - a["latMin"]) / (grid["ny"] - 1)])
        to_xy = lambda pts: np.array([a["lonMin"], a["latMin"]]) + np.array([[p["j"], p["i"]] for p in pts], dtype=float) * step
        tracks_xy = {"initial": to_xy(path_pts[init_map[(cid, seed)]])}
        for arm in ("ACO", "IAFSA", "ILS", "CB"):
            tracks_xy[arm] = to_xy(path_pts[obs_map[(cid, seed, arm)][:2]])
        _, _, m_cb, mt_cb, o90_cb = obs_map[(cid, seed, "CB")]
        _, _, m_ils, _, _ = obs_map[(cid, seed, "ILS")]
        gain = 100.0 * (m_ils - m_cb) / m_ils
        info = f"Longitude\nMMC: {gain:+.1f}% vs ILS | Max turn: {mt_cb:.1f}° (>90°: {o90_cb})"
        _plot_track_panel(ax, rid, ob, tracks_xy, add_legend=(idx == 0), add_inset=True,
                          title=f"({chr(97 + idx)}) {CORRIDOR_NAMES[rid]} — {cid.split('_')[1]}", title_loc="center", info_xlabel=info)
        if idx % 3 == 0:
            ax.set_ylabel("Latitude")

    handles, labels = axes.flat[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=7, frameon=False, bbox_to_anchor=(0.5, 0.992), columnspacing=1.1, handletextpad=0.45)
    fig.subplots_adjust(left=0.055, right=0.985, top=0.925, bottom=0.08, hspace=0.33, wspace=0.14)
    return save_figure(fig, MS_OUT, "Figure_6_Representative_routes")


def _draw_cross_panel(ax, mat, xlabels, title, norm):
    im = ax.imshow(mat, cmap=CMAP_DIV, norm=norm, aspect="auto")
    ax.set_xticks(np.arange(len(xlabels)))
    ax.set_xticklabels(xlabels, fontsize=8.0)
    ax.set_yticks(np.arange(len(GOALS)))
    ax.set_yticklabels([GOAL_LABELS[g] for g in GOALS], fontsize=8.5)
    ax.set_title(title, loc="left", pad=6, fontweight="bold")
    for i in range(len(GOALS)):
        for j in range(len(xlabels)):
            v = mat[i, j]
            if not np.isfinite(v):
                continue
            txt_c = "white" if v >= 6.8 or v <= -2.8 else "#111111"
            wt = "bold" if i == j else "normal"
            ax.text(j, i, f"{v:+.2f}", ha="center", va="center", fontsize=7.6, color=txt_c, fontweight=wt)
            if i == j:
                ax.add_patch(plt.Rectangle((j - 0.48, i - 0.48), 0.96, 0.96, fill=False, edgecolor="#111111", lw=1.4))
    return im


def make_fig8_and_s2():
    apply_aor_style()
    with (EXPORT / "route_observations.csv").open("r", encoding="utf-8-sig", newline="") as f:
        obs = list(csv.DictReader(f))
    budget_obs = [r for r in obs if r["kind"] == "budget"]
    init_obs = {(r["case_id"], int(r["seed"]), r["goal"]): r for r in obs if r["kind"] == "initial"}

    def cross_mat(ref, cpu_s):
        sub = [r for r in budget_obs if int(r["cpu_s"]) == cpu_s]
        by_key = {(r["case_id"], int(r["seed"]), r["goal"], r["arm"]): r for r in sub}
        cases = sorted({r["case_id"] for r in sub})
        mat = np.zeros((5, 6))
        for i, og in enumerate(GOALS):
            for j, (mf, _) in enumerate([("time_h", "VT"), ("energy_GJ", "EC"), ("MMC", "MMC"), ("CEV", "CEV"), ("CC", "CC"), ("distance_nm", "L")]):
                c_means = []
                for c in cases:
                    sg = []
                    for s in (53211001, 53211002, 53211003, 53211004, 53211005):
                        cb, rf = by_key.get((c, s, og, "CB")), by_key.get((c, s, og, ref))
                        if cb and rf:
                            sg.append(100.0 * (float(rf[mf]) - float(cb[mf])) / float(rf[mf]))
                    if sg:
                        c_means.append(mean(sg))
                mat[i, j] = mean(c_means)
        return mat, [GOAL_LABELS[g] for g in GOALS] + [r"$L$"]

    fig = plt.figure(figsize=(12.2, 7.8))
    gs_top = fig.add_gridspec(1, 3, left=0.07, right=0.89, top=0.93, bottom=0.54, wspace=0.14)
    gs_bot = fig.add_gridspec(1, 2, left=0.12, right=0.98, top=0.39, bottom=0.08, wspace=0.12)
    norm60 = TwoSlopeNorm(vmin=-4.0, vcenter=0.0, vmax=9.0)
    for k, (ref, title) in enumerate([("ACO", "(a) vs ACO (60 s)"), ("IAFSA", "(b) vs IAFSA (60 s)"), ("ILS", "(c) vs window ILS (60 s)")]):
        ax = fig.add_subplot(gs_top[0, k])
        mat, xlabels = cross_mat(ref, 60)
        im = _draw_cross_panel(ax, mat, xlabels, title, norm60)
        ax.set_xlabel("Evaluated metric (%)")
        if k == 0:
            ax.set_ylabel("Optimised objective")
        else:
            plt.setp(ax.get_yticklabels(), visible=False)
    cbar = fig.colorbar(im, cax=fig.add_axes([0.905, 0.54, 0.015, 0.39]), extend="both")
    cbar.set_label("Positive favours ST-DFSO (%)")

    PHYS = [
        ("yaw_SD_deg", "Wave-freq. yaw SD", "°", 3),
        ("sway_SD_ms", "Sway vel. SD", "m/s", 4),
        ("surge_SD_ms", "Surge vel. SD", "m/s", 4),
        ("roll_SD_deg", "Roll SD", "°", 3),
        ("time_h", "Voyage time", "min", 1),
        ("energy_GJ", "Model energy", "GJ", 1),
        ("distance_nm", "Route distance", "nm", 1),
    ]
    cases = sorted({r["case_id"] for r in budget_obs})
    by60 = {(r["case_id"], int(r["seed"]), r["arm"]): r for r in budget_obs if int(r["cpu_s"]) == 60 and r["goal"] == "MMC"}

    for b_idx, (ref_mode, ptitle) in enumerate([
        ("initial", r"(d) $\mathit{MMC}$-optimised ST-DFSO vs Initial route (60 s)"),
        ("ILS", r"(e) $\mathit{MMC}$-optimised ST-DFSO vs window ILS (60 s)"),
    ]):
        ax = fig.add_subplot(gs_bot[0, b_idx])
        ax.axvline(0.0, color="#333333", lw=0.9)
        pct_means, pct_q25, pct_q75, abs_means = [], [], [], []
        for fld, lbl, unit, dec in PHYS:
            c_pcts, c_abs = [], []
            for c in cases:
                sp, sa = [], []
                for s in (53211001, 53211002, 53211003, 53211004, 53211005):
                    cb = by60.get((c, s, "CB"))
                    rf = init_obs.get((c, s, "MMC")) if ref_mode == "initial" else by60.get((c, s, "ILS"))
                    if not cb or not rf:
                        continue
                    v_cb, v_rf = float(cb[fld]), float(rf[fld])
                    sp.append(100.0 * (v_rf - v_cb) / v_rf)
                    sa.append((v_cb - v_rf) * (60.0 if fld == "time_h" else 1.0))
                if sp:
                    c_pcts.append(mean(sp))
                    c_abs.append(mean(sa))
            pct_means.append(mean(c_pcts))
            q25, q75 = np.percentile(c_pcts, [25, 75])
            pct_q25.append(q25)
            pct_q75.append(q75)
            abs_means.append(mean(c_abs))

        for i, (fld, lbl, unit, dec) in enumerate(PHYS):
            m = pct_means[i]
            col = "#e66100" if m >= 0 else "#505050"
            ax.barh(i, m, height=0.55, color=col, alpha=0.88, zorder=3)
            ax.plot([pct_q25[i], pct_q75[i]], [i, i], color="#111111", lw=1.55, zorder=4)
            ax.text(max(m, pct_q75[i], 0.0) + 0.9, i, f"{abs_means[i]:+.{dec}f} {unit} ({m:+.1f}%)", va="center", ha="left", fontsize=7.6, color="#111111")

        ax.set_yticks(np.arange(len(PHYS)))
        ax.set_yticklabels([p[1] for p in PHYS] if b_idx == 0 else [])
        ax.invert_yaxis()
        ax.set_xlim(-5.5, 44.0)
        ax.set_xlabel("Reduction vs reference (%, bars = mean, black lines = IQR)")
        ax.set_title(ptitle, loc="left", pad=6, fontweight="bold")
        ax.grid(True, axis="x")

    out8 = save_figure(fig, MS_OUT, "Figure_8_Cross_objective_tradeoffs")

    fig_s2, s2_axes = plt.subplots(1, 3, figsize=(11.8, 3.9), sharey=True)
    norm120 = TwoSlopeNorm(vmin=-4.0, vcenter=0.0, vmax=11.0)
    for k, (ref, title) in enumerate([("ACO", "(a) vs ACO (120 s)"), ("IAFSA", "(b) vs IAFSA (120 s)"), ("ILS", "(c) vs window ILS (120 s)")]):
        mat, xlabels = cross_mat(ref, 120)
        im2 = _draw_cross_panel(s2_axes[k], mat, xlabels, title, norm120)
        s2_axes[k].set_xlabel("Evaluated metric (%)")
    s2_axes[0].set_ylabel("Optimised objective")
    fig_s2.subplots_adjust(left=0.07, right=0.89, top=0.86, bottom=0.22, wspace=0.14)
    cbar2 = fig_s2.colorbar(im2, cax=fig_s2.add_axes([0.905, 0.22, 0.015, 0.64]), extend="both")
    cbar2.set_label("Positive favours ST-DFSO (%)")
    outs2 = save_figure(fig_s2, SI_OUT, "Figure_S2_Cross_objective_120s")
    return out8, outs2


def make_si_corridors():
    apply_aor_style()
    with (EXPORT / "route_observations.csv").open("r", encoding="utf-8-sig", newline="") as f:
        obs = list(csv.DictReader(f))
    init_m, bud60 = {}, {}
    seed_pick = 53211005
    for r in obs:
        if int(r["seed"]) != seed_pick:
            continue
        if r["kind"] == "initial" and r["arm"] == "CB":
            init_m[(r["case_id"], r["goal"])] = (r["context"], r["route_sha"])
        elif r["kind"] == "budget" and r["cpu_s"] == "60":
            col = {"VT": "time_h", "EC": "energy_GJ", "MMC": "MMC", "CEV": "CEV", "CC": "CC"}[r["goal"]]
            bud60[(r["case_id"], r["goal"], r["arm"])] = (r["context"], r["route_sha"], float(r[col]))

    con = sqlite3.connect(f"file:{EXPORT / 'fixed_route_evidence.sqlite3'}?mode=ro", uri=True, timeout=15)
    cur = con.cursor()
    needed = set()
    seasons = ["JUL25_B", "SEP25_B", "DEC25_B", "MAR26_B"]
    for rid in ROUTES:
        for sb in seasons:
            cid = f"{rid}_{sb}"
            for g in GOALS:
                needed.add(init_m[(cid, g)])
                for arm in ("ACO", "IAFSA", "ILS", "CB"):
                    needed.add(bud60[(cid, g, arm)][:2])
    path_pts = {k: json.loads(cur.execute("SELECT points FROM paths WHERE ctx=? AND route=?", k).fetchone()[0]) for k in needed}
    con.close()

    saved = []
    for r_idx, rid in enumerate(ROUTES):
        sample_cid = f"{rid}_JUL25_B"
        ob = json.loads((EXP / "inputs" / "cases" / sample_cid / "environment" / sample_cid / "obstacle_map.json").read_text(encoding="utf-8"))
        a, grid = ob["area"], ob["gridXY"]
        step = np.array([(a["lonMax"] - a["lonMin"]) / (grid["nx"] - 1), (a["latMax"] - a["latMin"]) / (grid["ny"] - 1)])
        to_xy = lambda pts: np.array([a["lonMin"], a["latMin"]]) + np.array([[p["j"], p["i"]] for p in pts], dtype=float) * step

        fig, axes = plt.subplots(4, 5, figsize=(13.2, 13.6))
        for si, sb in enumerate(seasons):
            cid = f"{rid}_{sb}"
            per = sb.split("_")[0]
            for gi, g in enumerate(GOALS):
                ax = axes[si, gi]
                tracks_xy = {"initial": to_xy(path_pts[init_m[(cid, g)]])}
                for arm in ("ACO", "IAFSA", "ILS", "CB"):
                    tracks_xy[arm] = to_xy(path_pts[bud60[(cid, g, arm)][:2]])
                v_cb = bud60[(cid, g, "CB")][2]
                v_ils = bud60[(cid, g, "ILS")][2]
                gain = 100.0 * (v_ils - v_cb) / v_ils
                _plot_track_panel(
                    ax, rid, ob, tracks_xy,
                    add_legend=(si == 0 and gi == 0),
                    add_inset=False,
                    title=GOAL_LABELS[g] if si == 0 else "",
                    title_loc="center",
                    info_xlabel=f"{gain:+.1f}% vs ILS",
                )
                ax.xaxis.label.set_fontsize(7.6)
                if gi > 0:
                    ax.set_yticklabels([])
                else:
                    ax.set_ylabel(f"{PERIOD_LABELS[per]}\nLatitude", fontsize=8.4)
        handles, labels = axes[0, 0].get_legend_handles_labels()
        fig.legend(handles, labels, loc="upper center", ncol=7, frameon=False, bbox_to_anchor=(0.5, 0.992), columnspacing=1.1, handletextpad=0.45)
        fig.suptitle(f"Supplementary Fig. S{r_idx + 3}: {CORRIDOR_NAMES[rid]} — Seasonal synoptic windows (60 CPU s, all five objectives)", y=0.968, fontsize=10.5, fontweight="bold")
        fig.subplots_adjust(left=0.065, right=0.985, top=0.922, bottom=0.04, hspace=0.26, wspace=0.12)
        saved.append(save_figure(fig, SI_OUT, f"Figure_S{r_idx + 3}_{rid}_corridor"))
    return saved


def main():
    global EXP, EXPORT, MS_OUT, SI_OUT, CACHE
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--experiment", type=Path, required=True)
    p.add_argument("--export-dir", type=Path)
    p.add_argument("--out-dir", type=Path, required=True)
    p.add_argument("--terrain-cache", type=Path, default=CACHE)
    p.add_argument("--part", choices=("all", "main", "si", "fig56"), default="all")
    args = p.parse_args()
    EXP = args.experiment.resolve()
    EXPORT = args.export_dir.resolve() if args.export_dir else EXP / "analysis/formal_export"
    out = args.out_dir.resolve()
    if out == EXP or EXP in out.parents:
        p.error("Write figures to a separate directory.")
    CACHE = args.terrain_cache.resolve()
    MS_OUT = out / "Manuscript"
    SI_OUT = out / "Supplementary"
    if args.part == "fig56":
        o5, os1 = make_fig5_and_s1()
        print("Fig5:", o5[0].name, "FigS1:", os1[0].name)
        print("Fig6:", make_fig6_routes()[0].name)
        return
    if args.part in ("all", "main"):
        print("Fig4:", make_fig4_budget()[0].name)
        o5, os1 = make_fig5_and_s1()
        print("Fig5:", o5[0].name, "FigS1:", os1[0].name)
        print("Fig6:", make_fig6_routes()[0].name)
        o8, os2 = make_fig8_and_s2()
        print("Fig8:", o8[0].name, "FigS2:", os2[0].name)
    if args.part in ("all", "si"):
        for png, _ in make_si_corridors():
            print("SI corridor:", png.name)


if __name__ == "__main__":
    main()
