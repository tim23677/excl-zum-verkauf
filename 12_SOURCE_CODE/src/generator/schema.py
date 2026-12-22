"""Versioned data schema for the Import Assistant: tables, columns (DE/EN), sheet names and fixed words.

Written once per build from the same definitions that create the workbooks, so both can never drift apart.
Usage: python3 schema.py OUT.json
"""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config as C
import fw
import v4_labels
import v6

import build as B

SCHEMA_VERSION = 6
WORDS = ("yes", "no", "t_inv", "t_cn", "p_pay", "p_ref", "p_disc")


def make():
    with tempfile.TemporaryDirectory() as tmp:
        b = B.build(os.path.join(tmp, "schema.xlsx"), "ultimate", "de", "blank")
    tables = {name: {"sheet": t.sheet, "cols": {c.key: {"de": c.de, "en": c.en, "calc": c.kind.startswith("c_")} for c in t.cols}}
              for name, t in b.TT.items()}
    words = {}
    for ix, lang in enumerate(("de", "en")):
        words[lang] = {k: fw.LABELS[k][ix] for k in WORDS}
        words[lang].update({f"a_{k}": v[ix] for k, v in v6.ASSIGN.items()})
        words[lang]["kinds"] = [k[ix] for k in v6.KINDS]
        words[lang]["income"], words[lang]["expense"] = v4_labels.ty(lang)[:2]
    return {
        "version": SCHEMA_VERSION, "product": C.VERSION,
        "sheets": {k: {"de": v[0], "en": v[1]} for k, v in fw.SHEETS.items()},
        "tables": tables, "words": words, "bankHeaderRow": v6.FIRST - 1,
        "bank": [{"key": k, "de": de, "en": en, "width": w} for k, de, en, w in v6.BANK_COLUMNS],
    }


def main():
    with open(sys.argv[1], "w", encoding="utf-8", newline="\n") as fh:
        json.dump(make(), fh, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


if __name__ == "__main__":
    main()
