# Offene Punkte und bekannte Einschränkungen (6.2)

## Vor dem Verkauf nötig (nur durch den Anbieter)

1. **Excel für Windows und Mac ist nicht getestet.** Geprüft sind Öffnen und Berechnen mit der Excel-Engine von Microsoft 365 im Web. Eingabe, Druck, Blattschutz und das Aussehen der Diagramme hat noch niemand in Excel gesehen. Testpaket: `17_EXCEL_COMPATIBILITY_TESTS`.
2. **Anbieterdaten fehlen:** `12_SOURCE_CODE/src/seller_config.json`.
3. **Rechtstexte sind Entwürfe**, einschließlich Widerruf und Team-Lizenz. Deshalb liegt den Kundenpaketen noch keine Lizenzdatei bei.
4. **Preise** sind Vorschläge. Die Marktpreise stammen aus Suchauszügen und wurden nicht auf den Seiten geprüft.
5. **Marken- und Namensrecherche** fehlt.
6. **Repository ist öffentlich** und enthält die Pakete. Wer es findet, braucht nichts zu kaufen. Empfehlung: vor dem Verkaufsstart auf privat stellen.

## Einschränkungen des Produkts

7. Assistent automatisch mit Chromium, Firefox und WebKit geprüft, nicht in Safari und Edge selbst und nicht mit einem Screenreader.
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
19. Das Ziel „Mappen 25 % kleiner“ ist nicht erreicht (4 % ab 10.000 Umsätzen). Die Umsätze selbst machen den größten Teil der Datei aus.
20. Im Diagramm „Ausgaben nach Kategorie“ zeigt LibreOffice nur jede zweite Beschriftung; in Excel nicht geprüft.
21. Pillow-Meldung CVE-2026-137940 ist offen, siehe `19_SECURITY_AUDIT`.
22. Bei 20.000 gleich hohen Rechnungen mit häufigen Namenswörtern in allen Kombinationen dauert die Zuordnung etwa 20 Sekunden. Üblich große Dateien sind nicht betroffen.
23. PDF-Dateien haben Sprache und Lesezeichen, aber keine Struktur für Bildschirmleser.
24. Umsätze ohne Transaktionsnummer aus OFX und MT940, die mit 6.1.0 übernommen wurden, können beim erneuten Einlesen derselben Datei als neu erscheinen, wenn 6.2.0 mehr Text liest.

# Open items and known limitations (6.2, summary)

Opening and calculation are checked with the Excel engine of Microsoft 365 on the web; Excel for Windows and Mac are not tested. Seller data, legal texts, prices and trademark research are open. Tested automatically with Chromium, Firefox and WebKit; no real bank statements and no real users. Workbooks created by the assistant need one recalculation. No QIF, no move from versions before 5, no foreign-currency bookkeeping. Videos are silent. One Pillow advisory is open; it affects the build only, not customers.
