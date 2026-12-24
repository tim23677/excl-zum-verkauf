# Werkzeuge: Recherche, Auswahl, Installation

Stand 23.12.2026. Versionen stammen aus den Paketverzeichnissen npm und PyPI am selben Tag. Alle eingesetzten Werkzeuge sind kostenlos. Keines gelangt in ein Kundenpaket; das prüft `test_consistency.py`.

## Prüfkriterien

Nutzen für dieses Projekt, Lizenz, Herausgeber, Pflege, Verbreitung, Abhängigkeiten, bekannte Schwachstellen, Netzwerkzugriffe, benötigte Rechte, Kosten, feste Version mit Prüfsumme, Überschneidung mit Vorhandenem.

## Im Einsatz

| Werkzeug | Version | Zweck | Festgeschrieben in |
|---|---|---|---|
| XlsxWriter, openpyxl | 3.3.7, 3.1.5 | Mappen erzeugen, lesen | `requirements.lock` (mit Hashes) |
| ReportLab, Pillow, CairoSVG, fontTools | 5.2.0, 13.0.0, 2.9.1, 4.69.1 | Handbücher, Bilder | `requirements.lock` |
| pytest, Hypothesis, Playwright | 9.2.0, 6.177.3, 1.66.1 | Tests, Zufallstests, Browser | `requirements.lock` |
| Chromium, Firefox, WebKit | mit Playwright 1.66.1 | Browserprüfung | über Playwright |
| Ruff, mypy, Bandit, pip-audit | 0.17.8, 2.5.0, 1.9.4, 2.10.1 | Stil, Typen, Sicherheit | `requirements.lock` |
| Semgrep | 1.190.0 | Sicherheitsregeln Python und JavaScript | `24_DEV_TOOLS/semgrep.lock` (mit Hashes), eigene Umgebung |
| Gitleaks, OSV-Scanner | 8.24.3, 2.0.2 | Zugangsdaten, Schwachstellen | Workflows, SHA-256 geprüft |
| Node.js | 22 | Tests des Assistenten, eingebaute Testabdeckung | Workflows |
| LibreOffice, Poppler, FFmpeg | Paketquellen | Neuberechnung, PDF-Prüfung, Videos | Systempakete |
| Microsoft 365 (vorhandener Konnektor) | – | Prüfung mit der Excel-Engine | siehe `MICROSOFT_365_CAPABILITIES.md` |

Selbst geschrieben statt eingebunden: `excel_rules.py` (Regeln, an denen Excel Dateien als beschädigt ablehnt), `excel_check.py` (Prüfmappen, die sich in Excel selbst auswerten), `mutation_engine.py` (Mutationstest).

Dazu kommen die Entwicklungswerkzeuge aus `24_DEV_TOOLS` (Open XML SDK, mt940, fast-check, axe-core, zizmor, StrykerJS). Sie sind vom Release-Build getrennt und gelangen nicht in Kundenpakete.

## Geprüft und nicht installiert

| Kandidat | Version, Lizenz | Grund |
|---|---|---|
| c8 | 12.0.0, ISC | Nicht im Projekt. Einmalig außerhalb des Repositorys benutzt, um Messungen aus Node und Python zusammenzuführen. |
| ESLint, Biome | 10.17.0, MIT; 2.6.12 | Für 11 Dateien ohne Abhängigkeiten reichen Syntaxprüfung, Semgrep und Tests; ESLint brächte viele Pakete mit. |
| mutmut, vulture, radon | 3.10.0, 2.16, 6.0.1 | Kein Befund erwartet, der die bestehenden Prüfungen ergänzt. |
| HyperFormula | 4.0, eigene Lizenz | Lizenzbedingungen, und kein Ersatz für echtes Excel. |
| formulas (Python) | 1.3.4 | Rechnet nicht alle verwendeten Funktionen; echtes Excel steht zur Verfügung. |
| memray, scalene, py-spy | 1.21.0, 2.4.0, 0.4.4 | Der Engpass liegt im JavaScript; dort wurde mit Node gemessen. |
| Lighthouse | 13.9.1 | Bewertet Webseiten im Netz; der Assistent ist eine lokale Datei. |
| TypeScript, knip | 7.1.2, 6.57.0 | Umstellung ohne nachweisbaren Nutzen für Käufer. |
| Excel-MCP-Server Dritter | – | Zugriff auf Dateien des Kontos durch fremden Code; der vorhandene Microsoft-Konnektor genügt. |
| Skills von Trail of Bits | CC BY-SA 4.0 | Eigene Prüfaufträge an getrennte Agenten decken denselben Zweck ab. |

## Bekannte Ausnahme

Pillow 13.0.0 hat eine offene Meldung (CVE-2026-137940, Absturz in `ImageMath`). Die Meldung nennt 13.1.0 als behobene Version; auf PyPI war am 23.12.2026 noch 13.0.0 die neueste. `ImageMath` wird nicht verwendet, Pillow läuft nur beim Bauen mit eigenen Bildern.

## Aktualisierung am 23.12.2026 (6.2.0)

- Sechs Python-Pakete angehoben. Vor der Übernahme wurden alle 46 Mappen mit alten und neuen Versionen gebaut und verglichen: Formeln und Werte gleich.
- GitHub-Aktionen auf die aktuellen Versionen festgelegt; die Commit-Kennungen wurden mit den Versionsmarken der Herausgeber verglichen. zizmor: keine Funde.
- `dotnet-install.sh` von Microsoft wird nur noch mit bekannter Prüfsumme ausgeführt.

## In dieser Sitzung benutzte Hilfen

Skills: systematische Fehlersuche, Word-Dateien. Konnektor: Microsoft 365 (OneDrive und Excel-Engine). Websuche für Markt und Recht mit Abrufdatum. Sieben getrennte Prüfagenten. Weitere vorhandene Konnektoren (Bild- und Videoerzeugung, Shops, Werbung) wurden nicht benutzt: Sie sind teils kostenpflichtig oder hätten Bilder erzeugt, die das Produkt nicht zeigen.
