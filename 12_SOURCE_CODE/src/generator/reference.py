"""Independent reference calculator for Business Control Pro.

It re-implements the documented business rules in plain Python (decimal arithmetic) directly from the input
dataset `ds` – it shares NO code with the Excel formula generator. Test runner compares its results with the
values LibreOffice computed from the delivered workbook.
Returns dict: registry-key -> expected value.
"""
import datetime as dt
from decimal import ROUND_HALF_UP, Decimal

D = dt.date


def r2(x):
    """Excel-style ROUND(x,2): half away from zero."""
    d = Decimal(str(x))
    q = d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) if d >= 0 else -((-d).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
    return float(q)


def tax(net, rate):
    """Tax on the decimal values as written: 5251.90 x 5 % is exactly 262.595 and rounds up, although the binary product is slightly smaller."""
    return r2(Decimal(str(net or 0)) * Decimal(str(rate or 0)))


def eomonth(y, m):
    return (D(y + (m == 12), m % 12 + 1, 1) - dt.timedelta(days=1))


def shift(d, k):
    """First day of the month k months after the month of d."""
    t = d.year * 12 + d.month - 1 + k
    return D(t // 12, t % 12 + 1, 1)


def fiscal_year(y, fym):
    """First and last day of the fiscal year that starts in month fym of calendar year y."""
    start = D(y, fym, 1)
    return start, shift(start, 12) - dt.timedelta(days=1)


def report_year(ds, today=None):
    """The year entered in the settings; empty: the year in which the fiscal year around the as-of date starts."""
    if ds["year"] is not None:
        return ds["year"]
    asof = ds.get("asof") or today or D.today()
    return asof.year if asof.month >= ds.get("fym", 1) else asof.year - 1


def ledger_row(r):
    """Tax and gross of an income/expense row. A receipt gross amount wins over net x rate."""
    net = float(r.get("net") or 0)
    vat = tax(net, r.get("rate")) if r.get("gin") is None else r2(Decimal(str(r["gin"])) - Decimal(str(net)))
    return dict(r, vat=vat, gross=net + vat)


def compute(ds, tier, today=None):
    pro, ult = tier in ("pro", "ultimate"), tier == "ultimate"
    y = report_year(ds, today)
    asof = ds.get("asof") or today or D.today()
    fym = ds.get("fym", 1)
    fy0, fy1 = fiscal_year(y, fym)
    ytd = fy0 - dt.timedelta(days=1) if asof < fy0 else min(asof, fy1)
    months = 0 if asof < fy0 else (12 if asof > fy1 else (asof.year - fy0.year) * 12 + asof.month - fy0.month + 1)
    open_cash, open_date = ds["open_cash"], ds["open_date"] or D(1900, 1, 1)          # empty: all entries count
    terms_default = ds["terms"]
    out = {}
    inc = [ledger_row(r) for r in ds["income"]]
    exp = [ledger_row(r) for r in ds["expense"]]
    # private, loan and tax movements change cash; internal transfers do not count
    moves = [(r["date"], float(r["amt"])) for r in ds.get("cashm", []) if r["kind"] not in ("Interner Transfer", "Internal transfer")] if pro else []

    def inr(d, s, e):
        return d is not None and s <= d <= e

    # ---- invoices / payments
    invs, pays = [], []
    if pro:
        seen = set()
        for r in ds["invoices"]:
            i = dict(r)
            i["first"] = 1 if (i["id"] and i["id"] not in seen) else 0
            if i["id"]:
                seen.add(i["id"])
            sign = -1 if i["type"] in ("Gutschrift", "Credit note") else 1
            i["nets"] = sign * float(i["net"] or 0)
            i["vat"] = tax(i["nets"], i["rate"])
            i["gross"] = i["nets"] + i["vat"]
            canc = i.get("canc") in ("Ja", "Yes")
            i["cnt"] = 1 if (i["first"] == 1 and not canc and i.get("date")) else 0
            i["netw"], i["vatw"] = i["cnt"] * i["nets"], i["cnt"] * i["vat"]
            i["act"] = 1 if (i["cnt"] and i["date"] <= asof) else 0
            invs.append(i)
        byid = {}
        for i in invs:
            byid.setdefault(i["id"], i)          # first occurrence wins
        cust_terms = {c["name"]: c.get("terms") for c in ds["customers"]}
        for r in ds["payments"]:
            p = dict(r)
            t = p["type"]
            pay_t, ref_t, disc_t = (("Zahlung", "Rückerstattung", "Skonto") if t in ("Zahlung", "Rückerstattung", "Skonto") else ("Payment", "Refund", "Cash discount"))
            p["cash"] = p["amt"] if t == pay_t else (-p["amt"] if t == ref_t else 0)
            p["skg"] = p["amt"] if t == disc_t else 0
            inv = byid.get(p["inv"])
            p["prate"] = float(inv["rate"]) if inv else 0.0
            p["skn"] = r2(p["skg"] / (1 + p["prate"])) if p["skg"] else 0.0
            p["skv"] = p["skg"] - p["skn"]
            pays.append(p)
        for i in invs:
            st = sum(p["cash"] + p["skg"] for p in pays if p["inv"] == i["id"] and p["date"] <= asof) if i["act"] else 0
            i["settled"] = st
            i["diff"] = r2(i["gross"] - st) if i["act"] else 0
            i["open"] = max(i["diff"], 0) if i["act"] else 0
            i["over"] = max(-i["diff"], 0) if i["act"] else 0
            terms = cust_terms.get(i["cust"])
            due = i["due"] if i.get("due") else i["date"] + dt.timedelta(days=int(terms) if terms and terms > 0 else terms_default)
            i["duee"] = due
            i["dover"] = max(0, (asof - due).days) if i["open"] > 0 else 0
    for e in exp:
        if pro:
            sp = {s["name"]: s.get("terms") for s in ds["suppliers"]}
            t = sp.get(e.get("supp"))
            e["duee"] = e["due"] if e.get("due") else e["date"] + dt.timedelta(days=int(t) if t and t > 0 else terms_default)
            paid = e.get("paid")
            e["open"] = e["gross"] if (e["date"] <= asof and (paid is None or paid > asof)) else 0
            e["dover"] = max(0, (asof - e["duee"]).days) if e["open"] > 0 else 0

    # ---- period helpers
    def revenue(s, e):
        x = sum(float(r["net"] or 0) for r in inc if inr(r["date"], s, e))
        if pro:
            x += sum(i["netw"] for i in invs if inr(i["date"], s, e))
            x -= sum(p["skn"] for p in pays if inr(p["date"], s, e))
        return x

    def expenses(s, e):
        return sum(float(r["net"] or 0) for r in exp if inr(r["date"], s, e))

    def cash_in(s, e):
        x = sum(r["gross"] for r in inc if inr(r["date"], s, e))
        if pro:
            x += sum(p["cash"] for p in pays if inr(p["date"], s, e))
        return x + sum(a for d, a in moves if a > 0 and inr(d, s, e))

    def cash_out(s, e):
        key = "paid" if pro else "date"
        return sum(r["gross"] for r in exp if inr(r.get(key), s, e)) - sum(a for d, a in moves if a < 0 and inr(d, s, e))

    def cash_net(s, e):
        return cash_in(s, e) - cash_out(s, e)

    open_fy = (open_cash + cash_net(open_date, fy0 - dt.timedelta(days=1))) if fy0 > open_date else open_cash
    out["open_fy"] = open_fy
    run = open_fy
    sums = {"rev": 0, "exp": 0, "cin": 0, "cout": 0}
    for m in range(1, 13):
        s = shift(fy0, m - 1)
        e = eomonth(s.year, s.month)
        rv, ex, ci, co = revenue(s, e), expenses(s, e), cash_in(max(s, open_date), e), cash_out(max(s, open_date), e)
        run += ci - co
        out.update({f"m{m}_rev": rv, f"m{m}_exp": ex, f"m{m}_sur": rv - ex, f"m{m}_cin": ci, f"m{m}_cout": co, f"m{m}_net": ci - co, f"m{m}_cash": run})
        for k, v in (("rev", rv), ("exp", ex), ("cin", ci), ("cout", co)):
            sums[k] += v
    out.update({"fy_rev_sum": sums["rev"], "fy_exp_sum": sums["exp"], "fy_sur_sum": sums["rev"] - sums["exp"],
                "fy_cin_sum": sums["cin"], "fy_cout_sum": sums["cout"], "fy_net_sum": sums["cin"] - sums["cout"]})
    # five-year overview
    for k in range(5):
        yy = y - 4 + k
        a, b_ = fiscal_year(yy, fym)
        rv, ex = revenue(a, b_), expenses(a, b_)
        out[f"y{k}_rev"], out[f"y{k}_exp"], out[f"y{k}_sur"] = rv, ex, rv - ex
    # ---- pro
    if pro:
        op = [i["open"] for i in invs]
        out["rec_open"] = sum(op)
        out["rec_overdue"] = sum(i["open"] for i in invs if i["dover"] > 0)
        out["rec_notdue"] = sum(i["open"] for i in invs if i["dover"] == 0)
        out["rec_n"] = sum(1 for i in invs if i["open"] != 0)
        out["rec_credit"] = sum(i["over"] for i in invs)
        bk = [(0, 0), (1, 30), (31, 60), (61, 90), (91, 10 ** 9)]
        for n, (lo, hi) in enumerate(bk):
            out[f"rec_b{n}"] = sum(i["open"] for i in invs if lo <= i["dover"] <= hi)
        out["rec_agesum"] = out["rec_open"]
        out["pab_open"] = sum(e["open"] for e in exp)
        out["pab_overdue"] = sum(e["open"] for e in exp if e["dover"] > 0)
        out["pab_notdue"] = sum(e["open"] for e in exp if e["dover"] == 0)
        out["pab_n"] = sum(1 for e in exp if e["open"] != 0)
        for n, (lo, hi) in enumerate(bk):
            out[f"pab_b{n}"] = sum(e["open"] for e in exp if lo <= e["dover"] <= hi)
        cash_now = (open_cash + cash_net(open_date, asof)) if asof >= open_date else open_cash
        out["liq_cash"], out["liq_rec"], out["liq_pay"], out["liq_credit"] = cash_now, out["rec_open"], out["pab_open"], out["rec_credit"]
        out["liq_net"] = cash_now + out["rec_open"] - out["pab_open"] - out["rec_credit"]
        out["liq_rec30"] = sum(i["open"] for i in invs if asof <= i["duee"] <= asof + dt.timedelta(days=30))
        out["liq_pay30"] = sum(e["open"] for e in exp if asof <= e["duee"] <= asof + dt.timedelta(days=30))
        out["liq_payover"] = sum(e["open"] for e in exp if e["dover"] > 0)
        # tax by quarter
        for q in range(1, 5):
            s, e = shift(fy0, 3 * q - 3), shift(fy0, 3 * q) - dt.timedelta(days=1)
            out[f"taxout_q{q}"] = (sum(r["vat"] for r in inc if inr(r["date"], s, e)) + sum(i["vatw"] for i in invs if inr(i["date"], s, e))
                                   - sum(p["skv"] for p in pays if inr(p["date"], s, e)))
            out[f"taxin_q{q}"] = sum(r["vat"] for r in exp if inr(r["date"], s, e))
            out[f"taxbal_q{q}"] = out[f"taxout_q{q}"] - out[f"taxin_q{q}"]
        out["taxout_fy"] = sum(out[f"taxout_q{q}"] for q in range(1, 5))
        out["taxin_fy"] = sum(out[f"taxin_q{q}"] for q in range(1, 5))
        out["taxbal_fy"] = out["taxout_fy"] - out["taxin_fy"]
        # budget
        bud = {r["cat"]: [float(r.get(f"m{k}") or 0) for k in range(1, 13)] for r in ds["budget"]}
        tot_fy, tot_ytd = expenses(fy0, fy1), expenses(fy0, ytd)
        cov_fy = sum(r["net"] for r in exp if inr(r["date"], fy0, fy1) and r["cat"] in bud)
        cov_ytd = sum(r["net"] for r in exp if inr(r["date"], fy0, ytd) and r["cat"] in bud)
        plan_fy = sum(sum(v) for v in bud.values())
        due = {shift(fy0, k).month for k in range(months)}       # calendar months of the fiscal year up to the as-of date
        plan_ytd = sum(x for v in bud.values() for m, x in enumerate(v, 1) if m in due)
        out.update({"bud_total_fy": tot_fy, "bud_total_ytd": tot_ytd, "bud_covered_fy": cov_fy, "bud_covered_ytd": cov_ytd,
                    "bud_unbudgeted_fy": tot_fy - cov_fy, "bud_unbudgeted_ytd": tot_ytd - cov_ytd, "bud_plan_fy": plan_fy, "bud_plan_ytd": plan_ytd,
                    "bud_var_fy": cov_fy - plan_fy, "bud_var_ytd": cov_ytd - plan_ytd})
        # year comparison
        py0, py1 = fiscal_year(y - 1, fym)
        out["yc_rev_py"], out["yc_rev_fy"] = revenue(py0, py1), revenue(fy0, fy1)
        out["yc_exp_py"], out["yc_exp_fy"] = expenses(py0, py1), expenses(fy0, fy1)
        out["yc_sur_py"], out["yc_sur_fy"] = out["yc_rev_py"] - out["yc_exp_py"], out["yc_rev_fy"] - out["yc_exp_fy"]
        out["yc_cin_py"], out["yc_cin_fy"] = cash_in(py0, py1), cash_in(fy0, fy1)
        out["yc_cout_py"], out["yc_cout_fy"] = cash_out(py0, py1), cash_out(fy0, fy1)
    # ---- ultimate (documented formulas)
    if ult:
        u = ds["ult"]
        have_be = "be_price" in u            # blank workbooks carry no break-even inputs: that block is not compared
        cm = (u["be_price"] - u["be_var"]) if have_be else 0
        if have_be:
            out["be_cm"] = cm
        if have_be and cm > 0:
            import math
            q = math.ceil(round(u["be_fixed"] / cm, 9))
            out["be_qty"], out["be_rev"] = q, q * u["be_price"]
            out["be_safety"] = (u["be_units"] - q) / u["be_units"] if u["be_units"] > 0 else None
        if have_be:
            out["be_result"] = u["be_units"] * cm - u["be_fixed"]
        passed, year = (ytd - fy0).days + 1, (fy1 - fy0).days + 1
        base_rev = revenue(fy0, ytd) / passed * year if passed > 0 else 0
        base_exp = expenses(fy0, ytd) / passed * year if passed > 0 else 0
        out["scen_base_rev"], out["scen_base_exp"] = base_rev, base_exp
        fr, fe = (0.85, 1.0, 1.15), (1.05, 1.0, 0.97)
        for j in range(3):
            rv, ex = base_rev * fr[j], base_exp * fe[j]
            out[f"scen_rev_{j}"], out[f"scen_exp_{j}"], out[f"scen_sur_{j}"] = rv, ex, rv - ex
            out[f"scen_mar_{j}"] = (rv - ex) / rv if rv else None
        m0 = D(asof.year, asof.month, 1)
        def addm(d, k):
            t = d.year * 12 + d.month - 1 + k
            return D(t // 12, t % 12 + 1, 1)
        s3, e3 = addm(m0, -3), m0 - dt.timedelta(days=1)
        bin_, bout = cash_in(s3, e3) / 3, cash_out(s3, e3) / 3
        out["fc_base_in"], out["fc_base_out"] = bin_, bout
        c0 = (open_cash + cash_net(open_date, asof)) if asof >= open_date else open_cash
        out["fc_open"] = c0
        c = c0
        lo = None
        for k in range(1, 13):
            c += bin_ - bout
            out[f"fc{k}_in"], out[f"fc{k}_out"], out[f"fc{k}_net"], out[f"fc{k}_cash"] = bin_, bout, bin_ - bout, c
            lo = c if lo is None else min(lo, c)
        out["fc_min"] = lo
        for i, p in enumerate(u.get("plats", [])):
            price = u["ec_price"] * (1 - u["ec_disc"])
            exp_rev = price * (1 - u["ec_ret"])
            fees = exp_rev * (p["prov"] + p["pay"] + p["oth"]) + p["fix"]
            prof = exp_rev - fees - u["ec_cogs"] - u["ec_ship"]
            out[f"ec{i}_fees"], out[f"ec{i}_profit"] = fees, prof
            out[f"ec{i}_profit_ads"] = prof - u["ec_cac"]
            out[f"ec{i}_margin"] = (prof - u["ec_cac"]) / exp_rev if exp_rev > 0 else None
            out[f"ec{i}_bead"] = max(prof, 0)
            out[f"ec{i}_beroas"] = exp_rev / prof if prof > 0 else None
            out[f"ec{i}_roas"] = exp_rev / u["ec_cac"] if u["ec_cac"] > 0 else None
    out["_rev"], out["_exp"] = revenue, expenses
    out["_invs"], out["_pays"] = (invs, pays)
    out["_ytd"], out["_months"] = ytd, months
    return out
