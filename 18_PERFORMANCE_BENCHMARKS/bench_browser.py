"""Measures the way of a customer in a real browser: connect the workbook, load a bank file, create the new workbook.

Usage: python3 bench_browser.py [--sizes 10000,100000,...]      appends to results_v6.jsonl (kind "browser")
"""
import argparse
import datetime as dt
import json
import subprocess  # nosec B404 - fixed argument lists, no shell
import sys
import tempfile
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / "12_SOURCE_CODE" / "src"
sys.path[:0] = [str(HERE / "V4_V5_archiv"), str(SRC / "engine")]
import bench as old  # noqa: E402 - needs the path above
import build_assistant  # noqa: E402


def measure(pw, page_file, book, csv, target):
    browser = pw.chromium.launch()
    page = browser.new_context(accept_downloads=True).new_page()
    page.set_default_timeout(1_200_000)
    page.on("dialog", lambda d: d.accept())
    out = {"browser": "Chromium " + browser.version}
    try:
        page.goto(page_file.as_uri())
        page.set_input_files("#fileBook", str(book))
        page.wait_for_selector("#dropBook.set")
        t = time.time()
        page.set_input_files("#fileBank", str(csv))
        page.wait_for_selector("#rows tbody tr")
        page.wait_for_selector("#bar.hide", state="attached")
        out["import_s"] = round(time.time() - t, 2)
        page.select_option("#fTake", "2")                                   # settle all open decisions at once
        page.wait_for_timeout(1500)
        if not page.query_selector("#takeover:not([disabled])"):
            page.check("#rows thead input[type=checkbox]")
            more = page.query_selector("#bulk b + button")
            if more:
                more.click()
            page.click("#bulk button:text-is('auslassen')")
            page.wait_for_selector("#takeover:not([disabled])")
        t = time.time()
        with page.expect_download() as dl:
            page.click("#takeover")
        dl.value.save_as(target)
        out.update(takeover_s=round(time.time() - t, 2), file_bytes=target.stat().st_size)
    except Exception as x:  # noqa: BLE001 - a crashed tab is a result as well
        out["status"] = f"failed: {type(x).__name__} {str(x).splitlines()[0][:120]}"
    finally:
        browser.close()
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sizes", default="10000,100000,250000,500000,1000000")
    sizes = [int(x) for x in ap.parse_args().sizes.split(",")]
    env = old.environment()
    with tempfile.TemporaryDirectory(prefix="benchb_") as tmp, sync_playwright() as pw:
        tmp = Path(tmp)
        page_file, book = Path(build_assistant.build(str(tmp))[0]), tmp / "book.xlsx"
        subprocess.run([sys.executable, str(SRC / "generator" / "build.py"), "--tier", "pro", "--lang", "de", "--out", str(book)], check=True, capture_output=True)  # nosec B603
        for n in sizes:
            csv = tmp / f"{n}.csv"
            old.write_csv(old.bank_rows(n), csv)
            result = measure(pw, page_file, book, csv, tmp / "new.xlsx")
            line = {"version": "v6", "kind": "browser", "n": n, "rep": 0, "utc": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"), "env": env, **result}
            with (HERE / "results_v6.jsonl").open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(line) + "\n")
            print(n, result, flush=True)
            csv.unlink()


if __name__ == "__main__":
    main()
