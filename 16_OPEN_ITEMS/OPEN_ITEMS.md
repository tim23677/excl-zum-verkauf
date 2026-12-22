# Offene Punkte

1. **Microsoft Excel nicht getestet.** Alle Ergebnisse stammen aus LibreOffice. Testpaket: 17_EXCEL_COMPATIBILITY_TESTS. Auch das Einfügen mit Strg+V aus dem Import-Assistenten in Excel ist ungetestet.
2. **Import-Assistent nur in Chromium (headless) getestet**, nicht in Edge, Firefox oder Safari von Hand.
3. **Rechtstexte sind Entwürfe**; Anbieterdaten, Support-Kontakt, Widerruf und Datenschutz fehlen bewusst.
4. **Speichern großer Mappen dauert** (LibreOffice: ca. 33 s bei 100.000 Zeilen).
5. **Kein Nutzertest** mit echten Kunden oder echten Bankexporten verschiedener Banken; alle Testdaten sind synthetisch.
6. **Videos ohne Ton**, Untertitel als SRT (DE/EN).
7. **Preise und Business-Team-Lizenz:** Vorschläge, Entscheidung beim Verkäufer.
8. **Marktrecherche:** Suchauszüge, nicht auf den Produktseiten verifiziert.
9. **Marken-/Namensrecherche** nicht durchgeführt.
10. **Kunden-ZIPs ohne Lizenzdatei**, solange die Lizenz nur Entwurf ist.
11. **Repository ist öffentlich** und enthält auf Wunsch des Inhabers die bezahlten Kunden-ZIPs. Jeder kann sie kostenlos laden, sie bleiben auch in der Git-Historie. Empfehlung: Repository auf privat stellen.
12. **Bankdaten werden nicht automatisch gebucht;** Unternehmensgesundheit liest nur die Buchungstabellen.
"
      "13. **Nicht umgesetzt:** abweichende Geschäftsjahre, Buchungen in Fremdwährung, Power Query/Power Pivot, lokale High-Performance-Anwendung (siehe 20_ARCHITECTURE_DOCUMENTATION).
