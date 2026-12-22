"""Optivance Business Control Pro V5 - product videos built only from our own screenshots.

Usage: python3 -I videos.py IMG_DIR OUT_DIR
No foreign media, no music, no voice: silent videos with burned-in captions (DE or EN)
and SRT files for both languages. 1280x720, 25 fps, H.264.
"""
import glob
import json
import os
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1280, 720, 25
FB = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
NAVY = (11, 37, 69)
EMERALD = (14, 159, 110)

# key -> {lang: [caption1, caption2]}
CAP = {
    "bankanalysis": {"de": ["Bankdaten nach Monat und Kategorie", "Summen aus Ihren eigenen Daten"], "en": ["Bank data by month and category", "Totals from your own data"]},
    "health": {"de": ["Unternehmensgesundheit auf einer Seite", "Warnschwellen passen Sie selbst an"], "en": ["Company health on one page", "You set the warning thresholds"]},
    "assistant": {"de": ["Bankexport offline prüfen", "Fehler und Duplikate sichtbar"], "en": ["Check bank exports offline", "Errors and duplicates visible"]},
    "hero": {"de": ["Business Control Pro: Controlling in Excel, makrofrei und lokal.", "Smart Tools. Better Business."],
             "en": ["Business Control Pro: controlling in Excel, macro-free and local.", "Smart Tools. Better Business."]},
    "dashboard": {"de": ["Das Dashboard: Kennzahlen und Diagramme aus Ihren Daten.", "Alle Werte sind Formeln und rechnen automatisch."],
                  "en": ["The dashboard: KPIs and charts from your data.", "All values are formulas and calculate automatically."]},
    "income": {"de": ["Einnahmen erfassen, Kategorien per Auswahlliste.", "Graue Spalten rechnen automatisch."],
               "en": ["Record income, categories via drop-down.", "Grey columns calculate automatically."]},
    "expenses": {"de": ["Ausgaben erfassen, mit Steuersatz und Referenz.", "Das Blatt Datenqualität zeigt Auffälligkeiten."],
                 "en": ["Record expenses with tax rate and reference.", "The Data Quality sheet shows findings."]},
    "compare": {"de": ["Jahresvergleich: Berichtsjahr gegen Vorjahr.", "Jeweils volle Jahre im Vergleich."],
                "en": ["Year comparison: reporting year against prior year.", "Full years compared side by side."]},
    "budget": {"de": ["Budget je Kategorie und Monat planen.", "Ist-Werte kommen aus Ihren Ausgaben."],
               "en": ["Plan budgets per category and month.", "Actuals come from your expenses."]},
    "fixed": {"de": ["Fixkosten je Intervall erfassen.", "Umrechnung auf Monats- und Jahreswerte."],
              "en": ["Record fixed costs per interval.", "Converted to monthly and annual values."]},
    "goals": {"de": ["Spar- und Unternehmensziele verfolgen.", "Fehlbetrag und benötigter Beitrag werden berechnet."],
              "en": ["Track savings and company goals.", "Shortfall and required contribution are calculated."]},
    "receivables": {"de": ["Forderungen mit Altersstruktur und je Kunde.", "Stichtag aus den Einstellungen."],
                    "en": ["Receivables with aging and per customer.", "As-of date from the settings."]},
    "dunning": {"de": ["Mahnübersicht mit Textentwürfen.", "Es wird nichts automatisch versendet."],
                "en": ["Dunning overview with text drafts.", "Nothing is sent automatically."]},
    "bank": {"de": ["Bankimport per CSV: prüfen, kategorisieren, Duplikate markieren.", "Ohne Makros, ohne Bankverbindung."],
             "en": ["Bank import via CSV: check, categorise, flag duplicates.", "No macros, no bank connection."]},
    "report": {"de": ["Druckfertiger Managementbericht.", "Aus Ihren Daten, ohne Handarbeit."],
               "en": ["Print-ready management report.", "From your data, no manual work."]},
    "quote": {"de": ["Angebots- und Rechnungsvorlage zum Ausfüllen.", "Pflichtangaben tragen Sie selbst ein."],
              "en": ["Quote and invoice template to fill in.", "You enter the mandatory details yourself."]},
    "projects": {"de": ["Projektcontrolling: Budget, Ist und Marge.", "Zuordnung über die Spalte Projekt."],
                 "en": ["Project controlling: budget, actual and margin.", "Assigned through the Project column."]},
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
    "quality": {"de": ["Datenqualität: dauerhafte Prüfungen.", "Alle Daten im Video sind fiktiv."],
                "en": ["Data quality: permanent checks.", "All data in this video is fictional."]},
    "liquidity": {"de": ["Liquiditätsübersicht zum Stichtag.", "Keine Prognose, sondern der aktuelle Stand."],
                  "en": ["Liquidity overview at the as-of date.", "Not a forecast but the current position."]},
    "closing": {"de": ["Monatsabschluss-Bericht mit Checkliste.", "Intern, kein Abschluss im steuerlichen Sinn."],
                "en": ["Month-end report with checklist.", "Internal, not an accounting close in the tax sense."]},
}
FOCUS = [(0.5, 0.5), (0.15, 0.25), (0.85, 0.6), (0.3, 0.8), (0.7, 0.2)]


def font(sz):
    return ImageFont.truetype(FB, sz)


def wrap(draw, text, fnt, maxw):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=fnt) <= maxw:
            cur = t
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    return lines


NOTE = {"de": "Echte Screenshots des Produkts · fiktive Demodaten",
        "en": "Real screenshots of the product · fictional demo data"}


def caption_png(text, path, lg="de"):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    f = font(30)
    lines = wrap(d, text, f, W - 140)
    bh = 28 + 40 * len(lines) + 26
    top = H - bh
    d.rectangle([0, top, W, H], fill=NAVY + (240,))
    d.rectangle([0, top, 8, H], fill=EMERALD + (255,))
    y = top + 14
    for ln in lines:
        d.text((44, y), ln, font=f, fill=(255, 255, 255, 255))
        y += 40
    d.text((44, H - 30), NOTE[lg], font=font(15), fill=(170, 190, 215, 255))
    im.save(path)


def srt_time(t):
    ms = int(round(t * 1000))
    return "%02d:%02d:%02d,%03d" % (ms // 3600000, ms // 60000 % 60, ms // 1000 % 60, ms % 1000)


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(r.stderr[-1500:])


def scenes_for(imgdir, ed, lg):
    files = sorted(glob.glob(os.path.join(imgdir, f"{ed}_{lg}_*.png")))
    out = []
    for f in files:
        stem = os.path.basename(f)[:-4]          # e.g. ultimate_de_03_dunning
        key = stem.split("_", 3)[3]              # -> "dunning" ("00_hero" for hero)
        key = key.split("_", 1)[-1] if key[:2].isdigit() else key
        out.append((key, f))
    return out


def build(imgdir, outdir, ed, total, per_scene_caps, name):
    """One video per language. per_scene_caps: 1 or 2 captions per scene."""
    for lg in ("de", "en"):
        sc = scenes_for(imgdir, ed, lg)
        hero = [s for s in sc if s[0] == "hero"]
        rest = [s for s in sc if s[0] != "hero" and s[0] in CAP]  # skips mockup/contents/comparison images
        if total <= 20:
            rest = rest[:4]
        scenes = hero + rest
        hero_share = 4.0 if total <= 20 else (5.0 if total <= 90 else 8.0)
        if len(scenes) == 1:
            hero_share = total
        each = (total - hero_share) / max(1, len(scenes) - 1) if len(scenes) > 1 else total
        tl = []  # (start, end, caption)
        t = 0.0
        with tempfile.TemporaryDirectory() as td:
            clips = []
            seg_i = 0
            for si, (key, f) in enumerate(scenes):
                dur = hero_share if si == 0 else each
                ncap = per_scene_caps
                if si == 0:
                    ncap = 2 if total > 20 else 1
                caps = CAP[key][lg][:ncap]
                seg = dur / len(caps)
                for ci, cap in enumerate(caps):
                    cp = os.path.join(td, f"cap{seg_i}.png")
                    caption_png(cap, cp, lg)
                    frames = max(1, int(round(seg * FPS)))
                    fx, fy = FOCUS[seg_i % len(FOCUS)]
                    zexpr = "min(1+0.0006*on,1.10)"
                    zp = (f"scale=1920:1080,zoompan=z='{zexpr}':x='(iw-iw/zoom)*{fx}':y='(ih-ih/zoom)*{fy}'"
                          f":d={frames}:s={W}x{H}:fps={FPS}")
                    fade = ""
                    if ci == 0:
                        fade += ",fade=t=in:st=0:d=0.4"
                    if ci == len(caps) - 1:
                        fade += f",fade=t=out:st={max(0.0, seg - 0.4):.2f}:d=0.4"
                    out = os.path.join(td, f"seg{seg_i}.mp4")
                    run(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-i", f, "-loop", "1", "-i", cp,
                         "-filter_complex", f"[0:v]{zp}[v];[v][1:v]overlay=0:0:format=auto{fade},format=yuv420p[o]",
                         "-map", "[o]", "-t", f"{seg:.3f}", "-r", str(FPS), "-c:v", "libx264", "-preset", "veryfast",
                         "-crf", "23", "-pix_fmt", "yuv420p", "-movflags", "+faststart", out])
                    clips.append(out)
                    tl.append((t, t + seg, cap))
                    t += seg
                    seg_i += 1
            lst = os.path.join(td, "list.txt")
            with open(lst, "w", encoding="utf-8") as fh:
                fh.write("\n".join(f"file '{c}'" for c in clips))
            final = os.path.join(outdir, f"{name}_{lg}.mp4")
            run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy",
                 "-movflags", "+faststart", final])
        with open(os.path.join(outdir, f"{name}_{lg}.srt"), "w", encoding="utf-8") as fh:
            for i, (a, b, cap) in enumerate(tl, 1):
                fh.write(f"{i}\n{srt_time(a)} --> {srt_time(b)}\n{cap}\n\n")
        print(final, round(t, 1), "s")


def main():
    imgdir, outdir = sys.argv[1], sys.argv[2]
    os.makedirs(outdir, exist_ok=True)
    plan = [("ultimate", 20, 1, "ultimate_20s"), ("pro", 20, 1, "professional_20s"), ("basic", 20, 1, "basic_20s"),
            ("lite", 20, 1, "lite_20s"), ("ultimate", 90, 1, "ultimate_90s"), ("ultimate", 240, 2, "ultimate_4min")]
    if len(sys.argv) > 3:
        plan = [p for p in plan if p[3] in sys.argv[3:]]
    for ed, total, ncap, name in plan:
        build(imgdir, outdir, ed, total, ncap, name)
    json.dump({"fps": FPS, "size": [W, H], "audio": "none (silent, captions burned in; SRT DE/EN provided)",
               "media": "own screenshots and own graphics only"}, open(os.path.join(outdir, "video_info.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
