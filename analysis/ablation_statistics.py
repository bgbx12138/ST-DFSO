"""Rebuild the stage-33 paired summaries from release data or completed runs."""

import argparse
import csv
import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path
from statistics import mean, median

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "AOR/Data"
CUT = 1e-8
N_BOOT = 10000
BOOT_SEED = 330711
VARIANT_LABELS = {
    "MINUS_WAVE_INIT": "no_wave_init",
    "MINUS_EARLY_INSP": "no_early_insp",
    "MINUS_EARLY_BOTH": "no_early_both",
    "MINUS_LL": "no_LL",
    "MINUS_AV": "no_AV",
    "MINUS_FG": "no_FG",
    "MINUS_ER": "no_ER",
    "CORE": "CORE",
    "MINUS_PERSONAL": "no_personal",
    "MINUS_SHARED": "no_shared",
}
TRACKED_OPS = (
    "region_local_submitted",
    "early_inspection_opportunities",
    "lateral_line_candidate_cues",
    "adaptive_vision_checks",
    "scattered_foraging_departures",
    "foraging_imitation_attempts",
    "prey_inspection_events",
    "escape_response_events",
    "swarm_elite_social_cues",
    "ablation_personal_pref_disabled",
    "ablation_shared_pref_disabled",
)


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        yield from csv.DictReader(stream)


def write_csv(path, records):
    part = path.with_suffix(".tmp")
    with part.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, list(records[0]))
        writer.writeheader()
        writer.writerows(records)
    part.replace(path)


def loaded_costs(run):
    receipt = read(run.with_suffix(".receipt.json"))
    if receipt["state"] != "completed" or receipt["smoke"]:
        raise ValueError(f"Expected a completed full-budget run at {run}")
    path = run / "budget_routes.json"
    if sha(path) != receipt["sha_budget_routes"]:
        raise ValueError(f"Budget-route digest mismatch: {path}")
    costs = read(path)
    return {int(cap): row["cost"] if row["available"] else None for cap, row in costs.items()}


def from_runs(work, caps):
    full_cache = {}
    paired = []
    switches = defaultdict(
        lambda: {"runs": 0, "evals_sum": 0, "operator_totals": dict.fromkeys(TRACKED_OPS, 0)}
    )
    for job in rows(ROOT / "config/ablation_jobs.csv"):
        case = job["case_id"]
        common = f"{job['rep']}_{job['goal']}_"
        full = work / "formal" / case / (common + "CB")
        if full not in full_cache:
            full_cache[full] = loaded_costs(full)
        ref = full_cache[full]
        variant = job["variant"]
        run = work / "ablation" / case / (common + variant)
        cost = loaded_costs(run)
        check = switches[f"{variant}__{job['goal']}"]
        check["runs"] += 1
        observed = read(run / "case/report.json")["work"]
        check["evals_sum"] += int(observed["routeObjectiveEvaluations"])
        for op in TRACKED_OPS:
            check["operator_totals"][op] += int(observed["operatorCounts"].get(op, 0))
        for cap in caps:
            fc, ac = ref[cap], cost[cap]
            gain = 100.0 * (ac - fc) / ac if fc is not None and ac is not None and ac > 0 else None
            paired.append(
                dict(
                    job_id=job["job_id"],
                    full_job_id=job["full_job_id"],
                    case_id=case,
                    route_id=job["route_id"],
                    period=job["period"],
                    rep=job["rep"],
                    seed=job["seed"],
                    goal=job["goal"],
                    variant=VARIANT_LABELS[variant],
                    raw_variant=variant,
                    cpu_s=cap,
                    full_state="completed",
                    ablation_state="completed",
                    full_cost=fc,
                    ablation_cost=ac,
                    complete_gain_pct=gain,
                )
            )
    return paired, dict(switches)


def summarise(pairs, protocol):
    buckets = defaultdict(lambda: defaultdict(list))
    for row in pairs:
        value = row["complete_gain_pct"]
        if value is None or value == "":
            continue
        value = float(value)
        if not math.isfinite(value):
            raise ValueError("Non-finite paired effect")
        key = row["raw_variant"], row["goal"], int(row["cpu_s"])
        buckets[key][row["case_id"]].append(value)
    rng = np.random.default_rng(BOOT_SEED)
    summary = []
    for var, goals in protocol["variant_goals"].items():
        for goal in goals:
            for cap in protocol["budgets_cpu_s"]:
                cells = buckets[var, goal, cap]
                means = [mean(vals) for vals in cells.values() if vals]
                observations = [value for vals in cells.values() for value in vals]
                average = mean(means) if means else None
                middle = median(means) if means else None
                lo = hi = None
                if len(means) >= 2:
                    arr = np.asarray(means, dtype=float)
                    idx = rng.integers(0, len(arr), size=(N_BOOT, len(arr)))
                    lo, hi = (float(x) for x in np.percentile(arr[idx].mean(axis=1), [2.5, 97.5]))
                wins = sum(value > CUT for value in observations)
                ties = sum(abs(value) <= CUT for value in observations)
                summary.append(
                    {
                        "variant": VARIANT_LABELS[var],
                        "raw_variant": var,
                        "goal": goal,
                        "cpu_s": cap,
                        "usable_cells": len(means),
                        "pairs": len(observations),
                        "wins": wins,
                        "ties": ties,
                        "losses": len(observations) - wins - ties,
                        "mean_paired_pct": f"{average:.4f}" if means else "",
                        "median_cell_pct": f"{middle:.4f}" if means else "",
                        "ci95_low": f"{lo:.4f}" if lo is not None else "",
                        "ci95_high": f"{hi:.4f}" if hi is not None else "",
                    }
                )
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, required=True)
    input_group = parser.add_mutually_exclusive_group()
    input_group.add_argument("--paired", type=Path, default=DATA / "ablation_paired.csv")
    input_group.add_argument(
        "--work-dir", type=Path, help="Root containing completed formal/ and ablation/ runs"
    )
    args = parser.parse_args()
    protocol = read(ROOT / "config/ablation_protocol.json")
    args.out_dir.mkdir(parents=True, exist_ok=True)
    if args.work_dir:
        paired, switches = from_runs(args.work_dir, protocol["budgets_cpu_s"])
        write_csv(args.out_dir / "ablation_paired.csv", paired)
        (args.out_dir / "switch_audit.json").write_text(
            json.dumps(switches, indent=2), encoding="utf8"
        )
    else:
        paired = list(rows(args.paired))
    expected = protocol["ablation_runs_count"] * len(protocol["budgets_cpu_s"])
    if len(paired) != expected:
        raise ValueError(f"Expected {expected} budget-pair records, found {len(paired)}.")
    result = summarise(paired, protocol)
    write_csv(args.out_dir / "ablation_summary.csv", result)
    print(f"{len(paired)} pair records, {len(result)} summary rows.")


if __name__ == "__main__":
    main()
