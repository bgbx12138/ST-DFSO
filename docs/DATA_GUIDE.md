# Paper data guide

| Paper content | Repository data |
|---|---|
| Table 1: main comparisons at 60 s of CPU time | `data/results/tables/MAIN60_PUBLICATION15.csv` |
| Table 2: selected-objective final routes | `data/results/tables/FINAL_SELECTED_PUBLICATION15.csv` |
| Table 3: S6 length/motion/exposure decomposition | `data/results/tables/S6_DECOMPOSITION9.csv` |
| Figure 3: four CPU budgets | `data/results/tables/CPU_COMPARISONS160_PUBLICATION.csv`, rows with `family=main` |
| Figure 4: final ST-DFSO routes versus initial routes | `data/results/tables/STDFSO_FINAL_VS_INITIAL25_PUBLICATION.csv` |
| Figure 5 and complete route plots | `data/results/routes.json`, `config/seed_routes/`, `data/environment/` |
| Figure 6 and complete ablation comparisons | `data/results/tables/CPU_COMPARISONS160_PUBLICATION.csv`, rows with `family=ablation` |
| Complete cross-objective comparisons | `data/results/tables/FINAL_PAIRED75_PUBLICATION.csv` |
| All final-route measures for the four main algorithms | `data/results/tables/final_route_metrics.csv` |
| All 270 main-comparison length/motion/exposure pairs | `data/results/Supplementary_Data_S1.csv` |
| All 810 configurations, observations and outcomes | `data/results/accepted_runs.json` |
| Supplementary Section S2.3: weighted roll, yaw, sway and surge exposure for 360 final routes | [Route components](../data/results/tables/MOTION_COMPONENTS360.csv) |
| Supplementary Section S2.3: rankings for 108 fixed-route pairs under three changes in component weights | [Paired sensitivity results](../data/results/tables/MOTION_SENSITIVITY108.csv) |
| Supplementary Table S9(a–d): 100 ablation comparisons at four budgets | [CPU comparisons](../data/results/tables/CPU_COMPARISONS160_PUBLICATION.csv), rows with `family=ablation` |
| Initial-route timing for all 810 runs | [Recorded timing samples](../data/results/initial_route_timing.csv) |

CSV versions of the three main-text tables, at displayed precision, are in `data/results/paper_tables/`. The full-precision files above also supply the complete supplementary results. Supplementary section and table numbers are not embedded in the exported records.

| Manuscript symbol | Objective | Code identifier |
| --- | --- | --- |
| VT | Voyage time | `TIME` |
| EC | Energy consumption | `FUEL` |
| MMC | Mean ship motion cost per unit distance | `SAFETY_DENSITY` |
| CEV | Cumulative exposure over the whole voyage | `SAFETY_EXPOSURE` |
| CC | Composite cost | `COMPOSITE` |

`FUEL` records water-resistance energy in joules. `FSA_SELECTED`, `ASV_IAFSA` and `WINDOW_ILS` identify ST-DFSO, IAFSA and window ILS. `OFF_SF` identifies the complete ST-DFSO configuration. The ablation variants are `MINUS_LL`, `MINUS_AV`, `MINUS_FG`, `MINUS_ER` and `CORE`.

Figures 1–2 are algorithm schematics. Their drawn routes are illustrative rather than experimental observations. All recorded result-route coordinates are available in the route catalogue.
