# Leistungsbericht V5 gegen V6

Gemessen mit `bench_v6.py` auf einem Rechner mit denselben CSV-Dateien. Median, in Klammern Minimum bis Maximum. **Nicht mit Microsoft Excel gemessen**, sondern mit Node und LibreOffice.

Umgebung: Intel(R) Xeon(R) Processor @ 2.10GHz, 2 Kerne, 8023 MB RAM, Python 3.13.18, Node v22.24.0, LibreOffice 24.2.7.2 420(Build:2).

- **V5:** Stand Commit `f8505c9`. Umsätze gelangen dort nur über Kopieren und Einfügen ins Blatt „Bankdaten“; diese Handarbeit ist nicht enthalten. Das Blatt endet bei Zeile 500.005.
- **V6:** Der Assistent schreibt die Umsätze selbst in eine Kopie der Mappe und liest sie zur Kontrolle zurück. Je Zeile werden 18 statt der bisherigen Spalten geführt (Zuordnung, Referenzen, Konto).
- Bei 250.000 Zeilen gibt es zwei, darüber einen Durchlauf mit LibreOffice.

## Import und Prüfung (s)

| Zeilen | V5 | V6 | V6 gegen V5 |
|---:|---:|---:|---:|
| 100 | 0,00 | 0,01 | – |
| 10.000 | 0,11 | 0,10 | -14 % |

## Export für die Zwischenablage (s)

| Zeilen | V5 | V6 | V6 gegen V5 |
|---:|---:|---:|---:|
| 100 | 0,00 | 0,00 | – |
| 10.000 | 0,04 | 0,08 | +120 % |

## Arbeitsspeicher des Imports (MB)

| Zeilen | V5 | V6 | V6 gegen V5 |
|---:|---:|---:|---:|
| 100 | 37,00 | 39,00 | +5 % |
| 10.000 | 79,00 | 75,00 | -5 % |

## CPU-Zeit des Imports (s)

| Zeilen | V5 | V6 | V6 gegen V5 |
|---:|---:|---:|---:|
| 100 | 0,02 | 0,04 | +100 % |
| 10.000 | 0,16 | 0,20 | +25 % |

## Übernahme in die Mappe samt Kontrolllesen (s)

| Zeilen | V5 | V6 | V6 gegen V5 |
|---:|---:|---:|---:|
| 100 | – | 0,16 | – |
| 10.000 | – | 0,72 | – |

## Dateigröße der Mappe (MB)

| Zeilen | V5 | V6 | V6 gegen V5 |
|---:|---:|---:|---:|
| 100 | 0,18 | 0,21 | +17 % |
| 10.000 | 0,60 | 0,85 | +43 % |

## Mappe öffnen (s)

| Zeilen | V5 | V6 | V6 gegen V5 |
|---:|---:|---:|---:|
| 100 | 1,38 | 1,85 | +33 % |
| 10.000 | 1,63 | 1,79 | +10 % |

## Vollständige Neuberechnung (s)

| Zeilen | V5 | V6 | V6 gegen V5 |
|---:|---:|---:|---:|
| 100 | 0,07 | 0,09 | +40 % |
| 10.000 | 0,17 | 0,16 | -3 % |

## Eine Zelle ändern (s)

| Zeilen | V5 | V6 | V6 gegen V5 |
|---:|---:|---:|---:|
| 100 | 0,01 | 0,03 | +109 % |
| 10.000 | 0,07 | 0,10 | +35 % |

## Mappe speichern (s)

| Zeilen | V5 | V6 | V6 gegen V5 |
|---:|---:|---:|---:|
| 100 | 0,83 | 1,20 | +45 % |
| 10.000 | 3,64 | 3,91 | +8 % |

## Arbeitsspeicher LibreOffice (MB)

| Zeilen | V5 | V6 | V6 gegen V5 |
|---:|---:|---:|---:|
| 100 | 437 | 456 | +4 % |
| 10.000 | 496 | 500 | +1 % |

## CPU-Zeit LibreOffice (s)

| Zeilen | V5 | V6 | V6 gegen V5 |
|---:|---:|---:|---:|
| 100 | 2,21 | 3,17 | +43 % |
| 10.000 | 5,44 | 5,88 | +8 % |

## Gleiche Ergebnisse

Zeilenzahl, Fehler, Summe der Eingänge und Ausgänge sind in V5 und V6 bei allen Größen identisch.
