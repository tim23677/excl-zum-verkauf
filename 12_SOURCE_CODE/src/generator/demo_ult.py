"""Invented demo data for Ultimate (projects, items, stock moves, calculation, break-even inputs). Fictitious."""
import datetime as dt
import random

D = dt.date


def extend(ds, lang, seed=7):
    rnd = random.Random(seed + 2)  # noqa: S311 - seeded demo/test data, not security
    de = lang == "de"
    en_rate = ds["rates"][-1]
    # ---- projects
    pn = (["Showroom Neugestaltung", "Gartenmesse 2026", "Webshop Relaunch", "Großauftrag Hofmann", "Musterkollektion"]
          if de else ["Showroom Redesign", "Garden Expo 2026", "Webshop Relaunch", "Hofmann Large Order", "Sample Collection"])
    st = (["Aktiv", "Abgeschlossen", "Aktiv", "Aktiv", "Geplant"] if de else ["Active", "Completed", "Active", "Active", "Planned"])
    custs = [c["name"] for c in ds["customers"]]
    ds["projects"] = []
    for i, n in enumerate(pn):
        ds["projects"].append({"id": f"P{i + 1:03d}", "name": n, "cust": custs[i % len(custs)], "status": st[i],
                               "start": D(2026, 1 + i, 1), "end": D(2026, 6 + i, 28),
                               "brev": 20000.0 + 5000 * i, "bcost": 12000.0 + 2500 * i})
    for k, r in enumerate(ds["income"]):
        if r["date"].year == 2026 and k % 5 == 0:
            r["proj"] = pn[k % len(pn)]
    for k, r in enumerate(ds["expense"]):
        if r["date"].year == 2026 and k % 4 == 0:
            r["proj"] = pn[k % len(pn)]
    for k, r in enumerate(ds["invoices"]):
        if r["date"].year == 2026 and k % 3 == 0:
            r["proj"] = pn[k % len(pn)]
    # ---- items
    base_items = ([("Gartenplatte Granit 60x40", 14.5, 29.9, 300, 100, 12, 400), ("Pflasterstein Basalt", 8.2, 17.5, 500, 200, 10, 800),
                   ("Randstein Beton", 3.9, 8.9, 800, 300, 7, 1000), ("Pflanzkübel Naturstein", 38.0, 89.0, 40, 15, 20, 60),
                   ("Terrassenplatte Sandstein", 22.0, 46.0, 200, 60, 14, 250), ("Mauerstein Muschelkalk", 11.5, 24.0, 350, 120, 10, 500),
                   ("Fugenmörtel 25kg", 9.0, 19.5, 120, 40, 5, 150), ("Splitt 0/5 Sack", 4.2, 9.5, 400, 150, 5, 600)]
                  if de else
                  [("Granite garden slab 60x40", 14.5, 29.9, 300, 100, 12, 400), ("Basalt paving stone", 8.2, 17.5, 500, 200, 10, 800),
                   ("Concrete edging", 3.9, 8.9, 800, 300, 7, 1000), ("Natural stone planter", 38.0, 89.0, 40, 15, 20, 60),
                   ("Sandstone patio slab", 22.0, 46.0, 200, 60, 14, 250), ("Shell limestone wall block", 11.5, 24.0, 350, 120, 10, 500),
                   ("Joint mortar 25kg", 9.0, 19.5, 120, 40, 5, 150), ("Gravel 0/5 bag", 4.2, 9.5, 400, 150, 5, 600)])
    supp = [s["name"] for s in ds["suppliers"]]
    pre = "A" if de else "I"
    ds["items"] = []
    for i, (n, buy, sell, minst, safety, lead, oq) in enumerate(base_items):
        ds["items"].append({"id": f"{pre}{i + 1:04d}", "name": n, "supp": supp[i % len(supp)], "buy": buy, "sell": sell,
                            "minst": minst, "safety": safety, "lead": lead, "oq": oq})
    # ---- moves
    ds["moves"] = []
    mid = 0
    m_in, m_out, m_rc, m_rs, m_adj = (("Zugang", "Abgang", "Rückgabe Kunde", "Rückgabe Lieferant", "Korrektur") if de else
                                       ("Receipt", "Issue", "Customer return", "Supplier return", "Adjustment"))

    def mv(date, item, typ, qty, price=None, ref=""):
        nonlocal mid
        mid += 1
        ds["moves"].append({"id": f"B{mid:05d}" if de else f"M{mid:05d}", "date": date, "item": item["id"], "type": typ,
                            "qty": qty, "price": price, "ref": ref})

    for it in ds["items"]:
        mv(D(2026, 1, 5), it, m_in, int(it["oq"] * 1.5), round(it["buy"] * 0.97, 2), "Start")
    for mth in range(1, 10):
        for it in ds["items"]:
            usage = int(it["oq"] / (5 if it in ds["items"][:5] else 7) * rnd.uniform(0.6, 1.1))
            mv(D(2026, mth, rnd.randint(2, 27)), it, m_out, usage, None, "")
        if mth in (4, 8):
            for it in ds["items"][:5]:
                mv(D(2026, mth, 15), it, m_in, it["oq"], round(it["buy"] * rnd.uniform(0.95, 1.08), 2), "Nachschub" if de else "Restock")
    mv(D(2026, 8, 10), ds["items"][3], m_rc, 2, None, "Retoure" if de else "Return")
    mv(D(2026, 9, 3), ds["items"][6], m_adj, -7, None, "Inventurdifferenz" if de else "Stocktake difference")
    # ---- calc
    ds["calc"] = []
    for it in ds["items"][:4]:
        ds["calc"].append({"name": it["name"], "buy": it["buy"], "proc": 0.6, "pack": 0.4, "ship": 1.2, "oth": 0.0,
                           "pf": 0.065, "payp": 0.029, "payf": 0.25, "fz": 0.12, "tm": 0.30, "tax": en_rate, "disc": 0.10})
    # ---- inputs for break-even / goals / e-commerce
    ex = "Beispielannahme" if de else "Example assumption"
    ds["ult"] = {"be_fixed": 4200.0, "be_price": 29.9, "be_var": 17.4, "be_units": 450,
                 "g_rev": 190000.0, "g_sur": 90000.0, "g_cash": 150000.0, "g_over": 5000.0,
                 "ec_price": 45.0, "ec_cogs": 16.0, "ec_ship": 3.5, "ec_disc": 0.05, "ec_ret": 0.04, "ec_cac": 6.0,
                 "plats": [{"name": "Etsy", "prov": 0.065, "pay": 0.04, "fix": 0.30, "oth": 0.0, "src": ex},
                           {"name": "Payhip", "prov": 0.05, "pay": 0.029, "fix": 0.30, "oth": 0.0, "src": ex},
                           {"name": "Gumroad", "prov": 0.10, "pay": 0.0, "fix": 0.0, "oth": 0.0, "src": ex},
                           {"name": "Shopify", "prov": 0.0, "pay": 0.029, "fix": 0.30, "oth": 0.0, "src": ex},
                           {"name": "WooCommerce", "prov": 0.0, "pay": 0.029, "fix": 0.30, "oth": 0.0, "src": ex}]}
