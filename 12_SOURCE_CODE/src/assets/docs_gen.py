"""Optivance Business Control Pro V6 - text documents and Pinterest graphics.

Usage: python3 -I docs_gen.py IMG_DIR OUT_DIR FACTS_JSON [XLSX_DIR]
Everything written here is a DRAFT for the seller to review. No company data,
addresses, tax numbers, reviews, discounts or scarcity claims are invented.
Market figures are copied from search results retrieved on RETRIEVED.
"""
import csv
import json
import os
import sys

from PIL import Image, ImageDraw, ImageFont

RETRIEVED = "2026-12-21"
PRICES_CHECKED = "2026-12-22"
FB = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
FR = "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"
NAVY, EMERALD = (11, 37, 69), (14, 159, 110)
SELLER = "[ANBIETER: vom Verkäufer einzutragen]"


def w(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text.strip() + "\n")


# ------------------------------------------------------------------ market
# (platform, product title as shown, price as shown, url of the result page on which it was found).
# A result page can also list related items, so several rows may share one URL. NOT verified on the page.
MARKET = [
    ("Etsy", "Small Business Bookkeeping Spreadsheet Excel Google Sheets Income Expense Tracker P&L Tax Planner Freelancer", "$7.64 (shown as 49% off $14.99)", "https://www.etsy.com/listing/4622455963"),
    ("Etsy", "Small Business Bookkeeping Spreadsheet Excel Bookkeeping Template | Business Expense Tracker", "$8.43 (shown as sale, original $14.05)", "https://www.etsy.com/listing/1369216496"),
    ("Etsy (CA)", "Small Business Income Expense Tracker, Profit & Loss, Sales Tax Log (Excel)", "$8.81 (CA site)", "https://www.etsy.com/ca/listing/4588218660"),
    ("Etsy", "Small Business Bookkeeping Spreadsheet, Google Sheets & Excel | Business Expense Tracker, Income Tracker, Profit and Loss", "$7.14", "https://www.etsy.com/listing/4612414228"),
    ("Etsy (IN)", "All-in-One Financial Dashboard for Small Business, Income Expense and Cash Flow Tracker, Excel and Google Sheets", "INR 5,473 (IN site)", "https://www.etsy.com/listing/4521034486/"),
    ("Etsy", "Etsy Bookkeeping Spreadsheet (know what Etsy takes, what you keep)", "$9.99 (shown as sale, original $16.65)", "https://www.etsy.com/listing/4620259532"),
    ("Etsy", "Small Business Income/Expense Tracker, Monthly Budget and Cash Flow Spreadsheet, Excel Template", "$9.99", "https://www.etsy.com/listing/473047457"),
    ("Etsy", "Business Bookkeeping Template Google Sheets Excel Sales Tracker Tax Planner Profit Loss", "$11.07 (shown as sale, original $22.14)", "https://www.etsy.com/listing/4570552643"),
    ("Etsy", "Small Business Bookkeeping Spreadsheet | PLR & MRR Digital Product | Excel and Google Sheets", "$16.90", "https://www.etsy.com/listing/852023972"),
    ("Etsy (DE)", "Buchhaltung EÜR für Kleinunternehmen DEUTSCH, Microsoft Excel Einnahmen Ausgaben Tabelle, Kassenbuch, Umsatzsteuervorauszahlung", "€ 16,79", "https://www.etsy.com/de/listing/4525552253"),
    ("Etsy (DE)", "Excel Vorlage Kleinunternehmer – Einnahmen Ausgaben Tracker | Gewinn, Abrechnung & EÜR", "€ 5,96 (Sale, ursprünglich € 8,52)", "https://www.etsy.com/de/listing/4525552253"),
    ("Etsy", "Ultimate Business Finance & Bookkeeping Spreadsheet Bundle | Google Sheets", "$40.00", "https://www.etsy.com/listing/4603879765"),
    ("Etsy", "Small Business Accounting Spreadsheet | Excel Bookkeeping Template, Expense & Tax Tracker", "$25.00", "https://www.etsy.com/listing/4603879765"),
    ("Etsy", "Financial Dashboard Excel Template | KPI, Cash Flow, Sales", "$63.28", "https://www.etsy.com/listing/933315347"),
    ("Etsy", "Cash Flow Excel Template: Automatic Bank Reconciliation & Dashboard (OFX Import)", "$36.75 (shown as sale, original $49.00)", "https://www.etsy.com/listing/4619005669"),
    ("Etsy", "13-Week Cash Flow Template (Excel), Cashflow Forecast, Runway Alerts, Small Business Budget", "$52.86", "https://www.etsy.com/listing/4619005669"),
    ("Etsy", "Working Capital Excel Dashboard, 13 Week Cash Flow Forecast, DSO DPO Cash Conversion Cycle, What-If Scenarios", "$66.73", "https://www.etsy.com/listing/4619005669"),
    ("Etsy", "13-Week Cash Flow Forecast Template (Excel), Scenarios + Board PDF, Bank CSV Import, KPI Dashboard", "$93.52", "https://www.etsy.com/listing/4619005669"),
    ("Etsy", "Cash Flow Dashboard Excel, Liquidity Planner, 13 Week Cash Forecast, Working Capital, Credit Line Funding Gap", "$111.96", "https://www.etsy.com/listing/4619005669"),
    ("Payhip", "Invoice & Payment Tracker (Excel Template)", "$9.99", "https://payhip.com/b/sFT0E"),
    ("Payhip", "Business Command Center - Ultimate Excel Template (freelancers)", "€9.99", "https://payhip.com/b/7BHde"),
    ("Payhip", "Small Business Financial Management System | Excel Budget, Cash Flow Forecast & Financial Dashboard", "$19.99", "https://payhip.com/b/bU3gv"),
    ("Payhip", "Small Business Cash Flow & Forecast Model (Excel) | 12-Month Financial Dashboard", "$99.00", "https://payhip.com/b/oagyd"),
    ("Payhip", "Business Finance Bundle – UK Budget Templates + Cash Flow Forecast + Finance Tracker", "£25.99", "https://payhip.com/b/pHe4b"),
    ("Payhip", "Small Business Financial Dashboard (Revenue Tracker, P&L, Cash Flow Forecast, Tax Estimator, Client Invoice Log)", "$29.00", "https://payhip.com/b/gtA5q"),
    ("Gumroad", "Invoice Tracker Excel Template (dashboard)", "$6.50+", "https://dreblue.gumroad.com/l/InvoiceTrackerExcelTemplate"),
    ("Gumroad", "Small Business Accounting Spreadsheet & Invoice Template for Freelancers", "$20", "https://creatorvalley.gumroad.com/l/FINANCIALCOMMANDCENTER"),
    ("Gumroad", "Automated Excel Invoice Template (no code)", "$2.99", "https://lokuwela.gumroad.com/l/hyxmc"),
    ("Gumroad", "Excel Invoice Template Pack", "$3", "https://ready2use.gumroad.com/l/invoicpack"),
    ("Gumroad", "Automated Invoice Tracker & Generator Excel Template (VBA macros)", "$13.50", "https://chikorell.gumroad.com/l/invoice-tracker-generator-excel"),
    ("Getly", "Freelance Finance Tracker – Excel Invoice & Expense Dashboard", "$2.99", "https://www.getly.store/product/freelance-finance-tracker-excel-invoice-expense-dashboard"),
    ("Getly", "Freelancer Invoice and Cash Flow Tracker (Excel)", "$12.00", "https://www.getly.store/product/freelancer-invoice-and-cash-flow-tracker-excel-mx60vsno"),
    ("Selar", "Invoice & Payment Manager — Excel Template", "$15.11", "https://selar.com/5nahs77927"),
    ("Digistore24", "Einnahmenüberschussrechnung (EÜR) 2027 für Kleinunternehmer (MS Excel)", "14,50 € inkl. MwSt.", "https://www.digistore24.com/product/766490"),
    ("Digistore24", "Einnahmenüberschussrechnung (EÜR) 2027 mit MS Excel (Unternehmer und Kleinunternehmer)", "29 €", "https://www.digistore24.com/product/766494"),
    ("FinancialAha", "Business Financial Statements Bundle (Cash Flow Forecast, P&L, Balance Sheet; Excel and Google Sheets)", "$57 (bundle of 3 at $19 each)", "https://www.financialaha.com/spreadsheet-templates/business-financial-statements-bundle/"),
]
FREE = [
    ("WHK Controlling", "153 kostenlose Excel-Vorlagen und 11 Rechner (Buchhaltung, Controlling, Liquidität)", "kostenlos", "https://www.whk-controlling.de/vorlagen"),
    ("sevDesk", "Kostenlose EÜR-Vorlage in Excel", "kostenlos", "https://sevdesk.de/eur-vorlage/"),
    ("Dr. Web", "Kostenlose EÜR-Vorlage 2026 für Excel und Google Sheets", "kostenlos", "https://www.drweb.de/einnahmenueberschussrechnung/"),
    ("Qonto", "Liquiditätsplanung-Vorlage in Excel/Sheets", "kostenlos (Download nach Angabe der E-Mail)", "https://qonto.com/de/resources/template/liquidity-planning"),
    ("Agicap", "Liquiditätsplanung Excel Gratis-Vorlage", "kostenlos", "https://agicap.com/de/artikel/liquiditaetsplanung-excel-vorlage-kostenlos/"),
]


# prices opened on the product page itself on PRICES_CHECKED (some pages served from the search service's stored copy)
VERIFIED = [
    ("Digistore24", "Excel Tool: RS Controlling System für EÜR", "159,00 €", "https://www.digistore24.com/add/281527"),
    ("Digistore24", "Finanzmanagement Paket mit 15 Excel Vorlagen", "163,19 €", "https://www.digistore24.com/add/251568"),
    ("FinancialAha", "Small Business Ultimate Pack (10 Vorlagen)", "$109 (Seite nennt $250 regulär); Einzelvorlagen $19–29", "https://www.financialaha.com/de/spreadsheet-templates/small-business-ultimate-pack/"),
    ("Payhip", "The Ultimate Financial Dashboard", "$15.00", "https://payhip.com/b/kPFKw"),
]

NAME_HITS = [
    ("OPTIVANCE LTD, Liverpool (Companies House 16422478), IT- und Unternehmensberatung, gegründet 2025", "https://find-and-update.company-information.service.gov.uk/company/16422478"),
    ("Optivance Construction GmbH, Düsseldorf (HRB 109772), laut Registerdienst in Liquidation", "https://www.registercheck.de/companies/optivance-construction-gmbh"),
    ("US-Marke OPTIVANCE (Reg. 6630828), Global Distribution Partners Pty Ltd, Pharma-Klasse", "https://www.trademarkia.com/optivance-79301979"),
    ("Optivance, Australien, Nahrungsergänzung/Babynahrung", "https://www.optivance.com.au"),
]


def market(out, facts):
    rows = [["Nr", "Plattform", "Produkt (Titel laut Fundstelle)", "Preis laut Fundstelle", "URL der Trefferseite", "Abruf"]]
    for i, (p, t, pr, u) in enumerate(MARKET, 1):
        rows.append([i, p, t, pr, u, RETRIEVED])
    for j, (p, t, pr, u) in enumerate(FREE, len(MARKET) + 1):
        rows.append([j, p, t, pr, u, RETRIEVED])
    d = os.path.join(out, "11_MARKET_RESEARCH")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "comparable_products.csv"), "w", newline="", encoding="utf-8-sig") as fh:
        csv.writer(fh, delimiter=";").writerows(rows)
    n = len(MARKET) + len(FREE)
    lines = ["# Marktrecherche und Preisstrategie", "",
             f"Stand der Recherche: {RETRIEVED}. Quelle: öffentliche Suchergebnisse (Web-Suche); die Preise stammen aus den Textauszügen der Fundstellen. "
             "Sie wurden **nicht** auf den Seiten selbst nachgeprüft, enthalten teils befristete Aktionspreise, gelten für unterschiedliche Währungen und Länder-Shops und ändern sich. "
             "Eine Trefferseite zeigt teils auch ähnliche Artikel; dann steht dieselbe URL in mehreren Zeilen und führt nicht direkt zum genannten Artikel. "
             "Es werden keine Verkaufszahlen, Bewertungen oder Suchvolumina behauptet; solche Daten liegen nicht vor.", "",
             f"Erfasst: {len(MARKET)} kostenpflichtige Vergleichsprodukte und {len(FREE)} kostenlose Angebote (zusammen {n}). Tabelle: `comparable_products.csv` (Trennzeichen Semikolon).", "",
             f"## Am {PRICES_CHECKED} auf den Produktseiten geöffnet", "",
             *[f"- {p}: {t} – {pr} ({u})" for p, t, pr, u in VERIFIED], "",
             "Damit liegen auch Einzelprodukte deutlich über 100 € im Markt (deutschsprachige Controlling-Werkzeuge).", "",
             "## Beobachtungen (nur aus den erfassten Fundstellen)", "",
             "- Einfache Einnahmen-/Ausgaben- und Rechnungs-Tracker liegen bei den erfassten Angeboten überwiegend zwischen ca. 3 und 25 (Währungseinheiten laut Fundstelle).",
             "- Cashflow-/Forecast-Modelle mit Dashboard liegen bei den erfassten Angeboten zwischen ca. 20 und 112; die teuersten erfassten Angebote (ca. 93 bis 112) sind 13-Wochen-Liquiditätsmodelle bzw. ein Forecast-Modell.",
             "- Deutschsprachige Angebote in den Fundstellen konzentrieren sich auf EÜR/Kleinunternehmer (ca. 6 bis 29 €). Eine Kombination aus Rechnungen, Forderungen, Mahnentwürfen, Bankimport und Controlling-Rechnern in einer Datei wurde in den abgerufenen Ergebnissen nicht gefunden; das ist keine Aussage über den gesamten Markt, nur über diese Recherche.",
             "- Kostenlose Vorlagen sind verbreitet (Beispiele in der Tabelle). Eine kostenlose Lite-Edition dient als Einstieg.", "",
             "## Preisvorschlag (Hypothese, vom Verkäufer zu entscheiden)", "",
             "| Edition | Preis | Einordnung |", "|---|---|---|",
             "| Lite | kostenlos | Einstieg, Vertrauen; entspricht dem Angebot kostenloser Vorlagen |",
             "| Basic | 14,99 EUR | im Bereich einfacher Tracker/Budgetvorlagen der Recherche |",
             "| Professional | 39,99 EUR | über einfachen Trackern, im Bereich der erfassten Cashflow-/Bankimport-Vorlagen (ca. 37 bis 94) |",
             "| Ultimate | 79,99 EUR | unter den teuersten erfassten Liquiditätsmodellen (ca. 93 bis 112), mit breiterem Funktionsumfang laut eigener Funktionsliste |", "",
             "Das sind Annahmen, keine belegte Zahlungsbereitschaft. Empfehlung: zum Start bei diesen Preisen bleiben, Verkäufe, Rückfragen und Rückgaben selbst messen und erst danach anpassen. "
             "Keine erfundenen Rabatte, keine künstliche Verknappung, keine Streichpreise ohne tatsächlichen früheren Preis. Business-Team-Lizenz: Preis ist vom Verkäufer festzulegen (offen).", "",
             "## Grenzen dieser Recherche", "",
             "- Wenige Suchanfragen; nur die oben genannten Produktseiten wurden einzeln geöffnet, alle anderen Preise sind Suchauszüge.",
             "- Keine Aussage über Funktionsumfang der Wettbewerber über die Titel/Auszüge hinaus.",
             "- Vor Veröffentlichung Preise stichprobenartig neu prüfen."]
    w(os.path.join(d, "market_research_and_pricing.md"), "\n".join(lines))
    w(os.path.join(d, "name_research.md"), "\n".join([
        "# Vorläufige Namensrecherche „Optivance“", "",
        f"Stand {PRICES_CHECKED}. Nur eine Web-Suche – **keine** Registerrecherche bei DPMA, EUIPO oder WIPO und keine Rechtsberatung.", "",
        "## Fundstellen", "", *[f"- {t}: {u}" for t, u in NAME_HITS], "",
        "## Einschätzung", "",
        "Der Name ist nicht frei von Vorbenutzung. Besonders die britische IT-Beratung liegt nah am Geschäftsfeld. Ob ein Konflikt besteht, hängt von Marken, "
        "Klassen und Ländern ab. Empfehlung: vor dem Verkauf in DPMAregister und EUIPO TMview suchen und anwaltlich prüfen lassen oder einen anderen Namen wählen."]))
    return n


# ------------------------------------------------------------------ descriptions
DESC = {
    "lite": ("Business Control Pro Lite (kostenlos)", "Business Control Pro Lite (free)",
             ["Einfaches Dashboard, Einnahmen, Ausgaben, Monats- und Jahresübersicht", "Einfache Kategorien, Datenqualität, Einstellungen", "Leere Version, Demo-Version, Schnellstart", "Makrofrei, lokal, ohne Internetverbindung"],
             ["Simple dashboard, income, expenses, monthly and annual overview", "Simple categories, data quality, settings", "Blank version, demo version, quick start", "Macro-free, local, no internet connection"], "Kostenlos", "Free"),
    "basic": ("Business Control Pro Basic", "Business Control Pro Basic",
              ["Alles aus Lite", "Jahresübersicht und Jahresvergleich", "Erweiterte Kategorien und Steuersätze", "Budgetplanung, Spar- und Unternehmensziele", "Fixkostenverwaltung, wiederkehrende Posten mit 12-Monats-Vorschau", "Handbuch (PDF, DE+EN)"],
              ["Everything in Lite", "Annual overview and year comparison", "Extended categories and tax rates", "Budget planning, savings and company goals", "Fixed-cost management, recurring items with a 12-month preview", "Manual (PDF, DE+EN)"], "14,99 EUR", "EUR 14.99"),
    "pro": ("Business Control Pro Professional", "Business Control Pro Professional",
            ["Alles aus Basic", "Kunden, Lieferanten, Rechnungen, Zahlungen", "Forderungen und Verbindlichkeiten mit Altersstruktur", "Mahnübersicht mit Textentwürfen (nichts wird versendet)", "Offline-Import-Assistent für CSV-Bankexporte (im Browser) mit Formaterkennung, Duplikat- und Fehlerprotokoll und Kategorieregeln", "Blätter Bankdaten, Bankauswertung und Unternehmensgesundheit", "Schnellimport per Formeln für kleine Dateien", "Liquiditäts- und Steuerübersicht, Steuerrücklage (Planungshilfe), Monatsabschluss, Angebots-/Rechnungsvorlage", "Handbuch (PDF, DE+EN)"],
            ["Everything in Basic", "Customers, suppliers, invoices, payments", "Receivables and payables with aging", "Dunning overview with text drafts (nothing is sent)", "Offline Import Assistant for CSV bank exports (in the browser) with format detection, duplicate and error log and category rules", "Sheets Bank Data, Bank Analysis and Company Health", "Formula-based quick import for small files", "Liquidity and tax overview, tax reserve (planning aid), month-end report, quote/invoice template", "Manual (PDF, DE+EN)"], "39,99 EUR", "EUR 39.99"),
    "ultimate": ("Business Control Pro Ultimate", "Business Control Pro Ultimate",
                 ["Alles aus Professional", "Projektcontrolling, Artikel und Lagerbewegungen, Kalkulation", "Break-even, Szenarien, 12-Monats-Liquiditätsprognose, Stresstest", "Kennzahlen, Ziele, E-Commerce-Controlling, Fremdwährungsrechner", "Darlehens-, Personalkosten- und Investitionsrechner", "Abo-Verwaltung als Erinnerung", "Fünf Branchen-Demos mit fiktiven Daten, Handbuch (PDF, DE+EN)"],
                 ["Everything in Professional", "Project controlling, items and stock movements, pricing", "Break-even, scenarios, 12-month liquidity outlook, stress test", "KPIs, goals, e-commerce controlling, foreign-currency calculator", "Loan, staff-cost and investment calculators", "Subscription manager as a reminder", "Five industry demos with fictional data, manual (PDF, DE+EN)"], "79,99 EUR", "EUR 79.99"),
}
COMMON_DE = ("Wichtig: Controlling- und Planungswerkzeug, keine Buchhaltungssoftware; keine Steuer-, Rechts- oder Anlageberatung. Prognosen, Szenarien und Rechner beruhen auf Ihren Annahmen. "
             "Es werden keine Rechnungen oder Mahnungen versendet und nichts automatisch gebucht. Alle Screenshots und Demodaten sind fiktiv. "
             "Technik: .xlsx, makrofrei, keine externen Verknüpfungen, keine Netzwerkverbindung. Berechnung und Prüfung der Ergebnisse mit LibreOffice; Test in Microsoft Excel: [Status vor Veröffentlichung eintragen].")
COMMON_EN = ("Important: a controlling and planning tool, not accounting software; no tax, legal or investment advice. Forecasts, scenarios and calculators rest on your assumptions. "
             "No invoices or reminders are sent and nothing is posted automatically. All screenshots and demo data are fictional. "
             "Technical: .xlsx, macro-free, no external links, no network connection. Results calculated and verified with LibreOffice; test in Microsoft Excel: [enter status before publication].")


def descriptions(out):
    d = os.path.join(out, "06_PRODUCT_DESCRIPTIONS")
    for ed, (tde, ten, bde, ben, pde, pen) in DESC.items():
        for lg, t, b, p, c in (("de", tde, bde, pde, COMMON_DE), ("en", ten, ben, pen, COMMON_EN)):
            txt = [f"# {t}", "", ("Preis (Vorschlag): " if lg == "de" else "Price (proposal): ") + p, "",
                   ("Für Selbständige, Freelancer und kleine Unternehmen, die Einnahmen, Ausgaben und Controlling in Excel selbst im Griff haben wollen: übersichtlich, lokal und ohne Abo." if lg == "de"
                    else "For freelancers, the self-employed and small businesses who want to manage income, expenses and controlling in Excel themselves: clear, local and without a subscription."), "",
                   ("## Das ist enthalten" if lg == "de" else "## What is included"), ""] + [f"- {x}" for x in b] + ["",
                   ("## Lieferumfang" if lg == "de" else "## Delivery"), "",
                   ("- Arbeitsmappen Deutsch und Englisch, jeweils leer und mit fiktiven Demodaten" if lg == "de" else "- Workbooks in German and English, each blank and with fictional demo data"),
                   ("- Schnellstart (PDF)" if lg == "de" else "- Quick start guide (PDF)"), "", c, "",
                   ("Support: " + SELLER if lg == "de" else "Support: [seller to enter]"), "",
                   "Alt-Texte/Alt texts: `03_PRODUCT_IMAGES/alt_texts.csv`."]
            w(os.path.join(d, f"description_{ed}_{lg}.md"), "\n".join(txt))
    seo = ["# SEO-Angaben je Edition (Entwurf)", "", "Die Schlüsselwörter sind Kandidaten aus der Produktlogik. Suchvolumen wurden **nicht gemessen**; es werden keine Zahlen behauptet.", "",
           "| Edition | Titel | Kandidaten |", "|---|---|---|",
           "| Lite | Business Control Pro Lite – Einnahmen/Ausgaben Excel Vorlage kostenlos | Excel Vorlage Einnahmen Ausgaben, kostenlose Excel Vorlage Selbständige |",
           "| Basic | Business Control Pro Basic – Budget, Fixkosten, Jahresvergleich (Excel) | Budgetplanung Excel, Fixkosten Excel, Jahresvergleich Excel |",
           "| Professional | Business Control Pro Professional – Rechnungen, Forderungen, Bankimport | Rechnungsverwaltung Excel, offene Posten Excel, Mahnübersicht Excel, Bankimport CSV Excel |",
           "| Ultimate | Business Control Pro Ultimate – Controlling, Prognose, Szenarien (Excel) | Liquiditätsplanung Excel, Break-even Excel, Controlling Excel Vorlage, Stresstest Liquidität |", "",
           "English: small business bookkeeping spreadsheet, invoice tracker Excel, cash flow forecast Excel, freelancer finance dashboard Excel, bank CSV import Excel.", "",
           "Hinweis: Keine Behauptungen wie „GoBD-konform“, „steuerlich geprüft“ oder „von Steuerberatern empfohlen“ verwenden; es gibt dafür keine Grundlage."]
    w(os.path.join(out, "07_MARKETING_AND_SEO", "seo_keywords_and_titles.md"), "\n".join(seo))


# ------------------------------------------------------------------ support
FAQ = [
    ("Welche Excel-Versionen werden unterstützt?", "Die Dateien sind .xlsx und für aktuelle Desktop-Versionen von Microsoft Excel vorgesehen. Test in Excel: [Status vor Veröffentlichung eintragen].",
     "Which Excel versions are supported?", "The files are .xlsx and intended for current desktop versions of Microsoft Excel. Test in Excel: [enter status before publication]."),
    ("Läuft es in Google Sheets, Excel Online oder Numbers?", "Das wurde nicht getestet und wird nicht unterstützt.", "Does it work in Google Sheets, Excel Online or Numbers?", "This was not tested and is not supported."),
    ("Muss ich Makros aktivieren?", "Nein. Die Dateien enthalten keine Makros.", "Do I need to enable macros?", "No. The files contain no macros."),
    ("Brauche ich eine Internetverbindung?", "Nein. Es gibt keine Netzwerkverbindungen und keine externen Verknüpfungen.", "Do I need an internet connection?", "No. There are no network connections and no external links."),
    ("Werden Daten an Server gesendet?", "Nein. Die Daten bleiben in Ihrer Datei; der Import-Assistent blockiert Netzwerkverbindungen per Sicherheitsregel.", "Is data sent to any server?", "No. All data stays in your file."),
    ("Welche Datei soll ich öffnen: blank oder demo?", "„blank“ ist leer für Ihre Daten. „demo“ enthält erfundene Beispieldaten zum Ausprobieren. Dateien mit „industry“ sind Branchen-Demos.", "Which file should I open: blank or demo?", "“blank” is empty for your data. “demo” contains invented sample data. Files with “industry” are industry demos."),
    ("Wie trage ich Firmenname und Währung ein?", "Blatt „Einstellungen“, gelbe Felder. Der Währungscode ändert keine Beträge.", "How do I enter company name and currency?", "Sheet “Settings”, yellow cells. The currency code does not convert amounts."),
    ("Rechnet die Datei Währungen um?", "Nein. In der Ultimate-Edition gibt es einen Fremdwährungsrechner; Kurse tragen Sie selbst ein, es wird nichts gebucht.", "Does the file convert currencies?", "No. The Ultimate edition has a foreign-currency calculator; you enter rates yourself and nothing is posted."),
    ("Wie füge ich Kategorien hinzu?", "Im Blatt „Einstellungen“ unter die letzte Zeile der Liste schreiben. Die Auswahllisten übernehmen den Eintrag.", "How do I add categories?", "On the “Settings” sheet, type below the last row of the list. The drop-downs pick it up."),
    ("Wie ändere ich Steuersätze?", "Die Steuersätze sind eine Liste in den Einstellungen und Ihre eigenen Eingaben. Sie sind keine Steuerberatung.", "How do I change tax rates?", "Tax rates are a list on the Settings sheet and your own inputs. They are not tax advice."),
    ("Wie füge ich Zeilen hinzu?", "Direkt unter der letzten Tabellenzeile schreiben. Excel erweitert Tabellen in der Regel automatisch; in Excel nicht getestet.", "How do I add rows?", "Type directly below the last table row. Excel normally extends tables automatically; not tested in Excel."),
    ("Ich habe eine Formelspalte überschrieben. Was nun?", "Die Spalte „Prüfung“ meldet Auffälligkeiten. Kopieren Sie die Formel aus der Zeile darüber in die Zelle.", "I overwrote a formula column. What now?", "The “Check” column reports issues. Copy the formula from the row above into the cell."),
    ("Ein Blatt ist geschützt. Wie hebe ich das auf?", "Unter Überprüfen → Blattschutz aufheben. Der Schutz soll versehentliches Überschreiben verhindern. Änderungen an Formeln auf eigene Verantwortung.", "A sheet is protected. How do I unprotect it?", "Review → Unprotect Sheet. The protection is meant to prevent accidental overwriting. Changing formulas is at your own risk."),
    ("Das Dashboard zeigt keine Werte.", "Prüfen Sie, ob Sie die leere Version nutzen (dann ist noch nichts erfasst), sowie Berichtsjahr und Stichtag in den Einstellungen.", "The dashboard shows no values.", "Check whether you are using the blank version (nothing recorded yet), and the reporting year and as-of date on the Settings sheet."),
    ("Was ist der Stichtag?", "Das Datum, bis zu dem offene Posten, Liquidität und „Ist bis Stichtag“-Werte gerechnet werden. Siehe Hinweis im Blatt Einstellungen.", "What is the as-of date?", "The date up to which open items, liquidity and “actual to as-of date” values are calculated. See the note on the Settings sheet."),
    ("Was ist der Unterschied zwischen „Gesamtes Jahr“ und „Ist bis Stichtag“?", "„Gesamtes Jahr“ enthält alle Buchungen des Berichtsjahres, „Ist bis Stichtag“ nur Buchungen bis zum Stichtag.", "What is the difference between “Full year” and “Actual to as-of date”?", "“Full year” contains all entries of the reporting year, “Actual to as-of date” only entries up to the as-of date."),
    ("Wie funktioniert der Bankimport?", "Import-Assistent (HTML-Datei) öffnen, CSV wählen, prüfen und in das Blatt Bankdaten einfügen. Für kleine Dateien geht auch der Schnellimport im Blatt Bankimport. Nichts wird automatisch gebucht.", "How does the bank import work?", "Open the Import Assistant (HTML file), choose the CSV, check it and paste into the sheet Bank Data. For small files the quick import on the Bank Import sheet also works. Nothing is posted automatically."),
    ("Welche Datumsformate kann der Bankimport lesen?", "Der Import-Assistent erkennt TT.MM.JJJJ, JJJJ-MM-TT, JJJJMMTT und MM/TT/JJJJ. Ist Tag oder Monat nicht erkennbar, wählen Sie selbst.", "Which date formats can the bank import read?", "The Import Assistant detects DD.MM.YYYY, YYYY-MM-DD, YYYYMMDD and MM/DD/YYYY. If day and month cannot be told apart, you choose."),
    ("Welches Dezimaltrennzeichen wird unterstützt?", "Komma oder Punkt. Der Assistent erkennt es; im Schnellimport stellen Sie es im Blatt Bankimport ein.", "Which decimal separator is supported?", "Comma or period. The assistant detects it; for the quick import you set it on the Bank Import sheet."),
    ("Warum steht in einer Zeile „Fehler“?", "Datum oder Betrag sind nicht lesbar oder außerhalb des gültigen Bereichs. Format und Trennzeichen prüfen; Fehlerzeilen nicht übernehmen.", "Why does a row say “Error”?", "Date or amount is unreadable or out of range. Check format and separator; do not take over error rows."),
    ("Was sind „mögliche Duplikate“?", "Zeilen mit gleichem Datum, Betrag und Text (oder gleicher Transaktionsnummer). Sie werden erst nach Ihrer Freigabe übernommen.", "What are “possible duplicates”?", "Rows with the same date, amount and text (or the same transaction ID). They are transferred only after you approve them."),
    ("Was passiert mit Inhalten, die mit = + - @ beginnen?", "Die Eingabespalten sind als Text formatiert und solche Inhalte werden im Status gekennzeichnet. Fügen Sie Daten als Werte ein.", "What happens with content starting with = + - @?", "Input columns are formatted as text and such content is flagged in the status. Paste data as values."),
    ("Wie viele Zeilen kann ich importieren?", "Mit dem Import-Assistenten wurden bis 500.000 Zeilen mit LibreOffice geprüft; empfohlen sind bis 100.000 je Arbeitsmappe. Der Schnellimport im Blatt Bankimport ist für etwa 1.000 Zeilen gedacht. Excel: nicht getestet.", "How many rows can I import?", "With the Import Assistant up to 500,000 rows were checked in LibreOffice; up to 100,000 per workbook are recommended. The quick import on the Bank Import sheet is meant for about 1,000 rows. Excel: not tested."),
    ("Verbindet sich die Datei mit meiner Bank?", "Nein. Es gibt keine Bankanbindung.", "Does the file connect to my bank?", "No. There is no bank connection."),
    ("Wie lege ich Kategorieregeln an?", "Blatt „Kategorieregeln“: Stichwort, Geltungsbereich und Kategorie eintragen. Die oberste passende Regel gewinnt. Die Zeichen ? * ~ sind im Stichwort nicht erlaubt.", "How do I create category rules?", "Sheet “Category Rules”: enter keyword, scope and category. The topmost matching rule wins. The characters ? * ~ are not allowed in the keyword."),
    ("Versendet die Datei Mahnungen?", "Nein. Die Mahnübersicht enthält Textentwürfe. Sie prüfen und versenden selbst.", "Does the file send reminders?", "No. The dunning overview contains text drafts. You check and send them yourself."),
    ("Berechnet die Datei Mahngebühren und Zinsen?", "Nein. Gebühren und Zinsen prüfen und tragen Sie selbst ein.", "Does the file calculate dunning fees and interest?", "No. You check and enter fees and interest yourself."),
    ("Kann ich Rechnungen mit der Vorlage versenden?", "Die Vorlage ist ein Entwurf zum Drucken. Nichts wird gebucht oder versendet. Pflichtangaben (Anschrift, Steuernummer, Leistungsdatum …) prüfen und ergänzen Sie selbst.", "Can I send invoices with the template?", "The template is a print draft. Nothing is posted or sent. You check and add mandatory details (address, tax ID, service date …) yourself."),
    ("Ist das eine Buchhaltungssoftware? Ist es GoBD-konform?", "Nein, es ist ein Controlling-Werkzeug. Wir geben keine Zusicherung zur Ordnungsmäßigkeit oder GoBD-Konformität.", "Is this accounting software? Is it compliant with bookkeeping regulations?", "No, it is a controlling tool. We give no assurance of regulatory compliance."),
    ("Ersetzt das den Steuerberater?", "Nein. Es gibt keine Steuer- oder Rechtsberatung.", "Does it replace my tax advisor?", "No. There is no tax or legal advice."),
    ("Ist die Steuerrücklage verbindlich?", "Nein. Es ist eine Planungshilfe auf Basis eines von Ihnen gewählten Satzes, keine Steuerberechnung.", "Is the tax reserve binding?", "No. It is a planning aid based on a rate you choose, not a tax calculation."),
    ("Wie verlässlich ist die Liquiditätsprognose?", "Sie beruht auf Durchschnittswerten der Vergangenheit und Ihren Faktoren. Das sind Annahmen, keine Vorhersage.", "How reliable is the liquidity outlook?", "It is based on past averages and your factors. These are assumptions, not a prediction."),
    ("Wie sichere ich meine Daten?", "Vor größeren Importen und zum Jahreswechsel eine Kopie mit Datum im Dateinamen speichern, an einem zweiten Ort aufbewahren.", "How do I back up my data?", "Save a copy with the date in the file name before larger imports and at year-end; keep it in a second place."),
    ("Wie gehe ich ins neue Jahr?", "Archivkopie anlegen, dann Berichtsjahr und Stichtag in den Einstellungen anpassen oder mit der leeren Version neu beginnen. Siehe Handbuch, Abschnitt Jahreswechsel.", "How do I move to the new year?", "Create an archive copy, then adjust reporting year and as-of date on the Settings sheet or start fresh with the blank version. See the manual, section Year-end."),
    ("Wie wechsle ich von Basic auf Professional?", "Daten nach Spaltenname aus den Eingabespalten kopieren und als Werte einfügen; Formelspalten nicht überschreiben. Siehe Handbuch, Abschnitt Upgrade.", "How do I move from Basic to Professional?", "Copy the input columns by column name and paste as values; do not overwrite formula columns. See the manual, section Upgrade."),
    ("Kann ich mehrere Unternehmen verwalten?", "Verwenden Sie je Unternehmen eine eigene Kopie der leeren Version. Lizenzfragen regeln die Lizenzbedingungen.", "Can I manage several businesses?", "Use a separate copy of the blank version per business. Licence questions are covered by the licence terms."),
    ("Darf ich Layout und Farben ändern?", "Ja, nach Aufheben des Blattschutzes. Formeln und Spaltenstruktur sollten unverändert bleiben, sonst kann die Auswertung falsch werden.", "May I change layout and colours?", "Yes, after unprotecting the sheet. Keep formulas and column structure unchanged, otherwise results may become wrong."),
    ("Warum zeigt die englische Datei USD?", "Die englische Arbeitsmappe verwendet USD als Anzeigeformat. Es findet keine Umrechnung statt.", "Why does the English file show USD?", "The English workbook uses USD as its display format. No conversion takes place."),
    ("Die Berechnung ist langsam.", "Große Importe in Etappen laden; im Zweifel die Berechnung auf manuell stellen und mit F9 neu berechnen.", "Calculation is slow.", "Load large imports in stages; if needed set calculation to manual and recalculate with F9."),
    ("Zahlen werden als Text angezeigt.", "Als Werte einfügen und das Dezimaltrennzeichen prüfen.", "Numbers appear as text.", "Paste as values and check the decimal separator."),
    ("Ich sehe #NAME? oder #WERT!.", "Datei in einem unterstützten Programm öffnen und die automatische Berechnung aktivieren. Bleibt der Fehler, schicken Sie Dateiname, Programm und Version an den Support.", "I see #NAME? or #VALUE!.", "Open the file in a supported application and turn on automatic calculation. If it persists send file name, application and version to support."),
    ("Was sind die Branchen-Demos?", "Fünf Dateien mit erfundenen Daten für Freelancer, E-Commerce, Agenturen, Dienstleister und Handelsunternehmen. Sie zeigen typische Nutzung.", "What are the industry demos?", "Five files with invented data for freelancers, e-commerce, agencies, service businesses and trading companies. They show typical use."),
    ("Bekomme ich Updates?", "[Update-Regelung vom Verkäufer festzulegen und hier einzutragen]", "Do I get updates?", "[Update policy to be defined and entered by the seller]"),
    ("Kann ich das Produkt zurückgeben?", "[Widerrufs-/Erstattungsregelung vom Verkäufer nach rechtlicher Prüfung eintragen]", "Can I return the product?", "[Seller to enter withdrawal/refund policy after legal review]"),
    ("Wo bekomme ich Hilfe?", "Handbuch, Schnellstart und Blatt „Datenqualität“ zuerst; danach Support: [Kontakt vom Verkäufer].", "Where do I get help?", "Manual, quick start and the Data Quality sheet first; then support: [contact from seller]."),
]
DIAG = [
    ("Zellen zeigen #NAME?", "Programm/Version prüfen; Datei nicht in Vorschau-Viewern öffnen", "In unterstütztem Programm öffnen, Neuberechnung Strg+Alt+F9"),
    ("Dashboard leer", "Blank-Version? Berichtsjahr/Stichtag", "Daten erfassen oder Demo-Datei verwenden; Einstellungen prüfen"),
    ("Kategorie fehlt in Auswahl", "Liste in Einstellungen", "Kategorie unter letzte Listenzeile ergänzen"),
    ("Prüfung meldet Auffälligkeit", "Spalte „Prüfung“ filtern", "Hinweistext lesen und Zeile korrigieren"),
    ("Datenqualität zeigt Summe > 0", "Blatt „Datenqualität“ je Zeile", "Zum genannten Blatt wechseln und filtern"),
    ("Bankimport: alle Zeilen Fehler", "Im Assistenten Datumsformat, Zahlenformat und Spaltenzuordnung prüfen", "Format oder Spalten selbst wählen"),
    ("Bankimport: Betrag oder Vorzeichen falsch", "Zahlenformat; Soll/Haben-Spalte in der Zuordnung", "Zahlenformat wählen, Kennzeichen-Spalte zuordnen"),
    ("Keine Kategorie vorgeschlagen", "Kommt das Stichwort im Text vor?", "Regel ergänzen; keine ? * ~ im Stichwort"),
    ("Summen weichen vom Kontoauszug ab", "Fehlerzeilen, Duplikate, Zeilen vor dem Anfangsdatum", "Status filtern; Anfangsbestand/-datum prüfen"),
    ("Datei sehr groß/langsam", "Importzeilen, Dateigröße", "In Etappen importieren; Archivkopie je Jahr"),
    ("Formelspalte überschrieben", "Spalte „Prüfung“", "Formel von oben kopieren oder frische Kopie nutzen"),
    ("Datei lässt sich nicht öffnen", "Download vollständig? ZIP entpackt?", "Erneut herunterladen; Prüfsummen in SHA256SUMS vergleichen"),
]
CANNED = [
    ("Begrüßung / Greeting", "Hallo [Name], danke für Ihre Nachricht zu Business Control Pro. Welche Edition und welche Datei (Dateiname) nutzen Sie, und mit welchem Programm und welcher Version öffnen Sie sie?\n\nHello [name], thank you for your message about Business Control Pro. Which edition and file (file name) are you using, and which application and version do you open it with?"),
    ("Excel-Test-Status / Excel test status", "Die Dateien sind für Microsoft Excel (.xlsx) vorgesehen. Zum Excel-Test gilt: [Status eintragen].\n\nThe files are intended for Microsoft Excel (.xlsx). Excel test status: [enter status]."),
    ("Keine Steuerberatung / No tax advice", "Business Control Pro ist ein Controlling-Werkzeug und gibt keine Steuer- oder Rechtsberatung. Bitte klären Sie steuerliche Fragen mit Ihrer Steuerberatung.\n\nBusiness Control Pro is a controlling tool and gives no tax or legal advice. Please clarify tax questions with your tax advisor."),
    ("Fehlerbericht anfordern / Request bug details", "Bitte senden Sie: Dateiname, Programm und Version, Betriebssystem, Blattname, Zelladresse, was Sie erwartet haben und was angezeigt wird. Bitte keine echten Kundendaten.\n\nPlease send: file name, application and version, operating system, sheet name, cell address, what you expected and what is shown. Please no real customer data."),
    ("Import-Limit / Import limit", "Empfohlen sind bis 100.000 Bankzeilen je Arbeitsmappe im Blatt Bankdaten (Import-Assistent). Der Schnellimport im Blatt Bankimport ist für etwa 1.000 Zeilen gedacht. In Excel nicht getestet.\n\nWe recommend up to 100,000 bank rows per workbook in the sheet Bank Data (Import Assistant). The quick import on the Bank Import sheet is meant for about 1,000 rows. Not tested in Excel."),
    ("Überschriebene Formeln / Overwritten formulas", "Kopieren Sie die Formel aus der Zeile darüber in die betroffene Zelle oder nutzen Sie eine frische Kopie der leeren Version und übernehmen Sie Ihre Daten als Werte.\n\nCopy the formula from the row above into the affected cell, or use a fresh copy of the blank version and move your data in as values."),
    ("Widerruf/Erstattung / Refund", "[Antworttext nach Festlegung der Widerrufs- und Erstattungsregelung durch den Verkäufer einsetzen]"),
    ("Feature-Wunsch / Feature request", "Danke für den Vorschlag. Wir notieren ihn für künftige Versionen; eine Zusage zu Terminen können wir nicht geben.\n\nThank you for the suggestion. We note it for future versions; we cannot promise dates."),
]


def support(out):
    d = os.path.join(out, "08_CUSTOMER_SUPPORT")
    for lg, ix in (("de", 0), ("en", 2)):
        lines = ["# FAQ" if lg == "en" else "# Häufige Fragen (FAQ)", ""]
        for i, f in enumerate(FAQ, 1):
            lines += [f"**{i}. {f[ix]}**", "", f[ix + 1], ""]
        w(os.path.join(d, f"faq_{lg}.md"), "\n".join(lines))
    w(os.path.join(d, "canned_replies.md"), "# Antwortvorlagen / Canned replies\n\nPlatzhalter in eckigen Klammern vor Gebrauch ersetzen.\n\n" + "\n\n".join(f"## {t}\n\n{b}" for t, b in CANNED))
    rows = "\n".join(f"| {a} | {b} | {c} |" for a, b, c in DIAG)
    w(os.path.join(d, "error_diagnosis.md"), "# Fehlerdiagnose\n\n| Symptom | Prüfen | Maßnahme |\n|---|---|---|\n" + rows)
    w(os.path.join(d, "recovery_guide.md"), "# Wiederherstellung\n\n1. Letzte Sicherungskopie (Datum im Dateinamen) öffnen.\n2. Fehlende Buchungen nachtragen oder als Werte aus der beschädigten Datei kopieren (nur Eingabespalten).\n3. Überschriebene Formelspalten: Formel aus der Zeile darüber kopieren.\n4. Alternativ frische Kopie der leeren Version verwenden und Daten nach Spaltenname übernehmen.\n5. Blatt „Datenqualität“ prüfen und Summen mit der Quelle (Kontoauszug) abgleichen.\n\n# Recovery (English)\n\n1. Open the most recent backup copy (date in the file name).\n2. Re-enter missing entries or copy them as values from the damaged file (input columns only).\n3. Overwritten formula columns: copy the formula from the row above.\n4. Or use a fresh copy of the blank version and move data over by column name.\n5. Review the Data Quality sheet and reconcile totals with the source (bank statement).")
    w(os.path.join(d, "upgrade_guide.md"), "# Upgrade-Anleitung\n\nSiehe Handbuch, Abschnitt „Upgrade und Wechsel zwischen Editionen“. Kurzfassung: nur Eingabespalten nach Spaltenname als Werte übernehmen; Listen und Grunddaten aus den Einstellungen übernehmen; Summen vergleichen; Datenqualität prüfen.\n\nUpgrade guide: see the manual, section “Upgrade and moving between editions”. In short: copy only input columns by column name as values; carry over lists and basic data; compare totals; check data quality.")
    w(os.path.join(out, "14_CHANGELOG", "CHANGELOG.md"), CHANGELOG)


CHANGELOG = """
# Changelog

## 6.0.0 (Release Candidate)

Behoben (Import-Assistent):
- Nicht geschlossene Anführungszeichen führen nicht mehr Buchungen zusammen: Abbruch mit Zeilennummer oder Fehlerzeile.
- Fremdwährungen im Betragsfeld („100 USD“) werden nicht mehr als Euro gelesen.
- Widersprüchliche Vorzeichen werden nicht mehr stillschweigend umgedreht.
- Mögliche Dubletten sind standardmäßig nicht mehr im Export.
- Ungültige Steuersätze (z. B. -100 %) erzeugen keine gültigen Zeilen.
- Verschluckte Zeilen durch fehlende Anführungszeichen, Saldozeilen, vorgemerkte/abgelehnte Umsätze und Platzhalter-Referenzen werden erkannt; Gebühren werden gemeldet (nicht automatisch gebucht).
- Gemischte Datumsformate sperren die Übernahme; Zeilennummern sind echte Dateizeilen.
- Textexport und Blatt haben dieselben Spalten; der Filter im Blatt „Bankdaten“ deckt den ganzen Eingabebereich ab.

Neu:
- Frei wählbarer Beginn des Geschäftsjahres; Monats-, Quartals- und Jahresauswertungen folgen ihm.
- Blatt „Einrichtung“ mit Fortschrittsanzeige in allen Editionen; Startseite nach Themen gegliedert.
- Mehrere Bankkonten (Kontobezeichnung je Datei), Konto, Originalbetrag, Währung und Kurs im Blatt „Bankdaten“ (14 Spalten), Kontofilter und Summen je Konto in der Bankauswertung.
- Gebühren wahlweise als eigene Buchungszeile.
- Browsertests in Chromium, Firefox und WebKit; Videos mit selbst erzeugter Hintergrundmusik.
- Mehrere Dateien, Importregister, Importprofile, Freigaben und Korrekturen mit Änderungsprotokoll, Suche, Fehlerliste, Saldenabstimmung, Kurse, Fortschritt und Abbruch, strengere Content-Security-Policy.

## 5.0.0

Neu:
- Import-Assistent: eigenständige Offline-HTML-Datei (DE/EN) mit Erkennung von Kodierung, Trennzeichen, Datums- und Zahlenformat, Spaltenzuordnung, Duplikaten, Stornos, Fehlerprotokoll, Kategorieregeln und Schutz vor CSV-Formeln.
- Blätter „Bankdaten“ (nur Werte), „Bankauswertung“ und „Unternehmensgesundheit“ (Professional und Ultimate).
- Überarbeitete Startseite mit Schritten und Navigation.
- Reproduzierbarer Leistungsvergleich V4/V5 (18_PERFORMANCE_BENCHMARKS).

Geändert:
- Der formelbasierte Bankimport bleibt als Schnellimport für kleine Dateien erhalten.

Bekannte Grenzen: siehe 16_OPEN_ITEMS (u. a. Microsoft Excel nicht getestet).

## 4.0.0
Vier Editionen, Bankimport per Formeln, Mahnübersicht, Controlling-Blätter, Branchen-Demos. Unverändert im Git-Tag `v4.0.0-final`.
"""

# ------------------------------------------------------------------ legal
LEGAL_BANNER = "ENTWURF – KEINE RECHTSBERATUNG. Vor Veröffentlichung von einer fachkundigen Person prüfen lassen. Platzhalter in eckigen Klammern sind vom Verkäufer auszufüllen; es wurden keine Firmendaten erfunden.\n"


def legal(out):
    d = os.path.join(out, "09_LEGAL_DRAFTS")
    w(os.path.join(d, "license_terms_draft_de.md"), f"# Lizenzbedingungen (Entwurf)\n\n{LEGAL_BANNER}\n"
      "**Anbieter:** [Firmenname, Rechtsform, Anschrift, Kontakt, Steuer-/USt-Angaben – vom Verkäufer einzutragen]\n\n"
      "1. **Gegenstand.** Business Control Pro ist eine Sammlung von Excel-Arbeitsmappen (.xlsx) und Dokumenten in der erworbenen Edition (Lite, Basic, Professional oder Ultimate).\n"
      "2. **Einzelplatz-Lizenz.** Der Erwerb berechtigt [eine natürliche Person bzw. ein Unternehmen – vom Verkäufer festzulegen] zur Nutzung für eigene geschäftliche oder private Zwecke auf [Anzahl] Geräten.\n"
      "3. **Nicht gestattet.** Weitergabe, Weiterverkauf, Verleih, Veröffentlichung oder Bereitstellung der Dateien (auch geändert) an Dritte; Entfernen von Urheber- oder Markenhinweisen. [Ausnahmen vom Verkäufer festzulegen]\n"
      "4. **Eigene Daten.** Die vom Nutzer erfassten Daten gehören dem Nutzer. Die Dateien übertragen keine Daten an den Anbieter.\n"
      "5. **Anpassungen.** Eigene Anpassungen für den lizenzierten Gebrauch sind erlaubt; für geänderte Dateien besteht kein Support.\n"
      "6. **Keine Beratung.** Die Dateien sind Controlling- und Planungswerkzeuge und stellen keine Steuer-, Rechts- oder Anlageberatung dar.\n"
      "7. **Haftung.** [Haftungsregelung nach rechtlicher Prüfung einsetzen]\n"
      "8. **Updates und Support.** [Regelung festlegen]\n"
      "9. **Anwendbares Recht, Gerichtsstand.** [festlegen]\n")
    w(os.path.join(d, "license_terms_draft_en.md"), f"# Licence terms (draft)\n\n{LEGAL_BANNER}\n"
      "**Provider:** [company name, legal form, address, contact, tax details – to be entered by the seller]\n\n"
      "1. **Subject.** Business Control Pro is a set of Excel workbooks (.xlsx) and documents in the purchased edition (Lite, Basic, Professional or Ultimate).\n"
      "2. **Single licence.** The purchase entitles [one natural person / one company – seller to define] to use the files for their own business or private purposes on [number] devices.\n"
      "3. **Not permitted.** Passing on, reselling, lending, publishing or making the files (also modified) available to third parties; removing copyright or trademark notices. [exceptions to be defined by the seller]\n"
      "4. **Own data.** Data entered by the user belongs to the user. The files do not transmit data to the provider.\n"
      "5. **Adaptations.** Own adaptations for licensed use are allowed; no support for modified files.\n"
      "6. **No advice.** The files are controlling and planning tools and are not tax, legal or investment advice.\n"
      "7. **Liability.** [insert after legal review]\n8. **Updates and support.** [define]\n9. **Governing law, jurisdiction.** [define]\n")
    w(os.path.join(d, "business_team_license_draft.md"), f"# Business-Team-Lizenz für Ultimate (Entwurf) / Business team licence for Ultimate (draft)\n\n{LEGAL_BANNER}\n"
      "Optionale Lizenz für mehrere Nutzer innerhalb **eines** Unternehmens.\n\n- Berechtigte: [maximal X Mitarbeitende eines Unternehmens – festlegen]\n- Nutzung: interne Nutzung; keine Weitergabe an Kunden oder Dritte; kein Einsatz als Dienstleistung für Dritte [prüfen]\n- Preis: [vom Verkäufer festzulegen]\n- Support/Updates: [festlegen]\n- Rechtliche Prüfung vor Veröffentlichung zwingend (offener Punkt).\n\n"
      "Optional licence for several users within **one** company.\n\n- Eligible: [maximum X employees of one company – define]\n- Use: internal use; no passing on to customers or third parties; no use as a service for third parties [review]\n- Price: [seller to define]\n- Support/updates: [define]\n- Legal review is mandatory before publication (open item).\n")
    w(os.path.join(d, "disclaimer_and_privacy_notes_draft.md"), f"# Haftungsausschluss und Datenschutzhinweise (Entwurf)\n\n{LEGAL_BANNER}\n"
      "## Hinweis zur Nutzung\nKein Ersatz für Buchhaltung, Steuer- oder Rechtsberatung. Ergebnisse beruhen auf Nutzereingaben. Gebühren, Zinsen, Steuersätze und Kurse sind vom Nutzer zu prüfen.\n\n"
      "## Datenschutz (Produkt)\nDie Arbeitsmappen enthalten keine Makros, Netzwerkverbindungen oder Tracker und übertragen keine Daten. Datenschutzerklärung für Shop, Zahlungsabwicklung und Support-Kontakt: [vom Verkäufer bzw. der Plattform bereitzustellen].\n\n"
      "## Widerruf bei digitalen Inhalten\n[Regelung und Belehrung nach geltendem Recht und Plattformvorgaben vom Verkäufer prüfen lassen und einsetzen]\n")
    w(os.path.join(d, "seller_required_data.md"), "# Vom Verkäufer einzutragende Angaben\n\n"
      "- Vollständiger Anbietername, Rechtsform, ladungsfähige Anschrift, Kontakt (E-Mail), ggf. Handelsregister, USt-IdNr./Steuernummer\n- Support-E-Mail und Antwortzeiten\n- Marken-/Namensrecherche für „Optivance Digital“ und „Business Control Pro“ (keine Prüfung durchgeführt)\n"
      "- Lizenzbedingungen, Business-Team-Lizenz, Widerrufs-/Erstattungsregelung, Datenschutzerklärung, Impressum nach rechtlicher Prüfung\n- Preisfestlegung inkl. Business-Team-Preis; Steuerbehandlung der Verkäufe\n"
      "- Update-Regelung\n- Payhip-Konto, Produktanlage, Auszahlung (nur durch den Verkäufer; nichts wurde veröffentlicht)\n- Ergebnis des Excel-Tests (siehe 17_EXCEL_COMPATIBILITY_TESTS)\n")


# ------------------------------------------------------------------ marketing, upload, checklists
def marketing(out, facts):
    d = os.path.join(out, "07_MARKETING_AND_SEO")
    w(os.path.join(d, "marketing_plan_90_days.md"), "# 90-Tage-Plan (Entwurf)\n\nStart erst nach der Verkaufsfreigabe (Excel-Test, Rechtstexte, Anbieterdaten). Es gibt keine Erfahrungswerte; Ziele nach Woche 4 anhand eigener Zahlen festlegen.\n\n"
      "| Zeitraum | Aufgaben | Messen |\n|---|---|---|\n"
      "| Tag 1–14 | Payhip-Seiten anlegen, Testkauf, Lite als Lead-Magnet, 5 Pins je Woche | Aufrufe, Lite-Downloads |\n"
      "| Tag 15–30 | 2 Kurzvideos je Woche, 3 Beiträge je Woche, erste Nutzerfragen ins FAQ | Klickrate, Supportfragen |\n"
      "| Tag 31–60 | Suchbegriffe prüfen, Titel und Bilder einzeln testen, Upgrade-Mail an Lite-Nutzer mit Einwilligung | Kaufquote je Seite, Erstattungen |\n"
      "| Tag 61–90 | Gut laufende Inhalte ausbauen, Branchen-Beispiele bewerben, Preise anhand echter Verkäufe überprüfen | Umsatz je Kanal, Upgrade-Quote |\n")
    w(os.path.join(d, "marketing_plan.md"), "# Marketingpaket (Entwurf)\n\nPrinzipien: ehrlich, ohne erfundene Bewertungen, Rabatte oder Verknappung; Screenshots sind echte Renderings (LibreOffice) mit fiktiven Daten.\n\n"
      "## Kanäle\n- Payhip-Produktseiten (Bilder, siehe 03_PRODUCT_IMAGES)\n- Pinterest: 20 Pins (1000×1500) im Ordner `pinterest/`, Texte in `pinterest_pin_texts.md`\n- Kurzvideos (20 s) für Social Media, 90 s und 4 min für Produktseite/YouTube\n- Lite (kostenlos) als Einstieg mit Hinweis auf Upgrades\n\n"
      "## Aussagen, die verwendet werden dürfen\nMakrofrei · lokal · ohne Abo · DE+EN · Demo- und Leerversion · Handbuch (bezahlte Editionen) · Rechner mit Ihren Annahmen.\n\n"
      "## Aussagen, die NICHT verwendet werden dürfen\nGoBD-konform, steuerlich geprüft, „automatisch Mahnungen senden“, „Excel-kompatibel“ ohne Testnachweis, Bewertungen/Verkaufszahlen, „nur noch X verfügbar“, Rabattaktionen ohne echten früheren Preis.\n\n"
      "## Content-Ideen\nKurze Tipps pro Blatt (Datenqualität, Bankimport, Break-even), Jahreswechsel-Checkliste, Vergleich Lite/Basic/Pro/Ultimate.\n")
    w(os.path.join(d, "edition_comparison.md"), "# Editionsvergleich\n\n| Funktion | Lite | Basic | Professional | Ultimate |\n|---|---|---|---|---|\n"
      "| Dashboard, Einnahmen, Ausgaben, Auswertung | ✓ | ✓ | ✓ | ✓ |\n| Jahresvergleich, Budget, Ziele, Fixkosten, Wiederkehrend | – | ✓ | ✓ | ✓ |\n"
      "| Kunden, Lieferanten, Rechnungen, Zahlungen, Forderungen, Verbindlichkeiten, Mahnübersicht | – | – | ✓ | ✓ |\n| Import-Assistent, Bankdaten, Bankauswertung, Unternehmensgesundheit | – | – | ✓ | ✓ |\n| Schnellimport (CSV), Kategorieregeln | – | – | ✓ | ✓ |\n| Liquidität, Steuerübersicht, Steuerrücklage, Monatsabschluss, Angebot/Rechnung, Bericht | – | – | ✓ | ✓ |\n"
      "| Projekte, Artikel/Lager, Kalkulation, Break-even, Szenarien, Prognose, Stresstest, Kennzahlen, E-Commerce, Darlehen, Personal, Investition, Abos, Fremdwährung | – | – | – | ✓ |\n| Preis (Vorschlag) | kostenlos | 14,99 EUR | 39,99 EUR | 79,99 EUR |\n")
    w(os.path.join(out, "02_PAYHIP_UPLOAD_READY", "PAYHIP_UPLOAD_GUIDE.md"), "# Payhip-Upload-Anleitung (für den Verkäufer)\n\n**Nichts wurde zu Payhip hochgeladen oder veröffentlicht. Alle Schritte führt der Verkäufer selbst aus.**\n\n"
      "Quelle für die Bildvorgaben: Payhip-Hilfe, Artikel 231 (Produktbilder): maßgeblich ist das Seitenverhältnis; ein einheitliches Format verwenden; das erste Bild ist die Vorschau; Alt-Texte sind eintragbar. Aktuelle Vorgaben vor dem Upload erneut prüfen.\n\n"
      "## Ablauf je Produkt\n1. In Payhip ein neues digitales Produkt anlegen (Name; Preis nach eigener Entscheidung, Vorschlag in `11_MARKET_RESEARCH`).\n2. Datei hochladen: das jeweilige Kunden-ZIP aus `01_PAYHIP_CUSTOMER_PACKAGES`.\n3. Bilder aus `03_PRODUCT_IMAGES` in der Reihenfolge der Dateinamen hochladen; Alt-Texte aus `alt_texts.csv`.\n4. Beschreibung aus `06_PRODUCT_DESCRIPTIONS` einfügen; Platzhalter in eckigen Klammern ersetzen (Excel-Teststatus, Support).\n5. Videos aus `04_PRODUCT_VIDEOS` (MP4) auf einer Plattform deiner Wahl hosten und verlinken; Untertitel (SRT) beilegen.\n6. Rechtstexte erst nach Prüfung einbinden (`09_LEGAL_DRAFTS`).\n7. Testkauf selbst durchführen und das ZIP entpacken.\n8. Erst dann veröffentlichen.\n\n"
      "## Gate vor Veröffentlichung\nSiehe `15_RELEASE_CHECKLIST/RELEASE_CHECKLIST.md`.\n")
    w(os.path.join(out, "02_PAYHIP_UPLOAD_READY", "seller_folders.md"), "# Verkäuferordner\n\nJe Produkt ein Ordner unter `payhip_ready/<edition>/` mit Beschreibung DE/EN und Bildern; das Kunden-ZIP liegt in `01_PAYHIP_CUSTOMER_PACKAGES`.\n")


PINS = [("dashboard", {"de": "Alle Kennzahlen auf einen Blick", "en": "All your KPIs at a glance"}),
        ("receivables", {"de": "Forderungen und Altersstruktur", "en": "Receivables and aging"}),
        ("dunning", {"de": "Mahnübersicht mit Textentwürfen", "en": "Dunning overview with drafts"}),
        ("assistant", {"de": "Bankexport offline prüfen", "en": "Check bank exports offline"}),
        ("budget", {"de": "Budget je Kategorie und Monat", "en": "Budget per category and month"}),
        ("report", {"de": "Druckfertiger Managementbericht", "en": "Print-ready management report"}),
        ("scenarios", {"de": "Szenarien vergleichen", "en": "Compare scenarios"}),
        ("stress", {"de": "Liquiditäts-Stresstest", "en": "Liquidity stress test"}),
        ("outlook", {"de": "12-Monats-Liquiditätsprognose", "en": "12-month liquidity outlook"}),
        ("projects", {"de": "Projektcontrolling", "en": "Project controlling"})]
BUL = {"de": ["Excel, makrofrei und lokal", "Ohne Abo, ohne Internetverbindung", "Deutsch und Englisch enthalten"],
       "en": ["Excel, macro-free and local", "No subscription, no internet needed", "German and English included"]}


def pins(imgdir, out):
    d = os.path.join(out, "07_MARKETING_AND_SEO", "pinterest")
    os.makedirs(d, exist_ok=True)
    texts = ["# Pinterest-Texte (Entwurf)\n\nLink und Boards trägt der Verkäufer ein. Keine Bewertungen, keine Rabatte.\n"]
    n, missing = 0, []
    for lg in ("de", "en"):
        for key, head in PINS:
            src = None
            for f in sorted(os.listdir(imgdir)):
                if f.startswith(f"ultimate_{lg}_") and f.endswith(f"_{key}.png"):
                    src = os.path.join(imgdir, f)
            if not src:
                missing.append(f"{lg}:{key}")
                continue
            im = Image.open(src).convert("RGB").crop((88, 206, 1512, 822))
            pin = Image.new("RGB", (1000, 1500), NAVY)
            dr = ImageDraw.Draw(pin)
            fh, fs = ImageFont.truetype(FB, 62), ImageFont.truetype(FR, 34)
            words, lines, cur = head[lg].split(), [], ""
            for wd in words:
                t = (cur + " " + wd).strip()
                if dr.textlength(t, font=fh) <= 880:
                    cur = t
                else:
                    lines.append(cur)
                    cur = wd
            lines.append(cur)
            y = 110
            for ln in lines:
                dr.text((60, y), ln, font=fh, fill=(255, 255, 255))
                y += 78
            dr.rectangle([60, y + 14, 220, y + 22], fill=EMERALD)
            sh = im.resize((880, int(880 * im.height / im.width)))
            fy = y + 70
            dr.rounded_rectangle([50, fy - 10, 950, fy + sh.height + 10], 18, fill=(255, 255, 255), outline=EMERALD, width=5)
            pin.paste(sh, (60, fy))
            yb = fy + sh.height + 90
            for b in BUL[lg]:
                dr.ellipse([64, yb + 12, 84, yb + 32], fill=EMERALD)
                dr.text((104, yb), b, font=fs, fill=(220, 232, 245))
                yb += 62
            dr.text((60, 1390), "OPTIVANCE DIGITAL · Business Control Pro", font=ImageFont.truetype(FB, 30), fill=(255, 255, 255))
            dr.text((60, 1436), "Smart Tools. Better Business.", font=fs, fill=EMERALD)
            fn = f"pin_{lg}_{key}.png"
            pin.save(os.path.join(d, fn))
            n += 1
            texts.append(f"## {fn}\n\n**Titel:** {head[lg]} – Business Control Pro (Excel)\n\n**Beschreibung:** " + (
                "Controlling in Excel: makrofrei, lokal, ohne Abo. Alle Screenshots zeigen fiktive Demodaten." if lg == "de" else
                "Controlling in Excel: macro-free, local, no subscription. All screenshots show fictional demo data.") + "\n")
    w(os.path.join(out, "07_MARKETING_AND_SEO", "pinterest_pin_texts.md"), "\n".join(texts))
    if missing:
        print("pins without source image:", missing)
    return n


def checklists(out, facts):
    f = facts
    w(os.path.join(out, "15_RELEASE_CHECKLIST", "RELEASE_CHECKLIST.md"), f"""
# Release-Checkliste (Gates)

Status: **RELEASE CANDIDATE** – nicht RELEASE READY, solange ein Gate offen ist.

| Gate | Status |
|---|---|
| V4-Funktionen je Edition | siehe 10_QUALITY_ASSURANCE/SOLL_IST |
| Automatisierte Tests | {f.get('tests_total', 'n/a')} |
| Mutationstest | {f.get('mutation', 'n/a')} |
| Lasttests Bankimport | {f.get('load', 'n/a')} |
| Sicherheits- und Codeprüfungen | {f.get('security', 'n/a')} |
| Handbücher DE/EN visuell geprüft | erfüllt (Stichproben, Selbstprüfung) |
| Produktbilder aus echten Renderings | erfüllt |
| Videos mit Untertiteln | erfüllt (Musik, kein Sprecher) |
| **Test in Microsoft Excel (alle Plattformen)** | **OFFEN – NICHT GETESTET** |
| **Rechtsprüfung der Texte (Lizenz, Widerruf, Datenschutz)** | **OFFEN** |
| **Anbieterdaten (Name, Anschrift, Support, Steuern)** | **OFFEN** |
| Preisentscheidung inkl. Business-Team-Lizenz | OFFEN (Verkäufer) |
| Marken-/Namensrecherche | OFFEN |
| Testkauf und ZIP-Entpacktest bei Payhip | OFFEN (Verkäufer) |

Veröffentlichung auf Payhip erfolgt ausschließlich durch den Verkäufer.
""")
    w(os.path.join(out, "16_OPEN_ITEMS", "OPEN_ITEMS.md"), """
# Offene Punkte

## Nur durch den Verkäufer lösbar

1. **Microsoft Excel nicht getestet.** Alle Rechenergebnisse stammen aus LibreOffice. Testpaket: 17_EXCEL_COMPATIBILITY_TESTS. Auch das Einfügen aus dem Import-Assistenten in Excel ist ungetestet. Das ist ein Verkaufsblocker.
2. **Release-Blocker: Repository ist öffentlich** und enthält noch die bezahlten Kunden-ZIPs von V4/V5 (auch in der Git-Historie). Manueller Schritt: GitHub → Settings → General → Danger Zone → Change visibility → Private. V6-Pakete werden nicht ins Repository geschrieben.
3. **Rechtstexte sind Entwürfe;** Prüfung, Anbieterdaten, Support-Kontakt, Widerruf und Datenschutz fehlen.
4. **Name „Optivance“ wird bereits von anderen verwendet** (siehe 11_MARKET_RESEARCH/name_research.md). Vor dem Verkauf rechtlich prüfen lassen oder umbenennen.
5. **Preise und Business-Team-Lizenz:** Vorschläge, Entscheidung beim Verkäufer.
6. **Kein Nutzertest** mit Kunden oder echten Bankexporten; alle Testdaten sind synthetisch.

## Technische Grenzen

7. Der Import-Assistent ist automatisiert in Chromium, Firefox und WebKit geprüft, nicht von Hand in Edge oder Safari.
8. Bei 500.000 Zeilen stockt die Oberfläche knapp eine Sekunde; der Speicherbedarf ist hoch. Große Arbeitsmappen speichern langsam (LibreOffice: ca. 8 s bei 100.000 Bankzeilen).
9. Videos ohne Sprecher (nur selbst erzeugte Hintergrundmusik). Eine Sprecherstimme bräuchte einen kostenpflichtigen Dienst oder eine eigene Aufnahme.
10. Fremdwährungen werden mit eingegebenen Kursen umgerechnet; keine Kursgewinne/-verluste, keine Fremdwährungsbuchführung.
11. Bankdaten werden bewusst nicht automatisch gebucht; Unternehmensgesundheit liest nur die Buchungstabellen.
12. Saldo- und Status-Erkennung arbeitet mit festen deutschen und englischen Begriffen.
13. Nicht umgesetzt: Power Query/Power Pivot und eine zusätzliche installierbare Anwendung (siehe 20_ARCHITECTURE_DOCUMENTATION).
""")
    w(os.path.join(out, "00_EXECUTIVE_SUMMARY", "README_START_HERE.md"), """
# Optivance Business Control Pro V6 – Verkäuferpaket (Release Candidate)

Kunden erhalten nur die vier ZIPs aus `01_PAYHIP_CUSTOMER_PACKAGES`.

Reihenfolge: 1) `16_OPEN_ITEMS`, 2) Excel-Test aus `17_EXCEL_COMPATIBILITY_TESTS`, 3) `09_LEGAL_DRAFTS` prüfen lassen, 4) Platzhalter ersetzen, 5) `02_PAYHIP_UPLOAD_READY/PAYHIP_UPLOAD_GUIDE.md`.

Abschlussbericht: `00_EXECUTIVE_SUMMARY/FINAL_REPORT_V6.md`. Es wurde **nichts** auf einer Verkaufsplattform veröffentlicht.
""")


def excel_tests(xlsx_dir, out):
    import openpyxl
    d = os.path.join(out, "17_EXCEL_COMPATIBILITY_TESTS")
    os.makedirs(d, exist_ok=True)
    rows = [["ID", "Datei", "Schritt", "Erwartung", "Referenz (LibreOffice-Berechnung)", "Excel-Ergebnis (bitte ausfüllen)", "Excel-Version/OS"]]
    n = 1
    for ed in ("lite", "basic", "pro", "ultimate"):
        for lg in ("de", "en"):
            fn = f"bcp_{ed}_{lg}_demo.xlsx"
            wb = openpyxl.load_workbook(os.path.join(xlsx_dir, fn), data_only=True)
            ws = wb["Dashboard"]
            pairs = []
            for r in range(5, min(ws.max_row, 60) + 1):
                for c in range(1, min(ws.max_column, 16) + 1):
                    v = ws.cell(r, c).value
                    up = ws.cell(r - 1, c).value
                    if isinstance(v, (int, float)) and isinstance(up, str) and 3 < len(up) < 60:
                        pairs.append((up, ws.cell(r, c).coordinate, v))
            for lab, addr, val in pairs[:4]:
                rows.append([f"X{n:03d}", fn, f"Datei öffnen, neu berechnen (Strg+Alt+F9), Blatt Dashboard, Zelle {addr} („{lab}“) ablesen",
                             "Wert entspricht Referenz (2 Dezimalstellen)", round(val, 4), "", ""])
                n += 1
    generic = [
        ("Datei öffnen ohne Reparaturmeldung und ohne Sicherheitswarnung zu Makros/Verknüpfungen", "keine Meldung"),
        ("Blatt Datenqualität öffnen (Demo)", "keine Fehlerwerte; Befunde wie in LibreOffice"),
        ("Einstellungen: Berichtsjahr ändern, Dashboard prüfen", "Werte ändern sich plausibel, keine Fehlerwerte"),
        ("Tabelle: neue Zeile unter letzter Zeile eintragen", "Tabelle erweitert sich, Formelspalten füllen sich"),
        ("Bankimport (Pro/Ultimate): Inhalt von test_bank_import.csv in die Eingabefelder kopieren", "Status wie in der README beschrieben"),
        ("Bankimport: =1+1 als Wert in Buchungstext einfügen", "wird als Text angezeigt, nicht berechnet, Status kennzeichnet es"),
        ("Drucken/Seitenvorschau Blatt Bericht", "nichts abgeschnitten"),
        ("Diagramme auf Dashboard prüfen", "Titel lesbar, nichts überlagert Eingabezellen"),
        ("Blattschutz aufheben", "gelingt"),
        ("Import-Assistent: test_bank_import.csv verarbeiten, kopieren, in Blatt Bankdaten einfügen", "Datum und Betrag kommen als Datum/Zahl an; Bankauswertung zeigt Summen"),
        ("Dateigröße und Öffnungszeit Ultimate notieren", "notieren")]
    for t, e in generic:
        rows.append([f"X{n:03d}", "(je Edition)", t, e, "", "", ""])
        n += 1
    with open(os.path.join(d, "excel_test_protocol.csv"), "w", newline="", encoding="utf-8-sig") as fh:
        csv.writer(fh, delimiter=";").writerows(rows)
    with open(os.path.join(d, "test_bank_import.csv"), "w", newline="", encoding="utf-8") as fh:
        fh.write("Buchungsdatum;Betrag;Buchungstext;Verwendungszweck\n"
                 "02.03.2026;-49,90;Beispiel Software GmbH;Lizenz Beispiel\n"
                 "03.03.2026;1.250,00;Beispiel Kunde AG;Rechnung 2026-001\n"
                 "03.03.2026;1.250,00;Beispiel Kunde AG;Rechnung 2026-001\n"
                 "31.02.2026;-10,00;Ungueltiges Datum;Test\n"
                 "05.03.2026;abc;Ungueltiger Betrag;Test\n"
                 "06.03.2026;-5,00;=1+1;Formelzeichen am Anfang\n")
    w(os.path.join(d, "README_EXCEL_TESTS.md"), """
# Excel-Testpaket für den Verkäufer

Alle Ergebnisse der Entwicklung stammen aus LibreOffice 24.2. **Ein LibreOffice-Test ist kein Excel-Test.** Bitte alle Zeilen in `excel_test_protocol.csv` auf diesen Plattformen ausführen und das Ergebnis eintragen:

- Microsoft Excel 365 (Windows) – Status: NICHT GETESTET
- Microsoft Excel 365 (macOS) – Status: NICHT GETESTET
- Excel 2021 / 2019 / 2016 (Windows) – Status: NICHT GETESTET

Die Referenzwerte sind die in den Demo-Dateien gespeicherten LibreOffice-Ergebnisse. Weicht ein Excel-Wert ab, bitte Datei, Zelle, Excel-Version und Wert festhalten.

`test_bank_import.csv` enthält sechs Zeilen: zwei gültige Buchungen, ein exaktes Duplikat, ein ungültiges Datum (31.02.), einen ungültigen Betrag und eine Zeile mit „=“ am Anfang des Buchungstexts. Erwartet: gültige Zeilen OK/Prüfen, Duplikat markiert, ungültige Zeilen Fehler, Formelzeichen gekennzeichnet. Datumsformat „TT.MM.JJJJ“ und Dezimaltrennzeichen „Komma“ einstellen. Die CSV nicht doppelklicken, sondern mit allen Spalten als Text importieren.

Beim Öffnen auf Reparaturmeldungen, Sicherheitswarnungen, #NAME?-Fehler, abweichende Diagramme und Seitenumbrüche achten. Ergebnis erst nach vollständigem Durchlauf als „getestet“ melden.
""")


def main():
    imgdir, out, facts_path = sys.argv[1], sys.argv[2], sys.argv[3]
    with open(facts_path, encoding="utf-8") as fh:
        facts = json.load(fh)
    n = market(out, facts)
    descriptions(out)
    support(out)
    legal(out)
    marketing(out, facts)
    checklists(out, facts)
    p = pins(imgdir, out)
    if len(sys.argv) > 4:
        excel_tests(sys.argv[4], out)
    print("market products:", n, "faq:", len(FAQ), "pins:", p)


if __name__ == "__main__":
    main()
