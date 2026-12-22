# Abschlussbericht Business Control Pro V6 (2026-12-22)

## Verkaufsfreigabe: NEIN (Release Candidate)
Blocker:
1. Nie in Microsoft Excel getestet.
2. Repository öffentlich, bezahlte V4/V5-ZIPs abrufbar (auch in der Historie).
3. Rechtstexte sind ungeprüfte Entwürfe; Anbieterdaten und Support-Kontakt fehlen.
4. Name „Optivance“ wird bereits von anderen verwendet; Namensprüfung offen.
5. Kein Test mit echten Nutzern oder echten Bankexporten.

## Neu gegenüber dem ersten V6-Stand
- Geschäftsjahr mit frei wählbarem Startmonat.
- Mehrere Bankkonten, Originalwährung und Kurs, Gebühren wahlweise als eigene Zeile, Auswertung je Konto.
- Blatt „Einrichtung“ mit Fortschritt; Startseite nach Themen gegliedert.
- Videos mit selbst erzeugter Hintergrundmusik (kein Sprecher).

## Ausgeführte Tests (Linux, LibreOffice 24.2, kein Excel)
| Prüfung | Ergebnis |
|---|---|
| pytest ohne Dateiprüfungen (Engine gegen Referenz, Arbeitsmappen, Browser in Chromium, Firefox, WebKit) | 296 bestanden |
| pytest: Dateiprüfungen der Arbeitsmappen | 278 bestanden |
| Rechenszenarien gegen Python-Referenz | 248 bestanden, 0 Fehler |
| Neuberechnung aller Arbeitsmappen | 0 abweichende Cachewerte, 0 Formelfehler |

Die 248 Rechenszenarien verwenden Kalenderjahre; abweichende Geschäftsjahre decken eigene Tests ab (4 Kombinationen). Browser-Tests laufen mit den Playwright-Engines, nicht mit installiertem Edge oder Safari.

## Leistung und Speicher
Import-Engine V6 gegen V5: Gesamtzeit -17 % bis +21 %, Speicher bei 500.000 Zeilen 3133 → 3231 MB. Zahlen, Mappenzeiten und Reaktionsfähigkeit: `18_PERFORMANCE_BENCHMARKS/PERFORMANCE_REPORT_V6.md`.

## Editionen (Blätter je Mappe)
Lite 8, Basic 13, Professional 31, Ultimate 47.

## Verbleibende Schwächen
Siehe `16_OPEN_ITEMS/OPEN_ITEMS.md`.

## Nächste Schritte für den Verkäufer
1. Repository auf privat stellen (Settings → General → Danger Zone → Change visibility).
2. Excel-Test aus Ordner 17 durchführen, inklusive Einfügen aus dem Import-Assistenten.
3. Namen prüfen lassen oder ändern.
4. Echte Bankexporte (anonymisiert) importieren und Summen mit dem Kontoauszug abgleichen.
5. Rechtstexte prüfen lassen, Anbieterdaten und Support-Kontakt eintragen.
6. Erst dann die ZIPs aus `01_PAYHIP_CUSTOMER_PACKAGES` bei Payhip hochladen.
