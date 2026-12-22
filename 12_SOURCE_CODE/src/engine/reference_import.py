"""Reference implementation of IMPORT_ENGINE_SPEC.md (test oracle only).

Written from the specification alone. Favours clarity over speed, stdlib only.
Public API: run(data: bytes, options: dict | None = None) -> dict

Where the spec leaves a choice open, the chosen reading is marked "SPEC:".
"""

import datetime
import json
import math
import re
import sys
from fractions import Fraction

# SPEC: "trim" and "whitespace" follow ECMAScript (String.prototype.trim / \s),
# which differs slightly from Python's str.strip().
WHITESPACE = (
    "\t\n\v\f\r \u00a0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007"
    "\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000\ufeff"
)
WHITESPACE_RUN = re.compile("[" + re.escape(WHITESPACE) + "]+")

DELIMITERS = [";", "\t", ",", "|"]  # candidate order matters for ties

SYNONYMS = {  # dict order is the field assignment order
    "date": ["buchungstag", "buchungsdatum", "datum", "date", "bookingdate",
             "transactiondate", "postingdate", "valutadatum", "wertstellung",
             "valuta"],
    "amount": ["betrag", "umsatz", "amount", "betrageur", "betrag€",
               "umsatzeur", "value", "amounteur", "amount€", "brutto", "gross"],
    "debit": ["soll", "lastschrift", "debit", "ausgang", "paidout"],
    "credit": ["haben", "gutschrift", "credit", "eingang", "paidin"],
    "sign": ["sollhaben", "sollhabenkennzeichen", "sollhabenkz", "sh",
             "debitcredit", "creditdebit", "drcr", "crdr"],
    "text": ["beguenstigterzahlungspflichtiger",
             "begünstigterzahlungspflichtiger", "namezahlungsbeteiligter",
             "auftraggeberempfänger", "zahlungsempfängerin",
             "zahlungsempfänger", "empfänger", "auftraggeber", "name", "payee",
             "counterparty", "partnername", "description", "beschreibung",
             "text", "buchungstext"],
    "payer": ["zahlungspflichtiger", "zahlungspflichtigerin", "payer"],
    "purpose": ["verwendungszweck", "purpose", "reference", "memo", "details",
                "referenz"],
    "currency": ["währung", "waehrung", "currency", "whg", "wkz",
                 "währungskennzeichen", "waehrungskennzeichen"],
    "txid": ["transaktionsid", "transactionid", "transaktionsnummer", "umsatzid",
             "bankreferenz", "transaktionscode"],
    "fee": ["gebühr", "gebuehr", "fee"],
    "status": ["status", "info"],
    "own": ["auftragskonto", "ibanauftragskonto", "eigeneskonto", "ownaccount"],
}

SIGN_NEGATIVE = {"S", "SOLL", "D", "DR", "DEBIT", "-"}
SIGN_POSITIVE = {"H", "HABEN", "C", "CR", "CREDIT", "+"}

CODES = ("EUR|USD|GBP|CHF|JPY|CNY|SEK|NOK|DKK|PLN|CZK|HUF|RON|BGN|TRY|AUD|CAD|NZD|"
         "HKD|SGD|INR|BRL|ZAR|MXN|KRW|AED|SAR|ILS|THB|RUB")
CURRENCY = re.compile("[€$£¥]|" + CODES, re.IGNORECASE | re.ASCII)
DOLLAR = {"USD", "AUD", "CAD", "NZD", "HKD", "SGD", "MXN"}
YEN = {"JPY", "CNY"}
MAX_ROWS = 500000
BROKEN = ("unterminated", "swallowed")
NEWLINES = re.compile(r"\r\n|\r|\n")

REVERSAL_WORDS = ["STORNO", "RÜCKBUCHUNG", "RUECKBUCHUNG", "RÜCKLASTSCHRIFT",
                  "RUECKLASTSCHRIFT", "REVERSAL", "CHARGEBACK"]

FORMULA_STARTS = ("=", "+", "-", "@", "\t", "\r")

# SPEC: "Absolute value limit 1e12" is read as currency units, inclusive.
MAX_CENTS = 10**12 * 100


def trim(value):
    return value.strip(WHITESPACE)


# ---------------------------------------------------------------- decoding

def decode(data):
    if data.startswith(b"\xef\xbb\xbf"):
        text = data[3:].decode("utf-8", errors="replace")
    elif data.startswith(b"\xff\xfe"):
        text = data[2:].decode("utf-16-le", errors="replace")
    elif data.startswith(b"\xfe\xff"):
        text = data[2:].decode("utf-16-be", errors="replace")
    else:
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            text = decode_windows_1252(data)
    return text.replace("\x00", "")


def decode_windows_1252(data):
    # SPEC: the five bytes cp1252 leaves undefined (81 8D 8F 90 9D) map to the
    # same-numbered control characters, as browsers' TextDecoder does.
    chars = []
    for byte in data:
        try:
            chars.append(bytes([byte]).decode("cp1252"))
        except UnicodeDecodeError:
            chars.append(chr(byte))
    return "".join(chars)


# ---------------------------------------------------------------- CSV

DATE_FIELD = re.compile(r'"?[0-9]{1,4}[.\-/][0-9]{1,2}[.\-/][0-9]{1,4}"?')
NOT_BOOKED = re.compile("vorgemerkt|abgelehnt|storniert|ausstehend|pending|declined|cancel|denied|failed", re.I)
BALANCE = re.compile("anfangssaldo|endsaldo|alter kontostand|neuer kontostand|kontostand|opening balance|closing balance", re.I)
NO_ID = re.compile(r"notprovided|nonref|n/a|keine|-+|0+", re.I)


def swallows(cell, delimiter):
    """True when a quoted cell holds a later line with a date field."""
    for line in NEWLINES.split(cell)[1:]:
        fields = line.split(delimiter)
        if len(fields) > 1 and any(DATE_FIELD.fullmatch(trim(f)) for f in fields):
            return True
    return False


def parse_csv(text, delimiter, max_non_empty=None):
    """Split text into records, returned as (cells, physical_line, flag).

    With max_non_empty, stop after that many non-empty records.
    """
    records = []
    non_empty = 0
    i = 0
    line = 1
    length = len(text)
    while i < length:
        begin = i
        record = []
        flag = ""
        extra = 0
        while True:
            parts = []
            if i < length and text[i] == '"':
                i += 1
                closed = False
                while i < length:
                    if text[i] == '"':
                        if i + 1 < length and text[i + 1] == '"':
                            parts.append('"')
                            i += 2
                            continue
                        i += 1
                        closed = True
                        break
                    parts.append(text[i])
                    i += 1
                quoted = "".join(parts)
                if not closed:
                    flag = "unterminated"
                elif swallows(quoted, delimiter):
                    flag = "swallowed"
                elif i < length and text[i] not in (delimiter, "\n", "\r"):
                    flag = "swallowed" if NEWLINES.search(quoted) else "quote"
                if flag in BROKEN:
                    break
                extra += len(NEWLINES.findall(quoted))
            start = i
            while i < length and text[i] != delimiter and text[i] not in "\r\n":
                i += 1
            parts.append(text[start:i])
            record.append("".join(parts))
            if i < length and text[i] == delimiter:
                i += 1
                if i == length:
                    record.append("")
                else:
                    continue
            break
        if flag in BROKEN:  # keep only the broken physical line, resume after it
            i = begin
            while i < length and text[i] not in "\r\n":
                i += 1
            record = text[begin:i].split(delimiter)
            extra = 0
        if text[i:i + 2] == "\r\n":
            i += 2
        elif i < length and text[i] in "\r\n":
            i += 1
        records.append((record, line, flag))
        line += 1 + extra
        if not is_empty(record):
            non_empty += 1
            if max_non_empty is not None and non_empty >= max_non_empty:
                return records
    return records


def is_empty(record):
    return all(trim(cell) == "" for cell in record)


def detect_delimiter(text):
    best_key = None
    best = ";"
    for candidate in DELIMITERS:
        frequency = {}
        for record, _, _ in parse_csv(text, candidate, max_non_empty=30):
            if not is_empty(record) and len(record) > 1:
                frequency[len(record)] = frequency.get(len(record), 0) + 1
        if not frequency:
            continue
        cells, score = max(frequency.items(), key=lambda kv: (kv[1], kv[0]))
        # strictly greater only, so the earlier candidate wins a full tie
        head = any(is_header_mapping(map_header(r))
                   for r, _, _ in parse_csv(text, candidate, max_non_empty=30))
        if best_key is None or (head, score, cells) > best_key:
            best_key = (head, score, cells)
            best = candidate
    return best


# ---------------------------------------------------------------- header

def normalise_header(name):
    return re.sub(r"[^a-z0-9äöüß]", "", trim(name.lower()))


def map_header(record):
    names = [normalise_header(cell) for cell in record]
    mapping = {}
    used = set()
    for field, synonyms in SYNONYMS.items():
        for synonym in synonyms:
            columns = [i for i, name in enumerate(names)
                       if name == synonym and i not in used]
            if columns:
                mapping[field] = columns[0]
                used.add(columns[0])
                break
    return mapping


def is_header_mapping(mapping):
    return "date" in mapping and any(
        f in mapping for f in ("amount", "debit", "credit"))


def find_header(records, options):
    """Return (header_row, mapping), or None when there is no header."""
    given_mapping = options.get("mapping")
    header_row = options.get("headerRow")

    if header_row is None:
        seen = 0
        for index, record in enumerate(records):
            if is_empty(record):
                continue
            seen += 1
            if is_header_mapping(map_header(record)):
                header_row = index
                break
            if seen == 30:
                break

    if given_mapping is not None:
        # SPEC: a given mapping replaces the header-derived one completely.
        mapping = {f: c for f, c in given_mapping.items()
                   if f in SYNONYMS and isinstance(c, int) and c >= 0}
        return (-1 if header_row is None else header_row), mapping

    if header_row is None or not 0 <= header_row < len(records):
        return None
    mapping = map_header(records[header_row])
    if not is_header_mapping(mapping):
        return None
    return header_row, mapping


# ---------------------------------------------------------------- dates

DATE_PARTS = re.compile(r"([0-9]+)([./-])([0-9]+)\2([0-9]+)")


def date_string(cell):
    """Trim and cut off a time part."""
    return re.split(r"[ T]", trim(cell), maxsplit=1)[0]


def plausible_evidence(matches):
    """Which position holds a day above 12; implausible pairs decide nothing."""
    pairs = [(int(m.group(1)), int(m.group(3))) for m in matches]
    return (any(12 < a <= 31 and 1 <= b <= 12 for a, b in pairs),
            any(12 < b <= 31 and 1 <= a <= 12 for a, b in pairs))


def detect_date_order(cells):
    """Return (order, ambiguous)."""
    found = []
    for cell in cells:
        match = DATE_PARTS.fullmatch(date_string(cell))
        if match and len(match.group(1)) != 4:
            found.append(match)
    if not found:
        return "YMD", False
    first, second = plausible_evidence(found)
    if first and second:
        return "DMY", True
    if first:
        return "DMY", False
    if second:
        return "MDY", False
    return "DMY", found[0].group(2) != "."


def parse_date(cell, order):
    """Return "YYYY-MM-DD" or None."""
    value = date_string(cell)
    if re.fullmatch(r"[0-9]{8}", value):
        year, month, day = value[:4], value[4:6], value[6:]
    else:
        match = DATE_PARTS.fullmatch(value)
        if not match:
            return None
        a, b, c = match.group(1), match.group(3), match.group(4)
        if len(a) == 4:
            year, month, day = a, b, c
        elif order in ("DMY", "MDY") and len(c) in (2, 4):
            day, month = (a, b) if order == "DMY" else (b, a)
            year = c if len(c) == 4 else "20" + c
        else:
            # SPEC: with dateOrder YMD a non-4-digit first part is invalid.
            return None
        if len(month) > 2 or len(day) > 2:
            return None
    if not 1990 <= int(year) <= 2100:
        return None
    try:
        return datetime.date(int(year), int(month), int(day)).isoformat()
    except ValueError:
        return None


# ---------------------------------------------------------------- amounts

def strip_amount(cell):
    """Remove spaces, apostrophes, currency signs and one sign marker.

    Returns (body, negative). A second sign marker stays in the body and so
    makes the amount invalid.
    """
    value = trim(cell)
    value = re.sub("[ \u00a0\u2007\u2009\u202f'€$£¥]", "", value)
    value = CURRENCY.sub("", value)
    if len(value) >= 2 and value[0] == "(" and value[-1] == ")":
        return value[1:-1], True
    if value[:1] in ("+", "-", "\u2212"):
        return value[1:], value[0] != "+"
    if value[-1:] in ("+", "-", "\u2212"):
        return value[:-1], value[-1] != "+"
    if value[-1:] in ("S", "s", "H", "h"):
        return value[:-1], value[-1] in "Ss"
    return value, False


def parse_amount(cell, decimal):
    """Return signed integer cents, or None if invalid."""
    body, negative = strip_amount(cell)
    thousands = "." if decimal == "," else ","
    d, t = re.escape(decimal), re.escape(thousands)
    pattern = (rf"((?:[0-9]{{1,3}}(?:{t}[0-9]{{3}})+)|[0-9]+)?"
               rf"(?:{d}([0-9]{{1,2}}))?")
    match = re.fullmatch(pattern, body)
    if not match or (match.group(1) is None and match.group(2) is None):
        return None
    units = (match.group(1) or "0").replace(thousands, "").lstrip("0") or "0"
    if len(units) > 13:  # certainly over the limit
        return None
    cents = int(units) * 100 + int((match.group(2) or "").ljust(2, "0"))
    if cents > MAX_CENTS:
        return None
    return -cents if negative else cents


def detect_decimal(cells):
    bodies = [strip_amount(cell)[0] for cell in cells]
    commas = sum(1 for b in bodies if re.search(r",[0-9]{1,2}\Z", b))
    points = sum(1 for b in bodies if re.search(r"\.[0-9]{1,2}\Z", b))
    if commas or points:
        return "." if points > commas else ","
    if any(re.search(r"\.[0-9]{3}", b) for b in bodies):
        return ","
    if any(re.search(r",[0-9]{3}", b) for b in bodies):
        return "."
    return ","


def sign_mark(cell):
    """Explicit sign written in the amount cell: "-", "+" or ""."""
    value = re.sub("[ \u00a0\u2007\u2009\u202f'€$£¥]", "", trim(cell))
    value = CURRENCY.sub("", value)
    if len(value) >= 2 and value[0] == "(" and value[-1] == ")":
        return "-"
    for end in (value[:1], value[-1:]):
        if end in ("-", "\u2212"):
            return "-"
        if end == "+":
            return "+"
    if value[-1:] in ("S", "s"):
        return "-"
    return "+" if value[-1:] in ("H", "h") else ""


def row_amount(record, mapping, decimal):
    """Return (signed cents or None, error code, raw amount cells)."""
    if "amount" in mapping:
        raw = get_cell(record, mapping, "amount")
        cents = parse_amount(raw, decimal)
        if "sign" not in mapping or cents is None:
            return cents, "amount_invalid", [raw]
        marker = trim(get_cell(record, mapping, "sign")).upper()
        if marker in SIGN_NEGATIVE:
            if sign_mark(raw) == "+":
                return None, "sign_conflict", [raw]
            return -abs(cents), "amount_invalid", [raw]
        if marker in SIGN_POSITIVE:
            if sign_mark(raw) == "-":
                return None, "sign_conflict", [raw]
            return abs(cents), "amount_invalid", [raw]
        return None, "amount_invalid", [raw]
    debit = trim(get_cell(record, mapping, "debit"))
    credit = trim(get_cell(record, mapping, "credit"))
    raws = [debit, credit]
    out = parse_amount(debit, decimal) if debit else None
    into = parse_amount(credit, decimal) if credit else None
    if (debit and out is None) or (credit and into is None):
        return None, "amount_invalid", raws
    if into and out:
        return None, "sign_conflict", raws
    if into is not None and (into != 0 or out is None):
        return (None, "sign_conflict", raws) if into < 0 else (into, "amount_invalid", raws)
    if out is not None:
        return -abs(out), "amount_invalid", raws
    return None, "amount_invalid", raws


def currency_name(token):
    return {"€": "EUR", "EURO": "EUR", "£": "GBP"}.get(token, token)


def currency_same(a, b):
    return a == b or (a == "$" and b in DOLLAR) or (a == "¥" and b in YEN)


def to_rate(value):
    """None when empty, NaN when not a number."""
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return float("nan")


def valid_rate(rate):
    value = to_rate(rate)
    return value is None or 0 <= value <= 1


def convert(cents, rate):
    scaled = math.floor(rate * 1000000 + 0.5)
    value = (abs(cents) * scaled * 2 + 1000000) // 2000000
    return -value if cents < 0 else value


# ---------------------------------------------------------------- rows

def get_cell(record, mapping, field):
    index = mapping.get(field)
    if index is None or index >= len(record):
        return ""
    return record[index]


def clean_text(raw):
    """Return (cleaned value, injection flag)."""
    cleaned = trim(WHITESPACE_RUN.sub(" ", raw))
    if raw.startswith(FORMULA_STARTS):
        return "· " + cleaned, 1
    return cleaned, 0


def match_rule(rules, haystack, cents):
    for rule in rules:
        keyword = rule.get("kw") or ""
        scope = rule.get("scope") or "both"
        if not keyword or keyword.upper() not in haystack:
            continue
        if (scope == "both" or (scope == "in" and cents > 0)
                or (scope == "out" and cents < 0)):
            return rule
    return None


def net_amount(cents, rate):
    """Round half up of |cents| / (1 + rate), in exact arithmetic."""
    exact = Fraction(abs(cents)) / (1 + Fraction(str(rate)))
    return (2 * exact.numerator + exact.denominator) // (2 * exact.denominator)


def run(data: bytes, options: dict | None = None) -> dict:
    # SPEC: "lang" has no effect, the result holds only codes and fixed words.
    options = options or {}
    text = decode(data)

    delimiter = options.get("delimiter")
    if delimiter not in DELIMITERS:
        delimiter = detect_delimiter(text)
    parsed = parse_csv(text, delimiter)
    records = [p[0] for p in parsed]

    header = find_header(records, options)
    if header is None:
        return {"error": "no_header"}
    header_row, mapping = header

    if not options.get("recover"):
        for _, line, flag in parsed:
            if flag in BROKEN:
                return {"error": "broken_quote", "line": line}

    preamble = sum(1 for r in records[:max(header_row, 0)] if not is_empty(r))
    skipped_empty = sum(1 for r in records if is_empty(r))
    data_rows = [(line, record, flag) for index, (record, line, flag) in enumerate(parsed)
                 if index > header_row and not is_empty(record)]
    width = len(records[header_row]) if 0 <= header_row < len(records) else 0
    max_rows = options.get("maxRows") or MAX_ROWS
    used = options.get("used") or 0
    if len(data_rows) + used > max_rows:
        return {"error": "too_many_rows", "rows": len(data_rows), "used": used,
                "max": max_rows, "parts": -(-len(data_rows) // max_rows)}

    if ("sign" not in mapping and "amount" in mapping and header_row >= 0
            and options.get("mapping") is None):
        index = mapping["amount"] + 1
        head = records[header_row]
        if index < len(head) and trim(head[index]) == "":
            values = [trim(r[index]).upper() for _, r, _ in data_rows
                      if index < len(r)]
            values = [v for v in values if v]
            if values and all(v in ("S", "H") for v in values):
                mapping["sign"] = index

    date_order = options.get("dateOrder")
    date_ambiguous = False
    date_conflict = False
    if date_order not in ("DMY", "MDY", "YMD"):
        cells = [get_cell(r, mapping, "date") for _, r, _ in data_rows]
        date_order, date_ambiguous = detect_date_order(cells)
        parts = [m for m in (DATE_PARTS.fullmatch(date_string(c)) for c in cells)
                 if m and len(m.group(1)) != 4]
        date_conflict = all(plausible_evidence(parts))

    decimal = options.get("decimal")
    if decimal not in (",", "."):
        fields = ["amount"] if "amount" in mapping else ["debit", "credit"]
        decimal = detect_decimal(
            [get_cell(r, mapping, f) for _, r, _ in data_rows for f in fields])

    base_currency = (options.get("baseCurrency") or "EUR").upper()
    rules = options.get("rules") or []

    rows = []
    seen_keys = set()
    known = set(options.get("known") or [])
    approved = set(options.get("approved") or [])
    overrides = options.get("overrides") or {}
    rates = options.get("fxRates") or {}
    account = str(options.get("account") or "")
    pair_candidates = []  # (row, upper text) of valid non-reversal rows
    fee_row_count = 0
    owners = {}
    for k in known:
        prefix, _, rest = k.partition("|")
        owners.setdefault(rest, set()).add(prefix)

    def lookup(own_, k):
        if k in known:
            return "known"
        found_ = owners.get(k.partition("|")[2])
        if not found_:
            return ""
        return "known" if own_ == "" or "" in found_ else "other"
    for line, record, flag in data_rows:
        fix = overrides.get(str(line)) or {}
        if "date" in fix:
            raw_date = str(fix["date"])
            iso = re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", raw_date)
            date = parse_date(raw_date, "YMD" if iso else date_order)
        else:
            raw_date = get_cell(record, mapping, "date")
            date = parse_date(raw_date, date_order)
        if "amount" in fix:
            cents, amount_code, raws = parse_amount(str(fix["amount"]), decimal), "amount_invalid", []
        else:
            cents, amount_code, raws = row_amount(record, mapping, decimal)
        raw_text = get_cell(record, mapping, "text")
        payer = get_cell(record, mapping, "payer")
        if cents is not None and cents > 0 and trim(payer) != "":
            raw_text = payer
        description, inj_text = clean_text(raw_text)
        purpose, inj_purpose = clean_text(get_cell(record, mapping, "purpose"))
        inj = inj_text | inj_purpose

        found = trim(get_cell(record, mapping, "currency")).upper().replace("€", "EUR")
        found = currency_name(found) if found else ""
        conflict = False
        for raw in raws:
            for token in CURRENCY.findall(raw):
                token = currency_name(token.upper())
                if not found:
                    found = token
                elif currency_same(token, found):
                    continue
                elif currency_same(found, token):
                    found = token
                else:
                    conflict = True

        errors = []
        orig_cur, orig_cents, fx_rate = "", None, None
        if date is None:
            errors.append("date_invalid")
        if cents is None:
            errors.append(amount_code)
        elif cents == 0:
            errors.append("amount_zero")
        if conflict:
            errors.append("currency_conflict")
        elif found and "amount" not in fix and not currency_same(found, base_currency):
            rate = to_rate(rates.get(found))
            if cents is not None and rate is not None and 0 < rate <= 100000:
                orig_cur, orig_cents, fx_rate = found, cents, rate
                cents = convert(cents, rate)
            else:
                errors.append("currency")
        if flag == "quote":
            errors.append("quote")
        if flag in BROKEN:
            errors.append("broken_quote")
        if width and flag not in BROKEN:
            short = len(record) < width and any(i >= len(record) for i in mapping.values())
            if short or any(trim(c) != "" for c in record[width:]):
                errors.append("columns")

        haystack = (description + " " + purpose).upper()
        rule = None
        if date is not None and cents is not None and cents != 0:
            rule = match_rule(rules, haystack, cents)
            if rule is not None and not valid_rate(rule.get("rate")):
                errors.append("rate_invalid")

        if NOT_BOOKED.search(get_cell(record, mapping, "status")):
            errors.append("not_booked")
        if any(BALANCE.fullmatch(trim(c)) for c in record):
            errors.append("balance_line")

        dup, known_dup, approved_dup, key, own, elsewhere = 0, False, False, "", "", False
        if date is not None and cents is not None:
            txid = trim(get_cell(record, mapping, "txid"))
            if NO_ID.fullmatch(txid):
                txid = ""
            own = (account or trim(get_cell(record, mapping, "own"))).replace("|", "/")
            key = own + "|" + (f"id|{txid}|{date}|{cents}" if txid else f"{date}|{cents}|{haystack}")
            hit = lookup(own, key)
            known_dup = hit == "known"
            elsewhere = hit == "other"
            if known_dup or key in seen_keys:
                dup = 1
            seen_keys.add(key)
            if dup and line in approved:
                dup, known_dup, approved_dup = 0, False, True

        row = {"line": line, "date": date, "cents": cents,
               "text": description, "purpose": purpose, "cat": "",
               "rate": None, "net": None, "status": "ok", "dup": dup,
               "inj": inj, "codes": [], "pairLine": None, "key": key,
               "origCur": orig_cur, "origCents": orig_cents, "fxRate": fx_rate,
               "account": account or clean_text(get_cell(record, mapping, "own"))[0].removeprefix("· ")}

        reversal = any(word in haystack for word in REVERSAL_WORDS)
        if not errors:
            if reversal:
                for earlier, earlier_text in reversed(pair_candidates):
                    if (earlier["pairLine"] is None
                            and earlier["cents"] == -cents
                            and earlier_text == description.upper()):
                        # SPEC: pairLine is set on both rows of the pair.
                        row["pairLine"] = earlier["line"]
                        earlier["pairLine"] = line
                        break
            else:
                pair_candidates.append((row, description.upper()))

        no_rule = False
        if not errors:
            if rule is None:
                no_rule = True
            else:
                row["cat"] = rule.get("cat") or ""
                value = to_rate(rule.get("rate"))
                if value is not None:
                    row["rate"] = value
                    row["net"] = net_amount(cents, value)

        warnings = []
        if dup:
            warnings.append("dup_known" if known_dup else "dup")
        if approved_dup:
            warnings.append("dup_approved")
        if elsewhere and not dup and not approved_dup:
            warnings.append("dup_other_account")
        fee_raw = trim(get_cell(record, mapping, "fee"))
        fee = parse_amount(fee_raw, decimal) if fee_raw else None
        fee_cur = found if found and not conflict and not currency_same(found, base_currency) else ""
        fee_rate = to_rate(rates.get(fee_cur)) if fee_cur else None
        split_fee = (bool(options.get("feeRows")) and not errors and bool(fee)
                     and (not fee_cur or (fee_rate is not None and 0 < fee_rate <= 100000)))
        if fee_raw and fee != 0:
            warnings.append("fee_split" if split_fee else "fee")
        if fee:
            row["fee"] = fee
        if reversal:
            warnings.append("reversal")
        if orig_cur:
            warnings.append("converted")
        if "date" in fix or "amount" in fix:
            warnings.append("corrected")
        if no_rule:
            warnings.append("no_rule")
        if inj:
            warnings.append("formula_char")
        if date_ambiguous:
            warnings.append("date_ambiguous")

        row["codes"] = errors + warnings
        row["status"] = "error" if errors else "review" if warnings else "ok"
        if date is None:
            row["rawDate"] = raw_date
        if cents is None:
            row["rawAmount"] = (str(fix["amount"]) if "amount" in fix
                                else get_cell(record, mapping, "amount")
                                + (" | " + get_cell(record, mapping, "sign") if "sign" in mapping else "")
                                if "amount" in mapping
                                else get_cell(record, mapping, "debit") + " | " + get_cell(record, mapping, "credit"))
        rows.append(row)
        if split_fee:
            category = str(options.get("feeCategory") or "")
            signed = -abs(fee) if options.get("feeSign") == "cost" else fee
            value = convert(signed, fee_rate) if fee_cur else signed
            fkey = key + "|fee"
            fknown = lookup(own, fkey) == "known"
            fdup = 1 if fknown or fkey in seen_keys else 0
            seen_keys.add(fkey)
            fapproved = False
            if fdup and line in approved:
                fdup, fknown, fapproved = 0, False, True
            codes = (([("dup_known" if fknown else "dup")] if fdup else []) + (["dup_approved"] if fapproved else [])
                     + ["fee_row"] + ([] if category else ["no_rule"]) + (["fee_positive"] if value > 0 else []))
            rows.append(dict(row, cents=value, dup=fdup, text=(options.get("feeLabel") or "Fee") + ": " + description, cat=category,
                             rate=None, net=None, status="review" if len(codes) > 1 else "ok", codes=codes, pairLine=None, key=fkey,
                             origCur=fee_cur, origCents=signed if fee_cur else None, fxRate=fee_rate if fee_cur else None))
            fee_row_count += 1
            rows[-1].pop("fee", None)
            for name in ("rawDate", "rawAmount"):
                rows[-1].pop(name, None)

    if fee_row_count and len(rows) + used > max_rows:
        return {"error": "too_many_rows", "rows": len(rows), "used": used, "max": max_rows,
                "parts": -(-(len(rows) + used) // max_rows)}
    good = [r for r in rows if r["status"] != "error"]
    totals = {
        "read": len(rows) - fee_row_count,
        "ok": sum(1 for r in rows if r["status"] == "ok"),
        "review": sum(1 for r in rows if r["status"] == "review"),
        "error": sum(1 for r in rows if r["status"] == "error"),
        "dup": sum(r["dup"] for r in rows),
        "income": sum(r["cents"] for r in good if r["cents"] > 0),
        "expense": -sum(r["cents"] for r in good if r["cents"] < 0),
        "checkedIncome": sum(r["cents"] for r in good if r["cents"] > 0 and not r["dup"]),
        "checkedExpense": -sum(r["cents"] for r in good if r["cents"] < 0 and not r["dup"]),
    }
    return {"delimiter": delimiter, "dateOrder": date_order,
            "decimal": decimal, "dateAmbiguous": date_ambiguous,
            "dateConflict": date_conflict,
            "capacityWarning": len(rows) + used >= max_rows * 0.8,
            "headerRow": header_row, "preamble": preamble,
            "skippedEmpty": skipped_empty, "rows": rows, "totals": totals}


def main(argv):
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
