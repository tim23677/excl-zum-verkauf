/* Moves the inputs of an older or smaller workbook into an empty workbook of version 6, and checks backup files.
 * Both source files stay untouched; the result is a new file plus a protocol of everything that was and was not transferred. */
(function (root) {
  "use strict";
  const node = typeof module !== "undefined" && module.exports;
  const Z = node ? require("./xlsx.js") : root.OptiXlsx;
  const problem = (code, detail) => new Z.FileProblem(code, detail);

  const LISTS = new Set(["tblCatInc", "tblCatExp", "tblRate", "tblMethod"]);      // pre-filled lists: entries are merged
  const langOf = (wb, S) => (wb.sheets.has(S.sheets.set.de) ? "de" : wb.sheets.has(S.sheets.set.en) ? "en" : null);
  const editionOf = (wb) => (wb.tables.has("tblProj") ? "Ultimate" : wb.tables.has("tblInv") ? "Professional" : wb.tables.has("tblFix") ? "Basic" : "Lite");
  const label = (s) => String(s).replace(/\([^)]*\)/g, "").replace(/[\s:*]+/g, " ").trim().toUpperCase();
  /* date columns are left out of the control totals: a sum of dates means nothing to the reader */
  const DATES = ["date", "due", "paid", "start", "end", "first", "last", "cancel", "td", "rdate"];
  const dateNames = (S, name) => new Set(Object.hasOwn(S.tables, name) ? DATES.flatMap((k) => (S.tables[name].cols[k] ? [S.tables[name].cols[k].de, S.tables[name].cols[k].en] : [])) : []);
  const filledRows = async (wb, name) => (await wb.tableRows(name)).filter((r) => !r.empty);

  /* Version text on the start sheet ("v5.0.0") */
  async function versionOf(wb, S, lang) {
    for (const c of (await wb.cells(S.sheets.start[lang])).values()) {
      const m = typeof c.v === "string" ? /\bv(\d+\.\d+\.\d+)\b/.exec(c.v) : null;
      if (m) return m[1];
    }
    return "?";
  }

  /* Unlocked cells outside of tables = single input fields */
  function inputCells(cells, unlocked, areas) {
    const out = [];
    for (const c of cells.values()) {
      if (!unlocked.has(c.s)) continue;
      const a = Z.parseRef(c.ref);
      if (areas.some((t) => a.r1 >= t.r1 && a.r1 <= t.r2 && a.c1 >= t.c1 && a.c1 <= t.c2)) continue;
      c.input = true;
      out.push({ ...c, col: a.c1, row: a.r1 });
    }
    return out;
  }
  /* A field is identified by the nearest fixed text to its left (or above) and the distance to it, not by its address: layouts may change.
   * Calculated labels do not count: the months of a forecast differ from file to file. */
  function fieldKey(cells, c) {
    const textAt = (col, row) => { const x = cells.get(Z.colName(col) + row); return x && !x.input && !x.f && typeof x.v === "string" && x.v.trim() !== "" ? label(x.v) : ""; };
    for (let k = c.col - 1; k >= 1; k--) { const t = textAt(k, c.row); if (t) return "L|" + t + "|" + (c.col - k); }
    for (let r = c.row - 1; r >= Math.max(1, c.row - 60); r--) { const t = textAt(c.col, r); if (t) return "T|" + t + "|" + (c.row - r); }
    return "A|" + c.ref;
  }

  async function moveTables(S, from, to, log, proof) {
    const numbers = (list, skip) => { let n = 0; for (const o of list) for (const [k, v] of Object.entries(o)) if (typeof v === "number" && !(skip && skip.has(k))) n += v; return Math.round(n * 1e6) / 1e6; };
    for (const [name, t] of from.tables) {
      const rows = await filledRows(from, name), target = to.tables.get(name);
      if (!rows.length) continue;
      if (!target) { log.missed.push(["table", t.sheet, rows.length]); log.tables.push({ sheet: t.sheet, read: rows.length, written: 0, sum: null }); continue; }
      const names = new Map(), cols = Object.hasOwn(S.tables, name) ? Object.values(S.tables[name].cols) : [];
      for (const c of t.columns) {
        if (c.formula !== null) continue;
        const inputs = target.columns.filter((x) => x.formula === null);
        const hit = inputs.find((x) => x.name === c.name) || inputs.find((x) => cols.some((k) => (k.de === c.name || k.en === c.name) && (k.de === x.name || k.en === x.name)));
        const used = rows.filter((r) => r.values[c.name] !== undefined).length;
        if (hit) names.set(c.name, hit.name); else if (used) log.missed.push(["column", t.sheet + " / " + c.name, used]);
      }
      let records = rows.map((r) => { const o = {}; for (const [a, b] of names) if (r.values[a] !== undefined && r.values[a] !== null) o[b] = r.values[a]; return o; }).filter((o) => Object.keys(o).length);
      if (name === "tblExp") {
        /* the small editions count an expense as paid on its date; the larger ones need a payment date, otherwise it would be an open item */
        const has = (table, k) => { const n = S.tables.tblExp.cols[k]; return table.columns.find((c) => c.name === n.de || c.name === n.en); };
        const paid = has(target, "paid"), date = has(target, "date");
        if (paid && !has(t, "paid")) { for (const o of records) if (o[date.name] !== undefined) o[paid.name] = o[date.name]; log.paidByDate = records.length; }
      }
      if (LISTS.has(name)) {
        const head = target.columns[0].name, have = new Set((await filledRows(to, name)).map((r) => String(r.values[head]).toUpperCase()));
        records = records.filter((o) => !have.has(String(o[head]).toUpperCase()));
      }
      const at = await to.appendRows(name, records);
      if (at.count) proof.tables.push([name, at.first, records]);
      const back = at.count ? (await filledRows(to, name)).filter((r) => r.row >= at.first).map((r) => r.values) : [];
      if (back.length !== records.length || Math.abs(numbers(records) - numbers(back)) > 1e-3) throw problem("control_total", t.sheet);
      log.tables.push({ sheet: t.sheet, read: rows.length, written: LISTS.has(name) ? rows.length : records.length, sum: numbers(back, dateNames(S, name)) });
    }
  }

  async function moveFields(S, lang, from, to, log, proof) {
    const fromMajor = parseInt(log.from.split(" ")[1], 10), toMajor = parseInt(log.to.split(" ")[1], 10);          // between versions a new preset is no loss
    const oldStyles = await from.unlockedStyles(), newStyles = await to.unlockedStyles();
    const areas = (wb, sheet) => [...wb.tables.values()].filter((t) => t.sheet === sheet).map((t) => t.ref);
    for (const [key, names] of Object.entries(S.sheets)) {
      const sheet = names[lang];
      if (key === "bdata" || !from.sheets.has(sheet)) continue;
      const a = await from.cells(sheet), fields = inputCells(a, oldStyles, areas(from, sheet)).sort((x, y) => x.row - y.row || x.col - y.col), filled = fields.filter((c) => !c.f && c.v !== null && c.v !== "");
      if (!to.sheets.has(sheet)) { if (filled.length) log.missed.push(["sheet", sheet, filled.length]); continue; }
      const b = await to.cells(sheet), index = new Map(), changes = new Map();
      const targets = inputCells(b, newStyles, areas(to, sheet)).sort((x, y) => x.row - y.row || x.col - y.col);
      for (const c of targets) { const k = fieldKey(b, c); if (index.has(k)) index.get(k).push(c); else index.set(k, [c]); }
      for (const c of fields) {                                            // empty ones too, so that equally named fields keep their order
        const hit = index.get(fieldKey(a, c)), t = hit && hit.length ? hit.shift() : null;
        if (c.f && t && t.f) { if (c.fx !== t.fx) log.missed.push(["preset", sheet + "!" + c.ref, 1]); continue; }          // formula preset by the product
        if (c.f && !t && targets.some((x) => x.ref === c.ref && x.f)) continue;                                            // preset, only its label was changed
        if (!c.f && (c.v === null || c.v === "")) { if (t && !t.f && t.v !== null && t.v !== "" && fromMajor === toMajor) log.missed.push(["kept", sheet + "!" + c.ref, 1]); continue; }
        if (c.f) { log.missed.push([c.v === null || !t ? "field" : "formula", sheet + "!" + c.ref, 1]); if (c.v === null || !t) continue; }
        if (!t) { log.missed.push(["field", sheet + "!" + c.ref, 1]); continue; }
        if (!changes.has(t.row)) changes.set(t.row, new Map());
        changes.get(t.row).set(t.col, { v: c.v });
        log.fields++;
      }
      if (changes.size) { await to.setCells(sheet, changes); proof.fields.push([sheet, changes]); }
    }
  }

  async function moveBank(S, lang, from, to, log, proof) {
    const sheet = S.sheets.bdata[lang], src = [];
    if (!from.sheets.has(sheet)) return;
    const source = await from.readList(sheet, S.bankHeaderRow, (v) => src.push(v));
    if (!src.length) return;
    if (!to.sheets.has(sheet)) { log.missed.push(["sheet", sheet, src.length]); return; }
    const target = await to.readList(sheet, S.bankHeaderRow, () => {});
    if (target.last > S.bankHeaderRow) throw problem("target_not_empty", sheet);
    const place = source.headers.map((h) => { const k = S.bank.find((c) => c.de === h || c.en === h); return k ? target.headers.findIndex((x) => x === k.de || x === k.en) : -1; });
    const amt = source.headers.findIndex((h) => h === "Betrag" || h === "Amount");
    let before = 0, after = 0;
    const rows = src.map((v) => {
      const o = [];
      place.forEach((n, i) => { if (n >= 0 && v[i] !== undefined) o[n] = v[i]; });
      if (typeof v[amt] === "number") before += Math.round(v[amt] * 100);
      if (typeof o[place[amt]] === "number") after += Math.round(o[place[amt]] * 100);
      return o;
    });
    if (before !== after) throw problem("control_total", sheet);
    await to.appendList(sheet, S.bankHeaderRow, S.bankHeaderRow, () => rows, rows.length);
    proof.bank = rows;
    log.bank = { rows: rows.length, sum: after / 100 };
  }

  /* Reads the finished file again and compares every transferred value */
  async function verify(S, lang, bytes, proof) {
    const wb = await Z.Workbook.open(bytes, S, true), bad = (where) => problem("verify_failed", where);
    const differs = (want, got) => { const w = Z.storedValue(want); return w !== got && !(w === undefined && (got === null || got === "")); };
    for (const [name, first, records] of proof.tables) {
      const rows = new Map((await wb.tableRows(name)).map((r) => [r.row, r])), sheet = wb.tables.get(name).sheet;
      records.forEach((o, i) => { const r = rows.get(first + i); for (const [h, v] of Object.entries(o)) if (!r || differs(v, r.values[h])) throw bad(sheet + "!" + h + ", " + (first + i)); });
    }
    for (const [sheet, changes] of proof.fields) {
      const cells = await wb.cells(sheet);
      for (const [row, list] of changes) for (const [col, x] of list) { const ref = Z.colName(col) + row, c = cells.get(ref); if (!c || differs(x.v, c.v)) throw bad(sheet + "!" + ref); }
    }
    let n = 0;
    if (proof.bank) {
      const sheet = S.sheets.bdata[lang];
      await wb.readList(sheet, S.bankHeaderRow, (v, r) => {
        const want = proof.bank[r - S.bankHeaderRow - 1];
        if (!want) throw bad(sheet + ", " + r);
        for (let i = 0; i < Math.max(v.length, want.length); i++) if (differs(want[i], v[i])) throw bad(sheet + "!" + Z.colName(i + 1) + r);
        n++;
      });
      if (n !== proof.bank.filter((r) => r.some((v) => Z.storedValue(v) !== undefined)).length) throw bad(sheet);
    }
  }

  async function migrate(S, oldBytes, newBytes) {
    const from = await Z.Workbook.open(oldBytes, S), to = await Z.Workbook.open(newBytes, S);
    const lang = langOf(from, S);
    if (!lang || !langOf(to, S)) throw problem("not_our_workbook");
    if (lang !== langOf(to, S)) throw problem("language_differs");
    const vFrom = await versionOf(from, S, lang), vTo = await versionOf(to, S, lang);
    if (parseInt(vTo, 10) < S.version) throw problem("target_old", vTo);
    const log = { from: editionOf(from) + " " + vFrom, to: editionOf(to) + " " + vTo, tables: [], fields: 0, missed: [], bank: null, paidByDate: 0 };
    for (const [name, t] of to.tables) if (!LISTS.has(name) && (await filledRows(to, name)).length) throw problem("target_not_empty", t.sheet);
    const proof = { tables: [], fields: [], bank: null };
    await moveTables(S, from, to, log, proof);
    await moveFields(S, lang, from, to, log, proof);
    await moveBank(S, lang, from, to, log, proof);
    const bytes = await to.save();
    await verify(S, lang, bytes, proof);
    return { bytes, log };
  }

  async function sha256(bytes) {
    const c = typeof crypto !== "undefined" && crypto.subtle;
    return c ? [...new Uint8Array(await c.digest("SHA-256", bytes))].map((x) => x.toString(16).padStart(2, "0")).join("") : "";
  }

  /* Reads every part of the file (checksums included) and counts rows and totals per table; lost = formula cells replaced by values */
  async function inspect(S, bytes) {
    const wb = await Z.Workbook.open(bytes, S), lang = langOf(wb, S);
    for (const e of wb.zip.values()) await e.data();
    if (!lang) throw problem("not_our_workbook");
    const tables = [];
    for (const [name, t] of wb.tables) {
      const rows = await filledRows(wb, name), skip = dateNames(S, name);
      let sum = 0, lost = 0;
      for (const r of rows) for (const c of t.columns) {
        if (c.formula === null) { if (typeof r.values[c.name] === "number" && !skip.has(c.name)) sum += r.values[c.name]; } else if (r.formulas[c.name] === undefined) lost++;
      }
      tables.push({ name, sheet: t.sheet, rows: rows.length, sum: Math.round(sum * 100) / 100, lost });
    }
    let bankRows = 0, bankSum = 0;
    await wb.readList(S.sheets.bdata[lang], S.bankHeaderRow, (v) => { bankRows++; if (typeof v[1] === "number") bankSum += Math.round(v[1] * 100); });
    return { edition: editionOf(wb), version: await versionOf(wb, S, lang), lang, size: bytes.length, sha256: await sha256(bytes), tables, bankRows, bankSum: bankSum / 100 };
  }

  const G = { migrate, inspect };
  if (node) module.exports = G;
  else root.OptiMigrate = G;
})(typeof self !== "undefined" ? self : this);
