"""Tests for engine/reference_import.py.

Every expected value was worked out by hand from IMPORT_ENGINE_SPEC.md.
"""

import json
import subprocess
import sys
from pathlib import Path

import pytest

ENGINE_DIR = Path(__file__).resolve().parents[1] / "engine"
sys.path.insert(0, str(ENGINE_DIR))

from reference_import import run  # noqa: E402

HEAD = "Datum;Betrag;Name;Verwendungszweck\n"


def imp(body, options=None, head=HEAD):
    return run((head + body).encode("utf-8"), options)


def row(body, options=None, head=HEAD):
    return imp(body, options, head)["rows"][0]


def amount(value, options=None):
    """Cents of a single amount cell, comma decimal unless overridden."""
    opts = {"decimal": ",", **(options or {})}
    return row(f'02.01.2024;"{value}";A;B\n', opts)["cents"]


def date(value, options=None):
    return row(f'"{value}";1,00;A;B\n', options)["date"]


# ------------------------------------------------------------- decoding

SAMPLE = HEAD + "02.01.2024;1,00;Müller;x\n"


@pytest.mark.parametrize("data", [
    SAMPLE.encode("utf-8"),
    b"\xef\xbb\xbf" + SAMPLE.encode("utf-8"),
    b"\xff\xfe" + SAMPLE.encode("utf-16-le"),
    b"\xfe\xff" + SAMPLE.encode("utf-16-be"),
    SAMPLE.encode("cp1252"),
], ids=["utf8", "utf8bom", "utf16le", "utf16be", "cp1252"])
def test_decoding(data):
    result = run(data)
    assert result["rows"][0]["text"] == "Müller"
    assert result["headerRow"] == 0


def test_cp1252_euro_sign():
    data = (HEAD + "02.01.2024;5,00 €;A;B\n").encode("cp1252")
    assert run(data)["rows"][0]["cents"] == 500


def test_nul_characters_removed():
    assert row("02.01.2024;1\x000,00;A\x00B;x\n")["cents"] == 1000
    assert row("02.01.2024;1,00;A\x00B;x\n")["text"] == "AB"


# ------------------------------------------------------------- CSV

def test_quotes_delimiter_newline_and_doubled_quote():
    r = row('02.01.2024;1,00;"a;b ""c""\nd";x\n')
    assert r["text"] == 'a;b "c" d'


def test_quote_inside_field_is_literal():
    assert row('02.01.2024;1,00;5" Rohr;x\n')["text"] == '5" Rohr'


def test_unterminated_quote_aborts_instead_of_merging():
    result = imp('02.01.2024;1,00;A;"rest;\n03.01.2024;2,00')
    assert result == {"error": "broken_quote", "line": 2}

@pytest.mark.parametrize("eol", ["\n", "\r\n", "\r"])
def test_line_ends(eol):
    text = eol.join(["Datum;Betrag", "02.01.2024;1,00", "03.01.2024;2,00", ""])
    result = run(text.encode())
    assert [r["cents"] for r in result["rows"]] == [100, 200]
    assert result["skippedEmpty"] == 0


def test_empty_lines_counted_and_line_numbers_are_physical():
    result = imp("\n02.01.2024;1,00;\"x\ny\";z\n ; ; ; \n03.01.2024;1,00;a;b\n")
    assert result["skippedEmpty"] == 2
    assert [r["line"] for r in result["rows"]] == [3, 6]


# ------------------------------------------------------------- delimiter

@pytest.mark.parametrize("sep", [";", "\t", ",", "|"])
def test_delimiter_detected(sep):
    text = sep.join(["Date", "Amount", "Name"]) + "\n" + \
        sep.join(["2024-01-02", "5", "x"]) + "\n"
    result = run(text.encode())
    assert result["delimiter"] == sep
    assert result["rows"][0]["cents"] == 500


def test_semicolon_wins_over_decimal_commas():
    assert imp("02.01.2024;1,00;A;B\n")["delimiter"] == ";"


def test_delimiter_tie_on_score_prefers_more_cells():
    # both ";" and "," give 2 records; "," yields 3 cells, ";" only 2
    result = run(b"Datum,Betrag,a;b\n2024-01-02,5,c;d\n")
    assert result["delimiter"] == ","


def test_no_delimiter_defaults_to_semicolon_and_no_header():
    assert run(b"hello\nworld\n") == {"error": "no_header"}
    assert run(b"") == {"error": "no_header"}


def test_delimiter_option():
    result = run(b"Datum|Betrag\n2024-01-02|1\n", {"delimiter": "|"})
    assert result["delimiter"] == "|"


# ------------------------------------------------------------- header

def test_preamble_and_header_row():
    text = "Konto;123\n\nStand heute\nBuchungstag;Betrag (EUR)\n02.01.2024;3,50\n"
    result = run(text.encode())
    assert (result["headerRow"], result["preamble"],
            result["skippedEmpty"]) == (3, 2, 1)
    assert result["rows"][0]["line"] == 5
    assert result["rows"][0]["cents"] == 350


def test_synonym_list_order_beats_column_order():
    # "buchungstag" precedes "wertstellung"; "name" (payee) precedes "buchungstext" (booking type)
    text = ("Wertstellung;Buchungstag;Name;Buchungstext;Umsatz\n"
            "01.02.2024;15.01.2024;N;T;1,00\n")
    r = run(text.encode())["rows"][0]
    assert (r["date"], r["text"]) == ("2024-01-15", "N")


def test_header_normalisation():
    text = " Buchungs-Tag ;BETRAG €;Begünstigter/Zahlungspflichtiger;Währung\n" \
           "13.01.2024;1,00;Z;EUR\n"
    r = run(text.encode())["rows"][0]
    assert (r["text"], r["cents"], r["status"]) == ("Z", 100, "review")


def test_header_beyond_30_non_empty_records_is_not_found():
    text = "x;y\n" * 30 + "Datum;Betrag\n02.01.2024;1\n"
    assert run(text.encode()) == {"error": "no_header"}
    text = "x;y\n" * 29 + "Datum;Betrag\n02.01.2024;1\n"
    assert run(text.encode())["headerRow"] == 29


def test_header_needs_amount_like_column():
    assert run(b"Datum;Name\n02.01.2024;x\n") == {"error": "no_header"}


def test_mapping_without_header():
    result = run(b"x;02.01.2024;7,00\n", {"mapping": {"date": 1, "amount": 2}})
    assert (result["headerRow"], result["preamble"]) == (-1, 0)
    r = result["rows"][0]
    assert (r["line"], r["date"], r["cents"], r["text"]) == \
        (1, "2024-01-02", 700, "")


def test_header_row_option():
    text = b"A;B\nDatum;Betrag\n02.01.2024;1\n"
    assert run(text, {"headerRow": 1})["preamble"] == 1
    assert run(text, {"headerRow": 0}) == {"error": "no_header"}


# ------------------------------------------------------------- dates

@pytest.mark.parametrize("value, expected", [
    ("29.02.2024", "2024-02-29"),
    ("29.02.2023", None),
    ("29.02.2000", "2000-02-29"),
    ("29.02.2100", None),
    ("31.04.2024", None),
    ("31.12.2100", "2100-12-31"),
    ("01.01.1990", "1990-01-01"),
    ("31.12.1989", None),
    ("01.01.2101", None),
    ("5.3.24", "2024-03-05"),
    ("15/03/2024", "2024-03-15"),
    ("15-03-2024", "2024-03-15"),
    ("15.03/2024", None),
    ("15.03.024", None),
    ("15.03.4", None),
    ("015.03.2024", None),
    ("2024-3-5", "2024-03-05"),
    ("20240229", "2024-02-29"),
    ("20230229", None),
    (" 15.03.2024 12:30:00", "2024-03-15"),
    ("2024-03-15T08:00:00Z", "2024-03-15"),
    ("", None),
    ("yesterday", None),
])
def test_date_forms(value, expected):
    assert date(value, {"dateOrder": "DMY"}) == expected


def test_detect_dmy_from_first_part():
    result = imp("13/01/2024;1;A;B\n02/01/2024;1;A;B\n")
    assert (result["dateOrder"], result["dateAmbiguous"]) == ("DMY", False)


def test_detect_mdy_from_second_part():
    result = imp("01/02/2024;1;A;B\n01/13/2024;1;A;B\n")
    assert result["dateOrder"] == "MDY"
    assert [r["date"] for r in result["rows"]] == ["2024-01-02", "2024-01-13"]


def test_dotted_dates_are_dmy():
    result = imp("01.02.2024;1;A;B\n")
    assert (result["dateOrder"], result["dateAmbiguous"]) == ("DMY", False)
    assert result["rows"][0]["date"] == "2024-02-01"


def test_slash_dates_are_ambiguous():
    result = imp("01/02/2024;1;A;B\n")
    assert (result["dateOrder"], result["dateAmbiguous"]) == ("DMY", True)
    r = result["rows"][0]
    assert r["codes"] == ["no_rule", "date_ambiguous"]
    assert r["status"] == "review"


def test_only_iso_dates_give_ymd():
    result = imp("2024-01-02;1;A;B\n")
    assert (result["dateOrder"], result["dateAmbiguous"]) == ("YMD", False)


def test_date_order_option_is_not_ambiguous():
    result = imp("01/02/2024;1;A;B\n", {"dateOrder": "MDY"})
    assert result["dateAmbiguous"] is False
    assert result["rows"][0]["date"] == "2024-01-02"


# ------------------------------------------------------------- amounts

@pytest.mark.parametrize("value, cents", [
    ("1.234,56", 123456),
    ("1234,5", 123450),
    ("-12,00", -1200),
    ("12,00-", -1200),
    ("12,00+", 1200),
    ("+7", 700),
    ("\u22123,10", -310),
    ("(4,20)", -420),
    ("100,00 S", -10000),
    ("100,00 h", 10000),
    ("1.000 €", 100000),
    ("eur 5,00", 500),
    ("CHF 1'234,00", 123400),
    ("1\u00a0234,00", 123400),
    (",5", 50),
    ("-,05", -5),
    ("0,29", 29),
    ("1.000.000.000.000,00", 10**14),
    ("1.000.000.000.000,01", None),
    ("12,345", None),
    ("1.23,00", None),
    ("1234.567", None),
    ("5,", None),
    ("-5-", None),
    ("(-5)", None),
    ("5 SH", None),
    ("abc", None),
    ("", None),
])
def test_german_amounts(value, cents):
    assert amount(value) == cents


@pytest.mark.parametrize("value, cents", [
    ("1,234.56", 123456),
    ("$-1,000", -100000),
    ("£.5", 50),
    ("USD 2.05", 205),
    ("1.234,56", None),
])
def test_english_amounts(value, cents):
    assert amount(value, {"decimal": "."}) == cents


@pytest.mark.parametrize("cells, decimal", [
    (["1.50", "2.25", "3,00"], "."),
    (["1.50", "3,00"], ","),
    (["1.234"], ","),
    (["1,234"], "."),
    (["1234"], ","),
    (["(1.50)"], "."),
])
def test_decimal_detection(cells, decimal):
    body = "".join(f'02.01.2024;"{c}";A;B\n' for c in cells)
    assert imp(body)["decimal"] == decimal


def test_debit_credit_columns():
    head = "Datum;Soll;Haben\n"
    body = ("02.01.2024;5,00;\n02.01.2024;;7,00\n02.01.2024;-3,00;\n"
            "02.01.2024;1,00;1,00\n02.01.2024;;\n")
    result = imp(body, head=head)
    assert [r["cents"] for r in result["rows"]] == [-500, 700, -300, None, None]
    assert result["rows"][3]["codes"] == ["sign_conflict"]


# ------------------------------------------------------------- text / injection

def test_whitespace_collapsed():
    r = row('02.01.2024;1;"  A \t B\r\n  C  ";x\n')
    assert (r["text"], r["inj"]) == ("A B C", 0)


@pytest.mark.parametrize("raw, cleaned", [
    ("=1+1", "· =1+1"),
    ("+49", "· +49"),
    ("-x", "· -x"),
    ("@cmd", "· @cmd"),
    ("\tabc", "· abc"),
    ("\rabc", "· abc"),
])
def test_formula_injection(raw, cleaned):
    r = row(f'02.01.2024;1;"{raw}";x\n')
    assert (r["text"], r["inj"]) == (cleaned, 1)
    assert r["codes"] == ["no_rule", "formula_char"]


def test_injection_in_purpose_and_leading_space_is_safe():
    r = row("02.01.2024;1;A;=x\n")
    assert (r["purpose"], r["inj"]) == ("· =x", 1)
    r = row("02.01.2024;1; =x;y\n")
    assert (r["text"], r["inj"]) == ("=x", 0)


# ------------------------------------------------------------- errors

def test_error_order():
    head = "Datum;Betrag;Währung\n"
    r = row("31.02.2024;x;USD\n", head=head)
    assert r["codes"] == ["date_invalid", "amount_invalid", "currency"]
    assert (r["date"], r["cents"], r["status"]) == (None, None, "error")
    r = row("02.01.2024;0,00;usd\n", head=head)
    assert r["codes"] == ["amount_zero", "currency"]
    assert r["cents"] == 0


def test_currency_symbol_and_base_currency():
    head = "Datum;Betrag;Currency\n"
    assert row("02.01.2024;1;€\n", head=head)["status"] == "review"
    assert row("02.01.2024;1;usd\n", {"baseCurrency": "USD"},
               head)["status"] == "review"
    assert row("02.01.2024;1;\n", head=head)["status"] == "review"


# ------------------------------------------------------------- duplicates

def test_duplicates():
    result = imp("02.01.2024;1,00;Abc;x\n02.01.2024;1,00;ABC;X\n"
                 "02.01.2024;1,00;abc;x\n03.01.2024;1,00;Abc;x\n")
    assert [r["dup"] for r in result["rows"]] == [0, 1, 1, 0]
    assert result["rows"][1]["codes"] == ["dup", "no_rule"]
    assert result["totals"]["dup"] == 2
    assert result["totals"]["income"] == 400  # duplicates still summed


def test_duplicate_among_error_rows_with_valid_date_and_amount():
    result = imp("02.01.2024;0;A;B\n02.01.2024;0;A;B\n")
    assert result["rows"][1]["codes"] == ["amount_zero", "dup"]


def test_invalid_rows_are_never_duplicates():
    result = imp("x;1;A;B\nx;1;A;B\n")
    assert [r["dup"] for r in result["rows"]] == [0, 0]


# ------------------------------------------------------------- reversals

def test_reversal_pairs_with_most_recent():
    result = imp("02.01.2024;-10,00;Shop;a\n03.01.2024;-10,00;SHOP;b\n"
                 "04.01.2024;10,00;shop;Storno\n05.01.2024;10,00;shop;Storno 2\n")
    assert [r["pairLine"] for r in result["rows"]] == [5, 4, 3, 2]
    assert result["rows"][2]["codes"] == ["reversal", "no_rule"]
    assert result["rows"][0]["codes"] == ["no_rule"]


@pytest.mark.parametrize("word", [
    "storno", "Rückbuchung", "Rueckbuchung", "Rücklastschrift",
    "RUECKLASTSCHRIFT", "Reversal", "chargeback",
])
def test_reversal_words(word):
    assert "reversal" in row(f"02.01.2024;1;A;{word}\n")["codes"]


def test_reversal_needs_same_text_and_opposite_amount():
    result = imp("02.01.2024;-10,00;Shop;a\n03.01.2024;10,00;Other;Storno\n"
                 "04.01.2024;9,99;Shop;Storno\n05.01.2024;-10,00;Shop;Storno\n")
    assert [r["pairLine"] for r in result["rows"]] == [None] * 4


def test_reversal_does_not_pair_with_error_or_later_rows():
    result = imp("x;-10;Shop;a\n03.01.2024;10;Shop;Storno\n"
                 "04.01.2024;-10;Shop;a\n")
    assert [r["pairLine"] for r in result["rows"]] == [None] * 3


# ------------------------------------------------------------- rules

RULES = [
    {"kw": "", "scope": "both", "cat": "never", "rate": None},
    {"kw": "miete", "scope": "in", "cat": "Mieteinnahme", "rate": None},
    {"kw": "miete", "scope": "out", "cat": "Miete", "rate": 0.19},
    {"kw": "büro", "scope": "", "cat": "Büro", "rate": 0.07},
]


def test_rule_scope_and_net():
    result = imp("02.01.2024;500,00;Miete;x\n02.01.2024;-119,00;x;MIETE Mai\n"
                 "02.01.2024;-10,00;BÜRO GmbH;x\n", {"rules": RULES})
    got = [(r["cat"], r["rate"], r["net"], r["status"]) for r in result["rows"]]
    # 1000 / 1.07 = 934.58 -> 935
    assert got == [("Mieteinnahme", None, None, "ok"),
                   ("Miete", 0.19, 10000, "ok"),
                   ("Büro", 0.07, 935, "ok")]


def test_first_rule_wins():
    rules = [{"kw": "a", "scope": "both", "cat": "1", "rate": None},
             {"kw": "a", "scope": "both", "cat": "2", "rate": None}]
    assert row("02.01.2024;1;a;b\n", {"rules": rules})["cat"] == "1"


def test_net_rounds_half_up():
    rules = [{"kw": "a", "scope": "both", "cat": "c", "rate": 1}]
    # 5 cents / 2 = 2.5 -> 3
    assert row("02.01.2024;-0,05;a;b\n", {"rules": rules})["net"] == 3


def test_keyword_may_span_text_and_purpose():
    rules = [{"kw": "foo bar", "scope": "both", "cat": "c", "rate": 0}]
    r = row("02.01.2024;2,00;x foo;bar y\n", {"rules": rules})
    assert (r["cat"], r["net"]) == ("c", 200)


def test_error_rows_get_no_category():
    r = row("x;-1;Miete;b\n", {"rules": RULES})
    assert (r["cat"], r["rate"], r["net"], r["codes"]) == \
        ("", None, None, ["date_invalid"])


# ------------------------------------------------------------- totals / shape

def test_totals():
    rules = [{"kw": "ok", "scope": "both", "cat": "c", "rate": None}]
    result = imp("02.01.2024;100,10;ok;1\n02.01.2024;-40,05;ok;2\n"
                 "02.01.2024;-0,95;other;3\nbad;999,00;ok;4\n"
                 "02.01.2024;0;ok;5\n", {"rules": rules})
    assert result["totals"] == {"read": 5, "ok": 2, "review": 1, "error": 2,
                                "dup": 0, "income": 10010, "expense": 4100,
                                "checkedIncome": 10010, "checkedExpense": 4100}


def test_full_result_shape():
    assert imp("02.01.2024;-1,50;A;B\n", {"lang": "en"}) == {
        "delimiter": ";", "dateOrder": "DMY", "decimal": ",",
        "dateAmbiguous": False, "dateConflict": False,
        "capacityWarning": False, "headerRow": 0, "preamble": 0,
        "skippedEmpty": 0,
        "rows": [{"line": 2, "date": "2024-01-02", "cents": -150, "text": "A",
                  "purpose": "B", "cat": "", "rate": None, "net": None,
                  "status": "review", "dup": 0, "inj": 0,
                  "codes": ["no_rule"], "pairLine": None,
                  "key": "|2024-01-02|-150|A B", "origCur": "", "origCents": None, "fxRate": None, "account": ""}],
        "totals": {"read": 1, "ok": 0, "review": 1, "error": 0, "dup": 0,
                   "income": 0, "expense": 150,
                   "checkedIncome": 0, "checkedExpense": 150},
    }


def test_header_only_file():
    result = imp("")
    assert result["rows"] == []
    assert (result["dateOrder"], result["decimal"]) == ("YMD", ",")


def test_cli(tmp_path):
    source = tmp_path / "in.csv"
    source.write_bytes(HEAD.encode() + "02.01.2024;1,00;Ä;x\n".encode())
    done = subprocess.run(
        [sys.executable, str(ENGINE_DIR / "reference_import.py"), str(source),
         '{"baseCurrency": "EUR"}'],
        capture_output=True, check=True)
    assert json.loads(done.stdout.decode("utf-8"))["rows"][0]["text"] == "Ä"


# Bank layouts reported by the independent review
def _rows(text):
    return run(text.encode("utf-8"), {})["rows"]


def test_separate_debit_credit_marker_column():
    rows = _rows("Datum;Betrag;Soll/Haben;Buchungstext\n01.02.2026;12,00;S;Miete\n02.02.2026;5,00;H;Kunde\n03.02.2026;5,00;?;x\n")
    assert [r["cents"] for r in rows] == [-1200, 500, None]


def test_unnamed_marker_column_next_to_amount():
    rows = _rows("Buchungstag;Umsatz; ;Buchungstext\n01.02.2026;12,00;S;Miete\n02.02.2026;5,00;H;Kunde\n")
    assert [r["cents"] for r in rows] == [-1200, 500]


def test_payee_wins_over_booking_type():
    rows = _rows("Buchungstag;Buchungstext;Beguenstigter/Zahlungspflichtiger;Betrag\n01.02.2026;KARTENZAHLUNG;REWE;-5,00\n01.02.2026;KARTENZAHLUNG;ALDI;-5,00\n")
    assert [(r["text"], r["dup"]) for r in rows] == [("REWE", 0), ("ALDI", 0)]


def test_payer_used_for_incoming_payments():
    rows = _rows("Buchungsdatum;Zahlungspflichtige*r;Zahlungsempfänger*in;Betrag (€)\n01.02.2026;Kunde AG;Ich;10,00\n02.02.2026;Ich;Vermieter;-10,00\n")
    assert [r["text"] for r in rows] == ["Kunde AG", "Vermieter"]


def test_english_and_gross_amount_headers():
    assert _rows("Date,Payee,Amount (EUR)\n2026-02-01,A,1.00\n")[0]["cents"] == 100
    assert _rows("Datum;Name;Brutto\n01.02.2026;A;1,00\n")[0]["cents"] == 100
