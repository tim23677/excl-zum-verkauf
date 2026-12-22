"""Static release checks on the built workbooks and the source code (pytest).

Run: BCP_XLSX=/path/to/out_xlsx python3 -m pytest -q test_release.py
These checks are NOT an Excel test and NOT a virus scan.
"""
import glob
import os
import re
import zipfile
from xml.parsers import expat

import openpyxl
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
XLSX = os.environ.get("BCP_XLSX", os.path.join(HERE, "..", "..", "out_xlsx"))
SRC = os.path.join(HERE, "..")
FILES = sorted(glob.glob(os.path.join(XLSX, "*.xlsx")))
IDS = [os.path.basename(f) for f in FILES]
SHEETS = {"lite": 8, "basic": 13, "pro": 31, "ultimate": 47}
SECRET = re.compile(r"(AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{36}|sk_live_[A-Za-z0-9]{10,}|-----BEGIN [A-Z ]*PRIVATE KEY-----|xox[abp]-[A-Za-z0-9-]{10,})")


def test_expected_number_of_workbooks():
    assert len(FILES) == 46


@pytest.mark.parametrize("path", FILES, ids=IDS)
def test_zip_is_sound_and_paths_are_safe(path):
    with zipfile.ZipFile(path) as z:
        assert z.testzip() is None
        for n in z.namelist():
            assert not n.startswith(("/", "\\")) and ".." not in n.split("/"), n


@pytest.mark.parametrize("path", FILES, ids=IDS)
def test_no_macros_external_links_or_connections(path):
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        bad = [n for n in names if re.search(r"vbaProject|externalLink|connections\.xml|activeX|embeddings|queryTable", n, re.IGNORECASE)]
        assert not bad, bad
        for n in names:
            if n.endswith(".rels"):
                assert b'TargetMode="External"' not in z.read(n), n


@pytest.mark.parametrize("path", FILES, ids=IDS)
def test_every_xml_part_is_well_formed(path):
    with zipfile.ZipFile(path) as z:
        for n in z.namelist():
            if n.endswith((".xml", ".rels", ".vml")):
                parser = expat.ParserCreate()
                data = z.read(n)
                assert b"<!DOCTYPE" not in data and b"<!ENTITY" not in data, n
                parser.Parse(data, True)


@pytest.mark.parametrize("path", FILES, ids=IDS)
def test_no_cached_formula_errors_and_no_secrets(path):
    wb = openpyxl.load_workbook(path, data_only=True)
    errors, secrets = [], []
    for ws in wb:
        for row in ws.iter_rows():
            for c in row:
                v = c.value
                if isinstance(v, str):
                    if v.startswith(("#REF!", "#VALUE!", "#NAME?", "#DIV/0!", "#N/A", "#NUM!", "#NULL!", "Err:")):
                        errors.append((ws.title, c.coordinate, v))
                    if SECRET.search(v):
                        secrets.append((ws.title, c.coordinate))
    assert not errors, errors[:5]
    assert not secrets, secrets[:5]


@pytest.mark.parametrize("path", FILES, ids=IDS)
def test_sheet_count_matches_edition(path):
    tier = os.path.basename(path).split("_")[1]
    wb = openpyxl.load_workbook(path, read_only=True)
    assert len(wb.sheetnames) == SHEETS[tier]


@pytest.mark.parametrize("path", FILES, ids=IDS)
def test_email_addresses_only_use_example_domains(path):
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    found = set()
    for ws in wb:
        for row in ws.iter_rows(values_only=True):
            for v in row:
                if isinstance(v, str):
                    found.update(re.findall(r"[\w.+-]+@([\w-]+(?:\.[\w-]+)+)", v))
    assert all(d.endswith(("example.com", "example.org", ".example", ".test", ".invalid")) for d in found), found


def test_source_contains_no_secrets():
    hits = []
    for root, _dirs, files in os.walk(SRC):
        for f in files:
            if f.endswith((".py", ".json", ".md")) and f != os.path.basename(__file__):
                with open(os.path.join(root, f), encoding="utf-8", errors="ignore") as fh:
                    if SECRET.search(fh.read()):
                        hits.append(f)
    assert not hits, hits
