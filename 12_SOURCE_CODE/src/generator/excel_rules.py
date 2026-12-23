"""Rules that Microsoft Excel enforces when it opens a file and that LibreOffice and openpyxl do not check.

A violation makes Excel report the whole workbook as damaged. Every rule here was confirmed with the Excel engine or is
a documented limit of Excel.   Usage: python3 excel_rules.py FILE.xlsx ...      exit code 1 if a rule is broken
"""
import html
import posixpath
import re
import sys
import zipfile
from collections import Counter

NUMBER = re.compile(r"-?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?")          # "+1" is no number in an XML file
CELL_ERRORS = {"#N/A", "#REF!", "#VALUE!", "#DIV/0!", "#NAME?", "#NUM!", "#NULL!"}
LIMITS = {"prompt": 255, "error": 255, "promptTitle": 32, "errorTitle": 32}


def attr(tag, name):
    m = re.search(rf'(?:^|\s){name}="([^"]*)"', tag)
    return html.unescape(m[1]) if m else None


def _names(book):
    keys = Counter((attr(a, "name").lower(), attr(a, "localSheetId")) for a in re.findall(r"<definedName ([^>]*)>", book))
    yield from (f"name defined twice: {k[0]}" for k, n in keys.items() if n > 1)
    sheets = [attr(a, "name") for a in re.findall(r"<sheet ([^>]*)/>", book)]
    yield from (f"sheet name with a forbidden character: {s}" for s in sheets if re.search(r"[:\\/?*\[\]]|^'|'$", s))
    yield from (f"sheet name longer than 31 characters: {s}" for s in sheets if len(s) > 31)
    yield from (f"sheet name used twice: {s}" for s, n in Counter(s.lower() for s in sheets).items() if n > 1)


def _charts(name, xml):
    for cache in re.findall(r"<c:numCache>.*?</c:numCache>", xml, re.S):
        for v in re.findall(r"<c:v>([^<]*)</c:v>", cache):
            if not NUMBER.fullmatch(v) and v not in CELL_ERRORS:
                yield f"{name}: text {v!r} stored as a number"


def _headers(z, names, parts):
    """The header of a table column must be the text of its cell."""
    shared = re.findall(r"<si>(.*?)</si>", z.read("xl/sharedStrings.xml").decode(), re.S) if "xl/sharedStrings.xml" in names else []
    for sheet in sorted(n for n in names if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n)):
        rels = f"xl/worksheets/_rels/{posixpath.basename(sheet)}.rels"
        for target in re.findall(r'Target="[^"]*?(tables/table\d+\.xml)"', z.read(rels).decode()) if rels in names else []:
            xml, texts = parts["xl/" + target], {}
            c1, r1, _c2, _r2 = _box(attr(re.search(r"<table ([^>]*)>", xml)[1], "ref"))
            row = re.search(rf'<row r="{r1}"[^>]*>(.*?)</row>', z.read(sheet).decode(), re.S)
            for a, inner in re.findall(r"<c ([^>/]*)>(.*?)</c>", row[1] if row else "", re.S):
                raw = shared[int(re.search(r"<v>(\d+)</v>", inner)[1])] if attr(a, "t") == "s" else inner
                texts[_box(attr(a, "r"))[0]] = html.unescape("".join(re.findall(r"<t[^>]*>([^<]*)</t>", raw)))
            for i, c in enumerate(re.findall(r"<tableColumn ([^>]*?)/?>", xml)):
                if (want := attr(c, "name").replace("_x000a_", "\n")) != texts.get(c1 + i):
                    yield f"{target}: header {want!r} differs from its cell {texts.get(c1 + i)!r}"


def _tables(parts):
    seen = Counter()
    for name, xml in parts.items():
        head = re.search(r"<table ([^>]*)>", xml)[1]
        seen[attr(head, "displayName").lower()] += 1
        cols = Counter(attr(c, "name").lower() for c in re.findall(r"<tableColumn ([^>]*?)/?>", xml))
        yield from (f"{name}: column {c!r} occurs twice" for c, n in cols.items() if n > 1)
        declared = int(attr(re.search(r"<tableColumns ([^>]*)>", xml)[1], "count"))
        if declared != sum(cols.values()):
            yield f"{name}: {declared} columns stated, {sum(cols.values())} present"
    yield from (f"table name used twice: {t}" for t, n in seen.items() if n > 1)


def _name_clash(book, parts):
    tables = {attr(re.search(r"<table ([^>]*)>", x)[1], "displayName").lower() for x in parts.values()}
    yield from (f"name and table are both called {n}" for a in re.findall(r"<definedName ([^>]*)>", book) if (n := attr(a, "name").lower()) in tables)


def _sheet(name, xml):
    for a, v in re.findall(r"<c ([^>/]*)>(?:<f[^>]*>[^<]*</f>|<f[^>]*/>)?<v>([^<]*)</v></c>", xml):
        if v and attr(a, "t") in (None, "n") and not NUMBER.fullmatch(v):          # an empty value is a result that is not known yet
            yield f"{name}!{attr(a, 'r')}: text {v!r} stored as a number"
    for f in re.findall(r"<f[^>]*>([^<]*)</f>", xml):
        text = html.unescape(f)
        if len(text) > 8192:
            yield f"{name}: formula with {len(text)} characters"
        if any(len(q) > 255 for q in re.findall(r'"((?:[^"]|"")*)"', text)):
            yield f"{name}: text constant longer than 255 characters in {text[:60]}"
    for dv in re.findall(r"<dataValidation .*?(?:/>|</dataValidation>)", xml, re.S):
        for key, limit in LIMITS.items():
            if len(attr(dv, key) or "") > limit:
                yield f"{name}: validation {key} longer than {limit} characters"
        if any(len(html.unescape(f)) > 255 for f in re.findall(r"<formula\d>([^<]*)<", dv)):
            yield f"{name}: validation formula longer than 255 characters"
    merged = [_box(attr(m, "ref")) for m in re.findall(r"<mergeCell ([^>]*)/>", xml)]
    for i, a in enumerate(merged):
        if any(a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3] for b in merged[:i]):
            yield f"{name}: merged cells overlap"


def _box(ref):
    out = []
    for cell in (ref.split(":") * 2)[:2]:
        letters, row = re.fullmatch(r"\$?([A-Z]+)\$?(\d+)", cell).groups()
        col = 0
        for ch in letters:
            col = col * 26 + ord(ch) - 64
        out += [col, int(row)]
    return out


def _relations(z, names):
    for name in names:
        if not name.endswith(".rels"):
            continue
        folder = posixpath.dirname(posixpath.dirname(name))
        for rel in re.findall(r"<Relationship ([^>]*)/>", z.read(name).decode()):
            if attr(rel, "TargetMode") == "External":
                yield f"{name}: link to another file"
                continue
            target = attr(rel, "Target")
            path = target.lstrip("/") if target.startswith("/") else posixpath.normpath(posixpath.join(folder, target))
            if path not in names:
                yield f"{name}: {path} is missing"


def problems(path):
    """List of broken rules; empty means that no known reason for a damage report is present."""
    out = []
    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())
        def text(n):
            return z.read(n).decode("utf-8")
        out += _names(text("xl/workbook.xml"))
        tables = {n: text(n) for n in names if re.fullmatch(r"xl/tables/table\d+\.xml", n)}
        out += _tables(tables)
        out += _name_clash(text("xl/workbook.xml"), tables)
        out += _headers(z, names, tables)
        for n in sorted(names):
            if re.fullmatch(r"xl/charts/chart\d+\.xml", n):
                out += _charts(n, text(n))
            elif re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n):
                out += _sheet(n, text(n))
        out += _relations(z, names)
    return out


if __name__ == "__main__":
    broken = {p: found for p in sys.argv[1:] if (found := problems(p))}
    for p, found in broken.items():
        print(p, *found, sep="\n  ")
    print(f"{len(sys.argv) - 1} files checked, {len(broken)} with problems")
    sys.exit(1 if broken else 0)
