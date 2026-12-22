"""Company health and early-warning system (Professional and Ultimate).

No IFERROR: every division is guarded explicitly, so real errors stay visible.
"""
from v4 import sheet_head

import config as C
import fw
from core import cash_in, cash_out, expenses, revenue


def box(b, **kw):
    base = {"border": 1, "border_color": C.MID, "bg_color": C.LIGHT}
    base.update(kw)
    return b.f(**base)


def build_health(b):
    L = b.L
    ws = sheet_head(b, "health", C.EMERALD, "Unternehmensgesundheit und Frühwarnsystem", "Company Health and Early Warnings",
                    "Liquiditätsreichweite, Zahlungsziele, Abhängigkeiten und Warnungen zum Stichtag. Grenzwerte sind gelb und änderbar. Orientierungshilfe, keine Beratung.",
                    "Cash runway, payment periods, concentration and warnings at the as-of date. Thresholds are yellow and editable. Guidance only, not advice.",
                    6, nav=("start", "dash", "liq", "rec"))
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
    for j, h in enumerate([L("Frühwarnsystem", "Early-warning system"), L("Grenzwert", "Threshold"), "Status", L("Was tun?", "What to do?"), L("Rang", "Rank"), L("Kurztext", "Short text")]):
        ws.write(r, j, h, F["th"])
    warn, ok = L("WARNUNG", "WARNING"), "OK"
    def out(key):
        return "'{}'!{}".format(*b.out[key])
    c3, cy3 = expenses(b, s3, e3), expenses(b, "(EOMONTH(BC_AsOf,-16)+1)", "EOMONTH(BC_AsOf,-13)")
    warnings = [  # key, label, threshold, number format, condition, advice, short text; order = priority on the dashboard
        ("w_cover", L("Bestand deckt Fälligkeiten der nächsten 30 Tage weniger als (Faktor)", "Cash covers payables due in 30 days less than (factor)"), 1.0, "0.0",
         lambda t: f"AND({liq}!B11>0,{liq}!B5<{liq}!B11*{t})", L("Zahlungsreihenfolge planen, mit Lieferanten sprechen.", "Plan payment order, talk to suppliers."),
         L("Bestand deckt die nächsten 30 Tage nicht", "Cash does not cover the next 30 days")),
        ("w_runway", L("Liquiditätsreichweite unter (Monate)", "Cash runway below (months)"), 3, "0.0",
         lambda t: f"AND(ISNUMBER({cells['h_runway']}),N({cells['h_runway']})<{t})",
         L("Einzahlungen beschleunigen, Ausgaben prüfen, Finanzierung früh klären.", "Speed up collections, review costs, arrange funding early."), L("Liquidität reicht nur kurz", "Short cash runway")),
        ("w_ctrl", L("Bankabgleich: Differenz zwischen Bankdaten und Buchungen über", "Bank reconciliation: difference between bank data and ledgers above"), 0.0, "0.00",
         lambda t: f"ABS({out('bx_diff')})>{t}", L("Blatt Bankauswertung öffnen und die Differenz klären.", "Open the Bank Analysis sheet and clarify the difference."), L("Bankabgleich geht nicht auf", "Bank reconciliation does not match")),
        ("w_overdue", L("Überfällige Forderungen über", "Overdue receivables above"), 0.25, "0%",
         lambda t: f"{cells['h_overdue']}>{t}", L("Mahnübersicht öffnen und nachfassen.", "Open the dunning overview and follow up."), L("Viele überfällige Forderungen", "Many overdue receivables")),
        ("w_margin", L("Ergebnismarge unter", "Profit margin below"), 0.0, "0%",
         lambda t: f"AND(ISNUMBER({cells['h_margin']}),N({cells['h_margin']})<{t})", L("Preise und größte Kostenarten prüfen.", "Review prices and the largest cost categories."), L("Ergebnismarge zu niedrig", "Profit margin too low")),
        ("w_budget", L("Budget bis Stichtag überschritten um mehr als", "Budget to date exceeded by more than"), 0.1, "0%",
         lambda t: f"AND({out('bud_plan_ytd')}>0,{out('bud_var_ytd')}>{out('bud_plan_ytd')}*{t})", L("Blatt Budget: Kategorien mit Status „Über Budget“ prüfen.", "Budget sheet: review categories with status “Over budget”."), L("Budget überschritten", "Budget exceeded")),
        ("w_cost", L("Ausgaben der letzten 3 vollen Monate höher als im Vorjahreszeitraum um mehr als", "Expenses of the last 3 full months above the same period last year by more than"), 0.2, "0%",
         lambda t: f"AND(({cy3})>0,({c3})>({cy3})*(1+{t}))", L("Kostenarten im Blatt Auswertung vergleichen, Verträge prüfen.", "Compare cost categories on the Analysis sheet, review contracts."), L("Ausgaben steigen deutlich", "Expenses are rising")),
        ("w_fix", L("Monatliche Fixkosten (brutto) über diesem Anteil der Ø Einzahlungen", "Monthly fixed costs (gross) above this share of avg. cash in"), 0.5, "0%",
         lambda t: f"AND({out('fix_month_gross')}>0,{out('fix_month_gross')}>{cells['h_in3']}*{t})", L("Fixkosten prüfen, kündbare Verträge beenden.", "Review fixed costs, cancel contracts you do not need."), L("Fixkosten binden zu viel Liquidität", "Fixed costs tie up too much cash")),
        ("w_top1", L("Größter Kunde über", "Largest customer above"), 0.4, "0%",
         lambda t: f"AND(ISNUMBER({cells['h_top1']}),N({cells['h_top1']})>{t})", L("Abhängigkeit verringern, weitere Kunden aufbauen.", "Reduce dependency, win more customers."), L("Abhängig von einem Kunden", "Dependent on one customer")),
        ("w_bank", L("Nicht zugeordnete Bankumsätze über (Anzahl)", "Unassigned bank transactions above (count)"), 0, "0",
         lambda t: f"{out('bx_n_open')}>{t}", L("Im Import-Assistenten zuordnen oder von Hand erfassen.", "Assign in the Import Assistant or record by hand."), L("Bankumsätze noch nicht zugeordnet", "Bank transactions not assigned yet")),
    ]
    first = r + 2
    helper = box(b, num_format="0", font_color=C.GREY)
    for i, (key, label, threshold, nf, cond, hint, short) in enumerate(warnings):
        x = first + i
        ws.write(x - 1, 0, label, txt)
        ws.write_number(x - 1, 1, threshold, b.f(bg_color=C.PALE_YEL, border=1, border_color=C.MID, locked=False, num_format=nf))
        b.wf(ws, f"C{x}", f'=IF({cond(f"B{x}")},"{warn}","{ok}")', box(b, bold=True, align="center"), reg=key)
        ws.write(x - 1, 3, hint, txt)
        b.wf(ws, f"E{x}", f'=IF(C{x}="{warn}",COUNTIF(C${first}:C{x},"{warn}"),0)', helper)
        ws.write(x - 1, 5, short, box(b, font_color=C.GREY))
    last = first + len(warnings) - 1
    ws.set_column(4, 4, 7)
    ws.set_column(5, 5, 36)
    ws.conditional_format(f"C{first}:C{last}", {"type": "cell", "criteria": "==", "value": f'"{warn}"', "format": F["red"]})
    ws.conditional_format(f"C{first}:C{last}", {"type": "cell", "criteria": "==", "value": f'"{ok}"', "format": F["grn"]})
    sn = b.sref("health")
    b.health_ranges = tuple(f"{sn}!${c}${first}:${c}${last}" for c in ("F", "E", "D"))
    b.page(ws, landscape=True, area=(0, 0, last, 3))      # rank and short text only feed the dashboard
    b.protect(ws)


def build(b):
    build_health(b)
