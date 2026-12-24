"""V4 dashboards: four genuinely different dashboards (Lite / Basic / Professional / Ultimate).
Cards that only link to an already tested cell are registered as dash_<key>; the test run checks them against the source value."""
import v6

import config as C
import fw
from core import cash_net, expenses, revenue


def ref(b, key):
    sh, a1 = b.out[key]
    return f"'{sh}'!{a1}"


def grid(b, ws, r0, cards, groups=()):
    """cards: (label, formula, numfmt, sub, reg, money). 4 per row, each 3 columns wide, 5 rows high. groups: (German, English) headings, one per row of cards,
    written into the empty row above it."""
    for i, texts in enumerate(groups):
        ws.set_row(r0 + 5 * i - 1, 26)
        ws.write(r0 + 5 * i - 1, 0, b.L(*texts), b.f(bold=True, font_size=11, font_color=C.NAVY, valign="vcenter"))
    for i, (lab, f, nf, sub, reg, money) in enumerate(cards):
        r, c = r0 + 5 * (i // 4), 3 * (i % 4)
        b.card(ws, r, c, c + 2, lab, f, nf, sub, reg=reg, money=money)
    return r0 + 5 * ((len(cards) + 3) // 4)


def head(b, ws, title_de, title_en, sub_de, sub_en, nav):
    b.banner(ws, 12, b.L(title_de, title_en), b.L(sub_de, sub_en))
    b.nav(ws, 2, nav)
    ws.set_column(0, 11, 14)
    info = b.f(font_size=9, font_color=C.GREY, italic=True)
    b.wf(ws, "A4", f'="{b.L("Berichtsjahr", "Reporting year")} "&BC_Year&"  ·  {b.L("Stichtag", "As-of date")} "&{b.dtx("BC_AsOf")}&"  ·  {b.L("Währung", "Currency")} "&BC_Cur&" ({b.L("nur Anzeige, keine Umrechnung", "display only, no conversion")})"&IF(BC_AsOf>BC_FYEnd,"  ·  ⚠ {b.L("Stichtag nach Ende des Berichtsjahres: Einstellungen prüfen", "as-of date after the end of the reporting year: check settings")}","")', info)


def dq_box(b, ws, r, c1=6, c2=11):
    ws.merge_range(r, c1, r + 3, c2, "", b.F["okbox"])
    b.wf(ws, fw.xl_rowcol_to_cell(r, c1), f'=IF(dq_Total=0,"✔ {b.L("Datenqualität: keine Auffälligkeiten", "Data quality: no findings")}","⚠ {b.L("Datenqualität", "Data quality")}: "&dq_Total&" {b.L("Hinweise – Blatt „Datenqualität“ prüfen", "findings – see sheet “Data Quality”")}")',
         b.f(bold=True, font_color="#7C2D12", bg_color=C.PALE_YEL, text_wrap=True, indent=1, valign="vcenter"))
    ws.conditional_format(r, c1, r + 3, c2, {"type": "formula", "criteria": "=dq_Total=0", "format": b.F["grn"]})


def chart_month(b, ws, row, col, w=596, h=300):
    ana = b.sref("ana")
    t1, _ = b.chart_title_cells
    ch = b.wb.add_chart({"type": "column"})
    ch.add_series({"name": b.L("Umsatz netto", "Revenue net"), "categories": f"={ana}!$A$6:$A$17", "values": f"={ana}!$B$6:$B$17", "fill": {"color": C.EMERALD}, "gap": 80})
    ch.add_series({"name": b.L("Ausgaben netto", "Expenses net"), "categories": f"={ana}!$A$6:$A$17", "values": f"={ana}!$C$6:$C$17", "fill": {"color": C.NAVY2}})
    b.style_chart(ch, f"={ana}!${t1[0]}${t1[1:]}", w, h)
    ch.set_y_axis({"num_format": "#,##0", "major_gridlines": {"visible": True, "line": {"color": C.MID}}, "num_font": {"size": 9}})
    ch.set_x_axis({"num_font": {"size": 9}})
    ws.insert_chart(row, col, ch, {"x_offset": 4, "y_offset": 6})


def chart_cat(b, ws, row, col, w=596, h=300):
    ana = b.sref("ana")
    _, t2 = b.chart_title_cells
    a, z = b.cat_chart_rows
    c2 = b.wb.add_chart({"type": "bar"})
    c2.add_series({"name": b.L("Ausgaben", "Expenses"), "categories": f"={ana}!$A${a + 1}:$A${z + 2}", "values": f"={ana}!$B${a + 1}:$B${z + 2}", "fill": {"color": C.NAVY2}, "gap": 50})
    b.style_chart(c2, f"={ana}!${t2[0]}${t2[1:]}", w, h, legend=False)
    c2.set_x_axis({"num_format": "#,##0", "major_gridlines": {"visible": True, "line": {"color": C.MID}}, "num_font": {"size": 9}})
    c2.set_y_axis({"reverse": True, "interval_unit": 1, "num_font": {"size": 8}})
    ws.insert_chart(row, col, c2, {"x_offset": 14, "y_offset": 6})


def chart_data_block(b, ws, col, title, rows):
    """Small visible helper table to the right of the dashboard (chart sources). rows: list of (label_formula_or_text, value_formula)."""
    ws.set_column(col, col, 16)
    ws.set_column(col + 1, col + 1, 14)
    ws.write(4, col, title, b.F["small"])
    money = b.f(font_size=8, font_color=C.GREY, num_format="#,##0")
    for i, (lab, f) in enumerate(rows):
        ws.write(5 + i, col, lab, b.F["small"])
        b.wf(ws, fw.xl_rowcol_to_cell(5 + i, col + 1), f, money)
    return "=" + b.sref("dash") + f"!${fw.xl_col_to_name(col)}$6:${fw.xl_col_to_name(col)}${5 + len(rows)}", f"={b.sref('dash')}!${fw.xl_col_to_name(col + 1)}$6:${fw.xl_col_to_name(col + 1)}${5 + len(rows)}"


def finish(b, ws, last_row=60):
    b.page(ws, landscape=b.tier == "lite", fit=(1, 1), area=(0, 0, last_row, 11))
    b.protect(ws)


def build(b):
    S = b.L
    ws = b.add_sheet("dash", C.EMERALD)
    FY, YTD = ("BC_FYStart", "BC_FYEnd"), ("BC_FYStart", "BC_YTD")
    nd = S("nicht definiert", "not defined")
    cash = f"=IF(BC_AsOf<BC_OpenDate,BC_Open,BC_Open+({cash_net(b, 'BC_OpenDate', 'BC_AsOf')}))"
    c_rev_ytd = (S("UMSATZ – IST BIS STICHTAG", "REVENUE – ACTUAL TO AS-OF"), f"={revenue(b, *YTD)}", "#,##0", S("netto · Jahresbeginn bis Stichtag", "net · year start to as-of date"), "rev_ytd", True)
    c_exp_ytd = (S("AUSGABEN – IST BIS STICHTAG", "EXPENSES – ACTUAL TO AS-OF"), f"={expenses(b, *YTD)}", "#,##0", S("netto · Jahresbeginn bis Stichtag", "net · year start to as-of date"), "exp_ytd", True)
    c_sur_ytd = (S("ÜBERSCHUSS – IST BIS STICHTAG", "SURPLUS – ACTUAL TO AS-OF"), f"={revenue(b, *YTD)}-{expenses(b, *YTD)}", "#,##0", S("Umsatz minus Ausgaben, netto", "revenue minus expenses, net"), "sur_ytd", True)
    c_cash = (S("KASSENBESTAND ZUM STICHTAG", "CASH POSITION AT AS-OF DATE"), cash, "#,##0", S("Anfangsbestand + Cashflow (kein Prognosewert)", "opening balance + cash flow (not a forecast)"), "cash", True)
    c_mar = (S("UMSATZRENDITE – IST BIS STICHTAG", "RETURN ON REVENUE – ACTUAL TO AS-OF"),
             f'=IF(({revenue(b, *YTD)})=0,"{nd}",(({revenue(b, *YTD)})-({expenses(b, *YTD)}))/({revenue(b, *YTD)}))', "0.0%",
             S("Überschuss ÷ Umsatz (bei Umsatz 0: nicht definiert)", "surplus ÷ revenue (not defined when revenue is 0)"), "margin_ytd", False)

    def link(lab_de, lab_en, key, nf, sub_de, sub_en, money=False):
        return (S(lab_de, lab_en), f"={ref(b, key)}", nf, S(sub_de, sub_en), "dash_" + key, money)

    if b.tier == "lite":
        head(b, ws, "Dashboard", "Dashboard", "Einfache Übersicht: Einnahmen, Ausgaben, Überschuss und Kassenbestand. Werte sind Formeln.",
             "Simple overview: income, expenses, surplus and cash. Values are formulas.", ["start", "inc", "exp", "ana", "set"])
        r = grid(b, ws, 5, [c_rev_ytd, c_exp_ytd, c_sur_ytd, c_cash])
        b.card(ws, r, 0, 2, *c_mar[:1], c_mar[1], c_mar[2], c_mar[3], reg=c_mar[4])
        dq_box(b, ws, r, 3, 8)
        ws.merge_range(r, 9, r + 3, 11, S("Mehr Funktionen? Basic: Jahresvergleich, Budget, Fixkosten, Ziele. Details im Blatt Start.", "Need more? Basic adds year comparison, budget, fixed costs and goals. See the Start sheet."),
                       b.f(font_size=9, italic=True, font_color=C.NAVY, bg_color=C.PALE_GRN, text_wrap=True, indent=1, valign="vcenter"))
        chart_month(b, ws, r + 5, 0, 760, 320)
        finish(b, ws, r + 22)
        return ws

    if b.tier == "basic":
        head(b, ws, "Dashboard", "Dashboard", "Kennzahlen mit Zeitraum, Fixkosten, Budget und Ziele. Werte sind Formeln – Eingaben auf den Datenblättern.",
             "KPIs with period, fixed costs, budget and goals. Values are formulas – enter data on the ledger sheets.", ["start", "inc", "exp", "fix", "bbud", "sgoal", "ana"])
        cards = [
            (S("UMSATZ – GESAMTES JAHR", "REVENUE – FULL YEAR"), f"={revenue(b, *FY)}", "#,##0", S("netto · ganzes Geschäftsjahr", "net · full fiscal year"), "rev_fy", True), c_rev_ytd,
            (S("AUSGABEN – GESAMTES JAHR", "EXPENSES – FULL YEAR"), f"={expenses(b, *FY)}", "#,##0", S("netto · ganzes Geschäftsjahr", "net · full fiscal year"), "exp_fy", True), c_exp_ytd,
            (S("ÜBERSCHUSS – GESAMTES JAHR", "SURPLUS – FULL YEAR"), f"={revenue(b, *FY)}-{expenses(b, *FY)}", "#,##0", S("Umsatz minus Ausgaben, netto", "revenue minus expenses, net"), "sur_fy", True), c_sur_ytd,
            (S("UMSATZ – VORJAHR (GANZ)", "REVENUE – PRIOR YEAR (FULL)"), f"={revenue(b, 'BC_PYStart', 'BC_PYEnd')}", "#,##0", S("netto · volles Vorjahr", "net · full prior year"), "rev_py", True), c_cash,
            c_mar,
            link("FIXKOSTEN JE MONAT", "FIXED COSTS PER MONTH", "fix_month", "#,##0", "netto · aktive Posten zum Stichtag", "net · active items at as-of date", True),
            link("SPARZIELE – FORTSCHRITT", "GOALS – PROGRESS", "sgoal_prog", "0.0%", "erreicht ÷ Ziel, je Ziel max. 100 %", "achieved ÷ target, each goal max 100%"),
            link("UMSATZ VS. VORJAHR", "REVENUE VS PRIOR YEAR", "yc_rev_chg", "0.0%", "Berichtsjahr gegen Vorjahr (volle Jahre)", "reporting year vs prior year (full years)"),
        ]
        r = grid(b, ws, 5, cards)
        chart_month(b, ws, r, 0)
        chart_cat(b, ws, r, 6)
        dq_box(b, ws, r + 16, 0, 11)
        finish(b, ws, r + 20)
        return ws

    # ---- Professional and Ultimate
    pro_cards = [
        c_rev_ytd, c_exp_ytd, c_sur_ytd, c_cash, c_mar,
        link("OFFENE FORDERUNGEN", "OPEN RECEIVABLES", "rec_open", "#,##0", "brutto · zum Stichtag", "gross · at as-of date", True),
        link("DAVON ÜBERFÄLLIG", "OF WHICH OVERDUE", "rec_overdue", "#,##0", "brutto · Fälligkeit vor Stichtag", "gross · due before as-of date", True),
        link("OFFENE VERBINDLICHKEITEN", "OPEN PAYABLES", "pab_open", "#,##0", "brutto · zum Stichtag", "gross · at as-of date", True),
        link("LIQUIDITÄT NETTO", "NET LIQUIDITY", "liq_net", "#,##0", "Kasse + Forderungen − Verbindlichkeiten", "cash + receivables − payables", True),
        link("FORDERUNGEN FÄLLIG ≤ 30 TAGE", "RECEIVABLES DUE ≤ 30 DAYS", "liq_rec30", "#,##0", "erwartete Zahlungseingänge laut Fälligkeit", "expected inflows by due date", True),
        link("ZAHLUNGEN FÄLLIG ≤ 30 TAGE", "PAYMENTS DUE ≤ 30 DAYS", "liq_pay30", "#,##0", "Auszahlungen laut Fälligkeit", "outflows by due date", True),
        link("STEUERSALDO – GESAMTES JAHR", "TAX BALANCE – FULL YEAR", "taxbal_fy", "#,##0", "Übersicht, keine Steuerberatung", "overview, not tax advice", True),
    ]
    if b.tier == "pro":
        head(b, ws, "Dashboard", "Dashboard", "Ergebnis, Forderungen, Verbindlichkeiten und Liquidität auf einen Blick. Werte sind Formeln.",
             "Results, receivables, payables and liquidity at a glance. Values are formulas.", ["start", "inv", "rec", "liq", "rep", "ana", "pab"])
        r = grid(b, ws, v6.alert_panel(b, ws, 5), pro_cards, (("Ergebnis und Kasse", "Result and cash"), ("Rendite und offene Posten", "Return and open items"), ("Liquidität und Steuern", "Liquidity and taxes")))
        a_lab = [S("nicht fällig", "not due"), "1–30", "31–60", "61–90", "> 90"]
        rows = [(a_lab[i], f"={ref(b, f'rec_b{i}')}") for i in range(5)]
        cats, vals = chart_data_block(b, ws, 13, S("Chartdaten: Altersstruktur Forderungen", "Chart data: receivables aging"), rows)
        chart_month(b, ws, r, 0, 596, 300)
        ch = b.wb.add_chart({"type": "column"})
        ch.add_series({"name": S("Offene Forderungen", "Open receivables"), "categories": cats, "values": vals, "fill": {"color": C.EMERALD}, "gap": 60})
        b.style_chart(ch, f"={b.sref('ana')}!{b.chart_title_cells[0]}", 596, 300, legend=False)
        ch.set_title({"name": S("Altersstruktur offene Forderungen", "Receivables aging"), "name_font": {"size": 11, "bold": True, "color": C.INK}})
        ch.set_y_axis({"num_format": "#,##0", "major_gridlines": {"visible": True, "line": {"color": C.MID}}})
        ws.insert_chart(r, 6, ch, {"x_offset": 14, "y_offset": 6})
        dq_box(b, ws, r + 16, 0, 11)
        finish(b, ws, r + 20)
        return ws

    # ---- Ultimate: all central KPIs
    head(b, ws, "Management-Dashboard", "Management Dashboard", "Alle zentralen Kennzahlen: Ergebnis, Liquidität, Forderungen, Prognose, Break-even, Lager und Ziele. Werte sind Formeln.",
         "All central KPIs: results, liquidity, receivables, forecast, break-even, stock and goals. Values are formulas.", ["start", "rep", "liq", "fc", "kpi", "be", "goal", "proj", "ana"])
    ult = pro_cards[:8] + [
        link("PROGNOSE: TIEFSTER KASSENBESTAND", "FORECAST: LOWEST CASH", "fc_min", "#,##0", "12-Monats-Prognose laut Annahmen (keine Garantie)", "12-month forecast per assumptions (no guarantee)", True),
        link("ERSTER NEGATIVER MONAT", "FIRST NEGATIVE MONTH", "fc_firstneg", "General", "„keiner“ = im Prognosezeitraum nicht negativ", "“none” = not negative within the forecast", False),
        link("LIQUIDITÄTSREICHWEITE", "CASH RUNWAY", "h_runway", "0.0", "Monate · Kasse ÷ Netto-Abfluss (Ø 3 Monate)", "months · cash ÷ net outflow (avg. of 3 months)", False),
        link("DSO (FORDERUNGSLAUFZEIT, 90 TAGE)", "DSO (DAYS OUTSTANDING, 90 DAYS)", "h_dso", "0.0", "Tage · offen ÷ Rechnungen der letzten 90 Tage", "days · open ÷ invoices of the last 90 days", False),
        link("FIXKOSTEN JE MONAT", "FIXED COSTS PER MONTH", "fix_month", "#,##0", "netto · aktive Posten", "net · active items", True),
        link("SICHERHEITSABSTAND BREAK-EVEN", "BREAK-EVEN SAFETY MARGIN", "be_safety", "0.0%", "Abstand der Planmenge zur Gewinnschwelle", "distance of planned volume to break-even", False),
        link("LAGERWERT (EINSTAND)", "STOCK VALUE (COST)", "kpi_vst", "#,##0", "Bestand × Einstandspreis", "stock × cost price", True),
        link("KONZENTRATION GRÖSSTER KUNDE", "TOP-CUSTOMER CONCENTRATION", "kpi_conc", "0.0%", "Anteil am Umsatz aller Kunden, ganzes Jahr", "share of revenue of all customers, full year", False),
        link("UMSATZWACHSTUM", "REVENUE GROWTH", "kpi_growth", "0.0%", "bis Stichtag gegen denselben Zeitraum im Vorjahr", "to as-of date vs same period last year", False),
        link("UMSATZ VS. VORJAHR", "REVENUE VS PRIOR YEAR", "yc_rev_chg", "0.0%", "Berichtsjahr gegen Vorjahr, je volles Jahr", "reporting year vs prior year, full years each", False),
        link("ZIEL 1 – ERREICHUNG", "GOAL 1 – ACHIEVEMENT", "goal0_pct", "0.0%", "Ist bis Stichtag ÷ Jahresziel (kein Hochrechnungswert)", "actual to as-of ÷ annual goal (not extrapolated)", False),
        link("SPARZIELE – FORTSCHRITT", "GOALS TRACKER – PROGRESS", "sgoal_prog", "0.0%", "erreicht ÷ Ziel, je Ziel max. 100 %", "achieved ÷ target, each goal max 100%", False),
    ]
    r = grid(b, ws, v6.alert_panel(b, ws, 5), ult, (("Ergebnis und Kasse", "Result and cash"), ("Rendite und offene Posten", "Return and open items"), ("Liquidität und Ausblick", "Liquidity and outlook"),
                                                        ("Kosten und Risiken", "Costs and risks"), ("Wachstum und Ziele", "Growth and goals")))
    # not "+1": the chart would store that text as a number, and Excel reports the whole file as damaged
    fc_rows = [(f"M{i}", f"={ref(b, f'fc{i}_cash')}") for i in range(1, 13)]
    cats, vals = chart_data_block(b, ws, 13, S("Chartdaten: Prognose Kassenbestand", "Chart data: forecast cash"), fc_rows)
    a_lab = [S("nicht fällig", "not due"), "1–30", "31–60", "61–90", "> 90"]
    ar_rows = [(a_lab[i], f"={ref(b, f'rec_b{i}')}") for i in range(5)]
    for i, (lab, f) in enumerate(ar_rows):
        ws.write(19 + i, 13, lab, b.F["small"])
        b.wf(ws, fw.xl_rowcol_to_cell(19 + i, 14), f, b.f(font_size=8, font_color=C.GREY, num_format="#,##0"))
    sn = b.sref("dash")
    chart_month(b, ws, r, 0, 596, 290)
    ln = b.wb.add_chart({"type": "line"})
    ln.add_series({"name": S("Kassenbestand (Prognose)", "Cash (forecast)"), "categories": cats, "values": vals, "line": {"color": C.EMERALD, "width": 2.5}, "marker": {"type": "circle", "size": 5}})
    b.style_chart(ln, "", 596, 290, legend=False)
    ln.set_title({"name": S("12-Monats-Prognose Kassenbestand", "12-month cash forecast"), "name_font": {"size": 11, "bold": True, "color": C.INK}})
    ln.set_y_axis({"num_format": "#,##0", "major_gridlines": {"visible": True, "line": {"color": C.MID}}})
    ws.insert_chart(r, 6, ln, {"x_offset": 14, "y_offset": 6})
    ag = b.wb.add_chart({"type": "column"})
    ag.add_series({"name": S("Offene Forderungen", "Open receivables"), "categories": f"={sn}!$N$20:$N$24", "values": f"={sn}!$O$20:$O$24", "fill": {"color": C.NAVY2}, "gap": 60})
    b.style_chart(ag, "", 596, 290, legend=False)
    ag.set_title({"name": S("Altersstruktur offene Forderungen", "Receivables aging"), "name_font": {"size": 11, "bold": True, "color": C.INK}})
    ag.set_y_axis({"num_format": "#,##0", "major_gridlines": {"visible": True, "line": {"color": C.MID}}})
    ws.insert_chart(r + 16, 0, ag, {"x_offset": 4, "y_offset": 6})
    chart_cat(b, ws, r + 16, 6, 596, 290)
    dq_box(b, ws, r + 32, 0, 11)
    finish(b, ws, r + 36)
    return ws
