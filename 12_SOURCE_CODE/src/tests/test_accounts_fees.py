"""Several accounts, foreign currency and fee rows: engine, reference oracle and transfer formats."""
import base64
import json
import subprocess
from pathlib import Path


from test_engine_differential import NODE, js, same  # noqa: F401  (js is a fixture)

SRC = Path(__file__).resolve().parents[1]
PAYPAL = ("Datum;Name;Brutto;Gebühr;Währung\n"
          "02.03.2026;Kunde A;100,00;-2,49;EUR\n"
          "03.03.2026;Kunde B;50,00;0,00;USD\n").encode("utf-8")
BANK = "Datum;Betrag;Name;Eigenes Konto\n02.03.2026;10,00;A;DE11 Giro\n02.03.2026;10,00;A;DE22 Tagesgeld\n".encode("utf-8")


def test_account_and_rate_are_reported_per_row(js):  # noqa: F811 - pytest fixture
    r = same(js, BANK, {"rules": []})
    assert [x["account"] for x in r["rows"]] == ["DE11 Giro", "DE22 Tagesgeld"]
    r = same(js, BANK, {"rules": [], "account": "Geschäft"})
    assert {x["account"] for x in r["rows"]} == {"Geschäft"}
    r = same(js, PAYPAL, {"rules": [], "fxRates": {"USD": 0.9}})
    usd = r["rows"][1]
    assert (usd["cents"], usd["origCur"], usd["origCents"], usd["fxRate"]) == (4500, "USD", 5000, 0.9)
    assert r["rows"][0]["fxRate"] is None


def test_fee_column_stays_a_warning_by_default(js):  # noqa: F811 - pytest fixture
    r = same(js, PAYPAL, {"rules": [], "fxRates": {"USD": 0.9}})
    assert len(r["rows"]) == 2
    assert "fee" in r["rows"][0]["codes"]
    assert r["totals"]["expense"] == 0


def test_fee_can_be_booked_as_its_own_row(js):  # noqa: F811 - pytest fixture
    o = {"rules": [], "fxRates": {"USD": 0.9}, "feeRows": True, "feeCategory": "Gebühren", "feeLabel": "Gebühr"}
    r = same(js, PAYPAL, o)
    assert len(r["rows"]) == 3
    main, fee = r["rows"][0], r["rows"][1]
    assert "fee" not in main["codes"] and "fee_split" in main["codes"]
    assert (fee["cents"], fee["cat"], fee["status"], fee["line"]) == (-249, "Gebühren", "ok", main["line"])
    assert fee["text"] == "Gebühr: Kunde A" and fee["codes"] == ["fee_row"] and fee["key"] == main["key"] + "|fee"
    assert r["totals"]["expense"] == 249 and r["totals"]["read"] == 2
    again = same(js, PAYPAL, dict(o, known=[x["key"] for x in r["rows"]]))
    assert [x["dup"] for x in again["rows"]] == [1, 1, 1]


def test_foreign_currency_fee_is_converted(js):  # noqa: F811 - pytest fixture
    data = "Datum;Name;Brutto;Gebühr;Währung\n02.03.2026;K;100,00;-3,00;USD\n".encode("utf-8")
    r = same(js, data, {"rules": [], "fxRates": {"USD": 0.9}, "feeRows": True})
    fee = r["rows"][1]
    assert (fee["cents"], fee["origCents"], fee["origCur"]) == (-270, -300, "USD")
    assert fee["status"] == "review" and "no_rule" in fee["codes"]


def test_tsv_and_xlsx_carry_account_and_currency():
    script = """
const E=require('./engine/engine.js'),X=require('./engine/export.js');
const r=E.run(Buffer.from(process.argv[1],'base64'),{rules:[],fxRates:{USD:0.9},account:'PayPal'});
process.stdout.write(JSON.stringify({tsv:X.toTSV(r,'de',false),head:X.labels.de.head,issues:X.toIssuesCSV(r,'en')}));
"""
    out = json.loads(subprocess.check_output([NODE, "-e", script, base64.b64encode(PAYPAL).decode()], cwd=SRC))
    lines = [x.split("\t") for x in out["tsv"].split("\r\n")]
    assert all(len(x) == 14 for x in lines) and len(out["head"]) == 14
    assert lines[0][10:] == ["PayPal", "", "", ""]
    assert lines[1][10:] == ["PayPal", "50,00", "USD", "0,9"]
    assert out["issues"].splitlines()[0].count(";") == 13
