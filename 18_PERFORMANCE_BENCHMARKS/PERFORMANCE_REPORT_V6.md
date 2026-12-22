# Leistungsbericht V6: Import-Engine V5 gegen V6

Gemessen am 2026-12-22 mit `12_SOURCE_CODE/src/tests/bench_import.js`: Node 22.24.0, Intel Xeon 2,30 GHz, 2 Kerne, 7 GB RAM, ein Prozess je Version und Größe, 5 Läufe (ab 250.000 Zeilen 3). Synthetische CSV. Angaben: Median (min–max) in ms. Rohdaten: `results_v6_import.jsonl`.

**Ergebnis:** Der Import-Schritt selbst ist bei V6 meist langsamer als bei V5, weil zusätzliche Prüfungen laufen. In der Gesamtzeit liegen beide je nach Größe zwischen -17 % und +21 % (Einzelwerte streuen stark); der Speicherbedarf ist bei V6 etwas höher.

| Zeilen | Dateigröße MB | Import V5 | Import V6 | TSV V5 | TSV V6 | XLSX V5 | XLSX V6 | Summe Median V5 → V6 | Peak RAM MB V5 → V6 | CPU/Wall V6 |
|---|---|---|---|---|---|---|---|---|---|---|
| 100 | 0.00 | 0.6 (0.5–3.6) | 1.3 (0.7–5.8) | 0.1 (0.1–0.4) | 0.2 (0.1–0.4) | 10.1 (3.7–35.4) | 7.4 (4.8–28.3) | 11 → 9 (-17 %) | 58 → 62 | 1.2 |
| 1.000 | 0.05 | 7.1 (2.8–8.6) | 9 (5–13.3) | 1.3 (0.6–1.8) | 2 (1.1–4.1) | 20.7 (17.1–46.8) | 21.4 (16.5–51.1) | 29 → 33 (+11 %) | 85 → 96 | 1.44 |
| 10.000 | 0.49 | 54.2 (48.4–70.1) | 67.7 (64.7–82.9) | 15.7 (14.4–20.3) | 20.2 (15.3–30) | 167 (147.3–218.2) | 165.2 (154.2–208.7) | 240 → 256 (+7 %) | 210 → 309 | 1.33 |
| 25.000 | 1.24 | 105.5 (93.2–174.8) | 133.5 (119.9–227.6) | 26.2 (22.4–48.1) | 29.8 (27.1–56.7) | 378.7 (366.4–490.9) | 380.9 (343.6–503) | 517 → 550 (+6 %) | 339 → 399 | 1.27 |
| 50.000 | 2.48 | 238.5 (191–260.3) | 357.3 (233.6–411.4) | 47 (40.6–59.8) | 78.8 (54.5–91.5) | 892.6 (769.4–1030.4) | 992.4 (928.6–1238.6) | 1194 → 1445 (+21 %) | 483 → 525 | 1.25 |
| 100.000 | 4.98 | 586 (399.5–593.8) | 514.6 (465.6–557.2) | 108.9 (83.3–136.9) | 107.8 (94–132.3) | 1732.5 (1615.9–2110.2) | 1678.1 (1597.5–1808.4) | 2499 → 2379 (-5 %) | 855 → 869 | 1.2 |
| 250.000 | 12.61 | 1204.3 (1078.2–1303.4) | 1421.7 (1369.7–1478) | 222 (216.1–228.3) | 289 (278–308.8) | 4554.8 (4186.2–4746.8) | 4424.8 (4358.6–4992) | 6068 → 6202 (+2 %) | 1744 → 1797 | 1.2 |
| 500.000 | 25.33 | 2718.5 (2350.6–2796.9) | 3162.8 (3112.5–3409.3) | 581 (437.4–793.4) | 637.5 (583.4–649.7) | 10918.2 (10847.4–12093.3) | 10286 (10111.1–11393.9) | 14599 → 14400 (-1 %) | 3133 → 3231 | 1.25 |

## Arbeitsmappe Professional mit Bankdaten (LibreOffice 24.2, Median aus 3 Läufen)
Rohdaten: results_v6_workbook.jsonl · Werkzeug: bench.py --version v6

| Bankzeilen | Dateigröße | Öffnen | Neu berechnen | Eingabe ändern | Speichern | Speicher (Spitze) |
|---:|---:|---:|---:|---:|---:|---:|
| 1.000 | 0,2 MB | 0,96 s | 0,18 s | 0,02 s | 1,1 s | 464 MB |
| 10.000 | 0,6 MB | 0,99 s | 0,26 s | 0,06 s | 1,6 s | 489 MB |
| 100.000 | 4,3 MB | 2,7 s | 0,85 s | 0,51 s | 7,7 s | 689 MB |

Gemessen in LibreOffice, **nicht** in Excel. 500.000 Zeilen in der Arbeitsmappe wurden nicht gemessen.

## Reaktionsfähigkeit des Import-Assistenten (headless Chromium, 3 Läufe)
Längste Pause zwischen zwei Bildaktualisierungen während der Verarbeitung; Rohdaten: results_v6_ui.jsonl · Werkzeug: ui_resp.py

| Zeilen | Gesamtdauer | längste Pause |
|---:|---:|---:|
| 10.000 | 0,45–0,54 s | 44–61 ms |
| 100.000 | 1,1 s | 141–155 ms |
| 500.000 | 3,6–4,3 s | 697–762 ms |

Bei 500.000 Zeilen stockt die Oberfläche also knapp eine Sekunde (Übergabe der Ergebnisse und Aufbau der Ansicht).

## Nicht gemessen
- Microsoft Excel (nicht verfügbar)
- Dubletten- und Kategorisierungszeit einzeln (in „Einlesen und kategorisieren“ enthalten)
- Arbeitsmappe mit 500.000 Bankzeilen
- Vergleich mit V4: V4 enthält keinen Import-Assistenten.

Bei 500.000 Zeilen belegt die Engine in Node über 3 GB. Auf schwächeren Rechnern kann ein Browser dabei abbrechen; das wurde nicht geprüft.
