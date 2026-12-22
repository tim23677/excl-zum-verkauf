# Häufige Fragen (FAQ)

**1. Welche Excel-Versionen werden unterstützt?**

Die Dateien sind .xlsx und für aktuelle Desktop-Versionen von Microsoft Excel vorgesehen. Test in Excel: [Status vor Veröffentlichung eintragen].

**2. Läuft es in Google Sheets, Excel Online oder Numbers?**

Das wurde nicht getestet und wird nicht unterstützt.

**3. Muss ich Makros aktivieren?**

Nein. Die Dateien enthalten keine Makros.

**4. Brauche ich eine Internetverbindung?**

Nein. Es gibt keine Netzwerkverbindungen und keine externen Verknüpfungen.

**5. Werden Daten an Server gesendet?**

Nein. Die Daten bleiben in Ihrer Datei; der Import-Assistent blockiert Netzwerkverbindungen per Sicherheitsregel.

**6. Welche Datei soll ich öffnen: blank oder demo?**

„blank“ ist leer für Ihre Daten. „demo“ enthält erfundene Beispieldaten zum Ausprobieren. Dateien mit „industry“ sind Branchen-Demos.

**7. Wie trage ich Firmenname und Währung ein?**

Blatt „Einstellungen“, gelbe Felder. Der Währungscode ändert keine Beträge.

**8. Rechnet die Datei Währungen um?**

Nein. In der Ultimate-Edition gibt es einen Fremdwährungsrechner; Kurse tragen Sie selbst ein, es wird nichts gebucht.

**9. Wie füge ich Kategorien hinzu?**

Im Blatt „Einstellungen“ unter die letzte Zeile der Liste schreiben. Die Auswahllisten übernehmen den Eintrag.

**10. Wie ändere ich Steuersätze?**

Die Steuersätze sind eine Liste in den Einstellungen und Ihre eigenen Eingaben. Sie sind keine Steuerberatung.

**11. Wie füge ich Zeilen hinzu?**

Direkt unter der letzten Tabellenzeile schreiben. Excel erweitert Tabellen in der Regel automatisch; in Excel nicht getestet.

**12. Ich habe eine Formelspalte überschrieben. Was nun?**

Die Spalte „Prüfung“ meldet Auffälligkeiten. Kopieren Sie die Formel aus der Zeile darüber in die Zelle.

**13. Ein Blatt ist geschützt. Wie hebe ich das auf?**

Unter Überprüfen → Blattschutz aufheben. Der Schutz soll versehentliches Überschreiben verhindern. Änderungen an Formeln auf eigene Verantwortung.

**14. Das Dashboard zeigt keine Werte.**

Prüfen Sie, ob Sie die leere Version nutzen (dann ist noch nichts erfasst), sowie Berichtsjahr und Stichtag in den Einstellungen.

**15. Was ist der Stichtag?**

Das Datum, bis zu dem offene Posten, Liquidität und „Ist bis Stichtag“-Werte gerechnet werden. Siehe Hinweis im Blatt Einstellungen.

**16. Was ist der Unterschied zwischen „Gesamtes Jahr“ und „Ist bis Stichtag“?**

„Gesamtes Jahr“ enthält alle Buchungen des Berichtsjahres, „Ist bis Stichtag“ nur Buchungen bis zum Stichtag.

**17. Wie funktioniert der Bankimport?**

Import-Assistent (HTML-Datei) öffnen, CSV wählen, prüfen und in das Blatt Bankdaten einfügen. Für kleine Dateien geht auch der Schnellimport im Blatt Bankimport. Nichts wird automatisch gebucht.

**18. Welche Datumsformate kann der Bankimport lesen?**

Der Import-Assistent erkennt TT.MM.JJJJ, JJJJ-MM-TT, JJJJMMTT und MM/TT/JJJJ. Ist Tag oder Monat nicht erkennbar, wählen Sie selbst.

**19. Welches Dezimaltrennzeichen wird unterstützt?**

Komma oder Punkt. Der Assistent erkennt es; im Schnellimport stellen Sie es im Blatt Bankimport ein.

**20. Warum steht in einer Zeile „Fehler“?**

Datum oder Betrag sind nicht lesbar oder außerhalb des gültigen Bereichs. Format und Trennzeichen prüfen; Fehlerzeilen nicht übernehmen.

**21. Was sind „mögliche Duplikate“?**

Zeilen mit gleichem Datum, Betrag und Text (oder gleicher Transaktionsnummer). Sie werden erst nach Ihrer Freigabe übernommen.

**22. Was passiert mit Inhalten, die mit = + - @ beginnen?**

Die Eingabespalten sind als Text formatiert und solche Inhalte werden im Status gekennzeichnet. Fügen Sie Daten als Werte ein.

**23. Wie viele Zeilen kann ich importieren?**

Mit dem Import-Assistenten wurden bis 500.000 Zeilen mit LibreOffice geprüft; empfohlen sind bis 100.000 je Arbeitsmappe. Der Schnellimport im Blatt Bankimport ist für etwa 1.000 Zeilen gedacht. Excel: nicht getestet.

**24. Verbindet sich die Datei mit meiner Bank?**

Nein. Es gibt keine Bankanbindung.

**25. Wie lege ich Kategorieregeln an?**

Blatt „Kategorieregeln“: Stichwort, Geltungsbereich und Kategorie eintragen. Die oberste passende Regel gewinnt. Die Zeichen ? * ~ sind im Stichwort nicht erlaubt.

**26. Versendet die Datei Mahnungen?**

Nein. Die Mahnübersicht enthält Textentwürfe. Sie prüfen und versenden selbst.

**27. Berechnet die Datei Mahngebühren und Zinsen?**

Nein. Gebühren und Zinsen prüfen und tragen Sie selbst ein.

**28. Kann ich Rechnungen mit der Vorlage versenden?**

Die Vorlage ist ein Entwurf zum Drucken. Nichts wird gebucht oder versendet. Pflichtangaben (Anschrift, Steuernummer, Leistungsdatum …) prüfen und ergänzen Sie selbst.

**29. Ist das eine Buchhaltungssoftware? Ist es GoBD-konform?**

Nein, es ist ein Controlling-Werkzeug. Wir geben keine Zusicherung zur Ordnungsmäßigkeit oder GoBD-Konformität.

**30. Ersetzt das den Steuerberater?**

Nein. Es gibt keine Steuer- oder Rechtsberatung.

**31. Ist die Steuerrücklage verbindlich?**

Nein. Es ist eine Planungshilfe auf Basis eines von Ihnen gewählten Satzes, keine Steuerberechnung.

**32. Wie verlässlich ist die Liquiditätsprognose?**

Sie beruht auf Durchschnittswerten der Vergangenheit und Ihren Faktoren. Das sind Annahmen, keine Vorhersage.

**33. Wie sichere ich meine Daten?**

Vor größeren Importen und zum Jahreswechsel eine Kopie mit Datum im Dateinamen speichern, an einem zweiten Ort aufbewahren.

**34. Wie gehe ich ins neue Jahr?**

Archivkopie anlegen, dann Berichtsjahr und Stichtag in den Einstellungen anpassen oder mit der leeren Version neu beginnen. Siehe Handbuch, Abschnitt Jahreswechsel.

**35. Wie wechsle ich von Basic auf Professional?**

Daten nach Spaltenname aus den Eingabespalten kopieren und als Werte einfügen; Formelspalten nicht überschreiben. Siehe Handbuch, Abschnitt Upgrade.

**36. Kann ich mehrere Unternehmen verwalten?**

Verwenden Sie je Unternehmen eine eigene Kopie der leeren Version. Lizenzfragen regeln die Lizenzbedingungen.

**37. Darf ich Layout und Farben ändern?**

Ja, nach Aufheben des Blattschutzes. Formeln und Spaltenstruktur sollten unverändert bleiben, sonst kann die Auswertung falsch werden.

**38. Warum zeigt die englische Datei USD?**

Die englische Arbeitsmappe verwendet USD als Anzeigeformat. Es findet keine Umrechnung statt.

**39. Die Berechnung ist langsam.**

Große Importe in Etappen laden; im Zweifel die Berechnung auf manuell stellen und mit F9 neu berechnen.

**40. Zahlen werden als Text angezeigt.**

Als Werte einfügen und das Dezimaltrennzeichen prüfen.

**41. Ich sehe #NAME? oder #WERT!.**

Datei in einem unterstützten Programm öffnen und die automatische Berechnung aktivieren. Bleibt der Fehler, schicken Sie Dateiname, Programm und Version an den Support.

**42. Was sind die Branchen-Demos?**

Fünf Dateien mit erfundenen Daten für Freelancer, E-Commerce, Agenturen, Dienstleister und Handelsunternehmen. Sie zeigen typische Nutzung.

**43. Bekomme ich Updates?**

[Update-Regelung vom Verkäufer festzulegen und hier einzutragen]

**44. Kann ich das Produkt zurückgeben?**

[Widerrufs-/Erstattungsregelung vom Verkäufer nach rechtlicher Prüfung eintragen]

**45. Wo bekomme ich Hilfe?**

Handbuch, Schnellstart und Blatt „Datenqualität“ zuerst; danach Support: [Kontakt vom Verkäufer].
