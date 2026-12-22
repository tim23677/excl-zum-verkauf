# Payhip-Upload-Anleitung

**Nichts wurde hochgeladen oder veröffentlicht.** Alle Schritte führen Sie selbst aus.

Vorher: `15_RELEASE_CHECKLIST/RELEASE_CHECKLIST.md` abarbeiten und `12_SOURCE_CODE/src/seller_config.json` ausfüllen, dann neu bauen.

Je Edition liegt unter `payhip_ready/<edition>/` alles bereit:

1. Neues digitales Produkt anlegen. Name und Preis stehen in `product_sheet.md` (auch maschinenlesbar in `product.json`).
2. Kunden-ZIP aus dem Ordner hochladen und die SHA-256-Prüfsumme mit `product.json` vergleichen.
3. Beschreibung aus `description_de.md` oder `description_en.md` einfügen.
4. `cover.png` als erstes Bild, danach die Bilder aus `images/` in Reihenfolge; Alt-Texte aus `alt_texts.csv`.
5. Video verlinken oder hochladen, falls Ihr Tarif das erlaubt. Bildvorgaben von Payhip vor dem Upload prüfen.
6. Rechtstexte und Widerrufsfunktion prüfen, Testkauf durchführen, ZIP entpacken, erst dann veröffentlichen.

Reihenfolge der Produkte: Lite, Basic, Professional, Ultimate.
