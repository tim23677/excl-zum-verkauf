# Changelog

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
