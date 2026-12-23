# Rechengenauigkeit

Stand 23.12.2026, Version 6.1.0.

## Ergebnis

| Prüfung | Umfang | Abweichungen |
|---|---|---|
| Szenarien gegen eine unabhängige Python-Rechnung | 248 Fälle | 0 |
| Alle 46 Mappen in LibreOffice neu berechnet | 339.410 Formelzellen | 0 |
| 19 Mappen in der Excel-Engine von Microsoft 365 | 66.213 Formelzellen, 8.691 Kennzahlen | 0 |
| Importlogik gegen eine zweite, getrennt geschriebene Umsetzung in Python | feste und zufällig erzeugte Dateien | 0 |

Unabhängig heißt: Die Vergleichsrechnung (`tests/reference*.py`) liest die Eingaben und rechnet selbst; sie übernimmt keine Formel aus der Mappe. Beide Seiten stammen aber aus demselben Projekt. Eine Prüfung durch eine Fachperson aus Buchhaltung oder Steuerberatung hat nicht stattgefunden.

## Abgedeckte Bereiche

Umsatz, Kosten, Überschuss, Steuer je Satz, offene Posten und Verzug, Skonto, Teil- und Sammelzahlung, Gutschrift, Storno, Budgetabweichung, Fixkosten, Kassenbestand, Break-even, Stundensatz, Preiskalkulation, Lager, Projekte, Prognose, Szenarien und Stresstest, Darlehen mit bis zu 120 Raten, Investition (Kapitalwert, interner Zinssatz), abweichendes Geschäftsjahr.

## Regeln

- Der Assistent rechnet in ganzen Cent. Steuer wird kaufmännisch gerundet.
- Einzelbeträge über 1.000.000.000.000,00 und Summen über 9.999.999.999.999,99 werden abgelehnt statt gerundet. Das ist die Grenze, bis zu der Excel Beträge centgenau speichert.
- Nach dem Schreiben wird die Datei neu gelesen und jedes Feld verglichen.
- Eine Übernahme bricht ab, wenn die Kontrollsumme der Buchungen nicht der Summe der Umsätze entspricht.

## In dieser Version gefundene Fehler

Siehe `14_CHANGELOG/CHANGELOG.md`. Die wichtigsten: falsche Kategorien in Excel, still ausgelassene oder doppelt gebuchte Umsätze, doppelt beglichene Rechnungen, verschobene Prognosekorrekturen beim Umzug.
