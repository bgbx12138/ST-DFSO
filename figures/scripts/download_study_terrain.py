"""Fetch and verify display-only NOAA ETOPO 2022 subsets for the study-area map."""

import argparse
import hashlib
import json
import math
import os
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

for variable in (
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "OMP_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
):
    os.environ[variable] = "1"

import numpy as np
import requests
from scipy.io import netcdf_file

SCRIPTS = Path(__file__).resolve().parent
DEFAULT_INPUT = SCRIPTS.parents[1] / "experiment_inputs"
CACHE = SCRIPTS / "terrain_cache"
DATASET = "https://oceanwatch.pifsc.noaa.gov/erddap/griddap/ETOPO_2022_v1_15s"
DOI = "https://doi.org/10.25921/fd45-gt74"
ROUTES = tuple("R%02d" % n for n in range(1, 7))
CELLS_PER_DEGREE = 240
WORLD = (-180.0, 180.0, -58.0, 72.0)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for part in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(part)
    return digest.hexdigest()


def write_json(path, value):
    temp = path.with_suffix(".json.tmp")
    temp.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(temp, path)


def study_bounds(experiment=None):
    registry = (SCRIPTS.parents[1] / "config" / "registry.json" if experiment is None
                else experiment / "inputs" / "registry.json")
    result = {}
    for case in read_json(registry)["cases"]:
        south, north, west, east = case["area"]
        box = (west, east, south, north)
        if result.setdefault(case["route_id"], box) != box:
            raise ValueError("Study box differs across dates: " + case["route_id"])
    if sorted(result) != list(ROUTES):
        raise ValueError("Expected the six registered study corridors")
    return result


def axis_slice(low, high, origin, size, stride):
    # ERDDAP cell centres are offset half a 15-arcsecond cell. Include a
    # sampled centre beyond both edges so the figure never extrapolates.
    start = max(0, math.floor(((low - origin) * CELLS_PER_DEGREE - 0.5) / stride) * stride)
    stop = min(size - 1, math.ceil(((high - origin) * CELLS_PER_DEGREE - 0.5) / stride) * stride)
    return start, stride, stop


def request_spec(route, bounds, stride):
    west, east, south, north = bounds
    y = axis_slice(south, north, -90.0, 43200, stride)
    if route == "global":
        x = (0, stride, 86400 - 1)
    else:
        # The NOAA service uses east-positive longitudes from 0 to 360.
        lo, hi = west % 360, east % 360
        if hi <= lo:
            raise ValueError("A study box crosses the ERDDAP longitude seam")
        x = axis_slice(lo, hi, 0.0, 86400, stride)
    query = "z" + "".join("[%d:%d:%d]" % axis for axis in (y, x))
    url = DATASET + ".nc?" + quote(query, safe=":")
    return url, y, x


def check_subset(path, y, x):
    with netcdf_file(str(path), "r", mmap=False) as data:
        lat = data.variables["latitude"][:].copy()
        lon = data.variables["longitude"][:].copy()
        z = data.variables["z"]
        expected = (
            lambda axis, origin: origin
            + (np.arange(axis[0], axis[2] + 1, axis[1]) + 0.5) / CELLS_PER_DEGREE
        )
        np.testing.assert_allclose(lat, expected(y, -90.0), rtol=0, atol=1e-8)
        np.testing.assert_allclose(lon, expected(x, 0.0), rtol=0, atol=1e-8)
        if z.shape != (lat.size, lon.size) or z.dimensions != ("latitude", "longitude"):
            raise ValueError("Bad ETOPO grid dimensions")
        units = getattr(z, "units", b"")
        units = units.decode() if isinstance(units, bytes) else str(units)
        if units and units.lower() not in ("meters", "meter", "m", "metres"):
            raise ValueError("Unknown ETOPO elevation units: " + units)
        title = getattr(data, "title", b"").decode("utf-8")
        if "ETOPO 2022" not in title or "Ice Surface" not in title:
            raise ValueError("Unexpected ETOPO product: " + title)
        return dict(
            shape_lat_lon=list(z.shape),
            vertical_units="metres",
            published_z_units_attribute=units or None,
            units_source="NOAA ETOPO 2022 User Guide, elevation in metres relative to EGM2008",
            product_title=title,
            native_longitude_axis="0 to 360 degrees east",
            actual_centres_west_east_south_north=[
                float(lon[0]),
                float(lon[-1]),
                float(lat[0]),
                float(lat[-1]),
            ],
        )


def fetch(subset, bounds, stride, cache, session):
    url, y, x = request_spec(subset, bounds, stride)
    target = cache / (subset + "_ETOPO2022_15s_stride%d.nc" % stride)
    meta = target.with_suffix(".json")
    if target.exists() and meta.exists():
        receipt = read_json(meta)
        if receipt["source_url"] == url and receipt["sha256"] == sha256(target):
            check_subset(target, y, x)
            print(subset, "verified cached subset", flush=True)
            return
    last_error = None
    for attempt in range(3):
        try:
            with tempfile.NamedTemporaryFile(dir=cache, suffix=".part", delete=False) as f:
                staged = Path(f.name)
            try:
                with session.get(url, stream=True, timeout=(12, 90)) as response:
                    response.raise_for_status()
                    with staged.open("wb") as outfile:
                        for chunk in response.iter_content(262144):
                            outfile.write(chunk)
                grid = check_subset(staged, y, x)
                record = dict(
                    subset=subset,
                    dataset="NOAA NCEI ETOPO 2022 v1, 15 arcseconds",
                    dataset_doi=DOI,
                    service=DATASET + ".html",
                    source_url=url,
                    requested_west_east_south_north=list(bounds),
                    native_stride=stride,
                    sample_spacing_degrees=stride / CELLS_PER_DEGREE,
                    downloaded_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    sha256=sha256(staged),
                    bytes=staged.stat().st_size,
                    display_only=True,
                    **grid,
                )
                os.replace(staged, target)
                write_json(meta, record)
            finally:
                if staged.exists():
                    staged.unlink()
            print(subset, grid["shape_lat_lon"], target.stat().st_size, "bytes", flush=True)
            return
        except (requests.RequestException, OSError, ValueError) as exc:
            last_error = exc
            if attempt < 2:
                print(subset, "retry:", exc, flush=True)
                time.sleep(2 * (attempt + 1))
    raise RuntimeError("ETOPO request failed: " + url) from last_error


def native_track(cache, route, cells):
    """Read the original 15-arcsecond pixels touched by the reference initial route, in small latitude strips."""
    cache.mkdir(parents=True, exist_ok=True)
    path = cache / (route + "_native_track.npz")
    meta = path.with_suffix(".json")
    fingerprint = hashlib.sha256(cells.astype("<i4").tobytes()).hexdigest()
    if path.exists() and meta.exists():
        receipt = read_json(meta)
        if receipt["cell_list_sha256"] == fingerprint and sha256(path) == receipt["sha256"]:
            with np.load(path, allow_pickle=False) as saved:
                assert np.array_equal(saved["indices"], cells)
                return saved["elevation_m"].copy()
    elevation = np.empty(len(cells), dtype=np.float32)
    requests_log = []
    with requests.Session() as session:
        session.headers["User-Agent"] = "ST-DFSO-Study-Corridor-Figure/1.0"
        groups = cells[:, 0] // 960
        for g in np.unique(groups):
            idx = np.flatnonzero(groups == g)
            ci, cj = cells[idx].T
            i0, i1 = int(ci.min()), int(ci.max())
            j0, j1 = int(cj.min()), int(cj.max())
            y, x = (i0, 1, i1), (j0, 1, j1)
            url = DATASET + ".nc?" + quote("z[%d:1:%d][%d:1:%d]" % (i0, i1, j0, j1), safe=":")
            for attempt in range(3):
                with tempfile.NamedTemporaryFile(dir=cache, suffix=".part", delete=False) as handle:
                    part = Path(handle.name)
                try:
                    with session.get(url, stream=True, timeout=(12, 75)) as r:
                        r.raise_for_status()
                        with part.open("wb") as outf:
                            for chunk in r.iter_content(262144):
                                outf.write(chunk)
                    check_subset(part, y, x)
                    with netcdf_file(str(part), "r", mmap=False) as ds:
                        vals = ds.variables["z"][:][ci - i0, cj - j0]
                        if np.any(~np.isfinite(vals)) or min(vals) < -12000 or max(vals) > 10000:
                            raise ValueError("Missing elevations on native route cells: " + route)
                        elevation[idx] = vals
                    requests_log.append(
                        dict(
                            source_url=url,
                            sha256=sha256(part),
                            native_pixel_count=len(idx),
                            retrieved_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                        )
                    )
                    break
                except (requests.RequestException, OSError, ValueError) as exc:
                    if attempt == 2:
                        raise
                    time.sleep(2 * (attempt + 1))
                finally:
                    part.unlink(missing_ok=True)
    with tempfile.NamedTemporaryFile(dir=cache, suffix=".npz", delete=False) as f:
        staging = Path(f.name)
    try:
        np.savez_compressed(staging, indices=cells, elevation_m=elevation)
        os.replace(staging, path)
    finally:
        staging.unlink(missing_ok=True)
    write_json(
        meta,
        dict(
            dataset_doi=DOI,
            product="ETOPO 2022 v1 global Ice Surface, 15 arcseconds",
            subset=route,
            description="All closed native grid cells touched by the reference initial route (geometry audit only)",
            display_only=True,
            cell_list_sha256=fingerprint,
            sha256=sha256(path),
            includes_cell_edge_and_corner_contacts=True,
            strip_requests=requests_log,
        ),
    )
    return elevation


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--experiment", type=Path, help="Archive root with inputs/registry.json (default: released registry)")
    parser.add_argument("--fig7", action="store_true", help="Only the R03 and R05 coastline tiles for Figure 7")
    parser.add_argument("--cache", type=Path, default=CACHE)
    args = parser.parse_args()
    cache = args.cache.resolve()
    inputs = [DEFAULT_INPUT] if args.experiment is None else [DEFAULT_INPUT, args.experiment]
    for protected in (p.resolve() for p in inputs):
        if protected == cache or protected in cache.parents:
            raise ValueError("The terrain cache must be outside the read-only experiment")
    args.cache.mkdir(parents=True, exist_ok=True)
    bounds = study_bounds(args.experiment)
    with requests.Session() as session:
        session.headers["User-Agent"] = "ST-DFSO-Study-Corridor-Figure/1.0"
        for route in (("R03", "R05") if args.fig7 else ROUTES):
            fetch(route, bounds[route], 4, args.cache, session)
        if not args.fig7:
            fetch("global", WORLD, 80, args.cache, session)


if __name__ == "__main__":
    main()
