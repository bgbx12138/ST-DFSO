"""Paired search effects conditional on the registered routes and dated windows."""
import csv
import gzip
import itertools
import json
import math
import sys
from collections import defaultdict
from pathlib import Path
from statistics import mean, median
import numpy as np

CAPS=(10,30,60,120)
GOALS=("VT","EC","MMC","CEV","CC")
CONTROLS=("ILS","ACO","IAFSA")
PERIODS=("JUL25","SEP25","DEC25","MAR26")
CUT=1e-8  # percentage points; only for reporting numeric ties
N_DRAW=10000
SEED=115329

def write_table(path, records):
    tmp=path.with_suffix(".tmp")
    with tmp.open("w",encoding="utf-8-sig",newline="") as out:
        w=csv.DictWriter(out,fieldnames=list(records[0]))
        w.writeheader()
        w.writerows(records)
    tmp.replace(path)

def p_by_date(date_means):
    # Conditional sign-symmetry of independent dated windows under the null.
    # Flip each date as a whole so its six regions and paired seeds stay together.
    xs=np.asarray(date_means,dtype=float)
    observed=abs(xs.sum())
    total=hits=0
    for sign in itertools.product((-1,1),repeat=len(xs)):
        total+=1
        hits+=abs(np.dot(xs,sign)) >= observed-1e-12*max(1,observed)
    return hits/total

def holm(values):
    order=sorted(range(len(values)),key=lambda i: values[i] if values[i] is not None else 1.)
    adjusted=[None]*len(order)
    highest=0.
    for j,i in enumerate(order):
        if values[i] is not None:
            highest=max(highest,(len(order)-j)*values[i])
            adjusted[i]=min(1.,highest)
    return adjusted

def bootstrap_weights():
    rng=np.random.default_rng(SEED)
    route_counts=rng.multinomial(6,[1/6]*6,size=N_DRAW)
    calendar_counts=np.concatenate([rng.multinomial(3,[1/3]*3,size=N_DRAW) for _ in PERIODS],axis=1)
    return route_counts,calendar_counts

def summarise(input_csv, out):
    opener = gzip.open if input_csv.suffix == ".gz" else open
    with opener(input_csv,"rt",encoding="utf-8-sig",newline="") as f:
        buckets=defaultdict(list)
        for r in csv.DictReader(f):
            if r["arm"]=="CB" and r["reference"] in CONTROLS:
                buckets[(r["goal"],r["reference"],int(r["cpu_s"]))].append(r)
    out.mkdir(parents=True,exist_ok=True)
    route_weights,date_weights=bootstrap_weights()
    summaries=[];details=[];sensitive=[]
    for goal,ref,cap in itertools.product(GOALS,CONTROLS,CAPS):
        batch=buckets[(goal,ref,cap)]
        if not batch:
            continue
        coords={(r["route_id"],r["period"],r["window"],r["seed"]) for r in batch}
        if len(coords)!=len(batch):
            raise ValueError("Duplicate matched seed unit")
        cells=defaultdict(list)
        for r in batch:
            group=(r["route_id"],r["period"],r["window"])
            text=r["paired_objective_improvement_pct"]
            cells[group]
            if text:
                value=float(text)
                if not math.isfinite(value):
                    raise ValueError("Non-finite paired effect")
                cells[group].append(value)
        means={c:mean(vals) for c,vals in cells.items() if vals}
        for c,vals in cells.items():
            details.append(dict(goal=goal,reference=ref,cpu_s=cap,route_id=c[0],period=c[1],window=c[2],observed_pairs=len(vals),
                                mean_paired_pct=means.get(c),median_paired_pct=median(vals) if vals else None,
                                better=sum(x>CUT for x in vals),tied=sum(abs(x)<=CUT for x in vals),worse=sum(x< -CUT for x in vals)))
        routes=sorted({c[0] for c in cells})
        vals=[v for vs in cells.values() for v in vs]
        point=mean(means.values()) if means else None
        low=high=p=None
        # Fixed design, conditional on its matched seeds. Route resampling and event resampling
        # use crossed dimensions. The same date draw applies to each route in that replicate.
        dates=[(p,w) for p in PERIODS for w in ("A","B","C")]
        if len(routes)==6 and len(means)==72 and all((r,p,w) in means for r in routes for p,w in dates):
            arr=np.array([[means[(r,p,w)] for p,w in dates] for r in routes])
            sim=np.einsum("br,re,be->b",route_weights,arr,date_weights,optimize=True)/72.
            low,high=(float(x) for x in np.percentile(sim,[2.5,97.5]))
            if cap==60:
                p=p_by_date(arr.mean(axis=0))
        for name,subset in [(f"period_{p}",[x for c,x in means.items() if c[1]==p]) for p in PERIODS]+[
                (f"omit_{r}",[x for c,x in means.items() if c[0]!=r]) for r in routes]:
            sensitive.append(dict(goal=goal,reference=ref,cpu_s=cap,subset=name,usable_cells=len(subset),mean_paired_pct=mean(subset) if subset else None))
        summaries.append(dict(goal=goal,reference=ref,cpu_s=cap,primary=(goal=="MMC" and ref=="ILS" and cap==60),
                              planned_seeds=len(batch),paired_seeds=len(vals),missing_pairs=len(batch)-len(vals),
                              registered_cells=len(cells),usable_cells=len(means),full_five_seed_cells=sum(len(x)==5 for x in cells.values()),
                              cells_better=sum(x>CUT for x in means.values()),cells_tied=sum(abs(x)<=CUT for x in means.values()),
                              cells_worse=sum(x< -CUT for x in means.values()),mean_paired_pct=point,
                              median_cell_mean_pct=median(means.values()) if means else None,
                              crossed_ci95_low=low,crossed_ci95_high=high,raw_paired_event_p=p,holm_15_at_60s=None))
    if not summaries:
        raise ValueError("No registered baseline comparisons")
    family=[x for x in summaries if x["cpu_s"]==60]
    if len(family)==15:
        for row,value in zip(family,holm([x["raw_paired_event_p"] for x in family])):
            row["holm_15_at_60s"]=value
    write_table(out/"comparison_summary.csv",summaries)
    write_table(out/"route_event_means.csv",details)
    write_table(out/"season_and_leave_one_route_out.csv",sensitive)
    return summaries

if __name__=="__main__":
    if len(sys.argv)!=3:
        raise SystemExit("formal_statistics.py INPUT_PAIRED_CSV OUTPUT_DIR")
    print(json.dumps({"comparisons":len(summarise(Path(sys.argv[1]),Path(sys.argv[2])))},indent=2))
