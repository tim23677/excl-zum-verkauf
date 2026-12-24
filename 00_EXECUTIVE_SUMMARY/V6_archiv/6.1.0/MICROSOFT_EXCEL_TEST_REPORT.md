# Prüfung mit Microsoft Excel (Engine von Microsoft 365)

Stand 23.12.2026, Version 6.1.0. **Geprüft sind Öffnen und Berechnen mit dem Excel-Dienst von Microsoft 365. Nicht geprüft sind Excel für Windows und Mac, Eingabe, Auswahllisten, Blattschutz, Druck und das Aussehen der Diagramme.**

## Ergebnis

Alle 16 Mappen (vier Editionen, zwei Sprachen, leer und Demo) und drei Sonderfälle werden geöffnet und richtig berechnet: **66.213 Formelzellen und 8.691 Kennzahlen, 0 Abweichungen, 0 Fehlerwerte.**

| Mappe | Formelzellen | abweichend | Kennzahlen | abweichend | Urteil in Excel |
|---|---:|---:|---:|---:|---|
| Lite DE, leer | 363 | 0 | 91 | 0 | PASS |
| Lite DE, Demo | 609 | 0 | 91 | 0 | PASS |
| Lite EN, leer | 363 | 0 | 91 | 0 | PASS |
| Lite EN, Demo | 609 | 0 | 91 | 0 | PASS |
| Basic DE, leer | 619 | 0 | 106 | 0 | PASS |
| Basic DE, Demo | 1.682 | 0 | 262 | 0 | PASS |
| Basic EN, leer | 619 | 0 | 106 | 0 | PASS |
| Basic EN, Demo | 1.682 | 0 | 262 | 0 | PASS |
| Professional DE, leer | 1.819 | 0 | 176 | 0 | PASS |
| Professional DE, Demo | 4.829 | 0 | 501 | 0 | PASS |
| Professional EN, leer | 1.819 | 0 | 176 | 0 | PASS |
| Professional EN, Demo | 4.829 | 0 | 501 | 0 | PASS |
| Ultimate DE, leer | 3.063 | 0 | 236 | 0 | PASS |
| Ultimate DE, Demo | 6.592 | 0 | 725 | 0 | PASS |
| Ultimate EN, leer | 3.063 | 0 | 236 | 0 | PASS |
| Ultimate EN, Demo | 6.592 | 0 | 725 | 0 | PASS |
| Sonderfall: ungewöhnliche Kategorieregeln, Professional EN | 4.829 | 0 | 477 | 0 | PASS |
| Sonderfall: 325 Bankzeilen, Ultimate DE | 15.640 | 0 | 3.113 | 0 | PASS |
| Sonderfall: negativer Kassenbestand, Ultimate EN | 6.592 | 0 | 725 | 0 | PASS |

Formelzellen wurden mit LibreOffice verglichen, Kennzahlen mit einer unabhängigen Python-Rechnung. Rohdaten: `excel_engine_results.json`.

## So wurde geprüft

1. `excel_check.py` legt in einer Kopie der Mappe das Blatt `XL_Check` mit den Sollwerten an.
2. Alle gespeicherten Ergebnisse werden entfernt. Was danach zu sehen ist, hat Excel selbst gerechnet.
3. Die Datei wird in OneDrive gelegt und vom Excel-Dienst gelesen.

Die Auslieferungsdateien selbst enthalten `XL_Check` nicht. Nicht verglichen werden Zellen mit `FIXED`, weil Trennzeichen den Ländereinstellungen folgen, und die 30 Branchen-Beispiele. Diese entstehen aus denselben Formeln und werden mit LibreOffice und den Regeln aus `excel_rules.py` geprüft.

Vom Assistenten geschriebene Mappen: Eine Übernahme und ein Umzug von V5 nach Ultimate wurden vor den letzten Korrekturen am Assistenten geöffnet und auf 5 Blättern verglichen (2.374 Zellen, 0 Abweichungen). Nach diesen Korrekturen wurden sie mit LibreOffice, aber nicht noch einmal mit Excel geprüft.

## Was dabei gefunden wurde

| Fehler in 6.0.0 | Folge in Excel | LibreOffice |
|---|---|---|
| Namen `lst_Item` und `lst_Proj` doppelt | **alle Ultimate-Dateien als beschädigt gemeldet** | unauffällig |
| Beschriftung `+1` im Zahlenspeicher eines Diagramms | Datei als beschädigt gemeldet | unauffällig |
| `SUMPRODUCT(MAX(...SUBSTITUTE(Bereich)...))` im Bankimport | nur eine Regel ausgewertet, falsche Kategorien | richtig |

Alle drei sind behoben. `excel_rules.py` erkennt die ersten beiden seitdem in jedem Build.

## Noch zu tun

`README_EXCEL_TESTS.md` und `excel_test_protocol.csv` in einem Excel-Programm unter Windows oder Mac abarbeiten.
