# -*- coding: utf-8 -*-
import win32com.client as win32

excel = win32.DispatchEx("Excel.Application")
excel.Visible = False
excel.DisplayAlerts = False
try:
    print("Excel version:", excel.Version)
    print("--- COMAddIns ---")
    try:
        for c in excel.COMAddIns:
            print("COMAddIn:", c.ProgId, "|", c.Description, "| Connect:", c.Connect)
    except Exception as e:
        print("COMAddIns err:", e)
    print("--- AddIns ---")
    try:
        for a in excel.AddIns:
            print("AddIn:", a.Name, "| Installed:", a.Installed)
    except Exception as e:
        print("AddIns err:", e)
    print("--- RegisteredFunctions ---")
    try:
        rf = excel.RegisteredFunctions
        n = rf.GetLength(0) if rf is not None else 0
        print("total registered:", n)
        ths = []
        for i in range(n):
            name = rf[i, 0]
            if name and str(name).upper().startswith("THS"):
                ths.append(str(name))
        print("THS* functions:", len(ths))
        for t in ths[:300]:
            print(" ", t)
    except Exception as e:
        print("RegisteredFunctions err:", e)
finally:
    try:
        excel.Quit()
    except Exception:
        pass
print("DONE")
