# Abschlussbericht Business Control Pro V4

**Release-Entscheidung: RELEASE CANDIDATE – nicht verkaufsfreigegeben.**
Gründe: Microsoft Excel nicht getestet, Rechtstexte ungeprüft, Anbieterdaten fehlen. Alle Bewertungen sind Selbstreviews.

## V3 gegenüber V4
| | V3 | V4 |
|---|---|---|
| Editionen | Lite und Basic nahezu gleich (je 7 Blätter) | Lite 7, Basic 12, Professional 27, Ultimate 43 Blätter |
| Dokumentierte Tests | 38 | 248 Rechentests plus 278 Dateiprüfungen |
| Produktbilder / Videos | keine fertigen | 106 Bilder, 12 Videos |
| Handbücher | unvollständig | 6 Handbücher, 2 Schnellstarts, Markenhandbuch |

## Ausgeführte Tests
- Rechentests gegen eine unabhängige Python-Referenz (LibreOffice 24.2): 248 bestanden, 0 fehlgeschlagen, 0 Fehler; 168217 verglichene Werte.
- Mutationstest V4-Module: 27 von 27 veränderten Formeln erkannt.
- pytest-Dateiprüfungen über 46 Arbeitsmappen: 278 bestanden (keine Makros, keine externen Links, gültiges XML, keine gespeicherten Formelfehler, keine Geheimnis-Muster, nur Beispiel-Domains).
- Neubau nach Code-Bereinigung: 46 von 46 Dateien inhaltsgleich bis auf den Zeitstempel in docProps/core.xml.

## Performance (Bankimport, Professional DE, LibreOffice)
1.000 Zeilen 9,1 s · 10.000 Zeilen 77,7 s · 25.000 Zeilen 245,2 s · 50.000 Zeilen: Abbruch wegen Speichermangels. Gemessen vor den letzten Darstellungs- und Lint-Korrekturen.

## Sicherheit
Bandit: 0 mittlere, 0 hohe Funde (nur niedrige). pip-audit über die festgelegten Build-Abhängigkeiten: keine bekannten Schwachstellen. Ruff: keine Syntax- oder Namensfehler, Stilhinweise offen. Kein Virenscanner und kein gitleaks verfügbar.

## Behobene Fehler während V4
Leere Zeilen zeigten 0; Anzahl als Währung formatiert; abgeschnittene Beschriftung; Diagramm über Eingabezellen; Testbericht enthielt nur einen Teil der Ergebnisse; doppelte Textschlüssel.

## Kompatibilität
Microsoft Excel (alle Plattformen), Excel Online, Google Sheets, Numbers: NOT TESTED. LibreOffice 24.2: Berechnung geprüft.

## Empfohlene Preise
Lite kostenlos · Basic 14,99 EUR · Professional 39,99 EUR · Ultimate 79,99 EUR (Hypothese, siehe Marktrecherche).

## Verbleibende Aufgaben für den Verkäufer
1. Excel-Testpaket ausführen.
2. Rechtstexte prüfen lassen, Widerrufsfunktion klären.
3. Anbieterdaten und Support-Kontakt eintragen, ZIPs neu bauen.
4. Preise und Team-Lizenz entscheiden, Markenname prüfen.
5. Testkauf, erst dann veröffentlichen.

Nicht umgesetzt oder nur teilweise: siehe `10_QUALITY_ASSURANCE/SOLL_IST_V4.md`.
