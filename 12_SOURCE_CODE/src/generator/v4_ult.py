"""V4 Ultimate modules: loan calculator, staff cost calculator, investment appraisal, liquidity stress test,
subscription manager and foreign-currency converter.

Rules (same as the other V4 modules): native tables, no macros, no volatile functions beyond the existing as-of name,
no TEXT() date codes, every output registered in b.out so that tests compare it with reference_v4.compute_ult.
Planning aids only: all rates are inputs (assumptions); nothing here posts to the ledger."""
from ultimate import inputs_fmt, labelled
from v4 import iv_months, iv_names, lst_dv, reg_rows, sheet_head

import config as C
import fw
from core import msg
from fw import HDR, Col, Table


def W(b, key, default=None):
    v = b.ds.get("v4u", {}).get(key)
    return default if v is None else v


# =============================================================== schema (tables)
def extend_schema(b):
    TT, L = b.TT, b.L
    dvd = b.dv_date()
    ivn = iv_names(b)
    yes, no = b.t("yes"), b.t("no")
    ended = L("beendet", "ended")

    # ---------------- subscriptions
    def sub_chk(T):
        r = T.r
        blank = f'AND({r("name")}="",{r("net")}="")'
        parts = [
            msg(b, f'{r("name")}=""', "q_noname"),
            msg(b, f'NOT(ISNUMBER({r("net")}))', "q_nonet"),
            f'IF({r("mi")}=0,"{L("Intervall fehlt/ungültig", "Interval missing/invalid")}; ","")',
            f'IF(NOT(ISNUMBER({r("start")})),"{L("Beginn fehlt", "Start missing")}; ","")',
            f'IF(AND(ISNUMBER({r("start")}),ISNUMBER({r("cancel")}),{r("cancel")}<{r("start")}),"{L("Kündigung vor Beginn", "Cancellation before start")}; ","")',
            f'IF(AND({r("cat")}<>"",COUNTIF(lst_CatExp,{r("cat")})=0),"{b.t("q_unkcat")}; ","")',
        ]
        return f'=IF({blank},"",{"&".join(parts)})'

    def sub_next(T):
        r = T.r
        f0, A, k, mi = r("start"), "BC_AsOf", r("k"), r("mi")
        cand = (f'IF({f0}>={A},{f0},IF(EDATE({f0},{k}*{mi})>={A},EDATE({f0},{k}*{mi}),EDATE({f0},({k}+1)*{mi})))')
        return (f'=IF(OR(NOT(ISNUMBER({f0})),{mi}=0),"",IF({cand}>IF(ISNUMBER({r("cancel")}),{r("cancel")},DATE(2999,12,31)),"{ended}",{cand}))')

    TT["tblSub"] = Table(b, "tblSub", "subs", [
        Col("id", "ID", "ID", "id", 9),
        Col("name", "Abo / Dienst", "Subscription / service", "text", 28),
        Col("cat", "Kategorie", "Category", "text", 22, dv=lambda bb, T: bb.dv_list("lst_CatExp")),
        Col("net", "Betrag netto je Intervall", "Net amount per interval", "money", 16, dv=lambda bb, T: bb.dv_dec(0, 1e9)),
        Col("rate", "Steuersatz", "Tax rate", "pct", 9, dv=lambda bb, T: bb.dv_rate()),
        Col("iv", "Intervall", "Interval", "text", 15, dv=lambda bb, T: lst_dv(ivn)),
        Col("start", "Beginn", "Start", "date", 12, dv=dvd),
        Col("cancel", "Gekündigt zum (optional)", "Cancelled effective (optional)", "date", 14, dv={**dvd, "ignore_blank": True}),
        Col("notice", "Kündigungsfrist (Tage)", "Notice period (days)", "int", 11,
            dv={"validate": "integer", "criteria": "between", "minimum": 0, "maximum": 730, "ignore_blank": True,
                "error_message": L("Ganze Tage von 0 bis 730.", "Whole days from 0 to 730.")}),
        Col("mi", "Monate je Intervall", "Months per interval", "c_int", 10, f=lambda T: "=" + iv_months(b, T.r("iv"))),
        Col("act", "Aktiv am Stichtag", "Active at as-of", "c_text", 11,
            f=lambda T: (f'=IF({T.r("name")}="","",IF(AND(ISNUMBER({T.r("start")}),{T.r("start")}<=BC_AsOf,'
                         f'OR(NOT(ISNUMBER({T.r("cancel")})),{T.r("cancel")}>=BC_AsOf)),"{yes}","{no}"))')),
        Col("mon", "Monatsäquivalent netto", "Monthly equivalent net", "c_money", 15,
            f=lambda T: f'=IF(AND({T.r("act")}="{yes}",{T.r("mi")}>0),N({T.r("net")})/{T.r("mi")},0)'),
        Col("yr", "Jahresäquivalent netto", "Annual equivalent net", "c_money", 15, f=lambda T: f'={T.r("mon")}*12'),
        Col("k", "Perioden seit Beginn (Hilfsspalte)", "Periods since start (helper)", "c_int", 12,
            f=lambda T: (f'=IF(OR(NOT(ISNUMBER({T.r("start")})),{T.r("mi")}=0,{T.r("start")}>=BC_AsOf),0,'
                         f'ROUNDUP(((YEAR(BC_AsOf)-YEAR({T.r("start")}))*12+MONTH(BC_AsOf)-MONTH({T.r("start")}))/{T.r("mi")},0))')),
        Col("next", "Nächste Verlängerung", "Next renewal", "c_date", 14, f=sub_next),
        Col("by", "Kündigen bis", "Cancel by", "c_date", 13,
            f=lambda T: f'=IF(AND(ISNUMBER({T.r("next")}),NOT(ISNUMBER({T.r("cancel")}))),{T.r("next")}-N({T.r("notice")}),"")'),
        Col("due", "Frist in 30 Tagen", "Deadline within 30 days", "c_text", 11,
            f=lambda T: f'=IF(ISNUMBER({T.r("by")}),IF(AND({T.r("by")}>=BC_AsOf,{T.r("by")}<=BC_AsOf+30),"{yes}","{no}"),"")'),
        Col("chk", "Prüfung", "Check", "c_text", 34, f=sub_chk),
    ])

    # ---------------- foreign currency: rate table + converter (planning aid, never posts)
    def fx_chk(T):
        r = T.r
        blank = f'AND({r("code")}="",{r("rate")}="")'
        parts = [
            f'IF({r("code")}="","{L("Währung fehlt", "Currency missing")}; ","")',
            f'IF(NOT(ISNUMBER({r("rate")})),"{L("Kurs fehlt/keine Zahl", "Rate missing/not a number")}; ",IF({r("rate")}<=0,"{L("Kurs muss > 0 sein", "Rate must be > 0")}; ",""))',
            f'IF(AND({r("code")}<>"",COUNTIF({T.c("code")},{r("code")})>1),"{L("Währung doppelt", "Currency duplicated")}; ","")',
        ]
        return f'=IF({blank},"",{"&".join(parts)})'

    TT["tblFx"] = Table(b, "tblFx", "fx", [
        Col("code", "Währung (Code)", "Currency (code)", "text", 13),
        Col("name", "Bezeichnung", "Name", "text", 20),
        Col("rate", "Kurs: 1 Fremdwährung = … Basiswährung", "Rate: 1 foreign = … base currency", "rate", 20, dv=lambda bb, T: bb.dv_dec(0, 1e9)),
        Col("rdate", "Kurs vom", "Rate date", "date", 12, dv={**dvd, "ignore_blank": True}),
        Col("chk", "Prüfung", "Check", "c_text", 26, f=fx_chk),
    ])

    def conv_rate(T):
        r = T.r
        fx = TT["tblFx"]
        return (f'=IF(OR({r("amt")}="",{r("cur")}=""),"",IFERROR(IF(INDEX({fx.c("rate")},MATCH({r("cur")},{fx.c("code")},0))>0,'
                f'INDEX({fx.c("rate")},MATCH({r("cur")},{fx.c("code")},0)),""),""))')

    def conv_chk(T):
        r = T.r
        parts = [
            f'IF(AND({r("amt")}<>"",NOT(ISNUMBER({r("amt")}))),"{L("Betrag keine Zahl", "Amount not a number")}; ","")',
            f'IF(AND({r("amt")}<>"",{r("cur")}=""),"{L("Währung fehlt", "Currency missing")}; ","")',
            f'IF(AND({r("cur")}<>"",{r("rate")}=""),"{L("Währung/Kurs unbekannt", "Currency/rate unknown")}; ","")',
        ]
        return f'=IF(AND({r("amt")}="",{r("cur")}=""),"",{"&".join(parts)})'

    TT["tblConv"] = Table(b, "tblConv", "fx", [
        Col("amt", "Betrag (Fremdwährung)", "Amount (foreign)", "money", 16, dv=lambda bb, T: bb.dv_dec(-1e12, 1e12)),
        Col("cur", "Währung", "Currency", "text", 11, dv=lambda bb, T: {"validate": "list", "source": "=lst_FxCode", "ignore_blank": True,
                                                                          "error_message": L("Bitte eine Währung aus der Kurstabelle wählen.", "Please choose a currency from the rate table.")}),
        Col("rate", "Kurs", "Rate", "c_rate", 13, f=conv_rate),
        Col("base", "Betrag in Basiswährung", "Amount in base currency", "c_money", 18,
            f=lambda T: f'=IF(AND(ISNUMBER({T.r("amt")}),ISNUMBER({T.r("rate")})),{T.r("amt")}*{T.r("rate")},"")'),
        Col("chk", "Prüfung", "Check", "c_text", 26, f=conv_chk),
    ], left=7)


# =============================================================== build
def build(b):
    build_loan(b)
    build_pers(b)
    build_invest(b)
    build_stress(b)
    build_subs(b)
    build_fx(b)


def _calc_head(b, key, title_de, title_en, sub_de, sub_en, ncols=6):
    ws = b.add_sheet(key, C.NAVY2)
    b.banner(ws, ncols, b.L(title_de, title_en), b.L(sub_de, sub_en))
    b.nav(ws, 2, ["start", "dash"])
    ws.set_column(0, 0, 48)
    ws.set_column(1, ncols, 16)
    return ws


def _fmts(b):
    money = b.f(border=1, border_color=C.MID, num_format=fw.MONEY, bg_color=C.LIGHT)
    pct = b.f(border=1, border_color=C.MID, num_format="0.0%", bg_color=C.LIGHT, align="right")
    num = b.f(border=1, border_color=C.MID, num_format="#,##0.00", bg_color=C.LIGHT, align="right")
    intf = b.f(border=1, border_color=C.MID, num_format="0", bg_color=C.LIGHT, align="right")
    date = b.f(border=1, border_color=C.MID, num_format=b.datefmt, bg_color=C.LIGHT, align="center")
    return money, pct, num, intf, date


def _dv_num(ws, r, lo, hi, b, whole=False):
    spec = {"validate": "integer" if whole else "decimal", "criteria": "between", "minimum": lo, "maximum": hi, "ignore_blank": True,
            "error_message": b.L(f"Bitte eine Zahl von {lo} bis {hi} eingeben.", f"Please enter a number from {lo} to {hi}.")}
    ws.data_validation(r, 1, r, 1, spec)


# ---------------------------------------------------------------- loan
def build_loan(b):
    ws = _calc_head(b, "loan", "Darlehens- und Tilgungsrechner", "Loan and Repayment Calculator",
                    "Annuitätendarlehen mit gleichbleibender Monatsrate (Planungshilfe, keine Bankauskunft). Gebühren und Sondertilgungen sind nicht berücksichtigt.",
                    "Annuity loan with a constant monthly payment (planning aid, not a bank quote). Fees and extra repayments are not included.", 6)
    money, pct, num, intf, date = _fmts(b)
    L = W(b, "loan", {})
    ws.merge_range(3, 0, 3, 2, b.L("Eingaben (Annahmen)", "Inputs (assumptions)"), b.F["sec"])
    labelled(b, ws, 4, b.L("Darlehensbetrag", "Loan amount"), L.get("principal"), inputs_fmt(b, fw.MONEY))
    labelled(b, ws, 5, b.L("Nominalzins p. a.", "Nominal interest rate p.a."), L.get("rate"), inputs_fmt(b, "0.00%"))
    labelled(b, ws, 6, b.L("Laufzeit in Monaten (1–120)", "Term in months (1–120)"), L.get("months"), inputs_fmt(b, "0"))
    ws.write(7, 0, b.L("Auszahlungsdatum (optional)", "Disbursement date (optional)"), b.F["lab"])
    if L.get("start"):
        import datetime as dt
        ws.write_datetime(7, 1, dt.datetime.combine(L["start"], dt.time()), inputs_fmt(b, b.datefmt))
    else:
        ws.write_blank(7, 1, None, inputs_fmt(b, b.datefmt))
    _dv_num(ws, 4, 0.01, 1e12, b)
    _dv_num(ws, 5, 0, 1, b)
    _dv_num(ws, 6, 1, 120, b, whole=True)
    ws.data_validation(7, 1, 7, 1, {**b.dv_date(), "ignore_blank": True})
    ws.merge_range(9, 0, 9, 2, b.L("Ergebnis", "Result"), b.F["sec"])
    labelled(b, ws, 10, b.L("Eingaben gültig (1 = ja)", "Inputs valid (1 = yes)"),
             formula='=IFERROR(IF(AND(ISNUMBER(B5),ISNUMBER(B6),ISNUMBER(B7),B5>0,B6>=0,B6<=1,B7>=1,B7<=120,B7=INT(B7)),1,0),0)', fmt=intf, reg="loan_valid")
    labelled(b, ws, 11, b.L("Monatsrate", "Monthly payment"),
             formula='=IF($B$11=1,IF($B$6=0,$B$5/$B$7,$B$5*($B$6/12)/(1-(1+$B$6/12)^(-$B$7))),"")', fmt=money, reg="loan_pmt")
    labelled(b, ws, 12, b.L("Zinsen gesamt", "Total interest"), formula='=IF($B$11=1,B12*$B$7-$B$5,"")', fmt=money, reg="loan_int")
    labelled(b, ws, 13, b.L("Gesamtzahlung", "Total paid"), formula='=IF($B$11=1,B12*$B$7,"")', fmt=money, reg="loan_total")
    labelled(b, ws, 14, b.L("Restschuld nach letzter Rate (Kontrolle, ≈ 0)", "Balance after last payment (check, ≈ 0)"),
             formula='=IF($B$11=1,INDEX($F$19:$F$138,$B$7),"")', fmt=money, reg="loan_end")
    b.money_cf(ws, 11, 1, 14, 1)
    hdr = [b.L("Rate Nr.", "Payment no."), b.L("Datum", "Date"), b.L("Restschuld Beginn", "Opening balance"), b.L("Zinsen", "Interest"),
           b.L("Tilgung", "Principal"), b.L("Restschuld Ende", "Closing balance")]
    ws.set_row(17, 30)
    for j, h in enumerate(hdr):
        ws.write(17, j, h, b.F["th"])
    for i in range(120):
        x = 19 + i
        b.wf(ws, f"A{x}", f'=IF($B$11=1,IF({i + 1}<=$B$7,{i + 1},""),"")', intf)
        b.wf(ws, f"B{x}", f'=IF(OR(A{x}="",NOT(ISNUMBER($B$8))),"",EDATE($B$8,A{x}))', date)
        b.wf(ws, f"C{x}", f'=IF(A{x}="","",$B$5)' if i == 0 else f'=IF(A{x}="","",F{x - 1})', money)
        b.wf(ws, f"D{x}", f'=IF(A{x}="","",C{x}*$B$6/12)', money)
        b.wf(ws, f"E{x}", f'=IF(A{x}="","",$B$12-D{x})', money)
        b.wf(ws, f"F{x}", f'=IF(A{x}="","",C{x}-E{x})', money)
    b.money_cf(ws, 18, 2, 137, 5)
    sheet = b.sname("loan")
    for i in (0, 11, 59, 119):
        for k, col in (("int", "D"), ("prin", "E"), ("close", "F")):
            b.out[f"loan_p{i}_{k}"] = (sheet, f"{col}{19 + i}")
    for i in (0, 11):
        b.out[f"loan_p{i}_date"] = (sheet, f"B{19 + i}")
    ws.freeze_panes(18, 1)
    b.page(ws, landscape=False)
    b.protect(ws)


# ---------------------------------------------------------------- staff cost
def build_pers(b):
    ws = _calc_head(b, "pers", "Personalkostenrechner", "Staff Cost Calculator",
                    "Arbeitgeberkosten und Stundensatz je Mitarbeiter. Alle Sätze sind Ihre Annahmen – es sind keine gesetzlichen Werte hinterlegt.",
                    "Employer cost and hourly rate per employee. All rates are your assumptions – no statutory values are stored.", 6)
    money, pct, num, intf, date = _fmts(b)
    P = W(b, "pers", {})
    ws.merge_range(3, 0, 3, 2, b.L("Eingaben (Annahmen)", "Inputs (assumptions)"), b.F["sec"])
    rows = [("gross", b.L("Bruttogehalt je Monat", "Gross salary per month"), inputs_fmt(b, fw.MONEY), (0, 1e9)),
            ("months", b.L("Gehälter je Jahr (z. B. 12 oder 13)", "Salary payments per year (e.g. 12 or 13)"), inputs_fmt(b, "0.0"), (0, 24)),
            ("addon", b.L("Arbeitgeber-Nebenkosten in % vom Brutto (Annahme)", "Employer on-costs as % of gross (assumption)"), inputs_fmt(b, "0.0%"), (0, 1)),
            ("other", b.L("Sonstige Kosten je Jahr (Schulung, Ausstattung …)", "Other costs per year (training, equipment …)"), inputs_fmt(b, fw.MONEY), (0, 1e9)),
            ("hours", b.L("Wochenstunden", "Hours per week"), inputs_fmt(b, "0.0"), (0, 80)),
            ("weeks", b.L("Arbeitswochen je Jahr (nach Urlaub/Feiertagen)", "Working weeks per year (after leave/holidays)"), inputs_fmt(b, "0.0"), (0, 53)),
            ("prod", b.L("Produktiver Anteil der Arbeitszeit", "Productive share of working time"), inputs_fmt(b, "0.0%"), (0, 1))]
    for i, (k, lab, fm, (lo, hi)) in enumerate(rows):
        labelled(b, ws, 4 + i, lab, P.get(k), fm)
        _dv_num(ws, 4 + i, lo, hi, b)
    ws.merge_range(12, 0, 12, 2, b.L("Ergebnis", "Result"), b.F["sec"])
    nd = b.L("n. d.", "n/a")
    labelled(b, ws, 13, b.L("Bruttogehalt je Jahr", "Gross salary per year"), formula="=B5*B6", fmt=money, reg="pers_gross_y")
    labelled(b, ws, 14, b.L("Arbeitgeber-Nebenkosten je Jahr", "Employer on-costs per year"), formula="=B14*B7", fmt=money, reg="pers_addon_y")
    labelled(b, ws, 15, b.L("Sonstige Kosten je Jahr", "Other costs per year"), formula="=N(B8)", fmt=money, reg="pers_other_y")
    labelled(b, ws, 16, b.L("Gesamtkosten je Jahr", "Total cost per year"), formula="=B14+B15+B16", fmt=money, reg="pers_total_y")
    labelled(b, ws, 17, b.L("Gesamtkosten je Monat (Ø)", "Total cost per month (avg)"), formula="=B17/12", fmt=money, reg="pers_total_m")
    labelled(b, ws, 18, b.L("Bezahlte Stunden je Jahr", "Paid hours per year"), formula="=B9*B10", fmt=num, reg="pers_hours_y")
    labelled(b, ws, 19, b.L("Kosten je bezahlter Stunde", "Cost per paid hour"), formula=f'=IF(B19>0,B17/B19,"{nd}")', fmt=money, reg="pers_rate_paid")
    labelled(b, ws, 20, b.L("Kosten je produktiver Stunde", "Cost per productive hour"), formula=f'=IF(AND(B19>0,B11>0),B17/(B19*B11),"{nd}")', fmt=money, reg="pers_rate_prod")
    b.money_cf(ws, 13, 1, 20, 1)
    ws.write(22, 0, b.L("Hinweis: Das Blatt rechnet für eine Person. Für mehrere Mitarbeiter das Blatt je Person kopieren oder die Eingaben wechseln.",
                        "Note: the sheet calculates one person. For several employees copy the sheet per person or change the inputs."), b.F["help"])
    b.page(ws, landscape=False)
    b.protect(ws)


# ---------------------------------------------------------------- investment
def build_invest(b):
    ws = _calc_head(b, "invest", "Investitionsrechnung", "Investment Appraisal",
                    "Kapitalwert, interner Zinsfuß und Amortisation für bis zu 10 Jahre. Die Zahlungsströme sind Ihre Annahmen – keine Prognose.",
                    "Net present value, internal rate of return and payback for up to 10 years. The cash flows are your assumptions – not a forecast.", 7)
    money, pct, num, intf, date = _fmts(b)
    given = W(b, "invest", {})
    nd = b.L("n. d.", "n/a")
    ws.merge_range(3, 0, 3, 2, b.L("Eingaben (Annahmen)", "Inputs (assumptions)"), b.F["sec"])
    labelled(b, ws, 4, b.L("Anfangsauszahlung (Jahr 0)", "Initial outlay (year 0)"), given.get("outlay"), inputs_fmt(b, fw.MONEY))
    labelled(b, ws, 5, b.L("Kalkulationszins p. a. (Annahme)", "Discount rate p.a. (assumption)"), given.get("rate"), inputs_fmt(b, "0.00%"))
    _dv_num(ws, 4, 0, 1e12, b)
    _dv_num(ws, 5, 0, 1, b)
    hdr = [b.L("Jahr", "Year"), b.L("Zahlungssaldo", "Net cash flow"), b.L("Barwert", "Present value"), b.L("Kumuliert", "Cumulative"),
           b.L("Kumuliert (Barwert)", "Cumulative (PV)"), b.L("Hilfsspalte Amortisation", "Payback helper"), b.L("Hilfsspalte Amort. (Barwert)", "Payback helper (PV)")]
    ws.set_row(7, 30)
    for j, h in enumerate(hdr):
        ws.write(7, j, h, b.F["th_calc" if j >= 2 else "th"])
    cfs = given.get("cashflows", [])
    inp = inputs_fmt(b, fw.MONEY)
    for y in range(11):
        x = 9 + y                      # excel row
        ws.write_number(x - 1, 0, y, b.f(border=1, border_color=C.MID, num_format="0", align="center"))
        if y == 0:
            b.wf(ws, f"B{x}", "=-N($B$5)", money)
        else:
            v = cfs[y - 1] if y - 1 < len(cfs) else None
            if v is None:
                ws.write_blank(x - 1, 1, None, inp)
            else:
                ws.write_number(x - 1, 1, v, inp)
        b.wf(ws, f"C{x}", f"=N(B{x})/(1+$B$6)^A{x}", money)
        b.wf(ws, f"D{x}", f"=SUM(B$9:B{x})", money)
        b.wf(ws, f"E{x}", f"=SUM(C$9:C{x})", money)
        if y == 0:
            ws.write_blank(x - 1, 5, None, num)
            ws.write_blank(x - 1, 6, None, num)
        else:
            b.wf(ws, f"F{x}", f'=IF(AND(D{x}>=0,D{x - 1}<0),A{x}-1+(-D{x - 1})/B{x},"")', num)
            b.wf(ws, f"G{x}", f'=IF(AND(E{x}>=0,E{x - 1}<0),A{x}-1+(-E{x - 1})/C{x},"")', num)
    ws.data_validation(9, 1, 18, 1, {"validate": "decimal", "criteria": "between", "minimum": -1e12, "maximum": 1e12, "ignore_blank": True,
                                     "error_message": b.L("Bitte eine Zahl eingeben (Einzahlung +, Auszahlung −).", "Please enter a number (inflow +, outflow −).")})
    b.money_cf(ws, 8, 1, 18, 4)
    ws.merge_range(20, 0, 20, 2, b.L("Ergebnis", "Result"), b.F["sec"])
    labelled(b, ws, 21, b.L("Kapitalwert (NPV)", "Net present value (NPV)"), formula="=SUM(C9:C19)", fmt=money, reg="inv_npv")
    labelled(b, ws, 22, b.L("Interner Zinsfuß (IRR)", "Internal rate of return (IRR)"), formula=f'=IFERROR(IF(IRR(B9:B19)<-0.5,"{nd}",IRR(B9:B19)),"{nd}")', fmt=pct, reg="inv_irr")
    labelled(b, ws, 23, b.L("Amortisationsdauer in Jahren (ohne Verzinsung)", "Payback period in years (undiscounted)"),
             formula=f'=IF(COUNT(F10:F19)=0,"{nd}",MIN(F10:F19))', fmt=num, reg="inv_payback")
    labelled(b, ws, 24, b.L("Amortisationsdauer in Jahren (mit Verzinsung)", "Payback period in years (discounted)"),
             formula=f'=IF(COUNT(G10:G19)=0,"{nd}",MIN(G10:G19))', fmt=num, reg="inv_dpayback")
    labelled(b, ws, 25, b.L("Profitability Index (Barwert Rückflüsse ÷ Auszahlung)", "Profitability index (PV of inflows ÷ outlay)"),
             formula=f'=IF(N(B5)>0,SUM(C10:C19)/B5,"{nd}")', fmt=num, reg="inv_pi")
    labelled(b, ws, 26, b.L("Summe Rückflüsse (nominal)", "Total inflows (nominal)"), formula="=SUM(B10:B19)", fmt=money, reg="inv_sum")
    b.money_cf(ws, 21, 1, 26, 1)
    ws.write(27, 0, b.L("Der IRR wird nur berechnet, wenn die Zahlungen das Vorzeichen wechseln; sonst (oder bei einem Ergebnis unter −50 %) steht „n. d.“. Amortisation: Jahr, in dem die kumulierten Zahlungen erstmals ≥ 0 sind (linear interpoliert).",
                        "The IRR is only calculated when the cash flows change sign; otherwise (or if the result is below −50 %) “n/a”. Payback: the year in which cumulative cash flow first reaches ≥ 0 (linearly interpolated)."), b.F["help"])
    sn = b.sref("invest")
    b.wf(ws, "I4", f'="{b.L("Kumulierter Zahlungssaldo", "Cumulative cash flow")} ("&BC_Cur&")"', b.f(font_size=8, font_color="#FFFFFF"))
    ch = b.wb.add_chart({"type": "column"})
    ch.add_series({"name": b.L("Kumuliert", "Cumulative"), "categories": f"={sn}!$A$9:$A$19", "values": f"={sn}!$D$9:$D$19",
                   "fill": {"color": C.EMERALD}, "invert_if_negative": True, "invert_if_negative_color": C.NAVY2})
    b.style_chart(ch, f"={sn}!$I$4", 480, 280)
    ch.set_y_axis({"num_format": "#,##0", "major_gridlines": {"visible": True, "line": {"color": C.MID}}})
    ws.insert_chart(3, 8, ch, {"x_offset": 10})
    b.page(ws, landscape=True)
    b.protect(ws)


# ---------------------------------------------------------------- stress test
STRESS_ROWS = 6


def build_stress(b):
    ws = _calc_head(b, "stress", "Liquiditäts-Stresstest", "Liquidity Stress Test",
                    "Vergleicht Szenarien über 12 Monate: Umsatzrückgang, verspätete Zahlungen und höhere Fixkosten. Alle Werte sind Ihre Annahmen – keine Prognose.",
                    "Compares scenarios over 12 months: revenue drop, late customer payments and higher fixed costs. All values are your assumptions – not a forecast.", 21)
    money, pct, num, intf, date = _fmts(b)
    S = W(b, "stress", {})
    nd = b.L("–", "–")
    ws.set_column(0, 0, 40)
    ws.set_column(1, 3, 14)
    ws.set_column(4, 15, 11)
    ws.set_column(16, 20, 14)
    ws.merge_range(3, 0, 3, 2, b.L("Basisannahmen je Monat", "Base assumptions per month"), b.F["sec"])
    labelled(b, ws, 4, b.L("Liquide Mittel zu Beginn", "Opening cash"), S.get("cash"), inputs_fmt(b, fw.MONEY))
    labelled(b, ws, 5, b.L("Zahlungseingänge aus Umsatz je Monat (Basis)", "Cash receipts from revenue per month (base)"), S.get("rev"), inputs_fmt(b, fw.MONEY))
    labelled(b, ws, 6, b.L("Fixe Auszahlungen je Monat", "Fixed payments per month"), S.get("fixed"), inputs_fmt(b, fw.MONEY))
    labelled(b, ws, 7, b.L("Variable Auszahlungen in % vom Umsatz", "Variable payments as % of revenue"), S.get("var"), inputs_fmt(b, "0.0%"))
    labelled(b, ws, 8, b.L("Mindestreserve (Ziel)", "Minimum cash reserve (target)"), S.get("reserve"), inputs_fmt(b, fw.MONEY))
    for r, (lo, hi) in zip(range(4, 9), ((-1e12, 1e12), (0, 1e12), (0, 1e12), (0, 1), (0, 1e12)), strict=False):
        _dv_num(ws, r, lo, hi, b)
    # helper row with month numbers (numeric) and header row
    hr, hh = 10, 11
    ws.write(hr, 0, b.L("Monatsnummer (Hilfszeile)", "Month number (helper row)"), b.F["help"])
    for m in range(12):
        ws.write_number(hr, 4 + m, m + 1, b.f(font_size=8, font_color=C.GREY, align="center"))
    heads = [b.L("Szenario", "Scenario"), b.L("Umsatz-Änderung", "Revenue change"), b.L("Zahlungsverzug (Tage)", "Payment delay (days)"), b.L("Fixkosten-Änderung", "Fixed-cost change")]
    heads += [f"M{m + 1}" for m in range(12)]
    heads += [b.L("Tiefster Stand", "Lowest balance"), b.L("Erster Monat < 0", "First month < 0"), b.L("Monate unter Reserve", "Months below reserve"),
              b.L("Stand Monat 12", "Balance month 12"), b.L("Bewertung", "Assessment")]
    ws.set_row(hh, 32)
    for j, h in enumerate(heads):
        ws.write(hh, j, h, b.F["th"] if j < 4 else b.F["th_calc"])
    sc = S.get("scenarios", [])
    inp_t = b.f(bg_color=C.PALE_YEL, border=1, border_color=C.MID, locked=False)
    inp_p = inputs_fmt(b, "0.0%")
    inp_i = inputs_fmt(b, "0")
    ok_t, warn_t, bad_t = b.L("OK", "OK"), b.L("Unter Reserve", "Below reserve"), b.L("Kritisch", "Critical")
    for i in range(STRESS_ROWS):
        x = 13 + i
        rec = sc[i] if i < len(sc) else None
        if rec and rec.get("name"):
            ws.write_string(x - 1, 0, rec["name"], inp_t)
        else:
            ws.write_blank(x - 1, 0, None, inp_t)
        for j, (k, fm) in enumerate((("chg", inp_p), ("delay", inp_i), ("cost", inp_p)), start=1):
            v = rec.get(k) if rec else None
            if v is None:
                ws.write_blank(x - 1, j, None, fm)
            else:
                ws.write_number(x - 1, j, v, fm)
        for m in range(12):
            col = fw.xl_col_to_name(4 + m)
            prev = "$B$5" if m == 0 else f"{fw.xl_col_to_name(3 + m)}{x}"
            rev = f"$B$6*(1+N($B{x}))"
            b.wf(ws, f"{col}{x}", (f'=IF($A{x}="","",{prev}+IF({m + 1}>ROUNDUP(N($C{x})/30,0),{rev},0)-({rev}*$B$8+$B$7*(1+N($D{x}))))'), money)
        rng = f"$E{x}:$P{x}"
        b.wf(ws, f"Q{x}", f'=IF($A{x}="","",MIN({rng}))', money)
        b.wf(ws, f"R{x}", f'=IF($A{x}="","",IF(COUNTIF({rng},"<0")=0,"{nd}",13-SUMPRODUCT(MAX(({rng}<0)*(13-$E$11:$P$11)))))', intf)
        b.wf(ws, f"S{x}", f'=IF($A{x}="","",COUNTIF({rng},"<"&$B$9))', intf)
        b.wf(ws, f"T{x}", f'=IF($A{x}="","",P{x})', money)
        b.wf(ws, f"U{x}", f'=IF($A{x}="","",IF(Q{x}<0,"{bad_t}",IF(Q{x}<$B$9,"{warn_t}","{ok_t}")))', b.f(border=1, border_color=C.MID, bg_color=C.LIGHT, align="center"))
        sheet = b.sname("stress")
        for k, col in (("min", "Q"), ("neg", "R"), ("res", "S"), ("end", "T"), ("st", "U"), ("m1", "E"), ("m6", "J")):
            b.out[f"stress_{k}{i}"] = (sheet, f"{col}{x}")
    first, last = 12, 12 + STRESS_ROWS - 1
    b.money_cf(ws, first, 4, last, 16)
    b.money_cf(ws, first, 19, last, 19)
    ws.conditional_format(first, 4, last, 15, {"type": "cell", "criteria": "<", "value": 0, "format": b.F["red"]})
    ws.conditional_format(first, 20, last, 20, {"type": "text", "criteria": "containing", "value": bad_t, "format": b.F["red"]})
    ws.conditional_format(first, 20, last, 20, {"type": "text", "criteria": "containing", "value": warn_t, "format": b.F["yel"]})
    ws.write(19, 0, b.L("Rechenweg je Monat: Stand = Vorstand + Zahlungseingang − (Umsatz × variabler Anteil + Fixkosten × (1 + Änderung)). "
                        "Zahlungsverzug verschiebt die Eingänge um aufgerundet Tage ÷ 30 Monate; Kosten fallen sofort an. Leere Szenarien (ohne Name) werden nicht gerechnet.",
                        "Monthly logic: balance = prior balance + receipts − (revenue × variable share + fixed × (1 + change)). Payment delay shifts receipts by days ÷ 30 rounded up in months; "
                        "costs fall immediately. Scenarios without a name are not calculated."), b.F["help"])
    # chart: first 4 scenarios
    sn = b.sref("stress")
    ch = b.wb.add_chart({"type": "line"})
    pal = [C.EMERALD, C.NAVY2, "#D97706", "#7C3AED"]
    for i in range(4):
        x = 13 + i
        ch.add_series({"name": f"={sn}!$A${x}", "categories": f"={sn}!$E$12:$P$12", "values": f"={sn}!$E${x}:$P${x}",
                       "line": {"color": pal[i], "width": 2.25}})
    b.wf(ws, "W4", f'="{b.L("Kontostand nach Szenario", "Balance by scenario")} ("&BC_Cur&")"', b.f(font_size=8, font_color="#FFFFFF"))
    b.style_chart(ch, f"={sn}!$W$4", 620, 300)
    ch.set_y_axis({"num_format": "#,##0", "major_gridlines": {"visible": True, "line": {"color": C.MID}}})
    ws.insert_chart(23, 0, ch, {"x_offset": 10})
    ws.freeze_panes(hh + 1, 1)
    b.page(ws, landscape=True)
    b.protect(ws)


# ---------------------------------------------------------------- subscriptions
def build_subs(b):
    T = b.TT["tblSub"]
    ws = sheet_head(b, "subs", C.EMERALD, "Abo- und Vertragsverwaltung", "Subscription Manager",
                    "Laufende Abos mit Intervall, nächster Verlängerung und letztem Kündigungstermin. Es wird nichts gekündigt oder gebucht – die Tabelle erinnert nur.",
                    "Running subscriptions with interval, next renewal and last cancellation date. Nothing is cancelled or posted – the table only reminds you.", len(T.cols))
    money = b.f(bold=True, font_size=12, font_color=C.NAVY, bg_color=C.LIGHT, num_format=fw.MONEY, border=1, border_color=C.MID)
    intf = b.f(bold=True, font_size=12, font_color=C.NAVY, bg_color=C.LIGHT, num_format="0", border=1, border_color=C.MID)
    lab = b.F["lab"]
    yes = b.t("yes")
    ws.merge_range(3, 0, 3, 2, b.L("Abo-Kosten je Monat (netto), aktive Posten", "Subscription cost per month (net), active items"), lab)
    b.wf(ws, "D4", f"=SUM({T.c('mon')})", money, reg="sub_month")
    ws.write(3, 5, b.L("je Jahr", "per year"), lab)
    b.wf(ws, "G4", f"=SUM({T.c('yr')})", money, reg="sub_year")
    ws.write(3, 7, b.L("aktiv", "active"), lab)
    b.wf(ws, "I4", f'=COUNTIF({T.c("act")},"{yes}")', intf, reg="sub_active")
    ws.write(3, 9, b.L("Frist ≤ 30 Tage", "deadline ≤ 30 days"), lab)
    b.wf(ws, "L4", f'=COUNTIF({T.c("due")},"{yes}")', intf, reg="sub_due")
    rows = W(b, "subs", [])
    first, last = b.table(ws, T, rows, min_rows=3)
    reg_rows(b, T, "sub", ("mon", "yr", "next", "by", "due", "act"), len(rows))
    ws.freeze_panes(HDR + 1, 2)
    chk = T.letter("chk")
    ws.conditional_format(first, 0, last, len(T.cols) - 1, {"type": "formula", "criteria": f'=LEN(${chk}{first + 1})>0', "format": b.F["red"]})
    due = T.letter("due")
    ws.conditional_format(first, 0, last, len(T.cols) - 1, {"type": "formula", "criteria": f'=${due}{first + 1}="{yes}"', "format": b.F["yel"]})
    b.page(ws, landscape=True, repeat=(HDR, HDR))


# ---------------------------------------------------------------- foreign currency
def build_fx(b):
    TF, TC = b.TT["tblFx"], b.TT["tblConv"]
    ws = sheet_head(b, "fx", C.EMERALD, "Fremdwährungen umrechnen", "Foreign Currency Converter",
                    "Kurse selbst eintragen (z. B. aus Ihrer Bank oder der EZB) – es sind keine Kurse hinterlegt. Die Umrechnung ist nur eine Rechenhilfe und bucht nichts.",
                    "Enter rates yourself (e.g. from your bank or the ECB) – no rates are stored. The conversion is only a calculator and posts nothing.", 13)
    money = b.f(bold=True, font_size=12, font_color=C.NAVY, bg_color=C.LIGHT, num_format=fw.MONEY, border=1, border_color=C.MID)
    ws.write(3, 7, b.L("Summe in Basiswährung", "Total in base currency"), b.F["lab"])
    b.wf(ws, "K4", f"=SUM({TC.c('base')})", money, reg="fx_total")
    ws.write(3, 0, b.L("Basiswährung (Einstellungen):", "Base currency (Settings):"), b.F["lab"])
    b.wf(ws, "C4", "=BC_Cur", b.f(bold=True, font_color=C.NAVY, align="center"))
    rates = W(b, "fx", [])
    f1, l1 = b.table(ws, TF, rates, min_rows=8, widths=True)
    conv = W(b, "conv", [])
    b.table(ws, TC, conv, min_rows=10, widths=True)
    sn = b.sref("fx")
    b.define_name("lst_FxCode", f"={sn}!$A${f1 + 1}:$A${l1 + 1}")
    reg_rows(b, TC, "fx", ("rate", "base"), len(conv))
    b.money_cf(ws, TC.top + 1, TC.left + 3, TC.top + TC.nrows, TC.left + 3)
    ws.freeze_panes(HDR + 1, 0)
    ws.conditional_format(f1, 0, l1, len(TF.cols) - 1, {"type": "formula", "criteria": f'=LEN(${TF.letter("chk")}{f1 + 1})>0', "format": b.F["red"]})
    ws.conditional_format(TC.top + 1, TC.left, TC.top + TC.nrows, TC.left + len(TC.cols) - 1,
                          {"type": "formula", "criteria": f'=LEN(${TC.letter("chk")}{TC.top + 2})>0', "format": b.F["red"]})
    b.page(ws, landscape=True, repeat=(HDR, HDR))
