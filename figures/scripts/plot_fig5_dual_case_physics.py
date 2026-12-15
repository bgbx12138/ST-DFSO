"""Optional two-case layout: Dual-case physical breakdown (strong-advantage corridor vs near-tie/reversal corridor).

Reads verified route geometries + obstacle masks + along-track physical profiles (JSON exported
from report.json / offline replay audit) and plots:
  Top row: Initial, window ILS and ST-DFSO tracks over corridor geography / wave height field.
  Bottom row: Along-track cumulative distance vs encountered Hm0 (m) and local roll SD (deg).
"""
import argparse
import json
from pathlib import Path
import matplotlib.pyplot as plt
import numpy as np

from common_style import ARM_STYLE, apply_plot_style, save_figure


def _plot_case_column(ax_map, ax_prof, case_data: dict, col_idx: int):
    # Top panel: background wave height field (if provided) + obstacle mask + routes
    lon_min, lon_max = case_data["lon_bounds"]
    lat_min, lat_max = case_data["lat_bounds"]

    if "hm0_grid" in case_data and case_data["hm0_grid"] is not None:
        hm0 = np.asarray(case_data["hm0_grid"], dtype=float)
        im = ax_map.imshow(
            hm0, origin="lower", extent=[lon_min, lon_max, lat_min, lat_max],
            cmap="Greys", alpha=0.55, aspect="auto"
        )
        cbar = plt.colorbar(im, ax=ax_map, pad=0.02, fraction=0.046)
        cbar.set_label(r"00:00 UTC $H_{m0}$ (m)", fontsize=8)

    if "obstacle_mask" in case_data and case_data["obstacle_mask"] is not None:
        mask = np.asarray(case_data["obstacle_mask"], dtype=float)
        ax_map.contourf(
            np.linspace(lon_min, lon_max, mask.shape[1]),
            np.linspace(lat_min, lat_max, mask.shape[0]),
            mask, levels=[0.5, 1.5], colors=["#C9C9C9"], alpha=1.0, zorder=2
        )

    for arm in ("initial", "ILS", "CB"):
        if arm not in case_data["tracks"]:
            continue
        pts = np.asarray(case_data["tracks"][arm], dtype=float)  # Nx2 [lon, lat]
        st = ARM_STYLE[arm]
        ax_map.plot(
            pts[:, 0], pts[:, 1],
            label=st["label"] if col_idx == 0 else None,
            color=st["color"], linestyle=st["ls"], linewidth=st["lw"],
            marker=st["marker"] if arm != "initial" else None,
            markevery=max(1, len(pts) // 8), markersize=4.0,
            markerfacecolor=st["mfc"], markeredgecolor=st["mec"],
        )

    # Mark Start & Destination
    s_pt = case_data["tracks"]["initial"][0]
    g_pt = case_data["tracks"]["initial"][-1]
    ax_map.scatter([s_pt[0], g_pt[0]], [s_pt[1], g_pt[1]], c=["white", "#111111"],
                   edgecolors="#111111", s=38, zorder=6)
    ax_map.set_xlabel("Longitude (°)")
    ax_map.set_ylabel("Latitude (°)")
    ax_map.set_title(case_data["title"], loc="left", pad=5)
    ax_map.grid(True)

    # Bottom panel: along-track local roll SD (solid/dashed) + Hm0 (secondary axis, dotted)
    ax_wave = ax_prof.twinx()
    ax_wave.spines["top"].set_visible(False)

    for arm in ("initial", "ILS", "CB"):
        if arm not in case_data["profiles"]:
            continue
        prof = case_data["profiles"][arm]
        dist = np.asarray(prof["cum_nm"], dtype=float)
        roll = np.asarray(prof["roll_sd_deg"], dtype=float)
        hm0_line = np.asarray(prof["hm0_m"], dtype=float)
        st = ARM_STYLE[arm]
        ax_prof.plot(dist, roll, color=st["color"], linestyle=st["ls"], linewidth=st["lw"], label=st["label"])
        if arm == "CB":
            ax_wave.fill_between(dist, 0.0, hm0_line, color="#DDDDDD", alpha=0.35, label=r"$H_{m0}$ (ST-DFSO)")

    ax_prof.set_xlabel("Cumulative route distance (nautical miles)")
    ax_prof.set_ylabel("Local roll SD (°)")
    ax_wave.set_ylabel(r"Encountered $H_{m0}$ (m)", color="#555555")
    ax_wave.tick_params(axis="y", colors="#555555")
    ax_prof.grid(True, axis="y")


def plot_fig5(case_bundle_json: Path, out_dir: Path, stem: str = "Figure_5_Dual_case_physics"):
    apply_plot_style()
    bundle = json.loads(case_bundle_json.read_text(encoding="utf-8"))
    cases = bundle["cases"]
    assert len(cases) == 2, "Provide exactly 2 cases: [strong_advantage_case, near_tie_or_reversal_case]"

    fig, axes = plt.subplots(2, 2, figsize=(11.2, 7.2), gridspec_kw={"height_ratios": [1.25, 1.0], "hspace": 0.32, "wspace": 0.30})
    for col_idx, cdata in enumerate(cases):
        _plot_case_column(axes[0, col_idx], axes[1, col_idx], cdata, col_idx)

    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=3, frameon=False, bbox_to_anchor=(0.5, 1.02))
    fig.subplots_adjust(left=0.07, right=0.93, top=0.91, bottom=0.08, hspace=0.32, wspace=0.36)
    return save_figure(fig, out_dir, stem)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("case_bundle_json", type=Path)
    p.add_argument("--out-dir", type=Path, required=True)
    p.add_argument("--stem", default="Figure_5_Dual_case_physics")
    args = p.parse_args()
    png, pdf = plot_fig5(args.case_bundle_json, args.out_dir, args.stem)
    print(f"Saved: {png} and {pdf}")


if __name__ == "__main__":
    main()
