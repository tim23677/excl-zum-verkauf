# Sicherheitsbericht V5 (2026-12-22)

Selbstprüfung, kein externes Audit. Rohprotokolle: `10_QUALITY_ASSURANCE/v5`. Stückliste: `sbom.cdx.json`.

| Prüfung | Ergebnis |
|---|---|
| Bandit (mittel und hoch), Generator, Engine, Assets | keine Funde |
| Ruff (E9, F, B, S) | 45 Hinweise: 21 ungenutzte Variablen, 10 zip ohne strict, 7 Funktionsaufrufe in Vorgabewerten, 6 Pseudozufall (nur Demodaten), 1 Schleifenvariable in Closure. Keiner als sicherheitskritisch bewertet |
| pip-audit | 1 Fund: Pillow 13.0.0, CVE-2026-137940, keine korrigierte Version gelistet (13.0.0 ist die neueste). Pillow wird nur beim Bauen für eigene Bilder genutzt und **nicht an Kunden ausgeliefert** |
| detect-secrets | keine Funde (Cache-Ordner ausgeschlossen) |
| Arbeitsmappen (46 Dateien) | keine Makros, keine externen Verknüpfungen, gültiges XML, keine Geheimnismuster (`test_release.py`) |
| Import-Assistent | Browsertest: kein Netzwerkzugriff, HTML in CSV bleibt Text, Export ohne Formeln, führende Formelzeichen entschärft |
| ZIP-Pakete | Pfadprüfung, Entpacken und SHA-256-Vergleich je Datei |

## Nicht durchgeführt
- Virenscan, gitleaks, semgrep, OSV-Scanner: in dieser Umgebung nicht vorhanden.
- Penetrationstest, Lizenzprüfung durch Juristen.

## Restrisiken
- Der Assistent liest fremde Dateien im Browser des Kunden. Sehr große oder fehlerhafte Dateien können den Tab verlangsamen (Grenze 200 MB).
- Kunden sollten den Assistenten nur aus dem Originalpaket öffnen und die SHA-256-Summen vergleichen.
- Das Repository ist öffentlich und enthält die bezahlten Pakete (Entscheidung des Inhabers). Empfehlung: privat stellen.
