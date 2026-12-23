"""Differential, property and fuzz tests: shipped engine.js against the independent Python oracle."""
import base64
import json
import random
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

SRC = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SRC / "engine"))
sys.path.insert(0, str(SRC / "tests"))
import reference_import as ref  # noqa: E402
from import_cases import Cases  # noqa: E402

NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="node not installed")

RULES = [{"kw": "kunde", "scope": "in", "cat": "Umsatz", "rate": 0.19}, {"kw": "miete", "scope": "out", "cat": "Miete", "rate": 0},
         {"kw": "a", "scope": "both", "cat": "A", "rate": 0.07}, {"kw": "gebühr", "scope": "", "cat": "Bank", "rate": None}]


class Bridge:
    def __init__(self):
        self.p = subprocess.Popen([NODE, str(SRC / "tests" / "engine_bridge.js")], stdin=subprocess.PIPE, stdout=subprocess.PIPE)

    def run(self, data, options):
        self.p.stdin.write((json.dumps({"data": base64.b64encode(data).decode(), "options": options}) + "\n").encode())
        self.p.stdin.flush()
        return json.loads(self.p.stdout.readline())


@pytest.fixture(scope="module")
def js():
    b = Bridge()
    yield b
    b.p.stdin.close()
    b.p.wait(10)


CURRENCY_ERRORS = {"currency_ambiguous", "currency_conflict", "currency_unknown"}


def normal(result):
    """Several currency problems in one row: both sides reject the row, the wording may differ."""
    result.pop("mapping", None)
    for row in result.get("rows", []):
        row["codes"] = ["currency_problem" if x in CURRENCY_ERRORS else x for x in row["codes"]]
    return result


def same(js, data, options=None):
    options = options or {"rules": RULES}
    a = normal(js.run(data, options))
    b = normal(json.loads(json.dumps(ref.run(data, options))))
    assert a == b
    return a


def invariants(res):
    if "error" in res:
        return
    t, rows = res["totals"], res["rows"]
    used = [r for r in rows if r["status"] in ("ok", "review")]
    assert res["lineCheck"]
    assert t["read"] == t["ok"] + t["review"] + t["error"] + t["dup"] == len(rows)
    assert t["income"] == sum(r["cents"] for r in used if r["cents"] > 0)
    assert t["expense"] == -sum(r["cents"] for r in used if r["cents"] < 0)
    assert all(r["codes"] for r in rows if r["status"] in ("error", "dup"))


@pytest.mark.parametrize("seed", range(6))
def test_random_files_of_all_formats_match(js, seed):
    cases = Cases(seed)
    for _ in range(1200):
        _, data, options = cases.next()
        if cases.R.random() < 0.35:       # second import: earlier rows are known
            earlier = ref.run(data, {"rules": []})
            options["known"] = [{k: r[k] for k in ("account", "date", "cents", "text", "purpose", "id", "e2e", "ref")}
                                for r in earlier.get("rows", []) if r["status"] != "error"]
            for k in options["known"]:    # sometimes the earlier import came from another format: other or no ids, account, shorter names
                if cases.R.random() < 0.3:
                    k[cases.R.choice(["id", "ref", "account"])] = cases.R.choice(["", "", "T1", "DE1"])
                if cases.R.random() < 0.2:
                    k["text"] = cases.R.choice([k["text"][:7], k["text"] + " GmbH", k["text"].upper(), "A|B"])
        invariants(same(js, data, options))


@pytest.mark.parametrize("seed", range(4))
def test_days_with_very_many_equal_amounts_match(js, seed):
    """Above 16 known entries of one day and amount the engine searches an index instead of the list: same answers, first entry of the list."""
    r = random.Random(seed)
    stem = ["MUSTER", "MUSTERM", "MUSTERMANN", "MUSTERMANN GMBH", "MUST", "", "ANDERE", "ANDERE FIRMA", "Z" * 40, "Z" * 41]

    def name():
        return r.choice(stem) + r.choice(["", "", "", " ", " A", "X", " KG"])

    for _ in range(120):
        known = [{"account": r.choice(["", "DE1", "de1", "DE2"]), "date": "2026-01-01", "cents": 500, "text": r.choice(["", "", "", "· ="]) + name(), "purpose": "alt",
                  "id": r.choice(["", "", "T1", "T2", "t3", "NONREF"]), "e2e": "", "ref": ""} for _ in range(r.randint(15, 90))]
        rows = [";".join(["01.01.2026", "5,00", name(), r.choice(["", "T1", "T3", "T9"]), r.choice(["", "DE1", "DE2", "DE3"]), r.choice(["", "", "E1", "E2"])]) for _ in range(40)]
        same(js, ("Datum;Betrag;Name;Transaktions-ID;Auftragskonto;End-to-End-ID\n" + "\n".join(rows)).encode(), {"rules": [], "known": known})


@pytest.mark.parametrize("seed", range(3))
def test_importing_the_same_file_twice_adds_nothing(js, seed):
    cases = Cases(1000 + seed)
    for _ in range(300):
        _, data, options = cases.next()
        options.pop("maxRows", None)      # rows refused by a limit the first time may fit the second time
        options.pop("maxSum", None)
        first = js.run(data, options)
        if "error" in first:
            continue
        rows = [r for r in first["rows"] if r["status"] in ("ok", "review")]
        options["known"] = [{k: r[k] for k in ("account", "date", "cents", "text", "purpose", "id", "e2e", "ref")} for r in rows]
        again = js.run(data, options)
        assert all(r["status"] in ("dup", "error") or "id_conflict" in r["codes"] for r in again["rows"]), again["rows"]


date = st.one_of(
    st.builds(lambda d, m, y, s: f"{d:02d}{s}{m:02d}{s}{y}", st.integers(0, 33), st.integers(0, 13), st.sampled_from([2024, 2025, 2026, 26, 1989]), st.sampled_from(".-/")),
    st.builds(lambda d, m: f"2026-{m:02d}-{d:02d}", st.integers(1, 31), st.integers(1, 12)),
    st.sampled_from(["", "x", "29.02.2024", "29.02.2025", "20260301", "01.02.2026 12:00", "2026-03-01T10:00:00", "1.2.26", "26-12-31", "31/12/25", "2026-01-02 - 2026-01-05"]))
amount = st.one_of(
    st.builds(lambda c, sign, cur: sign[0] + f"{c // 100:,}".replace(",", ".") + f",{c % 100:02d}" + sign[1] + cur,
              st.integers(0, 10**9), st.sampled_from([("", ""), ("-", ""), ("", "-"), ("(", ")"), ("", " S"), ("", " H"), ("+", "")]), st.sampled_from(["", " €", " EUR"])),
    st.builds(lambda c: f"{c / 100:,.2f}", st.integers(-10**8, 10**8)),
    st.sampled_from(["", "abc", "0", "0,00", ",5", "1.234", "1,234", "12,345", "--3", "1.23.456,00", "1'234.50", "−7,10"]))
text = st.one_of(
    st.sampled_from(["Kunde A", "Miete März", "Storno", "Rücklastschrift", "=1+1", "+49 Tel", "-rabatt", "@x", "\tTab", "Gebühr", "", "Straße", 'a"b', "x;y,z|w", "Zeile\n2"]),
    st.text(alphabet=st.characters(blacklist_categories=("Cs",)), max_size=20))


def quote(v, d):
    return '"' + v.replace('"', '""') + '"' if any(c in v for c in (d, '"', "\n", "\r")) else v


@settings(max_examples=600, deadline=None, suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture])
@given(rows=st.lists(st.tuples(date, text, text, amount), max_size=25), delim=st.sampled_from(";,\t|"),
       enc=st.sampled_from(["utf-8", "utf-8-sig", "utf-16", "cp1252"]), eol=st.sampled_from(["\n", "\r\n"]),
       forced=st.booleans())
def test_structured_files_match(js, rows, delim, enc, eol, forced):
    lines = [delim.join(["Buchungstag", "Buchungstext", "Verwendungszweck", "Betrag"])]
    lines += [delim.join(quote(v, delim) for v in r) for r in rows]
    data = eol.join(lines).encode(enc, "replace")
    options = {"rules": RULES}
    if forced:
        options["delimiter"] = delim
    res = same(js, data, options)
    invariants(res)


@settings(max_examples=600, deadline=None, suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture])
@given(data=st.one_of(st.binary(max_size=200), st.text(alphabet='Datum;Betrag,|\t"\r\n0123456789.-+=()€ SH', max_size=300).map(lambda s: s.encode())))
def test_fuzz_never_crashes_and_matches(js, data):
    same(js, data)
    same(js, b"Datum;Betrag\n" + data)


@settings(max_examples=300, deadline=None, suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture])
@given(st.lists(st.tuples(st.integers(1, 10**13), st.integers(0, 300000)), min_size=1, max_size=10))
def test_net_rounding_matches(js, items):
    for cents, ppm in items:
        data = f"Datum;Betrag;Name\n01.01.2026;{cents // 100},{cents % 100:02d};k".encode()
        same(js, data, {"rules": [{"kw": "k", "cat": "c", "rate": ppm / 1000000}]})


MT = ":20:X\n:25:DE1\n:60F:C260101EUR100,00\n:61:2601020102C5,00NTRF\n:86:{text}\n:62F:{close}"
OFX = "OFXHEADER:100\n\n{root}<BANKMSGSRSV1><STMTTRNRS><STMTRS><CURDEF>EUR<BANKACCTFROM><ACCTID>1</BANKACCTFROM><BANKTRANLIST>{list}</BANKTRANLIST></STMTRS></STMTTRNRS></BANKMSGSRSV1></OFX>{end}"
ENTRY = "<STMTTRN><DTPOSTED>20260102<TRNAMT>5.00<FITID>{0}<NAME>{1}{2}</STMTTRN>"


@pytest.mark.parametrize(("close", "expected"), [
    ("C260131EUR105,00", "agrees"), ("C260131EUR104,00", "differs"), ("C260131EUR105.00", "warning"), ("X260131EUR105,00", "warning"), ("C260131EUR", "cut"), ("C260131EUR105", "cut"),
    ("C2601", "cut"), (" C2601", "cut"), ("C260131EUR105,00\n:20:Y\n:25:DE1", "cut"), ("C260131EUR105,00\n:20:Y\n:60F:C260131EUR105,00\n:61:2601020102C5,00NTRF\n:20:Z\n:62F:C260131EUR1,00", "cut"), ("", "cut"), ("C260131EUR105\n-", "warning"), ("C260131EUR105\n:64:C260131EUR105,00", "warning")])
def test_mt940_closing_balance_is_never_skipped_silently(js, close, expected):
    res = same(js, MT.format(text="Text", close=close).encode())
    if expected == "cut":
        assert res == {"error": "file_incomplete"}
    else:
        assert res["warnings"] == (["balance_unreadable"] if expected == "warning" else [])
        assert [b["ok"] for b in res["balances"]] == {"agrees": [True], "differs": [False], "warning": []}[expected]


def test_interim_report_without_transactions_in_the_last_message(js):
    first = MT.format(text="Text", close="C260131EUR105,00")
    assert same(js, (first + "\n:20:Y\n:25:DE1\n:34F:EUR0,\n:90D:0EUR0,\n:90C:0EUR0,").encode())["totals"]["read"] == 1


def test_mt940_opening_balance_unreadable(js):
    res = same(js, MT.format(text="Text", close="C260131EUR105,00").replace("EUR100,00", "EUR100.00").encode())
    assert res["warnings"] == ["balance_unreadable"] and res["balances"] == [] and res["totals"]["read"] == 1


@pytest.mark.parametrize(("text", "name", "purpose", "e2e"), [
    ("166?00GUTSCHRIFT?20Rechnung 7?32Muster", "Muster", "Rechnung 7", ""), ("N051?20Rechnung 7?32Muster", "Muster", "Rechnung 7", ""), ("Lieferung ok?20 Stueck RE-77", "", "Lieferung ok?20 Stueck RE-77", ""),
    ("Lieferung EREF+E1SVWZ+Rechnung 7ABWA+Otto", "", "Lieferung Rechnung 7", "E1"), ("EREF+E1 ohne Zweck", "", "EREF+E1 ohne Zweck", ""),
    ("GUTSCHRIFT?20SVWZ+Rechnung 7", "", "GUTSCHRIFT?20 Rechnung 7", ""), ("MUSTER GMBH EREF+E1 SVWZ+Rechnung 5", "", "MUSTER GMBH Rechnung 5", "E1"), ("SEPA GUTSCHRIFT?20Rechnung 7?31DE99?32Muster", "Muster", "SEPA GUTSCHRIFT Rechnung 7", ""), ("166?20Neue IBAN+BIC 4711?32Muster", "Muster", "Neue IBAN+BIC 4711", ""),
    ("166?20EREF+E2SVWZ+Neue IBAN+BIC 4711ABWA+Otto?32Muster", "Muster", "Neue IBAN+BIC 4711", "E2")])
def test_mt940_text_fields(js, text, name, purpose, e2e):
    row = same(js, MT.format(text=text, close="C260131EUR105,00").encode())["rows"][0]
    assert (row["text"], row["purpose"], row["e2e"]) == (name, purpose, e2e)


@pytest.mark.parametrize(("code", "amount", "side", "warned"), [("OPBD", "100,00", "CRDT", True), ("CLBD", "105.00", "X", True), ("PRCD", "", "CRDT", True), ("ITAV", "x", "CRDT", False), ("OPBD", "100.00", "CRDT", False)])
def test_camt_balance_unreadable(js, code, amount, side, warned):
    data = (f'<Document><BkToCstmrStmt><Stmt><Acct><Id><IBAN>DE1</IBAN></Id></Acct><Bal><Tp><CdOrPrtry><Cd>{code}</Cd></CdOrPrtry></Tp><Amt Ccy="EUR">{amount}</Amt><CdtDbtInd>{side}</CdtDbtInd></Bal>'
            '<Ntry><Amt Ccy="EUR">5.00</Amt><CdtDbtInd>CRDT</CdtDbtInd><Sts>BOOK</Sts><BookgDt><Dt>2026-01-02</Dt></BookgDt></Ntry></Stmt></BkToCstmrStmt></Document>')
    assert same(js, data.encode())["warnings"] == ["balance_unreadable"] * warned


@pytest.mark.parametrize(("parts", "read"), [
    ({}, 1), ({"root": '<OFX xmlns="http://ofx.net/types/2003/04">'}, 1), ({"end": "\r\n\x1a"}, 1), ({"end": "<!-- made by a bank -->\n"}, 1), ({"list": "<!-- <STMTTRN> -->" + ENTRY.format(1, "A", "")}, None), ({"list": "<!-- note -->" + ENTRY.format(1, "A", "")}, 1),
    ({"list": ENTRY.format(1, "a <!-- b", "") + ENTRY.format(2, "x", "") + ENTRY.format(3, "c --> d", "")}, None), ({"list": ENTRY.format(1, "A", "<PAYEE><NAME>P" + ENTRY.format(2, "B", "") + "</PAYEE>")}, None),
    ({"end": "", "root": "<OFX><INVSTMTMSGSRSV1><INVSTMTRS><INVBANKTRAN>" + ENTRY.format(9, "I", "") + "</INVBANKTRAN></INVSTMTRS></INVSTMTMSGSRSV1>"}, None),
    ({"list": ENTRY.format(1, "A", "<MEMO/>")}, 1), ({"list": ENTRY.format(1, "<![CDATA[A <!-- B -->]]>", "")}, 1), ({"list": ENTRY.format(1, "A<!-- open", "")}, None), ({"list": ENTRY.format(1, "A", "<MEMO/>text")}, None),
    ({"list": ENTRY.format(1, "A < B", "")}, None), ({"list": "<WRAP>" + ENTRY.format(1, "A", "") + "</WRAP>" + ENTRY.format(2, "B", "")}, None), ({"list": ENTRY.format(1, "A", "<MEMO>one<NAME>B<MEMO>two")}, None), ({"root": "<OFXX>"}, None)])
def test_ofx_variants(js, parts, read):
    data = OFX.format(**{"root": "<OFX>", "list": ENTRY.format(1, "A", ""), "end": "\n", **parts}).encode()
    res = same(js, data)
    if read is None:
        assert res.get("error") in ("ofx_invalid", "no_header")
    else:
        assert res["totals"]["read"] == res["totals"]["ok"] + res["totals"]["review"] == read


@pytest.mark.parametrize(("dates", "first", "asked"), [
    (["23-01-01", "24-01-01", "25-01-01", "26-01-01"], None, True), (["23-01-26", "28-01-26", "29-01-26"], "2026-01-23", False), (["23-01-15", "24-05-15", "26-12-15"], None, True), (["27-12-26", "31-12-26"], None, True), (["15-01-23", "15-05-24", "16-03-25", "15-12-26"], None, True), (["23-01-31", "24-05-31", "25-04-30", "26-12-31"], None, True),
    (["26-01-03", "26-01-28", "26-02-27"], "2026-01-03", False), (["20261231T120000", "20261231 1200"], "2026-12-31", False), (["20261231 12"], None, False)])
def test_dates_with_short_years_and_compact_times(js, dates, first, asked):
    res = same(js, ("Datum;Betrag;Name\n" + "".join(f"{d};1,00;A\n" for d in dates)).encode())
    assert res["dateAmbiguous"] is asked
    if not asked:
        assert res["rows"][0]["date"] == first


def test_camt_several_balances_and_foreign_attributes(js):
    def bal(code, amount):
        return f'<Bal><Tp><CdOrPrtry><Cd>{code}</Cd></CdOrPrtry></Tp><Amt Ccy="EUR">{amount}</Amt><CdtDbtInd>CRDT</CdtDbtInd></Bal>'
    data = ('<Document xmlns:x="u"><BkToCstmrStmt><Stmt>' + bal("PRCD", "9.00") + bal("OPBD", "1.00") + bal("OPBD", "2.00") + bal("CLBD", "6.00") + bal("CLBD", "9.00") + bal("PRCD", "7.00")
            + '<Ntry><Amt Ccy="EUR" x:Ccy="USD">5.00</Amt><CdtDbtInd>CRDT</CdtDbtInd><Sts>BOOK</Sts><BookgDt><Dt>2026-01-02</Dt></BookgDt></Ntry></Stmt></BkToCstmrStmt></Document>')
    res = same(js, data.encode())
    assert (res["balances"][0]["open"], res["balances"][0]["close"]) == (100, 900) and res["rows"][0]["cur"] == "EUR"


@pytest.mark.parametrize("ref_", ["&#xD800;", "&#1;", "&#xFFFF;"])
def test_characters_that_xml_does_not_allow(js, ref_):
    assert same(js, f"<Document><BkToCstmrStmt><a>{ref_}</a></BkToCstmrStmt></Document>".encode()) == {"error": "xml_invalid"}
