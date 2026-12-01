# 成员 C · 退市、转板与并购回测

样本外持有期为 2021 年 1 月至 2026 年 8 月，共 68 个月。四组共用 B 的预测输入、每月 150 只等权多头以及同一套公司行动规则。实验变量是 Ridge / Huber–Ridge 打分和直接选前 150 / 缓冲换仓。月度结果含 0、10、25、50 bps 四档交易成本。

## 回测结果

下表为 10 bps 下的连续净值覆盖。累计净收益和最大回撤基于采用四项处理假设的完整情景。

| 组合 | 保留缺口 | 仅采用两项现金处理 | 完整情景 | 累计净收益 | 最大回撤 |
| --- | ---: | ---: | ---: | ---: | ---: |
| A · Ridge，直接选前 150 | 26 月 | 68 月 | 68 月 | 77.38% | −44.23% |
| B · Huber–Ridge，直接选前 150 | 35 月 | 36 月 | 68 月 | 90.90% | −19.63% |
| C · Ridge，缓冲换仓 | 26 月 | 68 月 | 68 月 | 82.72% | −42.67% |
| D · Huber–Ridge，缓冲换仓 | 35 月 | 36 月 | 68 月 | 90.84% | −19.03% |

每个情景均保留全部月份的选股和覆盖诊断。保留缺口情景下，四组有 64 个共同可算的单月毛收益，四组共同连续净值止于 2023 年 2 月。`standalone_gross_return` 是当月名义选股的毛收益诊断。`net_return` 和 `wealth` 体现连续账户，含费用、结算和受限持仓。遇到缺口时，连续账户保留空值。

## 四项处理假设

| 证券 | 证据和回测口径 |
| --- | --- |
| RFP，2023 年 3 月 | 每股确认收到 20.50 美元现金。另有一份不可转让的 CVR，Fairfax 对交割时的估值约为每股 1.42 美元。情景按现金账户口径只计 20.50 美元，CVR 金额单独记录。[SEC 8-K](https://www.sec.gov/Archives/edgar/data/1393066/000119312523056328/d476016d8k.htm) · [Fairfax 一季报](https://www.fairfax.ca/wp-content/uploads/FFH-2023-Q1-Interim-Report-IFRS-17-Final.pdf#page=21) |
| TBCP，2023 年 12 月 | 用发行人披露的每股 10.22 美元作为税前赎回估算。该金额已考虑解散费用，最终税后到账金额未核实。[发行人公告](https://www.sec.gov/Archives/edgar/data/1815753/000121390023094114/ea189711ex99-1_thunder3.htm) |
| NSTB，2024 年 1–2 月 | NYSE American 于 1 月 29 日宣布立即停牌。以报价源可见的 1 月 26 日每股 10.49 美元作为 1 月末估值，以 2 月 1 日场外收盘每股 10.40 美元模拟退出。成交规模和实际可获得的成交价未核实。[交易所公告](https://ir.theice.com/press/news-details/2024/NYSE-American-to-Commence-Delisting-Proceedings-Against-Northern-Star-Investment-Corp.-II-NSTB/default.aspx) · [ChartExchange 报价](https://chartexchange.com/symbol/otc-nstb/historical/) |
| CNDA，2024 年 9–10 月 | 交易所 9 月 3 日停牌。9 月末用 Trading 212 的每股 10.53 美元作估值代理，以转入 OTCQX 当日 10 月 11 日的每股 10.54 美元模拟退出。券商报价的成交规模与可成交性未核实。[停牌 8-K](https://www.sec.gov/Archives/edgar/data/1851959/000110465924096359/tm2423221d1_8k.htm) · [OTCQX 8-K](https://www.sec.gov/Archives/edgar/data/1851959/000110465924110240/tm2426060d1_8k.htm) · [Trading 212 报价](https://www.trading212.com/trading-instruments/invest/CNDA.US) |

## 交易口径和证据

- 事件名单覆盖本次样本查到的相关证券。调仓使用建仓时已知的交易资格，确认已停牌或离开交易所的证券从新建仓候选中移除。对已有持仓，依生效日和证据记录现金、承接股票、混合对价或已事先公告的交易所退出。账上留存的股票由承接证券参与下一次组合核算。
- 对突然停牌的现有仓位，如 NSTB 和 CNDA，完整情景在期末做估值。下月实际模型退出前，这笔资金继续占用，不参与当月新目标权重。退出价差和卖出费用记入退出月份，现金等到下一次月度调仓再投入。月内结算到账和退出所得在当月按现金本身计价。
- `sec_corporate_actions_review.json` 汇总 91 条公开事件证据和条款。`reviewed_settlements.json` 记录 38 条进一步审核的估值、证据来源和适用条件。完整情景的 `settlements.json` 含 94 条带日期的资格或结算记录，其中 81 条含估值或对价。仍标记为未能估值的记录保留在台账，未阻断本次完整情景的所选组合。
- `exchange-only/` 保留四个缺口。`cash-sensitivity/` 仅采用 RFP 和 TBCP 的现金处理。`estimated-68-month/` 再加入 NSTB 和 CNDA 的估值与延后退出。完整情景可用于四组同区间比较，引用收益时同时注明本页估值与成交假设。

## 复现

从仓库根目录执行。以下命令使用组内共享的本次预测快照，快照 SHA-256 为 `46b0cbacf13197fb11202dfb731a697c37a3e96794777434c187c61e619ef73f`。

```powershell
$predictions = 'D:/quant-fintech/local-data/c-backtest/team-oos-moxc-pilot/predictions.parquet'
python work/code/backtest.py --predictions $predictions --corporate-actions work/repair/c-backtest/estimated-68-month/settlements.json --output work/results/estimated-68-month
```

复跑其他情景时，把命令里的 `estimated-68-month` 改为对应情景目录名。公司行动输入为可选参数，使用旧入口时可按原有方式运行。原始课程材料、组内预测和带个股字段的 `holdings.parquet` 由组内工作区保存，仓库提供三份组合级 `monthly.csv`。

更新事件资料后，可以用 `build_action_trial.py` 重新生成 `settlements.json`。此步骤需要组内工作区的原始行情面板、上述预测快照、`local-data/tradability/holding_gap_audit.json` 和 `outputs/sec-gap-pilot/sec-corporate-actions-audit.csv`。审核 CSV 含课程收益核对细节，保存在组内。

```powershell
python work/repair/c-backtest/build_action_trial.py --workspace D:/quant-fintech --estimated-68-months --output work/results/estimated-68-month/settlements.json
```
