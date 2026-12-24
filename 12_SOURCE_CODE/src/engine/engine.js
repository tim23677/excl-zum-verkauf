/* Optivance import engine V6, part 3: columns, signs, currencies, duplicates, rules, totals.
 * Linear in the number of rows. Behaviour: 20_ARCHITECTURE_DOCUMENTATION/IMPORT_ENGINE_SPEC.md */
(function (root) {
  "use strict";
  const node = typeof module !== "undefined" && module.exports;
  const P = node ? require("./parse.js") : root.OptiParse;
  const F = node ? require("./formats.js") : root.OptiFormats;

  const SYN = {
    date: "buchungstag buchungsdatum datum date bookingdate transactiondate postingdate valutadatum wertstellung valuta",
    valueDate: "valutadatum wertstellung wertstellungsdatum valuta valuedate",
    amount: "betrag umsatz amount value brutto gross",
    debit: "soll lastschrift debit ausgang paidout",
    credit: "haben gutschrift credit eingang paidin",
    sign: "sollhaben sollhabenkennzeichen sollhabenkz sh debitcredit creditdebit drcr crdr",
    text: "beguenstigterzahlungspflichtiger begünstigterzahlungspflichtiger namezahlungsbeteiligter auftraggeberempfänger zahlungsempfängerin " +
      "zahlungsempfänger empfänger auftraggeber name payee counterparty partnername description beschreibung text buchungstext",
    payer: "zahlungspflichtiger zahlungspflichtigerin payer",
    purpose: "verwendungszweck purpose reference memo details referenz",
    currency: "währung waehrung currency",
    id: "transaktionsid transaktionsnummer umsatzid transactionid transactionno fitid uniqueid",
    e2e: "endtoendreferenz endtoendid endtoendref kundenreferenzendtoend",
    ref: "bankreferenz bankreference umsatzreferenz buchungsreferenz referenznummer",
    account: "auftragskonto eigeneskonto ibanauftragskonto account accountname",
    iban: "kontonummeriban ibanzahlungsbeteiligter gegenkonto counterpartyiban iban kontonummer",
  };
  const FIELDS = Object.keys(SYN);
  for (const f of FIELDS) SYN[f] = SYN[f].split(" ");
  const SIGN = new Map([["S", -1], ["SOLL", -1], ["D", -1], ["DR", -1], ["DEBIT", -1], ["-", -1], ["H", 1], ["HABEN", 1], ["C", 1], ["CR", 1], ["CREDIT", 1], ["+", 1]]);
  const REVERSAL = /STORNO|RÜCKBUCHUNG|RUECKBUCHUNG|RÜCKLASTSCHRIFT|RUECKLASTSCHRIFT|REVERSAL|CHARGEBACK/;
  const NO_ID = new Set(["", "NOTPROVIDED", "NONREF", "NICHT ANGEGEBEN"]);
  const INJ = /^[=+\-@\t\r]/;
  const MAX_ROWS = 1048571;
  const MAX_SUM = 999999999999999;                          // largest turnover (in + out): 15 digits, exact in JavaScript and in Excel
  const MONEY_FIELDS = ["amount", "debit", "credit"];
  const NO_CELL = { body: "", sign: 0, mark: 0, cur: "", amb: "", bad: false, conflict: false };

  const normHeader = (h) => h.toLowerCase().trim().replace(/[^a-z0-9äöüß€]/g, "");
  const CUR_TAIL = new RegExp("^(?:in)?(€|" + P.CODES.join("|").toLowerCase() + ")$");

  /* Currency named behind a synonym in a header such as "Betrag in USD", else "" */
  function headerCurrency(name, field) {
    for (const syn of SYN[field]) {
      const m = name.startsWith(syn) && CUR_TAIL.exec(name.slice(syn.length));
      if (m) return m[1] === "€" ? "EUR" : m[1].toUpperCase();
    }
    return "";
  }

  /* -> {field: column index} */
  function mapHeader(cells) {
    const names = cells.map(normHeader), used = new Set(), map = {};
    for (const f of FIELDS) {
      for (const syn of SYN[f]) {
        let ix = names.findIndex((n, i) => n === syn && !used.has(i));
        if (ix < 0 && MONEY_FIELDS.includes(f)) ix = names.findIndex((n, i) => !used.has(i) && n.startsWith(syn) && CUR_TAIL.test(n.slice(syn.length)));
        if (ix >= 0) { map[f] = ix; used.add(ix); break; }
      }
    }
    return map;
  }
  const usable = (m) => m.date !== undefined && (m.amount !== undefined || m.debit !== undefined || m.credit !== undefined);

  // eslint-disable-next-line no-control-regex
  const CONTROL = /[\u0000-\u0008\u000e-\u001f\ufffe\uffff]/, CONTROL_ALL = /[\u0000-\u0008\u000e-\u001f\ufffe\uffff]/g;
  const MAX_TEXT = 32000;                                   // an Excel cell holds 32,767 characters
  const MESSY = /\s\s|[^\S ]/;
  function clean(v) {
    let t = v.trim();
    if (CONTROL.test(t)) t = t.replace(CONTROL_ALL, "").trim();       // not permitted in Excel files
    if (t.length > MAX_TEXT) t = t.slice(0, MAX_TEXT);
    return MESSY.test(t) ? t.replace(/\s+/g, " ") : t;
  }
  function normId(v) {
    const u = v.trim().toUpperCase();
    return NO_ID.has(u) ? "" : u;
  }

  function prepareRules(o) {
    const max = typeof o.maxRate === "number" && o.maxRate >= 0 && o.maxRate <= 1 ? o.maxRate : 0.3;
    const out = [];
    (o.rules || []).forEach((r, i) => {
      const kw = String(r.kw === undefined || r.kw === null ? "" : r.kw).trim().toUpperCase();
      if (!kw) return;
      let rate = null, bad = false;
      if (r.rate !== undefined && r.rate !== null && r.rate !== "") {
        if (typeof r.rate === "number" && Number.isFinite(r.rate) && r.rate >= 0 && r.rate <= max) rate = r.rate; else bad = true;
      }
      out.push({ no: i + 1, kw, scope: r.scope || "both", cat: r.cat || "", rate, bad });
    });
    return out;
  }

  /* Sets category, rate and net of a row from the first matching rule; returns true when that rule has an unusable rate */
  function applyRule(row, hay, rules) {
    const scope = row.cents > 0 ? "in" : "out";
    row.cat = ""; row.rate = null; row.net = null; row.ruleNo = 0;
    for (let k = 0; k < rules.length; k++) {
      const u = rules[k];
      if ((u.scope === scope || u.scope === "both") && hay.indexOf(u.kw) >= 0) {
        row.cat = u.cat; row.rate = u.rate; row.ruleNo = u.no;
        if (u.rate !== null) row.net = P.netOf(Math.abs(row.cents), u.rate);
        return u.bad;
      }
    }
    return false;
  }

  /* Currency of one row from column text, amount cell and header -> {cur, code, assumed} */
  function decideCurrency(colText, cell, headCur, o, base) {
    if (colText === "" && !cell.conflict && cell.amb === "") {          // usual case
      if (cell.cur === "") return headCur === "" ? { cur: base, code: "", assumed: true } : { cur: headCur, code: "", assumed: false };
      if (headCur === "" || headCur === cell.cur) return { cur: cell.cur, code: "", assumed: false };
    }
    const fail = (code) => ({ cur: "", code, assumed: false });
    if (cell.conflict) return fail("currency_conflict");
    const col = colText === "" ? {} : P.currencyOf(colText, o.symbolMap);
    if (!col) return fail("currency_unknown");
    let sure = "";
    for (const c of [col.cur, cell.cur, headCur]) {
      if (!c) continue;
      if (sure && c !== sure) return fail("currency_conflict");
      sure = c;
    }
    for (const amb of [col.amb, cell.amb]) {
      if (!amb) continue;
      if (!sure) return { cur: "", code: "currency_ambiguous", assumed: false, amb: amb === "KR" ? "kr" : amb };
      if (!P.AMBIGUOUS.get(amb).includes(sure)) return fail("currency_ambiguous");
    }
    return { cur: sure, code: "", assumed: false };
  }

  const hasRate = (cur, o) => !!o.rates && Object.prototype.hasOwnProperty.call(o.rates, cur) && P.convert(1, o.rates[cur]) !== null;

  function applyCurrency(cents, d, base, o) {
    if (d.code || d.cur === base) return { cents, orig: null, code: d.code, converted: false };
    if (!hasRate(d.cur, o)) return { cents, orig: null, code: "currency", converted: false };
    if (cents === null) return { cents, orig: null, code: "", converted: false };
    const v = P.convert(cents, o.rates[d.cur]);
    return v === null ? { cents, orig: null, code: "amount_too_large", converted: false } : { cents: v, orig: cents, code: "", converted: true };
  }

  /* One key out of several fields. Every field carries its length, so "A|B" + "C" and "A" + "B|C" can never give the same key. */
  function keyOf(...parts) {
    let k = "";
    for (const p of parts) { const s = String(p); k += s.length + ":" + s; }
    return k;
  }

  /* Banks write the same name in different lengths: equal, or the shorter one (6 letters or more) is the beginning of the longer one */
  const sameName = (a, b) => a === b || (Math.min(a.length, b.length) >= 6 && (a.startsWith(b) || b.startsWith(a)));

  const NOTHING = Object.freeze([]);
  /* Finds the smallest number whose name matches in the sense of sameName. list: ascending numbers, names: their names.
   * Sorted names: everything that begins with a text stands side by side (range), and the shorter names a text begins with form a chain (parent). */
  function nameIndex(list, names) {
    const order = list.map((_, i) => i).sort((a, b) => (names[a] < names[b] ? -1 : names[a] > names[b] ? 1 : a - b));
    const name = [], first = [];                                               // different names and the smallest number of each
    for (const i of order) if (!name.length || name[name.length - 1] !== names[i]) { name.push(names[i]); first.push(list[i]); }
    const n = name.length, parent = new Int32Array(n), upward = new Array(n), tree = new Array(2 * n);
    for (let i = 0; i < n; i++) {
      let p = i - 1;
      while (p >= 0 && !name[i].startsWith(name[p])) p = parent[p];
      parent[i] = p;
      const own = name[i].length >= 6 ? first[i] : Infinity;
      upward[i] = p < 0 ? own : Math.min(own, upward[p]);
      tree[n + i] = first[i];
    }
    for (let i = n - 1; i > 0; i--) tree[i] = Math.min(tree[2 * i], tree[2 * i + 1]);
    const smallest = (a, b) => { let v = Infinity; for (a += n, b += n; a < b; a >>= 1, b >>= 1) { if (a & 1) v = Math.min(v, tree[a++]); if (b & 1) v = Math.min(v, tree[--b]); } return v; };
    const place = (test) => { let a = 0, b = n; while (a < b) { const m = (a + b) >> 1; if (test(name[m])) a = m + 1; else b = m; } return a; };
    const answers = new Map();                                                 // files repeat names
    return (t) => {
      let best = answers.get(t);
      if (best !== undefined) return best;
      const from = place((x) => x < t), exact = from < n && name[from] === t;
      best = exact ? first[from] : Infinity;
      if (t.length >= 6) {
        best = Math.min(best, smallest(from, place((x) => x < t || x.startsWith(t))));
        let p = exact ? from : from - 1;
        while (p >= 0 && !t.startsWith(name[p])) p = parent[p];
        if (p >= 0) best = Math.min(best, upward[p]);
      }
      if (answers.size < 100000) answers.set(t, best);
      return best;
    };
  }

  /* The mark "· " in front of a formula character belongs to this program, not to the bank: workbooks are read without it */
  const bare = (t) => (t.charCodeAt(0) === 183 && t[1] === " " && INJ.test(t.slice(2)) ? t.slice(2) : t);

  /* 32-bit hash of a string; only pre-selects candidates, equality is always checked on the full values */
  function hashText(t) {
    let h = 0x811c9dc5;
    for (let i = 0; i < t.length; i++) h = Math.imul(h ^ t.charCodeAt(i), 0x01000193);
    return h ^ (h >>> 15);
  }

  /* Chained hash table on typed arrays: much smaller and faster than a Map with one long key string per row */
  function rowTable() {
    let mask = 4095, heads = new Int32Array(4096).fill(-1), next = new Int32Array(4096), hash = new Int32Array(4096), ref = new Int32Array(4096), n = 0;
    return {
      first(h) { return heads[h & mask]; },
      next(e) { return next[e]; },
      hash(e) { return hash[e]; },
      row(e) { return ref[e]; },
      add(h, row) {
        if (n > mask) {
          const size = (mask + 1) * 2, grow = (a) => { const b = new Int32Array(size); b.set(a); return b; };
          next = grow(next); hash = grow(hash); ref = grow(ref);
          mask = size - 1;
          heads = new Int32Array(size).fill(-1);
          for (let e = 0; e < n; e++) { const k = hash[e] & mask; next[e] = heads[k]; heads[k] = e; }
        }
        const k = h & mask;
        hash[n] = h; ref[n] = row; next[n] = heads[k]; heads[k] = n++;
      },
    };
  }

  /* Finishing steps shared by all file formats: duplicates, reversals, rules, status, totals */
  function finisher(o, dateAmbiguous) {
    const rules = prepareRules(o);
    const maxRows = o.maxRows === undefined ? MAX_ROWS : o.maxRows, maxSum = o.maxSum === undefined ? MAX_SUM : o.maxSum;
    const known = o.known || [];
    const up = (v) => (v || "").toUpperCase();
    const idSeen = new Map(), knownRef = new Map(), knownFp = new Map(), knownDay = new Map(), used = new Uint8Array(known.length);
    const put = (m, key, i) => { const l = m.get(key); if (l) l.push(i); else m.set(key, [i]); };
    known.forEach((k, i) => {
      const acc = up(k.account), id = normId(k.id || ""), ref = normId(k.ref || "");
      if (id && !idSeen.has(keyOf(acc, id))) idSeen.set(keyOf(acc, id), { date: k.date, cents: k.cents, of: { known: i } });
      if (ref) put(knownRef, keyOf(acc, k.date, k.cents, ref), i);
      put(knownFp, keyOf(acc, k.date, k.cents, up(bare(k.text || "")), up(bare(k.purpose || "")), normId(k.e2e || "")), i);
      put(knownDay, keyOf(k.date, k.cents), i);
    });
    /* First known entry of the same day and amount with a matching name; an account that one side does not name fits every account.
     * Two transactions with different ids are different transactions. The same id next to a missing account is a question, whatever the name says. */
    const similarKnown = (r, ut, id) => {
      const acc = up(r.account), day = knownDay.get(keyOf(r.date, r.cents)) || NOTHING;
      if (day.length > 16) return dayIndex(day)(acc, ut, id);
      for (const i of day) {
        const k = known[i], other = up(k.account);
        if (acc && other && acc !== other) continue;
        const kid = id ? normId(k.id || "") : "";
        if (kid ? kid === id : sameName(ut, up(bare(k.text || "")))) return i;
      }
      return -1;
    };
    /* The same answer for days with very many equal amounts (fees, wages, instalments) without reading the whole list for every row */
    const dayIndexes = new Map();
    const dayIndex = (day) => {
      let find = dayIndexes.get(day);
      if (find) return find;
      const groups = new Map(), byId = new Map(), indexes = new Map();
      for (const i of day) {
        const other = up(known[i].account), kid = normId(known[i].id || "");
        for (const a of new Set([other, null])) {                            // null: all accounts
          put(groups, a, i);
          if (kid) { const key = keyOf(a === null ? 0 : 1, a, kid); if (!byId.has(key)) byId.set(key, i); }
        }
      }
      /* names of one account, on request only of entries without an id */
      const names = (a, noId, ut) => {
        const key = keyOf(a === null ? 0 : 1, a, noId);
        let x = indexes.get(key);
        if (!x) { const list = (groups.get(a) || NOTHING).filter((i) => !noId || !normId(known[i].id || "")); indexes.set(key, x = nameIndex(list, list.map((i) => up(bare(known[i].text || ""))))); }
        return x(ut);
      };
      find = (acc, ut, id) => {
        let best = Infinity;
        for (const a of acc ? [acc, ""] : [null]) {
          best = Math.min(best, names(a, !!id, ut));
          if (id) { const i = byId.get(keyOf(a === null ? 0 : 1, a, id)); if (i !== undefined) best = Math.min(best, i); }
        }
        return best === Infinity ? -1 : best;
      };
      dayIndexes.set(day, find);
      return find;
    };
    /* first unused known entry of a list; heads are remembered, so the total work stays linear */
    const heads = new Map();
    const takeKnown = (list) => {
      if (!list) return -1;
      let h = heads.get(list) || 0;
      while (h < list.length && used[list[h]]) h++;
      heads.set(list, h + 1);
      if (h >= list.length) return -1;
      used[list[h]] = 1;
      return list[h];
    };
    const rows = [], seen = rowTable();
    /* fingerprint search inside the file: entries hold the first row of each fingerprint */
    const sameFingerprint = (h, r, ut, u2, e2e) => {
      for (let e = seen.first(h); e >= 0; e = seen.next(e)) {
        if (seen.hash(e) !== h) continue;
        const q = rows[seen.row(e)];
        if (q.cents === r.cents && q.date === r.date && up(bare(q.text)) === ut && up(bare(q.purpose)) === u2 && up(q.account) === up(r.account) && normId(q.e2e) === e2e) return q.line;
      }
      return -1;
    };
    /* index of rows a reversal may cancel; built only when a reversal occurs */
    const open = new Map();
    let indexed = 0;
    const partnerOf = (ut, cents, i) => {
      for (; indexed < i; indexed++) {
        const q = rows[indexed];
        if (q.status === "error" || q.dup === 2 || q.codes.includes("reversal")) continue;
        put(open, keyOf(q.text.toUpperCase(), q.cents), indexed);
      }
      const st = open.get(keyOf(ut, -cents));
      return st && st.length ? rows[st.pop()] : null;
    };
    const totals = { read: 0, ok: 0, review: 0, error: 0, dup: 0, possible: 0, income: 0, expense: 0, net: 0, dupSum: 0 };
    let accepted = 0, assumed = 0, volume = 0, dupVolume = 0;

    /* r: raw fields; errors: codes found so far (array is kept); converted, bankReversal: flags */
    function add(r, errors, converted, bankReversal) {
      let text = clean(r.rt), purpose = clean(r.rp), inj = 0;
      if (INJ.test(r.rt) || INJ.test(text)) { inj = 1; text = "· " + text; }
      if (INJ.test(r.rp) || INJ.test(purpose)) { inj = 1; purpose = "· " + purpose; }
      const row = { line: r.line, date: r.date, valueDate: r.valueDate, cents: r.cents, cur: r.cur, orig: r.orig, text, purpose, cat: "", rate: null, net: null,
        status: "error", dup: 0, dupOf: null, inj, codes: errors, pairLine: null, id: r.id, e2e: r.e2e, ref: r.ref, account: r.account, iban: r.iban, ruleNo: 0, batch: r.batch };
      const i = rows.length;
      rows.push(row);
      totals.read++;
      if (errors.length) { totals.error++; return row; }

      const cents = r.cents, ut = text.toUpperCase(), hay = ut + " " + purpose.toUpperCase();
      const nt = up(bare(text)), np = up(bare(purpose));                  // for comparisons with other rows
      const id = r.id === "" ? "" : normId(r.id), codes = [];
      const idKey = id ? keyOf(up(r.account), id) : "";
      const e2e = r.e2e === "" ? "" : normId(r.e2e);
      const fpHash = hashText(nt + " " + np + " " + e2e + " " + up(r.account)) ^ Math.imul(cents | 0, 0x9e3779b1) ^ hashText(r.date);
      let certain = "", dup = 0, dupOf = null;
      if (id) {
        const first = idSeen.get(idKey);
        if (first) {
          dupOf = first.of;
          if (first.date === r.date && first.cents === cents) certain = "dup_id"; else codes.push("id_conflict");
        }
      } else {
        if (known.length) {
          const ref = normId(r.ref), acc = up(r.account);
          let k = ref ? takeKnown(knownRef.get(keyOf(acc, r.date, cents, ref))) : -1;
          if (k >= 0) certain = "dup_ref";
          else { k = takeKnown(knownFp.get(keyOf(acc, r.date, cents, nt, np, e2e))); if (k >= 0) certain = "dup_repeat"; }
          if (k >= 0) dupOf = { known: k };
        }
        if (!certain) {
          const first = sameFingerprint(fpHash, r, nt, np, e2e);
          if (first >= 0) { dup = 1; dupOf = { line: first }; }
        }
      }
      /* same payment from another export of the bank: never decided here, always a question to the user */
      if (known.length && !certain && !dupOf) { const k = similarKnown(r, nt, id); if (k >= 0) { dup = 1; dupOf = { known: k }; } }
      if (dup) codes.push("dup_possible");
      if (!certain && accepted >= maxRows) { row.codes = ["capacity"]; totals.error++; return row; }
      const size = Math.abs(cents);
      if ((certain ? dupVolume : volume) + size > maxSum) { row.codes = ["sum_too_large"]; totals.error++; return row; }      // the totals would no longer be exact
      if (certain) dupVolume += size; else volume += size;
      row.dupOf = dupOf;

      const reversal = bankReversal || REVERSAL.test(hay);
      if (!certain) {
        accepted++;
        if (id) { if (!idSeen.has(idKey)) idSeen.set(idKey, { date: r.date, cents, of: { line: r.line } }); }
        if (id ? sameFingerprint(fpHash, r, nt, np, e2e) < 0 : dup === 0 || dupOf.line === undefined) seen.add(fpHash, i);          // only the first row of each fingerprint
        if (reversal) {
          const other = partnerOf(ut, cents, i);
          if (other) { other.pairLine = r.line; row.pairLine = other.line; }
        }
      }
      if (converted) codes.push("converted");
      if (reversal) codes.push("reversal");
      const badRate = applyRule(row, hay, rules);
      if (!row.cat) codes.push("no_rule");
      if (badRate) codes.push("rate_invalid");
      if (inj) codes.push("formula_char");
      if (r.control) codes.push("control_char");
      if (dateAmbiguous) codes.push("date_ambiguous");
      if (certain) {
        codes.unshift(certain);
        row.dup = 2; row.status = "dup";
        totals.dup++; totals.dupSum += cents;
      } else {
        row.dup = dup;
        row.status = codes.length ? "review" : "ok";
        totals[row.status]++;
        totals.possible += dup;
        if (cents > 0) totals.income += cents; else totals.expense -= cents;
      }
      row.codes = codes;
      return row;
    }
    return {
      add,
      assume() { assumed++; },
      done() { totals.net = totals.income - totals.expense; return { rows, totals, currencyAssumed: assumed }; },
    };
  }

  /* Amount of a row in a file with one amount column -> {v: signed minor units | null, code, cell} */
  function readSigned(rawAmount, rawSign, useSign, invert, decimal, symbolMap) {
    const cell = P.splitAmount(rawAmount, symbolMap);
    if (cell.bad) return { v: null, code: "amount_invalid", cell: NO_CELL };
    const v = P.toMinor(cell.body, decimal);
    if (v === null) return { v: null, code: "amount_invalid", cell: NO_CELL };
    if (cell.conflict) return { v: null, code: "", cell };
    let dir = cell.sign || cell.mark || 1;
    const m = useSign ? SIGN.get(rawSign.trim().toUpperCase()) : 0;
    if (m === undefined) return { v: null, code: "sign_invalid", cell };
    if (v !== 0 && cell.sign && cell.mark && cell.sign !== cell.mark) return { v: null, code: "sign_conflict", cell };
    if (useSign) {
      if (v !== 0 && (cell.sign || cell.mark) && dir !== m) return { v: null, code: "sign_conflict", cell };
      dir = m;
    }
    if (invert) dir = -dir;
    return { v: v === 0 ? 0 : v * dir, code: "", cell };
  }

  /* Amount of a row in a file with debit and credit columns; useDebit tells which column was used */
  function readDebitCredit(rawDebit, rawCredit, decimal, symbolMap) {
    const part = (raw) => {
      if (raw.trim() === "") return { v: 0, cell: null };
      const cell = P.splitAmount(raw, symbolMap);
      return { v: cell.bad ? null : P.toMinor(cell.body, decimal), cell };
    };
    const d = part(rawDebit), c = part(rawCredit);
    if ((!d.cell && !c.cell) || d.v === null || c.v === null || (d.v !== 0 && c.v !== 0)) return { v: null, code: "amount_invalid", cell: NO_CELL, useDebit: false };
    const useDebit = d.v !== 0 || (c.v === 0 && !!d.cell), side = useDebit ? d : c, cell = side.cell;
    if (cell.conflict) return { v: null, code: "", cell, useDebit };
    if (side.v === 0) return { v: 0, code: "", cell, useDebit };
    const wrong = useDebit ? cell.sign > 0 || cell.mark > 0 : cell.sign < 0 || cell.mark < 0;
    if (wrong || (cell.sign && cell.mark && cell.sign !== cell.mark)) return { v: null, code: "sign_conflict", cell, useDebit };
    return { v: useDebit ? -side.v : side.v, code: "", cell, useDebit };
  }

  function run(bytes, options) {
    const o = options || {};
    const base = (o.baseCurrency || "EUR").toUpperCase();
    const progress = o.onProgress || null;
    if (progress) progress("decode", 0, 1);
    const file = P.decode(bytes);
    if (file.error) return { error: file.error };
    const s = file.text, format = F.detectFormat(s);
    const res = format === "csv" ? runCsv(s, o, base, progress) : runRecords(s, format, o, base, progress);
    if (!res.error) { res.encoding = file.encoding; if (file.unsure) res.warnings.unshift("encoding_unsure"); }
    return res;
  }

  function runCsv(s, o, base, progress) {
    const delimiter = o.delimiter || P.detectDelimiter(s);
    let headerRow = o.headerRow, mapping = o.mapping || null, headCells = null;
    if (headerRow === undefined || headerRow === null) {
      const hit = P.firstRecords(s, delimiter, 30).find((r) => !r.fault && usable(mapHeader(r.cells)));
      if (hit) headerRow = hit.index; else if (mapping) headerRow = -1; else return { error: "no_header" };
    }
    if (headerRow >= 0) {
      let k = 0;
      P.parseCSV(s, delimiter, (c) => { if (k++ === headerRow) { headCells = c; return false; } return true; });
      if (!headCells) return { error: "no_header" };
      if (!mapping) mapping = mapHeader(headCells);
    }
    if (!usable(mapping)) return { error: "no_header" };
    mapping = { ...mapping };
    const headCur = {};
    for (const f of MONEY_FIELDS) headCur[f] = headCells && mapping[f] !== undefined ? headerCurrency(normHeader(headCells[mapping[f]] || ""), f) : "";

    /* pass 1: records; detection of sign column, date order and decimal character */
    const useAmount = mapping.amount !== undefined;
    const moneyCols = (useAmount ? ["amount"] : ["debit", "credit"]).map((f) => mapping[f]).filter((x) => x !== undefined);
    const signIx = useAmount && mapping.sign === undefined && headCells && !o.mapping && mapping.amount + 1 < headCells.length &&
      headCells[mapping.amount + 1].trim() === "" ? mapping.amount + 1 : -1;
    if (signIx >= 0) {                                       // decided before the rows are judged, because their width depends on it
      let k = -1, seen = 0, ok = true;
      P.parseCSV(s, delimiter, (cells, line, span, fault) => {
        if (++k <= headerRow || fault) return true;
        const v = (cells[signIx] || "").trim().toUpperCase();
        if (v === "S" || v === "H") seen++; else if (v !== "") ok = false;
        return ok;
      });
      if (ok && seen) mapping.sign = signIx;
    }
    const dates = P.dateOrderDetector(), decimals = P.decimalDetector();
    const width = headCells ? headCells.length : Infinity;
    let need = 0;
    for (const f of ["date", "amount", "debit", "credit", "sign"]) if (mapping[f] !== undefined) need = Math.max(need, mapping[f] + 1);
    const data = [], lineOf = [], faults = new Map();
    let index = -1, skippedEmpty = 0, preamble = 0, spanSum = 0;
    const lines = P.parseCSV(s, delimiter, (cells, line, span, fault, raw) => {
      index++;
      spanSum += span;
      if (P.isBlank(cells)) { skippedEmpty++; return true; }
      if (index < headerRow) { preamble++; return true; }
      if (index === headerRow) return true;
      let structure = fault === "" ? "" : fault === "quote" ? "csv_quote" : "csv_multiline";
      if (!structure) {
        if (cells.length < need) structure = "csv_columns";
        else for (let k = width; k < cells.length; k++) if (cells[k].trim() !== "") { structure = "csv_columns"; break; }
      }
      if (structure) faults.set(data.length, { code: structure, raw: raw.slice(0, 500) });
      else {
        dates.add(cells[mapping.date] || "");
        for (let k = 0; k < moneyCols.length; k++) {
          const c = cells[moneyCols[k]];
          if (c === undefined || c === "") continue;
          const p = P.splitAmount(c, o.symbolMap);
          if (p.body !== "") decimals.add(p.body);
        }
      }
      data.push(cells);
      lineOf.push(line);
      if (progress && data.length % 50000 === 0) progress("read", data.length, 0);
      return true;
    });
    const order = o.dateOrder ? { order: o.dateOrder, ambiguous: false, mixed: false, choices: [] } : dates.result();
    const dec = decimals.result();
    const decimal = o.decimal || dec.decimal;
    const useSign = useAmount && mapping.sign !== undefined;
    const invert = !!o.invert && useAmount && !useSign;

    const fin = finisher(o, order.ambiguous);
    const col = {};
    for (const f of FIELDS) col[f] = mapping[f] === undefined ? -1 : mapping[f];
    const { date: cDate, valueDate: cVal, amount: cAmt, debit: cDeb, credit: cCre, sign: cSign, text: cText, payer: cPayer, purpose: cPur, currency: cCur, id: cId, e2e: cE2e, ref: cRef, account: cAcc, iban: cIban } = col;
    const at = (cells, ix) => { if (ix < 0) return ""; const v = cells[ix]; return v === undefined ? "" : v; };
    const dateCache = new Map();
    const dateOf = (raw) => {
      let d = dateCache.get(raw);
      if (d === undefined) { d = P.parseDate(raw, order.order); if (dateCache.size < 20000) dateCache.set(raw, d); }
      return d;
    };
    const fileAccount = o.account || "", total = data.length, hasControl = CONTROL.test(s);

    /* pass 2: every record becomes exactly one row */
    for (let i = 0; i < total; i++) {
      const cells = data[i];
      data[i] = null;
      if (progress && i % 20000 === 0) progress("check", i, total);
      const flt = faults.get(i);
      if (flt) {
        const row = fin.add({ line: lineOf[i], date: null, valueDate: "", cents: null, cur: "", orig: null, rt: "", rp: "", id: "", e2e: "", ref: "", account: "", iban: "", batch: 0 }, [flt.code], false, false);
        row.raw = flt.raw;
        continue;
      }
      const errors = [], rawDate = at(cells, cDate), date = dateOf(rawDate);
      if (date === null) errors.push("date_invalid");
      let a, headC;
      if (useAmount) { a = readSigned(at(cells, cAmt), at(cells, cSign), useSign, invert, decimal, o.symbolMap); headC = headCur.amount; } else {
        a = readDebitCredit(at(cells, cDeb), at(cells, cCre), decimal, o.symbolMap);
        headC = a.cell === NO_CELL ? "" : a.useDebit ? headCur.debit : headCur.credit;
      }
      if (a.code) errors.push(a.code);
      const d = decideCurrency(at(cells, cCur).trim(), a.cell, headC, o, base);
      const cv = applyCurrency(a.v, d, base, o);
      if (cv.cents === 0) errors.push("amount_zero");
      if (cv.code) errors.push(cv.code);
      if (d.assumed) fin.assume();
      const payer = cv.cents > 0 ? at(cells, cPayer) : "", name = payer.trim() !== "" ? payer : at(cells, cText);
      const row = fin.add({ line: lineOf[i], date, valueDate: cVal < 0 ? "" : dateOf(at(cells, cVal)) || "", cents: cv.cents, cur: d.cur, orig: cv.orig,
        rt: name, control: hasControl && [name, at(cells, cPur), at(cells, cId), at(cells, cE2e), at(cells, cRef), at(cells, cAcc), at(cells, cIban)].some((v) => CONTROL.test(v)), rp: at(cells, cPur), id: clean(at(cells, cId)), e2e: clean(at(cells, cE2e)), ref: clean(at(cells, cRef)),
        account: clean(at(cells, cAcc)) || fileAccount, iban: clean(at(cells, cIban)), batch: 0 }, errors, cv.converted, false);
      if (d.amb) row.amb = d.amb;
      if (date === null) row.rawDate = rawDate;
      if (cv.cents === null) row.rawAmount = useAmount ? at(cells, cAmt) + (useSign ? " | " + at(cells, cSign) : "") : at(cells, cDeb) + " | " + at(cells, cCre);
    }
    if (progress) progress("check", total, total);
    const f = fin.done();
    return { format: "csv", delimiter, dateOrder: order.order, decimal, decimalMixed: dec.mixed, dateAmbiguous: order.ambiguous, dateMixed: order.mixed, dateChoices: order.choices, warnings: [],
      signConvention: !useAmount ? "debit_credit" : useSign ? "marker" : "signed", headerRow, preamble, skippedEmpty, lines, lineCheck: spanSum === lines,
      currencyAssumed: f.currencyAssumed, pending: 0, balances: [], rows: f.rows, totals: f.totals, mapping };
  }

  function runRecords(s, format, o, base, progress) {
    const res = (format === "camt" ? F.readCamt : format === "ofx" ? F.readOfx : F.readMt940)(s);
    if (res.error) return { error: res.error };
    const fin = finisher(o, false), total = res.records.length, hasControl = CONTROL.test(s);
    res.records.forEach((r, i) => {
      if (progress && i % 20000 === 0) progress("check", i, total);
      const errors = [];
      if (r.date === null) errors.push("date_invalid");
      if (r.amount === null) errors.push(r.noSign ? "sign_invalid" : "amount_invalid");
      const d = decideCurrency(r.cur, NO_CELL, "", o, base);
      const cv = applyCurrency(r.amount, d, base, o);
      if (cv.cents === 0) errors.push("amount_zero");
      if (cv.code) errors.push(cv.code);
      if (d.assumed) fin.assume();
      const row = fin.add({ line: i + 1, date: r.date, valueDate: r.valueDate, cents: cv.cents, cur: d.cur, orig: cv.orig, rt: r.text, rp: r.purpose, id: clean(r.id), e2e: clean(r.e2e), ref: clean(r.ref),
        control: hasControl && [r.text, r.purpose, r.id, r.e2e, r.ref, r.account, r.iban].some((v) => CONTROL.test(v)), account: clean(r.account) || o.account || "", iban: clean(r.iban), batch: r.batch }, errors, cv.converted, r.reversal);
      if (r.date === null) row.rawDate = r.rawDate;
      if (cv.cents === null) row.rawAmount = r.rawAmount;
    });
    const f = fin.done();
    return { format, delimiter: "", dateOrder: "", decimal: "", decimalMixed: false, dateAmbiguous: false, dateMixed: false, dateChoices: [], warnings: res.warnings, signConvention: format, headerRow: -1, preamble: 0, skippedEmpty: 0,
      lines: 0, lineCheck: true, currencyAssumed: f.currencyAssumed, pending: res.pending, balances: res.balances.map((b) => ({ ...b, account: clean(b.account) || o.account || "" })), rows: f.rows, totals: f.totals, mapping: {} };
  }

  const E = { run, prepareRules, applyRule, netOf: P.netOf, mapHeader, normHeader, clean, decode: P.decode, parseCSV: P.parseCSV, detectDelimiter: P.detectDelimiter, detectFormat: F.detectFormat, MAX_ROWS, MAX_SUM, keyOf, FIELDS };
  if (node) module.exports = E;
  else root.OptivanceEngine = E;
})(typeof self !== "undefined" ? self : this);
