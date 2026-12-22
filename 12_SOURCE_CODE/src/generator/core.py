"""Core (Basic) modules of Business Control Pro V2: Settings, Start, ledgers, analysis, dashboard, data quality.

Design rules
- All amounts of the ledgers live in native Excel tables (no fixed row limits for the data itself).
- Period logic is explicit: FULL YEAR (FY), ACTUAL TO AS-OF DATE (YTD), PRIOR YEAR (PY).
- Revenue = accrual (invoice / entry date); cash = payment date. Payments are never revenue.
"""
import datetime as dt

import config as C
import fw
from fw import HDR, Col, Table

NCAT = 40          # rows of the category analysis (documented limit, with a data-quality warning on overflow)
NRATE = 12         # tax-rate rows on the tax overview


# =============================================================== formula helpers
def crit(T, key, s, e):
    """SUMIFS/COUNTIFS date criteria: key column between s and e (expressions)."""
    return f'{T.c(key)},">="&{s},{T.c(key)},"<="&{e}'


def msg(b, cond, key):
    return f'IF({cond},"{b.t(key)}; ","")'


def revenue(b, s, e):
    """Net revenue (accrual) between s and e. Invoices (pro) are signed and exclude cancelled/duplicate numbers."""
    inc = b.TT["tblInc"]
    x = f"SUMIFS({inc.c('net')},{crit(inc, 'date', s, e)})"
    if b.pro:
        inv, pay = b.TT["tblInv"], b.TT["tblPay"]
        x += f"+SUMIFS({inv.c('netw')},{crit(inv, 'date', s, e)})"
        x += f"-SUMIFS({pay.c('skn')},{crit(pay, 'date', s, e)})"
    return x


def expenses(b, s, e):
    exp = b.TT["tblExp"]
    return f"SUMIFS({exp.c('net')},{crit(exp, 'date', s, e)})"


def cash_in(b, s, e):
    inc = b.TT["tblInc"]
    x = f"SUMIFS({inc.c('gross')},{crit(inc, 'date', s, e)})"
    if b.pro:
        pay = b.TT["tblPay"]
        x += f"+SUMIFS({pay.c('cash')},{crit(pay, 'date', s, e)})"
    return x


def cash_out(b, s, e):
    exp = b.TT["tblExp"]
    key = "paid" if b.pro else "date"
    return f"SUMIFS({exp.c('gross')},{crit(exp, key, s, e)})"


def cash_net(b, s, e):
    return f"({cash_in(b, s, e)})-({cash_out(b, s, e)})"


# =============================================================== table schemas
def build_schema(b):
    TT = b.TT = {}
    dvd, _dvm, dvp = b.dv_date(), None, b.dv_pct()

    _dvnames = set()

    def dv_id(name):
        def _dv(bb, T):
            # Excel verbietet strukturierte Referenzen direkt in Validierungsformeln -> definierter Name (V3, Befund A02)
            nm = f"dvid_{T.name}"
            if nm not in _dvnames:
                _dvnames.add(nm)
                bb.define_name(nm, f"={T.c('id')}")
            return {"validate": "custom", "value": f"=COUNTIF({nm},{T.a1('id')})=1",
                    "error_type": "warning", "error_title": bb.L("Doppelte ID", "Duplicate ID"),
                    "error_message": bb.L("Diese ID gibt es bereits.", "This ID already exists.")}
        return _dv

    def _unused_dv_id(name):
        return lambda bb, T: {"validate": "custom", "value": f"=COUNTIF({T.c('id')},{T.a1('id')})=1",
                              "error_type": "warning", "error_title": bb.L("Doppelte ID", "Duplicate ID"),
                              "error_message": bb.L("Diese ID gibt es bereits.", "This ID already exists.")}

    def dv_amt(bb, T):
        return bb.dv_dec(-1e9, 1e9)

    def dv_amt_pos(bb, T):
        return bb.dv_dec(0, 1e9)

    # ---------------- settings lists
    TT["tblCatInc"] = Table(b, "tblCatInc", "set", [Col("cat", "Einnahmekategorie", "Income category", "text", 30)], left=0, top=15)
    TT["tblCatExp"] = Table(b, "tblCatExp", "set", [Col("cat", "Ausgabekategorie", "Expense category", "text", 30)], left=2, top=15)
    TT["tblRate"] = Table(b, "tblRate", "set", [Col("rate", "Steuersatz", "Tax rate", "pct", 14, dv=dvp)], left=4, top=15)
    TT["tblMethod"] = Table(b, "tblMethod", "set", [Col("m", "Zahlungsart", "Payment method", "text", 22)], left=6, top=15)

    def lst(name):
        return lambda bb, T: bb.dv_list(name)

    # ---------------- income ledger
    def inc_check(T):
        r = T.r
        blank = f'AND({r("id")}="",{r("date")}="",{r("net")}="")'
        parts = [
            msg(b, f'{r("id")}=""', "q_noid"),
            msg(b, f'AND({r("id")}<>"",COUNTIF({T.c("id")},{r("id")})>1)', "q_dupid"),
            f'IF(NOT(ISNUMBER({r("date")})),"{b.t("q_nodate")}; ",IF(OR({r("date")}<DATE(2000,1,1),{r("date")}>DATE(2100,12,31)),"{b.t("q_baddate")}; ",""))',
            f'IF({r("cat")}="","{b.t("q_nocat")}; ",IF(COUNTIF(lst_CatInc,{r("cat")})=0,"{b.t("q_unkcat")}; ",""))',
            msg(b, f'NOT(ISNUMBER({r("net")}))', "q_nonet"),
            f'IF(NOT(ISNUMBER({r("rate")})),"{b.t("q_norate")}; ",IF(OR({r("rate")}<0,{r("rate")}>1),"{b.t("q_badrate")}; ",IF(COUNTIF(lst_Rate,{r("rate")})=0,"{b.t("q_unkrate")}; ","")))',
            msg(b, f'AND(ISNUMBER({r("net")}),{r("net")}<0)', "q_negval"),
            msg(b, f'NOT(_xlfn.ISFORMULA({r("vat")}))', "q_formula"),
        ]
        if b.pro:
            parts.append(msg(b, f'AND({r("cust")}<>"",COUNTIF(lst_Cust,{r("cust")})=0)', "q_unkparty"))
            parts.append(msg(b, f'AND({r("ref")}<>"",COUNTIF({b.TT["tblInv"].c("id")},{r("ref")})>0)', "q_dblinv"))
        if b.ult:
            parts.append(msg(b, f'AND({r("proj")}<>"",COUNTIF(lst_Proj,{r("proj")})=0)', "q_unkproj"))
        return f'=IF({blank},"",{"&".join(parts)})'

    cols = [
        Col("id", "ID", "ID", "id", 11, dv=dv_id("inc")),
        Col("date", "Datum", "Date", "date", 12, dv=dvd),
        Col("cat", "Kategorie", "Category", "text", 24, dv=lst("lst_CatInc")),
        Col("desc", "Beschreibung", "Description", "text", 34),
    ]
    if b.pro:
        cols.append(Col("cust", "Kunde", "Customer", "text", 24, dv=lst("lst_Cust")))
    if b.ult:
        cols.append(Col("proj", "Projekt", "Project", "text", 18, dv=lst("lst_Proj")))
    cols += [
        Col("net", "Netto", "Net", "money", 14, dv=dv_amt),
        Col("rate", "Steuersatz", "Tax rate", "pct", 10, dv=lambda bb, T: bb.dv_pct()),
        Col("vat", "MwSt", "VAT", "c_money", 13, f=lambda T: f'=ROUND(N({T.r("net")})*N({T.r("rate")}),2)'),
        Col("gross", "Brutto", "Gross", "c_money", 14, f=lambda T: f'=N({T.r("net")})+N({T.r("vat")})'),
        Col("ref", "Referenz", "Reference", "text", 16),
        Col("chk", "Prüfung", "Check", "c_text", 38, f=inc_check),
    ]
    TT["tblInc"] = Table(b, "tblInc", "inc", cols)

    # ---------------- expense ledger
    def exp_check(T):
        r = T.r
        blank = f'AND({r("id")}="",{r("date")}="",{r("net")}="")'
        parts = [
            msg(b, f'{r("id")}=""', "q_noid"),
            msg(b, f'AND({r("id")}<>"",COUNTIF({T.c("id")},{r("id")})>1)', "q_dupid"),
            f'IF(NOT(ISNUMBER({r("date")})),"{b.t("q_nodate")}; ",IF(OR({r("date")}<DATE(2000,1,1),{r("date")}>DATE(2100,12,31)),"{b.t("q_baddate")}; ",""))',
            f'IF({r("cat")}="","{b.t("q_nocat")}; ",IF(COUNTIF(lst_CatExp,{r("cat")})=0,"{b.t("q_unkcat")}; ",""))',
            msg(b, f'NOT(ISNUMBER({r("net")}))', "q_nonet"),
            f'IF(NOT(ISNUMBER({r("rate")})),"{b.t("q_norate")}; ",IF(OR({r("rate")}<0,{r("rate")}>1),"{b.t("q_badrate")}; ",IF(COUNTIF(lst_Rate,{r("rate")})=0,"{b.t("q_unkrate")}; ","")))',
            msg(b, f'AND(ISNUMBER({r("net")}),{r("net")}<0)', "q_negval"),
            msg(b, f'NOT(_xlfn.ISFORMULA({r("vat")}))', "q_formula"),
        ]
        if b.pro:
            parts.append(msg(b, f'AND({r("supp")}<>"",COUNTIF(lst_Supp,{r("supp")})=0)', "q_unkparty"))
            parts.append(msg(b, f'AND(ISNUMBER({r("paid")}),ISNUMBER({r("date")}),{r("paid")}<{r("date")})', "q_prebill"))
        if b.ult:
            parts.append(msg(b, f'AND({r("proj")}<>"",COUNTIF(lst_Proj,{r("proj")})=0)', "q_unkproj"))
        return f'=IF({blank},"",{"&".join(parts)})'

    cols = [
        Col("id", "ID", "ID", "id", 11, dv=dv_id("exp")),
        Col("date", "Datum", "Date", "date", 12, dv=dvd),
        Col("cat", "Kategorie", "Category", "text", 24, dv=lst("lst_CatExp")),
        Col("desc", "Beschreibung", "Description", "text", 34),
    ]
    if b.pro:
        cols.append(Col("supp", "Lieferant", "Supplier", "text", 24, dv=lst("lst_Supp")))
    cols += [
        Col("net", "Netto", "Net", "money", 14, dv=dv_amt),
        Col("rate", "Steuersatz", "Tax rate", "pct", 10, dv=lambda bb, T: bb.dv_pct()),
        Col("vat", "Vorsteuer", "Input VAT", "c_money", 13, f=lambda T: f'=ROUND(N({T.r("net")})*N({T.r("rate")}),2)'),
        Col("gross", "Brutto", "Gross", "c_money", 14, f=lambda T: f'=N({T.r("net")})+N({T.r("vat")})'),
        Col("ref", "Referenz", "Reference", "text", 16),
    ]
    if b.pro:
        cols += [
            Col("due", "Fällig am", "Due date", "date", 12, dv=dvd),
            Col("paid", "Bezahlt am", "Paid on", "date", 12, dv=dvd),
        ]
    if b.ult:
        cols.append(Col("proj", "Projekt", "Project", "text", 18, dv=lst("lst_Proj")))
    if b.pro:
        def duee(T):
            r = T.r
            sp = b.TT["tblSupp"]
            return (f'=IF(ISNUMBER({r("due")}),{r("due")},IF(ISNUMBER({r("date")}),{r("date")}+IFERROR(IF(N(INDEX({sp.c("terms")},MATCH({r("supp")},{sp.c("name")},0)))>0,'
                    f'INDEX({sp.c("terms")},MATCH({r("supp")},{sp.c("name")},0)),BC_Terms),BC_Terms),""))')
        cols += [
            Col("duee", "Fälligkeit (wirksam)", "Due date (effective)", "c_date", 13, f=duee),
            Col("open", "Offen zum Stichtag", "Open at as-of", "c_money", 14,
                f=lambda T: f'=IF(AND(ISNUMBER({T.r("date")}),{T.r("date")}<=BC_AsOf,OR(NOT(ISNUMBER({T.r("paid")})),{T.r("paid")}>BC_AsOf)),{T.r("gross")},0)'),
            Col("dover", "Tage überfällig", "Days overdue", "c_int", 10,
                f=lambda T: f'=IF(AND({T.r("open")}>0,ISNUMBER({T.r("duee")})),MAX(0,BC_AsOf-{T.r("duee")}),0)'),
        ]
    cols.append(Col("chk", "Prüfung", "Check", "c_text", 38, f=exp_check))
    TT["tblExp"] = Table(b, "tblExp", "exp", cols)


# =============================================================== settings
SET_ROWS = dict(company=4, currency=5, year=6, asof=7, terms=8, open=9, opendate=10, fymonth=11)


def build_settings(b, sheet_order):
    ds = b.ds
    ws = b.add_sheet("set", C.GREY)
    b.banner(ws, 8, b.L("Einstellungen", "Settings"),
             b.L("Gelbe Felder sind Eingaben. Listen unten gelten für alle Auswahllisten der Arbeitsmappe.",
                 "Input cells are highlighted. The lists below feed every drop-down in the workbook."))
    b.nav(ws, 2, ["start", "dash"])
    inp = b.f(bg_color=C.PALE_YEL, border=1, border_color=C.MID, locked=False, align="left")
    inp_d = b.f(bg_color=C.PALE_YEL, border=1, border_color=C.MID, locked=False, align="left", num_format=b.datefmt)
    inp_m = b.f(bg_color=C.PALE_YEL, border=1, border_color=C.MID, locked=False, align="left", num_format=fw.MONEY)
    inp_i = b.f(bg_color=C.PALE_YEL, border=1, border_color=C.MID, locked=False, align="left", num_format="0")
    ws.set_column(0, 0, 36)
    ws.set_column(1, 1, 24)
    ws.set_column(2, 2, 30)
    ws.set_column(3, 3, 3)
    ws.set_column(4, 4, 14)
    ws.set_column(5, 5, 3)
    ws.set_column(6, 6, 22)
    ws.set_column(7, 7, 3)
    ws.merge_range(3, 0, 3, 1, b.L("Grunddaten", "Basic data"), b.F["sec"])
    rows = [
        ("company", b.L("Firmenname", "Company name"), ds["company"], inp),
        ("currency", b.L("Währungscode (nur Anzeige – keine Umrechnung)", "Currency code (display only – no conversion)"), ds["currency"], inp),
        ("year", b.L("Berichtsjahr (Jahr, in dem das Geschäftsjahr beginnt)", "Reporting year (year in which the fiscal year starts)"), ds["year"], inp_i),
        ("asof", b.L("Stichtag (leer = heutiges Datum)", "As-of date (empty = today)"), ds.get("asof"), inp_d),
        ("terms", b.L("Standard-Zahlungsziel (Tage)", "Default payment terms (days)"), ds["terms"], inp_i),
        ("open", b.L("Kassen-/Bankbestand zum Anfangsdatum", "Cash/bank balance at opening date"), ds["open_cash"], inp_m),
        ("opendate", b.L("Anfangsdatum des Bestands (Beginn der Aufzeichnung)", "Opening date of the balance (start of records)"), ds["open_date"], inp_d),
        ("fymonth", b.L("Beginn des Geschäftsjahres (Monat 1–12)", "First month of the fiscal year (1–12)"), ds.get("fy_month", 1), inp_i),
    ]
    for k, label, val, fmt in rows:
        r = SET_ROWS[k]
        ws.write(r, 0, label, b.F["lab"])
        if val is None or val == "":
            ws.write_blank(r, 1, None, fmt)
        elif isinstance(val, (dt.date, dt.datetime)):
            ws.write_datetime(r, 1, dt.datetime.combine(val, dt.time()) if not isinstance(val, dt.datetime) else val, fmt)
        elif isinstance(val, (int, float)):
            ws.write_number(r, 1, val, fmt)
        else:
            ws.write_string(r, 1, str(val), fmt)
    ws.data_validation(SET_ROWS["currency"], 1, SET_ROWS["currency"], 1,
                       {"validate": "list", "source": C.CURRENCY_CODES, "error_title": b.L("Währung", "Currency"),
                        "error_message": b.L("Bitte einen Code aus der Liste wählen.", "Please choose a code from the list.")})
    ws.data_validation(SET_ROWS["year"], 1, SET_ROWS["year"], 1,
                       {"validate": "integer", "criteria": "between", "minimum": 2000, "maximum": 2100})
    ws.data_validation(SET_ROWS["asof"], 1, SET_ROWS["asof"], 1, {**b.dv_date(), "ignore_blank": True})
    ws.data_validation(SET_ROWS["terms"], 1, SET_ROWS["terms"], 1,
                       {"validate": "integer", "criteria": "between", "minimum": 0, "maximum": 365})
    ws.data_validation(SET_ROWS["opendate"], 1, SET_ROWS["opendate"], 1, b.dv_date())
    ws.data_validation(SET_ROWS["fymonth"], 1, SET_ROWS["fymonth"], 1,
                       {"validate": "integer", "criteria": "between", "minimum": 1, "maximum": 12})
    # defined names
    sn = b.sref("set")
    b.define_name("BC_Company", f"={sn}!$B$5")
    b.define_name("BC_Cur", f"={sn}!$B$6")
    b.define_name("BC_Year", f"={sn}!$B$7")
    b.define_name("BC_AsOf", f'=IF({sn}!$B$8="",TODAY(),{sn}!$B$8)')
    b.define_name("BC_Terms", f"={sn}!$B$9")
    b.define_name("BC_Open", f"={sn}!$B$10")
    b.define_name("BC_OpenDate", f"={sn}!$B$11")
    b.define_name("BC_FYMonth", f"=IF(AND(ISNUMBER({sn}!$B$12),N({sn}!$B$12)>=1,N({sn}!$B$12)<=12),INT(N({sn}!$B$12)),1)")
    b.define_name("BC_FYStart", "=DATE(BC_Year,BC_FYMonth,1)")
    b.define_name("BC_FYEnd", "=DATE(BC_Year+1,BC_FYMonth,1)-1")
    b.define_name("BC_YTD", "=IF(BC_AsOf<BC_FYStart,BC_FYStart-1,MIN(BC_AsOf,BC_FYEnd))")
    b.define_name("BC_Months", "=IF(BC_AsOf<BC_FYStart,0,IF(BC_AsOf>BC_FYEnd,12,(YEAR(BC_AsOf)-BC_Year)*12+MONTH(BC_AsOf)-BC_FYMonth+1))")
    b.define_name("BC_PYStart", "=DATE(BC_Year-1,BC_FYMonth,1)")
    b.define_name("BC_PYEnd", "=DATE(BC_Year,BC_FYMonth,1)-1")

    # computed info
    ws.write(12, 0, b.L("Hinweis", "Note"), b.F["lab"])
    ws.set_row(12, 34)
    ws.merge_range(12, 1, 12, 2, b.L(
        "Währung: reine Anzeige (Zahlenformat). Es findet keine automatische Umrechnung statt. Steuersätze sind Eingaben und keine Rechtsberatung.",
        "Currency: display only (number format). No automatic conversion takes place. Tax rates are inputs, not tax advice."), b.F["help"])
    ws.merge_range(13, 0, 13, 6, b.L("Listen (erweiterbar – einfach unter die letzte Zeile schreiben)",
                                     "Lists (extendable – just type below the last row)"), b.F["sec"])
    b.table(ws, b.TT["tblCatInc"], [{"cat": c} for c in ds["cat_inc"]], min_rows=4, money_cf=False)
    b.table(ws, b.TT["tblCatExp"], [{"cat": c} for c in ds["cat_exp"]], min_rows=4, money_cf=False)
    b.table(ws, b.TT["tblRate"], [{"rate": r} for r in ds["rates"]], min_rows=3, money_cf=False)
    b.table(ws, b.TT["tblMethod"], [{"m": m} for m in ds["methods"]], min_rows=3, money_cf=False)
    b.define_name("lst_CatInc", f"=tblCatInc[[{b.TT['tblCatInc'].h('cat')}]]")
    b.define_name("lst_CatExp", f"=tblCatExp[[{b.TT['tblCatExp'].h('cat')}]]")
    b.define_name("lst_Rate", f"=tblRate[[{b.TT['tblRate'].h('rate')}]]")
    b.define_name("lst_Method", f"=tblMethod[[{b.TT['tblMethod'].h('m')}]]")
    b.page(ws, landscape=True)
    return ws


# =============================================================== ledgers
def build_ledger(b, key, tname, title_de, title_en, rows, hint_de, hint_en):
    ws = b.add_sheet(key, C.EMERALD)
    T = b.TT[tname]
    n = len(T.cols)
    b.banner(ws, n, b.L(title_de, title_en), b.L(hint_de, hint_en))
    b.nav(ws, 2, ["start", "dash", "dq"])
    ws.merge_range(3, 0, 3, n - 1, b.L(
        "Grau hinterlegte Spalten sind Formeln – bitte nicht überschreiben (die Prüfspalte meldet es). Neue Zeilen einfach direkt unter die Tabelle schreiben.",
        "Grey columns are formulas – do not overwrite them (the check column reports it). Just type new rows directly below the table."), b.F["help"])
    first, last = b.table(ws, T, rows, min_rows=1)
    ws.freeze_panes(HDR + 1, 2)
    # highlight rows with a check message
    chk = T.letter("chk")
    ws.conditional_format(first, 0, last, n - 1, {"type": "formula", "criteria": f'=LEN(${chk}{first + 1})>0', "format": b.F["red"]})
    b.page(ws, landscape=True, repeat=(HDR, HDR))
    return ws


# =============================================================== analysis sheet
def build_analysis(b):
    ws = b.add_sheet("ana", C.NAVY2)
    b.analysis_ws = ws
    b.banner(ws, 10, b.L("Auswertung", "Analysis"),
             b.L("Monats-, Jahres- und Kategorienübersicht. Alle Werte sind Formeln (Blatt geschützt, ohne Passwort).",
                 "Monthly, yearly and category overview. All values are formulas (sheet protected, no password)."))
    b.nav(ws, 2, ["start", "dash"])
    ws.set_column(0, 0, 26)
    ws.set_column(1, 8, 15)
    ws.set_column(9, 9, 18)
    F = b.F
    th = F["th"]
    # chart title helper cells (text with currency)
    ws.merge_range(3, 0, 3, 9, b.L("Monatsübersicht Berichtsjahr", "Monthly overview of the reporting year"), F["sec"])
    heads = [b.L("Monat", "Month"), b.L("Umsatz netto", "Revenue net"), b.L("Ausgaben netto", "Expenses net"),
             b.L("Überschuss", "Surplus"), b.L("Einzahlungen", "Cash in"), b.L("Auszahlungen", "Cash out"),
             b.L("Netto-Cashflow", "Net cash flow"), b.L("Kassenbestand Monatsende", "Cash at month end"), b.L("Status", "Status")]
    ws.set_row(4, 32)
    for j, h in enumerate(heads):
        ws.write(4, j, h, th)
    money = b.f(border=1, border_color=C.MID, num_format=fw.MONEY, bg_color=C.LIGHT)
    txt = b.f(border=1, border_color=C.MID, bg_color=C.LIGHT)
    # opening cash at FY start (computed row, shown above table)
    ws.write(2, 4, b.L("Anfangsbestand zum Jahresbeginn:", "Opening balance at fiscal-year start:"), F["lab"])
    openfy = f"BC_Open+({cash_net(b, 'BC_OpenDate', 'BC_FYStart-1')})"
    b.wf(ws, "H3", f"=IF(BC_FYStart>BC_OpenDate,{openfy},BC_Open)", money, reg="open_fy")
    for m in range(1, 13):
        r = 4 + m  # 0-based row index of the month row
        xl = r + 1
        s, e = b.fm(m), f"EOMONTH({b.fm(m)},0)"
        b.wf(ws, f"A{xl}", f"={b.mlabel(s)}", txt)
        b.wf(ws, f"B{xl}", f"={revenue(b, s, e)}", money, reg=f"m{m}_rev")
        b.wf(ws, f"C{xl}", f"={expenses(b, s, e)}", money, reg=f"m{m}_exp")
        b.wf(ws, f"D{xl}", f"=B{xl}-C{xl}", money, reg=f"m{m}_sur")
        b.wf(ws, f"E{xl}", f"={cash_in(b, s, e)}", money, reg=f"m{m}_cin")
        b.wf(ws, f"F{xl}", f"={cash_out(b, s, e)}", money, reg=f"m{m}_cout")
        b.wf(ws, f"G{xl}", f"=E{xl}-F{xl}", money, reg=f"m{m}_net")
        prev = "$H$3" if m == 1 else f"H{xl - 1}"
        b.wf(ws, f"H{xl}", f"={prev}+G{xl}", money, reg=f"m{m}_cash")
        b.wf(ws, f"I{xl}", f'=IF({s}>BC_AsOf,"{b.L("Zukunft", "Future")}",IF({e}<=BC_AsOf,"{b.L("Ist", "Actual")}","{b.L("laufend", "in progress")}"))', txt)
    r = 17
    ws.write(r, 0, b.L("Summe Jahr", "Year total"), F["tot_l"])
    tot = b.f(bold=True, bg_color="#E6ECF2", top=1, bottom=1, top_color=C.NAVY, bottom_color=C.NAVY, num_format=fw.MONEY)
    for col, key in zip("BCDEFG", ["rev", "exp", "sur", "cin", "cout", "net"], strict=False):
        b.wf(ws, f"{col}18", f"=SUM({col}6:{col}17)", tot, reg=f"fy_{key}_sum")
    ws.write_blank(r, 7, None, tot)
    ws.write_blank(r, 8, None, tot)
    b.money_cf(ws, 5, 1, 17, 7)
    ws.write(18, 0, b.L("Hinweis: „Zukunft“ = Monat liegt nach dem Stichtag; vorhandene Buchungen sind trotzdem enthalten.",
                       "Note: “Future” = month is after the as-of date; existing entries are still included."), F["help"])
    pct = b.f(border=1, border_color=C.MID, num_format="0.0%", bg_color=C.LIGHT, align="right")
    if not b.lite:   # V4: the annual overview is a Basic feature; Lite keeps the monthly overview and simple categories
        # ---------------- year overview (relative to reporting year)
        ws.merge_range(20, 0, 20, 9, b.L("Jahresübersicht (5 Jahre bis Berichtsjahr)", "Year overview (5 years up to reporting year)"), F["sec"])
        yh = [b.L("Jahr", "Year"), b.L("Umsatz netto", "Revenue net"), b.L("Ausgaben netto", "Expenses net"), b.L("Überschuss", "Surplus"),
              b.L("Marge", "Margin")]
        ws.set_row(21, 22)
        for j, h in enumerate(yh):
            ws.write(21, j, h, th)
        pct = b.f(border=1, border_color=C.MID, num_format="0.0%", bg_color=C.LIGHT, align="right")
        for i in range(5):
            r = 22 + i
            xl = r + 1
            b.wf(ws, f"A{xl}", f"=BC_Year-{4 - i}", b.f(border=1, border_color=C.MID, bg_color=C.LIGHT, num_format="0", align="left"))
            s, e = f"DATE(A{xl},BC_FYMonth,1)", f"(DATE(A{xl}+1,BC_FYMonth,1)-1)"
            b.wf(ws, f"B{xl}", f"={revenue(b, s, e)}", money, reg=f"y{i}_rev")
            b.wf(ws, f"C{xl}", f"={expenses(b, s, e)}", money, reg=f"y{i}_exp")
            b.wf(ws, f"D{xl}", f"=B{xl}-C{xl}", money, reg=f"y{i}_sur")
            b.wf(ws, f"E{xl}", f'=IF(B{xl}=0,"{b.L("nicht definiert", "not defined")}",D{xl}/B{xl})', pct, reg=f"y{i}_mar")
        b.money_cf(ws, 22, 1, 26, 3)
    # ---------------- category analysis (expenses; fixed list of NCAT rows, sums reconcile with total)
    r0 = 29
    ws.merge_range(r0 - 1, 0, r0 - 1, 9, b.L(f"Ausgaben nach Kategorie (bis zu {NCAT} Kategorien; Rest wird als „nicht zugeordnet“ ausgewiesen)",
                                              f"Expenses by category (up to {NCAT} categories; the rest is reported as “unassigned”)"), F["sec"])
    ch = [b.L("Kategorie", "Category"), b.L("Gesamtes Jahr", "Full year"), b.L("Ist bis Stichtag", "Actual to as-of"),
          b.L("Anteil Jahr", "Share of year"), b.L("Rang-Hilfe", "Rank helper")]
    ws.set_row(r0, 32)
    for j, h in enumerate(ch):
        ws.write(r0, j, h, th)
    exp = b.TT["tblExp"]
    cat_exp = b.TT["tblCatExp"]
    for i in range(NCAT):
        r = r0 + 1 + i
        xl = r + 1
        b.wf(ws, f"A{xl}", f'=IFERROR(INDEX({cat_exp.c("cat")},{i + 1})&"","")', txt)
        b.wf(ws, f"B{xl}", f'=IF(A{xl}="","",SUMIFS({exp.c("net")},{exp.c("cat")},A{xl},{crit(exp, "date", "BC_FYStart", "BC_FYEnd")}))', money, reg=f"cat{i}_fy")
        b.wf(ws, f"C{xl}", f'=IF(A{xl}="","",SUMIFS({exp.c("net")},{exp.c("cat")},A{xl},{crit(exp, "date", "BC_FYStart", "BC_YTD")}))', money, reg=f"cat{i}_ytd")
        b.wf(ws, f"D{xl}", f'=IF(OR(A{xl}="",$B${r0 + NCAT + 3}=0),"",B{xl}/$B${r0 + NCAT + 3})', pct)
        b.wf(ws, f"E{xl}", f'=IF(A{xl}="",-1E+99,B{xl}+ROW()*1E-9)', b.f(font_color=C.GREY, num_format="0.00"))
    b.money_cf(ws, r0 + 1, 1, r0 + NCAT, 2)
    rt = r0 + NCAT + 1          # 0-based row index: "not assigned" row
    xl_u, xl_t, xl_s = rt + 1, rt + 2, rt + 3
    lbl_tot = F["tot_l"]
    ws.write(rt, 0, b.L("nicht zugeordnet / unbekannte Kategorie", "unassigned / unknown category"), txt)
    first_c, last_c = r0 + 2, r0 + NCAT + 1
    b.wf(ws, f"B{xl_u}", f"=B{xl_t}-SUM(B{first_c}:B{last_c})", money, reg="cat_unassigned_fy")
    b.wf(ws, f"C{xl_u}", f"=C{xl_t}-SUM(C{first_c}:C{last_c})", money, reg="cat_unassigned_ytd")
    ws.write(rt + 1, 0, b.L("Gesamtausgaben (Kontrollsumme aus Tabelle)", "Total expenses (control total from table)"), lbl_tot)
    b.wf(ws, f"B{xl_t}", f'={expenses(b, "BC_FYStart", "BC_FYEnd")}', tot, reg="cat_total_fy")
    b.wf(ws, f"C{xl_t}", f'={expenses(b, "BC_FYStart", "BC_YTD")}', tot, reg="cat_total_ytd")
    ws.write(rt + 2, 0, b.L("Gesamtausgaben (Summe Monatsübersicht)", "Total expenses (sum of monthly view)"), lbl_tot)
    b.wf(ws, f"B{xl_s}", "=C18", tot, reg="cat_total_month")
    # chart data: top 9 + others (covers 100% of expenses)
    cr = rt + 5
    ws.merge_range(cr - 1, 0, cr - 1, 9, b.L("Diagrammdaten: Top 9 Kategorien + Sonstige (deckt 100 % der Ausgaben ab)",
                                              "Chart data: top 9 categories + other (covers 100% of expenses)"), F["sec"])
    ws.write(cr, 0, b.L("Kategorie", "Category"), th)
    ws.write(cr, 1, b.L("Gesamtes Jahr", "Full year"), th)
    for k in range(9):
        r = cr + 1 + k
        xl = r + 1
        rng_e = f"$E${r0 + 2}:$E${r0 + NCAT + 1}"
        b.wf(ws, f"A{xl}", f'=IF(LARGE({rng_e},{k + 1})<-1E+90,"",INDEX($A${r0 + 2}:$A${r0 + NCAT + 1},MATCH(LARGE({rng_e},{k + 1}),{rng_e},0)))', txt)
        b.wf(ws, f"B{xl}", f'=IF(A{xl}="",0,INDEX($B${r0 + 2}:$B${r0 + NCAT + 1},MATCH(LARGE({rng_e},{k + 1}),{rng_e},0)))', money, reg=f"top{k}_fy")
    xl = cr + 11
    ws.write(cr + 10, 0, b.L("Sonstige (inkl. nicht zugeordnet)", "Other (incl. unassigned)"), txt)
    b.wf(ws, f"B{xl}", f"=B{xl_t}-SUM(B{cr + 2}:B{cr + 10})", money, reg="top_other_fy")
    b.money_cf(ws, cr + 1, 1, cr + 10, 1)
    b.cat_chart_rows = (cr + 1, cr + 10)
    # chart title cells
    ws.write(cr + 12, 0, b.L("Diagrammtitel", "Chart titles"), b.F["small"])
    cur = '" ("&BC_Cur&")"'
    b.wf(ws, f"A{cr + 14}", f'="{b.L("Umsatz und Ausgaben je Monat", "Revenue and expenses per month")}"&{cur}', F["small"])
    b.wf(ws, f"A{cr + 15}", f'="{b.L("Ausgaben nach Kategorie", "Expenses by category")}"&{cur}', F["small"])
    b.chart_title_cells = (f"A{cr + 14}", f"A{cr + 15}")
    b.page(ws, landscape=False, fit=(1, 0))
    b.protect(ws)
    return ws


# =============================================================== dashboard
def build_dashboard(b):
    ws = b.add_sheet("dash", C.EMERALD)
    b.banner(ws, 12, b.L("Dashboard", "Dashboard"), b.L("Alle Kennzahlen mit Zeitraum. Werte sind Formeln – Eingaben erfolgen auf den Datenblättern.",
                                                     "All KPIs with their period. Values are formulas – enter data on the ledger sheets."))
    b.nav(ws, 2, ["start", "inc", "exp", "ana", "dq", "set"])
    ws.set_column(0, 11, 14)
    # info line
    info = b.f(font_size=9, font_color=C.GREY, italic=True)
    b.wf(ws, "A4", f'="{b.L("Berichtsjahr", "Reporting year")} "&BC_Year&"  ·  {b.L("Stichtag", "As-of date")} "&{b.dtx("BC_AsOf")}&"  ·  {b.L("Währung", "Currency")} "&BC_Cur&" ({b.L("nur Anzeige, keine Umrechnung", "display only, no conversion")})"', info)
    # cards
    FY, YTD = ("BC_FYStart", "BC_FYEnd"), ("BC_FYStart", "BC_YTD")
    S = lambda de, en: b.L(de, en)
    cards = [
        (5, 0, S("UMSATZ – GESAMTES JAHR", "REVENUE – FULL YEAR"), f"={revenue(b, *FY)}", S("netto · ganzes Geschäftsjahr", "net · full fiscal year"), "rev_fy"),
        (5, 3, S("UMSATZ – IST BIS STICHTAG", "REVENUE – ACTUAL TO AS-OF"), f"={revenue(b, *YTD)}", S("netto · Jahresbeginn bis Stichtag", "net · year start to as-of date"), "rev_ytd"),
        (5, 6, S("AUSGABEN – GESAMTES JAHR", "EXPENSES – FULL YEAR"), f"={expenses(b, *FY)}", S("netto · ganzes Geschäftsjahr", "net · full fiscal year"), "exp_fy"),
        (5, 9, S("AUSGABEN – IST BIS STICHTAG", "EXPENSES – ACTUAL TO AS-OF"), f"={expenses(b, *YTD)}", S("netto · Jahresbeginn bis Stichtag", "net · year start to as-of date"), "exp_ytd"),
        (10, 0, S("ÜBERSCHUSS – GESAMTES JAHR", "SURPLUS – FULL YEAR"), f"={revenue(b, *FY)}-{expenses(b, *FY)}", S("Umsatz minus Ausgaben, netto", "revenue minus expenses, net"), "sur_fy"),
        (10, 3, S("ÜBERSCHUSS – IST BIS STICHTAG", "SURPLUS – ACTUAL TO AS-OF"), f"={revenue(b, *YTD)}-{expenses(b, *YTD)}", S("Umsatz minus Ausgaben, netto", "revenue minus expenses, net"), "sur_ytd"),
        (10, 6, S("UMSATZ – VORJAHR (GANZ)", "REVENUE – PRIOR YEAR (FULL)"), f"={revenue(b, 'BC_PYStart', 'BC_PYEnd')}", S("netto · volles Vorjahr", "net · full prior year"), "rev_py"),
        (10, 9, S("KASSENBESTAND ZUM STICHTAG", "CASH POSITION AT AS-OF DATE"), None, S("Anfangsbestand + Cashflow (kein Prognosewert)", "opening balance + cash flow (not a forecast)"), "cash"),
    ]
    for r, c, lab, f, sub, reg in cards:
        if reg == "cash":
            f = f"=IF(BC_YTD<BC_OpenDate,BC_Open,BC_Open+({cash_net(b, 'BC_OpenDate', 'BC_YTD')}))"
        b.card(ws, r, c, c + 2, lab, f, "#,##0", sub, reg=reg, money=True)
    # margin card
    r = 15
    b.card(ws, r, 0, 2, S("MARGE – IST BIS STICHTAG", "MARGIN – ACTUAL TO AS-OF"),
           f'=IF(({revenue(b, *YTD)})=0,"{b.L("nicht definiert", "not defined")}",(({revenue(b, *YTD)})-({expenses(b, *YTD)}))/({revenue(b, *YTD)}))',
           "0.0%", S("Überschuss ÷ Umsatz (bei Umsatz 0: nicht definiert)", "surplus ÷ revenue (not defined when revenue is 0)"), reg="margin_ytd")
    b.card(ws, r, 3, 5, S("MARGE – GESAMTES JAHR", "MARGIN – FULL YEAR"),
           f'=IF(({revenue(b, *FY)})=0,"{b.L("nicht definiert", "not defined")}",(({revenue(b, *FY)})-({expenses(b, *FY)}))/({revenue(b, *FY)}))',
           "0.0%", S("Überschuss ÷ Umsatz, ganzes Jahr", "surplus ÷ revenue, full year"), reg="margin_fy")
    # data-quality status
    ws.merge_range(15, 6, 18, 11, "", b.F["okbox"])
    b.wf(ws, "G16", f'=IF(dq_Total=0,"✔ {b.L("Datenqualität: keine Auffälligkeiten", "Data quality: no findings")}","⚠ {b.L("Datenqualität", "Data quality")}: "&dq_Total&" {b.L("Hinweise – Blatt „Datenqualität“ prüfen", "findings – see sheet “Data Quality”")}")',
         b.f(bold=True, font_color="#7C2D12", bg_color=C.PALE_YEL, text_wrap=True, indent=1, valign="vcenter"))
    ws.conditional_format(15, 6, 18, 11, {"type": "formula", "criteria": "=dq_Total=0", "format": b.F["grn"]})
    # charts
    ana = b.sref("ana")
    t1, t2 = b.chart_title_cells
    ch = b.wb.add_chart({"type": "column"})
    ch.add_series({"name": b.L("Umsatz netto", "Revenue net"), "categories": f"={ana}!$A$6:$A$17", "values": f"={ana}!$B$6:$B$17",
                   "fill": {"color": C.EMERALD}, "gap": 80})
    ch.add_series({"name": b.L("Ausgaben netto", "Expenses net"), "categories": f"={ana}!$A$6:$A$17", "values": f"={ana}!$C$6:$C$17",
                   "fill": {"color": C.NAVY2}})
    b.style_chart(ch, f"={ana}!${t1[0]}${t1[1:]}", 620, 300)
    ch.set_y_axis({"num_format": "#,##0", "major_gridlines": {"visible": True, "line": {"color": C.MID}}, "num_font": {"size": 9}})
    ch.set_x_axis({"num_font": {"size": 9}})
    ws.insert_chart(19, 0, ch, {"x_offset": 4, "y_offset": 6})
    a, z = b.cat_chart_rows
    # chart ends with "Other" row so it covers 100%: extend range by one row
    c2 = b.wb.add_chart({"type": "bar"})
    c2.add_series({"name": b.L("Ausgaben", "Expenses"), "categories": f"={ana}!$A${a + 1}:$A${z + 2}",
                   "values": f"={ana}!$B${a + 1}:$B${z + 2}", "fill": {"color": C.NAVY2}, "gap": 50})
    b.style_chart(c2, f"={ana}!${t2[0]}${t2[1:]}", 520, 300, legend=False)
    c2.set_x_axis({"num_format": "#,##0", "major_gridlines": {"visible": True, "line": {"color": C.MID}}, "num_font": {"size": 9}})
    c2.set_y_axis({"reverse": True, "num_font": {"size": 9}})
    ws.insert_chart(19, 6, c2, {"x_offset": 40, "y_offset": 6})
    ws.write(35, 0, b.L("Hinweis: Zeitraum jeder Kennzahl steht in ihrer Karte. Marge = „nicht definiert“, wenn der Umsatz 0 ist.",
                        "Note: each KPI card states its period. Margin shows “not defined” when revenue is 0."), b.F["help"])
    b.page(ws, landscape=True)
    b.protect(ws)
    return ws


# =============================================================== data quality
def build_dq(b):
    ws = b.add_sheet("dq", C.AMBER)
    b.banner(ws, 5, b.L("Datenqualität", "Data Quality"),
             b.L("Dauerhafte Prüfungen: zählen Hinweise in den Prüfspalten und Strukturfehler. Bleibt auch nach Einfügen/Kopieren aktiv.",
                 "Permanent checks: count findings in the check columns and structural problems. Stays active after paste/copy."))
    b.nav(ws, 2, ["start", "dash"])
    ws.set_column(0, 0, 54)
    ws.set_column(1, 1, 14)
    ws.set_column(2, 3, 40)
    th = b.F["th"]
    ws.write(4, 0, b.L("Prüfung", "Check"), th)
    ws.write(4, 1, b.L("Anzahl", "Count"), th)
    ws.write(4, 2, b.L("Was tun?", "What to do?"), th)
    txt = b.f(border=1, border_color=C.MID, text_wrap=True, valign="top")
    num = b.f(border=1, border_color=C.MID, num_format="0", align="center", bold=True)
    rows = []
    for tname, key in (("tblInc", "inc"), ("tblExp", "exp"), ("tblInv", "inv"), ("tblPay", "pay"), ("tblCust", "cust"), ("tblSupp", "supp"),
                       ("tblProj", "proj"), ("tblItem", "item"), ("tblMove", "move"),
                       ("tblFix", "fix"), ("tblRecur", "rcur"), ("tblBBud", "bbud"), ("tblSGoal", "sgoal"), ("tblBank", "bank"), ("tblRule", "rules")):
        if tname not in b.TT or "chk" not in [c.key for c in b.TT[tname].cols]:
            continue
        T = b.TT[tname]
        name = b.sname(key)
        rows.append((b.L(f"{name}: Zeilen mit Hinweis", f"{name}: rows with a finding"), f'=COUNTIF({T.c("chk")},"?*")',
                     b.L(f"Blatt „{name}“: Spalte Prüfung filtern", f"Sheet “{name}”: filter the Check column"), True))
    inc, exp = b.TT["tblInc"], b.TT["tblExp"]
    cat_exp = b.TT["tblCatExp"]
    rows.append((b.L("Ausgabekategorien über der Grenze der Kategorienanalyse", "Expense categories beyond the category-analysis limit"),
                 f"=MAX(0,ROWS({cat_exp.c('cat')})-{NCAT})", b.L(f"Auswertung zeigt max. {NCAT}; Rest steht unter „nicht zugeordnet“", f"Analysis shows max. {NCAT}; the rest is listed as “unassigned”"), True))
    rows.append((b.L("Ausgaben mit unbekannter Kategorie (Betrag, netto)", "Expenses with unknown category (net amount)"),
                 "=ROUND(" + f"{b.sref('ana')}!B{NCAT + 31}" + ",2)", b.L("Kategorie in Einstellungen anlegen oder Buchung korrigieren", "Add category in Settings or correct the entry"), False))
    rows.append((b.L("Buchungen vor dem Anfangsdatum des Bestands (werden im Kassenbestand nicht berücksichtigt)", "Entries before the opening date (not included in the cash position)"),
                 f'=COUNTIFS({inc.c("date")},"<"&BC_OpenDate)+COUNTIFS({exp.c("date")},"<"&BC_OpenDate)',
                 b.L("Anfangsdatum anpassen, falls das nicht gewollt ist", "Adjust the opening date if this is not intended"), True))
    if b.pro:
        rate = b.TT["tblRate"]
        rows.append((b.L("Steuersätze über der Grenze der Steuerübersicht (12)", "Tax rates beyond the limit of the tax overview (12)"),
                     f"=MAX(0,ROWS({rate.c('rate')})-{NRATE})", b.L("Steuerübersicht zeigt max. 12 Sätze; Rest in „nicht zugeordnet“", "Tax overview shows max. 12 rates; the rest goes to “unassigned”"), True))
    m = f"{b.sref('set')}!$B$12"
    rows.append((b.L("Beginn des Geschäftsjahres ungültig (keine ganze Zahl 1–12)", "Invalid first month of the fiscal year (not a whole number 1–12)"),
                 f"=IF(AND(ISNUMBER({m}),N({m})>=1,N({m})<=12),IF(N({m})=INT(N({m})),0,1),1)",
                 b.L("Monat in den Einstellungen korrigieren – bis dahin gilt Januar bzw. der abgerundete Wert", "Correct the month in Settings – until then January or the rounded-down value applies"), True))
    b.out["dq_fymonth"] = (ws.get_name(), f"B{5 + len(rows)}")
    r0 = 5
    for i, (label, f, todo, cnt) in enumerate(rows):
        r = r0 + i
        ws.write(r, 0, label, txt)
        b.wf(ws, f"B{r + 1}", f, num if cnt else b.f(border=1, border_color=C.MID, num_format=fw.MONEY, align="right"), reg=f"dq{i}")
        ws.write(r, 2, todo, txt)
    last = r0 + len(rows)
    ws.write(last, 0, b.L("Summe der Hinweise (Zähler)", "Total findings (counts)"), b.F["tot_l"])
    cnt_rows = [r0 + i + 1 for i, row in enumerate(rows) if row[3]]
    b.wf(ws, f"B{last + 1}", "=" + "+".join(f"B{x}" for x in cnt_rows), b.f(bold=True, bg_color="#E6ECF2", num_format="0", align="center"), reg="dq_total")
    b.define_name("dq_Total", f"={b.sref('dq')}!$B${last + 1}")
    ws.conditional_format(r0, 1, last, 1, {"type": "cell", "criteria": ">", "value": 0, "format": b.F["yel"]})
    ws.write(last + 2, 0, b.L(
        "Die Tabellen sind absichtlich nicht blattgeschützt, damit Excel sie beim Eintragen automatisch erweitert. Überschriebene Formelspalten werden in „Prüfung“ gemeldet.",
        "The tables are intentionally not sheet-protected so Excel can extend them automatically. Overwritten formula columns are reported in “Check”."), b.F["help"])
    b.page(ws, landscape=True)
    b.protect(ws)
    return ws


# =============================================================== start sheet
def build_start(b):
    ws = b.add_sheet("start", C.NAVY)
    ws.set_column(0, 0, 3)
    ws.set_column(1, 1, 34)
    ws.set_column(2, 2, 72)
    ws.set_row(0, 46)
    ws.merge_range(0, 0, 0, 2, f"{C.PRODUCT} {C.TIER_NAME[b.tier]}", b.F["title"])
    ws.set_row(1, 22)
    ws.merge_range(1, 0, 1, 2, f"{C.BRAND}  ·  {C.SLOGAN}  ·  v{C.VERSION}", b.F["sub"])
    r = 2
    if b.mode == "demo":
        ws.set_row(r, 30)
        ws.merge_range(r, 0, r, 2, b.L("DEMO-DATEN: erfundene Beispieldaten – vor produktiver Nutzung die leere Version verwenden.",
                                       "DEMO DATA: invented sample data – use the empty version for real work."), b.F["demo"])
        r += 1
    r += 1
    ws.merge_range(r, 1, r, 2, b.L("Navigation", "Navigation"), b.F["sec"])
    r += 1
    nav = [("setup", b.L("Einrichtung: erste Schritte mit Fortschrittsanzeige", "Setup: first steps with progress")),
           ("dash", b.L("Kennzahlen und Diagramme", "KPIs and charts")), ("inc", b.L("Einnahmen erfassen", "Record income")),
           ("exp", b.L("Ausgaben erfassen", "Record expenses"))]
    if not b.lite:
        nav += [("fix", b.L("Fixkosten verwalten", "Manage fixed costs")), ("rcur", b.L("Wiederkehrende Posten und 12-Monats-Vorschau", "Recurring items and 12-month preview")),
                ("sgoal", b.L("Spar- und Unternehmensziele", "Savings and company goals"))]
        if not b.pro:
            nav += [("bbud", b.L("Budgetplanung", "Budget plan")), ("yc", b.L("Jahresvergleich", "Year comparison"))]
    if b.pro:
        nav += [("cust", b.L("Kundenstamm", "Customer master data")), ("supp", b.L("Lieferantenstamm", "Supplier master data")),
                ("inv", b.L("Rechnungen und Gutschriften", "Invoices and credit notes")), ("pay", b.L("Zahlungseingänge und Erstattungen", "Payments and refunds")),
                ("rec", b.L("Offene Forderungen und Altersstruktur", "Open receivables and aging")), ("pab", b.L("Offene Verbindlichkeiten", "Open payables")),
                ("bud", b.L("Budget und Abweichungen", "Budget and variances")), ("tax", b.L("Steuerübersicht je Quartal", "Tax overview per quarter")),
                ("liq", b.L("Liquiditätsübersicht", "Liquidity overview")), ("yc", b.L("Jahresvergleich", "Year comparison")),
                ("rep", b.L("Managementbericht (druckfertig)", "Management report (print-ready)")),
                ("bdata", b.L("Bankdaten aus dem Import-Assistenten (große Mengen)", "Bank data from the Import Assistant (large volumes)")),
                ("brep", b.L("Bankauswertung je Monat und Kategorie", "Bank analysis by month and category")),
                ("health", b.L("Unternehmensgesundheit und Warnungen", "Company health and warnings")),
                ("bank", b.L("Schnellimport für kleine Mengen (bis ca. 1.000 Zeilen)", "Quick import for small batches (up to about 1,000 rows)")),
                ("rules", b.L("Kategorieregeln für den Bankimport", "Category rules for the bank import")),
                ("dun", b.L("Mahnübersicht mit Textentwürfen", "Dunning overview with text drafts")),
                ("res", b.L("Steuerrücklage (Planungshilfe)", "Tax reserve (planning aid)")),
                ("close", b.L("Monatsabschluss-Bericht", "Month-end closing report")),
                ("quote", b.L("Angebots- und Rechnungsvorlage", "Quote and invoice template"))]
    if b.ult:
        nav += [("proj", b.L("Projekte und Projektcontrolling", "Projects and project controlling")), ("item", b.L("Artikelstamm und Bestandsplanung", "Item master and stock planning")),
                ("move", b.L("Lagerbewegungen", "Stock movements")), ("calc", b.L("Preiskalkulation", "Price calculation")),
                ("be", b.L("Break-even-Analyse", "Break-even analysis")), ("scen", b.L("Szenarien (Annahmen)", "Scenarios (assumptions)")),
                ("fc", b.L("12-Monats-Liquiditätsprognose", "12-month liquidity forecast")), ("goal", b.L("Ziele", "Goals")),
                ("kpi", b.L("Erweiterte Kennzahlen und Rentabilität", "Extended KPIs and profitability")), ("ecom", b.L("E-Commerce-Gewinnrechner", "E-commerce profit calculator")),
                ("loan", b.L("Darlehens- und Tilgungsrechner", "Loan and repayment calculator")), ("pers", b.L("Personalkostenrechner", "Staff cost calculator")),
                ("invest", b.L("Investitionsrechnung (NPV, IRR, Amortisation)", "Investment appraisal (NPV, IRR, payback)")),
                ("stress", b.L("Liquiditäts-Stresstest", "Liquidity stress test")), ("subs", b.L("Abo- und Vertragsverwaltung", "Subscription manager")),
                ("fx", b.L("Fremdwährungen umrechnen (Rechenhilfe)", "Foreign currency converter (calculator)"))]
    nav += [("ana", b.L("Monats-, Jahres- und Kategorienübersicht", "Monthly, yearly and category overview")),
            ("dq", b.L("Datenqualität", "Data quality")), ("set", b.L("Einstellungen und Listen", "Settings and lists"))]
    group_fmt = b.f(bold=True, font_color=C.NAVY, bg_color="#E6ECF2", bottom=1, bottom_color=C.NAVY, indent=1)
    descs = dict(nav)
    grouped = set()
    for de, en, colour, keys in NAV_GROUPS:
        here = [k for k in keys if k in descs]
        if not here:
            continue
        ws.merge_range(r, 1, r, 2, b.L(de, en), group_fmt)
        r += 1
        for key in here:
            ws.write_url(r, 1, f"internal:{b.sref(key)}!A1", b.F["link"], b.sname(key))
            ws.write(r, 2, descs[key], b.F["txt"])
            b.ws[key].set_tab_color(colour)
            grouped.add(key)
            r += 1
    assert grouped == set(descs), set(descs) - grouped      # a new sheet must be put into a group
    write_start_texts(b, r + 1)
    return ws


    ws = b.ws["start"]
    r = 5 if b.mode == "demo" else 4
    # navigation links need target sheets to exist -> written after all sheets are built
    for (row, key) in b.start_links:
        ws.write_url(row, 1, f"internal:{b.sref(key)}!A1", b.F["link"], b.sname(key))
    # descriptions stored by the same order as nav in build_start (re-created here to avoid state)
    return ws


# start page: navigation grouped by what the user wants to do; the tab colour repeats the group
NAV_GROUPS = [
    ("Loslegen", "Get going", C.NAVY, ["setup", "set", "dash"]),
    ("Erfassen", "Record", C.EMERALD, ["inc", "exp", "fix", "rcur", "cust", "supp", "inv", "pay", "quote", "proj", "item", "move", "subs"]),
    ("Bankumsätze", "Bank transactions", "#0E7490", ["bdata", "brep", "bank", "rules"]),
    ("Auswerten und planen", "Analyse and plan", C.NAVY2, ["ana", "yc", "rec", "pab", "dun", "bbud", "bud", "sgoal", "goal", "tax", "res", "liq", "health",
                                                           "rep", "close", "kpi", "fc", "stress", "dq"]),
    ("Rechner", "Calculators", C.GREY, ["calc", "be", "scen", "ecom", "loan", "pers", "invest", "fx"]),
]


def write_start_texts(b, r):
    ws = b.ws["start"]
    ws.merge_range(r, 1, r, 2, b.L("So starten Sie", "Getting started"), b.F["sec"])
    steps = [
        b.L("1. Blatt „Einrichtung“ öffnen. Auf „Einstellungen“: Firmenname, Währung, Berichtsjahr, Stichtag und Anfangsbestand eintragen; Kategorien anpassen.",
            "1. Open the sheet “Setup”. On “Settings”: enter company name, currency, reporting year, as-of date and opening balance; adjust categories."),
        b.L("2. Einnahmen und Ausgaben direkt unter der letzten Tabellenzeile erfassen – graue Spalten rechnen automatisch.",
            "2. Enter income and expenses directly below the last table row – grey columns calculate automatically."),
        b.L("3. Dashboard öffnen und das Blatt „Datenqualität“ prüfen.", "3. Open the dashboard and check the “Data Quality” sheet."),
    ]
    if b.pro:
        steps.append(b.L("4. Bankumsätze (auch große Mengen): Datei „Optivance_Import_Assistent.html“ im Browser öffnen, CSV prüfen, Ergebnis in das Blatt „Bankdaten“ einfügen, dann „Bankauswertung“ öffnen.",
                         "4. Bank transactions (large volumes too): open “Optivance_Import_Assistant.html” in your browser, check the CSV, paste the result into “Bank Data”, then open “Bank Analysis”."))
    for s in steps:
        r += 1
        ws.set_row(r, 32)
        ws.merge_range(r, 1, r, 2, s, b.F["txt"])
    r += 2
    ws.merge_range(r, 1, r, 2, b.L("Wichtige Hinweise", "Important notes"), b.F["sec"])
    notes = [
        b.L("Blattschutz: Auswertungsblätter sind ohne Passwort geschützt (Schutz vor versehentlichem Überschreiben, keine Sicherheitsfunktion). Datenblätter sind ungeschützt, damit sich die Tabellen automatisch erweitern.",
            "Sheet protection: analysis sheets are protected without a password (protection against accidental overwriting, not a security feature). Data sheets are unprotected so tables can extend automatically."),
        b.L("Währung: nur Anzeige. Es findet keine automatische Umrechnung statt. Steuersätze sind Eingaben – dies ist keine Steuer- oder Rechtsberatung und kein Ersatz für zugelassene Buchhaltungssoftware.",
            "Currency: display only. No automatic conversion is performed. Tax rates are inputs – this is not tax or legal advice and no substitute for compliant accounting software."),
        b.L("Zeiträume: „Gesamtes Jahr“ enthält alle Buchungen des Berichtsjahres, „Ist bis Stichtag“ nur bis zum Stichtag (Einstellungen). Umsatz wird nach Rechnungs-/Buchungsdatum, Zahlungen nach Zahlungsdatum gerechnet.",
            "Periods: “Full year” includes all entries of the reporting year, “Actual to as-of” only up to the as-of date (Settings). Revenue follows invoice/entry date, cash follows payment date."),
        b.L(f"Version {C.VERSION} · {C.BRAND} · Makrofrei, lokal, ohne Internetverbindung. Nicht in allen Excel-Versionen getestet – siehe Kompatibilitätsbericht.",
            f"Version {C.VERSION} · {C.BRAND} · macro-free, local, no internet connection. Not tested in every Excel version – see the compatibility report."),
        b.L("Hilfe: Handbuch, FAQ und Fehlerbehebung liegen dem Paket bei. Support über den Shop, in dem Sie gekauft haben – bitte Version und Edition nennen.",
            "Help: manual, FAQ and troubleshooting are included in the package. Support via the shop you bought from – please state version and edition."),
    ]
    for s in notes:
        r += 1
        ws.set_row(r, 44)
        ws.merge_range(r, 1, r, 2, s, b.F["txt"])
    b.page(ws, landscape=False)
