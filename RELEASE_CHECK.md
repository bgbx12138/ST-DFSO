# ST-DFSO release verification

**Experiment archive, 6 December 2026.** The supervisor recorded stage 33 as finished at 14:46:55, with 648 completed, zero unavailable and 648 verified receipt and budget-route digests. Stage 32 recorded all 7,200 jobs as completed.

## Experiment and analysis checks

| Artifact | Verified content |
| --- | --- |
| data/comparison_summary.csv | 60 objective, comparator and budget summaries |
| data/ablation_paired.csv | 2,592 unique job and budget records |
| data/ablation_summary.csv | 108 summaries, 27 variant–objective combinations at four budgets |
| data/switch_audit.json | 27 groups, 24 runs per group and 292,613 route objective evaluations |
| data/Supplementary_Data_S1.csv | 10,800 paired rows across 60 and 120 CPU s, checked against the formal export at the stated rounding |
| data/Supplementary_Data_S2.csv.gz | 28,800 budget observations plus 72 inputs, matched to the job and departure registries |
| data/Supplementary_Data_S3.csv | 2,592 records matching the ablation pair table and the corresponding full-method costs in S2 |
| data/Supplementary_Data_S4.csv.gz | 138,533 ordered waypoints covering all 4,825 distinct case and path keys in verified S2 rows. Grid coordinates checked against the case registry. |
| config/input_manifest.json | 72 cases and 22 dated field or mask files per case |

Usable ablation pairs at 10, 30, 60 and 120 CPU s were 630, 648, 648 and 648. The 18 missing 10 CPU s pairs depend on two full ST-DFSO runs without a paid observation inside that budget. Their job IDs are R03_DEC25_B_3_VT_CB, R03_SEP25_B_1_VT_CB. The missing values were preserved.

The formal comparison summary, route-event table, season and leave-one-route-out table and ablation summary were regenerated from the compact release inputs and matched the archived CSV files byte for byte. The disabled wave-initialisation, early-inspection, lateral-line, adaptive-vision, foraging and iterative-inspection counters were checked against the original run reports. MINUS_PERSONAL and MINUS_SHARED registered 289,908,487 and 288,907,403 candidate-selection events with the corresponding factor disabled.

## Public data and figure checks

The [data guide](data/README.md) explains the scope of each field. Each of S2 and S4 expands to the original CSV without any change in its bytes. The release check matches all 21,600 formal comparisons to the individual S2 observations and verifies the rounded S1 results. The 26 unavailable observations at 10 CPU s affect 38 of the 5,400 formal pairs at that budget. All three later budgets have complete coverage.

Recomputing the 432 MMC route, departure, comparator and budget means used in the graphical analysis agreed with the archived means to within 10⁻¹² percentage points. Five window ILS comparisons changed sign between 60 and 120 CPU s. One additional comparison changed from a tie to a loss.

The figure scripts read data from this repository. The PNG checks used Windows fonts and the following original rendering environments. Other font engines can change the rasterisation without changing the values.

| Output | Rendering environment for the matching PNG |
| --- | --- |
| Figures 4, 7, 8, 9 and S2 | Python 3.9, Matplotlib 3.9.4 with FreeType 2.6.1. Figure 7 used the two original NOAA ETOPO 2022 display tiles. |
| Figures 5 and S1 and the graphical abstract | Python 3.12, Matplotlib 3.9.2 with system FreeType 2.12.1, Times New Roman and Arial. |

## Response package

The search implementation, Java class digests, input fields, parameter values and registered experiment remain fixed. The public Python response modules use descriptive directory names. The manifest includes source paths, so the packaged response runtime has a distinct identifier. The [package record](config/response_package.json) gives both the archive and release hashes. The [experiment record](experiment_freeze.json) retains the original identifier. Use separate work directories for different releases.

For R05_JUL25_B, we recomputed the input route from the 22 registered field and mask files. All 269 physical input keys matched the archive. All four response components and the motion cost agreed exactly for every key. The five input-route objective values and distance also matched. A reduced run of job R05_JUL25_B_5_MMC_CB then completed with the new package. This check does not contribute to the study results.

## Native fixed-route profiles

Six registered paths were replayed at the archived 60 CPU s MMC checkpoints using replicate 5 and seed 53211005. The recorded native route response, time, energy and objective totals match the formal export. The wave background is the departure-date 00:00 UTC field. The profiles use the sea states encountered by the ship along the evaluated route.

| Case | Initial samples | window ILS samples | ST-DFSO samples | ST-DFSO MMC gain vs ILS |
| --- | ---: | ---: | ---: | ---: |
| R05_JUL25_B | 398 | 410 | 412 | 33.99284% |
| R03_DEC25_B | 398 | 398 | 398 | 0.02883% |

Profile JSON SHA-256 is 49fdd0c338de83eef84f28ee49469cae57725bcb7a9554ea84d297e5574c4cb5.

## Archived build and measured smoke checks

Maven compile and dependency resolution passed in an isolated copy with Java 11. The 247 effective formal Java classes excluding the registry-derived case launcher, the comparator override and 14 ablation classes match the archived class hashes. The release entry point regenerated the common initial response pool and read that same starting route for all six checks. These were reduced-budget smoke runs on R05_JUL25_B with complete CPU accounting.

| Method or variant | Measured process-tree CPU (s) |
| --- | ---: |
| ST-DFSO | 9.500 |
| ACO | 12.828 |
| IAFSA | 12.469 |
| window ILS | 12.719 |
| MINUS_EARLY_BOTH | 9.094 |
| MINUS_PERSONAL | 8.234 |

The weather converter regenerated both R05_JUL25_B and R03_DEC25_B from the archived NetCDF and GFS inputs. All 44 resulting files matched the recorded hashes. The runtime smoke checks used the registered fields. These tests used archived weather inputs and reduced search budgets. They did not repeat the full download or either experiment batch.

## File inventory

- src/ and pom.xml contain the Java algorithms, separate overlays, shared ship-response provider and the 307 registered model assets.
- config/ and experiment_freeze.json contain the portable registry, both job matrices, field manifests and archive provenance.
- tools/ and analysis/ contain the normal execution, input preparation, Windows CPU accounting and analysis utilities.
- data/ and figures/scripts/ contain the compact results, native figure bundle and figure sources.
- LICENSE, THIRD_PARTY_NOTICES.md and the two READMEs record the academic use terms, upstream credits and commands.

The release_files.sha256 file lists the approved files. The check_release.py tool validates that whitelist, scans for desktop paths and sensitive-file patterns, checks asset digests and rejects unapproved large or binary artifacts.

| Largest files | Bytes |
| --- | ---: |
| data/Supplementary_Data_S1.csv | 2,203,488 |
| src/main/python/vessel_response/r1_fk_cross_closure_v1/quadrature_geometry_s2.npz | 1,696,199 |
| figures/scripts/fig7_dual_case_bundle.json | 1,174,450 |
| data/Supplementary_Data_S2.csv.gz | 897,174 |
| data/Supplementary_Data_S4.csv.gz | 577,249 |
| config/formal_jobs.csv | 497,915 |
| data/ablation_paired.csv | 478,885 |
