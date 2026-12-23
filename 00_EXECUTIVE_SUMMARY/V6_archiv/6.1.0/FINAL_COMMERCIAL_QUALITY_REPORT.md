# Abschlussbericht 6.1.0

23.12.2026 · **Release Candidate, nicht zum Verkauf freigegeben**

## Das Wichtigste

1. **6.0.0 darf nicht verkauft werden.** Microsoft Excel meldet dort alle Ultimate-Dateien als beschädigt; Professional zeigt im Schnellimport falsche Kategorien. Beides ist in 6.1.0 behoben.
2. Alle 16 Mappen von 6.1.0 und drei Sonderfälle werden von der Excel-Engine von Microsoft 365 geöffnet und richtig berechnet: 66.213 Formelzellen, 8.691 Kennzahlen, keine Abweichung.
3. Der Import konnte Umsätze still auslassen, doppelt buchen und Rechnungen zweimal begleichen. Diese Fälle sind behoben und durch Tests abgesichert.
4. Es fehlen Aufgaben, die nur Sie erledigen können, vor allem der Test in einem Excel-Programm, Anbieterdaten und geprüfte Rechtstexte: [Liste](REMAINING_EXTERNAL_REQUIREMENTS.md).

## Messwerte

| | 6.0.0 | 6.1.0 |
|---|---:|---:|
| Mappen, die Excel öffnet (leer und Demo, 16) | 12, vier Ultimate beschädigt¹ | 16 |
| Einlesen und Übernahme, 250.000 Umsätze | 16,6 s | 11,3 s |
| Einlesen und Übernahme, 1.000.000 Umsätze | 117 s | 42 s |
| Arbeitsspeicher, 1.000.000 Umsätze | 5.393 MB | 1.666 MB |
| Node-Tests / pytest | 43 / 570 | 79 / 636 |
| Browser im Test | 1 | 3 |

¹ In Excel geöffnet wurden von 6.0.0 Lite leer und Demo, Basic leer, Professional leer, Ultimate leer und Demo (Deutsch). Die englischen Ultimate-Dateien enthielten denselben Fehler; der Rest wurde nicht einzeln geöffnet.

**Nicht erreichte Ziele:** Mappen 25 % kleiner (erreicht 4 %), Mutationstest 95 % (erreicht 80 %), Zweigabdeckung 95 % in allen kritischen Modulen (erreicht in zwei).

## Bewertung in 40 Kategorien

Selbsteinschätzung nach den Prüfungen, keine externe Note. 10 steht nirgends, weil überall ein Nachweis fehlt oder ein Mangel bekannt ist.

| Nr. | Kategorie | Wert | Nachweis und Abzug |
|---:|---|:-:|---|
| 1 | Funktionsumfang | 9 | Funktionsliste gegen Mappen geprüft; kein QIF, keine Fremdwährungsbuchhaltung |
| 2 | Finanzmathematische Korrektheit | 9 | 248 Szenarien, Excel-Engine; keine Prüfung durch eine Fachperson |
| 3 | Datenintegrität | 9 | Kontrolllesen Feld für Feld; jede Prüfrunde fand noch Fälle |
| 4 | Bankimport | 8 | vier Formate gegen zweite Umsetzung; keine echten Bankdateien |
| 5 | Dublettenerkennung | 9 | feldweise Schlüssel, 14×14×14×14 Kombinationen; Texte mit „· “ am Anfang können abweichen |
| 6 | Rechnungszuordnung | 8 | Endsaldo je Beleg; in drei Runden nachgebessert |
| 7 | Performance | 8 | −32 % bis −64 % ab 250.000; bei 100.000 nur −11 % |
| 8 | Speicheroptimierung | 9 | −60 % ab 100.000 |
| 9 | Excel-Performance | 6 | in Excel nicht gemessen; LibreOffice unverändert |
| 10 | Skalierbarkeit | 8 | 1.000.000 gemessen; empfohlen bis 100.000 je Mappe |
| 11 | Codequalität | 8 | alle Prüfwerkzeuge ohne Fund; einzelne sehr dichte Funktionen |
| 12 | Architektur | 8 | ein Schema für Mappe und Assistent; Generator nach alten Versionen benannt |
| 13 | Sicherheit | 8 | zwei Audits ohne kritischen Fund; Pillow-Meldung offen, kein externes Audit |
| 14 | Datenschutz | 9 | Netzwerk technisch gesperrt, Speicherung nur nach Zustimmung |
| 15 | Fehlerbehandlung | 8 | Meldungen nennen Datei, Zeile, Grenze; nicht mit Nutzern erprobt |
| 16 | Testqualität | 8 | unabhängige Referenz, Tests schlugen vor der Korrektur fehl |
| 17 | Testabdeckung | 8 | 98,5 % Zeilen, 90,4 % Zweige |
| 18 | Mutation Testing | 6 | 80 %, Ziel 95 % |
| 19 | Bedienbarkeit | 8 | Prüferbefunde behoben; keine echten Nutzer |
| 20 | Design | 7 | einheitlich; Bildschirmfotos in Produktbildern sind klein |
| 21 | Accessibility | 8 | axe-core ohne Verstoß, Tastatur geprüft; kein Screenreader |
| 22 | Dokumentation | 8 | Handbücher aus der Mappe erzeugt; nicht von Nutzern erprobt |
| 23 | Onboarding | 7 | Startseite, Schnellstart, Demo; nicht erprobt |
| 24 | Kundenpakete | 9 | jedes ZIP entpackt und verglichen; Lizenztext fehlt |
| 25 | Marketing | 7 | Aussagen auf Wahrheit geprüft; Wirkung unbekannt |
| 26 | Produktbilder | 7 | echte Bildschirmfotos; Schrift klein, Darstellung aus LibreOffice |
| 27 | Produktvideos | 6 | erzeugt und technisch geprüft; ohne Ton, inhaltlich nicht neu angesehen |
| 28 | Preisstrategie | 6 | Vergleich mit Fundstellen; Zahlungsbereitschaft unbekannt |
| 29 | Erweiterbarkeit | 8 | neue Tabellen über das Schema |
| 30 | Wartbarkeit | 8 | Texte, Preise, Prüfstand je an einer Stelle; `CLAUDE.md` |
| 31 | Build-Automatisierung | 9 | ein Befehl, 14 Schritte |
| 32 | Release-Engineering | 8 | keine Pakete ohne bestandene Prüfungen; Release-Workflow auf GitHub nie gestartet |
| 33 | Kompatibilität | 6 | Excel-Engine und drei Browser; Excel-Programme, Safari, Edge ungetestet |
| 34 | Kundennutzen | 7 | Bankabgleich und Controlling in einer Datei; Annahme, nicht belegt |
| 35 | Kommerzielle Verkaufsreife | 5 | Anbieterdaten, Recht, Marke, Excel-Programm offen |
| 36 | Microsoft-Excel-Validierung | 7 | 19 Mappen in der echten Engine; Bedienung und Darstellung ungeprüft |
| 37 | Microsoft 365 im Entwicklungsprozess | 7 | fand zwei schwere Fehler; Ablauf braucht den Konnektor, läuft nicht in GitHub Actions |
| 38 | OneDrive-Dateiverwaltung | 7 | Bestand verglichen, neue Ablage getrennt; Vergleich nach Größe, nicht nach Prüfsumme |
| 39 | Word- und PDF-Dokumente | 7 | Handbücher und Bericht angesehen; nicht in Microsoft Word geöffnet |
| 40 | Reproduzierbarkeit | 8 | feste Versionen und Prüfsummen; leere Mappen hängen vom Tagesdatum ab |

Durchschnitt: 7,7.

## Einzelberichte

[Änderungen](../14_CHANGELOG/COMPLETE_IMPROVEMENT_LOG.md) · [Prüfrunden](INDEPENDENT_AUDIT_REPORT.md) · [Rechengenauigkeit](FINANCIAL_ACCURACY_REPORT.md) · [Formeln](EXCEL_FORMULA_VALIDATION_REPORT.md) · [Excel](../17_EXCEL_COMPATIBILITY_TESTS/MICROSOFT_EXCEL_TEST_REPORT.md) · [Tests](TEST_COVERAGE_REPORT.md) · [Kompatibilität](COMPATIBILITY_REPORT.md) · [Leistung](../18_PERFORMANCE_BENCHMARKS/PERFORMANCE_BEFORE_AFTER.md) · [Sicherheit](../19_SECURITY_AUDIT/SECURITY_AUDIT_FINAL.md) · [Werkzeuge](TOOLING_RESEARCH_AND_INSTALLATION.md) · [Microsoft 365](MICROSOFT_365_CAPABILITIES.md) · [OneDrive-Bestand](ONEDRIVE_FILE_INVENTORY.md) · [OneDrive-Ablage](ONEDRIVE_RELEASE_VALIDATION.md) · [Freigabestand](RELEASE_READINESS_REPORT.md) · [offene Aufgaben](REMAINING_EXTERNAL_REQUIREMENTS.md)

## Weiterarbeiten

Regeln und Befehle stehen in [CLAUDE.md](../CLAUDE.md). Sinnvolle nächste Schritte in dieser Reihenfolge: Ergebnis des Excel-Tests einarbeiten, echte (anonymisierte) Bankexporte auf dem eigenen Rechner prüfen, die 32 nicht erkannten Fehler aus dem Mutationstest mit Tests abdecken, Zweigabdeckung von `session.js`, `xlsx.js` und `migrate.js` erhöhen.
