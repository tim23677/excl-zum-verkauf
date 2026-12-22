"""V5 Professional modules: value-only bank data sheet, bank analysis and company health.

Callers: build.py (tiers pro/ultimate). Bank rows arrive as values from the offline Import Assistant,
so these sheets need a fixed number of formulas regardless of the number of transactions.
No IFERROR: every division is guarded explicitly, so real errors stay visible.
"""
import datetime as dt

import config as C
import fw
from core import cash_in, cash_out, expenses, revenue
from v4 import V, sheet_head

FIRST = 6                       # first data row (1-based) on the bank data sheet
MAXROWS = 500000
CATS = 15                       # category slots per direction
ACCTS = 8                       # account slots on the bank analysis sheet


def rng(b, col):
    return f"{b.sref('bdata')}!${col}${FIRST}:${col}${FIRST + MAXROWS - 1}"


def literal(ref):
    """A cell used as SUMIFS/COUNTIFS text criterion: *, ? and ~ in account names must not act as wildcards."""
    return f'SUBSTITUTE(SUBSTITUTE(SUBSTITUTE({ref},"~","~~"),"*","~*"),"?","~?")'


def box(b, **kw):
    base = dict(border=1, border_color=C.MID, bg_color=C.LIGHT)
    base.update(kw)
    return b.f(**base)


def build_bank_data(b):
    L = b.L
    ws = sheet_head(b, "bdata", C.EMERALD, "Bankdaten (Werte aus dem Import-Assistenten)", "Bank Data (values from the Import Assistant)",
                    "Import-Assistent (HTML-Datei) öffnen, Bank-CSV prüfen, „Für Blatt Bankdaten kopieren“, hier in A6 (bzw. die erste freie Zeile) einfügen. Keine Formeln, Platz für 500.000 Zeilen.",
                    "Open the Import Assistant (HTML file), check the bank CSV, choose “Copy for sheet Bank Data” and paste here into A6 (or the first free row). No formulas, room for 500,000 rows.",
                    10, nav=("start", "brep", "bank"))
    head = [L("Datum", "Date"), L("Betrag", "Amount"), L("Buchungstext", "Booking text"), L("Verwendungszweck", "Purpose"), L("Kategorie", "Category"),
            L("Steuersatz", "Tax rate"), L("Netto", "Net"), "Status", L("Hinweis", "Note"), L("Zeile", "Line"),
            L("Konto", "Account"), L("Originalbetrag", "Original amount"), L("Währung", "Currency"), L("Kurs", "Rate")]
    widths = [13, 15, 34, 44, 24, 11, 14, 10, 36, 8, 22, 15, 9, 11]
    date_nf = "dd.mm.yyyy" if b.lang == "de" else "yyyy-mm-dd"
    fmts = [b.f(num_format=date_nf), b.f(num_format=fw.MONEY), None, None, None, b.f(num_format="0.0%"), b.f(num_format=fw.MONEY), None, None, None,
            None, b.f(num_format=fw.MONEY), None, b.f(num_format="0.000000")]
    for j, (h, w) in enumerate(zip(head, widths, strict=False)):
        ws.set_column(j, j, w, fmts[j])
        ws.write_string(FIRST - 2, j, h, b.F["th"])
    rows = V(b, "bdata", [])
    ok, review = "OK", L("Prüfen", "Review")
    for i, r in enumerate(rows):
        row = FIRST - 1 + i
        ws.write_datetime(row, 0, dt.datetime.combine(r["date"], dt.time()), fmts[0])
        ws.write_number(row, 1, r["amt"], fmts[1])
        for j, key in ((2, "text"), (3, "purpose"), (4, "cat")):
            if r.get(key):
                ws.write_string(row, j, r[key])
        if r.get("rate") is not None:
            ws.write_number(row, 5, r["rate"], fmts[5])
            ws.write_number(row, 6, r["net"], fmts[6])
        ws.write_string(row, 7, review if r.get("note") or not r.get("cat") else ok)
        if r.get("note"):
            ws.write_string(row, 8, r["note"])
        if r.get("account"):
            ws.write_string(row, 10, r["account"])
        if r.get("cur"):
            ws.write_number(row, 11, r["orig"], fmts[11])
            ws.write_string(row, 12, r["cur"])
            ws.write_number(row, 13, r["fx"], fmts[13])
    ws.autofilter(FIRST - 2, 0, FIRST - 2 + MAXROWS, len(head) - 1)  # whole paste area
    ws.freeze_panes(FIRST - 1, 0)
    b.page(ws, landscape=True, repeat=(FIRST - 2, FIRST - 2))


def build_bank_report(b):
    L = b.L
    ws = sheet_head(b, "brep", C.NAVY2, "Bankauswertung", "Bank Analysis",
                    "Monats- und Kategoriensummen aus dem Blatt Bankdaten für das gewählte Jahr. Reine Kontosicht (brutto) – keine Buchhaltung.",
                    "Monthly and category totals from the Bank Data sheet for the selected year. Cash view (gross) – not bookkeeping.",
                    6, nav=("start", "bdata", "dash"))
    F = b.F
    money = box(b, num_format=fw.MONEY)
    total = box(b, num_format=fw.MONEY, bold=True)
    num = box(b, num_format="0")
    txt = box(b)
    inp = b.f(bg_color=C.PALE_YEL, border=1, border_color=C.MID, locked=False, num_format="0")
    d, amt, cat, note = rng(b, "A"), rng(b, "B"), rng(b, "E"), rng(b, "I")
    ws.set_column(0, 0, 34)
    ws.set_column(1, 5, 18)
    acct_col = rng(b, "K")
    # "<>§§" matches every row including blank account cells; "=name" matches exactly one account
    acct = f'{acct_col},IF($D$4="","<>§§","="&{literal("$D$4")})'
    ws.write(3, 0, L("Jahr (gelb = änderbar)", "Year (yellow = editable)"), F["lab"])
    b.wf(ws, "B4", "=BC_Year", inp, reg="brep_year")
    ws.write(3, 2, L("Konto (leer = alle)", "Account (empty = all)"), F["lab"])
    pick = b.f(bg_color=C.PALE_YEL, border=1, border_color=C.MID, locked=False)
    chosen = V(b, "brep_account", "")
    if chosen:
        ws.write_string(3, 3, chosen, pick)
    else:
        ws.write_blank(3, 3, None, pick)
    for j, h in enumerate([L("Monat", "Month"), L("Einnahmen", "Income"), L("Ausgaben", "Expenses"), L("Saldo", "Balance"), L("Buchungen", "Transactions")]):
        ws.write(5, j, h, F["th"])
    for m in range(1, 13):
        x = 6 + m
        s, e = f"DATE($B$4,BC_FYMonth+{m - 1},1)", f"DATE($B$4,BC_FYMonth+{m},1)"
        crit = f'{d},">="&{s},{d},"<"&{e},{acct}'
        b.wf(ws, f"A{x}", f"={b.mlabel(s)}", txt)
        b.wf(ws, f"B{x}", f'=SUMIFS({amt},{crit},{amt},">0")', money, reg=f"brep_in{m}")
        b.wf(ws, f"C{x}", f'=-SUMIFS({amt},{crit},{amt},"<0")', money, reg=f"brep_out{m}")
        b.wf(ws, f"D{x}", f"=B{x}-C{x}", money, reg=f"brep_bal{m}")
        b.wf(ws, f"E{x}", f"=COUNTIFS({crit})", num, reg=f"brep_cnt{m}")
    ws.write(18, 0, L("Summe Jahr", "Year total"), total)
    for col, key in (("B", "in"), ("C", "out"), ("D", "bal")):
        b.wf(ws, f"{col}19", f"=SUM({col}7:{col}18)", total, reg=f"brep_{key}_sum")
    b.wf(ws, "E19", "=SUM(E7:E18)", box(b, num_format="0", bold=True), reg="brep_cnt_sum")

    # completeness checks: pasted text instead of real numbers/dates would be silently ignored by SUMIFS
    ws.write(20, 0, L("Kontrolle der Daten", "Data check"), F["sec"])
    checks = [
        (L("Zeilen im Blatt Bankdaten", "Rows on the Bank Data sheet"), f"=COUNTA({d})", "brep_rows"),
        (L("davon Datum nicht lesbar (Text)", "of which date not readable (text)"), f"=COUNTA({d})-COUNT({d})", "brep_baddate"),
        (L("davon Betrag nicht lesbar (Text/leer)", "of which amount not readable (text/blank)"), f"=COUNTA({d})-COUNT({amt})", "brep_badamt"),
        (L("ohne Kategorie", "without category"), f"=COUNTA({d})-COUNTA({cat})", "brep_nocat"),
        (L("in Fremdwährung (umgerechnet)", "in foreign currency (converted)"), f'=COUNTIF({rng(b, "M")},"?*")', "brep_fx"),
        (L("als mögliche Dublette markiert", "flagged as possible duplicate"), f'=COUNTIF({note},"*{L("Dublette", "duplicate")}*")', "brep_dup"),
    ]
    for i, (lab, f, reg) in enumerate(checks):
        x = 22 + i
        ws.write(x - 1, 0, lab, txt)
        b.wf(ws, f"B{x}", f, num, reg=reg)
    ws.conditional_format("B23:B24", {"type": "cell", "criteria": "!=", "value": 0, "format": F["red"]})

    # category tables
    r = 28
    for key, lst, title, sign in (("ci", "lst_CatInc", L("Einnahmen je Kategorie", "Income by category"), ">0"),
                                  ("ce", "lst_CatExp", L("Ausgaben je Kategorie", "Expenses by category"), "<0")):
        minus = "-" if sign == "<0" else ""
        ws.write(r, 0, title, F["th"])
        ws.write(r, 1, L("Betrag im Jahr", "Amount in year"), F["th"])
        first = r + 2
        for i in range(1, CATS + 1):
            x = r + 1 + i
            b.wf(ws, f"A{x}", f'=IF(ROWS({lst})<{i},"",IF(INDEX({lst},{i})="","",INDEX({lst},{i})))', txt)
            b.wf(ws, f"B{x}", f'=IF(A{x}="",0,{minus}SUMIFS({amt},{cat},A{x},{d},">="&DATE($B$4,BC_FYMonth,1),{d},"<"&DATE($B$4+1,BC_FYMonth,1),{acct},{amt},"{sign}"))', money, reg=f"brep_{key}{i}")
        last = r + 1 + CATS
        ws.write(last, 0, L("übrige / ohne Kategorie", "other / no category"), txt)
        col = "B19" if sign == ">0" else "C19"
        b.wf(ws, f"B{last + 1}", f"={col}-SUM(B{first}:B{last})", money, reg=f"brep_{key}_other")
        r = last + 3

    # per account: the names are inputs, so any account label from the import can be listed
    ws.write(r, 0, L("Konto (gelb = änderbar)", "Account (yellow = editable)"), F["th"])
    for j, h in enumerate([L("Einnahmen", "Income"), L("Ausgaben", "Expenses"), L("Saldo", "Balance"), L("Buchungen", "Transactions")]):
        ws.write(r, 1 + j, h, F["th"])
    names = []
    for row in V(b, "bdata", []):
        if row.get("account") and row["account"] not in names:
            names.append(row["account"])
    year = f'{d},">="&DATE($B$4,BC_FYMonth,1),{d},"<"&DATE($B$4+1,BC_FYMonth,1)'
    first = r + 2
    for i in range(1, ACCTS + 1):
        x = r + 1 + i
        if i <= len(names):
            ws.write_string(x - 1, 0, names[i - 1], pick)
        else:
            ws.write_blank(x - 1, 0, None, pick)
        who = f'{acct_col},"="&{literal(f"$A{x}")}'
        # a name typed twice is counted once, in its first row
        skip = f'$A{x}=""' if i == 1 else f'OR($A{x}="",COUNTIF($A${first}:$A{x - 1},{literal(f"$A{x}")})>0)'
        b.wf(ws, f"B{x}", f'=IF({skip},0,SUMIFS({amt},{year},{who},{amt},">0"))', money, reg=f"brep_acct{i}_in")
        b.wf(ws, f"C{x}", f'=IF({skip},0,-SUMIFS({amt},{year},{who},{amt},"<0"))', money, reg=f"brep_acct{i}_out")
        b.wf(ws, f"D{x}", f"=B{x}-C{x}", money, reg=f"brep_acct{i}_bal")
        b.wf(ws, f"E{x}", f'=IF({skip},0,COUNTIFS({year},{who}))', num, reg=f"brep_acct{i}_cnt")
    last = r + 1 + ACCTS
    ws.write(last, 0, L("übrige / ohne Konto", "other / no account"), txt)
    for col, total_cell in (("B", f'SUMIFS({amt},{year},{amt},">0")'), ("C", f'-SUMIFS({amt},{year},{amt},"<0")'), ("E", f"COUNTIFS({year})")):
        key = {"B": "in", "C": "out", "E": "cnt"}[col]
        b.wf(ws, f"{col}{last + 1}", f"={total_cell}-SUM({col}{first}:{col}{last})", num if col == "E" else money, reg=f"brep_acct_other_{key}")
    b.wf(ws, f"D{last + 1}", f"=B{last + 1}-C{last + 1}", money, reg="brep_acct_other_bal")
    b.page(ws, landscape=False)
    b.protect(ws)


def build_health(b):
    L = b.L
    ws = sheet_head(b, "health", C.EMERALD, "Unternehmensgesundheit", "Company Health",
                    "Liquiditätsreichweite, Zahlungsziele, Abhängigkeiten und Warnungen zum Stichtag. Grenzwerte sind gelb und änderbar. Orientierungshilfe, keine Beratung.",
                    "Cash runway, payment periods, concentration and warnings at the as-of date. Thresholds are yellow and editable. Guidance only, not advice.",
                    4, nav=("start", "dash", "liq", "rec"))
    F = b.F
    inv, exp, cust = b.TT["tblInv"], b.TT["tblExp"], b.TT["tblCust"]
    money = box(b, num_format=fw.MONEY)
    pct = box(b, num_format="0.0%", align="right")
    days = box(b, num_format="0.0", align="right")
    txt = box(b, text_wrap=True)
    ws.set_column(0, 0, 62)
    ws.set_column(1, 1, 20)
    ws.set_column(2, 2, 18)
    ws.set_column(3, 3, 60)
    undefined = L("nicht berechenbar", "not defined")
    liq = b.sref("liq")
    s3, e3 = "(EOMONTH(BC_AsOf,-4)+1)", "EOMONTH(BC_AsOf,-1)"
    s90 = "(BC_AsOf-89)"
    ytd_rev, ytd_exp = revenue(b, "BC_FYStart", "BC_YTD"), expenses(b, "BC_FYStart", "BC_YTD")
    revc = cust.c("rev")
    top5 = "+".join(f"IF(COUNT({revc})>={k},LARGE({revc},{k}),0)" for k in range(1, 6))
    inv90 = f'SUMIFS({inv.c("gross")},{inv.c("cnt")},1,{inv.c("date")},">="&{s90},{inv.c("date")},"<="&BC_AsOf)'
    exp90 = f'SUMIFS({exp.c("gross")},{exp.c("date")},">="&{s90},{exp.c("date")},"<="&BC_AsOf)'

    rows = [
        ("sec", L("Liquidität", "Liquidity")),
        ("h_cash", L("Kassen-/Bankbestand", "Cash/bank balance"), f"={liq}!B5", money),
        ("h_in3", L("Ø Einzahlungen je Monat (letzte 3 volle Monate)", "Avg. cash in per month (last 3 full months)"), f"=({cash_in(b, s3, e3)})/3", money),
        ("h_out3", L("Ø Auszahlungen je Monat (letzte 3 volle Monate)", "Avg. cash out per month (last 3 full months)"), f"=({cash_out(b, s3, e3)})/3", money),
        ("h_runway", L("Reichweite in Monaten, falls der Netto-Abfluss anhält", "Runway in months if the net outflow continues"), None, days),
        ("h_wc", L("Forderungen − Verbindlichkeiten (Handels-Working-Capital)", "Receivables − payables (trade working capital)"), f"={liq}!B6-{liq}!B7", money),
        ("sec", L("Zahlungsziele", "Payment periods")),
        ("h_dso", L("Forderungslaufzeit in Tagen (offen ÷ Rechnungsbrutto der letzten 90 Tage × 90)", "Days sales outstanding (open ÷ gross invoiced in last 90 days × 90)"),
         f'=IF({inv90}<=0,"{undefined}",{liq}!B6/{inv90}*90)', days),
        ("h_dpo", L("Verbindlichkeitenlaufzeit in Tagen (offen ÷ Ausgaben brutto der letzten 90 Tage × 90)", "Days payables outstanding (open ÷ gross expenses in last 90 days × 90)"),
         f'=IF({exp90}<=0,"{undefined}",{liq}!B7/{exp90}*90)', days),
        ("h_overdue", L("Anteil überfälliger Forderungen", "Share of overdue receivables"),
         f'=IF(SUM({inv.c("open")})<=0,0,SUMIFS({inv.c("open")},{inv.c("dover")},">0")/SUM({inv.c("open")}))', pct),
        ("sec", L("Ergebnis und Abhängigkeit", "Result and concentration")),
        ("h_margin", L("Ergebnismarge im Berichtsjahr bis Stichtag (netto)", "Profit margin, reporting year to date (net)"),
         f'=IF(({ytd_rev})<=0,"{undefined}",(({ytd_rev})-({ytd_exp}))/({ytd_rev}))', pct),
        ("h_top1", L("Anteil des größten Kunden am kundenbezogenen Umsatz (Berichtsjahr)", "Largest customer share of customer-linked revenue (reporting year)"),
         f'=IF(SUM({revc})<=0,"{undefined}",MAX({revc})/SUM({revc}))', pct),
        ("h_top5", L("Anteil der fünf größten Kunden am kundenbezogenen Umsatz", "Five largest customers' share of customer-linked revenue"),
         f'=IF(SUM({revc})<=0,"{undefined}",({top5})/SUM({revc}))', pct),
    ]
    cells, r = {}, 3
    for row in rows:
        if row[0] == "sec":
            ws.merge_range(r, 0, r, 3, row[1], F["sec"])
        else:
            key, label, formula, fmt = row
            cells[key] = f"B{r + 1}"
            if formula is None:   # runway refers to the two average rows above
                formula = (f'=IF({cells["h_in3"]}>={cells["h_out3"]},"{L("kein Netto-Abfluss", "no net outflow")}",'
                           f'MAX(0,{cells["h_cash"]})/({cells["h_out3"]}-{cells["h_in3"]}))')
            ws.write(r, 0, label, txt)
            b.wf(ws, cells[key], formula, fmt, reg=key)
        r += 1
    b.money_cf(ws, 4, 1, 8, 1)

    r += 1
    for j, h in enumerate([L("Warnung", "Warning"), L("Grenzwert", "Threshold"), "Status", L("Was tun?", "What to do?")]):
        ws.write(r, j, h, F["th"])
    warn, ok = L("WARNUNG", "WARNING"), "OK"
    warnings = [
        ("w_runway", L("Liquiditätsreichweite unter (Monate)", "Cash runway below (months)"), 3, "0.0",
         lambda t: f"AND(ISNUMBER({cells['h_runway']}),N({cells['h_runway']})<{t})",
         L("Einzahlungen beschleunigen, Ausgaben prüfen, Finanzierung früh klären.", "Speed up collections, review costs, arrange funding early.")),
        ("w_overdue", L("Überfällige Forderungen über", "Overdue receivables above"), 0.25, "0%",
         lambda t: f"{cells['h_overdue']}>{t}", L("Mahnübersicht öffnen und nachfassen.", "Open the dunning overview and follow up.")),
        ("w_top1", L("Größter Kunde über", "Largest customer above"), 0.4, "0%",
         lambda t: f"AND(ISNUMBER({cells['h_top1']}),N({cells['h_top1']})>{t})", L("Abhängigkeit verringern, weitere Kunden aufbauen.", "Reduce dependency, win more customers.")),
        ("w_margin", L("Ergebnismarge unter", "Profit margin below"), 0.0, "0%",
         lambda t: f"AND(ISNUMBER({cells['h_margin']}),N({cells['h_margin']})<{t})", L("Preise und größte Kostenarten prüfen.", "Review prices and the largest cost categories.")),
        ("w_cover", L("Bestand deckt Fälligkeiten der nächsten 30 Tage weniger als (Faktor)", "Cash covers payables due in 30 days less than (factor)"), 1.0, "0.0",
         lambda t: f"AND({liq}!B11>0,{liq}!B5<{liq}!B11*{t})", L("Zahlungsreihenfolge planen, mit Lieferanten sprechen.", "Plan payment order, talk to suppliers.")),
    ]
    for i, (key, label, threshold, nf, cond, hint) in enumerate(warnings):
        x = r + 2 + i
        ws.write(x - 1, 0, label, txt)
        ws.write_number(x - 1, 1, threshold, b.f(bg_color=C.PALE_YEL, border=1, border_color=C.MID, locked=False, num_format=nf))
        b.wf(ws, f"C{x}", f'=IF({cond(f"B{x}")},"{warn}","{ok}")', box(b, bold=True, align="center"), reg=key)
        ws.write(x - 1, 3, hint, txt)
    rg = f"C{r + 2}:C{r + 1 + len(warnings)}"
    ws.conditional_format(rg, {"type": "cell", "criteria": "==", "value": f'"{warn}"', "format": F["red"]})
    b.page(ws, landscape=True)
    b.protect(ws)


def build(b):
    build_bank_data(b)
    build_bank_report(b)
    build_health(b)
