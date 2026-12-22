"""Shared interval/type labels (kept free of workbook code so datasets and tests can import them)."""
INTERVALS = [("Monatlich", "Monthly", 1), ("Vierteljährlich", "Quarterly", 3), ("Halbjährlich", "Semi-annual", 6), ("Jährlich", "Annual", 12)]
TYPES = [("Einnahme", "Income"), ("Ausgabe", "Expense")]


def iv(lang):
    return [x[0] if lang == "de" else x[1] for x in INTERVALS]


def ty(lang):
    return [x[0] if lang == "de" else x[1] for x in TYPES]


def months(label):
    for de, en, m in INTERVALS:
        if label in (de, en):
            return m
    return 0


def yes(de):
    return "Ja" if de else "Yes"


def no(de):
    return "Nein" if de else "No"


def stress_status(de, lowest, reserve):
    if lowest < 0:
        return "Kritisch" if de else "Critical"
    if lowest < reserve:
        return "Unter Reserve" if de else "Below reserve"
    return "OK"
