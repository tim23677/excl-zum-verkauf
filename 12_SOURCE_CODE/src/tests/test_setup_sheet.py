"""The macro-free setup sheet: progress of the first steps, computed by the workbook itself."""
import os
import sys

import openpyxl
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "generator"))
import build as B
import demo
from lo_recalc import recalc


def open_setup(tmp_path, tier, lang, mode, ds=None):
    src = tmp_path / f"{tier}_{mode}.xlsx"
    b = B.build(str(src), tier, lang, mode, ds=ds or demo.make(lang, "basic" if tier == "lite" else tier, mode))
    wb = openpyxl.load_workbook(recalc(str(src), str(tmp_path / "out")), data_only=True)
    ws = wb[b.sname("setup")]
    state = {k: wb[s][a].value for k, (s, a) in b.out.items() if k.startswith("setup_")}
    return wb, ws, state


@pytest.mark.parametrize("tier,lang", [("lite", "de"), ("basic", "en"), ("pro", "de"), ("ultimate", "en")])
def test_demo_workbook_is_fully_set_up(tmp_path, tier, lang):
    wb, ws, st = open_setup(tmp_path, tier, lang, "demo")
    assert wb.sheetnames[1] == ws.title                      # second tab, right after the start page
    assert st["setup_done"] == st["setup_total"] == 8
    assert not [k for k, v in st.items() if str(v).startswith("○")]


def test_empty_workbook_lists_what_is_missing(tmp_path):
    wb, ws, st = open_setup(tmp_path, "pro", "de", "empty")
    assert st["setup_income"].startswith("○") and st["setup_expense"].startswith("○")
    assert st["setup_done"] < st["setup_total"] == 8
    assert st["setup_bank"].startswith("–")                  # optional steps never count as missing
    links = [c.hyperlink for row in ws.iter_rows() for c in row if c.hyperlink]
    assert len(links) >= 9


def test_status_follows_the_inputs(tmp_path):
    ds = demo.make("de", "basic", "empty")
    ds["company"] = "Muster GmbH"
    ds["income"].append({"id": "E1", "date": __import__("datetime").date(ds["year"], 2, 1), "cat": ds["cat_inc"][0], "desc": "x", "net": 1.0, "rate": 0.19, "ref": "", "cust": ""})
    _, _, st = open_setup(tmp_path, "basic", "de", "empty", ds=ds)
    assert st["setup_company"].startswith("✔") and st["setup_income"].startswith("✔") and st["setup_expense"].startswith("○")
