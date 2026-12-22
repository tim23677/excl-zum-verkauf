"""Takeover of bank rows into workbooks, move from version 5 and between editions, and hostile workbook files.

The session runs in Node, LibreOffice calculates the resulting workbook, and Python checks the effect on the key figures."""
import datetime as dt
import io
import json
import random
import re
import subprocess  # nosec B404 - fixed argument lists, no shell
import sys
import zipfile
from pathlib import Path

import openpyxl
import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "generator"))
from lo_recalc import recalc  # noqa: E402

import build as B  # noqa: E402 - needs the path above
import demo  # noqa: E402
import schema  # noqa: E402

OLD = HERE / "fixtures" / "v5"


def session(tmp, *steps):
    (tmp / "schema.json").write_text(json.dumps(schema.make()), encoding="utf-8")
    (tmp / "steps.json").write_text(json.dumps(steps), encoding="utf-8")
    res = subprocess.run(["node", str(HERE / "session_cli.js"), str(tmp / "schema.json"), str(tmp / "steps.json")],
                         capture_output=True, text=True, timeout=300, check=True)
    return json.loads(res.stdout)


def make(tmp, tier, lang, mode="demo"):
    path = tmp / f"{tier}_{lang}_{mode}.xlsx"
    return path, B.build(str(path), tier, lang, mode, ds=demo.make(lang, tier, mode))


def calculated(tmp, path):
    wb = openpyxl.load_workbook(recalc(str(path), str(tmp / "rc")), data_only=True)
    bad = [(ws.title, c.coordinate, c.value) for ws in wb for row in ws.iter_rows() for c in row if isinstance(c.value, str) and c.value.startswith(("#", "Err:"))]
    assert not bad, bad[:5]
    return wb


def cell(b, wb, key):
    sheet, a1 = b.out[key]
    return wb[sheet][a1].value


def amount(cents):
    return f"{'-' if cents < 0 else ''}{abs(cents) // 100},{abs(cents) % 100:02d}"


@pytest.mark.parametrize("tier,lang", [("pro", "de"), ("pro", "en"), ("ultimate", "de"), ("ultimate", "en")])
def test_every_transaction_counts_exactly_once(tmp_path, tier, lang):
    path, b = make(tmp_path, tier, lang)
    first = calculated(tmp_path, path)
    book = session(tmp_path, ["link", {"name": "a.xlsx", "bytes": f"@{path}"}])[0]["book"]
    inv = [i for i in book["invoices"] if i["open"] > 5000][:3]
    cat_in, cat_out = book["catInc"][0], book["catExp"][0]
    rows = [(inv[0]["open"], inv[0]["cust"], f"Zahlung {inv[0]['id']}"),        # full payment
            (inv[1]["open"] // 2, inv[1]["cust"], f"Teil {inv[1]['id']}"),        # partial payment
            (11900, "Laufkunde", "Barverkauf"), (-23800, "Lieferant X", "Ware"), (-50000, "Inhaber", "Privat"), (-777, "Unklar", "?")]
    csv = tmp_path / "bank.csv"
    csv.write_text("Datum;Betrag;Name;Verwendungszweck\n" + "".join(f"{20 + i}.09.2026;{amount(c)};{n};{p}\n" for i, (c, n, p) in enumerate(rows)), encoding="utf-8")
    out = tmp_path / "new.xlsx"
    res = session(tmp_path, ["link", {"name": "a.xlsx", "bytes": f"@{path}"}], ["addFile", {"name": "bank.csv", "bytes": f"@{csv}"}],
                  ["edit", {"ids": [0], "patch": {"post": "pay", "invoice": inv[0]["id"]}}], ["edit", {"ids": [1], "patch": {"post": "pay", "invoice": inv[1]["id"]}}],
                  ["edit", {"ids": [2], "patch": {"cat": cat_in, "rate": 0.19, "post": "inc"}}], ["edit", {"ids": [3], "patch": {"cat": cat_out, "rate": 0.19, "post": "exp"}}],
                  ["edit", {"ids": [4], "patch": {"post": "cash", "kind": 0}}], ["edit", {"ids": [5], "patch": {"post": "open", "take": 1}}],
                  ["takeover", {}, str(out)])
    assert not any(isinstance(r, dict) and "failed" in r for r in res), res
    protocol = res[-1]["protocol"]
    assert protocol["assigned"] == protocol["ledger"] == sum(r[0] for r in rows[:5])
    second = calculated(tmp_path, out)

    def change(key):
        return round(cell(b, second, key) - cell(b, first, key), 2)
    paid = inv[0]["open"] + inv[1]["open"] // 2
    assert change("rev_ytd") == 100.00, "invoice payments must not count again as revenue"
    assert change("exp_ytd") == 200.00
    assert change("rec_open") == -paid / 100
    assert change("cash") == sum(r[0] for r in rows[:5]) / 100
    assert abs(cell(b, second, "bx_diff")) < 0.005
    # the same file again: nothing is new
    again = session(tmp_path, ["link", {"name": "n.xlsx", "bytes": f"@{out}"}], ["addFile", {"name": "bank.csv", "bytes": f"@{csv}"}])
    assert again[1]["summary"]["dup"] == len(rows) and again[1]["summary"]["taken"] == 0


def test_takeover_into_an_empty_workbook_with_many_random_rows(tmp_path):
    path, b = make(tmp_path, "pro", "de", "blank")
    rnd = random.Random(4)  # noqa: S311 - test data
    rows = [(rnd.choice((-1, 1)) * rnd.randint(1, 900_000), f"Partner {i}") for i in range(1500)]
    csv = tmp_path / "bank.csv"
    csv.write_text("Datum;Betrag;Name\n" + "".join(f"{i % 28 + 1:02d}.{i % 9 + 1:02d}.2026;{amount(c)};{n}\n" for i, (c, n) in enumerate(rows)), encoding="utf-8")
    out = tmp_path / "new.xlsx"
    res = session(tmp_path, ["link", {"name": "a.xlsx", "bytes": f"@{path}"}], ["addFile", {"name": "bank.csv", "bytes": f"@{csv}"}],
                  ["edit", {"query": {"dir": "in"}, "patch": {"cat": "Beratung", "rate": 0.07, "post": "inc"}}],
                  ["edit", {"query": {"dir": "out"}, "patch": {"cat": "Material", "rate": 0.19, "post": "exp"}}], ["takeover", {}, str(out)])
    assert res[-1]["protocol"]["ledger"] == sum(c for c, _ in rows)
    wb = calculated(tmp_path, out)
    assert abs(cell(b, wb, "bx_diff")) < 0.005
    cards = kpis(wb["Dashboard"])
    assert len(cards) == 12


# ---------------------------------------------------------------- move from version 5 and to larger editions
def kpis(ws):
    """Label -> value of all dashboard cards: the value stands directly below its upper-case label."""
    out = {}
    for row in ws.iter_rows(min_row=5):
        for c in row:
            if isinstance(c.value, str) and len(c.value) > 5 and c.value == c.value.upper() and re.search(r"[A-Z]{4}", c.value):
                out[c.value] = ws.cell(c.row + 1, c.column).value
    return out


@pytest.mark.parametrize("lang", ["de", "en"])
@pytest.mark.parametrize("old,new", [("lite", "lite"), ("lite", "basic"), ("basic", "basic"), ("basic", "pro"), ("pro", "pro"), ("pro", "ultimate"), ("ultimate", "ultimate")])
def test_moved_data_gives_the_same_dashboard(tmp_path, old, new, lang):
    source, out = OLD / f"bcp_{old}_{lang}_demo.xlsx", tmp_path / "moved.xlsx"
    blank, _ = make(tmp_path, new, lang, "blank")
    log = session(tmp_path, ["migrate", {"from": f"@{source}", "to": f"@{blank}"}, str(out)])[0]
    assert "failed" not in log, log
    log = log["log"]
    lost = [m for m in log["missed"] if not (old == "basic" and new == "pro" and m[1].startswith("Budget"))]
    assert not lost, lost
    before, after = kpis(openpyxl.load_workbook(source, data_only=True)["Dashboard"]), kpis(calculated(tmp_path, out)["Dashboard"])
    shared = [k for k in before if k in after]
    assert len(shared) >= 5
    wrong = {k: (before[k], after[k]) for k in shared if (abs(before[k] - after[k]) > 0.006 if isinstance(before[k], (int, float)) and isinstance(after[k], (int, float)) else before[k] != after[k])}
    assert not wrong, wrong


def test_move_never_overwrites_a_filled_workbook_or_mixes_languages(tmp_path):
    old = OLD / "bcp_pro_de_demo.xlsx"
    filled, _ = make(tmp_path, "pro", "de")
    english, _ = make(tmp_path, "pro", "en", "blank")
    res = session(tmp_path, ["migrate", {"from": f"@{old}", "to": f"@{filled}"}], ["migrate", {"from": f"@{old}", "to": f"@{english}"}], ["migrate", {"from": f"@{filled}", "to": f"@{old}"}])
    assert [r["failed"] for r in res] == ["target_not_empty", "language_differs", "target_old"]


# ---------------------------------------------------------------- hostile or damaged files
def repack(source, change):
    buf = io.BytesIO()
    with zipfile.ZipFile(source) as z, zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as o:
        parts = {n: z.read(n) for n in z.namelist()}
        change(parts)
        for n, data in parts.items():
            o.writestr(n, data)
    return buf.getvalue()


def test_hostile_workbooks_are_refused(tmp_path):
    source = OLD / "bcp_lite_de_demo.xlsx"

    def put(name, data):
        return lambda parts: parts.__setitem__(name, data)

    def doctype(parts):
        parts["xl/workbook.xml"] = parts["xl/workbook.xml"].replace(b"<workbook", b'<!DOCTYPE x [<!ENTITY a "b">]><workbook', 1)
    raw = source.read_bytes()
    flipped = bytearray(raw)
    flipped[len(raw) // 3] ^= 0xFF
    cases = {"macro": repack(source, put("xl/vbaProject.bin", b"x")), "path": repack(source, put("../../evil.xml", b"<a/>")), "doctype": repack(source, doctype),
             "bomb": repack(source, put("xl/bomb.xml", b"\0" * 300_000_000)), "cut": raw[: len(raw) // 2], "flipped": bytes(flipped), "text": b"no workbook", "empty": b""}
    codes = {}
    for name, data in cases.items():
        (tmp_path / f"{name}.xlsx").write_bytes(data)
        codes[name] = session(tmp_path, ["inspect", {"bytes": f"@{tmp_path / (name + '.xlsx')}"}])[0].get("failed")
    assert codes == {"macro": "has_macros", "path": "zip_unsafe", "doctype": "xml_forbidden", "bomb": "zip_bomb", "cut": "not_a_zip", "flipped": "zip_damaged", "text": "not_a_zip", "empty": "not_a_zip"}, codes


def test_workbooks_that_do_not_fit_are_explained(tmp_path):
    basic, _ = make(tmp_path, "basic", "de")
    other = tmp_path / "other.xlsx"
    openpyxl.Workbook().save(other)
    res = session(tmp_path, *[["link", {"name": "x", "bytes": f"@{p}"}] for p in (other, basic, OLD / "bcp_pro_de_demo.xlsx")])
    assert [r["failed"] for r in res] == ["not_our_workbook", "edition_without_bank", "old_version"]


def test_renamed_bank_column_and_wrong_input_are_refused(tmp_path):
    path, _ = make(tmp_path, "pro", "de", "blank")
    csv = tmp_path / "b.csv"
    csv.write_text("Datum;Betrag;Name\n01.02.2026;-10,00;X\n", encoding="utf-8")
    link, add = ["link", {"name": "a", "bytes": f"@{path}"}], ["addFile", {"name": "b", "bytes": f"@{csv}"}]
    res = session(tmp_path, link, add, ["edit", {"ids": [0], "patch": {"rate": 0.9}}], ["edit", {"ids": [0], "patch": {"rate": -0.1}}], ["edit", {"ids": [0], "patch": {"post": "pay", "invoice": "RE-X"}}],
                  ["edit", {"ids": [0], "patch": {"take": 2}}], ["takeover", {}], ["hasOwnProperty", {}])
    assert [r.get("failed", "")[:20] for r in res[2:]] == ["rate_invalid", "rate_invalid", "invoice_unknown", "", "undecided", "Error: unknown metho"]


def test_bank_dates_are_real_dates(tmp_path):
    path, _ = make(tmp_path, "pro", "de", "blank")
    csv, out = tmp_path / "b.csv", tmp_path / "o.xlsx"
    csv.write_text("Datum;Betrag;Name\n29.02.2028;-10,00;=1+1\n", encoding="utf-8")
    session(tmp_path, ["link", {"name": "a", "bytes": f"@{path}"}], ["addFile", {"name": "b", "bytes": f"@{csv}"}], ["takeover", {}, str(out)])
    ws = openpyxl.load_workbook(out)["Bankdaten"]
    assert ws["A6"].value == dt.datetime(2028, 2, 29) and ws["C6"].data_type == "s"
