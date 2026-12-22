# Offene Punkte und bekannte Einschränkungen (V6)

## Vor dem Verkauf nötig (nur durch den Anbieter)

1. **Microsoft Excel ist nicht getestet.** Das gilt auch für die vom Assistenten geschriebenen Mappen. Testpaket: `17_EXCEL_COMPATIBILITY_TESTS`.
2. **Anbieterdaten fehlen:** `12_SOURCE_CODE/src/seller_config.json`.
3. **Rechtstexte sind Entwürfe**, einschließlich Widerruf und Team-Lizenz. Deshalb liegt den Kundenpaketen noch keine Lizenzdatei bei.
4. **Preise** sind Vorschläge. Die Marktpreise stammen aus Suchauszügen und wurden nicht auf den Seiten geprüft.
5. **Marken- und Namensrecherche** fehlt.
6. **Repository ist öffentlich** und enthält die verkauften Pakete.

## Einschränkungen des Produkts

7. Assistent automatisch nur mit Chromium geprüft, nicht mit Edge, Firefox und Safari.
8. Keine Tests mit echten Kontoauszügen und keine Tests mit echten Nutzern. Alle Daten sind erfunden; Banken weichen von Normen ab.
9. Nach der Übernahme muss Excel oder LibreOffice die Mappe einmal berechnen. Vorschauprogramme zeigen bis dahin leere Ergebnisse.
10. Von LibreOffice gespeicherte Mappen werden verarbeitet (geprüft). Schreibt ein anderes Programm die Formeln um, bricht der Assistent mit einer Meldung ab. Mappen mit dem Datumssystem 1904 werden abgelehnt.
11. Umzug aus V4 und älter wird nicht unterstützt. Von Basic nach Professional wird das einfache Budget nicht übertragen; das Protokoll nennt es.
12. QIF wird nicht gelesen. Sammelbuchungen in CAMT werden einzeln gelesen, wenn die Bank Einzelbeträge liefert, sonst als eine Summe.
13. Buchungen in Fremdwährung gibt es nicht; umgerechnet wird beim Import mit eingetragenem Kurs.
14. Große Mappen brauchen Zeit und Arbeitsspeicher, auch im Browser, siehe `18_PERFORMANCE_BENCHMARKS`. Empfohlen sind bis etwa 100.000 Umsätze je Mappe.
15. Von Hand erfasste Buchungen erkennt der Assistent an gleichem Betrag und bis zu fünf Tagen Abstand und fragt nach. Bei größerem Abstand gibt es keine Rückfrage.
16. Der Projektumsatz zeigt den Rechnungsbetrag vor Skonto; das Ergebnis der Mappe berücksichtigt Skonto.
17. Steuerquartale folgen dem eingestellten Geschäftsjahr. Beginnt es nicht im Januar, April, Juli oder Oktober, passen sie nicht zu Kalenderquartalen.
18. Videos haben keinen Ton. Sprecherskripte liegen bei.
19. Pillow-Meldung CVE-2026-137940 ist offen, siehe `19_SECURITY_AUDIT`.

# Open items and known limitations (V6, summary)

Not tested in Microsoft Excel. Seller data, legal texts, prices and trademark research are open. Tested automatically with Chromium only; no real bank statements and no real users. Workbooks created by the assistant need one recalculation. No QIF, no move from versions before 5, no foreign-currency bookkeeping. Videos are silent. One Pillow advisory is open; it affects the build only, not customers.
