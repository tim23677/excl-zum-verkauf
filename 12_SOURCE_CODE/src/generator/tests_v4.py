"""V4 scenario tests (Professional / Ultimate modules and as-of-date variants).
Each case builds a workbook, recalculates it with LibreOffice and compares every registered output with the independent reference.
No Excel is available: LibreOffice results are NOT an Excel test."""
import datetime as dt
import random

import demo_v4
import tests_run as T

D = dt.date
TY = {"de": ("Einnahme", "Ausgabe"), "en": ("Income", "Expense")}


def _case(cid, title, tier, lang, fn, only, today=None):
    if only and only not in cid:
        return
    ds = T.base(tier, lang)
    fn(ds)
    T.run_case(cid, title, tier, lang, "demo", ds, today=today)


def group_v4(only=""):
    C = []

    def add(cid, title, fn, tiers=("pro",), langs=("de",)):
        for tier in tiers:
            for lang in langs:
                C.append((f"{cid}_{tier}_{lang}", title, tier, lang, fn))

    # ---------------------------------------------------------------- bank import
    def fmt(k):
        return lambda ds: demo_v4.use_bank_format(ds, k)
    add("V01_bank_iso", "Bank import ISO dates, decimal point", fmt("iso"), ("pro", "ultimate"), ("de", "en"))
    add("V02_bank_us", "Bank import US dates, decimal point", fmt("us"), ("pro", "ultimate"), ("de", "en"))

    def empty(ds):
        ds["v4"]["bank"] = []
    add("V03_bank_empty", "Empty bank import", empty, ("pro",), ("de", "en"))

    def inj(ds):
        rows = []
        for i, (t, p) in enumerate([("+49 Anruf", "x"), ("-Storno", "y"), ("@mention", "z"), ("\tTab", "t"), ("ok", "=1+1"), ("ok2", "+x"), ("normal", "text")]):
            rows.append({"draw": f"{10 + i}.03.2026", "araw": f"-{i + 1},00", "txt": t, "pur": p})
        ds["v4"]["bank"] = rows
    add("V04_bank_formula_chars", "Booking text starting with = + - @ or control character", inj, ("pro",), ("de", "en"))

    def amounts(ds):
        cases = ["  1 234,50  ", "€ 12,00", "+5,00", "5,00-", ",50", "5,", "1,2,3", "1.2.3", "0,00", "-0,00", "12 EUR", "1.000.000,99", "-", "", "9999999,99", "7,555"]
        ds["v4"]["bank"] = [{"draw": "01.04.2026", "araw": a.replace(" ", "\u00a0") if i % 2 else a, "txt": f"Betrag {i}", "pur": ""} for i, a in enumerate(cases)]
    add("V05_bank_amount_forms", "Amount spellings (NBSP, trailing minus, thousands, 3 decimals)", amounts, ("pro", "ultimate"), ("de", "en"))

    def dates(ds):
        cases = ["29.02.2028", "29.02.2027", "01.01.1989", "1.3.2026", "05.03.2026 12:30", "31.12.2100", "01.01.2101", "00.01.2026", "15.13.2026", "x.y.z", "5.3", "2026", " 07.07.2026 ", "07..2026"]
        ds["v4"]["bank"] = [{"draw": c, "araw": f"-{i + 1},00", "txt": f"Datum {i}", "pur": ""} for i, c in enumerate(cases)]
    add("V06_bank_date_forms", "Date spellings incl. leap day, bounds, malformed", dates, ("pro", "ultimate"), ("de", "en"))

    def dates_iso_time(ds):
        demo_v4.use_bank_format(ds, "iso")
        cases = ["2026-03-05T10:00:00", "2026-03-05 10:00:00", "26-3-5", "2026-02-29", "2024-02-29", "2026-3", "2026/03/05"]
        ds["v4"]["bank"] = [{"draw": c, "araw": f"{i + 1}.50", "txt": f"ISO {i}", "pur": "KUNDE"} for i, c in enumerate(cases)]
    add("V07_bank_iso_timestamp", "ISO timestamps and malformed ISO dates", dates_iso_time, ("pro",), ("de", "en"))

    def rules_empty(ds):
        ds["v4"]["rules"] = []
    add("V08_rules_empty", "No category rules: every row is flagged", rules_empty, ("pro",), ("de", "en"))

    def rules_odd(ds):
        ty = TY[ds["_lang"]] if "_lang" in ds else TY["de" if ds["currency"] == "EUR" else "en"]
        ds["v4"]["rules"] = [{"kw": "MIETE", "scope": "", "cat": ds["cat_exp"][2], "rate": None, "note": ""},          # blank scope matches both, no rate
                             {"kw": "KUNDE", "scope": ty[0], "cat": ds["cat_inc"][0], "rate": 0.0, "note": ""},
                             {"kw": "miete", "scope": ty[1], "cat": ds["cat_exp"][3], "rate": 0.19, "note": "duplicate keyword, lower case"},
                             {"kw": "", "scope": ty[1], "cat": ds["cat_exp"][4], "rate": 0.19, "note": "empty keyword is ignored"},
                             {"kw": "AB?", "scope": ty[1], "cat": ds["cat_exp"][4], "rate": 0.19, "note": "wildcard char is invalid"}]
    add("V09_rules_odd", "Blank scope, blank rate, duplicate and empty keywords", rules_odd, ("pro",), ("de", "en"))

    def bank_many(ds):
        rnd = random.Random(5)  # noqa: S311 - seeded demo/test data, not security
        words = ["CLOUDSOFT", "KUNDE", "MIETE", "TANKSTELLE", "BEDARF", "TEST", "Zufall", "Lieferant", "Amazon", "Shop"]
        rows = []
        for _i in range(300):
            d = D(2026, 1, 1) + dt.timedelta(days=rnd.randint(0, 200))
            a = round(rnd.uniform(-800, 1200), 2)
            w = rnd.choice(words)
            rows.append({"draw": f"{d.day:02d}.{d.month:02d}.{d.year}", "araw": f"{a:.2f}".replace(".", ","), "txt": f"{w} {rnd.randint(1, 30)}", "pur": rnd.choice(["", "Rechnung", "Dauerauftrag"])})
        rows += rows[:25]                        # exact duplicates
        ds["v4"]["bank"] = rows
    add("V10_bank_325_rows", "325 random bank rows incl. 25 exact duplicates", bank_many, ("pro", "ultimate"), ("de",))

    # ---------------------------------------------------------------- dunning
    def dun(t):
        def f(ds):
            ds["v4"]["dun_cfg"] = {"t": list(t)}
        return f
    for name, t in (("3_10_60", (3, 10, 60)), ("1_2_3", (1, 2, 3)), ("30_60_90", (30, 60, 90)), ("30_10_20", (30, 10, 20))):
        add(f"V11_dun_{name}", f"Dunning thresholds {t}", dun(t), ("pro", "ultimate"), ("de", "en"))

    def dun_many(ds):
        for i in range(40):
            T.new_inv(ds, f"RE-OD{i:02d}", D(2026, 2, 1) + dt.timedelta(days=i % 9), 100.0 + i, cust=ds["customers"][i % len(ds["customers"])]["name"])
    add("V12_dun_40_overdue", "40 overdue invoices: 25 slots, count shows all, ties by row order", dun_many, ("pro", "ultimate"), ("de", "en"))

    def dun_none(ds):
        ds["asof"] = D(2026, 1, 5)
    add("V13_dun_none_overdue", "As-of date early in the year", dun_none, ("pro",), ("de", "en"))

    # ---------------------------------------------------------------- month-end close and reserve
    for m in (1, 6, 10, 12):
        def f(ds, m=m):
            ds["v4"]["close_cfg"] = {"month": m, "checks": [True, True, True, True]}
        add(f"V14_close_month{m}", f"Closing report month {m}", f, ("pro",), ("de", "en"))

    for rate, held in ((0.0, 0.0), (0.4, 0.0), (0.25, 1e6)):
        def f(ds, rate=rate, held=held):
            ds["v4"]["res_cfg"] = {"rate": rate, "held": held}
        add(f"V15_reserve_{int(rate * 100)}_{int(held)}", f"Tax reserve rate {rate}, balance {held}", f, ("pro",), ("de", "en"))

    for a in (D(2025, 12, 31), D(2026, 1, 1), D(2026, 12, 31), D(2027, 1, 15), D(2026, 2, 28), D(2026, 6, 30)):
        def f(ds, a=a):
            ds["asof"] = a
        add(f"V16_asof_{a.isoformat()}", f"As-of date {a}: all modules vs reference", f, ("pro", "ultimate"), ("de",))
    for a in (D(2026, 12, 31), D(2027, 1, 15)):
        def f(ds, a=a):
            ds["asof"] = a
        add(f"V16_asof_{a.isoformat()}", f"As-of date {a}: Basic modules", f, ("basic",), ("de", "en"))

    def quote_full(ds):
        ds["v4"]["quote_cfg"]["lines"] = [{"desc": f"Pos {i}", "qty": 3.0 + i, "price": 0.335 * (i + 1), "rate": ds["rates"][i % 3]} for i in range(10)]
    add("V17_quote_10_lines", "Quote with 10 lines and half-cent rounding", quote_full, ("pro", "ultimate"), ("de", "en"))

    def quote_empty(ds):
        ds["v4"]["quote_cfg"]["lines"] = []
    add("V18_quote_empty", "Quote without lines", quote_empty, ("pro",), ("de",))

    # ---------------------------------------------------------------- fixed costs, recurring, goals
    def fix_edge(ds):
        v = ds["v4"]
        v["fix"].append({"id": "F900", "name": "Endet heute", "cat": ds["cat_exp"][2], "net": 100.0, "rate": 0.0, "iv": v["fix"][0]["iv"], "start": D(2026, 1, 1), "end": ds["asof"]})
        v["fix"].append({"id": "F901", "name": "Startet heute", "cat": ds["cat_exp"][2], "net": 50.0, "rate": 0.0, "iv": v["fix"][0]["iv"], "start": ds["asof"], "end": None})
        v["fix"].append({"id": "F902", "name": "Ohne Start", "cat": ds["cat_exp"][2], "net": 10.0, "rate": 0.0, "iv": v["fix"][0]["iv"], "start": None, "end": None})
    add("V19_fixed_cost_edges", "Fixed cost ends/starts on the as-of date, missing start", fix_edge, ("basic", "pro", "ultimate"), ("de", "en"))

    def goals_edge(ds):
        v = ds["v4"]
        gt = v["sgoal"][0]["typ"]
        v["sgoal"] += [{"name": "Überschuss", "typ": gt, "target": 1000.0, "saved": 1500.0, "monthly": 0.0, "td": None},
                       {"name": "Fristabgelaufen", "typ": gt, "target": 1000.0, "saved": 100.0, "monthly": 10.0, "td": D(2025, 1, 1)},
                       {"name": "Ohne Rate", "typ": gt, "target": 500.0, "saved": 0.0, "monthly": 0.0, "td": D(2027, 3, 31)}]
    add("V20_goal_edges", "Goals: surplus, past deadline, no monthly amount", goals_edge, ("basic", "pro", "ultimate"), ("de", "en"))

    def rec_edge(ds):
        v = ds["v4"]
        r0 = v["recur"][0]
        v["recur"] += [dict(r0, id="W900", first=D(2026, 1, 29), last=None), dict(r0, id="W901", first=D(2026, 1, 30), last=D(2026, 1, 30)), dict(r0, id="W902", first=None, last=None)]
    add("V21_recurring_edges", "Recurring: 29th/30th start days, single occurrence, missing first date", rec_edge, ("basic", "pro", "ultimate"), ("de", "en"))

    _ult_cases(add, D)
    sel = [c for c in C if not only or only in c[0]]
    for cid, title, tier, lang, fn in sel:
        _case(cid, title, tier, lang, fn, only)
    return len(sel)


def _ult_cases(add, D):
    U = ("ultimate",)
    BOTH = ("de", "en")

    def setk(key, **kw):
        def f(ds):
            ds["v4u"][key].update(kw)
        return f

    # ---- loan
    for name, kw in (("rate0", {"rate": 0.0}), ("n1", {"months": 1}), ("n120", {"months": 120}), ("n121_invalid", {"months": 121}), ("n0_invalid", {"months": 0}),
                     ("n_frac_invalid", {"months": 12.5}), ("p0_invalid", {"principal": 0.0}), ("nostart", {"start": None}), ("rate_high", {"rate": 0.99}),
                     ("jan31", {"start": D(2026, 1, 31)}), ("leap", {"start": D(2027, 12, 31), "months": 14}), ("big", {"principal": 12345678.9, "rate": 0.0375, "months": 97})):
        add(f"V30_loan_{name}", f"Loan {name}", setk("loan", **kw), U, BOTH)

    # ---- staff cost
    for name, kw in (("hours0", {"hours": 0.0}), ("prod0", {"prod": 0.0}), ("zero", {"gross": 0.0, "other": 0.0}), ("months13", {"months": 13.0, "addon": 0.0}),
                     ("weeks53", {"weeks": 53.0, "hours": 80.0, "prod": 1.0})):
        add(f"V31_pers_{name}", f"Staff cost {name}", setk("pers", **kw), U, BOTH)

    # ---- investment
    for name, kw in (("all_positive_no_irr", {"outlay": 0.0}), ("never_pays_back", {"cashflows": [1000.0, 1000.0, 1000.0]}),
                     ("rate0", {"rate": 0.0}), ("rate_high", {"rate": 0.5}), ("one_year", {"cashflows": [25000.0]}),
                     ("ten_years", {"cashflows": [3000.0] * 10, "outlay": 15000.0}), ("no_cashflows", {"cashflows": []}),
                     ("negative_later", {"cashflows": [9000.0, 9000.0, -2000.0, 9000.0]})):
        add(f"V32_invest_{name}", f"Investment {name}", setk("invest", **kw), U, BOTH)

    # ---- stress test
    def stress_sc(scs, **kw):
        def f(ds):
            ds["v4u"]["stress"]["scenarios"] = scs
            ds["v4u"]["stress"].update(kw)
        return f
    add("V33_stress_no_scenarios", "Stress test without scenarios", stress_sc([]), U, BOTH)
    add("V33_stress_delays", "Delay 29/30/31/360 days", stress_sc([{"name": f"d{d}", "chg": 0.0, "delay": d, "cost": 0.0} for d in (29, 30, 31, 360, 1, 0)]), U, BOTH)
    add("V33_stress_var1", "Variable share 100 percent", stress_sc([{"name": "A", "chg": 0.1, "delay": 0, "cost": 0.5}], var=1.0), U, BOTH)
    add("V33_stress_reserve0", "Reserve 0", stress_sc([{"name": "A", "chg": -0.9, "delay": 0, "cost": 0.0}, {"name": "B", "chg": -0.5, "delay": 90, "cost": 0.25}], reserve=0.0), U, BOTH)
    add("V33_stress_blank_name_row", "Row with values but no name is ignored", stress_sc([{"name": "", "chg": -0.5, "delay": 30, "cost": 0.0}, {"name": "X", "chg": None, "delay": None, "cost": None}]), U, BOTH)
    add("V33_stress_negative_cash", "Negative opening cash", stress_sc([{"name": "A", "chg": 0.0, "delay": 0, "cost": 0.0}], cash=-3000.0), U, BOTH)

    # ---- subscriptions
    def subs_edge(ds):
        s0 = ds["v4u"]["subs"][0]
        asof = ds["asof"]
        ds["v4u"]["subs"] += [dict(s0, id="A900", name="Startet heute", start=asof, cancel=None, notice=0),
                              dict(s0, id="A901", name="Endet heute", start=D(2025, 1, 1), cancel=asof, notice=10),
                              dict(s0, id="A902", name="31. Januar", start=D(2025, 1, 31), cancel=None, notice=365),
                              dict(s0, id="A903", name="Frist genau 30 Tage", start=asof + __import__("datetime").timedelta(days=60), cancel=None, notice=30),
                              dict(s0, id="A904", name="Ohne Beginn", start=None, cancel=None, notice=5),
                              dict(s0, id="A905", name="Ohne Frist", start=D(2026, 1, 1), cancel=None, notice=None)]
    add("V34_subs_edges", "Subscription edge cases", subs_edge, U, BOTH)

    def subs_asof(a):
        def f(ds):
            ds["asof"] = a
        return f
    for a in (D(2026, 2, 28), D(2026, 12, 31), D(2027, 1, 1), D(2025, 1, 1)):
        add(f"V34_subs_asof_{a.isoformat()}", f"Subscriptions as-of {a}", subs_asof(a), U, ("de",))

    # ---- foreign currency
    def fx_bad(ds):
        ds["v4u"]["fx"] += [{"code": "USD", "name": "dup", "rate": 0.5, "rdate": None}, {"code": "JPY", "name": "zero", "rate": 0.0, "rdate": None},
                            {"code": "SEK", "name": "text", "rate": "abc", "rdate": None}, {"code": "", "name": "nocode", "rate": 2.0, "rdate": None}]
        ds["v4u"]["conv"] += [{"amt": 5.0, "cur": "JPY"}, {"amt": "x", "cur": "USD"}, {"amt": None, "cur": "GBP"}]
    add("V35_fx_bad_rates", "Duplicate, zero, text and missing rates", fx_bad, U, BOTH)

    def fx_empty(ds):
        ds["v4u"]["fx"] = []
        ds["v4u"]["conv"] = []
    add("V35_fx_empty", "Empty rate table and converter", fx_empty, U, BOTH)


# ====================================================================== mutation and load tests (V4)
def group_mut_v4(only=""):
    """Mutate single formula cells of V4 module results (Ultimate DE demo), recalc, and require that the reference comparison notices every mutant."""
    import time

    import openpyxl
    if only and only not in "M02":
        return
    ds = T.base("ultimate", "de")
    # boundary data on the last day of the closing month (March), so that "<=" mutants cannot hide as equivalent mutants
    ds["income"].append({"id": "EV99001", "date": D(2026, 3, 31), "cat": ds["cat_inc"][0], "desc": "grenze", "net": 111.11, "rate": ds["rates"][0], "ref": "", "cust": ""})
    inv = {"num": ds["invoices"][0]["id"]}
    T.new_pay(ds, "ZV99001", D(2026, 3, 31), inv["num"], 50.0)
    T.new_inv(ds, "RE-99001", D(2026, 3, 31), 200.0, cust=ds["customers"][0]["name"])
    src = T.TMP / "mut2_base.xlsx"
    b = T.B.build(str(src), "ultimate", "de", "demo", ds=ds)
    exp = T.reference.compute(ds, "ultimate")
    exp.update(T.reference_v4.compute(ds, "ultimate", base=exp))
    pick = ["loan_pmt", "loan_int", "loan_end", "pers_total_y", "pers_rate_prod", "inv_npv", "inv_irr", "inv_payback", "inv_pi", "stress_min2", "stress_end3",
            "stress_res1", "sub_month", "sub_year", "sub_due", "fx_total", "fx_base1", "bank_ok", "bank_dups", "dun_sum", "cl_rev", "cl_cashin", "fix_month", "sgoal_miss", "quote_vat", "loan_total", "pers_gross_y"]
    pick = [k for k in pick if k in b.out and k in exp]
    wb0 = openpyxl.load_workbook(str(src))
    muts = []
    for k in pick:
        sh, a1 = b.out[k]
        f = wb0[sh][a1].value
        if not (isinstance(f, str) and f.startswith("=")):
            continue
        if "<=" in f:
            m = f.replace("<=", "<", 1)
        elif ">=" in f:
            m = f.replace(">=", ">", 1)
        elif "*" in f:
            m = f.replace("*", "/", 1)
        elif "+" in f:
            m = f.replace("+", "-", 1)
        elif "-" in f[1:]:
            m = f[:1] + f[1:].replace("-", "+", 1)
        else:
            m = f + "+1"
        if m != f:
            muts.append((k, sh, a1, f, m))
    killed, detail, t0 = 0, [], time.time()
    for n, (k, sh, a1, _f, m) in enumerate(muts):
        wb = openpyxl.load_workbook(str(src))
        wb[sh][a1].value = m
        mp = T.TMP / f"mut2_{n}.xlsx"
        wb.save(str(mp))
        out = T.recalc(str(mp), str(T.TMP / "recalc"))
        act, _ = T.read_values(out, b.out, [k])
        _, mism = T.compare({k: exp[k]}, act, b.out)
        killed += bool(mism)
        detail.append({"key": k, "cell": f"{sh}!{a1}", "killed": bool(mism)})
        print("mut2", k, "killed" if mism else "SURVIVED", flush=True)
    T.RESULTS.append({"id": "M02_mutation_ultimate_de", "title": "Mutation test V4 modules (Ultimate DE)", "tier": "ultimate", "lang": "de", "mode": "demo",
                      "mutants": len(muts), "killed": killed, "detail": detail, "status": "PASS" if muts and killed == len(muts) else "FAIL", "seconds": round(time.time() - t0, 1)})


def group_load_v4(only="", sizes=(1000, 10000, 25000, 50000)):
    """Bank import with n rows (duplicate check is quadratic): measure real build and recalculation times."""
    import random
    import time
    if only and only not in "L":
        return
    for n in sizes:
        cid = f"L{n}_bank_rows_pro_de"
        ds = T.base("pro", "de")
        rnd = random.Random(n)  # noqa: S311 - seeded demo/test data, not security
        rows = []
        for i in range(n):
            d = T.D(2026, 1, 1) + T.dt.timedelta(days=rnd.randint(0, 270))
            rows.append({"draw": d.strftime("%d.%m.%Y"), "araw": f"{rnd.uniform(-900, 900):.2f}".replace(".", ","),
                         "txt": f"Buchung {rnd.randint(1, 400)} Ref {i // 7}", "pur": f"VZ {rnd.randint(1, 9)}"})
        ds["v4"]["bank"] = rows
        t0 = time.time()
        T.run_case(cid, f"{n} bank rows", "pro", "de", "demo", ds, timeout=3000)
        T.RESULTS[-1]["rows"] = n
        T.RESULTS[-1]["wall_seconds"] = round(time.time() - t0, 1)
        print(cid, T.RESULTS[-1].get("status"), T.RESULTS[-1].get("wall_seconds"), flush=True)


def group_industries(only=""):
    """Five industry demos x Basic/Professional/Ultimate x DE/EN: build, recalculate, compare with the reference."""
    import industries
    if only and only not in "I":
        return
    for ind in industries.INDUSTRIES:
        for tier in ("basic", "pro", "ultimate"):
            for lang in ("de", "en"):
                ds = industries.make(lang, tier, ind)
                T.run_case(f"I_{ind}_{tier}_{lang}", f"Industry demo {ind}", tier, lang, "demo", ds)


def group_texts(only=""):
    """Dunning text drafts: every placeholder must be replaced, no placeholder of the other language may remain."""
    import openpyxl
    if only and only not in "T40":
        return
    for tier in ("pro", "ultimate"):
        for lang in ("de", "en"):
            cid = f"T40_dunning_placeholders_{tier}_{lang}"
            rec = {"id": cid, "title": "Dunning drafts: placeholders replaced", "tier": tier, "lang": lang, "mode": "demo"}
            try:
                ds = T.base(tier, lang)
                src = T.TMP / f"{cid}.xlsx"
                b = T.B.build(str(src), tier, lang, "demo", ds=ds)
                out = T.recalc(str(src), str(T.TMP / "recalc"))
                ws = openpyxl.load_workbook(out, data_only=True)[b.sname("dun")]
                texts = [c.value for row in ws.iter_rows(min_col=8, max_col=8) for c in row if isinstance(c.value, str) and len(c.value) > 60]
                bad = [t[:80] for t in texts if "{" in t or "}" in t]
                rec.update(compared=len(texts), mismatches=len(bad), formula_errors=0, first_mismatches=bad[:3])
                rec["status"] = "PASS" if texts and not bad else "FAIL"
            except Exception as ex:
                rec.update(status="ERROR", error=f"{type(ex).__name__}: {ex}"[:300])
            T.RESULTS.append(rec)
            print(cid, rec["status"], rec.get("compared"), rec.get("mismatches"), flush=True)
