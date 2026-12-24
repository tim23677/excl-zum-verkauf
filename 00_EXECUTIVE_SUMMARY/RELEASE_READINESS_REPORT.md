# Freigabestand

**RELEASE CANDIDATE 6.2.0 – nicht zum Verkauf freigegeben.** Stand 23.12.2026.

| Bedingung | Stand | Nachweis |
|---|---|---|
| Vollständiger Build mit Regressionssuite und allen Scannern | erfüllt | `10_QUALITY_ASSURANCE/v6/build_summary.json` |
| Browserprüfung in Chromium, Firefox und WebKit | erfüllt | `TEST_COVERAGE_REPORT.md` |
| Keine offenen kritischen oder schweren Funde bekannt | erfüllt | `INDEPENDENT_AUDIT_REPORT.md` |
| Jedes Paket entpackt und mit Prüfsummen verglichen | erfüllt, Teil des Builds | `22_RELEASE_MANIFEST/RELEASE_MANIFEST.json` |
| Excel öffnet und berechnet alle Editionen | erfüllt für die Excel-Engine von Microsoft 365 | `17_EXCEL_COMPATIBILITY_TESTS/MICROSOFT_EXCEL_TEST_REPORT.md` |
| Test in Excel für Windows oder Mac | **offen** | – |
| Anbieterdaten | **offen** | `seller_config.json` |
| Rechtstexte geprüft | **offen** | `09_LEGAL_DRAFTS` |
| Markenrecherche, Preise | **offen** | – |
| Test mit echten Bankdateien und echten Nutzern | **offen**, empfohlen | – |

## Qualitätsziele

| Ziel | Ergebnis |
|---|---|
| 100 % der Tests bestanden | erreicht |
| Zeilenabdeckung ≥ 98 % | 99,6 % |
| Zweigabdeckung ≥ 95 % | 95,4 % |
| Mutationstest ≥ 95 % | **nicht erreicht**: 75 %, nach gezielten neuen Tests 86 % |

## Wenn die Anbieterdaten eingetragen sind

```
python3 13_BUILD_SYSTEM/build.py
```

Der Build braucht etwa 45 Minuten, setzt die Daten in Handbücher und Texte ein und verweigert Pakete bei jeder fehlgeschlagenen Prüfung. Danach die [offenen Aufgaben](REMAINING_EXTERNAL_REQUIREMENTS.md) abhaken.
