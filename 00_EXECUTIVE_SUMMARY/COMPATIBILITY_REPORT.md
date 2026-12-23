# Kompatibilität

Stand 23.12.2026, Version 6.1.0. „Nicht getestet“ heißt: Es gibt kein Ergebnis, weder gut noch schlecht.

## Arbeitsmappen

| Programm | Öffnen | Berechnen | Eingabe, Druck, Diagramme |
|---|---|---|---|
| Excel im Web, Berechnungsdienst von Microsoft 365 | geprüft, 19 Mappen | geprüft, 0 Abweichungen | nicht getestet |
| Excel für Windows (365, 2021, 2019) | **nicht getestet** | **nicht getestet** | **nicht getestet** |
| Excel für Mac | **nicht getestet** | **nicht getestet** | **nicht getestet** |
| Excel 2016 und älter, Excel auf Telefon und Tablet | nicht getestet | nicht getestet | nicht getestet |
| LibreOffice Calc 24.2 | geprüft, 46 Mappen | geprüft, 0 Abweichungen | Ansicht über PDF geprüft |
| Google Sheets, Apple Numbers | nicht unterstützt | – | – |

Die Formeln brauchen Excel 2013 oder neuer (`ISFORMULA`, `UNICHAR`, `AGGREGATE`). Das folgt aus der Dokumentation der Funktionen und ist mit alten Versionen nicht erprobt.

## Offline-Seiten

| Browser | Ergebnis |
|---|---|
| Chromium 159, Firefox 155, WebKit 26.6 | gesamte Browserprüfung bestanden, je Browser dieselben Tests |
| Chrome, Edge | gleicher Kern wie Chromium, selbst nicht getestet |
| Safari auf Mac, iPhone, iPad | gleicher Kern wie WebKit, selbst **nicht getestet** |
| Bildschirmbreite 390 Pixel | geprüft, kein seitliches Verschieben |
| Barrierefreiheit | axe-core 4.14.1, Regeln WCAG 2.2 A und AA: 0 Verstöße auf drei Seiten in zwei Größen. Automatische Regeln finden nur einen Teil. Mit Screenreader nicht getestet |

## Bankdateien

CSV, CAMT.053, MT940 und OFX mit erfundenen Dateien geprüft. **Kein Test mit echten Exporten deutscher Banken.**
