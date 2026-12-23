"""Bank statements written by other people: sample files (ekiedev/fix-iso20022-samples) and an independent MT940 reader (wolph/mt940)."""
import random
from decimal import Decimal

import mt940
import pytest
from conftest import TOOLS

SAMPLES = TOOLS / "samples"
# file: (transactions, opening balance, closing balance) in cents, as printed in the README of the sample collection or in the file itself
EXPECTED = {
    "camt.053.001.02-statement.xml": (4, 2500000, 1951660),
    "camt.053.001.08-statement.xml": (6, 4821055, 5164015),
    "camt.053.001.08-converted-from-mt940.xml": (5, 4821055, 5164015),
    "mt940-german-structured-86.sta": (5, 4821055, 5164015),
    "mt940-slash-coded-86.sta": (3, 1520000, 1595025),
    "mt940-cntp-style-86.sta": (4, 845040, 961040),
}


def oracle(data):
    """(date, cents) of every transaction according to the independent reader. Reversals: RC lowers the balance, RD raises it."""
    return [(t.data["date"].isoformat(), int(t.data["amount"].amount * 100)) for t in mt940.parse(data.decode(), options=mt940.Options(reversal_sign=True))]


@pytest.mark.parametrize("name", EXPECTED)
def test_samples_are_read_completely(engine, name):
    res = engine((SAMPLES / name).read_bytes())
    count, start, end = EXPECTED[name]
    assert [r["status"] for r in res["rows"]].count("error") == 0
    assert len(res["rows"]) == count
    assert [(b["open"], b["close"], b["ok"]) for b in res["balances"]] == [(start, end, True)]
    assert start + sum(r["cents"] for r in res["rows"]) == end


@pytest.mark.parametrize("name", sorted(p.name for p in SAMPLES.glob("*.sta")))
def test_mt940_samples_match_the_independent_reader(engine, name):
    data = (SAMPLES / name).read_bytes()
    assert [(r["date"], r["cents"]) for r in engine(data)["rows"]] == oracle(data)


def test_same_statement_as_mt940_and_camt_gives_the_same_transactions(engine):
    a, b = (engine((SAMPLES / n).read_bytes())["rows"] for n in ("mt940-german-structured-86.sta", "camt.053.001.08-converted-from-mt940.xml"))
    assert [(r["date"], r["cents"]) for r in a] == [(r["date"], r["cents"]) for r in b]


@pytest.mark.parametrize("seed", range(20))
def test_random_mt940_matches_the_independent_reader(engine, seed):
    r = random.Random(seed)  # noqa: S311 - test data from a fixed seed
    balance, lines, total = r.randrange(10**7), [], 0
    for i in range(40):
        cents, mark = r.randrange(1, 10**8), r.choice(["C", "D", "RC", "RD"])
        total += cents if mark in ("C", "RD") else -cents
        day = f"{r.randrange(1, 13):02d}{r.randrange(1, 29):02d}"
        lines += [f":61:26{day}{day}{mark}{cents // 100},{cents % 100:02d}NTRFNONREF//R{i}", f":86:166?00GUTSCHRIFT?20SVWZ+Rechnung {i}?32Kunde {i}"]

    def money(v):
        return ("D" if v < 0 else "C") + "{}EUR" + f"{Decimal(abs(v)) / 100:.2f}".replace(".", ",")
    data = "\r\n".join([":20:T", ":25:DE02120300000000202051", ":28C:1/1", ":60F:" + money(balance).format("251231"), *lines, ":62F:" + money(balance + total).format("261231"), "-", ""]).encode()
    res = engine(data)
    assert [(x["date"], x["cents"]) for x in res["rows"]] == oracle(data)
    assert res["balances"][0]["ok"]


@pytest.mark.xfail(strict=True, reason="known gap: a structured creditor reference (Strd/CdtrRefInf/Ref) in CAMT is not taken over")
def test_camt_keeps_the_structured_creditor_reference(engine):
    data = (SAMPLES / "camt.053.001.08-statement.xml").read_bytes()
    assert b"RF18539007547034" in data
    assert "RF18539007547034" in str(engine(data)["rows"][0])


@pytest.mark.xfail(strict=True, reason="known gap: name and IBAN in slash-coded :86: fields (/NAME/, /IBAN/) stay in the purpose text")
def test_mt940_slash_codes_are_split(engine):
    row = engine((SAMPLES / "mt940-slash-coded-86.sta").read_bytes())["rows"][0]
    assert (row["text"], row["iban"]) == ("Example Trading GmbH", "DE89370400440532013000")
