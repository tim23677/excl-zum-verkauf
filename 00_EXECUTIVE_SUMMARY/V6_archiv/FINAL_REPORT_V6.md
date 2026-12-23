# Abschlussbericht Business Control Pro V6 (2026-12-22)

## Ergebnis

V6 ist umgesetzt, getestet und paketiert. **Status: Release Candidate, nicht verkaufsfreigegeben.** Vor dem Verkauf fehlen drei Dinge, die nur der Anbieter leisten kann: der Test in Microsoft Excel, geprüfte Rechtstexte und die Anbieterdaten. Nichts wurde auf einer Verkaufsplattform veröffentlicht, die Sichtbarkeit des Repositories wurde nicht geändert.

## V5 gegen V6

| | V5 | V6 |
|---|---|---|
| Bankumsätze in die Mappe | prüfen, kopieren, von Hand einfügen und buchen | der Assistent bucht nach Bestätigung in eine Kopie der Mappe |
| Zuordnung | Kategorie nach Stichwort | dazu Rechnungen, Gutschriften, Skonto, Teil- und Sammelzahlungen, Erstattungen, offene Ausgaben, Geldbewegungen; jeder Vorschlag nennt den Grund |
| Kontrolle | keine | Kontrollsumme vor dem Schreiben, Kontrolllesen danach, Abgleich Bank gegen Buchungen in der Mappe |
| Formate | CSV | CSV, CAMT.053, MT940, OFX |
| Fremdwährung | still als Euro gelesen | Kurs erforderlich, sonst nicht übernommen |
| Zeilengrenze | endete still bei 500.005 | Grenze des Excel-Blatts, darüber Meldung |
| Umzug | von Hand | V5 nach V6 und in größere Editionen, mit Protokoll |
| Sicherung | – | Datei prüfen und zwei Stände vergleichen |
| Geschäftsjahr | Kalenderjahr | Beginn in jedem Monat |
| Build | ein Befehl | 14 Schritte mit Schutz vor veralteten Dateien, CI und Release-Workflow |

Vollständige Liste der Verbesserungen und behobenen Fehler: [Changelog](../14_CHANGELOG/CHANGELOG.md).

## Leistung und Speicher

Gemessen auf 2 Kernen und 8 GB mit Node, Chromium und LibreOffice, nicht mit Excel. Alle Größen von 100 bis 1.000.000 Zeilen: [Leistungsbericht](../18_PERFORMANCE_BENCHMARKS/PERFORMANCE_REPORT.md).

| Umsätze | Import V5 | Import V6 | Speicher V5 | Speicher V6 | V6 im Browser: Import mit Abgleich | V6 im Browser: Übernahme |
|---:|---:|---:|---:|---:|---:|---:|
| 10.000 | 0,08 s | 0,08 s | 79 MB | 74 MB | 0,4 s | 0,6 s |
| 100.000 | 0,62 s | 0,44 s | 224 MB | 183 MB | 1,9 s | 3,4 s |
| 1.000.000 | 7,16 s | 4,21 s | 1.345 MB | 1.096 MB | 18 s | 32 s |

**Wo V6 langsamer ist:** Export für die Zwischenablage (etwa doppelt, mehr Spalten), Dateigröße (+17 bis +54 %), Öffnen (+19 bis +105 %) und Speichern (+3 bis +21 %) der Mappe. Grund sind zusätzliche Spalten für Zuordnung und Nachweis. Bis 10.000 Zeilen ist der Import nicht messbar schneller. Der ganze Weg mit einer Million Zeilen braucht in Node rund 5,3 GB Arbeitsspeicher; empfohlen sind bis etwa 100.000 Umsätze je Mappe.

## Tests

| Prüfung | Ergebnis |
|---|---|
| Regressionssuite: Szenarien gegen unabhängige Python-Referenz | 248 bestanden, 0 Fehler, 0 Abbrüche |
| Neuberechnung aller 46 Mappen | 339.414 Zellen, 0 abweichende Werte, 0 Formelfehler |
| pytest: Mappen, Übernahme, Umzug, Browser, Import gegen zweite Implementierung | 570 bestanden |
| Node: Zuordnung, Sitzung, Exporte | 43 bestanden |
| Mutationstest der Importlogik: 160 künstliche Fehler | 122 sofort erkannt, 137 nach ergänzten Tests (86 %) |
| Zeilenabdeckung Importlogik | 98,3 % der Zeilen, 89,8 % der Zweige; Umzug 88,6 % der Zeilen |

Dieselben Tests außer der Regressionssuite liefen auch auf einem frischen GitHub-Rechner fehlerfrei. Rohdaten: `10_QUALITY_ASSURANCE/v6`. Nicht getestet: Microsoft Excel, Firefox, Safari, Edge, echte Kontoauszüge, echte Nutzer.

## Sicherheit

Ruff, mypy, Bandit, Semgrep und Gitleaks ohne Funde. pip-audit und OSV melden eine Schwachstelle in Pillow (CVE-2026-137940), für die es auf PyPI noch keine korrigierte Version gibt. Sie betrifft nur den Build; die betroffene Funktion wird nicht benutzt. Der Assistent kann technisch keine Netzwerkverbindung öffnen. Details: [Sicherheitsbericht](../19_SECURITY_AUDIT/SECURITY_REPORT.md).

## Unabhängige Prüfung

Sieben Prüfläufe durch getrennte KI-Agenten für Finanzlogik, Sicherheit, Architektur, Tests, Leistung, Release, Bedienung, Design, Dokumentation und Marketing. Vier Agenten prüften den Gesamtstand, einer davon drei weitere Male die Korrekturen. Das ersetzt keine Prüfung durch Menschen.

Die Prüfer fanden zwei kritische und mehrere schwere Fehler, darunter doppelt gezählte Handbuchungen, einen eingefrorenen Kassenbestand nach Jahresende, fehlende Formeln nach dem Speichern in LibreOffice und einen Release-Build, der auf einem frischen Rechner abgebrochen wäre. Eine Korrektur erzeugte selbst einen kritischen Fehler; er fiel in der nächsten Runde auf. Alle kritischen und schweren Funde sind behoben und mit Tests belegt. Die letzte Runde meldete keine mehr.

## Umfang je Edition

| | Lite | Basic | Professional | Ultimate |
|---|:-:|:-:|:-:|:-:|
| Einnahmen, Ausgaben, Dashboard, Datenqualität | ✓ | ✓ | ✓ | ✓ |
| Umzug und Sicherungsprüfung (Offline-Seite) | ✓ | ✓ | ✓ | ✓ |
| Budget, Fixkosten, Ziele, Jahresvergleich, Branchen-Demos, Handbuch | – | ✓ | ✓ | ✓ |
| Rechnungen, Zahlungen, Forderungen, Mahntexte, Liquidität, Monatsabschluss | – | – | ✓ | ✓ |
| Import-Assistent mit Übernahme und Bankabgleich, Frühwarnungen | – | – | ✓ | ✓ |
| Projekte, Lager, Kalkulation, Szenarien, Prognose, Stresstest, Darlehen, Personal, Investition | – | – | – | ✓ |
| Preisvorschlag | 0 € | 14,99 € | 39,99 € | 79,99 € |

Maschinenlesbar: `12_SOURCE_CODE/src/features.json`. Eine eigene High-Performance-Edition wurde nach Messung [verworfen](../23_HIGH_PERFORMANCE_EDITION/ENTSCHEIDUNG.md).

## Fertige Pakete

- `01_PAYHIP_CUSTOMER_PACKAGES`: `OPTIVANCE_LITE_V6.zip`, `OPTIVANCE_BASIC_V6.zip`, `OPTIVANCE_PROFESSIONAL_V6.zip`, `OPTIVANCE_ULTIMATE_V6.zip`
- `02_PAYHIP_UPLOAD_READY`: je Edition Texte, Bilder, Suchdaten und Anleitung
- `22_RELEASE_MANIFEST`: Master-Paket und `RELEASE_MANIFEST.json` mit SHA-256 jeder ausgelieferten Datei. Prüfsummen des ganzen Repositories: `SHA256SUMS.txt`. Sie stehen dort und nicht hier, weil dieser Bericht selbst im Master-Paket liegt.
- Neue und geänderte Dateien: [Liste](CHANGED_FILES_V5_V6.md)

## Bewertung

Selbsteinschätzung nach den Prüfungen. 10 vergebe ich nirgends, weil der Test in Excel, echte Bankdaten und echte Nutzer fehlen oder ein bekannter Mangel bleibt.

| Kategorie | Wert | Beleg und Abzug |
|---|:-:|---|
| Funktionsumfang | 9 | alle Punkte des Auftrags umgesetzt; kein QIF, keine Fremdwährungsbuchhaltung |
| Rechenkorrektheit | 9 | Szenarien gegen Referenz und von Hand gerechnete Fälle fehlerfrei; die Prüfer fanden Fehler, die beide übersehen hatten |
| Performance | 8 | Import bei großen Mengen rund 40 % schneller; Öffnen und Speichern der Mappe langsamer als V5 |
| Speicheroptimierung | 7 | Import 17 bis 25 % sparsamer ab 100.000 Zeilen; Übernahme sehr großer Dateien braucht viel |
| Codequalität | 8 | Prüfwerkzeuge ohne Funde; einige sehr dichte Funktionen in den Generatoren |
| Architektur | 8 | klare Trennung, ein Schema für Mappe und Assistent; Generator historisch nach Versionen benannt |
| Sicherheit | 8 | keine offenen Funde im Kundenprodukt; Pillow-Meldung offen, kein externes Audit |
| Datenintegrität | 9 | Original bleibt unverändert, doppelte Kontrolle; nur in LibreOffice nachgewiesen |
| Automatisierung | 9 | ein Befehl bis zum geprüften Paket; die CI läuft auf GitHub, der Release-Workflow wurde dort noch nicht gestartet |
| Design | 7 | einheitlich und ruhig; Prüfer gab 7, Bildschirmfotos in den Produktbildern sind klein |
| Benutzerfreundlichkeit | 8 | Prüfer gab 7, danach Zählwerte, Handyansicht und Texte verbessert; keine echten Nutzertests |
| Dokumentation | 8 | Handbücher und technische Unterlagen vollständig; Prüfer gab 8 |
| Testqualität | 8 | 86 % der künstlichen Fehler erkannt; nur Chromium |
| Marketingmaterial | 7 | Prüfer gab 6 wegen falscher Aussagen, diese sind korrigiert; Beiträge sind einander ähnlich |
| Kundenpakete | 9 | jedes ZIP entpackt und mit getesteten Dateien verglichen; Lizenztext fehlt noch |
| Wartbarkeit | 8 | Texte, Merkmale und Preise an einer Stelle; Handbuch und Bilder entstehen automatisch |
| Erweiterbarkeit | 8 | neue Tabellen über das Schema; neue Bankformate brauchen Code |
| Release-Engineering | 9 | Paket nur nach bestandenen Tests und unveränderten Quellen; Release-Workflow noch nicht erprobt |

## Verbleibende Einschränkungen

Vollständig in [Offene Punkte](../16_OPEN_ITEMS/OPEN_ITEMS.md). Die wichtigsten: kein Test in Excel, nur Chromium, keine echten Bankdateien, neue Mappen müssen einmal von Excel oder LibreOffice berechnet werden, Repository ist öffentlich.

## Nachbauen

```
pip install --require-hashes -r 13_BUILD_SYSTEM/requirements.lock
playwright install chromium
python3 13_BUILD_SYSTEM/build.py
```

Der vollständige Lauf dauert auf dem Messrechner etwa 45 Minuten. Einzelheiten: [Build-Anleitung](../13_BUILD_SYSTEM/README_BUILD.md).

## Veröffentlichen

1. Excel-Test mit dem Protokoll in `17_EXCEL_COMPATIBILITY_TESTS` durchführen.
2. Rechtstexte in `09_LEGAL_DRAFTS` prüfen lassen, Lizenz festlegen.
3. `12_SOURCE_CODE/src/seller_config.json` ausfüllen und neu bauen.
4. Repository auf privat stellen, denn es enthält die Kaufdateien.
5. [Checkliste](../15_RELEASE_CHECKLIST/RELEASE_CHECKLIST.md) abhaken, dann nach der [Payhip-Anleitung](../02_PAYHIP_UPLOAD_READY/PAYHIP_UPLOAD_GUIDE.md) anlegen und einen Testkauf machen.
