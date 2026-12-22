# Build

```
pip install --require-hashes -r 13_BUILD_SYSTEM/requirements.lock
playwright install chromium
python3 13_BUILD_SYSTEM/build.py
```

Nötig sind außerdem Python 3.13, Node 22, LibreOffice 24.2, ffmpeg, poppler-utils und die Schriften Liberation und Carlito. Semgrep, Gitleaks und OSV-Scanner werden genutzt, wenn sie im Pfad liegen; sonst steht im Bericht „not available“.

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

**Einzelne Schritte:** `--only docs`, `--from images`, `--until verify`, `--skip-regression` (spart etwa 25 Minuten).

**Schutz vor veralteten Dateien:** Jeder Schritt merkt sich den Fingerabdruck der Quellen, des Build-Skripts, der Paketversionen und der zitierten Messwerte. Gepackt wird nur, wenn auch Tests und Sicherheitsprüfung mit diesem Stand bestanden sind. Passt er beim Packen nicht mehr, bricht der Build ab und nennt die Schritte.

**Reproduzierbarkeit:** Gleiche Quellen ergeben gleiche Dateien, wenn Werkzeuge und Tag gleich sind. Die leeren Mappen speichern zwischengerechnete Werte mit dem heutigen Datum, weil dort kein Stichtag eingetragen ist.

**Anbieterdaten:** `12_SOURCE_CODE/src/seller_config.json` ausfüllen, dann neu bauen.

**Mutationstest:** `python3 12_SOURCE_CODE/src/tests/mutation_engine.py --count 160 --out ergebnis.json` baut kleine Fehler in eine Kopie ein und zählt, wie viele die schnellen Tests bemerken (etwa 45 Minuten, nicht Teil des Builds). Letztes Ergebnis: `10_QUALITY_ASSURANCE/mutation_engine_v6.json`.

**Fehler suchen:** Die vollständige Ausgabe jedes Schritts liegt in `build/qa/`.

**Release bauen:** Quellen committen, vollständig bauen, Ergebnis committen. `22_RELEASE_MANIFEST/RELEASE_MANIFEST.json` nennt den Quellstand und jede ausgelieferte Datei. Auf GitHub startet der Workflow „Release build“ denselben Ablauf von Hand; er veröffentlicht nichts.
