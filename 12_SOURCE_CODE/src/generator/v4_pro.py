"""V4 Professional modules: bank CSV import (macro-free), category rules, dunning overview, tax reserve, month-end close, quote template.

Design rules: native tables, no macros, no external connections, no volatile functions (no INDIRECT/OFFSET/TODAY inside the tables),
locale-safe parsing (digits are converted with VALUE() only after the text was reduced to digits), nothing is booked or sent automatically.
Every output is registered in b.out so that tests can compare it with the independent reference in reference_v4.py.
"""
import datetime as dt

import v4_labels as VL
from v4 import V, lst_dv, reg_rows, sheet_head

import config as C
import fw
from core import crit, expenses, revenue
from fw import HDR, Col, Table

BIG = 100000
DATE_FORMATS = ["DD.MM.YYYY", "YYYY-MM-DD", "MM/DD/YYYY"]
DEC_CHARS = [",", "."]
LEVELS = 3
NSLOTS = 25
QLINES = 10
RULE_BOTH = ("Beide", "Both")


def ty(b):
    return VL.ty(b.lang)


def digits_only(x):
    """TRUE when x consists of digits only (10 nested SUBSTITUTE, no array formula needed)."""
    s = x
    for d in "0123456789":
        s = f'SUBSTITUTE({s},"{d}","")'
    return f"LEN({s})=0"


def inj_flag(x):
    return f'IF(LEN({x})=0,0,IF(OR(ISNUMBER(FIND(LEFT({x},1),"=+-@")),CODE(LEFT({x},1))<32),1,0))'


# =============================================================== schema
def extend_schema(b):
    TT, L = b.TT, b.L
    tyn = ty(b)
    def R(k):
        return TT["tblRule"].c(k)
    both = L(*RULE_BOTH)
    st_err, st_chk, st_ok = L("Fehler", "Error"), L("Prüfen", "Review"), "OK"

    # ---------------- category rules
    def rule_chk(T):
        r = T.r
        blank = f'AND({r("kw")}="",{r("cat")}="")'
        wild = f'(ISNUMBER(FIND("?",{r("kw")}))+ISNUMBER(FIND("*",{r("kw")}))+ISNUMBER(FIND("~",{r("kw")})))'
        parts = [
            f'IF({r("kw")}="","{L("Suchbegriff fehlt", "Keyword missing")}; ","")',
            f'IF({wild}>0,"{L("Sonderzeichen ? * ~ nicht erlaubt", "Special characters ? * ~ not allowed")}; ","")',
            f'IF(AND({r("kw")}<>"",COUNTIFS({T.c("kw")},{r("kw")},{T.c("scope")},{r("scope")})>1),"{L("Suchbegriff doppelt (die obere Regel gewinnt)", "Keyword duplicated (the upper rule wins)")}; ","")',
            f'IF({r("cat")}="","{b.t("q_nocat")}; ",IF({r("scope")}="{tyn[0]}",IF(COUNTIF(lst_CatInc,{r("cat")})=0,"{b.t("q_unkcat")}; ",""),'
            f'IF({r("scope")}="{tyn[1]}",IF(COUNTIF(lst_CatExp,{r("cat")})=0,"{b.t("q_unkcat")}; ",""),'
            f'IF(OR(COUNTIF(lst_CatInc,{r("cat")})=0,COUNTIF(lst_CatExp,{r("cat")})=0),"{L("Kategorie fehlt in einer der Listen (Gilt für = Beide)", "Category missing in one of the lists (Applies to = Both)")}; ",""))))',
            f'IF(AND({r("rate")}<>"",OR(NOT(ISNUMBER({r("rate")})),N({r("rate")})<0,N({r("rate")})>BC_MaxRate)),"{b.t("q_badrate")}; ","")',
        ]
        return f'=IF({blank},"",{"&".join(parts)})'

    TT["tblRule"] = Table(b, "tblRule", "rules", [
        Col("kw", "Suchbegriff (im Text)", "Keyword (in text)", "text", 26),
        Col("scope", "Gilt für", "Applies to", "text", 14, dv=lambda bb, T: lst_dv([tyn[0], tyn[1], both])),
        Col("cat", "Kategorie", "Category", "text", 28),
        Col("rate", "Steuersatz (optional)", "Tax rate (optional)", "pct", 14, dv=lambda bb, T: {**bb.dv_rate(), "ignore_blank": True}),
        Col("note", "Notiz", "Note", "text", 30),
        Col("chk", "Prüfung", "Check", "c_text", 36, f=rule_chk),
    ], top=8)

    # ---------------- bank import
    def bank_status(T):
        r = T.r
        blank = f'AND({r("draw")}="",{r("araw")}="",{r("txt")}="",{r("pur")}="")'
        e = [
            f'IF({r("date")}="","{L("Datum ungültig", "Date invalid")}; ","")',
            f'IF({r("amt")}="","{L("Betrag ungültig", "Amount invalid")}; ",IF({r("amt")}=0,"{L("Betrag ist 0", "Amount is 0")}; ",""))',
        ]
        w = [
            f'IF(N({r("dup")})=1,"{L("Mögliches Duplikat (gleiches Datum, Betrag, Text)", "Possible duplicate (same date, amount, text)")}; ","")',
            f'IF(AND(ISNUMBER({r("amt")}),{r("amt")}<>0,{r("idx")}=""),"{L("Keine Regel – Kategorie manuell wählen", "No rule – choose the category manually")}; ","")',
            f'IF({r("inj")}=1,"{L("Text beginnt mit = + - @ (wird als Text behandelt)", "Text starts with = + - @ (treated as text)")}; ","")',
        ]
        return e, w, blank

    def f_emsg(T):
        e, w, blank = bank_status(T)
        return f'=IF({blank},"",{"&".join(e)})'

    def f_wmsg(T):
        e, w, blank = bank_status(T)
        return f'=IF({blank},"",{"&".join(w)})'

    def f_status(T):
        e, w, blank = bank_status(T)
        return f'=IF({blank},"",IF(LEN({T.r("emsg")})>0,"{st_err}",IF(LEN({T.r("wmsg")})>0,"{st_chk}","{st_ok}")))'

    fmt_iso, fmt_us = DATE_FORMATS[1], DATE_FORMATS[2]
    def hs(T, k):
        return f'{T.name}[[#Headers],[{T.h(k)}]]'

    def f_ds(T):
        return f'=IF(OR({T.r("draw")}="",ISNUMBER({T.r("draw")})),"",TRIM(SUBSTITUTE(SUBSTITUTE({T.r("draw")},_xlfn.UNICHAR(160)," "),"T"," ")))'

    def seg1(T):
        s = T.r("ds")
        return f'=IFERROR(VALUE(LEFT({s},FIND(BANK_Sep,{s})-1)),"")'

    def seg2(T):
        s = T.r("ds")
        return (f'=IFERROR(VALUE(MID({s},FIND(BANK_Sep,{s})+1,FIND(BANK_Sep,{s},FIND(BANK_Sep,{s})+1)-FIND(BANK_Sep,{s})-1)),"")')

    def rest(T):
        s = T.r("ds")
        return f'=IFERROR(MID({s},FIND(BANK_Sep,{s},FIND(BANK_Sep,{s})+1)+1,20),"")'

    def seg3(T):
        s = T.r("rest")
        return f'=IFERROR(VALUE(LEFT({s},IFERROR(FIND(" ",{s})-1,LEN({s})))),"")'

    def f_y(T):
        raw = f'IF(BANK_DateFmt="{fmt_iso}",{T.r("d1")},{T.r("d3")})'
        return f'=IF(ISNUMBER({raw}),IF({raw}<100,{raw}+2000,{raw}),"")'

    def f_m(T):
        return f'=IF(BANK_DateFmt="{fmt_us}",{T.r("d1")},{T.r("d2")})'

    def f_d(T):
        return f'=IF(BANK_DateFmt="{fmt_iso}",{T.r("d3")},IF(BANK_DateFmt="{fmt_us}",{T.r("d2")},{T.r("d1")}))'

    def f_date(T):
        r = T.r
        return (f'=IF({r("draw")}="","",IF(ISNUMBER({r("draw")}),INT({r("draw")}),IF(AND(ISNUMBER({r("y")}),ISNUMBER({r("m")}),ISNUMBER({r("d")})),'
                f'IF(AND({r("y")}>=1990,{r("y")}<=2100,{r("m")}>=1,{r("m")}<=12,{r("d")}>=1,{r("d")}<=31),'
                f'IF(DAY(DATE({r("y")},{r("m")},{r("d")}))={r("d")},DATE({r("y")},{r("m")},{r("d")}),""),""),"")))')

    def f_as(T):
        a = T.r("araw")
        x = a
        for ch in (" ", "_xlfn.UNICHAR(160)", "€", "EUR", "$"):
            lit = ch if ch.startswith("_xlfn") else f'"{ch}"'
            x = f'SUBSTITUTE({x},{lit},"")'
        return f'=IF(OR({a}="",ISNUMBER({a})),"",{x})'

    def f_neg(T):
        a, s = T.r("araw"), T.r("as")
        return f'=IF({a}="",0,IF(ISNUMBER({a}),IF({a}<0,1,0),IF(OR(LEFT({s},1)="-",RIGHT({s},1)="-"),1,0)))'

    def f_ac(T):
        s = T.r("as")
        base = f'SUBSTITUTE(SUBSTITUTE({s},"-",""),"+","")'
        return f'=IF({s}="","",IF(BANK_Dec=",",SUBSTITUTE({base},".",""),SUBSTITUTE({base},",","")))'

    def f_ip(T):
        a = T.r("ac")
        return f'=IF({a}="","",IF(ISNUMBER(FIND(BANK_Dec,{a})),LEFT({a},FIND(BANK_Dec,{a})-1),{a}))'

    def f_fp(T):
        a = T.r("ac")
        return f'=IF({a}="","",IF(ISNUMBER(FIND(BANK_Dec,{a})),MID({a},FIND(BANK_Dec,{a})+1,20),""))'

    def f_aok(T):
        r = T.r
        return (f'=IF({r("as")}="",0,IF(AND(LEN({r("ip")}&{r("fp")})>0,LEN({r("ac")})-LEN(SUBSTITUTE({r("ac")},BANK_Dec,""))<=1,LEN({r("fp")})<=2,'
                f'{digits_only(r("ip") + "&" + r("fp"))}),1,0))')

    def f_amt(T):
        r = T.r
        return (f'=IF({r("araw")}="","",IF(ISNUMBER({r("araw")}),{r("araw")},IF({r("aok")}=1,IF({r("neg")}=1,-1,1)*'
                f'ROUND(VALUE(IF({r("ip")}="","0",{r("ip")}))+IF({r("fp")}="",0,VALUE({r("fp")})/10^LEN({r("fp")})),2),"")))')

    def f_typ(T):
        r = T.r
        return f'=IF({r("amt")}="","",IF({r("amt")}>0,"{tyn[0]}",IF({r("amt")}<0,"{tyn[1]}","")))'

    def f_rmax(T):
        r = T.r
        hay = f'{r("txt")}&" "&{r("pur")}'
        # AGGREGATE(15,6,position/condition,1) = first matching rule. Not SUMPRODUCT(MAX(...)): Excel then reads only one row of the
        # rule table inside SUBSTITUTE, LibreOffice all of them, so both programs would show different categories.
        hit = (f'ISNUMBER(SEARCH(SUBSTITUTE(SUBSTITUTE(SUBSTITUTE(TRIM({R("kw")}),"~","~~"),"*","~*"),"?","~?"),{hay}))*({R("kw")}<>"")*'
               f'((({R("scope")}={r("typ")})+({R("scope")}="{both}")+({R("scope")}=""))>0)')
        return f'=IF(OR({r("typ")}="",{r("txt")}&{r("pur")}=""),0,IFERROR({BIG}-_xlfn.AGGREGATE(15,6,(ROW({R("kw")})-ROW({hs(TT["tblRule"], "kw")}))/({hit}),1),0))'

    def f_idx(T):
        return f'=IF({T.r("rmax")}=0,"",{BIG}-{T.r("rmax")})'

    def f_cat(T):
        return f'=IF({T.r("idx")}="","",INDEX({R("cat")},{T.r("idx")})&"")'

    def f_rate(T):
        i = T.r("idx")
        return f'=IF({i}="","",IF(INDEX({R("rate")},{i})="","",INDEX({R("rate")},{i})))'

    def f_net(T):
        return f'=IF(OR({T.r("amt")}="",NOT(ISNUMBER({T.r("rate")}))),"",ROUND(ABS({T.r("amt")})/(1+{T.r("rate")}),2))'

    def f_inj(T):
        return f'=MAX({inj_flag(T.r("txt"))},{inj_flag(T.r("pur"))})'

    def f_desc(T):
        r = T.r
        return f'=IF({r("amt")}="","",IF({r("inj")}=1,"· ","")&LEFT(TRIM({r("txt")}&" "&{r("pur")}),100))'

    def f_key(T):
        r = T.r
        t = f'SUBSTITUTE(SUBSTITUTE(SUBSTITUTE(UPPER(TRIM({r("txt")})),"~","_"),"*","_"),"?","_")'
        return f'=IF(OR({r("date")}="",{r("amt")}=""),"",{r("date")}&"|"&FIXED({r("amt")},2,TRUE)&"|"&LEFT({t},60))'

    def f_dup(T):
        return f'=IF({T.r("key")}="","",IF(MATCH({T.r("key")},{T.c("key")},0)<{T.r("nr")},1,0))'

    def f_nr(T):
        return f'=ROW()-ROW({hs(T, "draw")})'

    cols = [
        Col("draw", "Buchungsdatum (CSV-Text)", "Booking date (CSV text)", "raw", 16),
        Col("araw", "Betrag (CSV-Text)", "Amount (CSV text)", "raw", 14),
        Col("txt", "Buchungstext", "Booking text", "raw", 30),
        Col("pur", "Verwendungszweck", "Purpose", "raw", 32),
        Col("nr", "Nr.", "No.", "c_int", 6, f=f_nr),
        Col("date", "Datum", "Date", "c_date", 12, f=f_date),
        Col("amt", "Betrag", "Amount", "c_money", 13, f=f_amt),
        Col("typ", "Typ", "Type", "c_text", 10, f=f_typ),
        Col("cat", "Kategorie (Regel)", "Category (rule)", "c_text", 22, f=f_cat),
        Col("desc", "Beschreibung", "Description", "c_text", 36, f=f_desc),
        Col("net", "Netto", "Net", "c_money", 12, f=f_net),
        Col("rate", "Steuersatz", "Tax rate", "c_pct", 10, f=f_rate),
        Col("status", "Status", "Status", "c_text", 9, f=f_status),
        Col("emsg", "Fehler", "Errors", "c_text", 26, f=f_emsg),
        Col("wmsg", "Hinweise", "Notes", "c_text", 34, f=f_wmsg),
        # helper columns (grouped, hidden by default)
        Col("rmax", "Regel-Hilfe", "Rule helper", "c_int", 8, f=f_rmax),
        Col("idx", "Regel-Nr.", "Rule no.", "c_int", 8, f=f_idx),
        Col("key", "Duplikat-Schlüssel", "Duplicate key", "c_text", 20, f=f_key),
        Col("dup", "Duplikat (1/0)", "Duplicate (1/0)", "c_int", 8, f=f_dup),
        Col("inj", "Formelzeichen (1/0)", "Formula char (1/0)", "c_int", 8, f=f_inj),
        Col("ds", "Datum bereinigt", "Date cleaned", "c_text", 12, f=f_ds),
        Col("d1", "Teil 1", "Part 1", "c_int", 6, f=seg1),
        Col("d2", "Teil 2", "Part 2", "c_int", 6, f=seg2),
        Col("rest", "Rest", "Rest", "c_text", 8, f=rest),
        Col("d3", "Teil 3", "Part 3", "c_int", 6, f=seg3),
        Col("y", "Jahr", "Year", "c_int", 6, f=f_y),
        Col("m", "Monat", "Month", "c_int", 6, f=f_m),
        Col("d", "Tag", "Day", "c_int", 6, f=f_d),
        Col("as", "Betrag bereinigt", "Amount cleaned", "c_text", 12, f=f_as),
        Col("neg", "Negativ (1/0)", "Negative (1/0)", "c_int", 8, f=f_neg),
        Col("ac", "Ziffern", "Digits", "c_text", 10, f=f_ac),
        Col("ip", "Ganzzahl", "Integer part", "c_text", 10, f=f_ip),
        Col("fp", "Nachkomma", "Fraction", "c_text", 8, f=f_fp),
        Col("aok", "Betrag lesbar (1/0)", "Amount readable (1/0)", "c_int", 8, f=f_aok),
    ]
    TT["tblBank"] = Table(b, "tblBank", "bank", cols, top=13)
    b.bank_helpers = ("rmax", "idx", "key", "dup", "inj", "ds", "d1", "d2", "rest", "d3", "y", "m", "d", "as", "neg", "ac", "ip", "fp", "aok")


# =============================================================== bank + rules sheets
def build_bank(b):
    L = b.L
    T = b.TT["tblBank"]
    tyn = ty(b)
    st_err, st_chk = L("Fehler", "Error"), L("Prüfen", "Review")
    ws = sheet_head(b, "bank", C.EMERALD, "Bankimport (CSV einfügen)", "Bank Import (paste CSV)",
                    "Bank-CSV in Excel öffnen (oder als Text einfügen), die vier Spalten in die gelben Felder kopieren. Alles Weitere sind Formeln: Datum und Betrag werden bereinigt, Regeln kategorisieren, Duplikate werden markiert. Nichts wird automatisch gebucht.",
                    "Open the bank CSV in Excel (or paste as text) and copy the four columns into the yellow fields. Everything else is formulas: date and amount are cleaned, rules categorise, duplicates are flagged. Nothing is booked automatically.",
                    16, nav=("start", "dash", "rules", "inc", "exp"))
    F = b.F
    inp = b.f(bg_color=C.PALE_YEL, border=1, border_color=C.MID, locked=False, align="left")
    calc = b.f(bg_color=C.LIGHT, border=1, border_color=C.MID, align="left")
    num = b.f(bold=True, font_size=12, font_color=C.NAVY, bg_color=C.LIGHT, num_format="0", border=1, border_color=C.MID)
    money = b.f(bold=True, font_size=12, font_color=C.NAVY, bg_color=C.LIGHT, num_format=fw.MONEY, border=1, border_color=C.MID)
    cfg = (V(b, "bank_cfg") or {"datefmt": DATE_FORMATS[0], "dec": ","})
    ws.write(3, 0, L("Datumsformat der CSV", "Date format of the CSV"), F["lab"])
    ws.write_string(3, 1, cfg["datefmt"], inp)
    ws.data_validation(3, 1, 3, 1, lst_dv(DATE_FORMATS))
    ws.write(4, 0, L("Dezimaltrennzeichen der CSV", "Decimal separator of the CSV"), F["lab"])
    ws.write_string(4, 1, cfg["dec"], inp)
    ws.data_validation(4, 1, 4, 1, lst_dv(DEC_CHARS))
    ws.write(5, 0, L("Datumstrenner (automatisch)", "Date separator (automatic)"), F["lab"])
    b.wf(ws, "B6", f'=IF(B4="{DATE_FORMATS[1]}","-",IF(B4="{DATE_FORMATS[2]}","/","."))', calc)
    b.define_name("BANK_DateFmt", f"={b.sref('bank')}!$B$4")
    b.define_name("BANK_Dec", f"={b.sref('bank')}!$B$5")
    b.define_name("BANK_Sep", f"={b.sref('bank')}!$B$6")
    ws.set_column(0, 0, 30)
    ws.set_column(1, 1, 16)
    # summary box
    ws.write(3, 3, L("Zeilen im Import", "Rows in import"), F["lab"])
    b.wf(ws, "E4", f'=SUMPRODUCT(--(LEN({T.c("status")})>0))', num, reg="bank_n")
    ws.write(4, 3, L("davon OK", "of which OK"), F["lab"])
    b.wf(ws, "E5", f'=COUNTIF({T.c("status")},"OK")', num, reg="bank_ok")
    ws.write(5, 3, L("zu prüfen", "to review"), F["lab"])
    b.wf(ws, "E6", f'=COUNTIF({T.c("status")},"{st_chk}")', num, reg="bank_chk")
    ws.write(6, 3, L("Fehler (nicht übernehmen)", "Errors (do not take over)"), F["lab"])
    b.wf(ws, "E7", f'=COUNTIF({T.c("status")},"{st_err}")', num, reg="bank_err")
    ws.write(3, 6, L("mögliche Duplikate", "possible duplicates"), F["lab"])
    b.wf(ws, "I4", f'=COUNTIF({T.c("dup")},1)', num, reg="bank_dups")
    ws.write(4, 6, L("ohne Regel (Kategorie fehlt)", "no rule (category missing)"), F["lab"])
    b.wf(ws, "I5", f'=SUMPRODUCT((LEN({T.c("status")})>0)*({T.c("status")}<>"{st_err}")*({T.c("cat")}=""))', num, reg="bank_unc")
    ws.write(5, 6, L("Summe Einnahmen (ohne Fehlerzeilen)", "Total income (excl. error rows)"), F["lab"])
    b.wf(ws, "I6", f'=SUMIFS({T.c("amt")},{T.c("typ")},"{tyn[0]}",{T.c("status")},"<>{st_err}")', money, reg="bank_inc")
    ws.write(6, 6, L("Summe Ausgaben (ohne Fehlerzeilen)", "Total expenses (excl. error rows)"), F["lab"])
    b.wf(ws, "I7", f'=-SUMIFS({T.c("amt")},{T.c("typ")},"{tyn[1]}",{T.c("status")},"<>{st_err}")', money, reg="bank_exp")
    ws.set_column(3, 3, 24)
    ws.set_column(6, 6, 34)
    # how-to
    ws.merge_range(8, 0, 11, 15, L(
        "Übernahme: 1) Format oben einstellen. 2) CSV-Spalten in die gelben Felder. 3) Statusspalte filtern: Fehler korrigieren oder auslassen. "
        "4) Spalten Datum, Kategorie, Beschreibung und Netto, Steuersatz kopieren und als Werte in Einnahmen bzw. Ausgaben einfügen (Typ-Spalte filtern). "
        "Makrofrei, keine Bankverbindung, keine Internetverbindung. Optional kann Power Query zum Einlesen genutzt werden (Handbuch: nicht getestet). "
        "Eingabespalten sind als Text formatiert, damit Inhalte mit = + - @ nicht als Formel ausgeführt werden.",
        "Take-over: 1) Set the format above. 2) Paste the CSV columns into the yellow fields. 3) Filter the Status column: fix or skip errors. "
        "4) Copy Date, Category, Description and Net, Tax rate and paste as values into Income or Expenses (filter the Type column). "
        "Macro-free, no bank connection, no internet connection. Power Query may optionally be used for loading (manual: not tested). "
        "Input columns are text-formatted so that content starting with = + - @ is never executed as a formula."), F["help"])
    first, last = b.table(ws, T, V(b, "bank", []), min_rows=5)
    n = len(V(b, "bank", []))
    reg_rows(b, T, "bank", ("date", "amt", "typ", "cat", "net", "rate", "status", "dup", "inj", "idx"), n)
    # hide helper columns in an outline group
    for k in b.bank_helpers:
        j = T.left + [c.key for c in T.cols].index(k)
        ws.set_column(j, j, T.col_obj(k).width, None, {"level": 1, "hidden": True})
    ws.set_column(T.left + len(T.cols), T.left + len(T.cols), 3, None, {"collapsed": True})
    sc = T.letter("status")
    ws.conditional_format(first, 0, last, 14, {"type": "formula", "criteria": f'=${sc}{first + 1}="{st_err}"', "format": b.F["red"]})
    ws.conditional_format(first, 0, last, 14, {"type": "formula", "criteria": f'=${sc}{first + 1}="{st_chk}"', "format": b.F["yel"]})
    ws.freeze_panes(HDR + 1 + 1, 0)
    b.page(ws, landscape=True)


def build_rules(b):
    L = b.L
    T = b.TT["tblRule"]
    ws = sheet_head(b, "rules", C.NAVY2, "Kategorieregeln für den Bankimport", "Category Rules for the Bank Import",
                    "Taucht der Suchbegriff im Buchungstext oder Verwendungszweck auf, wird die Kategorie vorgeschlagen. Es gilt die oberste passende Regel (Reihenfolge = Priorität).",
                    "If the keyword appears in the booking text or purpose, the category is suggested. The topmost matching rule wins (order = priority).",
                    6, nav=("start", "bank"))
    ws.merge_range(3, 0, 5, 5, L(
        "Die Suche ignoriert Groß-/Kleinschreibung. Die Zeichen ? * ~ sind nicht erlaubt. Die Kategorie muss in der Liste der Einstellungen stehen. "
        "Regeln schlagen nur vor. Gebucht wird erst, wenn Sie die Übernahme im Import-Assistenten bestätigen oder die Zeilen selbst in Einnahmen/Ausgaben einfügen.",
        "The search ignores upper/lower case. The characters ? * ~ are not allowed. The category must exist in the list on the Settings sheet. "
        "Rules only suggest. Nothing is booked until you confirm the takeover in the Import Assistant or paste the rows into Income/Expenses yourself."), b.F["help"])
    first, last = b.table(ws, T, V(b, "rules", []), min_rows=8)
    chk = T.letter("chk")
    ws.conditional_format(first, 0, last, 5, {"type": "formula", "criteria": f'=LEN(${chk}{first + 1})>0', "format": b.F["red"]})
    ws.freeze_panes(HDR + 1 + 1, 0)
    b.page(ws, landscape=True)


# =============================================================== dunning overview
def build_dun(b):
    L = b.L
    inv = b.TT["tblInv"]
    ws = sheet_head(b, "dun", C.NAVY2, "Mahnübersicht mit Textentwürfen", "Dunning Overview with Text Drafts",
                    "Überfällige offene Rechnungen, sortiert nach Tagen überfällig. Die Texte sind Entwürfe – nichts wird automatisch versendet. Gebühren und Zinsen selbst prüfen.",
                    "Overdue open invoices sorted by days overdue. The texts are drafts – nothing is sent automatically. Check fees and interest yourself.",
                    10, nav=("start", "dash", "inv", "rec", "pay"))
    F = b.F
    inp = b.f(bg_color=C.PALE_YEL, border=1, border_color=C.MID, locked=False, align="left", num_format="0")
    inp_w = b.f(bg_color=C.PALE_YEL, border=1, border_color=C.MID, locked=False, align="left", text_wrap=True, valign="top")
    num = b.f(bold=True, font_size=12, font_color=C.NAVY, bg_color=C.LIGHT, num_format="0", border=1, border_color=C.MID)
    money = b.f(bold=True, font_size=12, font_color=C.NAVY, bg_color=C.LIGHT, num_format=fw.MONEY, border=1, border_color=C.MID)
    cm = b.f(border=1, border_color=C.MID, num_format=fw.MONEY, bg_color=C.LIGHT)
    cd = b.f(border=1, border_color=C.MID, num_format=b.datefmt, bg_color=C.LIGHT, align="center")
    ci = b.f(border=1, border_color=C.MID, num_format="0", bg_color=C.LIGHT, align="center")
    cw = b.f(border=1, border_color=C.MID, bg_color=C.LIGHT, text_wrap=True, valign="top")
    cfg = V(b, "dun_cfg") or {"t": [7, 21, 35]}
    ws.set_column(0, 0, 14)
    ws.set_column(1, 1, 34)
    ws.set_column(2, 2, 14)
    ws.set_column(3, 3, 15)
    ws.set_column(4, 4, 14)
    ws.set_column(5, 5, 14)
    ws.set_column(6, 6, 8)
    ws.set_column(7, 7, 110)
    for i in range(LEVELS):
        ws.write(3 + i, 1, L(f"Stufe {i + 1} ab (Tage überfällig)", f"Level {i + 1} from (days overdue)"), F["lab"])
        ws.write_number(3 + i, 2, cfg["t"][i], inp)
        ws.data_validation(3 + i, 2, 3 + i, 2, {"validate": "integer", "criteria": "between", "minimum": 1, "maximum": 365, "error_message": "1–365"})
    ws.write(3, 0, L("Beispielwerte –", "Example values –"), F["small"])
    ws.write(4, 0, L("selbst festlegen", "set your own"), F["small"])
    b.define_name("DUN_T1", f"={b.sref('dun')}!$C$4")
    b.define_name("DUN_T2", f"={b.sref('dun')}!$C$5")
    b.define_name("DUN_T3", f"={b.sref('dun')}!$C$6")
    ws.write(6, 1, L("Überfällige offene Rechnungen", "Overdue open invoices"), F["lab"])
    b.wf(ws, "C7", f'=COUNTIFS({inv.c("dover")},">0",{inv.c("open")},">0")', num, reg="dun_n")
    ws.write(7, 1, L("Summe überfällig (brutto)", "Total overdue (gross)"), F["lab"])
    b.wf(ws, "C8", f'=SUMIFS({inv.c("open")},{inv.c("dover")},">0")', money, reg="dun_sum")
    for i in range(LEVELS):
        ws.write(8 + i, 1, L(f"davon Stufe {i + 1}", f"of which level {i + 1}"), F["lab"])
        hi = f'COUNTIFS({inv.c("dover")},">="&DUN_T{i + 1},{inv.c("open")},">0")'
        lo = f'COUNTIFS({inv.c("dover")},">="&DUN_T{i + 2},{inv.c("open")},">0")' if i + 1 < LEVELS else "0"
        b.wf(ws, f"C{9 + i}", f"={hi}-{lo}", num, reg=f"dun_l{i + 1}")
    ws.write(11, 1, L("überfällig, noch unter Stufe 1", "overdue, still below level 1"), F["lab"])
    b.wf(ws, "C12", f'=C7-COUNTIFS({inv.c("dover")},">="&DUN_T1,{inv.c("open")},">0")', num, reg="dun_l0")
    ws.write(12, 1, L("Platzhalter in den Texten: {Kunde} {Rechnung} {Betrag} {Fällig} {Tage} {Firma}. Ist ein Entwurf abgeschnitten, Zeile höher ziehen.", "Placeholders in the texts: {Customer} {Invoice} {Amount} {Due} {Days} {Company}. If a draft is cut off, make the row taller."), F["small"])
    tpl_de = [
        "Guten Tag {Kunde},\n\nzu unserer Rechnung {Rechnung} über {Betrag} (fällig am {Fällig}) konnten wir noch keinen Zahlungseingang feststellen. Möglicherweise hat sich Ihre Zahlung mit diesem Schreiben überschnitten. Bitte prüfen Sie den Vorgang und überweisen Sie den Betrag in den nächsten Tagen.\n\nFreundliche Grüße\n{Firma}",
        "Guten Tag {Kunde},\n\nunsere Rechnung {Rechnung} über {Betrag} ist seit {Tage} Tagen überfällig (fällig am {Fällig}). Wir bitten Sie, den Betrag kurzfristig zu begleichen. Falls Sie bereits gezahlt haben, betrachten Sie dieses Schreiben bitte als gegenstandslos.\n\nFreundliche Grüße\n{Firma}",
        "Guten Tag {Kunde},\n\ntrotz unserer bisherigen Erinnerungen ist die Rechnung {Rechnung} über {Betrag} seit {Tage} Tagen offen (fällig am {Fällig}). Bitte zahlen Sie den Betrag umgehend. Wir behalten uns weitere Schritte vor.\n\n{Firma}",
    ]
    tpl_en = [
        "Hello {Kunde},\n\nwe have not yet received payment for our invoice {Rechnung} of {Betrag} (due {Fällig}). Your payment may have crossed with this message. Please check and transfer the amount within the next few days.\n\nKind regards\n{Firma}",
        "Hello {Kunde},\n\nour invoice {Rechnung} of {Betrag} has been overdue for {Tage} days (due {Fällig}). Please settle the amount promptly. If you have already paid, please disregard this message.\n\nKind regards\n{Firma}",
        "Hello {Kunde},\n\ndespite our earlier reminders, invoice {Rechnung} of {Betrag} has been open for {Tage} days (due {Fällig}). Please pay immediately. We reserve the right to take further steps.\n\n{Firma}",
    ]
    tpl = tpl_de if b.lang == "de" else tpl_en
    PH = ("Kunde", "Rechnung", "Betrag", "Fällig", "Tage", "Firma") if b.lang == "de" else ("Customer", "Invoice", "Amount", "Due", "Days", "Company")
    if b.lang != "de":      # English texts use English placeholders
        for old, new in zip(("Kunde", "Rechnung", "Betrag", "Fällig", "Tage", "Firma"), PH, strict=False):
            tpl = [t.replace("{" + old + "}", "{" + new + "}") for t in tpl]
    r0 = 15
    tbase = r0 + NSLOTS + 4
    ws.merge_range(r0 - 1, 0, r0 - 1, 7, L(f"Die {NSLOTS} am längsten überfälligen Rechnungen", f"The {NSLOTS} longest-overdue invoices"), F["sec"])
    heads = [L("Platz", "Slot"), L("Kunde", "Customer"), L("Rechnung", "Invoice"), L("Tage über", "Days over"), L("Offen brutto", "Open gross"),
             L("Fällig am", "Due"), L("Stufe", "Level"), L("Textentwurf (Entwurf – nicht versendet)", "Text draft (draft – not sent)")]
    for j, h in enumerate(heads):
        ws.write(r0, j, h, F["th"])
    for i in range(NSLOTS):
        r = r0 + 1 + i
        x = r + 1
        ws.write_number(r, 0, i + 1, ci)
        if i < 5:
            ws.set_row(r, 96)                                  # the longest text needs six lines; programs do not adjust the height of formula cells
        key = f'IFERROR(LARGE({inv.c("drk")},A{x}),"")'
        rowx = f'MATCH({key},{inv.c("drk")},0)'
        b.wf(ws, f"B{x}", f'=IF({key}="","",INDEX({inv.c("cust")},{rowx}))', cw)
        b.wf(ws, f"C{x}", f'=IF(B{x}="","",INDEX({inv.c("id")},{rowx}))', cw, reg=f"dun_s{i}_inv")
        b.wf(ws, f"D{x}", f'=IF(B{x}="","",INDEX({inv.c("dover")},{rowx}))', ci, reg=f"dun_s{i}_days")
        b.wf(ws, f"E{x}", f'=IF(B{x}="","",INDEX({inv.c("open")},{rowx}))', cm, reg=f"dun_s{i}_amt")
        b.wf(ws, f"F{x}", f'=IF(B{x}="","",INDEX({inv.c("duee")},{rowx}))', cd)
        b.wf(ws, f"G{x}", f'=IF(B{x}="","",IF(D{x}>=DUN_T3,3,IF(D{x}>=DUN_T2,2,IF(D{x}>=DUN_T1,1,0))))', ci, reg=f"dun_s{i}_lvl")
        txt = (f'SUBSTITUTE(SUBSTITUTE(SUBSTITUTE(SUBSTITUTE(SUBSTITUTE(SUBSTITUTE(INDEX($B${tbase + 1}:$B${tbase + LEVELS},G{x}),"{{{PH[0]}}}",B{x}),"{{{PH[1]}}}",C{x}),'
               f'"{{{PH[2]}}}",FIXED(E{x},2)&" "&BC_Cur),"{{{PH[3]}}}",{b.dtx("F" + str(x))}),"{{{PH[4]}}}",D{x}),"{{{PH[5]}}}",BC_Company)')
        b.wf(ws, f"H{x}", f'=IF(B{x}="","",IF(G{x}=0,"{L("noch unter Stufe 1 – keine Mahnung nötig", "still below level 1 – no reminder needed")}",{txt}))', cw)
    ws.conditional_format(r0 + 1, 0, r0 + NSLOTS, 7, {"type": "formula", "criteria": f'=$G{r0 + 2}=3', "format": b.F["red"]})
    ws.conditional_format(r0 + 1, 0, r0 + NSLOTS, 7, {"type": "formula", "criteria": f'=$G{r0 + 2}=2', "format": b.F["yel"]})
    ws.merge_range(tbase - 1, 0, tbase - 1, 7, L("Textvorlagen Stufe 1–3 (anpassbar; Platzhalter werden ersetzt)", "Text templates levels 1–3 (editable; placeholders are replaced)"), F["sec"])
    for i in range(LEVELS):
        ws.write(tbase + i, 0, L(f"Stufe {i + 1}", f"Level {i + 1}"), F["lab"])
        ws.write_string(tbase + i, 1, tpl[i], inp_w)
        ws.set_row(tbase + i, 92)
    ws.write(tbase + LEVELS + 1, 0, L("Hinweis: Mahngebühren, Verzugszinsen und Fristen sind rechtlich geregelt und hängen vom Einzelfall ab – prüfen Sie diese selbst. Die Vorlage versendet nichts.",
                                       "Note: dunning fees, default interest and deadlines are legally regulated and depend on the case – check them yourself. The template sends nothing."), F["help"])
    ws.freeze_panes(r0 + 1, 0)
    b.page(ws, landscape=True)


# =============================================================== tax reserve
def build_res(b):
    L = b.L
    ws = sheet_head(b, "res", C.NAVY2, "Steuerrücklage (Planungshilfe)", "Tax Reserve (planning aid)",
                    "Zeigt, wie viel Sie auf Basis eines selbst gewählten Satzes zurücklegen sollten. Das ist keine Steuerberechnung und keine Steuerberatung.",
                    "Shows how much you may want to set aside based on a rate you choose yourself. This is not a tax calculation and not tax advice.",
                    6, nav=("start", "dash", "tax"))
    F = b.F
    inp_p = b.f(bg_color=C.PALE_YEL, border=1, border_color=C.MID, locked=False, num_format="0.0%", align="right")
    inp_m = b.f(bg_color=C.PALE_YEL, border=1, border_color=C.MID, locked=False, num_format=fw.MONEY, align="right")
    money = b.f(bold=True, font_size=12, font_color=C.NAVY, bg_color=C.LIGHT, num_format=fw.MONEY, border=1, border_color=C.MID)
    num = b.f(bold=True, font_size=12, font_color=C.NAVY, bg_color=C.LIGHT, num_format="0", border=1, border_color=C.MID)
    cfg = V(b, "res_cfg") or {"rate": 0.25, "held": 3000.0}
    ws.set_column(0, 0, 66)
    ws.set_column(1, 1, 18)
    ws.set_column(2, 2, 40)
    YTD = ("BC_FYStart", "BC_YTD")
    ws.write(3, 0, L("Rücklagensatz auf den Überschuss (selbst festlegen – Beispielwert)", "Reserve rate on the surplus (set yourself – example value)"), F["lab"])
    ws.write_number(3, 1, cfg["rate"], inp_p)
    ws.data_validation(3, 1, 3, 1, b.dv_pct())
    ws.write(4, 0, L("Bereits zurückgelegt (Kontostand Rücklagenkonto)", "Already set aside (reserve account balance)"), F["lab"])
    ws.write_number(4, 1, cfg["held"], inp_m)
    ws.data_validation(4, 1, 4, 1, b.dv_dec(0, 1e9))
    ws.write(5, 0, L("Überschuss netto bis Stichtag (Umsatz − Ausgaben)", "Surplus net to as-of date (revenue − expenses)"), F["lab"])
    b.wf(ws, "B6", f"=({revenue(b, *YTD)})-({expenses(b, *YTD)})", money, reg="res_surplus")
    ws.write(6, 0, L("Rücklage laut Satz (nur bei positivem Überschuss)", "Reserve per rate (only for a positive surplus)"), F["lab"])
    b.wf(ws, "B7", '=MAX(B6,0)*B4', money, reg="res_reserve")
    ws.write(7, 0, L("Fehlbetrag zur Rücklage", "Shortfall against the reserve"), F["lab"])
    b.wf(ws, "B8", '=MAX(B7-B5,0)', money, reg="res_short")
    ws.write(8, 0, L("Verbleibende Monate im Berichtsjahr (mind. 1)", "Remaining months in the reporting year (min. 1)"), F["lab"])
    b.wf(ws, "B9", '=MAX(1,12-BC_Months)', num, reg="res_months")
    ws.write(9, 0, L("Empfohlene Monatsrate zur Auffüllung", "Suggested monthly top-up"), F["lab"])
    b.wf(ws, "B10", '=B8/B9', money, reg="res_monthly")
    ws.write(11, 0, L("Umsatzsteuer-Saldo laufendes Jahr (aus Blatt Steuern, getrennt halten)", "VAT balance current year (from Taxes sheet, keep separate)"), F["lab"])
    sh, a1 = b.out["taxbal_fy"]
    b.wf(ws, "B12", f"='{sh}'!{a1}", money, reg="res_vat")
    ws.merge_range(13, 0, 15, 2, L(
        "Wichtig: Der Rücklagensatz ist ein frei gewählter Planungswert. Einkommen-, Gewerbe- und Körperschaftsteuer hängen von Rechtsform, Hebesatz, Freibeträgen und weiteren Faktoren ab. "
        "Die Umsatzsteuer ist durchlaufend und wird nicht über den Überschuss zurückgelegt. Besprechen Sie die Höhe mit Ihrer Steuerberatung.",
        "Important: the reserve rate is a free planning value. Income, trade and corporate tax depend on legal form, local rates, allowances and other factors. "
        "VAT is a pass-through item and is not reserved from the surplus. Discuss the amount with your tax advisor."), F["help"])
    b.money_cf(ws, 5, 1, 11, 1)
    b.page(ws, landscape=False)
    b.protect(ws)


# =============================================================== month-end close
def build_close(b):
    L = b.L
    inv, pay = b.TT["tblInv"], b.TT["tblPay"]
    ws = sheet_head(b, "close", C.EMERALD, "Monatsabschluss-Bericht", "Month-End Closing Report",
                    "Monat wählen: Ergebnis, Rechnungen, Zahlungseingänge und eine Abschluss-Checkliste. Interne Auswertung – kein Buchungsabschluss im steuerlichen Sinn.",
                    "Choose the month: results, invoices, payments received and a closing checklist. Internal report – not an accounting close in the tax sense.",
                    6, nav=("start", "dash", "rep", "bank", "dq"))
    F = b.F
    inp = b.f(bg_color=C.PALE_YEL, border=1, border_color=C.MID, locked=False, num_format="0", align="center")
    money = b.f(bold=True, font_size=12, font_color=C.NAVY, bg_color=C.LIGHT, num_format=fw.MONEY, border=1, border_color=C.MID)
    num = b.f(bold=True, font_size=12, font_color=C.NAVY, bg_color=C.LIGHT, num_format="0", border=1, border_color=C.MID)
    txt = b.f(bold=True, font_size=12, font_color=C.NAVY, bg_color=C.LIGHT, border=1, border_color=C.MID)
    pct = b.f(bold=True, font_size=12, font_color=C.NAVY, bg_color=C.LIGHT, num_format="0.0%", border=1, border_color=C.MID)
    cfg = V(b, "close_cfg") or {"month": 3, "checks": [True, True, False, False]}
    ws.set_column(0, 0, 62)
    ws.set_column(1, 2, 22)
    ws.set_column(3, 3, 30)
    ws.write(3, 0, L("Monat (1–12)", "Month (1–12)"), F["lab"])
    ws.write_number(3, 1, cfg["month"], inp)
    ws.data_validation(3, 1, 3, 1, {"validate": "integer", "criteria": "between", "minimum": 1, "maximum": 12, "error_message": "1–12"})
    b.define_name("CL_Month", f"={b.sref('close')}!$B$4")
    s, e = "EDATE(BC_FYStart,MOD(CL_Month-BC_FYM,12))", "(EDATE(BC_FYStart,MOD(CL_Month-BC_FYM,12)+1)-1)"
    sp, ep = "EDATE(BC_FYStart,MOD(CL_Month-BC_FYM,12)-12)", "(EDATE(BC_FYStart,MOD(CL_Month-BC_FYM,12)-11)-1)"
    ws.write(4, 0, L("Zeitraum", "Period"), F["lab"])
    b.wf(ws, "B5", f'={b.dtx(s)}&" – "&{b.dtx(e)}', txt)
    ws.write(5, 1, L("Monat", "Month"), F["th"])
    ws.write(5, 2, L("Vorjahresmonat", "Same month prior year"), F["th"])
    rows = [
        (L("Umsatz netto", "Revenue net"), revenue, "cl_rev"),
        (L("Ausgaben netto", "Expenses net"), expenses, "cl_exp"),
    ]
    for i, (lab, fn, reg) in enumerate(rows):
        ws.write(6 + i, 0, lab, F["lab"])
        b.wf(ws, f"B{7 + i}", "=" + fn(b, s, e), money, reg=reg)
        b.wf(ws, f"C{7 + i}", "=" + fn(b, sp, ep), money, reg=reg + "_py")
    ws.write(8, 0, L("Überschuss", "Surplus"), F["lab"])
    b.wf(ws, "B9", "=B7-B8", money, reg="cl_sur")
    b.wf(ws, "C9", "=C7-C8", money, reg="cl_sur_py")
    ws.write(9, 0, L("Marge", "Margin"), F["lab"])
    nd = L("nicht definiert", "not defined")
    b.wf(ws, "B10", f'=IF(B7=0,"{nd}",B9/B7)', pct, reg="cl_mar")
    b.wf(ws, "C10", f'=IF(C7=0,"{nd}",C9/C7)', pct)
    ws.write(11, 0, L("Rechnungen gestellt im Monat (Anzahl)", "Invoices issued in month (count)"), F["lab"])
    b.wf(ws, "B12", f'=COUNTIFS({inv.c("cnt")},1,{crit(inv, "date", s, e)})', num, reg="cl_inv_n")
    ws.write(12, 0, L("Rechnungen gestellt im Monat (netto, Gutschriften abgezogen)", "Invoices issued in month (net, credit notes deducted)"), F["lab"])
    b.wf(ws, "B13", f'=SUMIFS({inv.c("netw")},{crit(inv, "date", s, e)})', money, reg="cl_inv_net")
    ws.write(13, 0, L("Zahlungseingänge im Monat (Bankwirkung, Rückerstattungen abgezogen)", "Payments received in month (cash effect, refunds deducted)"), F["lab"])
    b.wf(ws, "B14", f'=SUMIFS({pay.c("cash")},{crit(pay, "date", s, e)})', money, reg="cl_cashin")
    ws.write(14, 0, L("Offene Forderungen zum Stichtag (nicht monatsbezogen)", "Open receivables at as-of date (not month-specific)"), F["lab"])
    sh, a1 = b.out["rec_open"]
    b.wf(ws, "B15", f"='{sh}'!{a1}", money, reg="cl_rec_open")
    b.money_cf(ws, 6, 1, 14, 2)
    ws.merge_range(16, 0, 16, 3, L("Abschluss-Checkliste", "Closing checklist"), F["sec"])
    items = [L("Alle Belege des Monats erfasst", "All receipts of the month recorded"), L("Bankimport abgeglichen", "Bank import reconciled"),
             L("Offene Posten und Mahnungen geprüft", "Open items and reminders reviewed"), L("Sicherung der Datei erstellt", "Backup of the file made")]
    yes, no = b.t("yes"), b.t("no")
    inp_t = b.f(bg_color=C.PALE_YEL, border=1, border_color=C.MID, locked=False, align="center")
    for i, it in enumerate(items):
        ws.write(17 + i, 0, it, F["lab"])
        ws.write_string(17 + i, 1, yes if cfg["checks"][i] else no, inp_t)
        ws.data_validation(17 + i, 1, 17 + i, 1, lst_dv([yes, no]))
    ws.write(21, 0, L("Datenqualität ohne Hinweise (automatisch)", "Data quality without findings (automatic)"), F["lab"])
    b.wf(ws, "B22", f'=IF(dq_Total=0,"{yes}","{no}")', txt, reg="cl_dq")
    ws.write(22, 0, L("Abschlussstatus", "Closing status"), F["lab"])
    b.wf(ws, "B23", f'=IF(COUNTIF(B18:B22,"{yes}")=5,"{L("bereit zur Freigabe", "ready for sign-off")}","{L("noch offen", "still open")}")', txt, reg="cl_status")
    ws.conditional_format(22, 1, 22, 1, {"type": "text", "criteria": "containing", "value": L("bereit", "ready"), "format": b.F["grn"]})
    ws.conditional_format(22, 1, 22, 1, {"type": "text", "criteria": "containing", "value": L("offen", "open"), "format": b.F["yel"]})
    b.page(ws, landscape=False)


# =============================================================== quote / invoice template
def build_quote(b):
    L = b.L
    ws = b.add_sheet("quote", C.NAVY2)
    b.banner(ws, 7, L("Angebots- und Rechnungsvorlage", "Quote and Invoice Template"),
             L("Vorlage zum Ausfüllen und Drucken. Gedruckt wird nur der Bereich ab „Dokumenttyp“. Es wird nichts gebucht und nichts versendet. Pflichtangaben einer Rechnung (Anschrift, Steuernummer/USt-IdNr., Leistungsdatum …) tragen Sie selbst ein.",
               "Template to fill in and print. Only the area from “Document type” is printed. Nothing is booked or sent. Mandatory invoice details (address, tax ID, service date …) are for you to enter."))
    b.nav(ws, 2, ["start", "dash", "inv", "cust"])
    F = b.F
    inp = b.f(bg_color=C.PALE_YEL, border=1, border_color=C.MID, locked=False, align="left")
    inp_w = b.f(bg_color=C.PALE_YEL, border=1, border_color=C.MID, locked=False, align="left", text_wrap=True, valign="top")
    inp_d = b.f(bg_color=C.PALE_YEL, border=1, border_color=C.MID, locked=False, align="left", num_format=b.datefmt)
    inp_n = b.f(bg_color=C.PALE_YEL, border=1, border_color=C.MID, locked=False, align="right", num_format="#,##0.00")
    inp_p = b.f(bg_color=C.PALE_YEL, border=1, border_color=C.MID, locked=False, align="center", num_format="0.0%")
    cm = b.f(border=1, border_color=C.MID, num_format=fw.MONEY + ";", bg_color=C.LIGHT)          # empty lines show nothing
    tot = b.f(bold=True, bg_color="#E6ECF2", top=1, bottom=1, num_format=fw.MONEY)
    cfg = V(b, "quote_cfg") or {"type": L("Angebot", "Quote"), "number": "", "cust": "", "note": "", "date": None, "lines": []}
    ws.set_column(0, 0, 40)
    ws.set_column(1, 1, 10)
    ws.set_column(2, 2, 14)
    ws.set_column(3, 3, 11)
    ws.set_column(4, 6, 15)
    heads = [("Dokumenttyp", "Document type"), ("Nummer", "Number"), ("Datum", "Date"), ("Kunde", "Customer"), ("Anschrift Kunde", "Customer address"),
             ("Ihre Absenderdaten", "Your sender details"), ("Zahlungs-/Gültigkeitshinweis", "Payment / validity note")]
    dtypes = [L("Angebot", "Quote"), L("Rechnung", "Invoice"), L("Auftragsbestätigung", "Order confirmation")]
    for i, (de, en) in enumerate(heads):
        ws.write(3 + i, 0, L(de, en), F["lab"])
    ws.merge_range(3, 1, 3, 3, cfg["type"], inp)
    ws.data_validation(3, 1, 3, 1, lst_dv(dtypes))
    ws.merge_range(4, 1, 4, 3, cfg["number"], inp)
    ws.merge_range(5, 1, 5, 3, "", inp_d)
    if cfg.get("date"):
        ws.write_datetime(5, 1, dt.datetime.combine(cfg["date"], dt.time()), inp_d)
    ws.merge_range(6, 1, 6, 3, cfg["cust"], inp)
    ws.data_validation(6, 1, 6, 1, b.dv_list("lst_Cust"))
    ws.merge_range(7, 1, 7, 6, "", inp_w)
    ws.merge_range(8, 1, 8, 6, "", inp_w)
    ws.merge_range(9, 1, 9, 6, cfg["note"], inp_w)
    for rr in (7, 8, 9):
        ws.set_row(rr, 30)
    b.wf(ws, "E4", f'=IF(B4="{dtypes[1]}","{L("Rechnungsvorlage", "Invoice template")}",IF(B4="{dtypes[0]}","{L("Angebotsvorlage", "Quote template")}","{L("Vorlage", "Template")}"))',
         b.f(bold=True, font_color=C.NAVY, font_size=12))
    b.wf(ws, "E5", '=BC_Company&""', b.f(font_color=C.GREY))
    r0 = 11
    for j, h in enumerate([L("Beschreibung", "Description"), L("Menge", "Qty"), L("Einzelpreis netto", "Unit price net"), L("Steuersatz", "Tax rate"),
                           L("Netto", "Net"), L("Steuer", "Tax"), L("Brutto", "Gross")]):
        ws.write(r0, j, h, F["th"])
    lines = cfg["lines"]
    for i in range(QLINES):
        r = r0 + 1 + i
        x = r + 1
        ln = lines[i] if i < len(lines) else None
        ws.write(r, 0, ln["desc"] if ln else "", inp)
        if ln:
            ws.write_number(r, 1, ln["qty"], inp_n)
            ws.write_number(r, 2, ln["price"], inp_n)
            ws.write_number(r, 3, ln["rate"], inp_p)
        else:
            ws.write_blank(r, 1, None, inp_n)
            ws.write_blank(r, 2, None, inp_n)
            ws.write_blank(r, 3, None, inp_p)
        ws.data_validation(r, 3, r, 3, b.dv_list("lst_Rate"))
        ws.data_validation(r, 1, r, 2, b.dv_dec(0, 1e9))
        b.wf(ws, f"E{x}", f'=IF(AND(ISNUMBER(B{x}),ISNUMBER(C{x})),ROUND(B{x}*C{x},2),0)', cm, reg=f"quote_l{i}_net")
        b.wf(ws, f"F{x}", f'=ROUND(E{x}*N(D{x}),2)', cm, reg=f"quote_l{i}_vat")
        b.wf(ws, f"G{x}", f'=E{x}+F{x}', cm, reg=f"quote_l{i}_gross")
    rt = r0 + QLINES + 1
    ws.write(rt, 3, L("Summe", "Total"), F["tot_l"])
    b.wf(ws, f"E{rt + 1}", f"=SUM(E{r0 + 2}:E{rt})", tot, reg="quote_net")
    b.wf(ws, f"F{rt + 1}", f"=SUM(F{r0 + 2}:F{rt})", tot, reg="quote_vat")
    b.wf(ws, f"G{rt + 1}", f"=SUM(G{r0 + 2}:G{rt})", tot, reg="quote_gross")
    b.money_cf(ws, rt, 4, rt, 6)
    ws.merge_range(rt + 2, 0, rt + 3, 6, L("Hinweis: Dies ist eine Vorlage, keine Rechtsberatung. Prüfen Sie Pflichtangaben und steuerliche Hinweise (z. B. Kleinunternehmerregelung, Reverse Charge) vor dem Versand selbst. "
                                           "Bereits erstellte Rechnungen tragen Sie anschließend im Blatt Rechnungen ein.",
                                           "Note: this is a template, not legal advice. Check mandatory details and tax notes (e.g. small-business scheme, reverse charge) yourself before sending. "
                                           "Enter issued invoices on the Invoices sheet afterwards."), F["help"])
    b.page(ws, landscape=False, fit=(1, 1), area=(3, 0, rt, 6))
    b.protect(ws)


def build(b):
    build_rules(b)
    build_bank(b)
    build_dun(b)
    build_res(b)
    build_close(b)
    build_quote(b)
