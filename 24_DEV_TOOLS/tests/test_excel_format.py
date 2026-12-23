"""Does the format check notice a broken workbook? A checker that never complains would prove nothing."""
import json
import re
import subprocess  # nosec B404 - fixed argument lists, no shell
import zipfile

import pytest
import xlsxwriter
from conftest import TOOLS

DLL = TOOLS / "excel_format" / "bin" / "Release" / "net10.0" / "excel_format.dll"
pytestmark = pytest.mark.skipif(not DLL.exists(), reason="excel_format is not built, run setup.sh")


def check(path):
    res = subprocess.run(["dotnet", str(DLL), str(path)], capture_output=True, text=True)  # noqa: S603
    return res.returncode, json.loads(res.stdout)


@pytest.fixture
def good(tmp_path):
    with xlsxwriter.Workbook(tmp_path / "good.xlsx") as wb:              # the library that also writes the product workbooks
        wb.add_worksheet().write("A1", 1)
    return tmp_path / "good.xlsx"


def test_a_valid_workbook_passes(good):
    assert check(good) == (0, {"file": "good.xlsx", "findings": 0, "first": []})


@pytest.mark.parametrize("old,new", [(rb'<c r="A1"', rb'<c r="A1" t="nonsense"'), (rb"</sheetData>", rb"</sheetData><madeUp/>"), (rb"</worksheet>", rb"")])
def test_faults_are_found(good, tmp_path, old, new):
    bad = tmp_path / "bad.xlsx"
    with zipfile.ZipFile(good) as a, zipfile.ZipFile(bad, "w") as b:
        for n in a.namelist():
            data = a.read(n)
            if n == "xl/worksheets/sheet1.xml":
                changed = re.sub(old + (rb'(?: t="\w+")?' if old.startswith(b"<c") else b""), new, data, count=1)
                assert changed != data
                data = changed
            b.writestr(n, data)
    code, res = check(bad)
    assert code == 1 and res["findings"] > 0
