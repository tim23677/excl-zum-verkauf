# Leistungsbericht V6: Import-Engine V5 gegen V6

Gemessen am 2026-12-22 mit `12_SOURCE_CODE/src/tests/bench_import.js`: Node 22.24.0, Intel Xeon 2,30 GHz, 2 Kerne, 7 GB RAM, ein Prozess je Version und Größe, 5 Läufe (ab 250.000 Zeilen 3). Synthetische CSV. Angaben: Median (min–max) in ms. Rohdaten: `results_v6_import.jsonl`.

**Ergebnis: V6 ist beim Import langsamer als V5** und braucht etwas mehr Speicher, weil zusätzliche Prüfungen laufen (Währung, Gebühren, Status, Salden, Transaktions-IDs, defekte Anführungszeichen).

| Zeilen | Dateigröße MB | Import V5 | Import V6 | TSV V5 | TSV V6 | XLSX V5 | XLSX V6 | Summe Median V5 → V6 | Peak RAM MB V5 → V6 | CPU/Wall V6 |
|---|---|---|---|---|---|---|---|---|---|---|
| 100 | 0.00 | 0.8 (0.5–3) | 1.9 (0.9–6.3) | 0.2 (0.1–0.4) | 0.2 (0.1–0.4) | 6.5 (4–36.9) | 6.6 (3.9–34.2) | 8 → 9 (+16 %) | 58 → 59 | 1.24 |
| 1.000 | 0.05 | 6.8 (3.1–12) | 13.3 (4–17.9) | 1.7 (1.2–3.5) | 1.5 (1.3–2.6) | 22.9 (17.5–59.9) | 30.1 (20.3–58.4) | 32 → 45 (+43 %) | 85 → 95 | 1.25 |
| 10.000 | 0.49 | 45.1 (39.3–65.6) | 69.8 (52.6–92.3) | 12.5 (10.2–16.3) | 14 (11.8–20.4) | 164.9 (141.9–222.7) | 158.9 (138.9–200.1) | 225 → 245 (+9 %) | 234 → 238 | 1.34 |
| 25.000 | 1.24 | 114.4 (110.4–179.8) | 141.4 (128.2–210.7) | 27.8 (25.7–33) | 31.4 (26–34.3) | 404.2 (384.3–486.4) | 407.9 (392.8–506.9) | 553 → 587 (+6 %) | 343 → 414 | 1.28 |
| 50.000 | 2.48 | 219.7 (210.6–285.3) | 289.2 (267.8–322) | 48.3 (45.7–50.5) | 56.4 (53–61.6) | 869 (830.1–938.7) | 915.3 (848.5–982.6) | 1150 → 1274 (+11 %) | 482 → 564 | 1.25 |
| 100.000 | 4.98 | 473.8 (391.1–506) | 574.7 (481.1–664.9) | 95.3 (83.8–99.7) | 106.2 (96.2–112.4) | 1667.1 (1561.1–1958.2) | 1891.7 (1672.7–1979.8) | 2286 → 2660 (+16 %) | 838 → 965 | 1.26 |
| 250.000 | 12.61 | 1272.9 (1248.5–1345.3) | 1589.8 (1508.2–1747.7) | 230.7 (213.6–311.9) | 257.9 (255.9–356.3) | 4680.3 (4678–5251.3) | 5142.7 (5087.2–5223.5) | 6273 → 7069 (+13 %) | 1744 → 1813 | 1.26 |
| 500.000 | 25.33 | 2333.8 (2315.6–2482.8) | 2603.9 (2574–3169.4) | 468.8 (450.4–766.9) | 503.7 (478.4–853) | 9266.8 (8633.3–9569.2) | 9482.6 (8577.9–9509.5) | 12295 → 12887 (+5 %) | 3125 → 3422 | 1.25 |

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
| 10.000 | 0,4–0,5 s | 39–56 ms |
| 100.000 | 1,0–1,1 s | 139–157 ms |
| 500.000 | 3,3–4,0 s | 709–933 ms |

Bei 500.000 Zeilen stockt die Oberfläche also knapp eine Sekunde (Übergabe der Ergebnisse und Aufbau der Ansicht).

## Nicht gemessen
- Microsoft Excel (nicht verfügbar)
- Dubletten- und Kategorisierungszeit einzeln (in „Einlesen und kategorisieren“ enthalten)
- Arbeitsmappe mit 500.000 Bankzeilen
- Vergleich mit V4: V4 enthält keinen Import-Assistenten.

Bei 500.000 Zeilen belegt die Engine in Node über 3 GB. Auf schwächeren Rechnern kann ein Browser dabei abbrechen; das wurde nicht geprüft.
