# ECON1501 Option 2 · 美股月度量化投资策略 —— 代码包复现说明

> 上海交通大学 **ECON1501 金融科技概论** 大作业（选项二：量化投资策略）
> 维护成员：**成员 E**（系统流水线、异常收益诊断与全局统筹）
> 文档版本：v1.0 ｜ 2026-11-28

---

## 目录

1. [项目概述](#1-项目概述)
2. [目录结构](#2-目录结构)
3. [环境准备](#3-环境准备)
4. [一键运行](#4-一键运行)
5. [各脚本职责](#5-各脚本职责)
6. [流水线与中间文件流转](#6-流水线与中间文件流转)
7. [核心产出说明](#7-核心产出说明)
8. [复现与核验](#8-复现与核验)
9. [合规说明（重要）](#9-合规说明重要)
10. [常见问题 FAQ](#10-常见问题-faq)

---

## 1. 项目概述

本项目基于课程提供的美股月度面板数据（529,082 条“股票-月份”观测、147 个特征白名单、
2015-01 至 2026-08 共 140 个特征月），用机器学习方法预测下月个股超额收益率
（\`ret_exc_lead1m\`），按月构建 **150 只等权纯多头组合**，并检验两项改进：

| 改进 | 对照组 | 实验组 | 检验目标 |
| :--- | :--- | :--- | :--- |
| 模型改进 | Ridge 岭回归（A、C 组） | Huber-Ridge 稳健回归（B、D 组） | 抗极端收益污染能否提高 Rank IC |
| 交易改进 | Top-150 直选（A、B 组） | 100/200 缓冲区规则（C、D 组） | 少折腾能否省下真金白银 |

四组对照策略（A/B/C/D 2×2 矩阵）在完全相同股票池（\`prc >= 5\` 美元、
\`me >= 100\` 百万美元）与特征集下运行，正式评估区间为 **2021-01 至 2026-08
共 68 个持有月**。

## 2. 目录结构

\`\`\`text
FinTech/
|-- chars_final_with_names.parquet   # 教师提供的原始数据【仅存本地，严禁上传/外传】
|-- group-plan.md                    # 小组详细规划
|-- work/
|   \`-- code/                       # 本代码包（最终邮件提交时仅打包本目录）
|       |-- README.md                # 本文件
|       |-- config.json              # 全局统一配置
|       |-- requirements.txt         # 固定版本依赖清单
|       |-- run.py                   # 统一主控入口
|       |-- data_prep.py             # 成员 A：数据准备与样本审计
|       |-- models.py                # 成员 B：滚动预测模型
|       |-- backtest.py              # 成员 C：组合构建与成本回测
|       \`-- evaluate.py             # 成员 D：统计评估与学术图表
\`-- work/results/                   # 运行 run.py --mode oos 自动生成的全部结果
\`\`\`

## 3. 环境准备

### 3.1 安装 Python

- 需要 **Python 3.12**（基准环境为 3.12.2，Windows x86_64）；
- 建议使用 venv / conda 建立干净虚拟环境。

### 3.2 安装依赖

在 \`FinTech/\` 根目录执行：

\`\`\`bash
python -m pip install -r work/code/requirements.txt
\`\`\`

依赖清单（版本为全组封版基准，异机复现须保持一致）：

| 包 | 版本 | 用途 |
| :--- | :--- | :--- |
| numpy | 2.5.2 | 数值计算 |
| pandas | 3.0.5 | 面板数据处理 |
| pyarrow | 26.0.1 | Parquet 读写 |
| scikit-learn | 1.9.1 | Ridge 基准模型与预处理 |
| scipy | 1.18.1 | Huber-Ridge 优化、Spearman、Bootstrap |
| matplotlib | 3.11.2 | 300 DPI 学术图表 |

## 4. 一键运行

所有命令均在 \`FinTech/\` 根目录执行（原始数据文件放在该根目录下）。

### 4.1 开发模式（dev）—— 前期调试与选特征

仅评估 **2019-01 至 2020-12** 持有月，用于调试代码、对比三套候选特征集、
确定最终特征配置。**严禁查看 2021 年之后的正式测试集表现来挑选特征。**

\`\`\`bash
python work/code/run.py --data chars_final_with_names.parquet --mode dev --output work/dev_results
\`\`\`

### 4.2 正式样本外模式（oos）—— 论文全部最终结果

评估 **2021-01 至 2026-08** 共 68 个持有月，生成论文所需全部表格与图表：

\`\`\`bash
python work/code/run.py --data chars_final_with_names.parquet --mode oos --output work/results
\`\`\`

### 4.3 命令行参数

| 参数 | 默认值 | 说明 |
| :--- | :--- | :--- |
| \`--data\` | \`chars_final_with_names.parquet\` | 原始数据 Parquet 路径（相对路径基于当前工作目录） |
| \`--config\` | 与 \`run.py\` 同目录的 \`config.json\` | 全局配置文件路径 |
| \`--mode\` | \`oos\` | \`dev\`：开发期调测；\`oos\`：正式样本外评估 |
| \`--output\` | \`work/results\` | 输出目录（不存在则自动创建） |
| \`--version\` | — | 打印主控脚本版本号 |

## 5. 各脚本职责

| 脚本 | 负责成员 | 核心入口函数 | 职责 |
| :--- | :--- | :--- | :--- |
| \`config.json\` | E | — | 全局唯一配置：特征集、股票池门槛、训练/测试区间、超参数网格、持仓规则、费率与随机种子 |
| \`run.py\` | E | \`main()\` | 解析参数、按序调用四个模块、极端收益体检、运行指纹生成 |
| \`data_prep.py\` | A | \`run_data_prep(data_path, config, output_dir)\` | 白名单校验、时点对齐、无风险利率还原、股票池过滤、覆盖审计 |
| \`models.py\` | B | \`run_models(panel_path, config, mode, output_dir)\` | 年度扩展窗口、防泄露预处理、Ridge 与 Huber-Ridge、按验证集 Rank IC 选参 |
| \`backtest.py\` | C | \`run_backtest(predictions_path, config, output_dir)\` | A/B/C/D 四组策略选股（含 100/200 缓冲区）、漂移权重与多费率成本结算 |
| \`evaluate.py\` | D | \`run_evaluation(output_dir, config, mode)\` | 统计预测与投资绩效指标、Block Bootstrap 检验、归因分析与 4 张 300 DPI 图 |
| \`requirements.txt\` | E | — | 全组固定版本依赖清单 |

## 6. 流水线与中间文件流转

\`\`\`text
chars_final_with_names.parquet
        │  ① data_prep.run_data_prep(data_path, config, output_dir)
        ▼
candidate_panel.parquet + data_audit.csv
        │  ② models.run_models(output_dir/"candidate_panel.parquet", config, mode, output_dir)
        ▼
predictions.parquet + model_fits.csv
        │  ③ backtest.run_backtest(output_dir/"predictions.parquet", config, output_dir)
        ▼
holdings.parquet + monthly.csv
        │  ④ evaluate.run_evaluation(output_dir, config, mode)
        ▼
scorecard.csv + attribution_and_bootstrap.csv + figures/*.png
        │  ⑤ check_extreme_returns(output_dir)            （合规体检，只读审计）
        │  ⑥ write_run_manifest(data_path, config, mode, output_dir)（运行指纹）
        ▼
extreme_returns_check.csv + run_manifest.json
\`\`\`

每阶段均打印清晰日志与耗时；阶段异常会终止流水线、记录完整堆栈，并尽力补写
\`run_status = "failed"\` 的运行指纹供排查。

## 7. 核心产出说明

| 产出文件 | 内容 |
| :--- | :--- |
| \`data_audit.csv\` | 139 个特征月的候选数、标签缺失率、无风险利率序列与数据源切换标注 |
| \`model_fits.csv\` | 逐年最优 \`lambda\`、Huber 阈值 \`delta\`、收敛状态、验证集 IC 与特征系数 |
| \`monthly.csv\` | 4 组策略 × 4 档费率（0/10/25/50 bps）逐月收益、换手、费用、净值与状态 |
| \`scorecard.csv\` | 论文核心汇总：OOS R²、Rank IC、年化收益/波动/夏普、CAGR、最大回撤等全部必报指标 |
| \`attribution_and_bootstrap.csv\` | 配对差异 95% 置信区间、前 3 大贡献月 / 前 5 大贡献股、CRSP 与 Compustat 分段统计 |
| \`extreme_returns_check.csv\` | 极端收益审计台账（见 7.1） |
| \`run_manifest.json\` | 运行指纹清单（见 7.2） |
| \`figures/*.png\` | forecast_ic / performance / cost_sensitivity / coverage 四张 300 DPI 学术图 |

### 7.1 极端收益核查台账 \`extreme_returns_check.csv\`

每次运行后自动扫描 \`holdings.parquet\` 与 \`candidate_panel.parquet\`：

- 任何 \`stock_return < -1.0\` 的异常记录（\`flag_reason = stock_return_below_minus_100pct\`）；
- 持仓中收益最高的前 10 条（\`top10_highest_holding_return\`）与最低的前 10 条（\`bottom10_lowest_holding_return\`）。

台账保留 \`permno, ticker, company_name, date, eom, prc, me, stock_exret, stock_return, flag_reason\`
十列，供报告解释这些记录是真实小盘并购/暴涨还是数据问题。**本检查绝不删除、修改任何原始数据。**

### 7.2 运行指纹清单 \`run_manifest.json\`

自动记录：原始数据文件的 **SHA256 哈希、大小与修改时间**（仅指纹，不复制数据）、
Python 与六大依赖库的**精确版本号**、运行起止时间与各阶段耗时、完整的
\`config.json\` 快照、命令行参数与工作目录。论文附录引用本文件即可证明可复现性。

## 8. 复现与核验

1. 在干净虚拟环境中安装第 3 节依赖；
2. 将 \`chars_final_with_names.parquet\` 放入 \`FinTech/\` 根目录；
3. 依次执行第 4 节 dev 与 oos 命令；
4. 核对 \`run_manifest.json\` 中的 SHA256、库版本与配置快照是否与封版记录一致；
5. 核对 \`scorecard.csv\`、\`monthly.csv\` 与 \`figures/\` 数字是否与论文表格完全吻合。

## 9. 合规说明（重要）

1. **受限数据不出库**：教师提供的 \`chars_final_with_names.parquet\` 仅存于本地
   \`FinTech/\` 根目录；\`.gitignore\` 已将其与教师示例脚本、课程 PDF 一并排除，
   GitHub 仓库与邮件附件均**不包含**任何受限材料。最终邮件提交的
   \`FinTech_复现代码.zip\` 仅打包 \`work/code/\`。
2. **缺失收益处理**：被选中的持仓若缺失实际收益，**严禁用 0 填充、删除该持仓或
   事后替换为第 151 名**；必须保留持仓并将该月标记为
   \`missing_selected_outcome\`，累计净值与回撤指标严格截取**连续可评估区间**。
3. **防未来函数**：特征截尾/填补/标准化参数只在拟合样本上计算；预测目标列
   \`ret_exc_lead1m\` 已由课程数据对齐，**严禁二次平移**；严禁用“未来收益是否缺失”
   筛选股票池或排序。
4. **极端收益只审计不删数**：\`extreme_returns_check.csv\` 仅作合规审计台账（见 7.1）。
5. **数据源切换披露**：2026 年收益率观测来自 Compustat（此前主要为 CRSP），且
   2026-08 源数据截至 8 月 28 日，报告中须如实说明。
6. **AI 辅助声明**：本项目代码由小组成员在 AI 编程助手辅助下编写，最终口径解释、
   复现校验与答辩由全体成员负责；报告需按课程要求如实声明 AI 辅助情况。

## 10. 常见问题 FAQ

**Q1：运行提示 \`缺少业务模块 data_prep.py（成员 A 负责）\`？**
说明对应成员的模块尚未合入 \`work/code/\`。请等待其提交后重跑；主控脚本的接口签名
已在第 5 节约定，合入后无需改动 \`run.py\`。

**Q2：报错 \`原始数据文件不存在\`？**
请从课程渠道获取 \`chars_final_with_names.parquet\` 并放在 \`FinTech/\` 根目录
（不要放入 \`work/code/\`，防止打包误传）。

**Q3：dev 模式与 oos 模式有什么区别？**
\`dev\` 仅评估 2019-01 至 2020-12（验证集 1 年，用于开发期选特征与调参）；
\`oos\` 评估 2021-01 至 2026-08（验证集 2 年，产出论文最终结果）。
选特征必须只在 dev 模式完成，严禁偷看 oos 结果后再改设计。

**Q4：为什么 CSV 打开乱码？**
输出 CSV 使用 \`utf-8-sig\` 编码，Excel 直接双击打开即正常；Parquet 文件请用
\`pandas.read_parquet\` 读取。

**Q5：为什么某月净值列是空值？**
该月持仓存在缺失收益（状态 \`missing_selected_outcome\`）或其后月受其影响
（\`earlier_gap_prevents_NAV_and_drift_accounting\`），这是课程要求的合规处理，
不是程序错误；可用 \`standalone_gross_return\` 列做补充印证。

**Q6：完整跑一遍 oos 需要多久？**
视机器而定，主要耗时在逐年网格选参与 2,000 次移动区块 Bootstrap；
运行结束后可在 \`run_manifest.json\` 的 \`timing.stages\` 查看各阶段耗时。

---

*本文件由成员 E 维护；任何修改请同步更新版本号与日期，并通知全组。*
