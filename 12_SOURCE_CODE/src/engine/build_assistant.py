#!/usr/bin/env python3
"""Bundle the assistant into one offline HTML file per language.

The CSP allows only the two inline scripts (by SHA-256) and the worker created from them, and forbids every network request.
Deterministic: same sources give byte-identical output.
Usage: python3 build_assistant.py OUT_DIR
"""
import base64
import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "generator"))
import schema  # noqa: E402 - needs the path above

NAMES = {"de": "Optivance_Import_Assistent.html", "en": "Optivance_Import_Assistant.html"}
# reduced page for Lite and Basic: only "move to V6" and "check backup"
TOOLS = {"de": "Optivance_Umzug_und_Sicherung.html", "en": "Optivance_Move_and_Backup.html"}
LIBS = ["parse.js", "formats.js", "engine.js", "match.js", "xlsx.js", "export.js", "session.js", "migrate.js", "worker.js", "i18n.js"]
STYLE_ATTRIBUTE = "'unsafe-inline'"      # styles only; scripts are restricted to the listed hashes


def source(name: str) -> str:
    text = (HERE / name).read_text(encoding="utf-8")
    if re.search(r"</script|<!--" if name.endswith(".js") else r"</style", text, re.I):
        raise SystemExit(f"{name} must not contain a closing tag of its own element")
    return text


def sha(body: str) -> str:
    return f"'sha256-{base64.b64encode(hashlib.sha256(body.encode()).digest()).decode()}'"


def render(lang: str, data: dict, mode: str) -> str:
    libs, ui = "\n".join(source(n) for n in LIBS), source("ui.js")
    csp = (f"default-src 'none'; script-src {sha(libs)} {sha(ui)}; worker-src blob:; style-src {STYLE_ATTRIBUTE}; connect-src 'none'; "
           "img-src 'none'; form-action 'none'; base-uri 'none'")
    parts = {"__LANG__": lang, "__MODE__": mode, "__VERSION__": data["product"], "__CSP__": csp, "__STYLE__": source("style.css"),
             "__SCHEMA__": json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")).replace("<", "\\u003c"), "__LIBS__": libs, "__UI__": ui}
    return re.sub("|".join(parts), lambda m: parts[m[0]], (HERE / "app.html").read_text(encoding="utf-8"))


def build(out_dir: str) -> list[Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    data, written = schema.make(), []
    for mode, names in (("full", NAMES), ("tools", TOOLS)):
        for lang, name in names.items():
            path = out / name
            path.write_text(render(lang, data, mode), encoding="utf-8", newline="\n")
            written.append(path)
    return written


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    for p in build(sys.argv[1]):
        print(p, p.stat().st_size)
