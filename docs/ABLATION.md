# Registered ablation design

The release builds the Java sources in src/overlays/ablation separately and puts the resulting classes first on the ablation classpath. This reproduces the two source files used for the 648 runs. The full ST-DFSO and three comparison algorithms use their registered stage-32 classes.

| Variant | Changed component | Objectives | Runs |
| --- | --- | --- | ---: |
| MINUS_WAVE_INIT | Wave-informed initialisation off | VT, EC, MMC, CEV, CC | 120 |
| MINUS_EARLY_INSP | Early inspection off | VT, EC, MMC, CEV, CC | 120 |
| MINUS_EARLY_BOTH | Both early mechanisms off | MMC, CEV, CC | 72 |
| MINUS_LL | Lateral-line guidance off | VT, EC | 48 |
| MINUS_AV | Adaptive vision off | VT, EC | 48 |
| MINUS_FG | Foraging departures, imitation and exploration off | VT, EC | 48 |
| MINUS_ER | Iterative inspection and escape off | VT, EC | 48 |
| CORE | LL, AV, FG and ER off together | VT, EC | 48 |
| MINUS_PERSONAL | Fixed personal preference factor in successor selection | VT, EC | 48 |
| MINUS_SHARED | Fixed shared preference factor in successor selection | VT, EC | 48 |

The registered variants use eight case windows across R03 and R05, with seeds 53211001–53211003. The CORE and MINUS_ER settings retain the early inspection switch. The patch shows why its guard is distinct from the iterative prey-inspection switch. The archived Java runner preserves the run-report strings, including a legacy description that was written before the three early variants were added. The registry, switches and result files provide the actual settings. [Overlay patch](stage33_switches.patch)

Twenty-seven variant–objective combinations have 24 completed runs each. Four CPU budgets produce 2,592 records. The 10 CPU s budget contains 630 usable pairs because the full ST-DFSO comparator had two missing budget observations, each reused by nine variants. The remaining three budgets contain 648 usable pairs each. [Paired records](../AOR/Data/ablation_paired.csv) · [Operator counts](../AOR/Data/switch_audit.json)
