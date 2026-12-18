# ST-DFSO 多日船舶航线规划

ST-DFSO 在既有航线的基础上，利用随时间变化的风、浪和流改进航线。本研究覆盖六个试验海域（R01–R06）、12 个出发窗口、五个目标和五个匹配随机种子。四种算法共完成 7,200 次正式运行。阶段 33 的 648 次消融运行与其中 120 次完整 ST-DFSO 运行配对。

## 直接核对结果和出图

[English](README.md) · [数据说明](data/README.md) · [核查记录](RELEASE_CHECK.md)

| 文件 | 内容 |
| --- | --- |
| [S1](data/Supplementary_Data_S1.csv) | 在 60 和 120 CPU 秒下，ST-DFSO 与三种对照算法的 10,800 组配对结果。 |
| [S2](data/Supplementary_Data_S2.csv.gz) | 7,200 次运行的 28,800 条预算记录及 72 条输入航线基准。脚本直接读取无损压缩的 CSV。 |
| [S3](data/Supplementary_Data_S3.csv) | 648 次消融运行在四档预算下的 2,592 条配对记录。 |
| [S4](data/Supplementary_Data_S4.csv.gz) | 4,825 个工况与路径组合，含 138,533 个按顺序排列的航点。 |

在刚克隆的仓库根目录执行以下命令。第一条只用 Python 标准库。安装绘图依赖后即可离线出图，无需 Java、下载海况数据或重新运行搜索。

~~~powershell
python tools/check_release.py
python -m pip install numpy==2.0.2 scipy==1.13.1 matplotlib==3.9.4
python figures/scripts/plot_results.py --out-dir work/figures
~~~

安装 `requirements-tools.txt` 中的依赖后，运行 `python analysis/route_checks.py`。脚本直接读取 S1–S4，在 `work/route_checks/` 生成表 5、S10–S12、逐条航线几何结果及各响应放缩情景。无需下载环境场或重跑搜索。

生成工作目录或编译产物后，请用 `python tools/check_release.py --allow-local-build` 复核。S2、S4 解压后与随稿 CSV 逐字节一致。[数据说明](data/README.md) 列出了提取命令和字段含义。S2 的 EC 目标值使用焦耳，`energy_GJ` 使用吉焦。10 秒内没有完整评价结果的记录保持为空。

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

不同发布版本请使用新的工作目录，以免混用缓存和运行记录。响应模块的目录名计入哈希，[源实验和发布包的校验值](config/response_package.json) 分别保存。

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

## 复现统计结果

~~~powershell
python analysis/formal_statistics.py data/formal_paired_inputs.csv.gz work/statistics/formal
python analysis/ablation_statistics.py --out-dir work/statistics/ablation
~~~

论文相关 CSV 位于 data。需要基于新跑的结果计算统计时，先运行 analysis/formal_pairs_from_runs.py，再将配对表交给 formal_statistics.py。消融统计可直接用 --work-dir work/paper 读取新跑回执。

## 按图号出图

开头的命令一次输出正文图 4、5、7、8、9，补充图 S1、S2 和图文摘要，每张都有 PNG 和 PDF。也可以用 `--figure` 选择 4、5、7、8、9 或 `summary`。图 5 同时生成补充图 S1，图 8 同时生成补充图 S2。图 5 的虚线框仅表示胜负反转，差值绝对值不超过 10⁻⁸ 个百分点视为持平。

~~~powershell
python figures/scripts/plot_results.py --figure 5 --out-dir work/figures
python figures/scripts/plot_results.py --figure 8 --out-dir work/figures
python figures/scripts/plot_fig7_dual_case.py --bundle figures/scripts/fig7_dual_case_bundle.json --out-dir work/figures --stem Figure_7
python figures/scripts/plot_fig9_ablation_forest.py data/ablation_summary.csv --out-dir work/figures --stem Figure_9
~~~

图 7 使用六条固定航线的沿程响应。默认用随包提供的障碍掩膜显示海岸线。要复现更精细的底图，先安装 `requests==2.32.5`，再执行 `python figures/scripts/download_study_terrain.py --fig7`，最后重新出图。这个可选命令从 NOAA 获取两块 ETOPO 2022 地形数据，只影响地图背景。

图 1、2 是方法示意图。研究区域图、代表航线图和完整航线组图（图 3、6 及补充图 S3–S8）还需要地理输入和归档航迹坐标，相关脚本在 [figures/scripts](figures/scripts/)。按论文图号复现结果请用 `plot_results.py`，其余布局和模拟示例仅供调试绘图用。

本项目采用非商业学术研究许可。第三方数据及依赖遵循各自条款。 [许可](LICENSE) · [第三方声明](THIRD_PARTY_NOTICES.md) · [英文说明](README.md)
