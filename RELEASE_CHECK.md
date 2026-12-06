# Local AOR release check

**6 December 2026, Beijing time.** The supervisor recorded stage 33 as finished at 14:46:55, with 648 completed, zero unavailable and 648 verified receipt and budget-route digests. Stage 32 recorded all 7,200 jobs as completed.

## Experiment and analysis checks

| Artifact | Verified content |
| --- | --- |
| AOR/Data/comparison_summary.csv | 60 objective, comparator and budget summaries |
| AOR/Data/ablation_paired.csv | 2,592 unique job and budget records |
| AOR/Data/ablation_summary.csv | 108 summaries, 27 variant–objective combinations at four budgets |
| AOR/Data/switch_audit.json | 27 groups, 24 runs per group and 292,613 route objective evaluations |
| AOR/Data/Supplementary_Data_S1.csv | 10,800 paired rows across 60 and 120 CPU s, checked against the formal export at the stated rounding |
| config/input_manifest.json | 72 cases and 22 dated field or mask files per case |

Usable ablation pairs at 10, 30, 60 and 120 CPU s were 630, 648, 648 and 648. The 18 missing 10 CPU s pairs depend on two full ST-DFSO runs without a paid observation inside that budget. Their job IDs are R03_DEC25_B_3_VT_CB, R03_SEP25_B_1_VT_CB. The missing values were preserved.

The formal comparison summary, route-event table, season and leave-one-route-out table and ablation summary were regenerated from the compact release inputs and matched the archived CSV files byte for byte. The disabled wave-initialisation, early-inspection, lateral-line, adaptive-vision, foraging and iterative-inspection counters were checked against the original run reports. MINUS_PERSONAL and MINUS_SHARED registered 289,908,487 and 288,907,403 candidate-selection events with the corresponding factor disabled.

## Native fixed-route profiles

Six registered paths were replayed at the archived 60 CPU s MMC checkpoints using replicate 5 and seed 53211005. The recorded native route response, time, energy and objective totals match the formal export. The wave background is the departure-date 00:00 UTC field. The profiles use the sea states encountered by the ship along the evaluated route.

| Case | Initial samples | window ILS samples | ST-DFSO samples | ST-DFSO MMC gain vs ILS |
| --- | ---: | ---: | ---: | ---: |
| R05_JUL25_B | 398 | 410 | 412 | 33.99284% |
| R03_DEC25_B | 398 | 398 | 398 | 0.02883% |

Profile JSON SHA-256 is 49fdd0c338de83eef84f28ee49469cae57725bcb7a9554ea84d297e5574c4cb5.

## Clean build and measured smoke checks

Maven compile and dependency resolution passed in an isolated copy with Java 11. The 247 effective formal Java classes excluding the registry-derived case launcher, the comparator override and 14 ablation classes match the archived class hashes. The release entry point regenerated the common initial response pool and read that same starting route for all six checks. These were reduced-budget smoke runs on R05_JUL25_B with complete CPU accounting.

| Method or variant | Measured process-tree CPU (s) |
| --- | ---: |
| ST-DFSO | 9.500 |
| ACO | 12.828 |
| IAFSA | 12.469 |
| window ILS | 12.719 |
| MINUS_EARLY_BOTH | 9.094 |
| MINUS_PERSONAL | 8.234 |

The weather converter regenerated both R05_JUL25_B and R03_DEC25_B from the archived NetCDF and GFS inputs. All 44 resulting files matched the recorded hashes. The runtime smoke checks used the registered fields. The complete provider download and a new full experiment batch have yet to be exercised from this package.

## File inventory

- src/ and pom.xml contain the Java algorithms, separate overlays, shared ship-response provider and the 307 registered model assets.
- config/ and experiment_freeze.json contain the portable registry, both job matrices, field manifests and archive provenance.
- tools/ and analysis/ contain the normal execution, input preparation, Windows CPU accounting and analysis utilities.
- AOR/Data/ and AOR/Figures/scripts/ contain the compact results, native figure bundle and figure sources.
- LICENSE, THIRD_PARTY_NOTICES.md and the two READMEs record the academic use terms, upstream credits and commands.

The release_files.sha256 file lists the approved files. The check_release.py tool validates that whitelist, scans for desktop paths and sensitive-file patterns, checks asset digests and rejects unapproved large or binary artifacts.

| Largest files | Bytes |
| --- | ---: |
| AOR/Data/Supplementary_Data_S1.csv | 2,203,488 |
| src/main/python/vessel_response/r1_fk_cross_closure_v1/quadrature_geometry_s2.npz | 1,696,199 |
| AOR/Figures/scripts/fig7_dual_case_bundle.json | 1,174,450 |
| config/formal_jobs.csv | 497,915 |
| AOR/Data/ablation_paired.csv | 478,885 |
