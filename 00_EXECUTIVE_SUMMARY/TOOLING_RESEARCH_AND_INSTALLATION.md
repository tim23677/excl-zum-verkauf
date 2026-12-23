# Werkzeuge: Recherche, Auswahl, Installation

Stand 23.12.2026. Versionen stammen aus den Paketverzeichnissen npm und PyPI am selben Tag. Alle eingesetzten Werkzeuge sind kostenlos. Keines gelangt in ein Kundenpaket; das prüft `test_consistency.py`.

## Prüfkriterien

Nutzen für dieses Projekt, Lizenz, Herausgeber, Pflege, Verbreitung, Abhängigkeiten, bekannte Schwachstellen, Netzwerkzugriffe, benötigte Rechte, Kosten, feste Version mit Prüfsumme, Überschneidung mit Vorhandenem.

## Im Einsatz

| Werkzeug | Version | Zweck | Festgeschrieben in |
|---|---|---|---|
| XlsxWriter, openpyxl | 3.2.9, 3.1.5 | Mappen erzeugen, lesen | `requirements.lock` (mit Hashes) |
| ReportLab, Pillow, CairoSVG, fontTools | 5.0.1, 13.0.0, 2.9.1, 4.67.0 | Handbücher, Bilder | `requirements.lock` |
| pytest, Hypothesis, Playwright | 9.1.1, 6.177.3, 1.63.0 | Tests, Zufallstests, Browser | `requirements.lock` |
| Chromium, Firefox, WebKit | Firefox 155.0, WebKit 26.6 | Browserprüfung (neu: Firefox und WebKit) | über Playwright |
| Ruff, mypy, Bandit, pip-audit | 0.17.8, 2.3.1, 1.9.4, 2.10.1 | Stil, Typen, Sicherheit | `requirements.lock` |
| Semgrep | 1.190.0 | Sicherheitsregeln Python und JavaScript | Workflows |
| Gitleaks, OSV-Scanner | 8.24.3, 2.0.2 | Zugangsdaten, Schwachstellen | Workflows, SHA-256 geprüft |
| Node.js | 22 | Tests des Assistenten, eingebaute Testabdeckung | Workflows |
| LibreOffice, Poppler, FFmpeg | Paketquellen | Neuberechnung, PDF-Prüfung, Videos | Systempakete |
| Microsoft 365 (vorhandener Konnektor) | – | Prüfung mit der Excel-Engine | siehe `MICROSOFT_365_CAPABILITIES.md` |

Selbst geschrieben statt eingebunden: `excel_rules.py` (Regeln, an denen Excel Dateien als beschädigt ablehnt), `excel_check.py` (Prüfmappen, die sich in Excel selbst auswerten), `mutation_engine.py` (Mutationstest).

## Geprüft und nicht installiert

| Kandidat | Version, Lizenz | Grund |
|---|---|---|
| fast-check | 5.0.1, MIT | Zufallstests laufen bereits mit Hypothesis gegen eine unabhängige Referenz. |
| c8 | 12.0.0, ISC | Node misst Testabdeckung selbst. |
| ESLint, Biome | 10.17.0, MIT; 2.6.12 | Für 11 Dateien ohne Abhängigkeiten reichen Syntaxprüfung, Semgrep und Tests; ESLint brächte viele Pakete mit. |
| StrykerJS | 10.2.0, Apache-2.0 | Unterstützt den Aufbau als eine HTML-Datei nur mit Umbau; eigener Mutationstest vorhanden. |
| mutmut, vulture, radon | 3.10.0, 2.16, 6.0.1 | Kein Befund erwartet, der die bestehenden Prüfungen ergänzt. |
| HyperFormula | 4.0.0, eigene Lizenz | Lizenzbedingungen, und kein Ersatz für echtes Excel. |
| formulas (Python) | 1.3.4 | Rechnet nicht alle verwendeten Funktionen; echtes Excel steht zur Verfügung. |
| memray, scalene, py-spy | 1.21.0, 2.4.0, 0.4.4 | Der Engpass liegt im JavaScript; dort wurde mit Node gemessen. |
| Lighthouse | 13.9.1 | Bewertet Webseiten im Netz; der Assistent ist eine lokale Datei. |
| TypeScript, knip | 7.1.2, 6.57.0 | Umstellung ohne nachweisbaren Nutzen für Käufer. |
| Excel-MCP-Server Dritter | – | Zugriff auf Dateien des Kontos durch fremden Code; der vorhandene Microsoft-Konnektor genügt. |
| Skills von Trail of Bits | CC BY-SA 4.0 | Eigene Prüfaufträge an getrennte Agenten decken denselben Zweck ab. |

## Bekannte Ausnahme

Pillow 13.0.0 hat eine offene Meldung (CVE-2026-137940, Absturz in `ImageMath`). Die Meldung nennt 13.1.0 als behobene Version; auf PyPI war am 23.12.2026 noch 13.0.0 die neueste. `ImageMath` wird nicht verwendet, Pillow läuft nur beim Bauen mit eigenen Bildern.
