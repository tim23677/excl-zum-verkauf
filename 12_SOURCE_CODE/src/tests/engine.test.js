// Unit tests of matching, hints, session, exports and the worker interface. Run: node --test engine.test.js  (needs SCHEMA=path or python3)
const test = require("node:test"), assert = require("node:assert/strict"), path = require("path"), { execFileSync } = require("child_process");
const M = require("../engine/match.js"), X = require("../engine/export.js"), Z = require("../engine/xlsx.js"), W = require("../engine/worker.js");
const { Session } = require("../engine/session.js");
const gen = path.join(__dirname, "..", "generator");
const S = JSON.parse(execFileSync("python3", ["-c", "import sys,json;sys.path.insert(0,sys.argv[1]);import schema;print(json.dumps(schema.make()))", gen], { maxBuffer: 1e8 }));
const enc = (s) => new TextEncoder().encode(s);

const inv = (id, net, more) => ({ id, type: "inv", date: "2026-01-10", cust: "Muster Handel GmbH", net, rate: 0.19, canc: false, ...more });
const book = (over) => M.buildBook({ invoices: [inv("RE-2026-0001", 10000), inv("RE-2026-0002", 20000, { cust: "Atelier Brandt", date: "2026-01-05" }), inv("GS-2026-0003", 5000, { type: "cn" }), inv("RE-2026-0004", 7000, { canc: true }), inv("RE-2026-0005", 10000, { cust: "Weiss KG" })],
  payments: [], expenses: [{ row: 9, id: "A0007", supp: "Cloudwerk Software", desc: "", ref: "R-88123", bank: "", paid: null, gross: 11900 }, { row: 10, id: "A0008", supp: "Druckerei Meier", desc: "", ref: "", bank: "IMP-1", paid: null, gross: 5000 }],
  customers: ["Weiss KG", "Muster Handel GmbH"], suppliers: ["Stahl Nord"], ownAccounts: ["DE02 1234"], ...over });
const row = (cents, text, more) => ({ date: "2026-02-01", cents, text, purpose: "", e2e: "", iban: "", cat: "", rate: null, codes: [], ruleNo: 0, ...more });
const post = (r, b) => { const p = M.propose(r, b || book()); return [p.post, p.conf, p.reasons.map((x) => x[0]).join(), p.parts.map((x) => x.inv + ":" + x.amt + ":" + x.type).join()]; };

test("invoice numbers are found in every usual spelling and never invented", () => {
  for (const t of ["RE-2026-0001", "re 2026 0001", "Rg. RE20260001 Danke", "RE/2026/0001"]) assert.equal(M.findInvoices(t, book()).length, 1, t);
  for (const t of ["RE-2026-00011", "2026", "0001", ""]) assert.equal(M.findInvoices(t, book()).length, 0, t);
});

test("payments of invoices", () => {
  assert.deepEqual(post(row(11900, "X", { purpose: "RE-2026-0001" })), ["pay", 3, "invoice_in_text,amount_equal", "RE-2026-0001:11900:pay"]);
  assert.deepEqual(post(row(11662, "X RE-2026-0001")), ["pay", 2, "invoice_in_text,discount", "RE-2026-0001:11662:pay,RE-2026-0001:238:disc"]);
  assert.deepEqual(post(row(5000, "X RE-2026-0001")), ["pay", 2, "invoice_in_text,partial", "RE-2026-0001:5000:pay"]);
  assert.deepEqual(post(row(12000, "X RE-2026-0001")), ["pay", 1, "invoice_in_text,overpaid", "RE-2026-0001:12000:pay"]);
  assert.deepEqual(post(row(35700, "RE-2026-0001 RE-2026-0002")), ["pay", 3, "invoice_in_text,amount_equal", "RE-2026-0001:11900:pay,RE-2026-0002:23800:pay"]);
  assert.deepEqual(post(row(30000, "RE-2026-0001 RE-2026-0002")), ["pay", 1, "invoice_in_text,partial", "RE-2026-0002:23800:pay,RE-2026-0001:6200:pay"]);
  assert.deepEqual(post(row(40000, "RE-2026-0001 RE-2026-0002")), ["pay", 1, "invoice_in_text,overpaid", "RE-2026-0002:23800:pay,RE-2026-0001:16200:pay"]);
  assert.deepEqual(post(row(-5950, "GS-2026-0003")), ["pay", 3, "invoice_in_text,amount_equal", "GS-2026-0003:5950:ref"]);
  assert.deepEqual(post(row(-1000, "GS-2026-0003")), ["pay", 1, "invoice_in_text,amount_differs", "GS-2026-0003:1000:ref"]);
  assert.equal(post(row(8330, "RE-2026-0004"))[0], "open", "a cancelled invoice is never paid");
});

test("settled invoices: refund, chargeback, second payment", () => {
  const paid = book({ payments: [{ inv: "RE-2026-0001", type: "pay", amt: 11900, bank: "" }] });
  assert.deepEqual(post(row(-11900, "RE-2026-0001"), paid).slice(0, 3), ["pay", 1, "invoice_in_text,refund"]);
  assert.deepEqual(post(row(-11900, "RE-2026-0001", { codes: ["reversal"] }), paid).slice(0, 3), ["pay", 1, "invoice_in_text,chargeback"]);
  assert.deepEqual(post(row(11900, "RE-2026-0001"), paid).slice(0, 3), ["open", 0, "invoice_in_text,invoice_settled"]);
  const b = book(), p = M.propose(row(11900, "RE-2026-0001"), b);
  M.reserve(p, b);
  assert.equal(post(row(11900, "RE-2026-0001"), b)[0], "open", "the same invoice is not settled twice within one file");
});

test("amount and name", () => {
  assert.deepEqual(post(row(23800, "ATELIER BRANDT")).slice(0, 3), ["pay", 2, "amount_equal,customer_name"]);
  assert.deepEqual(post(row(11900, "Unbekannt")).slice(0, 3), ["open", 0, "amount_candidates"]);
  assert.deepEqual(post(row(11900, "Weiss")).slice(2), ["amount_equal,customer_name", "RE-2026-0005:11900:pay"]);
});

test("expenses that are already recorded are only marked as paid", () => {
  assert.deepEqual(post(row(-11900, "Lastschrift", { purpose: "R-88123" })).slice(0, 3), ["paid", 3, "amount_equal,reference_in_text"]);
  assert.deepEqual(post(row(-5000, "Druckerei Meier")).slice(0, 3), ["paid", 2, "amount_equal,supplier_name"]);
  const b = book(), p = M.propose(row(-5000, "Druckerei Meier"), b);
  M.reserve(p, b);
  assert.notEqual(post(row(-5000, "Druckerei Meier"), b)[0], "paid");
});

test("movements without effect on the result", () => {
  const words = S.words.de.kinds, kind = (r) => { const p = M.propose(r, book()); return [p.post, words[p.kind]]; };
  assert.deepEqual(kind(row(-100, "X", { iban: "DE021234" })), ["cash", "Interner Transfer"]);
  assert.deepEqual(kind(row(-100, "Umbuchung")), ["cash", "Interner Transfer"]);
  assert.deepEqual(kind(row(-100, "Übertrag auf Tagesgeld")), ["cash", "Interner Transfer"]);
  assert.deepEqual(kind(row(100, "Privateinlage")), ["cash", "Privateinlage"]);
  assert.deepEqual(kind(row(-100, "Privatentnahme")), ["cash", "Privatentnahme"]);
  assert.deepEqual(kind(row(-100, "Finanzamt Köln")), ["cash", "Steuerzahlung"]);
  assert.deepEqual(kind(row(100, "Finanzamt Köln")), ["cash", "Steuererstattung"]);
  assert.deepEqual(kind(row(-100, "Darlehen Rate")), ["open", "Darlehen Tilgung"]);
});

test("category rules come last and need a rate to be likely", () => {
  assert.deepEqual(post(row(300, "Weiss KG", { cat: "Beratung", rate: 0.19, ruleNo: 2 })).slice(0, 2), ["inc", 2]);
  assert.deepEqual(post(row(-300, "Kiosk", { cat: "Büro", ruleNo: 2 })).slice(0, 2), ["exp", 1]);
  assert.deepEqual(post(row(-300, "Kiosk")).slice(0, 3), ["open", 0, "nothing_found"]);
});

test("tax is rounded half up and exact for very large amounts", () => {
  assert.equal(M.taxOf(50, 0.19), 10);                       // 9.5 -> 10
  assert.equal(M.taxOf(-50, 0.19), -10);
  assert.equal(M.taxOf(90071992547409, 0.19), 17113678584008);
  assert.equal(M.cents(1.005), 101); assert.equal(M.cents("x"), 0);
});

test("hints state facts from the data only", () => {
  const rows = []; let id = 0;
  const add = (date, cents, text) => rows.push({ id_: id++, date, cents, text });
  for (let m = 1; m <= 8; m++) { add(`2026-0${m}-03`, -100000, "Vermieter"); add(`2026-0${m}-05`, m === 8 ? -13000 : -10000, "Telefon"); if (m < 6) add(`2026-0${m}-10`, 50000, "Stammkunde"); add(`2026-0${m}-2${m}`, 1000 * m, "Kunde " + "ABCDEFGH"[m - 1]); }
  for (let m = 1; m <= 6; m++) add(`2026-0${m}-1${m}`, m === 6 ? -90000 : -2000, "Tankstelle");
  const h = M.insights(rows), types = (t) => h.filter((x) => x.type === t).map((x) => x.text);
  assert.ok(types("recurring").includes("Vermieter"));
  assert.deepEqual(types("rising"), ["Tankstelle", "Telefon"]);
  assert.deepEqual(types("missing"), ["Stammkunde"]);
  assert.deepEqual(types("unusual"), ["Tankstelle"]);
  assert.deepEqual(types("dependency"), ["Stammkunde"]);
  assert.deepEqual(M.insights([]), []);
});

const CSV = "Datum;Betrag;Name;Verwendungszweck;Auftragskonto\n01.03.2026;-850,00;Miete Buero;Maerz;Giro\n02.03.2026;1.190,00;Kunde A;Rechnung;Giro\n03.03.2026;-9,99;=Hosting;\"a;b\";Karte\n03.03.2026;-9,99;=Hosting;\"a;b\";Karte\n04.03.2026;abc;kaputt;;Giro\n";
function filled() { const s = new Session(S); s.addFile("a.csv", enc(CSV)); return s; }

test("session: search, filters, sorting and paging", () => {
  const s = filled(), n = (q) => s.query(q).total;
  assert.equal(n({}), 5);
  assert.deepEqual([n({ status: "error" }), n({ dir: "in" }), n({ dir: "out" }), n({ account: "Karte" }), n({ take: 2 }), n({ file: 0 }), n({ file: 1 })], [1, 1, 3, 2, 1, 5, 0]);
  assert.deepEqual([n({ search: "miete MAERZ" }), n({ search: "1190,00" }), n({ search: "9.99" }), n({ search: "nichts" })], [1, 1, 2, 0]);
  assert.deepEqual([n({ from: "2026-03-02", to: "2026-03-02" }), n({ min: 1000 }), n({ max: 999 }), n({ post: "inc" })], [1, 2, 2, 0]);
  assert.deepEqual(s.query({ sort: "cents" }).rows.map((r) => r.cents), [-85000, -999, -999, 119000, null]);
  assert.deepEqual(s.query({ sort: "cents", desc: true }).rows.map((r) => r.cents), [119000, -999, -999, -85000, null]);
  assert.equal(s.query({ offset: 4, limit: 10 }).rows.length, 1);
  assert.equal(s.query({}).rows[3].dupOf.line, 4);
});

test("session: undo restores everything, redo repeats it", () => {
  const s = filled(), before = JSON.stringify(s.rows);
  s.edit([0, 1], { cat: "Test", rate: 0.19 });
  s.edit([1], { take: 0 });
  const after = JSON.stringify(s.rows);
  s.undo(); s.undo();
  assert.equal(JSON.stringify(s.rows), before);
  s.undo();                                                  // nothing left: no effect
  s.redo(); s.redo(); s.redo();
  assert.equal(JSON.stringify(s.rows), after);
  s.edit([1], { cat: "" });
  assert.ok(s.rows[1].codes.includes("no_rule"));
  assert.throws(() => s.edit([0], { rate: 2 }), { code: "rate_invalid" });
  assert.equal(s.edit([4], { take: 1 }).taken, s.summary().taken, "error rows can never be taken over");
});

test("session: rules respect manual changes, files can be removed and read again", () => {
  const s = filled();
  s.edit([1], { cat: "Von Hand", rate: 0 });
  s.setRules([{ kw: "miete", scope: "out", cat: "Miete", rate: 0 }, { kw: "kunde", scope: "both", cat: "Umsatz", rate: 0.19 }, { kw: "hosting", scope: "both", cat: "IT", rate: 5 }]);
  assert.deepEqual(s.rows.slice(0, 3).map((r) => [r.cat, r.rate]), [["Miete", 0], ["Von Hand", 0], ["IT", null]]);
  assert.ok(s.rows[2].codes.includes("rate_invalid"));
  assert.equal(s.addFile("b.csv", enc(CSV)).summary.dup, 4, "the same file again is recognised");
  assert.equal(s.removeFile(0).read, 5);
  assert.equal(s.headerOf(0).cells[1], "Betrag"); assert.equal(s.headerOf(7), null);
  assert.equal(s.reprocess(0, { invert: true }).summary.income, 85999, "sign turned around");
  assert.equal(s.reprocess(0, { headerRow: 0, mapping: { date: 0 } }).error, "no_header");
  assert.equal(s.rows.length, 5, "a failed step keeps the previous state");
  assert.equal(s.addFile("x.csv", enc("nur text")).error, "no_header");
  assert.equal(s.configure({ baseCurrency: "USD" }).baseCurrency, "USD");
});

test("session without a workbook explains what is missing", async () => {
  const s = filled();
  await assert.rejects(s.takeover(), { code: "no_workbook" });
  await assert.rejects(s.export("csv", "de"), { code: "undecided" });
  assert.equal(s.bookInfo(), null);
  assert.equal(s.unlink().linked, false);
  await assert.rejects(s.linkWorkbook("x", enc("PK")), { code: "not_a_zip" });
});

test("exports: text stays text, numbers follow the chosen format", async () => {
  const s = filled();
  s.edit([3], { take: 1 }); s.edit([0], { cat: "Miete; warm", rate: 0.07 });
  const read = async (k, l, d) => { const r = await s.export(k, l, d); return r.text !== undefined ? r.text : new TextDecoder("utf-8", { ignoreBOM: true }).decode(r.bytes); };
  const tsv = (await read("tsv", "de", ",")).split("\r\n").map((x) => x.split("\t"));
  assert.equal(tsv.length, 4); assert.ok(tsv.every((x) => x.length === S.bank.length));
  assert.deepEqual(tsv[0].slice(0, 3), ["2026-03-01", "-850,00", "Miete Buero"]); assert.equal(tsv[2][2], "· =Hosting");
  assert.equal((await read("tsv", "en")).split("\t")[1], "-850.00");
  const csv = await read("csv", "de", ",");
  assert.ok(csv.startsWith("\ufeffDatum;Betrag")); assert.ok(csv.includes('"Miete; warm";7%'));
  const log = await read("log", "en", ".");
  assert.ok(log.includes("[abc]") && log.includes("Error"));
  const x = await s.export("xlsx", "en"), wb = await Z.Workbook.open(x.bytes);
  assert.deepEqual([...wb.sheets.keys()], ["Bank Data", "Log", "Control"]);
  const cells = await wb.cells("Bank Data");
  assert.equal(cells.get("B2").v, -850); assert.equal(cells.get("C4").v, "· =Hosting"); assert.ok([...cells.values()].every((c) => !c.f));
  const control = await wb.cells("Control");
  assert.equal(control.get("B2").v, 5); assert.equal(control.get("H2").v, 869.98);
});

test("notes and safe text", () => {
  for (const c of ["=1+1", "+1", "-1", "@x", "  =1", "\t=1"]) assert.ok(X.safeText(c).startsWith("· "), c);
  assert.equal(X.safeText("a\r\nb"), "a b"); assert.equal(X.safeText(null), ""); assert.equal(X.safeText("1-2"), "1-2");
  assert.equal(X.note({ codes: ["converted", "neu"], orig: 1050, cur: "USD", pairLine: 7, raw: "q" }, X.labels.en), "converted; neu (USD 10.50) (→ 7) [q]");
  assert.deepEqual(Object.keys(X.labels.de.codes).sort(), Object.keys(X.labels.en.codes).sort());
});

test("worker interface: order, errors and progress", async () => {
  const sent = [], scope = { postMessage: (m) => sent.push(m) };
  W.serve(scope);
  scope.onmessage({ data: { schema: S } });
  scope.onmessage({ data: { id: 1, method: "addFile", args: { name: "a", bytes: enc(CSV) } } });
  scope.onmessage({ data: { id: 2, method: "summary" } });
  scope.onmessage({ data: { id: 3, method: "constructor" } });
  scope.onmessage({ data: { id: 4, method: "takeover" } });
  scope.onmessage({ data: { id: 5, method: "export", args: { kind: "log", lang: "de" } } });
  for (let i = 0; i < 200 && !sent.some((m) => m.id === 5); i++) await new Promise((r) => setTimeout(r, 5));
  const by = (id) => sent.find((m) => m.id === id);
  assert.equal(by(2).result.read, 5); assert.equal(by(3).error.code, "unexpected"); assert.equal(by(4).error.code, "no_workbook"); assert.equal(by(5).error.code, "undecided");
  assert.ok(sent.some((m) => m.progress));
  const call = W.createHandler(S, () => {});
  await call("addFile", { name: "a", bytes: enc(CSV) });
  await call("edit", { query: { dir: "out" }, patch: { take: 0 } });
  assert.equal((await call("query", { take: 0 })).total, 4);
  for (const m of ["undo", "redo", "insights", "plan", "unlink", "reset"]) await call(m);
  await call("setRules", { rules: [] }); await call("configure", {});
  await assert.rejects(call("inspect", { bytes: enc("x") }), { code: "not_a_zip" });
});

test("invoice and credit note paid in one amount settle both", () => {
  const b = book({ invoices: [inv("RE-1", 100000), inv("GS-2", 2000, { type: "cn" })] });
  assert.deepEqual(post(row(116620, "RE-1 abzgl. GS-2"), b), ["pay", 3, "invoice_in_text,amount_equal", "RE-1:119000:pay,GS-2:2380:ref"]);
  assert.deepEqual(post(row(116000, "RE-1 abzgl. GS-2"), b).slice(0, 3), ["open", 0, "invoice_in_text,balance_differs"]);
});

test("numbers that differ only in separators are never mixed up", () => {
  const b = book({ invoices: [inv("2026-1-12", 100000), inv("2026-11-2", 50000)] });
  assert.deepEqual(post(row(59500, "Muster Handel 2026-11-2"), b).slice(3), ["2026-11-2:59500:pay"]);
  assert.deepEqual(post(row(59500, "Muster Handel 2026112"), b).slice(0, 3), ["open", 0, "number_unclear"]);
  const list = [{ id: "2026-1-12" }, { id: "2026-11-2" }, { id: "RE-7" }];
  assert.equal(M.invoiceOf(list, "2026-11-2").id, "2026-11-2");
  assert.equal(M.invoiceOf(list, "2026112"), null);
  assert.equal(M.invoiceOf(list, "re 7").id, "RE-7");
  assert.equal(M.invoiceOf(list, ""), null);
});

test("a plain number needs a fitting amount or name", () => {
  const b = book({ invoices: [inv("1002", 100000)] });
  assert.deepEqual(post(row(5000, "Fremder Kundennummer 1002"), b).slice(0, 3), ["open", 0, "number_only"]);
  assert.equal(post(row(5000, "Muster Handel 1002"), b)[2], "invoice_in_text,partial");
  assert.equal(post(row(119000, "Fremder 1002"), b)[1], 3);
});

test("entries made by hand are not booked again without a question", () => {
  const b = book({ recorded: [{ id: "A1", date: "2026-02-03", cents: -119000 }, { id: "E1", date: "2026-02-20", cents: 700 }] });
  const rent = row(-119000, "Vermieter", { cat: "Miete", rate: 0.19, ruleNo: 1 }), p = M.propose(rent, b);
  assert.deepEqual([p.post, p.conf, p.reasons[0]], ["exp", 1, ["already_recorded", "A1"]]);
  assert.equal(M.mustAsk(p), true);
  M.reserve(p, b);
  assert.equal(M.propose(rent, b).reasons[0][0], "rule", "one entry explains one transaction only");
  assert.equal(post(row(700, "x", { cat: "Beratung", rate: 0.19 }), b)[2], "rule", "19 days apart: a different transaction");
});

test("a rule never hides an open invoice with the same amount", () => {
  assert.deepEqual(post(row(11900, "Unbekannt Rechnung vom Mai", { cat: "Beratung", rate: 0.19, ruleNo: 1 })).slice(0, 3), ["open", 0, "amount_candidates"]);
});

test("converted amounts are not turned into cash discount", () => {
  const p = M.propose(row(97200, "RE-1", { orig: 108000 }), book({ invoices: [inv("RE-1", 100000, { rate: 0 })] }));
  assert.deepEqual([p.post, p.conf, p.parts.length, p.reasons[1]], ["pay", 1, 1, ["converted_differs", 2800]]);
});

test("money back lowers the side it belongs to", () => {
  const b = book({ categories: { inc: ["Beratung"], exp: ["Material"] }, expenses: [{ row: 5, id: "A5", supp: "Stahl Nord", desc: "", ref: "D-7799", bank: "", paid: false, gross: -11900 }] });
  assert.deepEqual(post(row(11900, "Stahl Nord D-7799", { cat: "Material", rate: 0.19 }), b).slice(0, 2), ["paid", 3]);
  assert.deepEqual(post(row(500, "Kiosk", { cat: "Material", rate: 0.19 }), b).slice(0, 3), ["exp", 1, "rule,expense_refund"]);
  assert.deepEqual(post(row(-500, "Kunde", { cat: "Beratung", rate: 0.19 }), b).slice(0, 3), ["inc", 1, "rule,income_refund"]);
});

test("texts keep their identity through the formula protection", () => {
  for (const t of ["-20260102.1", "=1+1", "＝1+1", "@x", "+49 170"]) { assert.ok(X.safeText(t).startsWith("· "), t); assert.equal(X.plainText(X.safeText(t)), t); }
  assert.equal(X.plainText("· normal"), "· normal");
});

test("damaged files with very many open tags or quotes end quickly", () => {
  const F = require("../engine/formats.js"), P = require("../engine/parse.js");
  const t0 = Date.now();
  for (const s of ["<Document>" + "<!--".repeat(80000), "<Document>" + "<a".repeat(80000)]) { let r; try { r = F.readCamt(s); } catch (e) { r = { error: String(e) }; } assert.ok(r.error, s.slice(0, 20)); }
  let n = 0;
  P.parseCSV('a"\n'.repeat(400000), ";", () => { n++; return true; });
  assert.equal(n, 400000);
  assert.ok(Date.now() - t0 < 4000, `${Date.now() - t0} ms`);
});

test("session: file without header, account names like __proto__, invoice errors without side effects", async () => {
  const s = new Session(S);
  let r = s.addFile("a.csv", enc("01.02.2026;100,00;Kunde A\n02.02.2026;200,00;Kunde B\n"), { headerRow: -1, mapping: { date: 0, amount: 1, text: 2 }, account: "__proto__" });
  assert.equal(r.summary.read, 2);
  assert.equal(r.summary.income, 30000);
  assert.deepEqual(Object.keys(r.summary.accounts), ["__proto__"]);
  assert.equal({}.rows, undefined);
  const before = JSON.stringify(s.rows[0]);
  assert.throws(() => s.edit([0], { post: "pay", invoice: "X" }), { code: "invoice_unknown" });
  assert.equal(JSON.stringify(s.rows[0]), before);
  assert.equal(s.summary().canUndo, false);
});

test("candidates, unclear suppliers and reserved items", () => {
  const p = M.propose(row(11900, "Unbekannt"), book());
  assert.deepEqual(p.reasons, [["amount_candidates", "RE-2026-0001, RE-2026-0005"]]);
  const two = book({ expenses: [1, 2].map((i) => ({ row: i, id: "A" + i, supp: "Stahl Nord", desc: "", ref: "", bank: "", paid: false, gross: 700 })) });
  assert.equal(post(row(-700, "Stahl Nord"), two)[0], "open", "two equal open expenses: no guess");
  const b = book(), part = M.propose(row(5000, "RE-2026-0001"), b);
  M.reserve(part, b);
  assert.deepEqual(post(row(6900, "Muster Handel"), b).slice(0, 2), ["pay", 2], "the rest is found by its amount");
  assert.deepEqual((b.byAmount.get(11900) || { list: [] }).list.map((i) => i.id), ["RE-2026-0005"]);
  M.reserve({ parts: [{ inv: "GIBTESNICHT", amt: 1, type: "pay" }], exp: 0 }, b);
});

test("hints: exact limits", () => {
  const r = (date, cents, text) => ({ date, cents, text, id_: 0 });
  const dep = (big) => M.insights([r("2026-01-01", big, "A"), r("2026-01-02", 3000, "B"), r("2026-01-03", 3000, "C")]).filter((x) => x.type === "dependency");
  assert.equal(dep(4000).length, 0, "exactly 40 % is not reported");
  assert.deepEqual(dep(4100).map((x) => [x.text, x.share]), [["A", 40.6]]);
  assert.equal(M.insights([r("2026-01-01", 9000, "A"), r("2026-01-02", 1000, "B")]).length, 0, "two customers are too few");
  const monthly = ["01", "02", "03", "04"].map((m) => r(`2026-${m}-01`, 10000, "Abo A"));
  const later = (day) => M.insights([...monthly, r(day, -1, "x")]).some((x) => x.type === "missing");
  assert.equal(later("2026-05-05"), false);
  assert.equal(later("2026-05-20"), true);
  assert.equal(M.insights([r("2026-01-01", 10000, "Abo A"), r("2026-02-01", 2000, "Abo A"), r("2026-03-01", 30000, "Abo A"), r("2026-04-01", 9000, "Abo A")]).some((x) => x.type === "recurring"), false, "very different amounts are not a pattern");
});

test("texts at the Excel limit and UTF-16 files", () => {
  const E = require("../engine/engine.js"), long = "x" + "y".repeat(40000);
  const res = E.run(enc(`Datum;Betrag;Name\n01.02.2026;1,00;${long}\n`), {});
  assert.deepEqual([res.rows[0].text.length, res.rows[0].text[0]], [32000, "x"]);
  const s = "Datum;Betrag;Name\n01.02.2026;1,00;Müller\n", be = new Uint8Array(2 + s.length * 2);
  be.set([0xfe, 0xff]);
  for (let i = 0; i < s.length; i++) { be[2 + 2 * i] = s.charCodeAt(i) >> 8; be[3 + 2 * i] = s.charCodeAt(i) & 255; }
  assert.equal(E.run(be, {}).rows[0].text, "Müller");
  const c1 = Uint8Array.from("Datum;Betrag;Name\n01.02.2026;1,00;M", (c) => c.charCodeAt(0));
  assert.equal(E.run(new Uint8Array([...c1, 0xfe, 0xff, 0x41]), {}).rows.length, 1, "0xff in the middle does not mean UTF-16");
});

test("equal instalments: an entry made by hand for the same invoice is asked about, for another one not", () => {
  const data = (n) => ({ payments: [{ inv: n, type: "pay", amt: 5950, bank: "" }], recorded: [{ id: "Z1", inv: n, date: "2026-02-01", cents: 5950 }] });
  assert.deepEqual(post(row(5950, "RE-2026-0001"), book(data("RE-2026-0001"))).slice(0, 3), ["pay", 1, "already_recorded,invoice_in_text,amount_equal"]);
  assert.equal(post(row(5950, "RE-9"), book({ ...data("RE-2026-0001"), invoices: [inv("RE-9", 5000), inv("RE-2026-0001", 10000)] }))[1], 3);
});

test("the longest invoice number wins", () => {
  const b = book({ invoices: [inv("RE-2026-002", 10000), inv("RE-2026-002-1", 20000)] });
  assert.deepEqual(M.findInvoices("RE-2026-002-1", b).map((i) => i.id), ["RE-2026-002-1"]);
  assert.deepEqual(M.findInvoices("RE-2026-002 und RE-2026-002-1", b).map((i) => i.id), ["RE-2026-002", "RE-2026-002-1"]);
  const three = book({ invoices: [inv("RE-7", 10000), inv("RE-7-1", 20000), inv("RE-7-10", 30000)] });
  assert.equal(M.findInvoices("RE-7 1 / RE-7-10", three).unclear.length, 2, "RE-7-1 is only a part of RE-7-10 here");
  assert.deepEqual(M.findInvoices("RE-7-1, RE-7-10", three).map((i) => i.id), ["RE-7-1", "RE-7-10"]);
  const day = book({ invoices: [inv("RE-7", 10000), inv("RE-7-12", 20000, { cust: "Brandt" })] });
  assert.deepEqual(post(row(11900, "Muster Handel", { purpose: "Zahlung RE-7 12.03.2026" }), day).slice(0, 3), ["open", 0, "number_unclear"], "the 12 is a day, not a part of the number");
  assert.equal(post(row(5000, "Unbekannt 2026-0044"), book({ invoices: [inv("2026-0044", 10000)] }))[2], "invoice_in_text,partial", "an exactly written number is enough");
});

test("refund amount of a settled invoice, smallest amounts, entries of the same day", () => {
  const paid = book({ payments: [{ inv: "RE-2026-0001", type: "pay", amt: 11900, bank: "" }] });
  assert.equal(post(row(-11900, "RE-2026-0001"), paid)[3], "RE-2026-0001:11900:ref");
  const cent = book({ invoices: [inv("RE-1", 1, { rate: 0 })] });
  assert.equal(post(row(1, "RE-1"), cent)[3], "RE-1:1:pay");
  assert.equal(post(row(1, "Muster Handel"), cent)[3], "RE-1:1:pay");
  assert.equal(post(row(1, "Fremd"), cent)[2], "amount_candidates");
  const b = book({ recorded: ["A", "B"].map((id) => ({ id, date: "2026-02-01", cents: 700 })) });
  M.reserve({ parts: [], exp: 0, known: { id: "B", day: M.propose(row(700, "x"), b).known.day }, cents: 700 }, b);
  assert.deepEqual(b.recorded.get(700).map((e) => e.id), ["A"]);
});

test("OFX amounts and leap days", () => {
  const P = require("../engine/parse.js"), F = require("../engine/formats.js");
  assert.deepEqual(["29.02.2000", "29.02.2100", "29.02.2024", "29.02.2023"].map((d) => P.parseDate(d, "DMY")), ["2000-02-29", null, "2024-02-29", null]);
  const ofx = (a) => F.readOfx(`<OFX><STMTRS><CURDEF>EUR<STMTTRN><DTPOSTED>20260401<TRNAMT>${a}<FITID>1</STMTTRN></STMTRS></OFX>`).records[0].amount;
  assert.deepEqual(["12.50", "-12,50", "1x", "5.00 S", "5.00 USD"].map(ofx), [1250, -1250, null, null, null]);
});
