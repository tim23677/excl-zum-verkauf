# Neue und geänderte Dateien V5 → V6

Grundlage: Commit `f8505c9` (V5). Ordner, die der Build vollständig erzeugt, sind nur gezählt; jede Datei steht mit Prüfsumme in `SHA256SUMS.txt`.

## .github

2 neu

- neu: `.github/workflows/ci.yml`
- neu: `.github/workflows/release.yml`

## 00_EXECUTIVE_SUMMARY

2 geändert, 1 neu

- neu: `00_EXECUTIVE_SUMMARY/CHANGED_FILES_V5_V6.md`
- geändert: `00_EXECUTIVE_SUMMARY/FINAL_REPORT.md`
- geändert: `00_EXECUTIVE_SUMMARY/README_START_HERE.md`

## 01_PAYHIP_CUSTOMER_PACKAGES

4 neu, 4 verschoben

## 02_PAYHIP_UPLOAD_READY

111 geändert, 32 neu, 9 entfernt

## 03_PRODUCT_IMAGES

107 geändert, 4 neu

## 04_PRODUCT_VIDEOS

2 geändert, 34 neu, 17 entfernt, 6 verschoben

## 05_BRANDING

1 geändert

## 06_PRODUCT_DESCRIPTIONS

8 geändert

## 07_MARKETING_AND_SEO

28 geändert, 1 entfernt

## 08_CUSTOMER_SUPPORT

5 geändert, 3 entfernt, 3 neu

## 09_LEGAL_DRAFTS

10 geändert

## 10_QUALITY_ASSURANCE

23 neu

## 12_SOURCE_CODE

5 entfernt, 39 geändert, 35 neu

- entfernt: `12_SOURCE_CODE/docs_src/sheets.json`
- geändert: `12_SOURCE_CODE/src/assets/branding.py`
- geändert: `12_SOURCE_CODE/src/assets/docs_gen.py`
- geändert: `12_SOURCE_CODE/src/assets/extras_gen.py`
- neu: `12_SOURCE_CODE/src/assets/manual_text.py`
- geändert: `12_SOURCE_CODE/src/assets/manuals.py`
- geändert: `12_SOURCE_CODE/src/assets/package.py`
- geändert: `12_SOURCE_CODE/src/assets/shots.py`
- geändert: `12_SOURCE_CODE/src/assets/videos.py`
- geändert: `12_SOURCE_CODE/src/engine/app.html`
- geändert: `12_SOURCE_CODE/src/engine/build_assistant.py`
- geändert: `12_SOURCE_CODE/src/engine/engine.js`
- geändert: `12_SOURCE_CODE/src/engine/export.js`
- neu: `12_SOURCE_CODE/src/engine/formats.js`
- neu: `12_SOURCE_CODE/src/engine/i18n.js`
- neu: `12_SOURCE_CODE/src/engine/match.js`
- neu: `12_SOURCE_CODE/src/engine/migrate.js`
- neu: `12_SOURCE_CODE/src/engine/parse.js`
- entfernt: `12_SOURCE_CODE/src/engine/reference_import.py`
- neu: `12_SOURCE_CODE/src/engine/session.js`
- neu: `12_SOURCE_CODE/src/engine/style.css`
- neu: `12_SOURCE_CODE/src/engine/ui.js`
- neu: `12_SOURCE_CODE/src/engine/worker.js`
- neu: `12_SOURCE_CODE/src/engine/xlsx.js`
- neu: `12_SOURCE_CODE/src/features.json`
- geändert: `12_SOURCE_CODE/src/generator/build.py`
- entfernt: `12_SOURCE_CODE/src/generator/build_all.py`
- geändert: `12_SOURCE_CODE/src/generator/config.py`
- geändert: `12_SOURCE_CODE/src/generator/core.py`
- geändert: `12_SOURCE_CODE/src/generator/demo.py`
- geändert: `12_SOURCE_CODE/src/generator/demo_pro.py`
- geändert: `12_SOURCE_CODE/src/generator/demo_ult.py`
- geändert: `12_SOURCE_CODE/src/generator/demo_v4.py`
- geändert: `12_SOURCE_CODE/src/generator/fw.py`
- geändert: `12_SOURCE_CODE/src/generator/industries.py`
- geändert: `12_SOURCE_CODE/src/generator/pro.py`
- entfernt: `12_SOURCE_CODE/src/generator/recalc_check.py`
- geändert: `12_SOURCE_CODE/src/generator/reference.py`
- geändert: `12_SOURCE_CODE/src/generator/reference_v4.py`
- geändert: `12_SOURCE_CODE/src/generator/reference_v5.py`
- neu: `12_SOURCE_CODE/src/generator/reference_v6.py`
- geändert: `12_SOURCE_CODE/src/generator/release_build.py`
- neu: `12_SOURCE_CODE/src/generator/schema.py`
- geändert: `12_SOURCE_CODE/src/generator/tests_run.py`
- geändert: `12_SOURCE_CODE/src/generator/tests_v4.py`
- geändert: `12_SOURCE_CODE/src/generator/ultimate.py`
- geändert: `12_SOURCE_CODE/src/generator/v4.py`
- geändert: `12_SOURCE_CODE/src/generator/v4_dash.py`
- geändert: `12_SOURCE_CODE/src/generator/v4_pro.py`
- geändert: `12_SOURCE_CODE/src/generator/v4_ult.py`
- geändert: `12_SOURCE_CODE/src/generator/v5.py`
- neu: `12_SOURCE_CODE/src/generator/v6.py`
- geändert: `12_SOURCE_CODE/src/generator/verify_release.py`
- neu: `12_SOURCE_CODE/src/product.py`
- neu: `12_SOURCE_CODE/src/seller_config.json`
- neu: `12_SOURCE_CODE/src/tests/engine.test.js`
- geändert: `12_SOURCE_CODE/src/tests/engine_bridge.js`
- neu: `12_SOURCE_CODE/src/tests/fixtures/v5/bcp_basic_de_demo.xlsx`
- neu: `12_SOURCE_CODE/src/tests/fixtures/v5/bcp_basic_en_demo.xlsx`
- neu: `12_SOURCE_CODE/src/tests/fixtures/v5/bcp_lite_de_demo.xlsx`
- neu: `12_SOURCE_CODE/src/tests/fixtures/v5/bcp_lite_en_demo.xlsx`
- neu: `12_SOURCE_CODE/src/tests/fixtures/v5/bcp_pro_de_demo.xlsx`
- neu: `12_SOURCE_CODE/src/tests/fixtures/v5/bcp_pro_en_demo.xlsx`
- neu: `12_SOURCE_CODE/src/tests/fixtures/v5/bcp_ultimate_de_demo.xlsx`
- neu: `12_SOURCE_CODE/src/tests/fixtures/v5/bcp_ultimate_en_demo.xlsx`
- neu: `12_SOURCE_CODE/src/tests/import_cases.py`
- neu: `12_SOURCE_CODE/src/tests/make_books.py`
- neu: `12_SOURCE_CODE/src/tests/mutation_engine.py`
- neu: `12_SOURCE_CODE/src/tests/reference_import.py`
- neu: `12_SOURCE_CODE/src/tests/session.test.js`
- neu: `12_SOURCE_CODE/src/tests/session_cli.js`
- geändert: `12_SOURCE_CODE/src/tests/test_assistant_browser.py`
- neu: `12_SOURCE_CODE/src/tests/test_consistency.py`
- geändert: `12_SOURCE_CODE/src/tests/test_engine_differential.py`
- geändert: `12_SOURCE_CODE/src/tests/test_reference_import.py`
- geändert: `12_SOURCE_CODE/src/tests/test_release.py`
- neu: `12_SOURCE_CODE/src/tests/test_takeover.py`
- entfernt: `12_SOURCE_CODE/src/tests/test_v5_workbook.py`
- neu: `12_SOURCE_CODE/src/tests/test_v6_workbook.py`

## 13_BUILD_SYSTEM

3 geändert, 1 neu

- geändert: `13_BUILD_SYSTEM/README_BUILD.md`
- geändert: `13_BUILD_SYSTEM/build.py`
- neu: `13_BUILD_SYSTEM/requirements.lock`
- geändert: `13_BUILD_SYSTEM/requirements.txt`

## 14_CHANGELOG

1 geändert

- geändert: `14_CHANGELOG/CHANGELOG.md`

## 15_RELEASE_CHECKLIST

1 geändert

- geändert: `15_RELEASE_CHECKLIST/RELEASE_CHECKLIST.md`

## 16_OPEN_ITEMS

1 geändert

- geändert: `16_OPEN_ITEMS/OPEN_ITEMS.md`

## 17_EXCEL_COMPATIBILITY_TESTS

2 geändert

## 18_PERFORMANCE_BENCHMARKS

2 geändert, 5 neu, 6 verschoben

- geändert: `18_PERFORMANCE_BENCHMARKS/PERFORMANCE_REPORT.md`
- neu: `18_PERFORMANCE_BENCHMARKS/V4_V5_archiv/PERFORMANCE_REPORT_V5.md`
- verschoben: `18_PERFORMANCE_BENCHMARKS/V4_V5_archiv/bench.py` (vorher `18_PERFORMANCE_BENCHMARKS/bench.py`)
- verschoben: `18_PERFORMANCE_BENCHMARKS/V4_V5_archiv/bench_engine.js` (vorher `18_PERFORMANCE_BENCHMARKS/bench_engine.js`)
- verschoben: `18_PERFORMANCE_BENCHMARKS/V4_V5_archiv/report.py` (vorher `18_PERFORMANCE_BENCHMARKS/report.py`)
- verschoben: `18_PERFORMANCE_BENCHMARKS/V4_V5_archiv/results.jsonl` (vorher `18_PERFORMANCE_BENCHMARKS/results.jsonl`)
- verschoben: `18_PERFORMANCE_BENCHMARKS/V4_V5_archiv/summary.json` (vorher `18_PERFORMANCE_BENCHMARKS/summary.json`)
- verschoben: `18_PERFORMANCE_BENCHMARKS/V4_V5_archiv/v4_vs_v5.png` (vorher `18_PERFORMANCE_BENCHMARKS/v4_vs_v5.png`)
- neu: `18_PERFORMANCE_BENCHMARKS/bench_browser.py`
- neu: `18_PERFORMANCE_BENCHMARKS/bench_engine_v6.js`
- neu: `18_PERFORMANCE_BENCHMARKS/bench_v6.py`
- geändert: `18_PERFORMANCE_BENCHMARKS/lobench.py`
- neu: `18_PERFORMANCE_BENCHMARKS/results_v6.jsonl`

## 19_SECURITY_AUDIT

2 geändert

- geändert: `19_SECURITY_AUDIT/SECURITY_REPORT.md`
- geändert: `19_SECURITY_AUDIT/sbom.cdx.json`

## 20_ARCHITECTURE_DOCUMENTATION

2 geändert, 1 verschoben

- geändert: `20_ARCHITECTURE_DOCUMENTATION/ARCHITECTURE.md`
- geändert: `20_ARCHITECTURE_DOCUMENTATION/IMPORT_ENGINE_SPEC.md`
- verschoben: `20_ARCHITECTURE_DOCUMENTATION/WORKBOOK_NOTES.md` (vorher `12_SOURCE_CODE/src/generator/ARCHITECTURE_NOTES.md`)

## 21_USER_TESTING

1 geändert

- geändert: `21_USER_TESTING/TESTPLAN.md`

## 22_RELEASE_MANIFEST

1 entfernt, 2 verschoben, 2 geändert

## 23_HIGH_PERFORMANCE_EDITION

1 geändert

- geändert: `23_HIGH_PERFORMANCE_EDITION/ENTSCHEIDUNG.md`

## (Hauptordner)

1 geändert, 1 neu

- geändert: `README.md`
- neu: `pyproject.toml`
