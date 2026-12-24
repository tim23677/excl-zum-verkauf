# Unabhängige Prüfung 6.2.0

23.12.2026. Drei Runden mit sieben Prüfläufen durch getrennte KI-Agenten, die den Code nicht geschrieben hatten. Jeder Befund musste durch eine ausgeführte Nachstellung belegt sein. **Das ersetzt keine Prüfung durch Menschen, keine Wirtschaftsprüfung und keine Rechtsberatung.** Runden zu 6.1.0: `V6_archiv/6.1.0`.

## Runde 1: drei Fachprüfer

| Bereich | kritisch | schwer | mittel und gering | Stand |
|---|---:|---:|---:|---|
| Finanzlogik und Import | 0 | 1 | 10 | 9 behoben, 1 teilweise, 1 bleibt (siehe unten) |
| Sicherheit und Release | 0 | 0 | 15 | behoben |
| Bedienung, Bilder, Texte | 0 | 5 | 30 | behoben bis auf die Punkte unten |

Schwere Funde: unlesbarer MT940-Saldo ohne Hinweis; Excel-Prüfung für die falsche Version behauptet; Tastaturfokus auf Dateifeldern unsichtbar; Handbuch zu Steuerzeichen falsch; Bilder zeigten nicht, was der Titel versprach; kein Hinweis auf fehlende Tests mit echten Bankdateien.

## Runde 2: Gegenprüfung der Korrekturen

| Bereich | schwer | mittel | gering | Stand |
|---|---:|---:|---:|---|
| Finanzlogik und Import | 0 | 4 | 8 | behoben |
| Sicherheit und Release | 0 | 3 | 3 | behoben |
| Bedienung, Bilder, Texte | 1 | 6 | 9 | behoben bis auf die Punkte unten |

Vier dieser Funde waren erst durch Korrekturen der ersten Runde entstanden, zum Beispiel ein Kommentar in OFX, der Umsätze verdecken konnte. Schwer war die Excel-Aussage auf dem Startblatt aller Mappen.

## Runde 3: abschließende Abnahme

Urteil des Abnehmers: **kein kritischer und kein schwerer Befund, Freigabe als Release Candidate möglich.** Drei mittlere und vier geringe Befunde (doppelter Zwecktext, Laufzeit bei präparierten MT940-Dateien, unnötiger Abbruch im Build, zwei Sonderfälle bei Datum und Zwischenauszug) wurden danach behoben und mit Tests belegt. **Diese letzten Korrekturen hat kein weiterer Agent geprüft**, nur die automatischen Tests.

Geprüft wurden unter anderem über 600.000 Zufallsdateien JavaScript gegen Python, jede Kürzung zweier Auszüge und der ganze Weg im Browser: verbinden, prüfen, übernehmen, noch einmal einlesen, umziehen, Sicherung vergleichen.

## Bleibt offen

- Rechnungsabgleich mit 20.000 gleich hohen Rechnungen und zwölf häufigen Namenswörtern in allen Kombinationen oder mit ebenso vielen Teilzahlungen dauert etwa 20 Sekunden. Konstruierter Fall, nicht langsamer als 6.1.0.
- Im Diagramm „Ausgaben nach Kategorie“ zeigt LibreOffice nur jede zweite Beschriftung. In Excel nicht geprüft.
- PDF-Dateien haben Sprache und Lesezeichen, aber keine Struktur für Bildschirmleser.

## Nicht geprüft

Excel als Programm, Screenreader, echtes Telefon, echte Bankdateien, Safari und Edge selbst.
