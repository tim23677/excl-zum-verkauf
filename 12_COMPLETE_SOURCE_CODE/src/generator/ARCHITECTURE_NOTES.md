# BCP V2 – Architektur-Entscheidungen (aus Prototypen belegt)
- Native Tabellen (xlsxwriter add_table) + strukturierte Referenzen. Schreibweise MUSS tabellenqualifiziert sein:
  `tbl[[Spalte]]` und `tbl[[#This Row],[Spalte]]` (unqualifiziertes `[@x]` liefert #N/A in LibreOffice).
- Neuere Funktionen mit `_xlfn.`-Präfix (ISFORMULA). Keine dynamischen Arrays.
- LibreOffice rechnet nur mit Profil OOXMLRecalcMode=0 wirklich neu (lo_recalc.py). Cache-Werte sind KEIN Beleg.
- 10 000 Zeilen + O(n²)-Duplikatprüfung: ~6 s Neuberechnung in LibreOffice.
- Blattschutz (ohne Passwort) nur auf Auswertungs-/Rechenblättern. Datenblätter mit Tabellen bleiben ungeschützt, weil
  Excel Tabellen auf geschützten Blättern nicht automatisch erweitert -> Ersatz: Zeilenprüfung + ISFORMULA-Prüfung (Datenqualität).
- Währung: CF-Zahlenformate je Währungscode (Anzeige, keine Umrechnung); Diagrammtitel aus Zellformel.
