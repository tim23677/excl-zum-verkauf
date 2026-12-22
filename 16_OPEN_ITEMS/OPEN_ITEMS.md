# Offene Punkte

## Nur durch den Verkäufer lösbar

1. **Microsoft Excel nicht getestet.** Alle Rechenergebnisse stammen aus LibreOffice. Testpaket: 17_EXCEL_COMPATIBILITY_TESTS. Auch das Einfügen aus dem Import-Assistenten in Excel ist ungetestet. Das ist ein Verkaufsblocker.
2. **Release-Blocker: Repository ist öffentlich** und enthält noch die bezahlten Kunden-ZIPs von V4/V5 (auch in der Git-Historie). Manueller Schritt: GitHub → Settings → General → Danger Zone → Change visibility → Private. V6-Pakete werden nicht ins Repository geschrieben.
3. **Rechtstexte sind Entwürfe;** Prüfung, Anbieterdaten, Support-Kontakt, Widerruf und Datenschutz fehlen.
4. **Name „Optivance“ wird bereits von anderen verwendet** (siehe 11_MARKET_RESEARCH/name_research.md). Vor dem Verkauf rechtlich prüfen lassen oder umbenennen.
5. **Preise und Business-Team-Lizenz:** Vorschläge, Entscheidung beim Verkäufer.
6. **Kein Nutzertest** mit Kunden oder echten Bankexporten; alle Testdaten sind synthetisch.

## Technische Grenzen

7. Der Import-Assistent ist automatisiert in Chromium, Firefox und WebKit geprüft, nicht von Hand in Edge oder Safari.
8. Bei 500.000 Zeilen stockt die Oberfläche knapp eine Sekunde; der Speicherbedarf ist hoch. Große Arbeitsmappen speichern langsam (LibreOffice: ca. 8 s bei 100.000 Bankzeilen).
9. Videos ohne Sprecher (nur selbst erzeugte Hintergrundmusik). Eine Sprecherstimme bräuchte einen kostenpflichtigen Dienst oder eine eigene Aufnahme.
10. Fremdwährungen werden mit eingegebenen Kursen umgerechnet; keine Kursgewinne/-verluste, keine Fremdwährungsbuchführung.
11. Bankdaten werden bewusst nicht automatisch gebucht; Unternehmensgesundheit liest nur die Buchungstabellen.
12. Saldo- und Status-Erkennung arbeitet mit festen deutschen und englischen Begriffen.
13. Nicht umgesetzt: Power Query/Power Pivot und eine zusätzliche installierbare Anwendung (siehe 20_ARCHITECTURE_DOCUMENTATION).
