# Vollständige Liste der Änderungen 6.0.0 → 6.1.0

Nachweis je Zeile: Testname oder Messung. Änderungen aus Sicht der Käufer stehen im [Changelog](CHANGELOG.md).

| Bereich | Änderung | Dateien | Nachweis |
|---|---|---|---|
| Excel | doppelte Namen entfernt, Definition doppelter Namen ist jetzt ein Fehler | `generator/ultimate.py`, `fw.py` | Excel-Engine: vorher „beschädigt“, jetzt PASS |
| Excel | Diagrammbeschriftung als Text | `generator/v4_dash.py` | Excel-Engine |
| Excel | Regelsuche mit `AGGREGATE`, Stichwort ohne Randleerzeichen | `generator/v4_pro.py` | Excel-Engine, Fälle V05, V09, V10 |
| Excel | leerer Firmenname, breitere Spalte und höhere Zeilen in der Mahnübersicht | `generator/v4_pro.py` | Neuberechnung aller Mappen |
| Import | Schlüssel aus mehreren Feldern mit Längenangabe | `engine/engine.js` | `integrity.test.js` 1–3 |
| Import | Rückfrage bei gleichem Umsatz aus anderem Format, gleiche ID mit und ohne Konto | `engine/engine.js` | `integrity.test.js`, Differenztest |
| Import | Schutzzeichen vor Formelzeichen zählt beim Vergleich nicht | `engine/engine.js` | `integrity.test.js` |
| Import | Grenzen für Einzelbetrag, Umrechnung und Summe | `engine/parse.js`, `engine.js`, `session.js` | `integrity.test.js`, `boundary.test.js` |
| Import | kein Beleg wird ohne Entscheidung doppelt beglichen, unabhängig von der Reihenfolge | `engine/session.js` | `integrity.test.js` |
| Übernahme | Kontrolllesen Feld für Feld | `engine/session.js` | `integrity.test.js` mit absichtlich verfälschter Datei |
| Umzug | Kontrolllesen, eigene Formeln, geleerte Vorgaben, Prognosemonate | `engine/migrate.js` | `integrity.test.js`, `test_takeover.py` |
| Leistung | Mappe wird gestreamt gelesen und geschrieben, gemeinsame Texte, weniger Objekte je Zeile | `engine/xlsx.js`, `session.js`, `match.js` | `PERFORMANCE_BEFORE_AFTER.md` |
| Sicherheit | lineare Suche statt verschachtelter Ausdrücke beim Lesen von Mappen | `engine/xlsx.js` | `integrity.test.js` |
| Sicherheit | CSV harmlos bei jedem Trennzeichen, `_xHHHH_` in Texten | `engine/export.js`, `xlsx.js` | `integrity.test.js` |
| Bedienung | Fokus, Fehlermeldungen, Telefonansicht, Kontrast, Rückfragen nacheinander | `engine/ui.js`, `style.css` | Browsertests, axe-core |
| Texte | ein Ort für den Stand der Excel-Prüfung, richtige Browserangaben, Kernaussage je Edition | `product.py`, `assets/*` | `test_consistency.py`, Durchsicht |
| Markt | acht deutsche und internationale Vergleichsangebote ergänzt | `assets/docs_gen.py` | Fundstellen mit Abrufdatum |
| Tests | 33 neue Node-Tests, 6 neue Browsertests, drei Browser statt einem | `tests/*` | Build |
| Build | Fehlschlag macht Folgeschritte ungültig, Tests zählen zum Fingerabdruck, keine Pakete ohne Regression und Scanner | `13_BUILD_SYSTEM/build.py` | Nachstellung im Audit |
| Build | `excel_rules.py` prüft jede Mappe und jedes Paket | `generator/excel_rules.py`, `assets/package.py` | Build |
| Arbeitsweise | `CLAUDE.md` mit festen Regeln | – | – |
