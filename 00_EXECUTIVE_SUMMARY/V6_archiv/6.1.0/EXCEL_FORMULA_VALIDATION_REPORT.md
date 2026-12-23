# Prüfung der Formeln

| Ebene | Was geprüft wird | Werkzeug | Ergebnis |
|---|---|---|---|
| Dateistruktur | doppelte Namen und Tabellen, Text in Zahlenfeldern, Überschriften der Tabellen, Länge und Verschachtelung nach den Grenzen von Excel, überlappende Zellverbünde, externe Verknüpfungen | `excel_rules.py`, in jedem Build | 46 Mappen, 0 Funde |
| Neuberechnung | gespeicherter Wert gegen frische Berechnung | LibreOffice, `verify_release.py` | 339.410 Zellen, 0 Abweichungen, 0 Fehlerwerte |
| Fachliche Richtigkeit | Kennzahl gegen unabhängige Rechnung | `tests_run.py` | 248 Szenarien, 0 Fehler |
| Echtes Excel | Formelzelle gegen LibreOffice, Kennzahl gegen Python | Excel-Engine von Microsoft 365, `excel_check.py` | 19 Mappen, 66.213 Zellen, 8.691 Kennzahlen, 0 Abweichungen |

Die Regeln in `excel_rules.py` erkennen nicht jede Beschädigung. Sie enthalten, was Excel in dieser Prüfung abgelehnt hat, und dokumentierte Grenzen.

**Unterschiede zwischen Excel und LibreOffice, die hier eine Rolle spielten**

- `SUMPRODUCT(MAX(...SUBSTITUTE(Bereich)...))`: Excel liest im inneren Teil nur eine Zeile, LibreOffice alle. Ersetzt durch `AGGREGATE`.
- `FIXED` und `TEXT` nutzen Trennzeichen aus den Ländereinstellungen des Rechners. Betroffen sind nur Texte, keine Beträge.
- Ein Verweis auf eine leere Zelle zeigt je nach Umgebung 0 oder nichts.

Nicht geprüft: Eingabe in Excel, Verhalten der Auswahllisten, bedingte Formatierung und Diagramme im Bild.
