"""Compare the cached values of all release workbooks with a fresh LibreOffice recalculation and count formula errors.

Usage: python3 verify_release.py XLSX_DIR TEMP_DIR      exit code 1 if a value differs or a formula shows an error
"""
import datetime as dt
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Lock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import openpyxl  # noqa: E402 - needs the path above
from lo_recalc import recalc  # noqa: E402

import build as B  # noqa: E402
import config as C  # noqa: E402
import demo  # noqa: E402

DATES = (dt.datetime, dt.date)
BUILDING = Lock()


def same(fresh, cached):
    if isinstance(fresh, (int, float)) and isinstance(cached, (int, float)):
        return abs(fresh - cached) <= 0.005
    if isinstance(fresh, DATES) and isinstance(cached, DATES):
        return str(fresh)[:10] == str(cached)[:10]
    return fresh == cached or (fresh in ("", None) and cached in ("", None))


def check(args):
    path, tmp = args
    work = Path(tmp) / path.stem
    work.mkdir(parents=True, exist_ok=True)
    cached = openpyxl.load_workbook(path, data_only=True)
    fresh = openpyxl.load_workbook(recalc(str(path), str(work)), data_only=True)
    cells = errors = 0
    diffs = []
    skip = ()
    if path.stem.endswith("_blank"):
        # empty workbooks depend on today's date: errors are searched in the file itself, values are compared on the release day
        errors += sum(isinstance(c.value, str) and c.value.startswith(("#", "Err:")) for ws in fresh for row in ws.iter_rows() for c in row)
        _, tier, lang, _ = path.stem.split("_")
        source = work / "source"                    # LibreOffice cannot write its result over the file it reads
        source.mkdir(exist_ok=True)
        twin, ds = source / "twin.xlsx", demo.make(lang, tier, "blank")
        ds["asof"] = C.RELEASED.date()
        with BUILDING:
            b = B.build(str(twin), tier, lang, "blank", ds=ds)
        fresh, skip = openpyxl.load_workbook(recalc(str(twin), str(work)), data_only=True), (b.sname("set"), "B8")
    for ws in fresh:
        old = cached[ws.title]
        for row in ws.iter_rows():
            for c in row:
                if c.value is None or (ws.title, c.coordinate) == skip:
                    continue
                cells += 1
                if isinstance(c.value, str) and c.value.startswith(("#", "Err:")):
                    errors += 1
                if not same(c.value, old[c.coordinate].value):
                    diffs.append(f"{ws.title}!{c.coordinate}: {old[c.coordinate].value!r} / {c.value!r}")
    print(path.name, "cells", cells, "cache!=recalc", len(diffs), "errors", errors, *diffs[:3], flush=True)
    return cells, len(diffs), errors


def main(folder, tmp):
    files = sorted(Path(folder).glob("*.xlsx"))
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(check, [(f, tmp) for f in files]))
    cells, diffs, errors = (sum(x) for x in zip(*results, strict=True))
    print(f"TOTAL {len(files)} workbooks, {cells} cells, cache mismatches {diffs}, errors {errors}")
    return 1 if diffs or errors or not files else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
