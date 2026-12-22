# Architektur V6

## Ablauf beim Kunden

```
Kontoauszug (CSV, CAMT.053, MT940, OFX)      vorhandene Arbeitsmappe (.xlsx, nur gelesen)
                 \                              /
                  Import-Assistent (eine HTML-Datei, offline, Web Worker)
                  prüfen -> zuordnen -> Vorschau -> Bestätigung
                                   |
                  neue Arbeitsmappe (Kopie) + Kontrollsummen
                                   |
   Zahlungen · Einnahmen · Ausgaben · Geldbewegungen   <- hier entsteht das Ergebnis
   Bankdaten (Nachweis mit Importnummer)               <- zählt nie im Ergebnis
                                   |
                  Bankauswertung: Differenz Bank gegen Buchungen = 0,00
```

Die Trennung ist die Antwort auf das Doppelzählen: Ergebnis und Kasse lesen nur die Buchungstabellen. „Bankdaten“ ist Nachweis. Beide Seiten tragen dieselbe Importnummer (`IMP-…`), deshalb lässt sich die Differenz mit einer Formel prüfen.

## Module

| Ort | Aufgabe |
|---|---|
| `src/generator/` | erzeugt die Arbeitsmappen. `config.py` ist die einzige Stelle für Version und Marke; `core`, `v4*`, `pro`, `ultimate`, `v5`, `v6` bauen Blattgruppen |
| `src/generator/schema.py` | beschreibt Blätter, Tabellen und Spalten als JSON. Der Assistent bekommt seine Kenntnis der Mappe ausschließlich daraus |
| `src/engine/parse.js`, `formats.js`, `engine.js` | Lesen, Prüfen, Dubletten. Regeln in `IMPORT_ENGINE_SPEC.md` |
| `src/engine/match.js` | Zuordnung und Hinweise nach festen Regeln, jeweils mit Grund |
| `src/engine/xlsx.js` | eigener Leser und Schreiber für .xlsx mit Grenzen gegen ZIP-Bomben, unsichere Pfade, DOCTYPE und Makros |
| `src/engine/session.js` | Zustand, Rückgängig, Vorschau, Übernahme mit Kontrolllesen |
| `src/engine/migrate.js` | Umzug V5 nach V6 und zwischen Editionen, Sicherungsprüfung |
| `src/engine/export.js`, `worker.js`, `ui.js`, `i18n.js`, `app.html`, `style.css` | Ausgabe, Hintergrundverarbeitung, Oberfläche, Texte |
| `src/features.json`, `seller_config.json`, `product.py` | Funktionsmatrix, Preise, Anbieterdaten für alle Dokumente |
| `src/assets/` | Handbücher, Texte, Bilder, Videos, Pakete |
| `src/tests/` | Tests, unabhängige Python-Referenz des Imports (`reference_import.py`) |
| `13_BUILD_SYSTEM/build.py` | 14 Schritte, siehe `README_BUILD.md` |

## Entscheidungen

| Entscheidung | Grund | Preis |
|---|---|---|
| Mappe im Browser ergänzen statt Makro oder Zusatzprogramm | keine Installation, keine Makrowarnung, Daten bleiben lokal | das Ergebnis ist eine neue Datei; Excel und LibreOffice müssen sie einmal berechnen |
| Kein Fremdcode im Assistenten | nichts zu aktualisieren, nichts nachzuladen, CSP mit Skript-Hashes möglich | eigener ZIP- und XML-Code, dafür gezielt mit defekten und bösartigen Dateien getestet |
| Beträge als ganze Cent, sonst BigInt | keine Rundungsreste | Umrechnung an den Rändern |
| Unklares wird gefragt oder ausgeschlossen, nie geraten | falsche Finanzdaten sind schlimmer als eine Rückfrage | ein Klick mehr bei mehrdeutigem Datum oder „$“ |
| Mögliche Dubletten blockieren die Übernahme | zwei gleiche Beträge am selben Tag können echt sein | der Nutzer entscheidet |
| QIF nicht unterstützt | Datum und Zahlenformat sind im Format nicht festgelegt | wenige ältere Programme |
| Kein separates High-Performance-Programm | siehe `23_HIGH_PERFORMANCE_EDITION` | Obergrenze ist das Excel-Blatt |
| Power Query, Power Pivot | nicht in jeder Excel-Variante gleich, hier nicht prüfbar | – |

## Schemaversion

`schema.py` trägt die Version 6. Der Assistent liest die Produktversion vom Startblatt und lehnt ältere Mappen beim Import ab, statt Spalten zu raten; der Umzug ordnet Tabellen und Spalten über Namen zu und meldet alles ohne Gegenstück. Eine künftige Version erhöht `SCHEMA_VERSION`; die V5-Mappen unter `src/tests/fixtures` sichern den Umzug dauerhaft ab.
