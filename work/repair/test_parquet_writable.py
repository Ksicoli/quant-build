# -*- coding: utf-8 -*-
import os, time
p = r"G:\SJTU\2026-2027 Fall\group-projects\FinTech\chars_final_with_names.parquet"
st = os.stat(p)
print("size:", st.st_size, "| mtime:", time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(st.st_mtime)))
print("os.access W_OK:", os.access(p, os.W_OK))
try:
    fh = open(p, "r+b")   # 以读写句柄打开：成功即说明有写权限
    fh.seek(0, 2)
    print("open r+b: SUCCESS (write handle acquired, pos =", fh.tell(), ")")
    fh.close()
    print("closed WITHOUT writing any bytes -> file content untouched")
except PermissionError as e:
    print("open r+b FAILED:", e)
st2 = os.stat(p)
print("size unchanged:", st2.st_size == st.st_size)
# 再验证 pyarrow 能否正常读（为后续修改做准备）
import pyarrow.parquet as pq
pf = pq.ParquetFile(p)
print("pyarrow readable: rows =", pf.metadata.num_rows, "| cols =", pf.metadata.num_columns)
