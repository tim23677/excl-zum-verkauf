"""Independent reference for the V5 sheets (bank analysis, company health).

Re-implements the business rules from the raw dataset in plain Python; shares no code with v5.py.
Used by tests/test_v5_workbook.py. Keys match the registry keys written by v5.py.
"""
import datetime as dt

import reference

D = dt.date


def month_shift(d, n):
    k = d.year * 12 + d.month - 1 + n
    return D(k // 12, k % 12 + 1, 1)


def compute(ds, tier, today=None):
    base = reference.compute(ds, tier, today=today)
    v4 = ds.get("v4", {})
    rows = v4.get("bdata", [])
    y = ds["year"]
    asof = ds.get("asof") or today or D.today()
    fm = ds.get("fy_month", 1)
    fy0, fy1 = D(y, fm, 1), D(y + 1, fm, 1) - dt.timedelta(days=1)
    ytd = fy0 - dt.timedelta(days=1) if asof < fy0 else min(asof, fy1)
    out = {"brep_year": y}

    # ---- bank analysis
    every = [r for r in rows if fy0 <= r["date"] <= fy1]
    chosen = v4.get("brep_account", "")
    year = [r for r in every if not chosen or r.get("account") == chosen]
    for m in range(1, 13):
        sel = [r["amt"] for r in year if r["date"].month == (fm + m - 2) % 12 + 1]
        inc, exp = sum(a for a in sel if a > 0), -sum(a for a in sel if a < 0)
        out.update({f"brep_in{m}": inc, f"brep_out{m}": exp, f"brep_bal{m}": inc - exp, f"brep_cnt{m}": len(sel)})
    out["brep_in_sum"] = sum(r["amt"] for r in year if r["amt"] > 0)
    out["brep_out_sum"] = -sum(r["amt"] for r in year if r["amt"] < 0)
    out["brep_bal_sum"] = out["brep_in_sum"] - out["brep_out_sum"]
    out["brep_cnt_sum"] = len(year)
    out["brep_rows"] = len(rows)
    out["brep_baddate"] = 0
    out["brep_badamt"] = 0
    out["brep_nocat"] = sum(1 for r in rows if not r.get("cat"))
    out["brep_fx"] = sum(1 for r in rows if r.get("cur"))
    names = []
    for r in rows:
        if r.get("account") and r["account"] not in names:
            names.append(r["account"])
    listed_rows = []
    for i in range(1, 9):
        name = names[i - 1] if i <= len(names) else None
        sel = [r for r in every if name and r.get("account") == name]
        listed_rows += sel
        inc, exp = sum(r["amt"] for r in sel if r["amt"] > 0), -sum(r["amt"] for r in sel if r["amt"] < 0)
        out.update({f"brep_acct{i}_in": inc, f"brep_acct{i}_out": exp, f"brep_acct{i}_bal": inc - exp, f"brep_acct{i}_cnt": len(sel)})
    other = [r for r in every if not r.get("account") or r.get("account") not in names[:8]]
    inc, exp = sum(r["amt"] for r in other if r["amt"] > 0), -sum(r["amt"] for r in other if r["amt"] < 0)
    out.update(brep_acct_other_in=inc, brep_acct_other_out=exp, brep_acct_other_bal=inc - exp, brep_acct_other_cnt=len(other))
    out["brep_dup"] = sum(1 for r in rows if "ublette" in (r.get("note") or "") or "uplicate" in (r.get("note") or ""))
    for key, cats, sign, total in (("ci", ds["cat_inc"], 1, "brep_in_sum"), ("ce", ds["cat_exp"], -1, "brep_out_sum")):
        listed = 0.0
        for i in range(1, 16):
            name = cats[i - 1] if i <= len(cats) else ""
            val = sum(sign * r["amt"] for r in year if name and r.get("cat") == name and sign * r["amt"] > 0)
            out[f"brep_{key}{i}"] = val
            listed += val
        out[f"brep_{key}_other"] = out[total] - listed

    # ---- health: cash flows of the last three full months
    s3, e3 = month_shift(asof, -3), D(asof.year, asof.month, 1) - dt.timedelta(days=1)

    def inr(d, s, e):
        return d is not None and s <= d <= e

    def gross(r):
        return float(r.get("net") or 0) + reference.r2(float(r.get("net") or 0) * float(r.get("rate") or 0))

    sign_of = {p["type"]: (1 if p["type"] in ("Zahlung", "Payment") else -1 if p["type"] in ("Rückerstattung", "Refund") else 0) for p in ds["payments"]}
    cin = sum(gross(r) for r in ds["income"] if inr(r["date"], s3, e3)) + sum(sign_of[p["type"]] * p["amt"] for p in ds["payments"] if inr(p["date"], s3, e3))
    cout = sum(gross(r) for r in ds["expense"] if inr(r.get("paid"), s3, e3))
    out["h_cash"] = base["liq_cash"]
    out["h_in3"], out["h_out3"] = cin / 3, cout / 3
    out["h_runway"] = ("kein Netto-Abfluss", "no net outflow") if cin / 3 >= cout / 3 else max(0, base["liq_cash"]) / ((cout - cin) / 3)
    out["h_wc"] = base["liq_rec"] - base["liq_pay"]

    s90 = asof - dt.timedelta(days=89)
    seen, inv90, netw_by_cust = set(), 0.0, {}
    for r in ds["invoices"]:
        first = bool(r["id"]) and r["id"] not in seen
        seen.add(r["id"])
        if not first or r.get("canc") in ("Ja", "Yes") or not r.get("date"):
            continue
        net = float(r["net"] or 0) * (-1 if r["type"] in ("Gutschrift", "Credit note") else 1)
        if s90 <= r["date"] <= asof:
            inv90 += net + reference.r2(net * float(r["rate"] or 0))
        if fy0 <= r["date"] <= fy1:
            netw_by_cust[r.get("cust")] = netw_by_cust.get(r.get("cust"), 0.0) + net
    for r in ds["income"]:
        if inr(r["date"], fy0, fy1):
            netw_by_cust[r.get("cust")] = netw_by_cust.get(r.get("cust"), 0.0) + float(r.get("net") or 0)
    exp90 = sum(gross(r) for r in ds["expense"] if inr(r["date"], s90, asof))
    out["h_dso"] = None if inv90 <= 0 else base["liq_rec"] / inv90 * 90
    out["h_dpo"] = None if exp90 <= 0 else base["liq_pay"] / exp90 * 90
    out["h_overdue"] = 0 if base["rec_open"] <= 0 else base["rec_overdue"] / base["rec_open"]

    rev = sum(float(r.get("net") or 0) for r in ds["income"] if inr(r["date"], fy0, ytd))
    seen = set()
    for r in ds["invoices"]:
        first = bool(r["id"]) and r["id"] not in seen
        seen.add(r["id"])
        if first and r.get("canc") not in ("Ja", "Yes") and inr(r.get("date"), fy0, ytd):
            rev += float(r["net"] or 0) * (-1 if r["type"] in ("Gutschrift", "Credit note") else 1)
    rates = {}
    for r in ds["invoices"]:
        rates.setdefault(r["id"], float(r["rate"] or 0))
    rev -= sum(reference.r2(p["amt"] / (1 + rates.get(p["inv"], 0.0))) for p in ds["payments"]
               if p["type"] in ("Skonto", "Cash discount") and inr(p["date"], fy0, ytd))
    exps = sum(float(r.get("net") or 0) for r in ds["expense"] if inr(r["date"], fy0, ytd))
    out["h_margin"] = None if rev <= 0 else (rev - exps) / rev

    custs = sorted((netw_by_cust.get(c["name"], 0.0) for c in ds["customers"] if c.get("name")), reverse=True)
    total = sum(custs)
    out["h_top1"] = None if total <= 0 else custs[0] / total
    out["h_top5"] = None if total <= 0 else sum(custs[:5]) / total

    due30 = base["liq_pay30"]
    flags = {
        "w_runway": not isinstance(out["h_runway"], tuple) and out["h_runway"] < 3,
        "w_overdue": out["h_overdue"] > 0.25,
        "w_top1": out["h_top1"] is not None and out["h_top1"] > 0.4,
        "w_margin": out["h_margin"] is not None and out["h_margin"] < 0,
        "w_cover": due30 > 0 and base["liq_cash"] < due30 * 1.0,
    }
    out["_flags"] = flags
    return out
