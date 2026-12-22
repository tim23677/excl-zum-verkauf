"""Reference implementation of IMPORT_ENGINE_SPEC.md (test oracle only).

Written from the specification alone. Favours clarity over speed, stdlib only.
Public API: run(data: bytes, options: dict | None = None) -> dict

Where the spec leaves a choice open, the chosen reading is marked "SPEC:".
"""

import datetime
import json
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
    "currency": ["währung", "waehrung", "currency"],
}

SIGN_NEGATIVE = {"S", "SOLL", "D", "DR", "DEBIT", "-"}
SIGN_POSITIVE = {"H", "HABEN", "C", "CR", "CREDIT", "+"}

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

def parse_csv(text, delimiter, max_non_empty=None):
    """Split text into records (lists of cells).

    With max_non_empty, stop after that many non-empty records.
    """
    records = []
    record = []
    non_empty = 0
    i = 0
    length = len(text)
    while i < length:
        # one field
        parts = []
        if text[i] == '"':
            i += 1
            while i < length:
                if text[i] == '"':
                    if i + 1 < length and text[i + 1] == '"':
                        parts.append('"')
                        i += 2
                        continue
                    i += 1  # closing quote
                    break
                parts.append(text[i])
                i += 1
        # unquoted field, or literal rest after a closing quote
        start = i
        while i < length and text[i] != delimiter and text[i] not in "\r\n":
            i += 1
        parts.append(text[start:i])
        record.append("".join(parts))

        if i < length and text[i] == delimiter:
            i += 1
            if i == length:  # trailing delimiter: one more empty field
                record.append("")
            else:
                continue
        elif i < length:  # line end
            i += 2 if text[i:i + 2] == "\r\n" else 1

        records.append(record)
        if not is_empty(record):
            non_empty += 1
            if max_non_empty is not None and non_empty >= max_non_empty:
                return records
        record = []
    return records


def is_empty(record):
    return all(trim(cell) == "" for cell in record)


def detect_delimiter(text):
    best_key = None
    best = ";"
    for candidate in DELIMITERS:
        frequency = {}
        for record in parse_csv(text, candidate, max_non_empty=30):
            if not is_empty(record) and len(record) > 1:
                frequency[len(record)] = frequency.get(len(record), 0) + 1
        if not frequency:
            continue
        cells, score = max(frequency.items(), key=lambda kv: (kv[1], kv[0]))
        # strictly greater only, so the earlier candidate wins a full tie
        if best_key is None or (score, cells) > best_key:
            best_key = (score, cells)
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


def detect_date_order(cells):
    """Return (order, ambiguous)."""
    found = []
    for cell in cells:
        match = DATE_PARTS.fullmatch(date_string(cell))
        if match and len(match.group(1)) != 4:
            found.append(match)
    if not found:
        return "YMD", False
    if any(int(m.group(1)) > 12 for m in found):
        return "DMY", False
    if any(int(m.group(3)) > 12 for m in found):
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
    value = re.sub("[ \u00a0\u2007\u2009\u202f'€$£]", "", value)
    value = re.sub(r"(?i:EUR|USD|GBP|CHF)", "", value, flags=re.ASCII)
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


def row_amount(record, mapping, decimal):
    """Return signed cents or None."""
    if "amount" in mapping:
        cents = parse_amount(get_cell(record, mapping, "amount"), decimal)
        if "sign" not in mapping or cents is None:
            return cents
        marker = trim(get_cell(record, mapping, "sign")).upper()
        if marker in SIGN_NEGATIVE:
            return -abs(cents)
        if marker in SIGN_POSITIVE:
            return abs(cents)
        return None
    debit = get_cell(record, mapping, "debit")
    credit = get_cell(record, mapping, "credit")
    has_debit, has_credit = trim(debit) != "", trim(credit) != ""
    if has_debit == has_credit:
        return None
    cents = parse_amount(credit if has_credit else debit, decimal)
    if cents is None:
        return None
    return abs(cents) if has_credit else -abs(cents)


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
    records = parse_csv(text, delimiter)

    header = find_header(records, options)
    if header is None:
        return {"error": "no_header"}
    header_row, mapping = header

    # SPEC: preamble counts only non-empty records before the header;
    # skippedEmpty counts every empty record of the file.
    preamble = sum(1 for r in records[:max(header_row, 0)] if not is_empty(r))
    skipped_empty = sum(1 for r in records if is_empty(r))
    data_rows = [(index + 1, record) for index, record in enumerate(records)
                 if index > header_row and not is_empty(record)]

    if ("sign" not in mapping and "amount" in mapping and header_row >= 0
            and options.get("mapping") is None):
        index = mapping["amount"] + 1
        head = records[header_row]
        if index < len(head) and trim(head[index]) == "":
            values = [trim(r[index]).upper() for _, r in data_rows
                      if index < len(r)]
            values = [v for v in values if v]
            if values and all(v in ("S", "H") for v in values):
                mapping["sign"] = index

    date_order = options.get("dateOrder")
    date_ambiguous = False
    if date_order not in ("DMY", "MDY", "YMD"):
        date_order, date_ambiguous = detect_date_order(
            [get_cell(r, mapping, "date") for _, r in data_rows])

    decimal = options.get("decimal")
    if decimal not in (",", "."):
        fields = ["amount"] if "amount" in mapping else ["debit", "credit"]
        decimal = detect_decimal(
            [get_cell(r, mapping, f) for _, r in data_rows for f in fields])

    base_currency = (options.get("baseCurrency") or "EUR").upper()
    rules = options.get("rules") or []

    rows = []
    seen_keys = set()
    pair_candidates = []  # (row, upper text) of valid non-reversal rows
    for line, record in data_rows:
        date = parse_date(get_cell(record, mapping, "date"), date_order)
        cents = row_amount(record, mapping, decimal)
        raw_text = get_cell(record, mapping, "text")
        payer = get_cell(record, mapping, "payer")
        if cents is not None and cents > 0 and trim(payer) != "":
            raw_text = payer
        description, inj_text = clean_text(raw_text)
        purpose, inj_purpose = clean_text(get_cell(record, mapping, "purpose"))
        inj = inj_text | inj_purpose
        currency = trim(get_cell(record, mapping, "currency"))
        currency = currency.upper().replace("€", "EUR")

        errors = []
        if date is None:
            errors.append("date_invalid")
        if cents is None:
            errors.append("amount_invalid")
        elif cents == 0:
            errors.append("amount_zero")
        if currency and currency != base_currency:
            errors.append("currency")

        haystack = (description + " " + purpose).upper()

        dup = 0
        if date is not None and cents is not None:
            key = (date, cents, haystack)
            if key in seen_keys:
                dup = 1
            seen_keys.add(key)

        row = {"line": line, "date": date, "cents": cents,
               "text": description, "purpose": purpose, "cat": "",
               "rate": None, "net": None, "status": "ok", "dup": dup,
               "inj": inj, "codes": [], "pairLine": None}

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
            rule = match_rule(rules, haystack, cents)
            if rule is None:
                no_rule = True
            else:
                row["cat"] = rule.get("cat") or ""
                if rule.get("rate") is not None:
                    row["rate"] = rule["rate"]
                    row["net"] = net_amount(cents, rule["rate"])

        warnings = []
        if dup:
            warnings.append("dup")
        if reversal:
            warnings.append("reversal")
        if no_rule:
            warnings.append("no_rule")
        if inj:
            warnings.append("formula_char")
        if date_ambiguous:
            warnings.append("date_ambiguous")

        row["codes"] = errors + warnings
        row["status"] = "error" if errors else "review" if warnings else "ok"
        if date is None:
            row["rawDate"] = get_cell(record, mapping, "date")
        if cents is None:
            row["rawAmount"] = (get_cell(record, mapping, "amount")
                                + (" | " + get_cell(record, mapping, "sign") if "sign" in mapping else "")
                                if "amount" in mapping
                                else get_cell(record, mapping, "debit") + " | " + get_cell(record, mapping, "credit"))
        rows.append(row)

    good = [r for r in rows if r["status"] != "error"]
    totals = {
        "read": len(rows),
        "ok": sum(1 for r in rows if r["status"] == "ok"),
        "review": sum(1 for r in rows if r["status"] == "review"),
        "error": sum(1 for r in rows if r["status"] == "error"),
        "dup": sum(r["dup"] for r in rows),
        "income": sum(r["cents"] for r in good if r["cents"] > 0),
        "expense": -sum(r["cents"] for r in good if r["cents"] < 0),
    }
    return {"delimiter": delimiter, "dateOrder": date_order,
            "decimal": decimal, "dateAmbiguous": date_ambiguous,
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
