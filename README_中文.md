# ST-DFSO 多日船舶航线规划

ST-DFSO 在既有航线的基础上，利用随时间变化的风、浪和流改进航线。本发布包对应 AOR 稿件的六个试验海域（R01–R06）、12 个出发窗口、五个目标和五个匹配随机种子。四种算法共完成 7,200 次正式运行。阶段 33 的 648 次消融运行与其中 120 次完整 ST-DFSO 运行配对。

## 安装与核对

计时程序使用 Windows、Python 3.9 和 Java 11。归档类文件使用 javac 11+28 与 Maven 3.9.9 核对。保留 Python 的断言，实验应在空闲机器上串行运行。

~~~powershell
python -m pip install -r requirements.txt
mvn -q compile dependency:copy-dependencies
python tools/build_overlays.py
python tools/check_release.py --allow-local-build
~~~

如果 Maven 下载依赖时出现 `handshake_failure`，先运行 `mvn -v` 确认 Maven 使用的是 JDK 11，再在 PowerShell 中用 TLS 1.2 重试编译。

~~~powershell
$previousMavenOpts = $env:MAVEN_OPTS
try {
    $env:MAVEN_OPTS = "$previousMavenOpts -Djdk.tls.client.protocols=TLSv1.2 -Dhttps.protocols=TLSv1.2".Trim()
    mvn -U -q compile dependency:copy-dependencies
} finally {
    $env:MAVEN_OPTS = $previousMavenOpts
}
~~~

Maven 编译通过后，继续构建实验所需的类文件并检查发布包。

## 准备环境输入

config/registry.json 记录航区、出发时刻和网格范围，config/initial_routes 提供六条共同初始航线。config/input_manifest.json 保存每个案例的风、浪、流及障碍网格的来源和哈希。将验证过的环境文件放入 experiment_inputs/cases/案例编号/environment/案例编号/。

从数据提供方重建输入时，先在本机设置 Copernicus Marine 账户，并确保 PATH 中可调用 wgrib2。下面的命令只准备一个案例，--all 准备整个登记表。

~~~powershell
python -m pip install -r requirements-tools.txt
python tools/environment/prepare_inputs.py --download --case R05_JUL25_B --inputs experiment_inputs
~~~

已有归档的原始 NetCDF 和 GFS 文件时，可用 --raw PATH 替换 --download。PATH 中应包含 copernicus/ 和 gfs/。转换后的文件须通过正式输入哈希检查。数据提供方变更历史产品时，按原实验精确复现需要对应的归档文件。

## 试跑和正式运行

~~~powershell
python tools/reproduce.py --design formal --job R05_JUL25_B_5_MMC_CB --inputs experiment_inputs --work-dir work/smoke --smoke
~~~

正式运行使用独立目录，省去 --smoke。也可用 --job 选择 config/formal_jobs.csv 或 config/ablation_jobs.csv 中的一项。重跑会核对并复用已完成回执。遇到未完成的输出目录，先检查相应日志。

~~~powershell
python tools/reproduce.py --design formal --all --inputs experiment_inputs --work-dir work/paper
python tools/reproduce.py --design ablation --all --inputs experiment_inputs --work-dir work/paper
~~~

算法共用同一案例的初始航线及其预计算响应。每次运行独立复制初始缓存，CPU 计时包含 Java 和船舶响应进程。五个目标是航行时间 VT、能耗 EC、单位距离平均船舶运动代价 MMC、累计暴露 CEV 和综合代价 CC。10 CPU s 内没有取得计时有效航线时，配对结果按缺测处理。

## 统计与出图

~~~powershell
python analysis/formal_statistics.py AOR/Data/formal_paired_inputs.csv.gz work/statistics/formal
python analysis/ablation_statistics.py --out-dir work/statistics/ablation
~~~

论文相关 CSV 位于 AOR/Data。需要基于新跑的结果计算统计时，先运行 analysis/formal_pairs_from_runs.py，再将配对表交给 formal_statistics.py。消融统计可直接用 --work-dir work/paper 读取新跑回执。

绘图依赖可通过 `python -m pip install -r requirements-tools.txt` 安装。正文 Fig. 7 使用两个案例的原生沿程数据，Fig. 9 使用完整消融汇总表。两个脚本均输出 PNG 和 PDF。若本地没有 ETOPO 缓存，Fig. 7 会使用随包提供的障碍掩膜。

~~~powershell
python AOR/Figures/scripts/plot_fig7_dual_case.py --bundle AOR/Figures/scripts/fig7_dual_case_bundle.json --out-dir work/figures --stem Figure_7_Dual_case_physics
python AOR/Figures/scripts/plot_fig9_ablation_forest.py AOR/Data/ablation_summary.csv --out-dir work/figures --stem Figure_9_Ablation_forest
~~~

本项目采用非商业学术研究许可。第三方数据及依赖遵循各自条款。 [许可](LICENSE) · [第三方声明](THIRD_PARTY_NOTICES.md) · [英文说明](README.md)
