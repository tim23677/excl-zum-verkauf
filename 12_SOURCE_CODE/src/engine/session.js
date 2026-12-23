/* State of one import session: files, rows, decisions, undo, link to a workbook, takeover.
 * Runs inside a Web Worker (or directly in Node for tests). Nothing is stored outside memory. */
(function (root) {
  "use strict";
  const node = typeof module !== "undefined" && module.exports;
  const P = node ? require("./parse.js") : root.OptiParse;
  const E = node ? require("./engine.js") : root.OptivanceEngine;
  const M = node ? require("./match.js") : root.OptiMatch;
  const Z = node ? require("./xlsx.js") : root.OptiXlsx;
  const X = node ? require("./export.js") : root.OptivanceExport;

  const EDITABLE = ["take", "cat", "rate", "net", "codes", "status", "post", "parts", "kind", "exp", "doc", "party", "conf", "reasons", "manual", "asked", "known"];
  const problem = (code, detail) => new Z.FileProblem(code, detail);

  const volumeOf = (rows) => { let n = 0; for (const r of rows) n += Math.abs(r.cents); return n; };
  const NONE = Object.freeze([]);                 // one shared empty list instead of several per row

  /* amount above the open balance that the user was asked about */
  const surplus = (r, i) => { const x = r.reasons.find((y) => y[0] === "overpaid"); return x ? x[1] : r.reasons.some((y) => y[0] === "amount_differs") ? Math.max(0, r.parts[0].amt - Math.abs(i.open)) : 0; };

  function newRow(r, id, file) {
    /* 1 = take over, 0 = leave out, 2 = the user has to decide */
    const ask = r.codes.includes("dup_possible") || r.codes.includes("id_conflict") || r.codes.includes("date_ambiguous");
    return Object.assign(r, { id_: id, file, take: r.status === "error" || r.status === "dup" ? 0 : ask ? 2 : 1, post: "open", parts: NONE, kind: -1, exp: 0, doc: "", party: "", conf: 0, reasons: NONE, manual: 0, asked: false, known: null });
  }

  class Session {
    constructor(schema) {
      this.schema = schema;
      this.settings = { baseCurrency: "EUR", rules: [], symbolMap: {}, rates: {}, maxRate: 0.3 };
      this.book = null;
      this.reset();
    }
    reset() { this.files = []; this.rows = []; this.undoList = []; this.redoList = []; this.view = null; return this.summary(); }

    /* ---------------------------------------------------------------- files */
    knownRows() {
      const known = this.book ? this.book.known.slice() : [];
      for (const r of this.rows) if (r.status !== "error" && r.status !== "dup") known.push({ account: r.account, date: r.date, cents: r.cents, text: r.text, purpose: r.purpose, id: r.id, e2e: r.e2e, ref: r.ref, row_: r.id_ });
      return known;
    }
    addFile(name, bytes, opts, onProgress) {
      const known = this.knownRows(), used = this.rows.filter((r) => r.status === "ok" || r.status === "review");
      const o = { ...this.settings, ...(opts || {}), known, maxRows: E.MAX_ROWS - (this.book ? this.book.bankRows : 0) - used.length, maxSum: Math.max(0, E.MAX_SUM - volumeOf(used) - (this.book ? volumeOf(this.book.known) : 0)), onProgress };
      const res = E.run(bytes, o);
      if (res.error) {
        const header = res.error === "no_header" ? this.header(bytes, opts) : null;
        return header && !/[^\s;,\t"\ufeff]/.test(P.decode(bytes).text) ? { error: "file_empty", header: null } : { error: res.error, header };
      }
      const index = this.files.length, base = this.rows.length;
      const rows = res.rows;
      res.rows = null;
      this.files.push({ name, bytes, opts: opts || {}, info: res });
      for (let i = 0; i < rows.length; i++) {
        const r = newRow(rows[i], base + i, index);
        if (r.dupOf && r.dupOf.known !== undefined) { const k = known[r.dupOf.known]; r.dupOf = k.row_ !== undefined ? { row: k.row_ } : { sheet: k.line_ }; }
        this.rows.push(r);
      }
      if (this.book) this.matchAll(base);
      this.view = null;
      return { file: index, summary: this.summary() };
    }
    /* Columns of the first records, for the manual mapping */
    header(bytes, opts, found) {
      const s = E.decode(bytes.subarray(0, 262144), true).text || "", d = (opts && opts.delimiter) || E.detectDelimiter(s), recs = [];
      E.parseCSV(s, d, (cells) => { recs.push(cells); return recs.length < 30; });
      let row = recs.findIndex((c) => c.filter((x) => x.trim() !== "").length > 1);
      if (row < 0) row = 0;
      if (found !== undefined && found >= 0 && found < recs.length) row = found;
      return { delimiter: d, row, cells: (recs[row] || []).map((c) => c.slice(0, 60)), sample: (recs[row + 1] || []).map((c) => c.slice(0, 60)) };
    }
    headerOf(index) { const f = this.files[index]; return f ? this.header(f.bytes, f.opts, f.info.headerRow) : null; }
    /* Read all files again, e.g. after a change of format, currency or mapping. Decisions of the user are discarded. */
    reprocess(index, opts, onProgress) {
      const list = this.files.map((f, i) => ({ name: f.name, bytes: f.bytes, opts: i === index ? opts : f.opts }));
      const before = [this.files, this.rows];
      this.reset();
      for (const f of list) {
        const r = this.addFile(f.name, f.bytes, f.opts, onProgress);
        if (r.error) { [this.files, this.rows] = before; return r; }
      }
      return { file: index, summary: this.summary() };
    }
    removeFile(index) {
      const list = this.files.filter((_, i) => i !== index);
      this.reset();
      for (const f of list) this.addFile(f.name, f.bytes, f.opts);
      return this.summary();
    }
    configure(patch) { Object.assign(this.settings, patch); return this.settings; }

    /* New rules: rows changed by hand keep their category */
    setRules(rules) {
      this.settings.rules = rules;
      const prepared = E.prepareRules(this.settings);
      for (const r of this.rows) {
        if (r.status === "error" || r.manual & 1) continue;
        const bad = E.applyRule(r, r.text.toUpperCase() + " " + r.purpose.toUpperCase(), prepared);
        r.codes = r.codes.filter((c) => c !== "no_rule" && c !== "rate_invalid");
        if (!r.cat) r.codes.push("no_rule");
        if (bad) r.codes.push("rate_invalid");
        this.restate(r);
      }
      this.undoList = []; this.redoList = [];
      if (this.book) this.matchAll(0);
      return this.summary();
    }
    restate(r) { if (r.status === "ok" || r.status === "review") r.status = r.codes.length ? "review" : "ok"; }

    /* ---------------------------------------------------------------- view */
    query(q) {
      const words = (q.search || "").toUpperCase().split(/\s+/).filter(Boolean);
      const sig = JSON.stringify([q.status, q.search, q.account, q.file, q.dir, q.post, q.take, q.from, q.to, q.min, q.max, q.sort, q.desc]);
      if (!this.view || this.view.sig !== sig) {
        const hit = this.rows.filter((r) => {
          if (q.status && r.status !== q.status) return false;
          if (q.file !== undefined && q.file !== "" && r.file !== +q.file) return false;
          if (q.account && r.account !== q.account) return false;
          if (q.dir && !(q.dir === "in" ? r.cents > 0 : r.cents < 0)) return false;
          if (q.post && (r.post !== q.post || r.take === 0)) return false;
          if (q.take !== undefined && q.take !== "" && r.take !== +q.take) return false;
          if (q.from && (!r.date || r.date < q.from)) return false;
          if (q.to && (!r.date || r.date > q.to)) return false;
          if (q.min !== undefined && q.min !== null && !(Math.abs(r.cents) >= q.min)) return false;
          if (q.max !== undefined && q.max !== null && !(r.cents !== null && Math.abs(r.cents) <= q.max)) return false;
          if (words.length) {
            const hay = (r.text + " " + r.purpose + " " + r.cat + " " + r.doc + " " + r.id + " " + (r.raw || "") + " " + (r.cents === null ? "" : (r.cents / 100).toFixed(2) + " " + (r.cents / 100).toFixed(2).replace(".", ","))).toUpperCase();
            if (!words.every((w) => hay.includes(w))) return false;
          }
          return true;
        });
        if (q.sort) {
          const f = q.sort, sign = q.desc ? -1 : 1, val = (r) => { const v = r[f]; return v === null || v === undefined ? "" : v; };
          hit.sort((a, b) => { const x = val(a), y = val(b); if (x === y) return a.id_ - b.id_; if (x === "") return 1; if (y === "") return -1; return x < y ? -sign : sign; });
        }
        let sum = 0;
        for (const r of hit) if (r.cents !== null && r.status !== "error") sum += r.cents;
        this.view = { sig, ids: hit.map((r) => r.id_), sum };
      }
      const from = q.offset || 0;
      return { total: this.view.ids.length, sum: this.view.sum, rows: this.view.ids.slice(from, from + (q.limit || 100)).map((i) => this.dto(this.rows[i])) };
    }
    dto(r) {
      const d = r.dupOf, o = { ...r, fileName: this.files[r.file] ? this.files[r.file].name : "" };
      if (d && d.row !== undefined) o.dupOf = { line: this.rows[d.row].line, file: this.files[this.rows[d.row].file].name };
      return o;
    }
    idsOfView(q) { this.query({ ...q, limit: 1 }); return this.view.ids; }

    summary() {
      const s = { files: [], accounts: Object.create(null), read: 0, ok: 0, review: 0, error: 0, dup: 0, undecided: 0, taken: 0, skipped: 0, income: 0, expense: 0, posts: {}, canUndo: this.undoList ? this.undoList.length > 0 : false, canRedo: this.redoList ? this.redoList.length > 0 : false, linked: !!this.book, codes: {}, currencyNeeds: { symbols: [], codes: [] } };
      const symbols = new Set(), codes = new Set();
      for (const f of this.files || []) s.files.push({ name: f.name, size: f.bytes.length, opts: f.opts, ...f.info, now: { ok: 0, review: 0, error: 0, dup: 0 } });
      for (const r of this.rows || []) {
        s.read++; s[r.status]++; if (s.files[r.file]) s.files[r.file].now[r.status]++;
        for (const c of r.codes) s.codes[c] = (s.codes[c] || 0) + 1;
        if (r.status === "error") { if (r.codes.includes("currency")) codes.add(r.cur); else if (r.codes.includes("currency_ambiguous")) for (const x of ["$", "¥", "kr"]) if (r.amb === x) symbols.add(x); }
        const a = (s.accounts[r.account] = s.accounts[r.account] || { rows: 0, in: 0, out: 0 });
        a.rows++;
        if (r.status === "error") continue;
        if (r.take === 2) s.undecided++; else if (r.take === 1) {
          s.taken++;
          if (r.cents > 0) { s.income += r.cents; a.in += r.cents; } else { s.expense -= r.cents; a.out -= r.cents; }
          const p = (s.posts[r.post] = s.posts[r.post] || { n: 0, sum: 0, sure: 0 });
          p.n++; p.sum += r.cents; if (r.conf >= 3) p.sure++;
        } else if (r.status !== "dup") s.skipped++;
      }
      s.currencyNeeds = { symbols: [...symbols], codes: [...codes] };
      return s;
    }
    insights() { return M.insights(this.rows.filter((r) => r.take !== 0 && r.status !== "error")); }

    /* ---------------------------------------------------------------- editing with undo */
    edit(ids, patch) {
      if (patch.post === "pay" && !(this.book && M.invoiceOf(this.book.data.invoices, patch.invoice || ""))) throw problem("invoice_unknown", patch.invoice || "");
      if (patch.rate !== undefined && patch.rate !== null && !(typeof patch.rate === "number" && patch.rate >= 0 && patch.rate <= this.settings.maxRate)) throw problem("rate_invalid");
      const before = [];
      for (const id of ids) {
        const r = this.rows[id];
        if (!r || r.status === "error") continue;
        const old = { id };
        for (const f of EDITABLE) old[f] = r[f];
        before.push(old);
        if (patch.take !== undefined) { r.take = patch.take; r.asked = false; }        // from now on the decision of the user counts
        if (patch.cat !== undefined) { r.cat = patch.cat; r.manual |= 1; r.codes = r.codes.filter((c) => c !== "no_rule"); if (!r.cat) r.codes = r.codes.concat("no_rule"); }
        if (patch.rate !== undefined) {
          const v = patch.rate;
          r.rate = v; r.net = v === null ? null : E.netOf(Math.abs(r.cents), v); r.manual |= 1;
          r.codes = r.codes.filter((c) => c !== "rate_invalid");
        }
        if (patch.post !== undefined) this.setPost(r, patch);
        else if ((patch.cat || (patch.rate !== undefined && patch.rate !== null)) && r.post === "open" && r.cat) { r.post = r.cents > 0 ? "inc" : "exp"; r.conf = 3; r.reasons = [["by_hand"]]; r.manual |= 2; }
        this.restate(r);
      }
      if (before.length) { this.undoList.push(before); if (this.undoList.length > 200) this.undoList.shift(); this.redoList = []; }
      this.view = patch.keepView ? this.view : null;
      this.checkUse();
      return this.summary();
    }
    setPost(r, p) {
      r.manual |= 2; r.post = p.post; r.conf = 3; r.reasons = [["by_hand"]]; r.parts = []; r.kind = -1; r.exp = 0; r.doc = "";
      if (p.post === "pay") {
        const inv = M.invoiceOf(this.book.data.invoices, p.invoice);
        r.parts = [{ inv: inv.id, amt: Math.abs(r.cents), type: r.cents > 0 ? "pay" : "ref" }]; r.doc = inv.id; r.party = inv.cust || "";
      } else if (p.post === "cash") r.kind = p.kind;
      if (p.post === "pay" || p.post === "cash") r.codes = r.codes.filter((c) => c !== "no_rule");
      if (r.take === 2) r.take = 1;
    }
    swap(from, to) {
      const set = from.pop();
      if (!set) return this.summary();
      const back = [];
      for (const old of set) { const r = this.rows[old.id], now = { id: old.id }; for (const f of EDITABLE) { now[f] = r[f]; r[f] = old[f]; } back.push(now); }
      to.push(back);
      this.view = null;
      this.checkUse();
      return this.summary();
    }
    /* An invoice or expense that another transaction of this session has already settled: only an assignment by hand may use it again.
     * Without this check a row that was left out and taken back later would settle it a second time. */
    checkUse() {
      const b = this.book, list = [];
      for (const r of this.rows) {
        if (r.codes.includes("used_twice")) { r.codes = r.codes.filter((c) => c !== "used_twice"); this.restate(r); }
        if (b && r.take !== 0 && r.status !== "error" && (r.post === "pay" || r.post === "paid")) list.push(r);
      }
      if (!list.length) return;
      list.sort((x, y) => (x.date < y.date ? -1 : x.date > y.date ? 1 : x.id_ - y.id_));
      b.start = b.start || M.buildBook(b.data).invoices;
      const refuse = (r) => { r.codes = r.codes.concat("used_twice"); this.restate(r); }, docs = new Map(), expenses = new Set();
      for (const r of list) {
        if (r.post === "paid") { if (expenses.has(r.exp)) refuse(r); else expenses.add(r.exp); continue; }
        r.parts.forEach((p, n) => {
          const i = b.start.get(M.same(p.inv));
          if (!i) return;
          const d = docs.get(i) || { sign: i.gross < 0 ? -1 : 1, rest: i.open, over: 0, rows: [] };
          docs.set(i, d);
          d.rest -= p.type === "ref" ? -p.amt : p.amt;
          if (d.rows[d.rows.length - 1] !== r) d.rows.push(r);
          /* a surplus that the user has confirmed is allowed once, with exactly this amount */
          if (n === r.parts.length - 1) d.over += surplus(r, i);
        });
      }
      /* The balance after all transactions counts, not their order: files begin with the oldest or the newest entry */
      for (const [i, d] of docs) while (d.sign * d.rest < Math.min(0, d.sign * i.open) - d.over) {
        const settles = (r) => r.parts.some((p) => b.start.get(M.same(p.inv)) === i && (p.type === "ref" ? -1 : 1) === d.sign);
        const r = d.rows.length > 1 ? d.rows.findLast((x) => !(x.manual & 2) && settles(x)) : undefined;
        if (!r) break;
        refuse(r);
        r.parts.forEach((p, n) => {
          const j = b.start.get(M.same(p.inv)), o = docs.get(j);
          if (!o) return;
          o.rest += p.type === "ref" ? -p.amt : p.amt;
          o.rows = o.rows.filter((x) => x !== r);
          if (n === r.parts.length - 1) o.over -= surplus(r, j);
        });
      }
    }
    undo() { return this.swap(this.undoList, this.redoList); }
    redo() { return this.swap(this.redoList, this.undoList); }

    /* ---------------------------------------------------------------- workbook */
    col(table, key, names) {
      const t = this.schema.tables[table].cols[key];
      return names.find((n) => n === t.de || n === t.en);
    }
    async readTable(wb, name) {
      if (!wb.tables.has(name)) return [];
      const heads = wb.tables.get(name).columns.map((c) => c.name), map = Object.create(null);
      for (const k of Object.keys(this.schema.tables[name].cols)) { const h = this.col(name, k, heads); if (h !== undefined) map[h] = k; }
      const out = [];
      for (const r of await wb.tableRows(name)) {
        if (r.empty) continue;
        const o = { row: r.row };
        for (const [h, v] of Object.entries(r.values)) if (map[h]) o[map[h]] = v;
        out.push(o);
      }
      return out;
    }

    /* audit: only for the check after writing: {bank(values, row), tables(workbook)}; formulas may then still be without a result */
    async linkWorkbook(name, bytes, audit) {
      const S = this.schema, wb = await Z.Workbook.open(bytes, S, !!audit);
      if (audit) await audit.tables(wb);
      const cents = (v) => { const c = M.cents(v); if (Math.abs(c) > E.MAX_SUM) throw problem("amount_range", String(v)); return c; };          // beyond this limit Excel itself has lost the cents
      const lang = wb.sheets.has(S.sheets.set.de) ? "de" : wb.sheets.has(S.sheets.set.en) ? "en" : null;
      if (!lang) throw problem("not_our_workbook");
      if (!wb.tables.has("tblInv")) throw problem("edition_without_bank");
      if (!wb.tables.has("tblCash")) throw problem("old_version");
      const words = S.words[lang], num = (v) => (typeof v === "number" ? v : 0), iso = (v) => (typeof v === "number" && v > 0 ? Z.isoOf(v) : null);
      const [inv, pay, exp, cust, supp, rules, catInc, catExp, rates, methods, income, cash] = await Promise.all(
        ["tblInv", "tblPay", "tblExp", "tblCust", "tblSupp", "tblRule", "tblCatInc", "tblCatExp", "tblRate", "tblMethod", "tblInc", "tblCash"].map((t) => this.readTable(wb, t)));
      const typeOf = Object.assign(Object.create(null), { [words.p_pay]: "pay", [words.p_ref]: "ref", [words.p_disc]: "disc" });
      const set = await wb.cells(S.sheets.set[lang]), cell = (a) => { const c = set.get(a); if (c && c.f && c.v === null) throw problem("not_calculated", S.sheets.set[lang] + "!" + a); return c ? c.v : null; };
      const data = {
        invoices: inv.map((i) => ({ id: String(i.id === undefined ? "" : i.id), raw: i.id, type: i.type === words.t_cn ? "cn" : "inv", date: iso(i.date) || "", cust: String(i.cust || ""), net: cents(i.net), rate: num(i.rate), canc: i.canc === words.yes || iso(i.date) === null })),
        payments: pay.map((p) => ({ inv: String(p.inv === undefined ? "" : p.inv), type: typeOf[p.type] || "disc", amt: typeOf[p.type] ? cents(p.amt) : 0, bank: String(p.bank || "") })),
        expenses: exp.map((e) => { const net = cents(e.net); return { row: e.row, id: String(e.id === undefined ? "" : e.id), supp: String(e.supp || ""), desc: String(e.desc || ""), ref: String(e.ref === undefined ? "" : e.ref), bank: String(e.bank || ""), paid: typeof e.paid === "number", gross: typeof e.gin === "number" ? cents(e.gin) : net + M.taxOf(net, num(e.rate)) }; }),
        customers: cust.map((x) => String(x.name || "")).filter(Boolean), suppliers: supp.map((x) => String(x.name || "")).filter(Boolean),
      };
      data.categories = { inc: catInc.map((x) => String(x.cat || "")), exp: catExp.map((x) => String(x.cat || "")) };
      const grossOf = (e) => (typeof e.gin === "number" ? cents(e.gin) : cents(e.net) + M.taxOf(cents(e.net), num(e.rate))), own = (r) => !/^IMP-/.test(String(r.bank || ""));
      data.recorded = [
        ...pay.filter((p) => own(p) && typeOf[p.type] !== "disc").map((p) => ({ id: String(p.id || p.inv || ""), inv: String(p.inv === undefined ? "" : p.inv), date: iso(p.date), cents: typeOf[p.type] === "ref" ? -cents(p.amt) : cents(p.amt) })),
        ...income.filter(own).map((e) => ({ id: String(e.id || e.desc || ""), date: iso(e.date), cents: grossOf(e) })),
        ...exp.filter((e) => own(e) && typeof e.paid === "number").map((e) => ({ id: String(e.id || e.desc || ""), date: iso(e.paid), cents: -grossOf(e) })),
        ...cash.filter(own).map((e) => ({ id: String(e.id || e.desc || ""), date: iso(e.date), cents: cents(e.amt) })),
      ];
      /* bank rows that are already in the workbook */
      const cols = S.bank, known = [], sheet = S.sheets.bdata[lang];
      let ix = null, maxRef = 0;
      const seeRef = (v) => { const m = /^IMP-(\d+)/.exec(String(v || "")); if (m) maxRef = Math.max(maxRef, +m[1]); };
      for (const list of [pay, exp, income, cash]) for (const r of list) { seeRef(r.bank); seeRef(r.id); }
      let positions = null, bankFilled = 0;
      const list = await wb.readList(sheet, S.bankHeaderRow, (v, r) => {
        if (!ix) return;
        bankFilled++;
        if (audit) { audit.bank(v, r); return; }
        const get = (k) => (ix[k] === undefined || v[ix[k]] === undefined ? "" : v[ix[k]]);
        const d = get("date"), a = get("amt");
        seeRef(get("ref"));
        if (typeof d === "number" && typeof a === "number") known.push({ account: X.plainText(get("account")), date: Z.isoOf(d), cents: cents(a), text: X.plainText(get("text")), purpose: X.plainText(get("purpose")), id: X.plainText(get("txid")), e2e: X.plainText(get("e2e")), ref: X.plainText(get("bankref")), line_: r });
      }, (headers) => {
        positions = {};
        cols.forEach((c) => { const n = headers.findIndex((h) => h === c.de || h === c.en); if (n >= 0) positions[c.key] = n; });
        ix = positions;
      });
      if (!positions || cols.some((c) => positions[c.key] === undefined)) throw problem("bank_columns");
      this.book = { name, bytes, lang, words, data, known, bankFilled, bankRows: Math.max(0, list.last - S.bankHeaderRow), lastBankRow: list.last, positions, width: list.headers.length, nextRef: maxRef + 1,
        currency: String(cell("B6") || "EUR").toUpperCase(), company: String(cell("B5") || ""), maxRate: typeof cell("E6") === "number" ? cell("E6") : 0.3,
        catInc: catInc.map((x) => String(x.cat || "")).filter(Boolean), catExp: catExp.map((x) => String(x.cat || "")).filter(Boolean),
        rates: rates.map((x) => x.rate).filter((x) => typeof x === "number"), method: methods.length ? String(methods[0].m || "") : "" };
      this.settings.baseCurrency = this.book.currency;
      this.settings.maxRate = this.book.maxRate;
      const scope = new Map([[words.income, "in"], [words.expense, "out"]]);
      const bookRules = rules.filter((r) => r.kw).map((r) => ({ kw: String(r.kw), scope: scope.get(r.scope) || "both", cat: String(r.cat || ""), rate: typeof r.rate === "number" ? r.rate : null }));
      const opts = this.files.map((f) => ({ name: f.name, bytes: f.bytes, opts: f.opts }));
      if (bookRules.length) this.settings.rules = bookRules;
      this.reset();
      for (const f of opts) this.addFile(f.name, f.bytes, f.opts);
      return { book: this.bookInfo(), rules: bookRules, summary: this.summary() };
    }
    bookInfo() {
      const b = this.book;
      if (!b) return null;
      const open = M.buildBook(b.data);
      const list = [...open.invoices.values()].filter((i) => i.open !== 0).map((i) => ({ id: i.id, cust: i.cust, open: i.open, date: i.date }));
      return { name: b.name, lang: b.lang, company: b.company, currency: b.currency, catInc: b.catInc, catExp: b.catExp, rates: b.rates, maxRate: b.maxRate, invoices: list, kinds: b.words.kinds, bankRows: b.bankRows,
        capacity: E.MAX_ROWS, openExpenses: b.data.expenses.filter((e) => !e.paid && e.gross).length };
    }
    /* Without the workbook its rows no longer count as known, so the files are checked again */
    unlink() {
      const list = this.files;
      this.book = null;
      this.reset();
      for (const f of list) this.addFile(f.name, f.bytes, f.opts);
      return this.summary();
    }

    /* Proposals for all rows from index `from`, in order of date, certain ones first, so that invoices are not used twice */
    matchAll(from) {
      const own = Object.keys(this.summary().accounts);
      const book = M.buildBook({ ...this.book.data, ownAccounts: own });
      for (const r of this.rows) if (r.status !== "error" && (r.id_ < from || r.manual & 2 || r.status === "dup" || r.take === 0)) {
        if (r.take !== 0) M.reserve(r, book); else if (r.known) M.reserve({ parts: [], exp: 0, known: r.known, cents: r.cents }, book);      // left out, because the entry exists: that entry is explained
      }
      const all = this.rows.filter((r) => r.id_ >= from && r.status !== "error" && r.status !== "dup" && !(r.manual & 2)), idle = all.filter((r) => r.take === 0);
      const todo = all.filter((r) => r.take !== 0).sort((a, b) => (a.date < b.date ? -1 : a.date > b.date ? 1 : (a.cents < 0) === (b.cents < 0) ? a.id_ - b.id_ : a.cents < 0 ? -1 : 1));
      const later = [], state = [];
      for (const r of todo) { if (r.asked) { r.asked = false; r.take = 1; } const p = M.propose(r, book); Object.assign(r, pick(p)); if (p.conf >= 3) M.reserve(p, book); else { later.push(r); state.push(book.changes); } }
      /* a proposal has to be made again only if an invoice, expense or entry was used up in the meantime */
      for (let i = 0; i < later.length; i++) { const r = later[i]; let p = r; if (state[i] !== book.changes) { p = M.propose(r, book); Object.assign(r, pick(p)); } if (p.conf > 0 || p.known) M.reserve(p, book); if (r.take === 1 && M.mustAsk(p)) { r.take = 2; r.asked = true; } }      // plausible but not certain: the user decides
      for (const r of idle) { const known = r.known; Object.assign(r, pick(M.propose(r, book))); if (known) r.known = known; }          // left out: gets a proposal, but uses nothing up
      for (const r of all) {
        if (r.post === "open") continue;
        r.codes = r.codes.filter((c) => c !== "no_rule" || r.post === "inc" || r.post === "exp");
        this.restate(r);
      }
      this.checkUse();
      this.view = null;
    }

    /* What will be written. Rows that are not complete are listed and stay "open" in the bank sheet. */
    plan() {
      const out = { pay: [], inc: [], exp: [], paid: [], cash: [], open: [], skip: [], incomplete: [], undecided: 0, sums: {} };
      for (const r of this.rows) {
        if (r.status === "error" || (r.status === "dup" && r.take !== 1)) continue;
        if (r.take === 2) { out.undecided++; continue; }
        let p = r.take === 0 ? "skip" : r.post;
        if ((p === "inc" || p === "exp") && (!r.cat || r.rate === null)) { out.incomplete.push(r.id_); p = "open"; }
        if ((p === "pay" && !r.parts.length) || (p === "cash" && r.kind < 0) || (p === "paid" && !r.exp) || ((p === "pay" || p === "paid") && r.codes.includes("used_twice"))) { out.incomplete.push(r.id_); p = "open"; }
        out[p].push(r);
        const s = (out.sums[p] = out.sums[p] || { n: 0, sum: 0 });
        s.n++; s.sum += r.cents;
      }
      return out;
    }
    planInfo() {
      const p = this.plan();
      return { sums: p.sums, undecided: p.undecided, incomplete: p.incomplete.length, incompleteIds: p.incomplete.slice(0, 1000), rows: ["pay", "inc", "exp", "paid", "cash", "open", "skip"].reduce((n, k) => n + p[k].length, 0),
        capacity: this.book ? E.MAX_ROWS - this.book.bankRows : E.MAX_ROWS };
    }

    /* Writes the approved plan into a copy of the workbook. Returns the new file and a protocol with control totals. */
    async takeover(onProgress) {
      const b = this.book, S = this.schema;
      if (!b) throw problem("no_workbook");
      const plan = this.plan();
      if (plan.undecided) throw problem("undecided", String(plan.undecided));
      const KINDS = ["pay", "inc", "exp", "paid", "cash", "open", "skip"], kindOf = new Uint8Array(this.rows.length);
      const all = [];
      KINDS.forEach((k, n) => { for (const r of plan[k]) { kindOf[r.id_] = n; all.push(r); } plan[k] = null; });
      all.sort((x, y) => (x.date < y.date ? -1 : x.date > y.date ? 1 : x.id_ - y.id_));
      if (!all.length) throw problem("nothing_to_do");
      if (b.bankRows + all.length > E.MAX_ROWS) throw problem("sheet_full", String(b.bankRows + all.length));
      let volume = volumeOf(b.known), bankTotal = 0;
      for (const r of all) { volume += Math.abs(r.cents); if (volume > E.MAX_SUM) throw problem("sum_too_large"); bankTotal += r.cents; }
      if (onProgress) onProgress("write", 0, 1);
      const wb = await Z.Workbook.open(b.bytes, S);
      const rawId = new Map(b.data.invoices.map((i) => [i.id, i.raw]));          // a number stays a number, otherwise Excel would not find the invoice
      const rec = { tblPay: [], tblInc: [], tblExp: [], tblCash: [] }, updates = [], W = b.words;
      const heads = {};
      for (const t of Object.keys(rec)) heads[t] = wb.tables.get(t).columns.map((c) => c.name);
      const put = (t, o) => { const x = {}; for (const [k, v] of Object.entries(o)) { const h = this.col(t, k, heads[t]); if (h === undefined) throw problem("column_missing", t + "/" + k); x[h] = v; } rec[t].push(x); };
      const money = (c) => c / 100, day = (d) => ({ date: d }), refOf = (n) => "IMP-" + String(b.nextRef + n).padStart(6, "0");
      const customers = new Set(b.data.customers), suppliers = new Set(b.data.suppliers), expenses = new Map(b.data.expenses.map((e) => [e.row, e]));
      let ledger = 0, assigned = 0;
      all.forEach((r, n) => {
        const k = KINDS[kindOf[r.id_]];
        if (k === "open" || k === "skip") return;
        const ref = refOf(n), desc = X.safeText((r.text + (r.purpose ? " – " + r.purpose : "")).slice(0, 200));
        if (k === "pay") {
          let effect = 0;
          r.parts.forEach((p, i) => {
            put("tblPay", { id: r.parts.length > 1 ? ref + "/" + (i + 1) : ref, date: day(r.date), inv: rawId.has(p.inv) ? rawId.get(p.inv) : p.inv, type: W["p_" + p.type], amt: money(p.amt), method: p.type === "disc" ? "" : b.method, bank: ref });
            effect += p.type === "pay" ? p.amt : p.type === "ref" ? -p.amt : 0;
          });
          if (effect !== r.cents) throw problem("control_total", ref);
          ledger += effect;
        } else if (k === "inc" || k === "exp") {
          const gross = Math.abs(r.cents), sign = k === "inc" ? (r.cents > 0 ? 1 : -1) : r.cents < 0 ? 1 : -1;
          const o = { id: ref, date: day(r.date), cat: r.cat, desc, net: money(sign * r.net), rate: r.rate, gin: money(sign * gross), ref: "", bank: ref };
          if (k === "inc") { if (customers.has(r.party)) o.cust = r.party; put("tblInc", o); ledger += sign * gross; } else { if (suppliers.has(r.party)) o.supp = r.party; put("tblExp", { ...o, due: day(r.date), paid: day(r.date) }); ledger -= sign * gross; }
        } else if (k === "paid") {
          const e = expenses.get(r.exp);
          if (!e || e.gross !== -r.cents) throw problem("control_total", ref);
          updates.push({ row: r.exp, values: { [this.col("tblExp", "paid", heads.tblExp)]: day(r.date), [this.col("tblExp", "bank", heads.tblExp)]: ref } });
          ledger -= e.gross;
        } else {
          put("tblCash", { id: ref, date: day(r.date), kind: W.kinds[r.kind], desc, amt: money(r.cents), account: X.safeText(r.account), bank: ref });
          ledger += r.cents;
        }
        assigned += r.cents;
      });
      if (ledger !== assigned) throw problem("control_total", ledger + "/" + assigned);

      /* one line of the bank sheet; made again whenever it is needed instead of keeping all of them */
      const names = [W.a_pay, W.a_inc, W.a_exp, W.a_exp, W.a_cash, W.a_open, W.a_skip], t = X.labels[b.lang], place = S.bank.map((c) => [c.key, b.positions[c.key]]);
      const many = wb.zip.has("xl/sharedStrings.xml"), seen = new Map();
      const shared = (v) => { if (!many || v === "" || v === null || v === undefined) return v; let x = seen.get(v); if (!x) seen.set(v, (x = { share: wb.shareText(v), text: v })); return x; };
      const lineFor = (r, n) => {
        const k = kindOf[r.id_], ref = refOf(n);
        const v = { date: day(r.date), amt: money(r.cents), text: X.safeText(r.text), purpose: X.safeText(r.purpose), cat: shared(r.cat), rate: r.rate, net: r.net === null ? null : money(r.net), status: shared(t.status[r.status]), note: X.safeText(X.note(r, t)), line: r.line,
          txid: X.safeText(r.id), account: shared(X.safeText(r.account)), cur: shared(b.currency), assign: shared(names[k]), doc: k === 1 || k === 2 || k === 4 ? ref : r.doc, ref, e2e: X.safeText(r.e2e), bankref: X.safeText(r.ref) };
        const line = [];
        for (const [key, at] of place) line[at] = v[key];
        return line;
      };
      for (const r of all) { shared(r.cat); shared(t.status[r.status]); shared(X.safeText(r.account)); }        // all shared texts must be known before the file is written
      shared(b.currency); names.forEach(shared);
      for (const x of Object.keys(rec)) await wb.appendRows(x, rec[x]);
      await wb.updateRows("tblExp", updates);
      await wb.appendList(S.sheets.bdata[b.lang], S.bankHeaderRow, b.lastBankRow, function* () { for (let n = 0; n < all.length; n++) { if (onProgress && n % 20000 === 0) onProgress("write", n, all.length); yield lineFor(all[n], n); } }, all.length);
      const bytes = await wb.save();
      await this.verify(bytes, rec, updates, all.length, (n) => lineFor(all[n], n), onProgress);
      const protocol = { rows: all.length, checked: all.length, first: refOf(0), last: refOf(all.length - 1), assigned, ledger, sums: plan.sums, incomplete: plan.incomplete.length,
        payments: rec.tblPay.length, income: rec.tblInc.length, expenses: rec.tblExp.length, settled: updates.length, cash: rec.tblCash.length, bankTotal, files: this.files.map((f) => f.name) };
      return { bytes, protocol };
    }

    /* Reads the finished file again with the normal reader and compares every written field, not only totals. Any difference stops the takeover. */
    async verify(bytes, rec, updates, count, lineAt, onProgress) {
      const b = this.book, S = this.schema, bad = (where) => problem("verify_failed", where);
      const differs = (want, got) => { const w = Z.storedValue(want); return w !== got && !(w === undefined && (got === null || got === "")); };
      let old = 0, n = 0;
      const again = new Session(S);
      await again.linkWorkbook(b.name, bytes, {
        bank: (v, r) => {
          if (r <= b.lastBankRow) { old++; return; }
          if (n >= count || r !== b.lastBankRow + 1 + n) throw bad(S.sheets.bdata[b.lang] + ", " + r);
          if (onProgress && n % 20000 === 0) onProgress("verify", n, count);
          const line = lineAt(n++);
          for (const c of S.bank) if (differs(line[b.positions[c.key]], v[b.positions[c.key]])) throw bad(S.sheets.bdata[b.lang] + "!" + Z.colName(b.positions[c.key] + 1) + r);
        },
        tables: async (wb) => {
          for (const name of Object.keys(rec)) {
            const all = await wb.tableRows(name), rows = all.filter((x) => !x.empty).slice(-rec[name].length || Infinity), sheet = wb.tables.get(name).sheet;
            if (rows.length !== rec[name].length) throw bad(sheet);
            rec[name].forEach((o, i) => { for (const [h, v] of Object.entries(o)) if (differs(v, rows[i].values[h])) throw bad(sheet + "!" + h + ", " + rows[i].row); });
            if (name === "tblExp") for (const u of updates) { const row = all.find((x) => x.row === u.row); for (const [h, v] of Object.entries(u.values)) if (!row || differs(v, row.values[h])) throw bad(sheet + "!" + h + ", " + u.row); }
          }
        },
      });
      if (n !== count || old !== b.bankFilled) throw bad(S.sheets.bdata[b.lang]);
    }

    /* ---------------------------------------------------------------- exports without a linked workbook */
    exportRows() { return this.rows.filter((r) => r.take === 1 && r.status !== "error"); }
    async export(kind, lang, decimal) {
      const rows = this.exportRows(), log = this.rows.filter((r) => r.status !== "ok" || r.take !== 1), cur = this.settings.baseCurrency;
      if (this.rows.some((r) => r.take === 2)) throw problem("undecided", String(this.rows.filter((r) => r.take === 2).length));
      if (kind === "tsv") return { text: X.toTSV(rows, this.schema, lang, decimal, cur), rows: rows.length };
      if (kind === "csv") return { bytes: X.toCSV(rows, this.schema, lang, decimal, cur), rows: rows.length };
      if (kind === "log") return { bytes: X.toCSV(log, this.schema, lang, decimal, cur), rows: log.length };
      return { bytes: await X.toXLSX(rows, log, this.summary(), this.schema, lang, cur), rows: rows.length };
    }
  }
  const pick = (p) => ({ post: p.post, parts: p.parts.length ? p.parts : NONE, kind: p.kind, exp: p.exp, doc: p.doc, party: p.party, conf: p.conf, reasons: p.reasons, known: p.known || null });

  const S = { Session };
  if (node) module.exports = S;
  else root.OptiSession = S;
})(typeof self !== "undefined" ? self : this);
