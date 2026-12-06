"""Check the publication whitelist, hashes, experiment design and aggregate files."""

import argparse
import ast
import csv
import gzip
import hashlib
import json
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
    r"|\b(?:OE|APOR)-D-\d{2}-\d{4,}\b|台[灣湾]海峽|台[灣湾]海峡|Taiwan[S]trait|S1_S5_[t]aiwan"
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
                if name != "AOR/Data/formal_paired_inputs.csv.gz":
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
    paired = text_table("AOR/Data/ablation_paired.csv")
    assert len(paired) == len({(r["job_id"], r["cpu_s"]) for r in paired}) == 2592
    caps = Counter(int(r["cpu_s"]) for r in paired if r["complete_gain_pct"] != "")
    assert dict(caps) == {10: 630, 30: 648, 60: 648, 120: 648}
    assert len(text_table("AOR/Data/ablation_summary.csv")) == 108
    audit = read("AOR/Data/switch_audit.json")
    assert len(audit) == 27 and all(v["runs"] == 24 for v in audit.values())
    assert len(text_table("AOR/Data/comparison_summary.csv")) == 60
    assert len(text_table("AOR/Data/formal_paired_inputs.csv.gz")) == 21600
    assert len(text_table("AOR/Data/Supplementary_Data_S1.csv")) == 10800
    bundle = read("AOR/Figures/scripts/fig7_dual_case_bundle.json")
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
    }


def main():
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
