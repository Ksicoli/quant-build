# ECON1501 金融科技概论 · 大作业选项二（美股月度量化投资策略）

上海交通大学 ECON1501 五人小组大作业代码仓库（**quant-build**）。

> **重要合规声明**：本仓库仅包含小组自行编写的代码与文档。教师提供的原始数据
> \`chars_final_with_names.parquet\`、课程说明 \`Option 2.pdf\` 与示例脚本
> \`penalized_linear.py\`、\`portfolio_analysis.py\` 属于受限课程材料，
> **一律不入库、不随邮件外传**，已在 [.gitignore](.gitignore) 中排除。

## 快速开始

完整的环境安装、一键运行命令与模块说明请阅读 [\`work/code/README.md\`](work/code/README.md)。

\`\`\`bash
# 1. 安装依赖（在 FinTech/ 根目录执行）
python -m pip install -r work/code/requirements.txt

# 2. 开发模式（仅评估 2019-01 至 2020-12 持有月，用于前期调试与选特征）
python work/code/run.py --data chars_final_with_names.parquet --mode dev --output work/dev_results

# 3. 正式样本外模式（评估 2021-01 至 2026-08 共 68 个持有月）
python work/code/run.py --data chars_final_with_names.parquet --mode oos --output work/results
\`\`\`

## 目录结构

\`\`\`text
.
|-- .gitignore                  # 排除受限数据与运行产物
|-- README.md                   # 本文件
\`-- work/
    \`-- code/
        |-- README.md           # 完整复现说明（成员 E）
        |-- config.json         # 全局统一配置（成员 E）
        |-- run.py              # 主控流水线 + 极端收益体检 + 运行指纹（成员 E）
        |-- requirements.txt    # 固定版本依赖清单（成员 E）
        |-- data_prep.py        # 数据准备与样本审计（成员 A，待合入）
        |-- models.py           # 滚动预测模型（成员 B，待合入）
        |-- backtest.py         # 组合构建与成本回测（成员 C，待合入）
        \`-- evaluate.py        # 统计检验、绩效汇总与图表（成员 D，待合入）
\`\`\`
