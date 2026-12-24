# Ablage in OneDrive

Stand 23.12.2026, neuer Ordner `Optivance Business Control Pro V6.2`. Ältere Ordner und Ihre eigenen Dateien wurden nicht geändert, Freigaben ebenfalls nicht.

| Datei in `01_Auslieferung` | Zustand | Prüfung |
|---|---|---|
| Abschlussbericht_6.2.0.docx und .pdf | hochgeladen | zurückgelesen, SHA-256 stimmt |
| OPTIVANCE_LITE_FINAL.zip | hochgeladen | Größe stimmt (556.819 Bytes); der Konnektor gibt ZIP-Dateien nicht zurück, daher kein Vergleich der Prüfsumme |
| OPTIVANCE_BASIC_FINAL.zip, OPTIVANCE_PROFESSIONAL_FINAL.zip, OPTIVANCE_ULTIMATE_FINAL.zip | **nicht hochgeladen** | Eine Sicherheitsprüfung der Arbeitsumgebung lehnt Übertragungen über 1 MB ab. Sie wurde nicht umgangen. |
| Master-Paket (132 MB) | **nicht hochgeladen** | überschreitet auch die Grenze des Konnektors |

`02_Excel-Pruefung` enthält die 19 Prüfmappen für die Excel-Engine, nur mit erfundenen Daten.

Die fehlenden Pakete liegen in GitHub unter `01_PAYHIP_CUSTOMER_PACKAGES` und `22_RELEASE_MANIFEST`. Nach dem Kopieren die Prüfsummen vergleichen:

```
b07128febd3b9f4640682ebed4c04afde6ba0b429a165a18a31649e437382817  OPTIVANCE_BASIC_FINAL.zip
eeb18591e8f863101af6130b745bb08f699737a1712ca65a0c18fd25289783cf  OPTIVANCE_LITE_FINAL.zip
d9fdc07fec16496456bcf566c8a7e9a76332a6b10d74c92d45a4810ec45d2a70  OPTIVANCE_PROFESSIONAL_FINAL.zip
8aa1ff1c50313936398c83c5773e9e0044f807534b5e5d7de6ad1504a3649a41  OPTIVANCE_ULTIMATE_FINAL.zip
```
