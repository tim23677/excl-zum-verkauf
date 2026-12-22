# Sicherheitsbericht V6 (2026-12-22)

| Prüfung | Ergebnis |
|---|---|
| Bandit | keine Befunde (Exit 0) |
| Ruff (E9, F, B, S) | 45 Hinweise: 21× unbenutzte Variable, 10× zip ohne strict, 7× unbenutzte Schleifenvariable, 6× Pseudozufall (nur Testdaten), 1× Schleifenvariable in Closure. Nicht behoben |
| pip-audit | 1 Befund: Pillow 13.0.0, CVE-2026-137940. Keine korrigierte Version angegeben; 13.0.0 ist die neueste. Pillow läuft nur beim Build mit eigenen Bildern und wird nicht ausgeliefert |
| detect-secrets | 1 Treffer in RELEASE_MANIFEST.json (SHA-256-Prüfsumme, kein Geheimnis) |
| Unabhängiges Code-Review | XSS, CSP, Formel-Injektion, Betragsparser ohne Befund; 12 fachliche Fehler gemeldet und behoben |
| SBOM | sbom.cdx.json |

Import-Assistent: offline, CSP mit SHA-256-Hashes, Worker nur aus blob:, keine Netzwerkzugriffe oder Telemetrie vorgesehen. Kein externer Penetrationstest.

**Offen (Release-Blocker):** Das Repository ist öffentlich und enthält bezahlte Kunden-ZIPs von V4/V5, auch in der Historie.
