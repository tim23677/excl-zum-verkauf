"""Remaining master-package documents: marketing, support, legal drafts, seller sheets, release reports.

Usage: python3 -I extras_gen.py V4_ROOT
All texts are drafts. No company data, reviews, figures on demand or sales are invented.
"""
import glob
import json
import os
import shutil
import sys

SELLER = "[vom Verkäufer einzutragen]"
BANNER = "ENTWURF – KEINE RECHTSBERATUNG. Vor Veröffentlichung fachkundig prüfen lassen. Platzhalter in [ ] ausfüllen.\n"
PRICES = {"lite": ("Lite", "kostenlos"), "basic": ("Basic", "14,99 EUR"), "pro": ("Professional", "39,99 EUR"), "ultimate": ("Ultimate", "79,99 EUR")}
ZIPNAME = {"lite": "LITE", "basic": "BASIC", "pro": "PROFESSIONAL", "ultimate": "ULTIMATE"}


def w(root, rel, text):
    path = os.path.join(root, "master", rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text.strip() + "\n")


# ------------------------------------------------------------------ marketing
TOPICS = [
    ("Einnahmen und Ausgaben an einem Ort", "Lite"), ("Was zeigt Ihr Überschuss wirklich?", "Lite"), ("Stichtag statt Bauchgefühl", "Lite"),
    ("Datenqualität prüfen, bevor Sie entscheiden", "Lite"), ("Jahresvergleich: was hat sich verändert?", "Basic"), ("Budget je Kategorie planen", "Basic"),
    ("Sparziele sichtbar machen", "Basic"), ("Fixkosten kennen", "Basic"), ("Wiederkehrende Posten in der 12-Monats-Vorschau", "Basic"),
    ("Offene Rechnungen im Blick", "Professional"), ("Altersstruktur der Forderungen", "Professional"), ("Mahntexte vorbereiten, selbst versenden", "Professional"),
    ("CSV-Bankdaten ohne Bankverbindung", "Professional"), ("Kategorieregeln sparen Tipparbeit", "Professional"), ("Mögliche Duplikate erkennen", "Professional"),
    ("Steuerrücklage als Planungshilfe", "Professional"), ("Monatsabschluss mit Checkliste", "Professional"), ("Angebotsvorlage zum Ausfüllen", "Professional"),
    ("Projektergebnis je Projekt", "Ultimate"), ("Lagerbestand und Meldebestand", "Ultimate"), ("Preise nachvollziehbar kalkulieren", "Ultimate"),
    ("Break-even verstehen", "Ultimate"), ("Szenarien vergleichen", "Ultimate"), ("12 Monate Liquidität nach Ihren Annahmen", "Ultimate"),
    ("Stresstest: Kunden zahlen später", "Ultimate"), ("Darlehen und Tilgungsplan", "Ultimate"), ("Investition durchrechnen", "Ultimate"),
    ("Abos und Kündigungsfristen", "Ultimate"), ("Lokal in Excel, ohne Abo", "alle"), ("Welche Edition passt?", "alle"),
]
SCRIPTS = [
    ("Überblick in 20 Sekunden", "Dashboard zeigen", "Einnahmen, Ausgaben und Liquidität auf einem Blatt."),
    ("Offene Rechnungen", "Blatt Forderungen", "Wer schuldet noch wie viel, und seit wann?"),
    ("Bankimport", "Spalten einfügen, Status zeigen", "Vier Spalten einfügen, prüfen, dann selbst übernehmen."),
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
    weeks = [("Woche 1: Vorbereitung", ["Payhip-Entwürfe anlegen", "Lite als kostenloses Produkt vorbereiten", "Testkauf durchführen", "Support-Postfach prüfen", "Rechtstexte freigeben", "Excel-Test abschließen", "Bilder und Videos hochladen"]),
             ("Woche 2: Sanfter Start", ["Lite veröffentlichen", "Pin 1–3", "Beitrag 1–3", "Video 1 (Überblick)", "Rückfragen sammeln", "FAQ ergänzen", "Woche auswerten"]),
             ("Woche 3: Bezahleditionen", ["Basic und Professional veröffentlichen", "Pin 4–10", "Beitrag 4–12", "Video 2–4", "E-Mail 1 an Einwilligende", "Rückfragen beantworten", "Woche auswerten"]),
             ("Woche 4: Ultimate", ["Ultimate veröffentlichen", "Pin 11–20", "Beitrag 13–24", "Video 5–8", "Upgrade-Hinweis an Einwilligende", "Preise nicht ohne Daten ändern", "Woche auswerten"])]
    lines = ["# 30-Tage-Launchplan (Entwurf)", "", "Start erst, wenn die Release-Gates erfüllt sind."]
    day = 1
    for title, tasks in weeks:
        lines += ["", f"## {title}", ""]
        for t in tasks:
            lines.append(f"- Tag {day}: {t}")
            day += 1
    lines += ["- Tag 29: Verkäufe, Rückfragen und Rückgaben zusammenfassen", "- Tag 30: Nächste Schritte entscheiden"]
    w(root, d + "launch_plan_30_days.md", "\n".join(lines))
    posts = ["# 30 Social-Media-Beiträge (Entwurf)", "", "Zu jedem Beitrag ein passendes echtes Produktbild verwenden. Keine Bewertungen oder Rabatte behaupten."]
    for i, (t, ed) in enumerate(TOPICS, 1):
        tail = "Alle Editionen im Shop." if ed == "alle" else f"Enthalten ab {ed}." if ed != "Ultimate" else "Enthalten in Ultimate."
        posts += ["", f"## Beitrag {i}: {t}", "", f"{t}. In Business Control Pro arbeiten Sie dafür lokal in einer Excel-Datei, ohne Makros und ohne Abo. {tail}", "#Excel #Selbstständig #Controlling"]
    w(root, d + "social_posts_30.md", "\n".join(posts))
    v = ["# 10 Kurzvideo-Skripte (Entwurf)", "", "Je 15–20 Sekunden, mit Untertiteln, nur echte Aufnahmen mit fiktiven Daten."]
    for i, (t, scene, line) in enumerate(SCRIPTS, 1):
        v += ["", f"## {i}. {t}", "", f"- 0–3 s Einstieg: {t}?", f"- 3–14 s Bild: {scene}. Text: {line}", "- 14–18 s Abschluss: Business Control Pro – Smart Tools. Better Business."]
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
- Datenübernahme: nach Spaltenname, siehe Handbuch.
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
Optivance Digital – Smart Tools. Better Business. Controlling-Vorlagen für Selbstständige, Freelancer und kleine Unternehmen: lokal in Excel-Dateien, ohne Makros, ohne Abo. Support: {SELLER}.

## English
Optivance Digital – Smart Tools. Better Business. Controlling workbooks for freelancers, the self-employed and small businesses: local Excel files, no macros, no subscription. Support: [seller to enter].
""")
    w(root, d + "meta_descriptions.md", """
# Meta-Beschreibungen (Entwurf)

| Edition | Deutsch | English |
|---|---|---|
| Lite | Kostenlose Excel-Vorlage für Einnahmen und Ausgaben mit Dashboard. Ohne Makros. | Free Excel workbook for income and expenses with a dashboard. No macros. |
| Basic | Budget, Fixkosten, Sparziele und Jahresvergleich in Excel, lokal und ohne Abo. | Budget, fixed costs, goals and year comparison in Excel, local, no subscription. |
| Professional | Rechnungen, Forderungen, Mahnentwürfe und CSV-Bankdaten in einer Excel-Datei. | Invoices, receivables, reminder drafts and CSV bank data in one Excel file. |
| Ultimate | Controlling mit Projekten, Lager, Szenarien, Liquiditätsprognose und Stresstest. | Controlling with projects, stock, scenarios, liquidity outlook and stress test. |

Die Keyword-Liste in `seo_keywords_and_titles.md` ist eine Hypothese ohne gemessene Suchvolumina.
""")


# ------------------------------------------------------------------ support, legal
def support(root):
    d = "08_CUSTOMER_SUPPORT/"
    w(root, d + "excel_compatibility_help.md", """
# Excel-Kompatibilitätshilfe

1. Status: Test in Microsoft Excel steht aus. Sagen Sie Kunden nichts anderes zu.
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
    w(root, d + "version_management.md", """
# Versionsmanagement

- Schema: Haupt.Neben.Fehlerbehebung (aktuell 4.0.0). Die Version steht auf dem Startblatt.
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
    w(root, d + "impressum_template.md", BANNER + """
# Impressum (Vorlage, Angaben nach § 5 DDG prüfen)

[Vor- und Nachname bzw. Firma, Rechtsform]
[Ladungsfähige Anschrift]
Vertreten durch: [Name]
E-Mail: [Adresse] · weiterer schneller Kontaktweg: [Telefon/Formular]
Registereintrag: [Gericht, Nummer, falls vorhanden]
USt-IdNr. bzw. Wirtschafts-ID: [falls vorhanden]
""")
    w(root, d + "consumer_information_and_withdrawal.md", BANNER + """
# Verbraucherinformationen für digitale Inhalte (Prüfliste und Entwurf)

- Wesentliche Eigenschaften: Excel-Arbeitsmappen (.xlsx), Editionen, Sprachen, Systemvoraussetzungen, bekannte Grenzen, Kompatibilitätsstatus.
- Gesamtpreis inklusive Steuern bzw. Hinweis auf § 19 UStG.
- Bereitstellung: Download unmittelbar nach Zahlung.
- Widerrufsbelehrung mit Muster-Widerrufsformular.
- Vorzeitiges Erlöschen des Widerrufsrechts bei digitalen Inhalten nur mit ausdrücklicher Zustimmung zum Beginn, Kenntnisbestätigung und Vertragsbestätigung (§ 356 BGB, aktuelle Fassung prüfen).
- Seit 19.06.2026 gilt die elektronische Widerrufsfunktion (§ 356a BGB) bei Verbraucherverträgen über eine Online-Oberfläche, sofern ein Widerrufsrecht besteht. Vor Verkaufsstart klären, wie Payhip dies umsetzt und was der Verkäufer selbst bereitstellen muss. Falls nicht gelöst: nicht an Verbraucher verkaufen.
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
    w(root, d + "support_and_update_terms_draft.md", BANNER + """
# Support- und Updatebedingungen (Entwurf)

- Supportkanal: [E-Mail]; Sprachen: [Deutsch, Englisch]; Antwortzeit: [Angabe oder ausdrücklich keine Zusage].
- Umfang: Installation, Bedienung, Fehler im Produkt. Keine Steuer- oder Rechtsberatung, keine individuellen Anpassungen.
- Updates: Gesetzlich erforderliche Aktualisierungen bleiben unberührt. Weitere neue Funktionen: [Regelung].
""")
    w(root, d + "third_party_licenses.md", """
# Drittanbieter-Komponenten

Die Kunden-Arbeitsmappen enthalten keinen Fremdcode und keine Makros.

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

Stockfotos, Stockvideos und fremde Musik wurden nicht verwendet. Die Hintergrundmusik der Videos ist selbst synthetisiert (assets/music.py).
""")


# ------------------------------------------------------------------ seller sheets, excel criteria, reports
def seller(root):
    vids = sorted(os.path.basename(p) for p in glob.glob(os.path.join(root, "videos", "*.mp4")))
    prefix = {"lite": "lite", "basic": "basic", "pro": "professional", "ultimate": "ultimate"}
    for ed, (name, price) in PRICES.items():
        mine = [v for v in vids if v.startswith(prefix[ed] + "_")]
        w(root, f"02_PAYHIP_UPLOAD_READY/payhip_ready/{ed}/product_sheet.md", f"""
# Business Control Pro {name}

- **Produktname:** Business Control Pro {name} – Excel-Controlling (DE/EN)
- **Preisvorschlag:** {price}
- **Kunden-ZIP:** `01_PAYHIP_CUSTOMER_PACKAGES/OPTIVANCE_{ZIPNAME[ed]}_V4.zip`
- **Cover:** `images/{ed}_de_00_hero.png` bzw. `images/{ed}_en_00_hero.png`
- **Galerie:** alle weiteren Bilder in `images/`, Reihenfolge nach Dateiname
- **Video:** {', '.join(mine) or 'keines'} (Ordner 04_PRODUCT_VIDEOS)
- **Beschreibung:** `description_{ed}_de.md`, `description_{ed}_en.md`
- **SEO-Titel/Meta:** `07_MARKETING_AND_SEO/seo_keywords_and_titles.md`, `meta_descriptions.md`
- **Kompatibilität:** .xlsx ohne Makros; Berechnung mit LibreOffice geprüft; Microsoft Excel NICHT GETESTET
- **Support:** {SELLER}
""")
    d = os.path.join(root, "master", "17_EXCEL_COMPATIBILITY_TESTS")
    w(root, "17_EXCEL_COMPATIBILITY_TESTS/release_criteria.md", """
# Freigabekriterien Excel

Freigabe je Plattform nur, wenn alle Punkte erfüllt sind:

1. Alle Dateien der Edition öffnen ohne Reparaturmeldung.
2. Alle Prüfzellen im Protokoll stimmen auf 2 Dezimalstellen.
3. Keine #NAME?, #WERT!, #BEZUG!.
4. Tabellenerweiterung, Auswahllisten und Diagramme funktionieren.
5. Speichern, Schließen, erneutes Öffnen ohne Änderungen an Werten.
6. Kein Klasse-A- oder Klasse-B-Fehler offen.

Plattformen: Excel 365 Windows, Excel 365 macOS, Excel 2024, Excel Online, LibreOffice Calc (LibreOffice: Berechnung geprüft, Bedienung nicht manuell getestet).
Die Ordner `expected_screens` zeigen die erwartete Darstellung (LibreOffice-Rendering).
""")
    for f in sorted(glob.glob(os.path.join(root, "payhip_images", "*_de_*.png"))):
        n = os.path.basename(f)
        if not any(k in n for k in ("_00_hero", "_90_", "_91_", "_92_")):
            os.makedirs(os.path.join(d, "expected_screens"), exist_ok=True)
            shutil.copyfile(f, os.path.join(d, "expected_screens", n))


SOLL = [
    ("1", "Arbeitsregeln, Phasen, nichts veröffentlicht", "erfüllt", "separate Projektkopie; keine Veröffentlichung"),
    ("2", "Audit V3 und Soll-Ist-Matrix", "erfüllt", "SOLL_IST_MATRIX_V3.md"),
    ("3", "Vier unterschiedliche Editionen", "erfüllt", "7/12/27/43 Blätter"),
    ("3", "Kundenprofitabilität / Produktprofitabilität", "teilweise", "Umsatz je Kunde, Ergebnis je Projekt, Stückmarge in Kalkulation; keine Vollkostenrechnung je Kunde oder Produkt"),
    ("3", "Mehrwährungsmodus", "teilweise", "nur Umrechnungsrechner, keine Buchung in Fremdwährung"),
    ("3", "Business-Team-Lizenz", "teilweise", "Entwurf; Rechtsprüfung offen"),
    ("4", "CSV-Bankimport", "teilweise", "Spalten werden kopiert; Trennzeichen/Kodierung wählt der Nutzer beim Öffnen der CSV; Power Query nicht umgesetzt"),
    ("5", "Abweichende Geschäftsjahre", "nicht umgesetzt", "Geschäftsjahr = Kalenderjahr"),
    ("5", "Übrige kaufmännische Funktionen", "erfüllt", "Berechnungen gegen Referenz getestet"),
    ("6", "Excel-Architektur", "teilweise", "keine Makros/Links; Verhalten in Excel ungetestet; Sortieren/Filtern nicht manuell geprüft"),
    ("7", "Design, vier Dashboards, visuelle Prüfung", "erfüllt (LibreOffice)", "Selbstprüfung"),
    ("8", "Start, Navigation, Anleitungen, 5 Branchen-Demos", "teilweise", "Start in 3 Schritten statt Assistent mit abhakbarer Checkliste; Branchen-Demos für Basic, Professional, Ultimate"),
    ("9", "Branding-Dateien", "erfüllt", "keine Marken-/Namensrecherche"),
    ("10", "Produktbilder", "erfüllt", "echte Renderings; Laptop-Darstellung ist gezeichnete Montage"),
    ("11", "Videos 20 s, 90 s, 4 min mit DE/EN-Untertiteln", "erfüllt", "ohne Sprecher, eigene Hintergrundmusik; bewegte Standbilder, keine Bildschirmaufnahme"),
    ("12", "Handbücher DE/EN und Quick Start", "erfüllt", "Inhaltsverzeichnis ohne Seitenzahlen"),
    ("13", "Mindestens 150 Testfälle, Mutation, Last", "teilweise", "Umfang erfüllt; 50.000 Zeilen brechen ab; keine manuellen Sortier-/Filtertests"),
    ("14", "Excel-Kompatibilität", "technisch blockiert", "kein Excel vorhanden; Testpaket erstellt"),
    ("15", "Sicherheit und Codequalität", "teilweise", "Ruff-Stilhinweise offen; kein Virenscanner verfügbar"),
    ("16", "Marktrecherche ≥ 30 Produkte", "teilweise", "Titel und Preise erfasst; Funktionen, Bewertungen, Bilder der Wettbewerber nicht untersucht"),
    ("17", "Produktbeschreibungen DE/EN", "erfüllt", "Platzhalter offen"),
    ("18", "Marketingpaket", "erfüllt", "Keywords ohne gemessene Suchvolumina"),
    ("19", "Upload-Paket", "erfüllt", "Payhip-Vorgaben vor Upload erneut prüfen"),
    ("20", "Rechtliche Vorbereitung", "teilweise", "Entwürfe; Prüfung und Anbieterdaten offen"),
    ("21", "Support, ≥ 40 FAQ", "erfüllt", "45 FAQ je Sprache"),
    ("22", "Vier Kunden-ZIPs", "erfüllt", "entpackt und gegen Prüfsummen verglichen"),
    ("23", "Master-ZIP", "erfüllt", "Ordner 00–17"),
    ("24", "Abnahmekriterien", "nicht erfüllt", "Excel, Recht, Anbieterdaten offen"),
    ("25", "Abschlussbericht", "erfüllt", "Selbstreview, kein unabhängiges Review"),
]


def reports(root):
    with open(os.path.join(root, "qa", "test_results.json"), encoding="utf-8") as fh:
        res = json.load(fh)
    s = res["summary"]
    compared = sum(r.get("compared", 0) or 0 for r in res["results"])
    lines = ["# Soll-Ist-Matrix V4 (Selbstbewertung)", "", "| Punkt | Anforderung | Status | Anmerkung |", "|---|---|---|---|"]
    lines += [f"| {a} | {b} | {c} | {d} |" for a, b, c, d in SOLL]
    w(root, "10_QUALITY_ASSURANCE/SOLL_IST_V4.md", "\n".join(lines))
    images = len(glob.glob(os.path.join(root, "payhip_images", "*.png")))
    videos = len(glob.glob(os.path.join(root, "videos", "*.mp4")))
    w(root, "00_START_HERE/FINAL_REPORT.md", f"""
# Abschlussbericht Business Control Pro V4

**Release-Entscheidung: RELEASE CANDIDATE – nicht verkaufsfreigegeben.**
Gründe: Microsoft Excel nicht getestet, Rechtstexte ungeprüft, Anbieterdaten fehlen. Alle Bewertungen sind Selbstreviews.

## V3 gegenüber V4
| | V3 | V4 |
|---|---|---|
| Editionen | Lite und Basic nahezu gleich (je 7 Blätter) | Lite 7, Basic 12, Professional 27, Ultimate 43 Blätter |
| Dokumentierte Tests | 38 | {s['pass']} Rechentests plus 278 Dateiprüfungen |
| Produktbilder / Videos | keine fertigen | {images} Bilder, {videos} Videos |
| Handbücher | unvollständig | 6 Handbücher, 2 Schnellstarts, Markenhandbuch |

## Ausgeführte Tests
- Rechentests gegen eine unabhängige Python-Referenz (LibreOffice 24.2): {s['pass']} bestanden, {s['fail']} fehlgeschlagen, {s['error']} Fehler; {compared} verglichene Werte.
- Mutationstest V4-Module: 27 von 27 veränderten Formeln erkannt.
- pytest-Dateiprüfungen über 46 Arbeitsmappen: 278 bestanden (keine Makros, keine externen Links, gültiges XML, keine gespeicherten Formelfehler, keine Geheimnis-Muster, nur Beispiel-Domains).
- Neubau nach Code-Bereinigung: 46 von 46 Dateien inhaltsgleich bis auf den Zeitstempel in docProps/core.xml.

## Performance (Bankimport, Professional DE, LibreOffice)
1.000 Zeilen 9,1 s · 10.000 Zeilen 77,7 s · 25.000 Zeilen 245,2 s · 50.000 Zeilen: Abbruch wegen Speichermangels. Gemessen vor den letzten Darstellungs- und Lint-Korrekturen.

## Sicherheit
Bandit: 0 mittlere, 0 hohe Funde (nur niedrige). pip-audit über die festgelegten Build-Abhängigkeiten: keine bekannten Schwachstellen. Ruff: keine Syntax- oder Namensfehler, Stilhinweise offen. Kein Virenscanner und kein gitleaks verfügbar.

## Behobene Fehler während V4
Leere Zeilen zeigten 0; Anzahl als Währung formatiert; abgeschnittene Beschriftung; Diagramm über Eingabezellen; Testbericht enthielt nur einen Teil der Ergebnisse; doppelte Textschlüssel.

## Kompatibilität
Microsoft Excel (alle Plattformen), Excel Online, Google Sheets, Numbers: NOT TESTED. LibreOffice 24.2: Berechnung geprüft.

## Empfohlene Preise
Lite kostenlos · Basic 14,99 EUR · Professional 39,99 EUR · Ultimate 79,99 EUR (Hypothese, siehe Marktrecherche).

## Verbleibende Aufgaben für den Verkäufer
1. Excel-Testpaket ausführen.
2. Rechtstexte prüfen lassen, Widerrufsfunktion klären.
3. Anbieterdaten und Support-Kontakt eintragen, ZIPs neu bauen.
4. Preise und Team-Lizenz entscheiden, Markenname prüfen.
5. Testkauf, erst dann veröffentlichen.

Nicht umgesetzt oder nur teilweise: siehe `10_QUALITY_ASSURANCE/SOLL_IST_V4.md`.
""")


def main():
    root = os.path.abspath(sys.argv[1])
    marketing(root)
    support(root)
    legal(root)
    seller(root)
    reports(root)
    print("extras written")


if __name__ == "__main__":
    main()
