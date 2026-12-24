# Bewertung in 50 Kategorien

Stand 23.12.2026, Version 6.2.0. **Selbsteinschätzung nach den Prüfungen, keine externe Note.** Durchschnitt der Kategorien 1 bis 49: 8,0 von 10. Die Note 10 gibt es nur mit lückenlosem Nachweis; den gibt es in keiner Zeile.

| Nr. | Kategorie | Wert | Nachweis | Was fehlt |
|---:|---|:-:|---|---|
| 1 | Funktionsumfang | 9 | Funktionsliste gegen Mappen geprüft | kein QIF, keine Fremdwährungsbuchhaltung |
| 2 | Finanzmathematische Korrektheit | 9 | 248 Szenarien gegen unabhängige Rechnung, Excel-Engine ohne Abweichung | keine Prüfung durch eine Fachperson |
| 3 | Excel-Formelqualität | 9 | alle Zellen neu berechnet, Formelregeln ohne Fund | einzelne lange Formeln |
| 4 | Excel-Kompatibilität | 7 | 19 Mappen in der Excel-Engine | Excel für Windows und Mac nicht getestet |
| 5 | Bankimport | 8 | vier Formate gegen zweite Umsetzung, über 600.000 Zufallsdateien | keine echten Bankdateien |
| 6 | Datenintegrität | 9 | Kontrolllesen Feld für Feld, jede Kürzung zweier Auszüge geprüft | drei Prüfrunden fanden noch Fälle |
| 7 | Dublettenerkennung | 9 | feldweise Schlüssel, Kombinationstests | Grenzfälle ohne Transaktionsnummer brauchen Ihre Entscheidung |
| 8 | Rechnungsabgleich | 8 | Endsaldo je Beleg geprüft, Zuordnung nur bei Eindeutigkeit | konstruierte Fälle mit 20.000 gleichen Rechnungen dauern etwa 20 s |
| 9 | Performance | 9 | bisher quadratische Fälle bis 99 % schneller, siehe Leistungsbericht | üblicher Weg kaum schneller als 6.1.0 |
| 10 | Speicheroptimierung | 8 | 1.600 MB bei 1.000.000 Zeilen | gegenüber 6.1.0 praktisch unverändert |
| 11 | Skalierbarkeit | 8 | 1.000.000 Zeilen gemessen | in Node, nicht im Browser; empfohlen bis 100.000 je Mappe |
| 12 | Codequalität | 8 | alle Prüfwerkzeuge ohne Fund | einzelne sehr dichte Funktionen |
| 13 | Softwarearchitektur | 8 | ein Schema für Mappe und Assistent | Generator trägt noch Namen alter Versionen |
| 14 | Sicherheit | 9 | zwei Durchsichten ohne schweren Fund, CSP ohne Netzwerk | kein externes Audit |
| 15 | Datenschutz | 9 | Netzwerk gesperrt, keine Speicherung von Bankdaten | keine Prüfung durch Datenschutzbeauftragte |
| 16 | Fehlerbehandlung | 9 | jede Meldung mit Hilfe, beschädigte Dateien werden abgelehnt | nicht mit Nutzern erprobt |
| 17 | Testqualität | 9 | unabhängige Referenz, Tests schlugen vor der Korrektur fehl | Oberfläche ohne Mutationstest |
| 18 | Zeilenabdeckung | 9 | 99,6 % der Import-Engine | Oberfläche wird im Browser getestet, aber nicht gemessen |
| 19 | Zweigabdeckung | 9 | 95,4 % der Import-Engine | in vier Modulen noch unter 95 % |
| 20 | Mutation Testing | 6 | 275 von 320 Fehlern nach neuen Tests bemerkt, vorher 240 | Ziel 95 % |
| 21 | Fuzz Testing | 9 | fast-check, JavaScript gegen Python, jede Kürzung | kein dauerhafter Lauf |
| 22 | Benutzerfreundlichkeit | 8 | nächster Schritt und Hilfe je Meldung | keine echten Nutzer |
| 23 | Dashboard-Design | 8 | gegliedert, einheitlich, angesehen | nur in LibreOffice angesehen |
| 24 | Accessibility | 8 | axe-core ohne Verstoß, Tastatur geprüft | kein Screenreader, PDF ohne Struktur |
| 25 | Onboarding | 8 | Startblatt, Schnellstart, Demodaten | nicht erprobt |
| 26 | Dokumentation | 8 | Handbücher aus der Mappe erzeugt | nicht von Nutzern erprobt |
| 27 | Kundensupport | 7 | FAQ, Antwortvorlagen, Diagnosebericht | noch keine echte Anfrage beantwortet |
| 28 | Produktbilder | 8 | echte Ausschnitte in lesbarer Größe, einzeln angesehen | Darstellung aus LibreOffice, nicht aus Excel |
| 29 | Produktvideos | 7 | 20 Videos erzeugt, Standbilder angesehen | ohne Ton |
| 30 | Branding | 7 | einheitliche Farben und Namen | Markenrecherche offen |
| 31 | Marketing | 7 | Aussagen auf Wahrheit geprüft | Wirkung unbekannt |
| 32 | SEO | 6 | Titel und Texte vorbereitet | kein Suchvolumen, keine Messung |
| 33 | Preisstrategie | 7 | 49 Fundstellen, Rechenweg für Teamlizenz | Zahlungsbereitschaft unbekannt |
| 34 | Kundenpakete | 9 | jedes ZIP entpackt und verglichen | Lizenztext und Anbieterdaten fehlen |
| 35 | Payhip-Vorbereitung | 8 | Ordner, Texte, Bilder je Edition | kein Testprodukt angelegt |
| 36 | Build-System | 9 | ein Befehl, geänderte Quellen stoppen den Lauf | läuft etwa 45 Minuten |
| 37 | Release Engineering | 8 | keine Pakete ohne bestandene Prüfung | Release-Workflow auf GitHub nie gestartet |
| 38 | Reproduzierbarkeit | 8 | Versionen und Prüfsummen festgelegt | leere Mappen hängen vom Tagesdatum ab |
| 39 | Microsoft-365-Validierung | 8 | 66.749 Formelzellen, 0 Abweichungen | Ablauf braucht den Konnektor |
| 40 | OneDrive-Integration | 7 | getrennte Ablage, Bestand unverändert | hier nur Dateien bis 1 MB übertragbar, drei Pakete fehlen dort |
| 41 | Erweiterbarkeit | 8 | neue Tabellen über das Schema | – |
| 42 | Wartbarkeit | 8 | Texte, Preise und Prüfstand je an einer Stelle | Wissen steckt in wenigen großen Dateien |
| 43 | Abhängigkeitsmanagement | 9 | alles festgelegt mit Prüfsummen, Meldungen geprüft | Semgrep-Regeln kommen aus dem Netz |
| 44 | Versionsmanagement | 9 | Changelog, Umzug von 6.0 und 6.1 getestet | – |
| 45 | Modulare Architektur | 8 | Lesen, Regeln, Zuordnung, Übernahme getrennt | Oberfläche in einer großen Datei |
| 46 | Rechtsvorbereitung | 5 | Entwürfe und Prüfliste mit Fundstellen | nicht anwaltlich geprüft, Anbieterdaten fehlen |
| 47 | Kundennutzen | 7 | Bankabgleich und Controlling in einer Datei | Annahme, nicht belegt |
| 48 | Kommerzielles Potenzial | 6 | Preise im Rahmen vergleichbarer Angebote | keine Verkäufe, keine Nachfragedaten |
| 49 | Produktzuverlässigkeit | 8 | alle Tests bestanden, kein bekannter schwerer Fehler | kein Einsatz bei Kunden |
| 50 | Gesamtqualität | 8 | Durchschnitt aller Zeilen gerundet | externe Nachweise fehlen |

## Was nur von außen möglich ist

Test in Excel für Windows oder Mac, echte Bankdateien, echte Nutzer, Anwalt, Markenrecherche, erste Verkäufe. Erst damit können die Kategorien 4, 5, 22, 30, 33, 46, 47 und 48 steigen. Liste: [offene Aufgaben](REMAINING_EXTERNAL_REQUIREMENTS.md).
