# Excel-Testpaket für den Verkäufer

Alle Ergebnisse der Entwicklung stammen aus LibreOffice 24.2. **Ein LibreOffice-Test ist kein Excel-Test.** Bitte alle Zeilen in `excel_test_protocol.csv` auf diesen Plattformen ausführen und das Ergebnis eintragen:

- Microsoft Excel 365 (Windows) – Status: NICHT GETESTET
- Microsoft Excel 365 (macOS) – Status: NICHT GETESTET
- Excel 2021 / 2019 / 2016 (Windows) – Status: NICHT GETESTET

Die Referenzwerte sind die in den Demo-Dateien gespeicherten LibreOffice-Ergebnisse. Weicht ein Excel-Wert ab, bitte Datei, Zelle, Excel-Version und Wert festhalten.

`test_bank_import.csv` enthält sechs Zeilen: zwei gültige Buchungen, ein exaktes Duplikat, ein ungültiges Datum (31.02.), einen ungültigen Betrag und eine Zeile mit „=“ am Anfang des Buchungstexts. Erwartet: gültige Zeilen OK/Prüfen, Duplikat markiert, ungültige Zeilen Fehler, Formelzeichen gekennzeichnet. Datumsformat „TT.MM.JJJJ“ und Dezimaltrennzeichen „Komma“ einstellen. Die CSV nicht doppelklicken, sondern mit allen Spalten als Text importieren.

Beim Öffnen auf Reparaturmeldungen, Sicherheitswarnungen, #NAME?-Fehler, abweichende Diagramme und Seitenumbrüche achten. Ergebnis erst nach vollständigem Durchlauf als „getestet“ melden.
