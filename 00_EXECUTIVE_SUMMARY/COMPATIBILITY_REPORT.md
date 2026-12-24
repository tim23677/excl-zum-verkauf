# Kompatibilität

Stand 23.12.2026, Version 6.2.0. Vier Stufen: **automatisch geprüft** (in jedem Build), **praktisch geprüft** (Programm wirklich geöffnet), **nicht prüfbar** (hier nicht verfügbar), **nicht unterstützt**. Ohne Ergebnis heißt: weder gut noch schlecht.

## Arbeitsmappen

| Programm | Öffnen | Berechnen | Eingabe, Druck, Diagramme | Stufe |
|---|---|---|---|---|
| Excel im Web, Berechnungsdienst von Microsoft 365 | 19 Prüfmappen, alle vier Editionen | 66.749 Zellen, 0 Abweichungen | nicht prüfbar | praktisch geprüft |
| Excel für Windows (365, 2021, 2019) | – | – | – | **nicht prüfbar, nicht getestet** |
| Excel für Mac | – | – | – | **nicht prüfbar, nicht getestet** |
| Excel 2016 und älter, Excel auf Telefon und Tablet | – | – | – | nicht prüfbar, nicht getestet |
| LibreOffice Calc | 46 Mappen | 340.842 Zellen, 0 Abweichungen | Ansicht über PDF | automatisch geprüft |
| Dateiformat nach dem Open XML SDK von Microsoft | 46 Mappen, 0 Befunde | – | – | automatisch geprüft, ersetzt Excel nicht |
| Google Sheets, Apple Numbers | – | – | – | nicht unterstützt |

Die Formeln brauchen Excel 2013 oder neuer (`ISFORMULA`, `UNICHAR`, `AGGREGATE`). Das folgt aus der Dokumentation der Funktionen und ist mit alten Versionen nicht erprobt.

## Offline-Seiten

| Browser | Ergebnis | Stufe |
|---|---|---|
| Chromium, Firefox, WebKit (Versionen von Playwright 1.66.1) | gesamte Browserprüfung bestanden, je Browser dieselben Tests | automatisch geprüft |
| Chrome, Edge | gleicher Kern wie Chromium | selbst nicht getestet |
| Safari auf Mac, iPhone, iPad | gleicher Kern wie WebKit | selbst **nicht getestet** |
| Bildschirmbreite 375 und 390 Pixel | kein seitliches Verschieben | praktisch geprüft |

## Bankdateien

CSV, CAMT.053, MT940 und OFX (Version 1 und 2) mit erfundenen Dateien und 33 fremden Beispielauszügen aus freien Projekten geprüft. **Kein Test mit echten Exporten deutscher Banken.** QIF wird nicht unterstützt.
