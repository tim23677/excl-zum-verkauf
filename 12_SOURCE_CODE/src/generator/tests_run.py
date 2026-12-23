"""Real test run for Business Control Pro V2.
Builds workbooks from datasets, recalculates them with LibreOffice (forced hard recalc), reads the computed values and compares
them with the independent pure-Python reference (reference.py). Writes machine-readable results (JSON).
Usage: python3 -I tests_run.py [--only substring] [--skip-large]
Nothing here is a static PASS message: every status derives from compared values."""
import argparse
import copy
import datetime as dt
import json
import os
import platform
import random
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

sys.modules.setdefault("tests_run", sys.modules[__name__])  # tests_v4 imports this module by name: share one RESULTS list

import openpyxl  # noqa: E402 - needs the path above
import reference_v4  # noqa: E402 - needs the path above
from lo_recalc import recalc  # noqa: E402 - needs the path above

import build as B  # noqa: E402 - needs the path above
import config as C  # noqa: E402 - needs the path above
import demo  # noqa: E402 - needs the path above
import reference  # noqa: E402 - needs the path above

D = dt.date
C.ensure_dirs()
TMP = C.BUILD_DIR / "tests_tmp"
TMP.mkdir(parents=True, exist_ok=True)
RATIO = ("_mar", "_safety", "_beroas", "_roas", "_irr", "_pi")
RESULTS = []


def tol(key):
    return 1e-6 if key.endswith(RATIO) else 0.005


def read_values(path, reg, keys):
    wb = openpyxl.load_workbook(path, data_only=True)
    out, errs = {}, 0
    for k in keys:
        sh, a1 = reg[k]
        v = wb[sh][a1].value
        if isinstance(v, dt.datetime):
            v = float((v.date() - dt.date(1899, 12, 30)).days)
        out[k] = v
    for ws in wb:
        for row in ws.iter_rows():
            for c in row:
                v = c.value
                if isinstance(v, str) and (v.startswith("#") or v.startswith("Err:")):
                    errs += 1
    return out, errs


def compare(exp, act, reg):
    mism, n = [], 0
    for k, e in exp.items():
        if k not in reg:
            continue
        n += 1
        a = act.get(k)
        if e is None:
            if isinstance(a, (int, float)) and not isinstance(a, bool):
                mism.append((k, e, a))
            continue
        if e == "":
            if a not in (None, ""):
                mism.append((k, e, a))
            continue
        if isinstance(e, str):
            if a != e:
                mism.append((k, e, a))
            continue
        if not isinstance(a, (int, float)) or isinstance(a, bool):
            mism.append((k, e, a))
        elif abs(a - e) > tol(k):
            mism.append((k, round(e, 6), round(a, 6)))
    return n, mism


def run_case(cid, title, tier, lang, mode, ds, today=None, timeout=900):
    t0 = time.time()
    src = TMP / f"{cid}.xlsx"
    rec = {"id": cid, "title": title, "tier": tier, "lang": lang, "mode": mode}
    try:
        b = B.build(str(src), tier, lang, mode, ds=ds)
        out = recalc(str(src), str(TMP / "recalc"), timeout=timeout)
        exp = reference.compute(ds, tier, today=today)
        exp.update(reference_v4.compute(ds, tier, today=today, base=exp))
        for k in list(b.out):
            if k.startswith('dash_') and k[5:] in exp:
                exp[k] = exp[k[5:]]
        keys = [k for k in exp if k in b.out]
        act, errs = read_values(out, b.out, keys)
        n, mism = compare(exp, act, b.out)
        rec.update(compared=n, mismatches=len(mism), formula_errors=errs, first_mismatches=mism[:8])
        rec["status"] = "PASS" if (not mism and errs == 0 and n > 0) else "FAIL"
    except Exception as ex:  # a crash is a failure, never hidden
        rec.update(status="ERROR", error=f"{type(ex).__name__}: {ex}"[:400])
    rec["seconds"] = round(time.time() - t0, 1)
    RESULTS.append(rec)
    print(cid, rec["status"], rec.get("compared"), rec.get("mismatches"), rec.get("formula_errors"), f'{rec["seconds"]}s', flush=True)
    return rec


# ------------------------------------------------------------------ dataset helpers
def base(tier, lang="de", mode="demo"):
    return demo.make(lang, tier, mode)


def new_inv(ds, num, d, net, cust=None, typ=None, rate=None, canc="", ref="", due=None):
    de = ds["currency"] == "EUR"
    ds["invoices"].append({"id": num, "type": typ or ("Rechnung" if de else "Invoice"), "date": d, "due": due, "cust": cust or ds["customers"][0]["name"],
                           "desc": "Test", "net": net, "rate": ds["rates"][-1] if rate is None else rate, "ref": ref, "canc": canc})


def new_pay(ds, pid, d, inv, amt, kind="pay"):
    de = ds["currency"] == "EUR"
    t = {"pay": "Zahlung" if de else "Payment", "ref": "Rückerstattung" if de else "Refund", "disc": "Skonto" if de else "Cash discount"}[kind]
    ds["payments"].append({"id": pid, "date": d, "inv": inv, "type": t, "amt": amt, "method": "", "bank": ""})


def shift_years(ds, k):
    def sh(d):
        if d is None:
            return None
        try:
            return d.replace(year=d.year + k)
        except ValueError:
            return d.replace(year=d.year + k, day=28)
    for key in ("income", "expense", "invoices", "payments", "moves", "projects", "items"):
        for r in ds.get(key, []):
            for f in ("date", "due", "paid", "start", "end"):
                if f in r and isinstance(r[f], dt.date):
                    r[f] = sh(r[f])
    if ds["year"] is not None:
        ds["year"] += k
    ds["asof"] = sh(ds["asof"])
    ds["open_date"] = sh(ds["open_date"])


def boundary(ds):
    """Rows exactly on period boundaries (1 Jan / 31 Dec of FY and PY) so that off-by-one date mutants cannot hide."""
    y = ds["year"]
    for yy in (y - 1, y):
        for d in (D(yy, 1, 1), D(yy, 12, 31)):
            ds["income"].append({"id": f"EB{yy}{d.month}", "date": d, "cat": ds["cat_inc"][0], "desc": "boundary", "net": 111.11, "rate": 0.19, "ref": "", "cust": ""})
            ds["expense"].append({"id": f"AB{yy}{d.month}", "date": d, "cat": ds["cat_exp"][0], "desc": "boundary", "net": 22.22, "rate": 0.19, "ref": "", "supp": ds["suppliers"][0]["name"] if ds["suppliers"] else "", "due": None, "paid": d})
            if ds["invoices"] is not None and ds["customers"]:
                num = f"RE-B{yy}{d.month}"
                new_inv(ds, num, d, 333.33)
                new_pay(ds, f"ZB{yy}{d.month}", d, num, 396.66)


# ------------------------------------------------------------------ test groups
def group_demo(only):
    for tier in ("lite", "basic", "pro", "ultimate"):
        for lang in ("de", "en"):
            cid = f"T01_{tier}_{lang}_demo"
            if only and only not in cid:
                continue
            ds = base("basic" if tier == "lite" else tier, lang)
            run_case(cid, f"Demo workbook vs reference ({tier}/{lang})", "basic" if tier == "lite" else tier, lang, "demo", ds)


def group_scen(only):
    S = []

    def add(cid, title, tier, fn, lang="de", mode="demo", today=None):
        S.append((cid, title, tier, fn, lang, mode, today))

    def s_dup(ds):
        new_inv(ds, ds["invoices"][0]["id"], D(2026, 4, 1), 7777.0)          # duplicate number: only first counts
    add("S02_duplicate_invoice_number", "Duplicate invoice number counted once", "pro", s_dup)

    def s_partial(ds):
        new_inv(ds, "RE-TEST-1", D(2026, 2, 1), 1000.0)
        for i, a in enumerate((300.0, 450.0, 200.0)):
            new_pay(ds, f"ZT{i}", D(2026, 2, 10 + i * 5), "RE-TEST-1", a)
    add("S03_partial_payments", "Three partial payments, remaining open", "pro", s_partial)

    def s_over(ds):
        new_inv(ds, "RE-TEST-2", D(2026, 3, 1), 500.0)
        new_pay(ds, "ZT9", D(2026, 3, 9), "RE-TEST-2", 1000.0)
    add("S04_overpayment", "Overpayment shown separately", "pro", s_over)

    def s_refund(ds):
        new_inv(ds, "RE-TEST-3", D(2026, 3, 2), 400.0)
        new_pay(ds, "ZT8", D(2026, 3, 9), "RE-TEST-3", 476.0)
        new_pay(ds, "ZT7", D(2026, 3, 20), "RE-TEST-3", 100.0, "ref")
    add("S05_refund_after_payment", "Refund after full payment reopens balance", "pro", s_refund)

    def s_cn(ds):
        new_inv(ds, "GS-TEST-1", D(2026, 4, 2), 300.0, typ="Gutschrift")
    add("S06_credit_note_unrefunded", "Credit note without refund -> credit balance", "pro", s_cn)

    def s_disc(ds):
        new_inv(ds, "RE-TEST-4", D(2026, 5, 2), 1000.0)
        new_pay(ds, "ZT5", D(2026, 5, 9), "RE-TEST-4", 700.0)
        new_pay(ds, "ZT6", D(2026, 5, 9), "RE-TEST-4", 20.0, "disc")
    add("S07_skonto_partial", "Cash discount on partial payment", "pro", s_disc)

    def s_after(ds):
        new_inv(ds, "RE-TEST-5", D(2026, 9, 1), 900.0)
        new_pay(ds, "ZT4", D(2026, 10, 5), "RE-TEST-5", 1071.0)         # payment after as-of date
        new_inv(ds, "RE-TEST-6", D(2026, 11, 5), 100.0)                  # invoice after as-of date
    add("S08_after_asof", "Payment and invoice after the as-of date", "pro", s_after)

    def s_leap(ds):
        shift_years(ds, 2)
        ds["asof"] = D(2028, 2, 29)
        ds["income"].append({"id": "ELEAP1", "date": D(2028, 2, 29), "cat": ds["cat_inc"][0], "desc": "leap", "net": 123.45, "rate": 0.19, "ref": "", "cust": ""})
        ds["income"].append({"id": "ELEAP2", "date": D(2028, 3, 1), "cat": ds["cat_inc"][0], "desc": "leap2", "net": 50.0, "rate": 0.19, "ref": "", "cust": ""})
    add("S09_leap_year", "Leap year 2028, as-of 29 Feb", "ultimate", s_leap)

    def s_before(ds):
        ds["asof"] = D(2025, 12, 31)
    add("S10_asof_before_fy", "As-of date before fiscal year start", "ultimate", s_before)

    def s_after_fy(ds):
        ds["asof"] = D(2027, 3, 15)
    add("S11_asof_after_fy", "As-of date after fiscal year end", "ultimate", s_after_fy)

    def s_zero(ds):
        ds["income"] = []
        ds["invoices"], ds["payments"] = [], []
    add("S12_zero_income", "No income -> margins 'not defined', no division errors", "ultimate", s_zero)

    def s_neg(ds):
        ds["income"].append({"id": "ENEG", "date": D(2026, 6, 6), "cat": ds["cat_inc"][0], "desc": "negative", "net": -100.0, "rate": 0.19, "ref": "", "cust": ""})
    add("S13_negative_income", "Negative income row", "pro", s_neg)

    def s_unb(ds):
        ds["budget"] = [r for r in ds["budget"] if r["cat"] != ds["cat_exp"][3]]
    add("S14_unbudgeted_category", "Category without budget -> unassigned area", "pro", s_unb)

    def s_cm(ds):
        ds["ult"]["be_var"] = ds["ult"]["be_price"] + 1.0
    add("S15_negative_contribution", "Break-even with contribution margin <= 0", "ultimate", s_cm)

    def s_mid(ds):
        ds["asof"] = D(2026, 3, 17)
    add("S16_mid_month_asof", "As-of mid-month (17 Mar)", "ultimate", s_mid)

    def s_old(ds):
        new_inv(ds, "RE-TEST-7", D(2026, 1, 5), 800.0)
    add("S17_overdue_90plus", "Old unpaid invoice lands in 91+ bucket", "pro", s_old)

    def s_blank(ds):
        ds["asof"] = D(2026, 6, 30)
    add("S18_blank_ultimate_de", "Blank workbook, all zero", "ultimate", s_blank, mode="blank")
    add("S19_blank_pro_en", "Blank workbook EN", "pro", s_blank, lang="en", mode="blank")

    def s_canc_paid(ds):
        new_inv(ds, "RE-TEST-8", D(2026, 2, 2), 600.0, canc="Ja")
        new_pay(ds, "ZT3", D(2026, 2, 12), "RE-TEST-8", 714.0)
    add("S20_cancelled_but_paid", "Cancelled invoice that has a payment", "pro", s_canc_paid)

    def s_due(ds):
        new_inv(ds, "RE-TEST-9", D(2026, 5, 1), 700.0, due=D(2026, 9, 29))
        new_inv(ds, "RE-TEST-10", D(2026, 5, 1), 700.0, due=D(2026, 10, 15))
    add("S21_explicit_due_dates", "Explicit due dates around the as-of date", "pro", s_due)

    add("S22_period_boundaries", "Rows exactly on 1 Jan / 31 Dec of FY and PY", "pro", boundary)

    for cid, title, tier, fn, lang, mode, _today in S:
        if only and only not in cid:
            continue
        ds = base(tier, lang, mode if mode == "demo" else "blank")
        if mode == "blank":
            ds["asof"] = D(2026, 6, 30)
        fn(ds)
        run_case(cid, title, tier, lang, mode, ds)


def group_large(only):
    cid = "S30_volume_10000_rows"
    if only and only not in cid:
        return
    ds = base("pro", "de")
    rnd = random.Random(99)
    for i in range(10000):
        d = D(2026, 1, 1) + dt.timedelta(days=rnd.randint(0, 270))
        ds["income"].append({"id": f"EV{i:05d}", "date": d, "cat": rnd.choice(ds["cat_inc"]), "desc": "vol", "net": round(rnd.uniform(5, 900), 2), "rate": rnd.choice(ds["rates"]), "ref": "", "cust": ""})
        e = D(2026, 1, 1) + dt.timedelta(days=rnd.randint(0, 270))
        ds["expense"].append({"id": f"AV{i:05d}", "date": e, "cat": rnd.choice(ds["cat_exp"]), "desc": "vol", "net": round(rnd.uniform(5, 700), 2), "rate": rnd.choice(ds["rates"]),
                              "ref": "", "supp": ds["suppliers"][i % len(ds["suppliers"])]["name"], "due": None, "paid": e + dt.timedelta(days=rnd.randint(0, 40)) if rnd.random() > .2 else None})
    for i in range(3000):
        d = D(2026, 1, 1) + dt.timedelta(days=rnd.randint(0, 260))
        num = f"RE-V{i:05d}"
        net = round(rnd.uniform(50, 5000), 2)
        new_inv(ds, num, d, net, cust=rnd.choice(ds["customers"])["name"])
        if rnd.random() > .3:
            new_pay(ds, f"ZV{i:05d}", d + dt.timedelta(days=rnd.randint(3, 40)), num, round(net * 1.19, 2))
    for r in ds["payments"]:
        if r["date"] > ds["asof"]:
            pass
    run_case(cid, "10,000 income + 10,000 expense rows, 3,000 invoices", "pro", "de", "demo", ds, timeout=1800)


def group_dq(only):
    cases = []
    ds0 = base("basic", "de")
    clean = copy.deepcopy(ds0)
    cases.append(("D00_clean_demo_dq_zero", "Clean demo has dq_total == 0", clean, lambda d: None, True))

    def unk(d):
        d["income"][0]["cat"] = "Unbekannte Kategorie XYZ"
    def dup(d):
        d["income"][1]["id"] = d["income"][0]["id"]
    def nodate(d):
        d["expense"][0]["date"] = None
    def text_amt(d):
        d["expense"][1]["net"] = "abc"
    def negrate(d):
        d["income"][2]["rate"] = 0.123
    for cid, t, fn in (("D01_unknown_category", "Unknown category detected", unk), ("D02_duplicate_id", "Duplicate ID detected", dup),
                       ("D03_missing_date", "Missing date detected", nodate), ("D04_text_amount", "Text in amount detected", text_amt),
                       ("D05_unlisted_tax_rate", "Tax rate not in list detected", negrate)):
        cases.append((cid, t, copy.deepcopy(ds0), fn, False))
    for cid, title, ds, fn, expect_zero in cases:
        if only and only not in cid:
            continue
        fn(ds)
        t0 = time.time()
        rec = {"id": cid, "title": title, "tier": "basic", "lang": "de", "mode": "demo"}
        try:
            src = TMP / f"{cid}.xlsx"
            b = B.build(str(src), "basic", "de", "demo", ds=ds)
            out = recalc(str(src), str(TMP / "recalc"))
            act, errs = read_values(out, b.out, ["dq_total"])
            v = act["dq_total"]
            ok = (v == 0) if expect_zero else (isinstance(v, (int, float)) and v > 0)
            rec.update(dq_total=v, formula_errors=errs, status="PASS" if ok and errs == 0 else "FAIL")
        except Exception as ex:
            rec.update(status="ERROR", error=f"{type(ex).__name__}: {ex}"[:300])
        rec["seconds"] = round(time.time() - t0, 1)
        RESULTS.append(rec)
        print(cid, rec["status"], rec.get("dq_total"), flush=True)


def group_mutation(only):
    """Mutate single formula cells of the Professional DE demo file, recalc, and check that the reference comparison notices."""
    if only and only not in "M":
        return
    ds = base("pro", "de")
    boundary(ds)
    src = TMP / "mut_base.xlsx"
    b = B.build(str(src), "pro", "de", "demo", ds=ds)
    exp = reference.compute(ds, "pro")
    pick = ["fy_rev_sum", "rec_open", "rec_overdue", "pab_open", "liq_net", "taxbal_fy", "bud_unbudgeted_fy", "yc_rev_fy", "m3_cash", "fy_cin_sum"]
    pick = [k for k in pick if k in b.out and k in exp]
    wb0 = openpyxl.load_workbook(str(src))
    muts = []
    for k in pick:
        sh, a1 = b.out[k]
        f = wb0[sh][a1].value
        if isinstance(f, str) and f.startswith("="):
            if "<=" in f:
                m = f.replace("<=", "<", 1)
            elif "+" in f:
                m = f.replace("+", "-", 1)
            else:
                m = f + "+1"
            if m != f:
                muts.append((k, sh, a1, f, m))
    killed = 0
    detail = []
    t0 = time.time()
    for n, (k, sh, a1, _f, m) in enumerate(muts):
        wb = openpyxl.load_workbook(str(src))
        wb[sh][a1].value = m
        mp = TMP / f"mut_{n}.xlsx"
        wb.save(str(mp))
        out = recalc(str(mp), str(TMP / "recalc"))
        act, _ = read_values(out, b.out, [k])
        nn, mism = compare({k: exp[k]}, act, b.out)
        dead = bool(mism)
        killed += dead
        detail.append({"key": k, "cell": f"{sh}!{a1}", "killed": dead})
        print("mut", k, "killed" if dead else "SURVIVED", flush=True)
    status = "PASS" if muts and killed == len(muts) else "FAIL"
    RESULTS.append({"id": "M01_mutation_pro_de", "title": "Mutation test: altered formulas are detected by the reference comparison", "tier": "pro", "lang": "de", "mode": "demo",
                    "mutants": len(muts), "killed": killed, "detail": detail, "status": status, "seconds": round(time.time() - t0, 1)})


def group_static(only):
    """Structure, parity, protection and error scan on the 16 release variants built from the current source."""
    if only and only not in "P":
        return
    t0 = time.time()
    res = {"id": "P01_structure_parity_protection", "title": "DE/EN parity, protection settings, formula errors in all 16 variants", "status": "PASS", "findings": []}
    regs, sheets, errs_total = {}, {}, 0
    for tier in ("lite", "basic", "pro", "ultimate"):
        for lang in ("de", "en"):
            for mode in ("demo", "blank"):
                name = f"{tier}_{lang}_{mode}"
                p = TMP / f"var_{name}.xlsx"
                ds = demo.make(lang, "basic" if tier == "lite" else tier, mode)
                b = B.build(str(p), "basic" if tier == "lite" else tier, lang, mode, ds=ds)
                regs[name] = set(b.out)
                out = recalc(str(p), str(TMP / "recalc"))
                wb = openpyxl.load_workbook(out, data_only=True)
                sheets[name] = len(wb.sheetnames)
                e = sum(1 for ws in wb for row in ws.iter_rows() for c in row if isinstance(c.value, str) and (c.value.startswith("#") or c.value.startswith("Err:")))
                errs_total += e
                if e:
                    res["findings"].append(f"{name}: {e} formula errors")
                if lang == "en" and mode == "blank":     # no German characters in the English blank product
                    ger = [(ws.title, c.coordinate) for ws in wb for row in ws.iter_rows() for c in row if isinstance(c.value, str) and re.search(r"[äöüÄÖÜß]", c.value)]
                    if ger:
                        res["findings"].append(f"{name}: German characters in {len(ger)} cells, e.g. {ger[:3]}")
                # protection (original file, not LibreOffice copy)
                wo = openpyxl.load_workbook(str(p))
                for ws in wo:
                    pr = ws.protection
                    if pr.sheet and pr.password:
                        res["findings"].append(f"{name}:{ws.title} has a password hash")
    for tier in ("lite", "basic", "pro", "ultimate"):
        for mode in ("demo", "blank"):
            a, b_ = f"{tier}_de_{mode}", f"{tier}_en_{mode}"
            if regs[a] != regs[b_]:
                res["findings"].append(f"parity: result keys differ {a} vs {b_}: {sorted(regs[a] ^ regs[b_])[:5]}")
            if sheets[a] != sheets[b_]:
                res["findings"].append(f"parity: sheet count differs {a} {sheets[a]} vs {sheets[b_]}")
    res.update(formula_errors_total=errs_total, sheet_counts=sheets, seconds=round(time.time() - t0, 1))
    if res["findings"]:
        res["status"] = "FAIL"
    RESULTS.append(res)
    print("P01", res["status"], res["findings"][:5], flush=True)


def env():
    try:
        lo = subprocess.run(["soffice", "--version"], capture_output=True, text=True, timeout=60).stdout.strip()
    except Exception:
        lo = "unknown"
    import xlsxwriter
    return {"python": platform.python_version(), "os": platform.platform(), "xlsxwriter": xlsxwriter.__version__, "openpyxl": openpyxl.__version__,
            "libreoffice": lo, "excel": "NOT AVAILABLE - Excel compatibility not tested"}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    ap.add_argument("--skip-large", action="store_true")
    ap.add_argument("--load", action="store_true", help="run the 1k/10k/25k/50k bank-row load tests (about 30 minutes)")
    ap.add_argument("--out", default=str(C.REPORT_DIR / "test_results.json"))
    a = ap.parse_args()
    group_demo(a.only)
    group_scen(a.only)
    import tests_v4
    tests_v4.group_v4(a.only)
    tests_v4.group_industries(a.only)
    tests_v4.group_texts(a.only)
    tests_v4.group_mut_v4(a.only)
    if a.load:
        tests_v4.group_load_v4(a.only)
    group_dq(a.only)
    group_mutation(a.only)
    group_static(a.only)
    if not a.skip_large:
        group_large(a.only)
    summary = {"pass": sum(r["status"] == "PASS" for r in RESULTS), "fail": sum(r["status"] == "FAIL" for r in RESULTS), "error": sum(r["status"] == "ERROR" for r in RESULTS)}
    doc = {"product": C.PRODUCT, "version": C.VERSION, "run_utc": dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), "environment": env(), "summary": summary, "results": RESULTS}
    with open(a.out, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1, default=str)
    print("SUMMARY", summary)
