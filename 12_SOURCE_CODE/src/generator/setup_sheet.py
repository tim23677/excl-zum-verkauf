"""Macro-free setup sheet ("Einrichtung"): first steps with a live status and a link to the place to do them."""
import config as C


def build(b):
    L = b.L
    ws = b.ws["setup"]
    ws.set_column(0, 0, 3)
    ws.set_column(1, 1, 58)
    ws.set_column(2, 2, 20)
    ws.set_column(3, 3, 30)
    ws.set_column(4, 4, 3)
    b.banner(ws, 5, L("Einrichtung – in wenigen Schritten startklar", "Setup – ready in a few steps"),
             L("Jede Zeile prüft sich selbst. Mit dem Link springen Sie direkt zur passenden Stelle.",
               "Every line checks itself. Use the link to jump straight to the right place."))
    b.nav(ws, 2, ["start", "dash"], col=1)
    F = b.F
    s = b.sref("set")
    done, todo, opt = L("✔ erledigt", "✔ done"), L("○ offen", "○ open"), L("– optional", "– optional")
    inc, exp = b.TT["tblInc"], b.TT["tblExp"]
    required = [
        ("company", L("Firmenname eintragen", "Enter the company name"), f'{s}!$B$5<>""', "set", "A5"),
        ("currency", L("Währungscode wählen", "Choose the currency code"), f'{s}!$B$6<>""', "set", "A6"),
        ("year", L("Berichtsjahr eintragen", "Enter the reporting year"), f"N({s}!$B$7)>=2000", "set", "A7"),
        ("open", L("Anfangsbestand und Anfangsdatum eintragen", "Enter opening balance and opening date"),
         f"AND(ISNUMBER({s}!$B$10),N({s}!$B$11)>0)", "set", "A10"),
        ("fymonth", L("Beginn des Geschäftsjahres prüfen (Januar = 1)", "Check the first month of the fiscal year (January = 1)"),
         f"AND(N({s}!$B$12)>=1,N({s}!$B$12)<=12,N({s}!$B$12)=INT(N({s}!$B$12)))", "set", "A12"),
        ("cats", L("Kategorien für Einnahmen und Ausgaben festlegen", "Define income and expense categories"),
         'AND(COUNTIF(lst_CatInc,"?*")>0,COUNTIF(lst_CatExp,"?*")>0)', "set", "A14"),
        ("income", L("Erste Einnahme erfassen", "Record the first income"), f"COUNT({inc.c('date')})>0", "inc", "A1"),
        ("expense", L("Erste Ausgabe erfassen", "Record the first expense"), f"COUNT({exp.c('date')})>0", "exp", "A1"),
    ]
    optional = []
    if b.pro:
        import v5
        optional = [
            ("customer", L("Kunden anlegen (für Rechnungen)", "Add customers (for invoices)"), f'COUNTIF({b.TT["tblCust"].c("name")},"?*")>0', "cust", "A1"),
            ("invoice", L("Erste Rechnung erfassen", "Record the first invoice"), f'COUNT({b.TT["tblInv"].c("date")})>0', "inv", "A1"),
            ("bank", L("Bankumsätze aus dem Import-Assistenten einfügen", "Paste bank transactions from the Import Assistant"), f"COUNT({v5.rng(b, 'A')})>0", "bdata", "A6"),
        ]

    head = b.F["th"]
    n_req = len(required)
    status_cells = []
    r = 6
    for title, rows, is_required in ((L("Pflichtschritte", "Required steps"), required, True),
                                     (L("Optional (je nach Nutzung)", "Optional (depending on use)"), optional, False)):
        if not rows:
            continue
        ws.merge_range(r, 1, r, 3, title, F["sec"])
        r += 1
        for j, h in enumerate([L("Schritt", "Step"), L("Status", "Status"), L("Dorthin", "Go to")]):
            ws.write(r, 1 + j, h, head)
        r += 1
        for key, label, cond, sheet, cell in rows:
            ws.set_row(r, 22)
            ws.write(r, 1, label, F["txt"])
            b.wf(ws, f"C{r + 1}", f'=IF({cond},"{done}","{todo if is_required else opt}")', F["txt"], reg=f"setup_{key}")
            ws.write_url(r, 3, f"internal:{b.sref(sheet)}!{cell}", F["link"], b.sname(sheet))
            if is_required:
                status_cells.append(f"C{r + 1}")
            r += 1
        r += 1

    count = "+".join(f'(LEFT({c},1)="✔")' for c in status_cells)
    b.wf(ws, "B4", f"={count}", b.f(bold=True, font_size=14, font_color=C.NAVY, align="left",
                                     num_format=f'0" {L("von", "of")} {n_req} {L("Pflichtschritten erledigt", "required steps done")}"'), reg="setup_done")
    ws.write_number("C4", n_req, b.f(font_color=C.WHITE, num_format=";;;"))
    b.out["setup_total"] = (ws.get_name(), "C4")
    b.wf(ws, "B5", "=B4", b.f(num_format=";;;"))
    ws.conditional_format("B5", {"type": "data_bar", "min_type": "num", "min_value": 0, "max_type": "num", "max_value": n_req,
                                 "bar_color": C.EMERALD, "bar_solid": True})
    ws.conditional_format(f"C8:C{r}", {"type": "text", "criteria": "begins with", "value": "✔", "format": b.f(font_color=C.EMERALD, bold=True)})
    ws.conditional_format(f"C8:C{r}", {"type": "text", "criteria": "begins with", "value": "○", "format": b.f(font_color=C.AMBER, bold=True)})
    ws.write(r, 1, L("Danach: Dashboard öffnen und das Blatt „Datenqualität“ prüfen.", "Then: open the dashboard and check the “Data Quality” sheet."), F["help"])
    b.page(ws, landscape=False)
    b.protect(ws)
