/* Optivance Import Engine V5 – linear-time bank CSV processing. No dependencies, no network, no eval.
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
    currency: ["währung", "waehrung", "currency"],
  };
  const FIELDS = ["date", "amount", "debit", "credit", "sign", "text", "payer", "purpose", "currency"];
  const SIGN_NEG = ["S", "SOLL", "D", "DR", "DEBIT", "-"], SIGN_POS = ["H", "HABEN", "C", "CR", "CREDIT", "+"];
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

  /* RFC-4180 state machine. Calls onRecord(cells) for every physical record; stops when it returns false. */
  function parseCSV(s, delim, onRecord) {
    const n = s.length;
    let i = 0;
    while (i < n) {
      const cells = [];
      for (;;) {
        let cell = "";
        if (s[i] === '"') {
          i++;
          for (;;) {
            const q = s.indexOf('"', i);
            if (q < 0) { cell += s.slice(i); i = n; break; }
            cell += s.slice(i, q);
            if (s[q + 1] === '"') { cell += '"'; i = q + 2; continue; }
            i = q + 1;
            break;
          }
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
      if (s[i] === "\r") i++;
      if (s[i] === "\n") i++;
      if (onRecord(cells) === false) return;
    }
  }

  const isBlank = (cells) => cells.every((c) => c.trim() === "");

  function firstRecords(s, delim, count) {
    const out = [];
    let line = 0;
    parseCSV(s, delim, (cells) => {
      line++;
      if (!isBlank(cells)) out.push({ cells, line });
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
      if (score && (!best || score > best.score || (score === best.score && width > best.width))) best = { d, score, width };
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
      if (+m[1] > 12) firstBig = true;
      if (+m[3] > 12) secondBig = true;
    }
    if (sep === null) return { order: "YMD", ambiguous: false };
    if (firstBig) return { order: "DMY", ambiguous: false };
    if (secondBig) return { order: "MDY", ambiguous: false };
    return { order: "DMY", ambiguous: sep !== "." };
  }

  /* Strip blanks, currency signs and one sign marker. */
  function splitAmount(raw) {
    let s = raw.replace(/[\s\u00a0\u2007\u2009\u202f']/g, "").replace(/[€$£]|EUR|USD|GBP|CHF/gi, "");
    let neg = false;
    if (s.length > 1 && s[0] === "(" && s[s.length - 1] === ")") { neg = true; s = s.slice(1, -1); }
    else if (s[0] === "+" || s[0] === "-" || s[0] === "\u2212") { neg = s[0] !== "+"; s = s.slice(1); }
    else {
      const t = s[s.length - 1];
      if (t === "-" || t === "\u2212" || t === "S" || t === "s") { neg = true; s = s.slice(0, -1); }
      else if (t === "+" || t === "H" || t === "h") s = s.slice(0, -1);
    }
    return { neg, body: s };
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
      if (hit) { headerRow = hit.line - 1; if (!mapping) mapping = mapHeader(hit.cells); }
      else if (mapping) headerRow = -1;
      else return { error: "no_header" };
    } else if (!mapping) {
      let line = 0;
      mapping = {};
      parseCSV(s, delimiter, (c) => { if (line++ === headerRow) { mapping = mapHeader(c); return false; } return true; });
    }
    if (!usable(mapping)) return { error: "no_header" };

    const data = [];
    let line = 0, skippedEmpty = 0, preamble = 0;
    parseCSV(s, delimiter, (cells) => {
      line++;
      if (isBlank(cells)) { skippedEmpty++; return true; }
      if (line - 1 < headerRow) { preamble++; return true; }
      if (line - 1 === headerRow) return true;
      data.push({ cells, line });
      return true;
    });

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
    let dateOrder = o.dateOrder, dateAmbiguous = false;
    if (!dateOrder) { const d = detectDateOrder(dateVals); dateOrder = d.order; dateAmbiguous = d.ambiguous; }
    const useAmount = mapping.amount !== undefined;
    let decimal = o.decimal;
    if (!decimal) {
      const vals = [];
      for (const r of data) for (const f of useAmount ? ["amount"] : ["debit", "credit"]) { const v = get(r.cells, f); if (v.trim() !== "") vals.push(v); }
      decimal = detectDecimal(vals);
    }

    const rules = (o.rules || []).filter((r) => r.kw).map((r) => ({
      kw: String(r.kw).toUpperCase(), scope: r.scope || "both", cat: r.cat || "",
      rate: r.rate === undefined || r.rate === null || r.rate === "" ? null : +r.rate,
    }));

    const rows = new Array(data.length);
    const seen = new Set();
    const open = new Map(); // text|cents -> stack of unpaired row indices
    const totals = { read: data.length, ok: 0, review: 0, error: 0, dup: 0, income: 0, expense: 0 };

    for (let i = 0; i < data.length; i++) {
      const { cells, line: ln } = data[i];
      const codes = [];
      const rawDate = dateVals[i];
      const date = parseDate(rawDate, dateOrder);
      let cents = null;
      if (useAmount) {
        cents = parseAmount(get(cells, "amount"), decimal);
        if (mapping.sign !== undefined && cents !== null) {
          const m = get(cells, "sign").trim().toUpperCase();
          if (SIGN_NEG.includes(m)) cents = cents === 0 ? 0 : -Math.abs(cents);
          else if (SIGN_POS.includes(m)) cents = Math.abs(cents);
          else cents = null;
        }
      } else {
        const d = get(cells, "debit").trim(), c = get(cells, "credit").trim();
        if ((d === "") !== (c === "")) {
          const v = parseAmount(d || c, decimal);
          if (v !== null) cents = d ? (v === 0 ? 0 : -Math.abs(v)) : Math.abs(v);
        }
      }
      /* incoming payments name the payer where the bank has separate columns */
      const payer = cents > 0 ? get(cells, "payer") : "";
      const rt = payer.trim() !== "" ? payer : get(cells, "text"), rp = get(cells, "purpose");
      let text = clean(rt), purpose = clean(rp), inj = 0;
      if (INJ.test(rt)) { inj = 1; text = "· " + text; }
      if (INJ.test(rp)) { inj = 1; purpose = "· " + purpose; }

      if (date === null) codes.push("date_invalid");
      if (cents === null) codes.push("amount_invalid");
      else if (cents === 0) codes.push("amount_zero");
      const cur = get(cells, "currency").trim().toUpperCase().replace(/€/g, "EUR");
      if (cur && cur !== baseCur) codes.push("currency");
      const errors = codes.length;

      let dup = 0, pairLine = null, cat = "", rate = null, net = null;
      const valid = date !== null && cents !== null;
      const upText = text.toUpperCase();
      const hay = upText + " " + purpose.toUpperCase();
      if (valid) {
        const key = date + "|" + cents + "|" + hay;
        if (seen.has(key)) dup = 1; else seen.add(key);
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
      if (!errors) {
        const scope = cents > 0 ? "in" : "out";
        for (let k = 0; k < rules.length; k++) {
          const r = rules[k];
          if ((r.scope === scope || r.scope === "both") && hay.indexOf(r.kw) >= 0) {
            cat = r.cat; rate = r.rate;
            if (rate !== null) net = netOf(Math.abs(cents), rate);
            break;
          }
        }
      }
      if (dup) codes.push("dup");
      if (reversal) codes.push("reversal");
      if (!errors && !cat) codes.push("no_rule");
      if (inj) codes.push("formula_char");
      if (dateAmbiguous) codes.push("date_ambiguous");
      const status = errors ? "error" : codes.length ? "review" : "ok";
      totals[status]++;
      totals.dup += dup;
      if (!errors) { if (cents > 0) totals.income += cents; else totals.expense -= cents; }
      const row = { line: ln, date, cents, text, purpose, cat, rate, net, status, dup, inj, codes, pairLine };
      if (date === null) row.rawDate = rawDate;
      if (cents === null) row.rawAmount = useAmount ? get(cells, "amount") + (mapping.sign === undefined ? "" : " | " + get(cells, "sign")) : get(cells, "debit") + " | " + get(cells, "credit");
      rows[i] = row;
      data[i] = null;
    }
    return { delimiter, dateOrder, decimal, dateAmbiguous, headerRow, preamble, skippedEmpty, rows, totals, mapping };
  }

  const E = { run, decode, parseCSV, detectDelimiter, parseDate, parseAmount, mapHeader };
  if (typeof module !== "undefined" && module.exports) module.exports = E;
  else root.OptivanceEngine = E;
})(typeof self !== "undefined" ? self : this);
