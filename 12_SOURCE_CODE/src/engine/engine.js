/* Optivance Import Engine V6 – linear-time bank CSV processing. No dependencies, no network, no eval.
 * Behaviour is defined in 20_ARCHITECTURE_DOCUMENTATION/IMPORT_ENGINE_SPEC.md. */
(function (root) {
  "use strict";

  const SYN = {
    date: ["buchungstag", "buchungsdatum", "datum", "date", "bookingdate", "transactiondate", "postingdate", "valutadatum", "wertstellung", "valuta"],
    amount: ["betrag", "umsatz", "amount", "betrageur", "betrag€", "umsatzeur", "value", "amounteur", "amount€", "brutto", "gross"],
    debit: ["soll", "lastschrift", "debit", "ausgang", "paidout"],
    credit: ["haben", "gutschrift", "credit", "eingang", "paidin"],
    sign: ["sollhaben", "sollhabenkennzeichen", "sollhabenkz", "sh", "debitcredit", "creditdebit", "drcr", "crdr"],
    text: ["beguenstigterzahlungspflichtiger", "begünstigterzahlungspflichtiger", "namezahlungsbeteiligter", "auftraggeberempfänger",
      "zahlungsempfängerin", "zahlungsempfänger", "empfänger", "auftraggeber", "name", "payee", "counterparty", "partnername",
      "description", "beschreibung", "text", "buchungstext"],
    payer: ["zahlungspflichtiger", "zahlungspflichtigerin", "payer"],
    purpose: ["verwendungszweck", "purpose", "reference", "memo", "details", "referenz"],
    currency: ["währung", "waehrung", "currency", "whg", "wkz", "währungskennzeichen", "waehrungskennzeichen"],
    txid: ["transaktionsid", "transactionid", "transaktionsnummer", "umsatzid", "bankreferenz", "transaktionscode"],
    fee: ["gebühr", "gebuehr", "fee"],
    status: ["status", "info"],
    own: ["auftragskonto", "ibanauftragskonto", "eigeneskonto", "ownaccount"],
  };
  const FIELDS = ["date", "amount", "debit", "credit", "sign", "text", "payer", "purpose", "currency", "txid", "fee", "status", "own"];
  const SIGN_NEG = ["S", "SOLL", "D", "DR", "DEBIT", "-"], SIGN_POS = ["H", "HABEN", "C", "CR", "CREDIT", "+"];
  const CODES = "EUR|USD|GBP|CHF|JPY|CNY|SEK|NOK|DKK|PLN|CZK|HUF|RON|BGN|TRY|AUD|CAD|NZD|HKD|SGD|INR|BRL|ZAR|MXN|KRW|AED|SAR|ILS|THB|RUB";
  const CUR_STRIP = new RegExp("[€$£¥]|" + CODES, "gi");
  const DOLLAR = ["USD", "AUD", "CAD", "NZD", "HKD", "SGD", "MXN"], YEN = ["JPY", "CNY"];
  const MAX_ROWS = 500000;
  const REVERSAL = /STORNO|RÜCKBUCHUNG|RUECKBUCHUNG|RÜCKLASTSCHRIFT|RUECKLASTSCHRIFT|REVERSAL|CHARGEBACK/;

  function decode(bytes) {
    let s;
    if (bytes[0] === 0xef && bytes[1] === 0xbb && bytes[2] === 0xbf) s = new TextDecoder("utf-8").decode(bytes.subarray(3));
    else if (bytes[0] === 0xff && bytes[1] === 0xfe) s = new TextDecoder("utf-16le").decode(bytes.subarray(2));
    else if (bytes[0] === 0xfe && bytes[1] === 0xff) s = new TextDecoder("utf-16be").decode(bytes.subarray(2));
    else {
      try { s = new TextDecoder("utf-8", { fatal: true }).decode(bytes); }
      catch (e) { s = new TextDecoder("windows-1252").decode(bytes); }
    }
    return s.indexOf("\0") >= 0 ? s.split("\0").join("") : s;
  }

  const NEWLINES = /\r\n|\r|\n/g;
  const countLines = (t) => { const m = t.match(NEWLINES); return m ? m.length : 0; };
  /* A quoted cell holding a later line with a date field means a lost closing quote. */
  const DATE_FIELD = /^"?\d{1,4}[.\-/]\d{1,2}[.\-/]\d{1,4}"?$/;
  const swallows = (cell, delim) => {
    if (cell.indexOf("\n") < 0 && cell.indexOf("\r") < 0) return false;
    const parts = cell.split(NEWLINES);
    for (let k = 1; k < parts.length; k++) {
      const f = parts[k].split(delim);
      if (f.length > 1 && f.some((v) => DATE_FIELD.test(v.trim()))) return true;
    }
    return false;
  };
  const NOT_BOOKED = /vorgemerkt|abgelehnt|storniert|ausstehend|pending|declined|cancel|denied|failed/i;
  const BALANCE = /^(anfangssaldo|endsaldo|alter kontostand|neuer kontostand|kontostand|opening balance|closing balance)$/i;
  const NO_ID = /^(notprovided|nonref|n\/a|keine|-+|0+)$/i;

  /* RFC-4180 state machine. Calls onRecord(cells, line, flag) for every record; stops when it returns false.
   * flag: "" | "quote" (text after a closing quote) | "unterminated" | "swallowed". For the last two the record
   * covers only the broken physical line and parsing resumes on the next one. */
  function parseCSV(s, delim, onRecord) {
    const n = s.length;
    let i = 0, line = 1;
    while (i < n) {
      const start = i, cells = [];
      let flag = "", extra = 0;
      for (;;) {
        let cell = "";
        if (s[i] === '"') {
          i++;
          let closed = false;
          for (;;) {
            const q = s.indexOf('"', i);
            if (q < 0) { cell += s.slice(i); i = n; break; }
            cell += s.slice(i, q);
            if (s[q + 1] === '"') { cell += '"'; i = q + 2; continue; }
            i = q + 1;
            closed = true;
            break;
          }
          if (!closed) flag = "unterminated";
          else if (swallows(cell, delim)) flag = "swallowed";
          else if (i < n && s[i] !== delim && s[i] !== "\n" && s[i] !== "\r") flag = countLines(cell) ? "swallowed" : "quote";
          if (flag === "unterminated" || flag === "swallowed") break;
          extra += countLines(cell);
        }
        let j = i;
        while (j < n) {
          const c = s[j];
          if (c === delim || c === "\n" || c === "\r") break;
          j++;
        }
        if (j > i) cell += s.slice(i, j);
        i = j;
        cells.push(cell);
        if (s[i] === delim) {
          i++;
          if (i === n) cells.push(""); else continue;
        }
        break;
      }
      if (flag === "unterminated" || flag === "swallowed") {
        let j = start;
        while (j < n && s[j] !== "\n" && s[j] !== "\r") j++;
        i = j;
        extra = 0;
        cells.length = 0;
        cells.push(...s.slice(start, j).split(delim));
      }
      if (s[i] === "\r") i++;
      if (s[i] === "\n") i++;
      if (onRecord(cells, line, flag) === false) return;
      line += 1 + extra;
    }
  }

  const isBlank = (cells) => cells.every((c) => c.trim() === "");

  function firstRecords(s, delim, count) {
    const out = [];
    let index = 0;
    parseCSV(s, delim, (cells) => {
      index++;
      if (!isBlank(cells)) out.push({ cells, index });
      return out.length < count;
    });
    return out;
  }

  function detectDelimiter(s) {
    let best = null;
    for (const d of [";", "\t", ",", "|"]) {
      const freq = new Map();
      for (const r of firstRecords(s, d, 30)) if (r.cells.length > 1) freq.set(r.cells.length, (freq.get(r.cells.length) || 0) + 1);
      let width = 0, score = 0;
      for (const [w, c] of freq) if (c > score || (c === score && w > width)) { score = c; width = w; }
      const head = firstRecords(s, d, 30).some((r) => usable(mapHeader(r.cells))) ? 1 : 0;
      if (score && (!best || head > best.head || (head === best.head && (score > best.score || (score === best.score && width > best.width))))) best = { d, score, width, head };
    }
    return best ? best.d : ";";
  }

  const normHeader = (h) => h.toLowerCase().trim().replace(/[^a-z0-9äöüß€]/g, "");

  function mapHeader(cells) {
    const names = cells.map(normHeader);
    const used = new Set(), map = {};
    for (const f of FIELDS) {
      for (const syn of SYN[f]) {
        const ix = names.findIndex((n, i) => n === syn && !used.has(i));
        if (ix >= 0) { map[f] = ix; used.add(ix); break; }
      }
    }
    return map;
  }
  const usable = (m) => m.date !== undefined && (m.amount !== undefined || m.debit !== undefined || m.credit !== undefined);

  function cutTime(s) {
    s = s.trim();
    const m = s.search(/[ T]/);
    return m < 0 ? s : s.slice(0, m);
  }
  const RE_DATE = /^(\d{1,4})([.\-/])(\d{1,2})\2(\d{1,4})$/;
  const pad2 = (v) => (v < 10 ? "0" + v : "" + v);

  function mkDate(y, m, d) {
    if (y < 1990 || y > 2100 || m < 1 || m > 12 || d < 1) return null;
    const leap = (y % 4 === 0 && y % 100 !== 0) || y % 400 === 0;
    const dim = [31, leap ? 29 : 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][m - 1];
    return d <= dim ? y + "-" + pad2(m) + "-" + pad2(d) : null;
  }

  function parseDate(raw, order) {
    const s = cutTime(raw);
    if (/^\d{8}$/.test(s)) return mkDate(+s.slice(0, 4), +s.slice(4, 6), +s.slice(6, 8));
    const m = RE_DATE.exec(s);
    if (!m) return null;
    const a = m[1], b = m[3], c = m[4];
    if (a.length === 4) return c.length <= 2 ? mkDate(+a, +b, +c) : null;
    if (a.length > 2 || (c.length !== 2 && c.length !== 4)) return null;
    const y = c.length === 2 ? 2000 + +c : +c;
    return order === "MDY" ? mkDate(y, +a, +b) : mkDate(y, +b, +a);
  }

  function detectDateOrder(values) {
    let sep = null, firstBig = false, secondBig = false;
    for (const v of values) {
      const m = RE_DATE.exec(cutTime(v));
      if (!m || m[1].length === 4) continue;
      if (sep === null) sep = m[2];
      /* only plausible day/month pairs count as evidence, so garbage like 99.99. decides nothing */
      const a = +m[1], b = +m[3];
      if (a > 12 && a <= 31 && b >= 1 && b <= 12) firstBig = true;
      if (b > 12 && b <= 31 && a >= 1 && a <= 12) secondBig = true;
    }
    if (sep === null) return { order: "YMD", ambiguous: false };
    if (firstBig && secondBig) return { order: "DMY", ambiguous: true, conflict: true };
    if (firstBig) return { order: "DMY", ambiguous: false };
    if (secondBig) return { order: "MDY", ambiguous: false };
    return { order: "DMY", ambiguous: sep !== "." };
  }

  /* Strip blanks, currency signs and one sign marker. */
  function splitAmount(raw) {
    let s = raw.replace(/[\s\u00a0\u2007\u2009\u202f']/g, "").replace(CUR_STRIP, "");
    let neg = false, mark = "";
    if (s.length > 1 && s[0] === "(" && s[s.length - 1] === ")") { neg = true; mark = "-"; s = s.slice(1, -1); }
    else if (s[0] === "+" || s[0] === "-" || s[0] === "\u2212") { neg = s[0] !== "+"; mark = neg ? "-" : "+"; s = s.slice(1); }
    else {
      const t = s[s.length - 1];
      if (t === "-" || t === "\u2212" || t === "S" || t === "s") { neg = true; mark = "-"; s = s.slice(0, -1); }
      else if (t === "+" || t === "H" || t === "h") { mark = "+"; s = s.slice(0, -1); }
    }
    return { neg, mark, body: s };
  }

  const AMOUNT_RE = {
    ",": /^(?:(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d{1,2}))?|,(\d{1,2}))$/,
    ".": /^(?:(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d{1,2}))?|\.(\d{1,2}))$/,
  };

  function parseAmount(raw, dec) {
    const p = splitAmount(raw);
    const m = AMOUNT_RE[dec].exec(p.body);
    if (!m) return null;
    const int = m[1] ? m[1].replace(/[.,]/g, "") : "0";
    if (int.length > 13) return null;
    const frac = ((m[2] || m[3] || "") + "00").slice(0, 2);
    const cents = +int * 100 + +frac;
    if (cents > 1e14) return null;
    return p.neg && cents !== 0 ? -cents : cents;
  }

  function detectDecimal(values) {
    let comma = 0, dot = 0, thouDot = false, thouComma = false;
    for (const v of values) {
      const b = splitAmount(v).body;
      if (/,\d{1,2}$/.test(b)) comma++;
      else if (/\.\d{1,2}$/.test(b)) dot++;
      else if (/\.\d{3}/.test(b)) thouDot = true;
      else if (/,\d{3}/.test(b)) thouComma = true;
    }
    if (comma || dot) return dot > comma ? "." : ",";
    if (thouDot) return ",";
    return thouComma ? "." : ",";
  }

  /* currencies named inside an amount cell */
  const CUR_FIND = new RegExp("[€$£¥]|" + CODES, "gi");
  const curName = (t) => (t === "€" || t === "EURO" ? "EUR" : t === "£" ? "GBP" : t);
  const curMatches = (c, base) => c === base || (c === "$" && DOLLAR.includes(base)) || (c === "¥" && YEN.includes(base));
  const curSame = (a, b) => a === b || (a === "$" && DOLLAR.includes(b)) || (a === "¥" && YEN.includes(b));
  const amountCurrencies = (raw) => (raw.match(CUR_FIND) || []).map((t) => curName(t.toUpperCase()));

  /* cents * rate, rounded half up away from zero; rate with 6 decimals */
  function convert(cents, rate) {
    const q = BigInt(Math.abs(cents)) * BigInt(Math.round(rate * 1e6));
    const v = Number((q * 2n + 1000000n) / 2000000n);
    return cents < 0 ? -v : v;
  }
  const toRate = (v) => (v === undefined || v === null || v === "" ? null : Number(v));
  const validRate = (r) => r === null || (Number.isFinite(r) && r >= 0 && r <= 1);

  const clean = (v) => v.replace(/\s+/g, " ").trim();
  const INJ = /^[=+\-@\t\r]/;

  /* cents / (1 + rate), rounded half up in exact integer arithmetic (rate with 6 decimals). */
  function netOf(cents, rate) {
    const d = 1000000 + Math.round(rate * 1e6), q = cents * 1000000;
    if (Number.isSafeInteger(q)) { const n = Math.floor(q / d); return 2 * (q - n * d) >= d ? n + 1 : n; }
    const bd = BigInt(d);
    return Number((2n * BigInt(cents) * 1000000n + bd) / (2n * bd));
  }

  function run(bytes, options) {
    const o = options || {};
    const baseCur = (o.baseCurrency || "EUR").toUpperCase();
    const s = decode(bytes);
    const delimiter = o.delimiter || detectDelimiter(s);

    let headerRow = o.headerRow, mapping = o.mapping || null;
    if (headerRow === undefined || headerRow === null) {
      const hit = firstRecords(s, delimiter, 30).find((r) => usable(mapHeader(r.cells)));
      if (hit) { headerRow = hit.index - 1; if (!mapping) mapping = mapHeader(hit.cells); }
      else if (mapping) headerRow = -1;
      else return { error: "no_header" };
    } else if (!mapping) {
      let index = 0;
      mapping = {};
      parseCSV(s, delimiter, (c) => { if (index++ === headerRow) { mapping = mapHeader(c); return false; } return true; });
    }
    if (!usable(mapping)) return { error: "no_header" };

    const data = [], maxRows = o.maxRows || MAX_ROWS, used = o.used || 0;
    let index = 0, skippedEmpty = 0, preamble = 0, width = 0, fatal = null, count = 0;
    parseCSV(s, delimiter, (cells, line, flag) => {
      index++;
      if ((flag === "unterminated" || flag === "swallowed") && !o.recover) { fatal = { error: "broken_quote", line }; return false; }
      if (isBlank(cells)) { skippedEmpty++; return true; }
      if (index - 1 < headerRow) { preamble++; return true; }
      if (index - 1 === headerRow) { width = cells.length; return true; }
      if (++count + used <= maxRows) data.push({ cells, line, flag });
      return true;
    });
    if (fatal) return fatal;
    if (count + used > maxRows) return { error: "too_many_rows", rows: count, used, max: maxRows, parts: Math.ceil(count / maxRows) };

    /* unnamed S/H column right of the amount (older German cooperative bank exports) */
    if (mapping.sign === undefined && mapping.amount !== undefined && headerRow >= 0 && !o.mapping) {
      const ix = mapping.amount + 1;
      let head = null, n = 0;
      parseCSV(s, delimiter, (c) => { if (n++ === headerRow) { head = c; return false; } return true; });
      if (head && ix < head.length && head[ix].trim() === "") {
        const vals = data.map((r) => (r.cells[ix] || "").trim().toUpperCase()).filter((v) => v !== "");
        if (vals.length && vals.every((v) => v === "S" || v === "H")) mapping.sign = ix;
      }
    }
    const get = (cells, f) => (mapping[f] === undefined || cells[mapping[f]] === undefined ? "" : cells[mapping[f]]);
    const dateVals = data.map((r) => get(r.cells, "date"));
    let dateOrder = o.dateOrder, dateAmbiguous = false, dateConflict = false;
    if (!dateOrder) { const d = detectDateOrder(dateVals); dateOrder = d.order; dateAmbiguous = d.ambiguous; dateConflict = !!d.conflict; }
    const useAmount = mapping.amount !== undefined;
    let decimal = o.decimal;
    if (!decimal) {
      const vals = [];
      for (const r of data) for (const f of useAmount ? ["amount"] : ["debit", "credit"]) { const v = get(r.cells, f); if (v.trim() !== "") vals.push(v); }
      decimal = detectDecimal(vals);
    }

    const rules = (o.rules || []).filter((r) => r.kw).map((r) => ({
      kw: String(r.kw).toUpperCase(), scope: r.scope || "both", cat: r.cat || "",
      rate: toRate(r.rate),
    }));

    const rows = new Array(data.length);
    const seen = new Set(), known = new Set(o.known || []);
    const approved = new Set(o.approved || []), overrides = o.overrides || {};
    const fx = o.fxRates || {}, account = String(o.account || "");
    const open = new Map(); // text|cents -> stack of unpaired row indices
    const fees = []; // [index of the main row, extra fee row]
    /* registered keys without their account prefix, so that a label added or dropped later cannot hide a re-import */
    const restOf = (k) => k.slice(k.indexOf("|") + 1), knownRest = new Map();
    for (const k of known) {
      const rest = restOf(k);
      if (!knownRest.has(rest)) knownRest.set(rest, new Set());
      knownRest.get(rest).add(k.slice(0, k.indexOf("|")));
    }
    const lookup = (own, k) => {
      if (known.has(k)) return "known";
      const owners = knownRest.get(restOf(k));
      if (!owners) return "";
      return own === "" || owners.has("") ? "known" : "other";
    };
    const totals = { read: data.length, ok: 0, review: 0, error: 0, dup: 0, income: 0, expense: 0, checkedIncome: 0, checkedExpense: 0 };

    for (let i = 0; i < data.length; i++) {
      const { cells, line: ln, flag } = data[i];
      const codes = [];
      const fix = overrides[ln] || {};
      const rawDate = fix.date !== undefined ? String(fix.date) : dateVals[i];
      const date = fix.date !== undefined && /^\d{4}-\d{2}-\d{2}$/.test(rawDate) ? parseDate(rawDate, "YMD") : parseDate(rawDate, dateOrder);
      let cents = null, amountCode = "amount_invalid", curs = [];
      if (fix.amount !== undefined) {
        cents = parseAmount(String(fix.amount), decimal);
      } else if (useAmount) {
        const raw = get(cells, "amount");
        curs = amountCurrencies(raw);
        cents = parseAmount(raw, decimal);
        if (mapping.sign !== undefined && cents !== null) {
          const m = get(cells, "sign").trim().toUpperCase(), mark = splitAmount(raw).mark;
          if (SIGN_NEG.includes(m)) { if (mark === "+") { cents = null; amountCode = "sign_conflict"; } else cents = cents === 0 ? 0 : -Math.abs(cents); }
          else if (SIGN_POS.includes(m)) { if (mark === "-") { cents = null; amountCode = "sign_conflict"; } else cents = Math.abs(cents); }
          else cents = null;
        }
      } else {
        const d = get(cells, "debit").trim(), c = get(cells, "credit").trim();
        curs = amountCurrencies(d).concat(amountCurrencies(c));
        const dv = d === "" ? null : parseAmount(d, decimal), cv = c === "" ? null : parseAmount(c, decimal);
        if ((d !== "" && dv === null) || (c !== "" && cv === null)) cents = null;
        else if (cv !== null && cv !== 0 && dv !== null && dv !== 0) amountCode = "sign_conflict";
        else if (cv !== null && (cv !== 0 || dv === null)) { if (cv < 0) amountCode = "sign_conflict"; else cents = cv; }
        else if (dv !== null) cents = dv === 0 ? 0 : -Math.abs(dv);
      }
      /* incoming payments name the payer where the bank has separate columns */
      const payer = cents > 0 ? get(cells, "payer") : "";
      const rt = payer.trim() !== "" ? payer : get(cells, "text"), rp = get(cells, "purpose");
      let text = clean(rt), purpose = clean(rp), inj = 0;
      if (INJ.test(rt)) { inj = 1; text = "· " + text; }
      if (INJ.test(rp)) { inj = 1; purpose = "· " + purpose; }

      let cur = get(cells, "currency").trim().toUpperCase().replace(/€/g, "EUR");
      if (cur) cur = curName(cur);
      let conflict = false, found = cur;
      for (const c of curs) {
        if (!found) found = c;
        else if (curSame(c, found)) continue;
        else if (curSame(found, c)) found = c;
        else conflict = true;
      }
      let origCur = "", origCents = null, fxRate = null;
      if (date === null) codes.push("date_invalid");
      if (cents === null) codes.push(amountCode);
      else if (cents === 0) codes.push("amount_zero");
      if (conflict) codes.push("currency_conflict");
      else if (found && fix.amount === undefined && !curMatches(found, baseCur)) {
        const rate = Object.prototype.hasOwnProperty.call(fx, found) ? Number(fx[found]) : NaN;
        if (cents !== null && Number.isFinite(rate) && rate > 0 && rate <= 100000) {
          origCur = found; origCents = cents; fxRate = rate; cents = convert(cents, rate);
        } else codes.push("currency");
      }
      if (flag === "quote") codes.push("quote");
      if (flag === "unterminated" || flag === "swallowed") codes.push("broken_quote");
      if (width && !flag.startsWith("u") && flag !== "swallowed") {
        const short = cells.length < width && Object.values(mapping).some((ix) => ix >= cells.length);
        if (short || cells.slice(width).some((c) => c.trim() !== "")) codes.push("columns");
      }

      if (NOT_BOOKED.test(get(cells, "status"))) codes.push("not_booked");
      if (cells.some((c) => BALANCE.test(c.trim()))) codes.push("balance_line");

      let dup = 0, pairLine = null, cat = "", rate = null, net = null, key = "", own = "", seenElsewhere = false;
      const valid = date !== null && cents !== null;
      const upText = text.toUpperCase();
      const hay = upText + " " + purpose.toUpperCase();
      let ratedRule = null;
      if (valid && cents !== 0) {
        const scope = cents > 0 ? "in" : "out";
        ratedRule = rules.find((r) => (r.scope === scope || r.scope === "both") && hay.indexOf(r.kw) >= 0) || null;
        if (ratedRule && !validRate(ratedRule.rate)) codes.push("rate_invalid");
      }
      const errors = codes.length;
      let knownDup = 0, approvedDup = false;
      if (valid) {
        const id = get(cells, "txid").trim(), txid = NO_ID.test(id) ? "" : id;
        own = (account || get(cells, "own").trim()).replace(/\|/g, "/");
        key = own + "|" + (txid ? "id|" + txid + "|" + date + "|" + cents : date + "|" + cents + "|" + hay);
        const hit = lookup(own, key);
        if (hit === "known") knownDup = 1;
        seenElsewhere = hit === "other";
        if (knownDup || seen.has(key)) dup = 1;
        seen.add(key);
        if (dup && approved.has(ln)) { dup = 0; knownDup = 0; approvedDup = true; }
      }
      const reversal = REVERSAL.test(hay);
      if (!errors) {
        if (reversal) {
          const st = open.get(upText + "|" + -cents);
          if (st && st.length) { const other = rows[st.pop()]; other.pairLine = ln; pairLine = other.line; }
        } else {
          const k = upText + "|" + cents;
          const st = open.get(k);
          if (st) st.push(i); else open.set(k, [i]);
        }
      }
      if (!errors && ratedRule) {
        cat = ratedRule.cat; rate = ratedRule.rate;
        if (rate !== null) net = netOf(Math.abs(cents), rate);
      }
      if (dup) codes.push(knownDup ? "dup_known" : "dup");
      if (approvedDup) codes.push("dup_approved");
      if (seenElsewhere && !dup && !approvedDup) codes.push("dup_other_account");
      const feeRaw = get(cells, "fee").trim(), fee = feeRaw === "" ? null : parseAmount(feeRaw, decimal);
      /* the fee is in the currency of the file even if the amount was corrected by hand in the base currency */
      const feeCur = found && !conflict && !curMatches(found, baseCur) ? found : "";
      const feeRate = feeCur && Object.prototype.hasOwnProperty.call(fx, feeCur) ? Number(fx[feeCur]) : NaN;
      const splitFee = !!o.feeRows && !errors && !!fee && (!feeCur || (Number.isFinite(feeRate) && feeRate > 0 && feeRate <= 100000));
      if (feeRaw !== "" && fee !== 0) codes.push(splitFee ? "fee_split" : "fee");
      if (reversal) codes.push("reversal");
      if (origCur) codes.push("converted");
      if (fix.date !== undefined || fix.amount !== undefined) codes.push("corrected");
      if (!errors && !cat) codes.push("no_rule");
      if (inj) codes.push("formula_char");
      if (dateAmbiguous) codes.push("date_ambiguous");
      const status = errors ? "error" : codes.length ? "review" : "ok";
      totals[status]++;
      totals.dup += dup;
      if (!errors) {
        if (cents > 0) { totals.income += cents; if (!dup) totals.checkedIncome += cents; }
        else { totals.expense -= cents; if (!dup) totals.checkedExpense -= cents; }
      }
      const row = { line: ln, date, cents, text, purpose, cat, rate, net, status, dup, inj, codes, pairLine, key, origCur, origCents, fxRate, account: account || clean(get(cells, "own")) };
      if (fee) row.fee = fee;
      if (date === null) row.rawDate = rawDate;
      if (cents === null) row.rawAmount = fix.amount !== undefined ? String(fix.amount) : useAmount ? get(cells, "amount") + (mapping.sign === undefined ? "" : " | " + get(cells, "sign")) : get(cells, "debit") + " | " + get(cells, "credit");
      rows[i] = row;
      if (splitFee) {
        /* only correct if the amount column is the gross amount; many providers list fees as positive costs (feeSign "cost") */
        const signed = o.feeSign === "cost" ? -Math.abs(fee) : fee;
        const fc = feeCur ? convert(signed, feeRate) : signed, fcat = String(o.feeCategory || ""), fkey = key + "|fee";
        /* the fee row has its own duplicate state: it may be new although its booking was imported before */
        let fknown = lookup(own, fkey) === "known" ? 1 : 0, fdup = fknown || seen.has(fkey) ? 1 : 0, fapproved = false;
        seen.add(fkey);
        if (fdup && approved.has(ln)) { fdup = 0; fknown = 0; fapproved = true; }
        const fcodes = (fdup ? [fknown ? "dup_known" : "dup"] : []).concat(fapproved ? ["dup_approved"] : [], ["fee_row"],
          fcat ? [] : ["no_rule"], fc > 0 ? ["fee_positive"] : []);
        const extra = { line: ln, date, cents: fc, text: (o.feeLabel || "Fee") + ": " + text, purpose, cat: fcat, rate: null, net: null,
          status: fcodes.length > 1 ? "review" : "ok", dup: fdup, inj, codes: fcodes, pairLine: null, key: fkey,
          origCur: feeCur, origCents: feeCur ? signed : null, fxRate: feeCur ? feeRate : null, account: row.account };
        fees.push([i, extra]);
        totals[extra.status]++;
        totals.dup += fdup;
        if (fc > 0) { totals.income += fc; if (!fdup) totals.checkedIncome += fc; }
        else { totals.expense -= fc; if (!fdup) totals.checkedExpense -= fc; }
      }
      data[i] = null;
      if (o.onProgress && (i & 4095) === 4095) o.onProgress(i + 1, data.length);
    }
    let outRows = rows;
    if (fees.length) {
      if (rows.length + fees.length + used > maxRows) return { error: "too_many_rows", rows: rows.length + fees.length, used, max: maxRows, parts: Math.ceil((rows.length + fees.length + used) / maxRows) };
      outRows = [];
      for (let i = 0, k = 0; i < rows.length; i++) {
        outRows.push(rows[i]);
        while (k < fees.length && fees[k][0] === i) outRows.push(fees[k++][1]);
      }
    }
    return { delimiter, dateOrder, decimal, dateAmbiguous, dateConflict, capacityWarning: count + used >= maxRows * 0.8, headerRow, preamble, skippedEmpty, rows: outRows, totals, mapping };
  }

  const E = { MAX_ROWS, validRate, run, decode, parseCSV, detectDelimiter, parseDate, parseAmount, mapHeader };
  if (typeof module !== "undefined" && module.exports) module.exports = E;
  else root.OptivanceEngine = E;
})(typeof self !== "undefined" ? self : this);
