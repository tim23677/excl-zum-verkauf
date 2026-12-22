# Fehlerdiagnose

| Symptom | Prüfen | Maßnahme |
|---|---|---|
| Zellen zeigen #NAME? | Programm/Version prüfen; Datei nicht in Vorschau-Viewern öffnen | In unterstütztem Programm öffnen, Neuberechnung Strg+Alt+F9 |
| Dashboard leer | Blank-Version? Berichtsjahr/Stichtag | Daten erfassen oder Demo-Datei verwenden; Einstellungen prüfen |
| Kategorie fehlt in Auswahl | Liste in Einstellungen | Kategorie unter letzte Listenzeile ergänzen |
| Prüfung meldet Auffälligkeit | Spalte „Prüfung“ filtern | Hinweistext lesen und Zeile korrigieren |
| Datenqualität zeigt Summe > 0 | Blatt „Datenqualität“ je Zeile | Zum genannten Blatt wechseln und filtern |
| Bankimport: alle Zeilen Fehler | Im Assistenten Datumsformat, Zahlenformat und Spaltenzuordnung prüfen | Format oder Spalten selbst wählen |
| Bankimport: Betrag oder Vorzeichen falsch | Zahlenformat; Soll/Haben-Spalte in der Zuordnung | Zahlenformat wählen, Kennzeichen-Spalte zuordnen |
| Keine Kategorie vorgeschlagen | Kommt das Stichwort im Text vor? | Regel ergänzen; keine ? * ~ im Stichwort |
| Summen weichen vom Kontoauszug ab | Fehlerzeilen, Duplikate, Zeilen vor dem Anfangsdatum | Status filtern; Anfangsbestand/-datum prüfen |
| Datei sehr groß/langsam | Importzeilen, Dateigröße | In Etappen importieren; Archivkopie je Jahr |
| Formelspalte überschrieben | Spalte „Prüfung“ | Formel von oben kopieren oder frische Kopie nutzen |
| Datei lässt sich nicht öffnen | Download vollständig? ZIP entpackt? | Erneut herunterladen; Prüfsummen in SHA256SUMS vergleichen |
