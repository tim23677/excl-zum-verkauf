"""PDF manuals (German and English), quick starts and brand handbook.

Usage: python3 -I manuals.py SHEETS_JSON BRAND_DIR OUT_DIR XLSX_DIR IMG_DIR
Texts live in manual_text.py, facts in product.py. Sheet lists, input fields and measured volumes are read from the built files,
so the manual cannot describe a sheet or column that does not exist.
"""
import html
import json
import os
import sys
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import BaseDocTemplate, Frame, Image, NextPageTemplate, PageBreak, PageTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.platypus.tableofcontents import TableOfContents

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
import manual_text as T  # noqa: E402 - needs the path above

import product as PR  # noqa: E402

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
    "q": ParagraphStyle("q", fontName="LS", fontSize=9.6, leading=13.2, textColor=colors.HexColor("#1A2433"), spaceBefore=4, spaceAfter=1, keepWithNext=1),
    "b": ParagraphStyle("b", fontName="LS", fontSize=9.6, leading=13, leftIndent=12, bulletIndent=2, spaceAfter=2),
    "c": ParagraphStyle("c", fontName="LS", fontSize=8.4, leading=10.6),
    "cb": ParagraphStyle("cb", fontName="LSB", fontSize=8.4, leading=10.6, textColor=colors.white),
    "note": ParagraphStyle("note", fontName="LS", fontSize=8.8, leading=12, textColor=GREY, backColor=LIGHT, borderPadding=6, spaceBefore=4, spaceAfter=8),
    "warn": ParagraphStyle("warn", fontName="LSB", fontSize=9, leading=12.4, textColor=colors.HexColor("#7A2E0B"), backColor=colors.HexColor("#FFF3E0"), borderPadding=6, spaceBefore=4, spaceAfter=8),
    "toch": ParagraphStyle("toch", fontName="LSB", fontSize=17, leading=21, textColor=NAVY, spaceAfter=10),
    "t": ParagraphStyle("t", fontName="LSB", fontSize=30, leading=36, textColor=colors.white),
    "s": ParagraphStyle("s", fontName="LS", fontSize=14, leading=19, textColor=colors.HexColor("#CFE3F7")),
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
    t.spaceAfter = 8
    return t


class Doc(BaseDocTemplate):
    def __init__(self, path, title, foot, logo, lang="de-DE"):
        super().__init__(path, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=22 * mm, bottomMargin=18 * mm,
                         title=title, author=PR.BRAND, subject=title, invariant=1, lang=lang)
        self.foot, self.logo = foot, logo
        fr = Frame(self.leftMargin, self.bottomMargin, self.width, self.height, id="f")
        self.addPageTemplates([PageTemplate(id="cover", frames=[fr], onPage=self._cover), PageTemplate(id="body", frames=[fr], onPage=self._body)])

    def afterFlowable(self, flowable):
        if isinstance(flowable, Paragraph) and flowable.style.name in ("h1", "h2"):
            level, text = int(flowable.style.name[1]) - 1, flowable.getPlainText()
            key = f"s{self.seq.nextf('mark')}"
            self.canv.bookmarkPage(key)
            self.canv.addOutlineEntry(text, key, level, closed=level == 0)
            if level == 0:
                self.notify("TOCEntry", (0, text, self.page, key))

    def _cover(self, c, _doc):
        w, h = A4
        c.setFillColor(NAVY)
        c.rect(0, 0, w, h, stroke=0, fill=1)
        c.setFillColor(EMERALD)
        c.rect(0, h * 0.30, w, 3, stroke=0, fill=1)
        if self.logo:
            c.drawImage(self.logo, 20 * mm, h - 40 * mm, width=62 * mm, height=14 * mm, preserveAspectRatio=True, mask="auto")

    def _body(self, c, d):
        w, h = A4
        c.setStrokeColor(EMERALD)
        c.setLineWidth(1.2)
        c.line(20 * mm, h - 15 * mm, w - 20 * mm, h - 15 * mm)
        c.setFont("LS", 8)
        c.setFillColor(GREY)
        c.drawString(20 * mm, h - 12.5 * mm, f"{PR.BRAND} · {PR.PRODUCT} {PR.VERSION}")
        c.drawString(20 * mm, 11 * mm, self.foot)
        c.drawRightString(w - 20 * mm, 11 * mm, str(d.page))


def cover(story, title, sub, extra):
    story += [Spacer(1, 70 * mm), Paragraph(title, ST["t"]), Spacer(1, 6 * mm), Paragraph(sub, ST["s"]), Spacer(1, 40 * mm), Paragraph(extra, ST["s"]), PageBreak()]


def yellow(cell):
    return cell.fill.fill_type == "solid" and str(cell.fill.fgColor.rgb).endswith("FEF3C7")


def input_fields(xlsx, ed, lg):
    """Read the blank workbook (the demo contents are no input fields): per sheet the table input/formula columns and the labelled yellow input cells."""
    import openpyxl
    from openpyxl.utils import range_boundaries
    wb = openpyxl.load_workbook(os.path.join(xlsx, f"bcp_{ed}_{lg}_blank.xlsx"))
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
                if (cell.row, cell.column) in in_table or not yellow(cell):
                    continue
                left = (ws.cell(cell.row, c) for c in range(cell.column - 1, 0, -1))
                above = (ws.cell(r, cell.column) for r in range(cell.row - 1, 0, -1))
                label = next((c.value for c in left if c.value is not None and not yellow(c)), None)
                if not isinstance(label, str):                       # a column of input cells: its heading
                    label = next((c.value for c in above if not yellow(c)), None)
                if isinstance(label, str) and not label.startswith("=") and label not in single:
                    single.append(label)
        if entry or single:
            out.append((ws.title, list(dict.fromkeys(entry)), single, list(dict.fromkeys(calc))))
    return out


class Manual:
    """Turns the chapters of manual_text.py into flowables for one edition and language."""

    def __init__(self, edition, lang, sheets, xlsx, images):
        self.edition, self.lang, self.sheets, self.xlsx, self.images = edition, lang, sheets, xlsx, images
        self.ix = 0 if lang == "de" else 1
        self.level = PR.TIERS.index(edition)

    def has(self, tier):
        return PR.TIERS.index(tier) <= self.level

    def t(self, de, en):
        return (de, en)[self.ix]

    def rows(self, data, columns):
        """Entries (tier, de..., en...) of this edition in the chosen language."""
        return [list(r[1 + self.ix * columns:1 + self.ix * columns + columns]) for r in data if self.has(r[0])]

    def features(self):
        return bullets(html.escape(x) for x in PR.features(self.edition, self.lang))

    def compat(self):
        excel = PR.SELLER["excel_test"]["value"] or self.t("NICHT GETESTET – Test durch den Anbieter steht aus", "NOT TESTED – test by the seller pending")
        rows = [[self.t("Programm", "Application"), "Status"], ["Microsoft Excel 365, 2021, 2019 (Windows, macOS)", excel], [self.t("Excel im Web (Microsoft 365)", "Excel for the web (Microsoft 365)"), self.t("Öffnen und Berechnen geprüft, Bedienung nicht", "Opening and calculation checked, working with it not") + ("" if PR.excel_result()["version"] == PR.VERSION else f" ({PR.excel_result()['version']})")],
                ["LibreOffice Calc 24.2", self.t("Alle Formelergebnisse damit berechnet und geprüft", "All formula results calculated and verified with it")],
                [self.t("Offline-Seite im Browser", "Offline page in the browser"), self.t("Automatisch getestet mit Chromium, Firefox und WebKit. Safari und Edge selbst: nicht getestet", "Tested automatically with Chromium, Firefox and WebKit. Safari and Edge themselves: not tested")],
                ["Google Sheets, Apple Numbers", self.t("Nicht unterstützt", "Not supported")]]
        return [table(rows, [75 * mm, 95 * mm])]

    def sheets_table(self):
        fields = {name: (entry + single, calc) for name, entry, single, calc in input_fields(self.xlsx, self.edition, self.lang)}
        rows = [[self.t("Blatt und Zweck", "Sheet and purpose"), self.t("Eingabe", "Entry"), self.t("Berechnet", "Calculated")]]
        for name, _title, purpose in self.sheets:
            entry, calc = fields.get(name, ([], []))
            text = "" if not purpose or "Demo" in purpose or "v" + PR.VERSION in purpose else "<br/>" + html.escape(purpose)
            rows.append([f"<b>{html.escape(name)}</b>{text}", html.escape("; ".join(entry)) or "–", html.escape("; ".join(calc)) or "–"])
        return [table(rows, [58 * mm, 62 * mm, 50 * mm])]

    def postings(self):
        rows = [list(r[3 * self.ix:3 * self.ix + 3]) for r in T.POSTINGS]
        return [table(rows, [45 * mm, 65 * mm, 60 * mm])]

    def volumes(self):
        rows, env = measured()
        out = [[self.t("Umsätze", "Transactions"), self.t("Prüfen", "Check"), self.t("Übernehmen", "Take over"), self.t("Mappe öffnen", "Open workbook"), self.t("Mappe speichern", "Save workbook")]]
        fmt = (lambda x: f"{x:.1f} s".replace(".", ",")) if self.lang == "de" else (lambda x: f"{x:.1f} s")
        for n, *times in rows:
            out.append([f"{n:,}".replace(",", "." if self.lang == "de" else ","), *(fmt(x) if x is not None else "–" for x in times)])
        note = self.t(f"Prüfen (mit Abgleich gegen die Mappe) und Übernehmen im Browser Chromium, Öffnen und Speichern mit LibreOffice gemessen, auf einem Rechner mit {env['cores']} Prozessorkernen und {env['ram_mb'] / 1024:.0f} GB Arbeitsspeicher, nicht mit Excel. Ihr Gerät kann deutlich abweichen.",
                      f"Check (with matching against the workbook) and takeover measured in the browser Chromium, opening and saving with LibreOffice, on a machine with {env['cores']} CPU cores and {env['ram_mb'] / 1024:.0f} GB of memory, not with Excel. Your device may differ considerably.")
        return [table(out, [34 * mm] * 5), P(note, "note")]

    def kpis(self):
        return [table([[self.t("Kennzahl", "Key figure"), self.t("Bedeutung", "Meaning")], *self.rows(T.KPIS, 2)], [55 * mm, 115 * mm])]

    def diagnosis(self):
        return [table([[self.t("Problem", "Problem"), self.t("Lösung", "Solution")], *self.rows(T.DIAGNOSIS, 2)], [62 * mm, 108 * mm])]

    def glossary(self):
        return [table([[self.t("Begriff", "Term"), self.t("Erklärung", "Explanation")], *self.rows(T.GLOSSARY, 2)], [45 * mm, 125 * mm])]

    def faq(self):
        out = []
        for q, a in self.rows(T.FAQ, 2):
            out += [P(f"<b>{html.escape(q)}</b>", "q"), P(html.escape(a))]
        return out

    def shot(self, key):
        if not self.images:
            return []
        hits = sorted(Path(self.images).glob(f"{self.edition}_{self.lang}_*_{key}.png"))
        if not hits:
            raise SystemExit(f"manual: image {key} for {self.edition} {self.lang} is missing")
        note = self.t("Bild aus dem Produkt mit erfundenen Daten. Die Darstellung in Excel kann abweichen.", "Image from the product with invented data. The appearance in Excel may differ.")
        return [Image(str(hits[0]), width=170 * mm, height=170 * mm * 9 / 16), P(note, "note")]

    def story(self):
        out, number = [], 0
        for tier, *titles, blocks in T.CHAPTERS:
            if not self.has(tier):
                continue
            number += 1
            step = 0
            out.append(P(f"{number} {titles[self.ix]}", "h1"))
            for kind, low, de, en in blocks:
                if not self.has(low):
                    continue
                text = html.escape(self.t(de, en).replace("{name}", PR.NAMES[self.edition]), quote=False)
                if kind == "hook":
                    out += getattr(self, {"sheets": "sheets_table"}.get(de, de))()
                elif kind == "shot":
                    out += self.shot(de)
                elif kind == "n":
                    step += 1
                    out.append(Paragraph(text, ST["b"], bulletText=f"{step}."))
                elif kind == "b":
                    out.append(Paragraph(text, ST["b"], bulletText="•"))
                else:
                    out.append(P(text, {"h": "h2"}.get(kind, kind)))
        return out


def measured():
    """Median times of the V6 benchmark: rows, import, takeover, open, save."""
    from statistics import median
    here = Path(__file__).resolve()
    path = next(p / "18_PERFORMANCE_BENCHMARKS" / "results_v6.jsonl" for p in here.parents if (p / "18_PERFORMANCE_BENCHMARKS" / "results_v6.jsonl").exists())
    data = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]

    def mid(kind, key, n):
        v = [d[key] for d in data if d["version"] == "v6" and d["kind"] == kind and d["n"] == n and key in d]
        return median(v) if v else None
    return [(n, mid("browser", "import_s", n), mid("browser", "takeover_s", n), mid("workbook", "load_s", n), mid("workbook", "save_s", n)) for n in (10_000, 100_000, 250_000, 500_000)], data[-1]["env"]


LANG = {"de": "de-DE", "en": "en-GB"}


def contents(lang):
    toc = TableOfContents()
    toc.levelStyles = [ParagraphStyle("toc", fontName="LS", fontSize=10.5, leading=18, textColor=NAVY)]
    return [P("Inhalt" if lang == "de" else "Contents", "toch"), toc, PageBreak()]


def manual(edition, lang, sheets, logo, out, xlsx, images):
    name, de = PR.NAMES[edition], lang == "de"
    path = os.path.join(out, f"manual_{edition}_{lang}.pdf")
    foot = f"{PR.PRODUCT} {name} · " + ("Handbuch" if de else "Manual")
    s = [NextPageTemplate("body")]
    cover(s, f"{PR.PRODUCT}<br/>{name}", ("Handbuch · Version " if de else "Manual · version ") + PR.VERSION, f"{PR.SLOGAN}<br/>{PR.BRAND}")
    s += contents(lang) + Manual(edition, lang, sheets, xlsx, images).story()
    s.append(P("Support: " + PR.seller("email", lang), "note"))
    Doc(path, foot, foot, logo, LANG[lang]).multiBuild(s)
    return path


QUICK = {
    "de": ("Schnellstart", "Die ersten Schritte", "Dateien im Paket", [["Datei", "Bedeutung"], ["…_blank.xlsx", "leer, für Ihre Zahlen"], ["…_demo.xlsx", "erfundene Beispieldaten zum Ausprobieren"], ["…_industry_….xlsx", "Branchen-Beispiel (ab Basic)"],
           [PR.ASSISTANT["de"], "Bankimport, Umzug und Sicherungsprüfung (Professional, Ultimate)"], ["Optivance_Umzug_und_Sicherung.html", "Umzug und Sicherungsprüfung (Lite, Basic)"], ["_de_ / _en_", "Deutsch / Englisch"]],
           "Kein Internet und keine Makros nötig. Bitte zuerst die Demo-Datei öffnen. Was in Excel geprüft ist, steht in README_LIESMICH.md."),
    "en": ("Quick start", "First steps", "Files in the package", [["File", "Meaning"], ["…_blank.xlsx", "empty, for your figures"], ["…_demo.xlsx", "invented sample data to try things out"], ["…_industry_….xlsx", "industry sample (from Basic)"],
           [PR.ASSISTANT["en"], "bank import, move and backup check (Professional, Ultimate)"], ["Optivance_Move_and_Backup.html", "move and backup check (Lite, Basic)"], ["_de_ / _en_", "German / English"]],
           "No internet and no macros needed. Please open the demo file first. README_LIESMICH.md states what was checked in Excel."),
}


def quickstart(lang, logo, out):
    path = os.path.join(out, f"quickstart_{lang}.pdf")
    title, head, files, rows, note = QUICK[lang]
    s = [NextPageTemplate("body")]
    cover(s, PR.PRODUCT, f"{title} · Version {PR.VERSION}", PR.SLOGAN)
    s.append(P(head, "h1"))
    steps = next(c for c in T.CHAPTERS if c[1] == "Schnellstart")[3]
    for i, (_k, low, de, en) in enumerate([b for b in steps if b[0] == "n"], 1):
        only = "" if low == "lite" else " <b>(Professional, Ultimate)</b>"
        s.append(Paragraph(html.escape(de if lang == "de" else en) + only, ST["b"], bulletText=f"{i}."))
    s += [P(files, "h2"), table(rows, [72 * mm, 98 * mm]), P(note, "note"), P("Support: " + PR.seller("email", lang), "note")]
    Doc(path, f"{PR.PRODUCT} · {title}", f"{PR.PRODUCT} · {title}", logo, LANG[lang]).build(s)
    return path


def brand_handbook(logo, brand, outdir):
    path = os.path.join(outdir, "brand_handbook.pdf")
    doc = Doc(path, "Optivance Brand Handbook", "Optivance Digital · Brand Handbook", logo)
    s = [NextPageTemplate("body")]
    cover(s, "Optivance Digital", "Brand Handbook · Markenhandbuch", PR.SLOGAN)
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
    sheets_json, brand, out, xlsx = sys.argv[1:5]
    images = sys.argv[5] if len(sys.argv) > 5 else None
    with open(sheets_json, encoding="utf-8") as fh:
        sheets = json.load(fh)
    os.makedirs(out, exist_ok=True)
    logo = os.path.join(brand, "logos", "logo_horizontal_for_dark_background_transparent.png")
    made = [manual(ed, lg, sheets[f"{ed}_{lg}"], logo, out, xlsx, images) for ed in ("basic", "pro", "ultimate") for lg in ("de", "en")]
    made += [quickstart(lg, logo, out) for lg in ("de", "en")] + [brand_handbook(logo, brand, out)]
    print("\n".join(made))


if __name__ == "__main__":
    main()
