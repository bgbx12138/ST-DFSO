"""Collect versioned Copernicus fields by region/month and GFS wind records by run/lead."""

import hashlib
import json
import os
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
import subprocess
from contextlib import contextmanager
import msvcrt


PACKAGE = Path(__file__).resolve().parents[2]
BASE = Path(os.environ["STDFSO_INPUT_ROOT"]).resolve()
RAW = Path(os.environ.get("STDFSO_RAW_ROOT", BASE / "source")).resolve()
REGISTRY = PACKAGE / "config/registry.json"
REG = json.loads(REGISTRY.read_text("utf8"))
FROZEN = json.loads((PACKAGE / "config/input_manifest.json").read_text("utf8"))["cases"]
CASES = {}
for recorded in REG["cases"]:
    case = dict(recorded)
    case_dir = BASE / "cases" / case["id"]
    case.update(
        case_dir=case_dir,
        environment_root=case_dir / "environment",
        seed_path=case_dir / "geometry/seed.json",
        manifest_path=case_dir / "manifest.json",
        ready_path=case_dir / "ready.json",
    )
    CASES[case["id"]] = case
SOURCES = {
    "bathy": dict(
        dataset_id="cmems_mod_glo_phy_anfc_0.083deg_static",
        dataset_version="202211",
        dataset_part="bathy",
        variables=["deptho"],
    ),
    "wave": dict(
        dataset_id="cmems_mod_glo_wav_anfc_0.083deg_PT3H-i",
        dataset_version="202411",
        variables=["VHM0", "VTPK", "VMDR"],
    ),
    "cur": dict(
        dataset_id="cmems_mod_glo_phy-cur_anfc_0.083deg_P1D-m",
        dataset_version="202406",
        variables=["uo", "vo"],
        minimum_depth=0.49,
        maximum_depth=0.51,
    ),
}


def sha(p):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(2**20), b""):
            h.update(chunk)
    return h.hexdigest()


def atomic(path, b):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".part.{os.getpid()}")
    tmp.write_bytes(b)
    os.replace(tmp, path)


def put(path, obj):
    atomic(path, (json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode())


def raw_path(case, kind):
    if kind == "wind":
        return RAW / "gfs" / case["date"] / "source.json"
    folder = RAW / "copernicus" / case["route_id"]
    return folder / (kind + ".nc") if kind == "bathy" else folder / case["period"] / (kind + ".nc")


def cmems(case, kind):
    import copernicusmarine
    import numpy as np
    import xarray as xr

    dest = raw_path(case, kind)
    marker = dest.with_suffix(".source.json")
    if (
        dest.exists()
        and marker.exists()
        and sha(dest) == json.loads(marker.read_text("utf8"))["sha256"]
    ):
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    south, north, west, east = case["area"]

    request = FROZEN[case["id"]]["raw_sources"][kind]["request"]
    windows = [
        c
        for c in CASES.values()
        if c["period"] == case["period"] and c["route_id"] == case["route_id"]
    ]
    tmp = dest.with_name(kind + ".pending.nc")
    copernicusmarine.subset(
        **request,
        output_directory=dest.parent,
        output_filename=tmp.name,
        disable_progress_bar=True,
        overwrite=True,
    )
    source = tmp
    with source.open("rb") as stream, xr.open_dataset(stream, engine="h5netcdf") as ds:
        assert set(SOURCES[kind]["variables"]) <= set(ds.data_vars)
        assert ds.latitude.values[0] <= south + 0.0001 and ds.latitude.values[-1] >= north - 0.0001
        assert ds.longitude.values[0] <= west + 0.0001 and ds.longitude.values[-1] >= east - 0.0001
        if kind != "bathy":
            for w in windows:
                for i in range(7):
                    date = np.datetime64(w["date"]) + np.timedelta64(i, "D")
                    assert date in ds.time.values, (kind, w["id"], i)
        if kind == "cur":
            assert len(ds.depth.values) == 1 and abs(ds.depth.values[0] - 0.494025) < 0.0001
    os.replace(tmp, dest)
    put(marker, dict(request=request, sha256=sha(dest), bytes=dest.stat().st_size, verified=True))


def get_wind(case):
    import requests
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry

    dest = raw_path(case, "wind")
    dest.parent.mkdir(parents=True, exist_ok=True)
    date = datetime.fromisoformat(case["date"])
    compact = date.strftime("%Y%m%d")

    def one(lead):
        url = f"https://noaa-gfs-bdp-pds.s3.amazonaws.com/gfs.{compact}/00/atmos/gfs.t00z.pgrb2.0p25.f{lead:03d}"
        g = dest.parent / f"f{lead:03d}.grb2"
        meta = g.with_suffix(".json")
        if g.exists() and meta.exists():
            old = json.loads(meta.read_text("utf8"))
            if sha(g) == old["sha256"]:
                return old
        with requests.Session() as client:
            client.mount(
                "https://",
                HTTPAdapter(
                    max_retries=Retry(
                        total=4, backoff_factor=0.6, status_forcelist=[429, 500, 502, 503, 504]
                    )
                ),
            )
            idx = client.get(url + ".idx", timeout=(20, 45))
            idx.raise_for_status()
            lines = [x.split(":") for x in idx.text.splitlines()]
            total = bytearray()
            fields = []
            for var in ("UGRD", "VGRD"):
                (j,) = [j for j, r in enumerate(lines) if r[3:5] == [var, "10 m above ground"]]
                a, b = int(lines[j][1]), int(lines[j + 1][1]) - 1
                resp = client.get(
                    url + "?field=" + var, headers={"Range": f"bytes={a}-{b}"}, timeout=(25, 90)
                )
                assert resp.status_code == 206 and resp.headers["Content-Range"].startswith(
                    f"bytes {a}-{b}/"
                ), (url, resp.status_code)
                blob = resp.content
                assert len(blob) == b - a + 1 and blob[:4] == b"GRIB" and blob[-4:] == b"7777"
                fields.append(
                    dict(field=var, first=a, last=b, sha256=hashlib.sha256(blob).hexdigest())
                )
                total.extend(blob)
        atomic(g, total)
        meta_data = dict(
            source=url,
            lead_hours=lead,
            valid_time=(date + timedelta(hours=lead)).isoformat() + "Z",
            sha256=sha(g),
            bytes=len(total),
            fields=fields,
            local_file=g.name,
        )
        put(meta, meta_data)
        return meta_data

    fields = [one(lead) for lead in range(0, 145, 24)]
    put(
        dest,
        dict(
            forecast_reference_time=case["date"] + "T00:00:00Z",
            model="NOAA NCEP GFS deterministic forecast",
            records=fields,
        ),
    )


@contextmanager
def resource_lock(target):
    lock_path = target.with_name(target.name + ".lock")
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with lock_path.open("a+b") as lock:
        lock.seek(0, 2)
        if not lock.tell():
            lock.write(b"0")
            lock.flush()
        while True:
            lock.seek(0)
            try:
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
                break
            except OSError:
                time.sleep(2)
        try:
            yield
        finally:
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
