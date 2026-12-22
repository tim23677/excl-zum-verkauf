#!/usr/bin/env python3
"""Reproducible benchmark of version 5 against version 6: same machine, same CSV files, same LibreOffice.

import    CSV -> checked rows -> clipboard text (Node runs the same JavaScript as the assistant)
workbook  the same rows in the bank sheet of the Professional demo: open, recalculate, change one cell, save, memory, CPU, file size
          V5: rows written by the V5 generator (V5 has no other way than pasting); V6: rows written by the takeover of the assistant
Version 5 is taken from git (commit below). LibreOffice and Node only - this is NOT a Microsoft Excel measurement.

Usage: python3 bench_v6.py run [--sizes 100,1000,...] [--reps 3]    appends to results_v6.jsonl
       python3 bench_v6.py report                                 writes PERFORMANCE_REPORT.md
"""
import argparse
import datetime as dt
import json
import os
import statistics as st
import subprocess  # nosec B404 - fixed argument lists, no shell
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
SRC = REPO / "12_SOURCE_CODE" / "src"
V5_COMMIT = "f8505c9"
OUT = HERE / "results_v6.jsonl"
SIZES = "100,1000,5000,10000,50000,100000,250000,500000,1000000"
sys.path.insert(0, str(HERE / "V4_V5_archiv"))
import bench as old  # noqa: E402 - same CSV recipe and environment information as the V5 benchmark


def child(cmd, timeout=1200):
    res = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, timeout=timeout)
    if res.returncode:
        raise RuntimeError((res.stderr or res.stdout)[-300:].strip())
    return json.loads(res.stdout.strip().splitlines()[-1])


def attempt(cmd, timeout=1200):
    try:
        return child(cmd, timeout)
    except subprocess.TimeoutExpired:
        return {"status": f"timeout after {timeout} s"}
    except RuntimeError as e:
        return {"status": f"error: {e}"}


def run(sizes, reps, workbooks=True):
    env = old.environment()
    with tempfile.TemporaryDirectory(prefix="bench6_") as tmp, OUT.open("a", encoding="utf-8") as fh:
        tmp = Path(tmp)
        tar = subprocess.run(["git", "-C", str(REPO), "archive", V5_COMMIT, "12_SOURCE_CODE"], capture_output=True, check=True).stdout
        subprocess.run(["tar", "-x", "-C", str(tmp)], input=tar, check=True)
        v5 = tmp / "12_SOURCE_CODE" / "src"
        schema, empty = tmp / "schema.json", tmp / "demo.xlsx"
        subprocess.run([sys.executable, str(SRC / "generator" / "schema.py"), str(schema)], check=True)
        subprocess.run([sys.executable, str(SRC / "generator" / "build.py"), "--tier", "pro", "--lang", "de", "--out", str(empty)], check=True, capture_output=True)
        js, lo = HERE / "bench_engine_v6.js", HERE / "lobench.py"

        def note(version, kind, n, rep, result):
            fh.write(json.dumps({"version": version, "kind": kind, "n": n, "rep": rep, "utc": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"), "env": env, **result}) + "\n")
            fh.flush()
            print(version, kind, n, rep, json.dumps(result), flush=True)
        for n in sizes:
            csv, rows, book5, book6 = tmp / f"{n}.csv", tmp / f"{n}.json", tmp / f"v5_{n}.xlsx", tmp / f"v6_{n}.xlsx"
            old.write_csv(old.bank_rows(n), csv)
            times = reps if n <= 100_000 else 1 if n > 250_000 else min(reps, 2)
            for rep in range(reps):
                note("v5", "import", n, rep, attempt(["node", "--max-old-space-size=6000", js, "v5", v5 / "engine", csv]))
                note("v6", "import", n, rep, attempt(["node", "--max-old-space-size=6000", js, "v6", SRC / "engine", csv, schema]))
            made = attempt(["node", "--max-old-space-size=6000", js, "v6", SRC / "engine", csv, empty, schema, book6])
            note("v6", "takeover", n, 0, made)
            if workbooks and n <= 500_000:                                       # the V5 bank sheet ends at row 500,005
                attempt(["node", "--max-old-space-size=6000", js, "v5", v5 / "engine", csv, rows])
                attempt([sys.executable, HERE / "V4_V5_archiv" / "bench.py", "--build", v5 / "generator", n, rows, book5], 2400)
            for rep in range(times if workbooks else 0):
                for version, book in (("v5", book5), ("v6", book6)):
                    if book.exists():
                        note(version, "workbook", n, rep, attempt([sys.executable, lo, book, "Bankdaten", "B6"]))
            for f in (csv, rows, book5, book6):
                f.unlink(missing_ok=True)


# ---------------------------------------------------------------- report
ROWS = [("import", "import_s", "Import und Prüfung ohne verbundene Mappe (s)"), ("takeover", "import_s", "Import, Prüfung und Abgleich mit verbundener Mappe (s) – der normale Weg in V6"), ("import", "export_s", "Export für die Zwischenablage (s)"), ("import", "peak_rss_mb", "Arbeitsspeicher des Imports (MB)"), ("import", "cpu_s", "CPU-Zeit des Imports (s)"),
        ("takeover", "takeover_s", "Übernahme in die Mappe samt Kontrolllesen (s)"), ("takeover", "peak_rss_mb", "Arbeitsspeicher des ganzen Weges mit verbundener Mappe (MB, Node)"), ("browser", "import_s", "Im Browser (Chromium): Import und Abgleich mit verbundener Mappe (s)"), ("browser", "takeover_s", "Im Browser (Chromium): neue Mappe erzeugen und prüfen (s)"), ("workbook", "file_bytes", "Dateigröße der Mappe (MB)"), ("workbook", "load_s", "Mappe öffnen (s)"), ("workbook", "full_recalc_s", "Vollständige Neuberechnung (s)"),
        ("workbook", "incremental_s", "Eine Zelle ändern (s)"), ("workbook", "save_s", "Mappe speichern (s)"), ("workbook", "peak_rss_mb", "Arbeitsspeicher LibreOffice (MB)"), ("workbook", "cpu_s", "CPU-Zeit LibreOffice (s)")]


def number(x):
    return (f"{x:,.0f}" if x >= 100 else f"{x:.2f}").replace(",", "_").replace(".", ",").replace("_", ".")


def report():
    data = [json.loads(line) for line in OUT.read_text(encoding="utf-8").splitlines()]
    env = next(d["env"] for d in reversed(data) if "libreoffice" in d["env"])
    sizes = sorted({d["n"] for d in data})

    def cell(kind, key, version, n):
        hits = [d for d in data if (d["kind"], d["version"], d["n"]) == (kind, version, n)]
        values = [d[key] / (1e6 if key == "file_bytes" else 1) for d in hits if key in d]
        if not values:
            return None, ("–" if not hits else "nicht abgeschlossen")
        mid = st.median(values)
        return mid, number(mid) + (f" ({number(min(values))}–{number(max(values))})" if len(values) > 1 and max(values) >= 0.01 else "")
    out = ["# Leistungsbericht V5 gegen V6", "", "Gemessen mit `bench_v6.py` auf einem Rechner mit denselben CSV-Dateien. Median, in Klammern Minimum bis Maximum. **Nicht mit Microsoft Excel gemessen**, sondern mit Node und LibreOffice.", "",
           f"Umgebung: {env['cpu']}, {env['cores']} Kerne, {env['ram_mb']} MB RAM, Python {env['python']}, Node {env['node']}, {env['libreoffice']}.", "",
           "- **V5:** Stand Commit `" + V5_COMMIT + "`. Umsätze gelangen dort nur über Kopieren und Einfügen ins Blatt „Bankdaten“; diese Handarbeit ist nicht enthalten. Das Blatt endet bei Zeile 500.005.",
           "- **V6:** Der Assistent schreibt die Umsätze selbst in eine Kopie der Mappe und liest sie zur Kontrolle zurück. Je Zeile werden 18 statt der bisherigen Spalten geführt (Zuordnung, Referenzen, Konto).",
           "- Bei 250.000 Zeilen gibt es zwei, darüber einen Durchlauf mit LibreOffice.", ""]
    for kind, key, title in ROWS:
        out += [f"## {title}", "", "| Zeilen | V5 | V6 | V6 gegen V5 |", "|---:|---:|---:|---:|"]
        for n in sizes:
            (a, ta), (b, tb) = cell(kind, key, "v5", n), cell(kind, key, "v6", n)
            if ta == tb == "–":
                continue
            change = "–" if not a or not b or max(a, b) < 0.01 else f"{(b / a - 1) * 100:+.0f} %"
            out.append(f"| {f'{n:,}'.replace(',', '.')} | {ta} | {tb} | {change} |")
        out.append("")
    same = {}
    for d in data:
        if d["kind"] == "import" and "income" in d:
            same.setdefault(d["n"], set()).add((d["rows"], d["errors"], d["income"], d["expense"]))
    ok = all(len(v) == 1 for v in same.values())
    out += ["## Gleiche Ergebnisse", "", "Zeilenzahl, Fehler, Summe der Eingänge und Ausgänge sind in V5 und V6 " + ("bei allen Größen identisch." if ok else f"**nicht identisch**: {[n for n, v in same.items() if len(v) > 1]}"), ""]
    failed = [d for d in data if str(d.get("status", "ok")) != "ok"]
    if failed:
        out += ["## Nicht abgeschlossene Läufe", ""] + [f"- {d['version'].upper()} {d['kind']} {d['n']}: {d['status'][:160]}" for d in failed] + [""]
    (HERE / "PERFORMANCE_REPORT.md").write_text("\n".join(out), encoding="utf-8")
    print("report written")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=["run", "report"])
    ap.add_argument("--sizes", default=SIZES)
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--no-workbooks", action="store_true", help="only the assistant, without the long LibreOffice measurements")
    args = ap.parse_args()
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    if args.action == "run":
        run([int(x) for x in args.sizes.split(",")], args.reps, not args.no_workbooks)
    report()
