# Architekturentscheidung V5

## Verglichene Wege
Bewertung aus Überlegung; **gemessen** wurden nur V4 (Formelweg) und die gewählte Lösung.

| Weg | Tempo bei großen Daten | Ohne Zusatzinstallation | Plattformen | Hier testbar | Entscheidung |
|---|---|---|---|---|---|
| A: XLSX mit optimierten Formeln | begrenzt, Formeln je Zeile bleiben | ja | alle | ja | nur als Schnellimport behalten |
| B: Wertetabelle und zentrale Auswertung | gut, Formelzahl konstant | ja | alle | ja | **gewählt** |
| C: Power Query | gut | ja, aber nicht in jeder Excel-Variante gleich | eingeschränkt | nein | verworfen |
| D: Lokales Werkzeug (Python, Polars, DuckDB) | sehr gut | nein | je Paket | ja | verworfen |
| E: Power Pivot | sehr gut | nur bestimmte Windows-Versionen | stark eingeschränkt | nein | verworfen |

## Gewählte Lösung
```
CSV -> Import-Assistent (eine HTML-Datei, läuft offline im Browser)
         Erkennung, Prüfung, Dubletten, Regeln, Fehlerprotokoll
    -> Kopieren (Werte)
    -> Blatt "Bankdaten" (keine Formeln je Zeile)
    -> "Bankauswertung" (SUMIFS), "Unternehmensgesundheit"
```
- Die Regeln des Imports stehen in `IMPORT_ENGINE_SPEC.md`.
- `engine.js` wird ausgeliefert, `reference_import.py` dient nur als Testorakel.
- Die HTML-Datei hat eine strenge Content-Security-Policy (`connect-src 'none'`, Skript-Hashes).

## Nachteile der Lösung
- Ein Zwischenschritt: kopieren und einfügen. Er ist in den Messwerten **nicht** enthalten und in Excel **nicht getestet**.
- Speichern großer Mappen bleibt langsam (100.000 Zeilen: 32,6 s in LibreOffice).
- Zwei Importwege (Assistent und Schnellimport) müssen erklärt werden.

## Abnahmekriterien und Ergebnis (LibreOffice, Median)
| Kriterium | Ziel | Gemessen | Erfüllt |
|---|---|---|---|
| Bis Ergebnis 1.000 | ≤ 0,5 s | 0,12 s | ja |
| 10.000 | ≤ 3 s | 0,35 s | ja |
| 25.000 | ≤ 8 s | 0,67 s | ja |
| 50.000 | ≤ 15 s | 1,04 s | ja |
| 100.000 | ≤ 30 s | 1,82 s | ja |
| 250.000 | ≤ 90 s | 4,14 s (1 Lauf) | ja |
| 500.000 Stresstest | ohne Abbruch | 9,03 s (1 Lauf) | ja |
| ≥ 90 % schneller | alle Größen | 10.000: 96 %, 25.000: 99 %, 1.000: 67 % | teilweise |
| ≥ 60 % weniger Spitzen-RAM | alle Größen | 25.000: 94 %, 10.000: 77 %, 1.000: 25 % | teilweise |
| Dashboard < 1 s | | nicht einzeln gemessen; Zelländerung bis 100.000 Zeilen < 1 s | offen |

Die RAM-Werte summieren RSS aller Prozesse und zählen geteilte Seiten teils doppelt. Details: `18_PERFORMANCE_BENCHMARKS`.
