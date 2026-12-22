"""Professional modules: customers, suppliers, invoices, payments, receivables, payables, budget, tax, liquidity,
year comparison and management report."""
import config as C
import fw
from xlsxwriter.utility import xl_rowcol_to_cell
from core import NCAT, NRATE, cash_in, cash_net, cash_out, crit, expenses, msg, revenue
from fw import HDR, Col, Table

NB = 12  # rows of the budget chart


# =============================================================== schema
def extend_schema(b):
    TT, L = b.TT, b.L
    dvd = b.dv_date()
    lst = lambda n: (lambda bb, T: bb.dv_list(n))
    yes, no = b.t("yes"), b.t("no")

    # ---------------- customers / suppliers
    def party_chk(kind):
        def f(T):
            r = T.r
            blank = f'AND({r("name")}="",{r("id")}="")'
            parts = [msg(b, f'{r("name")}=""', "q_noname"),
                     msg(b, f'AND({r("name")}<>"",COUNTIF({T.c("name")},{r("name")})>1)', "q_dupname"),
                     msg(b, f'AND({r("id")}<>"",COUNTIF({T.c("id")},{r("id")})>1)', "q_dupid"),
                     msg(b, f'AND(ISNUMBER({r("terms")}),{r("terms")}<0)', "q_negterm")]
            return f'=IF({blank},"",{"&".join(parts)})'
        return f

    cust_cols = [
        Col("id", "Kunden-ID", "Customer ID", "id", 12), Col("name", "Name", "Name", "text", 30), Col("city", "Ort", "City", "text", 18),
        Col("terms", "Zahlungsziel (Tage)", "Payment terms (days)", "int", 12, dv={"validate": "integer", "criteria": "between", "minimum": 0, "maximum": 365, "ignore_blank": True}),
        Col("mail", "Kontakt", "Contact", "text", 28),
        Col("rev", "Umsatz netto (Jahr)", "Revenue net (year)", "c_money", 16,
            f=lambda T: f'=SUMIFS({TT["tblInv"].c("netw")},{TT["tblInv"].c("cust")},{T.r("name")},{crit(TT["tblInv"], "date", "BC_FYStart", "BC_FYEnd")})'
                        f'+SUMIFS({TT["tblInc"].c("net")},{TT["tblInc"].c("cust")},{T.r("name")},{crit(TT["tblInc"], "date", "BC_FYStart", "BC_FYEnd")})'),
        Col("open", "Offen zum Stichtag", "Open at as-of", "c_money", 16,
            f=lambda T: f'=SUMIFS({TT["tblInv"].c("open")},{TT["tblInv"].c("cust")},{T.r("name")})'),
        Col("chk", "Prüfung", "Check", "c_text", 32, f=party_chk("c")),
    ]
    TT["tblCust"] = Table(b, "tblCust", "cust", cust_cols)
    supp_cols = [
        Col("id", "Lieferanten-ID", "Supplier ID", "id", 12), Col("name", "Name", "Name", "text", 30), Col("city", "Ort", "City", "text", 18),
        Col("terms", "Zahlungsziel (Tage)", "Payment terms (days)", "int", 12, dv={"validate": "integer", "criteria": "between", "minimum": 0, "maximum": 365, "ignore_blank": True}),
        Col("mail", "Kontakt", "Contact", "text", 28),
        Col("exp", "Ausgaben netto (Jahr)", "Expenses net (year)", "c_money", 16,
            f=lambda T: f'=SUMIFS({TT["tblExp"].c("net")},{TT["tblExp"].c("supp")},{T.r("name")},{crit(TT["tblExp"], "date", "BC_FYStart", "BC_FYEnd")})'),
        Col("open", "Offen zum Stichtag", "Open at as-of", "c_money", 16,
            f=lambda T: f'=SUMIFS({TT["tblExp"].c("open")},{TT["tblExp"].c("supp")},{T.r("name")})'),
        Col("chk", "Prüfung", "Check", "c_text", 32, f=party_chk("s")),
    ]
    TT["tblSupp"] = Table(b, "tblSupp", "supp", supp_cols)
    b.define_name_later = []

    # ---------------- invoices
    t_inv, t_cn = b.t("t_inv"), b.t("t_cn")

    def inv_chk(T):
        r = T.r
        blank = f'AND({r("id")}="",{r("date")}="",{r("net")}="")'
        parts = [
            msg(b, f'{r("id")}=""', "q_noid"),
            msg(b, f'AND({r("id")}<>"",COUNTIF({T.c("id")},{r("id")})>1)', "s_dup"),
            msg(b, f'AND({r("type")}<>"{t_inv}",{r("type")}<>"{t_cn}")', "q_badtype"),
            f'IF(NOT(ISNUMBER({r("date")})),"{b.t("q_nodate")}; ",IF(OR({r("date")}<DATE(2000,1,1),{r("date")}>DATE(2100,12,31)),"{b.t("q_baddate")}; ",""))',
            msg(b, f'AND(ISNUMBER({r("due")}),ISNUMBER({r("date")}),{r("due")}<{r("date")})', "q_dueprev"),
            f'IF({r("cust")}="","{b.t("q_nocust")}; ",IF(COUNTIF(lst_Cust,{r("cust")})=0,"{b.t("q_unkparty")}; ",""))',
            msg(b, f'NOT(ISNUMBER({r("net")}))', "q_nonet"),
            msg(b, f'AND(ISNUMBER({r("net")}),{r("net")}<0)', "q_negsale"),
            f'IF(NOT(ISNUMBER({r("rate")})),"{b.t("q_norate")}; ",IF(OR({r("rate")}<0,{r("rate")}>1),"{b.t("q_badrate")}; ",IF(COUNTIF(lst_Rate,{r("rate")})=0,"{b.t("q_unkrate")}; ","")))',
            msg(b, f'AND({r("type")}="{t_cn}",COUNTIF({T.c("id")},{r("ref")})=0)', "q_cnref"),
            msg(b, f'AND({r("canc")}<>"",{r("canc")}<>"{yes}",{r("canc")}<>"{no}")', "q_badyn"),
            msg(b, f'NOT(_xlfn.ISFORMULA({r("gross")}))', "q_formula"),
        ]
        if b.ult:
            parts.append(msg(b, f'AND({r("proj")}<>"",COUNTIF(lst_Proj,{r("proj")})=0)', "q_unkproj"))
        return f'=IF({blank},"",{"&".join(parts)})'

    def status(T):
        r = T.r
        s = lambda k: b.t(k)
        inner = (f'IF(ABS({r("diff")})<0.005,"{s("s_paid")}",IF({r("diff")}<0,"{s("s_ovp")}",IF({r("dover")}>0,"{s("s_over")}",'
                 f'IF({r("settled")}<>0,"{s("s_part")}","{s("s_open")}"))))')
        cn = f'IF(ABS({r("diff")})<0.005,"{s("s_settled")}",IF({r("diff")}<0,"{s("s_credit")}","{s("s_ovp")}"))'
        return (f'=IF({r("id")}="","",IF({r("first")}=0,"{s("s_dup")}",IF({r("canc")}="{yes}","{s("s_canc")}",'
                f'IF(NOT(ISNUMBER({r("date")})),"{s("s_nodate")}",IF({r("date")}>BC_AsOf,"{s("s_after")}",'
                f'IF({r("type")}="{t_cn}",{cn},{inner}))))))')

    inv_cols = [
        Col("id", "Rechnungsnr.", "Invoice no.", "id", 14),
        Col("type", "Typ", "Type", "text", 12, dv=lambda bb, T: {"validate": "list", "source": [t_inv, t_cn], "error_type": "warning"}),
        Col("date", "Rechnungsdatum", "Invoice date", "date", 13, dv=dvd),
        Col("due", "Fällig am (optional)", "Due date (optional)", "date", 13, dv={**dvd, "ignore_blank": True}),
        Col("cust", "Kunde", "Customer", "text", 24, dv=lst("lst_Cust")),
        Col("desc", "Beschreibung", "Description", "text", 28),
        *([Col("proj", "Projekt", "Project", "text", 18, dv=lst("lst_Proj"))] if b.ult else []),
        Col("net", "Netto (positiv)", "Net (positive)", "money", 14, dv=lambda bb, T: bb.dv_dec(0, 1e9)),
        Col("rate", "Steuersatz", "Tax rate", "pct", 10, dv=lambda bb, T: bb.dv_pct()),
        Col("ref", "Bezug (Gutschrift zu Rechnung)", "Reference (credit note for invoice)", "text", 18),
        Col("canc", "Storniert", "Cancelled", "text", 10, dv=lambda bb, T: {"validate": "list", "source": [yes, no], "ignore_blank": True}),
        Col("duee", "Fälligkeit (wirksam)", "Due date (effective)", "c_date", 13,
            f=lambda T: (f'=IF(ISNUMBER({T.r("due")}),{T.r("due")},IF(ISNUMBER({T.r("date")}),{T.r("date")}+IFERROR(IF(N(INDEX({TT["tblCust"].c("terms")},'
                         f'MATCH({T.r("cust")},{TT["tblCust"].c("name")},0)))>0,INDEX({TT["tblCust"].c("terms")},MATCH({T.r("cust")},{TT["tblCust"].c("name")},0)),BC_Terms),BC_Terms),""))')),
        Col("first", "Erstes Vorkommen (1/0)", "First occurrence (1/0)", "c_int", 10,
            f=lambda T: f'=IF({T.r("id")}="",0,IF(MATCH({T.r("id")},{T.c("id")},0)=ROW()-ROW({T.name}[[#Headers],[{T.h("id")}]]),1,0))'),
        Col("nets", "Netto (±)", "Net (±)", "c_money", 14,
            f=lambda T: f'=IF({T.r("type")}="{t_cn}",-1,1)*N({T.r("net")})'),
        Col("vat", "MwSt (±)", "VAT (±)", "c_money", 13, f=lambda T: f'=ROUND({T.r("nets")}*N({T.r("rate")}),2)'),
        Col("gross", "Brutto (±)", "Gross (±)", "c_money", 14, f=lambda T: f'={T.r("nets")}+{T.r("vat")}'),
        Col("cnt", "Zählt (1/0)", "Counts (1/0)", "c_int", 9,
            f=lambda T: f'=IF(AND({T.r("first")}=1,{T.r("canc")}<>"{yes}",ISNUMBER({T.r("date")})),1,0)'),
        Col("netw", "Netto wirksam", "Net effective", "c_money", 14, f=lambda T: f'={T.r("cnt")}*{T.r("nets")}'),
        Col("vatw", "MwSt wirksam", "VAT effective", "c_money", 13, f=lambda T: f'={T.r("cnt")}*{T.r("vat")}'),
        Col("act", "Aktiv zum Stichtag (1/0)", "Active at as-of (1/0)", "c_int", 10,
            f=lambda T: f'=IF(AND({T.r("cnt")}=1,ISNUMBER({T.r("date")}),{T.r("date")}<=BC_AsOf),1,0)'),
        Col("settled", "Beglichen bis Stichtag", "Settled to as-of", "c_money", 15,
            f=lambda T: (f'=IF({T.r("act")}=0,0,SUMIFS({TT["tblPay"].c("cash")},{TT["tblPay"].c("inv")},{T.r("id")},{TT["tblPay"].c("date")},"<="&BC_AsOf)'
                         f'+SUMIFS({TT["tblPay"].c("skg")},{TT["tblPay"].c("inv")},{T.r("id")},{TT["tblPay"].c("date")},"<="&BC_AsOf))')),
        Col("diff", "Saldo (Brutto − beglichen)", "Balance (gross − settled)", "c_money", 15,
            f=lambda T: f'=IF({T.r("act")}=1,ROUND({T.r("gross")}-{T.r("settled")},2),0)'),
        Col("open", "Offen", "Open", "c_money", 13, f=lambda T: f'=IF({T.r("act")}=1,MAX({T.r("diff")},0),0)'),
        Col("over", "Überzahlung / Guthaben", "Overpayment / credit", "c_money", 15, f=lambda T: f'=IF({T.r("act")}=1,MAX(-{T.r("diff")},0),0)'),
        Col("dover", "Tage überfällig", "Days overdue", "c_int", 10,
            f=lambda T: f'=IF(AND({T.r("open")}>0,ISNUMBER({T.r("duee")})),MAX(0,BC_AsOf-{T.r("duee")}),0)'),
        Col("drk", "Mahn-Rang (Hilfsspalte)", "Dunning rank (helper)", "c_money", 12,
            f=lambda T: f'=IF(AND({T.r("open")}>0,{T.r("dover")}>0),{T.r("dover")}+(1000000-ROW())/10000000,"")'),
        Col("status", "Status", "Status", "c_text", 16, f=status),
        Col("chk", "Prüfung", "Check", "c_text", 40, f=inv_chk),
    ]
    TT["tblInv"] = Table(b, "tblInv", "inv", inv_cols)

    # ---------------- payments
    p_pay, p_ref, p_disc = b.t("p_pay"), b.t("p_ref"), b.t("p_disc")

    def pay_chk(T):
        r = T.r
        inv = TT["tblInv"]
        blank = f'AND({r("id")}="",{r("date")}="",{r("amt")}="")'
        m = f'MATCH({r("inv")},{inv.c("id")},0)'
        parts = [
            msg(b, f'{r("id")}=""', "q_noid"),
            msg(b, f'AND({r("id")}<>"",COUNTIF({T.c("id")},{r("id")})>1)', "q_dupid"),
            f'IF(NOT(ISNUMBER({r("date")})),"{b.t("q_nodate")}; ",IF(OR({r("date")}<DATE(2000,1,1),{r("date")}>DATE(2100,12,31)),"{b.t("q_baddate")}; ",""))',
            f'IF({r("inv")}="","{b.t("q_unkinv")}; ",IF(ISNA({m}),"{b.t("q_unkinv")}; ",""))',
            msg(b, f'AND({r("type")}<>"{p_pay}",{r("type")}<>"{p_ref}",{r("type")}<>"{p_disc}")', "q_badtype"),
            f'IF(OR(NOT(ISNUMBER({r("amt")})),N({r("amt")})<=0),"{b.t("q_amount0")}; ","")',
            msg(b, f'AND(ISNUMBER({r("date")}),ISNUMBER(IFERROR(INDEX({inv.c("date")},{m}),"")),IFERROR(INDEX({inv.c("date")},{m}),0)>{r("date")})', "q_prebill"),
            msg(b, f'IFERROR(INDEX({inv.c("canc")},{m})="{yes}",FALSE)', "q_paycanc"),
            msg(b, f'AND({r("type")}="{p_pay}",IFERROR(INDEX({inv.c("type")},{m})="{t_cn}",FALSE))', "q_paycn"),
            msg(b, f'AND({r("inv")}<>"",IFERROR(INDEX({inv.c("first")},{m})=1,TRUE)=FALSE)', "s_dup"),
            msg(b, f'NOT(_xlfn.ISFORMULA({r("cash")}))', "q_formula"),
        ]
        return f'=IF({blank},"",{"&".join(parts)})'

    pay_cols = [
        Col("id", "Zahlungs-ID", "Payment ID", "id", 13),
        Col("date", "Zahlungsdatum", "Payment date", "date", 13, dv=dvd),
        Col("inv", "Rechnungsnr.", "Invoice no.", "text", 15, dv=lambda bb, T: bb.dv_list("lst_InvNo")),
        Col("type", "Art", "Type", "text", 15, dv=lambda bb, T: {"validate": "list", "source": [p_pay, p_ref, p_disc], "error_type": "warning"}),
        Col("amt", "Betrag brutto (positiv)", "Amount gross (positive)", "money", 16, dv=lambda bb, T: bb.dv_dec(0, 1e9)),
        Col("method", "Zahlungsart", "Method", "text", 14, dv=lst("lst_Method")),
        Col("bank", "Bankreferenz", "Bank reference", "text", 18),
        Col("cash", "Wirkung auf Bank", "Cash effect", "c_money", 14,
            f=lambda T: f'=IF({T.r("type")}="{p_pay}",N({T.r("amt")}),IF({T.r("type")}="{p_ref}",-N({T.r("amt")}),0))'),
        Col("skg", "Skonto brutto", "Discount gross", "c_money", 13, f=lambda T: f'=IF({T.r("type")}="{p_disc}",N({T.r("amt")}),0)'),
        Col("prate", "Satz der Rechnung", "Invoice tax rate", "c_pct", 10,
            f=lambda T: f'=IFERROR(INDEX({TT["tblInv"].c("rate")},MATCH({T.r("inv")},{TT["tblInv"].c("id")},0)),0)'),
        Col("skn", "Skonto netto", "Discount net", "c_money", 13, f=lambda T: f'=IF({T.r("skg")}=0,0,ROUND({T.r("skg")}/(1+{T.r("prate")}),2))'),
        Col("skv", "Skonto Steuer", "Discount tax", "c_money", 13, f=lambda T: f'={T.r("skg")}-{T.r("skn")}'),
        Col("chk", "Prüfung", "Check", "c_text", 40, f=pay_chk),
    ]
    TT["tblPay"] = Table(b, "tblPay", "pay", pay_cols)
    b.define_name_later.append(("lst_InvNo", f"=tblInv[[{TT['tblInv'].h('id')}]]"))

    # ---------------- budget
    mm = b.months()
    mm_en = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    mm_de = ["Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez"]

    def plan_ytd(T):
        return "=" + "+".join(f'IF(BC_Months>={i + 1},N({T.r(f"m{i + 1}")}),0)' for i in range(12))

    def bud_chk(T):
        r = T.r
        blank = f'{r("cat")}=""'
        mins = ",".join(f'N({r(f"m{i + 1}")})' for i in range(12))
        parts = [msg(b, f'AND({r("cat")}<>"",COUNTIF({T.c("cat")},{r("cat")})>1)', "q_dupcat"),
                 f'IF(COUNTIF(lst_CatExp,{r("cat")})=0,"{b.t("q_unkcat")}; ","")',
                 msg(b, f'MIN({mins})<0', "q_negplan")]
        return f'=IF({blank},"",{"&".join(parts)})'

    exp = TT["tblExp"]
    bud_cols = [Col("cat", "Kategorie", "Category", "text", 42, dv=lst("lst_CatExp"))]
    for i in range(12):
        bud_cols.append(Col(f"m{i + 1}", f"Monat {i + 1}", f"Month {i + 1}", "money", 10, dv=lambda bb, T: bb.dv_dec(-1e9, 1e9)))
    bud_cols += [
        Col("pfy", "Plan Jahr", "Plan year", "c_money", 13, f=lambda T: "=" + "+".join(f'N({T.r(f"m{i + 1}")})' for i in range(12))),
        Col("pytd", "Plan bis Stichtag (volle Monate)", "Plan to as-of (full months)", "c_money", 15, f=plan_ytd),
        Col("afy", "Ist Jahr", "Actual year", "c_money", 13,
            f=lambda T: f'=SUMIFS({exp.c("net")},{exp.c("cat")},{T.r("cat")},{crit(exp, "date", "BC_FYStart", "BC_FYEnd")})'),
        Col("aytd", "Ist bis Stichtag", "Actual to as-of", "c_money", 14,
            f=lambda T: f'=SUMIFS({exp.c("net")},{exp.c("cat")},{T.r("cat")},{crit(exp, "date", "BC_FYStart", "BC_YTD")})'),
        Col("var", "Abweichung (Ist − Plan)", "Variance (actual − plan)", "c_money", 14, f=lambda T: f'={T.r("aytd")}-{T.r("pytd")}'),
        Col("varp", "Abweichung %", "Variance %", "c_pct", 11,
            f=lambda T: f'=IF({T.r("pytd")}=0,"{b.L("n. d.", "n/a")}",{T.r("var")}/{T.r("pytd")})'),
        Col("status", "Status", "Status", "c_text", 14,
            f=lambda T: f'=IF({T.r("cat")}="","",IF({T.r("pytd")}=0,"{b.t("b_noplan")}",IF({T.r("var")}>0,"{b.t("b_over")}","{b.t("b_ok")}")))'),
        Col("rk", "Rang-Hilfe", "Rank helper", "c_money", 10, f=lambda T: f'=IF({T.r("cat")}="",0,{T.r("pfy")}+ROW()*0.000000001)'),
        Col("chk", "Prüfung", "Check", "c_text", 30, f=bud_chk),
    ]
    TT["tblBud"] = Table(b, "tblBud", "bud", bud_cols, top=31)
    TT["tblCust"].top = HDR
    # named lists
    b.define_name_later.append(("lst_Cust", f"=tblCust[[{TT['tblCust'].h('name')}]]"))
    b.define_name_later.append(("lst_Supp", f"=tblSupp[[{TT['tblSupp'].h('name')}]]"))


# =============================================================== sheet helpers
def master_sheet(b, key, tname, title_de, title_en, rows, hint_de, hint_en):
    ws = b.add_sheet(key, C.EMERALD)
    T = b.TT[tname]
    n = len(T.cols)
    b.banner(ws, n, b.L(title_de, title_en), b.L(hint_de, hint_en))
    b.nav(ws, 2, ["start", "dash", "dq"])
    first, last = b.table(ws, T, rows, min_rows=1)
    ws.freeze_panes(HDR + 1, 2)
    chk = T.letter("chk")
    ws.conditional_format(first, 0, last, n - 1, {"type": "formula", "criteria": f'=LEN(${chk}{first + 1})>0', "format": b.F["red"]})
    b.page(ws, landscape=True, repeat=(HDR, HDR))
    return ws


def build(b):
    ds = b.ds
    for name, f in b.define_name_later:
        b.define_name(name, f)
    master_sheet(b, "cust", "tblCust", "Kunden", "Customers", ds["customers"],
                 "Stammdaten. Der Name wird in Rechnungen und Einnahmen als Auswahl angeboten.", "Master data. The name is offered as a drop-down in invoices and income.")
    master_sheet(b, "supp", "tblSupp", "Lieferanten", "Suppliers", ds["suppliers"],
                 "Stammdaten. Der Name wird in den Ausgaben als Auswahl angeboten.", "Master data. The name is offered as a drop-down in expenses.")
    ws = master_sheet(b, "inv", "tblInv", "Rechnungen und Gutschriften", "Invoices and Credit Notes", ds["invoices"],
                      "Rechnungsnummern müssen eindeutig sein. Gutschriften mit positivem Betrag erfassen (Typ = Gutschrift). Stornierte Rechnungen bleiben stehen (Storniert = Ja).",
                      "Invoice numbers must be unique. Enter credit notes with a positive amount (Type = Credit note). Cancelled invoices stay in the list (Cancelled = Yes).")
    master_sheet(b, "pay", "tblPay", "Zahlungen", "Payments", ds["payments"],
                 "Jede Zahlung, Rückerstattung oder jeder Skonto-Abzug einmal erfassen und genau einer Rechnung zuordnen. Teil- und Mehrfachzahlungen sind möglich. Zahlungen sind nie Umsatz.",
                 "Record each payment, refund or cash discount once and assign it to exactly one invoice. Partial and multiple payments are possible. Payments are never revenue.")
    build_aging(b, "rec", b.L("Forderungen", "Receivables"), "tblInv", "tblCust", "cust", "open", "dover", True)
    build_aging(b, "pab", b.L("Verbindlichkeiten", "Payables"), "tblExp", "tblSupp", "supp", "open", "dover", False)
    build_budget(b)
    build_tax(b)
    build_liquidity(b)
    build_yearcomp(b)
    build_report(b)


# =============================================================== receivables / payables
def build_aging(b, key, title, tname, mname, party_key, open_key, dover_key, with_credit):
    ws = b.add_sheet(key, C.NAVY2)
    T, M = b.TT[tname], b.TT[mname]
    b.banner(ws, 8, title, b.L("Stand zum Stichtag (Einstellungen). Alle Werte sind Formeln.", "As of the as-of date (Settings). All values are formulas."))
    b.nav(ws, 2, ["start", "dash", "inv" if key == "rec" else "exp"])
    ws.set_column(0, 0, 40)
    ws.set_column(1, 6, 16)
    F = b.F
    th = F["th"]
    money = b.f(border=1, border_color=C.MID, num_format=fw.MONEY, bg_color=C.LIGHT)
    cnt = b.f(border=1, border_color=C.MID, num_format="0", bg_color=C.LIGHT, align="center")
    txt = b.f(border=1, border_color=C.MID, bg_color=C.LIGHT)
    pct = b.f(border=1, border_color=C.MID, num_format="0.0%", bg_color=C.LIGHT, align="right")
    op, dv = T.c(open_key), T.c(dover_key)
    pre = key
    ws.merge_range(3, 0, 3, 3, b.L("Übersicht zum Stichtag", "Summary at as-of date"), F["sec"])
    lines = [
        (b.L("Offen gesamt (brutto)", "Open total (gross)"), f"=SUM({op})", f"{pre}_open", money),
        (b.L("davon überfällig", "of which overdue"), f'=SUMIFS({op},{dv},">0")', f"{pre}_overdue", money),
        (b.L("davon noch nicht fällig", "of which not yet due"), "=B5-B6", f"{pre}_notdue", money),
        (b.L("Anzahl offener Posten", "Number of open items"), f'=COUNTIFS({op},"<>0")', f"{pre}_n", cnt),
    ]
    if with_credit:
        lines.append((b.L("Überzahlung / Guthaben (wir schulden)", "Overpayments / credits (we owe)"),
                      f'=SUM({T.c("over")})', f"{pre}_credit", money))
    for i, (lab, f, reg, fm) in enumerate(lines):
        ws.write(4 + i, 0, lab, txt)
        b.wf(ws, f"B{5 + i}", f, fm, reg=reg)
    b.money_cf(ws, 4, 1, 6, 1)  # rows open / overdue / not yet due
    if with_credit:
        b.money_cf(ws, 8, 1, 8, 1)  # credit row (the count row in between stays a plain number)
    # aging
    r0 = 11
    ws.merge_range(r0 - 1, 0, r0 - 1, 3, b.L("Altersstruktur nach Tagen überfällig", "Aging by days overdue"), F["sec"])
    for j, h in enumerate([b.L("Fälligkeit", "Due status"), b.L("Betrag", "Amount"), b.L("Anzahl", "Count"), b.L("Anteil", "Share")]):
        ws.write(r0, j, h, th)
    buckets = [
        (b.L("nicht fällig", "not yet due"), f"SUMIFS({op},{dv},0)", f'COUNTIFS({dv},0,{op},"<>0")'),
        ("1–30", f'SUMIFS({op},{dv},">=1",{dv},"<=30")', f'COUNTIFS({dv},">=1",{dv},"<=30")'),
        ("31–60", f'SUMIFS({op},{dv},">=31",{dv},"<=60")', f'COUNTIFS({dv},">=31",{dv},"<=60")'),
        ("61–90", f'SUMIFS({op},{dv},">=61",{dv},"<=90")', f'COUNTIFS({dv},">=61",{dv},"<=90")'),
        (b.L("über 90", "over 90"), f'SUMIFS({op},{dv},">90")', f'COUNTIFS({dv},">90")'),
    ]
    for i, (lab, fa, fc) in enumerate(buckets):
        r = r0 + 1 + i
        ws.write(r, 0, lab, txt)
        b.wf(ws, f"B{r + 1}", "=" + fa, money, reg=f"{pre}_b{i}")
        b.wf(ws, f"C{r + 1}", "=" + fc, cnt)
        b.wf(ws, f"D{r + 1}", f'=IF($B$5=0,"{b.L("n. d.", "n/a")}",B{r + 1}/$B$5)', pct)
    rs = r0 + 6
    ws.write(rs, 0, b.L("Summe Altersstruktur (Kontrolle = Offen gesamt)", "Sum of aging (check = open total)"), F["tot_l"])
    tot = b.f(bold=True, bg_color="#E6ECF2", top=1, bottom=1, num_format=fw.MONEY)
    b.wf(ws, f"B{rs + 1}", f"=SUM(B{r0 + 2}:B{r0 + 6})", tot, reg=f"{pre}_agesum")
    b.money_cf(ws, r0 + 1, 1, rs, 1)
    # chart: aging
    ch = b.wb.add_chart({"type": "column"})
    sn = b.sref(key)
    ch.add_series({"name": b.L("Betrag", "Amount"), "categories": f"={sn}!$A${r0 + 2}:$A${r0 + 6}", "values": f"={sn}!$B${r0 + 2}:$B${r0 + 6}",
                   "fill": {"color": C.EMERALD}, "gap": 60})
    b.wf(ws, "H4", f'="{b.L("Altersstruktur", "Aging")} ("&BC_Cur&")"', b.f(font_size=8, font_color="#FFFFFF"))
    b.style_chart(ch, f"={sn}!$H$4", 460, 260, legend=False)
    ch.set_y_axis({"num_format": "#,##0", "major_gridlines": {"visible": True, "line": {"color": C.MID}}})
    ws.insert_chart(3, 5, ch, {"x_offset": 10})
    # party table
    p0 = 20
    ws.merge_range(p0 - 1, 0, p0 - 1, 4, b.L(f"Je {'Kunde' if with_credit else 'Lieferant'} (bis zu {NCAT} aus den Stammdaten; Rest = nicht zugeordnet)",
                                             f"By {'customer' if with_credit else 'supplier'} (up to {NCAT} from master data; rest = unassigned)"), F["sec"])
    heads = [b.L("Name", "Name"), b.L("Offen", "Open"), b.L("davon überfällig", "of which overdue")]
    if with_credit:
        heads.append(b.L("Überzahlung / Guthaben", "Overpayment / credit"))
    ws.set_row(p0, 30)
    for j, h in enumerate(heads):
        ws.write(p0, j, h, th)
    pk = T.c(party_key)
    for i in range(NCAT):
        r = p0 + 1 + i
        xl = r + 1
        b.wf(ws, f"A{xl}", f'=IFERROR(INDEX({M.c("name")},{i + 1})&"","")', txt)
        b.wf(ws, f"B{xl}", f'=IF(A{xl}="","",SUMIFS({op},{pk},A{xl}))', money, reg=f"{pre}_p{i}_open")
        b.wf(ws, f"C{xl}", f'=IF(A{xl}="","",SUMIFS({op},{pk},A{xl},{dv},">0"))', money)
        if with_credit:
            b.wf(ws, f"D{xl}", f'=IF(A{xl}="","",SUMIFS({T.c("over")},{pk},A{xl}))', money)
    b.money_cf(ws, p0 + 1, 1, p0 + NCAT, 3)
    ru = p0 + NCAT + 1
    ws.write(ru, 0, b.L("ohne Zuordnung zu einem Stammdatensatz", "not assigned to a master record"), txt)
    b.wf(ws, f"B{ru + 1}", f"=B5-SUM(B{p0 + 2}:B{p0 + NCAT + 1})", money, reg=f"{pre}_p_unassigned")
    b.money_cf(ws, ru, 1, ru, 1)
    ws.write(ru + 1, 0, b.L("Hinweis: Überzahlungen/Gutschriften werden nicht automatisch mit offenen Rechnungen verrechnet.",
                            "Note: overpayments/credits are not automatically offset against open invoices."), F["help"])
    b.page(ws, landscape=False)
    b.protect(ws)


# =============================================================== budget
def build_budget(b):
    ws = b.add_sheet("bud", C.EMERALD)
    T = b.TT["tblBud"]
    n = len(T.cols)
    exp = b.TT["tblExp"]
    b.banner(ws, 12, b.L("Budget und Abweichungsanalyse", "Budget and Variance Analysis"),
             b.L("Plan je Ausgabekategorie und Monat. Neue Kategorie = neue Zeile unter der Tabelle. Ist-Werte kommen aus den Ausgaben.",
                 "Plan per expense category and month. New category = new row below the table. Actuals come from the expenses."))
    b.nav(ws, 2, ["start", "dash", "exp", "set"])
    F = b.F
    ws.set_column(0, 0, 40)
    money = b.f(border=1, border_color=C.MID, num_format=fw.MONEY, bg_color=C.LIGHT)
    txt = b.f(border=1, border_color=C.MID, bg_color=C.LIGHT)
    ws.merge_range(3, 0, 3, 3, b.L("Abstimmung mit den Gesamtausgaben (netto)", "Reconciliation with total expenses (net)"), F["sec"])
    ws.write(4, 1, b.L("Gesamtes Jahr", "Full year"), F["th"])
    ws.write(4, 2, b.L("Ist bis Stichtag", "Actual to as-of"), F["th"])
    ws.write(4, 0, "", F["th"])
    first, last = b.table(ws, T, b.ds["budget"], min_rows=1)
    # after table(): table.nrows known; ranges for sums via structured refs
    rows = [
        (b.L("Gesamtausgaben laut Ausgaben-Tabelle", "Total expenses per expenses table"), expenses(b, "BC_FYStart", "BC_FYEnd"), expenses(b, "BC_FYStart", "BC_YTD"), "bud_total"),
        (b.L("davon in Budgetzeilen enthalten", "of which covered by budget lines"), f'SUM({T.c("afy")})', f'SUM({T.c("aytd")})', "bud_covered"),
        (b.L("Ausgaben ohne Budgetzeile (Kategorie fehlt im Budget)", "Expenses without a budget line (category missing in budget)"), "B6-B7", "C6-C7", "bud_unbudgeted"),
        (b.L("Plan gesamt", "Plan total"), f'SUM({T.c("pfy")})', f'SUM({T.c("pytd")})', "bud_plan"),
        (b.L("Abweichung gesamt (Ist in Budgetzeilen − Plan)", "Total variance (actual in budget lines − plan)"), "B7-B9", "C7-C9", "bud_var"),
    ]
    for i, (lab, fy, ytd, reg) in enumerate(rows):
        r = 5 + i
        ws.write(r, 0, lab, txt)
        b.wf(ws, f"B{r + 1}", "=" + fy, money, reg=reg + "_fy")
        b.wf(ws, f"C{r + 1}", "=" + ytd, money, reg=reg + "_ytd")
    b.money_cf(ws, 5, 1, 9, 2)
    ws.merge_range(11, 0, 11, 3, "", b.F["warn"])
    b.wf(ws, "A12", f'=IF(ABS(B8)<0.005,"✔ {b.L("Alle Ausgaben sind durch Budgetzeilen abgedeckt.", "All expenses are covered by budget lines.")}","⚠ "&FIXED(B8,2)&" {b.L("der Ausgaben haben keine Budgetzeile.", "of expenses have no budget line.")}")', b.F["warn"])
    # calendar month above each fiscal-month column of the table (follows the fiscal-year start)
    ws.write(T.top - 1, 0, b.L("Kalendermonat der Spalte", "Calendar month of the column"), F["lab"])
    for i in range(12):
        b.wf(ws, xl_rowcol_to_cell(T.top - 1, i + 1), f"={b.mlabel(b.fm(i + 1))}&\" \"&YEAR({b.fm(i + 1)})",
             b.f(bold=True, align="center", bg_color=C.LIGHT, border=1, border_color=C.MID))
    # chart data: top NB budget rows by plan + other
    ws.write(13, 0, b.L("Diagrammdaten (Top 12 nach Plan + Sonstige)", "Chart data (top 12 by plan + other)"), F["lab"])
    for j, h in enumerate([b.L("Kategorie", "Category"), b.L("Plan Jahr", "Plan year"), b.L("Ist Jahr", "Actual year")]):
        ws.write(14, j, h, F["th"])
    # rank helper = plan + row*1e-9 per table row via SUMPRODUCT(LARGE) over structured columns
    plan, cat, act, rk = T.c("pfy"), T.c("cat"), T.c("afy"), T.c("rk")
    for k in range(NB):
        r = 15 + k
        xl = r + 1
        b.wf(ws, f"D{xl}", f'=IFERROR(LARGE({rk},{k + 1}),0)', b.f(font_color=C.GREY, num_format="0.00"))
        b.wf(ws, f"A{xl}", f'=IF(D{xl}<=0,"",INDEX({cat},MATCH(D{xl},{rk},0)))', txt)
        b.wf(ws, f"B{xl}", f'=IF(A{xl}="",0,INDEX({plan},MATCH(D{xl},{rk},0)))', money, reg=f"budtop{k}_plan")
        b.wf(ws, f"C{xl}", f'=IF(A{xl}="",0,INDEX({act},MATCH(D{xl},{rk},0)))', money, reg=f"budtop{k}_act")
    r = 15 + NB
    xl = r + 1
    ws.write(r, 0, b.L("Sonstige (weitere Budgetzeilen + ohne Budget)", "Other (further budget lines + unbudgeted)"), txt)
    b.wf(ws, f"B{xl}", f"=B9-SUM(B16:B{15 + NB})", money, reg="budtop_other_plan")
    b.wf(ws, f"C{xl}", f"=B6-SUM(C16:C{15 + NB})", money, reg="budtop_other_act")
    b.money_cf(ws, 15, 1, r, 2)
    sn = b.sref("bud")
    b.wf(ws, "F4", f'="{b.L("Plan und Ist je Kategorie – Gesamtjahr", "Plan vs actual by category – full year")} ("&BC_Cur&")"', b.f(font_size=8, font_color="#FFFFFF"))
    ch = b.wb.add_chart({"type": "bar"})
    ch.add_series({"name": b.L("Plan", "Plan"), "categories": f"={sn}!$A$16:$A${16 + NB}", "values": f"={sn}!$B$16:$B${16 + NB}", "fill": {"color": C.MID}, "gap": 40})
    ch.add_series({"name": b.L("Ist", "Actual"), "categories": f"={sn}!$A$16:$A${16 + NB}", "values": f"={sn}!$C$16:$C${16 + NB}", "fill": {"color": C.EMERALD}})
    b.style_chart(ch, f"={sn}!$F$4", 560, 380)
    ch.set_x_axis({"num_format": "#,##0", "major_gridlines": {"visible": True, "line": {"color": C.MID}}})
    ch.set_y_axis({"reverse": True})
    ws.insert_chart(3, 5, ch, {"x_offset": 10})
    ws.freeze_panes(T.top + 1, 1)
    chk = T.letter("chk")
    ws.conditional_format(first, 0, last, n - 1, {"type": "formula", "criteria": f'=LEN(${chk}{first + 1})>0', "format": b.F["red"]})
    stl = T.letter("status")
    ws.conditional_format(first, 0, last, n - 1, {"type": "formula", "criteria": f'=${stl}{first + 1}="{b.t("b_over")}"', "format": b.F["yel"]})
    b.page(ws, landscape=True)


# =============================================================== tax overview
def build_tax(b):
    ws = b.add_sheet("tax", C.NAVY2)
    inc, inv, pay, exp, rate = b.TT["tblInc"], b.TT["tblInv"], b.TT["tblPay"], b.TT["tblExp"], b.TT["tblRate"]
    b.banner(ws, 8, b.L("Steuerübersicht je Quartal (Information)", "Tax Overview per Quarter (information)"),
             b.L("Umsatzsteuer aus Rechnungen/Einnahmen (nach Rechnungsdatum) und Vorsteuer aus Ausgaben. Q1–Q4 sind die Quartale des Geschäftsjahres. Keine Steuererklärung, keine Steuerberatung.",
                 "Output tax from invoices/income (by invoice date) and input tax from expenses. Q1–Q4 are the quarters of the fiscal year. Not a tax return, not tax advice."))
    b.nav(ws, 2, ["start", "dash"])
    ws.set_column(0, 0, 40)
    ws.set_column(1, 6, 15)
    F = b.F
    money = b.f(border=1, border_color=C.MID, num_format=fw.MONEY, bg_color=C.LIGHT)
    txt = b.f(border=1, border_color=C.MID, bg_color=C.LIGHT)
    pcts = b.f(border=1, border_color=C.MID, num_format="0.0%", bg_color=C.LIGHT, align="left")
    qh = ["Q1", "Q2", "Q3", "Q4", b.L("Jahr", "Year")]

    def qrange(q):
        return b.fm(3 * q - 2), f"EOMONTH({b.fm(3 * q)},0)"

    def block(r0, title, vat_fn, tot_key):
        ws.merge_range(r0, 0, r0, 5, title, F["sec"])
        ws.write(r0 + 1, 0, b.L("Steuersatz", "Tax rate"), F["th"])
        for j, h in enumerate(qh):
            ws.write(r0 + 1, 1 + j, h, F["th"])
        for i in range(NRATE):
            r = r0 + 2 + i
            xl = r + 1
            b.wf(ws, f"A{xl}", f'=IFERROR(INDEX({rate.c("rate")},{i + 1}),"")', pcts)
            for q in range(1, 5):
                s, e = qrange(q)
                col = "BCDE"[q - 1]
                b.wf(ws, f"{col}{xl}", f'=IF($A{xl}="","",{vat_fn(f"$A{xl}", s, e)})', money, reg=f"{tot_key}_r{i}_q{q}")
            b.wf(ws, f"F{xl}", f'=IF($A{xl}="","",SUM(B{xl}:E{xl}))', money)
        ru = r0 + 2 + NRATE
        xl = ru + 1
        ws.write(ru, 0, b.L("andere Steuersätze (nicht in Liste)", "other tax rates (not in list)"), txt)
        for q in range(1, 5):
            s, e = qrange(q)
            col = "BCDE"[q - 1]
            b.wf(ws, f"{col}{xl}", f"={vat_fn(None, s, e)}-SUM({col}{r0 + 3}:{col}{r0 + 2 + NRATE})", money, reg=f"{tot_key}_other_q{q}")
        b.wf(ws, f"F{xl}", f"=SUM(B{xl}:E{xl})", money)
        ws.write(ru + 1, 0, b.L("Summe", "Total"), F["tot_l"])
        tot = b.f(bold=True, bg_color="#E6ECF2", top=1, bottom=1, num_format=fw.MONEY)
        for q in range(1, 5):
            s, e = qrange(q)
            col = "BCDE"[q - 1]
            b.wf(ws, f"{col}{xl + 1}", f"={vat_fn(None, s, e)}", tot, reg=f"{tot_key}_q{q}")
        b.wf(ws, f"F{xl + 1}", f"=SUM(B{xl + 1}:E{xl + 1})", tot, reg=f"{tot_key}_fy")
        b.money_cf(ws, r0 + 2, 1, ru + 1, 5)
        return ru + 1

    def out_vat(rate_ref, s, e):
        cond_i = f',{inc.c("rate")},{rate_ref}' if rate_ref else ""
        cond_v = f',{inv.c("rate")},{rate_ref}' if rate_ref else ""
        cond_p = f',{pay.c("prate")},{rate_ref}' if rate_ref else ""
        return (f'SUMIFS({inc.c("vat")}{cond_i},{crit(inc, "date", s, e)})+SUMIFS({inv.c("vatw")}{cond_v},{crit(inv, "date", s, e)})'
                f'-SUMIFS({pay.c("skv")}{cond_p},{crit(pay, "date", s, e)})')

    def in_vat(rate_ref, s, e):
        cond = f',{exp.c("rate")},{rate_ref}' if rate_ref else ""
        return f'SUMIFS({exp.c("vat")}{cond},{crit(exp, "date", s, e)})'

    end1 = block(3, b.L("Umsatzsteuer (Ausgangssteuer) je Satz", "Output tax per rate"), out_vat, "taxout")
    end2 = block(end1 + 2, b.L("Vorsteuer (Eingangssteuer) je Satz", "Input tax per rate"), in_vat, "taxin")
    r0 = end2 + 2
    ws.merge_range(r0, 0, r0, 5, b.L("Saldo je Quartal (Information)", "Balance per quarter (information)"), F["sec"])
    ws.write(r0 + 1, 0, "", F["th"])
    for j, h in enumerate(qh):
        ws.write(r0 + 1, 1 + j, h, F["th"])
    ws.write(r0 + 2, 0, b.L("Umsatzsteuer − Vorsteuer (positiv = Zahllast)", "Output − input tax (positive = payable)"), txt)
    for q in range(1, 6):
        col = "BCDEF"[q - 1]
        b.wf(ws, f"{col}{r0 + 3}", f"={col}{end1 + 1}-{col}{end2 + 1}", money, reg=f"taxbal_{'q' + str(q) if q < 5 else 'fy'}")
    b.money_cf(ws, r0 + 2, 1, r0 + 2, 5)
    ws.merge_range(r0 + 4, 0, r0 + 6, 5, b.L(
        "Grundlage: Umsatzsteuer nach Rechnungs-/Buchungsdatum (Soll-Prinzip), Vorsteuer nach Belegdatum. Ob für Ihr Unternehmen Ist-Versteuerung, Kleinunternehmerregelung oder Sonderfälle gelten, entscheidet nicht diese Datei. Bitte mit Steuerberatung klären.",
        "Basis: output tax by invoice/entry date (accrual), input tax by document date. Whether cash-basis tax, small-business rules or special cases apply to you is not decided by this file. Please clarify with a tax adviser."), F["help"])
    b.page(ws, landscape=False)
    b.protect(ws)


# =============================================================== liquidity
def build_liquidity(b):
    ws = b.add_sheet("liq", C.NAVY2)
    inv, exp = b.TT["tblInv"], b.TT["tblExp"]
    b.banner(ws, 6, b.L("Liquiditätsübersicht", "Liquidity Overview"),
             b.L("Aktuelle Liquidität zum Stichtag – keine Prognose. Für die 12-Monats-Vorschau siehe Ultimate.", "Current liquidity at the as-of date – not a forecast. See Ultimate for the 12-month outlook."))
    b.nav(ws, 2, ["start", "dash", "rec", "pab"])
    ws.set_column(0, 0, 58)
    ws.set_column(1, 3, 18)
    F = b.F
    money = b.f(border=1, border_color=C.MID, num_format=fw.MONEY, bg_color=C.LIGHT)
    txt = b.f(border=1, border_color=C.MID, bg_color=C.LIGHT, text_wrap=True)
    ws.merge_range(3, 0, 3, 2, b.L("Stand zum Stichtag", "Position at the as-of date"), F["sec"])
    cashf = f"IF(BC_YTD<BC_OpenDate,BC_Open,BC_Open+({cash_net(b, 'BC_OpenDate', 'BC_YTD')}))"
    lines = [
        (b.L("Kassen-/Bankbestand", "Cash/bank balance"), "=" + cashf, "liq_cash"),
        (b.L("+ offene Forderungen (brutto)", "+ open receivables (gross)"), f'=SUM({inv.c("open")})', "liq_rec"),
        (b.L("− offene Verbindlichkeiten (brutto)", "− open payables (gross)"), f'=SUM({exp.c("open")})', "liq_pay"),
        (b.L("− Überzahlungen/Guthaben Kunden", "− customer overpayments/credits"), f'=SUM({inv.c("over")})', "liq_credit"),
        (b.L("= Netto-Liquidität (Information)", "= net liquidity (information)"), "=B5+B6-B7-B8", "liq_net"),
        (b.L("Forderungen, die in den nächsten 30 Tagen fällig werden", "Receivables falling due in the next 30 days"),
         f'=SUMIFS({inv.c("open")},{inv.c("duee")},">="&BC_AsOf,{inv.c("duee")},"<="&(BC_AsOf+30))', "liq_rec30"),
        (b.L("Verbindlichkeiten, die in den nächsten 30 Tagen fällig werden", "Payables falling due in the next 30 days"),
         f'=SUMIFS({exp.c("open")},{exp.c("duee")},">="&BC_AsOf,{exp.c("duee")},"<="&(BC_AsOf+30))', "liq_pay30"),
        (b.L("Überfällige Verbindlichkeiten", "Overdue payables"), f'=SUMIFS({exp.c("open")},{exp.c("dover")},">0")', "liq_payover"),
    ]
    for i, (lab, f, reg) in enumerate(lines):
        ws.write(4 + i, 0, lab, txt)
        b.wf(ws, f"B{5 + i}", f, money, reg=reg)
    b.money_cf(ws, 4, 1, 11, 1)
    ws.write(12, 0, b.L("Barquote (Bestand ÷ offene Verbindlichkeiten)", "Cash ratio (cash ÷ open payables)"), txt)
    b.wf(ws, "B13", f'=IF(B7<=0,"{b.L("nicht definiert", "not defined")}",B5/B7)', b.f(border=1, border_color=C.MID, num_format="0.00", bg_color=C.LIGHT, align="right"), reg="liq_ratio")
    ws.write(13, 0, b.L("Liquiditätsverlauf Berichtsjahr siehe Blatt Auswertung (Kassenbestand Monatsende).",
                        "For the monthly cash curve see the Analysis sheet (cash at month end)."), F["help"])
    ana = b.sref("ana")
    ch = b.wb.add_chart({"type": "line"})
    ch.add_series({"name": b.L("Kassenbestand Monatsende", "Cash at month end"), "categories": f"={ana}!$A$6:$A$17", "values": f"={ana}!$H$6:$H$17",
                   "line": {"color": C.EMERALD, "width": 2.5}, "marker": {"type": "circle", "size": 5}})
    b.wf(ws, "F4", f'="{b.L("Kassenbestand je Monatsende", "Cash at each month end")} ("&BC_Cur&")"', b.f(font_size=8, font_color="#FFFFFF"))
    b.style_chart(ch, f"={b.sref('liq')}!$F$4", 560, 300, legend=False)
    ch.set_y_axis({"num_format": "#,##0", "major_gridlines": {"visible": True, "line": {"color": C.MID}}})
    ws.insert_chart(15, 0, ch, {"x_offset": 6})
    b.page(ws, landscape=False)
    b.protect(ws)


# =============================================================== year comparison
def build_yearcomp(b):
    ws = b.add_sheet("yc", C.NAVY2)
    b.banner(ws, 8, b.L("Jahresvergleich", "Year Comparison"),
             b.L("Berichtsjahr gegen Vorjahr, jeweils volles Jahr.", "Reporting year against prior year, each full year."))
    b.nav(ws, 2, ["start", "dash", "ana"])
    ws.set_column(0, 0, 30)
    ws.set_column(1, 6, 16)
    F = b.F
    money = b.f(border=1, border_color=C.MID, num_format=fw.MONEY, bg_color=C.LIGHT)
    pct = b.f(border=1, border_color=C.MID, num_format="0.0%", bg_color=C.LIGHT, align="right")
    txt = b.f(border=1, border_color=C.MID, bg_color=C.LIGHT)
    hdr = [b.L("Kennzahl", "Metric"), b.L("Vorjahr", "Prior year"), b.L("Berichtsjahr", "Reporting year"), b.L("Veränderung", "Change"), b.L("Veränderung %", "Change %")]
    for j, h in enumerate(hdr):
        ws.write(4, j, h, F["th"])
    ws.write(3, 0, "", F["sec"])
    b.wf(ws, "B4", '="FY "&(BC_Year-1)', F["sec"])
    b.wf(ws, "C4", '="FY "&BC_Year', F["sec"])
    items = [
        (b.L("Umsatz netto", "Revenue net"), lambda s, e: revenue(b, s, e), "yc_rev"),
        (b.L("Ausgaben netto", "Expenses net"), lambda s, e: expenses(b, s, e), "yc_exp"),
        (b.L("Überschuss", "Surplus"), lambda s, e: f"({revenue(b, s, e)})-({expenses(b, s, e)})", "yc_sur"),
        (b.L("Einzahlungen", "Cash in"), lambda s, e: cash_in(b, s, e), "yc_cin"),
        (b.L("Auszahlungen", "Cash out"), lambda s, e: cash_out(b, s, e), "yc_cout"),
    ]
    for i, (lab, fn, reg) in enumerate(items):
        r = 5 + i
        xl = r + 1
        ws.write(r, 0, lab, txt)
        b.wf(ws, f"B{xl}", "=" + fn("BC_PYStart", "BC_PYEnd"), money, reg=reg + "_py")
        b.wf(ws, f"C{xl}", "=" + fn("BC_FYStart", "BC_FYEnd"), money, reg=reg + "_fy")
        b.wf(ws, f"D{xl}", f"=C{xl}-B{xl}", money)
        b.wf(ws, f"E{xl}", f'=IF(B{xl}=0,"{b.L("nicht definiert", "not defined")}",D{xl}/ABS(B{xl}))', pct, reg=reg + "_chg")
    b.money_cf(ws, 5, 1, 9, 3)
    ws.write(11, 0, b.L("Monatlicher Umsatz netto", "Monthly revenue net"), F["lab"])
    for j, h in enumerate([b.L("Monat", "Month"), b.L("Vorjahr", "Prior year"), b.L("Berichtsjahr", "Reporting year")]):
        ws.write(12, j, h, F["th"])
    mm = b.months()
    for m in range(1, 13):
        r = 12 + m
        xl = r + 1
        b.wf(ws, f"A{xl}", f"={b.mlabel(b.fm(m))}", txt)
        b.wf(ws, f"B{xl}", f'={revenue(b, b.fm(m, -1), f"EOMONTH({b.fm(m, -1)},0)")}', money)
        b.wf(ws, f"C{xl}", f'={revenue(b, b.fm(m), f"EOMONTH({b.fm(m)},0)")}', money)
    b.money_cf(ws, 13, 1, 24, 2)
    sn = b.sref("yc")
    b.wf(ws, "H4", f'="{b.L("Monatsumsatz netto: Vorjahr vs. Berichtsjahr", "Monthly net revenue: prior vs reporting year")} ("&BC_Cur&")"', b.f(font_size=8, font_color="#FFFFFF"))
    ch = b.wb.add_chart({"type": "column"})
    ch.add_series({"name": b.L("Vorjahr", "Prior year"), "categories": f"={sn}!$A$14:$A$25", "values": f"={sn}!$B$14:$B$25", "fill": {"color": C.MID}, "gap": 60})
    ch.add_series({"name": b.L("Berichtsjahr", "Reporting year"), "categories": f"={sn}!$A$14:$A$25", "values": f"={sn}!$C$14:$C$25", "fill": {"color": C.EMERALD}})
    b.style_chart(ch, f"={sn}!$H$4", 560, 300)
    ch.set_y_axis({"num_format": "#,##0", "major_gridlines": {"visible": True, "line": {"color": C.MID}}})
    ws.insert_chart(10, 4, ch, {"x_offset": 10})
    b.page(ws, landscape=True)
    b.protect(ws)


# =============================================================== management report
def build_report(b):
    ws = b.add_sheet("rep", C.NAVY)
    b.banner(ws, 5, b.L("Managementbericht", "Management Report"), "")
    b.wf(ws, "A2", f'=BC_Company&"  ·  {b.L("Berichtsjahr", "Reporting year")} "&BC_Year&"  ·  {b.L("Stichtag", "As-of")} "&{b.dtx("BC_AsOf")}&"  ·  "&BC_Cur', b.F["sub"])
    ws.set_row(1, 22)
    b.nav(ws, 2, ["start", "dash"])
    ws.set_column(0, 0, 44)
    ws.set_column(1, 1, 28)
    ws.set_column(2, 2, 18)
    ws.set_column(3, 4, 40)
    F = b.F
    money = b.f(border=1, border_color=C.MID, num_format=fw.MONEY, bg_color=C.LIGHT)
    txt = b.f(border=1, border_color=C.MID, bg_color=C.LIGHT, text_wrap=True)
    for j, h in enumerate([b.L("Kennzahl", "KPI"), b.L("Zeitraum", "Period"), b.L("Wert", "Value")]):
        ws.write(3, j, h, F["th"])
    FY, YTD = ("BC_FYStart", "BC_FYEnd"), ("BC_FYStart", "BC_YTD")
    ana = b.sref("ana")
    p_fy, p_ytd = b.L("Gesamtes Jahr", "Full year"), b.L("Jahresbeginn bis Stichtag", "Year start to as-of")
    rows = [
        (b.L("Umsatz netto", "Revenue net"), p_fy, f"={revenue(b, *FY)}"),
        (b.L("Umsatz netto", "Revenue net"), p_ytd, f"={revenue(b, *YTD)}"),
        (b.L("Ausgaben netto", "Expenses net"), p_fy, f"={expenses(b, *FY)}"),
        (b.L("Ausgaben netto", "Expenses net"), p_ytd, f"={expenses(b, *YTD)}"),
        (b.L("Überschuss", "Surplus"), p_ytd, f"={revenue(b, *YTD)}-{expenses(b, *YTD)}"),
        (b.L("Umsatz netto", "Revenue net"), b.L("Vorjahr (ganz)", "Prior year (full)"), f"={revenue(b, 'BC_PYStart', 'BC_PYEnd')}"),
        (b.L("Kassenbestand", "Cash position"), b.L("zum Stichtag", "at as-of date"), f"=IF(BC_YTD<BC_OpenDate,BC_Open,BC_Open+({cash_net(b, 'BC_OpenDate', 'BC_YTD')}))"),
        (b.L("Offene Forderungen", "Open receivables"), b.L("zum Stichtag", "at as-of date"), f"={b.sref('rec')}!B5"),
        (b.L("davon überfällig", "of which overdue"), b.L("zum Stichtag", "at as-of date"), f"={b.sref('rec')}!B6"),
        (b.L("Offene Verbindlichkeiten", "Open payables"), b.L("zum Stichtag", "at as-of date"), f"={b.sref('pab')}!B5"),
        (b.L("Budgetabweichung gesamt", "Total budget variance"), p_ytd, f"={b.sref('bud')}!C10"),
    ]
    for i, (k, p, f) in enumerate(rows):
        r = 4 + i
        ws.write(r, 0, k, txt)
        ws.write(r, 1, p, txt)
        b.wf(ws, f"C{r + 1}", f, money, reg=f"rep{i}")
    b.money_cf(ws, 4, 2, 4 + len(rows) - 1, 2)
    r = 4 + len(rows) + 1
    ws.merge_range(r, 0, r, 2, b.L("Datenqualität", "Data quality"), F["sec"])
    b.wf(ws, f"A{r + 2}", f'=IF(dq_Total=0,"✔ {b.L("keine Auffälligkeiten", "no findings")}","⚠ "&dq_Total&" {b.L("Hinweise – vor Weitergabe prüfen", "findings – review before sharing")}")', b.F["warn"])
    ws.merge_range(r + 1, 0, r + 1, 2, "", b.F["warn"])
    b.wf(ws, f"A{r + 2}", f'=IF(dq_Total=0,"✔ {b.L("keine Auffälligkeiten", "no findings")}","⚠ "&dq_Total&" {b.L("Hinweise – vor Weitergabe prüfen", "findings – review before sharing")}")', b.F["warn"])
    ws.merge_range(r + 3, 0, r + 5, 2, b.L(
        "Hinweise: Werte sind Auswertungen Ihrer Eingaben, keine geprüfte Buchführung. Währung nur Anzeige. Keine Steuer- oder Rechtsberatung.",
        "Notes: values are evaluations of your inputs, not audited accounts. Currency is display only. No tax or legal advice."), F["help"])
    b.page(ws, landscape=False, fit=(1, 1))
    b.protect(ws)
