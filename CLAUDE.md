# Business Control Pro: Hinweise für Claude

Excel-Mappen (Generator in Python) und ein Offline-Assistent (JavaScript). Überblick: `README.md`, `20_ARCHITECTURE_DOCUMENTATION/ARCHITECTURE.md`, offene Punkte: `16_OPEN_ITEMS/OPEN_ITEMS.md`.

## Zu Beginn

In Cloud-Sitzungen installiert `.claude/hooks/session-start.sh` alle Werkzeuge von selbst. Fehlen sie (lokal, oder wenn das Repo erst später hinzukam), `24_DEV_TOOLS/setup.sh` ausführen. Danach zeigt `python3 24_DEV_TOOLS/run.py`, ob alles in Ordnung ist. Einzelheiten: `24_DEV_TOOLS/README.md`.

## Nach einer Änderung

| Geändert | Ausführen |
|---|---|
| `12_SOURCE_CODE/src/engine` | `run.py bank property access browsers`, bei Logik auch `run.py mutation --files engine/<datei>.js` |
| `12_SOURCE_CODE/src/generator` | Mappen bauen (`13_BUILD_SYSTEM/build.py --only workbooks`), dann `run.py format browsers` |
| `.github` | `run.py workflows` |

## Regeln

- Quellen außerhalb von `tests/`, `build.py` und `13_BUILD_SYSTEM/requirements.txt` bestimmen den Fingerabdruck des Releases. Wer sie ändert, muss `python3 13_BUILD_SYSTEM/build.py` vollständig ausführen, sonst schlägt `test_packages_were_made_from_the_current_sources` fehl.
- Die Ordner 01 bis 09, 11 und 22 erzeugt der Build. Nicht von Hand ändern.
- Zum Schluss `python3 13_BUILD_SYSTEM/build.py --only checksums`.
- `run.py format` ist kein Excel-Test. Nie behaupten, das Produkt sei in Excel getestet, solange `17_EXCEL_COMPATIBILITY_TESTS` das nicht belegt.
- Keine echten Kontoauszüge und keine Zugangsdaten einchecken.
