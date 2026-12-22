"""Optivance Business Control Pro V6 - PDF manuals (DE+EN) and brand handbook.

Usage: python3 -I manuals.py SHEETS_JSON BRAND_DIR OUT_DIR
Creates manual_{basic,pro,ultimate}_{de,en}.pdf, quickstart_{de,en}.pdf and
brand_handbook.pdf. Only facts that are true for the shipped workbooks are
stated; everything not tested (Microsoft Excel) is marked NOT TESTED.
"""
import json
import os
import sys

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    Image,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

NAVY = colors.HexColor("#0B2545")
EMERALD = colors.HexColor("#0E9F6E")
LIGHT = colors.HexColor("#F3F6FA")
GREY = colors.HexColor("#5B6B7F")
FD = "/usr/share/fonts/truetype/liberation/"
pdfmetrics.registerFont(TTFont("LS", FD + "LiberationSans-Regular.ttf"))
pdfmetrics.registerFont(TTFont("LSB", FD + "LiberationSans-Bold.ttf"))
pdfmetrics.registerFontFamily("LS", normal="LS", bold="LSB", italic="LS", boldItalic="LSB")

ST = {
    "h1": ParagraphStyle("h1", fontName="LSB", fontSize=17, leading=21, textColor=NAVY, spaceBefore=6, spaceAfter=8, keepWithNext=1),
    "h2": ParagraphStyle("h2", fontName="LSB", fontSize=12, leading=15, textColor=EMERALD, spaceBefore=10, spaceAfter=4, keepWithNext=1),
    "p": ParagraphStyle("p", fontName="LS", fontSize=9.6, leading=13.2, textColor=colors.HexColor("#1A2433"), spaceAfter=4, alignment=TA_LEFT),
    "b": ParagraphStyle("b", fontName="LS", fontSize=9.6, leading=13, leftIndent=12, bulletIndent=2, spaceAfter=2),
    "c": ParagraphStyle("c", fontName="LS", fontSize=8.4, leading=10.6),
    "cb": ParagraphStyle("cb", fontName="LSB", fontSize=8.4, leading=10.6, textColor=colors.white),
    "note": ParagraphStyle("note", fontName="LS", fontSize=8.8, leading=12, textColor=GREY, backColor=LIGHT, borderPadding=6, spaceBefore=4, spaceAfter=8),
    "warn": ParagraphStyle("warn", fontName="LSB", fontSize=9, leading=12.4, textColor=colors.HexColor("#7A2E0B"), backColor=colors.HexColor("#FFF3E0"), borderPadding=6, spaceBefore=4, spaceAfter=8),
    "t": ParagraphStyle("t", fontName="LSB", fontSize=30, leading=36, textColor=colors.white),
    "s": ParagraphStyle("s", fontName="LS", fontSize=14, leading=19, textColor=colors.HexColor("#CFE3F7")),
}

EDN = {"lite": "Lite", "basic": "Basic", "pro": "Professional", "ultimate": "Ultimate"}
VERSION = "6.0.0"
SLOGAN = "Smart Tools. Better Business."
SUPPORT_DE = "[Support-Kontakt: vom Anbieter vor Veröffentlichung einzutragen]"
SUPPORT_EN = "[Support contact: to be entered by the seller before publication]"

# ---------------------------------------------------------------- content
FEATURES = {
    "basic": (
        ["Alles aus Lite: Dashboard, Einnahmen/Ausgaben, Monatsübersicht, Kategorien",
         "Jahresübersicht und Jahresvergleich",
         "Erweiterte Kategorien und Steuersätze (Listen in den Einstellungen)",
         "Budgetplanung je Kategorie und Monat mit Abweichungen",
         "Spar- und Unternehmensziele",
         "Fixkostenverwaltung und wiederkehrende Posten mit 12-Monats-Vorschau"],
        ["Everything in Lite: dashboard, income/expenses, monthly overview, categories",
         "Annual overview and year comparison",
         "Extended categories and tax rates (lists on the Settings sheet)",
         "Budget planning per category and month with variances",
         "Savings and company goals",
         "Fixed-cost management and recurring items with a 12-month preview"]),
    "pro": (
        ["Alles aus Basic",
         "Kunden- und Lieferantenstamm, Rechnungen, Zahlungen",
         "Forderungen und Verbindlichkeiten mit Altersstruktur",
         "Mahnübersicht mit Textentwürfen (es wird nichts versendet)",
         "Liquiditätsübersicht, Steuerübersicht, Steuerrücklage (Planungshilfe)",
         "Import-Assistent (Offline-Datei im Browser) für große Bankexporte, Blätter „Bankdaten“, „Bankauswertung“ und „Unternehmensgesundheit“",
         "Schnellimport per Formeln für kleine CSV-Dateien mit Prüfung, Duplikaterkennung und Kategorieregeln",
         "Monatsabschluss-Bericht, Angebots-/Rechnungsvorlage, Managementbericht"],
        ["Everything in Basic",
         "Customer and supplier master data, invoices, payments",
         "Receivables and payables with aging",
         "Dunning overview with text drafts (nothing is sent)",
         "Liquidity overview, tax overview, tax reserve (planning aid)",
         "Import Assistant (offline file in the browser) for large bank exports, sheets “Bank Data”, “Bank Analysis” and “Company Health”",
         "Formula-based quick import for small CSV files with checks, duplicate detection and category rules",
         "Month-end report, quote/invoice template, management report"]),
    "ultimate": (
        ["Alles aus Professional",
         "Projektcontrolling, Artikel und Lagerbewegungen, Kalkulation",
         "Break-even, Szenarien, 12-Monats-Liquiditätsprognose, Liquiditäts-Stresstest",
         "Kennzahlen, Ziele, E-Commerce-Controlling, Fremdwährungsrechner",
         "Darlehens-/Tilgungsrechner, Personalkostenrechner, Investitionsrechnung",
         "Abo-Verwaltung (reine Erinnerung, es wird nichts gekündigt oder gebucht)"],
        ["Everything in Professional",
         "Project controlling, items and stock movements, pricing",
         "Break-even, scenarios, 12-month liquidity outlook, liquidity stress test",
         "KPIs, goals, e-commerce controlling, foreign-currency calculator",
         "Loan/repayment calculator, staff-cost calculator, investment appraisal",
         "Subscription manager (reminder only; nothing is cancelled or posted)"]),
}


def P(t, s="p"):
    return Paragraph(t, ST[s])


def bullets(items):
    return [Paragraph(i, ST["b"], bulletText="•") for i in items]


def table(rows, widths, head=True):
    data = []
    for i, r in enumerate(rows):
        data.append([Paragraph(str(c), ST["cb"] if (head and i == 0) else ST["c"]) for c in r])
    t = Table(data, colWidths=widths, repeatRows=1 if head else 0)
    style = [("VALIGN", (0, 0), (-1, -1), "TOP"),
             ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#C9D3E0")),
             ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]
    if head:
        style += [("BACKGROUND", (0, 0), (-1, 0), NAVY)]
    style += [("BACKGROUND", (0, i), (-1, i), LIGHT) for i in range(2, len(rows), 2)]
    t.setStyle(TableStyle(style))
    return t


class Doc(BaseDocTemplate):
    def __init__(self, path, title, foot, logo):
        super().__init__(path, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm,
                         topMargin=22 * mm, bottomMargin=18 * mm, title=title,
                         author="Optivance Digital", subject=title)
        self.foot = foot
        self.logo = logo
        fr = Frame(self.leftMargin, self.bottomMargin, self.width, self.height, id="f")
        self.addPageTemplates([PageTemplate(id="cover", frames=[fr], onPage=self._cover),
                               PageTemplate(id="body", frames=[fr], onPage=self._body)])

    def _cover(self, c, d):
        w, h = A4
        c.setFillColor(NAVY)
        c.rect(0, 0, w, h, stroke=0, fill=1)
        c.setFillColor(EMERALD)
        c.rect(0, h * 0.30, w, 3, stroke=0, fill=1)
        if self.logo:
            c.drawImage(self.logo, 20 * mm, h - 40 * mm, width=62 * mm, height=62 * mm * 0.0 + 14 * mm,
                        preserveAspectRatio=True, mask="auto")

    def _body(self, c, d):
        w, h = A4
        c.setStrokeColor(EMERALD)
        c.setLineWidth(1.2)
        c.line(20 * mm, h - 15 * mm, w - 20 * mm, h - 15 * mm)
        c.setFont("LS", 8)
        c.setFillColor(GREY)
        c.drawString(20 * mm, h - 12.5 * mm, "Optivance Digital · Business Control Pro " + VERSION)
        c.drawString(20 * mm, 11 * mm, self.foot)
        c.drawRightString(w - 20 * mm, 11 * mm, str(d.page))


def cover(story, title, sub, extra):
    story += [Spacer(1, 70 * mm), Paragraph(title, ST["t"]), Spacer(1, 6 * mm), Paragraph(sub, ST["s"]),
              Spacer(1, 40 * mm), Paragraph(extra, ST["s"]), PageBreak()]


def sheet_rows(sheets, lg):
    rows = [["Blatt" if lg == "de" else "Sheet", "Zweck" if lg == "de" else "Purpose"]]
    for name, _a1, a2 in sheets:
        if name in ("Start",):
            a2 = "Navigation, Schnellstart und Hinweise." if lg == "de" else "Navigation, quick start and notes."
        if not a2 or "Demo" in a2:  # report sheets carry live data in A2, not a description
            a2 = "Druckfertiger Bericht." if lg == "de" else "Print-ready report."
        rows.append([name, a2])
    return rows


SOURCES = {"xlsx": None, "img": None}
SHOT_KEYS = {"basic": ["dashboard", "budget", "fixed"], "pro": ["dashboard", "receivables", "dunning", "bank", "closing"],
             "ultimate": ["dashboard", "projects", "scenarios", "outlook", "kpi", "stress"]}


def input_fields(ed, lg):
    """Read the demo workbook: per sheet the table input/formula columns and the labelled yellow input cells."""
    import openpyxl
    from openpyxl.utils import range_boundaries
    wb = openpyxl.load_workbook(os.path.join(SOURCES["xlsx"], f"bcp_{ed}_{lg}_demo.xlsx"))
    out = []
    for ws in wb:
        entry, calc, single, in_table = [], [], [], set()
        for ref in ws.tables.values():
            ref = ref if isinstance(ref, str) else ref.ref
            c0, r0, c1, r1 = range_boundaries(ref)
            for c in range(c0, c1 + 1):
                head = ws.cell(r0, c).value
                first = ws.cell(r0 + 1, c).value
                if head:
                    (calc if isinstance(first, str) and first.startswith("=") else entry).append(str(head))
                in_table.update((r, c) for r in range(r0, r1 + 1))
        for row in ws.iter_rows():
            for cell in row:
                if (cell.row, cell.column) in in_table or cell.column == 1:
                    continue
                if cell.fill.fill_type == "solid" and str(cell.fill.fgColor.rgb).endswith("FEF3C7"):
                    label = ws.cell(cell.row, cell.column - 1).value
                    if isinstance(label, str) and not label.startswith("=") and label not in single:
                        single.append(label)
        if entry or single:
            out.append((ws.title, list(dict.fromkeys(entry)), single, list(dict.fromkeys(calc))))
    return out


def rules(ed, lg):
    de = lg == "de"
    r = [("MwSt je Buchung = Netto × Steuersatz, auf 2 Stellen gerundet. Brutto = Netto + MwSt.", "Tax per entry = net × tax rate, rounded to 2 decimals. Gross = net + tax."),
         ("Umsatz und Ausgaben werden netto nach Belegdatum gezählt. Überschuss = Umsatz − Ausgaben.", "Revenue and expenses are counted net by document date. Surplus = revenue − expenses."),
         ("Kassenbestand = Anfangsbestand + Zahlungseingänge brutto − Zahlungsausgänge brutto ab dem Anfangsdatum.", "Cash position = opening balance + gross cash in − gross cash out from the opening date.")]
    if ed != "basic":
        r += [("Zum Umsatz zählen zusätzlich Rechnungen (Gutschriften negativ), abzüglich Skonto netto. Stornierte Rechnungen und doppelte Nummern zählen nicht. Erfassen Sie denselben Umsatz nicht zusätzlich in „Einnahmen“.",
               "Revenue also includes invoices (credit notes negative), less net cash discount. Cancelled invoices and duplicate numbers are not counted. Do not record the same revenue again in Income."),
              ("Offener Betrag = Rechnungsbrutto − Zahlungen + Erstattungen − Skonto bis zum Stichtag, mindestens 0. Überzahlungen werden getrennt ausgewiesen.",
               "Open amount = invoice gross − payments + refunds − cash discount up to the as-of date, at least 0. Overpayments are shown separately."),
              ("Fälligkeit = eigenes Fälligkeitsdatum, sonst Zahlungsziel des Kunden bzw. Lieferanten, sonst Standard-Zahlungsziel.",
               "Due date = explicit due date, otherwise the customer’s or supplier’s terms, otherwise the default terms."),
              ("Ausgaben wirken im Cashflow erst mit dem Datum „Bezahlt am“.", "Expenses affect cash flow only on the “paid on” date.")]
    return [a if de else b for a, b in r]


def examples(ed, lg):
    de = lg == "de"
    ex = [("Einnahme erfassen: Netto 1.000,00 mit 19 % ergibt MwSt 190,00 und Brutto 1.190,00. Im Überschuss zählt 1.000,00, im Kassenbestand 1.190,00.",
           "Recording income: net 1,000.00 at 19 % gives tax 190.00 and gross 1,190.00. The surplus counts 1,000.00, the cash position 1,190.00."),
          ("Jahresbudget prüfen: Budget je Kategorie eintragen, dann in „Budget“ die Abweichung zwischen Plan bis Stichtag und Ist ansehen und Kategorien mit Überschreitung zuerst klären.",
           "Checking the budget: enter a budget per category, then compare plan to as-of date with actual on the Budget sheet and deal with overruns first.")]
    if ed != "basic":
        ex.append(("Teilzahlung: Rechnung über 1.190,00 brutto, Zahlung 500,00 im Blatt „Zahlungen“ mit derselben Rechnungsnummer: offen bleiben 690,00.",
                   "Partial payment: invoice of 1,190.00 gross, payment of 500.00 on the Payments sheet with the same invoice number: 690.00 remains open."))
    if ed == "ultimate":
        ex.append(("Break-even: Fixkosten 6.000,00, Verkaufspreis 50,00 und variable Kosten 20,00 je Stück ergeben 200 Stück als Gewinnschwelle (6.000 ÷ 30).",
                   "Break-even: fixed costs 6,000.00, price 50.00 and variable cost 20.00 per unit give a break-even of 200 units (6,000 ÷ 30)."))
    return [a if de else b for a, b in ex]


def detail_sections(s, ed, lg):
    de = lg == "de"
    if not SOURCES["xlsx"]:
        return
    s.append(P("Eingabefelder je Blatt" if de else "Input fields by sheet", "h1"))
    s.append(P("Die folgende Übersicht ist direkt aus der Arbeitsmappe ausgelesen. „Eingabe“ füllen Sie aus, „berechnet“ rechnet selbst." if de
               else "This overview is read directly from the workbook. You fill in “entry” fields; “calculated” fields compute themselves."))
    rows = [["Blatt" if de else "Sheet", "Eingabe" if de else "Entry", "Berechnet" if de else "Calculated"]]
    for name, entry, single, calc in input_fields(ed, lg):
        rows.append([name, "; ".join(entry + single).replace("&", "&amp;").replace("<", "&lt;"),
                     "; ".join(calc).replace("&", "&amp;").replace("<", "&lt;") or "–"])
    s.append(table(rows, [30 * mm, 88 * mm, 52 * mm]))
    s.append(P("Berechnungsgrundlagen" if de else "Calculation rules", "h1"))
    s += bullets(rules(ed, lg))
    s.append(P("Praxisbeispiele" if de else "Worked examples", "h1"))
    s += bullets(examples(ed, lg))
    if SOURCES["img"]:
        s.append(P("Bildschirmbeispiele" if de else "Screen examples", "h1"))
        s.append(P("Darstellung mit fiktiven Demodaten, gerendert mit LibreOffice; in Excel kann die Darstellung abweichen." if de
                   else "Shown with fictional demo data, rendered with LibreOffice; the appearance in Excel may differ.", "note"))
        names = sorted(os.listdir(SOURCES["img"]))
        for key in SHOT_KEYS[ed]:
            for f in names:
                if f.startswith(f"{ed}_{lg}_") and f.endswith(f"_{key}.png"):
                    s += [Image(os.path.join(SOURCES["img"], f), width=170 * mm, height=170 * mm * 9 / 16), Spacer(1, 4 * mm)]


def manual(ed, lg, sheets, logo, outdir):
    de = lg == "de"
    name = EDN[ed]
    path = os.path.join(outdir, f"manual_{ed}_{lg}.pdf")
    foot = (f"Business Control Pro {name} · Handbuch" if de else f"Business Control Pro {name} · Manual")
    doc = Doc(path, foot, foot, logo)
    s = []
    cover(s, "Business Control Pro<br/>" + name,
          ("Handbuch · Version " if de else "Manual · version ") + VERSION,
          SLOGAN + "<br/>Optivance Digital")
    from reportlab.platypus import NextPageTemplate
    s.insert(0, NextPageTemplate("body"))
    s.append(P("Inhalt" if de else "Contents", "h1"))
    toc = (["1 Überblick und Leistungsumfang", "2 Systemvoraussetzungen und Kompatibilität", "3 Schnellstart",
            "4 Die Blätter im Überblick"] + (["5 Bankimport (CSV)"] if ed != "basic" else []) +
           ["Eingabefelder je Blatt", "Berechnungsgrundlagen", "Praxisbeispiele", "Bildschirmbeispiele", "Datensicherung und Wiederherstellung", "Jahreswechsel", "Upgrade und Wechsel zwischen Editionen",
            "Grenzen, Haftung und Hinweise", "Fehlersuche"]) if de else (
        ["1 Overview and scope", "2 Requirements and compatibility", "3 Quick start", "4 The sheets at a glance"] +
        (["5 Bank import (CSV)"] if ed != "basic" else []) +
        ["Input fields by sheet", "Calculation rules", "Worked examples", "Screen examples", "Backup and recovery", "Year-end", "Upgrade and moving between editions", "Limits, liability and notes", "Troubleshooting"])
    s += bullets(toc)
    s.append(PageBreak())

    # 1 overview
    s.append(P("1 Überblick und Leistungsumfang" if de else "1 Overview and scope", "h1"))
    s.append(P(("Business Control Pro %s ist eine makrofreie Excel-Arbeitsmappe (.xlsx) für Einnahmen, Ausgaben und Controlling kleiner Unternehmen, Selbständiger und Freelancer. Alle Auswertungen sind Formeln; Sie erfassen Ihre Daten in Tabellen, die Auswertungsblätter rechnen automatisch."
                % name) if de else
               ("Business Control Pro %s is a macro-free Excel workbook (.xlsx) for income, expenses and controlling for small businesses, freelancers and the self-employed. All reports are formulas; you record data in tables and the report sheets calculate automatically." % name)))
    s.append(P("Leistungsumfang dieser Edition" if de else "What this edition includes", "h2"))
    s += bullets(FEATURES[ed][0 if de else 1])
    s.append(P("Zusätzlich im Lieferumfang: Arbeitsmappen in Deutsch und Englisch, jeweils als Version mit fiktiven Demodaten und als leere Version, fünf Branchen-Demos (Freelancer, E-Commerce, Agenturen, Dienstleister, Handelsunternehmen) mit ausschließlich erfundenen Daten."
               if de else "Also included: workbooks in German and English, each as a version with fictional demo data and as a blank version, plus five industry demos (freelancer, e-commerce, agency, service business, trading company) containing invented data only.", "note"))
    s.append(P("Wichtig: Dies ist ein Controlling- und Planungswerkzeug, keine Buchhaltungssoftware. Es ersetzt keine Steuerberatung, keine Finanzbuchhaltung und keine Rechtsberatung. Steuersätze, Gebühren und Zinsen sind Ihre eigenen Eingaben."
               if de else "Important: this is a controlling and planning tool, not accounting software. It does not replace tax advice, bookkeeping or legal advice. Tax rates, fees and interest rates are your own inputs.", "warn"))

    # 2 compat
    s.append(P("2 Systemvoraussetzungen und Kompatibilität" if de else "2 Requirements and compatibility", "h1"))
    s += bullets(["Dateiformat .xlsx, makrofrei: keine Makros, keine externen Verknüpfungen, keine Netzwerkverbindungen, keine Verbindung zu Banken oder Servern.",
                   "Alle Daten bleiben lokal in Ihrer Datei.",
                   "Die Demodaten sind vollständig erfunden und enthalten keine Personendaten."] if de else
                  ["File format .xlsx, macro-free: no macros, no external links, no network connections, no connection to banks or servers.",
                   "All data stays local in your file.",
                   "The demo data is entirely fictional and contains no personal data."])
    comp = [["Programm" if de else "Application", "Status"],
            ["Import-Assistent: Chromium (headless)" if de else "Import Assistant: Chromium (headless)", "Automatisch getestet; Edge, Firefox, Safari nicht getestet" if de else "Automated tests; Edge, Firefox, Safari not tested"],
            ["Microsoft Excel 365 / 2021 / 2019 / 2016 (Windows, macOS)", "NICHT GETESTET (Test durch Anbieter ausstehend)" if de else "NOT TESTED (seller test pending)"],
            ["LibreOffice Calc 24.2", ("Berechnung und Prüfung der Formelergebnisse" if de else "Used for calculation and verification of formula results")],
            ["Excel Online, Google Sheets, Apple Numbers", "NICHT GETESTET, nicht unterstützt" if de else "NOT TESTED, not supported"]]
    s.append(table(comp, [75 * mm, 95 * mm]))
    s.append(P("Hinweis: Ein Test mit LibreOffice ist kein Test mit Microsoft Excel. Dieser Stand ist ein Release Candidate; der Excel-Test ist im Testpaket des Anbieters beschrieben."
               if de else "Note: a LibreOffice test is not a Microsoft Excel test. This build is a release candidate; the Excel test is described in the seller's test package.", "note"))

    # 3 quick start
    s.append(P("3 Schnellstart" if de else "3 Quick start", "h1"))
    qs = ["Öffnen Sie die leere Version (…_blank.xlsx) und speichern Sie sie unter einem eigenen Namen. Die Demo-Version dient nur zum Ausprobieren.",
          "Blatt „Einstellungen“: Firmenname, Währungscode (nur Anzeige), Berichtsjahr, Stichtag, Standard-Zahlungsziel, Kassen-/Bankbestand und Anfangsdatum eintragen. Eingabefelder sind gelb. Kategorien und Steuersätze in den Listen darunter anpassen oder ergänzen.",
          "Einnahmen und Ausgaben direkt unter der letzten Tabellenzeile erfassen. Graue Spalten (z. B. MwSt, Brutto, Prüfung) rechnen automatisch; nicht überschreiben.",
          "Dashboard öffnen, dann das Blatt „Datenqualität“ prüfen: Es zählt Auffälligkeiten und zeigt, was zu tun ist."] if de else [
        "Open the blank version (…_blank.xlsx) and save it under your own name. The demo version is for trying things out only.",
        "Sheet “Settings”: enter company name, currency code (display only), reporting year, as-of date, default payment terms, cash/bank balance and opening date. Input cells are yellow. Adjust or extend the categories and tax rates in the lists below.",
        "Record income and expenses directly below the last table row. Grey columns (e.g. tax, gross, check) calculate automatically; do not overwrite them.",
        "Open the dashboard, then review the “Data Quality” sheet: it counts findings and tells you what to do."]
    for i, t in enumerate(qs, 1):
        s.append(Paragraph(t, ST["b"], bulletText=f"{i}."))
    s.append(P("Das Blatt „Einrichtung“ zeigt, welche ersten Schritte noch offen sind, und verlinkt zur passenden Stelle. Weicht Ihr Geschäftsjahr vom Kalenderjahr ab, tragen Sie in den „Einstellungen“ den ersten Monat ein (1–12). Das Berichtsjahr ist dann das Jahr, in dem das Geschäftsjahr beginnt; Monats-, Quartals- und Jahresauswertungen folgen dem Geschäftsjahr. Die Budgetspalten „Monat 1“ bis „Monat 12“ sind die Monate des Geschäftsjahres."
               if de else "The “Setup” sheet shows which first steps are still open and links to the right place. If your fiscal year differs from the calendar year, enter its first month (1–12) in “Settings”. The reporting year is then the year in which the fiscal year starts; monthly, quarterly and yearly reports follow the fiscal year. The budget columns “Month 1” to “Month 12” are the months of the fiscal year."))
    if ed in ("pro", "ultimate"):
        s.append(P("Bankimport mit mehreren Konten: Im Import-Assistenten je Datei eine Kontobezeichnung eintragen. Das Blatt „Bankdaten“ führt Konto, Originalbetrag, Währung und Kurs; die „Bankauswertung“ lässt sich auf ein Konto filtern. Fremdwährungen werden nur mit den von Ihnen eingegebenen Kursen umgerechnet; Kursgewinne und -verluste werden nicht berechnet. Gebühren (z. B. bei Zahlungsdiensten) können als eigene Zeile übernommen werden – nur ankreuzen, wenn die Betragsspalte der Bruttobetrag ist, sonst zählt die Gebühr doppelt."
                   if de else "Bank import with several accounts: enter an account label per file in the Import Assistant. “Bank Data” keeps account, original amount, currency and rate; “Bank Analysis” can be filtered to one account. Foreign currencies are converted only with the rates you enter; exchange gains and losses are not calculated. Fees (e.g. payment services) can be taken over as separate rows – tick this only if the amount column is the gross amount, otherwise the fee counts twice."))
    s.append(P("Zeiträume: „Gesamtes Jahr“ enthält alle Buchungen des Berichtsjahres, „Ist bis Stichtag“ nur Buchungen bis zum Stichtag. Bleibt der Stichtag leer, gilt das heutige Datum."
               if de else "Periods: “Full year” contains all entries of the reporting year, “Actual to as-of date” only entries up to the as-of date. If the as-of date is empty, today's date applies.", "note"))

    # 4 sheets
    s.append(P("4 Die Blätter im Überblick" if de else "4 The sheets at a glance", "h1"))
    s.append(table(sheet_rows(sheets, lg), [42 * mm, 128 * mm]))
    s.append(P("Auswertungsblätter sind ohne Passwort gegen versehentliches Überschreiben geschützt (kein Sicherheitsmerkmal). Tabellen sind absichtlich nicht geschützt, damit Excel sie automatisch erweitern kann; überschriebene Formelspalten meldet die Spalte „Prüfung“."
               if de else "Report sheets are protected without a password against accidental overwriting (not a security feature). Tables are intentionally not protected so Excel can extend them automatically; overwritten formula columns are reported in the “Check” column.", "note"))

    # 5 bank import
    if ed != "basic":
        s.append(P("5 Bankimport (CSV)" if de else "5 Bank import (CSV)", "h1"))
        s.append(P("Es gibt zwei Wege. Für große Dateien: der Import-Assistent mit dem Blatt „Bankdaten“. Für kleine Dateien bis etwa 1.000 Zeilen: der Schnellimport im Blatt „Bankimport“. Verwenden Sie je Zeitraum nur einen Weg. Nichts wird automatisch gebucht, es gibt keine Bankverbindung." if de else
                   "There are two ways. For large files: the Import Assistant together with the sheet “Bank Data”. For small files of up to about 1,000 rows: the quick import on the sheet “Bank Import”. Use only one way per period. Nothing is posted automatically and there is no bank connection."))
        s.append(P("Import-Assistent (empfohlen)" if de else "Import Assistant (recommended)", "h2"))
        st = ["Die Datei „Optivance_Import_Assistent.html“ aus dem Ordner „Deutsch“ per Doppelklick im Browser öffnen. Sie arbeitet ohne Internet.",
              "CSV Ihrer Bank wählen. Trennzeichen, Datums- und Zahlenformat werden erkannt; prüfen Sie die Anzeige und ordnen Sie bei Bedarf die Spalten selbst zu (auch eine eigene Soll/Haben-Kennzeichenspalte). Ist Tag oder Monat nicht erkennbar, ist die Übernahme gesperrt, bis Sie das Datumsformat wählen.",
              "Kategorieregeln eintragen oder aus dem Blatt „Kategorieregeln“ hineinkopieren (eine Regel je Zeile) und „Datei verarbeiten“ wählen.",
              "Ergebnis prüfen: Zeilen mit „Prüfen“ oder „Fehler“ ansehen; „korrigieren“ ändert Datum oder Betrag einer Zeile und wird protokolliert. Fehlerzeilen werden nie übernommen.",
              "Mögliche Dubletten werden nicht übernommen, bis Sie sie einzeln oder gesammelt freigeben. „Register speichern“ und beim nächsten Import wieder laden, damit dieselben Buchungen nicht doppelt ankommen. Das Register enthält Buchungsdaten.",
              "Optional Anfangs- und Endsaldo eintragen: Der Assistent zeigt, ob die geprüften Buchungen dazu passen. Fremdwährungen werden nur mit einem von Ihnen eingetragenen Kurs umgerechnet.",
              "„Für Blatt Bankdaten kopieren“, vorher das Zahlenformat Ihrer Excel-Version wählen, dann in der Arbeitsmappe die erste freie Zelle der Spalte Datum markieren und mit Strg+V als Werte einfügen.",
              "Blatt „Bankauswertung“ zeigt Monats- und Kategoriesummen; „Unternehmensgesundheit“ zeigt Kennzahlen und Warnhinweise mit anpassbaren Schwellen."] if de else [
              "Open “Optivance_Import_Assistant.html” from the folder “English” in your browser. It works without internet.",
              "Choose your bank's CSV. Delimiter, date and number format are detected; check them and map columns yourself if needed (including a separate debit/credit marker column). If day and month cannot be told apart, transfer stays locked until you choose the date format.",
              "Enter category rules or copy them from the sheet “Category Rules” (one rule per line) and choose “Process file”.",
              "Check the result: look at rows marked “Review” or “Error”; “correct” changes date or amount of a row and is logged. Error rows are never transferred.",
              "Possible duplicates are not transferred until you approve them one by one or together. Use “Save register” and load it at the next import so the same transactions do not arrive twice. The register contains transaction data.",
              "Optionally enter opening and closing balance: the assistant shows whether the checked transactions match. Foreign currencies are converted only with a rate you enter.",
              "Choose the number format of your Excel, then “Copy for sheet Bank Data”, select the first empty cell of column Date in the workbook and paste with Ctrl+V.",
              "“Bank Analysis” shows totals by month and category; “Company Health” shows key figures and warnings with adjustable thresholds."]
        for i, t in enumerate(st, 1):
            s.append(Paragraph(t, ST["b"], bulletText=f"{i}."))
        s.append(P("Schnellimport im Blatt „Bankimport“" if de else "Quick import on the sheet “Bank Import”", "h2"))
        s += bullets(["Datumsformat und Dezimaltrennzeichen oben im Blatt einstellen, vier Spalten in die gelben Felder kopieren, Status prüfen, danach als Werte in Einnahmen bzw. Ausgaben einfügen.",
                      "Die Formeln dieses Blattes werden bei vielen Zeilen deutlich langsamer. Nutzen Sie dafür den Import-Assistenten."] if de else
                     ["Set date format and decimal separator at the top, copy four columns into the yellow fields, check the status, then paste as values into Income or Expenses.",
                      "The formulas on this sheet become much slower with many rows. Use the Import Assistant for that."])
        s.append(P("Datenmengen, gemessen mit LibreOffice 24.2 (nicht mit Excel)" if de else "Data volumes, measured with LibreOffice 24.2 (not with Excel)", "h2"))
        perf = [["Zeilen" if de else "Rows", "Datei öffnen" if de else "Open file", "Zelle ändern" if de else "Edit a cell", "Speichern" if de else "Save"]]
        for row in (("10.000", "1,6 s", "0,1 s", "3,8 s"), ("100.000", "3,2 s", "0,9 s", "33 s"), ("500.000", "11 s", "3,2 s", "137 s")):
            perf.append(list(row) if de else [row[0].replace(".", ",")] + [c.replace(",", ".") for c in row[1:]])
        s.append(table(perf, [40 * mm, 43 * mm, 43 * mm, 44 * mm]))
        s += bullets(["Gemessen auf einem Rechner mit 2 Prozessorkernen und 7,8 GB RAM. Ihr Gerät und Excel können deutlich abweichen.",
                      "Empfehlung: bis 100.000 Zeilen je Arbeitsmappe arbeiten und ältere Jahre in Archivkopien führen. Das Speichern großer Mengen dauert spürbar.",
                      "Der Assistent nimmt Dateien bis 200 MB an. Er speichert nichts und überträgt nichts."] if de else
                     ["Measured on a machine with 2 CPU cores and 7.8 GB RAM. Your device and Excel may differ considerably.",
                      "Recommendation: work with up to 100,000 rows per workbook and keep older years in archive copies. Saving large volumes takes noticeably long.",
                      "The assistant accepts files up to 200 MB. It stores and transmits nothing."])

    detail_sections(s, ed, lg)

    # common sections
    s.append(P("Datensicherung und Wiederherstellung" if de else "Backup and recovery", "h1"))
    s += bullets(["Speichern Sie vor jedem größeren Import und vor jedem Jahreswechsel eine Kopie mit Datum im Dateinamen, z. B. Firma_2026-12-31.xlsx.",
                  "Bewahren Sie Sicherungen an einem zweiten Ort auf (externe Festplatte oder Ihr eigener Cloud-Speicher).",
                  "Wurde eine Formelspalte überschrieben, meldet die Spalte „Prüfung“ einen Hinweis. Kopieren Sie die Formel aus der Zeile darüber in die betroffene Zelle, oder übernehmen Sie die Daten in eine frische Kopie der leeren Version.",
                  "Ist die Datei beschädigt: zuletzt gespeicherte Sicherung öffnen und fehlende Buchungen nachtragen."] if de else
                 ["Save a copy with the date in the file name before every larger import and before year-end, e.g. Company_2026-12-31.xlsx.",
                  "Keep backups in a second place (external drive or your own cloud storage).",
                  "If a formula column was overwritten, the “Check” column shows a note. Copy the formula from the row above into the affected cell, or move your data into a fresh copy of the blank version.",
                  "If the file is damaged: open the most recent backup and re-enter missing entries."])
    s.append(P("Jahreswechsel" if de else "Year-end", "h1"))
    s += bullets(["Legen Sie eine Archivkopie der abgeschlossenen Datei an (z. B. Firma_2026_Abschluss.xlsx).",
                  "Weiterführen in derselben Datei: Berichtsjahr und Stichtag in den „Einstellungen“ anpassen. Der Kassenbestand wird ab dem Anfangsdatum fortgeschrieben; der Jahresvergleich zeigt das Vorjahr.",
                  "Alternativ neu beginnen: leere Version öffnen, Kassenbestand zum Beginn des Geschäftsjahres als Anfangsbestand eintragen, Kategorielisten übernehmen.",
                  "Prüfen Sie danach das Blatt „Datenqualität“. Der Jahresabschluss ist ein internes Controlling-Instrument und ersetzt weder Buchhaltung noch Steuererklärung."] if de else
                 ["Create an archive copy of the finished file (e.g. Company_2026_close.xlsx).",
                  "Continuing in the same file: adjust reporting year and as-of date on the “Settings” sheet. The cash position is carried forward from the opening date; the year comparison shows the prior year.",
                  "Alternatively start fresh: open the blank version, enter the cash balance at the start of the fiscal year as opening balance, and copy over your category lists.",
                  "Then review the “Data Quality” sheet. The year-end view is an internal controlling tool and replaces neither bookkeeping nor a tax return."])
    s.append(P("Upgrade und Wechsel zwischen Editionen" if de else "Upgrade and moving between editions", "h1"))
    s.append(P("Die Editionen haben unterschiedliche Spalten. Daten werden daher nach Spaltenname übertragen:" if de else "The editions have different columns. Data is therefore transferred by column name:"))
    s += bullets(["Öffnen Sie die alte und die neue Datei nebeneinander.",
                  "Kopieren Sie nur die Eingabespalten (z. B. Datum, Kategorie, Beschreibung, Netto, Steuersatz, Referenz) und fügen Sie sie in der neuen Datei als Werte in das gleichnamige Blatt ein. Fügen Sie nichts in graue Formelspalten ein.",
                  "Übernehmen Sie die Listen (Kategorien, Steuersätze, Zahlungsarten) und die Grunddaten aus den Einstellungen.",
                  "Neue Spalten der höheren Edition (z. B. Kunde, Projekt, Lieferant) bleiben zunächst leer; ergänzen Sie sie bei Bedarf.",
                  "Kontrolle: Summen von Einnahmen und Ausgaben in alter und neuer Datei vergleichen und das Blatt „Datenqualität“ prüfen."] if de else
                 ["Open the old and the new file side by side.",
                  "Copy only the input columns (e.g. date, category, description, net, tax rate, reference) and paste them as values into the sheet of the same name in the new file. Never paste into grey formula columns.",
                  "Carry over the lists (categories, tax rates, payment methods) and the basic data from the settings.",
                  "New columns of the higher edition (e.g. customer, project, supplier) stay empty at first; fill them in as needed.",
                  "Check: compare the totals of income and expenses in the old and new file and review the “Data Quality” sheet."])
    s.append(P("Grenzen, Haftung und Hinweise" if de else "Limits, liability and notes", "h1"))
    s += bullets(["Keine Steuer-, Rechts- oder Anlageberatung. Ergebnisse sind Planungs- und Controllingwerte auf Basis Ihrer Eingaben.",
                  "Prognosen, Szenarien, Stresstests und Rechner beruhen auf Ihren Annahmen und sind keine Vorhersagen.",
                  "Es werden keine Rechnungen, Mahnungen oder Nachrichten automatisch versendet oder gebucht.",
                  "Gebühren, Zinsen, Steuersätze und Wechselkurse sind nicht hinterlegt; Sie tragen sie selbst ein und prüfen sie.",
                  "Pflichtangaben auf Rechnungen (Anschrift, Steuernummer, Leistungsdatum …) trägt der Nutzer selbst ein; die Vorlage ist ein Entwurf.",
                  "Rechtstexte zur Nutzung (Lizenz, AGB) stellt der Anbieter bereit; die mitgelieferten Fassungen sind Entwürfe und vor Veröffentlichung rechtlich zu prüfen."] if de else
                 ["No tax, legal or investment advice. Results are planning and controlling values based on your inputs.",
                  "Forecasts, scenarios, stress tests and calculators rest on your assumptions and are not predictions.",
                  "No invoices, reminders or messages are sent or posted automatically.",
                  "Fees, interest rates, tax rates and exchange rates are not stored; you enter and verify them yourself.",
                  "Mandatory invoice details (address, tax ID, service date …) are entered by the user; the template is a draft.",
                  "Legal texts for use (licence, terms) are provided by the seller; the included versions are drafts and must be reviewed legally before publication."])
    s.append(P("Fehlersuche" if de else "Troubleshooting", "h1"))
    ts = [["Symptom" if not de else "Problem", "Ursache / Lösung" if de else "Cause / solution"]]
    ts += ([["Zellen zeigen #WERT! oder #NAME?", "Prüfen Sie, ob die Datei in einem unterstützten Programm geöffnet wurde und die Neuberechnung aktiv ist (Excel: Formeln → Berechnungsoptionen → Automatisch)."],
            ["Zahlen werden als Text angezeigt", "Beim Kopieren aus anderen Quellen als Werte einfügen und Dezimaltrennzeichen prüfen."],
            ["Bankimport meldet „Fehler“", "Datumsformat und Dezimaltrennzeichen oben im Blatt prüfen; Zeilen ohne lesbares Datum oder Betrag werden nicht übernommen."],
            ["Dashboard zeigt nicht die erwarteten Werte", "Berichtsjahr und Stichtag in den Einstellungen prüfen; Blatt „Datenqualität“ ansehen."],
            ["Sehr langsame Berechnung", "Große Importe über den Import-Assistenten in das Blatt „Bankdaten“ einfügen statt in „Bankimport“."]] if de else
           [["Cells show #VALUE! or #NAME?", "Check that the file was opened in a supported application and calculation is on (Excel: Formulas → Calculation Options → Automatic)."],
            ["Numbers appear as text", "When copying from other sources paste as values and check the decimal separator."],
            ["Bank import reports “Error”", "Check date format and decimal separator at the top of the sheet; rows without a readable date or amount are not taken over."],
            ["Dashboard does not show expected values", "Check reporting year and as-of date on the Settings sheet; open the Data Quality sheet."],
            ["Very slow calculation", "Transfer large imports with the Import Assistant into “Bank Data” instead of “Bank Import”."]])
    s.append(table(ts, [62 * mm, 108 * mm]))
    s.append(P(("Support: " + SUPPORT_DE) if de else ("Support: " + SUPPORT_EN), "note"))
    doc.build(s)
    return path


def quickstart(lg, logo, outdir):
    de = lg == "de"
    path = os.path.join(outdir, f"quickstart_{lg}.pdf")
    foot = "Business Control Pro · Quick Start Guide" if not de else "Business Control Pro · Schnellstart"
    doc = Doc(path, foot, foot, logo)
    from reportlab.platypus import NextPageTemplate
    s = [NextPageTemplate("body")]
    cover(s, "Business Control Pro", ("Schnellstart" if de else "Quick Start Guide"), SLOGAN)
    s.append(P("In 5 Minuten startklar" if de else "Ready in 5 minutes", "h1"))
    steps = (["Datei wählen: „…_blank.xlsx“ ist leer und für Ihre Daten gedacht, „…_demo.xlsx“ enthält erfundene Beispieldaten zum Ausprobieren. Dateien mit „industry“ im Namen sind Branchen-Demos.",
              "Datei kopieren und unter eigenem Namen speichern. Das Original bleibt als Sicherung erhalten.",
              "Blatt „Einrichtung“ öffnen und die offenen Schritte abarbeiten (Firmenname, Berichtsjahr, Kassenbestand mit Anfangsdatum, erste Buchungen).",
              "Einnahmen und Ausgaben erfassen, jeweils unter der letzten Tabellenzeile. Graue Spalten nicht überschreiben.",
              "Dashboard ansehen und im Blatt „Datenqualität“ prüfen, ob Hinweise offen sind.",
              "Regelmäßig sichern: Kopie mit Datum im Dateinamen anlegen."] if de else
             ["Choose a file: “…_blank.xlsx” is empty and meant for your data, “…_demo.xlsx” contains invented sample data to try things out. Files with “industry” in the name are industry demos.",
              "Copy the file and save it under your own name. The original stays as a backup.",
              "Open the “Setup” sheet and work through the open steps (company name, reporting year, cash balance with opening date, first entries).",
              "Record income and expenses, each below the last table row. Do not overwrite grey columns.",
              "Look at the dashboard and check the “Data Quality” sheet for open findings.",
              "Back up regularly: save a copy with the date in the file name."])
    for i, t in enumerate(steps, 1):
        s.append(Paragraph(t, ST["b"], bulletText=f"{i}."))
    s.append(P("Dateinamen" if de else "File names", "h2"))
    names = [["Muster" if de else "Pattern", "Bedeutung" if de else "Meaning"],
             ["bcp_<edition>_de_*", "Deutsch (EUR-Anzeige)" if de else "German (EUR display)"],
             ["bcp_<edition>_en_*", "Englisch (USD-Anzeige)" if de else "English (USD display)"],
             ["*_blank.xlsx", "leer" if de else "blank"],
             ["*_demo.xlsx", "erfundene Demodaten" if de else "invented demo data"],
             ["*_industry_<name>.xlsx", "Branchen-Demo" if de else "industry demo"]]
    s.append(table(names, [60 * mm, 110 * mm]))
    s.append(P("Die Währungsanzeige ist nur ein Zahlenformat; es findet keine Umrechnung statt. Alle Arbeitsmappen sind makrofrei und benötigen keine Internetverbindung. Test in Microsoft Excel: NICHT GETESTET (Release Candidate)."
               if de else "The currency display is only a number format; no conversion takes place. All workbooks are macro-free and need no internet connection. Test in Microsoft Excel: NOT TESTED (release candidate).", "note"))
    s.append(P(SUPPORT_DE if de else SUPPORT_EN, "note"))
    doc.build(s)
    return path


def brand_handbook(logo, brand, outdir):
    path = os.path.join(outdir, "brand_handbook.pdf")
    doc = Doc(path, "Optivance Brand Handbook", "Optivance Digital · Brand Handbook", logo)
    from reportlab.platypus import NextPageTemplate
    s = [NextPageTemplate("body")]
    cover(s, "Optivance Digital", "Brand Handbook · Markenhandbuch", SLOGAN)
    s.append(P("1 Marke / Brand", "h1"))
    s.append(P("Optivance Digital steht für verständliche, lokal nutzbare Controlling-Werkzeuge. Slogan: <b>Smart Tools. Better Business.</b> / Optivance Digital stands for understandable controlling tools that work locally. Slogan: <b>Smart Tools. Better Business.</b>"))
    s.append(P("2 Farben / Colours", "h1"))
    cols = [["Name", "Hex", "Verwendung / Use"],
            ["Dunkelblau / Dark blue", "#0B2545", "Flächen, Titel, Tabellenköpfe / areas, titles, table headers"],
            ["Smaragd / Emerald", "#0E9F6E", "Akzent, Balken, Hervorhebungen / accent, bars, highlights"],
            ["Weiß / White", "#FFFFFF", "Text auf Dunkelblau, Hintergründe / text on dark blue, backgrounds"],
            ["Hellgrau / Light grey", "#F3F6FA", "Zebra-Zeilen, Karten / zebra rows, cards"]]
    t = table(cols, [48 * mm, 28 * mm, 94 * mm])
    s.append(t)
    sw = Table([[ "", "", "", ""]], colWidths=[40 * mm] * 4, rowHeights=[14 * mm])
    sw.setStyle(TableStyle([("BACKGROUND", (0, 0), (0, 0), NAVY), ("BACKGROUND", (1, 0), (1, 0), EMERALD),
                            ("BACKGROUND", (2, 0), (2, 0), colors.white), ("BACKGROUND", (3, 0), (3, 0), LIGHT),
                            ("BOX", (0, 0), (-1, -1), 0.4, colors.grey), ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.grey)]))
    s += [Spacer(1, 4 * mm), sw]
    s.append(P("3 Schrift / Typography", "h1"))
    s.append(P("Marken- und Produkttexte: Liberation Sans (Regular, Bold; SIL Open Font License) bzw. Arial/Helvetica als Ersatz. Die Logos sind als Vektorpfade geliefert und benötigen keine installierte Schrift. / Brand and product text: Liberation Sans (Regular, Bold; SIL Open Font License) or Arial/Helvetica as fallback. The logos are delivered as vector paths and need no installed font."))
    s.append(P("4 Logo", "h1"))
    for f, cap, bg in [("logo_with_slogan_horizontal_for_light_background_transparent.png", "Hell / light", colors.white),
                       ("logo_with_slogan_horizontal_for_dark_background_transparent.png", "Dunkel / dark", NAVY)]:
        p = os.path.join(brand, "logos", f)
        if os.path.exists(p):
            im = Image(p, width=80 * mm, height=28 * mm, kind="proportional")
            tb = Table([[im]], colWidths=[170 * mm], rowHeights=[34 * mm])
            tb.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), bg), ("BOX", (0, 0), (-1, -1), 0.4, colors.grey),
                                    ("ALIGN", (0, 0), (-1, -1), "CENTER"), ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
            s += [P(cap, "h2"), tb]
    s += bullets(["Schutzraum: mindestens die Höhe des Balkensymbols auf allen Seiten. / Clear space: at least the height of the bar symbol on all sides.",
                  "Mindestbreite: 30 mm im Druck, 120 px am Bildschirm. / Minimum width: 30 mm in print, 120 px on screen.",
                  "Nicht verzerren, nicht drehen, keine anderen Farben, keine Effekte. / Do not stretch, rotate, recolour or add effects.",
                  "Auf hellen Hintergründen die Version für hellen, auf dunklen die Version für dunklen Hintergrund. / Use the light-background version on light and the dark-background version on dark backgrounds."])
    s.append(P("5 Dateien / Files", "h1"))
    s += bullets(["logos/: SVG und transparente PNG, hell und dunkel, mit und ohne Slogan; Symbol als SVG/PNG",
                  "banner/: Banner 1600×400", "profile/: Profilbild 1000×1000",
                  "covers/: Produktcover je Edition in DE und EN", "social_templates/: Vorlagen für Feature, Tipp und Zitat in drei Formaten (Quadrat, Hochformat, Pinterest)"])
    s.append(P("6 Tonalität / Tone", "h1"))
    s.append(P("Sachlich, klar, ehrlich. Keine erfundenen Bewertungen, keine künstliche Verknappung, keine Rabattversprechen ohne Grundlage, keine Steuer- oder Rechtsversprechen. Screenshots sind echte Darstellungen des Produkts mit fiktiven Daten. / Factual, clear, honest. No invented reviews, no artificial scarcity, no unfounded discount claims, no tax or legal promises. Screenshots are real renderings of the product with fictional data."))
    doc.build(s)
    return path


def main():
    sheets = json.load(open(sys.argv[1], encoding="utf-8"))
    brand, out = sys.argv[2], sys.argv[3]
    if len(sys.argv) > 5:
        SOURCES["xlsx"], SOURCES["img"] = sys.argv[4], sys.argv[5]
    os.makedirs(out, exist_ok=True)
    logo = os.path.join(brand, "logos", "logo_horizontal_for_dark_background_transparent.png")
    logo = logo if os.path.exists(logo) else None
    made = []
    for ed in ("basic", "pro", "ultimate"):
        for lg in ("de", "en"):
            made.append(manual(ed, lg, sheets[f"{ed}_{lg}"], logo, out))
    for lg in ("de", "en"):
        made.append(quickstart(lg, logo, out))
    made.append(brand_handbook(logo, brand, out))
    print("\n".join(made))


if __name__ == "__main__":
    main()
