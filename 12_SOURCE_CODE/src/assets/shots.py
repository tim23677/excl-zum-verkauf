"""Payhip product images built from REAL renders of the release workbooks.
Pipeline: xlsx -> LibreOffice PDF -> pdftoppm PNG -> auto-crop -> 16:9 frame with caption (SVG -> PNG).
Nothing is mocked: every image shows an actual sheet of the demo workbook (fictional demo data).
Rendering is done with LibreOffice, NOT Excel - the images show the layout, not an Excel screenshot.
Usage: python3 -I shots.py XLSX_DIR OUT_DIR"""
import base64
import csv
import io
import os
import re
import shutil
import subprocess  # nosec B404 - fixed argument lists, no shell
import sys
import tempfile

from PIL import Image, ImageChops

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE), os.path.join(os.path.dirname(HERE), "generator")]
import branding as BR  # noqa: E402 - needs the path above
import lo_recalc  # noqa: E402

import product as PR  # noqa: E402

W, H = 1600, 900
FRAME = (80, 200, 1440, 630)  # x, y, w, h of the white screenshot frame

# (key, needle DE, needle EN, title DE, title EN, subtitle DE, subtitle EN, max content height / width)
ULT = [
    ("dashboard", "Management-Dashboard", "Management Dashboard", "Management-Dashboard", "Management dashboard",
     "20 Kennzahlen, Diagramme und Prognose auf einen Blick", "20 KPIs, charts and outlook at a glance", 0.70),
    ("bankanalysis", "Bankauswertung", "Bank Analysis", "Bankauswertung und Abgleich", "Bank analysis and reconciliation", "Bank und Buchungen stimmen überein – oder Sie sehen, wo nicht", "Bank and entries agree – or you see where they do not", 0.70),
    ("health", "Unternehmensgesundheit", "Company Health", "Unternehmensgesundheit", "Company health", "Kennzahlen und Warnhinweise auf Basis Ihrer Daten", "Key figures and warnings based on your data", 0.70),
    ("receivables", "Forderungen", "Receivables", "Forderungen und Altersstruktur", "Receivables and aging",
     "Offene Posten nach Tagen überfällig, je Kunde", "Open items by days overdue, per customer", 0.62),
    ("dunning", "Mahnübersicht", "Dunning Overview", "Mahnübersicht mit Textentwürfen", "Dunning overview with text drafts",
     "Entwürfe zum Kopieren – nichts wird automatisch versendet", "Drafts to copy – nothing is sent automatically", 0.62),
    ("budget", "Budget und Abweichungsanalyse", "Budget and Variance", "Budget und Abweichungen", "Budget and variances",
     "Plan gegen Ist je Kategorie und Monat", "Plan versus actual per category and month", 0.62),
    ("report", "Managementbericht", "Management Report", "Managementbericht", "Management report",
     "Kennzahlen und Auswertung für Entscheidungen", "Key figures and analysis for decisions", 0.62),
    ("quote", "Angebots- und Rechnungsvorlage", "Quote and Invoice Template", "Angebots- und Rechnungsvorlage", "Quote and invoice template",
     "Zum Ausfüllen und Drucken – ohne automatischen Versand", "To fill in and print – no automatic sending", 0.70),
    ("projects", "Projekte und Projektcontrolling", "Projects and Project", "Projektcontrolling", "Project controlling",
     "Budget, Ist und Marge je Projekt", "Budget, actual and margin per project", 0.62),
    ("breakeven", "Break-even-Analyse", "Break-even Analysis", "Break-even-Analyse", "Break-even analysis",
     "Ab welchem Umsatz sich das Geschäft trägt", "The revenue at which the business breaks even", 0.62),
    ("scenarios", "Szenarien", "Scenarios", "Szenarien", "Scenarios",
     "Annahmen vergleichen – keine Prognose", "Compare assumptions – not a forecast", 0.85),
    ("outlook", "12-Monats-Liquiditätsprognose", "12-Month Liquidity Outlook", "12-Monats-Liquiditätsprognose", "12-month liquidity outlook",
     "Kassenbestand je Monat aus Ihren Annahmen", "Cash position per month from your assumptions", 0.62),
    ("kpi", "Erweiterte Kennzahlen", "Extended KPIs", "Erweiterte Kennzahlen", "Extended KPIs",
     "Rentabilität, Kundenkonzentration, DSO und mehr", "Profitability, customer concentration, DSO and more", 0.62),
    ("loan", "Darlehens- und Tilgungsrechner", "Loan and Repayment", "Darlehens- und Tilgungsrechner", "Loan and repayment calculator",
     "Tilgungsplan je Monat, ohne Sondertilgungen", "Monthly repayment schedule, without extra payments", 0.62),
    ("invest", "Investitionsrechnung", "Investment Appraisal", "Investitionsrechnung", "Investment appraisal",
     "Kapitalwert, interner Zins und Amortisation", "Net present value, internal rate of return and payback", 0.62),
    ("stress", "Liquiditäts-Stresstest", "Liquidity Stress Test", "Liquiditäts-Stresstest", "Liquidity stress test",
     "Was passiert, wenn Kunden später zahlen?", "What happens if customers pay later?", 0.62),
    ("subs", "Abo- und Vertragsverwaltung", "Subscription Manager", "Abo- und Vertragsverwaltung", "Subscription manager",
     "Laufende Verträge und Kündigungsfristen im Blick", "Running contracts and notice periods at a glance", 0.62),
    ("quality", "Datenqualität", "Data Quality", "Datenqualität", "Data quality",
     "Formel- und Datenprüfungen vor dem Abschluss", "Formula and data checks before closing", 0.62),
    ("income", "Einnahmen", "Income", "Einnahmen und Ausgaben", "Income and expenses", "Erfassung in Tabellen mit Auswahllisten", "Entry in tables with dropdown lists", 0.62),
    ("invoices", "Rechnungen", "Invoices", "Rechnungsverwaltung", "Invoice management", "Rechnungen und Gutschriften mit Status", "Invoices and credit notes with status", 0.62),
    ("customers", "Kunden", "Customers", "Kunden und Lieferanten", "Customers and suppliers", "Stammdaten mit Umsatz und offenen Posten", "Master data with revenue and open items", 0.62),
]
PRO = [
    ("dashboard", "Dashboard", "Dashboard", "Dashboard", "Dashboard", "Einnahmen, Ausgaben, Forderungen und Liquidität", "Income, expenses, receivables and liquidity", 0.70),
    ("bankanalysis", "Bankauswertung", "Bank Analysis", "Bankauswertung und Abgleich", "Bank analysis and reconciliation", "Bank und Buchungen stimmen überein – oder Sie sehen, wo nicht", "Bank and entries agree – or you see where they do not", 0.70),
    ("health", "Unternehmensgesundheit", "Company Health", "Unternehmensgesundheit", "Company health", "Kennzahlen und Warnhinweise auf Basis Ihrer Daten", "Key figures and warnings based on your data", 0.70),
    ("receivables", "Forderungen", "Receivables", "Forderungen und Altersstruktur", "Receivables and aging", "Offene Posten nach Tagen überfällig", "Open items by days overdue", 0.62),
    ("dunning", "Mahnübersicht", "Dunning Overview", "Mahnübersicht mit Textentwürfen", "Dunning overview with text drafts", "Entwürfe zum Kopieren – nichts wird automatisch versendet", "Drafts to copy – nothing is sent automatically", 0.62),
    ("budget", "Budget und Abweichungsanalyse", "Budget and Variance", "Budget und Abweichungen", "Budget and variances", "Plan gegen Ist", "Plan versus actual", 0.62),
    ("liquidity", "Liquiditätsübersicht", "Liquidity Overview", "Liquiditätsübersicht", "Liquidity overview", "Zahlungsein- und -ausgänge im Blick", "Cash in and out at a glance", 0.62),
    ("quote", "Angebots- und Rechnungsvorlage", "Quote and Invoice Template", "Angebots- und Rechnungsvorlage", "Quote and invoice template", "Zum Ausfüllen und Drucken – ohne automatischen Versand", "To fill in and print – no automatic sending", 0.70),
    ("closing", "Monatsabschluss-Bericht", "Month-End Closing Report", "Monatsabschluss-Bericht", "Month-end closing report", "Kennzahlen und Prüfpunkte je Monat", "Key figures and checks per month", 0.62),
]
BASIC = [
    ("dashboard", "Dashboard", "Dashboard", "Dashboard", "Dashboard", "Einnahmen, Ausgaben und Überschuss", "Income, expenses and surplus", 0.70),
    ("income", "Einnahmen", "Income", "Einnahmen erfassen", "Record income", "Eingabe in einer Tabelle mit Auswahllisten", "Entry in a table with dropdown lists", 0.62),
    ("compare", "Jahresvergleich", "Year Comparison", "Jahresvergleich", "Year comparison", "Zwei Jahre nebeneinander", "Two years side by side", 0.62),
    ("budget", "Budget", "Budget", "Budgetplanung", "Budget planning", "Jahresplan je Kategorie", "Annual plan per category", 0.62),
    ("fixed", "Fixkostenverwaltung", "Fixed Cost Management", "Fixkostenverwaltung", "Fixed cost management", "Wiederkehrende Kosten planen", "Plan recurring costs", 0.62),
    ("goals", "Spar- und Unternehmensziele", "Savings and Company Goals", "Spar- und Unternehmensziele", "Savings and company goals", "Fortschritt je Ziel", "Progress per goal", 0.62),
]
LITE = [
    ("dashboard", "Dashboard", "Dashboard", "Dashboard", "Dashboard", "Einnahmen und Ausgaben auf einen Blick", "Income and expenses at a glance", 0.70),
    ("income", "Einnahmen", "Income", "Einnahmen", "Income", "Einfach erfassen", "Simple to record", 0.62),
    ("expenses", "Ausgaben", "Expenses", "Ausgaben", "Expenses", "Mit Kategorien", "With categories", 0.62),
]
EDITIONS = {"ultimate": ULT, "pro": PRO, "basic": BASIC, "lite": LITE}
NAMES = {"ultimate": "Ultimate", "pro": "Professional", "basic": "Basic", "lite": "Lite"}


def run(cmd, timeout=600):
    return subprocess.run(cmd, check=True, capture_output=True, timeout=timeout)  # nosec B603 - fixed argv, no shell


def render_pdf(xlsx, outdir):
    pdf = os.path.join(outdir, os.path.splitext(os.path.basename(xlsx))[0] + ".pdf")
    if os.path.exists(pdf) and os.path.getmtime(pdf) > os.path.getmtime(xlsx):
        return pdf
    locale = "de-DE" if "_de_" in os.path.basename(xlsx) else "en-US"
    with tempfile.TemporaryDirectory(prefix="lo_shots_") as prof:
        os.makedirs(os.path.join(prof, "user"))
        with open(os.path.join(prof, "user", "registrymodifications.xcu"), "w", encoding="utf-8") as fh:
            fh.write(lo_recalc.XCU.replace("</oor:items>", '<item oor:path="/org.openoffice.Setup/L10N"><prop oor:name="ooSetupSystemLocale" oor:op="fuse">'
                                           f"<value>{locale}</value></prop></item></oor:items>"))
        run(["soffice", "-env:UserInstallation=file://" + prof, "--headless", "--convert-to", "pdf", "--outdir", outdir, xlsx])
    return pdf


def page_titles(pdf):
    n = int(re.search(r"Pages:\s+(\d+)", run(["pdfinfo", pdf]).stdout.decode()).group(1))
    titles = []
    for p in range(1, n + 1):
        txt = run(["pdftotext", "-f", str(p), "-l", str(p), "-layout", pdf, "-"]).stdout.decode("utf-8", "replace")
        lines = [ln.strip() for ln in txt.splitlines() if ln.strip()]
        titles.append(lines[0] if lines else "")
    return titles


def find_page(titles, needle):
    for i, t in enumerate(titles):
        if t.startswith(needle):
            return i + 1
    for i, t in enumerate(titles):
        if needle.lower() in t.lower():
            return i + 1
    return None


def raster(pdf, page, dpi=170):
    with tempfile.TemporaryDirectory() as td:
        root = os.path.join(td, "pg")
        run(["pdftoppm", "-f", str(page), "-l", str(page), "-r", str(dpi), "-png", "-singlefile", pdf, root])
        with Image.open(root + ".png") as fh:
            return fh.convert("RGB")


def crop_content(im, max_ratio):
    """Crop to the content (ignores the page footer), keep the top part when the sheet is tall."""
    w, h = im.size
    body = im.crop((0, 0, w, int(h * 0.94)))
    bg = Image.new("RGB", body.size, (255, 255, 255))
    bbox = ImageChops.difference(body, bg).getbbox()
    if not bbox:
        return body
    pad = 12
    x0, y0, x1, y1 = max(0, bbox[0] - pad), max(0, bbox[1] - pad), min(w, bbox[2] + pad), min(body.size[1], bbox[3] + pad)
    c = body.crop((x0, y0, x1, y1))
    cw, ch = c.size
    if ch > cw * max_ratio:
        c = c.crop((0, 0, cw, int(cw * max_ratio)))
        cw, ch = c.size
    if cw > ch * 3.2:  # very wide sheet: show the left part so the text stays readable at 1600 px
        c = c.crop((0, 0, int(ch * 3.2), ch))
    return c


def b64png(im):
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii")


def compose_image(shot, title, sub, edition, lang, path, renderer=None):
    fx, fy, fw, fh = FRAME
    sw, sh = shot.size
    sc = min((fw - 24) / sw, (fh - 24) / sh)
    nw, nh = int(sw * sc), int(sh * sc)
    ix, iy = fx + (fw - nw) // 2, fy + (fh - nh) // 2
    small = shot.resize((nw, nh), Image.LANCZOS)
    foot = ("Echter Screenshot aus dem Produkt · fiktive Demodaten · Darstellung: LibreOffice" if lang == "de"
            else "Real screenshot from the product · fictional demo data · rendered with LibreOffice")
    if renderer:
        foot = foot.replace("LibreOffice", renderer)
    body = BR.symbol(80, 40, 90)
    body += BR.left_text(title, 195, 92, 54, BR.WHITE, True)
    body += BR.left_text(sub, 197, 140, 28, "#BFD3E6", False)
    body += f'<rect x="{fx - 6}" y="{fy - 6}" width="{fw + 12}" height="{fh + 12}" rx="18" fill="{BR.EMERALD}"/>'
    body += f'<rect x="{fx}" y="{fy}" width="{fw}" height="{fh}" rx="14" fill="#FFFFFF"/>'
    body += f'<image x="{ix}" y="{iy}" width="{nw}" height="{nh}" xlink:href="data:image/png;base64,{b64png(small)}"/>'
    body += BR.left_text(f"Business Control Pro {NAMES[edition]} · Optivance Digital", 80, 878, 22, BR.WHITE, True)
    foot_w = BR.text_width(foot, 20, False)
    body += BR.left_text(foot, W - 80 - foot_w, 878, 20, "#9FB6CD", False)
    svg = BR.compose(W, H, BR.NAVY, body).replace("<svg ", '<svg xmlns:xlink="http://www.w3.org/1999/xlink" ', 1)
    BR.png(svg, path)


def hero(shot, edition, lang, path):
    """16:9 title image: brand, edition, three facts and one real dashboard screenshot."""
    sw, sh = shot.size
    bw, bh = 780, 430
    sc = min(bw / sw, bh / sh)
    nw, nh = int(sw * sc), int(sh * sc)
    small = shot.resize((nw, nh), Image.LANCZOS)
    facts = {
        "ultimate": (["Projekte, Lager, Prognose", "Stresstest und Investitionsrechnung", "Bankimport mit Abgleich, offline"],
                     ["Projects, stock, outlook", "Stress test and investment appraisal", "Bank import with reconciliation, offline"]),
        "pro": (["Rechnungen und Forderungen", "Mahnübersicht mit Textentwürfen", "Bankimport mit Abgleich, offline"],
                ["Invoices and receivables", "Dunning overview with text drafts", "Bank import with reconciliation, offline"]),
        "basic": (["Jahresübersicht und Jahresvergleich", "Budget, Sparziele, Fixkosten", "Dashboard mit Diagrammen"],
                  ["Annual overview and year comparison", "Budget, savings goals, fixed costs", "Dashboard with charts"]),
        "lite": (["Einnahmen und Ausgaben", "Monatsübersicht und Dashboard", "Kostenlos – ohne Makros"],
                 ["Income and expenses", "Monthly overview and dashboard", "Free – macro-free"]),
    }[edition][0 if lang == "de" else 1]
    body = BR.symbol(80, 60, 110)
    body += BR.left_text("OPTIVANCE", 215, 112, 44, BR.WHITE, True, 4) + BR.left_text("DIGITAL", 217, 150, 22, BR.EMERALD, False, 8)
    body += BR.left_text("Business Control Pro", 80, 330, 84, BR.WHITE, True)
    body += f'<rect x="80" y="355" width="{40 + BR.text_width(NAMES[edition], 56) + 40}" height="90" rx="18" fill="{BR.EMERALD}"/>'
    body += BR.left_text(NAMES[edition], 120, 420, 56, BR.WHITE, True)
    for i, ft in enumerate(facts):
        body += f'<circle cx="95" cy="{512 + i * 56 - 9}" r="9" fill="{BR.EMERALD}"/>' + BR.left_text(ft, 120, 512 + i * 56, 30, BR.WHITE, False)
    tag = "Excel-Vorlage · ohne Makros · Deutsch + Englisch" if lang == "de" else "Excel template · macro-free · German + English"
    body += BR.left_text(tag, 80, 800, 26, "#BFD3E6", False)
    body += BR.left_text(BR.C.SLOGAN, 80, 856, 28, BR.EMERALD, True)
    fx, fy = 760, 380
    body += f'<rect x="{fx - 6}" y="{fy - 6}" width="{nw + 12}" height="{nh + 12}" rx="14" fill="{BR.EMERALD}"/>'
    body += f'<rect x="{fx}" y="{fy}" width="{nw}" height="{nh}" rx="10" fill="#FFFFFF"/>'
    body += f'<image x="{fx}" y="{fy}" width="{nw}" height="{nh}" xlink:href="data:image/png;base64,{b64png(small)}"/>'
    note = "Screenshot: fiktive Demodaten" if lang == "de" else "Screenshot: fictional demo data"
    body += BR.left_text(note, fx, fy + nh + 40, 20, "#9FB6CD", False)
    svg = BR.compose(W, H, BR.NAVY, body).replace("<svg ", '<svg xmlns:xlink="http://www.w3.org/1999/xlink" ', 1)
    BR.png(svg, path)


CONTENTS = {
    "lite": [("Arbeitsmappe leer und mit Demodaten", "Blank workbook and demo workbook"), ("Offline-Seite für Umzug und Sicherung", "Offline page for moving data and backups"),
             ("Schnellstart als PDF, Deutsch und Englisch", "Quick start as PDF, German and English")],
    "basic": [("Arbeitsmappe leer und mit Demodaten", "Blank workbook and demo workbook"), ("5 Branchen-Demos mit fiktiven Daten", "5 industry demos with fictional data"),
              ("Offline-Seite für Umzug und Sicherung", "Offline page for moving data and backups"), ("Handbuch und Schnellstart, Deutsch und Englisch", "Manual and quick start, German and English")],
}
CONTENTS["pro"] = CONTENTS["ultimate"] = [*CONTENTS["basic"][:2], ("Import-Assistent für Bankdateien (offline)", "Import Assistant for bank files (offline)"), CONTENTS["basic"][3]]
COMPARE = [("Einnahmen, Ausgaben, Dashboard", "Income, expenses, dashboard", 0), ("Budget, Ziele, Jahresvergleich", "Budget, goals, year comparison", 1),
           ("Rechnungen, Forderungen, Frühwarnung", "Invoices, receivables, early warnings", 2), ("Bankimport mit Zuordnung und Abgleich", "Bank import with matching and reconciliation", 2),
           ("Projekte, Lager, Kalkulation", "Projects, stock, pricing", 3), ("Szenarien, Prognose, Stresstest", "Scenarios, outlook, stress test", 3),
           ("Darlehen, Personal, Investition", "Loan, staff cost, investment", 3)]
TIERS = ["lite", "basic", "pro", "ultimate"]


def frame_head(title, sub):
    return BR.symbol(80, 40, 90) + BR.left_text(title, 195, 92, 54, BR.WHITE, True) + BR.left_text(sub, 197, 140, 28, "#BFD3E6", False)


def save_svg(body, path):
    BR.png(BR.compose(W, H, BR.NAVY, body).replace("<svg ", '<svg xmlns:xlink="http://www.w3.org/1999/xlink" ', 1), path)


def contents_image(edition, lang, path):
    de = lang == "de"
    body = frame_head("Lieferumfang" if de else "What you get", f"Business Control Pro {NAMES[edition]}")
    for i, pair in enumerate(CONTENTS[edition]):
        y = 230 + i * 140
        body += f'<rect x="80" y="{y}" width="1440" height="112" rx="16" fill="#FFFFFF"/><circle cx="150" cy="{y + 56}" r="26" fill="{BR.EMERALD}"/>'
        body += BR.left_text(pair[0 if de else 1], 215, y + 70, 40, BR.NAVY, True)
    body += BR.left_text("Digitales Produkt · kein Datenträger" if de else "Digital product · no physical media", 80, 860, 24, "#9FB6CD", False)
    save_svg(body, path)


def compare_image(edition, lang, path):
    de = lang == "de"
    body = frame_head("Editionsvergleich" if de else "Edition comparison", "Lite · Basic · Professional · Ultimate")
    body += '<rect x="80" y="190" width="1440" height="650" rx="16" fill="#FFFFFF"/>'
    cur = TIERS.index(edition)
    body += f'<rect x="{760 + cur * 190 - 90}" y="200" width="180" height="630" rx="12" fill="#E3F5EE"/>'
    for j, t in enumerate(TIERS):
        label = "Pro" if t == "pro" else NAMES[t]
        body += BR.left_text(label, 760 + j * 190 - BR.text_width(label, 30) / 2, 250, 30, BR.NAVY, True)
    for i, (a, b, level) in enumerate(COMPARE):
        y = 320 + i * 74
        body += BR.left_text(a if de else b, 110, y + 8, 27, BR.NAVY, False)
        for j in range(4):
            x = 760 + j * 190
            body += (f'<circle cx="{x}" cy="{y}" r="15" fill="{BR.EMERALD}"/>' if j >= level
                     else f'<rect x="{x - 14}" y="{y - 2}" width="28" height="4" fill="#9AA8BA"/>')
    save_svg(body, path)


def laptop_image(shot, edition, lang, path):
    de = lang == "de"
    sc = min(940 / shot.size[0], 540 / shot.size[1])
    nw, nh = int(shot.size[0] * sc), int(shot.size[1] * sc)
    small = shot.resize((nw, nh), Image.LANCZOS)
    body = frame_head(f"Business Control Pro {NAMES[edition]}", "Lokal in Excel-Datei, ohne Abo" if de else "A local Excel file, no subscription")
    body += '<rect x="300" y="190" width="1000" height="600" rx="28" fill="#1B2430"/><rect x="320" y="210" width="960" height="560" rx="8" fill="#FFFFFF"/>'
    body += f'<image x="{320 + (960 - nw) // 2}" y="{210 + (560 - nh) // 2}" width="{nw}" height="{nh}" xlink:href="data:image/png;base64,{b64png(small)}"/>'
    body += '<path d="M190 790 H1410 L1370 828 H230 Z" fill="#C9D3E0"/><rect x="720" y="790" width="160" height="12" rx="6" fill="#9AA8BA"/>'
    body += BR.left_text("Montage mit echtem Produkt-Rendering und fiktiven Demodaten" if de else "Mockup with a real product rendering and fictional demo data", 80, 878, 22, "#9FB6CD", False)
    save_svg(body, path)


def build_edition(edition, xlsx_dir, out_dir, pdf_dir, rows, report):
    for lang in ("de", "en"):
        xlsx = os.path.join(xlsx_dir, f"bcp_{edition}_{lang}_demo.xlsx")
        pdf = render_pdf(xlsx, pdf_dir)
        titles = page_titles(pdf)
        idx = 0
        for spec in EDITIONS[edition]:
            key, nde, nen, tde, ten, sde, sen, ratio = spec
            page = find_page(titles, nde if lang == "de" else nen)
            if page is None:
                report.append(f"MISSING page {edition}/{lang}/{key}")
                continue
            idx += 1
            shot = crop_content(raster(pdf, page), ratio)
            name = f"{edition}_{lang}_{idx:02d}_{key}.png"
            title, sub = (tde, sde) if lang == "de" else (ten, sen)
            compose_image(shot, title, sub, edition, lang, os.path.join(out_dir, name))
            alt = (f"Business Control Pro {NAMES[edition]}: {title} – {sub}. Screenshot mit fiktiven Demodaten." if lang == "de"
                   else f"Business Control Pro {NAMES[edition]}: {title} – {sub}. Screenshot with fictional demo data.")
            rows.append((name, lang, edition, alt))
            if key == "dashboard":
                label = f"Business Control Pro {NAMES[edition]}: "
                for suffix, func, de_t, en_t in (("90_laptop", None, "Darstellung am Laptop", "Shown on a laptop"),
                                                 ("91_contents", contents_image, "Lieferumfang", "What you get"),
                                                 ("92_comparison", compare_image, "Editionsvergleich", "Edition comparison")):
                    extra = f"{edition}_{lang}_{suffix}.png"
                    if func:
                        func(edition, lang, os.path.join(out_dir, extra))
                    else:
                        laptop_image(shot, edition, lang, os.path.join(out_dir, extra))
                    rows.append((extra, lang, edition, label + (de_t if lang == "de" else en_t) + "."))
                hero(shot, edition, lang, os.path.join(out_dir, f"{edition}_{lang}_00_hero.png"))
                rows.append((f"{edition}_{lang}_00_hero.png", lang, edition,
                             f"Business Control Pro {NAMES[edition]} von Optivance Digital: Excel-Vorlage mit Dashboard." if lang == "de"
                             else f"Business Control Pro {NAMES[edition]} by Optivance Digital: Excel template with dashboard."))


def demo_statement(page, lang):
    """Invented bank statement that refers to open invoices of the linked demo workbook."""
    invoices = page.evaluate("[...document.querySelectorAll('#invoices option')].map(o => [o.value, o.textContent])")
    money = [(i, t.split(" · ")[0], int(re.sub(r"\D", "", t.split(" · ")[1]))) for i, t in invoices if "-" not in t.split(" · ")[1]]
    de = lang == "de"

    def amount(cents):
        text = f"{abs(cents) // 100},{abs(cents) % 100:02d}" if de else f"{abs(cents) / 100:.2f}"
        return ("-" if cents < 0 else "") + text
    (a, b, c), day = money[:3], (lambda n: f"{n:02d}.09.2026" if de else f"2026-09-{n:02d}")
    rows = [(1, a[2], a[1], ("Rechnung " if de else "Invoice ") + a[0]), (2, b[2] * 98 // 100, b[1], b[0] + (" abzgl. 2 % Skonto" if de else " less 2% discount")),
            (2, -85000, "Vermieter Muster" if de else "Landlord Sample", "Miete September" if de else "RENT September"), (3, c[2] // 2, c[1], ("Teilzahlung " if de else "Partial payment ") + c[0]),
            (4, -150000, "Inhaber" if de else "Owner", "Privatentnahme" if de else "Private withdrawal"), (5, -2499, "CLOUDSOFT", "Abo" if de else "Subscription"),
            (5, -2499, "CLOUDSOFT", "Abo" if de else "Subscription"), (31, -1200, "Unbekannt" if de else "Unknown", "Datum ungültig" if de else "invalid date")]
    sep, head = (";", "Buchungstag;Betrag;Name;Verwendungszweck") if de else (",", "Date,Amount,Payee,Purpose")
    return "\n".join([head] + [sep.join((day(d), amount(x), n, p)) for d, x, n, p in rows])


TEXTS = {"assistant": (("Import-Assistent: prüfen und zuordnen", "Rechnungen, Skonto und Dubletten erkennen – offline im Browser"), ("Import Assistant: review and assign", "Recognises invoices, discounts and duplicates – offline in the browser")),
         "takeover": (("Übernahme mit Vorschau und Kontrolle", "Jeder Umsatz genau einmal gebucht, Ihre Originaldatei bleibt unverändert"), ("Takeover with preview and control", "Every transaction posted exactly once, your original file stays unchanged"))}


def assistant_images(xlsx_dir, assistant_dir, out_dir, rows):
    """Screenshots of the shipped Import Assistant with the demo workbook and an invented statement (headless Chromium)."""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p, tempfile.TemporaryDirectory() as tmp:
        browser = p.chromium.launch()
        for lang in ("de", "en"):
            context = browser.new_context(viewport={"width": 1300, "height": 860}, device_scale_factor=1.6, accept_downloads=True, locale="de-DE" if lang == "de" else "en-US")
            page = context.new_page()
            page.on("dialog", lambda d: d.accept())
            page.goto("file://" + os.path.abspath(os.path.join(assistant_dir, PR.ASSISTANT[lang])))
            page.set_input_files("#fileBook", os.path.join(xlsx_dir, f"bcp_pro_{lang}_demo.xlsx"))
            page.wait_for_selector("#dropBook.set")
            page.wait_for_timeout(400)
            statement = os.path.join(tmp, f"{'Kontoauszug' if lang == 'de' else 'Statement'}_2026-09.csv")
            with open(statement, "w", encoding="utf-8") as fh:
                fh.write(demo_statement(page, lang))
            samples = os.path.join(out_dir, "_samples")                # also shipped to customers, so they can repeat what the images show
            os.makedirs(samples, exist_ok=True)
            shutil.copyfile(statement, os.path.join(samples, "Beispiel_Kontoauszug.csv" if lang == "de" else "Sample_Bank_Statement.csv"))
            page.set_input_files("#fileBank", statement)
            page.wait_for_selector("#rows tbody tr")
            page.wait_for_timeout(500)
            shots = {}
            box = page.locator("#work > .card").first
            shots["assistant"] = Image.open(io.BytesIO(box.screenshot())).convert("RGB")
            for _ in range(5):                                       # settle open decisions, as a user would
                select = page.query_selector("#rows td:last-child select:has(option[value='2'])")
                if not select:
                    break
                select.select_option("0")
                page.wait_for_timeout(300)
            with page.expect_download():
                page.click("#takeover")
            page.wait_for_selector("#done .good")
            page.wait_for_timeout(300)
            page.evaluate("document.querySelector('#toast').className = 'toast hide'")
            shots["takeover"] = Image.open(io.BytesIO(page.locator("#work > .card").last.screenshot())).convert("RGB")
            context.close()
            for key, shot in shots.items():
                title, sub = TEXTS[key][0 if lang == "de" else 1]
                w, h = shot.size
                shot = shot.crop((0, 0, w, min(h, int(w * 0.62))))
                for edition in ("pro", "ultimate"):
                    name = f"{edition}_{lang}_02_{key}.png"
                    compose_image(shot, title, sub, edition, lang, os.path.join(out_dir, name), renderer="Chromium")
                    rows.append((name, lang, edition, f"Business Control Pro {NAMES[edition]}: {title}. " + ("Screenshot mit erfundenen Daten." if lang == "de" else "Screenshot with invented data.")))
        browser.close()


def main(xlsx_dir, out_dir, assistant_dir):
    pdf_dir = os.path.join(out_dir, "_pdf")
    os.makedirs(pdf_dir, exist_ok=True)
    rows, report = [], []
    for ed in ("ultimate", "pro", "basic", "lite"):
        build_edition(ed, xlsx_dir, out_dir, pdf_dir, rows, report)
    assistant_images(xlsx_dir, assistant_dir, out_dir, rows)
    with open(os.path.join(out_dir, "alt_texts.csv"), "w", encoding="utf-8", newline="") as fh:
        cw = csv.writer(fh)
        cw.writerow(["file", "lang", "edition", "alt"])
        cw.writerows(sorted(rows))
    print(len(rows), "images;", "problems:", report or "none")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3])
