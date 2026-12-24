# Prüfung der Formeln

Stand 23.12.2026, Version 6.2.0.

| Ebene | Was geprüft wird | Werkzeug | Ergebnis |
|---|---|---|---|
| Dateistruktur | doppelte Namen und Tabellen, Text in Zahlenfeldern, Länge und Verschachtelung nach den Grenzen von Excel, überlappende Zellverbünde, externe Verknüpfungen | `excel_rules.py`, in jedem Build | 46 Mappen, 0 Funde |
| Neuberechnung | gespeicherter Wert gegen frische Berechnung | LibreOffice, `verify_release.py` | 340.842 Zellen, 0 Abweichungen, 0 Fehlerwerte |
| Fachliche Richtigkeit | Kennzahl gegen unabhängige Rechnung | `tests_run.py` | 248 Szenarien, 0 Fehler |
| Echtes Excel | Formelzelle gegen LibreOffice, Kennzahl gegen Python | Excel-Engine von Microsoft 365, `excel_check.py` | 19 Mappen, 66.749 Zellen, 8.691 Kennzahlen, 0 Abweichungen |

Neu in 6.2.0: Das Ergebnis der Excel-Prüfung ist mit einer Prüfsumme an den Generator gebunden. Ändert sich eine Formel danach, stoppt der Build vor dem Packen.

**Unterschiede zwischen Excel und LibreOffice, die hier eine Rolle spielten**

- `SUMPRODUCT(MAX(...SUBSTITUTE(Bereich)...))`: Excel liest im inneren Teil nur eine Zeile, LibreOffice alle. Ersetzt durch `AGGREGATE`.
- `FIXED` und `TEXT` nutzen Trennzeichen aus den Ländereinstellungen. Betroffen sind nur Texte, keine Beträge.
- Ein Verweis auf eine leere Zelle zeigt je nach Umgebung 0 oder nichts.

Nicht geprüft: Eingabe in Excel, Auswahllisten, bedingte Formatierung, Druck und Diagramme im Bild. Die 30 Branchen-Beispiele wurden nicht mit Excel geprüft; sie nutzen dieselben Formeln.
