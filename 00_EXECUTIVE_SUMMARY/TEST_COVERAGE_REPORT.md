# Tests und Abdeckung

Stand 23.12.2026, Version 6.1.0, vollständiger Build.

| Prüfung | Ergebnis |
|---|---|
| Node: Zuordnung, Sitzung, Datensicherheit, Grenzwerte | 79 bestanden, 0 fehlgeschlagen |
| pytest: Mappen, Übernahme, Umzug, Importregeln, Browser in drei Engines | 636 bestanden, 0 fehlgeschlagen |
| Regressionssuite gegen unabhängige Rechnung | 248 bestanden, 0 fehlgeschlagen |
| Neuberechnung aller Mappen | 339.410 Zellen, 0 Abweichungen |
| Excel-Engine von Microsoft 365 | 19 Mappen, 0 Abweichungen |

## Abdeckung des Import-Assistenten

Gemessen über Node-Tests, Übernahme-, Umzugs- und Differenztests. Oberfläche (`ui.js`) und Texte sind nicht enthalten; sie werden im Browser geprüft, aber nicht gemessen.

| Modul | Zeilen | Zweige |
|---|---:|---:|
| engine.js (Regeln, Dubletten, Beträge) | 98,7 % | 97,0 % |
| parse.js (Lesen von Zahlen und Daten) | 99,7 % | 98,4 % |
| session.js (Übernahme) | 99,8 % | 88,8 % |
| match.js (Zuordnung) | 99,6 % | 93,9 % |
| xlsx.js (Mappe lesen und schreiben) | 99,7 % | 85,1 % |
| formats.js (CAMT, MT940, OFX) | 96,2 % | 83,5 % |
| migrate.js (Umzug) | 90,6 % | 87,3 % |
| export.js, worker.js | 99,4 % / 93,5 % | 85,6 % / 86,7 % |
| **gesamt** | **98,5 %** | **90,4 %** |

Ziel im Auftrag für kritische Module: 98 % der Zeilen und 95 % der Zweige. **Zeilen:** erreicht in engine, parse, session, match und xlsx, nicht in formats und migrate. **Zweige:** erreicht nur in engine und parse.

## Mutationstest

160 kleine Fehler wurden in Kopien des Codes eingebaut. **128 fielen auf (80 %).** Mindestens 9 der 32 übrigen ändern nichts am Verhalten oder nur Anzeige und Meldungstext; ohne sie sind es 85 %. **Das Ziel von 95 % ist nicht erreicht.**

Vor den neuen Tests waren es 118 von 160 (74 %). Die Stichproben sind verschieden, weil sich der Code geändert hat. Der Test umfasst die schnellen Tests und den Differenztest, nicht die Übernahme- und Browsertests; ein Teil der übrigen Fehler fiele dort auf, das wurde nicht einzeln geprüft. Liste: `10_QUALITY_ASSURANCE/mutation_engine_v61.json`.

## Nicht getestet

Excel für Windows und Mac, Safari und Edge, Screenreader, echte Bankdateien, echte Nutzer.

## Zusätzliche Werkzeuge aus `24_DEV_TOOLS`

Ausgeführt am 23.12.2026 mit 6.1.0:

| Prüfung | Ergebnis |
|---|---|
| Dateiformat mit dem Open XML SDK von Microsoft | 46 Mappen, 0 Befunde |
| Fremde Beispielauszüge und unabhängiger MT940-Leser | 33 bestanden |
| Zufallstests mit fast-check | 6 Regeln, je 2.000 Fälle, bestanden |
| Barrierefreiheit mit axe-core, zwei Sprachen, hell und dunkel | 16 bestanden, keine Ausnahme mehr |
| Sicherheit der Workflows mit zizmor | 0 Befunde |
| StrykerJS, nur die neuen Stellen in `formats.js` | 93 % der eingebauten Fehler gefunden |

Der Formattest ersetzt Excel nicht: Er meldet auch bei der Ultimate-Demo von 6.0.0 keinen Befund, die Excel als beschädigt ablehnt. StrykerJS über die ganze Import-Engine wurde nicht ausgeführt; dafür läuft der Workflow „Dev tools“ sonntags. Abdeckung und eigener Mutationstest weiter oben wurden vor der Erweiterung der Bankformate gemessen.
