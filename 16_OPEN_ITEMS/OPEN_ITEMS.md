# Offene Punkte

1. **Microsoft Excel nicht getestet.** Alle Ergebnisse stammen aus LibreOffice. Testpaket: 17_EXCEL_COMPATIBILITY_TESTS. Auch das Einfügen mit Strg+V aus dem Import-Assistenten in Excel ist ungetestet.
2. **Import-Assistent nur in Chromium (headless) getestet**, nicht in Edge, Firefox oder Safari von Hand. Zwischenablage, Ziehen-und-Ablegen und das Laden von Profilen sind nicht automatisch getestet.
3. **Rechtstexte sind Entwürfe**; Anbieterdaten, Support-Kontakt, Widerruf und Datenschutz fehlen bewusst.
4. **Speichern großer Mappen dauert** (LibreOffice: ca. 33 s bei 100.000 Zeilen).
5. **Kein Nutzertest** mit echten Kunden oder echten Bankexporten verschiedener Banken; alle Testdaten sind synthetisch.
6. **Videos ohne Ton**, Untertitel als SRT (DE/EN).
7. **Preise und Business-Team-Lizenz:** Vorschläge, Entscheidung beim Verkäufer.
8. **Marktrecherche:** Suchauszüge, nicht auf den Produktseiten verifiziert.
9. **Marken-/Namensrecherche** nicht durchgeführt.
10. **Kunden-ZIPs ohne Lizenzdatei**, solange die Lizenz nur Entwurf ist.
11. **Release-Blocker: Repository ist öffentlich** und enthält noch die bezahlten Kunden-ZIPs von V4/V5 (auch in der Git-Historie). Jeder kann sie kostenlos laden. Manueller Schritt für den Inhaber: GitHub → Settings → General → Danger Zone → Change visibility → Private. V6-Pakete werden nicht ins Repository geschrieben.
12. **Gebührenspalten** (z. B. PayPal) werden gemeldet, aber nicht als eigene Buchung erzeugt. Saldo- und Status-Erkennung arbeitet mit festen deutschen und englischen Begriffen.
13. **Bankdaten werden nicht automatisch gebucht;** Unternehmensgesundheit liest nur die Buchungstabellen.
14. **Nicht umgesetzt:** Einrichtungsassistent, abweichende Geschäftsjahre, mehrere Konten in der Arbeitsmappe, Fremdwährungsbuchführung in der Arbeitsmappe (der Assistent rechnet nur mit eingegebenen Kursen um), Überarbeitung des Mappen-Designs, Power Query/Power Pivot, lokale High-Performance-Anwendung (siehe 20_ARCHITECTURE_DOCUMENTATION).
