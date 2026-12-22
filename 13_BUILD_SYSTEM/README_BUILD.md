# Build-System (V6)

Voraussetzungen: Python 3.13, Node 22, LibreOffice 24.2 (headless), ffmpeg, pdftoppm, Chromium, Firefox und WebKit für Playwright (`python -m playwright install --with-deps chromium firefox webkit`), Schriftart Liberation Sans, Pakete aus `requirements.txt`.

```
python3 13_BUILD_SYSTEM/build.py
```

Schritte: deps, workbooks, verify, tests, security, assets, docs, package, publish. Ein fehlgeschlagener Schritt bricht ab.
Optionen: `--skip-regression` (ohne die langen Rechentests, etwa 20 Minuten), `--skip-media` (Bilder und Videos wiederverwenden), `--from SCHRITT`, `--only SCHRITT`.
Zwischenergebnisse liegen in `./build` (nicht in Git).

Support-Kontakt und Anbieterdaten stehen als Platzhalter in `12_SOURCE_CODE/src/assets/manuals.py` und `docs_gen.py`; nach dem Eintragen `--from assets` ausführen.
