"""Differential, property and fuzz tests: shipped engine.js against the independent Python oracle."""
import base64
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from hypothesis import HealthCheck, given, settings, strategies as st

SRC = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SRC / "engine"))
import reference_import as ref  # noqa: E402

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


def same(js, data, options=None):
    options = options or {"rules": RULES}
    a = js.run(data, options)
    b = json.loads(json.dumps(ref.run(data, options)))
    b.pop("mapping", None)
    assert a == b
    return a


date = st.one_of(
    st.builds(lambda d, m, y, s: f"{d:02d}{s}{m:02d}{s}{y}", st.integers(0, 33), st.integers(0, 13), st.sampled_from([2024, 2025, 2026, 26, 1989]), st.sampled_from(".-/")),
    st.builds(lambda d, m: f"2026-{m:02d}-{d:02d}", st.integers(1, 31), st.integers(1, 12)),
    st.sampled_from(["", "x", "29.02.2024", "29.02.2025", "20260301", "01.02.2026 12:00", "2026-03-01T10:00:00", "1.2.26"]))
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
    if "error" not in res:
        t = res["totals"]
        assert t["read"] == t["ok"] + t["review"] + t["error"] == len(res["rows"])
        assert t["income"] == sum(r["cents"] for r in res["rows"] if r["status"] != "error" and r["cents"] > 0)
        assert t["expense"] == -sum(r["cents"] for r in res["rows"] if r["status"] != "error" and r["cents"] < 0)


@settings(max_examples=600, deadline=None, suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture])
@given(data=st.one_of(st.binary(max_size=200), st.text(alphabet='Datum;Betrag,|\t"\r\n0123456789.-+=()€ SH', max_size=300).map(lambda s: s.encode())))
def test_fuzz_never_crashes_and_matches(js, data):
    same(js, data)
    same(js, b"Datum;Betrag\n" + data)


@settings(max_examples=300, deadline=None, suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture])
@given(st.lists(st.tuples(st.integers(1, 10**13), st.integers(0, 1000000)), min_size=1, max_size=10))
def test_net_rounding_matches(js, items):
    for cents, ppm in items:
        data = f"Datum;Betrag;Name\n01.01.2026;{cents // 100},{cents % 100:02d};k".encode()
        same(js, data, {"rules": [{"kw": "k", "cat": "c", "rate": ppm / 1000000}]})
