#!/usr/bin/env python3
"""Inline engine.js and export.js into app.html -> one offline HTML file per language.

The CSP allows only the three inline scripts (by SHA-256) and forbids every network request.
Deterministic: same sources give byte-identical output.
Usage: python3 build_assistant.py OUT_DIR
"""
import base64
import hashlib
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAMES = {"de": "Optivance_Import_Assistent.html", "en": "Optivance_Import_Assistant.html"}


def render(lang: str) -> str:
    html = (HERE / "app.html").read_text(encoding="utf-8")
    for mark, name in (("__ENGINE__", "engine.js"), ("__EXPORT__", "export.js")):
        js = (HERE / name).read_text(encoding="utf-8")
        if "</script" in js.lower():
            raise SystemExit(f"{name} must not contain a closing script tag")
        html = html.replace(mark, js)
    html = html.replace("__LANG__", lang)
    hashes = " ".join(
        "'sha256-%s'" % base64.b64encode(hashlib.sha256(body.encode()).digest()).decode()
        for body in re.findall(r"<script[^>]*>(.*?)</script>", html, re.S)
    )
    style = "'sha256-%s'" % base64.b64encode(hashlib.sha256(
        re.search(r"<style>(.*?)</style>", html, re.S).group(1).encode()).digest()).decode()
    csp = (f"default-src 'none'; script-src {hashes}; style-src {style}; worker-src blob:; "
           "connect-src 'none'; img-src 'none'; object-src 'none'; form-action 'none'; base-uri 'none'")
    return html.replace("__CSP__", csp)


def build(out_dir: str) -> list:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for lang, name in NAMES.items():
        path = out / name
        path.write_text(render(lang), encoding="utf-8", newline="\n")
        written.append(path)
    return written


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    for p in build(sys.argv[1]):
        print(p, p.stat().st_size)
