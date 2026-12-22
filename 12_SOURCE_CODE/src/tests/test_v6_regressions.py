"""Regression tests for the V6 findings. Every case runs through the shipped engine.js AND the Python oracle."""
import pytest

from test_engine_differential import Bridge, ref, same

HEAD = "Datum;Betrag;Name;Verwendungszweck\n"


@pytest.fixture(scope="module")
def js():
    b = Bridge()
    yield b
    b.p.stdin.close()
    b.p.wait(10)


def run(js, body, head=HEAD, **options):
    return same(js, (head + body).encode("utf-8"), options)


def codes(res):
    return [r["codes"] for r in res["rows"]]


# --- CSV structure -----------------------------------------------------------

@pytest.mark.parametrize("body", [
    '01.02.2026;1,00;"A;x\n02.02.2026;2,00;B;y\n',                      # never closed
    '01.02.2026;1,00;"A;x\n02.02.2026;2,00;B";y\n03.02.2026;3,00;C;z\n',  # closed one booking later
])
def test_lost_quote_aborts_with_physical_line(js, body):
    assert run(js, body) == {"error": "broken_quote", "line": 2}


def test_recovery_keeps_every_following_booking(js):
    res = run(js, '01.02.2026;1,00;"A;x\n02.02.2026;2,00;B;y\n03.02.2026;3,00;C;z\n', recover=True)
    assert [r["status"] for r in res["rows"]] == ["error", "review", "review"]
    assert "broken_quote" in res["rows"][0]["codes"]
    assert [r["line"] for r in res["rows"]] == [2, 3, 4]


def test_legitimate_multiline_cell_is_kept(js):
    res = run(js, '01.02.2026;1,00;A;"line one\nline two"\n')
    assert res["totals"]["read"] == 1 and res["totals"]["error"] == 0


def test_text_after_closing_quote_is_an_error(js):
    assert "quote" in codes(run(js, '01.02.2026;1,00;"A"b;x\n'))[0]


@pytest.mark.parametrize("body", ["01.02.2026;1,00\n", "01.02.2026;1,00;A;x;surplus\n"])
def test_wrong_column_count_is_an_error(js, body):
    assert "columns" in codes(run(js, body))[0]


def test_trailing_empty_surplus_cells_are_fine(js):
    assert run(js, "01.02.2026;1,00;A;x;;\n")["totals"]["error"] == 0


# --- currency ----------------------------------------------------------------

@pytest.mark.parametrize("amount", ["100 USD", "100 usd", "$100", "£5,00", "100 SEK", "CHF 3,50", "¥900"])
def test_foreign_currency_inside_amount_is_rejected(js, amount):
    res = run(js, f"01.02.2026;{amount};A;x\n")
    assert "currency" in codes(res)[0]
    assert res["totals"]["income"] == 0


@pytest.mark.parametrize("amount", ["100 €", "EUR 100,00", "100,00 Euro".replace(" Euro", " EUR")])
def test_base_currency_inside_amount_is_accepted(js, amount):
    assert run(js, f"01.02.2026;{amount};A;x\n")["totals"]["error"] == 0


def test_contradicting_currency_column(js):
    res = run(js, "01.02.2026;100 USD;EUR\n", head="Datum;Betrag;Währung\n")
    assert "currency_conflict" in codes(res)[0]


def test_dollar_sign_with_usd_column_is_usd(js):
    res = run(js, "01.02.2026;$100;USD\n", head="Datum;Betrag;Währung\n")
    assert codes(res)[0] == ["currency"]


def test_explicit_rate_converts_and_keeps_original(js):
    row = run(js, "01.02.2026;-100 USD;A;x\n", fxRates={"USD": 0.9215})["rows"][0]
    assert (row["cents"], row["origCents"], row["origCur"]) == (-9215, -10000, "USD")
    assert "converted" in row["codes"] and row["status"] == "review"


@pytest.mark.parametrize("rate", [0, -1, "abc", None])
def test_unusable_rate_does_not_convert(js, rate):
    assert "currency" in codes(run(js, "01.02.2026;100 USD;A;x\n", fxRates={"USD": rate}))[0]


# --- signs -------------------------------------------------------------------

@pytest.mark.parametrize("amount,mark", [("-10,00", "H"), ("10,00-", "CR"), ("(10,00)", "+"), ("+10,00", "S"), ("10,00 H", "S")])
def test_contradicting_sign_is_not_silently_flipped(js, amount, mark):
    res = run(js, f"01.02.2026;{amount};{mark}\n", head="Datum;Betrag;Soll/Haben\n")
    assert codes(res)[0] == ["sign_conflict"] and res["rows"][0]["cents"] is None


@pytest.mark.parametrize("debit,credit,cents", [("0,00", "5,00", 500), ("5,00", "0,00", -500), ("", "5,00", 500), ("-5,00", "", -500)])
def test_debit_credit_with_zero_or_empty(js, debit, credit, cents):
    assert run(js, f"01.02.2026;{debit};{credit}\n", head="Datum;Soll;Haben\n")["rows"][0]["cents"] == cents


@pytest.mark.parametrize("debit,credit", [("5,00", "5,00"), ("", "-5,00")])
def test_debit_credit_contradiction(js, debit, credit):
    assert codes(run(js, f"01.02.2026;{debit};{credit}\n", head="Datum;Soll;Haben\n"))[0] == ["sign_conflict"]


# --- duplicates --------------------------------------------------------------

DUP = "01.02.2026;-9,90;Abo;x\n01.02.2026;-9,90;Abo;x\n"


def test_duplicates_are_excluded_from_checked_totals(js):
    t = run(js, DUP)["totals"]
    assert (t["expense"], t["checkedExpense"], t["dup"]) == (1980, 990, 1)


def test_manual_approval_of_a_real_identical_booking(js):
    res = run(js, DUP, approved=[3])
    assert res["totals"]["checkedExpense"] == 1980 and "dup_approved" in codes(res)[1]


def test_reimport_is_detected_through_the_register(js):
    keys = [r["key"] for r in run(js, DUP)["rows"]]
    res = run(js, DUP, known=keys)
    assert res["totals"]["dup"] == 2 and res["totals"]["checkedExpense"] == 0
    assert "dup_known" in codes(res)[0]


def test_accounts_are_kept_apart(js):
    keys = [r["key"] for r in run(js, DUP, account="A")["rows"]]
    assert run(js, DUP, account="B", known=keys)["totals"]["dup"] == 1


def test_transaction_ids_decide(js):
    head = "Datum;Betrag;Name;TransaktionsID\n"
    assert run(js, "01.02.2026;-1,00;A;T1\n01.02.2026;-1,00;A;T2\n", head=head)["totals"]["dup"] == 0
    assert run(js, "01.02.2026;-1,00;A;T1\n01.02.2026;-1,00;B;T1\n", head=head)["totals"]["dup"] == 1


# --- tax rates ---------------------------------------------------------------

@pytest.mark.parametrize("rate", [-1.0, -0.01, 1.01, "abc", "inf", "nan"])
def test_invalid_tax_rate_never_creates_a_valid_record(js, rate):
    res = run(js, "01.02.2026;100,00;Kunde;x\n", rules=[{"kw": "kunde", "cat": "c", "rate": rate}])
    assert codes(res)[0] == ["rate_invalid"] and res["totals"]["income"] == 0


@pytest.mark.parametrize("rate,net", [(0, 10000), (0.07, 9346), (0.19, 8403), (1, 5000)])
def test_valid_tax_rates(js, rate, net):
    assert run(js, "01.02.2026;100,00;Kunde;x\n", rules=[{"kw": "kunde", "cat": "c", "rate": rate}])["rows"][0]["net"] == net


# --- dates -------------------------------------------------------------------

def test_mixed_day_and_month_first_is_flagged(js):
    res = run(js, "13/01/2026;1,00;A;x\n01/14/2026;1,00;B;x\n")
    assert res["dateAmbiguous"] and res["dateConflict"]


@pytest.mark.parametrize("value,ok", [("29.02.2024", True), ("29.02.2026", False), ("31.04.2026", False), ("2026-12-31", True)])
def test_calendar_validity(js, value, ok):
    assert (run(js, f"{value};1,00;A;x\n")["rows"][0]["date"] is not None) is ok


# --- capacity and corrections ------------------------------------------------

def test_capacity_aborts_instead_of_truncating(js):
    body = "01.02.2026;1,00;A;x\n" * 5
    assert run(js, body, maxRows=4) == {"error": "too_many_rows", "rows": 5, "used": 0, "max": 4, "parts": 2}
    assert run(js, body, maxRows=10, used=6)["error"] == "too_many_rows"
    assert run(js, body, maxRows=6)["capacityWarning"] is True


def test_manual_correction_is_logged(js):
    res = run(js, "31.02.2026;-5,00 USD;A;x\n", overrides={"2": {"date": "2026-02-28", "amount": "-4,60"}})
    row = res["rows"][0]
    assert (row["date"], row["cents"], row["status"]) == ("2026-02-28", -460, "review")
    assert "corrected" in row["codes"]


def test_python_oracle_is_independent_module():
    assert ref.__file__.endswith("reference_import.py")


# --- findings of the independent review -------------------------------------

@pytest.mark.parametrize("body", [
    'DE1;01.02.2026;Miete "Feb;-500,00\nDE1;02.02.2026;"Rechnung 7;-600,00\nDE1;03.02.2026;Rg 8";-700,00\n',
    'DE1;01.02.2026;"Text;-5,00\nDE1;02.02.2026;Text;-6,00\nDE1;03.02.2026;24" Monitor;-7,00\n',
])
def test_lost_quote_with_account_in_first_column_aborts(js, body):
    assert run(js, body, head="Auftragskonto;Buchungstag;Verwendungszweck;Betrag\n")["error"] == "broken_quote"


def test_fee_is_reported_and_declined_or_pending_rows_are_not_booked(js):
    head = "Datum;Name;Status;Brutto;Gebühr;Transaktionscode\n"
    res = run(js, "01.02.2026;A;Abgeschlossen;100,00;-3,00;T1\n02.02.2026;B;Abgelehnt;50,00;0,00;T2\n"
                  "03.02.2026;C;Umsatz vorgemerkt;20,00;0,00;T3\n", head=head)
    assert "fee" in codes(res)[0] and res["rows"][0]["fee"] == -300
    assert [r["status"] for r in res["rows"]] == ["review", "error", "error"]
    assert "not_booked" in codes(res)[1] and "not_booked" in codes(res)[2]
    assert res["totals"]["income"] == 10000


def test_placeholder_transaction_id_is_ignored(js):
    head = "Datum;Betrag;Text;Bankreferenz\n"
    first = run(js, "01.01.2026;-50,00;Miete;NOTPROVIDED\n", head=head)
    res = run(js, "01.02.2026;-50,00;Strom;NOTPROVIDED\n", head=head, known=[first["rows"][0]["key"]])
    assert res["totals"]["dup"] == 0


def test_balance_lines_are_not_bookings(js):
    res = run(js, "01.02.2026;1000,00;Anfangssaldo;\n02.02.2026;5,00;A;x\n28.02.2026;995,00;Endsaldo;\n")
    assert res["totals"]["income"] == 500
    assert "balance_line" in codes(res)[0] and "balance_line" in codes(res)[2]


@pytest.mark.parametrize("name", ["Whg.", "WKZ"])
def test_short_currency_column_names(js, name):
    res = run(js, "01.02.2026;-100,00;USD\n", head=f"Buchungstag;Umsatz;{name}\n")
    assert "currency" in codes(res)[0]


def test_own_account_column_separates_identical_bookings(js):
    head = "Auftragskonto;Datum;Betrag;Text\n"
    res = run(js, "DE1;01.02.2026;-9,90;Entgelt\nDE2;01.02.2026;-9,90;Entgelt\n", head=head)
    assert res["totals"]["dup"] == 0
