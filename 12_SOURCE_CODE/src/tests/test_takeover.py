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


# cards that got a new name in 6.2; the value has to stay the same
RENAMED = {"MARGE – IST BIS STICHTAG": "UMSATZRENDITE – IST BIS STICHTAG", "MARGIN – ACTUAL TO AS-OF": "RETURN ON REVENUE – ACTUAL TO AS-OF"}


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
    before = {RENAMED.get(k, k): v for k, v in before.items()}
    shared = [k for k in before if k in after]
    assert any(k in RENAMED.values() for k in shared)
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


# ---------------------------------------------------------------- findings of the independent review
def bank_file(tmp, name, rows):
    path = tmp / name
    path.write_text("Datum;Betrag;Name;Verwendungszweck\n" + "".join(f"{d};{amount(c)};{n};{p}\n" for d, c, n, p in rows), encoding="utf-8")
    return ["addFile", {"name": name, "bytes": f"@{path}"}]


def books(tmp):
    """Professional with hand-made entries: rent paid, invoice R1 settled, invoice R2 and expense A2 open."""
    ds = demo.make("de", "pro", "blank")
    ds["open_cash"], ds["asof"] = 10000.0, dt.date(2026, 12, 31)
    ds["customers"] = [{"id": "K1", "name": "Bergmann Technik", "city": "", "terms": 14, "mail": ""}]
    inv = {"type": "Rechnung", "date": dt.date(2026, 3, 1), "due": None, "cust": "Bergmann Technik", "desc": "", "rate": 0.19, "ref": "", "canc": ""}
    ds["invoices"] = [{**inv, "id": "R1-2026", "net": 1000.0}, {**inv, "id": 20262, "net": 500.0}]
    ds["payments"] = [{"id": "Z1", "date": dt.date(2026, 3, 9), "inv": "R1-2026", "type": "Zahlung", "amt": 1190.0, "method": "", "bank": ""}]
    e = {"cat": ds["cat_exp"][0], "supp": "", "desc": "x", "rate": 0.19, "gin": None, "bank": "", "due": dt.date(2026, 3, 1)}
    ds["expense"] = [{**e, "id": "A1", "date": dt.date(2026, 3, 1), "net": 1000.0, "ref": "", "paid": dt.date(2026, 3, 2)}, {**e, "id": "A2", "date": dt.date(2026, 3, 5), "net": 200.0, "ref": "L-4711", "paid": None}]
    path = tmp / "books.xlsx"
    return path, B.build(str(path), "pro", "de", "demo", ds=ds)


def test_hand_made_entries_are_asked_about_and_a_second_takeover_continues(tmp_path):
    path, b = books(tmp_path)
    link = ["link", {"name": "a", "bytes": f"@{path}"}]
    one = bank_file(tmp_path, "1.csv", [("03.03.2026", -119000, "Vermieter", "Miete"), ("09.03.2026", 119000, "Bergmann", "ohne Nummer"), ("10.03.2026", -23800, "Lieferant", "L-4711"),
                                        ("11.03.2026", -5000, "Finanzamt Köln", "USt"), ("12.03.2026", 30000, "Inhaber", "Privateinlage")])
    rows = session(tmp_path, link, one, ["query", {}])[2]["rows"]
    assert [(r["take"], r["reasons"][0][0]) for r in rows[:2]] == [(2, "already_recorded"), (2, "already_recorded")]
    assert [r["post"] for r in rows[2:]] == ["paid", "cash", "cash"]
    out = tmp_path / "one.xlsx"
    res = session(tmp_path, link, one, ["edit", {"ids": [0, 1], "patch": {"take": 0}}], ["takeover", {}, str(out)])
    assert res[-1]["protocol"]["settled"] == 1 and res[-1]["protocol"]["last"] == "IMP-000005"
    wb = calculated(tmp_path, out)
    assert cell(b, wb, "cash") == pytest.approx(10000 + 1190 - 1190 - 238 - 50 + 300)
    assert cell(b, wb, "exp_ytd") == pytest.approx(1200)
    kinds = [r[2].value for r in wb["Geldbewegungen"].iter_rows(min_row=6, max_row=7)] if "Geldbewegungen" in wb.sheetnames else None
    assert kinds in (None, ["Steuerzahlung", "Privateinlage"])
    # second takeover into the result: numbers go on, the settled expense is not proposed again, the numeric invoice number stays a number
    link2 = ["link", {"name": "b", "bytes": f"@{out}"}]
    two = bank_file(tmp_path, "2.csv", [("20.03.2026", -23800, "Lieferant", "L-4711"), ("21.03.2026", 59500, "Bergmann", "Rechnung 20262")])
    rows = session(tmp_path, link2, two, ["query", {}])[2]["rows"]
    assert [r["post"] for r in rows] == ["open", "pay"]
    last = tmp_path / "two.xlsx"
    res = session(tmp_path, link2, two, ["takeover", {}, str(last)])
    assert res[-1]["protocol"]["first"] == "IMP-000006"
    raw = openpyxl.load_workbook(last)
    assert 20262 in [c.value for c in raw["Zahlungen"][b.TT["tblPay"].letter("inv")]]
    assert [c.value for c in raw["Ausgaben"][b.TT["tblExp"].letter("bank")]].count("IMP-000003") == 1
    assert cell(b, calculated(tmp_path, last), "rec_open") == pytest.approx(0)


def test_workbook_saved_by_libreoffice_gets_formulas_in_new_rows(tmp_path):
    path, b = books(tmp_path)
    saved = tmp_path / "lo" / "books.xlsx"
    subprocess.run(["soffice", f"-env:UserInstallation=file://{tmp_path}/profile", "--headless", "--convert-to", "xlsx", "--outdir", str(saved.parent), str(path)], check=True, capture_output=True, timeout=180)
    out = tmp_path / "new.xlsx"
    res = session(tmp_path, ["link", {"name": "a", "bytes": f"@{saved}"}], bank_file(tmp_path, "b.csv", [("21.03.2026", 59500, "Bergmann", "Rechnung 20262")]), ["takeover", {}, str(out)])
    assert "protocol" in res[-1], res[-1]
    wb = calculated(tmp_path, out)
    assert cell(b, wb, "rec_open") == pytest.approx(0)
    assert cell(b, wb, "cash") == pytest.approx(10000 + 595)


def test_nothing_below_a_table_is_overwritten_and_emptied_bank_rows_do_no_harm(tmp_path):
    path, b = make(tmp_path, "pro", "de")
    wb = openpyxl.load_workbook(path)
    pay, bank = wb["Zahlungen"], wb["Bankdaten"]
    last_row = bank.max_row
    for r in range(last_row - 2, last_row + 1):
        for c in bank[r]:
            c.value = None                                  # as after the Delete key: cells stay with their format
            c.number_format = "0.00"
    emptied = tmp_path / "emptied.xlsx"
    wb.save(emptied)
    add = bank_file(tmp_path, "b.csv", [("21.12.2026", 4711, "Neu", "a"), ("22.12.2026", -4712, "Neu", "b")])
    out = tmp_path / "new.xlsx"
    res = session(tmp_path, ["link", {"name": "a", "bytes": f"@{emptied}"}], add, ["edit", {"ids": [0, 1], "patch": {"take": 1}}], ["takeover", {}, str(out)])
    assert "protocol" in res[-1], res[-1]
    with zipfile.ZipFile(out) as z:
        for name in z.namelist():
            if name.startswith("xl/worksheets/sheet"):
                numbers = [int(x) for x in re.findall(rb'<row\b[^>]*?\br="(\d+)"', z.read(name))]
                assert numbers == sorted(set(numbers)), name
    end = int(re.search(r":[A-Z]+(\d+)$", pay.tables["tblPay"].ref)[1])
    pay.cell(end + 1, 2).value = "Notiz"
    blocked = tmp_path / "blocked.xlsx"
    wb.save(blocked)
    book = session(tmp_path, ["link", {"name": "a", "bytes": f"@{blocked}"}])[0]["book"]
    target = next(i for i in book["invoices"] if i["open"] > 100)
    many = bank_file(tmp_path, "c.csv", [("21.12.2026", 1, "Neu", str(i)) for i in range(60)])
    res = session(tmp_path, ["link", {"name": "a", "bytes": f"@{blocked}"}], many, ["edit", {"ids": list(range(60)), "patch": {"post": "pay", "invoice": target["id"], "take": 1}}], ["takeover", {}, str(out)])
    assert res[-1]["failed"] == "table_blocked", res[-1]


def test_identity_of_texts_with_formula_characters_survives_the_takeover(tmp_path):
    path, _ = books(tmp_path)
    ofx = tmp_path / "a.ofx"
    ofx.write_text("OFXHEADER:100\n\n<OFX><BANKMSGSRSV1><STMTTRNRS><STMTRS><CURDEF>EUR<BANKACCTFROM><ACCTID>1</BANKACCTFROM><BANKTRANLIST>"
                   "<STMTTRN><TRNTYPE>DEBIT<DTPOSTED>20260401<TRNAMT>-5.00<FITID>-20260102.1<NAME>Kiosk</STMTTRN></BANKTRANLIST></STMTRS></STMTTRNRS></BANKMSGSRSV1></OFX>", encoding="utf-8")
    out, add = tmp_path / "o.xlsx", ["addFile", {"name": "a.ofx", "bytes": f"@{ofx}"}]
    session(tmp_path, ["link", {"name": "a", "bytes": f"@{path}"}], add, ["takeover", {}, str(out)])
    again = session(tmp_path, ["link", {"name": "a", "bytes": f"@{out}"}], add)[1]["summary"]
    assert (again["dup"], again["taken"]) == (1, 0)


@pytest.mark.parametrize("like_excel", [False, True])
def test_a_formula_typed_into_an_input_column_is_kept_and_never_copied(tmp_path, like_excel):
    """=119/1.19 as net amount in the only row of a table. Excel then also notes the formula in the table definition."""
    ds = demo.make("de", "pro", "blank")
    ds["asof"] = dt.date(2026, 12, 31)
    ds["income"] = [{"id": "E1", "date": dt.date(2026, 3, 5), "cat": ds["cat_inc"][0], "desc": "bar", "cust": "", "net": 1.0, "rate": 0.19, "gin": None, "ref": "", "bank": ""}]
    path = tmp_path / "b.xlsx"
    b = B.build(str(path), "pro", "de", "demo", ds=ds)
    wb = openpyxl.load_workbook(path)
    t = b.TT["tblInc"]
    ws = wb[wb.sheetnames[[w.title for w in wb].index("Einnahmen")]]
    ws[f"{t.letter('net')}{t.top + 2}"] = "=119/1.19"
    if like_excel:
        from openpyxl.worksheet.table import TableFormula
        next(c for c in ws.tables["tblInc"].tableColumns if c.name == "Netto").calculatedColumnFormula = TableFormula(attr_text="119/1.19")
    wb.save(path)
    raw = session(tmp_path, ["link", {"name": "a", "bytes": f"@{path}"}])[0]
    assert raw["failed"] == "not_calculated", "openpyxl stores no results: reading 0 instead would be a silent error"
    saved = Path(recalc(str(path), str(tmp_path / "lo")))
    if like_excel:
        def note(parts):
            for n in parts:
                if n.startswith("xl/tables/") and b'name="tblInc"' in parts[n]:
                    parts[n] = re.sub(rb'(<tableColumn [^>]*name="Netto")/>', rb"\1><calculatedColumnFormula>119/1.19</calculatedColumnFormula></tableColumn>", parts[n])
        saved.write_bytes(repack(saved, note))
    out = tmp_path / "new.xlsx"
    res = session(tmp_path, ["link", {"name": "a", "bytes": f"@{saved}"}], bank_file(tmp_path, "b.csv", [("21.03.2026", 119000, "Neu", "a")]),
                  ["edit", {"ids": [0], "patch": {"post": "inc", "cat": ds["cat_inc"][0], "rate": 0.19}}], ["takeover", {}, str(out)])
    assert "protocol" in res[-1], res[-1]
    wb = calculated(tmp_path, out)
    assert cell(b, wb, "rev_ytd") == pytest.approx(1100) and cell(b, wb, "cash") == pytest.approx(1309)
    again = session(tmp_path, ["link", {"name": "a", "bytes": f"@{out}"}])[0]
    assert "book" in again, "a file just written can be connected without calculating it first"
    blank, nb = make(tmp_path, "ultimate", "de", "blank")
    blank = recalc(str(blank), str(tmp_path / "blank"))               # saved once in LibreOffice: calculated columns are filled, but the file is still empty
    moved = tmp_path / "moved.xlsx"
    log = session(tmp_path, ["migrate", {"from": f"@{saved}", "to": f"@{blank}"}, str(moved)])[0]
    assert not log["log"]["missed"], log
    assert calculated(tmp_path, moved)[nb.out["m3_rev"][0]][nb.out["m3_rev"][1]].value == pytest.approx(100)


def test_error_values_and_broken_formulas_are_reported(tmp_path):
    path, b = books(tmp_path)
    wb = openpyxl.load_workbook(path)
    wb["Zahlungen"][f"{b.TT['tblPay'].letter('amt')}{b.TT['tblPay'].top + 2}"] = "=NA()"
    broken = tmp_path / "broken.xlsx"
    wb.save(broken)
    res = session(tmp_path, ["link", {"name": "a", "bytes": f"@{recalc(str(broken), str(tmp_path / 'lo'))}"}])[0]
    assert res["failed"] == "cell_error" and "Zahlungen" in res["detail"]
