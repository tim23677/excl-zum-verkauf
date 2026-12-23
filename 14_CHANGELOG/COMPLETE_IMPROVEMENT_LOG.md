# Vollständige Liste der Änderungen 6.1.0 → 6.2.0

Nachweis je Zeile: Testname oder Messung. Aus Sicht der Käufer: [Changelog](CHANGELOG.md). Liste zu 6.1.0: `00_EXECUTIVE_SUMMARY/V6_archiv/6.1.0`.

## Fehler nach Schwere

| Nr. | Schwere | Fehler | Ursache | Behebung | Nachweis |
|---:|---|---|---|---|---|
| 1 | schwer | OFX: abgeschnittene oder beschädigte Dateien wurden teilweise gelesen, Umsätze fehlten still | Suche mit regulären Ausdrücken statt Prüfung der Struktur | Baum aufbauen, bei Schaden ganze Datei ablehnen, alle `STMTTRN` zählen | `test_ofx_variants`, `files.test.js` |
| 2 | schwer | Datum still falsch bei gemischten Formen (Punkt und Strich) oder zweistelligem Jahr vorn | Reihenfolge aus der ganzen Spalte abgeleitet | Punkt und Strich getrennt beweisen, sonst Rückfrage | `test_dates_with_short_years_and_compact_times`, `boundary.test.js` |
| 3 | schwer | MT940: unlesbarer Saldo entfiel ohne Hinweis (in 6.2.0-Zwischenstand entstanden, in Prüfrunde 1 gefunden) | Saldo ohne Ergebnis übersprungen | Warnung, bei Abbruch Ablehnung | `test_mt940_closing_balance_is_never_skipped_silently` |
| 4 | schwer | Quadratische Laufzeit bei vielen gleichen Beträgen, Fingerabdrücken und Rechnungen | jeder Umsatz gegen alle gleichen verglichen | Indexe nach Tag, Name, Referenz, Wort | `robust.test.js`, `PERFORMANCE_BEFORE_AFTER.md` |
| 5 | schwer | Tastaturfokus auf Dateifeldern unsichtbar | Feld liegt hinter der Fläche | Rahmen an der Fläche | `test_keyboard_focus_is_visible_on_every_file_field` |
| 6 | schwer | Excel-Prüfung für eine Version behauptet, die nicht geprüft war (Zwischenstand) | fester Text | Text folgt der Ergebnisdatei; geänderter Generator stoppt das Packen | `test_excel_check_is_only_claimed_for_the_checked_version`, `test_start_sheet_names_the_version_that_was_checked_in_excel` |
| 7 | mittel | Steuerzeichen (NUL) und falsche Kodierung blieben unbemerkt | Zeichen nicht geprüft | entfernen und melden, in Betrag und Datum Fehler, ungültige Kodierung ablehnen | `robust.test.js`, Differenztest |
| 8 | mittel | Berichtsjahr fest auf 2026: ab 2027 leeres Dashboard | Vorgabe im Generator | leer = Geschäftsjahr des Stichtags | `test_v6_workbook.py` |
| 9 | mittel | „Marge“ und „Umsatzrendite“ gleich, DSO in zwei Berechnungen | doppelte Kennzahl, zwei Formeln | Reichweite statt Marge, Karte nutzt die 90-Tage-Formel | Neuberechnung, `test_takeover.py` |
| 10 | mittel | Fingerabdruck übersah Dateien; nach den Tests veränderte Ergebnisse konnten ins Paket | Auswahl nach Dateiendung, keine Prüfung der Ergebnisse | alle kopierten Dateien, Prüfsumme je Schritt | `test_consistency.py` |
| 11 | mittel | MT940-Text vor `?20` und vor `SVWZ+` verloren | nur bekannte Felder gelesen | Vortext bleibt erhalten | `test_mt940_text_fields` |
| 12 | mittel | Quadratische Laufzeit bei präparierten MT940-, CAMT- und Mappen-Dateien | Ausdruck je Position, Suche je Referenz | lineare Verfahren, Grenzen für Spalten und Nummern | `crafted files stay linear` |
| 13 | gering | CSV-Export: Formel hinter Trennzeichen und Anführungszeichen möglich | Muster ohne Anführungszeichen | Muster erweitert | `findings of the security review stay fixed` |

## Weitere Verbesserungen

| Bereich | Änderung | Nachweis |
|---|---|---|
| Import | OFX: Attribute, `<MEMO/>`, Kommentare und Strg-Z am Dateiende werden gelesen; CAMT mit mehreren Salden eindeutig geregelt | `test_ofx_variants`, `test_camt_several_balances_and_foreign_attributes` |
| Bedienung | nächster Schritt, Hilfe je Meldung, eigene Meldung für leere Dateien, Abschluss nennt nicht Gebuchtes getrennt | Browsertests |
| Barrierefreiheit | Kästchen 24 Pixel, Rahmen mit mehr Kontrast, Überschrift, Tabellen mit Tastatur erreichbar | axe-core, Browsertests |
| Dashboard | Karten in Gruppen, klarere Untertitel | Durchsicht |
| Bilder | Ausschnitte nach Inhalt, Schnitt an Spalten- und Zeilengrenzen, Diagrammbild je Edition | Durchsicht |
| Handbuch | Eingabefelder werden aus der leeren Mappe gelesen, Sprache der PDF gesetzt | Durchsicht |
| Markt | Fachportale und Lexware ergänzt, Abruf je Zeile, Vorschlag Team-Lizenz mit Rechenweg | `11_MARKET_RESEARCH` |
| Recht (Entwürfe) | Widerruf nach § 356 und § 356a BGB, Gewährleistungshinweis, § 312j BGB, BFSG | `09_LEGAL_DRAFTS` |
| Werkzeuge | sechs Python-Pakete und fünf GitHub-Aktionen aktualisiert, Semgrep mit Prüfsummen | `requirements.lock`, `semgrep.lock` |
| Tests | neue Dateien `details.test.js`, `files.test.js`; Mutationstest nutzt alle Testdateien | `TEST_COVERAGE_REPORT.md` |
