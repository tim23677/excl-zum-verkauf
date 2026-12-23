# Was nur Sie tun können

Bis diese Punkte erledigt sind, bleibt der Stand ein Release Candidate.

| Nr. | Aufgabe | Wo | Aufwand geschätzt |
|---|---|---|---|
| 1 | Eine Ultimate- und eine Professional-Demo in Excel unter Windows oder Mac öffnen, etwas eintragen, Diagramme und Druckvorschau ansehen. Besser: ganzes Protokoll | `17_EXCEL_COMPATIBILITY_TESTS/excel_test_protocol.csv` | 30 Minuten bis 3 Stunden |
| 2 | Anbieterdaten eintragen, danach neu bauen | `12_SOURCE_CODE/src/seller_config.json` | 15 Minuten |
| 3 | Lizenz, Widerruf, Datenschutz und Impressum rechtlich prüfen lassen | `09_LEGAL_DRAFTS` | extern |
| 4 | Namen „Optivance“ und „Business Control Pro“ im Markenregister prüfen (DPMA, EUIPO) | – | 1 Stunde, im Zweifel extern |
| 5 | Preise festlegen, Steuerfragen zu den Verkäufen klären | `11_MARKET_RESEARCH` | – |
| 6 | Repository auf privat stellen. Es enthält die Verkaufsdateien | GitHub, Settings | 1 Minute |
| 7 | Eigenen Kontoauszug-Export auf dem eigenen Rechner im Assistenten ausprobieren | `Optivance_Import_Assistent.html` | 15 Minuten |
| 8 | Drei bis fünf Personen testen lassen | `21_USER_TESTING/TESTPLAN.md` | je 30 Minuten |
| 9 | Produkte bei Payhip anlegen, Testkauf, ZIP entpacken | `02_PAYHIP_UPLOAD_READY` | 2 Stunden |

Punkt 1 ist der wichtigste: In 6.0.0 fiel erst mit Excel auf, dass keine Ultimate-Datei zu öffnen war.
