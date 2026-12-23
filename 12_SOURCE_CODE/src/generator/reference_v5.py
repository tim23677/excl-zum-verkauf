"""Independent reference for the company health sheet and its warnings.

Re-implements the business rules from the raw dataset in plain Python; shares no code with v5.py.
Used by tests/test_v6_workbook.py. Keys match the registry keys written by v5.py.
"""
import datetime as dt

import reference_v4

import reference

D = dt.date


def month_shift(d, n):
    k = d.year * 12 + d.month - 1 + n
    return D(k // 12, k % 12 + 1, 1)


def compute(ds, tier, today=None, v4=None):
    base = reference.compute(ds, tier, today=today)
    y = reference.report_year(ds, today)
    asof = ds.get("asof") or today or D.today()
    fy0, fy1 = reference.fiscal_year(y, ds.get("fym", 1))
    ytd = fy0 - dt.timedelta(days=1) if asof < fy0 else min(asof, fy1)
    out = {}

    # ---- health: cash flows of the last three full months
    s3, e3 = month_shift(asof, -3), D(asof.year, asof.month, 1) - dt.timedelta(days=1)

    def inr(d, s, e):
        return d is not None and s <= d <= e

    def gross(r):
        return reference.ledger_row(r)["gross"]

    sign_of = {p["type"]: (1 if p["type"] in ("Zahlung", "Payment") else -1 if p["type"] in ("Rückerstattung", "Refund") else 0) for p in ds["payments"]}
    cin = sum(gross(r) for r in ds["income"] if inr(r["date"], s3, e3)) + sum(sign_of[p["type"]] * p["amt"] for p in ds["payments"] if inr(p["date"], s3, e3))
    cout = sum(gross(r) for r in ds["expense"] if inr(r.get("paid"), s3, e3))
    for r in ds.get("cashm", []):
        if r["kind"] not in ("Interner Transfer", "Internal transfer") and inr(r["date"], s3, e3):
            cin, cout = cin + max(r["amt"], 0), cout - min(r["amt"], 0)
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
            inv90 += net + reference.tax(net, r["rate"])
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
    v4 = v4 or reference_v4.compute(ds, tier, today=today, base=base)
    s15, e15 = month_shift(asof, -15), month_shift(asof, -12) - dt.timedelta(days=1)
    now, before = base["_exp"](s3, e3), base["_exp"](s15, e15)
    flags.update({
        "w_budget": base["bud_plan_ytd"] > 0 and base["bud_var_ytd"] > base["bud_plan_ytd"] * 0.1,
        "w_cost": before > 0 and now > before * 1.2,
        "w_fix": v4.get("fix_month_gross", 0) > 0 and v4["fix_month_gross"] > cin / 3 * 0.5,
        "w_bank": sum(1 for r in ds.get("v4", {}).get("bdata", []) if r.get("assign") in (None, "", "Offen", "Open")) > 0,
    })
    out["_flags"] = flags
    return out
