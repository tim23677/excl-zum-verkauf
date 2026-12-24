"""Compares two source states of the import engine: the normal way at nine sizes and the worst cases of duplicate search and matching.

    python bench_v62.py OLD_SRC      measures (about one hour), appends to results_v62.jsonl
    python bench_v62.py              writes PERFORMANCE_BEFORE_AFTER.md and FINAL_PERFORMANCE_BENCHMARKS.json from the measured values

OLD_SRC is the folder 12_SOURCE_CODE/src of the older state (git worktree). Same machine, same files, same Node version, runs alternating.
Measured with Node, neither in a browser nor in Excel. A case that needs more than LIMIT seconds ends the series of that version.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from statistics import median

import bench_v6 as B
from bench_v61 import SIZES, version_of

HERE = Path(__file__).resolve().parent
NEW_SRC, OUT, LIMIT = HERE.parent / "12_SOURCE_CODE" / "src", HERE / "results_v62.jsonl", 120
WORST = {"other_names": "Gleicher Tag und Betrag, andere Namen (gegen bekannte Umsätze)", "other_ids": "Gleicher Tag und Betrag, andere Transaktions-ID (gegen bekannte Umsätze)",
         "same_text": "Gleicher Text, andere End-to-End-Referenz (in einer Datei)", "equal_invoices": "Gleich hohe offene Rechnungen, Zuordnung über den Namen"}
WORST_SIZES = (1000, 3000, 6000, 12_000, 50_000, 100_000, 250_000, 500_000, 1_000_000)


def node(*args, limit=LIMIT):
    try:
        res = subprocess.run(["node", "--max-old-space-size=6000", *map(str, args)], capture_output=True, text=True, timeout=limit)
    except subprocess.TimeoutExpired:
        return {"error": f"abgebrochen nach {limit} s"}
    return json.loads(res.stdout) if res.returncode == 0 else {"error": res.stderr.strip()[-200:]}


def measure(old):
    env, sources = B.old.environment(), {version_of(old): old, version_of(NEW_SRC): NEW_SRC}
    with tempfile.TemporaryDirectory() as tmp, OUT.open("w", encoding="utf-8") as fh:
        def note(**row):
            fh.write(json.dumps({**row, "env": env}) + "\n")
            fh.flush()
            print({k: v for k, v in row.items() if k != "env"}, flush=True)
        schema, book = Path(tmp, "schema.json"), Path(tmp, "demo.xlsx")
        subprocess.run([sys.executable, NEW_SRC / "generator" / "schema.py", schema], check=True)
        subprocess.run([sys.executable, NEW_SRC / "generator" / "build.py", "--tier", "pro", "--lang", "de", "--out", book], check=True, capture_output=True)
        for case in WORST:
            stopped = set()
            for n in WORST_SIZES:
                for rep in range(3 if n < 50_000 else 1):
                    for version, src in sources.items():
                        if version not in stopped:
                            row = node(HERE / "bench_worst.js", src, case, n)
                            note(kind="worst", case=case, version=version, n=n, rep=rep, **row)
                            if "error" in row:
                                stopped.add(version)
        for n in SIZES:
            csv = Path(tmp, f"{n}.csv")
            B.old.write_csv(B.old.bank_rows(n), csv)
            for rep in range(1 if n >= 1_000_000 else 2 if n >= 500_000 else 3):
                for version, src in sources.items():
                    made = Path(tmp, "o.xlsx")
                    row = node(HERE / "bench_engine_v6.js", "v6", Path(src, "engine"), csv, book, schema, made, limit=900)
                    if made.exists():
                        row["file_bytes"] = made.stat().st_size
                        made.unlink()
                    note(kind="normal", version=version, n=n, rep=rep, **row)
            csv.unlink()


def number(x, digits):
    return f"{x:,.{digits}f}".replace(",", "§").replace(".", ",").replace("§", ".")


def report():
    data = [json.loads(x) for x in OUT.read_text(encoding="utf-8").splitlines()]
    before, after = sorted({d["version"] for d in data})

    def mid(version, n, key, kind="normal", case=None):
        v = [d[key] for d in data if d["kind"] == kind and d.get("case") == case and d["version"] == version and d["n"] == n and key in d]
        return median(v) if v else None

    def table(title, sizes, key, scale, digits, **which):
        lines = [f"### {title}", "", f"| Zeilen | {before} | {after} | Änderung |", "|---:|---:|---:|---:|"]
        for n in sizes:
            a, b = (mid(v, n, key, **which) for v in (before, after))
            if a is None and b is None:
                continue
            show = [number(x / scale, digits) if x is not None else "nicht fertig" for x in (a, b)]
            lines.append(f"| {number(n, 0)} | {show[0]} | {show[1]} | " + (f"{number((b / a - 1) * 100, 0)} % |" if a and b else "– |"))
        return [*lines, ""]
    env = data[-1]["env"]
    text = [f"# Leistung vorher und nachher ({before} gegen {after})", "",
            "Gemessen mit `bench_v62.py`: gleicher Rechner, gleiche Dateien, Läufe im Wechsel, Median (ungünstige Fälle ab 50.000 Zeilen ein Lauf, darunter drei; üblicher Weg drei, ab 500.000 zwei, bei 1.000.000 einer). Rohdaten: `results_v62.jsonl`.",
            f"Gemessen mit Node, nicht im Browser und nicht in Excel. Umgebung: {env.get('cpu')}, {env.get('cores')} Kerne, {env.get('ram_mb')} MB, Node {env.get('node')}.",
            f"„nicht fertig“: ein Lauf brauchte mehr als {LIMIT} Sekunden oder brach ab; größere Dateien wurden für diese Version dann nicht mehr gemessen.", "",
            "## Ungünstigste Fälle (viele gleiche Beträge am selben Tag)", ""]
    for case, title in WORST.items():
        text += table(title + ", Sekunden", WORST_SIZES, "seconds", 1, 2, kind="worst", case=case)
    text += ["## Üblicher Weg", "", *table("Einlesen, Prüfen und Abgleich mit verbundener Mappe, Sekunden", SIZES, "import_s", 1, 2), *table("Mappe schreiben und kontrollieren, Sekunden", SIZES, "takeover_s", 1, 2),
             *table("Höchster Arbeitsspeicher, MB", SIZES, "peak_rss_mb", 1, 0), *table("Rechenzeit der CPU, Sekunden", SIZES, "cpu_s", 1, 2), *table("Größe der geschriebenen Mappe, KB", SIZES, "file_bytes", 1024, 0)]
    names = {"import_s": "Einlesen", "takeover_s": "Schreiben", "peak_rss_mb": "Arbeitsspeicher", "file_bytes": "Dateigröße"}
    worse = []
    for key, name in names.items():
        for n in SIZES:
            a, b = mid(before, n, key), mid(after, n, key)
            if a and b and b > 1.05 * a:
                worse.append(f"- {name} bei {number(n, 0)} Zeilen: {number((b / a - 1) * 100, 0)} % mehr")
    text += ["## Verschlechterungen über 5 %", "", *(worse or ["Keine."]), ""]
    if worse:
        text += ["Ob das Messschwankungen sind, ist nicht untersucht. Die benachbarten Größen zeigen diese Unterschiede nicht.", ""]
    (HERE / "PERFORMANCE_BEFORE_AFTER.md").write_text("\n".join(text), encoding="utf-8")
    final = {"before": before, "after": after, "environment": env, "method": "Node, median; not a browser or Excel measurement", "limit_s": LIMIT,
             "worst_cases": [{"case": c, "rows": n, "before_s": mid(before, n, "seconds", "worst", c), "after_s": mid(after, n, "seconds", "worst", c)} for c in WORST for n in WORST_SIZES],
             "normal": [{"rows": n, **{f"{k}_{name}": mid(v, n, k) for k in ("import_s", "takeover_s", "peak_rss_mb", "cpu_s", "file_bytes") for name, v in (("before", before), ("after", after))}} for n in SIZES]}
    (HERE / "FINAL_PERFORMANCE_BENCHMARKS.json").write_text(json.dumps(final, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) == 2:
        measure(Path(sys.argv[1]))
    report()
