# Sicherheitsbericht 6.2.0 (2026-12-23)

Selbstprüfung mit freien Werkzeugen, kein externes Audit und kein Penetrationstest. Rohausgaben: `10_QUALITY_ASSURANCE/v6`. Stückliste: `sbom.cdx.json`.

## Werkzeuge

| Prüfung | Ergebnis |
|---|---|
| Ruff (E, F, W, I, B, S, UP, C4, SIM, RET, PLE) | keine Funde. Drei Regeln sind mit Begründung in `pyproject.toml` abgeschaltet |
| mypy (Produktfakten, Schema, Bündelung, Pakete, Dokumente, Videos, Build) | keine Funde |
| Bandit, mittel und hoch | keine Funde |
| Semgrep Community, Regeln für Python und JavaScript | keine Funde |
| Gitleaks, Arbeitsstand und verfügbare Historie | keine Geheimnisse |
| pip-audit und OSV-Scanner | ein bekannter Fund, siehe unten |

Kein Virenscanner war verfügbar.

## Offener Fund: Pillow 13.0.0, CVE-2026-137940 (GHSA-rr9w-vmjp-9cg9, mittel)

- **Was:** Absturz in `ImageMath` bei Division durch −1 mit präparierten Bildern.
- **Stand am 2026-12-23:** 13.0.0 ist die neueste Version auf PyPI und als betroffen gemeldet. Die Korrektur ist im Pillow-Quellcode vorhanden, aber noch nicht als reguläre Version erschienen.
- **Betroffenheit:** Pillow läuft nur beim Bauen und verarbeitet nur selbst erzeugte Bilder. `ImageMath` wird nicht verwendet; `test_imagemath_is_not_used` hält das fest. Kunden erhalten kein Pillow.
- **Behandlung:** Risiko akzeptiert, mit genau dieser Kennung im Build hinterlegt. Jeder andere Fund stoppt den Build. Sobald eine korrigierte Version erscheint: Version in `requirements.txt` anheben und die Ausnahme in `build.py` löschen.

## Bedrohungen und Schutz

| Bedrohung | Schutz | Nachweis |
|---|---|---|
| Formel- und CSV-Injection | Bankdaten werden als Text geschrieben, führende Formelzeichen erhalten einen Punkt | `engine.test.js`, `test_takeover.py`, Browsertests |
| Cross-Site-Scripting | nur `textContent`, kein `innerHTML`; CSP erlaubt Skripte nur per Prüfsumme | Quelltextprüfung und Browsertest mit eingeschleustem HTML |
| Netzwerkverbindungen, Datenabfluss | CSP `default-src 'none'`, `connect-src 'none'`; der Browser blockiert jeden Versuch | Browsertest |
| XML-Angriffe | DOCTYPE und ENTITY werden abgelehnt, keine externen Auflösungen | Tests mit CAMT-Datei und Arbeitsmappe |
| ZIP-Bomben, unsichere Pfade, Makros | Grenzen für Anzahl, Größe und Packverhältnis; Pfade mit `..`, absolute Pfade und Makros werden abgelehnt | `test_hostile_workbooks_are_refused` |
| Beschädigte Dateien | Prüfsumme jedes gelesenen und jedes unverändert kopierten ZIP-Teils, Meldung statt Teilergebnis | derselbe Test |
| Ressourcenerschöpfung | 200 MB je Datei, Hintergrundverarbeitung, Abbrechen; präparierte CSV- und XML-Dateien brechen sofort ab statt quadratisch zu rechnen | `engine.test.js`, `robust.test.js`, Lasttest mit 400.000 Zeilen, Messungen bis 1.000.000 |
| Datenverlust | Originale werden nie verändert; Übernahme erst nach Kontrollsumme und Kontrolllesen; Zellen unter einer Tabelle werden nie überschrieben | `test_takeover.py` |
| Gespeicherte Daten im Browser | nur nach Zustimmung; nie Umsätze, aber Regeln (Stichwörter können Namen enthalten), Formatprofile und Dateinamen. Lange Ziffernfolgen in Dateinamen werden ausgeblendet | Browsertest |
| Lieferkette | GitHub-Aktionen auf Commit festgelegt, Python-Pakete mit Prüfsummen, Gitleaks und OSV-Scanner mit Prüfsumme, Workflow nur mit Leserecht. Semgrep wird mit Prüfsummen in einer eigenen Umgebung installiert (`24_DEV_TOOLS/semgrep.lock`), lädt aber seine Regeln aus dem Netz | `.github/workflows` |

## Unabhängige Durchsicht am 2026-12-22

Getrennte Prüfläufe durch KI-Agenten ohne Kenntnis der Entstehung (Finanzlogik, Sicherheit und Robustheit, Architektur und Freigabe). Das ersetzt keine Prüfung durch Menschen. Codeausführung, Skripteinschleusung und Datenabfluss waren nicht möglich. Behoben und mit Tests belegt wurden unter anderem:

- doppelte Zeilennummern, wenn Zeilen in „Bankdaten“ geleert waren; überschriebene Notizen unter Tabellen; fehlende Formeln in Mappen, die LibreOffice gespeichert hatte
- zweiter Klick auf „Abbrechen“ spielte Schritte doppelt ein; Auswahl wanderte nach dem Entfernen einer Datei auf andere Umsätze
- quadratische Laufzeit bei präparierten Dateien; Konto namens `__proto__`; Formelzeichen in voller Breite
- Formeln in Eingabespalten (zum Beispiel `=119/1.19`) hätten importierte Beträge überschrieben; Eingabespalten kommen jetzt aus dem Schema, fehlende Ergebnisse und Fehlerwerte werden gemeldet
- Transaktions-IDs mit führendem Formelzeichen wurden beim zweiten Import nicht wiedererkannt

## Unabhängige Durchsicht am 2026-12-23

Kein kritischer Fund. Behoben und mit Tests belegt:

- **Freigabe:** Eine fehlgeschlagene oder übersprungene Prüfung konnte trotzdem zu Paketen führen, weil der alte Erfolg gespeichert blieb und Tests nicht zum Fingerabdruck gehörten. Jetzt ungültig, sobald ein Schritt beginnt.
- **Laufzeit:** Präparierte Mappen von wenigen Kilobyte mit nicht geschlossenen Elementen rechneten quadratisch. Jetzt Abbruch nach höchstens drei Sekunden im Test.
- **CSV-Export:** Wird die Datei am falschen Trennzeichen geteilt, entsteht keine Formel mehr.
- **Speicherung im Browser:** Der Text versprach mehr, als er hielt, und Dateinamen konnten Kontonummern enthalten.
- Tabellen mit Namen wie `constructor` führten zu einer unverständlichen Meldung.

Ohne Ergebnis angegriffen: Skripteinschleusung, Netzwerkzugriff, falsche ZIP-Größenangaben, zwölf präparierte Bankdateien, Rechte der Workflows.

## Unabhängige Durchsicht zu 6.2.0 (2026-12-23, zwei Runden)

Kein kritischer und kein schwerer Fund. Behoben und mit Tests belegt:

- **Versteckte Umsätze:** Ein Kommentar in einer OFX-Datei hätte Umsätze ohne Meldung verdecken können (in der Entwicklung von 6.2.0 entstanden). Solche Dateien werden abgelehnt.
- **Laufzeit:** Präparierte MT940-, CAMT- und Arbeitsmappen-Dateien rechneten quadratisch (Schrägstriche, viele Referenzen, leere Salden, wiederholte Marken, sehr lange Belegnummern). Jetzt linear; Zeichen und Spalten sind begrenzt.
- **CSV-Export:** Eine Formel hinter Trennzeichen und Anführungszeichen ist entschärft (956.022 Felder nachgeprüft).
- **Release:** Ergebnisse, die nach den Tests in `build/` verändert werden, stoppen das Packen. Der Fingerabdruck umfasst jede kopierte Datei. Verknüpfungen (Symlinks) und Dateien außerhalb von Git gelangen nicht ins Paket.
- **Lieferkette:** Semgrep und das Installationsskript von .NET mit Prüfsumme, Versionseingabe des Release-Workflows geprüft, GitHub-Aktionen auf aktuelle Versionen festgelegt.
- **Diagnosebericht:** enthält nur bekannte Währungscodes, keinen freien Text aus der Mappe.

Ohne Ergebnis angegriffen: elf Wege für Netzwerkzugriffe aus der Seite, Skripteinschleusung über Namen und Dateinamen, 400.000 Zufallstexte gegen die Kommentarbehandlung.

## Restrisiken

- Der Blattschutz ohne Passwort ist kein Sicherheitsmerkmal. Vertrauliche Mappen brauchen ein Dateikennwort oder ein verschlüsseltes Laufwerk.
- `style-src 'unsafe-inline'` ist erlaubt. Es betrifft nur Darstellung, keine Skripte.
- Kunden sollten den Assistenten nur aus dem Originalpaket öffnen. `SHA256SUMS.txt` liegt bei.
- Das Repository ist öffentlich und enthält die verkauften Pakete. Die Sichtbarkeit wurde auftragsgemäß nicht geändert; empfohlen ist privat.
