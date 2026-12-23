"""Reference implementation of IMPORT_ENGINE_SPEC.md, V6 (test oracle only).

Written from the specification alone, without looking at the shipped engine.
Clarity over speed, standard library only, money never in floating point.

Public API: run(data: bytes, options: dict | None = None) -> dict

Where the specification leaves a choice open, the reading taken is marked "SPEC:".
"""

import datetime
import json
import math
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from decimal import Decimal
from fractions import Fraction

# White space as in ECMAScript (\s and String.trim); str.strip() differs slightly.
WS = (
    "\t\n\v\f\r \u00a0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007"
    "\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000\ufeff"
)
WS_RUN = re.compile(f"[{re.escape(WS)}]+")

DELIMITERS = [";", "\t", ",", "|"]  # order decides ties
MAX_RECORD_LINES = 50
SCAN_RECORDS = 30
DEFAULT_MAX_ROWS = 1048571
DEFAULT_MAX_SUM = 10**15 - 1  # SPEC: 15 digits, exact in Excel
DEFAULT_MAX_RATE = 0.30
RAW_LIMIT = 500
MAX_CENTS = 10**12 * 100  # SPEC: the limit of 1e12 units is inclusive

ISO_CODES = frozenset(
    ["EUR", "USD", "GBP", "CHF", "CAD", "AUD", "NZD", "SEK", "NOK", "DKK", "ISK", "PLN", "CZK", "HUF", "RON", "BGN", "TRY", "RSD", "UAH", "RUB", "ILS", "AED", "SAR", "EGP", "ZAR", "JPY", "CNY", "HKD", "SGD", "KRW", "INR", "THB", "IDR", "MYR", "PHP", "TWD", "VND", "BRL", "MXN", "ARS", "CLP", "COP"])
SYMBOLS = {
    "€": "EUR", "£": "GBP", "US$": "USD", "CA$": "CAD", "C$": "CAD", "AU$": "AUD",
    "A$": "AUD", "NZ$": "NZD", "HK$": "HKD", "S$": "SGD", "R$": "BRL", "₺": "TRY",
    "₹": "INR", "₽": "RUB", "₩": "KRW", "₪": "ILS", "zł": "PLN", "Kč": "CZK",
    "Ft": "HUF", "Fr.": "CHF", "SFr.": "CHF",
}
AMBIGUOUS = {
    "$": frozenset({"USD", "CAD", "AUD", "NZD", "HKD", "SGD", "MXN"}),
    "¥": frozenset({"JPY", "CNY"}),
    "kr": frozenset({"SEK", "NOK", "DKK", "ISK"}),
}

SYNONYMS = {  # the order of the fields and of the names both matter
    "date": "buchungstag buchungsdatum datum date bookingdate transactiondate "
            "postingdate valutadatum wertstellung valuta",
    "valueDate": "valutadatum wertstellung wertstellungsdatum valuta valuedate",
    "amount": "betrag umsatz amount value brutto gross",
    "debit": "soll lastschrift debit ausgang paidout",
    "credit": "haben gutschrift credit eingang paidin",
    "sign": "sollhaben sollhabenkennzeichen sollhabenkz sh debitcredit creditdebit "
            "drcr crdr",
    "text": "beguenstigterzahlungspflichtiger begünstigterzahlungspflichtiger "
            "namezahlungsbeteiligter auftraggeberempfänger zahlungsempfängerin "
            "zahlungsempfänger empfänger auftraggeber name payee counterparty "
            "partnername description beschreibung text buchungstext",
    "payer": "zahlungspflichtiger zahlungspflichtigerin payer",
    "purpose": "verwendungszweck purpose reference memo details referenz",
    "currency": "währung waehrung currency",
    "id": "transaktionsid transaktionsnummer umsatzid transactionid transactionno "
          "fitid uniqueid",
    "e2e": "endtoendreferenz endtoendid endtoendref kundenreferenzendtoend",
    "ref": "bankreferenz bankreference umsatzreferenz buchungsreferenz "
           "referenznummer",
    "account": "auftragskonto eigeneskonto ibanauftragskonto account accountname",
    "iban": "kontonummeriban ibanzahlungsbeteiligter gegenkonto counterpartyiban "
            "iban kontonummer",
}
SYNONYMS = {name: words.split() for name, words in SYNONYMS.items()}
MONEY_FIELDS = ("amount", "debit", "credit")
NEEDED_FIELDS = ("date", "amount", "debit", "credit", "sign")
HEADER_CURRENCIES = {"€": "EUR", **{code.lower(): code for code in ISO_CODES}}

MARKERS = {**dict.fromkeys(["S", "SOLL", "D", "DR", "DEBIT", "-"], -1),
           **dict.fromkeys(["H", "HABEN", "C", "CR", "CREDIT", "+"], 1)}

MISSING_IDS = frozenset({"", "NOTPROVIDED", "NONREF", "NICHT ANGEGEBEN"})
REVERSAL_WORDS = ("STORNO", "RÜCKBUCHUNG", "RUECKBUCHUNG", "RÜCKLASTSCHRIFT",
                  "RUECKLASTSCHRIFT", "REVERSAL", "CHARGEBACK")
FORMULA_STARTS = ("=", "+", "-", "@", "\t", "\r")


class ImportFailure(Exception):
    """The file as a whole is refused; args[0] is the error code."""


def trim(value: str) -> str:
    return value.strip(WS)


CONTROL = re.compile("[\x00-\x08\x0e-\x1f\ufffe\uffff]")  # not permitted in Excel files


def clean(value: str) -> str:
    return WS_RUN.sub(" ", trim(CONTROL.sub("", trim(value)))[:32000])


def round_half_up(value: Fraction) -> int:
    """Round a non-negative fraction."""
    return math.floor(value + Fraction(1, 2))


# ------------------------------------------------------------ 2 decoding

def decode(data: bytes) -> tuple[str, str, bool]:
    """(text, encoding, unsure); refuses files with undecodable or missing bytes."""
    unsure = False
    if data.startswith(b"\xef\xbb\xbf"):
        name, body = "utf-8", data[3:]
    elif data.startswith(b"\xff\xfe"):
        name, body = "utf-16le", data[2:]
    elif data.startswith(b"\xfe\xff"):
        name, body = "utf-16be", data[2:]
    elif b"\0" in data:
        sides = {position % 2 for position, byte in enumerate(data) if byte == 0}
        if len(sides) == 2 or Fraction(data.count(0), len(data)) < Fraction(15, 100):
            raise ImportFailure("encoding_invalid")
        name, body = ("utf-16le" if sides == {1} else "utf-16be"), data
    else:
        name, body = "utf-8", data
        try:
            data.decode("utf-8")
        except UnicodeDecodeError:
            name = "windows-1252"
            unsure = re.search(rb"\xc3[\x80-\xbf]|\xe2[\x80-\xbf]{2}|[\x81\x8d\x8f\x90\x9d]", data) is not None
    try:
        text = decode_windows_1252(body) if name == "windows-1252" else body.decode(name)
    except UnicodeDecodeError:
        raise ImportFailure("encoding_invalid") from None
    if "\0" in text:
        raise ImportFailure("encoding_invalid")
    if re.search(r"\r(?!\n)", text):  # any lone CR: one line end for the whole file
        text = text.replace("\r\n", "\n").replace("\r", "\n")
    return text, name, unsure


def decode_windows_1252(data: bytes) -> str:
    # The five unassigned bytes map to the C1 controls, as in the WHATWG table.
    table = [bytes([b]).decode("cp1252", "ignore") or chr(b) for b in range(256)]
    return "".join(table[b] for b in data)


# ---------------------------------------------------- 3 format detection

def detect_format(text: str) -> str:
    start = text.lstrip(WS)
    if start.startswith("<") and ("BkToCstmrStmt" in text
                                  or "BkToCstmrAcctRpt" in text):
        return "camt"
    if re.match(r"<|OFXHEADER", start, re.IGNORECASE) and re.search(f"<OFX[>{re.escape(WS)}]", text, re.IGNORECASE):
        return "ofx"
    if re.search(r"(^|\n):20:", text) and re.search(r"(^|\n):6[01]", text):
        return "mt940"
    return "csv"


# --------------------------------------------------------- 4 CSV reading

@dataclass
class Record:
    first_line: int  # 1-based physical line
    line_count: int
    cells: list[str]
    raw: str  # first physical line without its line end
    fault: str = ""  # "", "quote" or "multiline"

    @property
    def is_empty(self) -> bool:
        return all(trim(cell) == "" for cell in self.cells)


def split_lines(text: str) -> list[tuple[str, str]]:
    """Physical lines as (content, line end); a final line end starts no new line."""
    parts = re.split(r"(\r\n|\n)", text)
    lines = list(zip(parts[0::2], parts[1::2] + [""], strict=False))
    if lines[-1] == ("", ""):
        lines.pop()
    return lines


def read_cells(lines: list[tuple[str, str]], start: int,
               delimiter: str) -> tuple[list[str], int] | None:
    """Cells of the record starting at line index `start` and the index of its
    last line, or None for a quote fault."""
    cells: list[str] = []
    current = start
    line = lines[current][0]
    pos = 0
    while True:
        if line[pos:pos + 1] != '"':
            end = line.find(delimiter, pos)
            if end < 0:
                cells.append(line[pos:])
                return cells, current
            cells.append(line[pos:end])
            pos = end + 1
            continue

        pos += 1
        parts: list[str] = []
        while True:  # up to the closing quote
            quote = line.find('"', pos)
            if quote < 0:
                parts.append(line[pos:] + lines[current][1])
                current += 1
                if current == len(lines) or current - start >= MAX_RECORD_LINES:
                    return None
                line, pos = lines[current][0], 0
            elif line[quote + 1:quote + 2] == '"':
                parts.append(line[pos:quote + 1])
                pos = quote + 2
            else:
                parts.append(line[pos:quote])
                pos = quote + 1
                break
        cells.append("".join(parts))
        if pos == len(line):
            return cells, current
        if line[pos] != delimiter:
            return None
        pos += 1


DATE_FORM = r"(?:[0-9]{1,4}([.\-/])[0-9]{1,2}\1[0-9]{1,4}|[0-9]{8}(?![0-9]))"


def looks_like_record(line: str, delimiter: str) -> bool:
    # SPEC: all leading quotes are removed; "blank" is any white space character.
    candidate = trim(line).lstrip('"')
    follow = f'[T{re.escape(delimiter)}"{re.escape(WS)}]'
    return re.match(DATE_FORM + follow, candidate) is not None


def read_records(lines: list[tuple[str, str]], delimiter: str):
    """Yield every record of the file."""
    start = 0
    while start < len(lines):
        raw = lines[start][0]
        result = read_cells(lines, start, delimiter)
        if result is None:
            fault = "quote"
        elif any(looks_like_record(lines[i][0], delimiter)
                 for i in range(start + 1, result[1] + 1)):
            fault = "multiline"
        else:
            cells, last = result
            yield Record(start + 1, last - start + 1, cells, raw)
            start = last + 1
            continue
        yield Record(start + 1, 1, raw.split(delimiter), raw, fault)
        start += 1


def detect_delimiter(lines: list[tuple[str, str]]) -> str:
    best, best_key = ";", (0, 0)
    for delimiter in DELIMITERS:
        # SPEC: faulty records take part with their raw split.
        counts: Counter[int] = Counter()
        taken = 0
        for record in read_records(lines, delimiter):
            if record.is_empty:
                continue
            taken += 1
            if len(record.cells) > 1:
                counts[len(record.cells)] += 1
            if taken == SCAN_RECORDS:
                break
        key = max(((score, cells) for cells, score in counts.items()),
                  default=(0, 0))
        if key > best_key:
            best, best_key = delimiter, key
    return best


# -------------------------------------------------- 5 header and columns

def normalise_header(name: str) -> str:
    return re.sub(r"[^a-z0-9äöüß€]", "", name.lower())


def header_currency(name: str, synonyms: list[str]) -> str:
    """Currency of a header such as "betragineur", else ""."""
    for synonym in synonyms:
        if name.startswith(synonym):
            rest = name[len(synonym):]
            for unit in (rest, rest[2:] if rest.startswith("in") else ""):
                if unit in HEADER_CURRENCIES:
                    return HEADER_CURRENCIES[unit]
    return ""


def map_header(cells: list[str]) -> dict[str, int]:
    names = [normalise_header(cell) for cell in cells]
    used: set[int] = set()
    mapping: dict[str, int] = {}
    for name, synonyms in SYNONYMS.items():
        for synonym in synonyms:
            free = [i for i in range(len(names)) if i not in used]
            hits = [i for i in free if names[i] == synonym]
            if not hits and name in MONEY_FIELDS:
                hits = [i for i in free if header_currency(names[i], [synonym])]
            if hits:
                mapping[name] = hits[0]
                used.add(hits[0])
                break
    return mapping


def is_usable(mapping: dict[str, int]) -> bool:
    return "date" in mapping and any(f in mapping for f in MONEY_FIELDS)


def find_header(records: list[Record], options: dict) -> tuple[int, dict[str, int]]:
    """Header index (-1 = none) and column mapping."""
    given = options.get("mapping")
    index = options.get("headerRow")
    if index is None:
        # SPEC: the search also runs when a mapping is given, so that a header
        # record is not read as a transaction.
        index = -1
        candidates = [i for i, r in enumerate(records)
                      if not r.is_empty and not r.fault][:SCAN_RECORDS]
        for i in candidates:
            if is_usable(map_header(records[i].cells)):
                index = i
                break
    if index >= len(records):
        raise ImportFailure("no_header")
    if given is not None:
        # SPEC: a given mapping replaces the derived one completely.
        mapping = {f: c for f, c in given.items()
                   if f in SYNONYMS and type(c) is int and c >= 0}
    elif index >= 0:
        mapping = map_header(records[index].cells)
    else:
        mapping = {}
    if not is_usable(mapping):
        raise ImportFailure("no_header")
    return max(index, -1), mapping


def find_unnamed_sign(header: Record, rows: list[Record],
                      mapping: dict[str, int]) -> int | None:
    if "sign" in mapping or "amount" not in mapping:
        return None
    index = mapping["amount"] + 1
    if index >= len(header.cells) or trim(header.cells[index]) != "":
        return None
    values = {trim(r.cells[index]).upper() for r in rows
              if not r.fault and index < len(r.cells)} - {""}
    return index if values and values <= {"S", "H"} else None


# --------------------------------------------------------------- 6 dates

SHORT_DATE = re.compile(r"([0-9]{1,2})([.\-/])([0-9]{1,2})\2([0-9]{4}|[0-9]{2})")
YEAR_FIRST = re.compile(r"([0-9]{4})([.\-/])([0-9]{1,2})\2([0-9]{1,2})")
COMPACT_DATE = re.compile(r"([0-9]{4})([0-9]{2})([0-9]{2})")


def cut_date(cell: str) -> str:
    """The date without a time; "" when something else than a time follows."""
    day, *rest = re.split("[ T]", trim(cell), maxsplit=1)
    if not rest or re.match(f"[{re.escape(WS)}]*[0-9]{{1,2}}[:.][0-9]{{2}}", rest[0]):
        return day
    return day if COMPACT_DATE.fullmatch(day) and re.fullmatch(r"([0-9]{4}|[0-9]{6})([^0-9].*)?", rest[0], re.DOTALL) else ""


def readings(m: re.Match) -> set[str]:
    """Orders in which the value is a real date."""
    first, second, last = int(m[1]), int(m[3]), int(m[4])
    year = last if len(m[4]) == 4 else 2000 + last
    # SPEC: only day and month (and leap years) decide, not the range of years
    found = {order for order, day, month in (("DMY", first, second), ("MDY", second, first)) if iso_date(2000 + year % 100, month, day)}
    if len(m[1]) == len(m[4]) == 2 and 15 <= first <= 40 and iso_date(2000 + first, second, last):
        found.add("YMD")
    return found


def detect_date_order(cells: list[str]) -> tuple[str, bool, bool, list[str]]:
    """(order, ambiguous, mixed, choices)"""
    values = [(m, readings(m)) for m in map(SHORT_DATE.fullmatch, map(cut_date, cells)) if m]
    values = [(m, orders) for m, orders in values if orders]
    points = [orders for m, orders in values if m[2] == "."]
    bars = [(m, orders) for m, orders in values if m[2] != "."]
    if not values:
        return "YMD", False, False, []
    if bars and all("YMD" in orders for _, orders in bars):
        def steady(part: int) -> bool:
            numbers = [int(m[part]) for m, _ in bars]
            return max(numbers) - min(numbers) <= 2
        low = {part: min(int(m[part]) for m, _ in bars) for part in (1, 4)}
        high = {part: max(int(m[part]) for m, _ in bars) for part in (1, 4)}
        match steady(1) and (steady(4) or high[1] >= low[4]), steady(4):
            case True, False:
                return ("DMY", True, True, ["DMY", "YMD"]) if points else ("YMD", False, False, [])
            case False, True if high[4] >= low[1] and not (low[4] >= 28 and low[4] > high[1]):
                pass
            case _:
                return "DMY", True, bool(points), ["DMY", "YMD"]

    def proven(group: list[set[str]]) -> set[str]:
        return {next(iter(o)) for o in (orders & {"DMY", "MDY"} for orders in group) if len(o) == 1}

    by_points, by_bars = proven(points), proven([orders for _, orders in bars])
    both = by_points | by_bars
    if len(both) == 2 or (both == {"MDY"} and points and not by_points):
        return "DMY", True, True, ["DMY", "MDY"]
    order = "MDY" if both == {"MDY"} else "DMY"
    if bars and not by_bars:
        return order, True, False, ["DMY", "MDY"]
    return order, False, False, []


def iso_date(year: int, month: int, day: int) -> str | None:
    if not 1990 <= year <= 2100:
        return None
    try:
        return datetime.date(year, month, day).isoformat()
    except ValueError:
        return None


def parse_date(cell: str, order: str) -> str | None:
    value = cut_date(cell)
    if m := COMPACT_DATE.fullmatch(value):
        return iso_date(int(m[1]), int(m[2]), int(m[3]))
    if m := YEAR_FIRST.fullmatch(value):
        return iso_date(int(m[1]), int(m[3]), int(m[4]))
    m = SHORT_DATE.fullmatch(value)
    if m is None or order not in ("DMY", "MDY", "YMD"):
        return None
    if order == "YMD":
        return iso_date(2000 + int(m[1]), int(m[3]), int(m[4])) if len(m[1]) == len(m[4]) == 2 else None
    first, second, year = int(m[1]), int(m[3]), int(m[4])
    if len(m[4]) == 2:
        year += 2000
    day, month = (first, second) if order == "DMY" else (second, first)
    return iso_date(year, month, day)


# ------------------------------------------------------------- 7 amounts

_literals = sorted([*SYMBOLS, *AMBIGUOUS], key=len, reverse=True)
TOKEN = re.compile(
    "(?P<iso>(?i:EURO|" + "|".join(sorted(ISO_CODES)) + "))"
    "|(?P<symbol>" + "|".join(map(re.escape, _literals)) + ")"
    r"|(?P<sign>[+\-−])|(?P<paren>[()])|(?P<sh>[SH])", re.IGNORECASE)
_SYMBOL_BY_CASE = {name.casefold(): name for name in _literals}


def currency_name(token: str, symbol_map: dict[str, str]) -> str | None:
    """ISO code, or an undecided ambiguous symbol, or None when unknown."""
    if token.isascii() and token.upper() in ISO_CODES:
        return token.upper()
    if token.upper() == "EURO":
        return "EUR"
    symbol = _SYMBOL_BY_CASE.get(token.casefold(), "")  # symbols are read in any case
    if symbol in AMBIGUOUS:
        chosen = symbol_map.get(symbol, symbol)
        return chosen if chosen in ISO_CODES else symbol
    return SYMBOLS.get(symbol)


def tokenise(affix: str) -> list[tuple[str, str]] | None:
    """(kind, token) list, or None when anything else is present."""
    tokens = []
    pos = 0
    while pos < len(affix):
        if affix[pos] in WS:
            pos += 1
            continue
        m = TOKEN.match(affix, pos)
        if m is None:
            return None
        # SPEC: two words need a blank between them: "EURS" is not EUR + S.
        if m[0][-1].isalpha() and affix[m.end():m.end() + 1].isalpha():
            return None
        tokens.append((m.lastgroup, m[0]))
        pos = m.end()
    return tokens


def split_amount(cell: str) -> tuple[str, str, str] | None:
    """(prefix, number, suffix), or None when the cell holds no number."""
    value = re.sub(f"(?<=[0-9])['{re.escape(WS)}]+(?=[0-9]{{3}}(?![0-9]))", "", trim(cell))
    m = re.search(r"[0-9](?:.*[0-9])?", value, re.DOTALL)
    if m is None or not re.fullmatch(r"[0-9.,]+", m[0]):
        return None
    prefix, number, suffix = value[:m.start()], m[0], value[m.end():]
    # ",5": the character before the first digit belongs to the number, unless it
    # is the end of a readable token.  SPEC: "Fr.5" is 5 francs.
    if prefix.endswith((".", ",")) and tokenise(prefix) is None:
        prefix, number = prefix[:-1], prefix[-1] + number
    return prefix, number, suffix


def parse_number(number: str, decimal: str) -> int | None:
    """Minor units of an unsigned number."""
    point = re.escape(decimal)
    group = re.escape("." if decimal == "," else ",")
    m = re.fullmatch(rf"([0-9]+|[0-9]{{1,3}}(?:{group}[0-9]{{3}})+)?"
                     rf"(?:{point}([0-9]{{1,2}}))?", number)
    if m is None or (m[1] is None and m[2] is None):
        return None
    units = int(re.sub(r"[.,]", "", m[1] or "0"))
    cents = units * 100 + int((m[2] or "0").ljust(2, "0"))
    return cents if cents <= MAX_CENTS else None


@dataclass
class Money:
    """A readable amount cell."""
    magnitude: int
    sign: int = 0  # explicit sign or parentheses: +1, -1, 0 = none
    marker: int = 0  # suffix S (-1) or H (+1), 0 = none
    names: tuple[str, ...] = ()  # currencies and undecided symbols
    conflict: bool = False  # names two different currencies

    def contradicts(self, direction: int) -> bool:
        return self.magnitude != 0 and -direction in (self.sign, self.marker)


def parse_money(cell: str, decimal: str, symbol_map: dict[str, str]) -> Money | None:
    parts = split_amount(cell)
    if parts is None:
        return None
    before, after = tokenise(parts[0]), tokenise(parts[2])
    magnitude = parse_number(parts[1], decimal)
    if before is None or after is None or magnitude is None:
        return None

    def pick(tokens, kind):
        return [token for k, token in tokens if k == kind]

    signs = [1 if s == "+" else -1 for s in pick(before + after, "sign")]
    parens = (pick(before, "paren"), pick(after, "paren"))
    if parens == (["("], [")"]):
        signs.append(-1)
    elif parens != ([], []):
        return None
    markers = pick(after, "sh")
    if len(signs) > 1 or len(markers) > 1 or pick(before, "sh"):
        return None

    names = [currency_name(token, symbol_map) for kind, token in before + after
             if kind in ("iso", "symbol")]
    if len(names) > 2:
        return None
    distinct = tuple(dict.fromkeys(names))
    same_kind = len({name in AMBIGUOUS for name in distinct}) == 1
    return Money(magnitude, signs[0] if signs else 0,
                 MARKERS[markers[0]] if markers else 0, distinct,
                 conflict=len(distinct) == 2 and same_kind)


def detect_decimal(cells: list[str]) -> tuple[str, bool]:
    """(decimal character, mixed evidence)"""
    numbers = [parts[1] for parts in map(split_amount, cells) if parts]
    comma = sum(bool(re.search(r",[0-9]{1,2}$", n)) for n in numbers)
    point = sum(bool(re.search(r"\.[0-9]{1,2}$", n)) for n in numbers)
    if comma or point:
        return ("." if point > comma else ","), bool(comma and point)
    if any(re.search(r"\.[0-9]{3}", n) for n in numbers):
        return ",", False
    if any(re.search(r",[0-9]{3}", n) for n in numbers):
        return ".", False
    return ",", False


def resolve_currency(column: str, names: tuple[str, ...], header: str, base: str,
                     symbol_map: dict[str, str]) -> tuple[str, str, bool]:
    """(currency, error code, assumed)"""
    # "5 $ USD": inside one cell the code settles its own symbol
    sure = [n for n in names if n not in AMBIGUOUS]
    named = [n for n in names if n not in AMBIGUOUS or not any(c in AMBIGUOUS[n] for c in sure)]
    unknown = False
    if trim(column):
        name = currency_name(trim(column), symbol_map)
        if name is None:
            unknown = True
        else:
            named.append(name)
    symbols = {name for name in named if name in AMBIGUOUS}
    codes = set(named) - symbols
    if header:
        codes.add(header)
    if len(codes) > 1 or len(symbols) > 1:
        return "", "currency_conflict", False
    if unknown:
        return "", "currency_unknown", False
    if symbols and (not codes or not codes <= AMBIGUOUS[symbols.pop()]):
        return "", "currency_ambiguous", False
    if codes:
        return codes.pop(), "", False
    return base, "", True


# ---------------------------------------------------- 8 sign conventions

@dataclass
class Amount:
    """Signed minor units, or an error code."""
    cents: int | None = None
    code: str = ""
    names: tuple[str, ...] = ()
    side: str = "amount"  # column that supplied the amount


def signed_amount(money: Money | None, invert: bool) -> Amount:
    if money is None:
        return Amount(code="amount_invalid")
    if money.conflict:
        return Amount(code="currency_conflict")
    direction = money.sign or money.marker or 1
    if money.contradicts(direction):
        return Amount(code="sign_conflict", names=money.names)
    cents = direction * money.magnitude
    return Amount(-cents if invert else cents, names=money.names)


def marked_amount(money: Money | None, marker: str) -> Amount:
    if money is None:
        return Amount(code="amount_invalid")
    if money.conflict:
        return Amount(code="currency_conflict")
    direction = MARKERS.get(trim(marker).upper())
    if direction is None:
        return Amount(code="sign_invalid", names=money.names)
    if money.contradicts(direction):
        return Amount(code="sign_conflict", names=money.names)
    return Amount(direction * money.magnitude, names=money.names)


def two_column_amount(cells: dict[str, str], decimal: str,
                      symbol_map: dict[str, str]) -> Amount:
    """`cells` maps "debit" and "credit" to their texts."""
    filled = {side: parse_money(cell, decimal, symbol_map)
              for side, cell in cells.items() if trim(cell)}
    if not filled or None in filled.values():
        return Amount(code="amount_invalid")
    non_zero = {side: m for side, m in filled.items() if m.magnitude}
    if len(non_zero) == 2:
        return Amount(code="amount_invalid")
    side, money = next(iter((non_zero or filled).items()))
    if money.conflict:
        return Amount(code="currency_conflict", side=side)
    direction = -1 if side == "debit" else 1
    if money.contradicts(direction):
        return Amount(code="sign_conflict", names=money.names, side=side)
    return Amount(direction * money.magnitude, names=money.names, side=side)


# ----------------------------------------- 9 to 12 rows, format-independent

@dataclass
class Movement:
    """One transaction as read from the file, before any judgement."""
    line: int
    fault: str = ""  # csv_* code
    raw: str = ""
    date: str | None = None
    raw_date: str = ""
    value_date: str = ""
    amount: Amount = field(default_factory=Amount)
    raw_amount: str = ""
    currency: str = ""  # currency column or attribute
    header_currency: str = ""
    text: str = ""
    payer: str = ""
    purpose: str = ""
    id: str = ""
    e2e: str = ""
    ref: str = ""
    account: str = ""
    iban: str = ""
    batch: int = 0
    reversal: bool = False


def len16(text: str) -> int:
    """Length in UTF-16 units, as JavaScript counts."""
    return len(text.encode("utf-16-le", "surrogatepass")) // 2


def id_key(value: object) -> str:
    key = trim(str(value or "")).upper()
    return "" if key in MISSING_IDS else key


def unmarked(value: object) -> str:
    """SPEC: the mark "\u00b7 " that protects a formula character is not part of the bank text."""
    text = str(value or "")
    return text[2:] if text[:2] == "\u00b7 " and text[2:3] in tuple("=+-@\t\r") else text


class DuplicateMemory:
    """Section 10.  All lookups are dictionary lookups."""

    def __init__(self, known: list[dict]):
        self.ids: dict[tuple, tuple] = {}  # account, id -> date, cents, origin
        self.seen: dict[tuple, dict] = {}  # fingerprint -> origin, this file
        self.used = [False] * len(known)
        self.by_ref: dict[tuple, list[int]] = defaultdict(list)
        self.by_print: dict[tuple, list[int]] = defaultdict(list)
        self.by_day: dict[tuple, list[tuple[dict, int]]] = defaultdict(list)
        for index, entry in enumerate(known):
            keys = self.keys(entry)
            origin = {"known": index}
            if keys["id"]:
                self.ids.setdefault((keys["account"], keys["id"]),
                                    (keys["date"], keys["cents"], origin))
            if keys["ref"]:
                self.by_ref[self.ref_key(keys)].append(index)
            self.by_print[self.fingerprint(keys)].append(index)
            self.by_day[keys["date"], keys["cents"]].append((keys, index))
        for queues in (self.by_ref, self.by_print):
            for queue in queues.values():
                queue.reverse()  # the first entry is popped first

    @staticmethod
    def keys(entry: dict) -> dict:
        return {"account": str(entry.get("account") or "").upper(),
                "date": entry.get("date"), "cents": entry.get("cents"),
                "text": unmarked(entry.get("text")).upper(),
                "purpose": unmarked(entry.get("purpose")).upper(),
                "id": id_key(entry.get("id")), "ref": id_key(entry.get("ref")),
                # SPEC: a missing-marker in e2e counts as no e2e.
                "e2e": id_key(entry.get("e2e"))}

    @staticmethod
    def fingerprint(k: dict) -> tuple:
        return (k["account"], k["date"], k["cents"], k["text"], k["purpose"], k["e2e"])

    def similar(self, k: dict) -> tuple[str, dict | None]:
        """Rule 5: the same payment as in another export is a question, never a decision."""
        for other, index in self.by_day.get((k["date"], k["cents"]), []):
            both_named = k["account"] and other["account"]
            if both_named and k["account"] != other["account"]:
                continue
            if k["id"] and other["id"]:
                if k["id"] == other["id"]:
                    return "dup_possible", {"known": index}
                continue
            short, long = sorted((k["text"], other["text"]), key=len16)
            if short == long or (len16(short) >= 6 and long.startswith(short)):
                return "dup_possible", {"known": index}
        return "", None

    @staticmethod
    def ref_key(k: dict) -> tuple:
        return (k["account"], k["ref"], k["date"], k["cents"])

    def take_unused(self, queue: list[int] | None) -> dict | None:
        while queue:
            index = queue.pop()
            if not self.used[index]:
                self.used[index] = True
                return {"known": index}
        return None

    def judge(self, row: dict) -> tuple[str, dict | None]:
        """(code, dupOf); code "" when nothing was found."""
        k = self.keys(row)
        if k["id"]:
            first = self.ids.get((k["account"], k["id"]))
            if first is None:
                return self.similar(k)
            same = first[:2] == (k["date"], k["cents"])
            # SPEC: a conflict also names its counterpart in dupOf.
            return ("dup_id" if same else "id_conflict"), first[2]
        if k["ref"] and (hit := self.take_unused(self.by_ref.get(self.ref_key(k)))):
            return "dup_ref", hit
        fingerprint = self.fingerprint(k)
        if hit := self.take_unused(self.by_print.get(fingerprint)):
            return "dup_repeat", hit
        if fingerprint in self.seen:
            return "dup_possible", self.seen[fingerprint]
        return self.similar(k)

    def remember(self, row: dict) -> None:
        k = self.keys(row)
        origin = {"line": row["line"]}
        if k["id"]:
            self.ids.setdefault((k["account"], k["id"]),
                                (k["date"], k["cents"], origin))
        self.seen.setdefault(self.fingerprint(k), origin)


def is_number(value: object) -> bool:
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and (isinstance(value, int) or math.isfinite(value)))


@dataclass
class Settings:
    base: str
    symbol_map: dict[str, str]
    rates: dict[str, Fraction]
    rules: list[dict]
    max_rate: float
    max_rows: int
    max_sum: int
    account: str

    @classmethod
    def read(cls, options: dict) -> "Settings":
        # Invalid option values count as not given.
        symbol_map = {symbol: str(code).strip().upper()
                      for symbol, code in (options.get("symbolMap") or {}).items()
                      if symbol in AMBIGUOUS
                      and str(code).strip().upper() in ISO_CODES}
        rates = {}
        for code, text in (options.get("rates") or {}).items():
            if (isinstance(text, str)
                    and re.fullmatch(r"[0-9]+(\.[0-9]{1,8})?", text)
                    and Fraction(text) > 0):
                rates[code.upper()] = Fraction(text)
        max_rate = options.get("maxRate")
        if not is_number(max_rate) or not 0 <= max_rate <= 1:
            max_rate = DEFAULT_MAX_RATE
        max_rows = options.get("maxRows")
        if type(max_rows) is not int or max_rows < 0:
            max_rows = DEFAULT_MAX_ROWS
        max_sum = options.get("maxSum")
        if type(max_sum) is not int or max_sum < 0:
            max_sum = DEFAULT_MAX_SUM
        return cls(trim(str(options.get("baseCurrency") or "")).upper() or "EUR",
                   symbol_map, rates, options.get("rules") or [], max_rate,
                   max_rows, max_sum, clean(str(options.get("account") or "")))


def protect(raw: str) -> tuple[str, int]:
    """Cleaned text and injection flag."""
    if raw.startswith(FORMULA_STARTS) or clean(raw).startswith(FORMULA_STARTS):
        return "· " + clean(raw), 1
    return clean(raw), 0


def match_rule(rules: list[dict], haystack: str, cents: int) -> tuple[int, dict]:
    """1-based number and rule, or (0, {})."""
    for number, rule in enumerate(rules, 1):
        keyword = trim(str(rule.get("kw") or "")).upper()
        # SPEC: no scope means "both"; an unknown scope never matches.
        scope = rule.get("scope") or "both"
        fits = (scope == "both" or (scope == "in" and cents > 0)
                or (scope == "out" and cents < 0))
        if keyword and fits and keyword in haystack:
            return number, rule
    return 0, {}


class RowBuilder:
    """Turns movements into result rows, in file order."""

    def __init__(self, settings: Settings, known: list[dict],
                 date_ambiguous: bool = False):
        self.settings = settings
        self.date_ambiguous = date_ambiguous
        self.memory = DuplicateMemory(known)
        self.unpaired: dict[tuple[int, str], list[dict]] = defaultdict(list)
        self.accepted = 0
        self.volume = {True: 0, False: 0}  # turnover of duplicates / of all other rows
        self.assumed = 0
        self.rows: list[dict] = []

    def add(self, m: Movement) -> None:
        row = {"line": m.line, "date": m.date, "valueDate": m.value_date,
               "cents": m.amount.cents, "cur": "", "orig": None, "text": "",
               "purpose": "", "cat": "", "rate": None, "net": None,
               "status": "error", "dup": 0, "dupOf": None, "inj": 0, "codes": [],
               "pairLine": None, "id": clean(m.id), "e2e": clean(m.e2e),
               "ref": clean(m.ref), "account": "", "iban": clean(m.iban),
               "ruleNo": 0, "batch": m.batch}
        self.rows.append(row)
        if m.fault:
            row["codes"] = [m.fault]
            row["raw"] = m.raw[:RAW_LIMIT]
            return

        row["account"] = clean(m.account) or self.settings.account
        errors = self.judge_values(row, m)
        payer_wins = (row["cents"] or 0) > 0 and trim(m.payer) != ""
        row["text"], text_flag = protect(m.payer if payer_wins else m.text)
        row["purpose"], purpose_flag = protect(m.purpose)
        row["inj"] = text_flag | purpose_flag
        if errors:
            row["codes"] = errors
            return

        dup_code, origin = self.memory.judge(row)
        certain = dup_code in ("dup_id", "dup_ref", "dup_repeat")
        if not certain and self.accepted >= self.settings.max_rows:
            row["codes"] = ["capacity"]
            return
        if self.volume[certain] + abs(row["cents"]) > self.settings.max_sum:
            row["codes"] = ["sum_too_large"]
            return
        self.volume[certain] += abs(row["cents"])
        row["dupOf"] = origin
        row["dup"] = 2 if certain else 1 if dup_code == "dup_possible" else 0

        codes = [dup_code] if dup_code else []
        if row["orig"] is not None:
            codes.append("converted")
        haystack = (row["text"] + " " + row["purpose"]).upper()
        reversal = m.reversal or any(word in haystack for word in REVERSAL_WORDS)
        if reversal:
            codes.append("reversal")
        codes += self.categorise(row, haystack)
        if row["inj"]:
            codes.append("formula_char")
        used = (m.payer if payer_wins else m.text, m.purpose, m.id, m.e2e, m.ref, m.account, m.iban)
        if any(CONTROL.search(value) for value in used):
            codes.append("control_char")
        if self.date_ambiguous:  # SPEC: the file-wide doubt marks every row
            codes.append("date_ambiguous")
        row["codes"] = codes
        row["status"] = "dup" if certain else "review" if codes else "ok"
        if not certain:
            self.accepted += 1
            self.memory.remember(row)
            self.pair(row, reversal)

    def judge_values(self, row: dict, m: Movement) -> list[str]:
        """Errors of date, amount and currency; fills cur, cents, orig, raw*."""
        errors = []
        if m.date is None:
            errors.append("date_invalid")
            row["rawDate"] = m.raw_date
        if row["cents"] is None:
            errors.append(m.amount.code)
            row["rawAmount"] = m.raw_amount
            if m.amount.code == "currency_conflict":
                return errors
        currency, problem, assumed = resolve_currency(
            m.currency, m.amount.names, m.header_currency, self.settings.base,
            self.settings.symbol_map)
        row["cur"] = currency
        self.assumed += assumed
        if currency and currency != self.settings.base:
            rate = self.settings.rates.get(currency)
            if rate is None:
                problem = "currency"
            elif row["cents"] is not None:
                size = round_half_up(abs(row["cents"]) * rate)
                if size > MAX_CENTS:
                    problem = "amount_too_large"
                else:
                    row["orig"] = row["cents"]
                    row["cents"] = -size if row["orig"] < 0 else size
        if row["cents"] == 0:
            errors.append("amount_zero")
        if problem:
            errors.append(problem)
        return errors

    def categorise(self, row: dict, haystack: str) -> list[str]:
        codes = []
        number, rule = match_rule(self.settings.rules, haystack, row["cents"])
        row["ruleNo"] = number
        row["cat"] = trim(str(rule.get("cat") or ""))
        if not row["cat"]:
            codes.append("no_rule")
        if number:
            rate = rule.get("rate")
            if is_number(rate) and 0 <= rate <= self.settings.max_rate:
                millionths = round_half_up(Fraction(Decimal(repr(rate))) * 10**6)
                row["rate"] = millionths / 10**6
                row["net"] = round_half_up(
                    Fraction(abs(row["cents"]) * 10**6, 10**6 + millionths))
            elif rate is not None and rate != "":
                codes.append("rate_invalid")
        return codes

    def pair(self, row: dict, reversal: bool) -> None:
        text = row["text"].upper()
        if not reversal:
            self.unpaired[row["cents"], text].append(row)
        elif partners := self.unpaired.get((-row["cents"], text)):
            partner = partners.pop()
            row["pairLine"], partner["pairLine"] = partner["line"], row["line"]

    def totals(self) -> dict:
        by_status = Counter(row["status"] for row in self.rows)
        good = [r["cents"] for r in self.rows if r["status"] in ("ok", "review")]
        income = sum(c for c in good if c > 0)
        expense = -sum(c for c in good if c < 0)
        return {"read": len(self.rows), "ok": by_status["ok"],
                "review": by_status["review"], "error": by_status["error"],
                "dup": by_status["dup"],
                "possible": sum(r["dup"] == 1 for r in self.rows),
                "income": income, "expense": expense,
                "net": income - expense,  # SPEC: read as the balance of both
                "dupSum": sum(r["cents"] for r in self.rows if r["status"] == "dup")}


def make_result(builder: RowBuilder, format_name: str, convention: str,
                **details) -> dict:
    result = {"format": format_name, "delimiter": "", "dateOrder": "",
              "decimal": "", "decimalMixed": False, "dateAmbiguous": False,
              "dateMixed": False, "dateChoices": [], "encoding": "", "warnings": [],
              "signConvention": convention, "headerRow": -1, "preamble": 0,
              "skippedEmpty": 0, "lines": 0, "lineCheck": True,
              "currencyAssumed": builder.assumed, "pending": 0, "balances": [],
              "rows": builder.rows, "totals": builder.totals()}
    result.update(details)
    return result


# --------------------------------------------------------------- CSV import

def import_csv(text: str, options: dict, settings: Settings) -> dict:
    lines = split_lines(text)
    delimiter = options.get("delimiter")
    if delimiter not in DELIMITERS:
        delimiter = detect_delimiter(lines)
    records = list(read_records(lines, delimiter))
    header_row, mapping = find_header(records, options)
    before = records[:max(header_row, 0)]
    data = [r for r in records[header_row + 1:] if not r.is_empty]
    header = records[header_row] if header_row >= 0 else None

    if header and options.get("mapping") is None:
        index = find_unnamed_sign(header, data, mapping)
        if index is not None:
            mapping["sign"] = index
    if "amount" in mapping:
        convention = "marker" if "sign" in mapping else "signed"
        money_fields = ["amount"]
    else:
        convention = "debit_credit"
        money_fields = ["debit", "credit"]

    currencies = dict.fromkeys(MONEY_FIELDS, "")
    if header:
        for name in money_fields:
            if mapping.get(name, len(header.cells)) < len(header.cells):
                currencies[name] = header_currency(
                    normalise_header(header.cells[mapping[name]]), SYNONYMS[name])

    needed = 1 + max(mapping[f] for f in NEEDED_FIELDS if f in mapping)

    def fault_of(record: Record) -> str:
        if record.fault:
            return "csv_" + record.fault
        extra = record.cells[len(header.cells):] if header else []
        if len(record.cells) < needed or any(trim(cell) for cell in extra):
            return "csv_columns"
        return ""

    def cell(record: Record, name: str) -> str:
        index = mapping.get(name, len(record.cells))
        return record.cells[index] if index < len(record.cells) else ""

    # SPEC: rows with a wrong width give no evidence for date order or decimal.
    faults = [fault_of(record) for record in data]
    sound = [r for r, fault in zip(data, faults, strict=False) if not fault]
    date_order, date_ambiguous, date_mixed, date_choices = options.get("dateOrder"), False, False, []
    if date_order not in ("DMY", "MDY", "YMD"):
        date_order, date_ambiguous, date_mixed, date_choices = detect_date_order(
            [cell(r, "date") for r in sound])
    # SPEC: decimalMixed is reported even when the decimal character is given.
    decimal, decimal_mixed = detect_decimal(
        [cell(r, f) for r in sound for f in money_fields])
    if options.get("decimal") in (",", "."):
        decimal = options["decimal"]

    def read_amount(record: Record) -> tuple[Amount, str]:
        if convention == "debit_credit":
            cells = {side: cell(record, side) for side in ("debit", "credit")}
            return (two_column_amount(cells, decimal, settings.symbol_map),
                    " | ".join(cells.values()))
        raw = cell(record, "amount")
        money = parse_money(raw, decimal, settings.symbol_map)
        if convention == "signed":
            return signed_amount(money, options.get("invert") is True), raw
        marker = cell(record, "sign")
        return marked_amount(money, marker), f"{raw} | {marker}"

    builder = RowBuilder(settings, options.get("known") or [], date_ambiguous)
    for record, fault in zip(data, faults, strict=False):
        if fault:
            builder.add(Movement(record.first_line, fault=fault, raw=record.raw))
            continue
        amount, raw_amount = read_amount(record)
        builder.add(Movement(
            line=record.first_line,
            date=parse_date(cell(record, "date"), date_order),
            raw_date=cell(record, "date"),
            value_date=parse_date(cell(record, "valueDate"), date_order) or "",
            amount=amount, raw_amount=raw_amount,
            header_currency=currencies[amount.side],
            **{name: cell(record, name) for name in (
                "currency", "text", "payer", "purpose", "id", "e2e", "ref",
                "account", "iban")}))

    preamble = [r for r in before if not r.is_empty]
    empty = [r for r in records if r.is_empty and r is not header]
    covered = sum(r.line_count for group in (preamble, empty, data)
                  for r in group) + (header.line_count if header else 0)
    return make_result(
        builder, "csv", convention, delimiter=delimiter, dateOrder=date_order,
        decimal=decimal, decimalMixed=decimal_mixed, dateAmbiguous=date_ambiguous,
        dateMixed=date_mixed, dateChoices=date_choices,
        headerRow=header_row, preamble=len(preamble), skippedEmpty=len(empty),
        lines=len(lines), lineCheck=covered == len(lines))


# ------------------------------------------------------ 13 shared helpers

@dataclass
class Statement:
    """Balance check of one account statement."""
    account: str = ""
    opening: int | None = None
    total: int = 0
    readable: bool = True

    def book(self, cents: int | None) -> None:
        self.total += cents or 0
        self.readable = self.readable and cents is not None

    def close(self, closing: int, settings: Settings) -> dict:
        return {"account": clean(self.account) or settings.account,
                "open": self.opening, "close": closing, "sum": self.total,
                "ok": self.readable and self.opening + self.total == closing}


def plain_amount(text: str, decimal: str) -> int | None:
    """Unsigned amount without grouping, tokens or blanks inside. A third to fifth decimal may only be zero."""
    number = re.sub(rf"({re.escape(decimal)}[0-9]{{2}})0{{1,3}}$", r"\1", trim(text))
    if not re.fullmatch(rf"[0-9]*(?:{re.escape(decimal)}[0-9]*)?", number):
        return None
    return parse_number(number, decimal)


# -------------------------------------------------------------- CAMT.053/052

def local_name(element: ET.Element) -> str:
    return element.tag.rpartition("}")[2]


def nodes(element: ET.Element | None, path: str) -> list[ET.Element]:
    """All descendants reached by a /-separated path of local names."""
    found = [] if element is None else [element]
    for step in path.split("/"):
        found = [child for parent in found for child in parent
                 if local_name(child) == step]
    return found


def node_text(element: ET.Element | None, *paths: str) -> str:
    """Text of the first non-blank node of the given alternatives."""
    for path in paths:
        for node in nodes(element, path):
            if trim(node.text or ""):
                return node.text
    return ""


def first_node(element: ET.Element | None, *paths: str) -> ET.Element | None:
    for path in paths:
        if hits := nodes(element, path):
            return hits[0]
    return None


def camt_direction(element: ET.Element) -> int | None:
    return {"CRDT": 1, "DBIT": -1}.get(trim(node_text(element, "CdtDbtInd")))


def camt_balance(statement: ET.Element, *codes: str) -> int | None:
    """The first opening balance (OPBD before PRCD) or the last closing one."""
    for code in codes:
        for balance in nodes(statement, "Bal")[::-1 if code == "CLBD" else 1]:
            if trim(node_text(balance, "Tp/CdOrPrtry/Cd")) == code:
                size = plain_amount(node_text(balance, "Amt"), ".")
                direction = camt_direction(balance)
                if size is not None and direction is not None:
                    return size * direction
    return None


def camt_unreadable(statement: ET.Element) -> bool:
    """One of the balances that the check needs has no usable amount or direction."""
    return any(trim(node_text(b, "Tp/CdOrPrtry/Cd")) in ("OPBD", "PRCD", "CLBD") and None in (plain_amount(node_text(b, "Amt"), "."), camt_direction(b))
               for b in nodes(statement, "Bal"))


def camt_purpose(detail: ET.Element | None) -> str:
    """Ustrd texts, then every document number and creditor reference that is not yet a word of the purpose."""
    purpose = " ".join(trim(n.text or "") for n in nodes(detail, "RmtInf/Ustrd") if trim(n.text or ""))
    for block in nodes(detail, "RmtInf/Strd"):
        for node in nodes(block, "RfrdDocInf/Nb") + nodes(block, "CdtrRefInf/Ref")[:1]:
            number = trim(node.text or "")
            if number and number not in re.split(r"\s+", purpose):
                purpose = trim(purpose + " " + number)
    return purpose


def xml_date(value: str) -> str | None:
    m = re.fullmatch(r"([0-9]{4})-([0-9]{2})-([0-9]{2})(T[0-9]{2}:[0-9]{2}.*|Z|[+-][0-9]{2}:[0-9]{2})?", trim(value))
    return iso_date(int(m[1]), int(m[2]), int(m[3])) if m else None


def camt_movements(entry: ET.Element, account: str) -> list[Movement]:
    """Movements of one booked entry, `line` still 0."""
    direction = camt_direction(entry)
    amount_node = first_node(entry, "Amt")
    currency = amount_node.get("Ccy", "") if amount_node is not None else ""
    raw_amount = node_text(entry, "Amt")
    size = plain_amount(raw_amount, ".")
    details = nodes(entry, "NtryDtls/TxDtls")
    raw_date = node_text(entry, "BookgDt/Dt", "BookgDt/DtTm")
    value_date = node_text(entry, "ValDt/Dt", "ValDt/DtTm")
    flag = trim(node_text(entry, "RvslInd")).lower() in ("true", "1")
    party, other = ("Dbtr", "DbtrAcct") if direction == 1 else ("Cdtr", "CdtrAcct")

    def movement(detail: ET.Element | None, magnitude: int | None, raw: str,
                 suffix: str) -> Movement:
        if magnitude is None:
            amount = Amount(code="amount_invalid")
        elif direction is None:
            amount = Amount(code="sign_invalid")
        else:
            amount = Amount(direction * magnitude)
        ref = (node_text(detail, "Refs/AcctSvcrRef")
               or node_text(entry, "AcctSvcrRef"))
        return Movement(
            line=0, date=xml_date(raw_date), raw_date=raw_date,
            value_date=xml_date(value_date) or "",
            amount=amount, raw_amount=raw, currency=currency,
            text=node_text(detail, f"RltdPties/{party}/Nm",
                           f"RltdPties/{party}/Pty/Nm"),
            purpose=camt_purpose(detail) or node_text(entry, "AddtlNtryInf"),
            e2e=node_text(detail, "Refs/EndToEndId"),
            ref=trim(ref) + suffix if trim(ref) else "",
            iban=node_text(detail, f"RltdPties/{other}/Id/IBAN"),
            account=account, batch=len(details), reversal=flag)

    parts = [first_node(d, "Amt", "AmtDtls/TxAmt/Amt") for d in details]
    if len(parts) > 1 and None not in (size, direction) and all(
            p is not None and p.get("Ccy", "") == currency for p in parts):
        sizes = [plain_amount(p.text or "", ".") for p in parts]
        if None not in sizes and sum(sizes) == size:
            return [movement(d, s, p.text or "", f"/{n}") for n, (d, s, p)
                    in enumerate(zip(details, sizes, parts, strict=False), 1)]
    return [movement(details[0] if details else None, size, raw_amount, "")]


def import_camt(text: str, options: dict, settings: Settings) -> dict:
    if re.search(r"<!\s*(DOCTYPE|ENTITY)", text, re.IGNORECASE):
        raise ImportFailure("xml_forbidden")
    if re.search("[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]", text):
        raise ImportFailure("xml_invalid")
    try:
        root = ET.fromstring(text.lstrip(WS))  # noqa: S314 - test oracle only; DOCTYPE and ENTITY are refused three lines above
    except (ET.ParseError, ValueError):
        raise ImportFailure("xml_invalid") from None

    builder = RowBuilder(settings, options.get("known") or [])
    balances = []
    pending = 0
    unreadable = False
    for statement in root.iter():
        if local_name(statement) not in ("Stmt", "Rpt"):
            continue
        account = node_text(statement, "Acct/Id/IBAN", "Acct/Id/Othr/Id")
        unreadable |= camt_unreadable(statement)
        check = Statement(account, camt_balance(statement, "OPBD", "PRCD"))
        for entry in nodes(statement, "Ntry"):
            status = trim(node_text(entry, "Sts", "Sts/Cd", "Sts/Prtry"))
            if status not in ("", "BOOK"):
                pending += 1
                continue
            size = plain_amount(node_text(entry, "Amt"), ".")
            direction = camt_direction(entry)
            check.book(None if None in (size, direction) else size * direction)
            for movement in camt_movements(entry, account):
                movement.line = len(builder.rows) + 1
                builder.add(movement)
        closing = camt_balance(statement, "CLBD")
        if check.opening is not None and closing is not None:
            balances.append(check.close(closing, settings))
    return make_result(builder, "camt", "camt", pending=pending, balances=balances, warnings=["balance_unreadable"] * unreadable)


# -------------------------------------------------------------------- MT940

def mt940_fields(text: str):
    """Yield (tag, lines) for every field."""
    tag, content = "", []
    for line, _ in split_lines(text):
        m = re.match(r":([0-9]{2}[A-Z]?):", line)
        if m or trim(line) == "-" or line.startswith("-}"):
            if tag:
                yield tag, content
            tag, content = (m[1], [line[m.end():]]) if m else ("", [])
        elif tag:
            content.append(line)
    if tag:
        yield tag, content


def mt940_balance(value: str) -> tuple[int | None, str]:
    """(signed minor units, currency) of a :60x: or :62F: field."""
    m = re.fullmatch(r"([CD])[0-9]{6}([A-Z]{3})([0-9]+,[0-9]{0,2})", trim(value))
    if m is None:
        return None, ""
    size = mt940_amount(m[3])
    return (None if size is None else size if m[1] == "C" else -size), m[2]


def mt940_amount(text: str) -> int | None:
    if not re.fullmatch(r"[0-9]+,[0-9]{0,2}", text):
        return None
    return parse_number(text.rstrip(","), ",")


def mt940_entry_date(value_date: str, month: int, day: int) -> str | None:
    """MMDD in the year that brings it closest to the value date."""
    anchor = datetime.date.fromisoformat(value_date)
    options = [iso_date(anchor.year + shift, month, day) for shift in (0, -1, 1)]
    return min((o for o in options if o), default=None, key=lambda o: abs(
        datetime.date.fromisoformat(o) - anchor))


def mt940_movement(content: list[str], account: str, currency: str) -> Movement:
    line = trim(content[0])
    m = re.match(r"([0-9]{6})([0-9]{4})?(RC|RD|C|D)([A-Z])?([0-9.,]*)(.*)", line)
    result = Movement(line=0, account=account, currency=currency,
                      raw_date=line[:6], raw_amount=line,
                      amount=Amount(code="amount_invalid"))
    if m is None:  # SPEC: a line of another form is an error row, nothing is read from it
        return result
    value_date = iso_date(2000 + int(m[1][:2]), int(m[1][2:4]), int(m[1][4:]))
    result.value_date = value_date or ""
    if value_date and m[2]:
        result.date = mt940_entry_date(value_date, int(m[2][:2]), int(m[2][2:]))
        result.raw_date = m[1] + m[2]
    else:
        result.date = value_date
    size = mt940_amount(m[5])
    if size is not None:
        direction = {"C": 1, "RD": 1, "D": -1, "RC": -1}.get(m[3])
        result.amount = (Amount(code="sign_invalid") if direction is None
                         else Amount(direction * size))
    result.reversal = m[3] in ("RC", "RD")
    # SPEC: ref = the bank reference behind "//"; the customer reference before
    # it is not unique enough and is left out.
    result.ref = m[6].partition("//")[2]
    return result


MT940_CODES = frozenset(["TRTP", "TRCD", "IBAN", "BIC", "NAME", "REMI", "EREF", "MARF", "CSID", "CNTP", "ORDP", "BENM", "RTRN", "PREF", "IREF", "KREF", "ULTB", "ULTD", "ULTC", "ADDR", "PURP", "ISDT", "OCMT", "EXCH"])


def mt940_slash_fields(field: str) -> dict[str, str]:
    """Fields of the notation /CODE/value/CODE/value, read piece by piece. Empty when the field does not begin with a code."""
    pieces = field.split("/")
    fields: dict[str, list[str]] = {}
    current = ""
    if len(pieces) < 3 or pieces[0] or pieces[1] not in MT940_CODES:
        return {}
    for i, piece in enumerate(pieces[1:], 1):
        if piece in MT940_CODES and piece not in fields and i < len(pieces) - 1:
            current = piece
            fields[current] = []
        else:
            fields[current].append(piece)
    return {code: "/".join(values) for code, values in fields.items()}


def mt940_slash_details(movement: Movement, content: list[str]) -> bool:
    fields = mt940_slash_fields(trim("".join(content)))

    def value(code: str) -> str:
        return trim(fields.get(code, "").rstrip("/ \t\r\n"))

    account, _, rest = fields.get("CNTP", "").partition("/")
    party = rest.partition("/")[2].split("/")         # name, town and the empty piece of the closing slash
    movement.text = value("NAME") or trim("/".join(party[:-2] if len(party) > 3 else party[:1]))
    movement.iban = value("IBAN") or trim(account)
    movement.e2e = value("EREF")
    purpose = value("REMI")
    for kind in ("USTD/", "STRD/"):
        if fields.get("REMI", "").startswith(kind):
            purpose = fields["REMI"][len(kind):]
            for sub in ("/", "ISO/", "CUR/"):
                if purpose.startswith(sub):
                    purpose = purpose[len(sub):]
                    break
            purpose = trim(purpose.rstrip("/ \t\r\n"))
            break
    movement.purpose = purpose or " ".join(content)
    return bool(fields)


def mt940_details(movement: Movement, content: list[str]) -> None:
    """Add the :86: field to a movement."""
    joined = "".join(content)
    parts = re.split(r"\?([0-9]{2})", joined)
    known_front = re.fullmatch(r"[A-Za-z0-9]{0,4}", trim(parts[0])) is not None
    structured = len(parts) > 3 or len(parts) == 3 and known_front
    front = "" if known_front or not structured else trim(parts[0])
    if not structured and mt940_slash_details(movement, content):
        return
    if structured:
        subfields: dict[str, str] = defaultdict(str)
        for number, value in zip(parts[1::2], parts[2::2], strict=False):
            subfields[number] += value
        purpose = "".join(value for number, value in zip(parts[1::2], parts[2::2], strict=False)
                          if "20" <= number <= "29" or "60" <= number <= "63")
        movement.text = subfields["32"] + subfields["33"]
        movement.iban = subfields["31"]
    elif "SVWZ+" in joined:
        purpose = joined
    else:
        movement.purpose = "\n".join(content)
        return
    head, svwz, last = purpose.partition("SVWZ+")
    tagged = [purpose]
    if re.search(r"(EREF|KREF|MREF|CRED|DEBT|SVWZ)\+", purpose):         # otherwise "IBAN+BIC" is part of a sentence
        tagged = re.split(r"(EREF|KREF|MREF|CRED|DEBT|ABWA|ABWE|IBAN|BIC|COAM|OAMT)\+", head)
        if svwz:
            tagged += ["SVWZ", *re.split(r"(ABWA|ABWE)\+", last)]
    values: dict[str, str] = {}
    for name, value in zip(tagged[1::2], tagged[2::2], strict=False):
        values.setdefault(name, value)
    movement.e2e = values.get("EREF", "")
    movement.purpose = " ".join(x for x in (front, trim(tagged[0]), trim(values.get("SVWZ", ""))) if x)


def import_mt940(text: str, options: dict, settings: Settings) -> dict:
    movements: list[Movement] = []
    balances = []
    account = currency = ""
    current: Movement | None = None
    check = Statement()
    page_open = unreadable = begun = False
    for tag, content in mt940_fields(text):
        if tag[:2] not in {*map(str, range(20, 30)), "13", "34"}:
            begun = False
        if tag == "20":
            if page_open:
                raise ImportFailure("file_incomplete")
            begun = True
            account = currency = ""
        elif tag == "25":
            account = content[0]
        elif tag in ("60F", "60M"):
            if page_open:
                raise ImportFailure("file_incomplete")
            page_open = True
            opening, currency = mt940_balance(content[0])
            unreadable |= opening is None
            check = Statement(account, opening)  # SPEC: every page (:60M: to :62M:) is checked on its own
        elif tag == "61":
            current = mt940_movement(content, account, currency)
            movements.append(current)
            check.book(current.amount.cents)
        elif tag == "86" and current is not None:
            mt940_details(current, content)
        elif tag in ("62F", "62M"):
            page_open = False
            closing, _ = mt940_balance(content[0])
            rest = trim(content[0])
            cut = any(re.fullmatch(form, rest) for form in ("", "[CD][0-9]{0,6}", "[CD][0-9]{6}[A-Z]{1,3}", "[CD][0-9]{6}[A-Z]{3}[0-9]+"))
            if closing is None and cut and trim(text).endswith(trim(":" + content[0])):
                raise ImportFailure("file_incomplete")
            unreadable |= closing is None
            if check.opening is not None and closing is not None:
                balances.append(check.close(closing, settings))
            check = Statement()
        if tag != "61":
            current = None  # :86: belongs to the :61: directly before it
    if page_open or begun:
        raise ImportFailure("file_incomplete")
    return import_movements(movements, "mt940", balances, options, settings, warnings=["balance_unreadable"] * unreadable)


# ---------------------------------------------------------------------- OFX

OFX_GROUPS = frozenset(["OFX", "SIGNONMSGSRSV1", "SONRS", "STATUS", "FI", "BANKMSGSRSV1", "CREDITCARDMSGSRSV1", "STMTTRNRS", "CCSTMTTRNRS", "STMTRS", "CCSTMTRS", "BANKACCTFROM", "CCACCTFROM", "BANKTRANLIST", "STMTTRN", "BANKTRANLISTP", "STMTTRNP", "PAYEE", "BANKACCTTO", "CCACCTTO", "CURRENCY", "ORIGCURRENCY", "LEDGERBAL", "AVAILBAL"])
OFX_DEPTH = 59  # open elements


def unescape(value: str) -> str:
    """The entities of XML, &nbsp; and numbers; a bare "&" stays."""
    names = {"amp": "&", "lt": "<", "gt": ">", "quot": '"', "apos": "'", "nbsp": " "}

    def replace(m: re.Match) -> str:
        if m[1] in names:
            return names[m[1]]
        code = int(m[1][2:], 16) if m[1][1] == "x" else int(m[1][1:])
        allowed = code in (9, 10, 13) or 32 <= code < 0xD800 or 0xE000 <= code < 0xFFFE or 0xFFFF < code <= 0x10FFFF
        return chr(code) if allowed else m[0]

    return re.sub(r"&(#x[0-9a-fA-F]{1,6}|#[0-9]{1,7}|amp|lt|gt|quot|apos|nbsp);", replace, value)


@dataclass
class Element:
    """Element of an OFX file, whatever its notation."""
    name: str
    text: str = ""
    children: list["Element"] = field(default_factory=list)

    def all(self, *path: str) -> list["Element"]:
        found = [self]
        for step in path:
            found = [c for e in found for c in e.children if c.name in step.split("|")]
        return found

    def value(self, *path: str) -> str:
        hits = self.all(*path)
        return hits[0].text if hits else ""

    def anywhere(self, *names: str):
        for child in self.children:
            if child.name in names:
                yield child
            else:
                yield from child.anywhere(*names)


class SgmlReader:
    """Recursive descent: every call reads the elements up to an end tag that belongs to it or to an element around it."""

    def __init__(self, text: str):
        pieces = re.split(r"<(/?)([A-Za-z][A-Za-z0-9_.:-]*)[" + re.escape(WS) + r"]*(/?)>", text)
        self.tokens = []
        for closing, name, empty, raw in zip(pieces[1::4], pieces[2::4], pieces[3::4], pieces[4::4], strict=True):
            value = trim(raw)
            if value.startswith("<![CDATA[") and value.endswith("]]>"):
                value = value[9:-3]
            elif "<" in value:
                raise ImportFailure("ofx_invalid")
            else:
                value = unescape(value)
            if (closing or empty) and value or closing and empty:
                raise ImportFailure("ofx_invalid")
            self.tokens.append((bool(closing), name.upper(), value))
            if empty:
                self.tokens.append((True, name.upper(), ""))
        self.position = 0

    def read(self) -> Element:
        root = self.elements(0)
        if self.position != len(self.tokens) or len(root) != 1:
            raise ImportFailure("ofx_invalid")
        return root[0]

    def elements(self, depth: int) -> list[Element]:
        if depth > OFX_DEPTH:
            raise ImportFailure("ofx_invalid")
        found: list[Element] = []
        while self.position < len(self.tokens):
            closing, name, value = self.tokens[self.position]
            if closing:
                break
            self.position += 1
            element = Element(name, value)
            found.append(element)
            if value:
                if name in OFX_GROUPS:
                    raise ImportFailure("ofx_invalid")
                if self.tokens[self.position:self.position + 1] == [(True, name, "")]:
                    self.position += 1
                continue
            inner = self.elements(depth + 1)
            if self.tokens[self.position:self.position + 1] == [(True, name, "")]:
                self.position += 1
                element.children = inner
            elif name in OFX_GROUPS:
                raise ImportFailure("ofx_invalid")
            else:
                found += inner  # an empty value without end tag
        return found


def without_comments(text: str) -> str:
    """Without comments. One that contains elements could hide transactions: the file is refused."""
    def keep(m: re.Match) -> str:
        if not m[0].startswith("<!--"):
            return m[0]
        if re.search("</?[A-Za-z]", m[0][4:-3]):
            raise ImportFailure("ofx_invalid")
        return ""

    return re.sub(r"<!\[CDATA\[.*?\]\]>|<!--.*?-->", keep, text, flags=re.DOTALL)


def ofx_tree(text: str) -> Element:
    text = without_comments(text.rstrip(WS + "\x1a"))
    if not re.search(f"</OFX[{re.escape(WS)}]*>[{re.escape(WS)}]*$", text, re.IGNORECASE):
        raise ImportFailure("file_incomplete")
    if not trim(text).startswith("<?"):
        start = re.search(f"<OFX([{re.escape(WS)}][^<>]*)?>", text, re.IGNORECASE)
        if start is None:
            raise ImportFailure("ofx_invalid")
        return SgmlReader("<OFX>" + text[start.end():]).read()

    def convert(node: ET.Element) -> Element:
        return Element(local_name(node).upper() if "}" in node.tag else node.tag.rpartition(":")[2].upper(), trim(node.text or ""), [convert(c) for c in node])

    try:
        return convert(ET.fromstring(trim(text)))  # noqa: S314 - test oracle only; DOCTYPE and ENTITY are refused before
    except (ET.ParseError, ValueError):
        raise ImportFailure("ofx_invalid") from None


def ofx_amount(raw: str) -> int | None:
    m = re.fullmatch(r"([+-]?)([0-9]*(?:[.,][0-9]*)?)", trim(raw))
    size = plain_amount(m[2].replace(",", "."), ".") if m else None
    return -size if size is not None and m[1] == "-" else size


def text_count(element: "Element") -> int:
    """Number of STMTTRN anywhere, also inside of one another."""
    return (element.name == "STMTTRN") + sum(map(text_count, element.children))


def import_ofx(text: str, options: dict, settings: Settings) -> dict:
    if re.search(r"<!(DOCTYPE|ENTITY)", text, re.IGNORECASE):
        raise ImportFailure("xml_forbidden")
    root = ofx_tree(text)
    statements = list(root.anywhere("STMTRS", "CCSTMTRS")) if root.name == "OFX" else []
    if not statements:
        raise ImportFailure("ofx_no_statement")
    movements, balances, warnings, pending = [], [], [], 0
    for statement in statements:
        account = (statement.value("BANKACCTFROM", "ACCTID") if statement.all("BANKACCTFROM") else statement.value("CCACCTFROM", "ACCTID"))
        if not account:
            warnings.append("account_missing")
        pending += len(list(statement.anywhere("STMTTRNP")))
        check = Statement(account)
        entries = statement.all("STMTTRN") + statement.all("BANKTRANLIST", "STMTTRN")
        for entry in entries:
            if any(len(entry.all(name)) > 1 for name in ("TRNAMT", "DTPOSTED", "FITID", "TRNTYPE", "NAME", "MEMO")):
                raise ImportFailure("ofx_invalid")
            raw_date, raw_amount = entry.value("DTPOSTED"), entry.value("TRNAMT")
            cents = ofx_amount(raw_amount)
            check.book(cents)
            movements.append(Movement(
                line=0, date=parse_date(raw_date[:8], "YMD"), raw_date=raw_date,
                value_date=parse_date(entry.value("DTUSER")[:8], "YMD") or "",
                amount=Amount(code="amount_invalid") if cents is None else Amount(cents), raw_amount=raw_amount,
                currency=entry.value("CURRENCY", "CURSYM") or statement.value("CURDEF"), account=account,
                id=entry.value("FITID"), text=entry.value("NAME") or entry.value("PAYEE", "NAME"), purpose=entry.value("MEMO"),
                iban=entry.value("BANKACCTTO", "ACCTID") if entry.all("BANKACCTTO") else entry.value("CCACCTTO", "ACCTID")))
        if statement.all("LEDGERBAL"):
            closing = ofx_amount(statement.value("LEDGERBAL", "BALAMT"))
            if closing is None:
                warnings.append("balance_unreadable")
            else:
                balances.append({"account": clean(account) or settings.account, "open": None, "close": closing, "sum": check.total, "ok": None})
    if text_count(root) != len(movements):
        raise ImportFailure("ofx_invalid")
    return import_movements(movements, "ofx", balances, options, settings, pending=pending, warnings=list(dict.fromkeys(warnings)))


def import_movements(movements: list[Movement], name: str, balances: list[dict],
                     options: dict, settings: Settings, **details) -> dict:
    builder = RowBuilder(settings, options.get("known") or [])
    for number, movement in enumerate(movements, 1):
        movement.line = number
        builder.add(movement)
    return make_result(builder, name, name, balances=balances, **details)


# --------------------------------------------------------------------- API

def run(data: bytes, options: dict | None = None) -> dict:
    options = options or {}
    settings = Settings.read(options)
    importers = {"csv": import_csv, "camt": import_camt,
                 "mt940": import_mt940, "ofx": import_ofx}
    try:
        text, encoding, unsure = decode(data)
        result = importers[detect_format(text)](text, options, settings)
        result["encoding"] = encoding
        result["warnings"] = ["encoding_unsure"] * unsure + result["warnings"]
        return result
    except ImportFailure as failure:
        return {"error": failure.args[0]}


def main(argv: list[str]) -> int:
    if len(argv) not in (2, 3):
        print("usage: python reference_import.py FILE [options-json]",
              file=sys.stderr)
        return 2
    with open(argv[1], "rb") as handle:
        data = handle.read()
    options = json.loads(argv[2]) if len(argv) == 3 else None
    output = json.dumps(run(data, options), ensure_ascii=False)
    sys.stdout.buffer.write((output + "\n").encode("utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
