# ST-DFSO data guide

[Data S1](Supplementary_Data_S1.csv) · [Data S2](Supplementary_Data_S2.csv.gz) · [Data S3](Supplementary_Data_S3.csv) · [Data S4](Supplementary_Data_S4.csv.gz)

The four files contain modelled voyage results. Use the case, seed, goal, method and CPU budget to match results. The same input route is evaluated at each departure date. A budget row is a checkpoint in a run, so the four budgets do not represent four independent runs.

## S1 — paired voyage results

Each of the 10,800 rows compares ST-DFSO with one alternative at 60 or 120 CPU s. All goals are evaluated on the returned routes, even when the search optimises only one goal.

- The keys are `case_id`, `seed`, `goal`, `comparator` and `cpu_s`.
- Each gain equals 100 × (comparator − ST-DFSO) / comparator. A positive gain means a smaller value with ST-DFSO. The distance change `delta_L_pct` uses the opposite sign. The figures show reductions, including for distance.
- Percentage changes use the unrounded observations. Recomputing percentages from the rounded values in S1 can give slightly different results. Use S2 for calculations.

## S2 — individual results and input routes

The gzip file expands to `Supplementary_Data_S2.csv` (9,832,826 bytes). Its uncompressed SHA-256 is `a48cb81d3e9acb8b5d92924b36e13e05d0a6e47b302129f62ccb2b6dedd46099`. The plotting scripts read it directly. To extract a copy in the ignored work directory, run this from the repository root.

~~~powershell
python -c "from pathlib import Path; import gzip; p=Path('work/Supplementary_Data_S2.csv'); p.parent.mkdir(exist_ok=True); p.write_bytes(gzip.decompress(Path('data/Supplementary_Data_S2.csv.gz').read_bytes()))"
~~~

S2 contains 28,800 budget records for 7,200 runs and 72 rows with `arm=Input`. Match the input by `case_id` alone. A code such as `R05_JUL25_B` identifies a corridor, period and departure within the period. Dates and areas are listed in the [registry](../config/registry.json). The formal job table calls ST-DFSO `CB` and window ILS `ILS`.

| Field | Interpretation |
| --- | --- |
| `case_id`, `seed`, `goal`, `arm`, `cpu_s` | Unique key for one budget record. A result qualifies when its measured `cpu_upper_s` is within the budget. |
| `observation_status` | At 10 CPU s, 26 records have no fully evaluated route yet. Their empty costs produce 38 unavailable comparisons with ST-DFSO. All comparisons are available at 30, 60 and 120 CPU s. |
| `objective_cost` | The value used during search. VT is in hours and EC is in joules. The physical columns `time_h` and `energy_GJ` use hours and gigajoules. |
| `MMC`, `CEV`, `CC`, `distance_nm` | Mean ship motion cost per unit distance, cumulative exposure, composite cost and distance in nautical miles. |
| `roll_SD_deg`, `yaw_SD_deg`, `sway_SD_ms`, `surge_SD_ms` | Modelled motion standard deviations in degrees or metres per second. |
| `path_id` | A label for an ordered waypoint sequence **within a corridor**. P0 denotes the input. Equal labels across different corridors have no geometric meaning. These labels do not contain coordinates. |
| `trials_scored`, `trial8_cpu_upper_s` | Count initial trials within the budget using the first field. The second gives the time bound for the eighth trial over the whole run. It may exceed 120 CPU s and is empty if that trial never finished. |
| `best_opening_cost`, `later_gain`, `motion_route_source` | The opening cost includes periodic checks during the initial trials. A value of 1 for `later_gain` marks a subsequent improvement. For MMC, CEV and CC, the source identifies the step supplying the selected route. |
| `search_stop_cpu_upper`, `subsegment_attempts`, `full_run_scored`, `first_screen_size` | These describe the whole run. Do not sum them across checkpoints. |

## S3 — ablation results

Each of the 648 ablation runs contributes four checkpoints. Match `case_id`, `seed`, `goal` and `cpu_s` to the ST-DFSO row in S2 for the full-method cost. The additional `variant` field identifies the disabled mechanism. These comparisons reuse 120 full-method runs.

`complete_gain_pct` equals 100 × (ablation cost − full cost) / ablation cost. At 10 CPU s, two unavailable full-method costs affect 18 of the 648 pairs. At each later budget all 648 pairs are available. Keep unavailable values empty.

The [ablation pair table](ablation_paired.csv) also includes job IDs and run states. The [switch audit](switch_audit.json) and [ablation design](../docs/ABLATION.md) describe the variants. Run `python tools/check_release.py` in a fresh checkout to verify the checksums and reconstruct the paired comparisons.

## S4 — ordered route waypoints

Read the compressed CSV directly or extract it with
`python -c "import gzip,pathlib; pathlib.Path('work').mkdir(exist_ok=True); pathlib.Path('work/Supplementary_Data_S4.csv').write_bytes(gzip.open('data/Supplementary_Data_S4.csv.gz').read())"`
from the repository root. Use the --allow-local-build option for the release check after creating the work directory.

Join verified S2 records on both `case_id` and `path_id`. Each of the 4,825 keys describes a polyline, shared across seeds, methods or budgets when applicable. Sort by `waypoint_index` starting at 1. P0 is the input path for each case. Grid indices `grid_i` and `grid_j` count north and east from the south-west corner in steps of 1/12 degree. The columns `latitude_deg` and `longitude_deg` give decimal degrees. Only inputs and verified budget paths are included.

## Fixed-route analysis

Run `python analysis/route_checks.py --out-dir work/route_checks` with the dependencies in requirements-tools.txt. These are offline analyses of routes optimised for MMC at 60 and 120 CPU seconds. The script checks S1 against S2 and recomputes the S3 percentages and reads S2 and S4 without decompression to disk.

- table_5.csv reports eligibility and unconditional percentage reductions from the input route. An ineligible route contributes zero. Wins, ties and losses compare mean reductions over five seeds for each of the 72 cases.
- table_s10.csv and geometry.csv use directed overlap on the integer grid weighted by WGS84 lengths and one-way, distance-weighted offsets sampled along the optimised route.
- table_s11.csv and response_scenarios.csv compare ST-DFSO with window ILS on fixed tracks. Multipliers are measured-to-calculated ratios from Table S4. Numeric scenario IDs 0–15 enumerate the Cartesian product of the roll, yaw, sway and surge endpoints, with surge varying fastest. These scenarios assess sensitivity to response magnitudes.
- table_s12.csv matches checkpoints from the same run. Conditional reductions include only qualifying runs. Time allowances are applied after the search.
