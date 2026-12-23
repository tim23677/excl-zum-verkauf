"""Workbooks of Professional/Ultimate against the independent references: bank analysis, reconciliation, company health,
fiscal year, receipt gross amounts, cash movements and tax-rate limits. LibreOffice calculates, Python compares."""
import datetime as dt
import os
import random
import sys

import openpyxl
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "generator"))
import reference_v4
import reference_v5
import reference_v6
from lo_recalc import recalc

import build as B
import demo
import reference

D = dt.date


def calculate(tmp_path, tier, lang, ds, mode="demo"):
    src = tmp_path / f"{tier}_{lang}_{random.randrange(10**9)}.xlsx"  # noqa: S311
    b = B.build(str(src), tier, lang, mode, ds=ds)
    wb = openpyxl.load_workbook(recalc(str(src), str(tmp_path / "out")), data_only=True)
    bad = [(ws.title, c.coordinate, c.value) for ws in wb for row in ws.iter_rows() for c in row
           if isinstance(c.value, str) and c.value.startswith(("#", "Err:"))]
    assert not bad, bad[:5]
    return b, wb


def value(b, wb, key):
    sheet, a1 = b.out[key]
    v = wb[sheet][a1].value
    return float((v.date() - D(1899, 12, 30)).days) if isinstance(v, dt.datetime) else v


def compare(b, wb, ds, tier, lang):
    today = dt.date.today()
    exp = reference.compute(ds, tier, today=today)
    exp.update(reference_v4.compute(ds, tier, today=today, base=exp))
    exp.update(reference_v6.compute(ds))
    health = reference_v5.compute(ds, tier, today=today)
    flags = health.pop("_flags")
    exp.update(health)
    checked, wrong = 0, []
    for key, want in exp.items():
        if key not in b.out:
            continue
        got = value(b, wb, key)
        checked += 1
        if want is None:
            ok = got is None or isinstance(got, str)      # "not defined" text or empty
        elif isinstance(want, tuple):
            ok = got == want[0 if lang == "de" else 1]
        elif isinstance(want, str):
            ok = (got or "") == want
        else:
            ok = isinstance(got, (int, float)) and abs(got - want) <= 0.005
        if not ok:
            wrong.append((key, want, got))
    for key, on in flags.items():
        checked += 1
        if (value(b, wb, key) != "OK") != on:
            wrong.append((key, on, value(b, wb, key)))
    assert not wrong, wrong[:10]
    return checked


@pytest.mark.parametrize("tier,lang,mode", [(t, lg, m) for t in ("pro", "ultimate") for lg in ("de", "en") for m in ("demo", "blank")])
def test_all_registered_values_match_the_references(tmp_path, tier, lang, mode):
    ds = demo.make(lang, tier, mode)
    b, wb = calculate(tmp_path, tier, lang, ds, mode)
    assert compare(b, wb, ds, tier, lang) > {("pro", "demo"): 400, ("ultimate", "demo"): 600, ("pro", "blank"): 250, ("ultimate", "blank"): 370}[tier, mode]


@pytest.mark.parametrize("fym,asof", [(4, D(2026, 9, 30)), (7, D(2027, 2, 14)), (12, D(2026, 12, 31)), (10, D(2026, 3, 1))])
def test_fiscal_year_that_differs_from_the_calendar_year(tmp_path, fym, asof):
    ds = demo.make("de", "ultimate", "demo")
    ds["fym"], ds["asof"] = fym, asof
    b, wb = calculate(tmp_path, "ultimate", "de", ds)
    assert compare(b, wb, ds, "ultimate", "de") > 600


def test_receipt_gross_keeps_bank_and_ledger_equal_to_the_cent(tmp_path):
    """Net x rate cannot reach every gross amount; with the receipt gross the ledger hits the bank amount exactly."""
    ds = demo.make("de", "pro", "blank")
    amounts = [3, 10, 1003, 9999, 100001, 7, 12345, 99]
    for i, g in enumerate(amounts):
        net = round(g / 1.19) / 100
        ds["income"].append({"id": f"E{i}", "date": D(2026, 1, 5), "cat": ds["cat_inc"][0], "desc": "x", "net": net, "rate": 0.19, "gin": g / 100, "ref": "", "bank": f"IMP-{i}"})
    assert any(reference.r2(r["net"] * 0.19) + r["net"] != pytest.approx(r["gin"]) for r in ds["income"])
    b, wb = calculate(tmp_path, "pro", "de", ds)
    assert value(b, wb, "m1_cin") == pytest.approx(sum(amounts) / 100, abs=1e-9)
    assert not any(c.value for c in wb["Einnahmen"][b.TT["tblInc"].letter("chk")][5:])


def test_cash_movements_change_cash_but_never_the_result(tmp_path):
    ds = demo.make("de", "pro", "blank")
    ds["open_cash"], ds["asof"] = 1000.0, D(2026, 12, 31)
    rows = [("Privateinlage", 500.0), ("Privatentnahme", -200.0), ("Interner Transfer", -300.0), ("Steuerzahlung", -100.5), ("Darlehen erhalten", 5000.0)]
    ds["cashm"] = [{"id": f"G{i}", "date": D(2026, 2, 1), "kind": k, "desc": "", "amt": a, "account": "", "bank": ""} for i, (k, a) in enumerate(rows)]
    b, wb = calculate(tmp_path, "pro", "de", ds)
    assert value(b, wb, "cash") == pytest.approx(1000 + 500 - 200 - 100.5 + 5000)
    assert value(b, wb, "rev_ytd") == 0 and value(b, wb, "exp_ytd") == 0
    assert (value(b, wb, "m2_cin"), value(b, wb, "m2_cout")) == (5500, 300.5)


@pytest.mark.parametrize("rate,limit,flagged", [(0.19, 0.3, False), (0.3, 0.3, False), (0.31, 0.3, True), (19, 0.3, True), (-0.19, 0.3, True), (-1, 0.3, True), (0.5, 0.6, False), ("19", 0.3, True)])
def test_tax_rate_limits_are_reported_and_never_break_the_sheet(tmp_path, rate, limit, flagged):
    ds = demo.make("de", "pro", "blank")
    ds["max_rate"] = limit
    ds["rates"] = [0.0, 0.07, 0.19, 0.3, 0.31, 0.5]
    cust = {"id": "K1", "name": "Kunde", "city": "", "terms": 14, "mail": ""}
    ds["customers"] = [cust]
    ds["invoices"] = [{"id": "R1", "type": "Rechnung", "date": D(2026, 1, 2), "due": None, "cust": "Kunde", "desc": "", "net": 100.0, "rate": rate, "ref": "", "canc": ""}]
    ds["payments"] = [{"id": "Z1", "date": D(2026, 1, 3), "inv": "R1", "type": "Skonto", "amt": 2.0, "method": "", "bank": ""}]
    b, wb = calculate(tmp_path, "pro", "de", ds)      # also asserts: no #DIV/0!, no NaN
    check = wb["Rechnungen"][b.TT["tblInv"].a1("chk")].value or ""
    assert ("Steuersatz" in check) == flagged, check


def test_reconciliation_reports_a_difference(tmp_path):
    ds = demo.make("de", "pro", "demo")
    ds["payments"][-1]["amt"] += 7.77                   # ledger changed by hand after the takeover
    b, wb = calculate(tmp_path, "pro", "de", ds)
    if str(ds["payments"][-1]["bank"]).startswith("IMP-"):
        assert abs(value(b, wb, "bx_diff")) == pytest.approx(7.77)
        assert value(b, wb, "w_ctrl") == "WARNUNG"


# Expected values below are calculated by hand, not by the reference modules.
def entry(no, day, net, rate=0.19, **more):
    return {"id": no, "date": day, "desc": "x", "net": net, "rate": rate, "gin": None, "ref": "", "bank": "", **more}


def test_cash_goes_on_after_the_end_of_the_fiscal_year(tmp_path):
    """As-of date 20 Jan 2027 while the workbook still shows 2026: 10,000 + 1,190 received - 238 paid = 10,952; 595 still open -> net liquidity 11,547."""
    ds = demo.make("de", "ultimate", "blank")
    ds["year"], ds["open_cash"], ds["asof"] = 2026, 10000.0, D(2027, 1, 20)
    ds["customers"] = [{"id": "K1", "name": "Kunde", "city": "", "terms": 14, "mail": ""}]
    inv = {"type": "Rechnung", "date": D(2026, 12, 1), "due": None, "cust": "Kunde", "desc": "", "rate": 0.19, "ref": "", "canc": ""}
    ds["invoices"] = [{**inv, "id": "R1", "net": 1000.0}, {**inv, "id": "R2", "net": 500.0}]
    ds["payments"] = [{"id": "Z1", "date": D(2027, 1, 10), "inv": "R1", "type": "Zahlung", "amt": 1190.0, "method": "", "bank": ""}]
    ds["expense"] = [entry("A1", D(2026, 12, 20), 200.0, cat=ds["cat_exp"][0], due=D(2027, 1, 5), paid=D(2027, 1, 5), supp="")]
    b, wb = calculate(tmp_path, "ultimate", "de", ds, "blank")
    assert value(b, wb, "cash") == value(b, wb, "liq_cash") == pytest.approx(10952)
    assert value(b, wb, "liq_net") == pytest.approx(11547)


@pytest.mark.parametrize("fym,asof,year", [(1, D(2026, 12, 31), 2026), (1, D(2027, 1, 1), 2027), (7, D(2027, 6, 30), 2026), (7, D(2027, 7, 1), 2027), (4, D(2028, 2, 29), 2027), (12, D(2030, 11, 30), 2029)])
def test_empty_reporting_year_follows_the_as_of_date(tmp_path, fym, asof, year):
    """A new workbook needs no year. All entries count for cash when no opening date is entered: 1,190 of an earlier year stay in the balance."""
    ds = demo.make("de", "ultimate", "blank")
    ds["fym"], ds["asof"] = fym, asof
    ds["ult"] = {f"scen_{k}{j}": v for k, values in (("r", (0.85, 1.0, 1.15)), ("e", (1.05, 1.0, 0.97))) for j, v in enumerate(values)}      # assumptions are empty in a new workbook
    ds["income"] = [entry("E1", D(year - 1, fym, 1), 1000.0, cat=ds["cat_inc"][0], cust=""), entry("E2", D(year, fym, 1), 100.0, cat=ds["cat_inc"][0], cust="")]
    b, wb = calculate(tmp_path, "ultimate", "de", ds, "blank")
    assert value(b, wb, "brep_year") == year and value(b, wb, "set_year_note") == f"automatisch: {year}"
    assert (value(b, wb, "rev_ytd"), value(b, wb, "yc_rev_py")) == (100, 1000)
    assert value(b, wb, "cash") == pytest.approx(1309)
    assert compare(b, wb, ds, "ultimate", "de") > 370


def test_fixed_year_and_balance_without_date_are_pointed_out(tmp_path):
    ds = demo.make("en", "basic", "blank")
    ds["year"], ds["asof"], ds["open_cash"] = 2026, D(2027, 3, 1), 500.0
    b, wb = calculate(tmp_path, "basic", "en", ds, "blank")
    assert value(b, wb, "set_year_note") == "as-of date lies in fiscal year 2027"
    assert value(b, wb, "set_open_note") == "Please enter the date of the balance"
    assert "check settings" in wb["Dashboard"]["A4"].value


def test_no_figure_is_shown_twice_on_a_dashboard(tmp_path):
    for tier in ("lite", "basic", "pro", "ultimate"):
        for lang in ("de", "en"):
            b, wb = calculate(tmp_path, tier, lang, demo.make(lang, tier, "demo"))
            ws = wb[b.sname("dash")]
            cards = [v for (sheet, _), v in b.fmap.items() if sheet == ws.title]
            names = [c.value for row in ws.iter_rows() for c in row if isinstance(c.value, str) and c.value.isupper()]
            assert len(names) == len(set(names)) and len(cards) > 5
        shown = [k for k in b.out if b.out[k][0] == b.sname("dash")]
        assert not ({"margin_ytd", "dash_kpi_ror"} <= set(shown)), "margin and return on revenue are the same figure"


def test_opening_date_inside_the_year_and_projection_by_days(tmp_path):
    """Opening balance 10,000 on 1 April: income of February is not cash after it. June: 10,000 + 595 = 10,595.
    As-of 30 June, day 181 of 365: 1,500 net / 181 * 365 = 3,024.86 per year."""
    ds = demo.make("de", "ultimate", "blank")
    ds["open_cash"], ds["open_date"], ds["asof"] = 10000.0, D(2026, 4, 1), D(2026, 6, 30)
    ds["income"] = [entry("E1", D(2026, 2, 10), 1000.0, cat=ds["cat_inc"][0], cust=""), entry("E2", D(2026, 5, 10), 500.0, cat=ds["cat_inc"][0], cust="")]
    b, wb = calculate(tmp_path, "ultimate", "de", ds, "blank")
    assert value(b, wb, "m6_cash") == value(b, wb, "cash") == pytest.approx(10595)
    assert value(b, wb, "scen_base_rev") == pytest.approx(3024.86, abs=0.005)


def test_percentages_and_counts_are_never_shown_as_money(tmp_path):
    """The currency display is a conditional format; it must not cover cells with their own number format."""
    path = tmp_path / "u.xlsx"
    B.build(str(path), "ultimate", "de", "demo", ds=demo.make("de", "ultimate", "demo"))
    wrong = []
    for ws in openpyxl.load_workbook(path):
        for area in ws.conditional_formatting:
            if not any("BC_Cur" in str(f) for rule in area.rules for f in rule.formula):
                continue
            for cells in area.sqref.ranges:
                for row in ws[cells.coord] if cells.size["rows"] * cells.size["columns"] > 1 else ((ws[cells.coord],),):
                    wrong += [(ws.title, c.coordinate, c.number_format) for c in row if "%" in c.number_format or c.number_format in ("0", "0.0", "#,##0.00")]
    assert not wrong, wrong[:10]
