"""Datasets for Business Control Pro: empty (blank) and invented demo data (DE/EN).
Demo data is fictitious. Names are invented; no real persons or companies are meant."""
import datetime as dt
import random

D = dt.date


def base(lang, mode):
    de = lang == "de"
    return {
        "company": ("Muster GmbH (Demo)" if mode == "demo" else "") if de else ("Sample Co. (Demo)" if mode == "demo" else ""),
        "currency": "EUR" if de else "USD",
        "year": 2026 if mode == "demo" else None,              # empty: the fiscal year of the as-of date, so a workbook bought in 2027 starts with 2027
        "asof": D(2026, 9, 30) if mode == "demo" else None,
        "terms": 14,
        "open_cash": 15000.0 if mode == "demo" else 0.0,
        "open_date": D(2025, 1, 1) if mode == "demo" else None,
        "cat_inc": (["Produktverkauf", "Dienstleistungen", "Beratung", "Sonstige Einnahmen"] if de
                    else ["Product sales", "Services", "Consulting", "Other income"]),
        "cat_exp": (["Wareneinkauf", "Material", "Miete", "Personal", "Marketing", "Software", "Versicherungen", "Fahrzeug", "Büro", "Gebühren", "Sonstiges"] if de
                    else ["Cost of goods", "Materials", "Rent", "Payroll", "Marketing", "Software", "Insurance", "Vehicle", "Office", "Fees", "Other"]),
        "rates": [0.0, 0.07, 0.19] if de else [0.0, 0.05, 0.0825],
        "methods": ["Überweisung", "Lastschrift", "Karte", "PayPal", "Bar"] if de else ["Bank transfer", "Direct debit", "Card", "PayPal", "Cash"],
        "income": [], "expense": [], "cashm": [],
        "ult": {}, "customers": [], "suppliers": [], "invoices": [], "payments": [], "budget": [], "projects": [], "items": [], "moves": [], "calc": [],
    }


def month_days(y, m):
    nxt = D(y + (m == 12), m % 12 + 1, 1)
    return (nxt - D(y, m, 1)).days


def demo_basic(ds, lang, seed=7):
    rnd = random.Random(seed)
    de = lang == "de"
    ci, ce = ds["cat_inc"], ds["cat_exp"]
    rates = ds["rates"]
    top = rates[-1]
    iid = eid = 0
    for y in (2025, 2026):
        for m in range(1, 13):
            for _k in range(rnd.randint(2, 4)):
                iid += 1
                d = D(y, m, rnd.randint(1, month_days(y, m)))
                ds["income"].append({"id": f"E{iid:04d}", "date": d, "cat": rnd.choice(ci), "desc": ("Verkauf" if de else "Sale") + f" {iid}",
                                     "net": round(rnd.uniform(300, 4200), 2), "rate": top if rnd.random() > .2 else rates[1], "ref": ""})
                if ds["income"][-1]["cat"] != ci[0]:                       # the reduced rate only for product sales
                    ds["income"][-1]["rate"] = top
            for cat, base_amt in zip(ce, (1800, 400, 1200, 2500, 350, 120, 90, 160, 70, 40, 100), strict=False):
                eid += 1
                d = D(y, m, rnd.randint(1, min(28, month_days(y, m))))
                ds["expense"].append({"id": f"A{eid:04d}", "date": d, "cat": cat, "desc": cat,
                                      "net": round(base_amt * rnd.uniform(.85, 1.2), 2), "rate": top if cat not in (ce[2], ce[7]) else rates[0], "ref": ""})
    return ds


def make(lang, tier, mode, seed=7, scale=1.0, supplier_of=None):
    """scale and supplier_of adapt the demo to an industry before anything is derived from it (budget, bank rows)."""
    ds = base(lang, mode)
    if mode == "demo":
        demo_basic(ds, lang, seed)
        sales = scale * (1.0 if tier in ("pro", "ultimate") else 1.7)      # the small editions have no invoices: all revenue is in this ledger
        for rows, factor in ((ds["income"], sales), (ds["expense"], scale)):
            for r in rows:
                r["net"] = round(r["net"] * factor, 2)
        if tier in ("pro", "ultimate"):
            import demo_pro
            demo_pro.extend(ds, lang, tier, seed, supplier_of or demo_pro.SUPPLIER_OF)
        if tier == "lite":
            # one year only (Basic compares two), complete from January so that the first months are not empty
            def keep(r):
                return r["date"] >= D(2026, 1, 1)
            ds["income"] = [r for r in ds["income"] if keep(r)]
            ds["expense"] = [r for r in ds["expense"] if keep(r)]
            ds["open_date"] = D(2026, 1, 1)
        if tier != "lite":
            import demo_v4
            demo_v4.extend(ds, lang, tier)
    return ds
