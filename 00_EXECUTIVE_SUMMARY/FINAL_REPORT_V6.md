# Abschlussbericht Business Control Pro V6 (2026-12-22)

## Verkaufsfreigabe: NEIN (Release Candidate)
Blocker:
1. Nie in Microsoft Excel getestet.
2. Repository öffentlich, bezahlte V4/V5-ZIPs abrufbar (auch in der Historie).
3. Rechtstexte sind ungeprüfte Entwürfe; Anbieterdaten und Support-Kontakt fehlen.
4. Kein Test mit echten Nutzern oder echten Bankexporten.

## Bewertung (eigene Einschätzung, keine Messung)
| | V5 | V6 |
|---|---|---|
| Korrektheit des Imports | 4/10 | 7/10 |
| Leistung Import | 7/10 | 6/10 |
| Sicherheit | 7/10 | 7/10 |
| Verkaufsreife | 3/10 | 4/10 |
| Marketingmaterial | 5/10 | 5/10 |

10/10 ist nicht belegt und wird nicht behauptet.

## Behobene Fehler
- CSV mit defektem Anführungszeichen konnte Buchungen zusammenziehen oder verschlucken.
- Fremdwährungen (auch Spalten Whg./WKZ), widersprüchliche Vorzeichen, Dubletten über Transaktions-IDs, Datumsprüfung, Mengenbegrenzung 500.000 Zeilen.
- Vorgemerkte/abgelehnte Buchungen und Saldozeilen werden nicht mehr gebucht; Gebühren werden gemeldet.
- Oberfläche: Register wirkt bei der nächsten Dateiwahl, Spaltenzuordnung je Datei, Freigaben gehen beim Neuberechnen nicht verloren, manuelle Korrektur prüft Beträge.
- Arbeitsmappe: Filterbereich der Bankdaten vollständig. TSV hat 10 Spalten.
- Fehlerliste mit deutschem Dezimalkomma.

## Tatsächlich ausgeführte Tests (Linux, LibreOffice 24.2, kein Excel)
| Prüfung | Ergebnis |
|---|---|
| pytest: Referenz, Engine gegen Referenz, V6-Regressionen, V5-Blätter, Browser (Chromium) | 228 bestanden |
| pytest: Dateiprüfungen der Arbeitsmappen | 278 bestanden |
| Rechenszenarien gegen Python-Referenz | 248 bestanden, 0 Fehler |
| Neuberechnung aller Arbeitsmappen | 0 abweichende Cachewerte, 0 Formelfehler |

## Leistung und Speicher
V6 ist im Import langsamer als V5 und braucht etwas mehr Speicher (Preis der zusätzlichen Prüfungen). Zahlen für 100 bis 500.000 Zeilen: `18_PERFORMANCE_BENCHMARKS/PERFORMANCE_REPORT_V6.md`. V4 hat keinen Import-Assistenten.

## Sicherheit
Siehe `19_SECURITY_AUDIT/SECURITY_REPORT_V6.md` (offen: Pillow-CVE im Build, 45 Lint-Hinweise).

## Excel-Status
Ungetestet. Testpaket: `17_EXCEL_COMPATIBILITY_TESTS`.

## Editionen (Blätter je Mappe)
| Edition | Inhalt |
|---|---|
| Lite | 7 Blätter: Einnahmen, Ausgaben, Auswertung, Datenqualität; Kurzanleitung |
| Basic | 12 Blätter: zusätzlich Fixkosten, Budget, Sparziele, Jahresvergleich; Handbuch, 5 Branchen-Demos |
| Professional | 30 Blätter: zusätzlich Kunden, Rechnungen, Mahnwesen, Bankimport, Liquidität, Steuern; Import-Assistent |
| Ultimate | 46 Blätter: zusätzlich Projekte, Artikel/Lager, Kalkulation, Szenarien, Prognose, E-Commerce, Darlehen, Personalkosten, Fremdwährung; Import-Assistent |

## Verbleibende Schwächen
Siehe `16_OPEN_ITEMS/OPEN_ITEMS.md`. Nicht umgesetzt: Einrichtungsassistent, abweichende Geschäftsjahre, mehrere Konten, Neugestaltung der Mappen, lokale Hochleistungs-Anwendung. Marketingbilder und Videos (ohne Ton) sind automatisch erzeugt und nicht mit Kunden geprüft.

## Nächste Schritte für den Verkäufer
1. Repository auf privat stellen (Settings → General → Danger Zone → Change visibility).
2. Excel-Test aus Ordner 17 durchführen, inklusive Strg+V aus dem Import-Assistenten.
3. Echte Bankexporte (anonymisiert) importieren und Summen mit dem Kontoauszug abgleichen.
4. Rechtstexte prüfen lassen, Anbieterdaten und Support-Kontakt eintragen.
5. Erst dann die ZIPs aus `01_PAYHIP_CUSTOMER_PACKAGES` bei Payhip hochladen.
