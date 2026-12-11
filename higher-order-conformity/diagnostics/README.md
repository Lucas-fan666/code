# 收益边界、时间演化与影响路径：复核与复现

本目录保存 2026-12-11 检测报告后补全的分析。意见更新、网络生成、配对初值和既有任务身份保持一致；新增通道只记录影响标签、参照来源、风险预算和事件范围。全部图使用计算结果，没有演示数据。

## 设计与重复单位

- RING、ER-CC：N=300，每配置 30 个网络块、每网 20 个任务，P*、M0、M2 三种方案。噪声比为 1.4–2.2（间隔 0.1）及机制条件 4，共 36,000 条轨迹，观察至 T=80。
- HS、HOSP：分别为 327、75 个节点，每个固定观测拓扑 240 个配对任务，同样的方案及噪声比，共 14,400 条轨迹，观察至 T=20。
- 总计 50,400 条轨迹。既有输入的重放延续原任务身份，不作为额外独立样本合并。合成网络区间按 30 个网络块重采样，接触网络区间按各固定拓扑内的 240 个任务重采样。
- 统一知情者比例约 0.6、共同偏差 b=0.2、真值 0.5；噪声比为知情/偏差判断的初始标准差之比。人数按节点数取整，原始实际份额逐任务保存。
- 合成网络在 0–10 每 0.1、10–20 每 0.5 记录，并记录 40、80。每个任务先计算真值平方误差，再汇总；不会先抵消偏差符号再求平方。
- 分块 bootstrap 使用 4,000 次共享抽样，种子 20261125。相邻异号网格在对数噪声比轴上插值，不外推；记录重采样中唯一根的比例。边界差使用同次配对抽样。

完整参数、随机流及源内核哈希见 `design.json`。0–20 使用原事件随机流，20–80 使用预设的独立延续流。

## 命令

在本目录执行：

```bash
python3 -m pip install -r requirements.txt
python3 code/analyze_diagnostics.py --source-root source_snapshot
python3 code/plot_revision.py
```

这两步从保存的网络块及逐任务表重新估计区间，并生成主图 6、图 S14、S15 的 PDF 和 600 dpi PNG。无需运行仿真。

若要从输入重新运行全部路径，需要可用的 C++17 编译器：

```bash
python3 code/run_diagnostics.py --source-root source_snapshot --workers 4
python3 code/analyze_diagnostics.py --source-root source_snapshot
python3 code/plot_revision.py
```

为减小文件包，保留合并后的逐任务表和网络块 NPZ，省略重复的逐块 CSV。因此运行第一条仿真命令会重新计算相应任务，而非仅执行汇总。多进程数量可按可用内存调整。`source_snapshot/` 含本轮所需的原模型依赖、接触记录和两张用于核对的原结果表。

## 数据字典

| 文件 | 内容与口径 |
| --- | --- |
| `data/observations.csv.gz` | 本轮统一效应长表。`record_type` 对应下列分析表，`value/ci_low/ci_high` 为点估计和 95% 区间。 |
| `data/tasks.csv.gz` | 逐任务风险、路径项、事件与参照计数；合成网络保存代表性时点，接触网络保存终点。 |
| `blocks/*.npz` | 每个合成网络的 20 任务均值轨迹，以及接触任务计算块。字段顺序由 `code/run_diagnostics.py::METRICS` 定义。接触计算块不代表独立网络。 |
| `data/initial_rates.csv.gz` | 对初始状态精确计算的智慧增益导数；按网络块或固定拓扑任务汇总。 |
| `data/curves.csv.gz` | 三种方案的增益、路径权重、风险分项、离散度与区间。 |
| `data/boundaries.csv`、`initial_boundaries.csv` | 合成网络有限期限零增益边界及初始导数零点。 |
| `data/boundary_differences.csv` | 三种方案的配对边界差，使用相同 bootstrap 抽样。 |
| `data/contact_boundaries.csv`、`contact_gains.csv` | HS/HOSP 固定拓扑上的智慧边界与方案差。 |
| `data/summary.csv` | 增益与暴露匹配分解，单位为初始风险的百分点。 |
| `data/amplification.csv` | 代表条件下 M2/M0 智慧增益倍数及配对区间。 |
| `data/recovery.csv`、`interval_sensitivity.csv` | t=2 至 20 的配对改善；网络 bootstrap 与配对 t 区间对照。 |
| `data/path_split.csv` | 噪声比 4 的四项风险变化，正值为风险增加；绘制智慧贡献时取负号。 |
| `data/reference_windows.csv` | 时间窗内的参照份额、候选机会份额及其差，原值为比例。 |

`relative_gain_pct` 等以 `_pct` 结尾的量为百分数或相应贡献百分点；`biased_weight`、`reference_share`、`opportunity_share`、`excess` 为 0–1 比例。`initial_group_sd_ratio` 按初始信息身份分组，不是检出意见簇的离散度。

## 核验与范围

`validation.json` 记录四种网络 × 三类方案的逐状态、事件数和节点暴露一致性核验。`analysis_validation.json` 记录 7,200 个原终点和 10,800 个原长时检查点的匹配；每条轨迹检查三标签重构、四项风险闭合及事件范围界。`quality_checks.json` 汇总正文、补充材料和中英文一致性核验。

本目录完整支持本轮新增分析的复核。既有主批次的其他图件以矢量 PDF 保存在稿件 `figures/` 中，完整历史仿真仍对应此前的论文与核心代码数据包；本紧凑排版包没有重复装入整个历史数据库。代码随补充材料提供，未填写未取得的 DOI。

接触记录来源与使用条款见 `DATA_LICENSE.md` 和 `source_snapshot/data/sources.json`。学校、医院部分是在真实接触结构上运行模型生成的判断；人类判断的行为检验使用原实验可见关系，检验局部密集参照，不估计同场支持参数。
