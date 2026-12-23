"""Text documents for seller and customers, Payhip product folders and Pinterest graphics.

Usage: python3 -I docs_gen.py IMG_DIR OUT_DIR XLSX_DIR
Everything is a DRAFT for the seller to review. No company data, reviews, discounts or scarcity claims are invented; missing seller data
comes from seller_config.json as a marked gap. Market figures are copied from search results retrieved on RETRIEVED.
"""
import csv
import os
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
import extras_gen as EX  # noqa: E402 - needs the path above
import manual_text as T  # noqa: E402

import product as PR  # noqa: E402

RETRIEVED = "2026-12-21"
FB = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
FR = "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"
NAVY, EMERALD = (11, 37, 69), (14, 159, 110)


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
    ("Excel-Vorlagen-Markt", "RS Liquiditätsplanung L (Excel-Tool)", "25,00 EUR@23", "https://www.excel-vorlagen-markt.de/Marktplatz/Excel-Tools/Liquiditaetsplanung/"),
    ("Controller-Stellen", "Rollierende Liquiditätsplanung auf Wochenbasis (Fimovi)", "59,50 EUR inkl. MwSt.@23", "https://www.controller-stellen.de/Marktplatz/Excel-Tools/Rollierende-Liquiditaetsplanung-auf-Wochenbasis.html"),
    ("becomepro", "Excel Liquiditätsplanung – Tabellenvorlage für Cashflow", "80,00 EUR@23", "https://becomepro.de/excel-liquiditaetsplanung-tabellenvorlage-fuer-cashflow/"),
    ("Rechnungswesen-Portal", "Finanzmanagement Paket mit 15 Excel Vorlagen", "99,00 EUR@23", "https://www.rechnungswesen-portal.de/Marktplatz/Excel-Tools/Liquiditaetsplanung/"),
    ("Rechnungswesen-Portal", "RS-Plan – Unternehmensplanung", "119,- EUR@23", "https://www.rechnungswesen-portal.de/Marktplatz/Excel-Tools/Liquiditaetsplanung/"),
    ("Rechnungswesen-Portal", "Excel-Paket: Controlling (Ditz)", "579,00 EUR@23", "https://www.rechnungswesen-portal.de/Marktplatz/Excel-Tools/Liquiditaetsplanung/"),
    ("Gumroad", "Small Business Finance Spreadsheet Bundle (5 Excel + Google Sheets workbooks)", "$14.99@23", "https://marjanarbab.gumroad.com/l/smallbusinessfinancebundle"),
    ("itch.io", "Camtwright: CAMT.053 & MT940 to Excel (Windows-Programm)", "$19.99@23", "https://karelialabs.itch.io/camtwright"),
    ("FinancialAha", "Business Financial Statements Bundle (Cash Flow Forecast, P&L, Balance Sheet; Excel and Google Sheets)", "$57 (bundle of 3 at $19 each)", "https://www.financialaha.com/spreadsheet-templates/business-financial-statements-bundle/"),
]
FREE = [
    ("WHK Controlling", "153 kostenlose Excel-Vorlagen und 11 Rechner (Buchhaltung, Controlling, Liquidität)", "kostenlos@23", "https://www.whk-controlling.de/vorlagen"),
    ("sevDesk", "Kostenlose EÜR-Vorlage in Excel", "kostenlos", "https://sevdesk.de/eur-vorlage/"),
    ("Dr. Web", "Kostenlose EÜR-Vorlage 2026 für Excel und Google Sheets", "kostenlos", "https://www.drweb.de/einnahmenueberschussrechnung/"),
    ("Qonto", "Liquiditätsplanung-Vorlage in Excel/Sheets", "kostenlos (Download nach Angabe der E-Mail)", "https://qonto.com/de/resources/template/liquidity-planning"),
    ("Agicap", "Liquiditätsplanung Excel Gratis-Vorlage", "kostenlos", "https://agicap.com/de/artikel/liquiditaetsplanung-excel-vorlage-kostenlos/"),
]


def market(out):
    rows = [["Nr", "Plattform", "Produkt (Titel laut Fundstelle)", "Preis laut Fundstelle", "URL der Trefferseite", "Abruf"]]
    for i, (p, t, pr, u) in enumerate(MARKET, 1):
        rows.append([i, p, t, pr.removesuffix("@23"), u, "2026-12-23" if pr.endswith("@23") else RETRIEVED])
    for j, (p, t, pr, u) in enumerate(FREE, len(MARKET) + 1):
        rows.append([j, p, t, pr.removesuffix("@23"), u, "2026-12-23" if pr.endswith("@23") else RETRIEVED])
    d = os.path.join(out, "11_MARKET_RESEARCH")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "comparable_products.csv"), "w", newline="", encoding="utf-8-sig") as fh:
        csv.writer(fh, delimiter=";").writerows(rows)
    n = len(MARKET) + len(FREE)
    lines = ["# Marktrecherche und Preisstrategie", "",
             f"Stand der Recherche: {RETRIEVED}, ergänzt am 2026-12-23; der Abruf steht je Zeile in der Tabelle. Quelle: öffentliche Suchergebnisse (Web-Suche); die Preise stammen aus den Textauszügen der Fundstellen. "
             "Sie wurden **nicht** auf den Seiten selbst nachgeprüft, enthalten teils befristete Aktionspreise, gelten für unterschiedliche Währungen und Länder-Shops und ändern sich. "
             "Eine Trefferseite zeigt teils auch ähnliche Artikel; dann steht dieselbe URL in mehreren Zeilen und führt nicht direkt zum genannten Artikel. "
             "Es werden keine Verkaufszahlen, Bewertungen oder Suchvolumina behauptet; solche Daten liegen nicht vor.", "",
             f"Erfasst: {len(MARKET)} kostenpflichtige Vergleichsprodukte und {len(FREE)} kostenlose Angebote (zusammen {n}). Tabelle: `comparable_products.csv` (Trennzeichen Semikolon).", "",
             "## Laufende Alternativen", "",
             "Lexware Office kostet laut Preisseite regulär 7,90 / 12,90 / 21,90 / 32,90 EUR netto im Monat (Tarife S, M, L, XL; https://lexware.de/preise, Seite geöffnet am 23.12.2026). Das sind 94,80 bis 394,80 EUR netto im Jahr. "
             "Sevdesk nennt ein Vergleichsportal mit 0 bis 30,90 EUR netto im Monat bei Jahreszahlung (https://www.fastlancer.org/fastlancer-blog/lexware-vs-sevdesk/, Suchauszug vom 23.12.2026, Stand Juli 2026). "
             "Diese Programme leisten mehr: laufende Bankverbindung, Rechnungen, Voranmeldung. Business Control Pro ersetzt sie nicht. Es ist ein einmaliger Kauf für Auswertung, Planung und Bankabgleich ohne Cloud; so und nicht anders darf der Vergleich dargestellt werden.", "",
             "Ein deutscher Anbieter stellt 153 Excel-Vorlagen kostenlos bereit (https://www.whk-controlling.de/vorlagen, Suchauszug vom 23.12.2026), darunter eine Liste offener Posten und eine Buchhaltungsvorlage, die laut Seite keine Bankanbindung und kein Mahnwesen enthält. Einzelne Vorlagen sind also kein Verkaufsargument, der Zusammenhang der Blätter und der geprüfte Import sind es.", "",
             "## Beobachtungen (nur aus den erfassten Fundstellen)", "",
             "- Einfache Einnahmen-/Ausgaben- und Rechnungs-Tracker liegen bei den erfassten Angeboten überwiegend zwischen ca. 3 und 25 (Währungseinheiten laut Fundstelle).",
             "- Cashflow- und Forecast-Modelle auf Marktplätzen wie Etsy liegen zwischen ca. 20 und 112; am oberen Ende (ca. 93 bis 112) stehen 13-Wochen-Liquiditätsmodelle bzw. ein Forecast-Modell.",
             "- Deutschsprachige Angebote in den Fundstellen konzentrieren sich auf EÜR/Kleinunternehmer (ca. 6 bis 29 €). Eine Kombination aus Rechnungen, Forderungen, Mahnentwürfen, Bankimport und Controlling-Rechnern in einer Datei wurde in den abgerufenen Ergebnissen nicht gefunden; das ist keine Aussage über den gesamten Markt, nur über diese Recherche.",
             "- Deutsche Fachportale für Rechnungswesen und Controlling verkaufen einzelne Excel-Werkzeuge deutlich teurer als Etsy: in den Fundstellen 25 bis 119 EUR, ein Beraterpaket für 579 EUR (Abruf 23.12.2026). Für Professional und Ultimate sind diese Portale der passendere Vergleich als Etsy.",
             "- Programme, die Kontoauszüge in Excel umwandeln, gibt es schon (z. B. Camtwright für 19,99 USD). Das Umwandeln allein ist also kein Verkaufsargument; der Unterschied hier ist die Zuordnung zu Rechnungen, Ausgaben und die anschließende Auswertung in derselben Mappe.",
             "- Kostenlose Vorlagen sind verbreitet (Beispiele in der Tabelle). Eine kostenlose Lite-Edition dient als Einstieg.", "",
             "## Preisvorschlag (Hypothese, vom Verkäufer zu entscheiden)", "",
             "| Edition | Preis | Einordnung |", "|---|---|---|",
             "| Lite | kostenlos | Einstieg, Vertrauen; entspricht dem Angebot kostenloser Vorlagen |",
             "| Basic | 14,99 EUR | im Bereich einfacher Tracker/Budgetvorlagen der Recherche |",
             "| Professional | 39,99 EUR | über einfachen Trackern, im Bereich der erfassten Cashflow- und Bankimport-Vorlagen (ca. 37 bis 94) |",
             "| Ultimate | 79,99 EUR | unter den oberen Liquiditätsmodellen der Marktplätze (ca. 93 bis 112) und im Bereich der Fachportale (25 bis 119), mit breiterem Funktionsumfang laut eigener Funktionsliste |", "",
             "Das sind Annahmen, keine belegte Zahlungsbereitschaft. Empfehlung: zum Start bei diesen Preisen bleiben, Verkäufe, Rückfragen und Rückgaben selbst messen und erst danach anpassen. "
             "Keine erfundenen Rabatte, keine künstliche Verknappung, keine Streichpreise ohne tatsächlichen früheren Preis.", "",
             "**Warum die Preise unverändert bleiben:** Es gibt noch keinen einzigen Verkauf, an dem sich eine Änderung messen ließe. Die Fachportale sprechen eher für Spielraum nach oben (25 bis 119 EUR je Einzelwerkzeug), der fehlende Test in Excel für Windows und Mac und fehlende Bewertungen dagegen. "
             "Nächster sinnvoller Schritt nach etwa 30 Verkäufen von Professional: 49,99 EUR testen und Verkäufe je 100 Seitenaufrufe vergleichen.", "",
             "### Team- und Business-Lizenz (Vorschlag für später)", "",
             "| Lizenz | Umfang | Vorschlag | Rechenweg |", "|---|---|---|---|",
             "| Professional Team | bis 5 Personen in einem Unternehmen | 99,99 EUR | 2,5-facher Einzelpreis |",
             "| Ultimate Team | bis 5 Personen in einem Unternehmen | 199,99 EUR | 2,5-facher Einzelpreis; zwischen den Einzelwerkzeugen (bis 119 EUR) und dem Beraterpaket (579 EUR) der Fachportale |",
             "| Beratung | Nutzung für Mandanten | individuell | eigener Vertrag nötig |", "",
             "Der Faktor 2,5 ist eine Annahme: Er liegt unter fünf Einzelkäufen, damit die Teamlizenz attraktiv ist. Eine Mappe kann nur eine Person zur gleichen Zeit bearbeiten; das muss im Angebot stehen. Verkauf erst mit geprüften Lizenzbedingungen (`09_LEGAL_DRAFTS/business_team_license_draft.md`).", "",
             "## Grenzen dieser Recherche", "",
             "- Überwiegend Suchauszüge. Geöffnet wurde nur die Preisseite von Lexware Office; die Produktseiten der Tabelle nicht.", "- Payhip-Produktseiten, Creative Market und Etsy wurden nicht einzeln nachgeprüft; zu Creative Market liegen keine verwertbaren Treffer vor.",
             "- Keine Aussage über Funktionsumfang der Wettbewerber über die Titel/Auszüge hinaus.",
             "- Vor Veröffentlichung Preise stichprobenartig neu prüfen."]
    w(os.path.join(d, "market_research_and_pricing.md"), "\n".join(lines))
    return n


# ------------------------------------------------------------------ descriptions
# The central promise. Lite and Basic have no bank import, so they must not claim one.
CLAIM = {
    True: ("Professionelles Unternehmenscontrolling-System auf Excel-Basis mit lokalem Bankimport, ohne Abonnement.", "Professional Excel-based business controlling system with a local bank import, without a subscription."),
    False: ("Ihre Unternehmenszahlen in Excel im Griff, ohne Abonnement.", "Your business figures under control in Excel, without a subscription."),
}
BROWSER = {
    True: ("Der Import-Assistent läuft in einem aktuellen Browser am Computer, ohne Internet. Automatisch getestet mit Chromium, Firefox und WebKit. Der Bankimport wurde mit erfundenen Dateien getestet, nicht mit echten Auszügen jeder Bank; prüfen Sie den ersten Import gegen Ihren Kontoauszug.", "The Import Assistant runs in a current desktop browser, without internet. Tested automatically with Chromium, Firefox and WebKit. The bank import was tested with invented files, not with real statements of every bank; compare your first import with your bank statement."),
    False: ("Die Seite für Umzug und Sicherungsprüfung läuft in einem aktuellen Browser am Computer, ohne Internet.", "The page for moving data and checking backups runs in a current desktop browser, without internet."),
}
INTRO = {
    "lite": ("Einnahmen, Ausgaben und Überschuss auf einen Blick. Kostenlos und ohne Zeitlimit.", "Income, expenses and surplus at a glance. Free and without a time limit."),
    "basic": ("Für alle, die nicht nur erfassen, sondern planen: Budget, Fixkosten, Ziele und der Vergleich mit dem Vorjahr.", "For those who plan as well as record: budget, fixed costs, goals and comparison with the prior year."),
    "pro": ("Rechnungen, offene Posten und Kontoauszug in einem Ablauf: Der Import-Assistent ordnet Bankumsätze zu, die Mappe zeigt, ob Bank und Buchungen übereinstimmen.",
            "Invoices, open items and bank statement in one flow: the Import Assistant assigns bank transactions, the workbook shows whether bank and entries agree."),
    "ultimate": ("Alles aus Professional, dazu Projekte, Lager, Preiskalkulation, Prognose, Szenarien und Rechner für größere Entscheidungen.",
                 "Everything in Professional plus projects, stock, pricing, outlook, scenarios and calculators for larger decisions."),
}


def common(lang, tier):
    ahead = tier == "ultimate"
    if lang == "de":
        return ("Werkzeug für Planung und Controlling, keine Buchhaltungssoftware und keine Steuer-, Rechts- oder Anlageberatung. " + ("Prognosen und Szenarien schreiben Ihre Annahmen fort. " if ahead else "") +
                "Es wird nichts versendet und nichts ohne Ihre Bestätigung übernommen. Bilder zeigen erfundene Demodaten.",
                f"Dateien im Format .xlsx, ohne Makros und externe Verknüpfungen. Alle Ergebnisse wurden mit LibreOffice berechnet und geprüft. {PR.excel_status('de')}. Google Sheets und Apple Numbers werden nicht unterstützt.")
    return ("A planning and controlling tool, not accounting software and not tax, legal or investment advice. " + ("Outlook and scenarios extend your assumptions. " if ahead else "") +
            "Nothing is sent, and nothing is taken over without your confirmation. Images show invented demo data.",
            f"Files in .xlsx format without macros or external links. All results were calculated and verified with LibreOffice. {PR.excel_status('en')}. Google Sheets and Apple Numbers are not supported.")


def description(tier, lang):
    de, ix = lang == "de", 0 if lang == "de" else 1
    below = PR.TIERS[PR.TIERS.index(tier) - 1] if tier != "lite" else None
    points = PR.features(tier, lang, only_new=bool(below))
    if below:
        points.insert(0, (f"Alles aus {PR.NAMES[below]}" if de else f"Everything in {PR.NAMES[below]}"))
    scope, tech = common(lang, tier)
    return "\n".join([f"# {PR.PRODUCT} {PR.NAMES[tier]}", "", "**" + CLAIM[tier in ("pro", "ultimate")][ix] + "**", "", INTRO[tier][ix], "", "## " + ("Das bekommen Sie" if de else "What you get"), "",
                      *(f"- {p}" for p in points), "", "## " + ("Technik" if de else "Technical"), "", tech, "", BROWSER[tier in ("pro", "ultimate")][ix], "", "## " + ("Gut zu wissen" if de else "Good to know"), "", scope, "", "Support: " + PR.seller("email", lang)])


def descriptions(out):
    d = os.path.join(out, "06_PRODUCT_DESCRIPTIONS")
    for tier in PR.TIERS:
        for lang in ("de", "en"):
            w(os.path.join(d, f"description_{tier}_{lang}.md"), description(tier, lang))
    seo = ["# SEO-Angaben je Edition (Entwurf)", "", "Kandidaten aus der Produktlogik. Suchvolumen wurden **nicht gemessen**.", "", "| Edition | Titel DE | Titel EN | Suchbegriffe |", "|---|---|---|---|"]
    seo += [f"| {PR.NAMES[t]} | {SEO[t][0]} | {SEO[t][1]} | {SEO[t][2]} |" for t in PR.TIERS]
    seo += ["", "Nicht verwenden: „GoBD-konform“, „steuerlich geprüft“, „von Steuerberatern empfohlen“. Dafür gibt es keine Grundlage."]
    w(os.path.join(out, "07_MARKETING_AND_SEO", "seo_keywords_and_titles.md"), "\n".join(seo))


SEO = {
    "lite": ("Einnahmen und Ausgaben in Excel – kostenlose Vorlage", "Income and expenses in Excel – free template", "Excel Vorlage Einnahmen Ausgaben, income expense tracker Excel"),
    "basic": ("Budget, Fixkosten, Jahresvergleich – Excel-Vorlage", "Budget, fixed costs, year comparison – Excel template", "Budgetplanung Excel, Fixkosten Excel, small business budget Excel"),
    "pro": ("Unternehmenscontrolling in Excel mit lokalem Bankimport", "Business controlling in Excel with local bank import", "Unternehmenscontrolling Excel, offene Posten Excel, Kontoauszug CAMT Excel, bank reconciliation Excel"),
    "ultimate": ("Unternehmenscontrolling mit Projekten, Lager und Prognose", "Business controlling with projects, stock and outlook", "Controlling Excel Vorlage, Liquiditätsplanung Excel, cash flow forecast Excel"),
}

# ------------------------------------------------------------------ support
CANNED = [
    ("Begrüßung / Greeting", "Hallo [Name], danke für Ihre Nachricht zu Business Control Pro. Welche Edition und welche Datei (Dateiname) nutzen Sie, und mit welchem Programm und welcher Version öffnen Sie sie?\n\nHello [name], thank you for your message about Business Control Pro. Which edition and file (file name) are you using, and which application and version do you open it with?"),
    ("Excel-Test-Status / Excel test status", "Die Dateien sind für Microsoft Excel (.xlsx) vorgesehen. Öffnen und Berechnen sind mit der Excel-Engine von Microsoft 365 (Web) geprüft (Version laut Produktseite). Für Excel unter Windows und Mac gilt: [Status aus seller_config.json].\n\nThe files are intended for Microsoft Excel (.xlsx). Opening and calculation were checked with the Excel engine of Microsoft 365 (web; version see product page). For Excel on Windows and Mac: [status from seller_config.json]."),
    ("Keine Steuerberatung / No tax advice", "Business Control Pro ist ein Controlling-Werkzeug und gibt keine Steuer- oder Rechtsberatung. Bitte klären Sie steuerliche Fragen mit Ihrer Steuerberatung.\n\nBusiness Control Pro is a controlling tool and gives no tax or legal advice. Please clarify tax questions with your tax advisor."),
    ("Fehlerbericht anfordern / Request bug details", "Bitte senden Sie: Dateiname, Programm und Version, Betriebssystem, Blattname, Zelladresse, was Sie erwartet haben und was angezeigt wird. Bitte keine echten Kundendaten.\n\nPlease send: file name, application and version, operating system, sheet name, cell address, what you expected and what is shown. Please no real customer data."),
    ("Import-Limit / Import limit", "Empfohlen sind bis 100.000 Bankumsätze je Arbeitsmappe über den Import-Assistenten. Der Schnellimport im Blatt Bankimport ist für etwa 1.000 Zeilen gedacht. Bei solchen Mengen nur mit LibreOffice gemessen.\n\nWe recommend up to 100,000 bank rows per workbook with the Import Assistant. The quick import on the Bank Import sheet is meant for about 1,000 rows. Such volumes were measured with LibreOffice only."),
    ("Überschriebene Formeln / Overwritten formulas", "Kopieren Sie die Formel aus der Zeile darüber in die betroffene Zelle oder nutzen Sie eine frische Kopie der leeren Version und übernehmen Sie Ihre Daten als Werte.\n\nCopy the formula from the row above into the affected cell, or use a fresh copy of the blank version and move your data in as values."),
    ("Widerruf/Erstattung / Refund", "[Antworttext nach Festlegung der Widerrufs- und Erstattungsregelung durch den Verkäufer einsetzen]"),
    ("Feature-Wunsch / Feature request", "Danke für den Vorschlag. Wir notieren ihn für künftige Versionen; eine Zusage zu Terminen können wir nicht geben.\n\nThank you for the suggestion. We note it for future versions; we cannot promise dates."),
]


def support(out):
    d = os.path.join(out, "08_CUSTOMER_SUPPORT")
    for lang, ix in (("de", 0), ("en", 1)):
        lines = ["# " + ("Häufige Fragen" if lang == "de" else "Frequent questions"), ""]
        for i, (tier, *texts) in enumerate(T.FAQ, 1):
            q, a = texts[2 * ix:2 * ix + 2]
            lines += [f"**{i}. {q}**" + ("" if tier == "lite" else f" ({'ab' if lang == 'de' else 'from'} {PR.NAMES[tier]})"), "", a, ""]
        w(os.path.join(d, f"faq_{lang}.md"), "\n".join(lines))
        head = ("# Fehlersuche\n\n| Problem | Lösung | ab Edition |" if lang == "de" else "# Troubleshooting\n\n| Problem | Solution | from edition |") + "\n|---|---|---|\n"
        w(os.path.join(d, f"troubleshooting_{lang}.md"), head + "\n".join("| " + " | ".join(x[1 + 2 * ix:3 + 2 * ix]) + f" | {PR.NAMES[x[0]]} |" for x in T.DIAGNOSIS))
    w(os.path.join(d, "canned_replies.md"), "# Antwortvorlagen / Canned replies\n\nAngaben in eckigen Klammern vor Gebrauch ersetzen.\n\n" + "\n\n".join(f"## {t}\n\n{b}" for t, b in CANNED))
    w(os.path.join(d, "local_diagnosis.md"), """
# Diagnose ohne Kundendaten

1. Kunde öffnet den Import-Assistenten und klickt unten auf „Diagnosebericht (ohne Finanzdaten)“.
2. Die JSON-Datei enthält Produktversion, Browserkennung, Format, Trennzeichen, Spaltenrollen sowie die Anzahl der Zeilen und Meldungen je Datei. Sie enthält keine Namen, Texte, Beträge, Kontonummern oder Dateinamen; ein Test prüft das bei jedem Build.
3. Bei Fragen zur Arbeitsmappe: Reiter „Sicherung prüfen“ nennt Edition, Version, Prüfsumme und überschriebene Formelzellen. Bitte nur diese Angaben anfordern, nie die Mappe selbst.

Bitte Kunden, Beispieldaten zu erfinden, statt echte Kontoauszüge zu senden.
""")


# ------------------------------------------------------------------ legal
LEGAL_BANNER = EX.BANNER


def legal(out):
    d = os.path.join(out, "09_LEGAL_DRAFTS")
    w(os.path.join(d, "license_terms_draft_de.md"), f"# Lizenzbedingungen (Entwurf)\n\n{LEGAL_BANNER}\n"
      f"**Anbieter:** {PR.seller('name')}, {PR.seller('legal_form')}, {PR.seller('address')}, {PR.seller('email')}\n\n"
      "1. **Gegenstand.** Business Control Pro ist eine Sammlung von Excel-Arbeitsmappen (.xlsx), Offline-Seiten für den Browser (.html, darunter ab Professional der Import-Assistent) und Dokumenten in der erworbenen Edition (Lite, Basic, Professional oder Ultimate).\n"
      "2. **Einzelplatz-Lizenz.** Der Erwerb berechtigt [eine natürliche Person bzw. ein Unternehmen – vom Verkäufer festzulegen] zur Nutzung für eigene geschäftliche oder private Zwecke auf [Anzahl] Geräten.\n"
      "3. **Nicht gestattet.** Weitergabe, Weiterverkauf, Verleih, Veröffentlichung oder Bereitstellung der Dateien (auch geändert) an Dritte; Entfernen von Urheber- oder Markenhinweisen. [Ausnahmen vom Verkäufer festzulegen]\n"
      "4. **Eigene Daten.** Die vom Nutzer erfassten Daten gehören dem Nutzer. Die Dateien übertragen keine Daten an den Anbieter.\n"
      "5. **Anpassungen.** Eigene Anpassungen für den lizenzierten Gebrauch sind erlaubt. Der freiwillige Support umfasst keine Fehler, die durch solche Anpassungen entstanden sind; gesetzliche Rechte bleiben unberührt.\n"
      "6. **Keine Beratung.** Die Dateien sind Controlling- und Planungswerkzeuge und stellen keine Steuer-, Rechts- oder Anlageberatung dar.\n"
      "7. **Haftung.** [Haftungsregelung nach rechtlicher Prüfung einsetzen]\n"
      "8. **Updates und Support.** [Regelung festlegen]\n"
      "9. **Anwendbares Recht, Gerichtsstand.** [festlegen]\n")
    w(os.path.join(d, "license_terms_draft_en.md"), f"# Licence terms (draft)\n\n{EX.BANNER_EN}\n"
      f"**Provider:** {PR.seller('name', 'en')}, {PR.seller('legal_form', 'en')}, {PR.seller('address', 'en')}, {PR.seller('email', 'en')}\n\n"
      "1. **Subject.** Business Control Pro is a set of Excel workbooks (.xlsx), offline pages for the browser (.html, including the Import Assistant from Professional) and documents in the purchased edition (Lite, Basic, Professional or Ultimate).\n"
      "2. **Single licence.** The purchase entitles [one natural person / one company – seller to define] to use the files for their own business or private purposes on [number] devices.\n"
      "3. **Not permitted.** Passing on, reselling, lending, publishing or making the files (also modified) available to third parties; removing copyright or trademark notices. [exceptions to be defined by the seller]\n"
      "4. **Own data.** Data entered by the user belongs to the user. The files do not transmit data to the provider.\n"
      "5. **Adaptations.** Own adaptations for licensed use are allowed. Voluntary support does not cover faults caused by such adaptations; statutory rights remain unaffected.\n"
      "6. **No advice.** The files are controlling and planning tools and are not tax, legal or investment advice.\n"
      "7. **Liability.** [insert after legal review]\n8. **Updates and support.** [define]\n9. **Governing law, jurisdiction.** [define]\n")
    w(os.path.join(d, "business_team_license_draft.md"), f"# Business-Team-Lizenz für Ultimate (Entwurf) / Business team licence for Ultimate (draft)\n\n{LEGAL_BANNER}\n"
      "Optionale Lizenz für mehrere Nutzer innerhalb **eines** Unternehmens.\n\n- Berechtigte: [maximal X Mitarbeitende eines Unternehmens – festlegen]\n- Ablauf: Eine Mappe bearbeitet immer nur eine Person zur gleichen Zeit; jede Person arbeitet mit einer eigenen Kopie oder nacheinander.\n- Nutzung: interne Nutzung; keine Weitergabe an Kunden oder Dritte; kein Einsatz als Dienstleistung für Dritte [prüfen]\n- Preis: [vom Verkäufer festzulegen; Vorschlag mit Rechenweg in 11_MARKET_RESEARCH]\n- Support/Updates: [festlegen]\n- Rechtliche Prüfung vor Veröffentlichung zwingend (offener Punkt).\n\n"
      "Optional licence for several users within **one** company.\n\n- Eligible: [maximum X employees of one company – define]\n- Use: internal use; no passing on to customers or third parties; no use as a service for third parties [review]\n- Price: [seller to define]\n- Support/updates: [define]\n- Legal review is mandatory before publication (open item).\n")
    w(os.path.join(d, "disclaimer_and_privacy_notes_draft.md"), f"# Haftungsausschluss und Datenschutzhinweise (Entwurf)\n\n{LEGAL_BANNER}\n"
      "## Hinweis zur Nutzung\nKein Ersatz für Buchhaltung, Steuer- oder Rechtsberatung. Ergebnisse beruhen auf Nutzereingaben. Gebühren, Zinsen, Steuersätze und Kurse sind vom Nutzer zu prüfen.\n\n"
      "## Datenschutz (Produkt)\nDie Arbeitsmappen enthalten keine Makros, Netzwerkverbindungen oder Tracker und übertragen keine Daten. Der Import-Assistent und die Seite für Umzug und Sicherung arbeiten nur im Browser des Nutzers: Sie öffnen keine Verbindung und speichern keine Bankdaten. Nur wenn der Nutzer das Kästchen zum Merken setzt, speichert der Browser auf seinem Gerät Dateiformate, Kategorieregeln (deren Stichwörter Namen enthalten können) und eine Liste eingelesener Dateien (Datum, Dateiname mit gekürzten Ziffern, Anzahl). Eine Schaltfläche löscht alles wieder. Der Diagnosebericht wird nur auf Klick als Datei erzeugt und enthält keine Namen, Beträge oder Kontonummern. Datenschutzerklärung für Shop, Zahlungsabwicklung und Support-Kontakt: [vom Verkäufer bzw. der Plattform bereitzustellen].\n\n"
      "## Widerruf bei digitalen Inhalten\nSiehe `consumer_information_and_withdrawal.md`. [Geprüften Text einsetzen]\n")
    w(os.path.join(d, "seller_required_data.md"), "# Vom Verkäufer einzutragende Angaben\n\n"
      "- Vollständiger Anbietername, Rechtsform, ladungsfähige Anschrift, Kontakt (E-Mail), ggf. Handelsregister, USt-IdNr./Steuernummer\n- Support-E-Mail und Antwortzeiten\n- Marken-/Namensrecherche für „Optivance Digital“ und „Business Control Pro“ (keine Prüfung durchgeführt)\n"
      "- Lizenzbedingungen, Business-Team-Lizenz, Widerrufs-/Erstattungsregelung, Datenschutzerklärung, Impressum nach rechtlicher Prüfung\n- Preisfestlegung inkl. Business-Team-Preis; Steuerbehandlung der Verkäufe\n"
      "- Update-Regelung\n- Payhip-Konto, Produktanlage, Auszahlung (nur durch den Verkäufer; nichts wurde veröffentlicht)\n- Ergebnis des Excel-Tests (siehe 17_EXCEL_COMPATIBILITY_TESTS)\n")


# ------------------------------------------------------------------ marketing, upload, checklists
def edition_matrix(lang):
    """Markdown table from features.json; the workbook generator and this table are compared by a test."""
    de = lang == "de"
    lines = ["| " + ("Funktion" if de else "Feature") + " | " + " | ".join(PR.NAMES[t] for t in PR.TIERS) + " |", "|---|:-:|:-:|:-:|:-:|"]
    for area in PR.MATRIX["areas"]:
        lines.append(f"| **{area[lang]}** | | | | |")
        for f in area["features"]:
            level = PR.TIERS.index(f["from"])
            lines.append(f"| {f[lang]} | " + " | ".join("✓" if i >= level else "–" for i in range(4)) + " |")
    lines.append("| " + ("Preisvorschlag" if de else "Proposed price") + " | " + " | ".join(PR.price(t, lang) for t in PR.TIERS) + " |")
    return "\n".join(lines)


def marketing(out):
    d = os.path.join(out, "07_MARKETING_AND_SEO")
    w(os.path.join(d, "marketing_plan.md"), """
# Marketing in Kürze (Entwurf)

Start erst nach der Verkaufsfreigabe (Excel-Test, Rechtstexte, Anbieterdaten). Nichts wurde veröffentlicht.

**Kernaussage:** „Kontoauszug prüfen, bestätigen, abgeglichen – und Ihre Daten bleiben auf Ihrem Rechner.“ Sie gilt für Professional und Ultimate.

**Reihenfolge:** Lite kostenlos anbieten, Professional als Hauptprodukt zeigen, Basic und Ultimate als Einordnung daneben.

| Kanal | Material |
|---|---|
| Payhip-Seiten | `02_PAYHIP_UPLOAD_READY/payhip_ready/` |
| Kurzvideos | `04_PRODUCT_VIDEOS/`, Trailer mit 18 bis 20 s je Edition |
| Pinterest | 20 Pins in `pinterest/`, Texte in `pinterest_pin_texts.md` |
| Beiträge | `social_posts_30.md` |

**Erlaubte Aussagen:** makrofrei, lokal, ohne Abo, Deutsch und Englisch, feste erklärte Regeln, Kontrollsummen.

**Nicht erlaubt:** GoBD-konform, steuerlich geprüft, KI, „Excel-getestet“ ohne Nachweis, erfundene Bewertungen, Streichpreise ohne echten früheren Preis, künstliche Verknappung.

**90 Tage:** Tag 1–14 Testkauf und Lite veröffentlichen. Tag 15–45 zwei Videos und drei Beiträge je Woche, Fragen in die FAQ übernehmen. Tag 46–90 schwache Titel und Bilder einzeln ersetzen, Preise erst nach echten Verkäufen prüfen. Zielwerte legen Sie nach vier Wochen mit eigenen Zahlen fest.
""")
    w(os.path.join(d, "edition_comparison.md"), "# Editionsvergleich\n\nErzeugt aus `12_SOURCE_CODE/src/features.json`.\n\n" + edition_matrix("de") + "\n\n# Edition comparison\n\n" + edition_matrix("en"))
    w(os.path.join(out, "02_PAYHIP_UPLOAD_READY", "PAYHIP_UPLOAD_GUIDE.md"), f"""
# Payhip-Upload-Anleitung

**Nichts wurde hochgeladen oder veröffentlicht.** Alle Schritte führen Sie selbst aus.

Vorher: `15_RELEASE_CHECKLIST/RELEASE_CHECKLIST.md` abarbeiten und `12_SOURCE_CODE/src/seller_config.json` ausfüllen, dann neu bauen.

Je Edition liegt unter `payhip_ready/<edition>/` alles bereit:

1. Neues digitales Produkt anlegen. Name und Preis stehen in `product_sheet.md` (auch maschinenlesbar in `product.json`).
2. Kunden-ZIP aus dem Ordner hochladen und die SHA-256-Prüfsumme mit `product.json` vergleichen.
3. Beschreibung aus `description_de.md` oder `description_en.md` einfügen.
4. `cover.png` als erstes Bild, danach die Bilder aus `images/` in Reihenfolge; Alt-Texte aus `alt_texts.csv`.
5. Video verlinken oder hochladen, falls Ihr Tarif das erlaubt. Bildvorgaben von Payhip vor dem Upload prüfen.
6. Rechtstexte und Widerrufsfunktion prüfen, Testkauf durchführen, ZIP entpacken, erst dann veröffentlichen.

Reihenfolge der Produkte: {", ".join(PR.NAMES[t] for t in PR.TIERS)}.
""")


PINS = [("dashboard", {"de": "Alle Kennzahlen auf einen Blick", "en": "All your KPIs at a glance"}),
        ("receivables", {"de": "Forderungen und Altersstruktur", "en": "Receivables and aging"}),
        ("dunning", {"de": "Mahnübersicht mit Textentwürfen", "en": "Dunning overview with drafts"}),
        ("assistant", {"de": "Bankexport offline prüfen", "en": "Check bank exports offline"}),
        ("budget", {"de": "Budget je Kategorie und Monat (ab Professional)", "en": "Budget per category and month (Professional and up)"}),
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
            im = Image.open(src).convert("RGB").crop((68, 172, 1532, 840))
            navy = ImageChops.difference(im, Image.new("RGB", im.size, NAVY)).getbbox()          # without the blue area around a flat picture
            im = im.crop((8, navy[1] + 14, im.width - 8, navy[3] - 14)) if navy[3] - navy[1] < im.height - 8 else im
            pin = Image.new("RGB", (1000, 1500), NAVY)
            dr = ImageDraw.Draw(pin)
            fh, fs = ImageFont.truetype(FB, 62), ImageFont.truetype(FR, 34)
            while max(dr.textlength(x, font=fh) for x in head[lg].split()) > 880:
                fh = ImageFont.truetype(FB, fh.size - 2)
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
            dr.text((60, fy + sh.height + 22), "Bild mit erfundenen Demodaten" if lg == "de" else "Image with invented demo data", font=ImageFont.truetype(FR, 24), fill=(160, 180, 205))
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


def checklists(out):
    gaps = ", ".join(PR.SELLER[k]["label_de"] for k in PR.missing_seller_data())
    excel = PR.SELLER["excel_test"]["value"]
    w(os.path.join(out, "15_RELEASE_CHECKLIST", "RELEASE_CHECKLIST.md"), f"""
# Release-Checkliste {PR.VERSION}

Status: **{"bereit zur Entscheidung" if not PR.missing_seller_data() else "RELEASE CANDIDATE – noch nicht verkaufsfertig"}**

| Punkt | Nachweis | Status |
|---|---|---|
| Automatische Tests und Sicherheitsprüfungen | `10_QUALITY_ASSURANCE/v6/build_summary.json` | bei jedem Build geprüft |
| Pakete entpackt und gegen Prüfsummen verglichen | `22_RELEASE_MANIFEST/RELEASE_MANIFEST.json` | bei jedem Build geprüft |
| Excel-Engine von Microsoft 365 (Web): Öffnen und Berechnen | `17_EXCEL_COMPATIBILITY_TESTS/MICROSOFT_EXCEL_TEST_REPORT.md` | geprüft mit Version {PR.excel_result()["version"]} |
| Test in Excel für Windows oder Mac | `17_EXCEL_COMPATIBILITY_TESTS` | {excel or "**offen**"} |
| Anbieterdaten | `seller_config.json` | {"**offen:** " + gaps if gaps else "ausgefüllt"} |
| Rechtstexte, Widerrufsfunktion | `09_LEGAL_DRAFTS` | **offen**, Entwürfe |
| Preise und Team-Lizenz | `11_MARKET_RESEARCH` | Entscheidung des Anbieters |
| Marken- und Namensrecherche | – | **offen** |
| Testkauf bei Payhip | – | **offen** |
""")
    w(os.path.join(out, "00_EXECUTIVE_SUMMARY", "README_START_HERE.md"), f"""
# {PR.PRODUCT} {PR.MAJOR} – Einstieg für den Anbieter

Kunden erhalten nur die vier ZIPs aus `01_PAYHIP_CUSTOMER_PACKAGES`.

1. `00_EXECUTIVE_SUMMARY/FINAL_COMMERCIAL_QUALITY_REPORT.md` – was sich geändert hat und was offen ist
2. `15_RELEASE_CHECKLIST` – was vor dem Verkauf fehlt
3. `17_EXCEL_COMPATIBILITY_TESTS` – was in Excel geprüft ist und was Sie noch testen sollten
4. `02_PAYHIP_UPLOAD_READY/PAYHIP_UPLOAD_GUIDE.md` – Veröffentlichung

Es wurde nichts auf einer Verkaufsplattform veröffentlicht.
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
        ("Import-Assistent (Pro/Ultimate): Demo-Mappe verbinden, test_bank_import.csv übernehmen, neue Mappe in Excel öffnen", "keine Reparaturmeldung; Bankauswertung: Differenz 0,00"),
        ("Import-Assistent: test_bank_import.csv kopieren und in Blatt Bankdaten einfügen", "Datum und Betrag kommen als Datum/Zahl an"),
        ("Umgezogene Mappe (V5 nach V6) in Excel öffnen", "keine Reparaturmeldung; Dashboard wie in der alten Mappe"),
        ("Mappe in Excel speichern und danach erneut mit dem Import-Assistenten verbinden", "Verbindung gelingt"),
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

Öffnen und Berechnen sind mit der Excel-Engine von Microsoft 365 im Web geprüft (Version und Ergebnis: `MICROSOFT_EXCEL_TEST_REPORT.md`). **Das ersetzt keinen Test im Excel-Programm:** Eingabe, Druck, Blattschutz und Diagrammdarstellung wurden dort nicht geprüft. Bitte alle Zeilen in `excel_test_protocol.csv` auf diesen Plattformen ausführen und das Ergebnis eintragen:

- Microsoft Excel 365 (Windows) – Status: NICHT GETESTET
- Microsoft Excel 365 (macOS) – Status: NICHT GETESTET
- Excel 2021 / 2019 / 2016 (Windows) – Status: NICHT GETESTET

Die Referenzwerte sind die in den Demo-Dateien gespeicherten LibreOffice-Ergebnisse. Weicht ein Excel-Wert ab, bitte Datei, Zelle, Excel-Version und Wert festhalten.

`test_bank_import.csv` enthält sechs Zeilen: zwei gültige Buchungen, ein exaktes Duplikat, ein ungültiges Datum (31.02.), einen ungültigen Betrag und eine Zeile mit „=“ am Anfang des Buchungstexts. Erwartet: gültige Zeilen OK/Prüfen, Duplikat markiert, ungültige Zeilen Fehler, Formelzeichen gekennzeichnet. Datumsformat „TT.MM.JJJJ“ und Dezimaltrennzeichen „Komma“ einstellen. Die CSV nicht doppelklicken, sondern mit allen Spalten als Text importieren.

Beim Öffnen auf Reparaturmeldungen, Sicherheitswarnungen, #NAME?-Fehler, abweichende Diagramme und Seitenumbrüche achten. Ergebnis erst nach vollständigem Durchlauf als „getestet“ melden.
""")


def main():
    imgdir, out, xlsx = sys.argv[1:4]
    n = market(out)
    descriptions(out)
    support(out)
    EX.support(out)
    legal(out)
    EX.legal(out)
    marketing(out)
    EX.marketing(out)
    checklists(out)
    p = pins(imgdir, out)
    excel_tests(xlsx, out)
    print("market products:", n, "faq:", len(T.FAQ), "pins:", p)


if __name__ == "__main__":
    main()
