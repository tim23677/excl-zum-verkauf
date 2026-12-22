// The session with a connected workbook: reading, proposals, filters, plan, takeover and what is really written. Run: node --test session.test.js
const test = require("node:test"), assert = require("node:assert/strict"), fs = require("fs"), os = require("os"), path = require("path"), { execFileSync } = require("child_process");
const Z = require("../engine/xlsx.js"), { Session } = require("../engine/session.js");
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "session-"));
execFileSync("python3", [path.join(__dirname, "make_books.py"), path.join(tmp, "b.xlsx"), path.join(tmp, "s.json")], { stdio: "pipe" });
const S = JSON.parse(fs.readFileSync(path.join(tmp, "s.json"), "utf8")), BOOK = new Uint8Array(fs.readFileSync(path.join(tmp, "b.xlsx")));
test.after(() => fs.rmSync(tmp, { recursive: true, force: true }));
const enc = (rows) => new TextEncoder().encode("Datum;Betrag;Name;Verwendungszweck;Auftragskonto\n" + rows.map((r) => r.join(";")).join("\n"));
const open = async (rows, bytes) => { const s = new Session(S), r = await s.linkWorkbook("b.xlsx", bytes || BOOK); if (rows) s.addFile("a.csv", enc(rows)); return [s, r]; };
const view = (s, i) => { const r = s.rows[i]; return [r.post, r.conf, r.take, r.parts.map((p) => `${p.inv}:${p.amt}:${p.type}`).join() || r.doc || ""]; };

test("the workbook is read completely", async () => {
  const [s, r] = await open();
  assert.deepEqual(r.book.invoices, [{ id: "R1", cust: "Bergmann Technik", open: 119000, date: "2026-03-01" }, { id: "R2", cust: "Atelier Brandt", open: 49500, date: "2026-03-02" }, { id: "G4", cust: "Bergmann Technik", open: -10000, date: "2026-03-04" }]);
  assert.equal(r.book.openExpenses, 1);
  assert.deepEqual([r.book.currency, r.book.lang, r.book.maxRate, r.book.bankRows, r.book.capacity], ["EUR", "de", 0.3, 0, 1048571]);
  assert.deepEqual(r.book.rates, [0, 0.07, 0.19]);
  assert.deepEqual(r.rules, [{ kw: "MIETE", scope: "out", cat: "Miete", rate: 0 }]);
  assert.deepEqual(s.book.data.recorded, [{ id: "Z1", inv: "R2", date: "2026-03-09", cents: 9500 }, { id: "Z3", inv: "G4", date: "2026-03-09", cents: -1900 }, { id: "E1", date: "2026-03-05", cents: 10000 }, { id: "A1", date: "2026-03-02", cents: -119000 }, { id: "G1", date: "2026-03-06", cents: 30000 }]);
  assert.deepEqual(s.book.data.expenses.map((e) => [e.id, e.gross, e.paid]), [["A1", 119000, true], ["A2", 23800, false], ["A3", 0, false]]);
  assert.equal(s.book.method, "Überweisung");
});

const ROWS = [["10.04.2026", "1.190,00", "Bergmann", "R1", "K1"], ["11.04.2026", "-238,00", "Lieferant", "L-4711", "K1"], ["12.04.2026", "-85,00", "Vermieter", "MIETE", "K1"], ["13.04.2026", "-20,00", "Inhaber", "Privatentnahme", "K2"],
  ["14.04.2026", "7,77", "Fremd", "?", "K2"], ["31.02.2026", "1,00", "kaputt", "", "K2"], ["15.04.2026", "-5,00", "Übertrag", "", "K2"], ["06.03.2026", "300,00", "Inhaber", "Privateinlage", "K2"]];

test("proposals, decisions, filters and totals", async () => {
  const [s] = await open(ROWS);
  assert.deepEqual([0, 1, 2, 3, 4, 6, 7].map((i) => view(s, i)), [["pay", 2, 1, "R1:119000:pay"], ["paid", 3, 1, "A2"], ["exp", 2, 1, ""], ["cash", 2, 1, ""], ["open", 0, 1, ""], ["cash", 1, 2, ""], ["cash", 1, 2, ""]]);
  const t = s.summary();
  assert.deepEqual([t.read, t.error, t.undecided, t.taken, t.skipped, t.income, t.expense], [8, 1, 2, 5, 0, 119777, 34300]);
  assert.deepEqual({ ...t.accounts }, { K1: { rows: 3, in: 119000, out: 32300 }, K2: { rows: 5, in: 777, out: 2000 } });
  assert.deepEqual(t.posts, { pay: { n: 1, sum: 119000, sure: 0 }, paid: { n: 1, sum: -23800, sure: 1 }, exp: { n: 1, sum: -8500, sure: 0 }, cash: { n: 1, sum: -2000, sure: 0 }, open: { n: 1, sum: 777, sure: 0 } });
  assert.deepEqual([t.files[0].now.error, t.codes.date_invalid, t.codes.no_rule], [1, 1, 1]);
  const n = (q) => s.query(q).total;
  assert.deepEqual([n({}), n({ status: "error" }), n({ post: "cash" }), n({ take: "2" }), n({ dir: "in" }), n({ dir: "out" }), n({ account: "K1" }), n({ file: 0 }), n({ file: 1 })], [8, 1, 3, 2, 4, 4, 3, 8, 0]);
  assert.deepEqual([n({ from: "2026-04-12" }), n({ to: "2026-04-11" }), n({ min: 23800 }), n({ max: 2000 }), n({ search: "bergmann r1" }), n({ search: "7,77" }), n({ search: "238.00" }), n({ search: "nix" })], [4, 3, 3, 4, 1, 1, 1, 0]);
  assert.deepEqual(s.query({ sort: "cents" }).rows.map((r) => r.id_).slice(0, 3), [1, 2, 3]);
  assert.deepEqual(s.query({ sort: "cents", desc: true, limit: 2, offset: 1 }).rows.map((r) => r.id_), [7, 4]);
  assert.equal(s.query({ account: "K1" }).sum, 86700);
});

test("editing, undo and redo change exactly the chosen rows", async () => {
  const [s] = await open(ROWS), before = JSON.stringify(s.rows);
  s.edit([4], { cat: "Beratung", rate: 0.07 });
  assert.deepEqual([s.rows[4].post, s.rows[4].net, s.rows[4].status, s.rows[4].conf], ["inc", 726, "ok", 3]);
  s.edit([4, 5], { cat: "" });
  assert.deepEqual([s.rows[4].status, s.rows[4].codes, s.rows[5].cat], ["review", ["no_rule"], ""], "an error row is never edited");
  s.edit([6], { post: "cash", kind: 2 });
  assert.deepEqual([s.rows[6].take, s.rows[6].kind, s.rows[6].conf], [1, 2, 3]);
  const after = JSON.stringify(s.rows);
  for (let i = 0; i < 3; i++) s.undo();
  assert.equal(JSON.stringify(s.rows), before);
  for (let i = 0; i < 3; i++) s.redo();
  assert.equal(JSON.stringify(s.rows), after);
  assert.equal(s.summary().canRedo, false);
  s.edit([1], { post: "pay", invoice: "g4" });
  assert.deepEqual(view(s, 1), ["pay", 3, 1, "G4:23800:ref"]);
  s.setRules([{ kw: "FREMD", scope: "both", cat: "Material", rate: 0.19 }]);
  assert.deepEqual([s.rows[2].cat, s.rows[4].cat, s.summary().canUndo], ["", "", false], "rows changed by hand keep their category");
});

test("an invoice is not settled twice, also over several files and after a decision by hand", async () => {
  const [s] = await open([["10.04.2026", "1.190,00", "Bergmann", "R1", ""]]);
  s.addFile("b.csv", enc([["11.04.2026", "1.190,00", "Bergmann", "R1", ""]]));
  assert.deepEqual([view(s, 0)[0], view(s, 1)[0]], ["pay", "open"]);
  s.edit([0], { take: 0 });
  s.addFile("c.csv", enc([["12.04.2026", "1.190,00", "Bergmann", "R1", ""]]));
  assert.equal(view(s, 2)[0], "pay", "a row that is left out does not settle the invoice");
  s.removeFile(0);
  assert.equal(s.rows.length, 2);
  assert.deepEqual([view(s, 0)[0], view(s, 1)[0]], ["pay", "open"]);
});

test("plan and written workbook agree in every field", async () => {
  const [s] = await open(ROWS);
  await assert.rejects(s.takeover(), { code: "undecided", detail: "2" });
  s.edit([6], { take: 1 });
  s.edit([7], { take: 0 });
  s.edit([4], { cat: "Beratung", rate: 0.07 });
  s.edit([2], { rate: null });
  let p = s.planInfo();
  assert.deepEqual([p.undecided, p.incomplete, p.incompleteIds, p.rows, p.sums.open.n], [0, 1, [2], 7, 1]);
  s.edit([2], { rate: 0 });
  p = s.planInfo();
  assert.deepEqual(p.sums, { pay: { n: 1, sum: 119000 }, paid: { n: 1, sum: -23800 }, exp: { n: 1, sum: -8500 }, cash: { n: 2, sum: -2500 }, inc: { n: 1, sum: 777 }, skip: { n: 1, sum: 30000 } });
  const { bytes, protocol } = await s.takeover();
  assert.deepEqual([protocol.rows, protocol.first, protocol.last, protocol.assigned, protocol.ledger, protocol.bankTotal, protocol.settled], [7, "IMP-000001", "IMP-000007", 84977, 84977, 114977, 1]);
  const wb = await Z.Workbook.open(bytes), table = async (t) => (await wb.tableRows(t)).filter((r) => !r.empty).map((r) => r.values), day = (d) => Z.serial(d);
  const pay = (await table("tblPay")).at(-1);
  assert.deepEqual([pay["Zahlungs-ID"], pay.Zahlungsdatum, pay["Rechnungsnr."], pay.Art, pay["Betrag brutto (positiv)"], pay.Zahlungsart, pay.Bankreferenz], ["IMP-000002", day("2026-04-10"), "R1", "Zahlung", 1190, "Überweisung", "IMP-000002"]);
  const exp = await table("tblExp"), A2 = exp.find((e) => Object.values(e)[0] === "A2"), rent = exp.at(-1);
  assert.deepEqual([A2["Bezahlt am"], A2.Bankreferenz], [day("2026-04-11"), "IMP-000003"]);
  assert.deepEqual([rent.Kategorie, rent.Netto, rent.Steuersatz, rent["Bezahlt am"], rent.Bankreferenz], ["Miete", 85, 0, day("2026-04-12"), "IMP-000004"]);
  const inc = (await table("tblInc")).at(-1);
  assert.deepEqual([inc.Kategorie, inc.Netto, inc.Steuersatz, inc.Bankreferenz], ["Beratung", 7.26, 0.07, "IMP-000006"]);
  const cash = (await table("tblCash")).slice(-2).map((r) => [r.Art, r["Betrag (+ Zugang, − Abgang)"], r.Bankreferenz]);
  assert.deepEqual(cash, [["Privatentnahme", -20, "IMP-000005"], ["Interner Transfer", -5, "IMP-000007"]]);
  /* second round: everything is known, numbers continue */
  const [t] = await open(ROWS, bytes), sum = t.summary();
  assert.deepEqual([sum.dup, sum.taken, sum.error, t.book.nextRef, t.book.bankRows], [7, 0, 1, 8, 7]);
  t.addFile("n.csv", enc([["20.04.2026", "-238,00", "Lieferant", "L-4711", "K1"]]));
  assert.equal(view(t, 8)[0], "open", "a settled expense is not proposed again");
  t.unlink();
  assert.deepEqual([t.summary().dup, t.summary().linked], [0, false]);
});

test("supplier credit notes and refunds are written on their own side", async () => {
  const [s] = await open([["10.04.2026", "50,00", "Vermieter", "MIETE zurück", ""], ["11.04.2026", "-30,00", "Atelier", "Erstattung", ""]]);
  s.edit([0], { cat: "Miete", rate: 0, post: "exp" });
  s.edit([1], { cat: "Beratung", rate: 0, post: "inc" });
  const { bytes, protocol } = await s.takeover(), wb = await Z.Workbook.open(bytes);
  assert.equal(protocol.ledger, 2000);
  assert.equal((await wb.tableRows("tblExp")).filter((r) => !r.empty).at(-1).values.Netto, -50);
  assert.equal((await wb.tableRows("tblInc")).filter((r) => !r.empty).at(-1).values.Netto, -30);
});

test("a decision to leave a transaction out survives new rules and undo restores the question", async () => {
  const [s] = await open([["10.04.2026", "50,00", "Vermieter", "MIETE zurück", ""], ["02.03.2026", "-1.190,00", "Vermieter", "MIETE", ""]]);
  s.setRules([{ kw: "MIETE", scope: "both", cat: "Miete", rate: 0 }]);
  assert.deepEqual(s.rows.map((r) => [r.post, r.take, r.reasons.at(-1)[0]]), [["exp", 2, "expense_refund"], ["exp", 2, "rule"]]);
  assert.equal(s.rows[1].reasons[0][0], "already_recorded");
  s.edit([0, 1], { take: 0 });
  s.setRules([{ kw: "MIETE", scope: "both", cat: "Büro", rate: 0 }]);
  assert.deepEqual(s.rows.map((r) => r.take), [0, 0]);
  s.edit([0], { take: 1 });
  s.undo();
  assert.equal(s.rows[0].take, 0);
  s.addFile("b.csv", enc([["03.03.2026", "-1.190,00", "Vermieter", "MIETE", ""]]));
  assert.deepEqual([s.rows[2].take, s.rows[2].reasons[0][0]], [1, "rule"], "the entry made by hand already explains the first transaction");
});

test("refund amounts, private contributions, texts and currency are written exactly", async () => {
  const [s] = await open([["10.04.2026", "300,00", "Inhaber", "Privateinlage", ""], ["11.04.2026", "-40,00", "Bergmann", "G4 Teil", ""]]);
  s.edit([1], { post: "pay", invoice: "G4" });
  assert.deepEqual([s.rows[0].kind, s.rows[1].parts], [0, [{ inv: "G4", amt: 4000, type: "ref" }]]);
  const { bytes, protocol } = await s.takeover(), wb = await Z.Workbook.open(bytes, S);
  assert.deepEqual([protocol.incomplete, protocol.cash, protocol.payments], [0, 1, 1]);
  const cash = (await wb.tableRows("tblCash")).filter((r) => !r.empty).at(-1).values, pay = (await wb.tableRows("tblPay")).filter((r) => !r.empty).at(-1).values;
  assert.deepEqual([cash.Beschreibung, cash.Art], ["Inhaber – Privateinlage", "Privateinlage"]);
  assert.deepEqual([pay.Art, pay["Betrag brutto (positiv)"]], ["Rückerstattung", 40]);
});

test("currencies: the workbook decides the base, open questions are listed, the log holds what was not taken", async () => {
  const s = new Session(S), csv = (rows) => new TextEncoder().encode("Datum;Betrag;Währung;Name\n" + rows.join("\n"));
  s.addFile("a.csv", csv(["01.02.2026;1,00;USD;A", "02.02.2026;2,00;$;B", "03.02.2026;3,00;EUR;C"]));
  assert.deepEqual([s.summary().currencyNeeds, s.summary().income], [{ symbols: ["$"], codes: ["USD"] }, 300]);
  s.edit([2], { cat: "Beratung", rate: 0 });
  assert.deepEqual([(await s.export("log", "de", ",")).rows, (await s.export("csv", "de", ",")).rows], [2, 1]);
  s.edit([2], { take: 0 });
  assert.deepEqual([(await s.export("log", "de", ",")).rows, (await s.export("csv", "de", ",")).rows], [3, 0]);
  assert.throws(() => s.edit([2], { rate: 0.31 }), { code: "rate_invalid" });
});

test("changing the category keeps the posting the user has chosen; a payment needs no category", async () => {
  const [s] = await open(ROWS);
  s.edit([3], { post: "cash", kind: 1 });
  s.edit([3], { cat: "Material" });
  assert.deepEqual([s.rows[3].post, s.rows[3].kind], ["cash", 1]);
  s.edit([4], { post: "pay", invoice: "R2" });
  assert.deepEqual([s.rows[4].codes, s.rows[4].status], [[], "ok"]);
});
