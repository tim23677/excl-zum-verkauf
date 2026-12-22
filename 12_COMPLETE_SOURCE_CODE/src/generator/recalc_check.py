"""Recalculate every built workbook with LibreOffice (forced recalc) and count formula errors per file."""
import glob
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config as C

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import openpyxl
from lo_recalc import recalc

tot = 0
for f in sorted(glob.glob(str(C.XLSX_DIR / "*.xlsx"))):
    out = recalc(f, str(C.RECALC_DIR))
    wb = openpyxl.load_workbook(out, data_only=True)
    n = 0
    for ws in wb:
        for row in ws.iter_rows():
            for c in row:
                v = c.value
                if isinstance(v, str) and (v.startswith("#") or v.startswith("Err:")):
                    n += 1
                    if n <= 3: print("  ", os.path.basename(f), ws.title, c.coordinate, v)
    tot += n
    print(os.path.basename(f), "sheets", len(wb.sheetnames), "errors", n)
print("TOTAL errors", tot)
