"""Check the publication whitelist, hashes, experiment design and aggregate files."""

import argparse
import ast
import csv
import gzip
import hashlib
import json
import math
from pathlib import Path
import re
from collections import Counter
import zipfile

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "release_files.sha256"
BANNED_DIRS = {
    ".venv",
    "venv",
    "target",
    "runs",
    "__pycache__",
    ".graphflow",
    ".codex",
    ".idea",
    ".vscode",
    "outputs",
    "work",
    "experiment_inputs",
    "terrain_cache",
    "backups",
    "备份",
}
TEXT = {".txt", ".md", ".json", ".csv", ".xml", ".py", ".java", ".patch", ".sha256"}
ARCHIVES = {".npz", ".gz"}
SECRET_PATH = re.compile(
    r"(?i)(?:^|[^\w])[a-z]:[\\/]|/(?:Users|home|mnt/[a-z])/"
    r"|\b[A-Z]{2,12}-D-\d{2}-\d{4,}\b|台[灣湾]海峽|台[灣湾]海峡|Taiwan[S]trait|S1_S5_[t]aiwan"
    r"|Qingdao[T]oBusan|-----BEGIN (?:OPENSSH |RSA |EC |DSA )?PRIVATE KEY-----"
    r"|\b(?:gh[pousr]_[a-zA-Z0-9]{20,}|github_pat_[a-zA-Z0-9_]{25,}|AKIA[A-Z0-9]{16})\b"
)
PRIVATE_NAME = re.compile(
    r"(?i)^(?:\.env(?:\..*)?|credentials(?:\..*)?|id_rsa(?:\..*)?|secret(?:s)?\..*)$"
)
MAX_BYTES = 3 * 1024 * 1024


def read(relative):
    return json.loads((ROOT / relative).read_bytes())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def text_table(name):
    path = ROOT / name
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def report(allow_local_build=False):
    expected = {}
    for line in MANIFEST.read_text("utf8").splitlines():
        checksum, name = line.split("  ", 1)
        if name in expected or not re.fullmatch("[a-f0-9]{64}", checksum):
            raise ValueError("Malformed or repeated whitelist entry: " + name)
        expected[name] = checksum
    model = {x["file"]: x["sha256"] for x in read("config/model_files.json")}
    package = read("config/response_package.json")
    assert package["archived_response_revision"] == read("experiment_freeze.json")["response_revision"]
    assert package["packaged_manifest_sha256"] == digest(ROOT / "config/model_files.json")
    assert len(model) == 307
    current = {}
    for path in ROOT.rglob("*"):
        rel = path.relative_to(ROOT)
        if rel.parts[0] == ".git":
            continue
        if allow_local_build and any(x in BANNED_DIRS for x in rel.parts[:-1]):
            continue
        if (
            path.is_symlink()
            or any(x in BANNED_DIRS for x in rel.parts)
            or PRIVATE_NAME.match(path.name)
        ):
            if allow_local_build and path.is_dir() and path.name in BANNED_DIRS:
                continue
            raise ValueError("Unapproved path: " + rel.as_posix())
        if not path.is_file() or path == MANIFEST:
            continue
        name = rel.as_posix()
        ext = path.suffix
        if ext not in TEXT | ARCHIVES and name not in ("LICENSE", ".gitignore", ".gitattributes"):
            raise ValueError("Unapproved file type: " + name)
        size = path.stat().st_size
        if size > MAX_BYTES:
            raise ValueError("File exceeds the release limit: " + name)
        checksum = digest(path)
        if expected.get(name) != checksum:
            raise ValueError("File outside the whitelist or SHA-256 mismatch: " + name)
        if ext == ".npz":
            if model.get(name) != checksum:
                raise ValueError("Array outside the ship-response asset list: " + name)
            with zipfile.ZipFile(path) as bundle:
                if bundle.testzip() is not None or any(
                    not x.endswith(".npy") for x in bundle.namelist()
                ):
                    raise ValueError("Unexpected binary asset payload: " + name)
        else:
            if ext == ".gz":
                if name not in (
                    "data/formal_paired_inputs.csv.gz",
                    "data/Supplementary_Data_S2.csv.gz",
                    "data/Supplementary_Data_S4.csv.gz",
                ):
                    raise ValueError("Unexpected compressed data: " + name)
                with gzip.open(path, "rt", encoding="utf8") as handle:
                    source = handle.read()
            else:
                source = path.read_text("utf-8-sig")
            hit = SECRET_PATH.search(source)
            if hit:
                raise ValueError(f"Private path, screening ID or credential-like token in {name}")
            if ext == ".py":
                ast.parse(source, filename=name)
        current[name] = size
    if current.keys() != expected.keys():
        raise ValueError("Whitelist entries missing from the package")
    if any(expected.get(name) != checksum for name, checksum in model.items()):
        raise ValueError("The ship-response asset list differs from the verified package.")
    return current


def check_waypoints(rows):
    """Verify the complete S2 path key set, waypoint order and grid conversion."""
    areas = {c["id"]: c["area"] for c in read("config/registry.json")["cases"]}
    expected = {}
    for row in rows:
        if row["observation_status"] == "verified":
            key = row["case_id"], row["path_id"]
            count = int(float(row["waypoints"]))
            assert expected.setdefault(key, count) == count
    seen = Counter()
    with gzip.open(ROOT / "data/Supplementary_Data_S4.csv.gz", "rt", encoding="utf8") as stream:
        for point in csv.DictReader(stream):
            key = point["case_id"], point["path_id"]
            seen[key] += 1
            assert key in expected and int(point["waypoint_index"]) == seen[key]
            south, north, west, east = areas[key[0]]
            lat = south + int(point["grid_i"]) / 12
            lon = west + int(point["grid_j"]) / 12
            assert south <= lat <= north and west <= lon <= east
            assert abs(float(point["latitude_deg"]) - lat) < 1e-10
            assert abs(float(point["longitude_deg"]) - lon) < 1e-10
    assert seen == expected and len(seen) == 4825 and sum(seen.values()) == 138533


def check_supplementary(formal, paired, cases):
    """Match S1–S4 to the job tables and to the independent analysis inputs."""
    names = {"CB": "ST-DFSO", "ILS": "window ILS", "ACO": "ACO", "IAFSA": "IAFSA"}
    budgets = ("10", "30", "60", "120")
    objectives = {"VT": "time_h", "EC": "energy_GJ", "MMC": "MMC", "CEV": "CEV", "CC": "CC"}
    expected = {
        (j["case_id"], j["seed"], j["goal"], names[j["arm"]], cap)
        for j in formal
        for cap in budgets
    }
    departures = {r["id"]: f"{r['date']}T{r['hour']:02d}:00:00Z" for r in cases}
    rows = text_table("data/Supplementary_Data_S2.csv.gz")
    assert len(rows) == 28872
    check_waypoints(rows)
    inputs, observations = set(), {}
    unavailable = Counter()
    for row in rows:
        case, seed, goal, arm, cap = (row[k] for k in ("case_id", "seed", "goal", "arm", "cpu_s"))
        assert row["departure_utc"] == departures[case]
        if arm == "Input":
            assert not (seed or goal or cap or row["objective_cost"])
            assert row["path_id"] == "P0" and case not in inputs
            inputs.add(case)
            continue
        key = (case, seed, goal, arm, cap)
        assert key in expected and key not in observations
        observations[key] = row
        if row["observation_status"] == "no_paid_observation":
            assert not row["objective_cost"] and not row["path_id"]
            unavailable[cap] += 1
            continue
        assert row["observation_status"] == "verified" and re.fullmatch(r"P\d+", row["path_id"])
        assert 0 < float(row["cpu_upper_s"]) <= float(cap)
        score = float(row[objectives[goal]]) * (1e9 if goal == "EC" else 1.0)
        assert math.isclose(float(row["objective_cost"]), score, rel_tol=1e-12)
        if arm == "ST-DFSO":
            assert row["later_gain"] in ("0", "1")
            assert (float(row["objective_cost"]) < float(row["best_opening_cost"])) == (
                row["later_gain"] == "1"
            )
            assert 0 <= int(row["trials_scored"]) <= 8
    assert inputs == departures.keys() and observations.keys() == expected
    assert unavailable == {"10": 26}

    # The analysis tables store percentage reductions relative to each comparator.
    all_pairs = text_table("data/formal_paired_inputs.csv.gz")
    assert len(all_pairs) == 21600
    missing, seen = Counter(), set()
    for row in all_pairs:
        case = "_".join(row[k] for k in ("route_id", "period", "window"))
        group = (case, row["seed"], row["goal"])
        cap, ref = row["cpu_s"], names[row["reference"]]
        key = (*group, ref, cap)
        assert row["arm"] == "CB" and ref != "ST-DFSO" and key not in seen
        seen.add(key)
        cost = observations[(*group, "ST-DFSO", cap)]["objective_cost"]
        baseline = observations[key]["objective_cost"]
        pct = row["paired_objective_improvement_pct"]
        if cost and baseline:
            assert abs(100 * (1 - float(cost) / float(baseline)) - float(pct)) < 1e-9
        else:
            assert not pct
            missing[cap] += 1
    assert missing == {"10": 38}

    # Values in S1 are rounded after computing each paired change from full precision.
    metrics = [
        ("L_nm", "distance_nm", 3),
        ("VT_h", "time_h", 4),
        ("EC_GJ", "energy_GJ", 3),
        ("MMC", "MMC", 6),
        ("CEV", "CEV", 3),
        ("CC", "CC", 3),
        ("yaw_SD_deg", "yaw_SD_deg", 4),
        ("roll_SD_deg", "roll_SD_deg", 4),
    ]
    s1 = text_table("data/Supplementary_Data_S1.csv")
    assert len(s1) == 10800
    pending = {k for k in seen if k[-1] in ("60", "120")}
    for row in s1:
        group = (row["case_id"], row["seed"], row["goal"])
        key = (*group, row["comparator"], row["cpu_s"])
        pending.remove(key)
        control = observations[key]
        study = observations[(*group, "ST-DFSO", row["cpu_s"])]
        for label, field, places in metrics:
            x, y = float(study[field]), float(control[field])
            tolerance = 0.5 * 10 ** (-places) + 1e-8
            assert abs(x - float(row["ST_DFSO_" + label])) <= tolerance
            assert abs(y - float(row["Comparator_" + label])) <= tolerance
            if field not in ("yaw_SD_deg", "roll_SD_deg"):
                delta = 100 * (1 - x / y)
                if field == "distance_nm":
                    assert abs(delta + float(row["delta_L_pct"])) <= 0.0005001
                else:
                    assert (
                        abs(delta - float(row["gain_" + label.split("_")[0] + "_pct"])) <= 0.0005001
                    )
    assert not pending

    # S3 is an eight-column projection of the ablation pairs, using the S2 full run.
    fields = "case_id seed goal variant cpu_s full_cost ablation_cost complete_gain_pct".split()

    def ablation_key(r):
        return tuple(r[k] for k in fields[:5])

    s3 = text_table("data/Supplementary_Data_S3.csv")
    assert len(s3) == len(paired) and list(s3[0]) == fields
    reference = {ablation_key(r): r for r in paired}
    for row in s3:
        other = reference.pop(ablation_key(row))
        assert all(row[k] == other[k] for k in fields)
        key = (row["case_id"], row["seed"], row["goal"], "ST-DFSO", row["cpu_s"])
        assert row["full_cost"] == observations[key]["objective_cost"]
        if row["full_cost"]:
            ablated = float(row["ablation_cost"])
            reduction = 100 * (ablated - float(row["full_cost"])) / ablated
            assert abs(reduction - float(row["complete_gain_pct"])) < 1e-9
        else:
            assert row["cpu_s"] == "10" and not row["complete_gain_pct"]
    assert not reference
    return {
        "S1_pairs": len(s1),
        "S2_observations": len(observations),
        "S2_inputs": len(inputs),
        "S3_pairs": len(s3),
        "formal_pairs_checked": len(seen),
        "missing_10s_observations": unavailable["10"],
        "missing_10s_pairs": missing["10"],
    }


def check_data():
    formal = text_table("config/formal_jobs.csv")
    ablation = text_table("config/ablation_jobs.csv")
    assert len(formal) == len({r["job_id"] for r in formal}) == 7200
    assert len(ablation) == len({r["job_id"] for r in ablation}) == 648
    assert len({r["full_job_id"] for r in ablation}) == 120
    assert {r["full_job_id"] for r in ablation} <= {r["job_id"] for r in formal}
    registry = read("config/registry.json")
    manifests = read("config/input_manifest.json")["cases"]
    assert len(registry["cases"]) == len(manifests) == 72
    assert len({r["route_id"] for r in registry["cases"]}) == 6
    for spec in registry["cases"]:
        row = manifests[spec["id"]]
        assert len(row["files"]) == 22
        assert (
            digest(ROOT / "config/initial_routes" / (spec["route_id"] + ".json"))
            == row["seed_sha256"]
        )
    paired = text_table("data/ablation_paired.csv")
    assert len(paired) == len({(r["job_id"], r["cpu_s"]) for r in paired}) == 2592
    caps = Counter(int(r["cpu_s"]) for r in paired if r["complete_gain_pct"] != "")
    assert dict(caps) == {10: 630, 30: 648, 60: 648, 120: 648}
    assert len(text_table("data/ablation_summary.csv")) == 108
    audit = read("data/switch_audit.json")
    assert len(audit) == 27 and all(v["runs"] == 24 for v in audit.values())
    assert len(text_table("data/comparison_summary.csv")) == 60
    supplementary = check_supplementary(formal, paired, registry["cases"])
    bundle = read("figures/scripts/fig7_dual_case_bundle.json")
    samples = 0
    assert [c["case_id"] for c in bundle["cases"]] == ["R05_JUL25_B", "R03_DEC25_B"]
    for case in bundle["cases"]:
        assert (
            case["budget_cpu_s"] == 60 and case["objective"] == "MMC" and case["seed"] == 53211005
        )
        assert set(case["profiles"]) == set(case["tracks"]) == {"initial", "ILS", "CB"}
        for arm, profile in case["profiles"].items():
            axis = profile["cum_nm"]
            assert axis and all(a < b for a, b in zip(axis, axis[1:]))
            assert all(len(profile[f]) == len(axis) for f in ("roll_sd_deg", "yaw_sd_deg", "hm0_m"))
            samples += len(axis)
    assert samples == 2414
    return {
        "formal_jobs": 7200,
        "ablation_jobs": 648,
        "ablation_pairs_by_budget": caps,
        "stage_33_switch_groups": len(audit),
        "figure_profile_samples": samples,
        "supplementary": supplementary,
    }


def main():
    if not __debug__:
        raise RuntimeError("Run without -O or PYTHONOPTIMIZE to enable all integrity checks.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--allow-local-build",
        action="store_true",
        help="Skip local ignored workspaces and build directories",
    )
    args = parser.parse_args()
    files = report(args.allow_local_build)
    print(
        json.dumps(
            {
                "whitelisted_files": len(files) + 1,
                "whitelisted_bytes": sum(files.values()) + MANIFEST.stat().st_size,
                "largest": max(files, key=files.get),
                "result": check_data(),
            },
            indent=2,
        )
    )
    print("Whitelist, checksums and static inspection passed.")


if __name__ == "__main__":
    main()
