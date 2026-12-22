# Entscheidung: keine separate High-Performance-Edition

**Gemessen (V6, 2 Kerne, 8 GB, siehe `18_PERFORMANCE_BENCHMARKS`):**

| Umsätze | Prüfen und abgleichen (Browser) | Übernehmen (Browser) | Mappe in LibreOffice öffnen | speichern |
|---:|---:|---:|---:|---:|
| 10.000 | 0,4 s | 0,6 s | 1,5 s | 3,2 s |
| 100.000 | 1,9 s | 3,4 s | 5 s | 29 s |
| 1.000.000 | 18 s | 32 s | 50 s | 317 s |

**Schluss:** Der Assistent ist nicht der Engpass. Bei großen Mengen kostet das Öffnen und Speichern der Tabellendatei am meisten Zeit, und das könnte ein Zusatzprogramm nicht ändern, solange das Ergebnis eine Excel-Datei ist. Dagegen stünden Installation, Signierung, Updates und Support auf mehreren Betriebssystemen.

**Empfehlung an Kunden:** bis etwa 100.000 Umsätze je Mappe, darüber je Jahr eine Mappe. Der Zielgruppe (Selbstständige, kleine Unternehmen) genügt das nach unserer Annahme; Nutzungsdaten dazu gibt es nicht.

**Neu prüfen, wenn** Kunden regelmäßig über 500.000 Umsätze im Jahr haben oder Auswertungen über mehrere Mappen verlangen. Dann wäre ein Werkzeug mit eigener Datenbank sinnvoll, kein schnellerer Excel-Import.
