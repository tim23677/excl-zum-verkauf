"""Compare cached values in release xlsx files with a fresh LibreOffice recalculation; count formula errors."""
import datetime as dt
import glob
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import openpyxl
from lo_recalc import recalc

d = sys.argv[1]; tmp = sys.argv[2]
tot_bad = 0; tot_err = 0
for f in sorted(glob.glob(os.path.join(d, "*.xlsx"))):
    a = openpyxl.load_workbook(f, data_only=True)
    rc = recalc(f, tmp)
    b = openpyxl.load_workbook(rc, data_only=True)
    bad = err = n = 0
    for ws in b:
        wa = a[ws.title]
        for row in ws.iter_rows():
            for c in row:
                v = c.value
                if isinstance(v, str) and (v.startswith("#") or v.startswith("Err:")): err += 1
                if v is None: continue
                n += 1
                u = wa[c.coordinate].value
                if isinstance(v, (int, float)) and isinstance(u, (int, float)):
                    if abs(v - u) > 0.005: bad += 1
                elif isinstance(v, (dt.datetime, dt.date)) and isinstance(u, (dt.datetime, dt.date)):
                    pass
                elif v != u and not (v in ("", None) and u in ("", None)):
                    bad += 1
    print(os.path.basename(f), "cells", n, "cache!=recalc", bad, "errors", err)
    tot_bad += bad; tot_err += err
print("TOTAL cache mismatches", tot_bad, "errors", tot_err)
