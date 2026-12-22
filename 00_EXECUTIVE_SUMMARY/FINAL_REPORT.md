# Abschlussbericht Business Control Pro V5 (2026-12-22)

## Release-Entscheidung: Release Candidate, nicht verkaufsfreigegeben
Gründe: Microsoft Excel wurde nie getestet, die Rechtstexte sind ungeprüfte Entwürfe, Anbieterdaten und Support-Kontakt fehlen, kein Test mit echten Nutzern oder echten Bankexporten. Nichts wurde auf einer Verkaufsplattform veröffentlicht.

## V4 gegenüber V5
| | V4 | V5 |
|---|---|---|
| Bankimport | Formelblatt, Kopieren von vier Spalten | zusätzlich Offline-Import-Assistent (HTML) für Professional und Ultimate, Werte-Blatt „Bankdaten“, „Bankauswertung“ |
| 25.000 Zeilen bis Ergebnis | 62,1 s | 0,67 s (ohne manuelles Einfügen) |
| Speicher bei 25.000 Zeilen (LibreOffice) | 8.820 MB | 517 MB |
| 50.000 bis 500.000 Zeilen | V4 bei 50.000 Speicherabbruch (früherer Lauf, nicht erneut gemessen) | 1,0 s bis 9,0 s; Speichern bei 500.000 dauert 137 s |
| Neu | – | Unternehmensgesundheit, Ein-Befehl-Build, Stückliste (SBOM), Sicherheits- und Leistungsbericht |

Messwerte: LibreOffice 24.2, 2 Kerne, 8 GB. Details: [Leistungsbericht](../18_PERFORMANCE_BENCHMARKS/PERFORMANCE_REPORT.md). Die Messreihe entstand vor den letzten Importkorrekturen; die Engine allein brauchte danach in Node 0,6 s (100.000) und 2,9 s (500.000).

Ziele des Auftrags: alle Zeitziele erreicht; „mindestens 90 % schneller“ und „mindestens 60 % weniger Speicher“ nur bei größeren Datenmengen (bei 1.000 Zeilen 67 % und 25 %). Siehe [Architektur](../20_ARCHITECTURE_DOCUMENTATION/ARCHITECTURE.md).

## Tatsächlich ausgeführte Tests (LibreOffice, nicht Excel)
| Prüfung | Ergebnis |
|---|---|
| Rechenszenarien gegen Python-Referenz (vor den Importkorrekturen; Generator seither unverändert) | 248 bestanden, 0 Fehler |
| pytest V5: Referenz, Vergleich Engine/Referenz, V5-Blätter, Browser | 151 bestanden |
| Dateiprüfungen über 46 Arbeitsmappen | 278 bestanden |
| Neuberechnung aller Arbeitsmappen | 0 abweichende Cachewerte, 0 Formelfehler |

Das Ziel „1.000 sinnvolle Tests“ wurde nicht künstlich aufgefüllt und ist nicht erreicht.

## Behobene Fehler aus der unabhängigen Prüfung
- Eigene Soll/Haben-Kennzeichenspalte wurde ignoriert: Ausgaben konnten als Einnahmen erscheinen.
- Bei Layouts mit „Buchungstext“ als Buchungsart ging der Empfänger verloren und es entstanden falsche Dubletten.
- Weitere Spaltennamen (Zahlungsempfänger*in, Amount (EUR), Brutto) werden erkannt.
- Bei mehrdeutigem Datum ist die Übernahme gesperrt, bis das Format gewählt wurde.
- Kopierte Daten im ISO-Format, Dezimalzeichen wählbar (Einfluss des Excel-Gebietsschemas).
- Standardregeln nutzen nur vorhandene Kategorien; Excel-Export lässt Fehlerzeilen weg.
- Widersprüchliche Zeilengrenzen, Handbuchzeile „Bericht“ und ein veraltetes Verkaufsbild korrigiert.

Die Spaltennamen wurden mit selbst gebauten Beispieldateien geprüft, **nicht mit echten Bankexporten**.

## Unabhängige Bewertung (durch einen separaten KI-Agenten, **vor** den obigen Korrekturen)
| Bereich | 0–10 | Begründung |
|---|---:|---|
| Performance | 8 | 500.000 Zeilen in der Engine in Sekunden, Speichern langsam |
| Speicher | 7 | Browser nicht gemessen |
| Funktionen | 7 | Bankdaten fließen nicht in Buchungstabellen und Gesundheitskennzahlen |
| Rechenkorrektheit | 7 | Stichproben stimmen; Importfehler (behoben) |
| Bedienung | 4 | manuelles Einfügen, zwei Importwege |
| Design | 7 | einige Screenshots klein |
| Kompatibilität | 3 | Excel nie getestet |
| Sicherheit | 7 | kein externes Audit |
| Wartbarkeit | 6 | dichter Code, V4-Weg bleibt |
| Dokumentation | 5 | Widersprüche (behoben), Platzhalter |
| Marketing | 5 | ehrlich gekennzeichnete Bilder, ein veraltetes Bild (ersetzt) |
| Preis-Leistung | 6 | keine Marktvalidierung |
| Verkaufsreife | 2 | Excel ungetestet, Platzhalter |

Die Werte wurden nach den Korrekturen nicht neu bewertet.

## Sicherheit
Bandit ohne mittlere oder hohe Funde, detect-secrets ohne Funde, Ruff mit Stilhinweisen, pip-audit: ein Fund in Pillow (nur Build, keine korrigierte Version). Kein Virenscan. Details: [Sicherheitsbericht](../19_SECURITY_AUDIT/SECURITY_REPORT.md). **Das Repository ist öffentlich und enthält die bezahlten Pakete** (Entscheidung des Inhabers); Empfehlung: privat stellen.

## Kompatibilität
Excel für Windows und Mac, Excel Online, Google Sheets, Numbers: nicht getestet. LibreOffice 24.2: berechnet und dargestellt. Import-Assistent: Chromium getestet; Edge, Firefox, Safari nicht. High-Performance-Edition: bewusst [nicht gebaut](../23_HIGH_PERFORMANCE_EDITION/ENTSCHEIDUNG.md).

## Bekannte Schwächen
- Bankdaten werden nicht automatisch in Einnahmen und Ausgaben gebucht.
- Übernahme per Kopieren und Einfügen; in Excel noch nicht erprobt.
- Kunden-ZIPs enthalten keine Lizenzdatei und Platzhalter für Anbieterdaten.
- Videos ohne Ton.

## Preise und Vertrieb (Vorschlag, Hypothese)
Lite kostenlos · Basic 14,99 EUR · Professional 39,99 EUR · Ultimate 79,99 EUR. Grundlage sind nicht verifizierte Suchauszüge. Strategie: Lite als Einstieg, Upgrade-Kampagne, Marketingplan im Master-Paket unter `07_MARKETING_AND_SEO`.

## Aufgaben für den Verkäufer, in dieser Reihenfolge
1. Excel-Testpaket (`17_EXCEL_COMPATIBILITY_TESTS`) in deutschem und englischem Excel ausführen, besonders das Einfügen.
2. Echte, anonymisierte Exporte der eigenen Zielbanken testen.
3. Rechtstexte prüfen lassen, Anbieterdaten und Support-Kontakt eintragen, Lizenz beilegen, neu bauen.
4. 3 bis 5 Nutzertests ([Testplan](../21_USER_TESTING/TESTPLAN.md)).
5. Repository privat stellen, Preise und Markenname entscheiden, Testkauf, erst dann veröffentlichen.

Ausgangslage: [Ist-Analyse V4](IST_ANALYSE_V4.md). V4 bleibt im Git-Commit `5380bba` erhalten (der Tag `v4.0.0-final` ließ sich nicht hochladen).
