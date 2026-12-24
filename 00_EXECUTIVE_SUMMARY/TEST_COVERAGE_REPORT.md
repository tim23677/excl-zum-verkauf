# Tests und Abdeckung

Stand 23.12.2026, Version 6.2.0, vollständiger Build.

| Prüfung | Ergebnis |
|---|---|
| Node: Zuordnung, Sitzung, Datensicherheit, Grenzwerte, Dateien | 158 bestanden, 0 fehlgeschlagen |
| pytest: Mappen, Übernahme, Umzug, Importregeln, Browser in drei Engines | 682 bestanden, 0 fehlgeschlagen |
| Regressionssuite gegen unabhängige Rechnung | 248 bestanden, 0 fehlgeschlagen |
| Neuberechnung aller Mappen | 340.842 Zellen, 0 Abweichungen |
| Excel-Engine von Microsoft 365 | 19 Mappen, 0 Abweichungen |

## Abdeckung des Import-Assistenten

Gemessen mit c8 über Node-, Übernahme-, Umzugs- und Differenztests.

| Modul | Zeilen | Zweige |
|---|---:|---:|
| engine.js (Regeln, Dubletten, Beträge) | 99,8 % | 98,6 % |
| parse.js (Lesen von Zahlen und Daten) | 99,7 % | 98,8 % |
| formats.js (CAMT, MT940, OFX) | 99,7 % | 96,2 % |
| match.js (Zuordnung) | 99,8 % | 97,0 % |
| xlsx.js (Mappe lesen und schreiben) | 99,8 % | 97,3 % |
| session.js (Übernahme) | 99,8 % | 90,7 % |
| migrate.js (Umzug) | 98,5 % | 90,9 % |
| export.js | 99,4 % | 89,7 % |
| worker.js | 93,5 % | 89,6 % |
| **gesamt** | **99,6 %** | **95,4 %** |

Ziele 98 % und 95 %: insgesamt erreicht. Unter 95 % der Zweige liegen einzeln noch session, migrate, export und worker. **Oberfläche (`ui.js`) und Texte sind nicht enthalten**; sie werden im Browser geprüft, aber nicht gemessen.

Der [Mutationstest](MUTATION_TEST_REPORT.md) zeigt, dass Abdeckung allein wenig beweist: Dort wurden 86 % der eingebauten Fehler bemerkt.

## Zusätzliche Werkzeuge aus `24_DEV_TOOLS`

| Prüfung | Ergebnis |
|---|---|
| Dateiformat mit dem Open XML SDK von Microsoft | 46 Mappen, 0 Befunde |
| Fremde Beispielauszüge und unabhängiger MT940-Leser | 33 bestanden |
| Zufallstests mit fast-check | bestanden |
| Barrierefreiheit mit axe-core, zwei Sprachen, hell und dunkel | 16 bestanden |
| Assistent in Chromium, Firefox und WebKit | je 34 bestanden |
| Sicherheit der Workflows mit zizmor | 0 Befunde |
| StrykerJS über die ganze Import-Engine | nicht ausgeführt |

Der Formattest ersetzt Excel nicht: Er meldet auch bei der Ultimate-Demo von 6.0.0 keinen Befund, die Excel als beschädigt ablehnt.

## Nicht getestet

Excel für Windows und Mac, Safari und Edge, Screenreader, echte Bankdateien, echte Nutzer.
