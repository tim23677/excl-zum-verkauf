"""Release build: two-pass build so every formula cell carries a LibreOffice-calculated cached value.
Pass 1 builds without cache, LibreOffice recalculates, pass 2 rebuilds with the values stored as cache.
Usage: python3 -I release_build.py OUTDIR   (cached values are display convenience only; Excel/LibreOffice recalc on open)."""
import datetime as dt
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import openpyxl  # noqa: E402 - needs the path above
from lo_recalc import recalc  # noqa: E402 - needs the path above

import build as B  # noqa: E402 - needs the path above
import config as C  # noqa: E402 - needs the path above
import demo  # noqa: E402 - needs the path above

EPOCH = dt.datetime(1899, 12, 30)


def to_cache(v):
    if v is None:
        return None
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return v
    if isinstance(v, dt.datetime):
        return (v - EPOCH).total_seconds() / 86400.0
    if isinstance(v, dt.date):
        return (dt.datetime(v.year, v.month, v.day) - EPOCH).days
    if isinstance(v, str):
        return None if v.startswith("#") or v.startswith("Err:") else v
    return None


def build_variant(tier, lang, mode, outdir, tmp, maker=None, name=None):
    """maker: optional callable returning a fresh dataset (used for the industry demos); name: output file name."""
    maker = maker or (lambda: demo.make(lang, tier, mode))
    name = name or f"bcp_{tier}_{lang}_{mode}.xlsx"
    p1 = os.path.join(tmp, f"p1_{tier}_{lang}_{mode}_{abs(hash(name))}.xlsx")
    ds = maker()
    if ds["asof"] is None:            # empty workbooks show today's date: the stored results are those of the release day, so every build gives the same file
        ds["asof"] = C.RELEASED.date()
    b = B.build(p1, tier, lang, mode, ds=ds)
    rc = recalc(p1, os.path.join(tmp, "rc"))
    wb = openpyxl.load_workbook(rc, data_only=True)
    cache = {}
    for (sn, a1) in b.fc:
        try:
            cv = to_cache(wb[sn][a1].value)
            # formula cells that evaluate to an empty string come back as None: cache "" (otherwise xlsxwriter stores 0)
            cache[(sn, a1)] = "" if cv is None else cv
        except KeyError:
            pass
    out = os.path.join(outdir, name)
    ds2 = maker()
    B.build(out, tier, lang, mode, ds=ds2, cache=cache)
    return out, len(cache)


if __name__ == "__main__":
    outdir = sys.argv[1]
    os.makedirs(outdir, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        for tier in ("lite", "basic", "pro", "ultimate"):
            for lang in ("de", "en"):
                for mode in ("demo", "blank"):
                    out, n = build_variant(tier, lang, mode, outdir, tmp)
                    print(os.path.basename(out), "cached formula cells:", n)

    # industry demos (V4): Basic / Professional / Ultimate, fictional data
    if "--industries" in sys.argv:
        import industries
        with tempfile.TemporaryDirectory() as tmp:
            for ind in industries.INDUSTRIES:
                for tier in ("basic", "pro", "ultimate"):
                    for lang in ("de", "en"):
                        out, n = build_variant(tier, lang, "demo", outdir, tmp, maker=lambda i=ind, t=tier, lg=lang: industries.make(lg, t, i),
                                               name=f"bcp_{tier}_{lang}_industry_{ind}.xlsx")
                        print(os.path.basename(out), "cached formula cells:", n)
