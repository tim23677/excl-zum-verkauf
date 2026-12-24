# Freigabestand

**RELEASE CANDIDATE 6.1.0 – nicht zum Verkauf freigegeben.** Stand 23.12.2026.

| Bedingung | Stand | Nachweis |
|---|---|---|
| Vollständiger Build mit Regressionssuite, drei Browsern und allen Scannern | erfüllt | `10_QUALITY_ASSURANCE/v6/build_summary.json` |
| Keine offenen kritischen oder schweren Funde bekannt | erfüllt | `INDEPENDENT_AUDIT_REPORT.md` |
| Jedes Paket entpackt und mit Prüfsummen verglichen | erfüllt, Teil des Builds | `22_RELEASE_MANIFEST/RELEASE_MANIFEST.json` |
| Excel öffnet und berechnet alle Editionen | erfüllt für die Excel-Engine von Microsoft 365 | `17_EXCEL_COMPATIBILITY_TESTS/MICROSOFT_EXCEL_TEST_REPORT.md` |
| Test in Excel für Windows oder Mac | **offen** | – |
| Anbieterdaten | **offen** | `seller_config.json` |
| Rechtstexte geprüft | **offen** | `09_LEGAL_DRAFTS` |
| Markenrecherche, Preise | **offen** | – |
| Test mit echten Bankdateien und echten Nutzern | **offen**, empfohlen | – |
| Mutationstest mindestens 95 % | **nicht erreicht** (80 %) | `TEST_COVERAGE_REPORT.md` |
| Mappen 25 % kleiner | **nicht erreicht** (4 %) | `PERFORMANCE_BEFORE_AFTER.md` |

Die letzten beiden Punkte sind Qualitätsziele und verhindern den Verkauf nicht. Die offenen Punkte darüber schon, mit Ausnahme der Empfehlung.

## Wenn die Anbieterdaten eingetragen sind

```
python3 13_BUILD_SYSTEM/build.py
```

Der Build braucht etwa 40 Minuten, setzt die Daten in Handbücher und Texte ein und verweigert Pakete bei jeder fehlgeschlagenen Prüfung. Danach die [offenen Aufgaben](REMAINING_EXTERNAL_REQUIREMENTS.md) abhaken.
