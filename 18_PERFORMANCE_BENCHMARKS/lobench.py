"""Benchmark one workbook in a fresh headless LibreOffice: load, full recalc, incremental recalc, save, peak RSS, CPU.
Usage: python3 lobench.py FILE.xlsx SHEET CELL   (SHEET/CELL = input cell changed for the incremental step). Prints JSON.
The workbook is copied into the private temp profile first, so a killed run cannot leave a lock file next to it.
peak_rss_mb is the summed RSS of all LibreOffice processes (shared pages counted once per process)."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import uuid

import psutil
import uno
from com.sun.star.beans import PropertyValue

XCU = """<?xml version="1.0" encoding="UTF-8"?>
<oor:items xmlns:oor="http://openoffice.org/2001/registry" xmlns:xs="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
<item oor:path="/org.openoffice.Office.Calc/Formula/Load"><prop oor:name="OOXMLRecalcMode" oor:op="fuse"><value>1</value></prop></item>
</oor:items>
"""


def pv(n, v):
    p = PropertyValue()
    p.Name, p.Value = n, v
    return p


def run(path, sheet, cell):
    prof = tempfile.mkdtemp(prefix="lob_")
    os.makedirs(os.path.join(prof, "user"))
    with open(os.path.join(prof, "user", "registrymodifications.xcu"), "w") as fh:
        fh.write(XCU)
    local_copy = os.path.join(prof, os.path.basename(path))
    shutil.copyfile(path, local_copy)
    pipe = "b" + uuid.uuid4().hex[:8]
    proc = subprocess.Popen(["soffice", f"-env:UserInstallation=file://{prof}", "--headless", "--norestore",
                             f"--accept=pipe,name={pipe};urp;"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    peak, cpu, stop = [0], [0.0], threading.Event()

    def sample():
        root = psutil.Process(proc.pid)
        while not stop.is_set():
            try:
                ps = [root] + root.children(recursive=True)
                peak[0] = max(peak[0], sum(p.memory_info().rss for p in ps))
                cpu[0] = max(cpu[0], sum(sum(p.cpu_times()[:2]) for p in ps))
            except psutil.Error:
                pass
            time.sleep(0.05)

    th = threading.Thread(target=sample, daemon=True)
    th.start()
    res = {"file": os.path.basename(path), "file_bytes": os.path.getsize(path)}
    try:
        local = uno.getComponentContext()
        resolver = local.ServiceManager.createInstanceWithContext("com.sun.star.bridge.UnoUrlResolver", local)
        for _ in range(600):
            try:
                ctx = resolver.resolve(f"uno:pipe,name={pipe};urp;StarOffice.ComponentContext")
                break
            except Exception:
                time.sleep(0.1)
        desk = ctx.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop", ctx)
        t = time.perf_counter()
        doc = desk.loadComponentFromURL(uno.systemPathToFileUrl(local_copy), "_blank", 0, (pv("Hidden", True),))
        res["load_s"] = time.perf_counter() - t
        t = time.perf_counter()
        doc.calculateAll()
        res["full_recalc_s"] = time.perf_counter() - t
        c = doc.Sheets.getByName(sheet).getCellRangeByName(cell)
        old = c.getValue()
        times = []
        for i in range(3):
            t = time.perf_counter()
            c.setValue(old + i + 1)
            doc.calculate()
            times.append(time.perf_counter() - t)
        res["incremental_s"] = sorted(times)[1]
        c.setValue(old)
        out = os.path.join(prof, "saved.xlsx")
        t = time.perf_counter()
        doc.storeToURL(uno.systemPathToFileUrl(out), (pv("FilterName", "Calc MS Excel 2007 XML"),))
        res["save_s"] = time.perf_counter() - t
        doc.close(True)
        res["status"] = "ok"
    except Exception as e:
        res["status"] = f"error: {type(e).__name__}: {e}"[:200]
    finally:
        stop.set()
        th.join()
        try:
            for p in psutil.Process(proc.pid).children(recursive=True):
                p.kill()
            proc.kill()
        except psutil.Error:
            pass
        proc.wait()
        shutil.rmtree(prof, ignore_errors=True)
    res["peak_rss_mb"] = round(peak[0] / 1e6)
    res["cpu_s"] = round(cpu[0], 2)
    return res


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:4])))
