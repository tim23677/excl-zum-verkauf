# Sicherheitsbericht V6 (2026-12-22)

| Prüfung | Ergebnis |
|---|---|
| Bandit | keine Befunde (Exit 0) |
| Ruff (E9, F, B, S) | keine Befunde (Exit 0) |
| pip-audit | 1 Befund: Pillow 13.0.0, CVE-2026-137940. Keine korrigierte Version angegeben; 13.0.0 ist die neueste. Pillow läuft nur beim Build mit eigenen Bildern und wird nicht ausgeliefert |
| detect-secrets | Treffer nur in Prüfsummen- und Protokolldateien (RELEASE_MANIFEST.json, eigenes Protokoll), kein Geheimnis |
| Unabhängige Code-Reviews | erstes V6-Review: 12 fachliche Fehler; Review der neuen Funktionen: 5 schwere, 4 mittlere, 1 leichter Befund. Behoben bis auf veraltete Texte in einem nicht gebauten V4-Skript (extras_gen.py) |
| SBOM | sbom.cdx.json |

Import-Assistent: offline, CSP mit SHA-256-Hashes, Worker nur aus blob:, keine Netzwerkzugriffe oder Telemetrie vorgesehen. Kein externer Penetrationstest.

**Offen (Release-Blocker):** Das Repository ist öffentlich und enthält bezahlte Kunden-ZIPs von V4/V5, auch in der Historie.
