# Changelog

## 6.0.0 (Release Candidate)

Behoben (Import-Assistent):
- Nicht geschlossene Anführungszeichen führen nicht mehr Buchungen zusammen: Abbruch mit Zeilennummer oder Fehlerzeile.
- Fremdwährungen im Betragsfeld („100 USD“) werden nicht mehr als Euro gelesen.
- Widersprüchliche Vorzeichen werden nicht mehr stillschweigend umgedreht.
- Mögliche Dubletten sind standardmäßig nicht mehr im Export.
- Ungültige Steuersätze (z. B. -100 %) erzeugen keine gültigen Zeilen.
- Verschluckte Zeilen durch fehlende Anführungszeichen, Saldozeilen, vorgemerkte/abgelehnte Umsätze und Platzhalter-Referenzen werden erkannt; Gebühren werden gemeldet (nicht automatisch gebucht).
- Gemischte Datumsformate sperren die Übernahme; Zeilennummern sind echte Dateizeilen.
- Textexport hat jetzt wie das Blatt 10 Spalten; der Filter im Blatt „Bankdaten“ deckt den ganzen Eingabebereich ab.

Neu:
- Mehrere Dateien, Importregister, Importprofile, Freigaben und Korrekturen mit Änderungsprotokoll, Suche, Fehlerliste, Saldenabstimmung, Kurse, Fortschritt und Abbruch, strengere Content-Security-Policy.

## 5.0.0

Neu:
- Import-Assistent: eigenständige Offline-HTML-Datei (DE/EN) mit Erkennung von Kodierung, Trennzeichen, Datums- und Zahlenformat, Spaltenzuordnung, Duplikaten, Stornos, Fehlerprotokoll, Kategorieregeln und Schutz vor CSV-Formeln.
- Blätter „Bankdaten“ (nur Werte), „Bankauswertung“ und „Unternehmensgesundheit“ (Professional und Ultimate).
- Überarbeitete Startseite mit Schritten und Navigation.
- Reproduzierbarer Leistungsvergleich V4/V5 (18_PERFORMANCE_BENCHMARKS).

Geändert:
- Der formelbasierte Bankimport bleibt als Schnellimport für kleine Dateien erhalten.

Bekannte Grenzen: siehe 16_OPEN_ITEMS (u. a. Microsoft Excel nicht getestet).

## 4.0.0
Vier Editionen, Bankimport per Formeln, Mahnübersicht, Controlling-Blätter, Branchen-Demos. Unverändert im Git-Tag `v4.0.0-final`.
