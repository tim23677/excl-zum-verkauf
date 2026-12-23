# Entwicklungswerkzeuge

Zusätzliche Prüfungen für die Weiterentwicklung. Nichts aus diesem Ordner gelangt in die Kundenpakete, und der Release-Build braucht ihn nicht.

```
24_DEV_TOOLS/setup.sh                       einmal installieren (Python 3.13, Node 22, curl)
python3 24_DEV_TOOLS/run.py                 alle Prüfungen außer dem Mutationstest
python3 24_DEV_TOOLS/run.py format bank     nur einzelne
python3 24_DEV_TOOLS/run.py mutation --files engine/match.js
```

| Name | Werkzeug | Was es prüft | Was es nicht beweist |
|---|---|---|---|
| `format` | [Open XML SDK](https://github.com/dotnet/Open-XML-SDK) (Microsoft) | Mappen entsprechen dem Dateiformat von Microsoft 365 | dass Excel sie öffnet, richtig rechnet und darstellt |
| `bank` | [mt940](https://github.com/wolph/mt940), [Beispieldateien](samples/SOURCE.md) | Beträge, Daten und Salden gegen einen fremden Leser und fremde Dateien | Eigenheiten einzelner Banken; dafür sind echte Auszüge nötig |
| `property` | [fast-check](https://github.com/dubzzz/fast-check) | Regeln, die für jede Eingabe gelten müssen; mehr Fälle mit `FC_RUNS=20000` | |
| `access` | [axe-core](https://github.com/dequelabs/axe-core) | Barrierefreiheit des Assistenten (WCAG 2.2 A und AA) | Bedienung mit Screenreader |
| `browsers` | Playwright | Assistent in Chromium, Firefox und WebKit | Safari selbst; WebKit ist nur dessen Grundlage |
| `workflows` | [zizmor](https://github.com/zizmorcore/zizmor) | Sicherheit der GitHub-Workflows | |
| `mutation` | [StrykerJS](https://github.com/stryker-mutator/stryker-js) | welche eingebauten Fehler die Unit-Tests übersehen; Bericht in `reports/` | |

Auf GitHub laufen alle Prüfungen bei jedem Pull Request und auf `main`, der Mutationstest jeden Sonntag und von Hand (`.github/workflows/dev-tools.yml`). `.github/dependabot.yml` schlägt monatlich Updates vor.

## Bekannte Lücken

Keine eingetragen. Die drei Lücken vom Dezember 2026 (Zahlungsreferenz in CAMT, Schrägstrich-Codes in MT940, Kontrast ausgelassener Zeilen) sind mit 6.1.0 behoben. Neue Lücken als strengen `xfail` eintragen: Ist eine behoben, schlägt ihr Test fehl und die Markierung muss weg.

## Updates

- Python: Version in `requirements.in` ändern, dann `pip-compile --generate-hashes --allow-unsafe --strip-extras --no-emit-index-url -o requirements.txt requirements.in`.
- npm: `npm install` in diesem Ordner. `overrides` ersetzt drei Pakete von StrykerJS mit bekannten Schwachstellen.
- Pakete aus `13_BUILD_SYSTEM` gehören zum Produkt: Danach `requirements.lock` erneuern und den vollständigen Release-Build ausführen, sonst schlägt die CI fehl.
