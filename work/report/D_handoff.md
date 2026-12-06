# 成员 D 的评估结果

第 4.1、4.3、4.4 节及其图表已排入四页报告，第 4.2 节由成员 C 提供。[报告 PDF](D_results.pdf) · [LaTeX 源稿](D_results.tex)

三页 PowerPoint 均可编辑，附逐页演讲备注和十道答辩问答，供成员 E 合并到全组展示。[PowerPoint](D_results.pptx) · [答辩问答](D_QA.md)

本次交付所用的两张主表、四张主图及 C 已发布情景的独立复算结果已随报告保存。[核心指标](results/scorecard.csv) · [归因与置信区间](results/attribution_and_bootstrap.csv) · [四张主图](results/figures/) · [C 的三套情景](results/published_scenarios/)

## 复现

从项目根目录执行以下命令。上游版本为 Ragnarokii-Y/quant-build 的主分支提交 fcf2481d60a769f4ed91815a8931f119777b1280。共享输入来自该提交的 work/results 和 work/repair/c-backtest。正式运行环境沿用 work/code/requirements.txt。

~~~bash
python -m pip install -r work/code/requirements.txt
python work/code/backtest.py --predictions work/results/predictions.parquet --output work/results
python work/code/evaluate.py --output work/results --mode oos --published-scenarios work/repair/c-backtest
~~~

全组主入口按既有方式调用 evaluate.run_evaluation(output_dir, config, mode)，dev 和 oos 的日期与费率取自 config.json。单独核算 D 时使用 A 的审计表、B 的预测和年度拟合记录、C 的持仓和月表。第二条命令可从预测文件重建 C 的两个输入。旧月表的扩展评估由可选参数 --published-scenarios 触发。

在 work/report/ 下用 XeLaTeX 编译 D_results.tex 两次即可生成报告。源稿优先读取随报告保存的 results/ 配图，评估脚本重新生成的汇总表和图位于 work/results/。

## 复核时使用哪张表

| 数据口径 | 输出位置 | 覆盖与用途 |
| --- | --- | --- |
| 主分支最新预测，默认回测 | work/results/scorecard.csv | 187,865 个股票月中的 187,028 个有效标签。四组的共同连续净值为 1 个月，独立前缀依次为 1、5、4、1 个月。|
| 同一快照的检验与个股归因 | work/results/attribution_and_bootstrap.csv | 68 个月的 Rank IC 配对区间。D_own_prefix 是连续净账户，all_common_static_months 是 22 个共同收益完整月的名义目标组合。逐月诊断列可复算 Rank IC 图和覆盖图。|
| C 已发布的三套组合级月表 | work/results/published_scenarios/ | 情景名与 C 的目录一一对应，共同连续区间分别为 26、36、68 个月。该目录独立列示绩效、费用、配对区间和 D 组前三大净超额收益月，以及完整估值情景的净值图。|
| 主分支四张图 | work/results/figures/ | 预测排序、共同连续净值和回撤、四档费率、全窗口覆盖。1 个月的 CAGR 是公式外推，年化夏普和波动因标准差无法估计而留空。|

主分支 predictions.parquet 的 SHA-256 为 68d1722210ba371a6d6e39da74c4ec465721284f44bb295297a6de673f002e5c。C 的情景说明登记的旧预测 SHA-256 为 46b0cbacf13197fb11202dfb731a697c37a3e96794777434c187c61e619ef73f。两版甚至在 2021 年 1 月就有差异，例如 A 组 10 bps 净收益分别为 11.91% 和 10.91%。小组公开的旧版月表可复算组合级指标，逐股排名采用配有持仓的新版并注明样本。交接包省略原始面板、逐行预测和持仓数据。

## 读数口径

- CSV 的收益率、成本和回撤均为小数。0.01 代表 1%，0.0001 代表 1 bps。回撤列使用负值，正文的“回撤幅度”可用正数。现金本身的净超额收益恒为零，夏普留空。
- common_prefix 截止于四组所有费率中第一个非 evaluated 月份之前。own_prefix 采用每组独立的连续长度。共同单月毛收益使用四组 standalone_gross_return 同时已知的月份。此项可跨缺口求算术均值。
- 累计收益、CAGR 和回撤均基于总收益。净超额收益用于夏普和月度贡献排名。个股归因为权重乘个股超额收益的算术和，分母为累计贡献为正的证券贡献之和。延后结算产生的账户差额单列核对。
- 配对差异使用长度为 6 的非循环重叠区块、随机种子 2026、2,000 次重抽样和 2.5%/97.5% 分位数。每月仅配同月。收益差共同样本不足 12 个月时保留点估计，区间标记为 insufficient_months。
- C 的 68 个月完整估值情景使用 RFP 现金对价、TBCP 税前赎回估算，以及 NSTB、CNDA 的期末估值代理与延后退出。引述时同时列示这些条件。

## 复算记录

D 阶段从组内预测快照开始。评估代码通过 pandas 接口读取 Parquet；本机验证使用 Hyparquet 读写同一文件格式，统计与作图执行提交的 Python 代码。未重新训练 A、B。持仓数、缺失计数、月度无风险利率、成本恒等式、现金与四组净值均已核对。

[主分支版本](https://github.com/Ragnarokii-Y/quant-build/tree/fcf2481d60a769f4ed91815a8931f119777b1280) · [成员 C 的情景说明](https://github.com/Ragnarokii-Y/quant-build/blob/fcf2481d60a769f4ed91815a8931f119777b1280/work/repair/c-backtest/README.md)
