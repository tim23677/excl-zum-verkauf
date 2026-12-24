"""Invented demo data for Professional/Ultimate (customers, suppliers, invoices, payments, budget). Fictitious."""
import datetime as dt
import random

D = dt.date


# supplier (position) per expense category (position); None = no supplier, e.g. payroll
SUPPLIER_OF = [0, 0, 3, None, 5, 2, None, 4, 1, None, None]


def extend(ds, lang, tier, seed=7, supplier_of=SUPPLIER_OF):
    rnd = random.Random(seed + 1)
    de = lang == "de"
    names_c = (["Nordlicht Handel GmbH", "Atelier Brandt", "Hofmann Bau AG", "Kleine Manufaktur", "Weiss & Partner", "Rheinwerk Systeme", "Gartenwelt Lindner", "Studio Falk"]
               if de else ["Harbor Goods LLC", "Brightside Studio", "Maple Construction", "Northwind Supply", "Cedar & Pine Co.", "Riverside Systems", "Oakline Garden", "Summit Design"])
    cities = (["Köln", "Bonn", "Düsseldorf", "Essen", "Aachen", "Köln", "Leverkusen", "Siegburg"] if de else ["Austin", "Denver", "Portland", "Chicago", "Boston", "Seattle", "Miami", "Phoenix"])
    names_s = (["Stahl & Stein Großhandel", "Büroland Versand", "Cloudwerk Software", "Immobilien Rheinblick", "Autohaus Nord", "Druckerei Meier"]
               if de else ["Granite Wholesale", "Office Depot Direct", "CloudForge Software", "Riverside Properties", "Northern Motors", "Printworks Inc."])
    ds["customers"] = [{"id": f"K{i + 1:03d}" if de else f"C{i + 1:03d}", "name": n, "city": cities[i], "terms": [14, 30, 14, 14, 30, 14, 14, 30][i], "mail": ""} for i, n in enumerate(names_c)]
    ds["suppliers"] = [{"id": f"L{i + 1:03d}" if de else f"S{i + 1:03d}", "name": n, "city": cities[i], "terms": 30 if i % 2 == 0 else 14, "mail": ""} for i, n in enumerate(names_s)]
    top, mid = ds["rates"][-1], ds["rates"][1]
    t_inv = "Rechnung" if de else "Invoice"
    t_cn = "Gutschrift" if de else "Credit note"
    p_pay, p_ref, p_disc = ("Zahlung", "Rückerstattung", "Skonto") if de else ("Payment", "Refund", "Cash discount")
    asof = ds["asof"]
    pre = "RE-" if de else "INV-"
    invs, pays = [], []
    n = 0
    pid = 0
    for y in (2025, 2026):
        for m in range(1, 13):
            for _ in range(rnd.randint(1, 2)):
                d = D(y, m, rnd.randint(1, 26))
                if d > D(2026, 10, 20):
                    continue
                n += 1
                num = f"{pre}{y}-{n:04d}"
                cust = rnd.choice(names_c)
                net = round(rnd.uniform(800, 9000), 2)
                rate = top if rnd.random() > .15 else mid
                gross = round(net * (1 + rate), 2)
                invs.append({"id": num, "type": t_inv, "date": d, "due": None, "cust": cust, "desc": ("Lieferung" if de else "Delivery") + f" {n}", "net": net, "rate": rate, "ref": "", "canc": ""})
                kind = rnd.random()
                pdate = d + dt.timedelta(days=rnd.randint(5, 32))
                if d > D(2026, 8, 15) or kind > .93:
                    continue            # still open (or not yet due)
                if pdate > asof:
                    continue
                pid += 1
                if kind < .08:          # partial payments in two steps
                    a1 = round(gross * .4, 2)
                    pays.append({"id": f"Z{pid:04d}" if de else f"P{pid:04d}", "date": pdate, "inv": num, "type": p_pay, "amt": a1, "method": ds["methods"][0], "bank": ""})
                    pdate2 = pdate + dt.timedelta(days=20)
                    if pdate2 <= asof:
                        pid += 1
                        pays.append({"id": f"Z{pid:04d}" if de else f"P{pid:04d}", "date": pdate2, "inv": num, "type": p_pay, "amt": round(gross - a1, 2), "method": ds["methods"][0], "bank": ""})
                elif kind < .16:        # 2 % cash discount
                    disc = round(gross * .02, 2)
                    pays.append({"id": f"Z{pid:04d}" if de else f"P{pid:04d}", "date": d + dt.timedelta(days=8), "inv": num, "type": p_pay, "amt": round(gross - disc, 2), "method": ds["methods"][1], "bank": ""})
                    pid += 1
                    pays.append({"id": f"Z{pid:04d}" if de else f"P{pid:04d}", "date": d + dt.timedelta(days=8), "inv": num, "type": p_disc, "amt": disc, "method": "", "bank": ""})
                else:
                    pays.append({"id": f"Z{pid:04d}" if de else f"P{pid:04d}", "date": pdate, "inv": num, "type": p_pay, "amt": gross, "method": rnd.choice(ds["methods"]), "bank": ""})
    # one cancelled invoice, one credit note with refund, one overpayment, one invoice after the as-of date
    n += 1
    invs.append({"id": f"{pre}2026-9001", "type": t_inv, "date": D(2026, 3, 3), "due": None, "cust": names_c[0], "desc": "Storno-Beispiel" if de else "Cancelled example", "net": 1000.0, "rate": top, "ref": "", "canc": "Ja" if de else "Yes"})
    base = invs[3]["id"]
    invs.append({"id": f"{pre}2026-9002", "type": t_cn, "date": D(2026, 5, 12), "due": None, "cust": invs[3]["cust"], "desc": "Gutschrift Retoure" if de else "Credit note return", "net": 250.0, "rate": top, "ref": base, "canc": ""})
    pid += 1
    pays.append({"id": f"Z{pid:04d}" if de else f"P{pid:04d}", "date": D(2026, 5, 20), "inv": f"{pre}2026-9002", "type": p_ref, "amt": int(25000 * (1 + top) + 0.5) / 100, "method": ds["methods"][0], "bank": ""})
    invs.append({"id": f"{pre}2026-9003", "type": t_inv, "date": D(2026, 6, 2), "due": None, "cust": names_c[2], "desc": "Überzahlung-Beispiel" if de else "Overpayment example", "net": 500.0, "rate": top, "ref": "", "canc": ""})
    pid += 1
    pays.append({"id": f"Z{pid:04d}" if de else f"P{pid:04d}", "date": D(2026, 6, 20), "inv": f"{pre}2026-9003", "type": p_pay, "amt": round(500 * (1 + top), 2) + 50.0, "method": ds["methods"][0], "bank": ""})
    invs.append({"id": f"{pre}2026-9004", "type": t_inv, "date": D(2026, 10, 5), "due": None, "cust": names_c[1], "desc": "Nach Stichtag" if de else "After as-of date", "net": 1800.0, "rate": top, "ref": "", "canc": ""})
    ds["invoices"], ds["payments"] = invs, pays
    # income ledger: add customers
    for r in ds["income"]:
        r["cust"] = rnd.choice(names_c) if rnd.random() > .4 else ""
    # expenses: supplier, due date, paid date
    for r in ds["expense"]:
        at = supplier_of[ds["cat_exp"].index(r["cat"])]
        r["supp"] = "" if at is None else names_s[at]
        r["due"] = r["date"] + dt.timedelta(days=30)
        pd = r["date"] + dt.timedelta(days=rnd.randint(0, 28))
        r["paid"] = None if (r["date"] >= D(2026, 9, 12) or pd > ds["asof"]) else pd
    # cash movements without effect on the result
    k = ["Privatentnahme", "Steuerzahlung", "Interner Transfer"] if de else ["Private withdrawal", "Tax payment", "Internal transfer"]
    text = ["Entnahme Inhaber", "Umsatzsteuer Vorquartal", "Umbuchung auf Rücklagenkonto"] if de else ["Owner withdrawal", "Sales tax previous quarter", "Transfer to reserve account"]
    moves = [(D(2026, m, 5), k[0], text[0], -1500.0) for m in range(1, 10)] + [(D(2026, m, 10), k[1], text[1], -2400.0) for m in (1, 4, 7)] + [(D(2026, 6, 15), k[2], text[2], -3000.0)]
    ds["cashm"] = [{"id": f"G{i:03d}", "date": d, "kind": kind, "desc": t, "amt": a, "account": "", "bank": ""} for i, (d, kind, t, a) in enumerate(sorted(moves), 1)]
    # budget: every expense category, monthly plan
    plan = {}
    for r in ds["expense"]:
        if r["date"].year == 2026:
            plan.setdefault(r["cat"], []).append(r["net"])
    ds["budget"] = []
    for cat in ds["cat_exp"]:
        avg = sum(plan.get(cat, [100])) / max(len(plan.get(cat, [1])), 1) * 0.95
        row = {"cat": cat}
        for m in range(1, 13):
            row[f"m{m}"] = round(avg, 0)
        ds["budget"].append(row)
    if tier == "ultimate":
        import demo_ult
        demo_ult.extend(ds, lang, seed)
