"""Fiscal year with a free start month: workbook (LibreOffice) against the independent Python reference."""
import datetime as dt
import os
import sys

import openpyxl
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "generator"))
import build as B
import demo
import reference
import reference_v4
import reference_v5
from lo_recalc import recalc
import tests_run as TR


def check(tmp_path, tier, ds):
    src = tmp_path / "fy.xlsx"
    b = B.build(str(src), tier, "de", "demo", ds=ds)
    out = recalc(str(src), str(tmp_path / "out"))
    exp = reference.compute(ds, tier)
    exp.update(reference_v4.compute(ds, tier, base=exp))
    for k in list(b.out):
        if k.startswith("dash_") and k[5:] in exp:
            exp[k] = exp[k[5:]]
    if tier != "basic":
        v5 = reference_v5.compute(ds, tier, today=dt.date.today())
        v5.pop("_flags")
        exp.update({k: (v[0] if isinstance(v, tuple) else v) for k, v in v5.items() if k.startswith("brep_")})
    keys = [k for k in exp if k in b.out]
    act, errs = TR.read_values(out, b.out, keys)
    n, mism = TR.compare(exp, act, b.out)
    assert errs == 0
    assert n > 100
    assert not mism, mism[:10]
    return out, b


@pytest.mark.parametrize("tier,start", [("basic", 4), ("ultimate", 4), ("pro", 10), ("ultimate", 1)])
def test_fiscal_year_matches_reference(tmp_path, tier, start):
    ds = demo.make("de", tier, "demo")
    ds["fy_month"] = start
    TR.boundary(ds)
    for yy in (ds["year"] - 1, ds["year"], ds["year"] + 1):    # rows on both sides of the fiscal boundary
        for d in (dt.date(yy, start, 1), dt.date(yy, start, 1) - dt.timedelta(days=1)):
            ds["income"].append({"id": f"F{d}", "date": d, "cat": ds["cat_inc"][0], "desc": "fy", "net": 77.7, "rate": 0.19, "ref": "", "cust": ""})
    check(tmp_path, tier, ds)
