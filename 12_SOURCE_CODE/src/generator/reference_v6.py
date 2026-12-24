"""Independent reference for the V6 bank analysis and reconciliation. Plain Python from the raw dataset, shares no code with v6.py."""
import datetime as dt

import reference

D = dt.date
KINDS = {"pay": ("Rechnungszahlung", "Invoice payment"), "inc": ("Einnahme", "Income"), "exp": ("Ausgabe", "Expense"),
         "cash": ("Geldbewegung", "Cash movement"), "skip": ("Ignoriert", "Ignored")}


def compute(ds):
    v4 = ds.get("v4", {})
    rows = v4.get("bdata", [])
    y = reference.report_year(ds)
    fy0, fy1 = reference.fiscal_year(y, ds.get("fym", 1))
    out = {"brep_year": y}
    year = [r for r in rows if fy0 <= r["date"] <= fy1]
    for k in range(12):
        s, e = reference.shift(fy0, k), reference.shift(fy0, k + 1)
        sel = [r["amt"] for r in year if s <= r["date"] < e]
        inc, exp = sum(a for a in sel if a > 0), -sum(a for a in sel if a < 0)
        out.update({f"brep_in{k + 1}": inc, f"brep_out{k + 1}": exp, f"brep_bal{k + 1}": inc - exp, f"brep_cnt{k + 1}": len(sel)})
    out["brep_in_sum"] = sum(r["amt"] for r in year if r["amt"] > 0)
    out["brep_out_sum"] = -sum(r["amt"] for r in year if r["amt"] < 0)
    out["brep_bal_sum"] = out["brep_in_sum"] - out["brep_out_sum"]
    out["brep_cnt_sum"] = len(year)

    # ---- assignment: every bank row belongs to exactly one group
    assigned_n = 0
    assigned_sum = booked_side = 0.0
    for key, names in KINDS.items():
        sel = [r["amt"] for r in rows if r.get("assign") in names]
        out[f"bx_n_{key}"], out[f"bx_s_{key}"] = len(sel), sum(sel)
        assigned_n += len(sel)
        assigned_sum += sum(sel)
        if key != "skip":
            booked_side += sum(sel)
    total = sum(r["amt"] for r in rows)
    out["bx_n_open"], out["bx_s_open"] = len(rows) - assigned_n, total - assigned_sum
    out["bx_n_all"], out["bx_s_all"] = len(rows), total
    ledger = 0.0
    for p in ds.get("payments", []):
        if str(p.get("bank") or "").startswith("IMP-"):
            ledger += p["amt"] if p["type"] in ("Zahlung", "Payment") else -p["amt"] if p["type"] in ("Rückerstattung", "Refund") else 0
    ledger += sum(reference.ledger_row(r)["gross"] for r in ds["income"] if str(r.get("bank") or "").startswith("IMP-"))
    ledger -= sum(reference.ledger_row(r)["gross"] for r in ds["expense"] if str(r.get("bank") or "").startswith("IMP-"))
    ledger += sum(r["amt"] for r in ds.get("cashm", []) if str(r.get("bank") or "").startswith("IMP-"))
    out["bx_ledger"] = ledger
    out["bx_diff"] = reference.r2(round(booked_side - ledger, 6))

    # ---- data checks
    out["brep_rows"], out["brep_baddate"], out["brep_badamt"] = len(rows), 0, 0
    out["brep_nocat"] = sum(1 for r in rows if not r.get("cat"))
    out["brep_dup"] = sum(1 for r in rows if "ublette" in (r.get("note") or "") or "uplicate" in (r.get("note") or ""))
    out["bx_cur"] = sum(1 for r in rows if r.get("cur") and r["cur"] != ds["currency"])
    out["bx_free"] = 1048576 - 5 - len(rows)
    names = v4.get("accounts", [])
    for i in range(5):
        acc = names[i] if i < len(names) else None
        out[f"bx_acc_in{i}"] = sum(r["amt"] for r in rows if acc and r.get("account") == acc and r["amt"] > 0)
        out[f"bx_acc_out{i}"] = -sum(r["amt"] for r in rows if acc and r.get("account") == acc and r["amt"] < 0)
    out["bx_acc_other"] = sum(r["amt"] for r in rows if r.get("account") not in names)
    for key, cats, sign, whole in (("ci", ds["cat_inc"], 1, "brep_in_sum"), ("ce", ds["cat_exp"], -1, "brep_out_sum")):
        listed = 0.0
        for i in range(1, 16):
            name = cats[i - 1] if i <= len(cats) else ""
            val = sum(sign * r["amt"] for r in year if name and r.get("cat") == name and sign * r["amt"] > 0)
            out[f"brep_{key}{i}"] = val
            listed += val
        out[f"brep_{key}_other"] = out[whole] - listed
    return out
