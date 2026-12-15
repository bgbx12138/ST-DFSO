"""Fig. 7: Dual-case physical mechanism breakdown (R05 strong advantage vs R03 near-tie).

Reads verified native Java replay bundle (fig7_dual_case_bundle.json) and local ETOPO2022
bathymetry/land cache, rendering at 600 dpi:
  Row 1: Departure 00:00 UTC significant wave height Hm0 field, ETOPO coastline (#C9C9C9),
         and 60 CPU s tracks (Initial, window ILS, ST-DFSO) on unified Hm0 scale.
  Rows 2-4: Synchronized along-track profiles vs cumulative route distance (nm) for:
            encountered Hm0 (m), wave-frequency yaw SD (deg), and roll SD (deg).
"""
import os
for _var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_var] = "1"

import argparse
import json
import math
from functools import lru_cache
from pathlib import Path

import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.ticker import MaxNLocator
import numpy as np
from scipy.io import netcdf_file

from common_style import ARM_STYLE, apply_plot_style, save_figure

SCRIPTS = Path(__file__).resolve().parent
CACHE = SCRIPTS / "terrain_cache"
DEFAULT_BUNDLE = SCRIPTS / "fig7_dual_case_bundle.json"

CMAP_WAVE = LinearSegmentedColormap.from_list(
    "wave_hm0",
    ["#f7fbff", "#deebf7", "#c6dbef", "#9ecae1", "#6baed6", "#3182bd", "#08519c"],
)


@lru_cache(maxsize=6)
def _load_etopo(rid: str):
    nc_path = CACHE / f"{rid}_ETOPO2022_15s_stride4.nc"
    if not nc_path.is_file():
        return None
    with netcdf_file(str(nc_path), "r", mmap=False) as nc:
        lon_b = np.array(nc.variables["longitude"].data, dtype=float)
        lon_b = np.where(lon_b > 180.0, lon_b - 360.0, lon_b)
        lat_b = np.array(nc.variables["latitude"].data, dtype=float)
        z_b = np.array(nc.variables["z"].data, dtype=float)
    land = np.where(z_b >= 0, 1.0, np.nan)
    return lon_b, lat_b, land


def _map_bounds(rid_case: dict):
    lon_w, lon_e = rid_case["lon_bounds"]
    lat_s, lat_n = rid_case["lat_bounds"]
    all_pts = np.vstack([np.asarray(v, float) for v in rid_case["tracks"].values()])
    lon0, lat0 = all_pts.min(axis=0)
    lon1, lat1 = all_pts.max(axis=0)
    lat_span = max(lat1 - lat0, 1.0)
    cos_mid = math.cos(math.radians(0.5 * (lat0 + lat1)))
    pad_y = 0.06 * lat_span
    lon_mid = 0.5 * (lon0 + lon1)
    half_lon = max(0.5 * (lon1 - lon0) + 0.18 * (lon1 - lon0), 0.32 * lat_span / cos_mid)
    bw0, bw1 = max(lon_w, lon_mid - half_lon), min(lon_e, lon_mid + half_lon)
    if bw1 - bw0 < 2.0 * half_lon:
        if bw0 <= lon_w + 1e-6:
            bw1 = min(lon_e, bw0 + 2.0 * half_lon)
        elif bw1 >= lon_e - 1e-6:
            bw0 = max(lon_w, bw1 - 2.0 * half_lon)
    bs0, bs1 = max(lat_s, lat0 - pad_y), min(lat_n, lat1 + pad_y)
    return bw0, bw1, bs0, bs1, cos_mid


def _step_series(cum_nm, vals):
    """Build staircase-midpoint points for clean along-track step visualization."""
    x = np.asarray(cum_nm, dtype=float)
    y = np.asarray(vals, dtype=float)
    # Include exact origin so profiles start at 0 nm
    x_full = np.concatenate([[0.0], x])
    y_full = np.concatenate([[y[0]], y])
    return x_full, y_full


def plot_fig7(case_bundle_json: Path, out_dir: Path, stem: str = "Figure_7_Dual_case_physics"):
    apply_plot_style()
    bundle = json.loads(case_bundle_json.read_text(encoding="utf-8"))
    cases = bundle["cases"]
    assert len(cases) == 2

    fig = plt.figure(figsize=(11.2, 9.2))
    # Outer grid: row 0 = map (tall), rows 1-3 = Hm0, Yaw SD, Roll SD profiles
    gs = fig.add_gridspec(
        4, 2,
        height_ratios=[2.35, 0.90, 1.05, 0.95],
        hspace=0.22,
        wspace=0.20,
        left=0.068, right=0.905, top=0.915, bottom=0.062,
    )

    hm0_im = None
    map_axes = []
    prof_axes = [[None, None, None], [None, None, None]]

    panel_titles = [
        r"(a) $\mathbf{R05}$ (2025-07-21, 60 CPU s): +34.0% $\mathit{MMC}$ gain vs window ILS",
        r"(b) $\mathbf{R03}$ (2025-12-21, 60 CPU s): +0.03% $\mathit{MMC}$ difference (near-tie)",
    ]
    row_labels = [
        r"Encountered $H_{m0}$ (m)",
        "Wave-freq. yaw SD (°)",
        "Roll SD (°)",
    ]
    prof_keys = ["hm0_m", "yaw_sd_deg", "roll_sd_deg"]
    # Shared unclipped y-limits with ~22% headroom so peak spikes never collide with callouts
    prof_ylims = [(0.0, 5.25), (0.0, 7.25), (0.0, 2.55)]

    # Draw ST-DFSO as a wider under-stroke (#e66100), then Initial and window ILS dashed on top,
    # so overlapping segments display both orange glow and crisp dashed/dotted markers simultaneously.
    draw_order = [
        ("CB", 2.35, 3),
        ("initial", 1.25, 4),
        ("ILS", 1.35, 5),
    ]

    for col_idx, cdata in enumerate(cases):
        rid = cdata["case_id"].split("_")[0]
        ax_m = fig.add_subplot(gs[0, col_idx])
        map_axes.append(ax_m)

        bw0, bw1, bs0, bs1, cos_mid = _map_bounds(cdata)

        # Departure 00:00 UTC Hm0 grid
        lon_w, lon_e = cdata["lon_bounds"]
        lat_s, lat_n = cdata["lat_bounds"]
        hm0 = np.array([[np.nan if v is None else float(v) for v in row] for row in cdata["hm0_grid"]], dtype=float)
        wx = np.linspace(lon_w, lon_e, hm0.shape[1])
        wy = np.linspace(lat_s, lat_n, hm0.shape[0])
        hm0_im = ax_m.pcolormesh(
            wx, wy, hm0, cmap=CMAP_WAVE, vmin=0.0, vmax=3.8,
            shading="auto", rasterized=True, zorder=1,
        )

        # Crisp ETOPO land mask (falls back to bundled obstacle_mask if ETOPO cache is absent)
        etopo = _load_etopo(rid)
        if etopo is not None:
            lon_b, lat_b, land = etopo
            xm = (lon_b >= bw0 - 0.5) & (lon_b <= bw1 + 0.5)
            ym = (lat_b >= bs0 - 0.5) & (lat_b <= bs1 + 0.5)
            ax_m.pcolormesh(
                lon_b[xm], lat_b[ym], land[np.ix_(ym, xm)],
                cmap=mpl.colors.ListedColormap(["#C9C9C9"]),
                shading="auto", rasterized=True, zorder=2,
            )
        elif cdata.get("obstacle_mask") is not None:
            mask = np.asarray(cdata["obstacle_mask"], dtype=float)
            ax_m.contourf(
                np.linspace(lon_w, lon_e, mask.shape[1]),
                np.linspace(lat_s, lat_n, mask.shape[0]),
                mask, levels=[0.5, 1.5], colors=["#C9C9C9"], alpha=1.0, zorder=2,
            )

        # Three tracks (ST-DFSO wide base + Initial + window ILS dashed overlay; legend in canonical order)
        for arm, lw_use, zord in draw_order:
            pts = np.asarray(cdata["tracks"][arm], dtype=float)
            st = ARM_STYLE[arm]
            ax_m.plot(
                pts[:, 0], pts[:, 1],
                color=st["color"], ls=st["ls"], lw=lw_use, alpha=0.96,
                zorder=zord,
            )
        if col_idx == 0:
            for arm, lw_use in (("initial", 1.35), ("ILS", 1.45), ("CB", 2.15)):
                st = ARM_STYLE[arm]
                ax_m.plot([], [], color=st["color"], ls=st["ls"], lw=lw_use, label=st["label"])

        xy_i = np.asarray(cdata["tracks"]["initial"], dtype=float)
        ax_m.scatter(
            [xy_i[0, 0]], [xy_i[0, 1]], marker="^", s=46, c="white",
            edgecolors="#111111", lw=0.95, zorder=8,
            label="Start" if col_idx == 0 else None,
        )
        ax_m.scatter(
            [xy_i[-1, 0]], [xy_i[-1, 1]], marker="s", s=38, c="#111111",
            edgecolors="#111111", lw=0.8, zorder=8,
            label="Destination" if col_idx == 0 else None,
        )

        ax_m.set_xlim(bw0, bw1)
        ax_m.set_ylim(bs0, bs1)
        ax_m.set_aspect(1.0 / math.cos(math.radians(0.5 * (bs0 + bs1))), adjustable="box")
        ax_m.xaxis.set_major_locator(MaxNLocator(4, steps=[1, 2, 4, 5]))
        ax_m.yaxis.set_major_locator(MaxNLocator(4))
        ax_m.xaxis.set_major_formatter(
            mpl.ticker.FuncFormatter(lambda v, _: f"{abs(v):.0f}°{'W' if v < 0 else ('E' if v > 0 else '')}")
        )
        ax_m.yaxis.set_major_formatter(
            mpl.ticker.FuncFormatter(lambda v, _: f"{abs(v):.0f}°{'S' if v < 0 else ('N' if v > 0 else '')}")
        )
        ax_m.set_xlabel("Longitude", fontsize=8.4)
        if col_idx == 0:
            ax_m.set_ylabel("Latitude", fontsize=8.4)
        ax_m.set_title(panel_titles[col_idx], loc="center", pad=6, fontsize=9.4, fontweight="bold")
        ax_m.grid(True, alpha=0.28)

        # Zoom inset for R05 track divergence (near southern coastal/open-ocean turn)
        if col_idx == 0:
            xy_cb = np.asarray(cdata["tracks"]["CB"], dtype=float)
            xy_ils = np.asarray(cdata["tracks"]["ILS"], dtype=float)
            # Peak divergence around lat 29.5-33.5
            mid_mask = (xy_cb[:, 1] >= 28.0) & (xy_cb[:, 1] <= 35.0)
            sub_cb = xy_cb[mid_mask]
            d_ils = np.min((sub_cb[:, 0:1] - xy_ils[:, 0]) ** 2 + (sub_cb[:, 1:2] - xy_ils[:, 1]) ** 2, axis=1)
            peak_pt = sub_cb[int(np.argmax(d_ils))]
            zx0, zx1 = peak_pt[0] - 1.75, peak_pt[0] + 1.75
            zy0, zy1 = peak_pt[1] - 2.05, peak_pt[1] + 2.05
            axins = ax_m.inset_axes([0.59, 0.04, 0.37, 0.36], zorder=9)
            wxm = (wx >= zx0 - 0.3) & (wx <= zx1 + 0.3)
            wym = (wy >= zy0 - 0.3) & (wy <= zy1 + 0.3)
            axins.pcolormesh(wx[wxm], wy[wym], hm0[np.ix_(wym, wxm)], cmap=CMAP_WAVE, vmin=0.0, vmax=3.8, shading="auto", rasterized=True, zorder=1)
            if etopo is not None:
                lon_b, lat_b, land = etopo
                ixm = (lon_b >= zx0 - 0.3) & (lon_b <= zx1 + 0.3)
                iym = (lat_b >= zy0 - 0.3) & (lat_b <= zy1 + 0.3)
                axins.pcolormesh(lon_b[ixm], lat_b[iym], land[np.ix_(iym, ixm)], cmap=mpl.colors.ListedColormap(["#C9C9C9"]), shading="auto", rasterized=True, zorder=2)
            elif cdata.get("obstacle_mask") is not None:
                mask = np.asarray(cdata["obstacle_mask"], dtype=float)
                axins.contourf(
                    np.linspace(lon_w, lon_e, mask.shape[1]),
                    np.linspace(lat_s, lat_n, mask.shape[0]),
                    mask, levels=[0.5, 1.5], colors=["#C9C9C9"], alpha=1.0, zorder=2,
                )
            for arm, lw_use, zord in draw_order:
                pts = np.asarray(cdata["tracks"][arm], dtype=float)
                st = ARM_STYLE[arm]
                axins.plot(pts[:, 0], pts[:, 1], color=st["color"], ls=st["ls"], lw=lw_use, zorder=zord)
            axins.set_xlim(zx0, zx1)
            axins.set_ylim(zy0, zy1)
            axins.set_xticks([])
            axins.set_yticks([])
            for sp in axins.spines.values():
                sp.set_edgecolor("#222222")
                sp.set_linewidth(0.85)
            ax_m.indicate_inset_zoom(axins, edgecolor="#333333", lw=0.75, alpha=0.8)

        # Along-track physical profile rows (1: Hm0, 2: Yaw SD, 3: Roll SD)
        max_nm = max(cdata["profiles"][a]["cum_nm"][-1] for a in ("initial", "ILS", "CB"))
        for r_idx, (pkey, ylab, ylim) in enumerate(zip(prof_keys, row_labels, prof_ylims)):
            share_ax = prof_axes[col_idx][0] if r_idx > 0 else None
            ax_p = fig.add_subplot(gs[1 + r_idx, col_idx], sharex=share_ax)
            prof_axes[col_idx][r_idx] = ax_p

            for arm, lw_use, zord in draw_order:
                prof = cdata["profiles"][arm]
                st = ARM_STYLE[arm]
                xf, yf = _step_series(prof["cum_nm"], prof[pkey])
                ax_p.plot(xf, yf, color=st["color"], ls=st["ls"], lw=lw_use, alpha=0.95, zorder=zord)

            ax_p.set_xlim(0.0, max_nm + 15.0)
            ax_p.set_ylim(*ylim)
            ax_p.grid(True, axis="y", alpha=0.32)
            if col_idx == 0:
                ax_p.set_ylabel(ylab, fontsize=8.3)
            else:
                plt.setp(ax_p.get_yticklabels(), visible=False)

            if r_idx < 2:
                plt.setp(ax_p.get_xticklabels(), visible=False)
            else:
                ax_p.set_xlabel("Cumulative route distance (nm)", fontsize=8.4)

            # Inline metric annotation in top corner of each profile panel
            rec = cdata["records"]
            if pkey == "hm0_m":
                txt = (
                    f"Mean $H_{{m0}}$: {rec['CB']['weighted_route_metrics']['wave_height_m']:.2f} vs "
                    f"{rec['ILS']['weighted_route_metrics']['wave_height_m']:.2f} m"
                )
            elif pkey == "yaw_sd_deg":
                txt = (
                    f"Mean yaw SD: ST-DFSO {rec['CB']['weighted_route_metrics']['yaw_SD_deg']:.3f}°  |  "
                    f"ILS {rec['ILS']['weighted_route_metrics']['yaw_SD_deg']:.3f}°  |  "
                    f"Init {rec['initial']['weighted_route_metrics']['yaw_SD_deg']:.3f}°"
                )
            else:
                txt = (
                    f"Mean roll SD: ST-DFSO {rec['CB']['weighted_route_metrics']['roll_SD_deg']:.3f}°  |  "
                    f"ILS {rec['ILS']['weighted_route_metrics']['roll_SD_deg']:.3f}°  |  "
                    f"Init {rec['initial']['weighted_route_metrics']['roll_SD_deg']:.3f}°"
                )
            panel_letter = ("c", "e", "g")[r_idx] if col_idx == 0 else ("d", "f", "h")[r_idx]
            ax_p.text(
                0.018, 0.91, f"({panel_letter}) {txt}",
                transform=ax_p.transAxes, ha="left", va="top", fontsize=7.55,
                color="#111111",
                bbox=dict(boxstyle="round,pad=0.22", facecolor="white", edgecolor="#cccccc", alpha=0.88),
                zorder=8,
            )

    # Colorbar aligned cleanly beside Row 1 (spatial maps)
    # Wait until axes positions settle, then inspect bbox of Row 1 right map
    fig.canvas.draw()
    pos_m1 = map_axes[1].get_position()
    cax = fig.add_axes([0.922, pos_m1.y0, 0.015, pos_m1.height])
    cbar = fig.colorbar(hm0_im, cax=cax, extend="max")
    cbar.set_label(r"00:00 UTC $H_{m0}$ (m)", fontsize=8.4)
    cbar.ax.tick_params(labelsize=8.0)

    # Top shared legend centered cleanly
    handles, labels = map_axes[0].get_legend_handles_labels()
    fig.legend(
        handles, labels, loc="upper center", ncol=5, frameon=False,
        fontsize=8.6, handlelength=2.2, columnspacing=1.5,
        bbox_to_anchor=(0.49, 0.975),
    )

    return save_figure(fig, out_dir, stem)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bundle", type=Path, default=DEFAULT_BUNDLE)
    p.add_argument("--out-dir", type=Path, required=True)
    p.add_argument("--stem", default="Preview_Fig7_Dual_case_physics")
    args = p.parse_args()
    png, pdf = plot_fig7(args.bundle, args.out_dir, args.stem)
    print(f"Saved: {png} and {pdf}")


if __name__ == "__main__":
    main()
