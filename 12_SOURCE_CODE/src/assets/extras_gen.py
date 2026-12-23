"""Longer marketing, support and legal texts, called by docs_gen.py. All texts are drafts; no company data, reviews or figures are invented."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import product as PR  # noqa: E402 - needs the path above

SELLER = PR.seller("email")
BANNER_EN = "DRAFT – NOT LEGAL ADVICE. Have it reviewed by a professional before publication. Details in [ ] are still missing.\n"
BANNER = "ENTWURF – KEINE RECHTSBERATUNG. Vor Veröffentlichung fachkundig prüfen lassen. Angaben in [ ] fehlen noch.\n"


def w(root, rel, text):
    path = os.path.join(root, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text.strip() + "\n")


# ------------------------------------------------------------------ marketing
TOPICS = [
    ("Einnahmen und Ausgaben an einem Ort", "Lite"), ("Was zeigt Ihr Überschuss wirklich?", "Lite"), ("Stichtag statt Bauchgefühl", "Lite"),
    ("Datenqualität prüfen, bevor Sie entscheiden", "Lite"), ("Jahresvergleich: was hat sich verändert?", "Basic"), ("Budget je Kategorie planen", "Basic"),
    ("Sparziele sichtbar machen", "Basic"), ("Fixkosten kennen", "Basic"), ("Wiederkehrende Posten in der 12-Monats-Vorschau", "Basic"),
    ("Offene Rechnungen im Blick", "Professional"), ("Altersstruktur der Forderungen", "Professional"), ("Mahntexte vorbereiten, selbst versenden", "Professional"),
    ("Kontoauszug prüfen und übernehmen, ohne Bankverbindung", "Professional"), ("Kategorieregeln sparen Tipparbeit", "Professional"), ("Mögliche Duplikate erkennen", "Professional"),
    ("Steuerrücklage als Planungshilfe", "Professional"), ("Monatsabschluss mit Checkliste", "Professional"), ("Angebotsvorlage zum Ausfüllen", "Professional"),
    ("Projektergebnis je Projekt", "Ultimate"), ("Lagerbestand und Meldebestand", "Ultimate"), ("Preise nachvollziehbar kalkulieren", "Ultimate"),
    ("Break-even verstehen", "Ultimate"), ("Szenarien vergleichen", "Ultimate"), ("12 Monate Liquidität nach Ihren Annahmen", "Ultimate"),
    ("Stresstest: Kunden zahlen später", "Ultimate"), ("Darlehen und Tilgungsplan", "Ultimate"), ("Investition durchrechnen", "Ultimate"),
    ("Abos und Kündigungsfristen", "Ultimate"), ("Lokal in Excel, ohne Abo", "alle"), ("Welche Edition passt?", "alle"),
]
# one concrete sentence per topic, in the same order
POINTS = [
    "Jede Buchung landet in einer Tabelle mit Kategorie und Steuersatz, das Dashboard rechnet sofort mit.",
    "Umsatz minus Ausgaben, netto. Er ist kein steuerlicher Gewinn, und genau das steht auch dabei.",
    "Alle Kennzahlen zählen bis zu einem Tag, den Sie festlegen. Leer heißt heute.",
    "Ein eigenes Blatt zählt fehlende Kategorien, doppelte Nummern und überschriebene Formeln.",
    "Zwei volle Geschäftsjahre nebeneinander, Monat für Monat, mit Veränderung in Euro und Prozent.",
    "Jahresplan eintragen, der Plan bis zum Stichtag wird anteilig gerechnet und mit dem Ist verglichen.",
    "Zielbetrag und Monatsbeitrag eintragen. Die Mappe nennt Fehlbetrag und voraussichtliches Datum.",
    "Miete im Monat, Versicherung im Jahr, Beitrag im Halbjahr: alles auf den Monat umgerechnet.",
    "Sie sehen, in welchem Monat welche Zahlung ansteht.",
    "Offen, teilbezahlt, überfällig: Der Status folgt aus den Zahlungen, nicht aus einem Häkchen.",
    "1–30, 31–60, 61–90 und über 90 Tage überfällig, je Kunde.",
    "Der Text enthält Rechnungsnummer, Betrag und Fälligkeit. Senden bleibt Ihre Entscheidung.",
    "Der Import-Assistent läuft offline im Browser, liest CSV, CAMT.053, MT940 und OFX und zeigt zu jedem Vorschlag den Grund.",
    "„Miete“ im Verwendungszweck gleich Kategorie Miete: einmal festlegen, beim nächsten Import gilt es.",
    "Gleicher Tag, gleicher Betrag, ähnlicher Name: Der Assistent fragt nach, statt still zu löschen.",
    "Die Übersicht stellt Steuer auf Einnahmen und Ausgaben gegenüber. Planungshilfe, keine Steuerberatung.",
    "Zahlen des Monats, Vorjahresmonat und eine Liste, die Sie abhaken.",
    "Positionen eintragen, Summe und Steuer rechnet die Vorlage. Pflichtangaben ergänzen Sie selbst.",
    "Umsatz und Kosten über die Spalte „Projekt“ zuordnen, Ergebnis und Marge erscheinen je Projekt.",
    "Zugänge und Abgänge buchen, Artikel unter dem Meldebestand werden markiert.",
    "Material, Zeit, Gemeinkosten, Gewinn: Jeder Schritt der Kalkulation steht in einer eigenen Zeile.",
    "Fixkosten, Preis und variable Kosten eintragen, die Menge zur Gewinnschwelle steht darunter.",
    "Worst, Basis, Best Case mit Ihren eigenen Faktoren. Annahmen, keine Vorhersage.",
    "Die Prognose schreibt Ihren Durchschnitt mit Ihren Faktoren fort und zeigt den tiefsten Kassenstand.",
    "60 Tage Zahlungsverzug eintragen und sehen, in welchem Monat das Geld knapp wird.",
    "Betrag, Zins und Laufzeit ergeben Rate, Zinsen gesamt und Restschuld je Monat.",
    "Kapitalwert, interner Zins und Amortisation aus Ihren Zahlungsströmen.",
    "Nächste Verlängerung und letzter Kündigungstag je Vertrag. Gekündigt wird nichts automatisch.",
    "Keine Cloud, kein Konto, kein Makro. Die Datei liegt auf Ihrem Rechner und gehört Ihnen.",
    "Nur erfassen: Lite. Planen: Basic. Rechnungen und Bank: Professional. Projekte, Lager, Prognose: Ultimate.",
]
SCRIPTS = [
    ("Überblick in 20 Sekunden", "Dashboard zeigen", "Einnahmen, Ausgaben und Liquidität auf einem Blatt."),
    ("Offene Rechnungen", "Blatt Forderungen", "Wer schuldet noch wie viel, und seit wann?"),
    ("Bankimport", "Kontoauszug im Import-Assistenten öffnen", "Rechnungen werden erkannt. Übernommen wird erst nach Ihrer Bestätigung."),
    ("Mahnentwurf", "Blatt Mahnwesen", "Der Text liegt bereit. Versendet wird nur von Ihnen."),
    ("Budget", "Abweichung zeigen", "Wo liegt Ihr Ist über dem Plan?"),
    ("Break-even", "Eingaben ändern", "Ab welcher Menge trägt sich das Angebot?"),
    ("Stresstest", "Zahlungsverzug simulieren", "Was passiert mit der Kasse, wenn Zahlungen später kommen?"),
    ("Datenqualität", "Hinweisliste", "Erst prüfen, dann entscheiden."),
    ("Branchen-Demo", "Demo öffnen", "Mit fiktiven Daten ausprobieren, bevor Sie eigene erfassen."),
    ("Lite zum Start", "Lite-Dashboard", "Kostenlos beginnen, später wechseln."),
]


def marketing(root):
    d = "07_MARKETING_AND_SEO/"
    weeks = [("Woche 1: Vorbereitung", ["Payhip-Entwürfe anlegen", "Lite als kostenloses Produkt vorbereiten", "Testkauf durchführen", "Support-Postfach prüfen", "Shoptexte und Anbieterdaten gegenlesen", "Dateien im Shop herunterladen und öffnen", "Bilder und Videos hochladen"]),
             ("Woche 2: Sanfter Start", ["Lite veröffentlichen", "Pin 1–3", "Beitrag 1–3", "Video 1 (Überblick)", "Rückfragen sammeln", "FAQ ergänzen", "Woche auswerten"]),
             ("Woche 3: Bezahleditionen", ["Basic und Professional veröffentlichen", "Pin 4–10", "Beitrag 4–12", "Video 2–4", "Willkommensserie für Einwilligende einschalten", "Rückfragen beantworten", "Woche auswerten"]),
             ("Woche 4: Ultimate", ["Ultimate veröffentlichen", "Pin 11–20", "Beitrag 13–24", "Video 5–8", "Upgrade-Hinweis an Einwilligende", "Preise nicht ohne Daten ändern", "Woche auswerten"])]
    lines = ["# 30-Tage-Launchplan (Entwurf)", "", "Tag 1 beginnt erst, wenn Excel-Test, Rechtstexte und Anbieterdaten fertig sind (`15_RELEASE_CHECKLIST`)."]
    day = 1
    for title, tasks in weeks:
        lines += ["", f"## {title}", ""]
        for t in tasks:
            lines.append(f"- Tag {day}: {t}")
            day += 1
    lines += ["- Tag 29: Verkäufe, Rückfragen und Rückgaben zusammenfassen", "- Tag 30: Nächste Schritte entscheiden"]
    w(root, d + "launch_plan_30_days.md", "\n".join(lines))
    posts = ["# 30 Social-Media-Beiträge (Entwurf)", "", "Zu jedem Beitrag ein passendes echtes Produktbild verwenden. Keine Bewertungen oder Rabatte behaupten."]
    for i, ((t, ed), point) in enumerate(zip(TOPICS, POINTS, strict=True), 1):
        tail = "Alle Editionen im Shop." if ed == "alle" else f"Enthalten ab {ed}." if ed != "Ultimate" else "Enthalten in Ultimate."
        posts += ["", f"## Beitrag {i}: {t}", "", f"{t if t.endswith('?') else t + '.'} {point} {tail}", "#Excel #Selbstständig #Controlling"]
    w(root, d + "social_posts_30.md", "\n".join(posts))
    v = ["# 10 Kurzvideo-Skripte (Entwurf)", "", "Je 15–20 Sekunden, mit Untertiteln, nur echte Aufnahmen mit fiktiven Daten."]
    for i, (t, scene, line) in enumerate(SCRIPTS, 1):
        v += ["", f"## {i}. {t}", "", f"- 0–3 s Einstieg: {t}", f"- 3–14 s Bild: {scene}. Text: {line}", "- 14–18 s Abschluss: Business Control Pro – Smart Tools. Better Business."]
    w(root, d + "video_scripts_10.md", "\n".join(v))
    w(root, d + "email_welcome_series.md", """
# E-Mail-Willkommensserie (Entwurf)

**Voraussetzung:** Versand nur mit dokumentierter Einwilligung (Double-Opt-in), jederzeit abbestellbar, mit Impressum. Der Download von Lite darf nicht allein als Werbeeinwilligung gewertet werden. Rechtlich prüfen lassen.

## E-Mail 1 (sofort): Ihr Download
Betreff: Ihr Start mit Business Control Pro
Danke. Öffnen Sie zuerst den Schnellstart. Legen Sie eine Kopie der leeren Datei an. Fragen an: [Support-E-Mail].

## E-Mail 2 (Tag 3): Einrichten
Betreff: In fünf Minuten eingerichtet
Einstellungen ausfüllen, erste Buchungen erfassen, Blatt Datenqualität prüfen.

## E-Mail 3 (Tag 8): Lesen Sie Ihr Dashboard
Betreff: Was bedeutet der Überschuss?
Überschuss ist Umsatz minus Ausgaben netto. Er ist kein steuerlicher Gewinn.

## E-Mail 4 (Tag 14): Wenn Sie mehr brauchen
Betreff: Welche Edition passt?
Budget und Jahresvergleich (Basic), Rechnungen und Bankimport (Professional), Projekte, Lager und Szenarien (Ultimate). Kein Zeitdruck.
""")
    w(root, d + "upgrade_campaign.md", """
# Upgrade-Kampagne (Entwurf)

- Auslöser: Nutzerfrage nach einer Funktion, die erst in einer höheren Edition enthalten ist; Hinweis im Lite-Startblatt.
- Botschaft: benannte Zusatzfunktionen statt Druck. Keine Fristen, keine Verknappung.
- Upgrade-Preis (Differenz oder Gutschein): [Entscheidung des Verkäufers]. Technisch zuvor in Payhip prüfen.
- Datenübernahme: mit der Offline-Seite, Reiter „Umzug auf V6“, siehe Handbuch.
""")
    w(root, d + "discount_strategy.md", """
# Rabattstrategie (Entwurf)

- Zum Start keine Rabatte; erst messen.
- Falls Aktionen: echter Anfang und echtes Ende, Streichpreis nur, wenn er vorher verlangt wurde. Bei Preisermäßigungen gegenüber Verbrauchern sind die Vorgaben der Preisangabenverordnung zum niedrigsten Preis der letzten 30 Tage zu prüfen.
- Keine Countdown-Timer, keine erfundenen Stückzahlen.
""")
    w(root, d + "affiliate_concept.md", """
# Affiliate-Konzept (Entwurf)

- Start erst nach stabilen Verkäufen und geklärter Steuer- und Vertragsfrage.
- Provision: [festlegen]; Abrechnung über eine Funktion der Verkaufsplattform, deren Verfügbarkeit vorab zu prüfen ist.
- Pflicht für Partner: Werbung deutlich kennzeichnen, nur freigegebene Aussagen und Bilder, keine Steuerversprechen, kein Spam.
""")
    w(root, d + "lead_magnet_concept.md", """
# Free-Lite als Einstiegsangebot (Konzept)

- Nutzen: eine vollständige, einfache Einnahmen-/Ausgaben-Übersicht, nicht zeitlich beschränkt.
- Auslieferung: Lite-ZIP über Payhip zum Preis 0.
- E-Mail-Liste: nur mit getrennter, freiwilliger Einwilligung.
- Upgrade-Hinweise: dezent im Produkt und in E-Mail 4.
""")
    w(root, d + "marketing_kpis.md", """
# Marketing-Kennzahlen

| Kennzahl | Definition | Quelle |
|---|---|---|
| Seitenaufrufe je Produkt | Aufrufe der Produktseite | Payhip-Statistik |
| Konversionsrate | Käufe ÷ Aufrufe | Payhip |
| Lite-Downloads | Anzahl | Payhip |
| Upgrade-Quote | Käufer einer Bezahledition, die vorher Lite hatten | eigene Auswertung (datenschutzkonform) |
| Rückerstattungsquote | Erstattungen ÷ Verkäufe | Payhip |
| Supportanfragen je 100 Verkäufe | Anfragen ÷ Verkäufe × 100 | Support-Postfach |

Es liegen noch keine Werte vor; Zielwerte erst nach den ersten Wochen festlegen.
""")
    w(root, d + "shop_description.md", f"""
# Shopbeschreibung (Entwurf)

## Deutsch
Optivance Digital – Smart Tools. Better Business. Controlling-Systeme auf Excel-Basis für Selbstständige, Freelancer und kleine Unternehmen: lokal in Excel-Dateien, ohne Makros, ohne Abo. Support: {SELLER}.

## English
Optivance Digital – Smart Tools. Better Business. Excel-based controlling systems for freelancers, the self-employed and small businesses: local Excel files, no macros, no subscription. Support: {PR.seller('email', 'en')}.
""")
    w(root, d + "meta_descriptions.md", """
# Meta-Beschreibungen (Entwurf)

| Edition | Deutsch | English |
|---|---|---|
| Lite | Kostenlose Excel-Vorlage für Einnahmen und Ausgaben mit Dashboard. Ohne Makros. | Free Excel workbook for income and expenses with a dashboard. No macros. |
| Basic | Budget, Fixkosten, Sparziele und Jahresvergleich in Excel, lokal und ohne Abo. | Budget, fixed costs, goals and year comparison in Excel, local, no subscription. |
| Professional | Rechnungen, Mahnentwürfe und Bankabgleich in Excel, dazu ein Import-Assistent, der offline im Browser läuft. | Invoices, reminder drafts and bank reconciliation in Excel, plus an Import Assistant that runs offline in the browser. |
| Ultimate | Controlling mit Projekten, Lager, Szenarien, Liquiditätsprognose und Stresstest. | Controlling with projects, stock, scenarios, liquidity outlook and stress test. |

Die Keyword-Liste in `seo_keywords_and_titles.md` ist eine Hypothese ohne gemessene Suchvolumina.
""")


# ------------------------------------------------------------------ support, legal
def support(root):
    d = "08_CUSTOMER_SUPPORT/"
    w(root, d + "excel_compatibility_help.md", """
# Excel-Kompatibilitätshilfe

1. Status: siehe `17_EXCEL_COMPATIBILITY_TESTS/MICROSOFT_EXCEL_TEST_REPORT.md`. Geprüft sind Öffnen und Berechnen mit der Excel-Engine von Microsoft 365 (Web), Excel für Windows und Mac noch nicht. Sagen Sie Kunden nichts anderes zu.
2. Abfragen: Excel-Version, Betriebssystem, Dateiname, Blatt, Zelle, angezeigter und erwarteter Wert.
3. Reparaturmeldung beim Öffnen: Datei neu herunterladen, ZIP vollständig entpacken; bleibt die Meldung, als Fehler Klasse A erfassen.
4. Formeln rechnen nicht: Berechnung auf „Automatisch“, Bearbeitung aktivieren (geschützte Ansicht).
5. Darstellung weicht ab: Zoom und Schriftart prüfen; Werte mit dem Testprotokoll vergleichen.
""")
    w(root, d + "refund_handling.md", BANNER + """
# Bearbeitung von Widerruf, Mangel und Kulanz

1. Unterscheiden: Widerruf (gesetzlich), Mangel (Gewährleistung), Kulanz (freiwillig).
2. Eingang sofort bestätigen und dokumentieren (Datum, Uhrzeit, Bestellung).
3. Widerruf: Prüfen, ob das Widerrufsrecht für die digitale Datei wirksam erloschen ist (ausdrückliche Zustimmung, Kenntnisnahme und Bestätigung dokumentiert). Im Zweifel erstatten.
4. Mangel: Zuerst Nachbesserung anbieten; Fehlerklasse vergeben; bei Scheitern weitere Rechte prüfen.
5. Erstattung nur selbst über die Verkaufsplattform auslösen.
Kein pauschaler Ausschluss von Erstattungen.
""")
    w(root, d + "version_management.md", f"""
# Versionsmanagement

- Schema: Haupt.Neben.Fehlerbehebung (aktuell {PR.VERSION}). Die Version steht auf dem Startblatt.
- Jede Auslieferung: neue ZIPs, neue SHA-256-Summen, Eintrag im Changelog.
- Vor Auslieferung: Build, Tests, Prüfsummen, Excel-Testprotokoll.
- Alte Versionen archivieren, nicht überschreiben.
- Update-Zusagen nur, wenn der Verkäufer sie beschlossen hat.
""")
    w(root, d + "fault_classification.md", """
# Fehlerklassen

| Klasse | Beschreibung | Beispiel | Vorgehen |
|---|---|---|---|
| A kritisch | falsche Finanzwerte, Datei nicht nutzbar, Datenverlust | falsche Summe, Reparaturmeldung | Verkauf prüfen/pausieren, Korrektur, Kunden informieren |
| B hoch | Funktion nicht nutzbar, Umgehung möglich | Auswahlliste leer | nächste Fehlerbehebung |
| C mittel | Darstellung oder Text | abgeschnittene Beschriftung | sammeln |
| D Wunsch | neue Funktion | weitere Sprache | ohne Zusage notieren |

Reaktionszeiten legt der Verkäufer fest; keine Garantie ohne Beschluss.
""")


def legal(root):
    d = "09_LEGAL_DRAFTS/"
    w(root, d + "impressum_template.md", BANNER + f"""
# Impressum (Vorlage, Angaben nach § 5 DDG prüfen)

{PR.seller("name")}, {PR.seller("legal_form")}
{PR.seller("address")}
Vertreten durch: [Name]
E-Mail: {PR.seller("email")} · weiterer schneller Kontaktweg: {PR.seller("phone")}
Registereintrag: {PR.seller("register")}
USt-IdNr. bzw. Wirtschafts-ID: {PR.seller("vat_id")}
""")
    w(root, d + "consumer_information_and_withdrawal.md", BANNER + """
# Verbraucherinformationen für digitale Inhalte (Prüfliste und Entwurf)

- Wesentliche Eigenschaften: Excel-Arbeitsmappen (.xlsx), Editionen, Sprachen, Systemvoraussetzungen, bekannte Grenzen, Kompatibilitätsstatus.
- Gesamtpreis inklusive Steuern bzw. Hinweis auf § 19 UStG.
- Bereitstellung: Download unmittelbar nach Zahlung.
- Widerrufsbelehrung mit Muster-Widerrufsformular.
- Informationen zu Funktionsweise, Interoperabilität und technischen Schutzmaßnahmen: .xlsx ohne Makros, Blattschutz ohne Passwort.

## Widerrufsrecht: Was vor dem Verkauf an Verbraucher stehen muss

Quellen, abgerufen am 23.12.2026: § 356 und § 356a BGB (gesetze-im-internet.de), Hilfeseite von Payhip „EU Right Of Withdrawal“.

**Weg A: Das Widerrufsrecht erlischt mit dem Download (§ 356 Abs. 5 BGB).** Alle Bedingungen müssen vor dem Download erfüllt und nachweisbar sein:

1. Der Käufer stimmt ausdrücklich zu, dass die Lieferung vor Ende der Widerrufsfrist beginnt (Kästchen, nicht vorausgewählt).
2. Er bestätigt, dass er weiß, dass er dadurch sein Widerrufsrecht verliert.
3. Er erhält die Vertragsbestätigung nach § 312f BGB, in der beides steht.

Payhip empfiehlt dafür eine Pflichtfrage im Bezahlvorgang; die Antwort steht dann in der Kaufbestätigung.

**Weg B: Widerrufsfunktion (§ 356a BGB, seit 19.06.2026).** Soweit ein Widerrufsrecht besteht:

1. Gut sichtbare Schaltfläche „Vertrag widerrufen“ oder gleichbedeutend, während der ganzen Frist erreichbar.
2. Abfrage von Name, Vertrag und elektronischem Weg für die Bestätigung.
3. Zweite Schaltfläche „Widerruf bestätigen“ oder gleichbedeutend.
4. Unverzügliche Eingangsbestätigung mit Inhalt, Datum und Uhrzeit auf einem dauerhaften Datenträger, zum Beispiel per E-Mail.

Payhip bot laut Hilfeseite am 23.12.2026 noch keine eingebaute Widerrufsfunktion an, sondern verwies auf ein selbst verlinktes Formular. Ob ein solches Formular alle vier Punkte erfüllt und ob Weg A die Funktion entbehrlich macht, muss eine Rechtsberatung entscheiden. **Bis dahin nicht an Verbraucher verkaufen.**

**Weg A im Ablauf der Widerrufsbelehrung:** Besteht ein Widerrufsrecht, muss die Belehrung auch auf die Widerrufsfunktion und ihren Ort hinweisen (Artikel 246a § 1 EGBGB, prüfen lassen).

## Lite (kostenlos)

Auch ein Vertrag ohne Preis kann ein Verbrauchervertrag über digitale Produkte sein, zum Beispiel wenn der Kunde personenbezogene Daten bereitstellt, die nicht nur für die Lieferung nötig sind (§§ 312 Abs. 1a, 327 Abs. 3 BGB). Für Lite deshalb nur die E-Mail-Adresse zur Lieferung verlangen und Werbung getrennt anfragen.

## Bestellablauf und Shop

- Schaltfläche, die eine Zahlungspflicht auslöst: „zahlungspflichtig bestellen“ oder ebenso eindeutig (§ 312j Abs. 3 BGB). Im Testkauf prüfen, wie Payhip sie auf Deutsch beschriftet.
- Seit 27.09.2026 gelten neue Informationspflichten zur Gewährleistung. Das farbige EU-Etikett ist laut IHK Osnabrück und IHK Aschaffenburg für Waren vorgeschrieben; bei digitalen Inhalten bleibt es beim Hinweis, dass ein gesetzliches Gewährleistungsrecht besteht (Suchauszüge vom 23.12.2026, ihk.de/osnabrueck Dokument 7140628, ihk.de/aschaffenburg Dokument 7061084). Diesen Hinweis auf die Produktseite setzen.
- Barrierefreiheitsstärkungsgesetz: Ausgenommen sind Kleinstunternehmen, die Dienstleistungen erbringen (unter 10 Beschäftigte und höchstens 2 Mio. EUR Jahresumsatz oder Bilanzsumme; IHK Aschaffenburg, Dokument 6445858, Suchauszug vom 23.12.2026). Ob die Ausnahme für Sie gilt, prüfen lassen.

## Weitere Informationspflichten

- Informationen zum gesetzlichen Gewährleistungsrecht für digitale Produkte (§§ 327 ff. BGB), inklusive Aktualisierungen.
""")
    w(root, d + "warranty_and_liability_notes.md", BANNER + """
# Gewährleistung und Haftung

- Für Verbraucher gelten die gesetzlichen Rechte bei digitalen Produkten (§§ 327 ff. BGB); sie dürfen nicht pauschal ausgeschlossen werden.
- Haftung für Vorsatz, grobe Fahrlässigkeit sowie Verletzung von Leben, Körper und Gesundheit nicht ausschließen.
- Formulierung einer Haftungsklausel: durch Rechtsberatung.
""")
    w(root, d + "price_and_vat_notes.md", BANNER + """
# Preisangaben und Umsatzsteuer

- Gegenüber Verbrauchern Gesamtpreise angeben (PAngV).
- Kleinunternehmerregelung (§ 19 UStG) oder Regelbesteuerung: mit Steuerberatung klären.
- Verkäufe digitaler Produkte an Verbraucher in anderen EU-Ländern: Ort der Leistung und OSS prüfen; klären, ob die Plattform Umsatzsteuer abführt.
- Gewerbeanmeldung und steuerliche Erfassung vor dem ersten Verkauf prüfen.
""")
    w(root, d + "support_and_update_terms_draft.md", BANNER + f"""
# Support- und Updatebedingungen (Entwurf)

- Supportkanal: {SELLER}; Sprachen: [Deutsch, Englisch]; Antwortzeit: [Angabe oder ausdrücklich keine Zusage].
- Umfang: Installation, Bedienung, Fehler im Produkt. Keine Steuer- oder Rechtsberatung, keine individuellen Anpassungen.
- Updates: Gesetzlich erforderliche Aktualisierungen bleiben unberührt. Weitere neue Funktionen: {PR.seller("update_policy")}.
""")
    w(root, d + "third_party_licenses.md", """
# Drittanbieter-Komponenten

Die Kunden-Arbeitsmappen und die Offline-Seite enthalten keinen Fremdcode; die Arbeitsmappen enthalten keine Makros.

| Komponente | Zweck | Lizenz (vor Veröffentlichung beim Projekt prüfen) |
|---|---|---|
| XlsxWriter | Build | BSD-2-Clause |
| openpyxl | Build/Test | MIT |
| ReportLab (Open Source) | PDF-Build | BSD |
| Pillow | Bild-Build | MIT-CMU |
| CairoSVG | Grafik-Build | LGPL-3.0 |
| fontTools | Logo-Pfade | MIT |
| pytest, Ruff, Bandit, pip-audit | Prüfung | MIT bzw. Apache-2.0 |
| LibreOffice | Berechnung/Rendering | MPL-2.0 |
| FFmpeg mit x264 | Video-Erzeugung | LGPL/GPL (Werkzeug, nicht mitgeliefert) |
| Liberation-Schriften | in Bildern und PDFs | SIL OFL 1.1 |

Musik, Stockfotos oder Stockvideos wurden nicht verwendet.
""")
