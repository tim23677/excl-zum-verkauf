#!/usr/bin/env python3
"""Workbooks that check themselves in Microsoft Excel (desktop, web or any service that uses the Excel engine).

Every formula cell is compared with the result of LibreOffice, and every key figure with the independent Python reference.
All stored results are removed, so the figures on the last sheet "XL_Check" can only come from the program that opens the file:

    B1 formula cells compared   B2 cells that differ or show an error   B3 key figures compared   B4 key figures that differ
    B5 verdict: "PASS" or "FAIL"; columns A-F from row 8: one line per sheet; columns H-L: key figures

Usage: python3 excel_check.py OUT_DIR [--list] [--only text,text]       default: the cases in SELECTED
The result of the calculation in LibreOffice is printed as a control; it must be PASS as well.
"""
import argparse
import datetime as dt
import re
import sys
import tempfile
import zipfile
from pathlib import Path

GEN = Path(__file__).resolve().parent.parent / "generator"
sys.path[:0] = [str(GEN), str(GEN.parent)]
import excel_rules  # noqa: E402
import openpyxl  # noqa: E402 - needs the path above
import reference_v4  # noqa: E402
import tests_run as T  # noqa: E402
import tests_v4  # noqa: E402
from lo_recalc import recalc  # noqa: E402
from release_build import to_cache  # noqa: E402
from xlsxwriter.utility import xl_col_to_name  # noqa: E402

import build as B  # noqa: E402
import demo  # noqa: E402
import reference  # noqa: E402

EMPTY = "\u2205"            # expected result "" (an empty text)
TOLERANCE = "1E-7"          # relative, with an absolute part of the same size


def collect():
    """All cases of the scenario suite without running them: {id: (title, tier, lang, mode, dataset, today)}"""
    cases = {}

    def note(cid, title, tier, lang, mode, ds, today=None, timeout=0):
        cases[cid] = (title, tier, lang, mode, ds, today)
        return {"status": "PASS"}
    real, T.run_case = T.run_case, note
    try:
        T.group_demo("")
        T.group_scen("")
        T.group_dq("")
        tests_v4.group_v4("")
    finally:
        T.run_case = real
    for tier in ("lite", "basic", "pro", "ultimate"):
        for lang in ("de", "en"):
            for mode in ("demo", "blank"):
                cases[f"RELEASE-{tier}-{lang}-{mode}"] = ("release workbook", tier, lang, mode, demo.make(lang, tier, mode), None)
    return cases


def expected_values(ds, tier, today, out):
    exp = reference.compute(ds, tier, today=today)
    exp.update(reference_v4.compute(ds, tier, today=today, base=exp))
    for k in out:
        if k.startswith("dash_") and k[5:] in exp:
            exp[k] = exp[k[5:]]
    return {k: v for k, v in exp.items() if k in out and v is not None}


def add_checks(b, cells, figures):
    """Adds one sheet with expected values per checked sheet and the summary."""
    wb, by_sheet = b.wb, {}
    for (sheet, a1), v in cells.items():
        by_sheet.setdefault(sheet, {})[a1] = v
    summary = []
    for no, (sheet, values) in enumerate(by_sheet.items(), 1):
        ws = wb.add_worksheet(f"E{no}")
        ws.hide()
        rows = cols = 0
        for a1, v in values.items():
            ws.write(a1, EMPTY if v == "" else v)
            letters, row = re.fullmatch(r"([A-Z]+)(\d+)", a1).groups()
            col = 0
            for ch in letters:
                col = col * 26 + ord(ch) - 64
            rows, cols = max(rows, int(row)), max(cols, col)
        area = f"$A$1:${xl_col_to_name(cols - 1)}${rows}"
        s, e = f"'{sheet}'!{area}", f"E{no}!{area}"
        bad = (f'IFERROR(IF({e}="{EMPTY}",IF({s}="",0,1),IF(ISNUMBER({e}),IF(ISNUMBER({s}),IF(ABS({s}-{e})>{TOLERANCE}*(1+ABS({e})),1,0),1),IF(EXACT({s},{e}),0,1))),1)')
        summary.append((sheet, f"SUM(IF(ISBLANK({e}),0,1))", f'SUM(IF(ISBLANK({e}),0,{bad}))', f"SUM(IF(ISERROR({s}),1,0))",
                        f'MIN(IF(ISBLANK({e}),1E9,IF({bad}=1,ROW({s})*1000+COLUMN({s}),1E9)))'))
    ws = wb.add_worksheet("XL_Check")
    n, m = 8 + len(summary), 8 + len(figures)
    for r, (lab, f) in enumerate([("formula cells", f"=SUM(B8:B{n})"), ("cells differ", f"=SUM(C8:C{n})"), ("key figures", f"=COUNTA(H8:H{m})"), ("key figures differ", f"=SUM(K8:K{m})"),
                                  ("verdict", f'=IF(AND(B1={len(cells)},B2=0,SUM(D8:D{n})=0,B3={len(figures)},B4=0),"PASS","FAIL")')]):
        ws.write(r, 0, lab)
        ws.write_formula(r, 1, f)
    ws.write_row(6, 0, ["sheet", "compared", "differ", "error values", "first (row*1000+column)"])
    for i, (sheet, *formulas) in enumerate(summary):
        ws.write(7 + i, 0, sheet)
        for j, f in enumerate(formulas):
            ws.write_array_formula(7 + i, 1 + j, 7 + i, 1 + j, "{=" + f + "}")
    ws.write_row(6, 7, ["figure", "Python", "workbook", "differs"])
    for i, (key, want) in enumerate(figures.items()):
        sheet, a1 = b.out[key]
        r = 8 + i
        ws.write(r - 1, 7, key)
        ws.write(r - 1, 8, EMPTY if want == "" else want)
        ws.write_formula(r - 1, 9, f"='{sheet}'!{a1}")
        ws.write_formula(r - 1, 10, f'=IFERROR(IF(I{r}="{EMPTY}",IF(J{r}="",0,1),IF(ISNUMBER(I{r}),IF(ISNUMBER(J{r}),IF(ABS(I{r}-J{r})>{T.tol(key)},1,0),1),IF(EXACT(I{r},J{r}),0,1))),1)')


def strip_results(path):
    """Removes every stored formula result from a workbook."""
    with zipfile.ZipFile(path) as z:
        parts = [(i, z.read(i.filename)) for i in z.infolist()]

    def bare(m):
        return "<c " + re.sub(r'\s?t="[^"]*"', "", m[1]) + ">" + m[2] + "</c>"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for info, data in parts:
            if info.filename.startswith("xl/worksheets/sheet"):
                xml = re.sub(r"<c ([^>]*?)>(<f[^>]*>[^<]*</f>)<v>[^<]*</v></c>", bare, data.decode("utf-8"))
                if "</f><v>" in xml:
                    raise ValueError(f"stored result left in {info.filename}")
                data = xml.encode("utf-8")
            z.writestr(info.filename, data)


def make(cid, case, folder):
    title, tier, lang, mode, ds, today = case
    path = Path(folder) / f"{re.sub(r'[^A-Za-z0-9_-]+', '_', cid)}.xlsx"
    with tempfile.TemporaryDirectory() as tmp:
        first = B.build(str(Path(tmp) / "a.xlsx"), tier, lang, mode, ds=ds)
        done = openpyxl.load_workbook(recalc(str(Path(tmp) / "a.xlsx"), str(Path(tmp) / "rc")), data_only=True)
        cells = {}
        for sheet, a1 in first.fc:
            v = done[sheet][a1].value
            if isinstance(v, str) and v.startswith(("#", "Err:")):
                raise ValueError(f"{cid}: LibreOffice shows {v} in {sheet}!{a1}")
            if "FIXED(" in first.fmap[(sheet, a1)]:      # letters: the separators follow the regional settings of the computer
                continue
            v = to_cache(v)
            cells[(sheet, a1)] = "" if v is None else v
        figures = {k: (v - dt.date(1899, 12, 30)).days if isinstance(v, dt.date) else v for k, v in expected_values(ds, tier, today, first.out).items()}
        B.build(str(path), tier, lang, mode, ds=ds, finish=lambda b: add_checks(b, cells, figures))
        strip_results(path)
        if broken := excel_rules.problems(path):
            raise ValueError(f"{cid}: {broken}")
        ws = openpyxl.load_workbook(recalc(str(path), str(Path(tmp) / "rc2")), data_only=True)["XL_Check"]
        return path, [ws.cell(r, 2).value for r in range(1, 6)]


SELECTED = [f"RELEASE-{t}-{lg}-{m}" for t in ("lite", "basic", "pro", "ultimate") for lg in ("de", "en") for m in ("demo", "blank")]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out", nargs="?")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--only")
    a = ap.parse_args()
    cases = collect()
    if a.list:
        print(*(f"{k}: {v[1]} {v[2]} {v[0]}" for k, v in cases.items()), sep="\n")
        return 0
    wanted = [k for k in cases if any(x in k for x in a.only.split(","))] if a.only else SELECTED
    Path(a.out).mkdir(parents=True, exist_ok=True)
    import product
    print("generator", product.generator_hash(), "-> field \"generator\" of excel_engine_results.json")
    failed = 0
    for cid in wanted:
        path, result = make(cid, cases[cid], a.out)
        failed += result[4] != "PASS"
        print(path.name, "LibreOffice:", *result, flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
