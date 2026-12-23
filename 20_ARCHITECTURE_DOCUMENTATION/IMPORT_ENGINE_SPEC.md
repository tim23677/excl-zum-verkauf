# Import engine specification (V6)

Two independent implementations: `src/engine/parse.js` + `formats.js` + `engine.js` (shipped) and
`src/tests/reference_import.py` (test oracle only). Same bytes and options give the same JSON.
Principle: nothing is guessed silently. Whatever cannot be read with certainty becomes an error row (quarantine) with its original line.

## 1 Options (all optional)
- `delimiter` ";" "," "\t" "|"; `dateOrder` "DMY" "MDY" "YMD"; `decimal` "," "."
- `baseCurrency` default "EUR"
- `symbolMap` e.g. {"$":"USD"}: the user's decision for ambiguous symbols
- `rates` e.g. {"USD":"0.92"}: base units for 1 foreign unit, decimal string (point), > 0, at most 8 decimals. Without a rate nothing is converted.
- `invert` true: file lists expenses as positive amounts (some card statements); applies to delimited files with an amount column and no sign column
- `rules` list of {kw, scope "in"|"out"|"both", cat, rate}; `maxRate` default 0.30 (allowed 0..1)
- `mapping` {field: column index}, `headerRow` 0-based index of the header record, -1 = none
- `account`: account label used when the file names none
- `maxRows` default 1048571 (rows of the sheet "Bankdaten")
- `maxSum` default 999999999999999 (minor units): largest turnover, money in plus money out
- `known`: list of earlier transactions {account, date, cents, text, purpose, id, e2e, ref} for duplicate detection across imports

## 2 Decoding
A BOM decides (UTF-8, UTF-16LE, UTF-16BE). Without a BOM:
- the file contains zero bytes: it is UTF-16 if they stand only at odd offsets (LE) or only at even offsets (BE) and make up at least 15 % of all bytes; otherwise it is damaged
- no zero bytes: UTF-8, and if that fails Windows-1252
Decoding is strict except for Windows-1252, which knows every byte. Undecodable bytes, a cut UTF-16 character or a NUL character in the decoded text: {"error":"encoding_invalid"}. Nothing is dropped or replaced in silence.
Read as Windows-1252, but with signs of another encoding (byte C3 followed by 80–BF; E2 followed by two of 80–BF; one of the bytes 81 8D 8F 90 9D): warning `encoding_unsure`.
If the file contains lone CR line ends, all CRLF and CR become LF. The result names the `encoding`: "utf-8", "utf-16le", "utf-16be", "windows-1252".
Other control characters (section 9) are removed from texts and references, but the row gets the review code `control_char`; in amounts and dates they are errors; in XML files they are not permitted: `xml_invalid`.

## 3 Format detection
On the decoded text without leading whitespace:
- starts with "<" and contains "BkToCstmrStmt" or "BkToCstmrAcctRpt": `camt`
- starts with "<" or "OFXHEADER" (any case) and contains "<OFX" followed by ">" or white space (any case): `ofx`
- matches /(^|\n):20:/ and /(^|\n):6[01]/ : `mt940`
- otherwise `csv`

## 4 CSV reading
Physical lines end with CRLF, LF or CR. `line` numbers are 1-based physical lines. A record starts at a physical line.
Cell: if its first character is `"` it is quoted: `""` is a literal quote, the closing quote must be followed by the delimiter, a line end or the end of file.
A quote elsewhere is literal. A record ending in a delimiter has one more empty cell. A line end at the end of file does not start a new record.
Faults of a record:
- `quote`: no closing quote, or the closing quote is followed by another character
- `quote` also: the record covers more than 50 physical lines
- `multiline`: the record covers several physical lines and at least one of its continuation lines (2nd and later physical line of the record)
  looks like a record of its own: the raw line, trimmed and with leading `"` removed, starts with a date form (section 6, followed by the delimiter, a `"`, "T" or white space)
Recovery: a faulty record is reduced to its first physical line; it is quarantined as one error row; reading continues at the next physical line.
So every physical line belongs to exactly one record, and one stray quote can never swallow following transactions.
A record whose cells are all blank after trimming is empty: `skippedEmpty`.
For a faulty record `cells` = the raw line split at the delimiter (quotes untouched).

Delimiter detection: for ";", "\t", ",", "|" in this order take the first 30 non-empty records; most frequent cell count > 1 (tie: larger);
score = records with this count; best score wins, ties: higher cell count, then order. Nothing found: ";".

## 5 Header and columns
Normalised header name: lower case, all characters except a-z 0-9 ä ö ü ß € removed.
Synonyms (first synonym in list order that matches an unused column wins; fields are assigned in this order):
- date: buchungstag buchungsdatum datum date bookingdate transactiondate postingdate valutadatum wertstellung valuta
- valueDate: valutadatum wertstellung wertstellungsdatum valuta valuedate
- amount: betrag umsatz amount value brutto gross
- debit: soll lastschrift debit ausgang paidout
- credit: haben gutschrift credit eingang paidin
- sign: sollhaben sollhabenkennzeichen sollhabenkz sh debitcredit creditdebit drcr crdr
- text: beguenstigterzahlungspflichtiger begünstigterzahlungspflichtiger namezahlungsbeteiligter auftraggeberempfänger zahlungsempfängerin
  zahlungsempfänger empfänger auftraggeber name payee counterparty partnername description beschreibung text buchungstext
- payer: zahlungspflichtiger zahlungspflichtigerin payer
- purpose: verwendungszweck purpose reference memo details referenz
- currency: währung waehrung currency
- id: transaktionsid transaktionsnummer umsatzid transactionid transactionno fitid uniqueid
- e2e: endtoendreferenz endtoendid endtoendref kundenreferenzendtoend
- ref: bankreferenz bankreference umsatzreferenz buchungsreferenz referenznummer
- account: auftragskonto eigeneskonto ibanauftragskonto account accountname
- iban: kontonummeriban ibanzahlungsbeteiligter gegenkonto counterpartyiban iban kontonummer
Header currency: for amount, debit and credit a header also matches if the normalised name is synonym + "in" + X or synonym + X where X is "€"
or a lower-case ISO code of section 7. Per synonym the exact name is tried first, then names with currency, columns left to right. Header currency of the row = that of the amount
column (or of the debit/credit column that is used).
Header record: the first of the first 30 non-empty, fault-free records giving `date` and (`amount` or `debit` or `credit`). None: {"error":"no_header"},
unless `mapping` is given (then headerRow defaults to -1). Non-empty records before the header are `preamble`.
Unnamed sign column: without sign column and without given mapping, an unnamed column directly right of the amount whose non-empty values are all S or H.
Row width: more cells than the header with a non-blank extra cell, or fewer cells than needed for the highest mapped date/amount/debit/credit/sign column: error `csv_columns`.
Without header record (headerRow -1) only the "fewer" check applies.

## 6 Dates
Trim; at the first space or "T" a time may follow (one or two digits, ":" or ".", two digits, then anything; behind an 8-digit date also hhmm or hhmmss without a sign); anything else there makes the date invalid ("31.12.2026 - 02.01.2027").
Forms: 8 digits YYYYMMDD, or a sep b sep c with equal separators out of . - /
First part 4 digits: Y-M-D (month and day 1–2 digits). Otherwise first part at most 2 digits, last part 2 digits (20yy) or 4 digits; order DMY or MDY; with order YMD only yy-m-d with a first and last part of 2 digits.
Calendar check, years 1990–2100.
Detection looks at the values with a first part of at most 2 digits in fault-free data rows. For each: possible as DMY, as MDY, as YMD (first and last part 2 digits, first part 15–40). A value possible in no order proves nothing.
Values with "." (points) and values with "-" or "/" (bars) are judged apart. A value possible as DMY but not as MDY proves DMY and the other way round.
1. No value: YMD, certain.
2. There are bars and every bar is possible as YMD: the part that hardly changes (largest − smallest <= 2) is the year.
   Only the first part hardly changes: YMD; certain without points, with points `mixed`; but ambiguous when its largest value is smaller than the smallest last part (15-01-23 … 16-03-25). Only the last part: continue with 3, unless the largest last part is smaller than the smallest first part, as in 23-01-15 … 26-12-15, or the smallest last part is at least 28 and larger than every first part, as in 23-01-31 … 26-12-31 (then ambiguous like the next case). Both or neither: ambiguous, order DMY; `mixed` if there are points.
   Choices for the user: DMY, YMD.
3. Both DMY and MDY are proven, or MDY is proven but not by the points that exist: ambiguous and `mixed`, order DMY. Choices DMY, MDY.
4. Bars prove nothing: ambiguous, order MDY if proven, else DMY. Choices DMY, MDY.
5. Otherwise the proven order, without proof DMY.
Result: `dateOrder`, `dateAmbiguous`, `dateMixed`, `dateChoices`. A given dateOrder is never ambiguous; values that do not fit it become error rows. While `dateAmbiguous` is true, every accepted row carries `date_ambiguous` and is not taken over without a decision.
"date form" in section 4 = /^\d{1,4}([.\-\/])\d{1,2}\1\d{1,4}/ or /^\d{8}(?!\d)/.

## 7 Amounts and currencies
Integer minor units, never floating point. Trim; "'" and white space between digits are removed only as thousands separators (exactly 3 digits follow); "10,00 5" is invalid. Other white space separates tokens.
prefix (everything before the number) and suffix (everything after it) must consist completely of tokens:
- sign: + - − (U+2212); parentheses: "(" in the prefix and ")" in the suffix (negative)
- S or H, suffix only: S negative, H positive
- currency: ISO code (3 letters, any case) out of: EUR USD GBP CHF CAD AUD NZD SEK NOK DKK ISK PLN CZK HUF RON BGN TRY RSD UAH RUB ILS AED SAR EGP ZAR JPY CNY HKD SGD KRW INR THB IDR MYR PHP TWD VND BRL MXN ARS CLP COP
- "EURO" = EUR; symbols € EUR, £ GBP, US$ USD, CA$ and C$ CAD, AU$ and A$ AUD, NZ$ NZD, HK$ HKD, S$ SGD, R$ BRL, ₺ TRY, ₹ INR, ₽ RUB, ₩ KRW, ₪ ILS, zł PLN, Kč CZK, Ft HUF, Fr. and SFr. CHF
- ambiguous symbols: $ ¥ kr — decided only by `symbolMap`
At most one sign token (sign, parentheses or S/H) except the pair (sign, S/H) which is checked for contradiction. At most one currency token; two equal ones are allowed.
Two different currencies: `currency_conflict`.
Number: digits with optional groups of exactly 3 (first group 1–3) separated by the non-decimal character of "." and ",", optional decimal character with 1 or 2 digits; ",5" allowed.
Absolute limit 1e12 units. Everything else: `amount_invalid`. The number text may contain only digits, "." and ","; other cells are ignored by the decimal detection.
Decimal detection over all amount cells of fault-free data rows: count numbers ending in ",d", ",dd" against ".d", ".dd"; more "." -> ".", else ","; both 0: a number containing "." + 3 digits -> ",";
else one containing "," + 3 digits -> "."; else ",". Mixed evidence (both counts > 0): `decimalMixed` true (information).

Currency of a row: from currency column (ISO code, EURO or symbol as above; unknown text: `currency_unknown`), amount cell, header currency.
- column and cell name different currencies: `currency_conflict`. Header currency applies only when neither names one; if one of them names another one: `currency_conflict`.
- ambiguous symbol without decision: resolved by an unambiguous column/cell/header currency if that is one of the candidates ($: USD CAD AUD NZD HKD SGD MXN, ¥: JPY CNY, kr: SEK NOK DKK ISK); else `currency_ambiguous`
- none named: base currency is assumed; the result says so in `currencyAssumed` (number of rows)
- foreign currency with a rate: converted, half-up, code `converted` (review), `orig` = original minor units, `cur` = currency. Without a rate: `currency` (error). An unusable rate counts as no rate. If the conversion yields 0: `amount_zero`; above 1e12 units: `amount_too_large`, cents stays the amount as written.
JPY, KRW, VND, CLP, ISK amounts are handled with 2 decimals like all others.

## 8 Sign conventions (`signConvention`)
- `signed`: amount column with its own sign; S/H suffix allowed. An explicit "-" or parentheses together with H, or an explicit "+" with S: `sign_conflict`.
- `marker`: amount column plus S/H column. Marker negative: S SOLL D DR DEBIT -, positive: H HABEN C CR CREDIT +, any case; other or empty: `sign_invalid`.
  Unsigned amount: marker decides. Signed amount: must agree with the marker, otherwise `sign_conflict`. A suffix S/H must agree as well. Zero never conflicts.
- `debit_credit`: two columns. A zero amount next to a non-zero one counts as empty; both zero or both empty or both non-zero: `amount_invalid` (both zero: amount 0 -> `amount_zero`).
  Debit: unsigned or negative -> negative; explicit "+" or H: `sign_conflict`. Credit: unsigned or "+" -> positive; explicit "-", parentheses or S: `sign_conflict`.
- `camt`: CdtDbtInd CRDT/DBIT; `mt940`: C, D, RC, RD (RC reverses a credit: negative, RD reverses a debit: positive); `ofx`: signed TRNAMT.
A contradiction never changes the direction of a payment; the row stays in quarantine (cents null).

## 9 Rows
- `text`, `purpose`: trimmed, control characters (U+0000–0008, 000E–001F, FFFE, FFFF) removed, cut after 32,000 characters (Excel limit 32,767), white space runs collapsed. For cents > 0 a non-empty payer replaces text.
- Formula protection: value of text or purpose, untrimmed or cleaned, starting with = + - @ TAB CR: `inj` 1 and prefix "· ".
- Errors, in this order: csv_quote (faults `quote`), csv_multiline, csv_columns, date_invalid, amount_invalid | sign_invalid | sign_conflict (at most one), amount_zero, currency_conflict, currency_unknown, currency_ambiguous, currency, amount_too_large, capacity, sum_too_large.
  A row with a structure fault (csv_*) carries only that code; date and cents null; `raw` = its raw physical line (at most 500 characters).
  Currency codes: only the first that applies. When the cell itself names two different currencies the amount is null and only `currency_conflict` is set.
  For a currency error cents stays the amount as written (sign included), never converted.
- capacity: the row would be accepted, but `maxRows` accepted rows (status not error, not dup) were reached before.
- sum_too_large: the sum of |cents| of all accepted rows (duplicates are counted separately) would exceed `maxSum`. 15 digits are exact in JavaScript and in an Excel cell; a row is refused rather than a total rounded.
- value date: parsed with the same order; invalid -> "" (no error).
- Rows with invalid date / amount carry `rawDate` / `rawAmount` (amount cell; with sign column "amount | sign"; debit/credit "debit | credit").

## 10 Duplicates
Compared are rows without error; known entries hold cleaned texts. `account` = account cell, else file account, else option, else "". Upper case throughout. ids "", "NOTPROVIDED", "NONREF", "NICHT ANGEGEBEN" count as missing.
fingerprint = the six fields account, date, cents, upper(text), upper(purpose), e2e. All composed keys compare field by field (every field carries its length):
text "A|B" with purpose "C" never equals text "A" with purpose "B|C".
The mark "· " that this program puts in front of a formula character (= + - @ tab CR) is ignored in every comparison, because workbooks are read without it.
1. id present: same account+id seen before (file or known): same date and cents -> `dup_id` (certain), else `id_conflict` (review, not a duplicate).
2. else, row without id but with ref: an unused `known` entry has the same account+ref+date+cents -> `dup_ref` (certain). Never applied inside one file: banks may repeat a reference.
3. else, row without id: an unused `known` entry has the same fingerprint: `dup_repeat` (certain: repeated import, counted). Rules 2 and 3 use up a known entry; each absorbs at most one row, first unused in list order.
   The known entry may have an id. Rows with an id are never dropped because of their content; rule 5 only asks.
4. else, row without id: the same fingerprint was seen before in this file, on a row with or without id: `dup_possible` (review), first such row.
5. else: the known list contains an entry with the same date and cents and a matching account and name: `dup_possible` (review), first in list.
   Account matches when equal or when one side names none. Name matches when upper(text) is equal or the shorter one (at least 6 UTF-16 units) is the beginning of the longer one.
   A row with an id is compared by name only with entries without an id. An entry with the same id and a matching account (one side names none) is a question whatever its name is; an entry with another id is another transaction. This finds the same payment in another format of the bank (CSV and CAMT) and a further identical payment after rule 3 has used up its entries.
Certain duplicates: `dup` 2, status "dup", not transferred unless the user releases them. Possible: `dup` 1, status review. Others 0.
Rows with different ids are never duplicates of each other, however similar. `dupOf` = {"line": n} or {"known": index in `known`} of the first matching earlier row
(rule 3: the next unmatched known entry in list order; rules 1, 2, 4: the first seen; rule 5: first in list).
For rule 1 the first occurrence of an id (known first, then file order) is the reference; a dup or conflict never replaces it. Rows with status dup do not enter the fingerprint/ref/id memory.

## 11 Reversal, category, net
- reversal keywords in upper(text + " " + purpose): STORNO RÜCKBUCHUNG RUECKBUCHUNG RÜCKLASTSCHRIFT RUECKLASTSCHRIFT REVERSAL CHARGEBACK, or a bank reversal flag (camt RvslInd true, mt940 RC/RD): code `reversal`;
  pairs with the most recent earlier unpaired non-reversal accepted row (no error, not dup) with opposite cents and equal upper(text): both get `pairLine`. Dup rows do not take part.
- Rules: only rows without error. First rule (non-blank kw after trim) with matching scope whose upper(trimmed kw) is contained in the haystack. cat, rate; `ruleNo` 1-based index in the given list, else 0.
  A rule rate must be a finite number 0 <= rate <= maxRate; otherwise the row gets `rate_invalid`, rate null, net null.
- net = |cents| / (1 + rate) rounded half up, exact; rate with 6 decimals.

## 12 Status and totals
A row with errors carries only error codes. Review codes in this order: id_conflict, dup_possible, converted, reversal, no_rule (no rule matched or category empty), rate_invalid, formula_char, control_char (one of text, purpose, id, e2e, ref, account, iban contained control characters, which were removed), date_ambiguous.
status: "error" if any error; else "dup" if certain duplicate (codes: dup_id | dup_ref | dup_repeat first); else "review" if any review code; else "ok".
totals: read, ok, review, error, dup (status dup), possible (dup 1), income, expense (positive), net sums over status ok and review; dupSum = signed sum of status dup.
Checks: read = ok + review + error + dup; `lines` = physical lines of the file (CSV; a line end at the end of file adds none);
`lineCheck` = header lines + preamble lines + empty lines + data lines = lines.

## 13 Other formats
Amounts of these formats are digits with one decimal character and one or two decimals, without grouping, blanks or currency; a third to fifth decimal may only be zero. CAMT: point, no sign. OFX: point or comma, optional sign. MT940: a comma is mandatory, the decimals behind it may be missing. Everything else is an error row, in balances an unreadable balance.
CAMT.053/052: entries `Ntry` with `Sts` missing or BOOK (code or text); others counted in `pending`. Several `TxDtls` with own amounts whose sum equals the entry amount and equal currency -> one row per TxDtls, otherwise one row per entry
(text and purpose of the first TxDtls; `batch` = number of TxDtls). Fields: Amt/@Ccy, CdtDbtInd, RvslInd (a reversal keeps the direction of CdtDbtInd of the entry), BookgDt/Dt|DtTm, ValDt (YYYY-MM-DD, optional time, or time zone Z, +hh:mm), counterparty = Dbtr/Nm for credits, Cdtr/Nm for debits (also below Pty),
purpose = Ustrd joined with a blank, then per Strd every RfrdDocInf/Nb and CdtrRefInf/Ref that is not yet a word of it (nothing at all: AddtlNtryInf of the entry), EndToEndId, AcctSvcrRef (of TxDtls, else entry), counterparty IBAN, account = Acct/Id/IBAN or Othr/Id. id empty; ref = AcctSvcrRef; when an entry is split into several rows ref gets "/n".
Of several balances the first opening one (OPBD before PRCD) and the last closing one count. OPBD, PRCD or CLBD without usable amount or direction: warning `balance_unreadable`.
DOCTYPE or ENTITY declarations are refused: {"error":"xml_forbidden"}; not well formed or with control characters: {"error":"xml_invalid"}.
MT940: `:25:` account, `:60F:`/`:60M:` currency and opening balance, `:61:` value date YYMMDD, optional entry date MMDD, mark (C D RC RD), optional third currency letter, amount with comma (a line of another form is an error row with date_invalid and amount_invalid, nothing else is read from it), directly behind it `:86:` with ?20-?29,?60-?63 purpose, ?32 ?33 name, ?31 IBAN (a "?" that is not followed by two digits is text), SEPA tags EREF+ KREF+ MREF+ CRED+ DEBT+ SVWZ+ ABWA+ ABWE+ IBAN+ BIC+ COAM+ OAMT+, only when one of the first six occurs; behind SVWZ+ only ABWA+ and ABWE+ separate. Used: EREF as e2e; purpose = text before the first tag and SVWZ, joined with a blank. In front of the first ?nn stands a transaction code (up to four letters or digits, dropped). Other text there: with one single ?nn the whole field is text, with more it is put before the purpose; a text field with SVWZ+ is split by the tags as well;
  or `:86:` beginning with a slash code (`/TRTP/…/IBAN/…/NAME/…/REMI/USTD//…/EREF/…`, `/CNTP/account/BIC/name/town//`): the lines are joined without a blank, each known code separates once (a repeated code is text), closing slashes are dropped,
  text = NAME or the name in CNTP, purpose = REMI without USTD/STRD (none: the whole field), e2e = EREF, IBAN = IBAN or CNTP; `:62F:`/`:62M:` closing balance; every page of a statement is checked on its own. A page with an opening balance but without a closing one before the next `:20:` or `:60x:` or the end of the file is cut off: {"error":"file_incomplete"}, and so is a last message that consists of its head only (fields 13, 20 to 29, 34), and a file whose very end is the beginning of a closing balance without its comma. An opening or closing balance that cannot be read: warning `balance_unreadable`, no entry in `balances`. A line "-" or "-}…" ends a message.
OFX: DOCTYPE or ENTITY: `xml_forbidden`. Comments are left out (not inside CDATA); a comment that contains a tag could hide transactions: ofx_invalid. Then, blanks and Ctrl-Z at the end of the file are ignored. The text must then end with `</OFX>`, else {"error":"file_incomplete"}. If it starts with "<?" it is XML (OFX 2.x) and must be well formed, otherwise SGML (OFX 1.x), read from `<OFX>` (attributes of this element are ignored):
  - an element with text is a value; its end tag may be missing. An element without text holds the following elements up to its end tag. If the end tag of an outer element comes first, it was an empty value and what followed stands beside it.
  - a reference to a character that XML does not allow stays as it is written
  - `<NAME/>` is an empty value
  - never without end tag and never with text: OFX SIGNONMSGSRSV1 SONRS STATUS FI BANKMSGSRSV1 CREDITCARDMSGSRSV1 STMTTRNRS CCSTMTTRNRS STMTRS CCSTMTRS BANKACCTFROM CCACCTFROM BANKTRANLIST STMTTRN BANKTRANLISTP STMTTRNP PAYEE BANKACCTTO CCACCTTO CURRENCY ORIGCURRENCY LEDGERBAL AVAILBAL
  - text behind an end tag, an unknown end tag, "<" that begins no tag (except one CDATA section as the whole value) or 60 open elements: damaged
  Damaged, or TRNAMT, DTPOSTED, FITID, TRNTYPE, NAME or MEMO twice in one transaction (two transactions melted into one), or a STMTTRN anywhere else than directly in STMTRS, CCSTMTRS or their BANKTRANLIST: {"error":"ofx_invalid"}. No STMTRS or CCSTMTRS: {"error":"ofx_no_statement"}. A damaged file is refused as a whole, because nobody can tell what is missing.
  Per statement: CURDEF, ACCTID of BANKACCTFROM or CCACCTFROM (missing: warning `account_missing`), STMTTRN directly or in BANKTRANLIST; STMTTRNP counts as `pending`.
  Per transaction: DTPOSTED (first 8 digits; missing or invalid: error row), DTUSER as value date, TRNAMT (missing or invalid: error row), FITID (id), NAME, else PAYEE/NAME, MEMO, ACCTID of BANKACCTTO or CCACCTTO as iban. A CURRENCY block means TRNAMT is in CURSYM (ORIGCURRENCY is information only).
  LEDGERBAL/BALAMT is the closing balance: `balances` entry with open null and ok null, because OFX names no opening balance; unreadable: warning `balance_unreadable`.
Balance check: when the file has opening and closing balances: `balances` [{account, open, close, sum, ok}] in minor units.
QIF is not supported: it has no account currency, no transaction id and an ambiguous date format; a reliable import is not possible.

## 14 Result
{format, encoding, warnings, delimiter, dateOrder, decimal, decimalMixed, dateAmbiguous, dateMixed, dateChoices, signConvention, headerRow, preamble, skippedEmpty, lines, lineCheck, currencyAssumed, pending, balances, rows, totals}
row: {line, date, valueDate, cents, cur, orig, text, purpose, cat, rate, net, status, dup, dupOf, inj, codes, pairLine, id, e2e, ref, account, iban, ruleNo, batch} plus rawDate, rawAmount, raw where applicable.
`cur` = named or assumed currency ("" for structure faults, unknown, conflicting or ambiguous currency); `orig` null unless converted; `batch` 0 except camt.

## 15 Matching (`match.js`)
Order of the checks; the first that applies decides. `take` 2 = the user has to decide before the takeover.
1. Own account (counterparty IBAN is one of the accounts in the files): internal transfer.
2. Document numbers in the text. Separators are ignored for searching; if two invoices differ only in separators, the spelling in the text decides, otherwise nothing is proposed (`number_unclear`).
   A number without letters needs a fitting amount or customer name as well (`number_only`). Cancelled invoices never match.
   - Invoices and credit notes named together: only if their balance equals the payment, all are settled (certain); otherwise the user decides.
   - Sum equal: certain. One invoice, unpaid, difference within the discount limit (3 % of gross): payment plus cash discount. Less: partial payment. More, or several invoices that do not add up: `take` 2.
   - Converted foreign currency with a difference: never cash discount, `take` 2.
   - Money out for a settled invoice: refund or chargeback, `take` 2.
3. Keywords: transfer, private contribution or withdrawal, tax office.
4. Reference of an open expense in the text and equal amount: expense paid (certain). Also for negative expenses (credit notes of suppliers).
5. Equal amount and at least half of the words of the customer name, unambiguous: payment (likely). Equal amount only: listed as candidates, also when a category rule applies.
6. Equal amount and supplier name of an open expense: expense paid (likely).
7. Loan keywords: left open, because interest and repayment have to be split.
8. Category rule. If the category belongs only to the other side, the entry is a refund (negative expense or income), `take` 2.
Afterwards: an entry made by hand (no import reference) with the same signed amount and a date at most five days away sets `take` 2 (`already_recorded`), except for matches with number and amount. Each entry made by hand explains one transaction only.
