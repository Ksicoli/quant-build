# -*- coding: utf-8 -*-
"""Excel 修复台账生成器：records.csv -> 持仓收益修复台账.xlsx（含方法论说明页）。"""
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

BASE = r"G:\SJTU\2026-2027 Fall\group-projects\FinTech\work\repair"

COLS = [
    ("index", "序号"),
    ("ticker", "股票代码"),
    ("permno", "PERMNO"),
    ("company_name", "公司名称"),
    ("holding_month", "持有月"),
    ("feature_eom", "特征月末"),
    ("deal_type", "事件类型"),
    ("rule", "修复规则"),
    ("effective_date", "生效日期"),
    ("last_trading_day", "最后可交易日"),
    ("cash_per_share", "现金对价(美元/股)"),
    ("swap_ratio", "换股比例"),
    ("acquirer_ticker", "新股代码"),
    ("acquirer_permno", "收购方PERMNO"),
    ("rf", "无风险利率"),
    ("stock_return", "修复后总收益"),
    ("stock_exret", "修复后超额收益"),
    ("calc_note", "计算说明"),
    ("sources", "数据来源与出处链接"),
    ("confidence", "置信度"),
    ("open_questions", "待核实事项"),
]

def build(csv_path, out_path):
    df = pd.read_csv(csv_path)
    wb = Workbook()
    ws = wb.active
    ws.title = "修复台账"

    header_fill = PatternFill("solid", fgColor="1F4E79")
    header_font = Font(bold=True, color="FFFFFF", size=10)
    thin = Side(style="thin", color="B0B0B0")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    for j, (_, label) in enumerate(COLS, start=1):
        c = ws.cell(row=1, column=j, value=label)
        c.fill = header_fill
        c.font = header_font
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    for i, (_, row) in enumerate(df.iterrows(), start=2):
        for j, (key, _) in enumerate(COLS, start=1):
            v = row.get(key)
            if pd.isna(v):
                v = ""
            ws.cell(row=i, column=j, value=v).border = border

    widths = [5, 8, 9, 26, 11, 11, 12, 12, 11, 12, 12, 9, 9, 11, 10, 12, 12, 55, 55, 9, 30]
    for j, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(j)].width = w
    ws.freeze_panes = "A2"

    # 说明页
    ws2 = wb.create_sheet("方法论与合规说明")
    notes = [
        ("ECON1501 Option 2 · 持仓收益缺口合规修复台账（成员 E 统筹）", True),
        ("", False),
        ("一、修复目标", True),
        ("91 条持仓月未来超额收益 ret_exc_lead1m 因并购/退市/清算缺失。依据课程要求，用有据可查的公开数据修复，并在本台账记录：证券代码、持有月、数据来源、单位、公司行动处理及具体改动。", False),
        ("", False),
        ("二、修复规则（已用面板历史标签交叉验证）", True),
        ("CASH_PRIOR：并购在持有月开始前已生效、现金已到账 → 持仓为现金结转，持有月总收益=0，超额收益=-rf。", False),
        ("SWAP_PRIOR：换股在持有月开始前已完成 → 持有月收益=收购方当月总收益（收购方在面板内，取其 ret_exc_lead1m+rf）。", False),
        ("SWAP_EXT：换股已完成但收购方不在面板内（ROIV/CDRO 等）→ 用新浪美股日K线收盘价计算收购方当月收益（美元、不复权、当月无除权除息）。", False),
        ("WIPEOUT：股权清零（银行倒闭/清算）→ 总收益=-1。", False),
        ("验证依据：CRSP 已把并购对价计入事件当月标签（如 FIT 1月标签=7.35/6.80-1=8.09%），缺失的恰是次月结转标签；换股案例中事件月标签与收购方首日收盘价完全一致（MAAC 9.35=ROIV首日收盘、DDMX 8.05=CDRO首日收盘），证实 1:1 换股。", False),
        ("", False),
        ("三、数据来源", True),
        ("1) SEC EDGAR 公开文件（8-K / Form 25 / SC 13D-A 等，文档 URL 见每行'数据来源与出处链接'列）；", False),
        ("2) 课程面板 chars_final_with_names.parquet（月初价 prc、无风险利率 rf、收购方月度收益）；", False),
        ("3) 新浪财经美股历史日K线（https://stock.finance.sina.com.cn/usstock，收盘价，单位美元，不复权），仅用于面板外收购方。", False),
        ("", False),
        ("四、合规声明", True),
        ("- 严禁用 0 填补、删除持仓或事后换股：本修复给出的是有文档依据的经济真实收益。", False),
        ("- 不删除任何原始数据：原始 parquet 先整体备份（work/repair/backup_*.parquet），仅更新 91 行的 ret_exc_lead1m 字段。", False),
        ("- 全部修复过程可复现：取证脚本位于 work/repair/*.py，本台账为审计留痕。", False),
        ("- 未核实条目如实标注（confidence 与待核实事项列），绝不以猜测值充数。", False),
        ("", False),
        ("五、单位与口径", True),
        ("金额：美元/股；比例：新股股数/旧股股数；收益：小数（0.01=1%）；rf 为面板隐含无风险利率（ret-ret_exc 横截面中位数）。", False),
    ]
    for i, (text, bold) in enumerate(notes, start=1):
        c = ws2.cell(row=i, column=1, value=text)
        c.font = Font(bold=bold, size=10)
        c.alignment = Alignment(wrap_text=True, vertical="top")
    ws2.column_dimensions["A"].width = 130

    wb.save(out_path)
    return out_path

if __name__ == "__main__":
    out = build(BASE + r"\records.csv", BASE + r"\持仓收益修复台账.xlsx")
    print("saved:", out)
