"""Small Professional workbook with known entries for session.test.js. Usage: make_books.py OUT.xlsx SCHEMA.json"""
import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "generator"))
import build as B  # noqa: E402 - needs the path above
import demo  # noqa: E402
import schema  # noqa: E402

D = dt.date
ds = demo.make("de", "pro", "blank")
ds["asof"] = D(2026, 12, 31)
ds["customers"] = [{"id": f"K{i}", "name": n, "city": "", "terms": 14, "mail": ""} for i, n in enumerate(("Bergmann Technik", "Atelier Brandt"))]
ds["suppliers"] = [{"id": "L1", "name": "Stahl Nord", "city": "", "terms": 14, "mail": ""}]
inv = {"type": "Rechnung", "due": None, "desc": "", "rate": 0.19, "ref": "", "canc": ""}
ds["invoices"] = [{**inv, "id": "R1", "date": D(2026, 3, 1), "cust": "Bergmann Technik", "net": 1000.0}, {**inv, "id": "R2", "date": D(2026, 3, 2), "cust": "Atelier Brandt", "net": 500.0},
                  {**inv, "id": "R3", "date": D(2026, 3, 3), "cust": "Atelier Brandt", "net": 200.0, "canc": "Ja"}, {**inv, "id": "G4", "type": "Gutschrift", "date": D(2026, 3, 4), "cust": "Bergmann Technik", "net": 100.0}]
ds["payments"] = [{"id": "Z1", "date": D(2026, 3, 9), "inv": "R2", "type": "Zahlung", "amt": 95.0, "method": "", "bank": ""}, {"id": "Z2", "date": D(2026, 3, 9), "inv": "R2", "type": "Skonto", "amt": 5.0, "method": "", "bank": ""},
                  {"id": "Z3", "date": D(2026, 3, 9), "inv": "G4", "type": "Rückerstattung", "amt": 19.0, "method": "", "bank": ""}]
exp = {"cat": "Material", "supp": "", "desc": "x", "rate": 0.19, "gin": None, "bank": "", "due": D(2026, 3, 1), "ref": ""}
ds["expense"] = [{**exp, "id": "A1", "date": D(2026, 3, 1), "net": 1000.0, "paid": D(2026, 3, 2)}, {**exp, "id": "A2", "date": D(2026, 3, 5), "net": 200.0, "supp": "Stahl Nord", "ref": "L-4711", "paid": None},
                 {**exp, "id": "A3", "date": D(2026, 3, 5), "net": 0.0, "paid": None}]
ds["income"] = [{"id": "E1", "date": D(2026, 3, 5), "cat": "Beratung", "desc": "bar", "cust": "", "net": 84.03, "rate": 0.19, "gin": 100.0, "ref": "", "bank": ""}]
ds["cashm"] = [{"id": "G1", "date": D(2026, 3, 6), "kind": "Privateinlage", "desc": "", "amt": 300.0, "account": "", "bank": ""}]
ds["rates"] = [0.0, 0.07, 0.19]
ds.setdefault("v4", {})["rules"] = [{"kw": "MIETE", "scope": "Ausgabe", "cat": "Miete", "rate": 0.0, "note": ""}]
B.build(sys.argv[1], "pro", "de", "demo", ds=ds)
Path(sys.argv[2]).write_text(json.dumps(schema.make()), encoding="utf-8")
