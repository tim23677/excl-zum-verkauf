"""Aggregate results.jsonl (written by bench.py) into PERFORMANCE_REPORT.md, summary.json and charts (median, min-max)."""
import json
import os
import statistics as st

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
COLORS = {"v4": "#f47230", "v5": "#257de0"}
runs = [json.loads(l) for l in open(os.path.join(HERE, "results.jsonl"), encoding="utf-8")]


def values(r):
    """One run -> metrics. 'results' = seconds from new bank rows to recalculated results (not counting file load)."""
    o = r["office"]
    if o.get("status") != "ok":
        return None
    e = r.get("engine", {})
    imp = e.get("parse_categorise_s", 0) + e.get("export_tsv_s", 0)
    return {"results_s": imp + o["full_recalc_s"], "import_s": imp if e else None, "load_s": o["load_s"], "full_recalc_s": o["full_recalc_s"],
            "incremental_s": o["incremental_s"], "save_s": o["save_s"], "cpu_s": o["cpu_s"], "peak_rss_mb": o["peak_rss_mb"],
            "file_mb": o["file_bytes"] / 1e6, "formulas": r["formulas"]}


groups = {}
for r in runs:
    groups.setdefault((r["version"], r["n"]), []).append(values(r))
summary = {}
for (v, n), vals in groups.items():
    ok = [x for x in vals if x]
    s = {"runs": len(vals), "ok": len(ok)}
    for k in (ok[0] if ok else {}):
        col = [x[k] for x in ok if x[k] is not None]
        if col:
            s[k] = {"median": st.median(col), "min": min(col), "max": max(col)}
    summary[f"{v}_{n}"] = s
json.dump(summary, open(os.path.join(HERE, "summary.json"), "w"), indent=1)

sizes = sorted({n for _, n in groups})


def med(v, n, k):
    return summary.get(f"{v}_{n}", {}).get(k, {}).get("median")


METRICS = [("results_s", "Neue Bankzeilen bis Ergebnis (s)"), ("load_s", "Datei öffnen (s)"), ("incremental_s", "Eine Zelle ändern (s)"),
           ("save_s", "Speichern (s)"), ("peak_rss_mb", "Spitzen-Arbeitsspeicher (MB)"), ("file_mb", "Dateigröße (MB)")]
fig, axes = plt.subplots(3, 2, figsize=(11, 12))
for ax, (k, title) in zip(axes.flat, METRICS):
    for v, label in (("v4", "V4"), ("v5", "V5")):
        xs = [n for n in sizes if med(v, n, k) is not None]
        ys = [med(v, n, k) for n in xs]
        ax.plot(xs, ys, color=COLORS[v], lw=2, marker="o", ms=6, label=label)
        ax.annotate(label, (xs[-1], ys[-1]), textcoords="offset points", xytext=(6, 4), fontsize=9, color="#191919")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_title(title, fontsize=11, color="#191919", loc="left")
    ax.set_xlabel("Bankzeilen", fontsize=9, color="#666666")
    ax.grid(True, color="#e6e6e6", lw=0.7)
    ax.spines[["top", "right"]].set_visible(False)
    ax.tick_params(colors="#666666", labelsize=8)
    ax.legend(frameon=False, fontsize=9)
fig.suptitle("V4 gegen V5, Median je Zeilenzahl (LibreOffice, nicht Excel; logarithmische Achsen)", fontsize=12)
fig.tight_layout()
fig.savefig(os.path.join(HERE, "v4_vs_v5.png"), dpi=130)


def cell(v, n, k, digits=2):
    s = summary.get(f"{v}_{n}", {})
    if k not in s:
        return "–"
    x = s[k]
    f = lambda a: f"{a:,.{digits}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f(x["median"]) if s["ok"] < 2 else f"{f(x['median'])} ({f(x['min'])}–{f(x['max'])})"


env = runs[0]["env"]
out = ["# Leistungsbericht V4 gegen V5", "",
       "Alle Werte sind **gemessen** mit `bench.py` (Median, in Klammern Minimum–Maximum). Gemessen wurde mit LibreOffice, **nicht mit Microsoft Excel**.", "",
       f"Umgebung: {env['cpu']}, {env['cores']} Kerne, {env['ram_mb']} MB RAM, {env['os']}, Python {env['python']}, Node {env['node']}, {env['libreoffice']}", "",
       "- **V4:** Bankzeilen stehen im Formelblatt „Bankimport“.", "- **V5:** dieselbe CSV läuft durch den Import-Assistenten (JavaScript, hier in Node), die Werte stehen im Blatt „Bankdaten“.",
       "- **Bis Ergebnis:** V4 = vollständige Neuberechnung; V5 = Import + Export + Neuberechnung. Das manuelle Einfügen ist in keinem Wert enthalten.",
       "- **Arbeitsspeicher:** Summe der RSS aller LibreOffice-Prozesse; gemeinsam genutzte Seiten können doppelt zählen.", "", "![Vergleich](v4_vs_v5.png)", ""]
for k, title in METRICS[:1] + [("import_s", "Nur V5-Import inkl. Export (s)")] + METRICS[1:] + [("full_recalc_s", "Vollständige Neuberechnung (s)"), ("cpu_s", "CPU-Zeit LibreOffice (s)"), ("formulas", "Formelzellen")]:
    out += [f"## {title}", "", "| Zeilen | V4 | V5 |", "|---:|---:|---:|"]
    d = 0 if k in ("peak_rss_mb", "formulas") else 3 if k == "import_s" else 2
    out += [f"| {n:,} | {cell('v4', n, k, d)} | {cell('v5', n, k, d)} |".replace(f"| {n:,} |", f"| {n:,} |".replace(",", "."), 1) for n in sizes]
    out.append("")
out += ["## Anzahl der Läufe", "", "| Zeilen | V4 | V5 |", "|---:|---:|---:|"]
out += [f"| {n} | {summary.get(f'v4_{n}', {}).get('ok', 0)} | {summary.get(f'v5_{n}', {}).get('ok', 0)} |" for n in sizes]
open(os.path.join(HERE, "PERFORMANCE_REPORT.md"), "w", encoding="utf-8").write("\n".join(out) + "\n")
print("\n".join(out[10:]))
