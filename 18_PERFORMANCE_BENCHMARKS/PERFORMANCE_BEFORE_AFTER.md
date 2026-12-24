# Leistung vorher und nachher (6.1.0 gegen 6.2.0)

Gemessen mit `bench_v62.py`: gleicher Rechner, gleiche Dateien, Läufe im Wechsel, Median (ungünstige Fälle ab 50.000 Zeilen ein Lauf, darunter drei; üblicher Weg drei, ab 500.000 zwei, bei 1.000.000 einer). Rohdaten: `results_v62.jsonl`.
Gemessen mit Node, nicht im Browser und nicht in Excel. Umgebung: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 Kerne, 8023 MB, Node v22.24.0.
„nicht fertig“: ein Lauf brauchte mehr als 120 Sekunden oder brach ab; größere Dateien wurden für diese Version dann nicht mehr gemessen.

## Ungünstigste Fälle (viele gleiche Beträge am selben Tag)

### Gleicher Tag und Betrag, andere Namen (gegen bekannte Umsätze), Sekunden

| Zeilen | 6.1.0 | 6.2.0 | Änderung |
|---:|---:|---:|---:|
| 1.000 | 0,06 | 0,02 | -60 % |
| 3.000 | 0,31 | 0,05 | -84 % |
| 6.000 | 1,11 | 0,08 | -92 % |
| 12.000 | 5,11 | 0,16 | -97 % |
| 50.000 | 81,06 | 0,47 | -99 % |
| 100.000 | nicht fertig | 0,83 | – |
| 250.000 | nicht fertig | 2,08 | – |
| 500.000 | nicht fertig | 4,14 | – |
| 1.000.000 | nicht fertig | 8,52 | – |

### Gleicher Tag und Betrag, andere Transaktions-ID (gegen bekannte Umsätze), Sekunden

| Zeilen | 6.1.0 | 6.2.0 | Änderung |
|---:|---:|---:|---:|
| 1.000 | 0,05 | 0,02 | -66 % |
| 3.000 | 0,36 | 0,04 | -90 % |
| 6.000 | 1,38 | 0,08 | -95 % |
| 12.000 | 5,54 | 0,14 | -98 % |
| 50.000 | 111,25 | 0,49 | -100 % |
| 100.000 | nicht fertig | 0,90 | – |
| 250.000 | nicht fertig | 2,44 | – |
| 500.000 | nicht fertig | 4,97 | – |
| 1.000.000 | nicht fertig | 10,49 | – |

### Gleicher Text, andere End-to-End-Referenz (in einer Datei), Sekunden

| Zeilen | 6.1.0 | 6.2.0 | Änderung |
|---:|---:|---:|---:|
| 1.000 | 0,07 | 0,01 | -83 % |
| 3.000 | 0,46 | 0,02 | -95 % |
| 6.000 | 2,13 | 0,04 | -98 % |
| 12.000 | 6,74 | 0,06 | -99 % |
| 50.000 | nicht fertig | 0,17 | – |
| 100.000 | nicht fertig | 0,35 | – |
| 250.000 | nicht fertig | 0,84 | – |
| 500.000 | nicht fertig | 1,43 | – |
| 1.000.000 | nicht fertig | 3,15 | – |

### Gleich hohe offene Rechnungen, Zuordnung über den Namen, Sekunden

| Zeilen | 6.1.0 | 6.2.0 | Änderung |
|---:|---:|---:|---:|
| 1.000 | 0,26 | 0,07 | -74 % |
| 3.000 | 1,85 | 0,17 | -91 % |
| 6.000 | 8,27 | 0,37 | -96 % |
| 12.000 | 41,28 | 0,62 | -99 % |
| 50.000 | nicht fertig | 2,29 | – |
| 100.000 | nicht fertig | 4,46 | – |
| 250.000 | nicht fertig | 14,73 | – |
| 500.000 | nicht fertig | 29,93 | – |
| 1.000.000 | nicht fertig | 66,72 | – |

## Üblicher Weg

### Einlesen, Prüfen und Abgleich mit verbundener Mappe, Sekunden

| Zeilen | 6.1.0 | 6.2.0 | Änderung |
|---:|---:|---:|---:|
| 100 | 0,01 | 0,01 | -2 % |
| 1.000 | 0,02 | 0,03 | 7 % |
| 5.000 | 0,11 | 0,11 | -8 % |
| 10.000 | 0,18 | 0,17 | -7 % |
| 50.000 | 0,63 | 0,57 | -11 % |
| 100.000 | 1,26 | 1,30 | 3 % |
| 250.000 | 3,11 | 2,80 | -10 % |
| 500.000 | 5,93 | 5,65 | -5 % |
| 1.000.000 | 12,85 | 12,42 | -3 % |

### Mappe schreiben und kontrollieren, Sekunden

| Zeilen | 6.1.0 | 6.2.0 | Änderung |
|---:|---:|---:|---:|
| 100 | 0,16 | 0,16 | 0 % |
| 1.000 | 0,19 | 0,19 | 1 % |
| 5.000 | 0,30 | 0,30 | 2 % |
| 10.000 | 0,45 | 0,40 | -11 % |
| 50.000 | 1,36 | 1,53 | 12 % |
| 100.000 | 3,28 | 3,22 | -2 % |
| 250.000 | 7,48 | 6,61 | -12 % |
| 500.000 | 14,25 | 14,81 | 4 % |
| 1.000.000 | 30,11 | 30,46 | 1 % |

### Höchster Arbeitsspeicher, MB

| Zeilen | 6.1.0 | 6.2.0 | Änderung |
|---:|---:|---:|---:|
| 100 | 96 | 101 | 5 % |
| 1.000 | 104 | 106 | 2 % |
| 5.000 | 119 | 122 | 3 % |
| 10.000 | 128 | 127 | -1 % |
| 50.000 | 204 | 198 | -3 % |
| 100.000 | 286 | 287 | 0 % |
| 250.000 | 572 | 563 | -2 % |
| 500.000 | 940 | 924 | -2 % |
| 1.000.000 | 1.587 | 1.600 | 1 % |

### Rechenzeit der CPU, Sekunden

| Zeilen | 6.1.0 | 6.2.0 | Änderung |
|---:|---:|---:|---:|
| 100 | 0,33 | 0,31 | -6 % |
| 1.000 | 0,39 | 0,42 | 8 % |
| 5.000 | 0,67 | 0,71 | 6 % |
| 10.000 | 0,93 | 0,85 | -9 % |
| 50.000 | 2,48 | 2,52 | 2 % |
| 100.000 | 5,34 | 5,26 | -1 % |
| 250.000 | 11,85 | 10,67 | -10 % |
| 500.000 | 22,58 | 23,48 | 4 % |
| 1.000.000 | 48,86 | 48,47 | -1 % |

### Größe der geschriebenen Mappe, KB

| Zeilen | 6.1.0 | 6.2.0 | Änderung |
|---:|---:|---:|---:|
| 100 | 210 | 210 | 0 % |
| 1.000 | 263 | 263 | 0 % |
| 5.000 | 501 | 501 | 0 % |
| 10.000 | 800 | 800 | 0 % |
| 50.000 | 3.213 | 3.213 | 0 % |
| 100.000 | 6.226 | 6.226 | 0 % |
| 250.000 | 15.296 | 15.296 | 0 % |
| 500.000 | 30.415 | 30.415 | 0 % |
| 1.000.000 | 60.648 | 60.648 | 0 % |

## Verschlechterungen über 5 %

- Einlesen bei 1.000 Zeilen: 7 % mehr
- Schreiben bei 50.000 Zeilen: 12 % mehr
- Arbeitsspeicher bei 100 Zeilen: 5 % mehr

Ob das Messschwankungen sind, ist nicht untersucht. Die benachbarten Größen zeigen diese Unterschiede nicht.
