"""Ultimate modules: projects, items/stock planning, stock moves, price calculation, break-even, scenarios,
12-month liquidity outlook, goals, extended KPIs, e-commerce profit calculator."""
import config as C
import fw
from core import cash_in, cash_net, cash_out, crit, expenses, msg, revenue
from fw import HDR, Col, Table


def U(b, key, default=None):
    v = b.ds.get("ult", {}).get(key, default)
    return default if v is None else v


# =============================================================== schema
def extend_schema(b):
    TT, _L = b.TT, b.L
    dvd = b.dv_date()
    def lst(n):
        return (lambda bb, T: bb.dv_list(n))
    def pctdv(bb, T):
        return bb.dv_pct()
    mt = {k: b.t(k) for k in ("m_in", "m_out", "m_rc", "m_rs", "m_adj")}
    pr_st = [b.t("pr_plan"), b.t("pr_act"), b.t("pr_hold"), b.t("pr_done")]
    exp, inv, inc = TT["tblExp"], TT["tblInv"], TT["tblInc"]

    # ---------------- projects
    def proj_chk(T):
        r = T.r
        blank = f'AND({r("name")}="",{r("id")}="")'
        parts = [msg(b, f'{r("name")}=""', "q_noname"),
                 msg(b, f'AND({r("name")}<>"",COUNTIF({T.c("name")},{r("name")})>1)', "q_dupname"),
                 msg(b, f'AND({r("id")}<>"",COUNTIF({T.c("id")},{r("id")})>1)', "q_dupid"),
                 msg(b, f'AND({r("cust")}<>"",COUNTIF(lst_Cust,{r("cust")})=0)', "q_unkparty"),
                 msg(b, f'AND(ISNUMBER({r("start")}),ISNUMBER({r("end")}),{r("end")}<{r("start")})', "q_dueprev")]
        return f'=IF({blank},"",{"&".join(parts)})'

    TT["tblProj"] = Table(b, "tblProj", "proj", [
        Col("id", "Projekt-ID", "Project ID", "id", 11),
        Col("name", "Projekt", "Project", "text", 28),
        Col("cust", "Kunde", "Customer", "text", 24, dv=lst("lst_Cust")),
        Col("status", "Status", "Status", "text", 14, dv=lambda bb, T: {"validate": "list", "source": pr_st, "ignore_blank": True}),
        Col("start", "Start", "Start", "date", 12, dv={**dvd, "ignore_blank": True}),
        Col("end", "Ende", "End", "date", 12, dv={**dvd, "ignore_blank": True}),
        Col("brev", "Plan-Umsatz netto", "Planned revenue net", "money", 16, dv=lambda bb, T: bb.dv_dec(0, 1e12)),
        Col("bcost", "Plan-Kosten netto", "Planned costs net", "money", 16, dv=lambda bb, T: bb.dv_dec(0, 1e12)),
        Col("rev", "Umsatz Ist (netto)", "Revenue actual (net)", "c_money", 16,
            f=lambda T: (f'=SUMIFS({inv.c("netw")},{inv.c("proj")},{T.r("name")})+SUMIFS({inc.c("net")},{inc.c("proj")},{T.r("name")})')),
        Col("cost", "Kosten Ist (netto)", "Costs actual (net)", "c_money", 16, f=lambda T: f'=SUMIFS({exp.c("net")},{exp.c("proj")},{T.r("name")})'),
        Col("res", "Ergebnis", "Result", "c_money", 14, f=lambda T: f'={T.r("rev")}-{T.r("cost")}'),
        Col("mar", "Marge", "Margin", "c_pct", 10, f=lambda T: f'=IF({T.r("rev")}=0,"{b.L("n. d.", "n/a")}",{T.r("res")}/{T.r("rev")})'),
        Col("vrev", "Abw. Umsatz vs. Plan", "Revenue vs plan", "c_money", 15, f=lambda T: f'={T.r("rev")}-N({T.r("brev")})'),
        Col("vcost", "Abw. Kosten vs. Plan", "Costs vs plan", "c_money", 15, f=lambda T: f'={T.r("cost")}-N({T.r("bcost")})'),
        Col("chk", "Prüfung", "Check", "c_text", 30, f=proj_chk),
    ])
    b.define_name_later.append(("lst_Proj", f"=tblProj[[{TT['tblProj'].h('name')}]]"))

    # ---------------- stock moves
    def item_m(T):
        return f'MATCH({T.r("item")},{TT["tblItem"].c("id")},0)'

    def move_chk(T):
        r = T.r
        blank = f'AND({r("id")}="",{r("date")}="",{r("qty")}="")'
        parts = [
            msg(b, f'{r("id")}=""', "q_noid"),
            msg(b, f'AND({r("id")}<>"",COUNTIF({T.c("id")},{r("id")})>1)', "q_dupid"),
            f'IF(NOT(ISNUMBER({r("date")})),"{b.t("q_nodate")}; ",IF(OR({r("date")}<DATE(2000,1,1),{r("date")}>DATE(2100,12,31)),"{b.t("q_baddate")}; ",""))',
            f'IF({r("item")}="","{b.t("q_noitem")}; ",IF(COUNTIF(lst_Item,{r("item")})=0,"{b.t("q_unkitem")}; ",""))',
            msg(b, f'AND({r("type")}<>"{mt["m_in"]}",{r("type")}<>"{mt["m_out"]}",{r("type")}<>"{mt["m_rc"]}",{r("type")}<>"{mt["m_rs"]}",{r("type")}<>"{mt["m_adj"]}")', "q_badtype"),
            f'IF(NOT(ISNUMBER({r("qty")})),"{b.t("q_nomove")}; ",IF(AND({r("type")}<>"{mt["m_adj"]}",{r("qty")}<=0),"{b.t("q_qty0")}; ",""))',
            msg(b, f'AND({r("type")}="{mt["m_in"]}",NOT(ISNUMBER({r("price")})))', "q_nopriceev"),
            msg(b, f'NOT(_xlfn.ISFORMULA({r("eff")}))', "q_formula"),
        ]
        return f'=IF({blank},"",{"&".join(parts)})'

    TT["tblMove"] = Table(b, "tblMove", "move", [
        Col("id", "Bewegungs-ID", "Movement ID", "id", 13),
        Col("date", "Datum", "Date", "date", 12, dv=dvd),
        Col("item", "Artikelnr.", "Item no.", "text", 14, dv=lst("lst_Item")),
        Col("type", "Art", "Type", "text", 18, dv=lambda bb, T: {"validate": "list", "source": list(mt.values()), "error_type": "warning"}),
        Col("qty", "Menge", "Quantity", "qty", 11, dv=lambda bb, T: bb.dv_dec(-1e9, 1e9)),
        Col("price", "Einstandspreis netto (bei Zugang)", "Unit cost net (on receipt)", "money", 17, dv=lambda bb, T: bb.dv_dec(0, 1e9)),
        Col("ref", "Referenz", "Reference", "text", 18),
        Col("eff", "Bestandswirkung", "Stock effect", "c_qty", 12,
            f=lambda T: (f'=IF(OR({T.r("type")}="{mt["m_in"]}",{T.r("type")}="{mt["m_rc"]}"),N({T.r("qty")}),IF(OR({T.r("type")}="{mt["m_out"]}",{T.r("type")}="{mt["m_rs"]}"),-N({T.r("qty")}),'
                         f'IF({T.r("type")}="{mt["m_adj"]}",N({T.r("qty")}),0)))')),
        Col("rqty", "Zugangsmenge (Bewertung)", "Receipt qty (valuation)", "c_qty", 13, f=lambda T: f'=IF({T.r("type")}="{mt["m_in"]}",N({T.r("qty")}),0)'),
        Col("rval", "Zugangswert (Bewertung)", "Receipt value (valuation)", "c_money", 14, f=lambda T: f'={T.r("rqty")}*N({T.r("price")})'),
        Col("chk", "Prüfung", "Check", "c_text", 34, f=move_chk),
    ])

    # ---------------- items
    mv = TT["tblMove"]
    def stock(T):
        return (f'SUMIFS({mv.c("eff")},{mv.c("item")},{T.r("id")},{mv.c("date")},"<="&BC_AsOf)')

    def item_chk(T):
        r = T.r
        blank = f'AND({r("id")}="",{r("name")}="")'
        parts = [msg(b, f'{r("id")}=""', "q_noid"),
                 msg(b, f'AND({r("id")}<>"",COUNTIF({T.c("id")},{r("id")})>1)', "q_dupid"),
                 msg(b, f'{r("name")}=""', "q_noname"),
                 msg(b, f'AND({r("supp")}<>"",COUNTIF(lst_Supp,{r("supp")})=0)', "q_unkparty"),
                 msg(b, f'OR(NOT(ISNUMBER({r("buy")})),NOT(ISNUMBER({r("sell")})))', "q_noprice"),
                 msg(b, f'OR(N({r("buy")})<0,N({r("sell")})<0,N({r("minst")})<0,N({r("safety")})<0,N({r("lead")})<0)', "q_negval"),
                 msg(b, f'{r("stock")}<0', "q_negstock")]
        return f'=IF({blank},"",{"&".join(parts)})'

    def status(T):
        return (f'=IF({T.r("id")}="","",IF({T.r("stock")}<0,"{b.t("k_neg")}",IF({T.r("stock")}=0,"{b.t("k_out")}",'
                            f'IF({T.r("stock")}<=MAX(N({T.r("minst")}),{T.r("rop")}),"{b.t("k_re")}","{b.t("k_ok")}"))))')
    TT["tblItem"] = Table(b, "tblItem", "item", [
        Col("id", "Artikelnr.", "Item no.", "id", 13),
        Col("name", "Artikel", "Item", "text", 28),
        Col("supp", "Lieferant", "Supplier", "text", 22, dv=lst("lst_Supp")),
        Col("buy", "Einkaufspreis netto (hinterlegt)", "Purchase price net (stored)", "money", 16, dv=lambda bb, T: bb.dv_dec(0, 1e9)),
        Col("sell", "Verkaufspreis netto", "Sales price net", "money", 14, dv=lambda bb, T: bb.dv_dec(0, 1e9)),
        Col("minst", "Mindestbestand", "Minimum stock", "qty", 11, dv=lambda bb, T: bb.dv_dec(0, 1e9)),
        Col("safety", "Sicherheitsbestand", "Safety stock", "qty", 11, dv=lambda bb, T: bb.dv_dec(0, 1e9)),
        Col("lead", "Wiederbeschaffung (Tage)", "Lead time (days)", "int", 12, dv=lambda bb, T: bb.dv_dec(0, 3650)),
        Col("oq", "Bestellmenge", "Order quantity", "qty", 11, dv=lambda bb, T: bb.dv_dec(0, 1e9)),
        Col("stock", "Bestand zum Stichtag", "Stock at as-of", "c_qty", 12, f=lambda T: "=" + stock(T)),
        Col("avg", "Ø Verbrauch/Tag (letzte 90 Tage)", "Avg usage/day (last 90 days)", "c_qty", 13,
            f=lambda T: f'=SUMIFS({mv.c("qty")},{mv.c("item")},{T.r("id")},{mv.c("type")},"{mt["m_out"]}",{mv.c("date")},">="&(BC_AsOf-89),{mv.c("date")},"<="&BC_AsOf)/90'),
        Col("reach", "Reichweite (Tage)", "Days of cover", "c_qty", 11,
            f=lambda T: f'=IF({T.r("id")}="","",IF({T.r("avg")}<=0,"{b.L("n. d.", "n/a")}",MAX({T.r("stock")},0)/{T.r("avg")}))'),
        Col("rop", "Meldebestand", "Reorder point", "c_qty", 12, f=lambda T: f'={T.r("avg")}*N({T.r("lead")})+N({T.r("safety")})'),
        Col("sug", "Bestellvorschlag", "Order suggestion", "c_qty", 12,
            f=lambda T: f'=IF(OR({T.r("id")}="",{T.r("stock")}>MAX(N({T.r("minst")}),{T.r("rop")})),0,MAX(N({T.r("oq")}),ROUNDUP(MAX(N({T.r("minst")}),{T.r("rop")})-{T.r("stock")},0)))'),
        Col("vst", "Lagerwert (hinterlegter Preis)", "Stock value (stored price)", "c_money", 15, f=lambda T: f'=MAX({T.r("stock")},0)*N({T.r("buy")})'),
        Col("vav", "Lagerwert (Ø Zugangspreis)", "Stock value (avg receipt cost)", "c_money", 15,
            f=lambda T: (f'=IFERROR(MAX({T.r("stock")},0)*SUMIFS({mv.c("rval")},{mv.c("item")},{T.r("id")},{mv.c("date")},"<="&BC_AsOf)/'
                         f'SUMIFS({mv.c("rqty")},{mv.c("item")},{T.r("id")},{mv.c("date")},"<="&BC_AsOf),{T.r("vst")})')),
        Col("turn", "Umschlag (Abgang Jahr ÷ Bestand)", "Turnover (issues year ÷ stock)", "c_qty", 13,
            f=lambda T: (f'=IF(OR({T.r("id")}="",{T.r("stock")}<=0),"{b.L("n. d.", "n/a")}",SUMIFS({mv.c("qty")},{mv.c("item")},{T.r("id")},{mv.c("type")},"{mt["m_out"]}",'
                         f'{crit(mv, "date", "BC_FYStart", "BC_YTD")})/{T.r("stock")})')),
        Col("status", "Status", "Status", "c_text", 14, f=status),
        Col("chk", "Prüfung", "Check", "c_text", 32, f=item_chk),
    ])
    b.define_name_later.append(("lst_Item", f"=tblItem[[{TT['tblItem'].h('id')}]]"))

    # ---------------- price calculation
    def calc_chk(T):
        r = T.r
        blank = f'{r("name")}=""'
        parts = [msg(b, f'OR(N({r("buy")})<0,N({r("proc")})<0,N({r("pack")})<0,N({r("ship")})<0,N({r("oth")})<0,N({r("payf")})<0)', "q_negval"),
                 msg(b, f'OR(N({r("pf")})>1,N({r("payp")})>1,N({r("tm")})>1,N({r("disc")})>1,N({r("pf")})<0,N({r("payp")})<0,N({r("tm")})<0,N({r("disc")})<0)', "q_badpct"),
                 f'IF(NOT(ISNUMBER({r("p")})),"{b.L("Zielmarge nicht erreichbar (Gebühren + Marge ≥ 100 %)", "Target margin unreachable (fees + margin ≥ 100%)")}; ","")']
        return f'=IF({blank},"",{"&".join(parts)})'

    nd = b.L("n. d.", "n/a")
    TT["tblCalc"] = Table(b, "tblCalc", "calc", [
        Col("name", "Produkt", "Product", "text", 26),
        Col("buy", "Einkaufspreis", "Purchase price", "money", 12, dv=lambda bb, T: bb.dv_dec(0, 1e9)),
        Col("proc", "Beschaffung/Fracht je Stück", "Procurement/freight per unit", "money", 13, dv=lambda bb, T: bb.dv_dec(0, 1e9)),
        Col("pack", "Verpackung", "Packaging", "money", 11, dv=lambda bb, T: bb.dv_dec(0, 1e9)),
        Col("ship", "Versand (selbst getragen)", "Shipping (absorbed)", "money", 12, dv=lambda bb, T: bb.dv_dec(0, 1e9)),
        Col("oth", "Sonstige variable Kosten", "Other variable costs", "money", 12, dv=lambda bb, T: bb.dv_dec(0, 1e9)),
        Col("pf", "Plattformgebühr % (Annahme)", "Platform fee % (assumption)", "pct", 12, dv=pctdv),
        Col("payp", "Zahlungsgebühr % (Annahme)", "Payment fee % (assumption)", "pct", 12, dv=pctdv),
        Col("payf", "Zahlungsgebühr fix je Bestellung (Annahme)", "Payment fee fixed per order (assumption)", "money", 14, dv=lambda bb, T: bb.dv_dec(0, 1e9)),
        Col("fz", "Fixkostenzuschlag % auf Kosten", "Fixed-cost surcharge % on cost", "pct", 12, dv=lambda bb, T: bb.dv_dec(0, 10)),
        Col("tm", "Zielmarge % (vom Nettopreis)", "Target margin % (of net price)", "pct", 12, dv=pctdv),
        Col("tax", "Steuersatz", "Tax rate", "pct", 9, dv=pctdv),
        Col("disc", "Rabatt % (Simulation)", "Discount % (simulation)", "pct", 11, dv=pctdv),
        Col("c", "Variable Stückkosten C", "Variable unit cost C", "c_money", 12,
            f=lambda T: f'=N({T.r("buy")})+N({T.r("proc")})+N({T.r("pack")})+N({T.r("ship")})+N({T.r("oth")})'),
        Col("s", "Selbstkosten S = C·(1+Zuschlag)", "Cost price S = C·(1+surcharge)", "c_money", 14, f=lambda T: f'={T.r("c")}*(1+N({T.r("fz")}))'),
        Col("f", "Gebührensatz f", "Fee rate f", "c_pct", 9, f=lambda T: f'=N({T.r("pf")})+N({T.r("payp")})'),
        Col("p", "Preis netto bei Zielmarge", "Net price at target margin", "c_money", 14,
            f=lambda T: f'=IF({T.r("name")}="","",IF(1-{T.r("f")}-N({T.r("tm")})<=0,"{nd}",({T.r("s")}+N({T.r("payf")}))/(1-{T.r("f")}-N({T.r("tm")}))))'),
        Col("pg", "Preis brutto", "Gross price", "c_money", 12, f=lambda T: f'=IF(ISNUMBER({T.r("p")}),{T.r("p")}*(1+N({T.r("tax")})),"{nd}")'),
        Col("minp", "Mindestpreis netto (Gewinn 0)", "Minimum net price (profit 0)", "c_money", 14,
            f=lambda T: f'=IF({T.r("name")}="","",IF({T.r("f")}>=1,"{nd}",({T.r("s")}+N({T.r("payf")}))/(1-{T.r("f")})))'),
        Col("cm", "Deckungsbeitrag/Stück (nach Gebühren, vor Zuschlag)", "Contribution/unit (after fees, before surcharge)", "c_money", 16,
            f=lambda T: f'=IF(ISNUMBER({T.r("p")}),{T.r("p")}*(1-{T.r("f")})-N({T.r("payf")})-{T.r("c")},"{nd}")'),
        Col("mu", "Aufschlag auf Selbstkosten", "Markup on cost price", "c_pct", 11,
            f=lambda T: f'=IF(AND(ISNUMBER({T.r("p")}),{T.r("s")}>0),{T.r("p")}/{T.r("s")}-1,"{nd}")'),
        Col("mg", "Marge (Gewinn ÷ Nettopreis)", "Margin (profit ÷ net price)", "c_pct", 11,
            f=lambda T: f'=IF(AND(ISNUMBER({T.r("p")}),N({T.r("p")})>0),({T.r("p")}*(1-{T.r("f")})-N({T.r("payf")})-{T.r("s")})/{T.r("p")},"{nd}")'),
        Col("dp", "Preis nach Rabatt netto", "Net price after discount", "c_money", 13,
            f=lambda T: f'=IF(ISNUMBER({T.r("p")}),{T.r("p")}*(1-N({T.r("disc")})),"{nd}")'),
        Col("dprof", "Gewinn/Stück nach Rabatt", "Profit/unit after discount", "c_money", 13,
            f=lambda T: f'=IF(ISNUMBER({T.r("dp")}),{T.r("dp")}*(1-{T.r("f")})-N({T.r("payf")})-{T.r("s")},"{nd}")'),
        Col("dmg", "Marge nach Rabatt", "Margin after discount", "c_pct", 11,
            f=lambda T: f'=IF(AND(ISNUMBER({T.r("dp")}),N({T.r("dp")})>0),{T.r("dprof")}/{T.r("dp")},"{nd}")'),
        Col("chk", "Prüfung", "Check", "c_text", 34, f=calc_chk),
    ])


# =============================================================== builders
def master_like(b, key, tname, title_de, title_en, rows, hint_de, hint_en, freeze=2):
    ws = b.add_sheet(key, C.EMERALD)
    T = b.TT[tname]
    n = len(T.cols)
    b.banner(ws, n, b.L(title_de, title_en), b.L(hint_de, hint_en))
    b.nav(ws, 2, ["start", "dash", "dq"])
    first, last = b.table(ws, T, rows, min_rows=1)
    ws.freeze_panes(HDR + 1, freeze)
    chk = T.letter("chk")
    ws.conditional_format(first, 0, last, n - 1, {"type": "formula", "criteria": f'=LEN(${chk}{first + 1})>0', "format": b.F["red"]})
    b.page(ws, landscape=True, repeat=(HDR, HDR))
    return ws, first, last


def inputs_fmt(b, nf="General", **kw):
    return b.f(bg_color=C.PALE_YEL, border=1, border_color=C.MID, locked=False, num_format=nf, align="right", **kw)


def build(b):
    ds = b.ds
    for name, f in b.define_name_later:
        if name in ("lst_Proj", "lst_Item"):
            b.define_name(name, f)
    master_like(b, "proj", "tblProj", "Projekte und Projektcontrolling", "Projects and Project Controlling", ds["projects"],
                "Umsatz und Kosten werden über die Spalte „Projekt“ in Rechnungen, Einnahmen und Ausgaben zugeordnet.",
                "Revenue and costs are assigned through the “Project” column in invoices, income and expenses.")
    ws, first, last = master_like(b, "item", "tblItem", "Artikelstamm und Bestandsplanung", "Item Master and Stock Planning", ds["items"],
                "Bestand = Summe der Lagerbewegungen bis zum Stichtag. Meldebestand = Ø Verbrauch/Tag × Wiederbeschaffungszeit + Sicherheitsbestand. Zwei Bewertungen: hinterlegter Preis und Ø Zugangspreis.",
                "Stock = sum of stock movements up to the as-of date. Reorder point = avg usage/day × lead time + safety stock. Two valuations: stored price and average receipt cost.")
    T = b.TT["tblItem"]
    stl = T.letter("status")
    for k, fmtk in (("k_neg", "red"), ("k_out", "red"), ("k_re", "yel")):
        ws.conditional_format(first, 0, last, len(T.cols) - 1, {"type": "formula", "criteria": f'=${stl}{first + 1}="{b.t(k)}"', "format": b.F[fmtk]})
    master_like(b, "move", "tblMove", "Lagerbewegungen", "Stock Movements", ds["moves"],
                "Menge immer positiv erfassen (Art bestimmt das Vorzeichen). Nur bei „Korrektur“ ist die Menge mit Vorzeichen einzugeben.",
                "Always enter quantities as positive numbers (the type sets the sign). Only for “Adjustment” enter the signed quantity.")
    master_like(b, "calc", "tblCalc", "Preiskalkulation", "Price Calculation", ds["calc"],
                "Gebührensätze sind Annahmen zum Eintragen – keine hinterlegten Plattform-Werte. Aufschlag (auf Selbstkosten) und Marge (auf Preis) sind verschiedene Größen.",
                "Fee rates are assumptions you enter – no stored platform values. Markup (on cost price) and margin (on price) are different quantities.", freeze=1)
    build_breakeven(b)
    build_scenarios(b)
    build_forecast(b)
    build_goals(b)
    build_kpis(b)
    build_ecom(b)


def labelled(b, ws, r, label, val=None, fmt=None, formula=None, reg=None, lab_fmt=None):
    ws.write(r, 0, label, lab_fmt or b.F["lab"])
    if formula is not None:
        b.wf(ws, f"B{r + 1}", formula, fmt, reg=reg)
    elif val is None:
        ws.write_blank(r, 1, None, fmt)
    else:
        ws.write_number(r, 1, val, fmt)


# =============================================================== break-even
def build_breakeven(b):
    ws = b.add_sheet("be", C.NAVY2)
    b.banner(ws, 8, b.L("Break-even-Analyse", "Break-even Analysis"),
             b.L("Gelbe Felder = Eingaben (Annahmen). Ohne positiven Deckungsbeitrag gibt es keinen Break-even.",
                 "Yellow cells = inputs (assumptions). Without a positive contribution margin there is no break-even."))
    b.nav(ws, 2, ["start", "dash", "calc", "scen"])
    ws.set_column(0, 0, 46)
    ws.set_column(1, 7, 16)
    money_in, _pct_in = inputs_fmt(b, fw.MONEY), inputs_fmt(b, "0.0%")
    qty_in = inputs_fmt(b, "#,##0")
    money = b.f(border=1, border_color=C.MID, num_format=fw.MONEY, bg_color=C.LIGHT)
    qty = b.f(border=1, border_color=C.MID, num_format="#,##0", bg_color=C.LIGHT, align="right")
    pct = b.f(border=1, border_color=C.MID, num_format="0.0%", bg_color=C.LIGHT, align="right")
    nd = b.L("kein Break-even (Deckungsbeitrag ≤ 0)", "no break-even (contribution ≤ 0)")
    ws.merge_range(3, 0, 3, 2, b.L("Eingaben (Annahmen)", "Inputs (assumptions)"), b.F["sec"])
    labelled(b, ws, 4, b.L("Fixkosten je Periode", "Fixed costs per period"), U(b, "be_fixed"), money_in)
    labelled(b, ws, 5, b.L("Verkaufspreis netto je Einheit", "Net sales price per unit"), U(b, "be_price"), money_in)
    labelled(b, ws, 6, b.L("Variable Kosten je Einheit", "Variable costs per unit"), U(b, "be_var"), money_in)
    labelled(b, ws, 7, b.L("Geplante Absatzmenge je Periode", "Planned units per period"), U(b, "be_units"), qty_in)
    for r in (4, 5, 6, 7):
        ws.data_validation(r, 1, r, 1, {"validate": "decimal", "criteria": ">=", "value": 0, "error_message": b.L("Bitte eine Zahl ≥ 0 eingeben.", "Please enter a number ≥ 0.")})
    ws.merge_range(9, 0, 9, 2, b.L("Ergebnis", "Result"), b.F["sec"])
    labelled(b, ws, 10, b.L("Deckungsbeitrag je Einheit", "Contribution per unit"), formula="=B6-B7", fmt=money, reg="be_cm")
    labelled(b, ws, 11, b.L("Break-even-Menge (aufgerundet)", "Break-even quantity (rounded up)"),
             formula=f'=IF(B11<=0,"{nd}",ROUNDUP(B5/B11,0))', fmt=qty, reg="be_qty")
    labelled(b, ws, 12, b.L("Break-even-Umsatz netto", "Break-even revenue net"), formula=f'=IF(ISNUMBER(B12),B12*B6,"{nd}")', fmt=money, reg="be_rev")
    labelled(b, ws, 13, b.L("Sicherheitsmarge (geplant − Break-even) ÷ geplant", "Margin of safety (planned − break-even) ÷ planned"),
             formula=f'=IF(OR(NOT(ISNUMBER(B12)),B8<=0),"{b.L("nicht definiert", "not defined")}",(B8-B12)/B8)', fmt=pct, reg="be_safety")
    labelled(b, ws, 14, b.L("Ergebnis bei geplanter Menge", "Result at planned units"), formula="=B8*B11-B5", fmt=money, reg="be_result")
    b.money_cf(ws, 10, 1, 14, 1)
    # chart data
    ws.merge_range(16, 0, 16, 3, b.L("Diagrammdaten", "Chart data"), b.F["sec"])
    for j, h in enumerate([b.L("Menge", "Quantity"), b.L("Erlös", "Revenue"), b.L("Gesamtkosten", "Total costs")]):
        ws.write(17, j, h, b.F["th"])
    ws.write(17, 3, b.L("Max. Menge (Achse)", "Max quantity (axis)"), b.F["th"])
    b.wf(ws, "D19", '=IF(ISNUMBER(B12),MAX(B12*2,B8*1.2),MAX(B8*1.2,10))', b.f(font_color=C.GREY, num_format="#,##0"))
    for i in range(11):
        r = 18 + i
        xl = r + 1
        b.wf(ws, f"A{xl}", f"=$D$19*{i}/10", qty)
        b.wf(ws, f"B{xl}", f"=A{xl}*$B$6", money)
        b.wf(ws, f"C{xl}", f"=$B$5+A{xl}*$B$7", money)
    b.money_cf(ws, 18, 1, 28, 2)
    sn = b.sref("be")
    b.wf(ws, "F4", f'="{b.L("Erlös und Gesamtkosten nach Menge", "Revenue and total cost by quantity")} ("&BC_Cur&")"', b.f(font_size=8, font_color="#FFFFFF"))
    ch = b.wb.add_chart({"type": "scatter", "subtype": "straight"})
    ch.add_series({"name": b.L("Erlös", "Revenue"), "categories": f"={sn}!$A$19:$A$29", "values": f"={sn}!$B$19:$B$29", "line": {"color": C.EMERALD, "width": 2.5}})
    ch.add_series({"name": b.L("Gesamtkosten", "Total costs"), "categories": f"={sn}!$A$19:$A$29", "values": f"={sn}!$C$19:$C$29", "line": {"color": C.NAVY2, "width": 2.5}})
    b.style_chart(ch, f"={sn}!$F$4", 520, 300)
    ch.set_y_axis({"num_format": "#,##0", "major_gridlines": {"visible": True, "line": {"color": C.MID}}})
    ch.set_x_axis({"num_format": "#,##0"})
    ws.insert_chart(3, 4, ch, {"x_offset": 20})
    # sensitivity
    r0 = 31
    ws.merge_range(r0, 0, r0, 4, b.L("Sensitivität: Break-even-Menge bei Preis- und Kostenänderung", "Sensitivity: break-even quantity under price and cost changes"), b.F["sec"])
    ws.write(r0 + 1, 0, b.L("Variable Kosten ↓ / Preis →", "Variable costs ↓ / price →"), b.F["th"])
    pf = [0.8, 0.9, 1.0, 1.1, 1.2]
    cf = [0.9, 1.0, 1.1]
    for j, p in enumerate(pf):
        ws.write_number(r0 + 1, 1 + j, p, b.f(bold=True, font_color=C.WHITE, bg_color=C.NAVY, num_format="0%", align="center"))
    for i, c in enumerate(cf):
        r = r0 + 2 + i
        ws.write_number(r, 0, c, b.f(bold=True, font_color=C.WHITE, bg_color=C.NAVY, num_format="0%", align="center"))
        for j in range(5):
            col = "BCDEF"[j]
            b.wf(ws, f"{col}{r + 1}", f'=IF($B$6*{col}${r0 + 2}-$B$7*$A{r + 1}<=0,"–",ROUNDUP($B$5/($B$6*{col}${r0 + 2}-$B$7*$A{r + 1}),0))', qty, reg=f"be_sens_{i}_{j}")
    ws.write(r0 + 5, 0, b.L("„–“ = bei dieser Kombination kein Break-even.", "“–” = no break-even for this combination."), b.F["help"])
    b.page(ws, landscape=True)
    b.protect(ws)


# =============================================================== scenarios
def build_scenarios(b):
    ws = b.add_sheet("scen", C.NAVY2)
    b.banner(ws, 5, b.L("Szenarien (Annahmen – keine Prognose)", "Scenarios (assumptions – not a forecast)"),
             b.L("Basis ist die Hochrechnung des Ist-Zeitraums auf 12 Monate. Die Faktoren sind Ihre Annahmen.",
                 "The base is the actual period annualised to 12 months. The factors are your assumptions."))
    b.nav(ws, 2, ["start", "dash", "fc"])
    ws.set_column(0, 0, 50)
    ws.set_column(1, 4, 18)
    pct_in = inputs_fmt(b, "0.0%")
    money = b.f(border=1, border_color=C.MID, num_format=fw.MONEY, bg_color=C.LIGHT)
    pct = b.f(border=1, border_color=C.MID, num_format="0.0%", bg_color=C.LIGHT, align="right")
    names = [b.L("Worst Case", "Worst case"), b.L("Basisfall", "Base case"), b.L("Best Case", "Best case")]
    ws.write(3, 0, "", b.F["th"])
    for j, n in enumerate(names):
        ws.write(3, 1 + j, n, b.F["th"])
    nd = b.L("nicht definiert", "not defined")
    ws.write(4, 0, b.L("Basis: Umsatz netto, hochgerechnet auf 12 Monate", "Base: revenue net, annualised to 12 months"), b.F["lab"])
    b.wf(ws, "B5", f'=IF(BC_YTD<BC_FYStart,0,({revenue(b, "BC_FYStart", "BC_YTD")})/(BC_YTD-BC_FYStart+1)*(BC_FYEnd-BC_FYStart+1))', money, reg="scen_base_rev")
    ws.write(5, 0, b.L("Basis: Ausgaben netto, hochgerechnet auf 12 Monate", "Base: expenses net, annualised to 12 months"), b.F["lab"])
    b.wf(ws, "B6", f'=IF(BC_YTD<BC_FYStart,0,({expenses(b, "BC_FYStart", "BC_YTD")})/(BC_YTD-BC_FYStart+1)*(BC_FYEnd-BC_FYStart+1))', money, reg="scen_base_exp")
    b.money_cf(ws, 4, 1, 5, 1)
    ws.write(7, 0, b.L("Annahme: Umsatzfaktor (100 % = Basis)", "Assumption: revenue factor (100% = base)"), b.F["lab"])
    ws.write(8, 0, b.L("Annahme: Ausgabenfaktor (100 % = Basis)", "Assumption: expense factor (100% = base)"), b.F["lab"])
    dflt_r, dflt_e = (0.85, 1.0, 1.15), (1.05, 1.0, 0.97)
    for j in range(3):
        v = U(b, f"scen_r{j}", dflt_r[j] if b.mode == "demo" else None)
        w = U(b, f"scen_e{j}", dflt_e[j] if b.mode == "demo" else None)
        (ws.write_number if v is not None else ws.write_blank)(7, 1 + j, *( (v,) if v is not None else (None,)), pct_in) if False else None
        if v is None:
            ws.write_blank(7, 1 + j, None, pct_in)
        else:
            ws.write_number(7, 1 + j, v, pct_in)
        if w is None:
            ws.write_blank(8, 1 + j, None, pct_in)
        else:
            ws.write_number(8, 1 + j, w, pct_in)
    ws.data_validation(7, 1, 8, 3, {"validate": "decimal", "criteria": "between", "minimum": 0, "maximum": 10, "error_message": b.L("0 % bis 1000 %", "0% to 1000%")})
    rows = [(b.L("Umsatz netto", "Revenue net"), "=$B$5*{c}8", money, "rev"),
            (b.L("Ausgaben netto", "Expenses net"), "=$B$6*{c}9", money, "exp"),
            (b.L("Überschuss", "Surplus"), "={c}11-{c}12", money, "sur"),
            (b.L("Marge", "Margin"), f'=IF({{c}}11=0,"{nd}",{{c}}13/{{c}}11)', pct, "mar")]
    ws.merge_range(9, 0, 9, 3, b.L("Ergebnis je Szenario (Annahmen)", "Result per scenario (assumptions)"), b.F["sec"])
    for i, (lab, f, fm, key) in enumerate(rows):
        r = 10 + i
        ws.write(r, 0, lab, b.F["lab"])
        for j in range(3):
            c = "BCD"[j]
            b.wf(ws, f"{c}{r + 1}", f.format(c=c), fm, reg=f"scen_{key}_{j}")
    b.money_cf(ws, 10, 1, 12, 3)
    ws.merge_range(15, 0, 17, 3, b.L("Alle Szenarien sind Annahmen und keine Vorhersagen. Die Hochrechnung geht davon aus, dass sich der bisherige Durchschnitt fortsetzt.",
                                      "All scenarios are assumptions, not predictions. The annualisation assumes the average so far continues."), b.F["help"])
    sn = b.sref("scen")
    b.wf(ws, "G4", f'="{b.L("Überschuss je Szenario", "Surplus by scenario")} ("&BC_Cur&")"', b.f(font_size=8, font_color="#FFFFFF"))
    ch = b.wb.add_chart({"type": "column"})
    ch.add_series({"name": b.L("Überschuss", "Surplus"), "categories": f"={sn}!$B$4:$D$4", "values": f"={sn}!$B$13:$D$13", "fill": {"color": C.EMERALD}, "gap": 80,
                   "invert_if_negative": True, "invert_if_negative_color": C.RED})
    b.style_chart(ch, f"={sn}!$G$4", 420, 260, legend=False)
    ch.set_y_axis({"num_format": "#,##0", "major_gridlines": {"visible": True, "line": {"color": C.MID}}})
    ws.insert_chart(19, 0, ch, {"x_offset": 6})
    b.page(ws, landscape=True)
    b.protect(ws)


# =============================================================== forecast
def build_forecast(b):
    ws = b.add_sheet("fc", C.NAVY2)
    b.banner(ws, 8, b.L("12-Monats-Liquiditätsprognose (Annahmen)", "12-Month Liquidity Outlook (assumptions)"),
             b.L("Fortschreibung des Durchschnitts der letzten 3 vollen Monate vor dem Stichtag mit Ihren Faktoren und Einzelkorrekturen. Beginn: Monat nach dem Stichtagsmonat.",
                 "Extends the average of the last 3 full months before the as-of date with your factors and manual adjustments. Starts with the month after the as-of month."))
    b.nav(ws, 2, ["start", "dash", "scen", "liq"])
    ws.set_column(0, 0, 22)
    ws.set_column(1, 7, 17)
    pct_in = inputs_fmt(b, "0.0%")
    money_in = inputs_fmt(b, fw.MONEY)
    money = b.f(border=1, border_color=C.MID, num_format=fw.MONEY, bg_color=C.LIGHT)
    txt = b.f(border=1, border_color=C.MID, bg_color=C.LIGHT)
    ws.write(3, 0, b.L("Faktor Einzahlungen", "Cash-in factor"), b.F["lab"])
    ws.write(4, 0, b.L("Faktor Auszahlungen", "Cash-out factor"), b.F["lab"])
    ws.write_number(3, 1, U(b, "fc_fin", 1.0 if b.mode == "demo" else None) or 0, pct_in) if (b.mode == "demo" or U(b, "fc_fin")) else ws.write_blank(3, 1, None, pct_in)
    ws.write_number(4, 1, U(b, "fc_fout", 1.0 if b.mode == "demo" else None) or 0, pct_in) if (b.mode == "demo" or U(b, "fc_fout")) else ws.write_blank(4, 1, None, pct_in)
    ws.data_validation(3, 1, 4, 1, {"validate": "decimal", "criteria": "between", "minimum": 0, "maximum": 10})
    ws.write(5, 0, b.L("Basis Einzahlungen/Monat (Ø 3 Monate)", "Base cash in/month (avg 3 months)"), b.F["lab"])
    ws.write(6, 0, b.L("Basis Auszahlungen/Monat (Ø 3 Monate)", "Base cash out/month (avg 3 months)"), b.F["lab"])
    m0 = "DATE(YEAR(BC_AsOf),MONTH(BC_AsOf),1)"
    s3, e3 = f"EDATE({m0},-3)", f"{m0}-1"
    b.wf(ws, "B6", f"=({cash_in(b, s3, e3)})/3", money, reg="fc_base_in")
    b.wf(ws, "B7", f"=({cash_out(b, s3, e3)})/3", money, reg="fc_base_out")
    ws.write(7, 0, b.L("Startbestand (Kasse zum Stichtag)", "Opening cash (cash at as-of)"), b.F["lab"])
    b.wf(ws, "B8", f"=IF(BC_AsOf<BC_OpenDate,BC_Open,BC_Open+({cash_net(b, 'BC_OpenDate', 'BC_AsOf')}))", money, reg="fc_open")
    b.money_cf(ws, 5, 1, 7, 1)
    heads = [b.L("Monat", "Month"), b.L("Einzahlungen", "Cash in"), b.L("Auszahlungen", "Cash out"), b.L("Einzelkorrektur (Eingabe)", "Manual adjustment (input)"),
             b.L("Netto-Cashflow", "Net cash flow"), b.L("Bestand Monatsende", "Cash at month end")]
    ws.set_row(9, 32)
    for j, h in enumerate(heads):
        ws.write(9, j, h, b.F["th"])
    for k in range(1, 13):
        r = 9 + k
        xl = r + 1
        b.wf(ws, f"A{xl}", f'={b.mtx(f"EDATE({m0},{k})")}', txt)
        b.wf(ws, f"B{xl}", "=$B$6*$B$4", money, reg=f"fc{k}_in")
        b.wf(ws, f"C{xl}", "=$B$7*$B$5", money, reg=f"fc{k}_out")
        ws.write_blank(r, 3, None, money_in)
        b.wf(ws, f"E{xl}", f"=B{xl}-C{xl}+D{xl}", money, reg=f"fc{k}_net")
        prev = "$B$8" if k == 1 else f"F{xl - 1}"
        b.wf(ws, f"F{xl}", f"={prev}+E{xl}", money, reg=f"fc{k}_cash")
    b.money_cf(ws, 10, 1, 21, 5)
    ws.write(22, 0, b.L("Niedrigster Bestand", "Lowest balance"), b.F["lab"])
    b.wf(ws, "B23", "=MIN(F11:F22)", money, reg="fc_min")
    ws.write(23, 0, b.L("Erster Monat mit negativem Bestand", "First month with negative balance"), b.F["lab"])
    b.wf(ws, "B24", f'=IFERROR(INDEX(A11:A22,MATCH(TRUE,INDEX(F11:F22<0,0),0)),"{b.L("keiner", "none")}")', txt, reg="fc_firstneg")
    b.money_cf(ws, 22, 1, 22, 1)
    ws.conditional_format(10, 5, 21, 5, {"type": "cell", "criteria": "<", "value": 0, "format": b.F["red"]})
    sn = b.sref("fc")
    b.wf(ws, "H4", f'="{b.L("Prognostizierter Kassenbestand (Annahmen)", "Projected cash balance (assumptions)")} ("&BC_Cur&")"', b.f(font_size=8, font_color="#FFFFFF"))
    ch = b.wb.add_chart({"type": "line"})
    ch.add_series({"name": b.L("Bestand Monatsende", "Cash at month end"), "categories": f"={sn}!$A$11:$A$22", "values": f"={sn}!$F$11:$F$22",
                   "line": {"color": C.EMERALD, "width": 2.5}, "marker": {"type": "circle", "size": 5}})
    b.style_chart(ch, f"={sn}!$H$4", 520, 280, legend=False)
    ch.set_y_axis({"num_format": "#,##0", "major_gridlines": {"visible": True, "line": {"color": C.MID}}})
    ws.insert_chart(3, 7, ch, {"x_offset": 10})  # right of the table (columns A-F), never over the input cells
    ws.merge_range(25, 0, 27, 5, b.L("Annahmen, keine Vorhersage: offene Posten, Saisonalität und Einmaleffekte sind nicht enthalten, außer Sie tragen sie als Einzelkorrektur ein.",
                                      "Assumptions, not a prediction: open items, seasonality and one-off effects are not included unless you enter them as manual adjustments."), b.F["help"])
    b.page(ws, landscape=True)
    b.protect(ws)


# =============================================================== goals
def build_goals(b):
    ws = b.add_sheet("goal", C.NAVY2)
    b.banner(ws, 6, b.L("Ziele", "Goals"), b.L("Zielwerte (Eingaben) gegen Ist bis Stichtag bzw. Jahr.", "Target values (inputs) against actual to as-of date or year."))
    b.nav(ws, 2, ["start", "dash", "kpi"])
    ws.set_column(0, 0, 44)
    ws.set_column(1, 5, 18)
    money_in, _pct_in = inputs_fmt(b, fw.MONEY), inputs_fmt(b, "0.0%")
    money = b.f(border=1, border_color=C.MID, num_format=fw.MONEY, bg_color=C.LIGHT)
    pct = b.f(border=1, border_color=C.MID, num_format="0.0%", bg_color=C.LIGHT, align="right")
    txt = b.f(border=1, border_color=C.MID, bg_color=C.LIGHT)
    for j, h in enumerate([b.L("Ziel", "Goal"), b.L("Zielwert", "Target"), b.L("Ist", "Actual"), b.L("Erreichung", "Achievement"), b.L("Bezug", "Basis")]):
        ws.write(3, j, h, b.F["th"])
    _FY, YTD = ("BC_FYStart", "BC_FYEnd"), ("BC_FYStart", "BC_YTD")
    nd = b.L("nicht definiert", "not defined")
    goals = [
        (b.L("Umsatz netto – Gesamtjahr", "Revenue net – full year"), "g_rev", revenue(b, *YTD), money_in, b.L("Ist bis Stichtag gegen Jahresziel", "actual to as-of vs annual target"), True),
        (b.L("Überschuss – Gesamtjahr", "Surplus – full year"), "g_sur", f"({revenue(b, *YTD)})-({expenses(b, *YTD)})", money_in, b.L("Ist bis Stichtag gegen Jahresziel", "actual to as-of vs annual target"), True),
        (b.L("Kassenbestand zum Stichtag (Mindestziel)", "Cash at as-of date (minimum target)"), "g_cash", f"IF(BC_AsOf<BC_OpenDate,BC_Open,BC_Open+({cash_net(b, 'BC_OpenDate', 'BC_AsOf')}))", money_in, b.L("Stichtag", "as-of date"), True),
        (b.L("Überfällige Forderungen (Höchstziel)", "Overdue receivables (maximum target)"), "g_over", f"{b.sref('rec')}!B6", money_in, b.L("Stichtag; Ziel gilt als erreicht, wenn Ist ≤ Ziel", "as-of date; goal met if actual ≤ target"), False),
    ]
    for i, (lab, key, f, fm, basis, higher) in enumerate(goals):
        r = 4 + i
        xl = r + 1
        ws.write(r, 0, lab, txt)
        v = U(b, key, None)
        (ws.write_blank(r, 1, None, fm) if v is None else ws.write_number(r, 1, v, fm))
        b.wf(ws, f"C{xl}", "=" + f, money, reg=f"goal{i}_act")
        if higher:
            b.wf(ws, f"D{xl}", f'=IF(N(B{xl})<=0,"{nd}",C{xl}/B{xl})', pct, reg=f"goal{i}_pct")
        else:
            b.wf(ws, f"D{xl}", f'=IF(B{xl}="","{nd}",IF(C{xl}<=B{xl},1,B{xl}/C{xl}))', pct, reg=f"goal{i}_pct")
        ws.write(r, 4, basis, txt)
    b.money_cf(ws, 4, 1, 7, 2)
    ws.data_validation(4, 1, 7, 1, {"validate": "decimal", "criteria": ">=", "value": 0})
    ws.merge_range(9, 0, 10, 4, b.L("Erreichung bei Jahreszielen = Ist bis Stichtag ÷ Jahresziel (kein Hochrechnungswert).",
                                    "Achievement for annual goals = actual to as-of ÷ annual target (not an extrapolation)."), b.F["help"])
    b.page(ws, landscape=True)
    b.protect(ws)


# =============================================================== extended KPIs
def build_kpis(b):
    ws = b.add_sheet("kpi", C.NAVY2)
    b.banner(ws, 5, b.L("Erweiterte Kennzahlen und Rentabilität", "Extended KPIs and Profitability"),
             b.L("Jede Kennzahl nennt ihren Zeitraum. „Nicht definiert“ erscheint, wenn der Nenner 0 ist.", "Every KPI states its period. “Not defined” appears when the denominator is 0."))
    b.nav(ws, 2, ["start", "dash", "goal"])
    ws.set_column(0, 0, 54)
    ws.set_column(1, 1, 22)
    ws.set_column(2, 2, 18)
    ws.set_column(3, 3, 60)
    nd = b.L("nicht definiert", "not defined")
    for j, h in enumerate([b.L("Kennzahl", "KPI"), b.L("Zeitraum", "Period"), b.L("Wert", "Value"), b.L("Definition", "Definition")]):
        ws.write(3, j, h, b.F["th"])
    YTD = ("BC_FYStart", "BC_YTD")
    rv, ex = revenue(b, *YTD), expenses(b, *YTD)
    inv, cu = b.TT["tblInv"], b.TT["tblCust"]
    days = "MAX(BC_YTD-BC_FYStart+1,0)"
    p_ytd, p_asof = b.L("Jahresbeginn bis Stichtag", "Year start to as-of"), b.L("zum Stichtag", "at as-of date")
    pc, nm = "0.0%", "#,##0.0"
    rows = [
        (b.L("Umsatzrendite (Überschuss ÷ Umsatz)", "Return on revenue (surplus ÷ revenue)"), p_ytd, f'=IF(({rv})=0,"{nd}",(({rv})-({ex}))/({rv}))', pc, "kpi_ror",
         b.L("Überschuss netto ÷ Umsatz netto", "Net surplus ÷ net revenue")),
        (b.L("Kostenquote (Ausgaben ÷ Umsatz)", "Cost ratio (expenses ÷ revenue)"), p_ytd, f'=IF(({rv})=0,"{nd}",({ex})/({rv}))', pc, "kpi_cost",
         b.L("Ausgaben netto ÷ Umsatz netto", "Net expenses ÷ net revenue")),
        (b.L("Umsatzwachstum zum Vorjahreszeitraum", "Revenue growth vs same period prior year"), p_ytd,
         f'=IF(({revenue(b, "BC_PYStart", "EDATE(BC_YTD,-12)")})=0,"{nd}",({rv})/({revenue(b, "BC_PYStart", "EDATE(BC_YTD,-12)")})-1)', pc, "kpi_growth",
         b.L("Umsatz YTD ÷ Umsatz gleicher Zeitraum Vorjahr − 1", "Revenue YTD ÷ revenue same period prior year − 1")),
        (b.L("Forderungsreichweite DSO (Näherung)", "Days sales outstanding DSO (approximation)"), p_asof,
         f'=IF(({rv})<=0,"{nd}",SUM({inv.c("open")})/({rv})*{days})', nm, "kpi_dso",
         b.L("Offene Forderungen (brutto) ÷ Umsatz (netto) × Tage – Näherung wegen brutto/netto", "Open receivables (gross) ÷ revenue (net) × days – approximation because of gross/net")),
        (b.L("Anteil überfälliger Forderungen", "Share of overdue receivables"), p_asof,
         f'=IF(SUM({inv.c("open")})=0,"{nd}",SUMIFS({inv.c("open")},{inv.c("dover")},">0")/SUM({inv.c("open")}))', pc, "kpi_overdue",
         b.L("überfällig ÷ offen gesamt", "overdue ÷ total open")),
        (b.L("Anzahl Rechnungen (zählend)", "Number of invoices (counted)"), b.L("Gesamtes Jahr", "Full year"),
         f'=SUMIFS({inv.c("cnt")},{crit(inv, "date", "BC_FYStart", "BC_FYEnd")},{inv.c("type")},"{b.t("t_inv")}")', "0", "kpi_ninv",
         b.L("ohne Gutschriften, Stornos und doppelte Nummern", "excluding credit notes, cancellations and duplicate numbers")),
        (b.L("Ø Rechnungswert netto", "Average invoice value net"), b.L("Gesamtes Jahr", "Full year"),
         f'=IF(C10=0,"{nd}",SUMIFS({inv.c("netw")},{crit(inv, "date", "BC_FYStart", "BC_FYEnd")},{inv.c("type")},"{b.t("t_inv")}")/C10)', fw.MONEY, "kpi_avginv",
         b.L("Summe wirksames Netto der Rechnungen ÷ Anzahl", "sum of effective net of invoices ÷ count")),
        (b.L("Anteil größter Kunde am Umsatz", "Share of largest customer in revenue"), b.L("Gesamtes Jahr", "Full year"),
         f'=IF(SUM({cu.c("rev")})<=0,"{nd}",MAX({cu.c("rev")})/SUM({cu.c("rev")}))', pc, "kpi_conc",
         b.L("größter Kundenumsatz ÷ Summe der Kundenumsätze (Stammdaten)", "largest customer revenue ÷ sum of customer revenues (master data)")),
        (b.L("Lagerwert (hinterlegter Preis)", "Stock value (stored price)"), p_asof, f'=SUM({b.TT["tblItem"].c("vst")})', fw.MONEY, "kpi_vst",
         b.L("Bestand × hinterlegter Einkaufspreis", "stock × stored purchase price")),
        (b.L("Lagerwert (Ø Zugangspreis)", "Stock value (avg receipt cost)"), p_asof, f'=SUM({b.TT["tblItem"].c("vav")})', fw.MONEY, "kpi_vav",
         b.L("Bestand × durchschnittlicher Einstandspreis aller Zugänge bis Stichtag (Näherung, kein FIFO)", "stock × average unit cost of all receipts to date (approximation, not FIFO)")),
        (b.L("Artikel mit negativem Bestand", "Items with negative stock"), p_asof, f'=COUNTIF({b.TT["tblItem"].c("status")},"{b.t("k_neg")}")', "0", "kpi_negstock",
         b.L("Anzahl; siehe Artikelblatt", "count; see item sheet")),
    ]
    txt = b.f(border=1, border_color=C.MID, bg_color=C.LIGHT, text_wrap=True)
    for i, (lab, per, f, nf, reg, defn) in enumerate(rows):
        r = 4 + i
        ws.write(r, 0, lab, txt)
        ws.write(r, 1, per, txt)
        fm = b.f(border=1, border_color=C.MID, bg_color=C.LIGHT, num_format=nf, align="right")
        b.wf(ws, f"C{r + 1}", f, fm, reg=reg)
        ws.write(r, 3, defn, b.F["small"])
        ws.set_row(r, 30)
    b.money_cf(ws, 10, 2, 13, 2)
    b.page(ws, landscape=True)
    b.protect(ws)


# =============================================================== e-commerce
NPLAT = 8


def build_ecom(b):
    ws = b.add_sheet("ecom", C.NAVY2)
    b.banner(ws, 8, b.L("E-Commerce-Gewinnrechner", "E-commerce Profit Calculator"),
             b.L("Plattformgebühren sind Ihre Annahmen. Die Datei enthält keine geprüften aktuellen Gebührensätze – bitte bei der Plattform nachlesen und mit Datum eintragen.",
                 "Platform fees are your assumptions. The file contains no verified current fee rates – check the platform and enter them with a date."))
    b.nav(ws, 2, ["start", "dash", "calc"])
    ws.set_column(0, 0, 40)
    ws.set_column(1, 7, 16)
    ws.set_column(8, 8, 28)
    pct_in = inputs_fmt(b, "0.00%")
    money_in = inputs_fmt(b, fw.MONEY)
    txt_in = b.f(bg_color=C.PALE_YEL, border=1, border_color=C.MID, locked=False)
    money = b.f(border=1, border_color=C.MID, num_format=fw.MONEY, bg_color=C.LIGHT)
    pct = b.f(border=1, border_color=C.MID, num_format="0.0%", bg_color=C.LIGHT, align="right")
    num = b.f(border=1, border_color=C.MID, num_format="0.00", bg_color=C.LIGHT, align="right")
    txt = b.f(border=1, border_color=C.MID, bg_color=C.LIGHT)
    nd = b.L("nicht definiert", "not defined")
    ws.merge_range(3, 0, 3, 5, b.L("1. Plattformen und Gebühren (Annahmen – selbst eintragen)", "1. Platforms and fees (assumptions – enter yourself)"), b.F["sec"])
    for j, h in enumerate([b.L("Plattform", "Platform"), b.L("Provision/Transaktionsgebühr %", "Commission/transaction fee %"), b.L("Zahlungsgebühr %", "Payment fee %"),
                           b.L("Fix je Bestellung", "Fixed per order"), b.L("Sonstige Gebühr % (z. B. Offsite-Werbung)", "Other fee % (e.g. offsite ads)"), b.L("Quelle / Prüfdatum", "Source / date checked")]):
        ws.write(4, j, h, b.F["th"])
    ws.set_row(4, 44)
    plats = b.ds.get("ult", {}).get("plats", [])
    for i in range(NPLAT):
        r = 5 + i
        p = plats[i] if i < len(plats) else {}
        ws.write(r, 0, p.get("name", ""), txt_in)
        for j, k in enumerate(("prov", "pay"), start=1):
            ws.write(r, j, p.get(k, None), pct_in) if p.get(k) is not None else ws.write_blank(r, j, None, pct_in)
        ws.write(r, 3, p.get("fix", None), money_in) if p.get("fix") is not None else ws.write_blank(r, 3, None, money_in)
        ws.write(r, 4, p.get("oth", None), pct_in) if p.get("oth") is not None else ws.write_blank(r, 4, None, pct_in)
        ws.write(r, 5, p.get("src", ""), txt_in)
    ws.data_validation(5, 1, 4 + NPLAT, 2, {"validate": "decimal", "criteria": "between", "minimum": 0, "maximum": 1})
    ws.data_validation(5, 4, 4 + NPLAT, 4, {"validate": "decimal", "criteria": "between", "minimum": 0, "maximum": 1})
    ws.data_validation(5, 3, 4 + NPLAT, 3, {"validate": "decimal", "criteria": ">=", "value": 0})
    b.define_name("lst_Plat", f"={b.sref('ecom')}!$A$6:$A${5 + NPLAT}")
    f"$A$6:$A${5 + NPLAT}"
    r0 = 5 + NPLAT + 1
    ws.merge_range(r0, 0, r0, 5, b.L("2. Produktannahmen je Bestellung", "2. Product assumptions per order"), b.F["sec"])
    fields = [("price", b.L("Verkaufspreis netto", "Net sales price"), money_in, None), ("cogs", b.L("Wareneinsatz je Bestellung", "Cost of goods per order"), money_in, None),
              ("ship", b.L("Versand/Fulfillment je Bestellung", "Shipping/fulfilment per order"), money_in, None),
              ("disc", b.L("Rabatt %", "Discount %"), pct_in, None), ("ret", b.L("Rückgabequote %", "Return rate %"), pct_in, None),
              ("cac", b.L("Werbekosten je Bestellung (CAC)", "Advertising cost per order (CAC)"), money_in, None)]
    base = r0 + 1
    for i, (k, lab, fm, _) in enumerate(fields):
        r = base + i
        ws.write(r, 0, lab, b.F["lab"])
        v = U(b, "ec_" + k)
        (ws.write_blank(r, 1, None, fm) if v is None else ws.write_number(r, 1, v, fm))
    ws.data_validation(base + 3, 1, base + 4, 1, {"validate": "decimal", "criteria": "between", "minimum": 0, "maximum": 1})
    ws.data_validation(base, 1, base + 2, 1, {"validate": "decimal", "criteria": ">=", "value": 0})
    ws.data_validation(base + 5, 1, base + 5, 1, {"validate": "decimal", "criteria": ">=", "value": 0})
    P, CG, SH, DI, RT, CAC = (f"$B${base + 1 + i}" for i in range(6))
    r1 = base + len(fields) + 1
    ws.merge_range(r1, 0, r1, 8, b.L("3. Ergebnis je Plattform (Preis nach Rabatt; Rückgaben als erwarteter Erlösausfall)", "3. Result per platform (price after discount; returns as expected revenue loss)"), b.F["sec"])
    hs = [b.L("Plattform", "Platform"), b.L("Gebühren je Bestellung", "Fees per order"), b.L("Gewinn je Bestellung vor Werbung", "Profit per order before ads"),
          b.L("Gewinn je Bestellung nach Werbung", "Profit per order after ads"), b.L("Marge nach Werbung", "Margin after ads"),
          b.L("Break-even-Werbekosten je Bestellung", "Break-even ad spend per order"), b.L("Break-even-ROAS", "Break-even ROAS"), b.L("Aktueller ROAS", "Current ROAS")]
    ws.set_row(r1 + 1, 44)
    for j, h in enumerate(hs):
        ws.write(r1 + 1, j, h, b.F["th"])
    pn = f"{P}*(1-N({DI}))"        # net price after discount
    exp_rev = f"{pn}*(1-N({RT}))"   # expected revenue after returns
    for i in range(NPLAT):
        r = r1 + 2 + i
        xl = r + 1
        src = 6 + i
        feer = f"(N($B${src})+N($C${src})+N($E${src}))"
        b.wf(ws, f"A{xl}", f'=IF($A${src}="","",$A${src})', txt)
        b.wf(ws, f"B{xl}", f'=IF(A{xl}="","",{exp_rev}*{feer}+N($D${src}))', money, reg=f"ec{i}_fees")
        b.wf(ws, f"C{xl}", f'=IF(A{xl}="","",{exp_rev}-B{xl}-N({CG})-N({SH}))', money, reg=f"ec{i}_profit")
        b.wf(ws, f"D{xl}", f'=IF(A{xl}="","",C{xl}-N({CAC}))', money, reg=f"ec{i}_profit_ads")
        b.wf(ws, f"E{xl}", f'=IF(A{xl}="","",IF({exp_rev}<=0,"{nd}",D{xl}/({exp_rev})))', pct, reg=f"ec{i}_margin")
        b.wf(ws, f"F{xl}", f'=IF(A{xl}="","",MAX(C{xl},0))', money, reg=f"ec{i}_bead")
        b.wf(ws, f"G{xl}", f'=IF(A{xl}="","",IF(C{xl}<=0,"{nd}",({exp_rev})/C{xl}))', num, reg=f"ec{i}_beroas")
        b.wf(ws, f"H{xl}", f'=IF(A{xl}="","",IF(N({CAC})<=0,"{nd}",({exp_rev})/{CAC}))', num, reg=f"ec{i}_roas")
    b.money_cf(ws, r1 + 2, 1, r1 + 1 + NPLAT, 5)
    ws.merge_range(r1 + 2 + NPLAT, 0, r1 + 4 + NPLAT, 7, b.L(
        "Break-even-ROAS = erwarteter Erlös ÷ Gewinn vor Werbung: Ab diesem Erlös-pro-Werbeeuro-Verhältnis deckt die Werbung gerade ihre Kosten. CAC = Werbekosten je gewonnener Bestellung. Alle Werte hängen von Ihren Annahmen ab.",
        "Break-even ROAS = expected revenue ÷ profit before ads: at this revenue-per-ad-dollar ratio advertising just covers its cost. CAC = advertising cost per acquired order. All values depend on your assumptions."), b.F["help"])
    b.page(ws, landscape=True)
    b.protect(ws)
