"""Build all 16 variants (tier x lang x mode) into BUILD_DIR/xlsx and recalc each with LibreOffice; print formula-error counts."""
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config as C

C.ensure_dirs()
HERE = os.path.dirname(os.path.abspath(__file__))
res = []
for tier in ("lite", "basic", "pro", "ultimate"):
    for lang in ("de", "en"):
        for mode in ("demo", "blank"):
            out = os.path.join(C.XLSX_DIR, f"bcp_{tier}_{lang}_{mode}.xlsx")
            r = subprocess.run([sys.executable, "-I", os.path.join(HERE, "build.py"), "--tier", tier, "--lang", lang, "--mode", mode, "--out", out], capture_output=True, text=True)
            res.append((tier, lang, mode, r.returncode, (r.stderr or r.stdout).strip().splitlines()[-1:] ))
for x in res: print(x)
