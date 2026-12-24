# Bedienung und Barrierefreiheit

Stand 23.12.2026, Version 6.2.0. Grundlage: Browsertests, axe-core und drei Durchsichten durch KI-Agenten. **Kein Test mit echten Nutzern und kein Test mit Screenreader.**

## Was besser wurde

| Vorher | Jetzt |
|---|---|
| Der Assistent sagte nicht, was als Nächstes kommt | Leiste „So weit sind Sie“ mit Sprung zum nächsten Schritt |
| Meldungen ohne Rat | zu jeder Meldung steht, was zu tun ist |
| Abschluss nannte eine Summe ohne Erklärung | getrennt: eingetragen, nicht gebucht, Kontrollsumme |
| Fokus auf Dateifeldern unsichtbar | 3 Pixel breiter Rahmen |
| Kästchen kleiner als 24 Pixel, blasse Rahmen | 24 × 24 Pixel, dunklere Rahmen |
| leere Datei ergab „Keine Kopfzeile“ | eigene Meldung |
| Startblatt verlangte das Berichtsjahr | nur bei Bedarf |
| Dashboard ohne Gliederung | Karten in Gruppen mit Überschrift |

## Prüfungen

| Prüfung | Ergebnis |
|---|---|
| axe-core mit den Regeln WCAG 2.2 A und AA, zwei Sprachen | 16 Durchläufe, 0 Verstöße |
| Bedienung nur mit Tastatur | Browsertest in drei Browsern bestanden |
| 375 und 390 Pixel Breite | kein seitliches Verschieben |
| Netzwerkzugriffe, Konsolenfehler | keine |

Automatische Regeln finden nur einen Teil der Hürden. Eine Konformität nach WCAG 2.2 wird deshalb nicht behauptet.

## Offen

Screenreader, Nutzertest nach `21_USER_TESTING/TESTPLAN.md`, Struktur der PDF-Dateien, Bedienung der Mappen in Excel (Auswahllisten, Blattschutz, Druck).
