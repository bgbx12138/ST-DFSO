"""Run registered formal or ablation jobs, serially, using verified weather files."""

import argparse
import csv
from contextlib import contextmanager
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
import uuid

from build_overlays import ROOT, TARGET, base_entries, classpath, verify

ENTRY = "Navigation.Navigation3D.fsa.TableEntry211"
NATIVE_RUNNER = "Navigation.benchmark.NativeFinalRunner351"
ABLATION_RUNNER = "Navigation.benchmark.AblationRunner33"
FIXED = "Navigation.benchmark.WeatherRouteAudit"
DEFAULT_OUTPUT = Path("work")
CONFIG = ROOT / "config"
PROVIDER = ROOT / "src/main/python/navigation_safety/provider.py"


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for part in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(part)
    return h.hexdigest()


def write(path, value):
    part = path.with_name(path.name + ".tmp")
    part.write_text(
        json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf8"
    )
    part.replace(path)


def load_design(design):
    with (CONFIG / (design + "_jobs.csv")).open(encoding="utf8", newline="") as stream:
        return list(csv.DictReader(stream))


def results_path(work, design, job):
    arm = job["arm"] if design == "formal" else job["variant"]
    return work / design / job["case_id"] / f"{job['rep']}_{job['goal']}_{arm}"


@contextmanager
def serial_workspace(work):
    import msvcrt

    work.mkdir(parents=True, exist_ok=True)
    with (work / ".serial.lock").open("a+b") as lock:
        if not lock.tell():
            lock.write(b"0")
            lock.flush()
        lock.seek(0)
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as exc:
            raise RuntimeError("This workspace already has a measured run.") from exc
        try:
            yield
        finally:
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)


def frozen_runtime():
    release = read(ROOT / "experiment_freeze.json")
    package = read(CONFIG / "response_package.json")
    if (package["archived_response_revision"] != release["response_revision"]
            or digest(CONFIG / "model_files.json") != package["packaged_manifest_sha256"]):
        raise ValueError("Response package does not match its registered model manifest.")
    release["packaged_response_revision"] = package["packaged_response_revision"]
    entries = (TARGET / "overlays/cb", *base_entries())
    checks = release["formal_effective_classes_sha256"]
    verify(entries, checks)
    for mode, key in (
        ("controls", "control_overlay_classes_sha256"),
        ("ablation", "ablation_classes_sha256"),
    ):
        checked = release[key]
        verify((TARGET / "overlays" / mode, *entries), dict(checks, **checked))
    java = shutil.which("java")
    if java is None:
        raise RuntimeError("Put Java 11 on PATH.")
    ver = subprocess.run(
        [java, "-version"], check=True, capture_output=True, text=True
    ).stderr.strip()
    if not re.search(r'\bversion "11(?:[."]|$)', ver):
        raise RuntimeError("Use the registered Java major version 11.")
    return java, ver, entries, release


def isolated_env():
    result = os.environ.copy()
    for key in (
        "JDK_JAVA_OPTIONS",
        "JAVA_TOOL_OPTIONS",
        "_JAVA_OPTIONS",
        "CLASSPATH",
        "FSA_AVAILABILITY_PHASE",
        "FSA_REQUEST_CONTEXT211",
        "FSA_RESPONSE_TRACE",
        "FSA_AVAILABILITY_CALLS",
        "R1_COMPONENT_RELATIVE_WEIGHTS",
        "PYTHONPATH",
    ):
        result.pop(key, None)
    result.update(
        PYTHONDONTWRITEBYTECODE="1",
        PYTHONUTF8="1",
        PYTHONNOUSERSITE="1",
        OMP_NUM_THREADS="2",
        OPENBLAS_NUM_THREADS="2",
        MKL_NUM_THREADS="2",
    )
    return result


def source_root(inputs):
    if not (inputs / "cases").is_dir() and (inputs / "inputs/cases").is_dir():
        return inputs / "inputs"
    return inputs


def checked_inputs(inputs, spec, expected):
    case = spec["id"]
    case_root = inputs / "cases" / case / "environment"
    weather = case_root / case
    for name, stamp in expected["files"].items():
        f = weather / name
        if not f.is_file() or digest(f) != stamp:
            raise ValueError(f"{case}: missing or changed registered input {name}")
    seed = CONFIG / "initial_routes" / (spec["route_id"] + ".json")
    if digest(seed) != expected["seed_sha256"]:
        raise ValueError(f"{case}: initial waypoint sequence changed")
    return case_root, seed


def base_flags(spec, weather_root, bundle):
    return [
        f"-Dnav.weatherDate={spec['date'].replace('-','')}",
        "-Dfsa.auxRng.time=false",
        "-Dnav.inputRoot=" + str(weather_root),
        "-Dnav.missingPolicy=ocean_idw_v1",
        "-Dnav220.screen=false",
        "-Dnav.r1.rpcTimeoutSeconds=330",
        "-Dnav.r1.tableRevision=" + bundle["packaged_response_revision"],
    ]


def ensure_near(actual, expected, field):
    if not math.isfinite(actual) or not math.isclose(actual, expected, rel_tol=1e-8, abs_tol=1e-10):
        raise ValueError(f"{field}: {actual} differs from registered {expected}")


def prepare(work, input_root, spec, expected, runtime):
    from navigation_safety.unified_response import identity, encode

    java, _, common, freeze = runtime
    case = spec["id"]
    actual_revision = hashlib.sha256(encode(identity()).encode()).hexdigest()
    if actual_revision != freeze["packaged_response_revision"]:
        raise ValueError("Ship-response runtime differs from the verified release.")
    weather_root, seed = checked_inputs(input_root, spec, expected)
    prepared = work / "prepared" / case
    marker = prepared / "prepared.json"
    if marker.is_file():
        saved = read(marker)
        if saved.get("runtime_revision") != actual_revision:
            raise ValueError("Use a new work directory for this response package.")
        if (
            saved["weather_sha256"] != expected["weather_sha256"]
            or digest(prepared / "pool.sqlite3") != saved["pool_sha256"]
        ):
            raise ValueError("Prepared input or initial-response pool changed.")
        if digest(prepared / "config/seed_routes" / (case + ".json")) != expected["seed_sha256"]:
            raise ValueError("Common initial waypoint file changed in the workspace.")
        if digest(prepared / "config/voyage_speed.json") != digest(CONFIG / "voyage_speed.json"):
            raise ValueError("Voyage-speed configuration changed in the workspace.")
        return weather_root, seed, prepared, saved
    prepared.mkdir(parents=True, exist_ok=False)
    (prepared / "config/seed_routes").mkdir(parents=True)
    shutil.copyfile(seed, prepared / "config/seed_routes" / (case + ".json"))
    shutil.copyfile(CONFIG / "voyage_speed.json", prepared / "config/voyage_speed.json")
    selection = prepared / "initial-geometries"
    selection.mkdir()
    shutil.copyfile(seed, selection / "seed.json")
    pool = prepared / "pool.sqlite3"
    command = [
        java,
        *base_flags(spec, weather_root, freeze),
        "-Dpilot.simplifiedSeed=" + str(seed),
        "-cp",
        classpath(*common),
        ENTRY,
        sys.executable,
        str(PROVIDER),
        str(pool),
        str(prepared / "backend.json"),
        FIXED,
        case,
        spec["date"].replace("-", ""),
        str(selection),
        str(prepared / "audit"),
    ]
    with (prepared / "prepare.log").open("wb") as log:
        subprocess.run(
            command,
            cwd=prepared,
            env=isolated_env(),
            stdout=log,
            stderr=subprocess.STDOUT,
            check=True,
            timeout=3600,
        )
    audit = read(prepared / "audit/seed.json")
    backend = read(prepared / "backend.json")
    if not (
        audit["complete"]
        and audit["practical"]
        and audit["native_five_goal_match"]
        and not audit["contains_approximation"]
        and not any(backend[k] for k in ("failed", "approximate_responses", "transport_errors"))
    ):
        raise ValueError(f"{case}: native initial-route evaluation failed.")
    with sqlite3.connect(pool) as db:
        db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        keys = {r[0] for r in db.execute("SELECT input_sha256 FROM unified_responses")}
    db.close()
    if keys != audit["response_queries"].keys() or len(keys) != expected["initial_responses"]:
        raise ValueError("Initial-response pool must cover only the common input route.")
    for tag, wanted in expected["initial_five_costs"].items():
        ensure_near(audit["native_five_goal_costs"][tag], wanted, tag)
    ensure_near(audit["distance_nm"], expected["initial_distance_nm"], "initial distance")
    saved = {
        "runtime_revision": actual_revision,
        "case_id": case,
        "weather_sha256": expected["weather_sha256"],
        "seed_sha256": expected["seed_sha256"],
        "pool_sha256": digest(pool),
        "record_count": len(keys),
        "five_goal_values": audit["native_five_goal_costs"],
    }
    write(marker, saved)
    return weather_root, seed, prepared, saved


def variant_flags(arm):
    return (
        "off" if arm in ("MINUS_WAVE_INIT", "MINUS_EARLY_BOTH") else "wave",
        arm not in ("MINUS_EARLY_INSP", "MINUS_EARLY_BOTH"),
    )


def validate_budget_points(out, result, input_seed):
    observations = read(out / "case/common_observations.json")
    points = read(input_seed)
    index = {x["objective"]: x["points"] for x in observations["improvements"]}
    index[read(out / "case/report.json")["seed_cost"]] = points
    budgets = {}
    for cap, record in result["observations"]["endpoints"].items():
        if not record["available"]:
            budgets[cap] = {"available": False}
            continue
        assert record["cpu_upper"] <= int(cap)
        path = index[record["cost"]]
        assert path[0] == points[0] and path[-1] == points[-1]
        budgets[cap] = {
            "available": True,
            "cost": record["cost"],
            "cpu_upper_s": record["cpu_upper"],
            "checkpoint": record["checkpoint"],
            "points": path,
        }
    return budgets


def run_job(work, inputs, spec, expected, design, job, smoke, runtime, protocols):
    from collect_run import collect
    from cpu_observer import run_with_qpc

    java, version, common, freeze = runtime
    case = spec["id"]
    out = results_path(work, design, job)
    marker = out.with_suffix(".receipt.json")
    if marker.is_file():
        completed = read(marker)
        if completed.get("runtime_revision") != freeze["packaged_response_revision"]:
            raise ValueError("Use a new work directory for this response package.")
        assert completed["job_id"] == job["job_id"] and completed["smoke"] == smoke
        assert completed["sha_outcome"] == digest(out / "outcome.json")
        assert completed["sha_budget_routes"] == digest(out / "budget_routes.json")
        return completed

    weather, seed, prepared, pool = prepare(work, inputs, spec, expected, runtime)
    out.mkdir(parents=True, exist_ok=False)
    resp = out / "responses.sqlite3"
    shutil.copyfile(prepared / "pool.sqlite3", resp)
    is_ablation = design == "ablation"
    java_goal = protocols["objective_codes"][job["goal"]]
    arm = job["variant"] if is_ablation else "OFF_SF"
    method = protocols["algorithms"]["CB" if is_ablation else job["arm"]]
    if is_ablation:
        regions, early = variant_flags(arm)
        entries = (TARGET / "overlays/ablation", *common)
        runner = ABLATION_RUNNER
        signature = freeze["ablation_overlay_sha256"]
    else:
        regions, early = "wave", job["arm"] == "CB"
        entries = common if early else (TARGET / "overlays/controls", *common)
        runner = NATIVE_RUNNER
        signature = freeze["formal_runtime_signatures"][job["arm"]]

    caps = freeze["formal_caps"]
    limits = {k: caps[k] for k in ("work", "iterations", "millis", "population")}
    if smoke:
        limits.update(work=1000, iterations=1, millis=1500, population=2)
    run_id = "stdfso_" + uuid.uuid4().hex
    fields = expected["files"]
    environment_hash = hashlib.sha256(json.dumps(fields, sort_keys=True).encode()).hexdigest()
    arguments = {
        "scenario": case,
        "objective": java_goal,
        "algorithm": method,
        "arm": arm,
        "run-id": run_id,
        "seed-json": seed,
        "output": out / "case",
        "seed": job["seed"],
        "subsegments": limits["work"],
        "iterations": limits["iterations"],
        "millis": limits["millis"],
        "population": limits["population"],
        "environment-sha": environment_hash,
        "graph-sha": fields["obstacle_map.json"],
        "route-sha": expected["seed_sha256"],
        "supply-sha": digest(CONFIG / "model_files.json"),
        "evaluator-sha": signature,
    }
    if is_ablation or early:
        arguments["early-inspection"] = "true" if early else "false"
    command = [
        java,
        f"-Dpilot.waypointGoal={java_goal}",
        f"-Dpilot.regions={regions}",
        *base_flags(spec, weather, freeze),
        "-cp",
        classpath(*entries),
        ENTRY,
        sys.executable,
        str(PROVIDER),
        str(resp),
        str(out / "backend.json"),
        runner,
    ]
    for key, value in arguments.items():
        command.extend(("--" + key, str(value)))

    command_record = {
        "run_id": run_id,
        "configuration_id": job["job_id"],
        "configuration": {
            "id": job["job_id"],
            "scene": case,
            "goal": java_goal,
            "method": method,
            "arm": arm,
            "replicate": int(job["rep"]),
            "seed": int(job["seed"]),
            **limits,
        },
        "smoke": smoke,
        "environment_files": fields,
        "weather_manifest_sha256": pool["weather_sha256"],
        "departure_utc": expected["departure_utc"],
        "initial_response_pool": pool,
        "runtime_revision": freeze["packaged_response_revision"],
        "archived_response_revision": freeze["response_revision"],
        "java_version": version,
        "command": command,
        "source_runtime_signature": signature,
        "voyage_speed_model": freeze["voyage_speed_model"],
    }
    write(out / "launch.json", command_record)
    env = isolated_env()
    for key, file in (
        ("FSA_AVAILABILITY_PHASE", "phase.txt"),
        ("FSA_REQUEST_CONTEXT211", "context.json"),
        ("FSA_RESPONSE_TRACE", "responses.jsonl"),
        ("FSA_AVAILABILITY_CALLS", "calls.jsonl"),
    ):
        env[key] = str(out / file)
    cost = run_with_qpc(command, prepared, out / "console.log", env, 86400, out / "cpu_trace.jsonl")
    write(out / "cost.json", cost)
    if cost["returncode"] or not cost["complete_job_accounting"] or cost["observer_error"]:
        raise RuntimeError(
            f"{job['job_id']}: Java or CPU accounting failed. See {out/'console.log'}."
        )
    result = collect(out)
    for key, value in result["seed"]["five_goal_values"].items():
        ensure_near(value, expected["initial_five_costs"][key], key)
    actual = read(out / "case/actual_config.json")
    if (
        actual["departureHour"] != spec["hour"]
        or actual["navigationDate"] != spec["date"].replace("-", "")
        or Path(actual["dataFolder"]).resolve() != weather / case
    ):
        raise ValueError("Effective geography or departure time differs.")
    if is_ablation:
        report = read(out / "case/report.json")
        if (
            report["flags"]["earlyInspection"] != early
            or report["flags"]["pilotRegions"] != regions
        ):
            raise ValueError("Ablation switch mismatch.")
    write(out / "outcome.json", result)
    budget = validate_budget_points(out, result, seed)
    write(out / "budget_routes.json", budget)
    receipt = {
        "runtime_revision": freeze["packaged_response_revision"],
        "job_id": job["job_id"],
        "state": "completed",
        "smoke": smoke,
        "available_budgets": [int(k) for k, x in budget.items() if x["available"]],
        "process_tree_cpu_s": cost["process_tree_cpu_seconds"],
        "sha_outcome": digest(out / "outcome.json"),
        "sha_budget_routes": digest(out / "budget_routes.json"),
    }
    write(marker, receipt)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--design", choices=("formal", "ablation"), required=True)
    select = parser.add_mutually_exclusive_group(required=True)
    select.add_argument("--job")
    select.add_argument("--all", action="store_true")
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--work-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--smoke", action="store_true")
    opts = parser.parse_args()
    if os.name != "nt" or not __debug__:
        parser.error("The measured experiment requires Windows and Python assertions enabled.")
    if opts.smoke and opts.all:
        parser.error("Use a single registered job for a reduced smoke run.")
    # Python 3.9 on Windows can leave a missing relative path unresolved.
    work = opts.work_dir.absolute().resolve()
    inputs = source_root(opts.inputs.absolute().resolve())
    if work == inputs or inputs in work.parents:
        parser.error("Use a separate writable directory for all runtime outputs.")
    sys.path.insert(0, str(ROOT / "src/main/python"))
    os.environ.update({k: v for k, v in isolated_env().items() if k.endswith("_NUM_THREADS")})
    os.environ.pop("R1_COMPONENT_RELATIVE_WEIGHTS", None)
    registry = {v["id"]: v for v in read(CONFIG / "registry.json")["cases"]}
    manifests = read(CONFIG / "input_manifest.json")["cases"]
    protocol = read(CONFIG / "formal_protocol.json")
    jobs = load_design(opts.design)
    if opts.job:
        jobs = [job for job in jobs if job["job_id"] == opts.job]
        if len(jobs) != 1:
            parser.error("Unknown registered job ID.")
    active = frozen_runtime()
    with serial_workspace(work):
        for job in jobs:
            case = job["case_id"]
            print(
                json.dumps(
                    run_job(
                        work,
                        inputs,
                        registry[case],
                        manifests[case],
                        opts.design,
                        job,
                        opts.smoke,
                        active,
                        protocol,
                    )
                ),
                flush=True,
            )


if __name__ == "__main__":
    main()
