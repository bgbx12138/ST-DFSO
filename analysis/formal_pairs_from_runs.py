"""Recover the input table for formal_statistics.py from the measured run workspace."""

import argparse
import csv
import gzip
from pathlib import Path

from ablation_statistics import ROOT, loaded_costs, read


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work_dir", type=Path)
    parser.add_argument("output_csv", type=Path)
    args = parser.parse_args()
    protocol = read(ROOT / "config/formal_protocol.json")
    cases = read(ROOT / "config/registry.json")["cases"]
    with (ROOT / "config/formal_jobs.csv").open(encoding="utf8", newline="") as stream:
        jobs = list(csv.DictReader(stream))
    observations = {}
    for job in jobs:
        case, rep, goal, arm = (job[k] for k in ("case_id", "rep", "goal", "arm"))
        observations[case, rep, goal, arm] = loaded_costs(
            args.work_dir / "formal" / case / f"{rep}_{goal}_{arm}"
        )
    columns = (
        "arm",
        "reference",
        "goal",
        "cpu_s",
        "route_id",
        "period",
        "window",
        "seed",
        "paired_objective_improvement_pct",
    )
    output = args.output_csv.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    open_table = gzip.open if output.suffix == ".gz" else open
    with open_table(output, "xt", encoding="utf8", newline="") as stream:
        writer = csv.DictWriter(stream, columns)
        writer.writeheader()
        for job in jobs:
            if job["arm"] != "CB":
                continue
            case, rep, goal = (job[k] for k in ("case_id", "rep", "goal"))
            cb = observations[case, rep, goal, "CB"]
            for reference in ("ILS", "ACO", "IAFSA"):
                ref = observations[case, rep, goal, reference]
                for cap in protocol["cpu_seconds"]:
                    c, b = cb[cap], ref[cap]
                    effect = (
                        100.0 * (b - c) / b if c is not None and b is not None and b > 0 else None
                    )
                    writer.writerow(
                        dict(
                            arm="CB",
                            reference=reference,
                            goal=goal,
                            cpu_s=cap,
                            route_id=job["route_id"],
                            period=job["period"],
                            window=job["window"],
                            seed=job["seed"],
                            paired_objective_improvement_pct=effect,
                        )
                    )
    print(f"{len(cases)} weather and route conditions, {len(observations)} finished runs.")


if __name__ == "__main__":
    main()
