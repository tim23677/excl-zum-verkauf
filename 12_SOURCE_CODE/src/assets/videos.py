"""Product videos built only from our own product images and real screen captures of the assistant.

Usage: python3 -I videos.py IMG_DIR OUT_DIR XLSX_DIR ASSISTANT_DIR [NAME ...]
Silent videos, 1280x720, 25 fps, H.264, captions burned in, SRT files and narration scripts in German and English. No foreign media, no music, no voice.
"""
import glob
import json
import os
import shutil
import subprocess  # nosec B404 - fixed argument lists, no shell
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
import shots as SH  # noqa: E402

import product as PR  # noqa: E402 - needs the path above

W, H, FPS = 1280, 720, 25
FB = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
NAVY, EMERALD = (11, 37, 69), (14, 159, 110)
NOTE = {"de": "Echte Aufnahmen des Produkts · erfundene Demodaten", "en": "Real captures of the product · invented demo data"}

# product image -> captions (first one is used in short videos)
CAP = {
    "bankanalysis": {"de": ["Bank und Buchungen im Abgleich.", "Ziel ist die Differenz 0,00."], "en": ["Bank and entries reconciled.", "The goal is a difference of 0.00."]},
    "health": {"de": ["Unternehmensgesundheit auf einer Seite", "Warnschwellen passen Sie selbst an"], "en": ["Company health on one page", "You set the warning thresholds"]},
    "assistant": {"de": ["Kontoauszug offline prüfen: Rechnungen, Skonto, Dubletten.", "Jeder Vorschlag nennt seinen Grund."], "en": ["Check statements offline: invoices, discounts, duplicates.", "Every proposal states its reason."]},
    "takeover": {"de": ["Erst die Vorschau, dann die Übernahme.", "Ihre Originaldatei bleibt unverändert."], "en": ["First the preview, then the takeover.", "Your original file stays unchanged."]},
    "hero": {"de": ["Business Control Pro: Controlling in Excel, makrofrei und lokal.", "Smart Tools. Better Business."],
             "en": ["Business Control Pro: controlling in Excel, macro-free and local.", "Smart Tools. Better Business."]},
    "dashboard": {"de": ["Das Dashboard: Kennzahlen und Diagramme aus Ihren Daten.", "Alle Werte sind Formeln und rechnen automatisch."],
                  "en": ["The dashboard: KPIs and charts from your data.", "All values are formulas and calculate automatically."]},
    "dashcharts": {"de": ["Diagramme zeigen Verlauf und Vergleich.", "Sie folgen denselben Zahlen wie die Karten."], "en": ["Charts show trend and comparison.", "They follow the same figures as the cards."]},
    "income": {"de": ["Einnahmen erfassen, Kategorien per Auswahlliste.", "Graue Spalten rechnen automatisch."],
               "en": ["Record income, categories via drop-down.", "Grey columns calculate automatically."]},
    "expenses": {"de": ["Ausgaben erfassen, mit Steuersatz und Referenz.", "Das Blatt Datenqualität zeigt Auffälligkeiten."],
                 "en": ["Record expenses with tax rate and reference.", "The Data Quality sheet shows findings."]},
    "compare": {"de": ["Jahresvergleich: Berichtsjahr gegen Vorjahr.", "Jeweils volle Jahre im Vergleich."],
                "en": ["Year comparison: reporting year against prior year.", "Full years compared side by side."]},
    "budget": {"de": ["Budget je Kategorie planen.", "Ist-Werte kommen aus Ihren Ausgaben."],
               "en": ["Plan budgets per category.", "Actuals come from your expenses."]},
    "fixed": {"de": ["Fixkosten je Intervall erfassen.", "Umrechnung auf Monats- und Jahreswerte."],
              "en": ["Record fixed costs per interval.", "Converted to monthly and annual values."]},
    "goals": {"de": ["Spar- und Unternehmensziele verfolgen.", "Fehlbetrag und benötigter Beitrag werden berechnet."],
              "en": ["Track savings and company goals.", "Shortfall and required contribution are calculated."]},
    "receivables": {"de": ["Forderungen mit Altersstruktur.", "Stichtag aus den Einstellungen."],
                    "en": ["Receivables with aging.", "As-of date from the settings."]},
    "dunning": {"de": ["Mahnübersicht mit Textentwürfen.", "Es wird nichts automatisch versendet."],
                "en": ["Dunning overview with text drafts.", "Nothing is sent automatically."]},
    "report": {"de": ["Druckfertiger Managementbericht.", "Aus Ihren Daten, ohne Handarbeit."],
               "en": ["Print-ready management report.", "From your data, no manual work."]},
    "quote": {"de": ["Angebots- und Rechnungsvorlage zum Ausfüllen.", "Pflichtangaben tragen Sie selbst ein."],
              "en": ["Quote and invoice template to fill in.", "You enter the mandatory details yourself."]},
    "projects": {"de": ["Projektcontrolling: Ist, Ergebnis und Marge.", "Zuordnung über die Spalte Projekt."],
                 "en": ["Project controlling: actual, result and margin.", "Assigned through the Project column."]},
    "breakeven": {"de": ["Break-even aus Ihren Annahmen.", "Ohne positiven Deckungsbeitrag gibt es keinen Break-even."],
                  "en": ["Break-even from your assumptions.", "Without a positive contribution margin there is none."]},
    "scenarios": {"de": ["Szenarien vergleichen: Worst, Basis, Best Case.", "Annahmen, keine Prognose."],
                  "en": ["Compare scenarios: worst, base, best case.", "Assumptions, not a forecast."]},
    "outlook": {"de": ["12-Monats-Liquiditätsprognose.", "Fortschreibung des Durchschnitts mit Ihren Faktoren."],
                "en": ["12-month liquidity outlook.", "Extends the average with your factors."]},
    "kpi": {"de": ["Kennzahlen mit Zeitraumangabe.", "Bei Nenner 0 steht „nicht definiert“."],
            "en": ["KPIs with their period stated.", "“Not defined” appears when the denominator is 0."]},
    "loan": {"de": ["Darlehensrechner mit konstanter Rate.", "Planungshilfe, kein Bankangebot."],
             "en": ["Loan calculator with a constant payment.", "Planning aid, not a bank quote."]},
    "invest": {"de": ["Investitionsrechnung: Kapitalwert, interner Zinsfuß, Amortisation.", "Die Zahlungsströme sind Ihre Annahmen."],
               "en": ["Investment appraisal: NPV, IRR, payback.", "The cash flows are your assumptions."]},
    "stress": {"de": ["Liquiditäts-Stresstest über 12 Monate.", "Umsatzrückgang, späte Zahlungen, höhere Fixkosten."],
               "en": ["Liquidity stress test over 12 months.", "Revenue drop, late payments, higher fixed costs."]},
    "subs": {"de": ["Abo-Verwaltung als Erinnerung.", "Es wird nichts gekündigt oder gebucht."],
             "en": ["Subscription manager as a reminder.", "Nothing is cancelled or posted."]},
    "invoices": {"de": ["Rechnungen und Gutschriften in einer Tabelle.", "Der Status folgt aus den Zahlungen."], "en": ["Invoices and credit notes in one table.", "The status follows from the payments."]},
    "customers": {"de": ["Kunden mit Umsatz und offenen Posten.", "Der Name steht in Rechnungen zur Auswahl."], "en": ["Customers with revenue and open items.", "The name is offered as a choice in invoices."]},
    "quality": {"de": ["Datenqualität: dauerhafte Prüfungen.", "Alle Daten im Video sind fiktiv."],
                "en": ["Data quality: permanent checks.", "All data in this video is fictional."]},
    "liquidity": {"de": ["Liquiditätsübersicht zum Stichtag.", "Keine Prognose, sondern der aktuelle Stand."],
                  "en": ["Liquidity overview at the as-of date.", "Not a forecast but the current position."]},
    "closing": {"de": ["Monatsabschluss-Bericht mit Checkliste.", "Intern, kein Abschluss im steuerlichen Sinn."],
                "en": ["Month-end report with checklist.", "Internal, not an accounting close in the tax sense."]},
}


def srt_time(t):
    ms = int(round(t * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def run(cmd):
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode:
        raise RuntimeError(res.stderr[-1500:])


def frame(image, text, lang, path):
    """One finished picture: product image above, caption bar below. Nothing of the image is covered."""
    im = Image.new("RGB", (W, H), NAVY)
    src = Image.open(image).convert("RGB")
    k = min(W / src.width, 612 / src.height)
    small = src.resize((round(src.width * k), round(src.height * k)), Image.LANCZOS)
    im.paste(small, ((W - small.width) // 2, 0))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 612, W, H], fill=NAVY)
    d.rectangle([0, 612, 8, H], fill=EMERALD)
    size = 30
    while d.textlength(text, font=ImageFont.truetype(FB, size)) > W - 90:
        size -= 1
    d.text((44, 628), text, font=ImageFont.truetype(FB, size), fill="white")
    d.text((44, 686), NOTE[lang], font=ImageFont.truetype(FB, 16), fill=(170, 190, 215))
    im.save(path)


def render(timeline, lang, outdir, name):
    """timeline: [(image, caption, seconds)] -> MP4 with short fades, SRT and the plain caption list."""
    start, cues = 0.0, []
    with tempfile.TemporaryDirectory() as tmp:
        args, filters = [], []
        for i, (image, text, sec) in enumerate(timeline):
            png = os.path.join(tmp, f"{i:03d}.png")
            frame(image, text, lang, png)
            args += ["-loop", "1", "-t", f"{sec:.2f}", "-r", str(FPS), "-i", png]
            filters.append(f"[{i}:v]fade=t=in:st=0:d=0.3,fade=t=out:st={sec - 0.25:.2f}:d=0.25,setsar=1[v{i}]")
            cues.append((start, start + sec, text))
            start += sec
        graph = ";".join(filters) + ";" + "".join(f"[v{i}]" for i in range(len(timeline))) + f"concat=n={len(timeline)}:v=1:a=0,format=yuv420p[o]"
        run(["ffmpeg", "-y", "-loglevel", "error", *args, "-filter_complex", graph, "-map", "[o]", "-r", str(FPS), "-c:v", "libx264", "-preset", "medium", "-tune", "stillimage",
             "-crf", "21", "-movflags", "+faststart", "-fflags", "+bitexact", "-flags:v", "+bitexact", os.path.join(outdir, f"{name}_{lang}.mp4")])
    with open(os.path.join(outdir, f"{name}_{lang}.srt"), "w", encoding="utf-8") as fh:
        fh.writelines(f"{i}\n{srt_time(a)} --> {srt_time(b)}\n{text}\n\n" for i, (a, b, text) in enumerate(cues, 1))
    print(f"{name}_{lang}", round(start, 1), "s", flush=True)
    return {"name": f"{name}_{lang}", "seconds": round(start, 1), "script": [t for _, _, t in cues]}


# ---------------------------------------------------------------- videos from product images
def from_images(imgdir, edition, lang, seconds, captions, limit=None):
    scenes = []
    for f in sorted(glob.glob(os.path.join(imgdir, f"{edition}_{lang}_*.png"))):
        key = os.path.basename(f)[:-4].split("_", 3)[3]
        if key in CAP:
            scenes.append((key, f))
    scenes = [s for s in scenes if s[0] == "hero"] + [s for s in scenes if s[0] != "hero"]
    parts = [(f, text) for key, f in scenes[:limit] for text in CAP[key][lang][:captions]]
    each = max(seconds / len(parts), 2.5)
    return [(f, text, each) for f, text in parts]


# ---------------------------------------------------------------- tutorials from real screen captures
def capture(xlsx_dir, assistant_dir, lang, tmp):
    """Drives the shipped assistant with the demo workbook and returns name -> picture of every step."""
    from playwright.sync_api import sync_playwright
    pics = {}
    with sync_playwright() as p:
        browser, locale = SH.browser_for(p, lang)
        ctx = browser.new_context(viewport={"width": 1280, "height": 612}, device_scale_factor=1.5, accept_downloads=True, locale=locale)
        page = ctx.new_page()
        page.on("dialog", lambda d: d.accept())

        def snap(key, selector=None):
            page.wait_for_timeout(350)
            if selector:
                page.locator(selector).first.evaluate("e => scrollTo(0, e.getBoundingClientRect().top + scrollY - 14)")
                page.wait_for_timeout(150)
            pics[key] = os.path.join(tmp, f"{lang}_{key}.png")
            page.screenshot(path=pics[key])
        page.goto(Path(assistant_dir, PR.ASSISTANT[lang]).resolve().as_uri())
        snap("open")
        page.set_input_files("#fileBook", os.path.join(xlsx_dir, f"bcp_pro_{lang}_demo.xlsx"))
        page.wait_for_selector("#dropBook.set")
        snap("linked")
        statement = os.path.join(tmp, "Kontoauszug_2026-09.csv" if lang == "de" else "Statement_2026-09.csv")
        with open(statement, "w", encoding="utf-8") as fh:
            fh.write(SH.demo_statement(page, lang))
        page.set_input_files("#fileBank", statement)
        page.wait_for_selector("#rows tbody tr")
        snap("files", "#files")
        snap("rows", "#rows")
        page.select_option("#fTake", "2")
        snap("decide", "#kpis")
        select = page.query_selector("#rows td:last-child select:has(option[value='2'])")
        select.select_option("0")
        page.wait_for_timeout(300)
        page.click("#clear")
        snap("plan", "#plan")
        with page.expect_download() as dl:
            page.click("#takeover")
        new = os.path.join(tmp, f"new_{lang}.xlsx")
        dl.value.save_as(new)
        page.wait_for_selector("#done .good")
        snap("done", "#plan")
        page.click("#tab-move")
        page.evaluate("scrollTo(0, 0)")
        snap("move")
        page.set_input_files("#fileOld", os.path.join(xlsx_dir, f"bcp_basic_{lang}_demo.xlsx"))
        page.set_input_files("#fileNew", os.path.join(xlsx_dir, f"bcp_pro_{lang}_blank.xlsx"))
        page.wait_for_selector("#migrate:not([disabled])")
        snap("move_ready")
        with page.expect_download():
            page.click("#migrate")
        page.wait_for_selector("#moveOut table")
        snap("move_log", "#moveOut")
        page.click("#tab-check")
        page.set_input_files("#fileA", os.path.join(xlsx_dir, f"bcp_pro_{lang}_demo.xlsx"))
        page.wait_for_selector("#checkOut table")
        page.set_input_files("#fileB", new)
        page.wait_for_timeout(1200)
        snap("check", "#checkOut")
        browser.close()
    return pics


def sheet_pictures(xlsx_dir, lang, tmp):
    """Start page, settings, ledger, data quality and dashboard of the Professional demo."""
    pdf = SH.render_pdf(os.path.join(xlsx_dir, f"bcp_pro_{lang}_demo.xlsx"), tmp)
    titles, out = SH.page_titles(pdf), {}
    for key, de, en in (("start", "Business Control Pro", "Business Control Pro"), ("settings", "Einstellungen", "Settings"), ("income", "Einnahmen", "Income"), ("quality", "Datenqualität", "Data Quality"), ("dashboard", "Dashboard", "Dashboard"), ("recon", "Bankauswertung", "Bank Analysis")):
        page = SH.find_page(titles, de if lang == "de" else en)
        out[key] = os.path.join(tmp, f"{lang}_sheet_{key}.png")
        sheet = SH.raster(pdf, page)
        SH.crop_content(SH.picked(sheet, "bankanalysis" if key == "recon" else key)).save(out[key])
    lite = SH.render_pdf(os.path.join(xlsx_dir, f"bcp_lite_{lang}_demo.xlsx"), tmp)          # its table ends on the first page
    page = SH.body_of(SH.raster(lite, SH.find_page(SH.page_titles(lite), "Einnahmen" if lang == "de" else "Income")))
    out["income_end"] = os.path.join(tmp, f"{lang}_sheet_income_end.png")
    page.crop((0, page.height - round(page.width * 0.42), page.width, page.height)).save(out["income_end"])
    return out


TUTORIALS = {
    "setup_tutorial": [("start", "Die Startseite zeigt die nächsten Schritte und was erledigt ist.", "The start page shows the next steps and what is already done."),
                       ("settings", "Schritt 1: Firma und Anfangsbestand in die gelben Felder. Das Jahr darf leer bleiben.", "Step 1: company and opening balance in the yellow cells. The year may stay empty."),
                       ("settings", "Beginnt Ihr Geschäftsjahr nicht im Januar? Ersten Monat eintragen.", "Fiscal year does not start in January? Enter the first month."),
                       ("income_end", "Schritt 2: Buchungen direkt unter der letzten Zeile erfassen.", "Step 2: record entries directly below the last row."),
                       ("income", "Graue Spalten rechnen selbst. Bitte nicht überschreiben.", "Grey columns calculate themselves. Please do not overwrite them."),
                       ("quality", "Schritt 3: Datenqualität ansehen und Hinweise abarbeiten.", "Step 3: open Data Quality and work through the hints."),
                       ("dashboard", "Fertig: Das Dashboard zeigt Ergebnis, Kasse und offene Posten.", "Done: the dashboard shows result, cash and open items."),
                       ("dashboard", "Zum Schluss eine Sicherungskopie mit Datum im Namen speichern.", "Finally, save a backup copy with the date in its name.")],
    "bank_import_tutorial": [("open", "Den Import-Assistenten per Doppelklick öffnen. Er arbeitet offline.", "Open the Import Assistant with a double click. It works offline."),
                             ("linked", "Arbeitsmappe ablegen: Rechnungen, Kategorien und Regeln sind bekannt.", "Drop the workbook: invoices, categories and rules are known."),
                             ("files", "Kontoauszug ablegen. Format und Trennzeichen werden erkannt.", "Drop the bank statement. Format and delimiter are detected."),
                             ("rows", "Jede Zeile zeigt Vorschlag und Grund, hier mit Skonto und Teilzahlung.", "Every row shows proposal and reason, here with discount and partial payment."),
                             ("decide", "Mögliche Dublette: Hier entscheiden Sie.", "Possible duplicate: here you decide."),
                             ("plan", "Die Vorschau nennt Ziel, Anzahl und Summe.", "The preview states target, count and total."),
                             ("done", "Eine neue Mappe entsteht. Die Kontrollsummen stimmen überein.", "A new workbook is created. The control totals match."),
                             ("recon", "In der Mappe zeigt die Bankauswertung den Abgleich.", "In the workbook, the bank analysis shows the reconciliation.")],
    "upgrade_tutorial": [("move", "Umzug von V5 oder in eine größere Edition: Reiter „Umzug auf V6“.", "Moving from V5 or to a larger edition: tab “Move to V6”."),
                         ("move_ready", "Bisherige Mappe und leere neue Mappe ablegen.", "Drop the current workbook and the empty new one."),
                         ("move_log", "Das Protokoll nennt gelesene und übertragene Zeilen je Blatt.", "The log states rows read and transferred per sheet."),
                         ("move_log", "Was kein Gegenstück hat, wird aufgeführt und nicht verschwiegen.", "Anything without a counterpart is listed, not hidden."),
                         ("check", "Unter „Sicherung prüfen“ zwei Mappen vergleichen.", "Use “Check backup” to compare two workbooks.")],
}


def main():
    imgdir, outdir, xlsx, assistant = sys.argv[1:5]
    only = set(sys.argv[5:])
    os.makedirs(outdir, exist_ok=True)
    plan = {"lite_trailer": ("lite", 18, 1, 5), "basic_trailer": ("basic", 18, 1, 5), "professional_trailer": ("pro", 20, 1, 6), "ultimate_trailer": ("ultimate", 20, 1, 6),
            "professional_overview": ("pro", 45, 1, None), "ultimate_overview": ("ultimate", 90, 1, None), "ultimate_tutorial": ("ultimate", 200, 2, None)}
    done = []
    for lang in ("de", "en"):
        for name, (edition, seconds, captions, limit) in plan.items():
            if not only or name in only:
                done.append(render(from_images(imgdir, edition, lang, seconds, captions, limit), lang, outdir, name))
        if not only or only & set(TUTORIALS):
            tmp = tempfile.mkdtemp(prefix="video_")
            try:
                pics = {**sheet_pictures(xlsx, lang, tmp), **capture(xlsx, assistant, lang, tmp)}
                for name, steps in TUTORIALS.items():
                    if not only or name in only:
                        done.append(render([(pics[k], de if lang == "de" else en, max(5.0, len(de) / 13)) for k, de, en in steps], lang, outdir, name))
            finally:
                shutil.rmtree(tmp)
    with open(os.path.join(outdir, "video_info.json"), "w", encoding="utf-8") as fh:
        json.dump({"version": PR.VERSION, "fps": FPS, "size": [W, H], "audio": None, "media": "own product images and own screen captures only", "videos": done}, fh, ensure_ascii=False, indent=1)
    lines = ["# Sprecherskripte / Narration scripts", "", "Alle Videos sind ohne Ton. Diese Texte entsprechen den Untertiteln und eignen sich als Sprecherskript. / All videos are silent. These texts match the subtitles and can be used as a narration script.", ""]
    for v in done:
        lines += [f"## {v['name']} ({v['seconds']} s)", "", *(f"{i}. {t}" for i, t in enumerate(v["script"], 1)), ""]
    with open(os.path.join(outdir, "VIDEO_SCRIPTS.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))


if __name__ == "__main__":
    main()
