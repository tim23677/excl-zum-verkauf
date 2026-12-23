"""Compares the import engine of two source states on the same machine, files and Node version, runs alternating.

    python bench_v61.py OLD_SRC WORKBOOK.xlsx SCHEMA.json CSV_DIR     measures and writes results_v61.jsonl and PERFORMANCE_BEFORE_AFTER.md

OLD_SRC is the folder 12_SOURCE_CODE/src of the older state (git worktree). CSV files <rows>.csv are made when they are missing.
"""
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from statistics import median

import bench_v6 as B

HERE, SIZES = Path(__file__).resolve().parent, (100, 1000, 5000, 10_000, 50_000, 100_000, 250_000, 500_000, 1_000_000)
NEW_SRC = HERE.parent / "12_SOURCE_CODE" / "src"


def version_of(src):
    return re.search(r"VERSION = .([0-9.]+)", Path(src, "generator", "config.py").read_text(encoding="utf-8"))[1]


def measure(old, book, schema, csv_dir):
    out, env = HERE / "results_v61.jsonl", B.old.environment()
    with open(out, "w", encoding="utf-8") as fh, tempfile.TemporaryDirectory() as tmp:
        for n in SIZES:
            csv = Path(csv_dir, f"{n}.csv")
            if not csv.exists():
                B.old.write_csv(B.old.bank_rows(n), csv)
            for rep in range(1 if n >= 1_000_000 else 2 if n >= 500_000 else 3):
                for version, src in ((version_of(old), old), (version_of(NEW_SRC), NEW_SRC)):
                    made = Path(tmp, "o.xlsx")
                    res = subprocess.run(["node", "--max-old-space-size=6000", HERE / "bench_engine_v6.js", "v6", Path(src, "engine"), csv, book, schema, made], capture_output=True, text=True)
                    row = {"version": version, "n": n, "rep": rep, "env": env, **(json.loads(res.stdout) if res.returncode == 0 else {"error": res.stderr[-300:]})}
                    if made.exists():
                        row["file_bytes"] = made.stat().st_size
                        made.unlink()
                    fh.write(json.dumps(row) + "\n")
                    fh.flush()
                    print(version, n, rep, {k: row.get(k) for k in ("import_s", "takeover_s", "peak_rss_mb", "file_bytes", "error")}, flush=True)


def report():
    data = [json.loads(x) for x in (HERE / "results_v61.jsonl").read_text(encoding="utf-8").splitlines()]

    BEFORE, AFTER = sorted({d["version"] for d in data})  # noqa: N806

    def mid(version, n, key):
        v = [d[key] for d in data if d["version"] == version and d["n"] == n and key in d]
        return median(v) if v else None

    def table(title, key, scale, digits):
        lines = [f"## {title}", "", f"| Zeilen | {BEFORE} | {AFTER} | Änderung |", "|---:|---:|---:|---:|"]
        for n in SIZES:
            a, b = mid(BEFORE, n, key), mid(AFTER, n, key)
            show = [f"{x / scale:,.{digits}f}".replace(",", "§").replace(".", ",").replace("§", ".") if x is not None else "Fehler" for x in (a, b)]
            lines.append(f"| {n:,} | ".replace(",", ".") + f"{show[0]} | {show[1]} | " + (f"{(b / a - 1) * 100:+.0f} % |" if a and b else "– |"))
        return [*lines, ""]
    env = data[-1]["env"]
    text = [f"# Leistung vorher und nachher ({BEFORE} gegen {AFTER})", "",
            "Gemessen mit `bench_v61.py`: gleicher Rechner, gleiche CSV-Dateien, gleiche Mappe, Läufe im Wechsel. Median aus drei Läufen, ab 500.000 Zeilen zwei, bei 1.000.000 einer. Messwerte: `results_v61.jsonl`.",
            "Gemessen mit Node, nicht im Browser und nicht in Excel." + (f" Umgebung: {env.get('cpu')}, {env.get('cores')} Kerne, Node {env.get('node')}." if env else ""), "",
            *table("Einlesen, Prüfen und Abgleich mit verbundener Mappe (s)", "import_s", 1, 2), *table("Mappe schreiben und kontrollieren (s)", "takeover_s", 1, 2),
            *table("Höchster Arbeitsspeicher des ganzen Wegs (MB)", "peak_rss_mb", 1, 0), *table("Größe der geschriebenen Mappe (KB)", "file_bytes", 1024, 0)]
    goal = 100_000, 250_000, 500_000, 1_000_000

    def change(key, n):
        a, b = mid(BEFORE, n, key), mid(AFTER, n, key)
        return None if a is None or b is None else (b / a - 1) * 100

    def total(n):
        a, b = [(mid(v, n, "import_s") or 0) + (mid(v, n, "takeover_s") or 0) + (mid(v, n, "link_s") or 0) for v in (BEFORE, AFTER)]
        return (b / a - 1) * 100
    text += ["## Ziele", "", "| Ziel | Ergebnis bei " + " / ".join(f"{n:,}".replace(",", ".") for n in goal) + " Zeilen |", "|---|---|",
             "| Große Daten mindestens 30 % schneller (ganzer Weg) | " + " / ".join(f"{total(n):+.0f} %" for n in goal) + " |",
             "| Mindestens 40 % weniger Arbeitsspeicher | " + " / ".join(f"{change('peak_rss_mb', n):+.0f} %" for n in goal) + " |",
             "| Mindestens 25 % kleinere Mappen | " + " / ".join(f"{change('file_bytes', n):+.0f} %" for n in goal) + ". **Nicht erreicht.** Der größte Teil der Datei sind die Umsätze selbst; Felder wegzulassen würde Nachweise kosten. |", "",
             "Öffnen, Berechnen und Speichern in LibreOffice sind bei 100.000 Zeilen gegenüber der alten Version nicht messbar schneller (Laden 5,0–5,6 s gegen 4,8–4,9 s, Speichern 23,9–26,3 s gegen 26,6–27,2 s). In Excel wurde keine Zeit gemessen."]
    (HERE / "PERFORMANCE_BEFORE_AFTER.md").write_text("\n".join(text) + "\n", encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) == 5:
        measure(*sys.argv[1:])
    report()
