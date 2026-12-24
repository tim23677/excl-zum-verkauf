"""Tests for engine/reference_import.py (V6).

Every expected value was worked out by hand from IMPORT_ENGINE_SPEC.md.
"""

import json
import subprocess
import sys
import time
from pathlib import Path

import pytest

ENGINE_DIR = Path(__file__).resolve().parents[1] / "engine"
sys.path.insert(0, str(ENGINE_DIR))

from reference_import import run  # noqa: E402

HEAD = "Datum;Betrag;Name;Verwendungszweck\n"
ID_HEAD = "Datum;Betrag;Name;Verwendungszweck;Transaktions-ID;Bankreferenz\n"
RESULT_KEYS = {
    "format", "delimiter", "dateOrder", "decimal", "decimalMixed", "dateAmbiguous",
    "dateMixed", "dateChoices", "encoding", "warnings", "signConvention", "headerRow", "preamble", "skippedEmpty", "lines", "lineCheck",
    "currencyAssumed", "pending", "balances", "rows", "totals"}
ROW_KEYS = {
    "line", "date", "valueDate", "cents", "cur", "orig", "text", "purpose", "cat",
    "rate", "net", "status", "dup", "dupOf", "inj", "codes", "pairLine", "id", "e2e",
    "ref", "account", "iban", "ruleNo", "batch"}
ALL = [{"kw": "a", "cat": "Cat", "rate": 0.19}]  # matches every text with an "a"


def imp(body, options=None, head=HEAD):
    return run((head + body).encode("utf-8"), options)


def rows(body, options=None, head=HEAD):
    return imp(body, options, head)["rows"]


def cell(value, options=None, head="Datum;Betrag;Name\n"):
    """The row of one amount cell, decimal comma unless overridden."""
    value = value.replace('"', '""')
    return rows(f'02.01.2024;"{value}";abc\n',
                {"decimal": ",", "rules": ALL, **(options or {})}, head)[0]


def errors(row):
    return row["codes"] if row["status"] == "error" else []


def known(**changes):
    return {"account": "", "date": "2024-01-02", "cents": -1000, "text": "Shop",
            "purpose": "Kauf", "id": "", "e2e": "", "ref": "", **changes}


# ----------------------------------------------- result shape and decoding

def test_result_has_every_key():
    result = imp("02.01.2024;1,00;a;b\n")
    assert set(result) == RESULT_KEYS
    assert set(result["rows"][0]) == ROW_KEYS
    assert json.loads(json.dumps(result)) == result


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "utf-16", "cp1252"])
def test_encodings(encoding):
    data = (HEAD + "02.01.2024;5,00 €;Müller;Miete\n").encode(encoding)
    row = run(data)["rows"][0]
    assert (row["text"], row["cents"], row["cur"]) == ("Müller", 500, "EUR")


def test_utf16_big_endian_and_nul():
    data = b"\xfe\xff" + (HEAD + "02.01.2024;5,00;A\0B;c\n").encode("utf-16-be")
    assert run(data) == {"error": "encoding_invalid"}, "a NUL character is damage and is never dropped"
    assert run(data.replace(b"\0A\0\0\0B", b"\0A\0B"))["rows"][0]["text"] == "AB"


def test_lone_cr_normalises_all_line_ends():
    result = run(b"Datum;Betrag;Name\r02.01.2024;1,00;a\r\n03.01.2024;2,00;b\r")
    assert [r["line"] for r in result["rows"]] == [2, 3]
    assert result["lines"] == 3


@pytest.mark.parametrize("data", [b"", b"\n\n", b"foo;bar\n1;2\n"])
def test_no_header(data):
    assert run(data) == {"error": "no_header"}


# --------------------------------------------------- CSV faults, line numbers

def test_unclosed_quote_costs_one_line_only():
    result = imp('02.01.2024;1,00;"open;x\n03.01.2024;2,00;b;y\n04.01.2024;3,00;c;z\n')
    first, second, third = result["rows"]
    assert first["codes"] == ["csv_quote"]
    assert first["raw"] == '02.01.2024;1,00;"open;x'
    assert (first["date"], first["cents"], first["cur"]) == (None, None, "")
    assert (second["cents"], third["cents"]) == (200, 300)
    assert result["lineCheck"] is True


def test_text_after_closing_quote_is_a_fault():
    assert rows('02.01.2024;1,00;"a"b;x\n')[0]["codes"] == ["csv_quote"]


def test_stray_quotes_that_swallow_a_transaction():
    # The quote opened in line 2 is closed in line 3, a transaction of its own.
    got = rows('02.01.2024;1,00;"a;x\n03.01.2024;2,00;b";y\n')
    assert got[0]["codes"] == ["csv_multiline"]
    assert (got[1]["line"], got[1]["cents"], got[1]["text"]) == (3, 200, 'b"')


@pytest.mark.parametrize("start, fault", [
    ("20240103;", True), ('"03.01.2024";', True), ("03.01.2024 x", True),
    ("Rechnung 03.01.2024;", False), ("202401031;", False), ("03.01.2024x", False)])
def test_continuation_line_that_looks_like_a_record(start, fault):
    # A leading quote is doubled so that it stays inside the quoted cell.
    start = start.replace('"', '""')
    got = rows(f'02.01.2024;1,00;a;"p\n{start} q"\n')
    assert (got[0]["codes"] == ["csv_multiline"]) is fault


def test_multi_line_field():
    result = imp('02.01.2024;1,00;a;"Zeile 1\n  Zeile 2"\n03.01.2024;2,00;b;c\n')
    assert result["rows"][0]["purpose"] == "Zeile 1 Zeile 2"
    assert result["rows"][1]["line"] == 4
    assert (result["lines"], result["lineCheck"]) == (4, True)


@pytest.mark.parametrize("line_count, ok", [(50, True), (51, False)])
def test_record_length_limit(line_count, ok):
    body = '02.01.2024;1,00;a;"' + "x\n" * (line_count - 1) + 'x"\n'
    got = rows(body, {"delimiter": ";"})
    assert (got[0]["codes"] != ["csv_quote"]) is ok
    assert len(got) == (1 if ok else 51)


def test_doubled_and_inner_quotes():
    got = rows('02.01.2024;1,00;"a ""b"" c";5" Rohr\n')[0]
    assert (got["text"], got["purpose"]) == ('a "b" c', '5" Rohr')


def test_raw_is_cut_at_500_characters():
    assert len(rows('02.01.2024;1,00;"' + "x" * 600 + "\n")[0]["raw"]) == 500


def test_preamble_empty_lines_and_line_check():
    result = run(b"Konto 4711\n\n;;\nDatum;Betrag;Name\n\n02.01.2024;1,00;a\n",
                 {"delimiter": ";"})
    assert (result["headerRow"], result["preamble"], result["skippedEmpty"]) == (3, 1, 3)
    assert (result["lines"], result["lineCheck"]) == (6, True)
    assert result["rows"][0]["line"] == 6


@pytest.mark.parametrize("delimiter", [";", ",", "\t", "|"])
def test_delimiter_detection(delimiter):
    lines = [["Date", "Amount", "Name"], ["2024-01-02", "1.50", "a"]]
    result = run("\n".join(delimiter.join(c) for c in lines).encode())
    assert result["delimiter"] == delimiter
    assert result["rows"][0]["cents"] == 150


# -------------------------------------------------------- header and columns

def test_row_width():
    got = rows("02.01.2024;1,00;a;b;extra\n02.01.2024;1,00;a;b; \n02.01.2024\n"
               "02.01.2024;1,00\n", {"delimiter": ";"})
    assert [errors(r) for r in got] == [["csv_columns"], [], ["csv_columns"], []]
    assert got[0]["raw"] == "02.01.2024;1,00;a;b;extra"


@pytest.mark.parametrize("header, currency", [
    ("Betrag (EUR)", "EUR"), ("Betrag in €", "EUR"), ("Umsatz in CHF", "CHF"),
    ("Amount USD", "USD")])
def test_header_currency(header, currency):
    row = cell("5,00", head=f"Datum;{header};Name\n")
    assert row["cur"] == currency
    assert errors(row) == ([] if currency == "EUR" else ["currency"])


def test_exact_header_name_beats_name_with_currency():
    assert rows("02.01.2024;1,00;2,00\n", head="Datum;Betrag EUR;Betrag\n"
                )[0]["cents"] == 200


def test_given_mapping_without_header():
    result = run(b"02.01.2024;x;7,00\n",
                 {"mapping": {"date": 0, "text": 1, "amount": 2}})
    assert (result["headerRow"], result["rows"][0]["cents"]) == (-1, 700)
    assert result["rows"][0]["text"] == "x"


def test_unnamed_sign_column():
    result = imp("02.01.2024;5,00;S;a\n03.01.2024;6,00;H;b\n",
                 head="Datum;Betrag;;Name\n")
    assert result["signConvention"] == "marker"
    assert [r["cents"] for r in result["rows"]] == [-500, 600]
    other = imp("02.01.2024;5,00;S;a\n03.01.2024;6,00;x;b\n",
                head="Datum;Betrag;;Name\n")
    assert other["signConvention"] == "signed"


# -------------------------------------------------------------------- dates

@pytest.mark.parametrize("value, expected", [
    ("29.02.2024", "2024-02-29"), ("29.02.2023", None), ("1.2.24", "2024-02-01"),
    ("2024-1-2", "2024-01-02"), ("20240102", "2024-01-02"), ("01.02-2024", None),
    ("02.01.2024 13:45", "2024-01-02"), ("2024-01-02T10:00:00", "2024-01-02"),
    ("31.12.1989", None), ("31.12.2100", "2100-12-31"), ("", None)])
def test_dates(value, expected):
    row = rows(f'"{value}";1,00;a;b\n', {"dateOrder": "DMY"})[0]
    assert row["date"] == expected
    assert row.get("rawDate") == (value if expected is None else None)


@pytest.mark.parametrize("values, order, ambiguous, first", [
    (["01/02/2024", "13/02/2024"], "DMY", False, "2024-02-01"),
    (["01/02/2024", "02/13/2024"], "MDY", False, "2024-01-02"),
    (["01/02/2024"], "DMY", True, "2024-02-01"),
    (["01.02.2024"], "DMY", False, "2024-02-01"),
    (["2024-02-01"], "YMD", False, "2024-02-01")])
def test_date_order(values, order, ambiguous, first):
    result = imp("".join(f"{v};1,00;a;b\n" for v in values))
    assert (result["dateOrder"], result["dateAmbiguous"]) == (order, ambiguous)
    assert result["rows"][0]["date"] == first
    assert ("date_ambiguous" in result["rows"][0]["codes"]) is ambiguous


def test_given_date_order_is_never_ambiguous():
    result = imp("01/02/2024;1,00;a;b\n", {"dateOrder": "MDY"})
    assert result["dateAmbiguous"] is False
    assert result["rows"][0]["date"] == "2024-01-02"


def test_value_date_is_optional_information():
    got = rows("02.01.2024;03.01.2024;1,00\n02.01.2024;99.01.2024;1,00\n",
               head="Buchungstag;Valuta;Betrag\n")
    assert [(r["valueDate"], errors(r)) for r in got] == [("2024-01-03", []), ("", [])]


# ------------------------------------------------------------ number formats

@pytest.mark.parametrize("value, cents", [
    ("1.234,56", 123456), ("1 234,56", 123456), ("1'234,56", 123456), (",5", 50),
    ("-5", -500), ("5,00-", -500), ("−7,10", -710), ("(12,00)", -1200),
    ("12,00 S", -1200), ("12,00 H", 1200), ("-12,00 S", -1200), ("+ 3,00 €", 300),
    ("1000000000000", 10**14)])
def test_readable_amounts(value, cents):
    row = cell(value)
    assert (row["cents"], errors(row)) == (cents, [])


@pytest.mark.parametrize("value", [
    "", "abc", "12.34,56", "1,234", "5,", "--5", "-5-", "(5", "(-5)", "5 S S", "S 5",
    "5,00 EUR 3", "1000000000000,01", "5 Euros", "12 XYZ", "5 EURS"])
def test_unreadable_amounts(value):
    row = cell(value)
    assert (row["cents"], row["codes"]) == (None, ["amount_invalid"])
    assert row["rawAmount"] == value


@pytest.mark.parametrize("values, decimal, mixed", [
    (["1,234.50", "3.10"], ".", False), (["1.234,50"], ",", False),
    (["1.50", "2,50", "3,50"], ",", True), (["1.234"], ",", False),
    (["1,234"], ".", False), (["12"], ",", False),
    (["Ref 1.50 / 2", "1,20"], ",", False)])
def test_decimal_detection(values, decimal, mixed):
    result = imp("".join(f'02.01.2024;"{v}";a;b\n' for v in values))
    assert (result["decimal"], result["decimalMixed"]) == (decimal, mixed)


# --------------------------------------------------------------- currencies

@pytest.mark.parametrize("value, currency", [
    ("5,00 USD", "USD"), ("usd 5,00", "USD"), ("US$ 5,00", "USD"), ("£5,00", "GBP"),
    ("Fr. 5,00", "CHF"), ("5,00 zł", "PLN"), ("CHF 5,00 CHF", "CHF")])
def test_foreign_currency_in_cell(value, currency):
    row = cell(value)
    assert (row["cur"], row["cents"], row["orig"]) == (currency, 500, None)
    assert row["codes"] == ["currency"]


@pytest.mark.parametrize("value", ["5,00 EUR", "5,00 €", "Euro 5,00", "EUR 5,00 €"])
def test_base_currency_in_cell(value):
    row = cell(value)
    assert (row["cur"], row["status"]) == ("EUR", "ok")


def test_currency_assumed_is_counted():
    result = imp("02.01.2024;5,00;a;b\n02.01.2024;6,00 EUR;a;b\n",
                 {"baseCurrency": "CHF"})
    assert result["currencyAssumed"] == 1
    assert [r["cur"] for r in result["rows"]] == ["CHF", "EUR"]
    assert errors(result["rows"][1]) == ["currency"]


def test_cell_naming_two_currencies():
    row = cell("5,00 USD EUR")
    assert (row["cents"], row["cur"], row["codes"]) == (None, "", ["currency_conflict"])


@pytest.mark.parametrize("amount, currency, code", [
    ("5,00 USD", "EUR", "currency_conflict"), ("-5,00", "Taler", "currency_unknown"),
    ("5,00 $", "", "currency_ambiguous"), ("5,00 $", "EUR", "currency_ambiguous"),
    ("5,00", "kr", "currency_ambiguous"), ("5,00 $", "CAD", "currency"),
    ("5,00 €", "Euro", None)])
def test_currency_column_against_cell(amount, currency, code):
    row = rows(f"02.01.2024;{amount};{currency}\n", head="Datum;Betrag;Währung\n")[0]
    assert errors(row) == ([code] if code else [])
    assert abs(row["cents"]) == 500


def test_header_currency_against_cell():
    row = cell("5,00 USD", head="Datum;Betrag EUR;Name\n")
    assert (row["codes"], row["cents"]) == (["currency_conflict"], 500)


def test_symbol_map_decides():
    row = cell("5,00 $", {"symbolMap": {"$": "USD"}, "rates": {"USD": "0.92"}})
    assert (row["cur"], row["orig"], row["cents"]) == ("USD", 500, 460)
    assert row["codes"] == ["converted"]


@pytest.mark.parametrize("value, rate, orig, cents", [
    ("-0,50 USD", "0.99", -50, -50),  # 49.5 rounds half up in magnitude
    ("0,50 USD", "0.99", 50, 50), ("10,00 USD", "0.92345678", 1000, 923)])
def test_conversion(value, rate, orig, cents):
    row = cell(value, {"rates": {"USD": rate}})
    assert (row["orig"], row["cents"], row["status"]) == (orig, cents, "review")


@pytest.mark.parametrize("rate", ["0", "-1", "0,92", "abc", "0.123456789", ""])
def test_unusable_rate_counts_as_none(rate):
    assert cell("5,00 USD", {"rates": {"USD": rate}})["codes"] == ["currency"]


def test_conversion_to_zero():
    row = cell("0,01 VND", {"rates": {"VND": "0.00004"}})
    assert (row["codes"], row["cents"], row["orig"]) == (["amount_zero"], 0, 1)


# --------------------------------------------------------- sign conventions

@pytest.mark.parametrize("value", ["-5,00 H", "(5,00) H", "+5,00 S"])
def test_sign_against_suffix(value):
    row = cell(value)
    assert (row["cents"], row["codes"]) == (None, ["sign_conflict"])


def test_invert():
    assert cell("5,00", {"invert": True})["cents"] == -500
    row = rows("02.01.2024;5,00;H\n", {"invert": True}, "Datum;Betrag;Soll/Haben\n")[0]
    assert row["cents"] == 500


@pytest.mark.parametrize("amount, marker, cents, code", [
    ("5,00", "Soll", -500, None), ("5,00", "cr", 500, None), ("-5,00", "D", -500, None),
    ("-5,00", "H", None, "sign_conflict"), ("5,00 S", "H", None, "sign_conflict"),
    ("5,00", "", None, "sign_invalid"), ("5,00", "X", None, "sign_invalid"),
    ("x", "X", None, "amount_invalid"), ("-0,00", "H", 0, "amount_zero")])
def test_marker_column(amount, marker, cents, code):
    row = rows(f"02.01.2024;{amount};{marker}\n", {"delimiter": ";"},
               "Datum;Betrag;S/H\n")[0]
    assert (row["cents"], errors(row)) == (cents, [code] if code else [])
    if cents is None:
        assert row["rawAmount"] == f"{amount} | {marker}"


@pytest.mark.parametrize("debit, credit, cents, code", [
    ("5,00", "", -500, None), ("-5,00", "", -500, None), ("", "5,00", 500, None),
    ("5,00", "0,00", -500, None), ("0,00", "5,00", 500, None),
    ("0,00", "0,00", 0, "amount_zero"), ("0,00", "", 0, "amount_zero"),
    ("", "", None, "amount_invalid"), ("5,00", "6,00", None, "amount_invalid"),
    ("+5,00", "", None, "sign_conflict"), ("5,00 H", "", None, "sign_conflict"),
    ("", "-5,00", None, "sign_conflict"), ("", "(5,00)", None, "sign_conflict"),
    ("5,00", "abc", None, "amount_invalid")])
def test_debit_credit_columns(debit, credit, cents, code):
    result = imp(f"02.01.2024;{debit};{credit};a\n", head="Datum;Soll;Haben;Name\n")
    row = result["rows"][0]
    assert result["signConvention"] == "debit_credit"
    assert (row["cents"], errors(row)) == (cents, [code] if code else [])
    if cents is None:
        assert row["rawAmount"] == f"{debit} | {credit}"


# --------------------------------------------------------------------- rows

def test_error_order_and_error_rows_carry_only_errors():
    row = rows("x;0,00 USD;=Storno;b\n")[0]
    assert row["codes"] == ["date_invalid", "amount_zero", "currency"]
    assert (row["inj"], row["text"], row["cat"], row["dup"]) == (1, "· =Storno", "", 0)


def test_payer_replaces_text_for_income_only():
    got = rows("02.01.2024;5,00;Ich;Kunde\n02.01.2024;-5,00;Shop;Ich\n"
               "02.01.2024;5,00;Bank;\n",
               head="Datum;Betrag;Empfänger;Zahlungspflichtiger\n")
    assert [r["text"] for r in got] == ["Kunde", "Shop", "Bank"]


@pytest.mark.parametrize("value", ["=1+1", "+49", "-x", "@a", "\tT"])
def test_formula_protection(value):
    row = rows(f"02.01.2024;1,00;{value};a\n", {"delimiter": ";", "rules": ALL})[0]
    assert (row["text"], row["inj"]) == ("· " + value.strip(), 1)
    assert row["codes"] == ["formula_char"]


def test_capacity_ignores_duplicates():
    body = "02.01.2024;1,00;a;x;1;\n" * 2 + "02.01.2024;2,00;a;y;2;\n" \
           "02.01.2024;3,00;a;z;3;\n"
    got = rows(body, {"maxRows": 2, "rules": ALL}, ID_HEAD)
    assert [r["status"] for r in got] == ["ok", "dup", "ok", "error"]
    assert (got[3]["codes"], got[3]["cents"], got[3]["cat"]) == (["capacity"], 300, "")


# --------------------------------------------------------------- duplicates

def test_same_id_same_content():
    got = rows("02.01.2024;-10,00;a;x;T1;\n02.01.2024;-10,00;b;y;t1;\n",
               {"rules": ALL}, ID_HEAD)
    assert got[0]["dup"] == 0
    assert (got[1]["dup"], got[1]["status"], got[1]["dupOf"]) == (2, "dup", {"line": 2})
    assert got[1]["codes"] == ["dup_id", "no_rule"]


def test_same_id_other_amount_is_a_conflict():
    got = rows("02.01.2024;-10,00;a;x;T1;\n02.01.2024;-11,00;a;x;T1;\n"
               "02.01.2024;-11,00;a;x;T1;\n", {"rules": ALL}, ID_HEAD)
    # The first occurrence stays the reference, so the third conflicts as well.
    assert [r["codes"] for r in got] == [[], ["id_conflict"], ["id_conflict"]]
    assert [r["dup"] for r in got] == [0, 0, 0]


def test_different_ids_are_never_duplicates():
    got = rows("02.01.2024;-10,00;a;x;T1;\n02.01.2024;-10,00;a;x;T2;\n",
               {"rules": ALL}, ID_HEAD)
    assert [r["status"] for r in got] == ["ok", "ok"]


def test_same_content_without_id_is_only_possible():
    got = rows("02.01.2024;-10,00;a;x\n02.01.2024;-10,00;A;X\n", {"rules": ALL})
    assert (got[1]["dup"], got[1]["codes"]) == (1, ["dup_possible"])
    assert (got[1]["status"], got[1]["dupOf"]) == ("review", {"line": 2})


@pytest.mark.parametrize("missing", ["NOTPROVIDED", "nonref", "Nicht angegeben"])
def test_placeholder_ids_count_as_missing(missing):
    line = f"02.01.2024;-10,00;a;x;{missing};{missing}\n"
    assert rows(line * 2, {"rules": ALL}, ID_HEAD)[1]["codes"] == ["dup_possible"]


def test_known_id():
    options = {"known": [known(id="T1"), known(id="T2", cents=-999)]}
    got = rows("02.01.2024;-10,00;a;x;T1;\n02.01.2024;-10,00;a;x;T2;\n", options, ID_HEAD)
    assert [(r["codes"][0], r["dupOf"]) for r in got] == [
        ("dup_id", {"known": 0}), ("id_conflict", {"known": 1})]


def test_reference_counts_only_against_known():
    line = "02.01.2024;-10,00;{};x;;R1\n"
    same_file = rows(line.format("a") + line.format("b"), None, ID_HEAD)
    assert [r["dup"] for r in same_file] == [0, 0]
    got = rows(line.format("a") + line.format("b"), {"known": [known(ref="r1")]}, ID_HEAD)
    assert [r["dup"] for r in got] == [2, 0]
    assert (got[0]["codes"][0], got[0]["dupOf"]) == ("dup_ref", {"known": 0})


def test_repeated_import_is_counted():
    options = {"known": [known(), known(cents=5), known(id="X")]}
    got = rows("02.01.2024;-10,00;Shop;Kauf\n" * 4, options)
    assert [r["dupOf"] for r in got] == [{"known": 0}, {"known": 2}, {"known": 0}, {"line": 4}]
    assert [r["codes"][0] for r in got] == [
        "dup_repeat", "dup_repeat", "dup_possible", "dup_possible"]


def test_reference_and_repeat_share_the_used_entry():
    options = {"known": [known(ref="R1")]}
    got = rows("02.01.2024;-10,00;Shop;Kauf;;R1\n02.01.2024;-10,00;Shop;Kauf;;\n",
               options, ID_HEAD)
    assert [r["dup"] for r in got] == [2, 1]  # the entry is used up, so the second row is a question


def test_known_with_other_purpose_is_possible():
    options = {"known": [known(purpose="Kauf 1"), known(purpose="Kauf 2")]}
    got = rows("02.01.2024;-10,00;SHOP;Kauf\n", options)[0]
    assert (got["codes"][0], got["dup"], got["dupOf"]) == ("dup_possible", 1, {"known": 0})


def test_duplicates_need_the_same_account():
    options = {"known": [known(account="DE1")]}
    line = "02.01.2024;-10,00;Shop;Kauf\n"
    assert rows(line, {**options, "account": "DE2"})[0]["dup"] == 0
    assert rows(line, options)[0]["dup"] == 1  # the file names no account: a question
    assert rows(line, {**options, "account": "de1"})[0]["dup"] == 2


@pytest.mark.parametrize(("name", "dup"), [
    ("Bergmann Technik GmbH", 1), ("BERGMANN", 1), ("Berg", 0), ("Bergmann Technik AG", 0)])
def test_shortened_names_of_another_export(name, dup):
    options = {"known": [known(text="Bergmann Technik GmbH", purpose="other")]}
    line = f"02.01.2024;-10,00;{name};x;NEW;\n"
    assert rows(line, options, ID_HEAD)[0]["dup"] == dup
    both = {"known": [known(text="Bergmann Technik GmbH", id="OLD")]}
    assert rows(line, both, ID_HEAD)[0]["dup"] == 0  # two ids are two transactions


def test_turnover_limit_refuses_rows():
    text = "02.01.2024;-10,00;a;x\n02.01.2024;5,00;b;x\n02.01.2024;1,00;c;x\n"
    got = rows(text, {"maxSum": 1100})
    assert [r["codes"][0] for r in got] == ["no_rule", "sum_too_large", "no_rule"]


def test_converted_amount_beyond_the_limit():
    got = rows("02.01.2024;900000000000,00 USD;a;x\n", {"rates": {"USD": "2"}})[0]
    assert (got["codes"], got["orig"]) == (["amount_too_large"], None)


def test_error_rows_take_no_part_in_duplicates():
    got = rows("x;-10,00;Shop;Kauf\n" * 2)
    assert [r["codes"] for r in got] == [["date_invalid"]] * 2


# ---------------------------------------------------- reversals, rules, net

def test_reversal_pairs_with_most_recent_unpaired_row():
    got = rows("02.01.2024;-10,00;Shop;1\n03.01.2024;-10,00;Shop;2\n"
               "04.01.2024;10,00;shop;Storno\n05.01.2024;10,00;SHOP;Rückbuchung\n"
               "06.01.2024;10,00;Shop;Storno 3\n")
    assert [r["pairLine"] for r in got] == [5, 4, 3, 2, None]
    assert ["reversal" in r["codes"] for r in got] == [False, False, True, True, True]


@pytest.mark.parametrize("cents, rate, net", [
    ("119,00", 0.19, 10000), ("-107,00", 0.07, 10000), ("0,01", 0.19, 1),
    ("1,00", 0, 100), ("0,03", 0.2, 3)])  # 3 / 1.2 = 2.5 rounds up
def test_net(cents, rate, net):
    row = cell(cents, {"rules": [{"kw": "a", "cat": "C", "rate": rate}]})
    assert (row["net"], row["rate"], row["status"]) == (net, rate, "ok")


@pytest.mark.parametrize("rate", [
    -0.01, 0.31, 10**400, float("nan"), float("inf"), "0.19", True])
def test_invalid_tax_rate(rate):
    row = cell("1,00", {"rules": [{"kw": "a", "cat": "C", "rate": rate}]})
    assert (row["cat"], row["rate"], row["net"]) == ("C", None, None)
    assert row["codes"] == ["rate_invalid"]


def test_max_rate_option():
    rule = [{"kw": "a", "cat": "C", "rate": 0.5}]
    assert cell("1,50", {"rules": rule, "maxRate": 0.5})["net"] == 100
    assert cell("1,50", {"rules": rule, "maxRate": 7})["codes"] == ["rate_invalid"]


def test_first_matching_rule_and_scope():
    rules = [{"kw": " ", "cat": "blank", "rate": 0}, {"kw": "a", "scope": "in", "cat": "In", "rate": 0},
             {"kw": " ABC ", "scope": "out", "cat": "Out", "rate": 0},
             {"kw": "zzz", "scope": "both", "cat": "No", "rate": 0}]
    income, expense = cell("1,00", {"rules": rules}), cell("-1,00", {"rules": rules})
    assert (income["cat"], income["ruleNo"]) == ("In", 2)
    assert (expense["cat"], expense["ruleNo"]) == ("Out", 3)


def test_empty_category_is_no_rule():
    row = cell("1,00", {"rules": [{"kw": "a", "cat": " ", "rate": 0}]})
    assert (row["codes"], row["ruleNo"]) == (["no_rule"], 1)


# ------------------------------------------------------------------- totals

def test_totals():
    result = imp("02.01.2024;100,00;a;1;T1;\n03.01.2024;-30,00;a;2;T2;\n"
                 "03.01.2024;-30,00;a;2;T2;\n04.01.2024;-5,00;x;3;;\n"
                 "04.01.2024;-5,00;x;3;;\nfoo;7,00;a;4;;\n", {"rules": ALL}, ID_HEAD)
    assert result["totals"] == {
        "read": 6, "ok": 2, "review": 2, "error": 1, "dup": 1, "possible": 1,
        "income": 10000, "expense": 4000, "net": 6000, "dupSum": -3000}


def test_large_file_is_not_quadratic():
    options = {"known": [known()] * 20000}
    body = '02.01.2024;-10,00;Shop;Kauf\n02.01.2024;1,00;"open;x\n' * 20000
    start = time.perf_counter()
    totals = imp(body, options)["totals"]
    assert (totals["dup"], totals["error"]) == (20000, 20000)
    assert time.perf_counter() - start < 30


# --------------------------------------------------------------------- camt

def entry(amount="10.00", mark="CRDT", extra="", details="", currency="EUR",
          status="<Sts>BOOK</Sts>"):
    return (f'<Ntry><Amt Ccy="{currency}">{amount}</Amt><CdtDbtInd>{mark}</CdtDbtInd>'
            f"{status}<BookgDt><Dt>2024-01-02</Dt></BookgDt>"
            f"<ValDt><DtTm>2024-01-03T00:00:00</DtTm></ValDt>{extra}"
            f"<NtryDtls>{details}</NtryDtls></Ntry>")


def detail(name="Kunde", amount="", purpose="Rechnung", party="Dbtr"):
    return (f"<TxDtls><Refs><EndToEndId>E1</EndToEndId></Refs>{amount}"
            f"<RltdPties><{party}><Nm>{name}</Nm></{party}><{party}Acct><Id><IBAN>DE99"
            f"</IBAN></Id></{party}Acct></RltdPties>"
            f"<RmtInf><Ustrd>{purpose}</Ustrd><Ustrd>Teil 2</Ustrd></RmtInf></TxDtls>")


def balance(code, amount, mark="CRDT"):
    return (f"<Bal><Tp><CdOrPrtry><Cd>{code}</Cd></CdOrPrtry></Tp>"
            f'<Amt Ccy="EUR">{amount}</Amt><CdtDbtInd>{mark}</CdtDbtInd></Bal>')


def camt(*content, prolog=""):
    return run((f'<?xml version="1.0" encoding="UTF-8"?>{prolog}'
                '<Document xmlns="urn:iso:std:iso:20022:tech:xsd:camt.053.001.02">'
                "<BkToCstmrStmt><Stmt><Acct><Id><IBAN>DE11</IBAN></Id></Acct>"
                + "".join(content)
                + "</Stmt></BkToCstmrStmt></Document>").encode())


def test_camt_entry_and_balance():
    result = camt(balance("OPBD", "100.00"), balance("CLBD", "85.00"),
                  entry(details=detail()), entry("25.00", "DBIT"),
                  entry(status="<Sts><Cd>PDNG</Cd></Sts>"))
    assert set(result) == RESULT_KEYS
    assert (result["format"], result["signConvention"], result["delimiter"]) == (
        "camt", "camt", "")
    assert (result["pending"], result["lines"], result["headerRow"]) == (1, 0, -1)
    first, second = result["rows"]
    assert (first["date"], first["valueDate"], first["cents"], first["cur"]) == (
        "2024-01-02", "2024-01-03", 1000, "EUR")
    assert (first["text"], first["purpose"], first["e2e"], first["iban"]) == (
        "Kunde", "Rechnung Teil 2", "E1", "DE99")
    assert (first["account"], first["batch"], first["line"]) == ("DE11", 1, 1)
    assert (second["cents"], second["batch"], second["line"]) == (-2500, 0, 2)
    assert result["balances"] == [
        {"account": "DE11", "open": 10000, "close": 8500, "sum": -1500, "ok": True}]


@pytest.mark.parametrize("second, amounts, refs", [
    ("6.00", [400, 600], ["R/1", "R/2"]), ("7.00", [1000], ["R"])])
def test_camt_batch_is_split_only_when_the_sum_fits(second, amounts, refs):
    parts = [detail(name, f'<AmtDtls><TxAmt><Amt Ccy="EUR">{a}</Amt></TxAmt></AmtDtls>')
             for name, a in (("A", "4.00"), ("B", second))]
    got = camt(entry(extra="<AcctSvcrRef>R</AcctSvcrRef>", details="".join(parts)))["rows"]
    assert [r["cents"] for r in got] == amounts
    assert [r["ref"] for r in got] == refs
    assert {r["batch"] for r in got} == {2}


def test_camt_reversal_keeps_direction():
    got = camt(entry(mark="DBIT", extra="<RvslInd>true</RvslInd>"))["rows"][0]
    assert (got["cents"], "reversal" in got["codes"]) == (-1000, True)


def test_camt_foreign_currency_and_bad_balance():
    result = camt(balance("OPBD", "1.00", "DBIT"), balance("CLBD", "10.00"),
                  entry(currency="USD"))
    assert result["rows"][0]["codes"] == ["currency"]
    assert result["balances"][0]["ok"] is False


def test_camt_refusals():
    doctype = '<!DOCTYPE x [<!ENTITY a "b">]>'
    assert camt(prolog=doctype) == {"error": "xml_forbidden"}
    assert run(b"<Document><BkToCstmrStmt>") == {"error": "xml_invalid"}


# -------------------------------------------------------------------- mt940

MT940 = """:20:STMT
:25:10020030/1234567
:60F:C231229EUR100,00
:61:2401020102C50,00NTRFNONREF//B1
:86:166?00GUTSCHRIFT?20EREF+E77?21SVWZ+Rechnung 4711?31DE99?32Kunde ?33GmbH
:61:2312310102DR30,5NDDTNONREF
:86:Miete Januar
:61:240103RC10,00NTRFNONREF
:61:240103RD5,NTRFNONREF
:62F:C240103EUR114,50
-
"""


@pytest.mark.parametrize("line_end", ["\n", "\r\n"])
def test_mt940(line_end):
    result = run(MT940.replace("\n", line_end).encode())
    got = result["rows"]
    assert (result["format"], result["signConvention"]) == ("mt940", "mt940")
    assert [r["cents"] for r in got] == [5000, -3050, -1000, 500]
    assert [r["date"] for r in got] == ["2024-01-02", "2024-01-02", "2024-01-03", "2024-01-03"]
    assert got[1]["valueDate"] == "2023-12-31"  # booked in the following year
    first = got[0]
    assert (first["text"], first["purpose"], first["e2e"], first["ref"], first["iban"]) == (
        "Kunde GmbH", "Rechnung 4711", "E77", "B1", "DE99")
    assert got[1]["purpose"] == "Miete Januar"
    assert ["reversal" in r["codes"] for r in got] == [False, False, True, True]
    # 100 + 50 - 30.50 - 10 + 5 = 114.50
    assert result["balances"] == [{"account": "10020030/1234567", "open": 10000,
                                   "close": 11450, "sum": 1450, "ok": True}]


def test_mt940_unreadable_amount():
    result = run(MT940.replace("C50,00", "C50.00").encode())
    assert result["rows"][0]["codes"] == ["amount_invalid"]
    assert result["balances"][0]["ok"] is False


# ---------------------------------------------------------------------- ofx

def ofx(*transactions):
    return run(("OFXHEADER:100\n\n<OFX><BANKMSGSRSV1><STMTTRNRS><STMTRS><CURDEF>USD\n"
                "<BANKACCTFROM><ACCTID>42\n</BANKACCTFROM><BANKTRANLIST>\n"
                + "".join(f"<STMTTRN>{t}</STMTTRN>\n" for t in transactions)
                + "</BANKTRANLIST></STMTRS></STMTTRNRS></BANKMSGSRSV1></OFX>").encode(),
               {"baseCurrency": "USD"})


def test_ofx():
    item = ("<TRNTYPE>DEBIT\n<DTPOSTED>20240102120000[-5:EST]\n<TRNAMT>-12.50\n"
            "<FITID>F1\n<NAME>A &amp; B\n<MEMO>Lunch\n")
    result = ofx(item, item, "<DTPOSTED>20240103<TRNAMT>+7.00<FITID>F2<NAME>C")
    got = result["rows"]
    assert (result["format"], result["balances"]) == ("ofx", [])
    assert (got[0]["date"], got[0]["cents"], got[0]["cur"]) == ("2024-01-02", -1250, "USD")
    assert (got[0]["text"], got[0]["purpose"], got[0]["id"], got[0]["account"]) == (
        "A & B", "Lunch", "F1", "42")
    assert (got[1]["codes"][0], got[1]["dupOf"]) == ("dup_id", {"line": 1})
    assert (got[2]["cents"], got[2]["line"]) == (700, 3)


# ---------------------------------------------------------------------- cli

def test_command_line(tmp_path):
    path = tmp_path / "bank.csv"
    path.write_text(HEAD + "02.01.2024;1,00;Müller;b\n", "utf-8")
    done = subprocess.run([sys.executable, str(Path(__file__).with_name("reference_import.py")),
                           str(path), '{"baseCurrency": "CHF"}'],
                          capture_output=True, check=True)
    assert json.loads(done.stdout)["rows"][0]["cur"] == "CHF"
