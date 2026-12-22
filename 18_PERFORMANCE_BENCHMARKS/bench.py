"""Reproducible V4 vs V5 bank-volume benchmark.

V4: rows are written into the formula-based quick-import sheet (the V4 way), then the workbook is measured.
V5: the same CSV goes through the V5 import engine (Node, same JavaScript as the HTML assistant), the resulting
    values are written into the value-only bank data sheet, then the workbook is measured.
V4 sources come from git tag v4.0.0-final, so nothing outside the repository is needed.

Usage: python3 bench.py --version v4|v5 --sizes 1000,10000 --reps 3 [--timeout 900] [--out results.jsonl]
Every run appends one JSON line; report.py aggregates them. LibreOffice only - this is NOT an Excel measurement."""
import argparse
import datetime as dt
import json
import os
import platform
import random
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
ENGINE = os.path.join(REPO, "12_SOURCE_CODE", "src", "engine")
V4_TAG, V4_PATH = "v4.0.0-final", "12_COMPLETE_SOURCE_CODE"


def bank_rows(n):
    """Same recipe as the V4 load test: n rows, German formats, fixed seed per size."""
    rnd = random.Random(n)
    out = []
    for i in range(n):
        d = dt.date(2026, 1, 1) + dt.timedelta(days=rnd.randint(0, 270))
        out.append({"draw": d.strftime("%d.%m.%Y"), "araw": f"{rnd.uniform(-900, 900):.2f}".replace(".", ","),
                    "txt": f"Buchung {rnd.randint(1, 400)} Ref {i // 7}", "pur": f"VZ {rnd.randint(1, 9)}"})
    return out


def write_csv(rows, path):
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("Buchungstag;Betrag;Buchungstext;Verwendungszweck\n")
        fh.writelines(f"{r['draw']};{r['araw']};{r['txt']};{r['pur']}\n" for r in rows)


def build_workbook(src, n, data_file, out):
    """Runs in a child process (--build) so that V4 and V5 generator modules never mix."""
    sys.path.insert(0, src)
    import build as B
    import demo
    t = time.perf_counter()
    ds = demo.make("de", "pro", "demo")
    if data_file:   # V5: values produced by the engine
        with open(data_file, encoding="utf-8") as fh:
            rows = json.load(fh)
        ds["v4"]["bdata"] = [{"date": dt.date.fromisoformat(r[0]), "amt": r[1] / 100, "text": r[2], "purpose": r[3], "cat": r[4],
                              "rate": r[5], "net": None if r[6] is None else r[6] / 100} for r in rows]
        ds["v4"]["bank"] = []
        sheet, cell = "bdata", "B6"
    else:           # V4: raw text rows in the formula sheet
        ds["v4"]["bank"] = bank_rows(n)
        sheet, cell = "bank", "B15"
    b = B.build(out, "pro", "de", "demo", ds=ds)
    print(json.dumps({"build_s": round(time.perf_counter() - t, 3), "formulas": len(b.fc), "sheet": b.sname(sheet), "cell": cell}))


def child(cmd, timeout):
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout)[-400:])
    return json.loads(r.stdout.strip().splitlines()[-1])


def environment():
    cpu = next((l.split(":", 1)[1].strip() for l in open("/proc/cpuinfo") if l.startswith("model name")), "unknown")
    mem = next((int(l.split()[1]) // 1024 for l in open("/proc/meminfo") if l.startswith("MemTotal")), 0)
    ver = lambda c: subprocess.run(c, capture_output=True, text=True).stdout.strip()
    return {"cpu": cpu, "cores": os.cpu_count(), "ram_mb": mem, "os": platform.platform(), "python": platform.python_version(),
            "node": ver(["node", "--version"]), "libreoffice": ver(["soffice", "--version"])}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", choices=["v4", "v5", "v6"], required=True)
    ap.add_argument("--sizes", required=True)
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--timeout", type=int, default=900)
    ap.add_argument("--out", default=os.path.join(HERE, "results.jsonl"))
    a = ap.parse_args()
    env = environment()
    with tempfile.TemporaryDirectory(prefix="bench_") as tmp:
        if a.version == "v4":
            tar = subprocess.run(["git", "-C", REPO, "archive", V4_TAG, V4_PATH], capture_output=True, check=True).stdout
            subprocess.run(["tar", "-x", "-C", tmp], input=tar, check=True)
            src = os.path.join(tmp, V4_PATH, "src", "generator")
        else:
            src = os.path.join(REPO, "12_SOURCE_CODE", "src", "generator")
        for n in (int(x) for x in a.sizes.split(",")):
            book, data = os.path.join(tmp, f"{a.version}_{n}.xlsx"), ""
            if a.version != "v4":
                csv, data = os.path.join(tmp, f"{n}.csv"), os.path.join(tmp, f"{n}.json")
                write_csv(bank_rows(n), csv)
                child(["node", os.path.join(HERE, "bench_engine.js"), ENGINE, csv, data], a.timeout)
            info = child([sys.executable, os.path.abspath(__file__), "--build", src, str(n), data, book], a.timeout * 2)
            for rep in range(a.reps):
                rec = {"version": a.version, "n": n, "rep": rep, "build_s": info["build_s"], "formulas": info["formulas"], "env": env,
                       "utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}
                try:
                    if a.version != "v4":
                        rec["engine"] = child(["node", os.path.join(HERE, "bench_engine.js"), ENGINE, csv], a.timeout)
                    rec["office"] = child([sys.executable, os.path.join(HERE, "lobench.py"), book, info["sheet"], info["cell"]], a.timeout)
                except subprocess.TimeoutExpired:
                    rec["office"] = {"status": f"timeout after {a.timeout} s"}
                except RuntimeError as e:
                    rec["office"] = {"status": f"error: {e}"[:300]}
                with open(a.out, "a", encoding="utf-8") as fh:
                    fh.write(json.dumps(rec) + "\n")
                print(a.version, n, rep, json.dumps(rec.get("engine", {})), json.dumps(rec["office"]), flush=True)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--build":
        build_workbook(sys.argv[2], int(sys.argv[3]), sys.argv[4], sys.argv[5])
    else:
        main()
