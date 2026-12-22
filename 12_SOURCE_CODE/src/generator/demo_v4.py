"""Fictitious V4 demo rows (fixed costs, recurring items, budget plan, goals). Names are invented; no real persons or companies."""
import datetime as dt
from decimal import ROUND_HALF_UP, Decimal

import v4_labels as VL

D = dt.date


def extend(ds, lang, tier):
    de = lang == "de"
    iv = VL.iv(lang)
    ty = VL.ty(lang)
    ce, ci = ds["cat_exp"], ds["cat_inc"]
    top = ds["rates"][-1]
    z = ds["rates"][0]
    fix = [
        {"id": "F001", "name": "Büromiete" if de else "Office rent", "cat": ce[2], "net": 1200.0, "rate": z, "iv": iv[0], "start": D(2025, 1, 1), "end": None},
        {"id": "F002", "name": "Software-Abos" if de else "Software subscriptions", "cat": ce[5], "net": 89.0, "rate": top, "iv": iv[0], "start": D(2025, 1, 1), "end": None},
        {"id": "F003", "name": "Betriebshaftpflicht" if de else "Liability insurance", "cat": ce[6], "net": 480.0, "rate": z, "iv": iv[3], "start": D(2025, 3, 15), "end": None},
        {"id": "F004", "name": "Fahrzeug-Leasing (beendet)" if de else "Vehicle lease (ended)", "cat": ce[7], "net": 650.0, "rate": top, "iv": iv[0], "start": D(2024, 6, 1), "end": D(2026, 6, 30)},
        {"id": "F005", "name": "Steuerberater" if de else "Tax advisor", "cat": ce[9], "net": 900.0, "rate": top, "iv": iv[1], "start": D(2026, 1, 1), "end": None},
        {"id": "F006", "name": "Neue Buchhaltungssoftware (ab 2027)" if de else "New accounting tool (from 2027)", "cat": ce[5], "net": 120.0, "rate": top, "iv": iv[0], "start": D(2027, 1, 1), "end": None},
        {"id": "F007", "name": "Halbjahresbeitrag Verband" if de else "Trade association fee", "cat": ce[9], "net": 300.0, "rate": z, "iv": iv[2], "start": D(2025, 1, 31), "end": None},
    ]
    recur = [
        {"id": "W001", "name": "Wartungsvertrag (Monatsende)" if de else "Maintenance contract (month end)", "typ": ty[0], "cat": ci[1], "net": 500.0, "rate": top, "iv": iv[0], "first": D(2026, 1, 31), "last": None},
        {"id": "W002", "name": "Quartals-Abo" if de else "Quarterly subscription", "typ": ty[0], "cat": ci[1], "net": 1200.0, "rate": top, "iv": iv[1], "first": D(2026, 2, 15), "last": D(2027, 2, 15)},
        {"id": "W003", "name": "Büromiete" if de else "Office rent", "typ": ty[1], "cat": ce[2], "net": 1200.0, "rate": z, "iv": iv[0], "first": D(2025, 1, 1), "last": None},
        {"id": "W004", "name": "Jahresbeitrag" if de else "Annual fee", "typ": ty[1], "cat": ce[9], "net": 300.0, "rate": z, "iv": iv[3], "first": D(2025, 11, 30), "last": None},
        {"id": "W005", "name": "Halbjahres-Versicherung" if de else "Semi-annual insurance", "typ": ty[1], "cat": ce[6], "net": 410.0, "rate": z, "iv": iv[2], "first": D(2026, 3, 31), "last": D(2026, 9, 30)},
        {"id": "W006", "name": "Projektrate (endet Mitte Jan)" if de else "Project instalment (ends mid-Jan)", "typ": ty[0], "cat": ci[0], "net": 2000.0, "rate": top, "iv": iv[0], "first": D(2026, 8, 31), "last": D(2027, 1, 15)},
    ]
    bbud = []
    if tier == "basic":
        bbud = [
            {"typ": ty[1], "cat": ce[4], "plan": 4800.0}, {"typ": ty[1], "cat": ce[5], "plan": 1500.0}, {"typ": ty[1], "cat": ce[2], "plan": 14400.0},
            {"typ": ty[0], "cat": ci[2], "plan": 20000.0}, {"typ": ty[0], "cat": ci[0], "plan": 50000.0},
        ]
    gt = ("Sparziel", "Unternehmensziel") if de else ("Savings goal", "Company goal")
    sgoal = [
        {"name": "Notfallreserve" if de else "Emergency reserve", "typ": gt[0], "target": 20000.0, "saved": 8000.0, "monthly": 500.0, "td": D(2027, 12, 31)},
        {"name": "Neuer Lieferwagen" if de else "New delivery van", "typ": gt[1], "target": 45000.0, "saved": 45000.0, "monthly": 0.0, "td": None},
        {"name": "Marketing-Topf" if de else "Marketing pot", "typ": gt[1], "target": 10000.0, "saved": 2500.0, "monthly": 0.0, "td": None},
        {"name": "Steuerrücklage" if de else "Tax reserve", "typ": gt[1], "target": 12000.0, "saved": 3000.0, "monthly": 1000.0, "td": D(2026, 12, 31)},
    ]
    ds["v4"] = {"fix": fix, "recur": recur, "bbud": bbud, "sgoal": sgoal}
    if tier in ("pro", "ultimate"):
        ds["v4"].update(pro_data(ds, lang))
    if tier == "ultimate":
        ds["v4u"] = ult_data(ds, lang)
    return ds


# ---------------------------------------------------------------- Professional modules (fictional demo data)
BANK_FORMATS = {
    "de": {"datefmt": "DD.MM.YYYY", "dec": ","},
    "iso": {"datefmt": "YYYY-MM-DD", "dec": "."},
    "us": {"datefmt": "MM/DD/YYYY", "dec": "."},
}


def _fmt_date(d, fmt, two=False):
    y = d.year % 100 if two else d.year
    yy = f"{y:02d}" if two else f"{y}"
    if fmt == "DD.MM.YYYY":
        return f"{d.day:02d}.{d.month:02d}.{yy}"
    if fmt == "YYYY-MM-DD":
        return f"{yy}-{d.month:02d}-{d.day:02d}"
    return f"{d.month:02d}/{d.day:02d}/{yy}"


def _fmt_amt(x, dec, trailing=False, sym=""):
    s = f"{abs(x):,.2f}"
    if dec == ",":
        s = s.replace(",", "_").replace(".", ",").replace("_", ".")
    if x < 0:
        s = s + "-" if trailing else "-" + s
    return s + sym


def bank_rows(fmt_key="de"):
    """Raw CSV-like text rows exactly as a user would paste them (text, not numbers), plus two numeric rows."""
    cfg = BANK_FORMATS[fmt_key]
    f, dec = cfg["datefmt"], cfg["dec"]
    def A(x, **k):
        return _fmt_amt(x, dec, **k)
    bad_date = {"DD.MM.YYYY": "31.02.2026", "YYYY-MM-DD": "2026-02-31", "MM/DD/YYYY": "02/31/2026"}[f]
    ser = float((D(2026, 3, 16) - D(1899, 12, 30)).days)
    de = dec == ","
    rent = ("MIETE Büro", "März") if de else ("RENT office", "March")
    rows = [
        (_fmt_date(D(2026, 3, 2), f), A(-89.0), "CLOUDSOFT GMBH", "Abo März" if de else "Subscription March"),
        (_fmt_date(D(2026, 3, 5), f), A(2400.0), "Überweisung KUNDE Beispiel" if de else "Transfer CUSTOMER sample", "Rechnung 2026-0001" if de else "Invoice 2026-0001"),
        (_fmt_date(D(2026, 3, 6), f), A(-1200.0), *rent),
        (_fmt_date(D(2026, 3, 6), f), A(-1200.0), *rent),
        (_fmt_date(D(2026, 3, 9), f), A(-1234.56, sym=" EUR"), "BÜROBEDARF Müller" if de else "OFFICE SUPPLIES Miller", "Material"),
        (_fmt_date(D(2026, 3, 10), f), A(-12.5, trailing=True), "KONTOFUEHRUNG" if de else "ACCOUNT FEE", "Entgelt" if de else "Charge"),
        (_fmt_date(D(2026, 3, 11), f), A(150.0), '=HYPERLINK("http://example.invalid","x")', "unbekannt" if de else "unknown"),
        (bad_date, A(-10.0), "Fehlerdatum" if de else "Wrong date", "ungültiges Datum" if de else "invalid date"),
        (_fmt_date(D(2026, 3, 12), f), "abc", "Fehlerbetrag" if de else "Wrong amount", "kein Betrag" if de else "no amount"),
        (_fmt_date(D(2026, 3, 13), f), "-12,345" if de else "-12.345", "Drei Nachkommastellen" if de else "Three decimals", "Fehler" if de else "error"),
        (_fmt_date(D(2026, 3, 14), f, two=True), "-7,5" if de else "-7.5", "TANKSTELLE Nord" if de else "FUEL STATION North", "Diesel"),
        (ser, -45.0, "Tankstelle Süd" if de else "Fuel station South", "numerische Zellen" if de else "numeric cells"),
        (_fmt_date(D(2026, 3, 18), f), A(300.0), "MIETE Untervermietung" if de else "RENT sublet", "Einnahme ohne Regel" if de else "income without rule"),
    ]
    return [{"draw": a, "araw": b, "txt": c, "pur": d} for a, b, c, d in rows]


def bank_data_rows(ds, lang):
    """Bank sheet of the demo: built from the booked payments, income, expenses and cash movements, so the reconciliation matches.

    Adds the shared bank reference to the ledger rows (as the Import Assistant does) and two rows that are still open."""
    import v6
    ix = 0 if lang == "de" else 1
    acc = ("Geschäftskonto", "Business account")[ix]
    name = {k: v[ix] for k, v in v6.ASSIGN.items()}
    since = D(2026, 1, 1)
    out, invoices = [], {r["id"]: r for r in ds["invoices"]}

    def add(d, amt, text, purpose, kind, doc, src, key, cat="", rate=None, net=None):
        if d is None or d < since or d > ds["asof"] or not amt:
            return
        ref = f"{v6.IMPORT_PREFIX}D{len(out) + 1:05d}"
        src[key] = ref
        out.append({"date": d, "amt": round(amt, 2), "text": text, "purpose": purpose, "cat": cat, "rate": rate, "net": net, "status": "OK", "account": acc,
                    "cur": ds["currency"], "assign": name[kind], "doc": doc, "ref": ref})

    def gross(r):
        return _r2(Decimal(str(r["net"])) + Decimal(str(_r2(Decimal(str(r["net"])) * Decimal(str(r.get("rate") or 0))))))

    for p in ds["payments"]:
        sign = 1 if p["type"] in ("Zahlung", "Payment") else -1 if p["type"] in ("Rückerstattung", "Refund") else 0
        cust = invoices.get(p["inv"], {}).get("cust", "")
        add(p["date"], sign * p["amt"], cust, p["inv"], "pay", p["inv"], p, "bank")
    for r in ds["income"]:
        add(r["date"], gross(r), r.get("cust") or r["desc"], r["desc"], "inc", r["id"], r, "bank", r["cat"], r["rate"], r["net"])
    for r in ds["expense"]:
        add(r.get("paid"), -gross(r), r.get("supp") or r["desc"], r["desc"], "exp", r["id"], r, "bank", r["cat"], r["rate"], r["net"])
    for r in ds.get("cashm", []):
        add(r["date"], r["amt"], r["desc"], r["kind"], "cash", r["id"], r, "bank")
    for d, amt, text, purpose in ((D(2026, 9, 28), 238.0, ("Unbekannter Einzahler", "Unknown payer")[ix], ("Danke", "Thank you")[ix]),
                                  (D(2026, 9, 29), -59.5, ("Kartenzahlung 4711", "Card payment 4711")[ix], ("ohne Beleg", "no receipt")[ix])):
        out.append({"date": d, "amt": amt, "text": text, "purpose": purpose, "status": ("Prüfen", "Review")[ix], "note": ("keine Regel", "no rule")[ix], "account": acc,
                    "cur": ds["currency"], "assign": name["open"], "ref": f"{v6.IMPORT_PREFIX}D{len(out) + 1:05d}"})
    out.sort(key=lambda x: (x["date"], x["ref"]))
    for i, r in enumerate(out, 2):
        r["line"] = i
    ds.setdefault("v4", {})["accounts"] = [acc]
    return out


def _r2(x):
    return float(Decimal(str(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def pro_data(ds, lang):
    de = lang == "de"
    ty = VL.ty(lang)
    ce, ci = ds["cat_exp"], ds["cat_inc"]
    top, z = ds["rates"][-1], ds["rates"][0]
    words = ("CLOUDSOFT", "KUNDE", "MIETE", "KONTOFUEHRUNG", "TANKSTELLE", "BÜROBEDARF", "BEDARF") if de else ("CLOUDSOFT", "CUSTOMER", "RENT", "ACCOUNT FEE", "FUEL STATION", "OFFICE SUPPLIES", "SUPPLIES")
    notes = {0: "Software-Abo" if de else "Software subscription", 5: "steht vor BEDARF, weil die oberste Regel gilt" if de else "above SUPPLIES, because the topmost rule wins"}
    rules = [{"kw": w, "scope": ty[0 if i == 1 else 1], "cat": c, "rate": r, "note": notes.get(i, "")}
             for i, (w, c, r) in enumerate(zip(words, (ce[5], ci[0], ce[2], ce[9], ce[7], ce[8], ce[1]), (top, top, z, z, top, top, top), strict=True))]
    quote = {"type": "Angebot" if de else "Quote", "number": "AN-DEMO-001", "cust": ds["customers"][0]["name"], "date": D(2026, 10, 1),
             "note": "Beispielangebot, 30 Tage gültig (Textvorschlag)" if de else "Sample quote, valid 30 days (suggested text)",
             "lines": [{"desc": "Beratung" if de else "Consulting", "qty": 12.0, "price": 95.0, "rate": top},
                       {"desc": "Schulung" if de else "Training", "qty": 2.0, "price": 450.0, "rate": top},
                       {"desc": "Fachbuch" if de else "Textbook", "qty": 3.0, "price": 24.9, "rate": ds["rates"][1]}]}
    bdata = bank_data_rows(ds, lang)
    return {"accounts": ds.get("v4", {}).get("accounts", []), "bank": bank_rows("de" if de else "us"), "bdata": bdata, "bank_cfg": dict(BANK_FORMATS["de" if de else "us"]), "rules": rules,
            "dun_cfg": {"t": [7, 21, 35]}, "res_cfg": {"rate": 0.25, "held": 3000.0},
            "close_cfg": {"month": 3, "checks": [True, True, False, False]}, "quote_cfg": quote}


def use_bank_format(ds, fmt_key):
    ds["v4"]["bank"] = bank_rows(fmt_key)
    ds["v4"]["bank_cfg"] = dict(BANK_FORMATS[fmt_key])
    return ds


# ---------------------------------------------------------------- Ultimate modules (fictional demo data)
def ult_data(ds, lang):
    de = lang == "de"
    iv = VL.iv(lang)
    ce = ds["cat_exp"]
    top, z = ds["rates"][-1], ds["rates"][0]
    subs = [
        {"id": "A001", "name": "Cloud-Speicher" if de else "Cloud storage", "cat": ce[5], "net": 12.0, "rate": top, "iv": iv[0], "start": D(2025, 2, 10), "cancel": None, "notice": 30},
        {"id": "A002", "name": "Design-Software (Jahreslizenz)" if de else "Design software (annual)", "cat": ce[5], "net": 360.0, "rate": top, "iv": iv[3], "start": D(2025, 11, 20), "cancel": None, "notice": 60},
        {"id": "A003", "name": "Fachzeitschrift (quartalsweise)" if de else "Trade magazine (quarterly)", "cat": ce[4], "net": 45.0, "rate": z, "iv": iv[1], "start": D(2026, 1, 31), "cancel": None, "notice": 14},
        {"id": "A004", "name": "Altes Tool (gekündigt)" if de else "Old tool (cancelled)", "cat": ce[5], "net": 29.0, "rate": top, "iv": iv[0], "start": D(2024, 5, 15), "cancel": D(2026, 8, 31), "notice": 30},
        {"id": "A005", "name": "Coworking (ab 2027)" if de else "Coworking (from 2027)", "cat": ce[2], "net": 150.0, "rate": top, "iv": iv[0], "start": D(2027, 1, 1), "cancel": None, "notice": 30},
    ]
    fx = [{"code": "USD", "name": "US-Dollar" if de else "US dollar", "rate": 0.92, "rdate": D(2026, 9, 30)},
          {"code": "GBP", "name": "Pfund" if de else "Pound sterling", "rate": 1.16, "rdate": D(2026, 9, 30)},
          {"code": "CHF", "name": "Franken" if de else "Swiss franc", "rate": 1.05, "rdate": D(2026, 9, 30)}]
    conv = [{"amt": 1000.0, "cur": "USD"}, {"amt": 250.5, "cur": "GBP"}, {"amt": -80.0, "cur": "CHF"}, {"amt": 10.0, "cur": "XXX"}, {"amt": 55.0, "cur": ""}]
    sc = [{"name": "Basis" if de else "Base case", "chg": 0.0, "delay": 0, "cost": 0.0},
          {"name": "Umsatz −20 %" if de else "Revenue −20%", "chg": -0.2, "delay": 0, "cost": 0.0},
          {"name": "Kunden zahlen 60 Tage später" if de else "Customers pay 60 days late", "chg": 0.0, "delay": 60, "cost": 0.0},
          {"name": "Kombination" if de else "Combined", "chg": -0.3, "delay": 45, "cost": 0.1}]
    return {"loan": {"principal": 50000.0, "rate": 0.06, "months": 60, "start": D(2026, 10, 1)},
            "pers": {"gross": 3200.0, "months": 12.5, "addon": 0.21, "other": 800.0, "hours": 40.0, "weeks": 46.0, "prod": 0.8},
            "invest": {"outlay": 20000.0, "rate": 0.08, "cashflows": [4000.0, 6000.0, 8000.0, 8000.0, 5000.0]},
            "stress": {"cash": 25000.0, "rev": 18000.0, "fixed": 7500.0, "var": 0.35, "reserve": 5000.0, "scenarios": sc},
            "subs": subs, "fx": fx, "conv": conv}
