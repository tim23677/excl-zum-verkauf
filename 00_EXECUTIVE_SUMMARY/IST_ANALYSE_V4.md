# Technischer Ist-Bericht V4 (Stand 2026-12-22)

V4 ist unverändert unter dem Git-Tag `v4.0.0-final` erhalten; die V4-ZIPs liegen weiter in `01_PAYHIP_CUSTOMER_PACKAGES`.

## Aufbau
- Generator in Python (XlsxWriter), native Excel-Tabellen, makrofrei.
- Editionen: Lite 7, Basic 12, Professional 27, Ultimate 43 Blätter.
- Prüfung: LibreOffice-Neuberechnung gegen unabhängige Python-Referenzen.

## Engpass: Bankimport
| Ursache | Wirkung |
|---|---|
| Rund 30 Formeln je Bankzeile | 754.217 Formelzellen bei 25.000 Zeilen (gemessen) |
| Dublettensuche mit MATCH über wachsende Bereiche | Aufwand wächst quadratisch |
| Regelzuordnung mit SUMPRODUCT je Zeile | Zeilen × Regeln |

Gemessen im Vergleichslauf (LibreOffice, 25.000 Zeilen, ein Lauf): Neuberechnung 62 s, Öffnen 48 s, eine Zelle ändern 52 s, Speichern 70 s, Speicher 8,8 GB (Summe RSS). Die im Auftrag genannten Werte (245 s, Abbruch bei 50.000) stammen aus dem früheren V4-Lasttest; bei 50.000 Zeilen wurde V4 jetzt nicht erneut gemessen.

## Weitere Befunde
- Kein CSV-Dateiimport; Daten wurden in gelbe Spalten eingefügt.
- Keine Meldung bei falscher Kodierung oder falschem Trennzeichen.
- Microsoft Excel nie getestet.
- Rechtstexte Entwürfe, Anbieterdaten fehlen.

## Priorisierte Aufgaben mit Abnahmekriterien
| Prio | Aufgabe | Abnahmekriterium |
|---|---|---|
| 1 | Bankimport aus den Formeln lösen | 10.000 Zeilen ≤ 3 s bis Ergebnis, 100.000 ≤ 30 s, 500.000 ohne Abbruch |
| 1 | Korrektheit sichern | Zwei unabhängige Implementierungen liefern identische Ergebnisse |
| 1 | Keine stillen Datenverluste | Jede Eingabezeile ist übernommen, markiert oder im Fehlerprotokoll |
| 2 | Auswertung ohne Formeln je Zeile | Formelzahl unabhängig von der Zeilenzahl |
| 2 | Keine Regression | Alle V4-Rechentests bestehen |
| 3 | Verkaufsunterlagen aktualisieren | Keine veralteten Grenzen oder Versionsangaben |
| 3 | Excel-Freigabe | Excel-Testpaket ausgefüllt (**offen, nur durch den Verkäufer**) |
