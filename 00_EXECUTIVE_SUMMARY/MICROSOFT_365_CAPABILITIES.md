# Was mit dem verbundenen Microsoft 365 möglich ist

Ermittelt am 23.12.2026 durch Ausprobieren mit eigenen Testdateien. Konto: persönliches Microsoft-Konto.

| Fähigkeit | Ergebnis |
|---|---|
| Dateien in OneDrive suchen, lesen, anlegen | geht (`Files.ReadWrite.All`), je Datei höchstens etwa 10 MB |
| Excel-Mappe durch Microsofts Excel-Dienst öffnen und berechnen lassen | **geht.** Beim Lesen einer Mappe liefert der Dienst berechnete Werte, auch für Formeln ohne gespeichertes Ergebnis |
| Beschädigte Mappe erkennen | geht. Der Dienst meldet `FileCorruptTryRepair` |
| Werte in Zellen schreiben und neu berechnen (`workbook/calculate`) | geht nicht: für persönliche Konten nicht unterstützt |
| Excel im Browser bedienen (Eingabe, Listen, Blattschutz, Druck, Diagrammansicht) | nicht verfügbar, **nicht geprüft** |
| Office Scripts, Power Automate, VBA | keine Werkzeuge vorhanden |
| Word- oder PowerPoint-Dateien inhaltlich bearbeiten | keine Werkzeuge; nur als Datei hochladen und als Text lesen |
| Excel für Windows, Excel für Mac | nicht verfügbar, **nicht geprüft** |

## Was die Prüfarten bedeuten

| Prüfart | Beweist | Beweist nicht |
|---|---|---|
| openpyxl | Datei ist lesbar, Formeln stehen wie geplant darin | dass Excel sie öffnet oder richtig rechnet |
| LibreOffice | Formeln ergeben dort die erwarteten Werte | dass Excel gleich rechnet. In V6 gab es dabei Unterschiede |
| Excel-Dienst von Microsoft 365 | Excel nimmt die Datei an und rechnet richtig | Aussehen, Eingabe, Druck, Desktop-Programme |
| Excel für Windows oder Mac | alles, was ein Käufer sieht | noch offen |

## Vorgehen bei der Prüfung mit echtem Excel

`tests/excel_check.py` nimmt eine fertige Mappe, legt ein Blatt `XL_Check` mit den Sollwerten aus LibreOffice und der unabhängigen Python-Referenz an und entfernt alle gespeicherten Ergebnisse. Zeigt Excel danach PASS, hat Excel jede verglichene Zelle selbst gerechnet. Ergebnisse: `17_EXCEL_COMPATIBILITY_TESTS/MICROSOFT_EXCEL_TEST_REPORT.md`.

## Grenzen, die eingehalten wurden

Nur eigene, erfundene Testdaten. Keine Datei des Nutzers überschrieben oder gelöscht, keine Freigabe geändert, keine Mail und kein Kalender gelesen. Zugangsdaten verwaltet allein der Konnektor; im Repository steht keiner davon.
