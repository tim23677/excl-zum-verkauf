"""Industry demo datasets for Business Control Pro V4 (fictional data only).

Each industry starts from the standard demo dataset (demo.make) and replaces company name, category names, customer and supplier names
and the size of the ledger amounts. All names are invented; no real person or company is meant.
Because the replacement is applied to every string in the dataset, links between records (categories, customers, suppliers) stay consistent."""
import copy

import demo

INDUSTRIES = ("freelancer", "ecommerce", "agency", "services", "trade")

LABEL = {
    "freelancer": ("Freelancer", "Freelancer"),
    "ecommerce": ("E-Commerce", "E-Commerce"),
    "agency": ("Agentur", "Agency"),
    "services": ("Dienstleister", "Service business"),
    "trade": ("Handelsunternehmen", "Trading company"),
}

# supplier (position) per expense category (position), as in demo_pro.SUPPLIER_OF
SUPPLIER_OF = {
    "freelancer": [None, 2, 0, None, 5, 1, None, None, 2, 3, 4],
    "ecommerce": [0, 1, 5, None, None, 4, None, 2, None, 3, None],
    "agency": [0, 3, 2, None, 4, 1, None, None, None, None, 5],
    "services": [0, None, None, None, None, 5, None, 3, None, None, 4],
    "trade": [0, 3, 4, None, None, 5, None, 2, None, None, None],
}

# (company, income categories (4), expense categories (11), customers (8), suppliers (6), amount scale)
DE = {
    "freelancer": ("Beispiel Freelancer (Demo)",
                   ["Projekthonorare", "Beratung", "Workshops", "Sonstige Einnahmen"],
                   ["Fremdleistungen", "Material", "Arbeitsplatz", "Altersvorsorge", "Marketing", "Software", "Versicherungen", "Reisekosten", "Büro", "Gebühren", "Sonstiges"],
                   ["Kunde Alpha GmbH", "Kunde Beta UG", "Kunde Gamma AG", "Kunde Delta e. K.", "Kunde Epsilon GmbH", "Kunde Zeta GmbH", "Kunde Eta KG", "Kunde Theta GmbH"],
                   ["Coworking Beispiel", "Software-Anbieter A", "Bürobedarf B", "Steuerberatung C", "Hosting D", "Druck E"], 0.45),
    "ecommerce": ("Beispiel Onlineshop (Demo)",
                  ["Produktverkauf Shop", "Marktplatzverkäufe", "Versandkosten-Erlöse", "Sonstige Einnahmen"],
                  ["Wareneinkauf", "Verpackung", "Lagermiete", "Personal", "Online-Werbung", "Shop-Software", "Versicherungen", "Versandkosten", "Büro", "Zahlungsgebühren", "Sonstiges"],
                  ["Marktplatz Sammelkunde", "Shop Sammelkunde", "Großbestellung Alpha", "Großbestellung Beta", "Firmenkunde Gamma", "Firmenkunde Delta", "Wiederverkäufer Epsilon", "Wiederverkäufer Zeta"],
                  ["Großhändler A", "Verpackungslieferant B", "Versanddienst C", "Zahlungsdienst D", "Shop-Software E", "Lagerservice F"], 1.1),
    "agency": ("Beispiel Agentur (Demo)",
               ["Kampagnen", "Retainer", "Produktion", "Sonstige Einnahmen"],
               ["Freelancer und Partner", "Produktionskosten", "Büromiete", "Personal", "Werbung Eigenmarke", "Software und Lizenzen", "Versicherungen", "Reisekosten", "Büro", "Gebühren", "Sonstiges"],
               ["Auftraggeber Alpha", "Auftraggeber Beta", "Auftraggeber Gamma", "Auftraggeber Delta", "Auftraggeber Epsilon", "Auftraggeber Zeta", "Auftraggeber Eta", "Auftraggeber Theta"],
               ["Freelancer-Pool A", "Lizenzanbieter B", "Studio-Miete C", "Druckerei D", "Medienpartner E", "Cloud-Dienst F"], 1.6),
    "services": ("Beispiel Dienstleister (Demo)",
                 ["Servicepauschalen", "Einsätze nach Aufwand", "Wartungsverträge", "Sonstige Einnahmen"],
                 ["Material", "Subunternehmer", "Werkstattmiete", "Personal", "Werbung", "Software", "Versicherungen", "Fahrzeug", "Büro", "Gebühren", "Sonstiges"],
                 ["Privatkunde Alpha", "Privatkunde Beta", "Hausverwaltung Gamma", "Hausverwaltung Delta", "Gewerbekunde Epsilon", "Gewerbekunde Zeta", "Gewerbekunde Eta", "Gewerbekunde Theta"],
                 ["Materiallieferant A", "Fachgroßhandel B", "Werkzeugservice C", "Fahrzeugservice D", "Entsorger E", "Softwareanbieter F"], 0.9),
    "trade": ("Beispiel Handel (Demo)",
              ["Handelsware Inland", "Handelsware Ausland", "Lieferpauschalen", "Sonstige Einnahmen"],
              ["Wareneinkauf", "Fracht und Zoll", "Lagermiete", "Personal", "Werbung", "Warenwirtschaft", "Versicherungen", "Fuhrpark", "Büro", "Bankgebühren", "Sonstiges"],
              ["Einzelhandel Alpha", "Einzelhandel Beta", "Händler Gamma", "Händler Delta", "Großkunde Epsilon", "Großkunde Zeta", "Export Eta", "Export Theta"],
              ["Hersteller A", "Hersteller B", "Spedition C", "Zollagent D", "Lagerhaus E", "Software F"], 2.2),
}
EN = {
    "freelancer": ("Sample Freelancer (Demo)",
                   ["Project fees", "Consulting", "Workshops", "Other income"],
                   ["Subcontractors", "Materials", "Workspace", "Retirement savings", "Marketing", "Software", "Insurance", "Travel", "Office", "Fees", "Other"],
                   ["Client Alpha Ltd", "Client Beta Ltd", "Client Gamma Inc", "Client Delta LLC", "Client Epsilon Ltd", "Client Zeta Ltd", "Client Eta Inc", "Client Theta Ltd"],
                   ["Coworking Sample", "Software vendor A", "Office supplies B", "Accounting C", "Hosting D", "Printing E"], 0.45),
    "ecommerce": ("Sample Online Shop (Demo)",
                  ["Shop sales", "Marketplace sales", "Shipping revenue", "Other income"],
                  ["Cost of goods", "Packaging", "Warehouse rent", "Payroll", "Online ads", "Shop software", "Insurance", "Shipping costs", "Office", "Payment fees", "Other"],
                  ["Marketplace bulk customer", "Shop bulk customer", "Bulk order Alpha", "Bulk order Beta", "Business customer Gamma", "Business customer Delta", "Reseller Epsilon", "Reseller Zeta"],
                  ["Wholesaler A", "Packaging supplier B", "Carrier C", "Payment provider D", "Shop software E", "Fulfilment F"], 1.1),
    "agency": ("Sample Agency (Demo)",
               ["Campaigns", "Retainers", "Production", "Other income"],
               ["Freelancers and partners", "Production costs", "Office rent", "Payroll", "Own advertising", "Software and licences", "Insurance", "Travel", "Office", "Fees", "Other"],
               ["Account Alpha", "Account Beta", "Account Gamma", "Account Delta", "Account Epsilon", "Account Zeta", "Account Eta", "Account Theta"],
               ["Freelancer pool A", "Licence vendor B", "Studio rent C", "Print shop D", "Media partner E", "Cloud service F"], 1.6),
    "services": ("Sample Service Business (Demo)",
                 ["Service flat rates", "Time and material jobs", "Maintenance contracts", "Other income"],
                 ["Materials", "Subcontractors", "Workshop rent", "Payroll", "Advertising", "Software", "Insurance", "Vehicle", "Office", "Fees", "Other"],
                 ["Private client Alpha", "Private client Beta", "Property manager Gamma", "Property manager Delta", "Business client Epsilon", "Business client Zeta", "Business client Eta", "Business client Theta"],
                 ["Material supplier A", "Trade wholesaler B", "Tool service C", "Vehicle service D", "Waste disposal E", "Software vendor F"], 0.9),
    "trade": ("Sample Trading Co. (Demo)",
              ["Domestic goods", "Foreign goods", "Delivery fees", "Other income"],
              ["Cost of goods", "Freight and customs", "Warehouse rent", "Payroll", "Advertising", "Inventory software", "Insurance", "Fleet", "Office", "Bank fees", "Other"],
              ["Retail Alpha", "Retail Beta", "Dealer Gamma", "Dealer Delta", "Key account Epsilon", "Key account Zeta", "Export Eta", "Export Theta"],
              ["Manufacturer A", "Manufacturer B", "Carrier C", "Customs agent D", "Warehouse E", "Software F"], 2.2),
}


def _walk(x, mp):
    if isinstance(x, str):
        return mp.get(x, x)
    if isinstance(x, list):
        return [_walk(v, mp) for v in x]
    if isinstance(x, tuple):
        return tuple(_walk(v, mp) for v in x)
    if isinstance(x, dict):
        return {k: _walk(v, mp) for k, v in x.items()}
    return x


def make(lang, tier, industry, seed=7):
    """Return a demo dataset for the given industry (fictional)."""
    if industry not in INDUSTRIES:
        raise ValueError(industry)
    company, inc, exp, cust, supp, scale = (DE if lang == "de" else EN)[industry]
    ds = demo.make(lang, tier, "demo", seed, scale, SUPPLIER_OF[industry])
    mp = {}
    mp.update(dict(zip(ds["cat_inc"], inc, strict=False)))
    mp.update(dict(zip(ds["cat_exp"], exp, strict=False)))
    mp.update(dict(zip([c["name"] for c in ds["customers"]], cust, strict=False)))
    mp.update(dict(zip([s["name"] for s in ds["suppliers"]], supp, strict=False)))
    out = _walk(copy.deepcopy(ds), mp)
    out["company"] = company
    return out
