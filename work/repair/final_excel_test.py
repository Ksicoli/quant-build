# -*- coding: utf-8 -*-
import time
import win32com.client as w

e = w.DispatchEx("Excel.Application")
e.Visible = False
e.DisplayAlerts = False
e.Workbooks.Add()
time.sleep(25)
rf = e.RegisteredFunctions
n = rf.GetLength(0) if rf is not None else 0
print("registered after 25s:", n)
ths = [str(rf[i, 0]) for i in range(n) if rf[i, 0] and "THS" in str(rf[i, 0]).upper()]
print("THS:", ths[:30])
print("--- custom commandbars ---")
try:
    found = False
    for b in e.CommandBars:
        if not b.BuiltIn:
            print("bar:", b.Name, "| type:", b.Type)
            found = True
    if not found:
        print("(no custom commandbars)")
except Exception as ex:
    print("cb err:", ex)
# 试一个 THS 公式
try:
    e.Range("A1").Formula = '=THS_HQ("AAPL.O","最新价")'
    e.Calculate()
    time.sleep(5)
    print("A1 formula result:", repr(e.Range("A1").Value))
except Exception as ex:
    print("formula err:", ex)
e.Quit()
print("DONE")
