/* Rule-based matching of bank transactions to invoices, expenses and cash movements, plus explained hints.
 * No learning, no AI: every proposal carries the reasons that led to it and can be changed by the user.
 * Central rule: a transaction gets exactly one posting, so nothing is counted twice.
 * Amounts are integer minor units. */
(function (root) {
  "use strict";

  const up = (v) => String(v === null || v === undefined ? "" : v).toUpperCase();
  const key = (v) => up(v).replace(/[^A-Z0-9ÄÖÜß]/g, "");
  const cents = (v) => (typeof v === "number" ? Math.round((v + Math.sign(v) * 1e-9) * 100) : 0);
  const taxOf = (net, rate) => { const ppm = Math.round((rate || 0) * 1e6), x = Math.abs(net) * ppm; const q = Number.isSafeInteger(2 * x + 1e6) ? Math.floor((2 * x + 1e6) / 2e6) : Number((2n * BigInt(Math.abs(net)) * BigInt(ppm) + 1000000n) / 2000000n); return net < 0 ? -q : q; };
  const dayNo = (iso) => Date.UTC(+iso.slice(0, 4), +iso.slice(5, 7) - 1, +iso.slice(8, 10)) / 86400000;

  const WORDS = {
    transfer: /\bUMBUCHUNG\b|(?:^|[^A-ZÄÖÜ])ÜBERTRAG(?![A-ZÄÖÜ])|\bUEBERTRAG\b|\bINTERNAL TRANSFER\b|\bOWN ACCOUNT\b/,
    privIn: /PRIVATEINLAGE|PRIVATE CONTRIBUTION|OWNER CONTRIBUTION/, privOut: /PRIVATENTNAHME|PRIVATE WITHDRAWAL|OWNER WITHDRAWAL|OWNER DRAW/,
    tax: /\bFINANZAMT\b|\bFINANZKASSE\b|\bSTEUERKASSE\b|\bTAX OFFICE\b|\bHMRC\b|\bIRS\b/,
    loan: /\bDARLEHEN\b|\bTILGUNG\b|\bLOAN REPAYMENT\b/,
  };
  /* position in the KINDS list of the workbook generator (v6.py) */
  const KIND = { privIn: 0, privOut: 1, loanIn: 2, loanOut: 3, taxOut: 4, taxIn: 5, transfer: 6, other: 7 };

  /* Name similarity: share of the longer words of the customer name that occur in the bank text */
  const STOP = new Set(["GMBH", "UG", "AG", "KG", "OHG", "GBR", "EK", "INC", "LLC", "LTD", "CO", "UND", "AND", "DER", "DIE", "THE"]);
  const wordsOf = new Map();                    // the same few names are compared with every transaction
  function nameWords(name) {
    let words = wordsOf.get(name);
    if (!words) {
      words = up(name).split(/[^A-Z0-9ÄÖÜß]+/).filter((w) => w.length > 2 && !STOP.has(w));
      if (wordsOf.size > 20000) wordsOf.clear();
      wordsOf.set(name, words);
    }
    return words;
  }
  function nameScore(name, hay) {
    const words = nameWords(name);
    if (!words.length) return 0;
    return words.filter((w) => hay.includes(w)).length / words.length;
  }

  /* Items with the same open amount. Long lists (monthly fees, instalments) are searched through their words instead of comparing every name
   * with every transaction; both ways give the same answers. Rare words lead directly to their items. For words that very many names contain
   * ("Firma") the ranking is made once and kept, because counting them again for every transaction would take quadratic time. */
  const LONG = 48, COMMON = 256, KEEP = 4e6;
  class SameAmount {
    constructor(nameOf) { this.nameOf = nameOf; this.few = []; this.index = null; }
    get list() { return this.index ? this.index.items.filter((x) => x !== null) : this.few; }
    get size() { return this.index ? this.index.slots.size : this.few.length; }
    add(x) { if (this.index) this.enter(x); else this.few.push(x); }
    remove(x) {
      const ix = this.index;
      if (!ix) { const n = this.few.indexOf(x); if (n >= 0) this.few.splice(n, 1); return; }
      const slot = ix.slots.get(x);
      if (slot === undefined) return;
      ix.slots.delete(x); ix.items[slot] = null;
      if (ix.items.length > 2 * LONG + 2 * ix.slots.size) { this.few = this.list; this.index = null; }
    }
    /* an expense by its row in the workbook */
    withRow(row) {
      if (!this.index) return this.few.find((x) => x.row === row);
      const slot = this.index.rows.get(row);
      return slot === undefined ? undefined : this.index.items[slot] || undefined;
    }
    enter(x) {
      const ix = this.index, slot = ix.items.length, words = nameWords(this.nameOf(x));
      const put = (map, lengths, w) => { const l = map.get(w); if (l) l.push(slot); else { map.set(w, [slot]); lengths.add(w.length); } };
      ix.items.push(x); ix.total.push(words.length); ix.slots.set(x, slot);
      if (x.row !== undefined) ix.rows.set(x.row, slot);
      if (ix.kept) { ix.ranks.clear(); ix.kept = 0; }
      for (const w of words) put(ix.words, ix.lengths, w);
      for (const k of x.keys || []) put(ix.refs, ix.refLengths, k);
    }
    build() {
      this.index = { items: [], total: [], slots: new Map(), rows: new Map(), words: new Map(), lengths: new Set(), refs: new Map(), refLengths: new Set(), heads: new Map(), ranks: new Map(), kept: 0, first: 0 };
      for (const x of this.few) this.enter(x);
      this.few = [];
    }
    /* the entries of map that occur in the text */
    static found(map, lengths, text) {
      const hit = new Set();
      if (map.size < 80 * lengths.size) { for (const w of map.keys()) if (text.includes(w)) hit.add(w); return hit; }          // many different lengths: looking for each word is cheaper
      for (const n of lengths) for (let i = 0; i + n <= text.length; i++) { const w = text.slice(i, i + n); if (map.has(w)) hit.add(w); }
      return hit;
    }
    /* all items that contain at least one of these words, best share first, equal ones in the order of the list */
    ranking(words) {
      const ix = this.index, id = words.join(" "), known = ix.ranks.get(id);
      if (known) return known;
      const count = new Uint16Array(ix.items.length), groups = new Map();
      let n = 0;
      for (const w of words) for (const slot of ix.words.get(w)) count[slot]++;
      for (let k = 0; k < count.length; k++) {
        if (!count[k] || ix.items[k] === null) continue;
        const s = count[k] / ix.total[k], g = groups.get(s);
        if (g) g.push(k); else groups.set(s, [k]);
        n++;
      }
      const rank = { slots: new Uint32Array(n), share: [], from: 0 };
      let at = 0;
      for (const s of [...groups.keys()].sort((a, b) => b - a)) { const g = groups.get(s); rank.slots.set(g, at); at += g.length; rank.share.push([at, s]); }
      if (ix.kept + n > KEEP) { ix.ranks.clear(); ix.kept = 0; }
      ix.ranks.set(id, rank); ix.kept += n + 1;
      return rank;
    }
    /* the best three {i, s} by name score, equal ones in the order of the list */
    best(hay) {
      if (this.size <= LONG) return this.list.map((i) => ({ i, s: nameScore(this.nameOf(i), hay) })).sort((a, b) => b.s - a.s).slice(0, 3);
      if (!this.index) this.build();
      const ix = this.index, hit = SameAmount.found(ix.words, ix.lengths, hay), often = [], near = new Map(), top = [];
      for (const w of hit) {
        const l = ix.words.get(w);
        if (l.length > COMMON) { often.push(w); continue; }
        for (const slot of l) if (ix.items[slot] !== null && !near.has(slot)) near.set(slot, nameWords(this.nameOf(ix.items[slot])).filter((x) => hit.has(x)).length / ix.total[slot]);
      }
      for (const [slot, s] of near) top.push({ slot, s });
      let more = 3;
      if (often.length) {
        const rank = this.ranking(often.sort());
        while (rank.from < rank.slots.length && ix.items[rank.slots[rank.from]] === null) rank.from++;
        for (let k = rank.from, g = 0; k < rank.slots.length && more > 0; k++) {
          const slot = rank.slots[k];
          if (ix.items[slot] === null || near.has(slot)) continue;
          while (rank.share[g][0] <= k) g++;
          top.push({ slot, s: rank.share[g][1] }); near.set(slot, 0); more--;
        }
      }
      while (ix.items[ix.first] === null) ix.first++;
      for (let slot = ix.first; slot < ix.items.length && more > 0; slot++) if (ix.items[slot] !== null && !near.has(slot)) { top.push({ slot, s: 0 }); more--; }
      return top.sort((a, b) => b.s - a.s || a.slot - b.slot).slice(0, 3).map((x) => ({ i: ix.items[x.slot], s: x.s }));
    }
    /* first item whose own or document number is written in the text (separators removed) */
    reference(packed) {
      if (this.size <= LONG) return this.list.find((e) => e.keys.some((k) => packed.includes(k))) || null;
      if (!this.index) this.build();
      const ix = this.index;
      let first = Infinity;
      for (const k of SameAmount.found(ix.refs, ix.refLengths, packed)) {
        const l = ix.refs.get(k);
        let n = ix.heads.get(k) || 0;                              // settled items at the beginning are passed only once
        while (n < l.length && ix.items[l[n]] === null) n++;
        ix.heads.set(k, n);
        if (n < l.length) first = Math.min(first, l[n]);
      }
      return first === Infinity ? null : ix.items[first];
    }
  }
  /* First name of the list whose words all occur in the text. Each name of a long list is filed under its rarest word: without it the name cannot fit. */
  const filed = new WeakMap();
  function partyIn(list, hay) {
    if (list.length <= LONG) { for (const n of list) if (nameScore(n, hay) === 1) return n; return null; }
    let ix = filed.get(list);
    if (!ix || ix.size !== list.length) {
      const often = new Map(), words = new Map(), lengths = new Set();
      for (const n of list) for (const w of nameWords(n)) often.set(w, (often.get(w) || 0) + 1);
      list.forEach((n, k) => {
        const rare = nameWords(n).reduce((a, w) => (a === "" || often.get(w) < often.get(a) ? w : a), "");
        if (!rare) return;
        const l = words.get(rare);
        if (l) l.push(k); else { words.set(rare, [k]); lengths.add(rare.length); }
      });
      filed.set(list, ix = { size: list.length, words, lengths });
    }
    let first = list.length;
    for (const w of SameAmount.found(ix.words, ix.lengths, hay)) for (const k of ix.words.get(w)) { if (k >= first) break; if (nameScore(list[k], hay) === 1) first = k; }
    return first < list.length ? list[first] : null;
  }
  const putAmount = (map, amount, x, nameOf) => { let l = map.get(amount); if (!l) map.set(amount, l = new SameAmount(nameOf)); l.add(x); };
  const custOf = (i) => i.cust, suppOf = (e) => e.supp || e.desc;

  /* The number as written, only separators unified: "RE 2026/1-12" -> "RE-2026-1-12". Two numbers with the same key() stay different here. */
  const shape = (v) => up(v).split(/[^A-Z0-9ÄÖÜß]+/).filter(Boolean).join("-");
  const same = (v) => up(v).trim();
  const DAYS = 5;                      // an entry recorded by hand may carry a date a few days off the bank date

  /* invoices: {id, type "inv"|"cn", date, cust, net, rate, canc}; payments: {inv, type "pay"|"ref"|"disc", amt, date, bank}
   * expenses: {row, id, date, supp, desc, net, rate, gross, ref, due, paid}; all amounts in minor units */
  function buildBook(data) {
    const invoices = new Map(), byKey = new Map(), starts = new Set(), recorded = new Map(), byAmount = new Map(), expByAmount = new Map();
    for (const i of data.invoices) {
      const k = same(i.id);
      if (!key(k) || invoices.has(k)) continue;                    // the first occurrence counts, as in the workbook
      const net = i.type === "cn" ? -i.net : i.net;
      invoices.set(k, { ...i, gross: i.canc ? 0 : net + taxOf(net, i.rate), paid: 0, open: 0 });
      const l = byKey.get(key(k)), entry = invoices.get(k);
      if (l) l.push(entry); else if (key(k).length <= 64) { byKey.set(key(k), [entry]); for (let n = 1; n <= key(k).length; n++) starts.add(key(k).slice(0, n)); }         // no invoice number is longer; a text in that column would cost quadratic time
    }
    /* entries made by hand, i.e. without a reference to an imported bank transaction */
    for (const r of data.recorded || []) { if (!r.cents || !r.date) continue; const l = recorded.get(r.cents), e = { id: r.id, day: dayNo(r.date), inv: same(r.inv) }; if (l) l.push(e); else recorded.set(r.cents, [e]); }
    for (const p of data.payments) {
      const i = invoices.get(same(p.inv));
      if (i) i.paid += p.type === "ref" ? -p.amt : p.amt;
    }
    for (const i of invoices.values()) {
      i.open = i.canc ? 0 : i.gross - i.paid;
      if (i.open !== 0 && !i.canc) putAmount(byAmount, i.open, i, custOf);
    }
    for (const e of data.expenses) {
      if (e.paid || !e.gross) continue;
      putAmount(expByAmount, e.gross, { ...e, keys: [e.ref, e.id].map(key).filter((k) => k.length >= 4) }, suppOf);
    }
    return { changes: 0, invoices, byKey, starts, recorded, categories: data.categories || null, byAmount, expByAmount, customers: data.customers || [], suppliers: data.suppliers || [],
      ownAccounts: new Set((data.ownAccounts || []).map(key).filter(Boolean)), discount: data.discount === undefined ? 0.03 : data.discount };
  }

  /* Invoice numbers written in the text. "RE-2026-0012", "RE 2026 0012" and "RE20260012" are the same number. */
  const standsIn = (raw, id) => { for (let p = raw.indexOf(id); p >= 0; p = raw.indexOf(id, p + 1)) if (!/[A-Z0-9ÄÖÜß]/.test((raw[p - 1] || " ") + (raw[p + id.length] || " "))) return true; return false; };
  function findInvoices(text, book) {
    const found = [], raw = up(text);
    found.unclear = [];
    if (book.starts.size === 0 || !/\d/.test(raw)) return found;
    const parts = raw.split(/[^A-Z0-9ÄÖÜß]+/).filter(Boolean), seen = new Set();
    for (let i = 0; i < parts.length; i++) {
      let joined = "", hits = null, end = i;
      const nested = [];                                        // RE-7 and RE-7-1 both begin here
      for (let n = 0; n < 5 && i + n < parts.length; n++) {
        joined += parts[i + n];
        if (!book.starts.has(joined)) break;                  // no number begins like this
        const list = joined.length >= 3 && /\d/.test(joined) ? book.byKey.get(joined) : undefined;
        if (!list) continue;
        const written = parts.slice(i, i + n + 1).join("-"), exact = list.length === 1 ? list : list.filter((x) => shape(x.id) === written);
        hits = exact.length === 1 ? exact : list;
        nested.push(...hits);
        end = i + n;
      }
      if (!hits) continue;
      i = end;
      /* the longer number counts only if it is written exactly like that: in "RE-7 12.03.2026" the 12 is a day */
      if (nested.length > hits.length && !(hits.length === 1 && standsIn(raw, same(hits[0].id)))) hits = nested;
      if (hits.length !== 1) found.unclear.push(...hits); else if (!seen.has(hits[0])) { seen.add(hits[0]); found.push(hits[0]); }
    }
    return found;
  }

  const partOf = (i, amt, type) => ({ inv: i.id, amt, type: type || "pay" });

  /* row: engine row; -> {post, parts, kind, exp, cat, rate, doc, party, conf 0..3, reasons[]} ; post: pay inc exp paid cash skip open */
  function propose(row, book) {
    const out = proposal(row, book);
    /* an open item with number and amount is a different transaction, unless the entry made by hand belongs to the same invoice (two equal instalments) */
    const sure = out.conf >= 3 && (out.post === "pay" || out.post === "paid"), day = dayNo(row.date), bills = new Set(out.parts.map((x) => same(x.inv)));
    const hit = (book.recorded.get(row.cents) || []).find((e) => Math.abs(e.day - day) <= DAYS && (!sure || (e.inv !== "" && bills.has(e.inv))));
    if (hit) { out.known = hit; out.conf = Math.min(out.conf, 1); out.reasons = [["already_recorded", hit.id], ...out.reasons]; }
    return out;
  }
  /* reasons that always need a decision by the user */
  const ASK = new Set(["already_recorded", "expense_refund", "income_refund", "converted_differs"]);
  const mustAsk = (p) => p.reasons.some((r) => ASK.has(r[0])) || (p.conf === 1 && (p.post === "pay" || p.post === "cash"));

  function proposal(row, book) {
    const hay = up(row.text) + " " + up(row.purpose), c = row.cents;
    const out = { cents: c, post: "open", parts: [], kind: -1, exp: 0, cat: row.cat, rate: row.rate, doc: "", party: "", conf: 0, reasons: [] };
    const done = (post, conf, ...reasons) => { out.post = post; out.conf = conf; out.reasons.push(...reasons); return out; };
    if (row.iban && book.ownAccounts.has(key(row.iban))) { out.kind = KIND.transfer; return done("cash", 3, ["own_account"]); }

    /* ---- invoices */
    const named = findInvoices(row.text + " " + row.purpose + " " + (row.e2e || ""), book), unclear = named.unclear.map((i) => i.id);
    if (unclear.length) return done("open", 0, ["number_unclear", unclear.join(", ")]);
    const valid = named.filter((i) => !i.canc);
    if (valid.length) return forInvoices(valid);
    return withoutNumber();

    function forInvoices(named) {
      out.party = named[0].cust || "";
      const open = named.filter((i) => (c > 0 ? i.open > 0 : i.open < 0));
      out.doc = (open.length ? open : named).map((i) => i.id).join(", ");
      if (!open.length) {
        if (c < 0 && named.length === 1 && named[0].type === "inv" && named[0].paid > 0) {
          out.parts = [partOf(named[0], -c, "ref")];
          return done("pay", 1, ["invoice_in_text", named[0].id], [row.codes && row.codes.includes("reversal") ? "chargeback" : "refund"]);
        }
        return done("open", 0, ["invoice_in_text", out.doc], ["invoice_settled"]);
      }
      /* invoices and credit notes settled together: the balance of all named documents is what counts */
      const all = named.filter((i) => i.open !== 0);
      if (all.length > open.length) {
        out.doc = all.map((i) => i.id).join(", ");
        if (all.reduce((s, i) => s + i.open, 0) !== c) return done("open", 0, ["invoice_in_text", out.doc], ["balance_differs"]);
        out.parts = all.map((i) => partOf(i, Math.abs(i.open), i.open > 0 ? "pay" : "ref"));
        return done("pay", 3, ["invoice_in_text", out.doc], ["amount_equal"]);
      }
      const total = open.reduce((s, i) => s + i.open, 0);
      /* a number without letters can be a customer or contract number: then amount or name has to fit as well */
      if (total !== c && open.every((i) => /^\d+$/.test(same(i.id))) && !open.some((i) => nameScore(i.cust, hay) >= 0.5)) return done("open", 0, ["number_only", out.doc]);
      if (total === c) {
        out.parts = open.map((i) => partOf(i, Math.abs(i.open), c > 0 ? "pay" : "ref"));
        return done("pay", 3, ["invoice_in_text", out.doc], ["amount_equal"]);
      }
      if (c > 0 && open.length === 1) {
        const i = open[0], missing = i.open - c;
        if (row.orig !== null && row.orig !== undefined) { out.parts = [partOf(i, c)]; return done("pay", 1, ["invoice_in_text", i.id], ["converted_differs", Math.abs(missing)]); }
        if (missing > 0 && missing <= Math.floor(i.gross * book.discount) && i.paid === 0) {
          out.parts = [partOf(i, c), partOf(i, missing, "disc")];
          return done("pay", 2, ["invoice_in_text", i.id], ["discount", missing]);
        }
        out.parts = [partOf(i, c)];
        return missing > 0 ? done("pay", 2, ["invoice_in_text", i.id], ["partial", missing]) : done("pay", 1, ["invoice_in_text", i.id], ["overpaid", -missing]);
      }
      if (c > 0) {                                             // collective payment that does not match: oldest invoice first
        let rest = c;
        for (const i of [...open].sort((a, b) => (a.date < b.date ? -1 : a.date > b.date ? 1 : 0))) { const p = Math.min(rest, i.open); if (p > 0) { out.parts.push(partOf(i, p)); rest -= p; } }
        if (rest > 0) out.parts[out.parts.length - 1].amt += rest;
        return done("pay", 1, ["invoice_in_text", out.doc], rest > 0 ? ["overpaid", rest] : ["partial", total - c]);
      }
      out.parts = [partOf(open[0], -c, "ref")];
      return done("pay", 1, ["invoice_in_text", open[0].id], ["amount_differs"]);
    }

    function withoutNumber() {
    /* ---- movements without effect on the result */
    if (WORDS.transfer.test(hay)) { out.kind = KIND.transfer; return done("cash", 1, ["keyword"]); }
    if (WORDS.privIn.test(hay) && c > 0) { out.kind = KIND.privIn; return done("cash", 2, ["keyword"]); }
    if (WORDS.privOut.test(hay) && c < 0) { out.kind = KIND.privOut; return done("cash", 2, ["keyword"]); }
    if (WORDS.tax.test(hay)) { out.kind = c < 0 ? KIND.taxOut : KIND.taxIn; return done("cash", 2, ["keyword"]); }

    const due = book.expByAmount.get(-c), byReference = due ? due.reference(key(hay)) : null;

    /* ---- amount only */
    const bills = book.byAmount.get(c), equal = bills && !byReference ? bills.best(hay) : [];
    if (equal.length) {
      const best = equal[0], unique = equal.length === 1 || best.s > equal[1].s;
      if (best.s >= 0.5 && unique) {
        out.parts = [partOf(best.i, Math.abs(c), c > 0 ? "pay" : "ref")]; out.doc = best.i.id; out.party = best.i.cust;
        return done("pay", 2, ["amount_equal"], ["customer_name", best.i.cust]);
      }
      if (c > 0) return done("open", 0, ["amount_candidates", equal.map((x) => x.i.id).join(", ")]);
    }
    if (c !== 0) {                                              // c > 0: credit note of a supplier, recorded as a negative expense
      let hit = byReference, why = "reference_in_text";
      if (!hit) {
        const list = due ? due.best(hay) : [];
        if (list.length && list[0].s >= 0.5 && (list.length === 1 || list[0].s > list[1].s)) { hit = list[0].i; why = "supplier_name"; }
      }
      if (hit) { out.exp = hit.row; out.doc = hit.id; out.party = hit.supp || ""; return done("paid", why === "supplier_name" ? 2 : 3, ["amount_equal"], [why, hit.id]); }
    }
    if (WORDS.loan.test(hay)) { out.kind = c > 0 ? KIND.loanIn : KIND.loanOut; return done("open", 0, ["loan_split"]); }

    /* ---- category rule */
    if (row.cat) {
      const party = partyIn(c > 0 ? book.customers : book.suppliers, hay);
      if (party !== null) out.party = party;
      /* money back from a supplier lowers the expense; money back to a customer lowers the income */
      const k = book.categories, only = (a, b) => k && k[a].includes(row.cat) && !k[b].includes(row.cat);
      if (c > 0 && only("exp", "inc")) return done("exp", 1, ["rule", row.ruleNo], ["expense_refund"]);
      if (c < 0 && only("inc", "exp")) return done("inc", 1, ["rule", row.ruleNo], ["income_refund"]);
      return done(c > 0 ? "inc" : "exp", row.rate === null ? 1 : 2, ["rule", row.ruleNo]);
    }
    return done("open", 0, ["nothing_found"]);
    }
  }

  /* After a proposal the open amount of the invoice shrinks, so a second payment of the same file is not matched to a settled invoice */
  function reserve(p, book) {
    if (p.known || p.parts.length || p.exp) book.changes++;
    if (p.known) { const l = book.recorded.get(p.cents) || [], n = l.findIndex((e) => e.id === p.known.id && e.day === p.known.day); if (n >= 0) l.splice(n, 1); }
    for (const x of p.parts) {
      const i = book.invoices.get(same(x.inv));
      if (!i) continue;
      const list = book.byAmount.get(i.open);
      if (list) list.remove(i);
      const d = x.type === "ref" ? -x.amt : x.amt;
      i.paid += d; i.open -= d;
      if (i.open !== 0) putAmount(book.byAmount, i.open, i, custOf);
    }
    if (p.exp) { const l = book.expByAmount.get(-p.cents), e = l && l.withRow(p.exp); if (e) l.remove(e); }
  }

  /* ---------------------------------------------------------------- hints: recurring payments, outliers, dependency, missing payments */
  const median = (a) => { const b = [...a].sort((x, y) => x - y), n = b.length; return n ? (n % 2 ? b[(n - 1) / 2] : Math.round((b[n / 2 - 1] + b[n / 2]) / 2)) : 0; };
  const PERIODS = [["week", 7, 2], ["month", 30.4, 5], ["quarter", 91.3, 10], ["year", 365.2, 20]];

  function insights(rows) {
    const groups = new Map(), out = [];
    let income = 0, last = 0;
    const inBy = new Map();
    for (const r of rows) {
      if (r.cents === null || !r.date) continue;
      const day = dayNo(r.date), name = key(r.text).replace(/\d+/g, "") || "?";
      if (day > last) last = day;
      const k = (r.cents > 0 ? "+" : "-") + name;
      const g = groups.get(k);
      if (g) g.push({ day, amt: Math.abs(r.cents), r }); else groups.set(k, [{ day, amt: Math.abs(r.cents), r }]);
      if (r.cents > 0) { income += r.cents; const x = inBy.get(name) || { sum: 0, text: r.text }; x.sum += r.cents; inBy.set(name, x); }
    }
    for (const [k, g] of groups) {
      if (g.length < 3) continue;
      g.sort((a, b) => a.day - b.day);
      const mid = median(g.map((x) => x.amt)), text = g[0].r.text, dir = k[0] === "+" ? "in" : "out";
      if (g.length >= 5) for (const x of g) if (x.amt > 3 * mid && x.amt - mid >= 5000) out.push({ type: "unusual", text, dir, amount: x.amt, usual: mid, date: x.r.date, id: x.r.id_ });
      const gaps = g.slice(1).map((x, i) => x.day - g[i].day), gap = median(gaps);
      const p = PERIODS.find(([, days, tol]) => Math.abs(gap - days) <= tol);
      const steady = p && gaps.filter((x) => Math.abs(x - p[1]) <= p[2]).length >= gaps.length * 0.7 && g.filter((x) => Math.abs(x.amt - mid) <= mid * 0.15).length >= g.length * 0.7;
      if (!steady) continue;
      out.push({ type: "recurring", text, dir, period: p[0], amount: mid, count: g.length });
      const a = g[g.length - 1].amt, b = median(g.slice(0, -1).map((x) => x.amt));
      if (dir === "out" && a > b * 1.05 && a - b >= 100) out.push({ type: "rising", text, amount: a, usual: b, date: g[g.length - 1].r.date });
      if (dir === "in" && last - g[g.length - 1].day > p[1] + p[2] + 5) out.push({ type: "missing", text, period: p[0], amount: mid, date: g[g.length - 1].r.date });
    }
    for (const x of inBy.values()) if (income > 0 && inBy.size > 2 && x.sum > income * 0.4) out.push({ type: "dependency", text: x.text, share: Math.round((x.sum / income) * 1000) / 10 });
    const order = { missing: 0, unusual: 1, rising: 2, dependency: 3, recurring: 4 };
    return out.sort((a, b) => order[a.type] - order[b.type] || (b.amount || 0) - (a.amount || 0)).slice(0, 60);
  }

  /* An invoice number typed by the user: exactly as in the workbook, otherwise the only one that differs in separators */
  function invoiceOf(list, typed) {
    const exact = list.find((i) => same(i.id) === same(typed));
    if (exact) return exact;
    const loose = key(typed) ? list.filter((i) => key(i.id) === key(typed)) : [];
    return loose.length === 1 ? loose[0] : null;
  }

  const M = { SameAmount, invoiceOf, same, mustAsk, buildBook, propose, reserve, findInvoices, nameScore, insights, taxOf, cents, key, KIND };
  if (typeof module !== "undefined" && module.exports) module.exports = M;
  else root.OptiMatch = M;
})(typeof self !== "undefined" ? self : this);
