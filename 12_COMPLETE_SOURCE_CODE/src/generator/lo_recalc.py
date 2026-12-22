"""Force a real LibreOffice recalculation of an .xlsx (hard recalc on load) and write the result into outdir."""
import os
import subprocess
import tempfile

XCU = """<?xml version="1.0" encoding="UTF-8"?>
<oor:items xmlns:oor="http://openoffice.org/2001/registry" xmlns:xs="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
<item oor:path="/org.openoffice.Office.Calc/Formula/Load"><prop oor:name="OOXMLRecalcMode" oor:op="fuse"><value>0</value></prop></item>
<item oor:path="/org.openoffice.Office.Calc/Formula/Load"><prop oor:name="ODFRecalcMode" oor:op="fuse"><value>0</value></prop></item>
</oor:items>
"""


def recalc(src, outdir, timeout=600):
    """Convert src to xlsx in outdir with LibreOffice, forcing a full recalculation. Returns output path."""
    os.makedirs(outdir, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="lo_profile_") as prof:
        user = os.path.join(prof, "user")
        os.makedirs(user)
        with open(os.path.join(user, "registrymodifications.xcu"), "w", encoding="utf-8") as fh:
            fh.write(XCU)
        cmd = ["soffice", f"-env:UserInstallation=file://{prof}", "--headless", "--convert-to",
               "xlsx:Calc MS Excel 2007 XML", "--outdir", outdir, src]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        if res.returncode != 0:
            raise RuntimeError(f"LibreOffice failed for {src}: {res.stderr[:500]}")
    return os.path.join(outdir, os.path.basename(src))
