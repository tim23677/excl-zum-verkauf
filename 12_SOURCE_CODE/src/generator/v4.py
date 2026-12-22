"""V4 modules for Basic and above: fixed costs, recurring items, budget plan (Basic), savings and company goals.

Rules: native tables, no macros, no volatile functions, no TEXT() date codes (locale safe), every output registered in b.out
so that tests can compare it with the independent reference (reference_v4.py).
"""
import config as C
import fw
from core import expenses, msg, revenue
from fw import HDR, Col, Table

# interval name (de, en) -> months
from v4_labels import INTERVALS, TYPES


def V(b, key, default=None):
    v = b.ds.get("v4", {}).get(key)
    return default if v is None else v


def iv_names(b):
    return [x[0] if b.lang == "de" else x[1] for x in INTERVALS]


def type_names(b):
    return [x[0] if b.lang == "de" else x[1] for x in TYPES]


def iv_months(b, expr):
    """months per interval for an interval label expression (0 when unknown)."""
    names = ",".join(f'"{n}"' for n in iv_names(b))
    return f'IFERROR(INDEX({{1,3,6,12}},MATCH({expr},{{{names}}},0)),0)'


def lst_dv(items, warn=False):
    return {"validate": "list", "source": list(items), "ignore_blank": True, "error_type": "warning" if warn else "stop",
            "error_message": "Bitte einen Wert aus der Liste wählen / please choose from the list."}


def reg_rows(b, T, prefix, keys, n):
    """Register calculated cells of the first n data rows so that tests can compare them one by one."""
    sheet = b.sname(T.sheet)
    for i in range(n):
        for k in keys:
            b.out[f"{prefix}_{k}{i}"] = (sheet, T.a1(k, i))


def kpi_line(b, ws, row, label, formula, fmt, reg, lab_fmt=None, col=0):
    ws.write(row, col, label, lab_fmt or b.F["lab"])
    cell = f"{fw.xl_col_to_name(col + 1)}{row + 1}"
    b.wf(ws, cell, formula, fmt, reg=reg)
    return cell


def add_nav_name(b, key, de, en):
    b.v4_nav.append((key, de, en))


# =============================================================== schema
def extend_schema(b):
    TT, L = b.TT, b.L
    dvd = b.dv_date()
    ivn, tyn = iv_names(b), type_names(b)
    yes, no = b.t("yes"), b.t("no")
    nd = L("n. d.", "n/a")

    # ---------------- fixed costs
    def fix_chk(T):
        r = T.r
        blank = f'AND({r("name")}="",{r("net")}="")'
        parts = [
            msg(b, f'{r("name")}=""', "q_noname"),
            msg(b, f'NOT(ISNUMBER({r("net")}))', "q_nonet"),
            f'IF({r("mi")}=0,"{L("Intervall fehlt/ungültig", "Interval missing/invalid")}; ","")',
            f'IF(NOT(ISNUMBER({r("start")})),"{L("Beginn fehlt", "Start missing")}; ","")',
            f'IF(AND(ISNUMBER({r("start")}),ISNUMBER({r("end")}),{r("end")}<{r("start")}),"{L("Ende vor Beginn", "End before start")}; ","")',
            f'IF(AND({r("cat")}<>"",COUNTIF(lst_CatExp,{r("cat")})=0),"{b.t("q_unkcat")}; ","")',
        ]
        return f'=IF({blank},"",{"&".join(parts)})'

    TT["tblFix"] = Table(b, "tblFix", "fix", [
        Col("id", "ID", "ID", "id", 9),
        Col("name", "Fixkosten", "Fixed cost", "text", 28),
        Col("cat", "Kategorie", "Category", "text", 22, dv=lambda bb, T: bb.dv_list("lst_CatExp")),
        Col("net", "Betrag netto je Intervall", "Net amount per interval", "money", 16, dv=lambda bb, T: bb.dv_dec(0, 1e9)),
        Col("rate", "Steuersatz", "Tax rate", "pct", 9, dv=lambda bb, T: bb.dv_rate()),
        Col("iv", "Intervall", "Interval", "text", 15, dv=lambda bb, T: lst_dv(ivn)),
        Col("start", "Beginn", "Start", "date", 12, dv=dvd),
        Col("end", "Ende (optional)", "End (optional)", "date", 13, dv={**dvd, "ignore_blank": True}),
        Col("mi", "Monate je Intervall", "Months per interval", "c_int", 10, f=lambda T: "=" + iv_months(b, T.r("iv"))),
        Col("act", "Aktiv am Stichtag", "Active at as-of", "c_text", 11,
            f=lambda T: (f'=IF({T.r("name")}="","",IF(AND(ISNUMBER({T.r("start")}),{T.r("start")}<=BC_AsOf,OR(NOT(ISNUMBER({T.r("end")})),{T.r("end")}>=BC_AsOf)),"{yes}","{no}"))')),
        Col("mon", "Monatsäquivalent netto", "Monthly equivalent net", "c_money", 15,
            f=lambda T: f'=IF(AND({T.r("act")}="{yes}",{T.r("mi")}>0),N({T.r("net")})/{T.r("mi")},0)'),
        Col("yr", "Jahresäquivalent netto", "Annual equivalent net", "c_money", 15, f=lambda T: f'={T.r("mon")}*12'),
        Col("monb", "Monatsäquivalent brutto", "Monthly equivalent gross", "c_money", 15, f=lambda T: f'={T.r("mon")}*(1+N({T.r("rate")}))'),
        Col("chk", "Prüfung", "Check", "c_text", 34, f=fix_chk),
    ])

    # ---------------- recurring items
    def rec_chk(T):
        r = T.r
        blank = f'AND({r("name")}="",{r("net")}="")'
        parts = [
            msg(b, f'{r("name")}=""', "q_noname"),
            f'IF(AND({r("typ")}<>"{tyn[0]}",{r("typ")}<>"{tyn[1]}"),"{L("Typ ungültig", "Type invalid")}; ","")',
            msg(b, f'NOT(ISNUMBER({r("net")}))', "q_nonet"),
            f'IF({r("mi")}=0,"{L("Intervall fehlt/ungültig", "Interval missing/invalid")}; ","")',
            f'IF(NOT(ISNUMBER({r("first")})),"{L("Erste Fälligkeit fehlt", "First due date missing")}; ","")',
            f'IF(AND(ISNUMBER({r("first")}),ISNUMBER({r("last")}),{r("last")}<{r("first")}),"{L("Ende vor Beginn", "End before start")}; ","")',
            f'IF(NOT(ISNUMBER({r("rate")})),"{b.t("q_norate")}; ","")',
        ]
        return f'=IF({blank},"",{"&".join(parts)})'

    def nxt(T):
        r = T.r
        f0, A, k = r("first"), "BC_AsOf", r("k")
        return (f'=IF(OR(NOT(ISNUMBER({f0})),{r("mi")}=0),"",IF(IF({f0}>={A},{f0},IF(EDATE({f0},{k}*{r("mi")})>={A},EDATE({f0},{k}*{r("mi")}),EDATE({f0},({k}+1)*{r("mi")})))'
                f'>IF(ISNUMBER({r("last")}),{r("last")},DATE(2999,12,31)),"{L("beendet", "ended")}",'
                f'IF({f0}>={A},{f0},IF(EDATE({f0},{k}*{r("mi")})>={A},EDATE({f0},{k}*{r("mi")}),EDATE({f0},({k}+1)*{r("mi")})))))')

    TT["tblRecur"] = Table(b, "tblRecur", "rcur", [
        Col("id", "ID", "ID", "id", 9),
        Col("name", "Bezeichnung", "Description", "text", 28),
        Col("typ", "Typ", "Type", "text", 11, dv=lambda bb, T: lst_dv(tyn)),
        Col("cat", "Kategorie", "Category", "text", 22),
        Col("net", "Betrag netto", "Net amount", "money", 13, dv=lambda bb, T: bb.dv_dec(0, 1e9)),
        Col("rate", "Steuersatz", "Tax rate", "pct", 9, dv=lambda bb, T: bb.dv_rate()),
        Col("iv", "Intervall", "Interval", "text", 15, dv=lambda bb, T: lst_dv(ivn)),
        Col("first", "Erste Fälligkeit", "First due date", "date", 13, dv=dvd),
        Col("last", "Letzte Fälligkeit (optional)", "Last due date (optional)", "date", 15, dv={**dvd, "ignore_blank": True}),
        Col("mi", "Monate je Intervall", "Months per interval", "c_int", 10, f=lambda T: "=" + iv_months(b, T.r("iv"))),
        Col("k", "Perioden seit Beginn (Hilfsspalte)", "Periods since start (helper)", "c_int", 12,
            f=lambda T: (f'=IF(OR(NOT(ISNUMBER({T.r("first")})),{T.r("mi")}=0,{T.r("first")}>=BC_AsOf),0,'
                         f'ROUNDUP(((YEAR(BC_AsOf)-YEAR({T.r("first")}))*12+MONTH(BC_AsOf)-MONTH({T.r("first")}))/{T.r("mi")},0))')),
        Col("next", "Nächste Fälligkeit ab Stichtag", "Next due date from as-of", "c_date", 15, f=nxt),
        Col("mon", "Monatsäquivalent netto (+Einnahme/−Ausgabe)", "Monthly equivalent net (+income/−expense)", "c_money", 18,
            f=lambda T: (f'=IF(OR({T.r("mi")}=0,NOT(ISNUMBER({T.r("net")}))),0,IF({T.r("typ")}="{tyn[0]}",1,IF({T.r("typ")}="{tyn[1]}",-1,0))*{T.r("net")}/{T.r("mi")})')),
        Col("due30", "Fällig in 30 Tagen", "Due within 30 days", "c_text", 11,
            f=lambda T: f'=IF(ISNUMBER({T.r("next")}),IF({T.r("next")}<=BC_AsOf+30,"{yes}","{no}"),"")'),
        Col("chk", "Prüfung", "Check", "c_text", 34, f=rec_chk),
    ], top=21)

    # ---------------- budget plan (Basic only) and goals
    if b.tier in ("basic",):
        def bb_chk(T):
            r = T.r
            blank = f'AND({r("cat")}="",{r("plan")}="")'
            parts = [
                msg(b, f'{r("cat")}=""', "q_nocat"),
                f'IF(AND({r("typ")}<>"{tyn[0]}",{r("typ")}<>"{tyn[1]}"),"{L("Typ ungültig", "Type invalid")}; ","")',
                msg(b, f'NOT(ISNUMBER({r("plan")}))', "q_nonet"),
                msg(b, f'AND(ISNUMBER({r("plan")}),{r("plan")}<0)', "q_negplan"),
                msg(b, f'AND({r("cat")}<>"",COUNTIFS({T.c("cat")},{r("cat")},{T.c("typ")},{r("typ")})>1)', "q_dupcat"),
            ]
            return f'=IF({blank},"",{"&".join(parts)})'

        inc, exp = TT["tblInc"], TT["tblExp"]
        TT["tblBBud"] = Table(b, "tblBBud", "bbud", [
            Col("typ", "Typ", "Type", "text", 11, dv=lambda bb, T: lst_dv(tyn)),
            Col("cat", "Kategorie", "Category", "text", 26),
            Col("plan", "Jahresplan netto", "Annual plan net", "money", 16, dv=lambda bb, T: bb.dv_dec(0, 1e12)),
            Col("pytd", "Plan bis Stichtag (anteilig)", "Plan to as-of (pro rata)", "c_money", 17, f=lambda T: f'=N({T.r("plan")})*BC_Months/12'),
            Col("act", "Ist bis Stichtag netto", "Actual to as-of net", "c_money", 16,
                f=lambda T: (f'=IF({T.r("typ")}="{tyn[0]}",SUMIFS({inc.c("net")},{inc.c("cat")},{T.r("cat")},{inc.c("date")},">="&BC_FYStart,{inc.c("date")},"<="&BC_YTD),'
                             f'IF({T.r("typ")}="{tyn[1]}",SUMIFS({exp.c("net")},{exp.c("cat")},{T.r("cat")},{exp.c("date")},">="&BC_FYStart,{exp.c("date")},"<="&BC_YTD),0))')),
            Col("var", "Abweichung (Ist − Plan)", "Variance (actual − plan)", "c_money", 16, f=lambda T: f'={T.r("act")}-{T.r("pytd")}'),
            Col("use", "Auslastung des Plans", "Plan utilisation", "c_pct", 11,
                f=lambda T: f'=IF(N({T.r("pytd")})=0,"{nd}",{T.r("act")}/{T.r("pytd")})'),
            Col("st", "Status", "Status", "c_text", 16,
                f=lambda T: (f'=IF({T.r("cat")}="","",IF({T.r("typ")}="{tyn[1]}",IF({T.r("var")}>0.005,"{b.t("b_over")}","{b.t("b_ok")}"),'
                             f'IF({T.r("var")}<-0.005,"{L("Unter Plan", "Below plan")}","{L("Plan erreicht", "On plan")}")))')),
            Col("chk", "Prüfung", "Check", "c_text", 32, f=bb_chk),
        ], top=8)

    def goal_chk(T):
        r = T.r
        blank = f'AND({r("name")}="",{r("target")}="")'
        parts = [
            msg(b, f'{r("name")}=""', "q_noname"),
            msg(b, f'OR(NOT(ISNUMBER({r("target")})),N({r("target")})<=0)', "q_amount0"),
            msg(b, f'OR(N({r("saved")})<0,N({r("monthly")})<0)', "q_negval"),
        ]
        return f'=IF({blank},"",{"&".join(parts)})'

    goal_types = [L("Sparziel", "Savings goal"), L("Unternehmensziel", "Company goal")]
    TT["tblSGoal"] = Table(b, "tblSGoal", "sgoal", [
        Col("name", "Ziel", "Goal", "text", 30),
        Col("typ", "Art", "Kind", "text", 17, dv=lambda bb, T: lst_dv(goal_types)),
        Col("target", "Zielbetrag", "Target amount", "money", 15, dv=lambda bb, T: bb.dv_dec(0, 1e12)),
        Col("saved", "Bisher erreicht/gespart", "Achieved/saved so far", "money", 16, dv=lambda bb, T: bb.dv_dec(0, 1e12)),
        Col("monthly", "Geplanter Beitrag je Monat", "Planned contribution per month", "money", 16, dv=lambda bb, T: bb.dv_dec(0, 1e12)),
        Col("td", "Zieldatum (optional)", "Target date (optional)", "date", 14, dv={**dvd, "ignore_blank": True}),
        Col("miss", "Fehlbetrag", "Shortfall", "c_money", 14, f=lambda T: f'=IF({T.r("name")}="",0,MAX(N({T.r("target")})-N({T.r("saved")}),0))'),
        Col("prog", "Fortschritt", "Progress", "c_pct", 10,
            f=lambda T: f'=IF(N({T.r("target")})<=0,"{nd}",MIN(N({T.r("saved")})/{T.r("target")},1))'),
        Col("mneed", "Monate bis Ziel (bei geplantem Beitrag)", "Months to goal (at planned contribution)", "c_text", 16,
            f=lambda T: f'=IF({T.r("name")}="","",IF({T.r("miss")}=0,0,IF(N({T.r("monthly")})>0,ROUNDUP({T.r("miss")}/{T.r("monthly")},0),"{nd}")))'),
        Col("eta", "Voraussichtlich erreicht am", "Expected to be reached on", "c_date", 15,
            f=lambda T: f'=IF(ISNUMBER({T.r("mneed")}),EDATE(BC_AsOf,{T.r("mneed")}),"")'),
        Col("req", "Nötiger Beitrag je Monat bis Zieldatum", "Required contribution per month to target date", "c_money", 18,
            f=lambda T: (f'=IF(OR({T.r("name")}="",NOT(ISNUMBER({T.r("td")}))),"",IF({T.r("miss")}=0,0,'
                         f'{T.r("miss")}/MAX(1,(YEAR({T.r("td")})-YEAR(BC_AsOf))*12+MONTH({T.r("td")})-MONTH(BC_AsOf))))')),
        Col("st", "Status", "Status", "c_text", 16,
            f=lambda T: (f'=IF({T.r("name")}="","",IF({T.r("miss")}=0,"{L("Erreicht", "Reached")}",IF(NOT(ISNUMBER({T.r("eta")})),"{L("Kein Beitrag", "No contribution")}",'
                         f'IF(AND(ISNUMBER({T.r("td")}),{T.r("eta")}>{T.r("td")}),"{L("Verzug", "Behind")}","{L("Im Plan", "On track")}"))))')),
        Col("chk", "Prüfung", "Check", "c_text", 26, f=goal_chk),
    ], top=8)


# =============================================================== builders
def sheet_head(b, key, color, title_de, title_en, sub_de, sub_en, ncols, nav=("start", "dash")):
    ws = b.add_sheet(key, color)
    b.banner(ws, ncols, b.L(title_de, title_en), b.L(sub_de, sub_en))
    b.nav(ws, 2, list(nav))
    return ws


def build_fix(b):
    T = b.TT["tblFix"]
    ws = sheet_head(b, "fix", C.EMERALD, "Fixkostenverwaltung", "Fixed Cost Management",
                    "Regelmäßige Kosten je Intervall erfassen. Die Tabelle rechnet Monats- und Jahresäquivalente (netto) für aktive Posten zum Stichtag.",
                    "Record regular costs per interval. The table converts active items to monthly and annual equivalents (net) at the as-of date.",
                    len(T.cols))
    money = b.f(bold=True, font_size=12, font_color=C.NAVY, bg_color=C.LIGHT, num_format=fw.MONEY, border=1, border_color=C.MID)
    lab = b.F["lab"]
    ws.write(3, 0, b.L("Fixkosten je Monat (netto)", "Fixed costs per month (net)"), lab)
    ws.merge_range(3, 0, 3, 2, b.L("Fixkosten je Monat (netto), aktive Posten", "Fixed costs per month (net), active items"), lab)
    b.wf(ws, "D4", f"=SUM({T.c('mon')})", money, reg="fix_month")
    ws.write(3, 5, b.L("je Jahr", "per year"), lab)
    b.wf(ws, "G4", f"=SUM({T.c('yr')})", money, reg="fix_year")
    ws.write(3, 8, b.L("je Monat brutto", "per month gross"), lab)
    b.wf(ws, "K4", f"=SUM({T.c('monb')})", money, reg="fix_month_gross")
    first, last = b.table(ws, T, V(b, "fix", []), min_rows=3)
    reg_rows(b, T, "fix", ("mon", "yr", "monb"), len(V(b, "fix", [])))
    ws.freeze_panes(HDR + 1, 2)
    chk = T.letter("chk")
    ws.conditional_format(first, 0, last, len(T.cols) - 1, {"type": "formula", "criteria": f'=LEN(${chk}{first + 1})>0', "format": b.F["red"]})
    b.page(ws, landscape=True, repeat=(HDR, HDR))


def build_recur(b):
    T = b.TT["tblRecur"]
    ws = sheet_head(b, "rcur", C.EMERALD, "Wiederkehrende Einnahmen und Ausgaben", "Recurring Income and Expenses",
                    "Vorlagen für regelmäßige Buchungen und 12-Monats-Vorschau. Es wird nichts automatisch gebucht – Buchungen bitte selbst auf den Blättern Einnahmen/Ausgaben erfassen.",
                    "Templates for regular entries and a 12-month preview. Nothing is posted automatically – record entries yourself on the Income/Expenses sheets.",
                    len(T.cols))
    F = b.F
    money = b.f(border=1, border_color=C.MID, num_format=fw.MONEY, bg_color=C.LIGHT)
    mfmt = b.f(border=1, border_color=C.MID, num_format="mmm yyyy" if b.lang == "en" else "mm.yyyy", bg_color=C.LIGHT, align="center")
    th = F["th"]
    tyn = type_names(b)
    ws.merge_range(3, 0, 3, 7, b.L("12-Monats-Vorschau ab Monat des Stichtags (Summe der fälligen Posten)", "12-month preview from the as-of month (sum of due items)"), F["sec"])
    hdr = [b.L("Monat", "Month"), b.L("Einnahmen netto", "Income net"), b.L("Ausgaben netto", "Expenses net"), b.L("Saldo netto", "Balance net"),
           b.L("Einnahmen brutto", "Income gross"), b.L("Ausgaben brutto", "Expenses gross"), b.L("Saldo brutto", "Balance gross")]
    ws.set_row(4, 30)
    for j, h in enumerate(hdr):
        ws.write(4, j, h, th)
    typ, net, rate, first_, last_, mi = (T.c(k) for k in ("typ", "net", "rate", "first", "last", "mi"))
    for i in range(12):
        r = 5 + i
        xl = r + 1
        b.wf(ws, f"A{xl}", f"=DATE(YEAR(BC_AsOf),MONTH(BC_AsOf)+{i},1)", mfmt, reg=f"rcur_m{i}")

        def occ(kind, gross):
            D = f"$A{xl}"
            diff = f"((YEAR({D})-YEAR({first_}))*12+MONTH({D})-MONTH({first_}))"
            eom = f"DAY(EOMONTH({D},0))"
            dmin = f"((DAY({first_})+{eom}-ABS(DAY({first_})-{eom}))/2)"
            lastok = (f"((({last_}=\"\")+(YEAR({last_})*12+MONTH({last_})>YEAR({D})*12+MONTH({D}))"
                      f"+((YEAR({last_})*12+MONTH({last_})=YEAR({D})*12+MONTH({D}))*({dmin}<=DAY({last_}))))>0)")
            amount = f"{net}*(1+{rate})" if gross else net
            return (f"=SUMPRODUCT(({typ}=\"{kind}\")*ISNUMBER({first_})*({mi}>0)*({diff}>=0)*(MOD({diff},{mi}+({mi}=0))=0)*{lastok}*{amount})")

        b.wf(ws, f"B{xl}", occ(tyn[0], False), money, reg=f"rcur_in{i}")
        b.wf(ws, f"C{xl}", occ(tyn[1], False), money, reg=f"rcur_out{i}")
        b.wf(ws, f"D{xl}", f"=B{xl}-C{xl}", money, reg=f"rcur_bal{i}")
        b.wf(ws, f"E{xl}", occ(tyn[0], True), money, reg=f"rcur_ing{i}")
        b.wf(ws, f"F{xl}", occ(tyn[1], True), money, reg=f"rcur_outg{i}")
        b.wf(ws, f"G{xl}", f"=E{xl}-F{xl}", money, reg=f"rcur_balg{i}")
    b.money_cf(ws, 5, 1, 16, 6)
    ws.merge_range(18, 0, 19, 7, b.L("Monatsäquivalent: Betrag ÷ Monate je Intervall. Nächste Fälligkeit: erster Termin ab Stichtag (Monatsende wird bei kürzeren Monaten angepasst, z. B. 31.01. → 28.02.).",
                                     "Monthly equivalent: amount ÷ months per interval. Next due date: first date on or after the as-of date (month-end adjusted for shorter months, e.g. Jan 31 → Feb 28)."), F["help"])
    first, last = b.table(ws, T, V(b, "recur", []), min_rows=3)
    reg_rows(b, T, "rcur", ("next", "mon"), len(V(b, "recur", [])))
    chk = T.letter("chk")
    ws.conditional_format(first, 0, last, len(T.cols) - 1, {"type": "formula", "criteria": f'=LEN(${chk}{first + 1})>0', "format": b.F["red"]})
    b.page(ws, landscape=True)


def build_bbud(b):
    T = b.TT["tblBBud"]
    ws = sheet_head(b, "bbud", C.NAVY2, "Budgetplanung", "Budget Plan",
                    "Jahresplan je Kategorie (netto). Der Plan bis zum Stichtag wird anteilig nach Monaten berechnet; Ist-Werte stammen aus Einnahmen/Ausgaben.",
                    "Annual plan per category (net). The plan to the as-of date is pro rata by months; actuals come from Income/Expenses.", len(T.cols))
    money = b.f(bold=True, font_size=12, font_color=C.NAVY, bg_color=C.LIGHT, num_format=fw.MONEY, border=1, border_color=C.MID)
    lab = b.F["lab"]
    tyn = type_names(b)
    ws.merge_range(3, 0, 3, 1, b.L("Ausgaben: Plan bis Stichtag", "Expenses: plan to as-of"), lab)
    b.wf(ws, "C4", f'=SUMIFS({T.c("pytd")},{T.c("typ")},"{tyn[1]}")', money, reg="bbud_plan_exp")
    ws.merge_range(4, 0, 4, 1, b.L("Ausgaben: Ist bis Stichtag", "Expenses: actual to as-of"), lab)
    b.wf(ws, "C5", f'=SUMIFS({T.c("act")},{T.c("typ")},"{tyn[1]}")', money, reg="bbud_act_exp")
    ws.merge_range(5, 0, 5, 1, b.L("Einnahmen: Plan bis Stichtag", "Income: plan to as-of"), lab)
    b.wf(ws, "C6", f'=SUMIFS({T.c("pytd")},{T.c("typ")},"{tyn[0]}")', money, reg="bbud_plan_inc")
    ws.merge_range(6, 0, 6, 1, b.L("Einnahmen: Ist bis Stichtag", "Income: actual to as-of"), lab)
    b.wf(ws, "C7", f'=SUMIFS({T.c("act")},{T.c("typ")},"{tyn[0]}")', money, reg="bbud_act_inc")
    first, last = b.table(ws, T, V(b, "bbud", []), min_rows=3)
    reg_rows(b, T, "bbud", ("pytd", "act", "var"), len(V(b, "bbud", [])))
    chk = T.letter("chk")
    ws.conditional_format(first, 0, last, len(T.cols) - 1, {"type": "formula", "criteria": f'=LEN(${chk}{first + 1})>0', "format": b.F["red"]})
    ws.freeze_panes(HDR + 4, 2)
    b.page(ws, landscape=True)


def build_sgoal(b):
    T = b.TT["tblSGoal"]
    ws = sheet_head(b, "sgoal", C.NAVY2, "Spar- und Unternehmensziele", "Savings and Company Goals",
                    "Zielbetrag, bisher Erreichtes und geplanter Monatsbeitrag eintragen. Die Tabelle zeigt Fehlbetrag, Zeitpunkt der Zielerreichung und nötigen Beitrag.",
                    "Enter target, amount achieved so far and planned monthly contribution. The table shows shortfall, expected date and required contribution.", len(T.cols))
    money = b.f(bold=True, font_size=12, font_color=C.NAVY, bg_color=C.LIGHT, num_format=fw.MONEY, border=1, border_color=C.MID)
    pct = b.f(bold=True, font_size=12, font_color=C.NAVY, bg_color=C.LIGHT, num_format="0.0%", border=1, border_color=C.MID)
    lab = b.F["lab"]
    ws.merge_range(3, 0, 3, 1, b.L("Summe Zielbeträge / Fehlbetrag", "Total targets / shortfall"), lab)
    b.wf(ws, "C4", f"=SUM({T.c('target')})", money, reg="sgoal_target")
    b.wf(ws, "D4", f"=SUM({T.c('miss')})", money, reg="sgoal_miss")
    ws.merge_range(4, 0, 4, 1, b.L("Gesamtfortschritt (erreicht ÷ Ziel, je Ziel max. 100 %)", "Overall progress (achieved ÷ target, each goal max 100%)"), lab)
    b.wf(ws, "C5", f'=IF(SUM({T.c("target")})<=0,"{b.L("n. d.", "n/a")}",(SUM({T.c("target")})-SUM({T.c("miss")}))/SUM({T.c("target")}))', pct, reg="sgoal_prog")
    first, last = b.table(ws, T, V(b, "sgoal", []), min_rows=3)
    reg_rows(b, T, "sgoal", ("miss", "mneed", "eta", "req"), len(V(b, "sgoal", [])))
    chk = T.letter("chk")
    ws.conditional_format(first, 0, last, len(T.cols) - 1, {"type": "formula", "criteria": f'=LEN(${chk}{first + 1})>0', "format": b.F["red"]})
    ws.conditional_format(first, T.left + [c.key for c in T.cols].index("st"), last, T.left + [c.key for c in T.cols].index("st"),
                          {"type": "text", "criteria": "containing", "value": b.L("Verzug", "Behind"), "format": b.F["red"]})
    ws.freeze_panes(HDR + 1, 1)
    b.page(ws, landscape=True)


def build_yc_basic(b):
    """Year comparison for Basic (revenue/expenses/surplus only; cash lines need invoices and payments = Professional)."""
    ws = b.add_sheet("yc", C.NAVY2)
    b.banner(ws, 8, b.L("Jahresvergleich", "Year Comparison"),
             b.L("Berichtsjahr gegen Vorjahr, jeweils volles Jahr (netto, ohne Rechnungsverwaltung).", "Reporting year against prior year, each full year (net, no invoice management)."))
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
    ]
    for i, (lab, fn, reg) in enumerate(items):
        r = 5 + i
        xl = r + 1
        ws.write(r, 0, lab, txt)
        b.wf(ws, f"B{xl}", "=" + fn("BC_PYStart", "BC_PYEnd"), money, reg=reg + "_py")
        b.wf(ws, f"C{xl}", "=" + fn("BC_FYStart", "BC_FYEnd"), money, reg=reg + "_fy")
        b.wf(ws, f"D{xl}", f"=C{xl}-B{xl}", money)
        b.wf(ws, f"E{xl}", f'=IF(B{xl}=0,"{b.L("nicht definiert", "not defined")}",D{xl}/ABS(B{xl}))', pct, reg=reg + "_chg")
    b.money_cf(ws, 5, 1, 7, 3)
    ws.write(9, 0, b.L("Monatlicher Umsatz netto", "Monthly revenue net"), F["lab"])
    for j, h in enumerate([b.L("Monat", "Month"), b.L("Vorjahr", "Prior year"), b.L("Berichtsjahr", "Reporting year")]):
        ws.write(10, j, h, F["th"])
    for m in range(1, 13):
        r = 10 + m
        xl = r + 1
        b.wf(ws, f"A{xl}", "=" + b.month_name(m), txt)
        b.wf(ws, f"B{xl}", f'={revenue(b, f"EDATE(BC_FYStart,{m - 13})", f"(EDATE(BC_FYStart,{m - 12})-1)")}', money)
        b.wf(ws, f"C{xl}", f'={revenue(b, f"EDATE(BC_FYStart,{m - 1})", f"(EDATE(BC_FYStart,{m})-1)")}', money)
    b.money_cf(ws, 11, 1, 22, 2)
    sn = b.sref("yc")
    b.wf(ws, "H4", f'="{b.L("Monatsumsatz netto: Vorjahr vs. Berichtsjahr", "Monthly net revenue: prior vs reporting year")} ("&BC_Cur&")"', b.f(font_size=8, font_color="#FFFFFF"))
    ch = b.wb.add_chart({"type": "column"})
    ch.add_series({"name": b.L("Vorjahr", "Prior year"), "categories": f"={sn}!$A$12:$A$23", "values": f"={sn}!$B$12:$B$23", "fill": {"color": C.MID}, "gap": 60})
    ch.add_series({"name": b.L("Berichtsjahr", "Reporting year"), "categories": f"={sn}!$A$12:$A$23", "values": f"={sn}!$C$12:$C$23", "fill": {"color": C.EMERALD}})
    b.style_chart(ch, f"={sn}!$H$4", 560, 300)
    ch.set_y_axis({"num_format": "#,##0", "major_gridlines": {"visible": True, "line": {"color": C.MID}}})
    ws.insert_chart(10, 4, ch, {"x_offset": 10})
    b.page(ws, landscape=True)
    b.protect(ws)


def build(b):
    if b.tier == "basic":
        build_yc_basic(b)
    build_fix(b)
    build_recur(b)
    if b.tier == "basic":
        build_bbud(b)
    build_sgoal(b)
