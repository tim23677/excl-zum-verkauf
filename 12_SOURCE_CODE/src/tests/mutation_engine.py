#!/usr/bin/env python3
"""Mutation test of the critical JavaScript: small faults are put into a copy of the engine, one at a time; the fast tests must notice them.

Usage: python3 mutation_engine.py [--count 150] [--seed 6] [--out result.json]        reports surviving faults with file and line
"""
import argparse
import json
import random
import re
import shutil
import subprocess  # nosec B404 - fixed argument lists, no shell
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
FILES = {"match.js": 3, "session.js": 3, "engine.js": 3, "parse.js": 2, "formats.js": 1}       # weight
RULES = [(r" === ", " !== "), (r" !== ", " === "), (r" > ", " >= "), (r" < ", " <= "), (r" >= ", " > "), (r" <= ", " < "), (r" && ", " || "), (r" \|\| ", " && "),
         (r" \+ ", " - "), (r" - ", " + "), (r" \* ", " / "), (r"-c\b", "c"), (r"\btrue\b", "false"), (r"\bfalse\b", "true"), (r"Math\.abs\(", "("), (r"\breturn done\(", "done("), (r"\b0\b", "1"), (r"\b100\b", "10"), (r"continue;", ";")]


def candidates():
    out = []
    for name, weight in FILES.items():
        for no, line in enumerate((HERE.parent / "engine" / name).read_text(encoding="utf-8").splitlines()):
            code = line.split("//")[0]
            if not code.strip() or code.strip().startswith(("*", "/*", "const node", "if (typeof module", "else root")) or "require(" in code:
                continue
            for a, b in RULES:
                for m in re.finditer(a, code):
                    inside = code[:m.start()]
                    if inside.count('"') % 2 == 0 and inside.count("`") % 2 == 0 and inside.count("/") < 2:
                        out += [(name, no, m.start(), m.end(), b)] * weight
    return out


def described(job):
    name, no, start, end, new = job
    line = (HERE.parent / "engine" / name).read_text(encoding="utf-8").splitlines()[no]
    return f"{name}:{no + 1}: {(line[:start] + new + line[end:]).strip()[:170]}"


def survives(job):
    name, no, start, end, new = job
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "src"
        for d in ("engine", "generator"):
            shutil.copytree(HERE.parent / d, src / d, ignore=shutil.ignore_patterns("__pycache__"))
        (src / "tests").mkdir()
        for f in ("engine.test.js", "engine_bridge.js", "session.test.js", "integrity.test.js", "boundary.test.js", "robust.test.js", "details.test.js", "files.test.js", "make_books.py", "session_cli.js", "reference_import.py", "import_cases.py", "test_engine_differential.py"):
            shutil.copyfile(HERE / f, src / "tests" / f)
        shutil.copytree(HERE / "fixtures", src / "tests" / "fixtures")
        shutil.copyfile(HERE.parent / "product.py", src / "product.py")
        p = src / "engine" / name
        lines = p.read_text(encoding="utf-8").splitlines()
        lines[no] = lines[no][:start] + new + lines[no][end:]
        p.write_text("\n".join(lines) + "\n", encoding="utf-8")
        try:
            if subprocess.run(["node", "--test", "engine.test.js", "session.test.js", "integrity.test.js", "boundary.test.js", "robust.test.js", "details.test.js", "files.test.js"], cwd=src / "tests", capture_output=True, timeout=90).returncode:
                return None
            if subprocess.run(["python3", "-m", "pytest", "-x", "-p", "no:cacheprovider", "test_engine_differential.py"], cwd=src / "tests", capture_output=True, timeout=240).returncode:
                return None
        except subprocess.TimeoutExpired:
            return None                                              # an endless loop is noticed as well
        return described(job)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--count", type=int, default=150)
    ap.add_argument("--out")
    ap.add_argument("--seed", type=int, default=6, help="another number draws another sample")
    ap.add_argument("--again", help="result file: only the faults that went unnoticed there")
    a = ap.parse_args()
    jobs = random.Random(a.seed).sample(sorted(set(candidates())), a.count)
    if a.again:
        before = json.loads(Path(a.again).read_text(encoding="utf-8"))["survived"]
        jobs = [j for j in jobs if described(j) in before]
    with ThreadPoolExecutor(2) as pool:
        left = []
        for n, x in enumerate(pool.map(survives, jobs), 1):
            left += [x] if x else []
            print(f"{n}/{len(jobs)}, not noticed: {len(left)}", flush=True)
    result = {"seed": a.seed, "mutants": len(jobs), "killed": len(jobs) - len(left), "survived": sorted(left)}
    if a.out:
        Path(a.out).write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
