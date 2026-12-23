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
FRAME = (60, 168, 1480, 676)  # x, y, w, h of the white screenshot frame

# (key, needle DE, needle EN, title DE, title EN, subtitle DE, subtitle EN)
ULT = [
    ("dashboard", "Management-Dashboard", "Management Dashboard", "Management-Dashboard", "Management dashboard",
     "Ergebnis, offene Posten und Liquidität auf einen Blick", "Results, open items and liquidity at a glance"),
    ("bankanalysis", "Bankauswertung", "Bank Analysis", "Bankauswertung und Abgleich", "Bank analysis and reconciliation", "Bank und Buchungen stimmen überein – oder Sie sehen, wo nicht", "Bank and entries agree – or you see where they do not"),
    ("health", "Unternehmensgesundheit", "Company Health", "Unternehmensgesundheit", "Company health", "Kennzahlen und Warnhinweise auf Basis Ihrer Daten", "Key figures and warnings based on your data"),
    ("receivables", "Forderungen", "Receivables", "Forderungen und Altersstruktur", "Receivables and aging",
     "Offene Posten nach Tagen überfällig", "Open items by days overdue"),
    ("dunning", "Mahnübersicht", "Dunning Overview", "Mahnübersicht mit Textentwürfen", "Dunning overview with text drafts",
     "Entwürfe zum Kopieren – nichts wird automatisch versendet", "Drafts to copy – nothing is sent automatically"),
    ("budget", "Budget und Abweichungsanalyse", "Budget and Variance", "Budget und Abweichungen", "Budget and variances",
     "Plan gegen Ist je Kategorie", "Plan versus actual per category"),
    ("report", "Managementbericht", "Management Report", "Managementbericht", "Management report",
     "Kennzahlen und Auswertung für Entscheidungen", "Key figures and analysis for decisions"),
    ("quote", "Dokumenttyp", "Document type", "Angebots- und Rechnungsvorlage", "Quote and invoice template",
     "Zum Ausfüllen und Drucken – ohne automatischen Versand", "To fill in and print – no automatic sending"),
    ("projects", "Projekte und Projektcontrolling", "Projects and Project", "Projektcontrolling", "Project controlling",
     "Ist, Ergebnis und Marge je Projekt", "Actual, result and margin per project"),
    ("breakeven", "Break-even-Analyse", "Break-even Analysis", "Break-even-Analyse", "Break-even analysis",
     "Ab welchem Umsatz sich das Geschäft trägt", "The revenue at which the business breaks even"),
    ("scenarios", "Szenarien", "Scenarios", "Szenarien", "Scenarios",
     "Annahmen vergleichen – keine Prognose", "Compare assumptions – not a forecast"),
    ("outlook", "12-Monats-Liquiditätsprognose", "12-Month Liquidity Outlook", "12-Monats-Liquiditätsprognose", "12-month liquidity outlook",
     "Kassenbestand je Monat aus Ihren Annahmen", "Cash position per month from your assumptions"),
    ("kpi", "Erweiterte Kennzahlen", "Extended KPIs", "Erweiterte Kennzahlen", "Extended KPIs",
     "Rentabilität, Kundenkonzentration, DSO und mehr", "Profitability, customer concentration, DSO and more"),
    ("loan", "Darlehens- und Tilgungsrechner", "Loan and Repayment", "Darlehens- und Tilgungsrechner", "Loan and repayment calculator",
     "Rate, Zinsen und Restschuld, ohne Sondertilgungen", "Payment, interest and balance, without extra payments"),
    ("invest", "Investitionsrechnung", "Investment Appraisal", "Investitionsrechnung", "Investment appraisal",
     "Kapitalwert, interner Zins und Amortisation", "Net present value, internal rate of return and payback"),
    ("stress", "Liquiditäts-Stresstest", "Liquidity Stress Test", "Liquiditäts-Stresstest", "Liquidity stress test",
     "Was passiert, wenn Kunden später zahlen?", "What happens if customers pay later?"),
    ("subs", "Abo- und Vertragsverwaltung", "Subscription Manager", "Abo- und Vertragsverwaltung", "Subscription manager",
     "Laufende Verträge und Kündigungsfristen im Blick", "Running contracts and notice periods at a glance"),
    ("quality", "Datenqualität", "Data Quality", "Datenqualität", "Data quality",
     "Formel- und Datenprüfungen vor dem Abschluss", "Formula and data checks before closing"),
    ("income", "Einnahmen", "Income", "Einnahmen erfassen", "Record income", "Erfassung in Tabellen mit Auswahllisten", "Entry in tables with dropdown lists"),
    ("invoices", "Rechnungen", "Invoices", "Rechnungsverwaltung", "Invoice management", "Rechnungen und Gutschriften in einer Tabelle", "Invoices and credit notes in one table"),
    ("customers", "Kunden", "Customers", "Kunden", "Customers", "Stammdaten mit Umsatz und offenen Posten", "Master data with revenue and open items"),
]
PRO = [
    ("dashboard", "Dashboard", "Dashboard", "Dashboard", "Dashboard", "Einnahmen, Ausgaben, Forderungen und Liquidität", "Income, expenses, receivables and liquidity"),
    ("bankanalysis", "Bankauswertung", "Bank Analysis", "Bankauswertung und Abgleich", "Bank analysis and reconciliation", "Bank und Buchungen stimmen überein – oder Sie sehen, wo nicht", "Bank and entries agree – or you see where they do not"),
    ("health", "Unternehmensgesundheit", "Company Health", "Unternehmensgesundheit", "Company health", "Kennzahlen und Warnhinweise auf Basis Ihrer Daten", "Key figures and warnings based on your data"),
    ("receivables", "Forderungen", "Receivables", "Forderungen und Altersstruktur", "Receivables and aging", "Offene Posten nach Tagen überfällig", "Open items by days overdue"),
    ("dunning", "Mahnübersicht", "Dunning Overview", "Mahnübersicht mit Textentwürfen", "Dunning overview with text drafts", "Entwürfe zum Kopieren – nichts wird automatisch versendet", "Drafts to copy – nothing is sent automatically"),
    ("budget", "Budget und Abweichungsanalyse", "Budget and Variance", "Budget und Abweichungen", "Budget and variances", "Plan gegen Ist", "Plan versus actual"),
    ("liquidity", "Liquiditätsübersicht", "Liquidity Overview", "Liquiditätsübersicht", "Liquidity overview", "Zahlungsein- und -ausgänge im Blick", "Cash in and out at a glance"),
    ("quote", "Dokumenttyp", "Document type", "Angebots- und Rechnungsvorlage", "Quote and invoice template", "Zum Ausfüllen und Drucken – ohne automatischen Versand", "To fill in and print – no automatic sending"),
    ("closing", "Monatsabschluss-Bericht", "Month-End Closing Report", "Monatsabschluss-Bericht", "Month-end closing report", "Kennzahlen und Prüfpunkte je Monat", "Key figures and checks per month"),
]
BASIC = [
    ("dashboard", "Dashboard", "Dashboard", "Dashboard", "Dashboard", "Einnahmen, Ausgaben und Überschuss", "Income, expenses and surplus"),
    ("income", "Einnahmen", "Income", "Einnahmen erfassen", "Record income", "Eingabe in einer Tabelle mit Auswahllisten", "Entry in a table with dropdown lists"),
    ("compare", "Jahresvergleich", "Year Comparison", "Jahresvergleich", "Year comparison", "Zwei Jahre nebeneinander", "Two years side by side"),
    ("budget", "Budget", "Budget", "Budgetplanung", "Budget planning", "Jahresplan je Kategorie", "Annual plan per category"),
    ("fixed", "Fixkostenverwaltung", "Fixed Cost Management", "Fixkostenverwaltung", "Fixed cost management", "Wiederkehrende Kosten planen", "Plan recurring costs"),
    ("goals", "Spar- und Unternehmensziele", "Savings and Company Goals", "Spar- und Unternehmensziele", "Savings and company goals", "Fortschritt je Ziel", "Progress per goal"),
]
LITE = [
    ("dashboard", "Dashboard", "Dashboard", "Dashboard", "Dashboard", "Einnahmen und Ausgaben auf einen Blick", "Income and expenses at a glance"),
    ("income", "Einnahmen", "Income", "Einnahmen", "Income", "Einfach erfassen", "Simple to record"),
    ("expenses", "Ausgaben", "Expenses", "Ausgaben", "Expenses", "Mit Kategorien", "With categories"),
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


def raster(pdf, page, dpi=220):
    with tempfile.TemporaryDirectory() as td:
        root = os.path.join(td, "pg")
        run(["pdftoppm", "-f", str(page), "-l", str(page), "-r", str(dpi), "-png", "-singlefile", pdf, root])
        with Image.open(root + ".png") as fh:
            return fh.convert("RGB")


def ink(im, axis):
    """Share of dark pixels per row (axis 0) or column (axis 1), 0 to 255."""
    dark = im.convert("L").point(lambda v: 255 if v < 150 else 0)
    if axis:                                                       # dark title bars run over all columns and say nothing about gaps between them
        for y, share in enumerate(ink(im, 0)):
            if share > 90:
                dark.paste(0, (0, y, im.width, y + 1))
    return list(dark.resize((1, im.height) if axis == 0 else (im.width, 1), Image.BOX).get_flattened_data())


def paper(im):
    """True for every row that is completely white."""
    data, w = im.convert("L").point(lambda v: 0 if v > 250 else 255).tobytes(), im.width
    return [not any(data[y * w:(y + 1) * w]) for y in range(im.height)]


def clean_cut(im, limit, axis=0, lowest=0.62):
    """Largest position up to the limit that cuts neither a line of text nor a chart: a white gap if there is one near the limit, otherwise a row or column without text."""
    size = im.height if axis == 0 else im.width
    if size <= limit:
        return size
    free = [v <= 6 for v in ink(im, axis)]
    white = paper(im) if axis == 0 else []
    if axis == 0 and lowest < 0.9 and not any(all(white[y - 4:y + 1]) for y in range(limit, int(limit * 0.94), -1)):
        line = borders(im, 0)                                       # inside a table: below a complete row
        rows = [y for y in range(limit, int(limit * 0.8), -1) if line[y] - max(line[y - 4], line[min(y + 4, size - 1)]) > 45]
        if rows:
            return rows[0] + 1
    for test, gap in ((white, 4), (free, 4), (free, 1)):
        for y in range(limit, int(limit * lowest), -1):
            if test and all(test[max(0, y - gap):y + 1]):
                return y
    return limit


def borders(im, axis):
    """Share of pixels in the colour of table borders per row (axis 0) or column (axis 1), 0 to 255."""
    grey = im.convert("L").point(lambda v: 255 if 190 <= v <= 234 else 0)
    return list(grey.resize((1, im.height) if axis == 0 else (im.width, 1), Image.BOX).get_flattened_data())


def column_end(c, limit):
    """Last border between two table columns up to the limit, so that no column is cut; without a table a gap in the text."""
    low = c.crop((0, int(c.height * 0.6), c.width, c.height)).convert("L")
    line = borders(low, 1)
    edges = [x for x in range(int(limit * 0.72), min(limit, c.width - 4)) if line[x] - max(line[x - 4], line[x + 4]) > 45]
    return edges[-1] + 1 if edges else clean_cut(c, limit, axis=1)


def body_of(im, footer=0.06):
    """The printed content without margins and page footer."""
    w, h = im.size
    body = im.crop((0, 0, w, clean_cut(im, int(h * (1 - footer)), lowest=0.95) if footer else h))
    bbox = ImageChops.difference(body, Image.new("RGB", body.size, (255, 255, 255))).getbbox()
    if not bbox:
        return body
    pad = 12
    return body.crop((max(0, bbox[0] - pad), max(0, bbox[1] - pad), min(w, bbox[2] + pad), min(body.height, bbox[3] + pad)))


# sheets with many columns: share of the width that is shown, so that the text can be read
PART = {"customers": 0.83, "income": 0.66, "expenses": 0.66, "invoices": 0.5, "budget": 0.56, "budget_basic": 0.83, "stress": 0.604, "invest": 0.66, "fixed": 0.84, "goals": 0.7}
WHOLE = {"customers", "goals", "subs", "budget_basic", "fixed", "projects"}                 # few rows: all columns of the share stay, although the image does not fill the frame
ROWS = {"bankanalysis": (0.24, 0.47), "stress": (0, 0.53)}                                       # the part of a long sheet that the title speaks of (share of its height)
COLUMNS = {"projects": (0.5, ((0, 0.157), (0.4025, 0.757))), "subs": (0.49, ((0, 0.267), (0.442, 0.5025), (0.746, 0.881)))}               # below this share of the height only these columns, as with hidden columns


def picked(im, key):
    """The rows or columns of a sheet that show what the title of the image promises."""
    c = body_of(im)
    if key in ROWS:
        a, b = (round(c.height * v) for v in ROWS[key])
        white = paper(c)
        a, b = (next((y for y in range(at, at + 80) if white[min(y, c.height - 1)]), at) for at in (a, b))
        return body_of(c.crop((0, a, c.width, b)), footer=0)
    if key in COLUMNS:
        cut, spans = COLUMNS[key]
        y, boxes = round(c.height * cut), [(round(a * c.width), round(b * c.width)) for a, b in spans]
        out = Image.new("RGB", (sum(b - a for a, b in boxes), c.height), (255, 255, 255))
        out.paste(c.crop((0, 0, out.width, y)), (0, 0))
        x = 0
        for a, b in boxes:
            out.paste(c.crop((a, y, b, c.height)), (x, y))
            x += b - a
        return out
    return im


def crop_content(im, share=1.0, whole=False, footer=0.06):
    """The part of a sheet that fills the frame, so that its text stays readable: the top of tall sheets, the left of very wide ones."""
    c, ratio = body_of(im, footer), (FRAME[3] - 24) / (FRAME[2] - 24)
    if share < 1:
        c = body_of(c.crop((0, 0, column_end(c, int(c.width * share)), c.height)), footer=0)
    if not whole and c.height < c.width * ratio * 0.72:
        c = c.crop((0, 0, column_end(c, int(c.height / (ratio * 0.72))), c.height))
    if c.height <= c.width * ratio * 1.25:                               # a little taller than the frame: show all of it
        return c
    end = clean_cut(c, int(c.width * ratio))
    white = paper(c)
    last = next((y for y in range(end - 1, 0, -1) if not white[y]), 0)
    first = next((y for y in range(last, 0, -1) if white[y]), 0)
    if end < c.height and first > end * 0.7 and last - first < 0.05 * c.width:       # a heading whose content is cut off does not stay behind
        end = first
    return c.crop((0, 0, c.width, end))


def crop_charts(im):
    """The first rows of charts of a dashboard, complete with title and axis; None if there is no chart."""
    c = body_of(im)
    blocks, start = [], None
    for y, empty in enumerate([*paper(c), True]):
        if not empty and start is None:
            start = y
        elif empty and start is not None:
            blocks.append((start, y))
            start = None
    charts = [b for b in blocks if b[1] - b[0] > 0.15 * c.width]
    if not charts:
        return None
    top, end, limit = charts[0][0], charts[0][1], c.width * (FRAME[3] - 24) / (FRAME[2] - 24)
    for y0, y1 in charts[1:]:
        if y1 - top <= limit * 1.25 and y0 - end < 0.08 * c.width:
            end = y1
    return body_of(c.crop((0, max(0, top - 3), c.width, min(c.height, end + 3))), footer=0)


def b64png(im):
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii")


def compose_image(shot, title, sub, edition, lang, path, renderer=None, hidden=False):
    fx, fy, fw, fh = FRAME
    sw, sh = shot.size
    sc = min((fw - 24) / sw, (fh - 24) / sh)
    nw, nh = int(sw * sc), int(sh * sc)
    ix, iy = fx + (fw - nw) // 2, fy + (fh - nh) // 2
    if nh + 24 < fh:                                                     # the white card is as tall as its content
        fy, fh = iy - 12, nh + 24
    small = shot.resize((nw, nh), Image.LANCZOS)
    foot = ("Echter Screenshot aus dem Produkt · fiktive Demodaten · Darstellung: LibreOffice" if lang == "de"
            else "Real screenshot from the product · fictional demo data · rendered with LibreOffice")
    if hidden:
        foot = foot.replace(" aus dem Produkt", "").replace(" from the product", "")
        foot = foot.replace("LibreOffice", "LibreOffice, Spalten ausgeblendet" if lang == "de" else "LibreOffice, some columns hidden")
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


def two_columns(shot):
    """The rows of key figure cards, first two columns only: readable even in a small shop preview."""
    white, starts = paper(shot), []
    for y in range(1, shot.height):
        if white[y - 1] and not white[y]:
            starts.append(y)
    rows, middle, edge = [], shot.width // 2, 0
    for y in starts:
        end = next((k for k in range(y, shot.height) if white[k]), shot.height)
        line = (y + end) // 2
        green = [x for x in range(middle - middle // 12, middle + middle // 12) if shot.getpixel((x, line))[:2] < (60, 255) and shot.getpixel((x, line))[1] > 120]
        if green and shot.width * 0.03 < end - y < shot.width * 0.15:              # a taller block is a chart, not a card
            rows.append((y, end))
            edge = green[0]
    if not rows:
        return shot
    return shot.crop((0, max(0, rows[0][0] - 3), edge - 8, min(shot.height, rows[-1][1] + 14)))


def first_chart(charts):
    """The upper left chart of the dashboard."""
    c = charts.crop((0, 0, charts.width, charts.height))
    white, turned = paper(c), c.transpose(Image.Transpose.TRANSPOSE)
    bottom = next((y for y in range(int(c.width * 0.1), c.height) if white[y]), c.height)
    top = turned.crop((0, 0, bottom, turned.height))
    right = next((x for x, empty in enumerate(paper(top)) if empty and x > c.width * 0.2), c.width)
    return c.crop((0, 0, right, bottom))


def stack(cards, chart):
    """Cards above, chart below in the same width."""
    chart = chart.resize((cards.width - 32, round(chart.height * (cards.width - 32) / chart.width)), Image.LANCZOS)
    out = Image.new("RGB", (cards.width, cards.height + chart.height + 16), (255, 255, 255))
    out.paste(cards, (0, 0))
    out.paste(chart, (16, cards.height))
    return out


def hero(shot, charts, edition, lang, path):
    """16:9 title image: brand, edition, three facts and one real dashboard screenshot."""
    shot = stack(two_columns(shot), first_chart(charts))
    sw, sh = shot.size
    bw, bh = 780, 640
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
    body += BR.left_text("Business", 80, 262, 84, BR.WHITE, True) + BR.left_text("Control Pro", 80, 340, 84, BR.WHITE, True)
    body += f'<rect x="80" y="372" width="{40 + BR.text_width(NAMES[edition], 56) + 40}" height="90" rx="18" fill="{BR.EMERALD}"/>'
    body += BR.left_text(NAMES[edition], 120, 437, 56, BR.WHITE, True)
    for i, ft in enumerate(facts):
        body += f'<circle cx="95" cy="{530 + i * 56 - 9}" r="9" fill="{BR.EMERALD}"/>' + BR.left_text(ft, 120, 530 + i * 56, 30, BR.WHITE, False)
    tag = "Controlling-System für Excel · ohne Makros" if lang == "de" else "Controlling system for Excel · macro-free"
    body += BR.left_text(tag, 80, 800, 26, "#BFD3E6", False)
    body += BR.left_text(BR.C.SLOGAN, 80, 856, 28, BR.EMERALD, True)
    fx, fy = W - 60 - nw, (H - nh) // 2 - 10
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
    body = frame_head(f"Business Control Pro {NAMES[edition]}", "Lokal in einer Excel-Datei, ohne Abo" if de else "A local Excel file, no subscription")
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
            key, nde, nen, tde, ten, sde, sen = spec
            page = find_page(titles, nde if lang == "de" else nen)
            if page is None:
                report.append(f"MISSING page {edition}/{lang}/{key}")
                continue
            idx += 1
            sheet = raster(pdf, page)
            shot = crop_content(picked(sheet, key), PART.get(f"{key}_{edition}", PART.get(key, 1.0)), key in WHOLE or f"{key}_{edition}" in WHOLE, 0 if key in ROWS or key in COLUMNS else 0.06)
            name = f"{edition}_{lang}_{idx:02d}_{key}.png"
            title, sub = (tde, sde) if lang == "de" else (ten, sen)
            compose_image(shot, title, sub, edition, lang, os.path.join(out_dir, name), hidden=key in COLUMNS)
            alt = (f"Business Control Pro {NAMES[edition]}: {title} – {sub}. Screenshot mit fiktiven Demodaten." if lang == "de"
                   else f"Business Control Pro {NAMES[edition]}: {title} – {sub}. Screenshot with fictional demo data.")
            rows.append((name, lang, edition, alt))
            if key == "dashboard":
                label = f"Business Control Pro {NAMES[edition]}: "
                charts = crop_charts(sheet)
                if charts is None:
                    report.append(f"MISSING charts {edition}/{lang}")
                    charts = sheet
                else:
                    title, sub = (("Diagramme im Dashboard", "Verlauf und Vergleich aus denselben Zahlen") if lang == "de" else ("Dashboard charts", "Trend and comparison from the same figures"))
                    extra = f"{edition}_{lang}_01_dashcharts.png"
                    compose_image(charts, title, sub, edition, lang, os.path.join(out_dir, extra))
                    rows.append((extra, lang, edition, label + title + " – " + sub + (". Screenshot mit fiktiven Demodaten." if lang == "de" else ". Screenshot with fictional demo data.")))
                for suffix, func, de_t, en_t in (("90_laptop", None, "Darstellung am Laptop", "Shown on a laptop"),
                                                 ("91_contents", contents_image, "Lieferumfang", "What you get"),
                                                 ("92_comparison", compare_image, "Editionsvergleich", "Edition comparison")):
                    extra = f"{edition}_{lang}_{suffix}.png"
                    if func:
                        func(edition, lang, os.path.join(out_dir, extra))
                    else:
                        laptop_image(shot, edition, lang, os.path.join(out_dir, extra))
                    rows.append((extra, lang, edition, label + (de_t if lang == "de" else en_t) + "."))
                hero(shot, charts, edition, lang, os.path.join(out_dir, f"{edition}_{lang}_00_hero.png"))
                rows.append((f"{edition}_{lang}_00_hero.png", lang, edition,
                             f"Business Control Pro {NAMES[edition]} von Optivance Digital: Controlling-System in Excel, mit Dashboard." if lang == "de"
                             else f"Business Control Pro {NAMES[edition]} by Optivance Digital: controlling system in Excel, with dashboard."))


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


def browser_for(p, lang):
    """Chromium in the language of the pictures: date fields follow the browser, not the page."""
    locale = "de-DE" if lang == "de" else "en-GB"
    name = locale.replace("-", "_")
    return p.chromium.launch(args=[f"--lang={locale}"], env={**os.environ, "LANGUAGE": name, "LANG": name + ".UTF-8"}), locale


def assistant_images(xlsx_dir, assistant_dir, out_dir, rows):
    """Screenshots of the shipped Import Assistant with the demo workbook and an invented statement (headless Chromium)."""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p, tempfile.TemporaryDirectory() as tmp:
        for lang in ("de", "en"):
            browser, locale = browser_for(p, lang)
            context = browser.new_context(viewport={"width": 1040, "height": 860}, device_scale_factor=2, accept_downloads=True, locale=locale)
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
            page.set_viewport_size({"width": 1240, "height": 900})
            page.wait_for_timeout(300)
            shots["assistant"] = Image.open(io.BytesIO(page.locator("#rows").screenshot())).convert("RGB")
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
            browser.close()
            for key, shot in shots.items():
                title, sub = TEXTS[key][0 if lang == "de" else 1]
                shot = shot.crop((0, 0, shot.width, clean_cut(shot, int(shot.width * (FRAME[3] - 24) / (FRAME[2] - 24)))))
                for edition in ("pro", "ultimate"):
                    name = f"{edition}_{lang}_02_{key}.png"
                    compose_image(shot, title, sub, edition, lang, os.path.join(out_dir, name), renderer="Chromium")
                    rows.append((name, lang, edition, f"Business Control Pro {NAMES[edition]}: {title}. " + ("Screenshot mit erfundenen Daten." if lang == "de" else "Screenshot with invented data.")))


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
