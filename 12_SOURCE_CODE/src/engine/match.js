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
    transfer: /\bUMBUCHUNG\b|\bÜBERTRAG\b|\bUEBERTRAG\b|\bINTERNAL TRANSFER\b|\bOWN ACCOUNT\b/,
    privIn: /PRIVATEINLAGE|PRIVATE CONTRIBUTION|OWNER CONTRIBUTION/, privOut: /PRIVATENTNAHME|PRIVATE WITHDRAWAL|OWNER WITHDRAWAL|OWNER DRAW/,
    tax: /\bFINANZAMT\b|\bFINANZKASSE\b|\bSTEUERKASSE\b|\bTAX OFFICE\b|\bHMRC\b|\bIRS\b/,
    loan: /\bDARLEHEN\b|\bTILGUNG\b|\bLOAN REPAYMENT\b/,
  };
  /* position in the KINDS list of the workbook generator (v6.py) */
  const KIND = { privIn: 0, privOut: 1, loanIn: 2, loanOut: 3, taxOut: 4, taxIn: 5, transfer: 6, other: 7 };

  /* Name similarity: share of the longer words of the customer name that occur in the bank text */
  const STOP = new Set(["GMBH", "UG", "AG", "KG", "OHG", "GBR", "EK", "INC", "LLC", "LTD", "CO", "UND", "AND", "DER", "DIE", "THE"]);
  function nameScore(name, hay) {
    const words = up(name).split(/[^A-Z0-9ÄÖÜß]+/).filter((w) => w.length > 2 && !STOP.has(w));
    if (!words.length) return 0;
    return words.filter((w) => hay.includes(w)).length / words.length;
  }

  /* invoices: {id, type "inv"|"cn", date, cust, net, rate, canc}; payments: {inv, type "pay"|"ref"|"disc", amt, date, bank}
   * expenses: {row, id, date, supp, desc, net, rate, gross, ref, due, paid}; all amounts in minor units */
  function buildBook(data) {
    const invoices = new Map(), byAmount = new Map(), refs = new Set(), expByAmount = new Map(), expenseKeys = new Map();
    for (const i of data.invoices) {
      const k = key(i.id);
      if (!k || invoices.has(k)) continue;                    // the first occurrence counts, as in the workbook
      const net = i.type === "cn" ? -i.net : i.net;
      invoices.set(k, { ...i, gross: i.canc ? 0 : net + taxOf(net, i.rate), paid: 0, open: 0, last: "" });
    }
    for (const p of data.payments) {
      if (p.bank) refs.add(p.bank);
      const i = invoices.get(key(p.inv));
      if (i) i.paid += p.type === "ref" ? -p.amt : p.amt;
    }
    for (const i of invoices.values()) {
      i.open = i.canc ? 0 : i.gross - i.paid;
      if (i.open !== 0 && !i.canc) { const l = byAmount.get(i.open); if (l) l.push(i); else byAmount.set(i.open, [i]); }
    }
    for (const e of data.expenses) {
      if (e.bank) refs.add(e.bank);
      if (e.paid || !e.gross) continue;
      const l = expByAmount.get(e.gross);
      if (l) l.push(e); else expByAmount.set(e.gross, [e]);
      for (const r of [e.ref, e.id]) if (key(r).length >= 4) expenseKeys.set(key(r), e);
    }
    return { invoices, byAmount, expByAmount, expenseKeys, refs, customers: data.customers || [], suppliers: data.suppliers || [],
      ownAccounts: new Set((data.ownAccounts || []).map(key).filter(Boolean)), discount: data.discount === undefined ? 0.03 : data.discount, used: new Map() };
  }

  /* Invoice numbers written in the text. "RE-2026-0012", "RE 2026 0012" and "RE20260012" are the same number. */
  function findInvoices(text, book) {
    const parts = up(text).split(/[^A-Z0-9ÄÖÜß]+/).filter(Boolean), found = [], seen = new Set();
    for (let i = 0; i < parts.length; i++) {
      let joined = "";
      for (let n = 0; n < 5 && i + n < parts.length; n++) {
        joined += parts[i + n];
        const hit = joined.length >= 3 && /\d/.test(joined) ? book.invoices.get(joined) : undefined;
        if (hit && !seen.has(joined)) { seen.add(joined); found.push(hit); }
      }
    }
    return found;
  }

  const partOf = (i, amt, type) => ({ inv: i.id, amt, type: type || "pay" });

  /* row: engine row; -> {post, parts, kind, exp, cat, rate, doc, party, conf 0..3, reasons[]} ; post: pay inc exp paid cash skip open */
  function propose(row, book) {
    const hay = up(row.text) + " " + up(row.purpose), c = row.cents;
    const out = { post: "open", parts: [], kind: -1, exp: 0, cat: row.cat, rate: row.rate, doc: "", party: "", conf: 0, reasons: [] };
    const done = (post, conf, ...reasons) => { out.post = post; out.conf = conf; out.reasons.push(...reasons); return out; };
    if (row.iban && book.ownAccounts.has(key(row.iban))) { out.kind = KIND.transfer; return done("cash", 3, ["own_account"]); }

    /* ---- invoices */
    const named = findInvoices(row.text + " " + row.purpose + " " + (row.e2e || ""), book).filter((i) => !i.canc);
    if (named.length) {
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
      const total = open.reduce((s, i) => s + i.open, 0);
      if (total === c) {
        out.parts = open.map((i) => partOf(i, Math.abs(i.open), c > 0 ? "pay" : "ref"));
        return done("pay", 3, ["invoice_in_text", out.doc], ["amount_equal"]);
      }
      if (c > 0 && open.length === 1) {
        const i = open[0], missing = i.open - c;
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

    /* ---- movements without effect on the result */
    if (WORDS.transfer.test(hay)) { out.kind = KIND.transfer; return done("cash", 1, ["keyword"]); }
    if (WORDS.privIn.test(hay) && c > 0) { out.kind = KIND.privIn; return done("cash", 2, ["keyword"]); }
    if (WORDS.privOut.test(hay) && c < 0) { out.kind = KIND.privOut; return done("cash", 2, ["keyword"]); }
    if (WORDS.tax.test(hay)) { out.kind = c < 0 ? KIND.taxOut : KIND.taxIn; return done("cash", 2, ["keyword"]); }

    /* ---- amount only */
    const same = (book.byAmount.get(c) || []).map((i) => ({ i, s: nameScore(i.cust, hay) })).sort((a, b) => b.s - a.s);
    if (same.length) {
      const best = same[0], unique = same.length === 1 || best.s > same[1].s;
      if (best.s >= 0.5 && unique) {
        out.parts = [partOf(best.i, Math.abs(c), c > 0 ? "pay" : "ref")]; out.doc = best.i.id; out.party = best.i.cust;
        return done("pay", 2, ["amount_equal"], ["customer_name", best.i.cust]);
      }
      if (c > 0 && !row.cat) return done("open", 0, ["amount_candidates", same.slice(0, 3).map((x) => x.i.id).join(", ")]);
    }
    if (c < 0) {
      let hit = null, why = "";
      for (const [k, e] of book.expenseKeys) if (e.gross === -c && key(hay).includes(k)) { hit = e; why = "reference_in_text"; break; }
      if (!hit) {
        const list = (book.expByAmount.get(-c) || []).map((e) => ({ e, s: nameScore(e.supp || e.desc, hay) })).sort((a, b) => b.s - a.s);
        if (list.length && list[0].s >= 0.5 && (list.length === 1 || list[0].s > list[1].s)) { hit = list[0].e; why = "supplier_name"; }
      }
      if (hit) { out.exp = hit.row; out.doc = hit.id; out.party = hit.supp || ""; return done("paid", why === "supplier_name" ? 2 : 3, ["amount_equal"], [why, hit.id]); }
    }
    if (WORDS.loan.test(hay)) { out.kind = c > 0 ? KIND.loanIn : KIND.loanOut; return done("open", 0, ["loan_split"]); }

    /* ---- category rule */
    if (row.cat) {
      const list = c > 0 ? book.customers : book.suppliers;
      for (const n of list) if (nameScore(n, hay) === 1) { out.party = n; break; }
      return done(c > 0 ? "inc" : "exp", row.rate === null ? 1 : 2, ["rule", row.ruleNo]);
    }
    return done("open", 0, ["nothing_found"]);
  }

  /* After a proposal the open amount of the invoice shrinks, so a second payment of the same file is not matched to a settled invoice */
  function reserve(p, book) {
    for (const x of p.parts) {
      const i = book.invoices.get(key(x.inv));
      if (!i) continue;
      const list = book.byAmount.get(i.open);
      if (list) { const n = list.indexOf(i); if (n >= 0) list.splice(n, 1); }
      const d = x.type === "ref" ? -x.amt : x.amt;
      i.paid += d; i.open -= d;
      if (i.open !== 0) { const l = book.byAmount.get(i.open); if (l) l.push(i); else book.byAmount.set(i.open, [i]); }
    }
    if (p.exp) for (const [amt, l] of book.expByAmount) { const n = l.findIndex((e) => e.row === p.exp); if (n >= 0) { const e = l.splice(n, 1)[0]; for (const [k, v] of book.expenseKeys) if (v === e) book.expenseKeys.delete(k); if (!l.length) book.expByAmount.delete(amt); break; } }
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

  const M = { buildBook, propose, reserve, findInvoices, nameScore, insights, taxOf, cents, key, KIND };
  if (typeof module !== "undefined" && module.exports) module.exports = M;
  else root.OptiMatch = M;
})(typeof self !== "undefined" ? self : this);
