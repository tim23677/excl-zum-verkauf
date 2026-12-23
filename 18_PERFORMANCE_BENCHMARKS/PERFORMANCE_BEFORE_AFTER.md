# Leistung vorher und nachher (6.0.0 gegen 6.1.0)

Gemessen mit `bench_v61.py`: gleicher Rechner, gleiche CSV-Dateien, gleiche Mappe, Läufe im Wechsel. Median aus drei Läufen, ab 500.000 Zeilen zwei, bei 1.000.000 einer. Messwerte: `results_v61.jsonl`.
Gemessen mit Node, nicht im Browser und nicht in Excel. Umgebung: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 Kerne, Node v22.24.0.

## Einlesen, Prüfen und Abgleich mit verbundener Mappe (s)

| Zeilen | 6.0.0 | 6.1.0 | Änderung |
|---:|---:|---:|---:|
| 100 | 0,01 | 0,01 | -3 % |
| 1.000 | 0,03 | 0,03 | +18 % |
| 5.000 | 0,11 | 0,12 | +11 % |
| 10.000 | 0,20 | 0,18 | -8 % |
| 50.000 | 0,60 | 0,54 | -10 % |
| 100.000 | 1,27 | 1,28 | +1 % |
| 250.000 | 3,44 | 3,00 | -13 % |
| 500.000 | 9,23 | 6,87 | -26 % |
| 1.000.000 | 17,83 | 12,57 | -29 % |

## Mappe schreiben und kontrollieren (s)

| Zeilen | 6.0.0 | 6.1.0 | Änderung |
|---:|---:|---:|---:|
| 100 | 0,16 | 0,16 | -2 % |
| 1.000 | 0,20 | 0,21 | +7 % |
| 5.000 | 0,39 | 0,29 | -26 % |
| 10.000 | 0,48 | 0,39 | -18 % |
| 50.000 | 1,75 | 1,29 | -26 % |
| 100.000 | 4,05 | 3,43 | -15 % |
| 250.000 | 13,09 | 8,23 | -37 % |
| 500.000 | 37,94 | 16,98 | -55 % |
| 1.000.000 | 99,31 | 29,23 | -71 % |

## Höchster Arbeitsspeicher des ganzen Wegs (MB)

| Zeilen | 6.0.0 | 6.1.0 | Änderung |
|---:|---:|---:|---:|
| 100 | 84 | 99 | +18 % |
| 1.000 | 110 | 105 | -5 % |
| 5.000 | 134 | 118 | -12 % |
| 10.000 | 164 | 128 | -22 % |
| 50.000 | 419 | 201 | -52 % |
| 100.000 | 709 | 287 | -60 % |
| 250.000 | 1.416 | 569 | -60 % |
| 500.000 | 2.710 | 848 | -69 % |
| 1.000.000 | 5.393 | 1.666 | -69 % |

## Größe der geschriebenen Mappe (KB)

| Zeilen | 6.0.0 | 6.1.0 | Änderung |
|---:|---:|---:|---:|
| 100 | 211 | 211 | -0 % |
| 1.000 | 268 | 264 | -1 % |
| 5.000 | 519 | 502 | -3 % |
| 10.000 | 833 | 800 | -4 % |
| 50.000 | 3.348 | 3.214 | -4 % |
| 100.000 | 6.487 | 6.227 | -4 % |
| 250.000 | 15.899 | 15.297 | -4 % |
| 500.000 | 31.593 | 30.416 | -4 % |
| 1.000.000 | 62.967 | 60.649 | -4 % |

## Ziele

| Ziel | Ergebnis bei 100.000 / 250.000 / 500.000 / 1.000.000 Zeilen |
|---|---|
| Große Daten mindestens 30 % schneller (ganzer Weg) | -11 % / -32 % / -49 % / -64 % |
| Mindestens 40 % weniger Arbeitsspeicher | -60 % / -60 % / -69 % / -69 % |
| Mindestens 25 % kleinere Mappen | -4 % / -4 % / -4 % / -4 %. **Nicht erreicht.** Der größte Teil der Datei sind die Umsätze selbst; Felder wegzulassen würde Nachweise kosten. |

Öffnen, Berechnen und Speichern in LibreOffice sind bei 100.000 Zeilen gegenüber der alten Version nicht messbar schneller (Laden 5,0–5,6 s gegen 4,8–4,9 s, Speichern 23,9–26,3 s gegen 26,6–27,2 s). In Excel wurde keine Zeit gemessen.
