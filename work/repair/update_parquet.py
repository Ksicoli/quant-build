# -*- coding: utf-8 -*-
"""parquet 修复更新脚本：备份 -> 原位更新 91 行 ret_exc_lead1m -> 校验。

用法：
  python update_parquet.py --records work/repair/records.csv --dry-run <temp_copy.parquet>
  python update_parquet.py --records work/repair/records.csv   (真实运行：先备份再更新)
"""
import argparse, hashlib, shutil, sys, time
from pathlib import Path
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

BASE = Path(r"G:\SJTU\2026-2027 Fall\group-projects\FinTech")
PQ_PATH = BASE / "chars_final_with_names.parquet"

def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(8 * 1024 * 1024)
            if not b: break
            h.update(b)
    return h.hexdigest()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--records", required=True)
    ap.add_argument("--dry-run", default=None, help="在副本上演练，不碰原文件")
    args = ap.parse_args()

    target = Path(args.dry_run) if args.dry_run else PQ_PATH
    is_dry = args.dry_run is not None
    print(f"[1/4] 读取 parquet: {target}")
    t0 = time.time()
    table = pq.read_table(target)
    print(f"      行数 {table.num_rows}，列数 {table.num_columns}，耗时 {time.time()-t0:.1f}s")

    schema = table.schema
    col_name = "ret_exc_lead1m"
    col_idx = schema.get_field_index(col_name)
    print(f"[2/4] 读取修复记录")
    rec = pd.read_csv(args.records)
    rec = rec[rec["status"] == "computed"]
    print(f"      待更新 {len(rec)} 条")

    permno_arr = table.column("permno").to_numpy()
    eom_arr = table.column("eom").to_numpy()
    col_arr = table.column(col_idx).to_numpy()
    eom_dtype = schema.field("eom").type
    print(f"      eom dtype: {eom_dtype} | ret_exc_lead1m dtype: {schema.field(col_idx).type}")

    updated, problems = 0, []
    for i, r in rec.iterrows():
        p = int(r["permno"])
        eom_ts = np.datetime64(pd.Timestamp(r["feature_eom"]).date())
        mask = (permno_arr == p) & (eom_arr == eom_ts)
        idx = np.flatnonzero(mask)
        if len(idx) != 1:
            problems.append(f"{r['ticker']}@{r['holding_month']}: 命中 {len(idx)} 行（应=1）")
            continue
        if not np.isnan(col_arr[idx[0]]):
            problems.append(f"{r['ticker']}@{r['holding_month']}: 原值非 NaN（={col_arr[idx[0]]}），跳过不改")
            continue
        col_arr[idx[0]] = float(r["stock_exret"])
        updated += 1
    print(f"      成功更新 {updated} 行；异常 {len(problems)} 条")
    for p in problems[:20]:
        print("      !!", p)

    print("[3/4] 写回")
    new_col = pa.array(col_arr, type=schema.field(col_idx).type)
    new_table = table.set_column(col_idx, col_name, new_col)

    if is_dry:
        out_path = Path(args.dry_run).with_suffix(".updated.parquet")
        pq.write_table(new_table, out_path, compression="zstd")
        print(f"      dry-run 输出: {out_path} ({out_path.stat().st_size/1e6:.1f} MB)")
    else:
        bak = BASE / "work" / "repair" / f"backup_chars_final_{time.strftime('%Y%m%d_%H%M%S')}.parquet"
        print(f"      备份原文件 -> {bak}")
        shutil.copy2(PQ_PATH, bak)
        assert sha256(bak) == sha256(PQ_PATH), "备份校验失败!"
        print(f"      备份校验 OK (SHA256 {sha256(bak)[:16]}...)")
        tmp = PQ_PATH.with_suffix(".parquet.tmp")
        pq.write_table(new_table, tmp, compression="zstd")
        tmp.replace(PQ_PATH)
        print(f"      已替换原文件: {PQ_PATH} ({PQ_PATH.stat().st_size/1e6:.1f} MB, SHA256 {sha256(PQ_PATH)[:16]}...)")

    print("[4/4] 回读校验")
    check = pq.read_table(out_path if is_dry else PQ_PATH)
    cperm = check.column("permno").to_numpy()
    ceom = check.column("eom").to_numpy()
    ccol = check.column(col_idx).to_numpy()
    ok = 0
    for i, r in rec.iterrows():
        p = int(r["permno"]); eom_ts = np.datetime64(pd.Timestamp(r["feature_eom"]).date())
        idx = np.flatnonzero((cperm == p) & (ceom == eom_ts))
        if len(idx) == 1 and abs(ccol[idx[0]] - float(r["stock_exret"])) < 1e-12:
            ok += 1
        else:
            print(f"      !! 回读不一致: {r['ticker']}@{r['holding_month']}")
    print(f"      回读一致 {ok}/{len(rec)}")
    print("DONE")

if __name__ == "__main__":
    main()
