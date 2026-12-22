# Build-System

Voraussetzungen: Python 3.13, LibreOffice 24.2 (headless), ffmpeg, Schriftart Liberation Sans, Pakete aus `requirements.txt`.

Reihenfolge (Pfade relativ zu `12_COMPLETE_SOURCE_CODE/src`):
1. `python3 -I generator/release_build.py OUT_XLSX --industries`
2. `python3 -I generator/tests_run.py --out test_results.json` (mit `--load` zusätzlich Lasttests)
3. `BCP_XLSX=OUT_XLSX python3 -m pytest tests/test_release.py`
4. `assets/branding.py`, `assets/shots.py`, `assets/manuals.py`, `assets/videos.py`
5. `python3 -I assets/docs_gen.py IMG_DIR OUT_DIR facts.json OUT_XLSX`
6. `python3 -I assets/package.py V4_ROOT`

Support-Kontakt und Anbieterdaten stehen als Platzhalter in `assets/manuals.py` und `assets/docs_gen.py`; nach dem Eintragen Schritte 4 bis 6 wiederholen.
