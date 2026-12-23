# Leistung vorher und nachher (6.1.0 gegen 6.2.0)

Gemessen mit `bench_v62.py`: gleicher Rechner, gleiche Dateien, Läufe im Wechsel, Median (ungünstige Fälle ab 50.000 Zeilen ein Lauf, darunter drei; üblicher Weg drei, ab 500.000 zwei, bei 1.000.000 einer). Rohdaten: `results_v62.jsonl`.
Gemessen mit Node, nicht im Browser und nicht in Excel. Umgebung: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 Kerne, 8023 MB, Node v22.24.0.
„nicht fertig“: ein Lauf brauchte mehr als 120 Sekunden oder brach ab; größere Dateien wurden für diese Version dann nicht mehr gemessen.

## Ungünstigste Fälle (viele gleiche Beträge am selben Tag)

### Gleicher Tag und Betrag, andere Namen (gegen bekannte Umsätze), Sekunden

| Zeilen | 6.1.0 | 6.2.0 | Änderung |
|---:|---:|---:|---:|
| 1.000 | 0,05 | 0,02 | -61 % |
| 3.000 | 0,30 | 0,05 | -85 % |
| 6.000 | 1,01 | 0,09 | -91 % |
| 12.000 | 4,91 | 0,15 | -97 % |
| 50.000 | 100,09 | 0,68 | -99 % |
| 100.000 | nicht fertig | 1,13 | – |
| 250.000 | nicht fertig | 2,83 | – |
| 500.000 | nicht fertig | 5,19 | – |
| 1.000.000 | nicht fertig | 10,66 | – |

### Gleicher Tag und Betrag, andere Transaktions-ID (gegen bekannte Umsätze), Sekunden

| Zeilen | 6.1.0 | 6.2.0 | Änderung |
|---:|---:|---:|---:|
| 1.000 | 0,07 | 0,03 | -60 % |
| 3.000 | 0,46 | 0,07 | -86 % |
| 6.000 | 2,14 | 0,15 | -93 % |
| 12.000 | 7,23 | 0,25 | -97 % |
| 50.000 | nicht fertig | 0,66 | – |
| 100.000 | nicht fertig | 1,21 | – |
| 250.000 | nicht fertig | 3,17 | – |
| 500.000 | nicht fertig | 6,68 | – |
| 1.000.000 | nicht fertig | 13,65 | – |

### Gleicher Text, andere End-to-End-Referenz (in einer Datei), Sekunden

| Zeilen | 6.1.0 | 6.2.0 | Änderung |
|---:|---:|---:|---:|
| 1.000 | 0,06 | 0,01 | -75 % |
| 3.000 | 0,40 | 0,03 | -92 % |
| 6.000 | 2,22 | 0,08 | -96 % |
| 12.000 | 7,59 | 0,09 | -99 % |
| 50.000 | nicht fertig | 0,34 | – |
| 100.000 | nicht fertig | 0,46 | – |
| 250.000 | nicht fertig | 1,12 | – |
| 500.000 | nicht fertig | 1,93 | – |
| 1.000.000 | nicht fertig | 4,09 | – |

### Gleich hohe offene Rechnungen, Zuordnung über den Namen, Sekunden

| Zeilen | 6.1.0 | 6.2.0 | Änderung |
|---:|---:|---:|---:|
| 1.000 | 0,30 | 0,12 | -60 % |
| 3.000 | 2,52 | 0,30 | -88 % |
| 6.000 | 9,80 | 0,53 | -95 % |
| 12.000 | 45,79 | 0,52 | -99 % |
| 50.000 | nicht fertig | 2,46 | – |
| 100.000 | nicht fertig | 5,39 | – |
| 250.000 | nicht fertig | 16,89 | – |
| 500.000 | nicht fertig | 35,40 | – |
| 1.000.000 | nicht fertig | 85,08 | – |

## Üblicher Weg

### Einlesen, Prüfen und Abgleich mit verbundener Mappe, Sekunden

| Zeilen | 6.1.0 | 6.2.0 | Änderung |
|---:|---:|---:|---:|
| 100 | 0,01 | 0,01 | -21 % |
| 1.000 | 0,03 | 0,03 | 0 % |
| 5.000 | 0,13 | 0,12 | -4 % |
| 10.000 | 0,21 | 0,20 | -5 % |
| 50.000 | 0,75 | 0,61 | -19 % |
| 100.000 | 1,30 | 1,41 | 9 % |
| 250.000 | 3,50 | 3,41 | -3 % |
| 500.000 | 6,84 | 6,40 | -6 % |
| 1.000.000 | 14,36 | 12,77 | -11 % |

### Mappe schreiben und kontrollieren, Sekunden

| Zeilen | 6.1.0 | 6.2.0 | Änderung |
|---:|---:|---:|---:|
| 100 | 0,20 | 0,21 | 2 % |
| 1.000 | 0,24 | 0,24 | -1 % |
| 5.000 | 0,38 | 0,37 | -4 % |
| 10.000 | 0,52 | 0,51 | -1 % |
| 50.000 | 1,86 | 1,78 | -5 % |
| 100.000 | 3,42 | 3,39 | -1 % |
| 250.000 | 8,39 | 8,23 | -2 % |
| 500.000 | 16,56 | 18,37 | 11 % |
| 1.000.000 | 35,61 | 34,71 | -3 % |

### Höchster Arbeitsspeicher, MB

| Zeilen | 6.1.0 | 6.2.0 | Änderung |
|---:|---:|---:|---:|
| 100 | 96 | 102 | 6 % |
| 1.000 | 105 | 105 | 0 % |
| 5.000 | 118 | 118 | 0 % |
| 10.000 | 128 | 125 | -2 % |
| 50.000 | 197 | 202 | 3 % |
| 100.000 | 286 | 284 | -1 % |
| 250.000 | 558 | 556 | -0 % |
| 500.000 | 956 | 916 | -4 % |
| 1.000.000 | 1.490 | 1.482 | -1 % |

### Rechenzeit der CPU, Sekunden

| Zeilen | 6.1.0 | 6.2.0 | Änderung |
|---:|---:|---:|---:|
| 100 | 0,42 | 0,42 | 0 % |
| 1.000 | 0,52 | 0,49 | -6 % |
| 5.000 | 0,81 | 0,81 | 0 % |
| 10.000 | 1,12 | 1,07 | -4 % |
| 50.000 | 3,21 | 2,93 | -9 % |
| 100.000 | 5,54 | 5,44 | -2 % |
| 250.000 | 13,12 | 13,22 | 1 % |
| 500.000 | 25,98 | 27,58 | 6 % |
| 1.000.000 | 56,98 | 52,02 | -9 % |

### Größe der geschriebenen Mappe, KB

| Zeilen | 6.1.0 | 6.2.0 | Änderung |
|---:|---:|---:|---:|
| 100 | 210 | 210 | 0 % |
| 1.000 | 263 | 263 | 0 % |
| 5.000 | 501 | 501 | 0 % |
| 10.000 | 800 | 800 | 0 % |
| 50.000 | 3.213 | 3.213 | 0 % |
| 100.000 | 6.227 | 6.227 | 0 % |
| 250.000 | 15.296 | 15.296 | 0 % |
| 500.000 | 30.415 | 30.415 | 0 % |
| 1.000.000 | 60.648 | 60.648 | 0 % |

## Verschlechterungen über 5 %

- Einlesen bei 100.000 Zeilen: 9 % mehr
- Schreiben bei 500.000 Zeilen: 11 % mehr
- Arbeitsspeicher bei 100 Zeilen: 6 % mehr

Ob das Messschwankungen sind, ist nicht untersucht. Die benachbarten Größen zeigen diese Unterschiede nicht.
