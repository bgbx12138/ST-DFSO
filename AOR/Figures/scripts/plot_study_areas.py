"""Map the six AOR study areas, their endpoints and moored buoys from read-only inputs.

Run download_study_terrain.py once, then run this file with the same Python.
The first full audit also retrieves 15-arcsecond elevations only along the
reference tracks for the separate geometry audit. Only endpoint and station symbols
appear on the maps. Later runs use the checked terrain cache. No optimiser is imported.
"""

import argparse
import csv
import json
import math
import os
from collections import defaultdict
from pathlib import Path
import xml.etree.ElementTree as ET

for variable in (
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "OMP_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
):
    os.environ[variable] = "1"

import numpy as np
import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
from matplotlib.colors import LinearSegmentedColormap, PowerNorm
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle
from matplotlib.ticker import FuncFormatter
from pyproj import Geod
from scipy.io import netcdf_file
from scipy.optimize import minimize_scalar

from download_study_terrain import (
    CACHE,
    DEFAULT_INPUT,
    DOI,
    ROUTES,
    WORLD,
    SCRIPTS,
    read_json,
    sha256,
    write_json,
)

OUT = SCRIPTS.parent / "Manuscript"
STEM = "Figure_Study_areas_R01_R06"
GEOD = Geod(ellps="WGS84")
COLOURS = ["#ffffff", "#eaf3fb", "#d3e6f5", "#bbd9ec", "#8abcd9", "#74add0"]
CMAP = LinearSegmentedColormap.from_list("established_ocean", COLOURS)
NORM = PowerNorm(0.4, vmin=0, vmax=4000)
LAND = (201, 201, 201, 255)
INK = "#111111"
# Short published panel titles. Full corridor names and bounds come from registry.json.
DISPLAY = {
    "R01": "Eastern North Atlantic",
    "R02": "SW Indian Ocean",
    "R03": "Western North Pacific",
    "R04": "Eastern North Pacific",
    "R05": "Western North Atlantic",
    "R06": "SW Pacific",
}


def crossed_cells(points):
    """All closed raster cells intersected by a polyline; integer coordinates are cell centres."""

    def neighbours(z):
        boundary = z + 0.5
        k = round(boundary)
        return (k - 1, k) if abs(boundary - k) < 1e-8 else (math.floor(boundary),)

    cells = set()
    for start, end in zip(points, points[1:]):
        times = [0.0, 1.0]
        for a, b in zip(start, end):
            if abs(b - a) > 1e-12:
                low, high = sorted((a, b))
                borders = np.arange(math.ceil(low - 0.5), math.floor(high - 0.5) + 1) + 0.5
                times.extend((borders - a) / (b - a))
        times = np.unique(np.round(np.clip(times, 0, 1), 12))
        times = np.r_[times, (times[1:] + times[:-1]) / 2]
        for x, y in start + times[:, None] * (end - start):
            cells.update((i, j) for i in neighbours(y) for j in neighbours(x))
    return np.array(sorted(cells), dtype=np.int32)


def route_inputs(experiment):
    cases = read_json(experiment / "inputs" / "registry.json")["cases"]
    regions = {}
    checks = {}
    for rid in ROUTES:
        members = sorted((c for c in cases if c["route_id"] == rid), key=lambda c: c["date"])
        if len(members) != 12 or len({c["date"] for c in members}) != 12:
            raise ValueError("Departure dates for " + rid)
        # initial_check stores the point COUNT and SHA-256, not the coordinate sequence.
        group_hashes = set()
        mask_hashes = set()
        group_bounds = set()
        lengths = []
        source_ids = []
        for case in members:
            case_root = experiment / "inputs" / "cases" / case["directory"]
            seed = case_root / "geometry" / "seed.json"
            report = read_json(experiment / "prepared" / case["id"] / "initial_check.json")
            points = read_json(seed)
            digest = sha256(seed)
            if (
                digest != report["initial_route_sha"]
                or len(points) != report["waypoints"]
                or report["route_id"] != rid
            ):
                raise ValueError("Seed and initial_check disagree: " + case["id"])
            case_mask = case_root / "environment" / case["id"] / "obstacle_map.json"
            mask_hashes.add(sha256(case_mask))
            if not group_hashes:
                first = case
                indices = np.array([[v["j"], v["i"]] for v in points], dtype=np.int32)
                obstacle_path = case_mask
            group_hashes.add(digest)
            group_bounds.add(tuple(case["area"]))
            lengths.append(float(report["distance_nm"]))
            source_ids.append(case["id"])
        if len(group_hashes) != 1 or len(group_bounds) != 1 or max(lengths) - min(lengths) > 1e-6:
            raise ValueError("Geometry or initial length differs across dates: " + rid)
        if len(mask_hashes) != 1:
            raise ValueError("Obstacle mask differs across departure dates: " + rid)
        ob = read_json(obstacle_path)
        a = ob["area"]
        grid = ob["gridXY"]
        west, east, south, north = (a[k] for k in ("lonMin", "lonMax", "latMin", "latMax"))
        assert tuple(first["area"]) == (south, north, west, east)
        nx, ny = grid["nx"], grid["ny"]
        mask = np.array(ob["obstacleMap"], dtype=bool)
        assert mask.shape == (ny, nx) and (indices >= 0).all() and (indices < [nx, ny]).all()
        step = np.array([(east - west) / (nx - 1), (north - south) / (ny - 1)])
        xy = np.array([west, south]) + indices * step
        touched = crossed_cells(indices.astype(float))
        if mask[touched[:, 0], touched[:, 1]].any():
            raise ValueError("Obstacle-mask intersection: " + rid)
        geomclass = first["geometry_provenance"]
        if geomclass not in ("pilot geometry", "new geometry"):
            raise ValueError(geomclass)
        regions[rid] = dict(
            xy=xy,
            mask=mask,
            step=step,
            box=(west, east, south, north),
            name=first["route_name"],
            status="Development" if geomclass == "pilot geometry" else "Unseen",
            length=lengths[0],
            ratio=(east - west) * math.cos(math.radians((south + north) / 2)) / (north - south),
        )
        checks[rid] = dict(
            start_lon_lat=xy[0].tolist(),
            destination_lon_lat=xy[-1].tolist(),
            geometry_source=str(
                (
                    Path("inputs") / "cases" / first["directory"] / "geometry" / "seed.json"
                ).as_posix()
            ),
            date_checks=source_ids,
            seed_sha256=next(iter(group_hashes)),
            formal_grid_nx_ny=[nx, ny],
            bounding_box_west_east_south_north=[west, east, south, north],
            point_count=len(xy),
            model_distance_nm=lengths[0],
            formal_supercover_cells=len(touched),
            formal_obstacles_touched=0,
            obstacle_mask_sha256=next(iter(mask_hashes)),
            identical_obstacle_masks_across_dates=len(source_ids),
        )
    return regions, checks


def distance_to_route(lon, lat, xy):
    distances = []
    for a, b in zip(xy, xy[1:]):
        heading, _, length = GEOD.inv(*a, *b)

        def distance(metres):
            x, y, _ = GEOD.fwd(*a, heading, metres)
            return GEOD.inv(lon, lat, x, y)[2]

        optimum = minimize_scalar(
            distance, bounds=(0, length), method="bounded", options={"xatol": 0.05}
        )
        distances.append(min(distance(0), distance(length), optimum.fun))
    return float(min(distances) / 1852)


def buoy_inputs(experiment, regions):
    data = experiment / "inputs" / "buoy_checks"
    deployments = defaultdict(dict)
    matched = defaultdict(int)
    xml = {s.get("id"): s for s in ET.parse(data / "stationmetadata.xml").getroot()}
    with (data / "matched_wave_heights.csv").open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if r["status"] != "matched":
                continue
            rid, station = r["route"], r["station"]
            lon, lat = float(r["longitude"]), float(r["latitude"])
            key = (lon, lat, r["deployment_start"])
            day = r["field_date_utc"]
            if not any(
                float(h.get("lat", "nan")) == lat
                and float(h.get("lng", "nan")) == lon
                and h.get("start", "") == key[2]
                and key[2] <= day
                and (not h.get("stop") or day < h.get("stop"))
                for h in xml[station]
            ):
                raise ValueError("Position outside documented deployment: " + station)
            group = deployments[rid, station]
            if key not in group:
                group[key] = dict(
                    lon=lon,
                    lat=lat,
                    start=key[2],
                    last=day,
                    route_distance_nm=float(r["route_distance_nm"]),
                )
            group[key]["last"] = max(day, group[key]["last"])
            matched[rid] += 1
    result = defaultdict(list)
    records = []
    for (rid, station), group in sorted(deployments.items()):
        selected = max(group.values(), key=lambda x: (x["last"], x["start"]))
        for site in group.values():
            nm = distance_to_route(site["lon"], site["lat"], regions[rid]["xy"])
            if nm > 20 or abs(nm - site["route_distance_nm"]) > 0.0001:
                raise ValueError("Buoy distance mismatch: " + station)
            plot = site is selected
            records.append(dict(route=rid, station=station, **site, recomputed_nm=nm, plotted=plot))
            if plot:
                result[rid].append((site["lon"], site["lat"]))
    assert dict(matched) == {"R04": 1193, "R05": 441}
    assert {k: len(v) for k, v in result.items()} == {"R04": 16, "R05": 6}
    return result, records, dict(matched)


def terrain(cache, region, subsample, box, route=None):
    path = cache / (region + "_ETOPO2022_15s_stride%d.nc" % subsample)
    receipt = read_json(path.with_suffix(".json"))
    if sha256(path) != receipt["sha256"] or not receipt["display_only"]:
        raise ValueError("Terrain cache verification failed: " + str(path))
    if tuple(receipt["requested_west_east_south_north"]) != tuple(box):
        raise ValueError("Cached box differs: " + region)
    with netcdf_file(str(path), "r", mmap=False) as ds:
        x = ds.variables["longitude"][:].copy()
        y = ds.variables["latitude"][:].copy()
        var = ds.variables["z"]
        z = np.array(var[:], dtype=np.float32)
        for key in ("missing_value", "_FillValue"):
            fill = getattr(var, key, None)
            if fill is not None:
                z[z == fill] = np.nan
    x = (x + 180) % 360 - 180
    order = np.argsort(x)
    x = x[order]
    z = z[:, order]
    dx = x[1] - x[0]
    dy = y[1] - y[0]
    # If a regional tile stops short, extend to the registry box using the same
    # nearest-cell obstacle-mask fallback as for missing elevations within the tile.
    if route is not None:
        w, e, s, n = box
        xpad = (
            max(0, math.ceil((x[0] - dx / 2 - w - 1e-8) / dx)),
            max(0, math.ceil((e - x[-1] - dx / 2 - 1e-8) / dx)),
        )
        ypad = (
            max(0, math.ceil((y[0] - dy / 2 - s - 1e-8) / dy)),
            max(0, math.ceil((n - y[-1] - dy / 2 - 1e-8) / dy)),
        )
        if any(xpad + ypad):
            z = np.pad(z, (ypad, xpad), constant_values=np.nan)
            x = x[0] + np.arange(-xpad[0], len(x) + xpad[1]) * dx
            y = y[0] + np.arange(-ypad[0], len(y) + ypad[1]) * dy
    extent = (x[0] - dx / 2, x[-1] + dx / 2, y[0] - dy / 2, y[-1] + dy / 2)
    missing = ~np.isfinite(z) | (z < -12000) | (z > 10000)
    rgba = CMAP(NORM(np.clip(-z, 0, 4000)), bytes=True)
    rgba[z >= 0] = LAND
    rgba[missing] = [255, 255, 255, 255]
    # Use the formal mask only where the display terrain is missing, as in Fig. 5.
    if route is not None and missing.any():
        i, j = np.where(missing)
        w, e, s, n = box
        mi = np.clip(
            np.rint((y[i] - s) / route["step"][1]).astype(int), 0, route["mask"].shape[0] - 1
        )
        mj = np.clip(
            np.rint((x[j] - w) / route["step"][0]).astype(int), 0, route["mask"].shape[1] - 1
        )
        is_land = route["mask"][mi, mj]
        rgba[i[is_land], j[is_land]] = LAND
    return dict(x=x, y=y, z=z, rgba=rgba, extent=extent, missing=missing)


def display_track_check(region, bg):
    x, y = bg["x"], bg["y"]
    xy = region["xy"]
    cells = crossed_cells((xy - [x[0], y[0]]) / [x[1] - x[0], y[1] - y[0]])
    rows, cols = cells.T
    if (rows < 0).any() or (cols < 0).any() or (rows >= len(y)).any() or (cols >= len(x)).any():
        raise ValueError("ETOPO display coverage ends inside a route")
    z = bg["z"][rows, cols]
    return dict(
        display_cells_touched=len(z),
        display_land_cells=int(np.sum(z >= 0)),
        display_missing_cells=int(bg["missing"][rows, cols].sum()),
        display_highest_elevation_m=float(np.nanmax(z)),
    )


def metres_within_cell(a, b, row, col):
    """Clip the actual segment to a native pixel, including zero-length corner contact."""
    # Work in the original pixel coordinates so exact grid intersections survive conversion.
    origin = np.array([((a[0] % 360) * 240), ((a[1] + 90) * 240)])
    finish = np.array([((b[0] % 360) * 240), ((b[1] + 90) * 240)])
    delta = finish - origin
    start, end = 0.0, 1.0
    lower = np.array([col, row], dtype=float)
    for d, q, lo in zip(delta, origin, lower):
        if abs(d) < 1.0e-10:
            if q < lo - 1.0e-8 or q > lo + 1 + 1.0e-8:
                return None
        else:
            t0, t1 = sorted(((lo - q) / d, (lo + 1 - q) / d))
            start = max(start, t0)
            end = min(end, t1)
    if end < start - 1.0e-10:
        return None
    if end - start <= 1.0e-10:
        return 0.0
    x, y = a + start * (b - a)
    u, v = a + end * (b - a)
    return float(GEOD.inv(x, y, u, v)[2])


def original_terrain_check(rid, reg, cache):
    from download_study_terrain import native_track

    xy = reg["xy"]
    native_xy = xy.copy()
    native_xy[:, 0] %= 360
    native_xy[:, 1] += 90
    cells = crossed_cells(native_xy * 240 - 0.5)
    elevations = native_track(cache, rid, cells)
    hits = []
    for (row, col), z in zip(cells[elevations >= 0], elevations[elevations >= 0]):
        for segment, (a, b) in enumerate(zip(xy, xy[1:]), 1):
            metres = metres_within_cell(a, b, int(row), int(col))
            if metres is not None:
                lon = ((float(col) + 0.5) / 240 + 180) % 360 - 180
                lat = (float(row) + 0.5) / 240 - 90
                hits.append(
                    dict(
                        segment=segment,
                        cell_row=int(row),
                        cell_column=int(col),
                        centre_lon_lat=[lon, lat],
                        elevation_m=float(z),
                        line_length_in_cell_m=metres,
                    )
                )
    # A waypoint on a grid corner touches all four adjoining native cells.
    endpoints = {}
    for key, point in (("departure", native_xy[0]), ("destination", native_xy[-1])):
        incident = crossed_cells(np.stack((point, point)) * 240 - 0.5)
        values = []
        for cell in incident:
            take = np.where(np.all(cells == cell, axis=1))[0]
            if len(take) != 1:
                raise ValueError("Native endpoint cache is incomplete: " + rid)
            values.append(float(elevations[take[0]]))
        endpoints[key] = {
            "adjacent_native_cells": len(values),
            "elevation_range_m": [min(values), max(values)],
        }
    return dict(
        native_endpoint_checks=endpoints,
        native_cells_touched=len(elevations),
        native_nonnegative_cells=int((elevations >= 0).sum()),
        native_highest_elevation_m=float(elevations.max()),
        native_nonnegative_contacts=hits,
    )


def degrees(value, longitude):
    if abs(value) < 1e-8:
        return "0°"
    suffix = ("E" if value > 0 else "W") if longitude else ("N" if value > 0 else "S")
    return f"{abs(value):g}°{suffix}"


XTICKS = {
    "R01": [-12, -8],
    "R02": [54, 58],
    "R03": [124, 128, 132],
    "R04": [-126, -122, -118],
    "R05": [-80, -76, -72],
    "R06": [151, 155],
}
BUOY_STYLE = dict(marker="o", s=12, facecolors="white", edgecolors="#252525", linewidths=0.71)


def map_style():
    from common_style import apply_aor_style
    from matplotlib.font_manager import FontProperties, findfont

    apply_aor_style()
    findfont(FontProperties(family="Times New Roman"), fallback_to_default=False)
    mpl.rcParams.update(
        {
            "font.family": "serif",
            "font.serif": ["Times New Roman"],
            "font.size": 9,
            "axes.labelsize": 9,
            "axes.titlesize": 10,
            "xtick.labelsize": 8,
            "ytick.labelsize": 8,
            "legend.fontsize": 8.5,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.linewidth": 0.65,
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
            "svg.fonttype": "none",
            "path.simplify": False,
            "savefig.bbox": None,
            "savefig.facecolor": "white",
        }
    )


def relief(ax, bg, box, is_world=False):
    w, e, s, n = box
    x, y = bg["x"], bg["y"]
    rgba = bg["rgba"]
    dx = x[1] - x[0]
    dy = y[1] - y[0]
    if is_world:
        x = np.r_[x[-1] - 360, x, x[0] + 360]
        rgba = np.concatenate((rgba[:, -1:], rgba, rgba[:, :1]), axis=1)

    def window(axis, lo, hi):
        return slice(
            max(0, np.searchsorted(axis, lo) - 1), min(len(axis), np.searchsorted(axis, hi) + 2)
        )

    i, j = window(y, s, n), window(x, w, e)
    sx, sy = x[j], y[i]
    ext = (sx[0] - dx / 2, sx[-1] + dx / 2, sy[0] - dy / 2, sy[-1] + dy / 2)
    if w < ext[0] - 1e-7 or e > ext[1] + 1e-7 or s < ext[2] - 1e-7 or n > ext[3] + 1e-7:
        raise ValueError("Base map does not span the requested view")
    ax.imshow(
        rgba[i, j], extent=ext, origin="lower", interpolation="nearest", aspect="auto", zorder=0
    )
    ax.set_xlim(w, e)
    ax.set_ylim(s, n)
    ax.set_aspect(1 / math.cos(math.radians((s + n) / 2)), adjustable="box")


def axes_format(ax, xticks, yticks):
    ax.set_xticks(xticks)
    ax.set_yticks(yticks)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda value, pos: degrees(value, True)))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda value, pos: degrees(value, False)))
    ax.set_axisbelow("line")
    ax.grid(color="#ccd2d7", lw=0.35, ls="--", alpha=0.8, zorder=1)
    ax.tick_params(length=2.0, width=0.58, pad=2)


def endpoints(ax, xy):
    for point, shape, size in ((xy[0], "^", 4.7), (xy[-1], "s", 4.2)):
        ax.plot(
            *point,
            linestyle="none",
            marker=shape,
            markersize=size,
            markerfacecolor=INK,
            markeredgecolor=INK,
            markeredgewidth=0.46,
            zorder=7,
        )


def buoy_marks(ax, coords):
    data = np.asarray(coords)
    dots = ax.scatter(data[:, 0], data[:, 1], **BUOY_STYLE, zorder=6)
    np.testing.assert_array_equal(dots.get_offsets(), data)


def outlined_label(ax, x, y, label, **style):
    # Keep the white rim and draw an ordinary text object above it so the
    # label remains selectable in a vector PDF.
    ax.text(
        x,
        y,
        label,
        color="white",
        path_effects=[pe.Stroke(linewidth=1.6, foreground="white")],
        **style,
    )
    ax.text(x, y, label, color=INK, **style)


def overview(ax, bg, regions):
    relief(ax, bg, WORLD, is_world=True)
    axes_format(ax, [-120, -60, 0, 60, 120], [-30, 0, 30, 60])
    ax.set_title("Global overview", pad=5.5, fontweight="normal")
    ax.set(xlabel="Longitude", ylabel="Latitude")
    offsets = {
        "R01": (8, 9),
        "R02": (-9, -7),
        "R03": (-11, 5),
        "R04": (-10, 14),
        "R05": (10, -6),
        "R06": (-9, -5),
    }
    for rid, reg in regions.items():
        w, e, s, n = reg["box"]
        x = (w + e) / 2
        y = (s + n) / 2
        ax.add_patch(
            Rectangle(
                (w, s), e - w, n - s, facecolor="none", edgecolor="#202020", lw=0.72, zorder=3
            )
        )
        dx, dy = offsets[rid]
        outlined_label(
            ax,
            x + dx,
            y + dy,
            rid,
            ha="left" if dx > 0 else "right",
            va="center",
            fontsize=8,
            fontweight="bold",
            zorder=4,
        )


def stations_detail(ax, bg, points):
    # A wider true-coordinate view leaves room between nearby labels and the frame.
    coords = np.asarray(points)
    cx, cy = coords.mean(axis=0)
    box = (cx - 0.88, cx + 0.88, coords[:, 1].min() - 0.19, coords[:, 1].max() + 0.19)
    ax.add_patch(
        Rectangle(
            (box[0], box[2]),
            box[1] - box[0],
            box[3] - box[2],
            facecolor="none",
            edgecolor="#555555",
            lw=0.68,
            zorder=4,
        )
    )
    zoom = ax.inset_axes([0.53, 0.037, 0.435, 0.37], zorder=8)
    relief(zoom, bg, box)
    zoom.set_xticks([])
    zoom.set_yticks([])
    for spine in zoom.spines.values():
        spine.set_visible(True)
        spine.set_color("#515151")
        spine.set_linewidth(0.6)
    buoy_marks(zoom, coords)
    zoom.set_title("Buoy detail", fontsize=7.6, pad=2)
    return zoom


def draw(regions, backgrounds, stations, world):
    map_style()
    fig = plt.figure(figsize=(9.40, 8.78), dpi=125, facecolor="white")
    fw, fh = fig.get_size_inches()

    def page_axes(left, bottom, width, height):
        return fig.add_axes([left / fw, bottom / fh, width / fw, height / fh])

    fig.text(
        0.5,
        0.976,
        "Study areas for multi-day voyage planning",
        ha="center",
        va="top",
        fontsize=13,
        fontweight="bold",
    )
    # Three slender north–south boxes retain the same map scale within their row.
    top, bottom = 4.91, 0.80
    upper_h, lower_h = 3.06, 3.42
    overview_ax = page_axes(0.58, top + 0.26, 5.16, 2.54)
    overview(overview_ax, world, regions)
    left = {"R01": 6.29, "R02": 7.99, "R03": 0.60, "R04": 3.19, "R05": 5.41, "R06": 8.09}
    panels = {}
    submaps = {}
    for idx, (rid, reg) in enumerate(regions.items()):
        upper = idx < 2
        height = upper_h if upper else lower_h
        ax = page_axes(left[rid], top if upper else bottom, height * reg["ratio"], height)
        panels[rid] = ax
        bg = backgrounds[rid]
        box = reg["box"]
        _, _, s, n = box
        relief(ax, bg, box)
        yt = np.arange(5 * math.ceil((s + 0.3) / 5), n - 0.3, 5)
        axes_format(ax, XTICKS[rid], yt)
        ax.set_title(
            f"({chr(97+idx)}) {rid}\n{DISPLAY[rid]}",
            fontsize=9.0,
            linespacing=1.08,
            pad=5.5,
        )
        if not upper:
            ax.set_xlabel("Longitude", labelpad=1.5)
        if rid == "R03":
            ax.set_ylabel("Latitude", labelpad=2)
        xy = reg["xy"]
        if rid in stations:
            buoy_marks(ax, stations[rid])
        endpoints(ax, xy)
        if rid == "R05":
            submaps["R05"] = stations_detail(ax, bg, stations[rid])
    handles = [
        Line2D(
            [],
            [],
            linestyle="none",
            marker="s",
            markersize=5.5,
            markerfacecolor="none",
            markeredgecolor="#202020",
            markeredgewidth=0.72,
            label="Study area (overview)",
        )
    ]
    for marker, size, label in (("^", 4.7, "S: Start"), ("s", 4.2, "G: Destination")):
        handles.append(
            Line2D([], [], marker=marker, color=INK, mew=0.45, ms=size, lw=0, label=label)
        )
    handles.append(
        Line2D(
            [],
            [],
            marker="o",
            markersize=math.sqrt(BUOY_STYLE["s"]),
            mec="#252525",
            mew=0.71,
            mfc="white",
            lw=0,
            label="NOAA moored buoy (n = 22)",
        )
    )
    legend = fig.legend(
        handles=handles,
        loc="lower center",
        bbox_to_anchor=(0.5, 0.024),
        ncol=4,
        frameon=False,
        handlelength=2.4,
        columnspacing=1.65,
        handletextpad=0.46,
        borderaxespad=0,
        fontsize=8.5,
    )
    fig.text(
        0.5,
        0.009,
        "Bathymetry: NOAA ETOPO 2022 (display only).",
        fontsize=8.0,
        ha="center",
        va="bottom",
    )
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    all_axes = [overview_ax] + list(panels.values())
    page = fig.bbox
    for ax in all_axes + list(submaps.values()):
        if any(len(line.get_xdata()) > 1 for line in ax.lines):
            raise ValueError("A map contains a line joining geographic points")
        items = [
            ax.title,
            ax.xaxis.label,
            ax.yaxis.label,
            *ax.get_xticklabels(),
            *ax.get_yticklabels(),
        ]
        for item in items:
            if not item.get_visible() or not item.get_text():
                continue
            bounds = item.get_window_extent(renderer)
            if (
                bounds.x0 < page.x0
                or bounds.y0 < page.y0
                or bounds.x1 > page.x1
                or bounds.y1 > page.y1
            ):
                raise ValueError("Clipped text: " + item.get_text())
        for ticks in (ax.get_xticklabels(), ax.get_yticklabels()):
            boxes = [
                a.get_window_extent(renderer) for a in ticks if a.get_visible() and a.get_text()
            ]
            if any(a.overlaps(b) for i, a in enumerate(boxes) for b in boxes[i + 1 :]):
                raise ValueError("Overlapping ticks on " + ax.get_title())
    geometry = {}
    scopes = {rid: ax.get_tightbbox(renderer) for rid, ax in panels.items()}
    scopes["Global"] = overview_ax.get_tightbbox(renderer)
    for label, a in scopes.items():
        for other, b in scopes.items():
            if label < other and a.overlaps(b):
                raise ValueError("Panel text overlaps: " + label + " / " + other)
        if a.overlaps(legend.get_window_extent(renderer)):
            raise ValueError("Legend overlaps " + label)
    for rid, ax in panels.items():
        size = ax.get_window_extent(renderer)
        ratio = size.width / size.height
        if not math.isclose(ratio, regions[rid]["ratio"], rel_tol=1e-6):
            raise ValueError("Map aspect: " + rid)
        geometry[rid] = dict(width_height_ratio=ratio, mean_latitude_cosine_aspect=True)
    return fig, geometry


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--experiment", type=Path, default=DEFAULT_INPUT, help="Read-only formal input directory"
    )
    parser.add_argument("--cache", type=Path, default=CACHE)
    parser.add_argument("--output-dir", type=Path, default=OUT)
    parser.add_argument(
        "--preview", type=Path, help="Render one proof at 160 dpi instead of the publication files"
    )
    args = parser.parse_args()
    source = args.experiment.resolve()
    cache = args.cache.resolve()
    out = args.output_dir.resolve()
    writes = [cache, out] + ([args.preview.resolve()] if args.preview else [])
    if any(w == source or source in w.parents for w in writes):
        raise ValueError("All figure files must be outside the formal experiment")
    regions, checks = route_inputs(source)
    stations, deployments, counts = buoy_inputs(source, regions)
    world = terrain(cache, "global", 80, WORLD)
    backgrounds = {}
    for rid, reg in regions.items():
        bg = terrain(cache, rid, 4, reg["box"], reg)
        backgrounds[rid] = bg
        checks[rid].update(display_track_check(reg, bg))
        checks[rid].update(original_terrain_check(rid, reg, cache))
    flagged = [r for r in ROUTES if checks[r]["native_nonnegative_cells"]]
    fig, aspects = draw(regions, backgrounds, stations, world)
    if args.preview:
        args.preview.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(args.preview, dpi=160)
        print("Preview:", args.preview)
        plt.close(fig)
        return
    out.mkdir(parents=True, exist_ok=True)
    png = out / (STEM + ".png")
    pdf = out / (STEM + ".pdf")
    fig.savefig(
        png, dpi=600, metadata={"Title": "Study areas for multi-day voyage planning", "Source": DOI}
    )
    fig.savefig(
        pdf,
        dpi=600,
        metadata={
            "Title": "Study areas for multi-day voyage planning",
            "Subject": "Study-area bounds, departure and destination points and NOAA moored buoy locations. ETOPO 2022 bathymetry is for display only.",
        },
    )
    plt.close(fig)
    audit = {
        "product": STEM,
        "terrain_doi": DOI,
        "regional_display_spacing_arcmin": 1,
        "native_check_spacing_arcsec": 15,
        "geodesic": "WGS84, minimum distance to successive geodesic segments",
        "source_hashes": {
            s: sha256(source / s)
            for s in (
                "inputs/registry.json",
                "inputs/buoy_checks/matched_wave_heights.csv",
                "inputs/buoy_checks/stationmetadata.xml",
            )
        },
        "route_checks": checks,
        "map_aspects": aspects,
        "map_content": "Study-area boxes, unconnected endpoints and buoy stations. No track or waypoint sequence is drawn.",
        "initial_route_geometry_exceptions_on_native_terrain": flagged,
        "unique_stations": {r: len(v) for r, v in stations.items()},
        "matched_station_days": counts,
        "buoy_coordinates": "One marker per station, at the most recent successfully matched deployment.",
        "deployments": deployments,
        "outputs_sha256": {"png": sha256(png), "pdf": sha256(pdf)},
    }
    write_json(cache / "study_areas_checks.json", audit)
    print("Saved", png, pdf, flush=True)


if __name__ == "__main__":
    main()
