# Offene Punkte

1. **Microsoft Excel nicht getestet.** Alle Ergebnisse wurden mit LibreOffice berechnet. Testpaket: 17_EXCEL_COMPATIBILITY_TESTS.
2. **Rechtstexte sind Entwürfe**; Anbieterdaten, Support-Kontakt, Widerruf, Datenschutz fehlen bewusst.
3. **Importgrenze:** 25.000 Zeilen in LibreOffice gemessen; 50.000 Zeilen führten zum Speicherabbruch von LibreOffice. Verhalten in Excel unbekannt.
4. **Videos ohne Ton** (keine Sprachausgabe, keine Musik), Untertitel eingeblendet und als SRT (DE/EN).
5. **Preise und Business-Team-Lizenz:** Vorschläge, Entscheidung beim Verkäufer.
6. **Marktrecherche:** Suchauszüge, nicht auf den Seiten verifiziert; vor Veröffentlichung stichprobenartig prüfen.
7. **Malware-/Secret-Scan:** clamscan und gitleaks stehen in der Build-Umgebung nicht zur Verfügung; ersatzweise eigene Musterprüfungen (siehe QA), die kein vollwertiger Virenscan sind.
8. **Power Query:** nicht Bestandteil und nicht getestet.
9. **Textdetail:** Im Blatt „Liquidität“ (Ultimate) verweist ein Hinweistext noch auf „Ultimate“ für die 12-Monats-Prognose; kosmetisch.
10. **Sichtprüfung nur an LibreOffice-Renderings;** Darstellung in Excel kann abweichen (Schriften, Spaltenbreiten, Diagramme).
12. **Kunden-ZIPs ohne Lizenzdatei:** Die Lizenz ist noch Entwurf; nach Prüfung beilegen.
13. **Nicht umgesetzt:** abweichende Geschäftsjahre; Buchungen in Fremdwährung.
11. **Kein CSV-Dateiimport per Knopfdruck:** CSV-Spalten werden vom Nutzer in die Eingabefelder kopiert; Kodierung und Feldtrennzeichen wählt er beim Öffnen der CSV im Tabellenprogramm.
