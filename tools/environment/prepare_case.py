"""Validate seven daily fields on the frozen navigation grid; publish ready.json last."""

import csv
import io
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from contextlib import ExitStack
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

from fetch_formal import BASE, RAW, CASES, FROZEN, REGISTRY, atomic, put, raw_path, sha
from input_geometry import get_geometry
from ocean_idw import interpolate_group, serialized


def get_daily_wind(source, case):
    start = datetime.fromisoformat(case["date"])
    meta = json.loads(source.read_text("utf8"))
    assert meta["forecast_reference_time"] == case["date"] + "T00:00:00Z"
    assert [r["lead_hours"] for r in meta["records"]] == list(range(0, 145, 24))
    south, north, west, east = case["area"]
    longitudes = f"{(west-1)%360}:{(east+1)%360}"
    exe = shutil.which("wgrib2")
    if not exe:
        raise RuntimeError("wgrib2 is required")
    frames = []
    with tempfile.TemporaryDirectory(prefix="stdfso.wind.") as tmp:
        tmp = Path(tmp)

        def native(args):
            return subprocess.run(
                [exe, *args],
                cwd=tmp,
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                env={**os.environ, "OMP_NUM_THREADS": "1"},
            ).stdout.decode("ascii", "replace")

        for day, rec in enumerate(meta["records"]):
            g = source.parent / rec["local_file"]
            assert sha(g) == rec["sha256"]
            shutil.copyfile(g, tmp / "wind.grb2")
            date = start + timedelta(days=day)
            inv = [v for v in native(["wind.grb2", "-s", "-vt"]).splitlines() if ":vt=" in v]
            assert len(inv) == 2 and all(
                ":vt=" + date.strftime("%Y%m%d%H") in v
                and ":d=" + start.strftime("%Y%m%d%H") + ":" in v
                for v in inv
            ), inv
            assert any(":UGRD:10 m above ground:" in v for v in inv) and any(
                ":VGRD:10 m above ground:" in v for v in inv
            )
            local = f"r{day}.grb"
            n = f"w{day}.nc"
            native(["wind.grb2", "-small_grib", longitudes, f"{south-1}:{north+1}", local])
            native([local, "-netcdf", n])
            with xr.open_dataset(io.BytesIO((tmp / n).read_bytes())) as d:
                (un,) = [k for k in d.data_vars if k.startswith("UGRD")]
                (vn,) = [k for k in d.data_vars if k.startswith("VGRD")]
                ds = d[[un, vn]].rename({un: "u10", vn: "v10"}).load()
                assert str(ds.time.values[0])[:10] == date.date().isoformat()
                assert ds.u10.attrs["units"] in ("m/s", "m s-1") and ds.v10.attrs["units"] in (
                    "m/s",
                    "m s-1",
                )
                ds = (
                    ds.assign_coords(longitude=((ds.longitude + 180) % 360) - 180)
                    .sortby("longitude")
                    .sortby("latitude")
                )
                assert (
                    ds.longitude.values[0] <= west
                    and ds.longitude.values[-1] >= east
                    and ds.latitude.values[0] <= south
                    and ds.latitude.values[-1] >= north
                )
                frames.append(ds)
    return xr.concat(frames, dim="time")


def prepare(c):
    home = Path(c["case_dir"])
    marker = Path(c["ready_path"])
    registry_sha = sha(REGISTRY)
    if marker.exists():
        m = json.loads(marker.read_text("utf8"))
        man = Path(c["manifest_path"])
        assert (
            m["registry_sha256"] == registry_sha
            and m["manifest_sha256"] == sha(man)
            and m["seed_sha256"] == sha(Path(c["seed_path"]))
        )
        catalogue = json.loads(man.read_text("utf8"))
        outdir = Path(c["environment_root"]) / c["directory"]
        assert catalogue["output_files"] == FROZEN[c["id"]]["files"]
        assert all(sha(outdir / k) == v for k, v in catalogue["output_files"].items())
        return
    south, north, west, east = c["area"]
    lat = np.linspace(south, north, 12 * (north - south) + 1)
    lon = np.linspace(west, east, 12 * (east - west) + 1)
    date = datetime.fromisoformat(c["date"])
    days = pd.date_range(date, periods=7)
    out = Path(c["environment_root"]) / c["directory"]
    out.mkdir(parents=True, exist_ok=True)
    files = {k: raw_path(c, k) for k in ("bathy", "wave", "cur", "wind")}
    meta = {
        k: dict(
            path=(Path("source") / f.relative_to(RAW)).as_posix(),
            bytes=f.stat().st_size,
            sha256=sha(f),
        )
        for k, f in files.items()
    }
    for kind in ("bathy", "wave", "cur"):
        f = files[kind]
        m = json.loads(f.with_suffix(".source.json").read_text("utf8"))
        assert m["sha256"] == meta[kind]["sha256"]
        meta[kind]["request"] = m["request"]
    winds = get_daily_wind(files["wind"], c)
    assert np.array_equal(winds.time.values, days.values)
    rows = []
    route_avail = {}
    hashes = {}
    with ExitStack() as stack:

        def open_nc(key):
            st = stack.enter_context(files[key].open("rb"))
            return stack.enter_context(
                xr.open_dataset(st, engine="h5netcdf", decode_timedelta=False)
            )

        bathy, waves, currents = (open_nc(k) for k in ("bathy", "wave", "cur"))
        assert bathy.deptho.attrs["units"] == "m"
        grid_select = dict(latitude=lat, longitude=lon, method="nearest", tolerance=0.0001)
        depth = bathy.deptho.sel(**grid_select).transpose("latitude", "longitude").values
        obstacles, water, points, cells, distance = get_geometry(c, depth)
        mask_path = out / "obstacle_map.json"
        atomic(mask_path, json.dumps(obstacles).encode())
        hashes[mask_path.name] = sha(mask_path)
        seed_file = Path(c["seed_path"])
        atomic(seed_file, json.dumps(points).encode())
        assert waves.VMDR.attrs["standard_name"] == "sea_surface_wave_from_direction"
        assert waves.VTPK.attrs["units"] == "s" and waves.VHM0.attrs["units"] == "m"
        assert np.allclose(currents.depth.values, [0.494025], atol=1e-4)
        assert currents.uo.attrs["standard_name"] == "eastward_sea_water_velocity"
        assert currents.vo.attrs["standard_name"] == "northward_sea_water_velocity"
        for day in days:
            stamp = day.strftime("%Y%m%d")
            av = np.ones_like(water)
            specs = [
                (
                    "cur",
                    currents.sel(time=day).isel(depth=0),
                    [(["uo", "vo"], ["currentDataU", "currentDataV"], False)],
                ),
                (
                    "wave",
                    waves.sel(time=day),
                    [
                        (["VHM0"], ["waveDataH"], False),
                        (["VTPK"], ["waveDataP"], False),
                        (["VMDR"], ["waveDataD"], True),
                    ],
                ),
                (
                    "wind",
                    winds.sel(time=day),
                    [(["u10", "v10"], ["windDataU", "windDataV"], False)],
                ),
            ]
            for kind, source, fields in specs:
                ds = (
                    source.interp(latitude=lat, longitude=lon)
                    if kind == "wind"
                    else source.sel(**grid_select)
                )
                assert np.allclose(ds.latitude.values, lat, rtol=0, atol=0.0001) and np.allclose(
                    ds.longitude.values, lon, rtol=0, atol=0.0001
                )
                payload = dict(
                    projectName=stamp, area=obstacles["area"], gridXY=obstacles["gridXY"]
                )
                for sources, keys, circular in fields:
                    values = [
                        np.asarray(ds[k].transpose("latitude", "longitude").values, dtype=float)
                        for k in sources
                    ]
                    missing = ~np.logical_and.reduce([np.isfinite(v) for v in values])
                    fixed, initial, filled, residual = interpolate_group(
                        values, water, missing, circular
                    )
                    for key, arr in zip(keys, fixed):
                        finite = arr[water & np.isfinite(arr)]
                        assert len(finite) > 0
                        if key == "waveDataD":
                            assert finite.min() >= 0 and finite.max() <= 360
                        if key == "waveDataP":
                            assert finite.min() > 0
                        if key == "waveDataH":
                            assert finite.min() >= 0
                        av &= np.isfinite(arr)
                        payload[key] = serialized(arr)
                        rows.append(
                            dict(
                                date=stamp,
                                field=key,
                                water_cells=int(water.sum()),
                                initial_missing=initial,
                                filled=filled,
                                still_missing=residual,
                                minimum=finite.min(),
                                median=np.median(finite),
                                maximum=finite.max(),
                            )
                        )
                file = out / (stamp + "_" + kind + ".json")
                atomic(file, json.dumps(payload, separators=(",", ":"), allow_nan=False).encode())
                hashes[file.name] = sha(file)
            route_avail[stamp] = sum(1 for p in cells if not av[p])
            rows.append(
                dict(
                    date=stamp,
                    field="all_fields_available",
                    water_cells=int(water.sum()),
                    still_missing=int(np.sum(water & ~av)),
                )
            )
    assert len(hashes) == 22
    checks = io.StringIO(newline="")
    writer = csv.DictWriter(checks, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)
    atomic(home / "input_checks.csv", checks.getvalue().encode())
    manifest = dict(
        scene=c["id"],
        route=c["route_id"],
        departureUTC=date.strftime("%Y-%m-%d") + f"T{c['hour']:02d}:00:00Z",
        role="Registered historical multi-day planning scenario using a constructed offshore initial voyage.",
        time_rule="00 UTC wave field, surface current daily mean, 00 UTC GFS dates at 0..144 h. Archived Copernicus fields may assimilate observations after departure.",
        raw_sources=meta,
        wind_init=c["date"] + "T00:00:00Z",
        wind_system="NOAA GFS operational 0.25 degrees",
        lead_hours=list(range(0, 145, 24)),
        wind_interpolation="linear u/v",
        missing_policy="ocean_idw_v1",
        lat_order="south to north",
        lon_order="west to east",
        registry_sha256=registry_sha,
        output_files=hashes,
        mask_sha256=hashes["obstacle_map.json"],
        seed_sha256=sha(seed_file),
        initial_geometry_cells_with_unavailable_fields=route_avail,
    )
    registered = FROZEN[c["id"]]
    if hashes != registered["files"] or sha(seed_file) != registered["seed_sha256"]:
        raise ValueError("Processed inputs differ from the archived files for " + c["id"])
    put(Path(c["manifest_path"]), manifest)
    put(
        marker,
        dict(
            case_id=c["id"],
            date=c["date"],
            end_date=c["end_date"],
            registry_sha256=registry_sha,
            manifest_sha256=sha(Path(c["manifest_path"])),
            seed_sha256=sha(seed_file),
            mask_sha256=hashes["obstacle_map.json"],
            file_count=len(hashes),
            waypoints=len(points),
            distance_nm_geodesic=distance,
            nominal_estimate_hours=distance / 18,
            validated_grid=obstacles["gridXY"],
            initial_geometry_cells_with_unavailable_fields=route_avail,
            initial_geometry_supercover_cells=len(cells),
        ),
    )
    print("READY", c["id"], len(points), "points", round(distance, 1), "nmi", flush=True)
