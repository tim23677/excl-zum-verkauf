"""V6 modules: start page, cash movements, bank data with assignment, bank reconciliation, alert panel.

Data flow (no double counting):
- Revenue comes only from Income and Invoices, expenses only from Expenses.
- The bank sheet is evidence, not a ledger: its rows never feed revenue, expenses or cash.
- Cash movements (private, loans, tax payments, transfers) change cash but never the result.
- Rows taken over by the Import Assistant carry the same bank reference ("IMP-...") in the ledger and on the bank sheet;
  the reconciliation block compares both control totals.
"""
import datetime as dt

from v4 import V, lst_dv, sheet_head

import config as C
import fw
from core import msg
from fw import HDR, Col, Table

FIRST = 6                        # first data row (1-based) on the bank data sheet
LAST = 1048576                   # last row of an .xlsx sheet: nothing below the range can be ignored
CAPACITY = LAST - FIRST + 1
CATS = 15                        # category slots per direction
ACCOUNTS = 5                     # account slots in the bank analysis
IMPORT_PREFIX = "IMP-"

KINDS = [("Privateinlage", "Private contribution"), ("Privatentnahme", "Private withdrawal"), ("Darlehen erhalten", "Loan received"),
         ("Darlehen Tilgung", "Loan repayment"), ("Steuerzahlung", "Tax payment"), ("Steuererstattung", "Tax refund"),
         ("Interner Transfer", "Internal transfer"), ("Sonstige Geldbewegung", "Other cash movement")]
TRANSFER = 6                     # index of the internal transfer: never counted as cash flow
ASSIGN = {"pay": ("Rechnungszahlung", "Invoice payment"), "inc": ("Einnahme", "Income"), "exp": ("Ausgabe", "Expense"),
          "cash": ("Geldbewegung", "Cash movement"), "open": ("Offen", "Open"), "skip": ("Ignoriert", "Ignored")}
BANK_COLUMNS = [  # key, de, en, width
    ("date", "Datum", "Date", 12), ("amt", "Betrag", "Amount", 14), ("text", "Buchungstext", "Booking text", 32),
    ("purpose", "Verwendungszweck", "Purpose", 42), ("cat", "Kategorie", "Category", 22), ("rate", "Steuersatz", "Tax rate", 10),
    ("net", "Netto", "Net", 13), ("status", "Status", "Status", 10), ("note", "Hinweis", "Note", 34), ("line", "Zeile", "Line", 8),
    ("txid", "Transaktions-ID", "Transaction ID", 20), ("account", "Konto", "Account", 24), ("cur", "Währung", "Currency", 10),
    ("assign", "Zuordnung", "Assignment", 18), ("doc", "Beleg", "Document", 20), ("ref", "Bankreferenz", "Bank reference", 18),
    ("e2e", "End-to-End-ID", "End-to-end ID", 22), ("bankref", "Referenz der Bank", "Reference of the bank", 22)]


def lang_ix(b):
    return 0 if b.lang == "de" else 1


def kinds(b):
    return [k[lang_ix(b)] for k in KINDS]


def assign(b, key):
    return ASSIGN[key][lang_ix(b)]


def rng(b, key):
    col = fw.xl_col_to_name([c[0] for c in BANK_COLUMNS].index(key))
    return f"{b.sref('bdata')}!${col}${FIRST}:${col}${LAST}"


def box(b, **kw):
    base = {"border": 1, "border_color": C.MID, "bg_color": C.LIGHT}
    base.update(kw)
    return b.f(**base)


# =============================================================== schema
def extend_schema(b):
    """Table of cash movements that are neither income nor expense."""
    ks = kinds(b)

    def check(T):
        r = T.r
        blank = f'AND({r("id")}="",{r("date")}="",{r("amt")}="")'
        inflow, outflow = f'OR({r("kind")}="{ks[0]}",{r("kind")}="{ks[2]}",{r("kind")}="{ks[5]}")', f'OR({r("kind")}="{ks[1]}",{r("kind")}="{ks[3]}",{r("kind")}="{ks[4]}")'
        parts = [
            msg(b, f'{r("id")}=""', "q_noid"),
            msg(b, f'AND({r("id")}<>"",COUNTIF({T.c("id")},{r("id")})>1)', "q_dupid"),
            f'IF(NOT(ISNUMBER({r("date")})),"{b.t("q_nodate")}; ",IF(OR({r("date")}<DATE(2000,1,1),{r("date")}>DATE(2100,12,31)),"{b.t("q_baddate")}; ",""))',
            msg(b, f'ISNA(MATCH({r("kind")},{{{",".join(chr(34) + k + chr(34) for k in ks)}}},0))', "q_badtype"),
            f'IF(OR(NOT(ISNUMBER({r("amt")})),N({r("amt")})=0),"{b.L("Betrag fehlt/0", "Amount missing/0")}; ","")',
            msg(b, f'OR(AND({inflow},N({r("amt")})<0),AND({outflow},N({r("amt")})>0))', "q_sign"),
            msg(b, f'NOT(_xlfn.ISFORMULA({r("eff")}))', "q_formula"),
        ]
        return f'=IF({blank},"",{"&".join(parts)})'

    b.TT["tblCash"] = Table(b, "tblCash", "cashm", [
        Col("id", "ID", "ID", "id", 11),
        Col("date", "Datum", "Date", "date", 12, dv=b.dv_date()),
        Col("kind", "Art", "Type", "text", 24, dv=lambda bb, T: lst_dv(ks)),
        Col("desc", "Beschreibung", "Description", "text", 38),
        Col("amt", "Betrag (+ Zugang, − Abgang)", "Amount (+ in, − out)", "money", 18, dv=lambda bb, T: bb.dv_dec(-1e9, 1e9)),
        Col("account", "Konto", "Account", "text", 24),
        Col("bank", "Bankreferenz", "Bank reference", "text", 18),
        Col("eff", "Wirkung auf Kasse/Bank", "Cash effect", "c_money", 16, f=lambda T: f'=IF({T.r("kind")}="{ks[TRANSFER]}",0,N({T.r("amt")}))'),
        Col("chk", "Prüfung", "Check", "c_text", 38, f=check),
    ])


def build_cash(b):
    T = b.TT["tblCash"]
    n = len(T.cols)
    ws = sheet_head(b, "cashm", C.EMERALD, "Geldbewegungen ohne Ergebniswirkung", "Cash Movements without Effect on the Result",
                    "Privateinlagen und -entnahmen, Darlehen, Steuerzahlungen und Umbuchungen. Sie ändern den Kassenbestand, aber nie Umsatz oder Ausgaben. Interne Transfers zählen nicht als Geldfluss.",
                    "Private contributions and withdrawals, loans, tax payments and transfers. They change cash but never revenue or expenses. Internal transfers are not counted as cash flow.",
                    n, nav=("start", "dash", "liq", "dq"))
    ws.merge_range(3, 0, 3, n - 1, b.L("Zugang mit positivem, Abgang mit negativem Betrag erfassen. Zinsen und Gebühren gehören zu den Ausgaben.",
                                       "Enter inflows as positive and outflows as negative amounts. Interest and fees belong to expenses."), b.F["help"])
    first, last = b.table(ws, T, b.ds.get("cashm", []), min_rows=1)
    ws.freeze_panes(HDR + 1, 2)
    chk = T.letter("chk")
    ws.conditional_format(first, 0, last, n - 1, {"type": "formula", "criteria": f'=LEN(${chk}{first + 1})>0', "format": b.F["red"]})
    b.page(ws, landscape=True, repeat=(HDR, HDR))


# =============================================================== bank data (values only)
def build_bank_data(b):
    L, ix = b.L, lang_ix(b)
    ws = sheet_head(b, "bdata", C.EMERALD, "Bankdaten (Werte aus dem Import-Assistenten)", "Bank Data (values from the Import Assistant)",
                    "Der Import-Assistent schreibt geprüfte Bankumsätze hierher – direkt in eine Kopie Ihrer Mappe oder über Kopieren und Einfügen ab Zelle A6. Nur Werte, keine Formeln.",
                    "The Import Assistant writes checked bank transactions here – directly into a copy of your workbook or by copy and paste from cell A6. Values only, no formulas.",
                    10, nav=("start", "brep", "rules"))
    date_nf = "dd.mm.yyyy" if b.lang == "de" else "yyyy-mm-dd"
    fmts = {"date": b.f(num_format=date_nf), "amt": b.f(num_format=fw.MONEY), "rate": b.f(num_format="0.0%"), "net": b.f(num_format=fw.MONEY), "line": b.f(num_format="0")}
    keys = [c[0] for c in BANK_COLUMNS]
    for j, (key, de, en, width) in enumerate(BANK_COLUMNS):
        ws.set_column(j, j, width, fmts.get(key))
        ws.write_string(FIRST - 2, j, (de, en)[ix], b.F["th"])
    ws.set_row(FIRST - 2, 26)
    rows = V(b, "bdata", [])
    for i, r in enumerate(rows):
        for j, key in enumerate(keys):
            v = r.get(key)
            if v is None or v == "":
                continue
            if isinstance(v, dt.date):
                ws.write_datetime(FIRST - 1 + i, j, dt.datetime.combine(v, dt.time()), fmts[key])
            elif isinstance(v, (int, float)):
                ws.write_number(FIRST - 1 + i, j, v, fmts.get(key))
            else:
                ws.write_string(FIRST - 1 + i, j, v)
    ws.autofilter(FIRST - 2, 0, FIRST - 2 + max(len(rows), 1), len(keys) - 1)
    ws.freeze_panes(FIRST - 1, 2)
    b.page(ws, landscape=True, repeat=(FIRST - 2, FIRST - 2))
    ws.write(2, 4, L("Platz für 1.048.571 Umsätze (Excel-Grenze)", "Room for 1,048,571 transactions (Excel limit)"), b.F["small"])


# =============================================================== bank analysis and reconciliation
def build_bank_report(b):
    L = b.L
    ws = sheet_head(b, "brep", C.NAVY2, "Bankauswertung und Abgleich", "Bank Analysis and Reconciliation",
                    "Kontosicht (brutto) je Monat, Zuordnung, Konto und Kategorie. Die Bankdaten sind Nachweis, kein zusätzlicher Umsatz: Ergebnis und Kassenbestand kommen nur aus den Buchungstabellen.",
                    "Account view (gross) by month, assignment, account and category. Bank data is evidence, not additional revenue: result and cash come from the ledger tables only.",
                    10, nav=("start", "bdata", "cashm", "dash"))
    F = b.F
    money, total = box(b, num_format=fw.MONEY), box(b, num_format=fw.MONEY, bold=True)
    num, txt = box(b, num_format="#,##0"), box(b, text_wrap=True)
    inp = b.f(bg_color=C.PALE_YEL, border=1, border_color=C.MID, locked=False, num_format="0")
    inp_t = b.f(bg_color=C.PALE_YEL, border=1, border_color=C.MID, locked=False)
    d, amt, cat, note, asg, acc, cur = (rng(b, k) for k in ("date", "amt", "cat", "note", "assign", "account", "cur"))
    ws.set_column(0, 0, 40)
    ws.set_column(1, 5, 16)
    ws.set_column(6, 9, 14)
    ws.write(3, 0, L("Berichtsjahr (gelb = änderbar)", "Reporting year (yellow = editable)"), F["lab"])
    b.wf(ws, "B4", "=BC_Year", inp, reg="brep_year")
    for j, h in enumerate([L("Monat", "Month"), L("Eingänge", "Money in"), L("Ausgänge", "Money out"), L("Saldo", "Balance"), L("Buchungen", "Transactions")]):
        ws.write(5, j, h, F["th"])
    y0 = "DATE($B$4,BC_FYM,1)"
    for m in range(1, 13):
        x = 6 + m
        crit = f'{d},">="&EDATE({y0},{m - 1}),{d},"<"&EDATE({y0},{m})'
        b.wf(ws, f"A{x}", "=" + b.month_name(m), txt)
        b.wf(ws, f"B{x}", f'=SUMIFS({amt},{crit},{amt},">0")', money, reg=f"brep_in{m}")
        b.wf(ws, f"C{x}", f'=-SUMIFS({amt},{crit},{amt},"<0")', money, reg=f"brep_out{m}")
        b.wf(ws, f"D{x}", f"=B{x}-C{x}", money, reg=f"brep_bal{m}")
        b.wf(ws, f"E{x}", f"=COUNTIFS({crit})", num, reg=f"brep_cnt{m}")
    ws.write(18, 0, L("Summe Jahr", "Year total"), total)
    for col, key in (("B", "in"), ("C", "out"), ("D", "bal")):
        b.wf(ws, f"{col}19", f"=SUM({col}7:{col}18)", total, reg=f"brep_{key}_sum")
    b.wf(ws, "E19", "=SUM(E7:E18)", box(b, num_format="#,##0", bold=True), reg="brep_cnt_sum")

    # ---- assignment and control totals (all rows of the sheet, independent of the year)
    ws.merge_range(20, 0, 20, 3, L("Zuordnung aller Umsätze im Blatt Bankdaten", "Assignment of all transactions on the Bank Data sheet"), F["sec"])
    for j, h in enumerate([L("Zuordnung", "Assignment"), L("Anzahl", "Count"), L("Summe", "Sum")]):
        ws.write(21, j, h, F["th"])
    order = ("pay", "inc", "exp", "cash", "skip")
    for i, k in enumerate(order):
        x = 23 + i
        ws.write(x - 1, 0, assign(b, k), txt)
        b.wf(ws, f"B{x}", f'=COUNTIF({asg},A{x})', num, reg=f"bx_n_{k}")
        b.wf(ws, f"C{x}", f'=SUMIFS({amt},{asg},A{x})', money, reg=f"bx_s_{k}")
    ws.write(27, 0, L("Offen – noch nicht zugeordnet", "Open – not assigned yet"), txt)
    b.wf(ws, "B28", f"=COUNTA({d})-SUM(B23:B27)", num, reg="bx_n_open")
    b.wf(ws, "C28", f"=SUM({amt})-SUM(C23:C27)", money, reg="bx_s_open")
    ws.write(28, 0, L("Summe Bankdaten", "Total bank data"), total)
    b.wf(ws, "B29", "=SUM(B23:B28)", box(b, num_format="#,##0", bold=True), reg="bx_n_all")
    b.wf(ws, "C29", "=SUM(C23:C28)", total, reg="bx_s_all")
    pay, inc, exp, csh = (b.TT[t] for t in ("tblPay", "tblInc", "tblExp", "tblCash"))
    pat = f'"{IMPORT_PREFIX}*"'
    ws.write(29, 0, L("Kontrollsumme laut Buchungstabellen (Bankreferenz IMP-)", "Control total per ledger tables (bank reference IMP-)"), txt)
    b.wf(ws, "C30", f'=SUMIFS({pay.c("cash")},{pay.c("bank")},{pat})+SUMIFS({inc.c("gross")},{inc.c("bank")},{pat})'
                    f'-SUMIFS({exp.c("gross")},{exp.c("bank")},{pat})+SUMIFS({csh.c("amt")},{csh.c("bank")},{pat})', money, reg="bx_ledger")
    ws.write(30, 0, L("Differenz Bank gegen Buchungen (Soll 0,00)", "Difference bank against ledgers (target 0.00)"), total)
    b.wf(ws, "C31", "=ROUND(SUM(C23:C26)-C30,2)", total, reg="bx_diff")
    ws.conditional_format("C31", {"type": "cell", "criteria": "!=", "value": 0, "format": F["red"]})
    ws.conditional_format("C31", {"type": "cell", "criteria": "==", "value": 0, "format": F["grn"]})
    ws.conditional_format("B28", {"type": "cell", "criteria": ">", "value": 0, "format": F["yel"]})

    # ---- completeness: pasted text instead of real numbers/dates would be silently ignored by SUMIFS
    ws.merge_range(32, 0, 32, 3, L("Kontrolle der Daten", "Data check"), F["sec"])
    checks = [
        (L("Zeilen im Blatt Bankdaten", "Rows on the Bank Data sheet"), f"=COUNTA({d})", "brep_rows"),
        (L("davon Datum nicht lesbar (Text)", "of which date not readable (text)"), f"=COUNTA({d})-COUNT({d})", "brep_baddate"),
        (L("davon Betrag nicht lesbar (Text/leer)", "of which amount not readable (text/blank)"), f"=COUNTA({d})-COUNT({amt})", "brep_badamt"),
        (L("ohne Kategorie", "without category"), f"=COUNTA({d})-COUNTA({cat})", "brep_nocat"),
        (L("als mögliche Dublette markiert", "flagged as possible duplicate"), f'=COUNTIF({note},"*{L("Dublette", "duplicate")}*")', "brep_dup"),
        (L("in anderer Währung als die Mappe", "in a currency other than the workbook"), f'=COUNTA({cur})-COUNTIF({cur},BC_Cur)', "bx_cur"),
        (L("freie Zeilen", "free rows"), f"={CAPACITY}-B34", "bx_free"),
    ]
    for i, (lab, f, reg) in enumerate(checks):
        x = 34 + i
        ws.write(x - 1, 0, lab, txt)
        b.wf(ws, f"B{x}", f, num, reg=reg)
    ws.conditional_format("B35:B36", {"type": "cell", "criteria": "!=", "value": 0, "format": F["red"]})
    ws.conditional_format("B39", {"type": "cell", "criteria": "!=", "value": 0, "format": F["red"]})
    ws.conditional_format("B40", {"type": "cell", "criteria": "<", "value": CAPACITY // 10, "format": F["red"]})

    # ---- accounts (names are inputs, because bank files name accounts differently)
    ws.merge_range(41, 0, 41, 3, L("Konten (Namen wie in den Bankdaten eintragen)", "Accounts (enter names as on the bank data sheet)"), F["sec"])
    for j, h in enumerate([L("Konto", "Account"), L("Eingänge", "Money in"), L("Ausgänge", "Money out"), L("Saldo der Umsätze", "Net of transactions")]):
        ws.write(42, j, h, F["th"])
    names = V(b, "accounts", [])
    for i in range(ACCOUNTS):
        x = 44 + i
        ws.write(x - 1, 0, names[i] if i < len(names) else "", inp_t)
        b.wf(ws, f"B{x}", f'=IF(A{x}="",0,SUMIFS({amt},{acc},A{x},{amt},">0"))', money, reg=f"bx_acc_in{i}")
        b.wf(ws, f"C{x}", f'=IF(A{x}="",0,-SUMIFS({amt},{acc},A{x},{amt},"<0"))', money, reg=f"bx_acc_out{i}")
        b.wf(ws, f"D{x}", f"=B{x}-C{x}", money)
    ws.write(48, 0, L("übrige Konten / ohne Angabe", "other accounts / not stated"), txt)
    b.wf(ws, "B49", f'=SUMIFS({amt},{amt},">0")-SUM(B44:B48)', money)
    b.wf(ws, "C49", f'=-SUMIFS({amt},{amt},"<0")-SUM(C44:C48)', money)
    b.wf(ws, "D49", "=B49-C49", money, reg="bx_acc_other")

    # ---- category tables
    r = 50
    y_crit = f'{d},">="&{y0},{d},"<"&EDATE({y0},12)'
    for key, lst, title, sign in (("ci", "lst_CatInc", L("Eingänge je Kategorie", "Money in by category"), ">0"),
                                  ("ce", "lst_CatExp", L("Ausgänge je Kategorie", "Money out by category"), "<0")):
        minus = "-" if sign == "<0" else ""
        ws.write(r, 0, title, F["th"])
        ws.write(r, 1, L("Betrag im Jahr", "Amount in year"), F["th"])
        first = r + 2
        for i in range(1, CATS + 1):
            x = r + 1 + i
            b.wf(ws, f"A{x}", f'=IF(ROWS({lst})<{i},"",IF(INDEX({lst},{i})="","",INDEX({lst},{i})))', txt)
            b.wf(ws, f"B{x}", f'=IF(A{x}="",0,{minus}SUMIFS({amt},{cat},A{x},{y_crit},{amt},"{sign}"))', money, reg=f"brep_{key}{i}")
        last = r + 1 + CATS
        ws.write(last, 0, L("übrige / ohne Kategorie", "other / no category"), txt)
        b.wf(ws, f"B{last + 1}", f"={'B19' if sign == '>0' else 'C19'}-SUM(B{first}:B{last})", money, reg=f"brep_{key}_other")
        r = last + 3

    ch = b.wb.add_chart({"type": "column"})
    sn = b.sref("brep")
    ch.add_series({"name": L("Eingänge", "Money in"), "categories": f"={sn}!$A$7:$A$18", "values": f"={sn}!$B$7:$B$18", "fill": {"color": C.EMERALD}, "gap": 80})
    ch.add_series({"name": L("Ausgänge", "Money out"), "categories": f"={sn}!$A$7:$A$18", "values": f"={sn}!$C$7:$C$18", "fill": {"color": C.NAVY2}})
    b.style_chart(ch, L("Kontobewegungen je Monat", "Account movements per month"), 520, 300)
    ch.set_y_axis({"num_format": "#,##0", "major_gridlines": {"visible": True, "line": {"color": C.MID}}, "num_font": {"size": 9}})
    ws.insert_chart(19, 4, ch, {"x_offset": 12, "y_offset": 6})
    b.page(ws, landscape=False)
    b.protect(ws)


# =============================================================== alert panel for the dashboards
def alert_panel(b, ws, r0):
    """Top strip of the dashboard: number of active warnings and the three most important ones (rank column on the health sheet)."""
    L = b.L
    lab, rank, hint = b.health_ranges
    head_ok = b.f(bold=True, font_size=12, font_color="#14532D", bg_color=C.PALE_GRN, text_wrap=True, indent=1, valign="vcenter", left=5, left_color=C.EMERALD)
    line = b.f(font_size=10, font_color=C.INK, bg_color=C.LIGHT, indent=1)
    ws.merge_range(r0, 0, r0 + 2, 2, "", head_ok)
    b.wf(ws, f"A{r0 + 1}", f'=IF(MAX({rank})=0,"✔ {L("Kein Handlungsbedarf", "No action needed")}","⚠ "&MAX({rank})&IF(MAX({rank})=1," {L("Punkt braucht", "item needs")}"," {L("Punkte brauchen", "items need")}")&" {L("Aufmerksamkeit", "attention")}")',
         head_ok, reg="dash_alerts")
    ws.conditional_format(r0, 0, r0 + 2, 2, {"type": "formula", "criteria": f"=MAX({rank})>0", "format": b.wb.add_format({"bg_color": C.PALE_YEL, "font_color": "#78350F"})})
    for k in range(3):
        ws.merge_range(r0 + k, 3, r0 + k, 11, "", line)
        first = L("Alle Prüfungen des Frühwarnsystems sind unauffällig.", "All early-warning checks are fine.") if k == 0 else ""
        b.wf(ws, f"D{r0 + k + 1}", f'=IF(MAX({rank})<{k + 1},"{first}",INDEX({lab},MATCH({k + 1},{rank},0))&": "&INDEX({hint},MATCH({k + 1},{rank},0)))', line)
    return r0 + 4


# =============================================================== start page
GROUPS = [
    (("Erfassen", "Record"), [
        ("inc", "Einnahmen ohne Rechnung", "Income without an invoice"), ("exp", "Ausgaben und Belege", "Expenses and receipts"),
        ("inv", "Rechnungen und Gutschriften", "Invoices and credit notes"), ("pay", "Zahlungen zu Rechnungen", "Payments for invoices"),
        ("cashm", "Privat, Darlehen, Steuern, Umbuchung", "Private, loans, taxes, transfers"), ("move", "Lagerbewegungen", "Stock movements")]),
    (("Überblick", "Overview"), [
        ("dash", "Kennzahlen und Handlungsbedarf", "Key figures and action items"), ("health", "Frühwarnsystem und Gesundheit", "Early warnings and health"),
        ("liq", "Liquidität", "Liquidity"), ("rec", "Offene Forderungen", "Open receivables"), ("pab", "Offene Verbindlichkeiten", "Open payables"),
        ("ana", "Monate, Jahre, Kategorien", "Months, years, categories"), ("yc", "Jahresvergleich", "Year comparison"), ("kpi", "Erweiterte Kennzahlen", "Extended KPIs")]),
    (("Bank", "Bank"), [
        ("bdata", "Geprüfte Bankumsätze", "Checked bank transactions"), ("brep", "Auswertung und Abgleich", "Analysis and reconciliation"),
        ("rules", "Kategorieregeln", "Category rules"), ("bank", "Schnellimport per Formeln (kleine Dateien)", "Formula quick import (small files)")]),
    (("Planen und steuern", "Plan and control"), [
        ("bbud", "Budgetplanung", "Budget plan"), ("bud", "Budget und Abweichungen", "Budget and variances"), ("fix", "Fixkosten", "Fixed costs"), ("rcur", "Wiederkehrende Posten", "Recurring items"),
        ("sgoal", "Spar- und Unternehmensziele", "Savings and company goals"), ("tax", "Steuerübersicht", "Tax overview"), ("res", "Steuerrücklage", "Tax reserve"),
        ("dun", "Mahnübersicht", "Dunning overview"), ("quote", "Angebots- und Rechnungsvorlage", "Quote and invoice template"), ("close", "Monatsabschluss", "Month-end close"), ("rep", "Managementbericht", "Management report")]),
    (("Für Fortgeschrittene", "Advanced"), [
        ("proj", "Projektcontrolling", "Project controlling"), ("item", "Artikel und Bestand", "Items and stock"), ("calc", "Preiskalkulation", "Pricing"), ("be", "Break-even", "Break-even"),
        ("scen", "Szenarien", "Scenarios"), ("fc", "12-Monats-Prognose", "12-month outlook"), ("stress", "Stresstest", "Stress test"), ("goal", "Ziele", "Goals"), ("ecom", "E-Commerce", "E-commerce"),
        ("loan", "Darlehensrechner", "Loan calculator"), ("pers", "Personalkosten", "Staff cost"), ("invest", "Investitionsrechnung", "Investment appraisal"),
        ("subs", "Abos und Verträge", "Subscriptions"), ("fx", "Fremdwährungsrechner", "Currency calculator")]),
    (("Stammdaten und Pflege", "Master data and upkeep"), [
        ("set", "Einstellungen und Listen", "Settings and lists"), ("cust", "Kunden", "Customers"), ("supp", "Lieferanten", "Suppliers"), ("dq", "Datenqualität", "Data quality")]),
]


def build_start(b):
    """Start page: what to do first (with live status), colour legend, grouped navigation."""
    L, F, ix = b.L, b.F, lang_ix(b)
    ws = b.add_sheet("start", C.NAVY)
    for c, w in enumerate((2, 25, 37, 2, 25, 37)):
        ws.set_column(c, c, w)
    ws.set_row(0, 44)
    ws.merge_range(0, 0, 0, 5, f"{C.PRODUCT} {C.TIER_NAME[b.tier]}", F["title"])
    ws.set_row(1, 20)
    ws.merge_range(1, 0, 1, 5, f"{C.BRAND}  ·  {C.SLOGAN}  ·  v{C.VERSION}", F["sub"])
    r = 2
    if b.mode == "demo":
        ws.set_row(r, 24)
        ws.merge_range(r, 0, r, 5, L("DEMO-DATEN: erfundene Beispieldaten – für eigene Zahlen die leere Version („blank“) öffnen.",
                                     "DEMO DATA: invented sample data – open the empty version (“blank”) for your own figures."), F["demo"])
        r += 1
    r += 1
    ws.merge_range(r, 1, r, 5, L("Ihre ersten Schritte", "Your first steps"), F["sec"])
    done, todo = L("✔ erledigt", "✔ done"), L("○ offen", "○ to do")
    inc, exp = b.TT["tblInc"], b.TT["tblExp"]
    entries = f'COUNT({inc.c("date")})+COUNT({exp.c("date")})' + (f'+COUNT({b.TT["tblInv"].c("date")})' if b.pro else "")
    steps = [
        ("set", L("Firmenname und Anfangsbestand eintragen (gelbe Felder), Berichtsjahr nur bei Bedarf", "Enter company and opening balance (yellow fields), reporting year only if needed"), 'BC_Company<>""', L("Pflicht", "required")),
        ("exp", L("Erste Einnahme oder Ausgabe direkt unter der Tabelle erfassen", "Record the first income or expense right below the table"), f"{entries}>0", L("Pflicht", "required")),
    ]
    if b.pro:
        steps.append(("bdata", L("Bankdatei mit dem Import-Assistenten (HTML-Datei) prüfen und übernehmen", "Check a bank file with the Import Assistant (HTML file) and take it over"), f"COUNTA({rng(b, 'date')})>0", L("optional", "optional")))
    steps += [("dq", L("Hinweise prüfen: die Mappe zeigt, was fehlt oder nicht passt", "Review findings: the workbook shows what is missing or inconsistent"), f"AND({entries}>0,dq_Total=0)", L("empfohlen", "recommended")),
              ("dash", L("Ergebnis ansehen", "See the result"), None, "")]
    cell = b.f(font_color=C.INK, text_wrap=True, bottom=1, bottom_color=C.MID)
    stat = b.f(font_color=C.GREY, bottom=1, bottom_color=C.MID, bold=True)
    link = b.f(font_color="#1D5FA8", underline=1, bold=True, bottom=1, bottom_color=C.MID)
    for i, (key, text, cond, need) in enumerate(steps, 1):
        r += 1
        ws.set_row(r, 21)
        ws.write_url(r, 1, f"internal:{b.sref(key)}!A1", link, f"{i}. {b.sname(key)}")
        ws.merge_range(r, 2, r, 4, text + (f" ({need})" if need else ""), cell)
        if cond:
            b.wf(ws, f"F{r + 1}", f'=IF({cond},"{done}","{todo}")', stat, reg=f"start_{key}")
            ws.conditional_format(r, 5, r, 5, {"type": "formula", "criteria": f'=LEFT($F${r + 1},1)="✔"', "format": b.wb.add_format({"font_color": C.EMERALD})})
        else:
            ws.write(r, 5, L("→ öffnen", "→ open"), stat)
    r += 2
    ws.write(r, 1, L("gelb / weiß = Ihre Eingabe", "yellow / white = your input"), b.f(bg_color=C.PALE_YEL, border=1, border_color=C.MID, align="center"))
    ws.merge_range(r, 2, r, 3, L("grau = Formel, nicht überschreiben", "grey = formula, do not overwrite"), b.f(bg_color=C.LIGHT, border=1, border_color=C.MID, align="center"))
    ws.write(r, 4, L("rot = Fehler, gelb = prüfen", "red = error, yellow = review"), b.f(bg_color=C.PALE_RED, border=1, border_color=C.MID, align="center"))
    r += 2
    groups = []
    for title, items in GROUPS:
        found = [(k, L("Alle Einnahmen", "All income") if k == "inc" and not b.pro else (de, en)[ix]) for k, de, en in items if k in b.ws]
        if found:
            groups.append((title[ix], found))
    desc = b.f(font_color=C.INK)
    top = r
    ends = [top, top]
    for title, items in groups:                       # fill the shorter column first
        side = 0 if ends[0] <= ends[1] else 1
        c, y = 1 + 3 * side, ends[side]
        ws.merge_range(y, c, y, c + 1, title, F["sec"])
        for i, (key, text) in enumerate(items, 1):
            ws.write_url(y + i, c, f"internal:{b.sref(key)}!A1", F["link"], b.sname(key))
            ws.write(y + i, c + 1, text, desc)
        ends[side] = y + len(items) + 2
    r = max(ends)
    ws.merge_range(r, 1, r, 5, L("Gut zu wissen", "Good to know"), F["sec"])
    engine = C.excel_checked()                                    # names the checked version when it is not this one
    of = "" if engine == C.VERSION else f" (Version {engine})"
    checked = ("LibreOffice", "LibreOffice") if engine is None else (f"LibreOffice und der Excel-Engine von Microsoft 365{of}", f"LibreOffice and the Excel engine of Microsoft 365{of.lower()}")
    notes = [
        L("Keine Buchhaltungssoftware, keine Steuer- oder Rechtsberatung. Steuersätze sind Ihre Eingaben. Die Währung ist eine Anzeige, umgerechnet wird nichts.",
          "Not accounting software, no tax or legal advice. Tax rates are your inputs. The currency is display only, nothing is converted."),
        L(("Vor jedem Import und vor dem Jahreswechsel" if b.pro else "Regelmäßig und vor dem Jahreswechsel") + " eine Kopie der Datei mit Datum im Namen speichern. Der Blattschutz (ohne Passwort) verhindert versehentliches Überschreiben und ist keine Verschlüsselung.",
          "Save a copy of the file with the date in its name " + ("before every import and at year-end" if b.pro else "regularly and at year-end") + ". Sheet protection (no password) prevents accidental overwriting; it is not encryption."),
        L(f"Makrofrei, lokal, ohne Internetverbindung. Version {C.VERSION}, Berechnung geprüft mit {checked[0]}. Hilfe: " + ("Schnellstart (PDF) im Paket." if b.tier == "lite" else "Handbuch mit häufigen Fragen (PDF) im Paket."),
          f"Macro-free, local, no internet connection. Version {C.VERSION}, calculation checked with {checked[1]}. Help: " + ("quick start (PDF) in the package." if b.tier == "lite" else "manual with frequent questions (PDF) in the package.")),
    ]
    for s in notes:
        r += 1
        ws.set_row(r, 30)
        ws.merge_range(r, 1, r, 5, s, F["txt"])
    b.page(ws, landscape=False, fit=(1, 1))
    return ws


def build(b):
    build_cash(b)
    build_bank_data(b)
    build_bank_report(b)
