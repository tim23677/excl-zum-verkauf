# Changelog

## 6.1.0 – Ultimate Commercial Edition (Release Candidate)

**Warum Sie 6.0.0 nicht verkaufen sollten:** Alle Ultimate-Dateien von 6.0.0 meldet Microsoft Excel als beschädigt. In Professional und Ultimate zeigte der Schnellimport in Excel falsche Kategorien. LibreOffice und openpyxl bemerkten beides nicht. Gefunden wurde es mit der Excel-Engine von Microsoft 365.

**Behoben, in Excel sichtbar**
- Zwei Namen waren in Ultimate doppelt vergeben, und die Beschriftung des Prognosediagramms war als Zahl gespeichert. Excel verweigerte deshalb die Datei.
- Kategorieregeln im Blatt „Bankimport“ werteten in Excel nur eine Regel aus. Jetzt gleiches Ergebnis in beiden Programmen.
- Die Angebotsvorlage zeigte ohne Firmennamen eine 0.
- Leerzeichen am Rand eines Stichworts führten in Mappe und Assistent zu verschiedenen Kategorien.

**Behoben, Datensicherheit beim Import**
- Umsätze, deren Texte Trennzeichen enthielten, konnten als Dublette verwechselt und still ausgelassen werden (`A|B` + `C` gegen `A` + `B|C`).
- Begann ein Name mit `+`, `-`, `=` oder `@`, wurde der Umsatz beim zweiten Import derselben Datei noch einmal gebucht.
- Dieselbe Transaktions-ID einmal mit und einmal ohne Konto wurde zweimal gebucht. Jetzt Rückfrage.
- Derselbe Umsatz aus zwei Bankformaten (CSV und CAMT) führt jetzt zu einer Rückfrage.
- Wurde ein ausgelassener Umsatz später doch übernommen, konnte er eine Rechnung ein zweites Mal begleichen.
- Nach einem Regelwechsel belegten ausgelassene Umsätze weiter ihre Rechnung.
- Beträge und Summen außerhalb des in Excel exakten Bereichs werden mit Grund abgelehnt statt gerundet.
- Texte wie `_x0041_` hätte Excel als „A“ angezeigt.

**Behoben, Bankformate**
- CAMT: Strukturierte Zahlungsreferenzen (`RF18…`) und Rechnungsnummern aus den Belegangaben stehen jetzt im Verwendungszweck und helfen bei der Zuordnung.
- MT940 mit Schrägstrich-Codes (`/NAME/…/IBAN/…/REMI/…`, üblich in den Niederlanden und Belgien): Name, IBAN, Referenz und Zweck werden getrennt. Hatte die Bank keine Referenz geliefert, erkennt der Assistent mit 6.0.0 übernommene Umsätze dieser Art nicht als Dubletten.

**Behoben, Umzug**
- Selbst eingetragene Formeln in Eingabefeldern gingen ohne Hinweis verloren. Jetzt wird ihr Wert übernommen und im Protokoll genannt.

**Neu**
- Nach Übernahme und Umzug wird die fertige Datei zurückgelesen und jedes geschriebene Feld verglichen, nicht nur Summen. Jede Abweichung stoppt den Vorgang.
- Automatische Tests auch in Firefox und WebKit.
- Prüfmappen, die sich in Excel selbst auswerten, und Regeln, die von Excel abgelehnte Dateien schon im Build erkennen.
- Bedienung per Tastatur: Der Fokus bleibt nach jeder Entscheidung in derselben Zeile. Fehlermeldungen bleiben stehen und nennen Zeile und Grenze. Dateiliste passt auf das Telefon.

**Schneller**
- Bei 250.000 Umsätzen 32 %, bei 1.000.000 64 % schneller. Ab 100.000 Umsätzen mindestens 60 % weniger Arbeitsspeicher. Einzelheiten: `18_PERFORMANCE_BENCHMARKS/PERFORMANCE_BEFORE_AFTER.md`.

**Geändert**
- Paketnamen enden auf `_FINAL.zip`. Der Build verweigert Pakete, wenn eine Prüfung fehlschlug, übersprungen wurde oder von einem anderen Stand stammt.
- CSV-Export: Texte sind auch dann harmlos, wenn ein Programm die Datei am falschen Trennzeichen teilt.

## 6.0.0 – Diamond Commercial Edition (Release Candidate)

**Neu**
- Import-Assistent schreibt geprüfte Umsätze selbst in eine Kopie der Arbeitsmappe: Zahlungen, Einnahmen, Ausgaben, Geldbewegungen und Nachweis, mit Kontrollsummen und Kontrolllesen.
- Zuordnung zu Rechnungen (auch Sammelzahlung, Teilzahlung, Skonto, Erstattung), vorhandenen Ausgaben und Kategorien; jeder Vorschlag nennt seinen Grund.
- CAMT.053, MT940 und OFX zusätzlich zu CSV; mehrere Dateien und Konten; Suche, Filter, Mehrfachbearbeitung, Rückgängig, Profile, Abbrechen.
- Hinweise auf wiederkehrende, ungewöhnliche, gestiegene und ausgebliebene Zahlungen.
- Umzug von V5 und zwischen Editionen, Prüfung und Vergleich von Sicherungen (alle Editionen).
- Blatt „Geldbewegungen“, Abgleich in „Bankauswertung“, „Brutto lt. Beleg“, abweichendes Geschäftsjahr, einstellbare Grenze für Steuersätze.
- Startseite mit Fortschritt, Handlungsbedarf auf dem Dashboard, zehn Frühwarnungen.

**Behoben (Fehler aus V5)**
- Fremdwährungen wurden ohne Warnung wie Euro behandelt. Jetzt Kurs oder Ausschluss.
- Ein fehlendes Anführungszeichen in einer CSV verschluckte alle folgenden Umsätze. Jetzt wird nur die betroffene Zeile ausgeschlossen.
- Widersprüche zwischen Vorzeichen und Soll/Haben wurden still aufgelöst. Jetzt Fehler.
- Echte Doppelzahlungen und Dubletten wurden gleich behandelt. Jetzt drei Fälle.
- Steuersätze über 100 % wurden angenommen. Jetzt Prüfung in Mappe, Regeln und Assistent.
- Der Kassenbestand blieb am Ende des Geschäftsjahres stehen, obwohl Forderungen bis zum Stichtag weiterliefen. Jetzt gilt überall der Stichtag.
- Lag das Anfangsdatum mitten im Jahr, zählten frühere Zahlungen in der Monatsauswertung zusätzlich zum Anfangsbestand.
- Die Szenario-Basis zählte einen angefangenen Monat als vollen. Jetzt nach Tagen.
- Verkaufsunterlagen verwiesen auf V4-Pakete. Jetzt erzeugt und bei jedem Build geprüft.
- Bankdaten endeten still bei Zeile 500.005. Jetzt bis zur Grenze des Excel-Blatts, darüber mit Meldung.
- Demodaten enthielten Lieferanten, die nicht zur Kostenart passten; Bankdaten der Branchen-Demos passten nicht zu den Buchungen.
- Testreferenz rundete halbe Cent bei einzelnen Beträgen falsch (die Mappe rechnete richtig).

**Geändert**
- Der Schnellimport per Formeln bleibt für kleine Dateien erhalten.
- Importkern neu geschrieben, Ruff, mypy, Bandit und Semgrep ohne offene Funde.

## 5.0.0
Import-Assistent (Prüfen und Kopieren), Blätter „Bankdaten“, „Bankauswertung“, „Unternehmensgesundheit“.

## 4.0.0
Vier Editionen, Bankimport per Formeln, Mahnübersicht, Controlling-Blätter, Branchen-Demos.
