# Build

```
pip install --require-hashes -r 13_BUILD_SYSTEM/requirements.lock
playwright install chromium firefox webkit
python3 13_BUILD_SYSTEM/build.py
```

Nötig sind außerdem Python 3.13, Node 22, LibreOffice 24.2, ffmpeg, poppler-utils und die Schriften Liberation und Carlito. Semgrep, Gitleaks und OSV-Scanner müssen für Pakete im Pfad liegen. `BCP_BROWSERS=chromium,firefox,webkit` testet alle drei Browser.

| Nr. | Schritt | Ergebnis |
|---|---|---|
| 1 | prerequisites | Programme und Versionen vorhanden |
| 2 | dependencies | Pakete entsprechen `requirements.txt`, Stückliste |
| 3 | workbooks | 46 Arbeitsmappen |
| 4 | assistant | Offline-Seiten |
| 5 | verify | jede Formel neu berechnet und verglichen |
| 6 | tests | Node, pytest, Browser, Regressionssuite |
| 7 | security | Ruff, mypy, Bandit, pip-audit, Semgrep, Gitleaks, OSV-Scanner |
| 8 | images | Produktbilder und Marke |
| 9 | docs | Handbücher und Texte |
| 10 | videos | Videos, Untertitel, Skripte |
| 11 | packages | Kunden-ZIPs, Payhip-Ordner, Master-ZIP; jedes ZIP wird entpackt und geprüft |
| 12 | publish | Ergebnisse in die nummerierten Ordner, Release-Manifest |
| 13 | validate | Konsistenz der veröffentlichten Dateien |
| 14 | checksums | `SHA256SUMS.txt` |

Die Bilder entstehen vor den Dokumenten, weil die Handbücher sie enthalten.

**Einzelne Schritte:** `--only docs`, `--from images`, `--until verify`, `--skip-regression` (spart etwa 25 Minuten, erlaubt aber keine Pakete).

**Schutz vor veralteten Dateien:** Jeder Schritt merkt sich den Fingerabdruck aller maßgeblichen Dateien (Quellen, Tests, Build-Skript, Paketversionen, Messwerte und Messskripte, Entwicklungswerkzeuge, Workflows, Hooks, Importregeln) und macht alle späteren Schritte ungültig. Gepackt wird nur, wenn alle Schritte einschließlich Regressionssuite und aller Scanner mit diesem Stand bestanden sind. Passt er beim Packen nicht mehr, bricht der Build ab und nennt die Schritte.

**Reproduzierbarkeit:** Gleiche Quellen und Werkzeuge ergeben gleiche Dateien, unabhängig vom Tag: Die leeren Mappen speichern zwischengerechnete Werte zum Releasetag aus `config.py`.

**Anbieterdaten:** `12_SOURCE_CODE/src/seller_config.json` ausfüllen, dann neu bauen.

**Mutationstest:** `python3 12_SOURCE_CODE/src/tests/mutation_engine.py --count 160 --out ergebnis.json` baut kleine Fehler in eine Kopie ein und zählt, wie viele die schnellen Tests bemerken (etwa 45 Minuten, nicht Teil des Builds). Letztes Ergebnis: `10_QUALITY_ASSURANCE/mutation_engine_v62.json`.

**Fehler suchen:** Die vollständige Ausgabe jedes Schritts liegt in `build/qa/`.

**Release bauen:** Quellen committen, vollständig bauen, Ergebnis committen. `22_RELEASE_MANIFEST/RELEASE_MANIFEST.json` nennt den Quellstand und jede ausgelieferte Datei. Auf GitHub startet der Workflow „Release build“ denselben Ablauf von Hand; er veröffentlicht nichts.
