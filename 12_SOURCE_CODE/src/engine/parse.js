/* Optivance import engine V6, part 1: decoding, CSV records, dates, amounts, currencies.
 * No dependencies, no network, no eval. Behaviour: 20_ARCHITECTURE_DOCUMENTATION/IMPORT_ENGINE_SPEC.md */
(function (root) {
  "use strict";

  const CODES = ("EUR USD GBP CHF CAD AUD NZD SEK NOK DKK ISK PLN CZK HUF RON BGN TRY RSD UAH RUB ILS AED SAR EGP ZAR JPY CNY HKD SGD KRW INR " +
    "THB IDR MYR PHP TWD VND BRL MXN ARS CLP COP").split(" ");
  const ISO = new Set(CODES);
  const SYMBOL = new Map(Object.entries({ "€": "EUR", "£": "GBP", "US$": "USD", "CA$": "CAD", "C$": "CAD", "AU$": "AUD", "A$": "AUD", "NZ$": "NZD", "HK$": "HKD",
    "S$": "SGD", "R$": "BRL", "₺": "TRY", "₹": "INR", "₽": "RUB", "₩": "KRW", "₪": "ILS", "ZŁ": "PLN", "KČ": "CZK", "FT": "HUF", "FR.": "CHF", "SFR.": "CHF", EURO: "EUR" }));
  const AMBIGUOUS = new Map([["$", ["USD", "CAD", "AUD", "NZD", "HKD", "SGD", "MXN"]], ["¥", ["JPY", "CNY"]], ["KR", ["SEK", "NOK", "DKK", "ISK"]]]);
  /* longest alternatives first; a letter token must not be followed by another letter unless a new token starts after white space */
  const TOKEN = /\s*(US\$|CA\$|C\$|AU\$|A\$|NZ\$|HK\$|S\$|R\$|[€£₺₹₽₩₪$¥+\-\u2212()]|SFR\.|FR\.|(?:EURO|ZŁ|KČ|FT|KR|[A-Z]{3}|[SH])(?!\p{L}))/uy;
  const NUM_START = /\d|[.,](?=\d)/;


  /* Currency named by a text such as "USD", "Euro" or "$": {cur} | {amb} | null when unknown */
  function currencyOf(text, symbolMap) {
    const u = text.trim().toUpperCase();
    if (ISO.has(u)) return { cur: u };
    if (SYMBOL.has(u)) return { cur: SYMBOL.get(u) };
    if (AMBIGUOUS.has(u)) {
      const chosen = symbolMap && symbolMap[u === "KR" ? "kr" : u];
      return chosen && ISO.has(chosen) ? { cur: chosen } : { amb: u };
    }
    return null;
  }

  /* Bytes of UTF-8 inside a file that is not UTF-8 as a whole, or bytes that Windows-1252 does not know: names may be wrong */
  function looksMixed(bytes) {
    const more = (i) => (bytes[i] & 0xc0) === 0x80;
    for (let i = bytes.indexOf(0xc3); i >= 0; i = bytes.indexOf(0xc3, i + 1)) if (more(i + 1)) return true;
    for (let i = bytes.indexOf(0xe2); i >= 0; i = bytes.indexOf(0xe2, i + 1)) if (more(i + 1) && more(i + 2)) return true;
    return [0x81, 0x8d, 0x8f, 0x90, 0x9d].some((b) => bytes.includes(b));
  }

  /* -> {text, encoding, unsure} or {error}. Damaged bytes are never dropped or replaced in silence.
   * part: only the beginning of a file is given, a character cut at the end is no fault */
  function decode(bytes, part) {
    const strict = (label, b) => { try { return new TextDecoder(label, { fatal: true, ignoreBOM: true }).decode(b, { stream: !!part }); } catch { return null; } };
    let encoding = "utf-8", text, unsure = false;
    if (bytes[0] === 0xef && bytes[1] === 0xbb && bytes[2] === 0xbf) text = strict(encoding, bytes.subarray(3));
    else if (bytes[0] === 0xff && bytes[1] === 0xfe) text = strict(encoding = "utf-16le", bytes.subarray(2));
    else if (bytes[0] === 0xfe && bytes[1] === 0xff) text = strict(encoding = "utf-16be", bytes.subarray(2));
    else if (bytes.includes(0)) {
      /* UTF-16 without a mark has its zero bytes on one side only and in many characters; every other zero byte is damage */
      let even = 0, odd = 0;
      for (let i = bytes.indexOf(0); i >= 0; i = bytes.indexOf(0, i + 1)) if (i % 2) odd++; else even++;
      if ((even && odd) || (even + odd) * 20 < bytes.length * 3) return { error: "encoding_invalid" };
      text = strict(encoding = even ? "utf-16be" : "utf-16le", bytes);
    } else {
      text = strict(encoding, bytes);
      if (text === null) { encoding = "windows-1252"; text = new TextDecoder(encoding).decode(bytes); unsure = looksMixed(bytes); }
    }
    if (text === null || text.indexOf("\0") >= 0) return { error: "encoding_invalid" };
    /* lone CR line ends (old exports): one normal form keeps the reader linear */
    if (/\r(?!\n)/.test(text)) text = text.replace(/\r\n?/g, "\n");
    return { text, encoding, unsure };
  }

  /* ---------------------------------------------------------------- CSV */
  const MAX_SPAN = 50;
  const DATE_FORM = /^(?:\d{1,4}([.\-/])\d{1,2}\1\d{1,4}|\d{8}(?!\d))/;

  function looksLikeRecord(raw, delim) {
    const t = raw.trim().replace(/^"+/, "");
    const m = DATE_FORM.exec(t);
    if (!m) return false;
    const c = t[m[0].length];
    return c === delim || c === '"' || c === "T" || (c !== undefined && c.trim() === "");
  }

  /* Calls onRecord(cells, line, span, fault, raw) for every record; stops when it returns false. Returns the number of physical lines read. */
  function parseCSV(s, delim, onRecord) {
    const n = s.length;
    let end = 0, next = 0;
    const setLine = (i) => {
      let e = s.indexOf("\n", i);
      if (e < 0) { end = next = n; if (end > i && s.charCodeAt(end - 1) === 13) end--; } else { next = e + 1; if (e > i && s.charCodeAt(e - 1) === 13) e--; end = e; }
    };
    let nextQuote = s.indexOf('"');
    if (nextQuote < 0) nextQuote = n;
    let i = 0, line = 0, sep = -1;                    // sep: next delimiter at or after the reading position
    while (i < n) {
      line++;
      setLine(i);
      const raw = s.slice(i, end);
      if (nextQuote >= end) {                        // fast path: no quote in this line
        i = next;
        if (onRecord(raw.split(delim), line, 1, "", raw) === false) return line;
        continue;
      }
      const firstNext = next, cells = [], conts = [];
      let p = i, span = 1, fault = "";
      for (;;) {
        if (p < end && s[p] === '"') {
          let cell = "";
          p++;
          for (;;) {
            const q = s.indexOf('"', p);
            while (!fault && (q < 0 || q >= end)) {   // extend the record line by line until the quote is inside it
              if (next >= n || span >= MAX_SPAN) { fault = "quote"; break; }
              const from = next;
              setLine(from);
              conts.push(s.slice(from, end));
              span++;
            }
            if (fault) break;
            cell += s.slice(p, q);
            if (q + 1 < end && s[q + 1] === '"') { cell += '"'; p = q + 2; continue; }
            p = q + 1;
            break;
          }
          if (!fault && p < end && s[p] !== delim) fault = "quote";
          if (fault) break;
          cells.push(cell);
        } else {
          if (sep < p) { sep = s.indexOf(delim, p); if (sep < 0) sep = n; }
          const d = sep > end ? end : sep;
          cells.push(s.slice(p, d));
          p = d;
        }
        if (p >= end) break;
        p++;                                          // skip the delimiter
        if (p === end) { cells.push(""); break; }
      }
      if (!fault && span > 1 && conts.some((c) => looksLikeRecord(c, delim))) fault = "multiline";
      const start = line;
      if (fault) { i = firstNext; sep = -1; } else { i = next; line += span - 1; }
      if (nextQuote < i) { nextQuote = s.indexOf('"', i); if (nextQuote < 0) nextQuote = n; }
      if (onRecord(fault ? raw.split(delim) : cells, start, fault ? 1 : span, fault, raw) === false) return line;
    }
    return line;
  }

  function isBlank(cells) {
    for (let i = 0; i < cells.length; i++) if (cells[i].trim() !== "") return false;
    return true;
  }

  function firstRecords(s, delim, count) {
    const out = [];
    let index = -1;
    parseCSV(s, delim, (cells, line, span, fault) => {
      index++;
      if (!isBlank(cells)) out.push({ cells, line, index, fault });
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

  /* ---------------------------------------------------------------- dates */
  const RE_DATE = /^(\d{1,4})([.\-/])(\d{1,2})\2(\d{1,4})$/;
  const RE_YMD8 = /^\d{8}$/;
  const pad2 = (v) => (v < 10 ? "0" + v : "" + v);

  /* Date without its time; "" when something else follows, such as the end of a period */
  function cutTime(s) {
    s = s.trim();
    const m = s.search(/[ T]/);
    if (m < 0) return s;
    const time = s.slice(m + 1);
    return /^\s*\d{1,2}[:.]\d{2}/.test(time) || (m === 8 && /^\d{4}(\d{2})?(?!\d)/.test(time) && RE_YMD8.test(s.slice(0, 8))) ? s.slice(0, m) : "";
  }

  function mkDate(y, m, d) {
    if (!(y >= 1990 && y <= 2100 && m >= 1 && m <= 12 && d >= 1)) return null;
    const leap = (y % 4 === 0 && y % 100 !== 0) || y % 400 === 0;
    const dim = m === 2 ? (leap ? 29 : 28) : m === 4 || m === 6 || m === 9 || m === 11 ? 30 : 31;
    return d <= dim ? y + "-" + pad2(m) + "-" + pad2(d) : null;
  }

  /* Date of an XML file: 2026-12-31, also with time or time zone */
  function parseIso(raw) {
    const m = /^(\d{4})-(\d{2})-(\d{2})(?:T\d{2}:\d{2}.*|Z|[+-]\d{2}:\d{2})?$/.exec(raw.trim());
    return m ? mkDate(+m[1], +m[2], +m[3]) : null;
  }

  const real = (y, m, d) => mkDate(2000 + (y % 100), m, d) !== null;

  function parseDate(raw, order) {
    const s = cutTime(raw);
    if (RE_YMD8.test(s)) return mkDate(+s.slice(0, 4), +s.slice(4, 6), +s.slice(6, 8));
    const m = RE_DATE.exec(s);
    if (!m) return null;
    const a = m[1], b = m[3], c = m[4];
    if (a.length === 4) return c.length <= 2 ? mkDate(+a, +b, +c) : null;
    if (a.length > 2 || (c.length !== 2 && c.length !== 4)) return null;
    if (order === "YMD") return a.length === 2 && c.length === 2 ? mkDate(2000 + +a, +b, +c) : null;
    const y = c.length === 2 ? 2000 + +c : +c;
    return order === "MDY" ? mkDate(y, +a, +b) : mkDate(y, +b, +a);
  }

  /* Finds the order of day, month and year of a column. Dates with points and dates with - or / are judged apart, because "31.12.2025" says
   * nothing about "02/03/2026". Whatever the values do not prove is a question to the user (ambiguous, choices). */
  function dateOrderDetector() {
    const dot = { n: 0, dmy: false, mdy: false }, bar = { n: 0, dmy: false, mdy: false };
    let first = [99, -1], last = [99, -1], yearFirst = true;               // smallest and largest first and last part of dates such as 26-12-31
    return {
      add(v) {
        const m = RE_DATE.exec(cutTime(v));
        if (!m || m[1].length > 2 || (m[4].length !== 2 && m[4].length !== 4)) return;
        const a = +m[1], b = +m[3], c = +m[4], short = m[1].length === 2 && m[4].length === 2;
        const dmy = real(c, b, a), mdy = real(c, a, b), ymd = short && a >= 15 && a <= 40 && real(a, b, c);
        if (!dmy && !mdy && !ymd) return;                                    // no date in any order: proves nothing
        const k = m[2] === "." ? dot : bar;
        k.n++;
        if (dmy && !mdy) k.dmy = true;
        if (mdy && !dmy) k.mdy = true;
        if (k === dot) return;
        if (!ymd) yearFirst = false;
        else { first = [Math.min(first[0], a), Math.max(first[1], a)]; last = [Math.min(last[0], c), Math.max(last[1], c)]; }
      },
      result() {
        const ask = (order, choices, mixed) => ({ order, ambiguous: true, mixed, choices }), sure = (order) => ({ order, ambiguous: false, mixed: false, choices: [] });
        if (!dot.n && !bar.n) return sure("YMD");
        if (bar.n && yearFirst) {
          /* a statement covers few years but many days: the part that hardly changes is the year */
          const same = (x) => x[1] - x[0] <= 2;
          if (same(first) && !same(last) && first[1] >= last[0]) return dot.n ? ask("DMY", ["DMY", "YMD"], true) : sure("YMD");
          if (same(first) || !same(last) || last[1] < first[0] || (last[0] >= 28 && last[0] > first[1])) return ask("DMY", ["DMY", "YMD"], dot.n > 0);          // "26-12-15": the 15th or 2015?
        }
        const dmy = dot.dmy || bar.dmy, mdy = dot.mdy || bar.mdy;
        if ((dmy && mdy) || (mdy && dot.n && !dot.mdy)) return ask("DMY", ["DMY", "MDY"], true);
        if (bar.n && !bar.dmy && !bar.mdy) return ask(mdy ? "MDY" : "DMY", ["DMY", "MDY"], false);
        return sure(mdy ? "MDY" : "DMY");
      },
    };
  }

  /* ---------------------------------------------------------------- amounts */
  const AMOUNT_RE = {
    ",": /^(?:(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d{1,2}))?|,(\d{1,2}))$/,
    ".": /^(?:(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d{1,2}))?|\.(\d{1,2}))$/,
  };
  const NUM_ONLY = /^[\d.,]+$/;
  const PLAIN = /^-?[\d.,]+$/;

  /* Split an amount cell into number text, sign facts and currency.
   * sign: 0 none, 1 explicit plus, -1 explicit minus or parentheses; mark: 0 none, 1 H, -1 S; bad: not an amount; conflict: two currencies */
  function splitAmount(raw, symbolMap) {
    const s = raw.trim();
    const r = { body: s, sign: 0, mark: 0, cur: "", amb: "", bad: false, conflict: false };
    if (PLAIN.test(s)) {
      if (s.charCodeAt(0) === 45) { r.body = s.slice(1); r.sign = -1; }
      return r;
    }
    const u = s.replace(/(?<=\d)['\s]+(?=\d{3}(?!\d))/g, "");   // blanks and apostrophes only as thousands separators
    const lead = /^[\s+\-\u2212(]*S?FR\./i.exec(u);   // the point of "Fr." is no decimal point
    const from = lead ? lead[0].length : 0;
    const rel = u.slice(from).search(NUM_START);
    if (rel < 0) { r.bad = true; r.body = ""; return r; }
    const a = from + rel;
    let z = u.length;
    while (z > a && !(u.charCodeAt(z - 1) >= 48 && u.charCodeAt(z - 1) <= 57)) z--;
    r.body = u.slice(a, z);
    if (!NUM_ONLY.test(r.body)) { r.bad = true; r.body = ""; return r; }
    let signs = 0, currencies = 0, open = false, close = false;
    const take = (part, suffix) => {
      const up = part.toUpperCase();
      let pos = 0;
      while (pos < up.length) {
        TOKEN.lastIndex = pos;
        const m = TOKEN.exec(up);
        if (!m) return up.slice(pos).trim() === "";
        pos = TOKEN.lastIndex;
        const t = m[1];
        if (t === "+") { signs++; r.sign = 1; } else if (t === "-" || t === "\u2212") { signs++; r.sign = -1; } else if (t === "(") { if (suffix || open) return false; open = true; } else if (t === ")") { if (!suffix || close) return false; close = true; } else if (t === "S" || t === "H") { if (!suffix || r.mark) return false; r.mark = t === "S" ? -1 : 1; } else {
          const c = currencyOf(t, symbolMap);
          if (!c || ++currencies > 2) return false;
          if (c.cur) { if (r.cur && r.cur !== c.cur) r.conflict = true; r.cur = r.cur || c.cur; } else { if (r.amb && r.amb !== c.amb) r.conflict = true; r.amb = c.amb; }
        }
      }
      return true;
    };
    if (!take(u.slice(0, a), false) || !take(u.slice(z), true) || open !== close) { r.bad = true; return r; }
    if (open) { signs++; r.sign = -1; }
    if (signs > 1) r.bad = true;
    if (r.cur && r.amb) {                             // "5 $ USD": the code decides when it is a candidate
      if (AMBIGUOUS.get(r.amb).includes(r.cur)) r.amb = "";
    }
    return r;
  }

  /* Largest single amount: 1e12 units. Two decimals then need 15 digits, which is what an Excel cell can hold exactly. */
  const MAX_CENTS = 1e14;

  /* unsigned number text -> integer minor units, null when it is no valid number */
  function toMinor(body, dec) {
    const m = AMOUNT_RE[dec].exec(body);
    if (!m) return null;
    const int = m[1] ? (m[1].length > 3 ? m[1].replace(/[.,]/g, "") : m[1]) : "0";
    const f = m[2] || m[3] || "";
    const v = +int * 100 + (f.length === 1 ? +f * 10 : +f);
    return v > MAX_CENTS ? null : v;
  }

  function decimalDetector() {
    let comma = 0, dot = 0, thouDot = false, thouComma = false;
    return {
      add(b) {
        const n = b.length, c1 = b.charCodeAt(n - 2), c2 = b.charCodeAt(n - 3);
        if (c1 === 44) comma++;
        else if (c1 === 46) dot++;
        else if (c2 === 44) comma++;
        else if (c2 === 46) dot++;
        else if (/\.\d{3}/.test(b)) thouDot = true;
        else if (/,\d{3}/.test(b)) thouComma = true;
      },
      result() {
        if (comma || dot) return { decimal: dot > comma ? "." : ",", mixed: comma > 0 && dot > 0 };
        return { decimal: thouDot ? "," : thouComma ? "." : ",", mixed: false };
      },
    };
  }

  /* minor units * rate (decimal string), rounded half away from zero, exact; null when the rate is unusable or the result too large */
  function convert(cents, rate) {
    const m = /^(\d{1,9})(?:\.(\d{1,8}))?$/.exec(String(rate));
    if (!m) return null;
    const num = BigInt(m[1] + (m[2] || "").padEnd(8, "0"));
    if (num === 0n) return null;
    const d = 100000000n, abs = BigInt(Math.abs(cents)) * num;
    const v = Number((2n * abs + d) / (2n * d));
    return v > MAX_CENTS ? null : cents < 0 ? -v : v;
  }

  /* cents / (1 + rate) rounded half up, exact (rate with 6 decimals), cents >= 0 */
  function netOf(cents, rate) {
    const d = 1000000 + Math.round(rate * 1e6), q = cents * 1000000;
    if (Number.isSafeInteger(q)) { const n = Math.floor(q / d); return 2 * (q - n * d) >= d ? n + 1 : n; }
    const bd = BigInt(d);
    return Number((2n * BigInt(cents) * 1000000n + bd) / (2n * bd));
  }

  const P = { MAX_CENTS, CODES, AMBIGUOUS, currencyOf, decode, parseCSV, isBlank, firstRecords, detectDelimiter, parseDate, parseIso, mkDate, dateOrderDetector,
    splitAmount, toMinor, decimalDetector, convert, netOf };
  if (typeof module !== "undefined" && module.exports) module.exports = P;
  else root.OptiParse = P;
})(typeof self !== "undefined" ? self : this);
