# Import engine specification (V6)

One behaviour, two independent implementations: `engine/engine.js` (shipped to customers) and
`engine/reference_import.py` (test oracle only). Given the same bytes and options both return identical JSON.

## Input
`run(bytes, options)`; options (all optional):
- `lang`: accepted, no effect on the result (the JSON holds language-neutral codes; the UI translates)
- `delimiter`: ";" "," "\t" "|" – else detected
- `dateOrder`: "DMY" | "MDY" | "YMD" – else detected
- `decimal`: "," | "." – else detected
- `baseCurrency`: default "EUR"
- `rules`: list of {kw, scope, cat, rate}; scope "in" | "out" | "both" (empty = both); rate is a number 0..1 or null
- `mapping`: {date, amount, debit, credit, text, purpose, currency} -> 0-based column index; else from header
- `headerRow`: 0-based index of the header line – else detected

## Decoding
BOM UTF-8 / UTF-16LE / UTF-16BE decides. Otherwise strict UTF-8; if that fails, Windows-1252. BOM removed. NUL characters removed.

## CSV
RFC 4180: quote `"`, doubled quote = literal quote, delimiter and newlines allowed inside quotes, line ends CRLF, LF or CR.
A quote only opens a quoted field at the start of a field; elsewhere it is literal. A quoted cell that is never closed, or that holds a later line with a date field, is a lost quote (see V6).
A record whose cells are all empty after trimming is an empty line: skipped, counted in `skippedEmpty`.

## Delimiter detection
For each candidate in the order ";", "\t", ",", "|": parse the first 30 non-empty records; take the most frequent cell count > 1
(ties: larger cell count); score = number of records with that cell count. Highest score wins; ties: higher cell count, then candidate order.
No candidate has a cell count > 1: ";".

## Header and mapping
Header names are compared lower-cased, trimmed, with all characters except a–z, 0–9, ä, ö, ü, ß, € removed.
- date: buchungstag, buchungsdatum, datum, date, bookingdate, transactiondate, postingdate, valutadatum, wertstellung, valuta
- amount: betrag, umsatz, amount, betrageur, betrag€, umsatzeur, value, amounteur, amount€, brutto, gross
- debit: soll, lastschrift, debit, ausgang, paidout
- credit: haben, gutschrift, credit, eingang, paidin
- sign: sollhaben, sollhabenkennzeichen, sollhabenkz, sh, debitcredit, creditdebit, drcr, crdr
- text: beguenstigterzahlungspflichtiger, begünstigterzahlungspflichtiger, namezahlungsbeteiligter, auftraggeberempfänger,
  zahlungsempfängerin, zahlungsempfänger, empfänger, auftraggeber, name, payee, counterparty, partnername, description, beschreibung,
  text, buchungstext
- payer: zahlungspflichtiger, zahlungspflichtigerin, payer (used as text for incoming payments when not empty)
- purpose: verwendungszweck, purpose, reference, memo, details, referenz
- currency: währung, waehrung, currency

Sign column (only together with `amount`): S, SOLL, D, DR, DEBIT, - make the amount negative; H, HABEN, C, CR, CREDIT, + positive
(case-insensitive); anything else, including empty, is `amount_invalid`. Without a named sign column and without a given mapping,
an unnamed column directly right of the amount whose non-empty values are all S or H is used as the sign column.

For each field the first synonym in list order that matches a header cell wins; a column is used by at most one field
(fields are assigned in the order date, amount, debit, credit, sign, text, payer, purpose, currency). The header row is the first of the first 30 non-empty records that yields
`date` and (`amount` or `debit` or `credit`). If none: error result `{"error": "no_header"}` (unless `mapping` is given; then
headerRow defaults to -1 = no header). Records before the header are preamble and ignored; `preamble` counts them.

## Dates
Trim. A time part after a space or "T" is cut off. Forms: a sep b sep c with sep in . - / (both separators equal), or 8 digits YYYYMMDD.
Three parts: if the first has 4 digits it is YMD regardless of dateOrder. Otherwise the order is DMY or MDY: year = third part,
2 digits -> 2000 + yy, 4 digits as is; 1 or 3 digits invalid. Day and month 1–2 digits. Year 1990–2100, real calendar date. Result "YYYY-MM-DD".
Detection (only when dateOrder not given): over all data rows' date strings of the a-sep-b-sep-c form with non-4-digit first part:
if any first part > 12 -> DMY; else if any second part > 12 -> MDY; else DMY if the separator of the first such string is ".",
otherwise ambiguous: DMY and `dateAmbiguous: true`. If no such strings: YMD.

## Amounts (integer cents, never floating point)
Trim; remove spaces, non-breaking and narrow spaces, "'" , the symbols € $ £ and the codes EUR, USD, GBP, CHF (case-insensitive).
Then exactly one sign marker at most: leading "+" or "-" or "−"(U+2212), trailing "-" "+" "−", enclosing parentheses (negative),
trailing "S" (negative) or "H" (positive), case-insensitive. The rest must match: digits with optional thousands groups
(the non-decimal separator of "." and ",", groups of exactly 3, first group 1–3) or plain digits, optionally the decimal separator
followed by 1 or 2 digits; a bare ",5" style (no integer digits) is allowed. Anything else is invalid. Absolute value limit 1e12.
Decimal detection: over all amount cells (after removing sign markers/currency): count cells matching `,\d{1,2}$` and `\.\d{1,2}$`;
more "." -> ".", else "," . If both counts are 0: a cell containing "." followed by 3 digits -> "," ; a cell containing "," followed by 3 digits -> "."; else ",".
Debit/credit columns (used when there is no amount column): credit value -> +|v|, debit value -> −|v|; both non-empty or both empty -> invalid.

## Row processing (data rows after the header, empty lines skipped)
- `line`: 1-based number of the physical record in the file (counting all records, including preamble and empty ones).
- `text`, `purpose`: trimmed, inner runs of whitespace (incl. newlines) collapsed to one space; "" if column absent.
- Formula injection: if the cell value (before trimming) of text or purpose starts with = + - @ TAB or CR, set `inj` and prefix the cleaned value with "· ".
- Currency: non-empty currency cell, upper-cased, € -> EUR, different from baseCurrency -> error.
- Errors, duplicate keys and the order of codes: see the V6 section below.
- Reversal: upper(text+" "+purpose) contains STORNO, RÜCKBUCHUNG, RUECKBUCHUNG, RÜCKLASTSCHRIFT, RUECKLASTSCHRIFT, REVERSAL or CHARGEBACK
  -> warning; if an earlier valid, non-reversal, not yet paired row has exactly the opposite cents and the same upper(text),
  pair with the most recent such row. Both rows get `pairLine` (the other row's line). "Valid" here means: no error.
- Category: only rows without error. hay = upper(text + " " + purpose). First rule (list order) with non-empty kw, scope matching
  the sign ("in" for cents > 0, "out" for < 0, "both"/"" always) and upper(kw) contained in hay. cat = rule.cat; rate = rule.rate;
  net = round-half-up(|cents| / (1 + rate)) in cents when rate is not null.
- Warnings (status review), in this order: possible duplicate; reversal; no rule; formula character; ambiguous date (dateAmbiguous).
- status: error if any error, else review if any warning, else ok.
- Rows with invalid date or amount additionally carry `rawDate` / `rawAmount` (the untouched cell strings).

Upper-casing = Unicode default upper case (JS toUpperCase, Python str.upper).

## V6 behaviour (takes precedence over anything above)
- Lost quote: an unterminated quoted cell, a multi-line cell with a later line containing a date field, or text after the closing quote of a
  multi-line cell. Result `{"error":"broken_quote","line":n}`; with `recover` only the broken physical line becomes an error row.
- Capacity: more than `maxRows` (500,000, minus `used`) data rows -> `{"error":"too_many_rows", rows, used, max, parts}`.
- Delimiter detection prefers a delimiter that yields a usable header row.
- Date detection counts only plausible day/month pairs; evidence for both orders sets `dateConflict` and `dateAmbiguous`.
- Additional header fields: txid (transaktionsid, transactionid, transaktionsnummer, umsatzid, bankreferenz, transaktionscode),
  fee (gebühr, gebuehr, fee), status (status, info), own (auftragskonto, ibanauftragskonto, eigeneskonto, ownaccount); currency also whg, wkz,
  währungskennzeichen, waehrungskennzeichen.
- Sign marker in the amount contradicting the sign column, both debit and credit non-zero, or a negative credit -> `sign_conflict`.
  A zero in the unused debit/credit column is allowed.
- Currency named in the amount cell or currency column: contradiction -> `currency_conflict`; differs from base currency ->
  converted with `fxRates` (6 decimals, half up; `origCur`, `origCents`) or error `currency`.
- Rule rate outside 0..1 or not a number -> `rate_invalid`. A row with fewer cells than needed or surplus content -> `columns`.
- `not_booked`: status contains vorgemerkt, abgelehnt, storniert, ausstehend, pending, declined, cancel, denied or failed.
- `balance_line`: a cell is exactly Anfangssaldo, Endsaldo, Alter/Neuer Kontostand, Kontostand, Opening balance or Closing balance.
- A non-zero fee adds warning `fee` and `row.fee`; the fee is NOT booked.
- Duplicate key: (`account` option, else own-account cell) | then `id|txid|date|cents`, or `date|cents|HAY`. Placeholder IDs
  (NOTPROVIDED, NONREF, N/A, keine, dashes, zeros) are ignored. `known` keys give `dup_known`; `approved` line numbers lift a duplicate.
- `overrides[line]` {date, amount} correct a row (amount in base currency) -> `corrected`.
- Totals: income/expense over non-error rows; checkedIncome/checkedExpense additionally without duplicates.
- Codes (errors first, then warnings): date_invalid, amount_invalid, sign_conflict, amount_zero, currency_conflict, currency, quote,
  broken_quote, columns, rate_invalid, not_booked, balance_line; dup, dup_known, dup_approved, fee, reversal, converted, corrected,
  no_rule, formula_char, date_ambiguous.

## Clarifications
- `preamble` counts non-empty records before the header; `skippedEmpty` counts all empty records of the file.
- `dup`, `reversal`, `formula_char` and `date_ambiguous` can also appear on error rows; `no_rule` only on non-error rows.
- A matching rule with an empty `cat` counts as a match (no `no_rule`).
- `net` is exact half-up rounding with the rate taken to 6 decimals.
- Every row carries `account` (option `account`, else the cleaned own-account column, else "") and `fxRate` (rate used for a converted amount, else null).
- Option `feeRows`: a valid row with a non-zero fee (convertible if in a foreign currency) gets code `fee_split` instead of `fee` and is followed by
  one extra row: fee amount (sign as in the file, or negative with `feeSign:"cost"`), text `<feeLabel>: <text>`, category `feeCategory`, codes
  `fee_row` (plus `no_rule` without category, `fee_positive` if > 0), key `<main key>|fee`, its own duplicate state. The fee is converted with the
  file currency even when the amount was corrected by hand. `totals.read` counts file records only.
- Duplicate keys start with the account. A registered key with the same rest counts as known if either side has no account; if both name
  different accounts the row gets code `dup_other_account`.
- Transfer formats have 14 columns: date, amount, text, purpose, category, rate, net, status, note, line, account, original amount, currency, exchange rate.
