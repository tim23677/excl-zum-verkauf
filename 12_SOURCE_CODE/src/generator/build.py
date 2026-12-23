"""Build one workbook: python build.py --tier pro --lang de --mode demo --out build/xlsx/x.xlsx"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import v6

import config as C
import core
import demo
from fw import Builder

ORDER = {
    "lite": ["start", "dash", "inc", "exp", "ana", "dq", "set"],
    "basic": ["start", "dash", "inc", "exp", "fix", "rcur", "bbud", "sgoal", "yc", "ana", "dq", "set"],
    "pro": ["start", "dash", "inc", "exp", "fix", "rcur", "sgoal", "cust", "supp", "inv", "pay", "rec", "pab", "dun", "cashm", "bdata", "brep", "bank", "rules", "bud", "tax", "res", "liq", "health", "yc", "rep", "close", "quote", "ana", "dq", "set"],
    "ultimate": ["start", "dash", "inc", "exp", "fix", "rcur", "sgoal", "cust", "supp", "inv", "pay", "rec", "pab", "dun", "cashm", "bdata", "brep", "bank", "rules", "bud", "tax", "res", "liq", "health", "yc", "rep", "close", "quote",
                 "proj", "item", "move", "calc", "be", "scen", "fc", "goal", "kpi", "ecom", "loan", "pers", "invest", "stress", "subs", "fx", "ana", "dq", "set"],
}


def build(path, tier, lang, mode, ds=None, cache=None, render=False, finish=None):
    """finish: called with the builder before the file is closed; used by tests to add their own sheets."""
    ds = ds if ds is not None else demo.make(lang, tier, mode)
    b = Builder(path, tier, lang, mode, ds, cache=cache, render=render)
    b.wb.set_properties({"title": f"{C.PRODUCT} {C.TIER_NAME[tier]}", "author": C.BRAND, "company": C.BRAND, "created": C.RELEASED,
                         "comments": f"v{C.VERSION} – {C.SLOGAN}"})
    for k in ORDER[tier]:
        b.add_sheet(k)
    core.build_schema(b)
    import v4
    if not b.lite:
        v4.extend_schema(b)
    if b.pro:
        import pro
        pro.extend_schema(b)
        import v4_pro
        v4_pro.extend_schema(b)
        v6.extend_schema(b)
    if b.ult:
        import ultimate
        ultimate.extend_schema(b)
        import v4_ult
        v4_ult.extend_schema(b)
    v6.build_start(b)
    core.build_settings(b, ORDER[tier])
    core.build_ledger(b, "inc", "tblInc", "Einnahmen", "Income", ds["income"],
                      "Einnahmen ohne Rechnung (z. B. Barverkauf). Rechnungen gehören auf das Blatt Rechnungen." if b.pro else "Alle Einnahmen erfassen.",
                      "Income without an invoice (e.g. cash sales). Invoices belong on the Invoices sheet." if b.pro else "Record all income.")
    core.build_ledger(b, "exp", "tblExp", "Ausgaben", "Expenses", ds["expense"], "Alle Ausgaben erfassen.", "Record all expenses.")
    if not b.lite:
        v4.build(b)
    if b.pro:
        pro.build(b)
        v4_pro.build(b)
        v6.build(b)
        import v5
        v5.build(b)
    if b.ult:
        ultimate.build(b)
        v4_ult.build(b)
    core.build_analysis(b)
    import v4_dash
    v4_dash.build(b)
    core.build_dq(b)
    b.apply_money()
    if finish:
        finish(b)
    b.wb.close()
    return b


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--tier", default="basic")
    ap.add_argument("--lang", default="de")
    ap.add_argument("--mode", default="demo")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    build(a.out, a.tier, a.lang, a.mode)
    print("built", a.out)
