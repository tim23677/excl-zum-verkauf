# Rechengenauigkeit

Stand 23.12.2026, Version 6.2.0.

| Prüfung | Umfang | Abweichungen |
|---|---|---|
| Szenarien gegen eine unabhängige Python-Rechnung | 248 Fälle | 0 |
| Alle 46 Mappen in LibreOffice neu berechnet | 340.842 Formelzellen | 0 |
| 19 Mappen in der Excel-Engine von Microsoft 365 | 66.749 Formelzellen, 8.691 Kennzahlen | 0 |
| Importlogik gegen eine zweite, getrennt geschriebene Umsetzung in Python | feste und zufällig erzeugte Dateien in jedem Build | 0 |
| Nachrechnung durch einen Prüfagenten: Jahreswechsel | 13 Mappen, 2022 bis März 2028, Geschäftsjahr ab Monat 1, 2, 3, 4, 7, 12 | 0 |
| Nachrechnung durch einen Prüfagenten: Darlehen, Kapitalwert, interner Zins, Break-even, Skonto, Steuerrundung | 2 Mappen, 850 krumme Beträge | 0 |
| Dublettensuche gegen eigenes Vergleichsprogramm des Prüfagenten | 2,3 Millionen Zeilen | 0 |

Unabhängig heißt: Die Vergleichsrechnung (`tests/reference*.py`) liest die Eingaben und rechnet selbst; sie übernimmt keine Formel aus der Mappe. Beide Seiten stammen aber aus demselben Projekt, und die Prüfagenten sind KI-Agenten. **Eine Prüfung durch eine Fachperson aus Buchhaltung oder Steuerberatung hat nicht stattgefunden.**

## Regeln

- Der Assistent rechnet in ganzen Cent. Steuer wird kaufmännisch gerundet.
- Einzelbeträge über 1.000.000.000.000,00 und Summen über 9.999.999.999.999,99 werden abgelehnt statt gerundet.
- Nach dem Schreiben wird die Datei neu gelesen und jedes Feld verglichen.
- Eine Übernahme bricht ab, wenn die Kontrollsumme der Buchungen nicht der Summe der Umsätze entspricht.
- Leeres Berichtsjahr bedeutet: das Geschäftsjahr, in dem der Stichtag liegt.

## In dieser Version behoben

„Marge“ und „Umsatzrendite“ waren dieselbe Zahl; die Forderungslaufzeit stand mit zwei Formeln in derselben Mappe (57 und 65 Tage in der Demo); das feste Berichtsjahr 2026 hätte ab 2027 leere Dashboards gezeigt; in der englischen Demo blieb eine Gutschrift um einen Cent offen.

## Bekannte Vereinfachungen

Die „Forderungsreichweite seit Jahresbeginn“ teilt brutto durch netto und heißt deshalb Näherung. Der Projektumsatz zeigt den Rechnungsbetrag vor Skonto. Prognosen schreiben Durchschnitte fort.
