# ST-DFSO — multi-day ship routing

ST-DFSO improves an initial route under time-varying waves, wind and currents. The release reproduces the AOR study design for six offshore corridors (R01–R06), twelve departure windows, five objectives and five matched seeds. The four algorithms generated 7,200 formal runs. A further 648 runs use the registered ablation variants and are paired with 120 of the full ST-DFSO runs.

The five objectives are voyage time (VT), energy consumption (EC), mean ship motion cost per unit distance (MMC), cumulative exposure (CEV) and composite cost (CC). EC measures work against water resistance. The shared 5415M response component gives modelled motion statistics for the route objectives.

## Build and verify

The measured workflow uses Windows, Python 3.9 and JDK 11. Class byte checks were verified with javac 11+28 and Maven 3.9.9. Use Python with assertions enabled and run the jobs serially on an otherwise idle host.

~~~powershell
python -m pip install -r requirements.txt
mvn -q compile dependency:copy-dependencies
python tools/build_overlays.py
python tools/check_release.py --allow-local-build
~~~

Maven builds the core application. The second build command compiles the frozen search, comparator and ablation layers with the original compiler settings and checks the loaded classes against the archive. The registry-derived Java case launcher supplies the area, waypoint grid and departure time.

If Maven reports `handshake_failure` while downloading dependencies, run `mvn -v` to check that Maven is using JDK 11. Retry the build from PowerShell with TLS 1.2.

~~~powershell
$previousMavenOpts = $env:MAVEN_OPTS
try {
    $env:MAVEN_OPTS = "$previousMavenOpts -Djdk.tls.client.protocols=TLSv1.2 -Dhttps.protocols=TLSv1.2".Trim()
    mvn -U -q compile dependency:copy-dependencies
} finally {
    $env:MAVEN_OPTS = $previousMavenOpts
}
~~~

After Maven succeeds, continue with the overlay build and release check.

## Prepare the inputs

The repository includes registry coordinates, the six common waypoint sequences, the precise product and date requests and SHA-256 fingerprints of the 22 prepared files for each of 72 cases. Runtime inputs are supplied separately. Arrange verified inputs as follows.

~~~text
experiment_inputs/
  cases/
    R05_JUL25_B/
      environment/
        R05_JUL25_B/
          obstacle_map.json
          20250721_cur.json
          20250721_wave.json
          20250721_wind.json
          … 7 days in total
~~~

To prepare them from the registered Copernicus Marine and NOAA GFS products, use a Copernicus Marine account and make wgrib2 available on PATH.

~~~powershell
python -m pip install -r requirements-tools.txt
python tools/environment/prepare_inputs.py --download --case R05_JUL25_B --inputs experiment_inputs
~~~

Use --all for the complete registry. If you already have the archived NetCDF and GFS inputs, replace --download with --raw PATH pointing to the directory containing copernicus/ and gfs/. The converter checks the prepared bytes against the archive and reports any mismatch. Provider revisions may require the archived field files for exact reproduction. See the manifest and data acknowledgements. [Input manifest](config/input_manifest.json) · [Third-party notices](THIRD_PARTY_NOTICES.md)

## Run an individual job or a batch

Start with the short check on a real case.

~~~powershell
python tools/reproduce.py --design formal --job R05_JUL25_B_5_MMC_CB --inputs experiment_inputs --work-dir work/smoke --smoke
~~~

Omit --smoke and use a separate work directory for the paper settings. The job IDs follow [the formal job table](config/formal_jobs.csv) and [the ablation job table](config/ablation_jobs.csv). Run the formal jobs first when reproducing both designs.

~~~powershell
python tools/reproduce.py --design formal --all --inputs experiment_inputs --work-dir work/paper
python tools/reproduce.py --design ablation --all --inputs experiment_inputs --work-dir work/paper
~~~

Rerunning a command reuses verified receipts. A partial run directory requires review before retrying. Preparation builds one response pool per case using the common initial route. Each timed job starts with its own copy. The CPU ledger includes the Java process and the response-provider processes. The selected route at each budget is the latest fully priced route with a CPU upper bound within that budget. Missing 10-second observations remain missing in the statistics.

## Reproduce the analysis

The published compact pair tables retain the values used by the formal and ablation statistical procedures. The first command rebuilds the formal comparisons, case means and sensitivity tables. The second rebuilds the ablation summary.

~~~powershell
python analysis/formal_statistics.py AOR/Data/formal_paired_inputs.csv.gz work/statistics/formal
python analysis/ablation_statistics.py --out-dir work/statistics/ablation
~~~

For fresh runs, use analysis/formal_pairs_from_runs.py to export the formal paired input first. Pass --work-dir work/paper to analysis/ablation_statistics.py to recalculate the paired records and switch counts from completed runs.

- AOR/Data/Supplementary_Data_S1.csv contains the paired physical results at 60 and 120 CPU s.
- AOR/Data/comparison_summary.csv and AOR/Data/ablation_summary.csv contain the registered comparison summaries.
- AOR/Figures/scripts contains the manuscript plotting code and the native two-case response data. The study-area and cross-objective scripts take the required archive inputs via their CLI arguments.

Install the plotting dependencies with `python -m pip install -r requirements-tools.txt`. The final Fig. 7 uses the native two-case response bundle. Fig. 9 uses the full ablation summary. Both scripts write PNG and PDF files. Fig. 7 uses the bundled obstacle mask when the optional ETOPO cache is unavailable.

~~~powershell
python AOR/Figures/scripts/plot_fig3_budget_curves.py AOR/Data/comparison_summary.csv --out-dir work/figures
python AOR/Figures/scripts/plot_fig7_dual_case.py --bundle AOR/Figures/scripts/fig7_dual_case_bundle.json --out-dir work/figures --stem Figure_7_Dual_case_physics
python AOR/Figures/scripts/plot_fig9_ablation_forest.py AOR/Data/ablation_summary.csv --out-dir work/figures --stem Figure_9_Ablation_forest
~~~

The original project code and outputs are available for non-commercial academic research under the accompanying licence. Upstream data and dependencies retain their own terms. [Licence](LICENSE) · [Third-party notices](THIRD_PARTY_NOTICES.md) · [Ablation design](docs/ABLATION.md)
