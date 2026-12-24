# Prüfung mit Microsoft Excel (Engine von Microsoft 365)

Stand 23.12.2026, Version 6.2.0. **Geprüft sind Öffnen und Berechnen mit dem Excel-Dienst von Microsoft 365. Nicht geprüft sind Excel für Windows und Mac, Eingabe, Auswahllisten, Blattschutz, Druck und das Aussehen der Diagramme.**

## Ergebnis

Alle 16 Mappen (vier Editionen, zwei Sprachen, leer und Demo) und drei Sonderfälle werden geöffnet und richtig berechnet: **66.749 Formelzellen und 8.691 Kennzahlen, 0 Abweichungen, 0 Fehlerwerte.**

| Mappe | Formelzellen | abweichend | Kennzahlen | abweichend | Urteil in Excel |
|---|---:|---:|---:|---:|---|
| Lite DE, leer | 365 | 0 | 91 | 0 | PASS |
| Lite DE, Demo | 860 | 0 | 91 | 0 | PASS |
| Lite EN, leer | 365 | 0 | 91 | 0 | PASS |
| Lite EN, Demo | 860 | 0 | 91 | 0 | PASS |
| Basic DE, leer | 621 | 0 | 106 | 0 | PASS |
| Basic DE, Demo | 1.684 | 0 | 262 | 0 | PASS |
| Basic EN, leer | 621 | 0 | 106 | 0 | PASS |
| Basic EN, Demo | 1.684 | 0 | 262 | 0 | PASS |
| Professional DE, leer | 1.821 | 0 | 176 | 0 | PASS |
| Professional DE, Demo | 4.831 | 0 | 501 | 0 | PASS |
| Professional EN, leer | 1.821 | 0 | 176 | 0 | PASS |
| Professional EN, Demo | 4.831 | 0 | 501 | 0 | PASS |
| Ultimate DE, leer | 3.065 | 0 | 236 | 0 | PASS |
| Ultimate DE, Demo | 6.594 | 0 | 725 | 0 | PASS |
| Ultimate EN, leer | 3.065 | 0 | 236 | 0 | PASS |
| Ultimate EN, Demo | 6.594 | 0 | 725 | 0 | PASS |
| Sonderfall: ungewöhnliche Kategorieregeln, Professional EN | 4.831 | 0 | 477 | 0 | PASS |
| Sonderfall: 325 Bankzeilen, Ultimate DE | 15.642 | 0 | 3.113 | 0 | PASS |
| Sonderfall: negativer Kassenbestand, Ultimate EN | 6.594 | 0 | 725 | 0 | PASS |

Formelzellen wurden mit LibreOffice verglichen, Kennzahlen mit einer unabhängigen Python-Rechnung. Rohdaten: `excel_engine_results.json`. Die Datei enthält auch die Prüfsumme des Generators: Ändern sich Formeln nach der Prüfung, verweigert der Build das Packen.

## So wurde geprüft

1. `excel_check.py` legt in einer Kopie der Mappe das Blatt `XL_Check` mit den Sollwerten an.
2. Alle gespeicherten Ergebnisse werden entfernt. Was danach zu sehen ist, hat Excel selbst gerechnet.
3. Die Datei wird in OneDrive gelegt (Ordner `Optivance Business Control Pro V6.2/02_Excel-Pruefung`) und vom Excel-Dienst gelesen.

Die Auslieferungsdateien selbst enthalten `XL_Check` nicht. Nicht verglichen werden Zellen mit `FIXED`, weil Trennzeichen den Ländereinstellungen folgen, und die 30 Branchen-Beispiele. Vom Assistenten geschriebene Mappen wurden in 6.2.0 mit LibreOffice, nicht mit Excel geprüft; in 6.1.0 ergab eine Stichprobe mit Excel keine Abweichung.

## Frühere Funde

In 6.0.0 meldete Excel alle Ultimate-Dateien als beschädigt, und der Schnellimport zeigte falsche Kategorien. Beides ist seit 6.1.0 behoben, siehe `00_EXECUTIVE_SUMMARY/V6_archiv/6.1.0`.

## Noch zu tun

`README_EXCEL_TESTS.md` und `excel_test_protocol.csv` in einem Excel-Programm unter Windows oder Mac abarbeiten.
