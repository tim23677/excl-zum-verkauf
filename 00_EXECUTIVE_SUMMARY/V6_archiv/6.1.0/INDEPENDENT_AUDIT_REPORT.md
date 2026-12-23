# Unabhängige Prüfung

23.12.2026. Fünf Prüfläufe durch getrennte KI-Agenten, die den Code nicht geschrieben hatten und jeden Befund durch eine ausgeführte Nachstellung belegen mussten. Drei deckten die Bereiche Finanzlogik und Import, Sicherheit und Freigabe sowie Bedienung, Barrierefreiheit, Dokumentation und Verkaufstexte ab. Zwei weitere griffen die Korrekturen an. **Das ersetzt keine Prüfung durch Menschen, keine Wirtschaftsprüfung und keine Rechtsberatung.** Der Auftrag sah neun Gruppen vor; sie wurden auf diese Läufe zusammengelegt.

## Erste Runde

| Nr. | Schwere | Befund | Stand |
|---|---|---|---|
| 1 | kritisch | Name beginnt mit `+ - = @`: zweiter Import derselben Datei bucht noch einmal | behoben, Test |
| 2 | kritisch | Neue Paketnamen passten nicht zur Prüfung der Verkaufsordner, das Packen wäre abgebrochen | behoben |
| 3 | schwer | Gleiche Transaktions-ID mit und ohne Konto: zweimal gebucht | behoben, Test |
| 4 | schwer | Ausgelassener und wieder aufgenommener Umsatz begleicht dieselbe Rechnung doppelt | behoben, Test |
| 5 | schwer | Umzug verliert selbst eingetragene Formeln ohne Hinweis | behoben, Test |
| 6 | schwer | Fehlgeschlagene oder veraltete Prüfungen konnten zu Paketen führen | behoben, nachgestellt |
| 7 | schwer | Tastaturfokus sprang nach jeder Entscheidung an den Seitenanfang | behoben, Test |
| 8 | schwer | Veraltete Aussagen zu Browsern und Excel, Preisvorschlag im Shoptext, Browser-Voraussetzung fehlte | behoben |
| 9 | gering | 18 weitere Punkte (Regeln mit Leerzeichen, `_x0041_`, CSV-Trennzeichen, Laufzeit, Speichertexte, Kontrast, Telefonansicht, Meldungen, Lizenztext, …) | 16 behoben, 2 offen |

Offen: „Marge“ und „Umsatzrendite“ zeigen im Ultimate-Dashboard denselben Wert. Im Diagramm „Ausgaben nach Kategorie“ zeigt LibreOffice nur jede zweite Beschriftung; in Excel ist das nicht geprüft.

## Zweite Runde: Angriff auf die Korrekturen

| Nr. | Schwere | Befund | Stand |
|---|---|---|---|
| 1 | schwer | Die Korrektur zu Nr. 4 lehnte bestätigte Überzahlungen und Erstattungen in umgekehrter Reihenfolge ab | behoben, Test |
| 2 | schwer | Umzug verschob Einzelkorrekturen der Prognose in andere Monate (Fehler schon in 6.0.0) | behoben, Test |
| 3 | schwer | Fehlermeldung einer Datei verschwand, sobald die nächste gelesen wurde | behoben, Test |
| 4 | gering | Veröffentlichen war nach fehlgeschlagenem Packen möglich | behoben |
| 5 | gering | Geleerte Vorgaben kehren beim Umzug zurück, ohne genannt zu werden | wird jetzt im Protokoll genannt |

## Dritte Runde: Angriff auf die letzten Korrekturen

| Nr. | Schwere | Befund | Stand |
|---|---|---|---|
| 1 | schwer | Eine bestätigte kleine Überzahlung erlaubte wieder eine zweite Begleichung derselben Rechnung | behoben: Jetzt zählt der Endsaldo je Beleg, Test |
| 2 | mittel | Rückbuchung und neue Zahlung am selben Tag wurden je nach Reihenfolge nicht zugeordnet | behoben, Test |
| 3 | gering | Bei zwei Dateien ohne Kopfzeile erschien nur eine Rückfrage | behoben, Test |

Ohne Befund: Umzug aller Eingabefelder (Lite 9, Basic 9, Professional 109, Ultimate 243) in beiden Sprachen, sechs Wege in größere Editionen, andere Stichtage.

## Stand

Kein bekannter kritischer oder schwerer Fund ist offen. Die drei Korrekturen der dritten Runde wurden mit den Prüfprogrammen der Prüfer und neuen Tests nachgestellt, aber von keinem weiteren Agenten untersucht. Da jede Runde etwas fand, sind weitere Fehler nicht ausgeschlossen.

Nicht geprüft: Screenreader, echtes Telefon, Excel als Programm, echte Bankdateien, Videos.
