"""Branding files for Optivance Digital / Business Control Pro (original design, no third-party artwork).
Text is converted to vector paths (Liberation Sans, SIL OFL) so the SVG files render identically without installed fonts.
Output: SVG logos (light/dark/symbol), transparent PNG, banner, profile picture, edition covers, social templates."""
import os
import sys

import cairosvg
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "generator"))
import config as C

NAVY, EMERALD, WHITE, LIGHT = C.NAVY, C.EMERALD, "#FFFFFF", "#F3F6FA"
FONT_B = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
FONT_R = "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"
_fonts: dict = {}


def _font(path):
    if path not in _fonts:
        _fonts[path] = TTFont(path)
    return _fonts[path]


def text_path(text, x, y, size, bold=True, spacing=0.0):
    """SVG path data for text (baseline at y). Returns (d, width)."""
    f = _font(FONT_B if bold else FONT_R)
    gs, cmap, upm = f.getGlyphSet(), f.getBestCmap(), f["head"].unitsPerEm
    sc = size / upm
    pen = SVGPathPen(gs)
    cx = x
    for ch in text:
        g = cmap.get(ord(ch))
        if g is None:
            continue
        tp = TransformPen(pen, (sc, 0, 0, -sc, cx, y))
        gs[g].draw(tp)
        cx += gs[g].width * sc + spacing
    return pen.getCommands(), cx - x


def text_width(text, size, bold=True, spacing=0.0):
    return text_path(text, 0, 0, size, bold, spacing)[1]


def symbol(x, y, s, bg=NAVY, fg=EMERALD, bar2=WHITE):
    """Rounded square with three rising bars and a baseline (controlling / growth)."""
    u = s / 100.0
    parts = [f'<rect x="{x}" y="{y}" width="{s}" height="{s}" rx="{22 * u}" fill="{bg}"/>']
    for i, (h, col) in enumerate(((26, bar2), (42, bar2), (62, fg))):
        bx = x + (20 + i * 22) * u
        parts.append(f'<rect x="{bx}" y="{y + (80 - h) * u}" width="{16 * u}" height="{h * u}" rx="{4 * u}" fill="{col}"/>')
    parts.append(f'<rect x="{x + 16 * u}" y="{y + 82 * u}" width="{68 * u}" height="{4 * u}" rx="{2 * u}" fill="{fg}"/>')
    return "".join(parts)


def logo_svg(variant="dark", with_slogan=False):
    """variant 'dark': for light backgrounds (navy text); 'light': for dark backgrounds (white text); 'symbol': symbol only."""
    if variant == "symbol":
        return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120" width="480" height="480">{symbol(10, 10, 100)}</svg>'
    txt = NAVY if variant == "dark" else WHITE
    bg, fg, b2 = (NAVY, EMERALD, WHITE) if variant == "dark" else (WHITE, EMERALD, NAVY)
    d1, w1 = text_path("OPTIVANCE", 140, 78, 56, True, 3)
    d2, w2 = text_path("DIGITAL", 142, 112, 26, False, 9)
    d3, w3 = text_path(C.SLOGAN, 142, 160, 20, False, 0.5) if with_slogan else ("", 0)
    w = int(140 + max(w1, w2, w3) + 20)
    h = 180 if with_slogan else 130
    body = symbol(10, 10, 110, bg, fg, b2) + f'<path d="{d1}" fill="{txt}"/><path d="{d2}" fill="{EMERALD}"/>'
    if with_slogan:
        body += f'<path d="{d3}" fill="{txt}" opacity="0.8"/>'
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w * 2}" height="{h * 2}">{body}</svg>'


def _write(path, data, mode="w"):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, mode, **({"encoding": "utf-8"} if mode == "w" else {})) as fh:
        fh.write(data)


def png(svg, path, width=None, height=None, bg=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    cairosvg.svg2png(bytestring=svg.encode("utf-8"), write_to=path, output_width=width, output_height=height, background_color=bg)


def compose(w, h, bg, inner):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}"><rect width="{w}" height="{h}" fill="{bg}"/>{inner}</svg>'


def centered_text(text, cx, y, size, color, bold=True, spacing=0.0, opacity=1.0):
    d, w = text_path(text, 0, y, size, bold, spacing)
    d, w = text_path(text, cx - w / 2, y, size, bold, spacing)
    return f'<path d="{d}" fill="{color}" opacity="{opacity}"/>'


def left_text(text, x, y, size, color, bold=True, spacing=0.0, opacity=1.0):
    d, _ = text_path(text, x, y, size, bold, spacing)
    return f'<path d="{d}" fill="{color}" opacity="{opacity}"/>'


def wrap(text, size, maxw, bold=True):
    words, lines, cur = text.split(), [], ""
    for wd in words:
        t = (cur + " " + wd).strip()
        if text_width(t, size, bold) <= maxw or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = wd
    if cur:
        lines.append(cur)
    return lines


EDITIONS = {
    "lite": ("Lite", "Free", "Kostenlos", {"de": "Einfacher Einstieg in Einnahmen und Ausgaben", "en": "A simple start for income and expenses"}),
    "basic": ("Basic", "14.99 EUR", "14,99 EUR", {"de": "Jahresübersicht, Budget und Sparziele", "en": "Annual overview, budget and savings goals"}),
    "pro": ("Professional", "39.99 EUR", "39,99 EUR", {"de": "Rechnungen, Forderungen, Bankimport und Mahnwesen", "en": "Invoices, receivables, bank import and dunning"}),
    "ultimate": ("Ultimate", "79.99 EUR", "79,99 EUR", {"de": "Projekte, Lager, Prognose, Stresstest und Kennzahlen", "en": "Projects, stock, forecast, stress test and KPIs"}),
}


def cover_svg(key, lang, w=1600, h=1200):
    name, p_en, p_de, sub = EDITIONS[key]
    price = p_de if lang == "de" else p_en
    inner = symbol(110, 110, 150)
    inner += left_text("OPTIVANCE", 290, 195, 64, WHITE, True, 4) + left_text("DIGITAL", 292, 245, 30, EMERALD, False, 10)
    inner += left_text("Business Control Pro", 110, 560, 104, WHITE, True)
    inner += f'<rect x="110" y="610" width="{40 + text_width(name, 70) + 40}" height="110" rx="20" fill="{EMERALD}"/>' + left_text(name, 150, 690, 70, WHITE, True)
    for i, ln in enumerate(wrap(sub[lang], 46, 1020, False)):
        inner += left_text(ln, 110, 810 + i * 62, 46, WHITE, False, 0, 0.9)
    tag = ("Controlling-System für Excel · ohne Makros · Deutsch + Englisch" if lang == "de" else "Controlling system for Excel · macro-free · German + English")
    inner += left_text(tag, 110, 1000, 34, "#BFD3E6", False)
    inner += left_text(price, 110, 1100, 60, WHITE, True)
    inner += left_text(C.SLOGAN, w - 110 - text_width(C.SLOGAN, 32, False), 1100, 32, EMERALD, False)
    # decorative bars
    for i, hh in enumerate((180, 300, 440, 600)):
        inner += f'<rect x="{1215 + i * 90}" y="{860 - hh}" width="64" height="{hh}" rx="12" fill="{EMERALD if i == 3 else "#16406B"}"/>'
    return compose(w, h, NAVY, inner)


def banner_svg(w=1600, h=400):
    inner = symbol(80, 100, 200) + left_text("OPTIVANCE", 320, 220, 92, WHITE, True, 5) + left_text("DIGITAL", 324, 275, 42, EMERALD, False, 14)
    inner += left_text(C.SLOGAN, 324, 340, 36, "#BFD3E6", False)
    for i, hh in enumerate((90, 150, 220, 300)):
        inner += f'<rect x="{1180 + i * 100}" y="{360 - hh}" width="64" height="{hh}" rx="12" fill="{EMERALD if i == 3 else "#16406B"}"/>'
    return compose(w, h, NAVY, inner)


def profile_svg(s=1000):
    return compose(s, s, NAVY, symbol(s * 0.17, s * 0.17, s * 0.66))


def social_svg(kind, lang, w, h):
    heads = {
        "tip": ("Tipp des Tages" if lang == "de" else "Tip of the day", "Offene Forderungen im Blick behalten" if lang == "de" else "Keep an eye on open receivables"),
        "feature": ("Neu in V5" if lang == "de" else "New in V5", "Offline-Import-Assistent" if lang == "de" else "Offline Import Assistant"),
        "quote": ("Smart Tools." if lang == "de" else "Smart Tools.", "Better Business."),
    }
    a, b = heads[kind]
    inner = symbol(w * 0.08, h * 0.07, w * 0.12)
    inner += left_text(a, w * 0.08, h * 0.45, w * 0.075, EMERALD, True)
    for i, ln in enumerate(wrap(b, w * 0.075, w * 0.84, True)):
        inner += left_text(ln, w * 0.08, h * 0.56 + i * w * 0.09, w * 0.075, WHITE, True)
    inner += left_text("Business Control Pro · Optivance Digital", w * 0.08, h * 0.93, w * 0.028, "#BFD3E6", False)
    return compose(w, h, NAVY, inner)


def build_all(outdir):
    def o(*p):
        return os.path.join(outdir, *p)
    files = []
    for v, name in (("dark", "logo_horizontal_for_light_background"), ("light", "logo_horizontal_for_dark_background")):
        svg = logo_svg(v)
        _write(o("logos", name + ".svg"), svg)
        png(svg, o("logos", name + "_transparent.png"), width=2400)
        svg2 = logo_svg(v, True)
        _write(o("logos", name.replace("logo_", "logo_with_slogan_") + ".svg"), svg2)
        png(svg2, o("logos", name.replace("logo_", "logo_with_slogan_") + "_transparent.png"), width=2400)
    sy = logo_svg("symbol")
    _write(o("logos", "symbol.svg"), sy)
    png(sy, o("logos", "symbol_transparent_1024.png"), width=1024)
    png(sy, o("logos", "symbol_transparent_256.png"), width=256)
    bn = banner_svg()
    _write(o("banner", "banner_1600x400.svg"), bn)
    png(bn, o("banner", "banner_1600x400.png"))
    pf = profile_svg()
    _write(o("profile", "profile_picture_1000.svg"), pf)
    png(pf, o("profile", "profile_picture_1000.png"))
    for key in EDITIONS:
        for lang in ("de", "en"):
            cv = cover_svg(key, lang)
            _write(o("covers", f"cover_{key}_{lang}.svg"), cv)
            png(cv, o("covers", f"cover_{key}_{lang}.png"))
    for kind in ("tip", "feature", "quote"):
        for lang in ("de", "en"):
            for nm, (w, h) in (("square_1080x1080", (1080, 1080)), ("portrait_1080x1350", (1080, 1350)), ("pinterest_1000x1500", (1000, 1500))):
                sv = social_svg(kind, lang, w, h)
                png(sv, o("social_templates", f"social_{kind}_{lang}_{nm}.png"))
    for r, _, fs in os.walk(outdir):
        files += [os.path.join(r, f) for f in fs]
    return sorted(files)


if __name__ == "__main__":
    fl = build_all(sys.argv[1])
    print(len(fl), "files")
