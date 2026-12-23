"""Framework for the Business Control Pro workbook generator (xlsxwriter).

Key ideas
- every data area is a native Excel table (structured references, no fixed row limits)
- one dataset dict drives the workbook (blank / demo / test scenarios)
- every formula goes through Builder.wf() so a second pass can store LibreOffice-calculated cache values
- Builder.out registers the cells that tests compare against the independent Python reference
"""
import datetime as dt
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import xlsxwriter
from xlsxwriter.utility import xl_col_to_name, xl_rowcol_to_cell

import config as C

HDR = 4  # 0-based row index of table headers on data sheets (Excel row 5)
MONEY = "#,##0.00;[Red]-#,##0.00"
KMONEY = "#,##0;[Red]-#,##0"
QTY = "#,##0.00;[Red]-#,##0.00"
TH_CALC = "#476582"
CARD = {"left": 5, "left_color": C.EMERALD, "right": 5, "right_color": C.WHITE}   # accent line and gutter of the KPI cards

SHEETS = {
    "start": ("Start", "Start"), "dash": ("Dashboard", "Dashboard"), "inc": ("Einnahmen", "Income"),
    "exp": ("Ausgaben", "Expenses"), "ana": ("Auswertung", "Analysis"), "cust": ("Kunden", "Customers"),
    "supp": ("Lieferanten", "Suppliers"), "inv": ("Rechnungen", "Invoices"), "pay": ("Zahlungen", "Payments"),
    "rec": ("Forderungen", "Receivables"), "pab": ("Verbindlichkeiten", "Payables"), "bud": ("Budget", "Budget"),
    "tax": ("Steuern", "Taxes"), "liq": ("Liquidität", "Liquidity"), "yc": ("Jahresvergleich", "Year Comparison"),
    "rep": ("Bericht", "Report"), "proj": ("Projekte", "Projects"), "item": ("Artikel", "Items"),
    "move": ("Lagerbewegungen", "Stock Moves"), "calc": ("Kalkulation", "Pricing"), "be": ("Break-even", "Break-even"),
    "scen": ("Szenarien", "Scenarios"), "fc": ("Prognose", "Forecast"), "goal": ("Ziele", "Goals"),
    "kpi": ("Kennzahlen", "KPIs"), "ecom": ("E-Commerce", "E-Commerce"), "dq": ("Datenqualität", "Data Quality"),
    "set": ("Einstellungen", "Settings"),
    "fix": ("Fixkosten", "Fixed Costs"), "rcur": ("Wiederkehrend", "Recurring"), "bbud": ("Budgetplanung", "Budget Plan"),
    "sgoal": ("Sparziele", "Goals Tracker"),
    "loan": ("Darlehen", "Loan"), "pers": ("Personalkosten", "Staff Cost"), "invest": ("Investition", "Investment"), "stress": ("Stresstest", "Stress Test"),
    "subs": ("Abos", "Subscriptions"), "fx": ("Fremdwährung", "Foreign Currency"),
    "cashm": ("Geldbewegungen", "Cash Movements"),
    "bank": ("Bankimport", "Bank Import"), "bdata": ("Bankdaten", "Bank Data"), "brep": ("Bankauswertung", "Bank Analysis"), "health": ("Unternehmensgesundheit", "Company Health"), "rules": ("Kategorieregeln", "Category Rules"), "dun": ("Mahnwesen", "Dunning"),
    "res": ("Steuerrücklage", "Tax Reserve"), "quote": ("Angebot-Rechnung", "Quote-Invoice"), "close": ("Monatsabschluss", "Month-End Close"),
}

LABELS = {
    # yes / no and generic
    "yes": ("Ja", "Yes"), "no": ("Nein", "No"), "total": ("Gesamt", "Total"), "na": ("n. d.", "n/a"),
    # invoice / payment types
    "t_inv": ("Rechnung", "Invoice"), "t_cn": ("Gutschrift", "Credit note"),
    "p_pay": ("Zahlung", "Payment"), "p_ref": ("Rückerstattung", "Refund"), "p_disc": ("Skonto", "Cash discount"),
    # invoice / payable status
    "s_paid": ("Bezahlt", "Paid"), "s_part": ("Teilbezahlt", "Part-paid"), "s_open": ("Offen", "Open"),
    "s_over": ("Überfällig", "Overdue"), "s_ovp": ("Überzahlt", "Overpaid"), "s_canc": ("Storniert", "Cancelled"),
    "s_after": ("Nach Stichtag", "After as-of date"), "s_offset": ("Verrechnet", "Offset"),
    "s_credit": ("Guthaben", "Credit balance"), "s_dup": ("Doppelte Nr.", "Duplicate no."),
    "s_nodate": ("Datum fehlt", "Date missing"), "s_settled": ("Ausgeglichen", "Settled"),
    # stock / project status
    "k_neg": ("Negativ!", "Negative!"), "k_out": ("Ausverkauft", "Out of stock"), "k_re": ("Nachbestellen", "Reorder"),
    "k_ok": ("OK", "OK"), "pr_act": ("Aktiv", "Active"), "pr_done": ("Abgeschlossen", "Completed"),
    "pr_plan": ("Geplant", "Planned"), "pr_hold": ("Pausiert", "On hold"),
    # stock movement types
    "m_in": ("Zugang", "Receipt"), "m_out": ("Abgang", "Issue"), "m_rc": ("Rückgabe Kunde", "Customer return"),
    "m_rs": ("Rückgabe Lieferant", "Supplier return"), "m_adj": ("Korrektur", "Adjustment"),
    # data-quality messages (row level; also used for counting with wildcards)
    "q_noid": ("ID fehlt", "ID missing"), "q_dupid": ("Doppelte ID", "Duplicate ID"),
    "q_nodate": ("Datum fehlt/ungültig", "Date missing/invalid"), "q_baddate": ("Datum außerhalb 2000–2100", "Date outside 2000–2100"),
    "q_nocat": ("Kategorie fehlt", "Category missing"), "q_unkcat": ("Kategorie unbekannt", "Category unknown"),
    "q_nonet": ("Betrag fehlt/kein Zahl", "Amount missing/not a number"), "q_norate": ("Steuersatz fehlt", "Tax rate missing"),
    "q_badrate": ("Steuersatz ungültig", "Tax rate invalid"), "q_unkrate": ("Steuersatz nicht in Liste", "Tax rate not in list"),
    "q_unkparty": ("Kunde/Lieferant unbekannt", "Customer/supplier unknown"), "q_dblinv": ("Rechnungsnr. schon in Rechnungen – doppelt erfasst?", "Invoice no. already in Invoices – double entry?"),
    "q_unkproj": ("Projekt unbekannt", "Project unknown"), "q_negsale": ("Negativer Betrag ohne Gutschrift", "Negative amount without credit note"),
    "q_unkinv": ("Rechnung unbekannt", "Invoice unknown"), "q_noref": ("Bankreferenz fehlt", "Bank reference missing"),
    "q_prebill": ("Zahlung vor Rechnungsdatum", "Payment before invoice date"), "q_paycanc": ("Zahlung auf stornierte Rechnung", "Payment on cancelled invoice"),
    "q_paycn": ("Zahlung statt Erstattung auf Gutschrift", "Payment (not refund) on credit note"), "q_nocust": ("Kunde fehlt", "Customer missing"),
    "q_cnref": ("Gutschrift: Bezug unbekannt", "Credit note: reference unknown"), "q_sign": ("Vorzeichen passt nicht zum Typ", "Sign does not match type"),
    "q_dupname": ("Name mehrfach vergeben", "Name used more than once"), "q_noname": ("Name fehlt", "Name missing"),
    "q_amount0": ("Betrag fehlt/≤ 0", "Amount missing/≤ 0"), "q_dueprev": ("Fälligkeit vor Datum", "Due date before entry date"),
    "q_unkitem": ("Artikel unbekannt", "Item unknown"), "q_nomove": ("Menge fehlt", "Quantity missing"),
    "q_badpct": ("Prozentwert ungültig", "Percentage invalid"), "q_noprice": ("Preis fehlt", "Price missing"),
    "q_badtype": ("Typ ungültig", "Type invalid"), "q_badyn": ("Storniert: nur Ja/Nein", "Cancelled: Yes/No only"),
    "b_over": ("Über Budget", "Over budget"), "b_ok": ("Im Budget", "Within budget"), "b_noplan": ("Kein Plan", "No plan"),
    "q_negterm": ("Zahlungsziel negativ", "Negative payment terms"),
    "q_noitem": ("Artikelnr. fehlt", "Item no. missing"), "q_negstock": ("Bestand negativ", "Stock negative"), "q_qty0": ("Menge ≤ 0 (außer Korrektur)", "Quantity ≤ 0 (except adjustment)"),
    "q_grossdiff": ("Brutto lt. Beleg passt nicht zu Netto und Satz", "Gross per receipt does not match net and rate"),
    "q_nopriceev": ("Preis fehlt", "Price missing"),
    "q_negplan": ("Plan negativ", "Plan negative"), "q_dupcat": ("Kategorie doppelt (je Typ)", "Category duplicated (per type)"),
    "q_negval": ("Negativer Betrag (Storno/Gutschrift?)", "Negative amount (reversal/credit?)"),
    "q_formula": ("Formelspalte überschrieben", "Formula column overwritten"),
}


@dataclass
class Col:
    key: str
    de: str
    en: str
    kind: str = "text"            # id,text,wrap,date,money,qty,pct,int ; calc: c_text,c_date,c_money,c_qty,c_pct,c_int
    width: float = 14
    f: Callable | None = None  # f(T) -> formula for calculated columns
    dv: Any = None                # xlsxwriter data validation dict (or callable(b, T) -> dict)
    hint: tuple | None = None  # (de, en) input hint shown on the header comment-less message


class Table:
    def __init__(self, b, name, sheet, cols, top=HDR, left=0):
        self.b, self.name, self.sheet, self.cols, self.top, self.left = b, name, sheet, cols, top, left
        self._ix = {c.key: i for i, c in enumerate(cols)}
        self.nrows = 1

    def col_obj(self, key):
        return self.cols[self._ix[key]]

    def h(self, key):
        c = self.col_obj(key)
        return c.de if self.b.lang == "de" else c.en

    def c(self, key):          # whole data column of the table (structured reference)
        return f"{self.name}[[{self.h(key)}]]"

    def r(self, key):          # same row
        return f"{self.name}[[#This Row],[{self.h(key)}]]"

    def letter(self, key):
        return xl_col_to_name(self.left + self._ix[key])

    def a1(self, key, row_off=0):   # cell address in data row #row_off (0 = first data row)
        return f"{self.letter(key)}{self.top + 2 + row_off}"

    def rng(self, key):        # absolute A1 range of the data body (for charts, validations)
        s = self.b.sref_name(self.sheet)
        col = self.letter(key)
        return f"{s}!${col}${self.top + 2}:${col}${self.top + 1 + self.nrows}"


class Builder:
    def __init__(self, path, tier, lang, mode, ds, cache=None, render=False):
        self.tier, self.lang, self.mode, self.ds = tier, lang, mode, ds
        self.pro = tier in ("pro", "ultimate")
        self.ult = tier == "ultimate"
        self.lite = tier == "lite"
        self.cache = cache or {}
        self.render = render
        self.money_ranges = []
        self.defined = set()          # defined names, lower case
        self.wb = xlsxwriter.Workbook(path, {"strings_to_numbers": False, "strings_to_formulas": False,
                                             "strings_to_urls": False})
        self.fc = []                  # (sheet, a1) of all formula cells
        self.fmap = {}                # (sheet, a1) -> formula text
        self.out = {}                 # key -> (sheet, a1)   registry for tests
        self._fmt = {}
        self.ws = {}
        self.T = {}
        self.datefmt = "dd.mm.yyyy" if lang == "de" else "yyyy-mm-dd"
        self._formats()
        self.cff = {}
        self.TT = {}

    # ------------------------------------------------------------ small helpers
    def L(self, de, en):
        return de if self.lang == "de" else en

    def dtx(self, x):
        """Locale-independent date text (TEXT() with format codes breaks in German Excel: 'JJJJ' instead of 'yyyy')."""
        if self.lang == "de":
            return f'RIGHT("0"&DAY({x}),2)&"."&RIGHT("0"&MONTH({x}),2)&"."&YEAR({x})'
        return f'YEAR({x})&"-"&RIGHT("0"&MONTH({x}),2)&"-"&RIGHT("0"&DAY({x}),2)'

    def mtx(self, x):
        """Year-month text, locale independent."""
        return f'YEAR({x})&"-"&RIGHT("0"&MONTH({x}),2)'

    def t(self, key):
        v = LABELS[key]
        return v[0] if self.lang == "de" else v[1]

    def sname(self, key):
        v = SHEETS[key]
        return v[0] if self.lang == "de" else v[1]

    def sref(self, key):
        return f"'{self.sname(key)}'"

    def sref_name(self, key):
        return self.sref(key)

    def f(self, **kw):
        base = {"font_name": "Calibri", "font_size": 10, "valign": "vcenter"}
        base.update(kw)
        key = tuple(sorted(base.items()))
        if key not in self._fmt:
            self._fmt[key] = self.wb.add_format(base)
        return self._fmt[key]

    def add_sheet(self, key, tab=None):
        if key in self.ws:
            ws = self.ws[key]
        else:
            ws = self.wb.add_worksheet(self.sname(key))
            self.ws[key] = ws
            ws.hide_gridlines(2)
        if tab:
            ws.set_tab_color(tab)
        return ws

    def wf(self, ws, a1, formula, fmt=None, reg=None):
        name = ws.get_name()
        self.fc.append((name, a1))
        self.fmap[(name, a1)] = formula
        if reg:
            self.out[reg] = (name, a1)
        val = self.cache.get((name, a1))
        if val is None:
            ws.write_formula(a1, formula, fmt)
        else:
            ws.write_formula(a1, formula, fmt, val)

    # ------------------------------------------------------------ formats
    def _formats(self):
        f = self.f
        self.F = {
            "title": f(bold=True, font_size=20, font_color=C.WHITE, bg_color=C.NAVY, indent=1),
            "sub": f(font_size=10, font_color="#C9D8EA", bg_color=C.NAVY, indent=1, text_wrap=True),
            "demo": f(bold=True, font_color=C.WHITE, bg_color=C.AMBER, indent=1, text_wrap=True),
            "sec": f(bold=True, font_size=11, font_color=C.WHITE, bg_color=C.EMERALD, indent=1),
            "th": f(bold=True, font_color=C.WHITE, bg_color=C.NAVY, border=1, border_color=C.NAVY, text_wrap=True, align="center"),
            "th_calc": f(bold=True, font_color=C.WHITE, bg_color=TH_CALC, border=1, border_color=TH_CALC, text_wrap=True, align="center"),
            "thl": f(bold=True, font_color=C.WHITE, bg_color=C.NAVY, border=1, border_color=C.NAVY, text_wrap=True, align="left", indent=1),
            "lab": f(bold=True, font_color=C.NAVY, text_wrap=True, valign="top"),
            "txt": f(text_wrap=True, valign="top", font_color=C.INK),
            "small": f(font_size=9, font_color=C.GREY, text_wrap=True, valign="top"),
            "help": f(font_size=9, italic=True, font_color=C.GREY, text_wrap=True, valign="top"),
            "link": f(font_color="#1D5FA8", underline=1, bold=True),
            "navlink": f(font_color=C.EMERALD, underline=1, bold=True, font_size=10),
            "tot_l": f(bold=True, bg_color="#E6ECF2", top=1, bottom=1, top_color=C.NAVY, bottom_color=C.NAVY, indent=1),
            "k_lab": f(font_size=9, bold=True, font_color=C.GREY, bg_color=C.LIGHT, align="left", indent=1, valign="bottom", **CARD),
            "k_sub": f(font_size=8, font_color=C.GREY, bg_color=C.LIGHT, align="left", indent=1, valign="top", text_wrap=True, **CARD),
            "warn": f(bold=True, font_color="#7C2D12", bg_color=C.PALE_YEL, text_wrap=True, indent=1),
            "okbox": f(bold=True, font_color="#14532D", bg_color=C.PALE_GRN, text_wrap=True, indent=1),
            "red": self.wb.add_format({"bg_color": C.PALE_RED, "font_color": "#7F1D1D"}),
            "yel": self.wb.add_format({"bg_color": C.PALE_YEL, "font_color": "#78350F"}),
            "grn": self.wb.add_format({"bg_color": C.PALE_GRN, "font_color": "#14532D"}),
        }

    KINDS = {
        "id": ("General", "left"), "text": ("General", "left"), "wrap": ("General", "left"),
        "date": (None, "center"), "money": (MONEY, "right"), "qty": (QTY, "right"), "rate": ("#,##0.000000", "right"), "pct": ("0.0%", "center"),
        "int": ("0", "center"), "yn": ("General", "center"), "raw": ("@", "left"),
    }

    def kf(self, kind, **extra):
        calc = kind.startswith("c_")
        base = kind[2:] if calc else kind
        nf, al = self.KINDS[base]
        if nf is None:
            nf = self.datefmt
        d = {"border": 1, "border_color": C.MID, "num_format": nf, "align": al}
        if base == "wrap":
            d.update(text_wrap=True, valign="top")
        if calc:
            d.update(bg_color=C.LIGHT, font_color="#334155")
        else:
            d.update(locked=False)
        d.update(extra)
        return self.f(**d)

    def kfmt(self, nf):
        return self.f(bold=True, font_size=20, font_color=C.NAVY, bg_color=C.LIGHT, num_format=nf, indent=1, align="left", **CARD)

    def money_cf(self, ws, r1, c1, r2, c2, dec=2):
        """Currency display via conditional number formats (display only - no conversion). Applied at the end, when all cells are known."""
        self.money_ranges.append((ws, r1, c1, r2, c2, dec))

    def apply_money(self):
        """Percentages and counts inside a money range keep their own number format."""
        def is_money(ws, r, c):
            cell = ws.table.get(r, {}).get(c)
            nf = cell.format.num_format if cell is not None and getattr(cell, "format", None) else 0
            return not isinstance(nf, str) or nf in ("", "General") or "[Red]" in nf          # MONEY and KMONEY; plain formats are counts, years, percentages
        for ws, r1, c1, r2, c2, dec in self.money_ranges:
            wanted = [[is_money(ws, r, c) for c in range(c1, c2 + 1)] for r in range(r1, r2 + 1)]
            if dec == 0 or all(map(all, wanted)):                                             # dashboard cards say themselves that they show money
                self._money(ws, r1, c1, r2, c2, dec)
                continue
            for r, row in enumerate(wanted, r1):
                start = None
                for c, good in enumerate([*row, False], c1):
                    if good and start is None:
                        start = c
                    elif not good and start is not None:
                        self._money(ws, r, start, r, c - 1, dec)
                        start = None

    def _money(self, ws, r1, c1, r2, c2, dec):
        for code, (de_nf, en_nf) in C.CURRENCIES.items():
            nf = de_nf if self.lang == "de" else en_nf
            if dec == 0:
                nf = nf.replace(".00", "")
            key = (code, dec)
            if key not in self.cff:
                self.cff[key] = self.wb.add_format({"num_format": nf})
            ws.conditional_format(r1, c1, r2, c2, {"type": "formula", "criteria": f'=BC_Cur="{code}"',
                                                   "format": self.cff[key]})

    # ------------------------------------------------------------ page furniture
    def banner(self, ws, ncols, title, subtitle=None, height=34, sub_height=34):
        ws.set_row(0, height)
        ws.merge_range(0, 0, 0, ncols - 1, title, self.F["title"])
        if subtitle is not None:
            ws.set_row(1, sub_height)
            ws.merge_range(1, 0, 1, ncols - 1, subtitle, self.F["sub"])

    def nav(self, ws, row, links, col=0):
        """links: list of sheet keys -> hyperlink row (row 0-based)."""
        c = col
        for k in links:
            if k not in self.ws:
                continue
            label = ("⌂ " if k == "start" else "→ ") + self.sname(k)
            ws.write_url(row, c, f"internal:{self.sref(k)}!A1", self.F["navlink"], label)
            c += 1

    def page(self, ws, landscape=True, fit=(1, 0), repeat=None, area=None):
        ws.set_paper(9)
        if landscape:
            ws.set_landscape()
        ws.set_margins(0.4, 0.4, 0.55, 0.55)
        ws.fit_to_pages(*fit)
        if repeat is not None:
            ws.repeat_rows(*repeat)
        if area is not None:
            ws.print_area(*area)
        ws.set_footer(f"&L&8{C.PRODUCT} {C.TIER_NAME[self.tier]} v{C.VERSION} · {C.BRAND}&R&8&P / &N")

    def protect(self, ws):
        """Sheet protection WITHOUT password (accident protection, not security)."""
        ws.protect("", {"objects": False, "scenarios": False, "format_columns": True, "format_rows": True,
                        "select_locked_cells": True, "select_unlocked_cells": True})

    # ------------------------------------------------------------ KPI card
    def card(self, ws, r, c1, c2, label, formula, nf, sub, reg=None, money=False):
        ws.set_row(r, 18)
        ws.merge_range(r, c1, r, c2, label, self.F["k_lab"])
        k = self.kfmt(nf)
        ws.merge_range(r + 1, c1, r + 2, c2, "", k)
        a1 = xl_rowcol_to_cell(r + 1, c1)
        self.wf(ws, a1, formula, k, reg=reg)
        ws.merge_range(r + 3, c1, r + 3, c2, sub, self.F["k_sub"])
        if money:
            self.money_cf(ws, r + 1, c1, r + 2, c2, dec=0)

    # ------------------------------------------------------------ tables
    def table(self, ws, T, rows, min_rows=1, widths=True, money_cf=True):
        rows = rows or []
        n = max(len(rows), min_rows)
        T.nrows = n
        first, last = T.top + 1, T.top + n
        cols = []
        for col in T.cols:
            d = {"header": T.h(col.key), "header_format": self.F["th_calc" if col.kind.startswith("c_") else "th"]}
            if col.f:
                d["formula"] = col.f(T)
            cols.append(d)
        ws.add_table(T.top, T.left, last, T.left + len(T.cols) - 1,
                     {"name": T.name, "columns": cols, "style": None, "autofilter": True})
        ws.set_row(T.top, 32)
        for j, col in enumerate(T.cols):
            if widths:
                ws.set_column(T.left + j, T.left + j, col.width)
            fmt = self.kf(col.kind)
            for i in range(n):
                rec = rows[i] if i < len(rows) else None
                cell = xl_rowcol_to_cell(first + i, T.left + j)
                if col.f:
                    self.wf(ws, cell, col.f(T), fmt)
                    continue
                v = rec.get(col.key) if rec else None
                if v is None or v == "":
                    ws.write_blank(cell, None, fmt)
                elif isinstance(v, (dt.date, dt.datetime)):
                    d = v if isinstance(v, dt.datetime) else dt.datetime.combine(v, dt.time())
                    ws.write_datetime(cell, d, fmt)
                elif isinstance(v, bool):
                    ws.write_string(cell, self.t("yes") if v else self.t("no"), fmt)
                elif isinstance(v, (int, float)):
                    ws.write_number(cell, v, fmt)
                else:
                    ws.write_string(cell, str(v), fmt)
        # data validation per input column
        for j, col in enumerate(T.cols):
            if col.dv:
                spec = col.dv(self, T) if callable(col.dv) else dict(col.dv)
                ws.data_validation(first, T.left + j, last, T.left + j, spec)
            if money_cf and col.kind in ("money", "c_money"):
                self.money_cf(ws, first, T.left + j, last, T.left + j)
        self.T[T.name] = T
        return first, last

    # ------------------------------------------------------------ validation helpers
    def dv_list(self, name, warn=True, title=None, msg=None):
        d = {"validate": "list", "source": f"={name}", "error_type": "warning" if warn else "stop",
             "error_title": self.L("Nicht in der Liste", "Not in list"),
             "error_message": self.L("Der Wert steht nicht in der Liste (Blatt „Einstellungen“ bzw. Stammdaten). Trotzdem verwenden?",
                                     "The value is not in the list (Settings / master data). Use it anyway?")}
        if not warn:
            d["error_message"] = self.L("Bitte einen Wert aus der Liste wählen.", "Please choose a value from the list.")
        if title:
            d.update({"input_title": title, "input_message": msg or ""})
        return d

    def dv_date(self):
        return {"validate": "date", "criteria": "between", "minimum": dt.date(2000, 1, 1), "maximum": dt.date(2100, 12, 31),
                "error_title": self.L("Ungültiges Datum", "Invalid date"),
                "error_message": self.L("Bitte ein gültiges Datum (2000–2100) eingeben.", "Please enter a valid date (2000–2100).")}

    def dv_dec(self, lo=-1e9, hi=1e9, title=None, msg=None):
        d = {"validate": "decimal", "criteria": "between", "minimum": lo, "maximum": hi,
             "error_title": self.L("Ungültiger Wert", "Invalid value"),
             "error_message": self.L("Bitte eine Zahl im zulässigen Bereich eingeben.", "Please enter a number in the allowed range.")}
        if title:
            d.update({"input_title": title, "input_message": msg or ""})
        return d

    def dv_pct(self):
        return {"validate": "decimal", "criteria": "between", "minimum": 0, "maximum": 1,
                "error_title": self.L("Ungültige Prozentangabe", "Invalid percentage"),
                "error_message": self.L("Bitte einen Wert von 0 % bis 100 % eingeben.", "Please enter a value from 0% to 100%.")}

    def dv_rate(self):
        """Tax rates: between 0 and the limit from the settings sheet."""
        return {"validate": "decimal", "criteria": "between", "minimum": 0, "maximum": "=BC_MaxRate",
                "error_title": self.L("Ungültiger Steuersatz", "Invalid tax rate"),
                "error_message": self.L("Zulässig sind 0 % bis zum Höchstsatz im Blatt „Einstellungen“ (Beispiel: 19 %).",
                                        "Allowed: 0% up to the maximum rate on the Settings sheet (example: 19%).")}

    def dv_unique(self, name, first_cell):
        return {"validate": "custom", "value": f"=COUNTIF({name},{first_cell})=1",
                "error_title": self.L("Doppelte ID", "Duplicate ID"),
                "error_message": self.L("Diese ID gibt es schon. Bitte eine eindeutige ID vergeben.", "This ID already exists. Please use a unique ID.")}

    # ------------------------------------------------------------ chart helpers
    def _static_title(self, title_ref):
        # Chart titles linked to cells have no cached text in the file (shown as 0 by LibreOffice); use the literal part as static text.
        import re
        m = re.match(r"^=(?:'([^']+)'|([^!]+))!\$?([A-Z]+)\$?(\d+)$", title_ref)
        if not m:
            return title_ref
        f = self.fmap.get((m.group(1) or m.group(2), f"{m.group(3)}{m.group(4)}"), "")
        lit = re.match(r'^="([^"]*)"', f)
        return lit.group(1).strip().rstrip("(").strip() if lit else title_ref

    def style_chart(self, ch, title_ref, w, h, legend=True, money_axis=True):
        title_ref = self._static_title(title_ref)
        ch.set_title({"name": title_ref, "name_font": {"size": 11, "bold": True, "color": C.INK}})
        if legend:
            ch.set_legend({"position": "bottom", "font": {"size": 9}})
        else:
            ch.set_legend({"none": True})
        ch.set_size({"width": w, "height": h})
        ch.set_chartarea({"border": {"color": C.MID}})
        ch.set_plotarea({"layout": {"x": 0.1, "y": 0.16, "width": 0.86, "height": 0.6}} if legend else {})

    def define_name(self, name, formula):
        """Excel refuses a workbook in which one name is defined twice; LibreOffice does not notice it."""
        if name.lower() in self.defined:
            raise ValueError(f"name defined twice: {name}")
        self.defined.add(name.lower())
        self.wb.define_name(name, formula)

    def month_name(self, m):
        """Formula text: name of month m (1-12) of the fiscal year."""
        names = ",".join(f'"{x}"' for x in self.months())
        return f"INDEX({{{names}}},MONTH(EDATE(BC_FYStart,{m - 1})))"

    def months(self):
        return self.L(["Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez"],
                      ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"])
