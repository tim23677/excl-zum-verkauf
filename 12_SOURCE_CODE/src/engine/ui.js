/* User interface of the Import Assistant. All data is shown with textContent, never as HTML.
 * Heavy work runs in a Web Worker; "Cancel" stops the worker and replays the steps made before. */
(function () {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const TEXTS = OptiTexts, X = OptivanceExport, SCHEMA = JSON.parse($("data").textContent);
  const VERSION = SCHEMA.product, MAX_MB = 200, PAGE = 100, STORE = "optivance-import-v6";
  let lang = document.documentElement.lang === "en" ? "en" : "de";
  let T = TEXTS[lang], sum = null, book = null, page = 0, picked = new Set(), allPicked = false, view = { total: 0, rows: [], sum: 0 }, open = null;
  let symbolMap = {}, rates = {}, rules = [], profiles = {}, history = [], rulesTouched = false;

  /* ---------------------------------------------------------------- small helpers */
  const fill = (s, ...a) => s.replace(/\{(\w+)\}/g, (m, k) => { const v = /^\d+$/.test(k) ? a[+k] : a[0] && a[0][k]; return v === undefined ? m : v; });
  const locale = () => (lang === "de" ? "de-DE" : "en-GB");
  const money = (c) => (c === null || c === undefined ? "" : new Intl.NumberFormat(locale(), { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(c / 100));
  const count = (n) => new Intl.NumberFormat(locale()).format(n);
  const day = (iso) => (iso ? (lang === "de" ? iso.slice(8) + "." + iso.slice(5, 7) + "." + iso.slice(0, 4) : iso) : "");
  function h(tag, props, ...kids) {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(props || {})) {
      if (v === undefined || v === null || v === false) continue;
      if (k.startsWith("on")) e.addEventListener(k.slice(2), v); else if (k === "class") e.className = v; else if (k in e && k !== "list") e[k] = v; else e.setAttribute(k, v === true ? "" : v);
    }
    for (const c of kids.flat()) if (c !== null && c !== undefined && c !== false) e.append(c);
    return e;
  }
  const show = (id, on) => $(id).classList.toggle("hide", !on);
  let toastTimer = 0;
  /* errors stay until they are closed or the next message comes; everything else disappears by itself */
  function toast(text, bad) {
    $("toast").textContent = "";
    $("toast").append(text, ...(bad ? [" ", h("button", { class: "quiet", onclick: () => show("toast", false) }, T.close)] : []));
    $("toast").className = "toast" + (bad ? " bad" : "");
    clearTimeout(toastTimer);
    if (!bad) toastTimer = setTimeout(() => show("toast", false), 4500);
  }
  function explain(e) {
    const s = T.errors[e.code] || T.errors.unexpected;
    return fill(s, e.detail || e.message || "");
  }
  function save(data, name, type) {
    const url = URL.createObjectURL(new Blob([data], { type }));
    const a = h("a", { href: url, download: name });
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 30000);
  }
  const XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet";
  const stamp = () => { const d = new Date(), p = (n) => String(n).padStart(2, "0"); return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}_${p(d.getHours())}${p(d.getMinutes())}`; };
  const readFile = async (f) => { if (f.size > MAX_MB * 1048576) throw { code: "too_big", detail: MAX_MB }; return new Uint8Array(await f.arrayBuffer()); };
  const parseMoney = (s) => { s = s.trim().replace(/\s/g, ""); if (!s) return null; if (/,\d{1,2}$/.test(s)) s = s.replace(/\./g, "").replace(",", "."); else s = s.replace(/,/g, ""); const n = Number(s); return Number.isFinite(n) ? Math.round(n * 100) : null; };

  /* ---------------------------------------------------------------- background worker with journal */
  const engine = {
    replay: 0, worker: null, direct: null, waiting: new Map(), next: 1, journal: [], broken: false,
    start() {
      this.waiting.clear();
      if (!this.broken) try {
        const url = URL.createObjectURL(new Blob([$("libs").textContent], { type: "text/javascript" }));
        this.worker = new Worker(url);
        this.worker.onmessage = (e) => { const m = e.data; if (m.progress) return onProgress(m.progress); const w = this.waiting.get(m.id); this.waiting.delete(m.id); if (w) { if (m.error) w.no(m.error); else w.ok(m.result); } };
        this.worker.onerror = (e) => { e.preventDefault(); for (const w of this.waiting.values()) w.no({ code: "unexpected", detail: e.message }); this.waiting.clear(); };
        this.worker.postMessage({ schema: SCHEMA });
        return;
      } catch { this.broken = true; toast(T.noWorker); }
      this.direct = OptiWorker.createHandler(SCHEMA, onProgress);
    },
    send(method, args) {
      if (this.direct) return new Promise((r) => setTimeout(r, 20)).then(() => this.direct(method, args));
      return new Promise((ok, no) => { const id = this.next++; this.waiting.set(id, { ok, no }); this.worker.postMessage({ id, method, args }); });
    },
    /* steps that change the session are remembered, so that a cancelled step can be undone by replaying the earlier ones */
    async change(method, args) { const r = await this.send(method, args); if (method === "reset") this.journal = []; else this.journal.push([method, args]); return r; },
    async cancel() {
      if (!this.worker) return;
      this.worker.terminate();
      const lost = [...this.waiting.values()];
      this.start();
      /* a second click on Cancel starts again from the beginning; the older replay then stops */
      const steps = this.journal.slice(), turn = ++this.replay;
      for (const [m, a] of steps) {
        if (turn !== this.replay) break;
        try { await this.send(m, a); } catch { /* the same step failed before as well */ }
      }
      for (const w of lost) w.no({ code: "cancelled" });
    },
  };
  let busy = 0;
  function onProgress(p) {
    $("barText").textContent = (T.phase[p.phase] || T.phase.work) + (p.total > 1 ? " " + Math.round((p.done / p.total) * 100) + " %" : p.done ? " " + count(p.done) : "");
    $("fill").style.width = p.total > 1 ? Math.round((p.done / p.total) * 100) + "%" : "8%";
  }
  async function run(work, onError) {
    busy++;
    show("toast", false);
    const timer = setTimeout(() => { if (busy) { $("fill").style.width = "4%"; $("barText").textContent = $("barText").textContent || T.phase.work; show("bar", true); } }, 180);
    try { return await work(); } catch (e) {
      if (e && e.code === "cancelled") toast(T.cancelled); else if (onError) onError(explain(e || {})); else toast(explain(e || {}), true);
      return undefined;
    } finally { clearTimeout(timer); busy--; if (!busy) { show("bar", false); $("barText").textContent = ""; } }
  }

  /* ---------------------------------------------------------------- texts */
  const options = (sel, list, keep) => { const v = keep ? sel.value : ""; sel.textContent = ""; for (const [value, label] of list) sel.add(new Option(label, value)); sel.value = list.some((x) => String(x[0]) === v) ? v : String(list[0][0]); };
  function applyLang() {
    T = TEXTS[lang];
    document.documentElement.lang = lang;
    document.title = T.title + " " + VERSION;
    if (document.documentElement.dataset.mode === "tools") { document.title = T.toolTitle + " " + VERSION; }
    $("lang").value = lang;
    for (const e of document.querySelectorAll("[data-t]")) e.textContent = T[e.dataset.t];
    for (const e of document.querySelectorAll("[data-p]")) e.placeholder = T[e.dataset.p];
    for (const e of document.querySelectorAll("[data-a]")) e.setAttribute("aria-label", T[e.dataset.a]);
    $("q").setAttribute("aria-label", T.search);
    if (document.documentElement.dataset.mode === "tools") { document.querySelector(".brand h1").textContent = T.toolTitle; document.querySelector(".brand span").textContent = T.toolSub; }
    options($("fStatus"), [["", T.status + ": " + T.all], ...["ok", "review", "error", "dup"].map((k) => [k, X.labels[lang].status[k]])], true);
    options($("fTake"), [["", T.decisionHead + ": " + T.all], ["1", T.takeF[1]], ["2", T.takeF[2]], ["0", T.takeF[0]]], true);
    options($("fPost"), [["", T.posting + ": " + T.all], ...["pay", "inc", "exp", "paid", "cash", "open"].map((k) => [k, T.post[k]])], true);
    options($("fDir"), [["", T.direction + ": " + T.all], ["in", T.in], ["out", T.out]], true);
    if (!rulesTouched && !rules.length) $("rules").value = T.sampleRules;
    if (!$("decimal").dataset.set) $("decimal").value = lang === "de" ? "," : ".";
    if (sum) refresh(sum);
    drawBook();
    drawHistory();
  }

  /* ---------------------------------------------------------------- rules */
  const SCOPE = { EINNAHME: "in", INCOME: "in", IN: "in", AUSGABE: "out", EXPENSE: "out", OUT: "out" };
  function readRules() {
    const max = book ? book.maxRate : 0.3, bad = [], out = [];
    $("rules").value.split(/\r?\n/).forEach((line, i) => {
      const p = line.split(line.includes("\t") ? "\t" : ";").map((s) => s.trim());
      if (!p[0]) return;
      let rate = null;
      if (p[3]) { rate = Number(p[3].replace("%", "").replace(",", ".").trim()) / 100; if (!Number.isFinite(rate) || rate < 0 || rate > max || p[3].replace("%", "").trim() === "") { bad.push(i + 1); return; } rate = Math.round(rate * 1e6) / 1e6; }
      out.push({ kw: p[0], scope: SCOPE[(p[1] || "").toUpperCase()] || "both", cat: p[2] || "", rate });
    });
    $("rulesErr").textContent = bad.map((n) => fill(T.ruleBad, n, Math.round(max * 100))).join(" ");
    return bad.length ? null : out;
  }
  const ruleText = (list) => list.map((r) => [r.kw, r.scope === "in" ? T.income : r.scope === "out" ? T.expense : T.both, r.cat, r.rate === null ? "" : String(Math.round(r.rate * 1e4) / 100).replace(".", lang === "de" ? "," : ".")].join(" ; ")).join("\n");
  async function applyRules() {
    const list = readRules();
    if (!list) return;
    rules = list; rulesTouched = true;
    await run(async () => { refresh(await engine.change("setRules", { rules })); toast(T.rulesDone); });
    remember();
  }

  /* ---------------------------------------------------------------- workbook */
  function drawBook() {
    $("dropBook").classList.toggle("set", !!book);
    show("unlink", !!book);
    $("bookInfo").textContent = book ? `${book.name}${book.company ? " · " + book.company : ""} · ${book.currency} · ${fill(T.openDocs, { n: count(book.invoices.length) })}` : "";
    $("cats").textContent = ""; $("invoices").textContent = "";
    drawGuide();
    if (!book) return;
    for (const c of new Set([...book.catInc, ...book.catExp])) $("cats").append(h("option", { value: c }));
    for (const i of book.invoices.slice(0, 2000)) $("invoices").append(h("option", { value: i.id }, `${i.cust} · ${money(i.open)}`));
  }
  let bookBytes = null;
  async function linkBook(name, bytes) {
    await run(async () => {
      const r = await engine.change("link", { name, bytes });
      book = r.book; bookBytes = bytes;
      if (r.rules.length) { rules = r.rules; $("rules").value = ruleText(rules); rulesTouched = true; }
      drawBook();
      refresh(r.summary);
    });
  }

  /* ---------------------------------------------------------------- bank files */
  const baseOpts = () => ({ symbolMap, rates });
  async function addFiles(list) {
    const failed = [], unclear = [];                                                      // shown together at the end, otherwise the next file would hide the message
    for (const f of list) {
      await run(async () => {
        const bytes = await readFile(f), args = { name: f.name, bytes, opts: baseOpts() };
        if (!engine.journal.some((s) => s[0] === "setRules") && !book) { const r = readRules(); if (r) { rules = r; await engine.change("setRules", { rules }); } }
        const r = await engine.send("addFile", args);
        if (r.error === "no_header") { unclear.push({ name: f.name, bytes, header: r.header, isNew: true }); return; }
        if (r.error) throw { code: r.error };
        engine.journal.push(["addFile", args]);
        note(f.name, r.summary.files[r.file].totals.read);
        refresh(r.summary);
      }, (text) => failed.push(f.name + ": " + text));
    }
    for (const x of unclear) { formatDialog(x); await new Promise((ok) => $("format").addEventListener("close", ok, { once: true })); }          // one question after the other
    if (failed.length) toast(failed.join(" "), true);
  }
  function note(name, rows) { history.unshift({ d: new Date().toISOString().slice(0, 10), f: name.replace(/\d{5,}/g, "…").slice(0, 80), n: rows }); history = history.slice(0, 50); remember(); drawHistory(); }

  function drawFiles() {
    const box = $("files");
    box.textContent = "";
    if (!sum.files.length) return;
    const names = [T.fFile, T.fFormat, T.fRows, T.kReview, T.kError, T.kDup, T.fBalance, ""], t = h("table", {}, h("thead", {}, h("tr", {}, names.map((x) => (x ? h("th", {}, x) : h("td", {}))))), h("tbody"));
    sum.files.forEach((f, i) => {
      const known = f.balances.filter((b) => b.ok !== null), single = f.balances.filter((b) => b.ok === null);
      const unread = f.warnings.includes("balance_unreadable"), bad = known.some((b) => !b.ok);          // "agrees" only when every balance was checked
      const bal = known.length && (bad || !unread) ? (bad ? h("span", { class: "pill error" }, T.fBalBad) : h("span", { class: "pill ok" }, T.fBalOk)) : single.length ? h("small", {}, single.map((b) => fill(T.fBalOnly, { s: money(b.close) })).join(" · ")) : "–";
      const extra = [f.format === "csv" ? fill(T.fFormatNote, { d: f.delimiter === "\t" ? "Tab" : f.delimiter, o: T.orders[f.dateOrder] || f.dateOrder, c: f.decimal }) : "", f.pending ? fill(T.fPending, { n: f.pending }) : "", f.currencyAssumed ? fill(T.fAssumed, { n: count(f.currencyAssumed), c: book ? book.currency : "EUR" }) : ""].filter(Boolean).join(" · ");
      const warn = f.warnings.map((w) => T.warn[w] || w).join(" · ");
      t.tBodies[0].append(h("tr", {}, h("td", {}, f.name), h("td", {}, f.format.toUpperCase(), h("small", {}, extra), warn && h("small", { class: "warn" }, "⚠ " + warn)), ...[f.totals.read, f.now.review, f.now.error, f.now.dup].map((n) => h("td", { class: "n" }, count(n))), h("td", {}, bal),
        h("td", { class: "n" }, f.format === "csv" && h("button", { class: "quiet", onclick: () => changeFormat(i) }, T.fChange), " ", h("button", { class: "quiet", onclick: () => removeFile(i) }, T.fRemove))));
    });
    for (const tr of t.tBodies[0].rows) for (const td of tr.cells) if (names[td.cellIndex]) td.dataset.h = names[td.cellIndex];
    box.append(h("div", { class: "card" }, h("div", { class: "scroll", tabIndex: 0 }, t)));
  }
  async function removeFile(i) { if (sum.canUndo && !confirm(T.rereadNote)) return; await run(async () => { refresh(await engine.change("removeFile", { index: i })); }); }
  async function changeFormat(i) { await run(async () => { const f = sum.files[i]; formatDialog({ name: f.name, index: i, header: await engine.send("headerOf", { index: i }), opts: f.opts, mapping: f.mapping }); }); }

  function formatDialog(x) {
    const d = $("format"), o = { ...baseOpts(), ...(x.opts || {}) }, pick = {};
    const sel = (key, list) => { pick[key] = h("select", {}); options(pick[key], list); pick[key].value = o[key] || ""; return h("label", {}, T[key], pick[key]); };
    const maps = {};
    d.textContent = "";
    const prof = h("select", {}); options(prof, [["", "–"], ...Object.keys(profiles).map((k) => [k, k])]);
    const fields = h("div", { class: "grid" });
    const draw = (m) => { fields.textContent = ""; for (const [f, label] of Object.entries(T.fields)) { maps[f] = h("select", {}); options(maps[f], [["", "–"], ...x.header.cells.map((c, i) => [i, `${i + 1}: ${c || "–"}${x.header.sample[i] ? " (" + x.header.sample[i].slice(0, 18) + ")" : ""}`])]); maps[f].value = m && m[f] !== undefined ? m[f] : ""; fields.append(h("label", {}, label, maps[f])); } };
    draw(o.mapping || x.mapping);
    const start = JSON.stringify(o.mapping || x.mapping || {});
    const acc = h("input", { type: "text", value: o.account || "", maxLength: 60 }), inv = h("input", { type: "checkbox", checked: !!o.invert }), bare = h("input", { type: "checkbox", checked: o.headerRow === -1 }), pname = h("input", { type: "text", maxLength: 40 });
    prof.addEventListener("change", () => { const p = profiles[prof.value]; if (!p) return; for (const k of ["delimiter", "dateOrder", "decimal"]) pick[k].value = p[k] || ""; acc.value = p.account || ""; inv.checked = !!p.invert; if (p.mapping) draw(p.mapping); });
    d.append(h("h2", {}, fill(T.dlgHead, x.name)), x.isNew ? h("p", { class: "note" }, fill(T.noHeader, x.name)) : h("p", { class: "hint" }, T.rereadNote),
      Object.keys(profiles).length ? h("label", { class: "inline" }, T.profile, prof) : "",
      h("div", { class: "grid" }, sel("delimiter", [["", T.auto], [";", ";"], [",", ","], ["\t", "Tab"], ["|", "|"]]), sel("dateOrder", [["", T.auto], ["DMY", "31.12.2026"], ["MDY", "12/31/2026"], ["YMD", "2026-12-31"]]), sel("decimal", [["", T.auto], [",", "1.234,56"], [".", "1,234.56"]]), h("label", {}, T.accountName, acc)),
      h("label", { class: "inline" }, bare, T.noHead), h("label", { class: "inline" }, inv, T.invert), h("h3", {}, T.columns), fields, h("div", { class: "grid" }, h("label", {}, T.profileName, pname)),
      h("div", { class: "row" }, h("button", { onclick: async () => {
        const opts = { ...baseOpts() };
        for (const k of ["delimiter", "dateOrder", "decimal"]) if (pick[k].value) opts[k] = pick[k].value;
        if (acc.value.trim()) opts.account = acc.value.trim();
        if (inv.checked) opts.invert = true;
        const m = {};
        for (const [f, s] of Object.entries(maps)) if (s.value !== "") m[f] = +s.value;
        if (x.isNew || bare.checked || JSON.stringify(m) !== start) { opts.mapping = m; opts.headerRow = bare.checked ? -1 : x.header.row; }
        if (pname.value.trim()) { profiles[pname.value.trim()] = { ...opts, symbolMap: undefined, rates: undefined }; remember(); }
        d.close();
        await run(async () => {
          const method = x.isNew ? "addFile" : "reprocess", args = x.isNew ? { name: x.name, bytes: x.bytes, opts } : { index: x.index, opts };
          const r = await engine.send(method, args);
          if (r.error) throw { code: r.error };
          engine.journal.push([method, args]);
          if (x.isNew) note(x.name, r.summary.files[r.file].totals.read);
          refresh(r.summary);
        });
      } }, T.reread), h("button", { class: "quiet", onclick: () => d.close() }, T.close)));
    d.showModal();
  }

  /* questions the program must not answer itself */
  function drawQuestions() {
    const box = $("ask");
    box.textContent = "";
    const again = async (i, opts) => run(async () => { const args = { index: i, opts }; const r = await engine.send("reprocess", args); if (r.error) throw { code: r.error }; engine.journal.push(["reprocess", args]); refresh(r.summary); });
    sum.files.forEach((f, i) => {
      if (f.dateAmbiguous) box.append(h("div", { class: "note" }, fill(f.dateMixed ? T.askDateMixed : T.askDate, f.name), h("div", { class: "row" }, f.dateChoices.map((c) => h("button", { onclick: () => again(i, { ...f.opts, dateOrder: c }) }, T[c.toLowerCase()])))));
    });
    const all = async () => run(async () => { for (let i = 0; i < sum.files.length; i++) { const args = { index: i, opts: { ...sum.files[i].opts, symbolMap, rates } }; const r = await engine.send("reprocess", args); if (r.error) throw { code: r.error }; engine.journal.push(["reprocess", args]); refresh(r.summary); } });
    const need = sum.currencyNeeds || { symbols: [], codes: [] };
    for (const s of need.symbols) {
      const sel = h("select", {}); options(sel, OptiParse.AMBIGUOUS.get(s === "kr" ? "KR" : s).map((c) => [c, c]));
      box.append(h("div", { class: "note" }, fill(T.askSymbol, s), sel, h("button", { onclick: () => { symbolMap = { ...symbolMap, [s]: sel.value }; all(); } }, T.setIt)));
    }
    for (const c of need.codes) {
      const inp = h("input", { type: "text", inputMode: "decimal", size: 10, placeholder: "0,0000", "aria-label": T.rateHint });
      box.append(h("div", { class: "note" }, fill(T.askRate, c), inp, book ? book.currency : "EUR", " ", h("button", { onclick: () => { const v = inp.value.trim().replace(",", "."); if (!/^\d{1,9}(\.\d{1,8})?$/.test(v) || Number(v) === 0) { inp.setAttribute("aria-invalid", "true"); inp.focus(); toast(T.rateBad, true); return; } rates = { ...rates, [c]: v }; all(); } }, T.setIt), h("small", {}, " " + T.rateHint)));
    }
  }

  /* ---------------------------------------------------------------- table */
  const SORT = { date: "date", amount: "cents", text: "text", cat: "cat", post: "post" };
  let sort = "", desc = false;
  function query() {
    const q = { search: $("q").value, status: $("fStatus").value, take: $("fTake").value, post: $("fPost").value, dir: $("fDir").value, account: $("fAccount").value, from: $("fFrom").value, to: $("fTo").value, min: parseMoney($("fMin").value), max: parseMoney($("fMax").value), sort, desc };
    return q;
  }
  async function loadRows() {
    if (!sum || !sum.read) return;
    const v = await engine.send("query", { ...query(), offset: page * PAGE, limit: PAGE });
    if (page && page * PAGE >= v.total) { page = 0; return loadRows(); }
    view = v;
    drawRows();
  }
  const why = (r) => (r.reasons || []).map(([k, v]) => fill(T.why[k] || k, k === "discount" || k === "partial" || k === "overpaid" ? money(v) : v)).join(" · ");
  function noteText(r) {
    const L = X.labels[lang], a = [r.codes.map((c) => L.codes[c] || c).join("; ")];
    if (r.dupOf) a.push(r.dupOf.line ? fill(T.dupOf, r.dupOf.line, r.dupOf.file || r.fileName) : fill(T.dupSheet, r.dupOf.sheet));
    if (r.orig !== null && r.orig !== undefined) a.push(`${r.cur} ${money(r.orig)}`);
    return a.filter(Boolean).join(" · ");
  }
  function drawRows() {
    const L = X.labels[lang], head = $("rows").tHead, body = $("rows").tBodies[0];
    /* the table is drawn again after every decision: the keyboard focus goes back to the same field of the same transaction */
    const was = document.activeElement, tr = was && body.contains(was) ? was.closest("tr") : null, FIELD = "input,select,button";
    const spot = tr && { id: tr.dataset.id, row: tr.sectionRowIndex, n: [...tr.querySelectorAll(FIELD)].indexOf(was) };
    head.textContent = ""; body.textContent = "";
    const th = (label, key) => h("th", key && sort === SORT[key] ? { "aria-sort": desc ? "descending" : "ascending" } : {}, key ? h("button", { onclick: () => { if (sort === SORT[key]) desc = !desc; else { sort = SORT[key]; desc = false; } page = 0; loadRows(); } }, label + (sort === SORT[key] ? (desc ? " ▼" : " ▲") : "")) : label);
    const boxAll = h("input", { type: "checkbox", "aria-label": T.pickAll, checked: view.rows.length > 0 && view.rows.every((r) => allPicked || picked.has(r.id_)), onchange: (e) => { allPicked = false; for (const r of view.rows) if (e.target.checked) picked.add(r.id_); else picked.delete(r.id_); drawRows(); } });
    head.append(h("tr", {}, h("th", {}, boxAll), th(T.hDate, "date"), th(T.hAmount, "amount"), th(T.hText, "text"), th(T.hCat, "cat"), th(T.hPost, "post"), th(T.hNote), th(T.hTake)));
    for (const r of view.rows) {
      const err = r.status === "error";
      const catIn = h("input", { type: "text", value: r.cat, list: "cats", disabled: err, "aria-label": T.hCat, onchange: (e) => edit([r.id_], { cat: e.target.value.trim() }) });
      const rateIn = h("input", { type: "text", class: "num", size: 5, inputMode: "decimal", value: r.rate === null ? "" : String(Math.round(r.rate * 1e4) / 100).replace(".", lang === "de" ? "," : "."), placeholder: T.noRate, disabled: err, "aria-label": T.setRate, onchange: (e) => { const v = rateOf(e.target.value); if (v === undefined) { e.target.setAttribute("aria-invalid", "true"); toast(fill(T.taxBad, r.line, Math.round((book ? book.maxRate : 0.3) * 100)), true); return; } edit([r.id_], { rate: v }); } });
      body.append(h("tr", { class: r.status + (r.take === 0 ? " out" : ""), "data-id": r.id_ },
        h("td", {}, h("input", { type: "checkbox", disabled: err, checked: allPicked || picked.has(r.id_), "aria-label": `${T.line} ${r.line}`, onchange: (e) => { if (allPicked) { allPicked = false; picked = new Set(view.rows.map((x) => x.id_)); } if (e.target.checked) picked.add(r.id_); else picked.delete(r.id_); drawBulk(); } })),
        h("td", {}, day(r.date) || r.rawDate || "", h("small", {}, `${T.line} ${r.line}`)),
        h("td", { class: "n" + (r.cents < 0 ? " neg" : "") }, r.cents === null ? r.rawAmount || "" : money(r.cents)),
        h("td", {}, r.raw !== undefined ? r.raw : r.text || "–", h("small", {}, r.purpose)),
        h("td", { class: "cat" }, err ? "" : ["pay", "cash", "paid"].includes(r.post) && book ? "–" : [catIn, " ", rateIn]),
        h("td", {}, err ? "" : postCell(r)),
        h("td", {}, h("span", { class: "pill " + r.status }, L.status[r.status]), h("small", {}, noteText(r))),
        h("td", {}, err ? "–" : takeCell(r))));
    }
    if (!view.rows.length) body.append(h("tr", {}, h("td", { colSpan: 8 }, T.none)));
    const names = ["", T.hDate, T.hAmount, T.hText, T.hCat, T.hPost, T.hNote, T.hTake];
    for (const tr of body.rows) for (const td of tr.cells) if (names[td.cellIndex]) td.dataset.h = names[td.cellIndex];
    if (spot) {
      const now = [...body.rows].find((x) => x.dataset.id === spot.id) || body.rows[Math.min(spot.row, body.rows.length - 1)], list = [...now.querySelectorAll(FIELD)].filter((x) => !x.disabled);
      const to = now.querySelectorAll(FIELD)[spot.n] || list[list.length - 1];
      if (to) to.focus({ preventScroll: true });
    }
    const from = page * PAGE;
    $("page").textContent = fill(T.page, { a: count(view.total ? from + 1 : 0), b: count(Math.min(view.total, from + PAGE)), n: count(view.total), s: money(view.sum) });
    $("prev").disabled = page === 0; $("next").disabled = from + PAGE >= view.total;
    drawBulk();
  }
  function rateOf(s) { s = s.replace("%", "").replace(",", ".").trim(); if (s === "") return null; const v = Number(s) / 100; return Number.isFinite(v) && v >= 0 && v <= (book ? book.maxRate : 0.3) ? Math.round(v * 1e6) / 1e6 : undefined; }
  function takeCell(r) {
    const s = h("select", { "aria-label": T.hTake, onchange: (e) => edit([r.id_], { take: +e.target.value }) });
    options(s, (r.take === 2 ? [2, 1, 0] : [1, 0]).map((k) => [k, T.take[k]]));
    s.value = r.take;
    return s;
  }
  function postOptions() { const k = book ? book.kinds : []; return [["open", T.post.open], ...(book ? [["pay", T.post.pay]] : []), ["inc", T.post.inc], ["exp", T.post.exp], ...k.map((n, i) => ["cash:" + i, n])]; }
  function postPatch(value) { return value.startsWith("cash:") ? { post: "cash", kind: +value.slice(5) } : { post: value }; }
  function postCell(r) {
    if (!book) return "–";
    const list = postOptions();
    if (r.post === "paid") list.push(["paid", T.post.paid]);
    const s = h("select", { "aria-label": T.hPost, onchange: (e) => { if (e.target.value === "pay") { open = r.id_; drawRows(); return; } if (e.target.value !== "paid") { open = null; edit([r.id_], postPatch(e.target.value)); } } });
    options(s, list);
    s.value = open === r.id_ ? "pay" : r.post === "cash" ? "cash:" + r.kind : r.post;
    const out = [s];
    if (open === r.id_) out.push(h("input", { type: "text", list: "invoices", placeholder: T.chooseInvoice, "aria-label": T.chooseInvoice, onchange: (e) => { open = null; edit([r.id_], { post: "pay", invoice: e.target.value.trim() }); } }));
    else if (r.doc) out.push(h("small", {}, r.doc));
    out.push(h("small", {}, (r.conf ? T.conf[r.conf] + ": " : "") + why(r)));
    return out;
  }
  async function edit(ids, patch) { await run(async () => { try { refresh(await engine.change("edit", { ids, patch })); } catch (e) { await loadRows(); throw e; } }); }

  function drawBulk() {
    const n = allPicked ? view.total : picked.size, box = $("bulk");
    show("bulk", n > 0);
    box.textContent = "";
    if (!n) return;
    const send = async (patch) => { await run(async () => { const a = allPicked ? { query: query(), patch } : { ids: [...picked], patch }; const s = await engine.change("edit", a); picked = new Set(); allPicked = false; refresh(s); }); };
    const cat = h("input", { type: "text", list: "cats", placeholder: T.setCat, "aria-label": T.setCat }), rate = h("input", { type: "text", class: "num", size: 6, placeholder: T.setRate, "aria-label": T.setRate });
    const post = h("select", { "aria-label": T.posting }); options(post, [["", T.posting + " …"], ...postOptions().filter((o) => o[0] !== "pay")]);
    box.append(h("b", {}, fill(allPicked ? T.allSelected : T.selected, { n: count(n) })), !allPicked && picked.size < view.total ? h("button", { class: "quiet", onclick: () => { allPicked = true; drawRows(); } }, fill(T.pickAll, { n: count(view.total) })) : null,
      h("button", { class: "quiet", onclick: () => send({ take: 1 }) }, T.take[1]), h("button", { class: "quiet", onclick: () => send({ take: 0 }) }, T.take[0]), cat, rate, book ? post : null,
      h("button", { onclick: () => { const p = {}; if (cat.value.trim()) p.cat = cat.value.trim(); if (rate.value.trim()) { const v = rateOf(rate.value); if (v === undefined) return toast(T.errors.rate_invalid, true); p.rate = v; } if (post.value) Object.assign(p, postPatch(post.value)); if (Object.keys(p).length) send(p); return undefined; } }, T.apply),
      h("button", { class: "quiet", onclick: () => { const r = view.rows.find((x) => picked.has(x.id_)); if (!r) return; const line = ruleText([{ kw: r.text.replace(/;/g, " ").slice(0, 40), scope: r.cents > 0 ? "in" : "out", cat: cat.value.trim() || r.cat, rate: r.rate }]); $("rules").value = line + "\n" + $("rules").value; $("rulesCard").open = true; $("rulesCard").scrollIntoView({ block: "center" }); } }, T.makeRule));
  }

  /* ---------------------------------------------------------------- overview, plan, hints */
  const goTo = (set) => { clearFilters(); set(); page = 0; loadRows(); $("rows").scrollIntoView({ block: "center" }); };
  /* The way to the finished workbook: what is done and what comes next */
  function drawGuide() {
    const list = $("guide"), s = sum && sum.read ? sum : null, G = T.guide;
    list.textContent = "";
    const step = (done, yes, no, act) => list.append(h("li", { class: done ? "done" : act ? "next" : "" }, h("span", { "aria-hidden": "true" }, done ? "✓" : "○"), " ", !done && act ? h("button", { class: "link", onclick: act }, no) : done ? yes : no));
    step(!!book, G.book, G.bookOpen, () => $("fileBook").click());
    step(!!s, fill(G.files, { n: s ? count(s.files.length) : 0 }), G.filesOpen, () => $("fileBank").click());
    if (!s) return;
    step(!s.error, G.errors, fill(G.errorsOpen, { n: count(s.error) }), () => goTo(() => { $("fStatus").value = "error"; }));
    step(!s.undecided, G.ask, fill(G.askOpen, { n: count(s.undecided) }), () => goTo(() => { $("fTake").value = "2"; }));
    if (book) step(false, G.ready, G.readyOpen, s.undecided ? null : () => $("takeover").scrollIntoView({ block: "center" }));
  }
  /* For every kind of unreadable row: what it means and what helps */
  function drawFixes() {
    const box = $("fixes"), codes = Object.keys(T.fix).filter((c) => sum.codes[c]), L = X.labels[lang].codes;
    box.textContent = "";
    if (!codes.length) return;
    box.append(h("details", { class: "note", open: sum.error > 0 && sum.error < 50 }, h("summary", {}, T.fixHead), h("ul", {}, codes.map((c) => h("li", {}, h("b", {}, `${L[c]} (${count(sum.codes[c])}): `), T.fix[c]))),
      sum.error ? h("button", { class: "quiet", onclick: () => goTo(() => { $("fStatus").value = "error"; }) }, T.fixShow) : null));
  }
  let numbering = "";
  function refresh(s) {
    /* other files mean other row numbers: a selection must never move to different transactions */
    const now = s.files.map((f) => f.name + "|" + f.size + "|" + f.totals.read).join("\n");
    if (now !== numbering) { numbering = now; picked = new Set(); allPicked = false; open = null; }
    sum = s;
    drawGuide();
    show("work", s.read > 0);
    drawFiles();
    drawQuestions();
    if (!s.read) return;
    const box = $("kpis");
    box.textContent = "";
    const kpi = (cls, value, label, set) => box.append(h(set ? "button" : "div", { class: "kpi " + cls, onclick: set ? () => { clearFilters(); set(); page = 0; loadRows(); } : null }, h("b", {}, value), label));
    kpi("", count(s.read), T.kRead, () => {});
    for (const k of ["ok", "review", "error", "dup"]) kpi(k, count(s[k]), T["k" + k[0].toUpperCase() + k.slice(1)], () => { $("fStatus").value = k; });
    if (s.undecided) kpi("review", count(s.undecided), T.kAsk, () => { $("fTake").value = "2"; });
    kpi("", money(s.income), T.kIn); kpi("", money(s.expense), T.kOut);
    options($("fAccount"), [["", T.account + ": " + T.all], ...Object.keys(s.accounts).filter(Boolean).map((a) => [a, a])], true);
    drawFixes();
    $("undo").disabled = !s.canUndo; $("redo").disabled = !s.canRedo;
    $("done").textContent = "";
    loadRows();
    drawPlan();
    if ($("hintsCard").open) drawHints();
  }
  async function drawPlan() {
    const p = await engine.send("plan", {}), box = $("plan");
    box.textContent = "";
    $("takeover").disabled = !book || !p.rows || p.undecided > 0;
    if (!book) { box.append(h("p", { class: "note info" }, T.planNone)); return; }
    const t = h("table", {}, h("thead", {}, h("tr", {}, T.planHead.map((x, i) => h("th", { class: i ? "n" : "" }, x)))), h("tbody"));
    for (const k of ["pay", "inc", "exp", "paid", "cash", "open", "skip"]) { const x = p.sums[k]; if (x) t.tBodies[0].append(h("tr", {}, h("td", {}, T.planTarget[k]), h("td", { class: "n" }, count(x.n)), h("td", { class: "n" + (x.sum < 0 ? " neg" : "") }, money(x.sum)))); }
    box.append(h("div", { class: "scroll", tabIndex: 0 }, t), h("p", { class: "hint" }, T.planOnce));
    const jump = (set) => h("button", { class: "quiet", onclick: () => goTo(set) }, T.planShow);
    if (p.undecided) box.append(h("p", { class: "note" }, fill(T.planUndecided, { n: count(p.undecided) }), " ", jump(() => { $("fTake").value = "2"; })));
    if (p.incomplete) box.append(h("p", { class: "note" }, fill(T.planIncomplete, { n: count(p.incomplete) }), " ", jump(() => { $("fStatus").value = "review"; })));
  }
  async function takeover() {
    const p = await engine.send("plan", {}), rest = [p.sums.open, p.sums.skip].reduce((a, s) => (s ? { n: a.n + s.n, sum: a.sum + s.sum } : a), { n: 0, sum: 0 });
    const wrong = sum.files.filter((f) => f.balances.some((b) => b.ok === false)).map((f) => f.name).join(", ");
    if (!window.confirm((wrong ? fill(T.takeBalance, { f: wrong }) + "\n\n" : "") + fill(T.takeConfirm, { n: count(p.rows), f: book.name }))) return;
    await run(async () => {
      const r = await engine.send("takeover", {}), q = r.protocol, name = book.name.replace(/\.xlsx$/i, "").replace(/_\d{4}-\d\d-\d\d_\d{4}$/, "") + "_" + stamp() + ".xlsx", copy = r.bytes.slice(), old = bookBytes, oldName = book.name;
      save(r.bytes, name, XLSX);
      const box = $("done");
      box.textContent = "";
      box.append(h("div", { class: "note good" }, h("b", {}, T.doneHead), h("p", {}, name), h("p", {}, fill(T.doneText, { n: count(q.rows), a: q.first, b: q.last })), rest.n ? h("p", {}, fill(T.doneRest, { n: count(rest.n), s: money(rest.sum) })) : "", h("p", {}, fill(T.doneSum, { x: money(q.assigned), y: money(q.ledger) })), h("p", {}, T.doneNext),
        h("div", { class: "row" }, h("button", { onclick: async () => { await engine.change("reset", {}); engine.journal = []; sum = null; drawGuide(); show("work", false); $("files").textContent = ""; $("ask").textContent = ""; box.textContent = ""; await engine.change("unlink", {}); book = null; bookBytes = null; drawBook(); await linkBook(name, copy); window.scrollTo(0, 0); } }, T.again),
          h("button", { class: "quiet", onclick: () => save(old, oldName.replace(/\.xlsx$/i, "") + (lang === "de" ? "_Sicherung_" : "_backup_") + stamp() + ".xlsx", XLSX) }, T.backup))));
    });
  }
  async function drawHints() {
    const list = await engine.send("insights", {}), ul = $("hints");
    ul.textContent = "";
    if (!list.length) ul.append(h("li", {}, T.hintsNone));
    for (const x of list) ul.append(h("li", {}, fill(T.hint[x.type], { t: x.text, a: money(x.amount), u: money(x.usual), d: day(x.date), p: T.period[x.period], n: x.count, s: x.share })));
  }
  function clearFilters() { for (const id of ["q", "fStatus", "fTake", "fPost", "fDir", "fAccount", "fFrom", "fTo", "fMin", "fMax"]) $(id).value = ""; picked = new Set(); allPicked = false; }

  /* ---------------------------------------------------------------- exports */
  async function exportAs(kind) {
    await run(async () => {
      const r = await engine.send("export", { kind, lang, decimal: $("decimal").value }), base = (lang === "de" ? "Bankdaten_" : "Bank_Data_") + stamp();
      if (kind === "tsv") { try { await navigator.clipboard.writeText(r.text); toast(fill(T.copied, { n: count(r.rows) })); } catch { toast(T.copyFail, true); } return; }
      if (kind === "xlsx") save(r.bytes, base + ".xlsx", XLSX);
      else save(r.bytes, (kind === "log" ? (lang === "de" ? "Protokoll_" : "Log_") + stamp() : base) + ".csv", "text/csv;charset=utf-8");
    });
  }

  /* ---------------------------------------------------------------- settings on this device (only after consent) */
  function remember() {
    if (!$("remember").checked) return;
    try { localStorage.setItem(STORE, JSON.stringify({ v: 1, lang, rules: $("rules").value, profiles, history })); show("forget", true); } catch { $("remember").checked = false; toast(T.storageFail, true); }
  }
  function useSettings(s) {
    if (!s || s.v !== 1) throw { code: "bad_profile" };
    if (typeof s.rules === "string" && s.rules.length < 200000) { $("rules").value = s.rules; rulesTouched = true; }
    if (s.profiles && typeof s.profiles === "object" && !Array.isArray(s.profiles)) for (const [k, p] of Object.entries(s.profiles).slice(0, 50)) if (p && typeof p === "object") {
      const c = {};
      for (const f of ["delimiter", "dateOrder", "decimal", "account"]) if (typeof p[f] === "string") c[f] = p[f].slice(0, 60);
      if (p.invert === true) c.invert = true;
      if (p.mapping && typeof p.mapping === "object") { c.mapping = {}; for (const f of Object.keys(T.fields)) if (Number.isInteger(p.mapping[f]) && p.mapping[f] >= 0 && p.mapping[f] < 500) c.mapping[f] = p.mapping[f]; }
      profiles = { ...profiles, [k.slice(0, 40)]: c };
    }
  }
  function drawHistory() {
    const box = $("history");
    box.textContent = "";
    if (!$("remember").checked || !history.length) return;
    box.append(h("details", {}, h("summary", {}, T.historyHead), h("ul", {}, history.map((x) => h("li", {}, fill(T.historyLine, { d: day(String(x.d)), f: String(x.f), n: count(+x.n || 0) }))))));
  }
  function diagnosis() {
    /* structure only: no names, texts, amounts, account numbers or file names */
    const o = { product: "Optivance Import Assistant " + VERSION, schema: SCHEMA.version, browser: navigator.userAgent, language: lang, worker: !engine.direct, workbook: book ? { language: book.lang, currency: OptiParse.CODES.includes(book.currency) ? book.currency : "other", bankRows: book.bankRows } : null,
      files: sum ? sum.files.map((f) => ({ format: f.format, encoding: f.encoding, warnings: f.warnings, dateAmbiguous: f.dateAmbiguous, dateMixed: f.dateMixed, balances: f.balances.map((b) => b.ok), sizeKB: Math.round(f.size / 1024), delimiter: f.delimiter, dateOrder: f.dateOrder, decimal: f.decimal, signConvention: f.signConvention, columns: Object.keys(f.mapping || {}), rows: f.totals.read, ok: f.totals.ok, review: f.totals.review, error: f.totals.error, dup: f.totals.dup, lineCheck: f.lineCheck })) : [], messages: sum ? sum.codes : {} };
    save(JSON.stringify(o, null, 1), "Optivance_Diagnose_" + stamp() + ".json", "application/json");
  }

  /* ---------------------------------------------------------------- move and check */
  const files2 = {};
  async function migrate() {
    await run(async () => {
      const r = await engine.send("migrate", { from: files2.old.bytes, to: files2.new.bytes }), g = r.log, box = $("moveOut");
      save(r.bytes, files2.old.name.replace(/\.xlsx$/i, "") + "_V6_" + stamp() + ".xlsx", XLSX);
      box.textContent = "";
      const t = h("table", {}, h("thead", {}, h("tr", {}, T.mTable.map((x, i) => h("th", { class: i ? "n" : "" }, x)))), h("tbody"));
      const num = (n) => (n === null ? "–" : new Intl.NumberFormat(locale(), { maximumFractionDigits: 2 }).format(n));
      for (const x of g.tables) t.tBodies[0].append(h("tr", { class: x.read === x.written ? "ok" : "review" }, h("td", {}, x.sheet), h("td", { class: "n" }, count(x.read)), h("td", { class: "n" }, count(x.written)), h("td", { class: "n" }, num(x.sum))));
      if (g.bank) t.tBodies[0].append(h("tr", { class: "ok" }, h("td", {}, SCHEMA.sheets.bdata[lang]), h("td", { class: "n" }, count(g.bank.rows)), h("td", { class: "n" }, count(g.bank.rows)), h("td", { class: "n" }, num(g.bank.sum))));
      box.append(h("p", { class: "note good" }, fill(T.mDone, { a: g.from, b: g.to })), h("div", { class: "scroll", tabIndex: 0 }, t), h("p", {}, fill(T.mFields, { n: count(g.fields) })));
      if (g.paidByDate) box.append(h("p", { class: "note info" }, fill(T.mPaid, { n: count(g.paidByDate) })));
      if (g.missed.length) box.append(h("div", { class: "note" }, h("b", {}, T.mMissed), h("ul", {}, g.missed.map(([k, name, n]) => h("li", {}, `${name}: ${T.mKind[k]}${n > 1 ? " (" + fill(T.mRows, { n: count(n) }) + ")" : ""}`)))));
      else box.append(h("p", { class: "note good" }, T.mNothing));
      box.append(h("p", {}, T.mAfter));
    });
  }
  async function inspect() {
    await run(async () => {
      const a = await engine.send("inspect", { bytes: files2.a.bytes }), b = files2.b ? await engine.send("inspect", { bytes: files2.b.bytes }) : null, box = $("checkOut");
      box.textContent = "";
      const num = (n) => new Intl.NumberFormat(locale(), { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(n), size = (n) => count(Math.round(n / 1024)) + " KB";
      const list = (x) => { const m = new Map(); for (const t of x.tables) { const key = t.sheet + (m.has(t.sheet) ? " (" + t.name + ")" : ""); m.set(key, t); } m.set(SCHEMA.sheets.bdata[x.lang], { rows: x.bankRows, sum: x.bankSum, lost: 0 }); return m; };
      box.append(h("p", { class: "note good" }, fill(T.cOk, { e: a.edition, v: a.version, s: size(a.size) }), a.sha256 ? h("small", {}, h("br"), "SHA-256 " + a.sha256) : null));
      const A = list(a), B = b ? list(b) : null;
      let diff = 0;
      const t = h("table", {}, h("thead", {}, h("tr", {}, T.cTable.slice(0, b ? 5 : 3).map((x, i) => h("th", { class: i ? "n" : "" }, x)))), h("tbody"));
      for (const k of new Set([...A.keys(), ...(B ? B.keys() : [])])) {
        const x = A.get(k), y = B && B.get(k), same = !B || (x && y && x.rows === y.rows && Math.abs(x.sum - y.sum) < 0.005) || ((!x || !x.rows) && (!y || !y.rows));
        if (!same) diff++;
        if ((x && x.rows) || (y && y.rows)) t.tBodies[0].append(h("tr", { class: same ? "ok" : "review" }, h("td", {}, k), h("td", { class: "n" }, x ? count(x.rows) : "–"), h("td", { class: "n" }, x ? num(x.sum) : "–"), B ? [h("td", { class: "n" }, y ? count(y.rows) : "–"), h("td", { class: "n" }, y ? num(y.sum) : "–")] : null));
        if (x && x.lost) box.append(h("p", { class: "note" }, fill(T.cLost, k, count(x.lost))));
      }
      if (B) box.append(h("p", { class: "note " + (diff ? "" : "good") }, diff ? fill(T.cDiff, { n: diff }) : T.cSame));
      box.append(h("div", { class: "scroll", tabIndex: 0 }, t));
    });
  }

  /* ---------------------------------------------------------------- wiring */
  function drop(boxId, inputId, fn) {
    const box = $(boxId), input = $(inputId);
    for (const ev of ["dragover", "dragleave", "drop"]) box.addEventListener(ev, (e) => { e.preventDefault(); box.classList.toggle("over", ev === "dragover"); if (ev === "drop" && e.dataTransfer.files.length) fn([...e.dataTransfer.files]); });
    input.addEventListener("change", () => { const f = [...input.files]; input.value = ""; if (f.length) fn(f); });
  }
  const single = (key, info, box, after) => async (list) => run(async () => { files2[key] = { name: list[0].name, bytes: await readFile(list[0]) }; $(info).textContent = list[0].name; $(box).classList.add("set"); after(); });
  drop("dropBook", "fileBook", (f) => run(async () => { const b = await readFile(f[0]); await linkBook(f[0].name, b); }));
  drop("dropBank", "fileBank", addFiles);
  const ready = () => { $("migrate").disabled = !(files2.old && files2.new); };
  drop("dropOld", "fileOld", single("old", "oldInfo", "dropOld", ready));
  drop("dropNew", "fileNew", single("new", "newInfo", "dropNew", ready));
  drop("dropA", "fileA", single("a", "aInfo", "dropA", inspect));
  drop("dropB", "fileB", single("b", "bInfo", "dropB", () => { if (files2.a) inspect(); }));
  for (const ev of ["dragover", "drop"]) window.addEventListener(ev, (e) => e.preventDefault());      // a file dropped beside the box must not replace the page
  const tabs = ["import", "move", "check"];
  tabs.forEach((t, i) => {
    $("tab-" + t).addEventListener("click", () => tabs.forEach((x) => { show("p-" + x, x === t); $("tab-" + x).setAttribute("aria-selected", String(x === t)); }));
    $("tab-" + t).addEventListener("keydown", (e) => { const d = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0; if (d) { const n = $("tab-" + tabs[(i + d + 3) % 3]); n.focus(); n.click(); } });
  });
  let typing = 0;
  for (const id of ["q", "fMin", "fMax"]) $(id).addEventListener("input", () => { clearTimeout(typing); typing = setTimeout(() => { page = 0; loadRows(); }, 250); });
  for (const id of ["fStatus", "fTake", "fPost", "fDir", "fAccount", "fFrom", "fTo"]) $(id).addEventListener("change", () => { page = 0; loadRows(); });
  $("clear").addEventListener("click", () => { clearFilters(); page = 0; loadRows(); });
  $("prev").addEventListener("click", () => { page--; loadRows(); });
  $("next").addEventListener("click", () => { page++; loadRows(); });
  $("undo").addEventListener("click", () => run(async () => refresh(await engine.change("undo", {}))));
  $("redo").addEventListener("click", () => run(async () => refresh(await engine.change("redo", {}))));
  $("unlink").addEventListener("click", () => run(async () => { book = null; bookBytes = null; drawBook(); refresh(await engine.change("unlink", {})); }));
  $("applyRules").addEventListener("click", applyRules);
  $("saveProfile").addEventListener("click", () => save(JSON.stringify({ v: 1, rules: $("rules").value, profiles }, null, 1), "Optivance_Import_Einstellungen.json", "application/json"));
  $("loadProfile").addEventListener("click", () => $("fileProfile").click());
  $("fileProfile").addEventListener("change", () => run(async () => { const f = $("fileProfile").files[0]; $("fileProfile").value = ""; if (!f) return; try { useSettings(JSON.parse(await f.text())); } catch { throw { code: "bad_profile" }; } await applyRules(); }));
  $("hintsCard").addEventListener("toggle", () => { if ($("hintsCard").open && sum) drawHints(); });
  $("takeover").addEventListener("click", takeover);
  for (const [id, kind] of [["xXlsx", "xlsx"], ["xCopy", "tsv"], ["xCsv", "csv"], ["xLog", "log"]]) $(id).addEventListener("click", () => exportAs(kind));
  $("decimal").addEventListener("change", (e) => { e.target.dataset.set = "1"; });
  $("migrate").addEventListener("click", migrate);
  $("cancel").addEventListener("click", () => engine.cancel());
  $("lang").addEventListener("change", (e) => { lang = e.target.value; applyLang(); remember(); });
  $("remember").addEventListener("change", () => { if ($("remember").checked) { remember(); drawHistory(); } else { try { localStorage.removeItem(STORE); } catch { /* storage not available */ } show("forget", false); drawHistory(); } });
  $("forget").addEventListener("click", () => { try { localStorage.removeItem(STORE); } catch { /* storage not available */ } history = []; profiles = {}; $("remember").checked = false; show("forget", false); drawHistory(); });
  $("diag").addEventListener("click", diagnosis);
  window.addEventListener("beforeunload", (e) => { if (sum && sum.read && engine.journal.some((s) => s[0] === "edit")) e.preventDefault(); });

  try { const raw = localStorage.getItem(STORE); if (raw) { const s = JSON.parse(raw); useSettings(s); if (s.lang === "de" || s.lang === "en") lang = s.lang; if (Array.isArray(s.history)) history = s.history.slice(0, 50); $("remember").checked = true; show("forget", true); } } catch { /* damaged or unavailable storage: start with defaults */ }
  engine.start();
  applyLang();
  if (document.documentElement.dataset.mode === "tools") { show("tab-import", false); $("tab-move").click(); for (const id of ["remember", "forget"]) $(id).closest("label, button").classList.add("hide"); }
})();
