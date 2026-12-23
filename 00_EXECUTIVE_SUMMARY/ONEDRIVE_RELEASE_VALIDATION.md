# Ablage in OneDrive

Stand 23.12.2026, Ordner `Optivance Business Control Pro V6.1`. Bestehende Dateien des Nutzers wurden nicht geändert, Freigaben ebenfalls nicht.

| Datei in `01_Auslieferung` | Zustand | Prüfung |
|---|---|---|
| OPTIVANCE_LITE_FINAL.zip | hochgeladen | Größe stimmt (519.009 Bytes); der Konnektor gibt ZIP-Dateien nicht zurück, daher kein Vergleich der Prüfsumme |
| RELEASE_MANIFEST.json | hochgeladen | zurückgelesen, SHA-256 stimmt |
| Abschlussbericht_6.1.0.docx | hochgeladen | zurückgelesen, SHA-256 siehe `SHA256SUMS.txt` im Repository |
| OPTIVANCE_BASIC_FINAL.zip, OPTIVANCE_PROFESSIONAL_FINAL.zip, OPTIVANCE_ULTIMATE_FINAL.zip | **nicht hochgeladen** | Eine Sicherheitsprüfung der Arbeitsumgebung lehnt Übertragungen über 1 MB ab. Sie wurde nicht umgangen. |
| Master-Paket (114 MB) | **nicht hochgeladen** | überschreitet auch die Grenze des Konnektors (10 MB) |

Die fehlenden Pakete liegen in GitHub unter `01_PAYHIP_CUSTOMER_PACKAGES` und `22_RELEASE_MANIFEST`. Nach dem Kopieren die Prüfsummen vergleichen:

```
b081e6d48d404488cfbf85ea09ec372f41c7e146216baa69146838758f96e2ae  OPTIVANCE_BASIC_FINAL.zip
9c961709041cd680fc89ae56469d4cd3ea82baa5148a14c9bdc1dbd0731c62a4  OPTIVANCE_LITE_FINAL.zip
08513e54785acfa59c8ea013813d193e82b47f3f2cd9044fc890bf2f3af438fc  OPTIVANCE_PROFESSIONAL_FINAL.zip
3c947d4e7cda5eea477ca2dcaff32a3cd466ad60e77be5104c28a528e2582cb2  OPTIVANCE_ULTIMATE_FINAL.zip
```
