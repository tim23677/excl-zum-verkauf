# Mutationstest

Stand 23.12.2026, Version 6.2.0. In Kopien der Import-Engine wird je ein kleiner Fehler eingebaut, zum Beispiel `<` statt `<=`. Gemessen wird, ob die Tests ihn bemerken.

## Ergebnis

| Stichprobe (je 160 Fehler) | vor den neuen Tests bemerkt | danach bemerkt |
|---|---:|---:|
| Startwert 6 | 115 (72 %) | 137 (86 %) |
| Startwert 7 | 125 (78 %), schon mit den Tests aus Stichprobe 6 | 138 (86 %) |
| **zusammen** | 240 (75 %) | **275 (86 %)** |

**Das Ziel von 95 % ist nicht erreicht.**

So sind die Zahlen zu lesen:

- Die rechte Spalte ist günstiger als die Wirklichkeit, weil die neuen Tests gezielt zu den unbemerkten Fehlern dieser beiden Stichproben geschrieben wurden. **Für Code, den die Stichproben nicht trafen, ist der Wert von 78 % die ehrlichere Schätzung.**
- 6.1.0 kam auf 80 %. Die Stichproben sind nicht vergleichbar, weil sich der Code geändert hat.
- Beim zweiten Durchgang wurden nur die unbemerkten Fehler wiederholt. Ein Prozess wurde dabei wegen zu wenig Arbeitsspeicher beendet; ein Fehler kann dadurch zu Unrecht als bemerkt gelten.

## Die 45 übrigen Fehler

| Gruppe | Anzahl | Beispiel |
|---|---:|---|
| nach Durchsicht ohne Wirkung auf das Ergebnis | 22 | Größe eines Zwischenspeichers, gleichwertige Schleifengrenze |
| nur Meldungstext oder Fortschrittsanzeige | 6 | Zelladresse in der Meldung einer fehlgeschlagenen Kontrolle |
| offen, Wirkung möglich oder nicht geklärt | 17 | Umsatz über genau 0 oder 1 Cent mit Stichwort, Reihenfolge gleicher Hinweise |

Ohne die 22 wirkungslosen wären es 92 %. „Ohne Wirkung“ ist eine Einschätzung nach Lesen des Codes, kein Beweis.

## Umfang

Ausgeführt werden die Node-Tests und der Differenztest gegen Python, nicht die Übernahme- und Browsertests. Oberfläche (`ui.js`) und Mappengenerator sind nicht enthalten. Rohdaten: `10_QUALITY_ASSURANCE/mutation_engine_v62.json`.

```
cd 12_SOURCE_CODE/src/tests
python mutation_engine.py --count 160 --seed 8 --out result.json
```
