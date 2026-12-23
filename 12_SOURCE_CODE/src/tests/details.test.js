// Small rules that a mutation test showed to be unguarded: limits, order, defaults. Run: node --test details.test.js
const test = require("node:test"), assert = require("node:assert/strict"), fs = require("fs"), os = require("os"), path = require("path"), { execFileSync } = require("child_process");
const E = require("../engine/engine.js"), M = require("../engine/match.js"), Z = require("../engine/xlsx.js"), { Session } = require("../engine/session.js");
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "details-")), at = (n) => path.join(tmp, n);
execFileSync("python3", [path.join(__dirname, "make_books.py"), at("b.xlsx"), at("s.json")], { stdio: "pipe" });
const S = JSON.parse(fs.readFileSync(at("s.json"), "utf8")), BOOK = new Uint8Array(fs.readFileSync(at("b.xlsx")));
test.after(() => fs.rmSync(tmp, { recursive: true, force: true }));
const enc = (s) => new TextEncoder().encode(s), csv = (rows) => enc("Datum;Betrag;Name;Verwendungszweck;Auftragskonto\n" + rows.map((r) => r.join(";")).join("\n"));
const open = async (rows, bytes) => { const s = new Session(S); await s.linkWorkbook("b.xlsx", bytes || BOOK); if (rows) s.addFile("a.csv", csv(rows)); return s; };
/* the same workbook with some cells changed: {"Sheet!A1": value} */
const changed = (cells) => {
  execFileSync("python3", ["-c", "import sys,json,openpyxl\nwb=openpyxl.load_workbook(sys.argv[1])\nfor k,v in json.loads(sys.argv[3]).items():\n s,a=k.split('!');wb[s][a]=v\nwb.save(sys.argv[2])", at("b.xlsx"), at("c.xlsx"), JSON.stringify(cells)], { stdio: "pipe" });
  return new Uint8Array(fs.readFileSync(at("c.xlsx")));
};
const book = (more) => M.buildBook({ invoices: [], payments: [], expenses: [], recorded: [], categories: { inc: ["Beratung"], exp: ["Material"] }, ...more });
const inv = (id, net, more) => ({ id, type: "inv", date: "2026-03-01", cust: "Kunde", net, rate: 0, canc: false, ...more });
const row = (cents, purpose, more) => ({ cents, text: "Name", purpose, e2e: "", date: "2026-04-01", cat: "", rate: null, ruleNo: 1, codes: [], iban: "", ...more });

test("one cent counts in collective payments and loans", () => {
  const b = book({ invoices: [inv("RE-101", 10000), inv("RE-102", 5000, { date: "2026-03-02" })] });
  assert.deepEqual(M.propose(row(10001, "RE-101 RE-102"), b).parts, [{ inv: "RE-101", amt: 10000, type: "pay" }, { inv: "RE-102", amt: 1, type: "pay" }]);
  assert.equal(M.propose(row(1, "Darlehen"), book()).kind, M.KIND.loanIn);
  assert.equal(M.propose(row(-1, "Darlehen"), book()).kind, M.KIND.loanOut);
});

test("the older invoice is settled first, whatever the order in the workbook and in the text", () => {
  const list = [inv("RE-203", 3000, { date: "2026-03-03" }), inv("RE-201", 1000), inv("RE-202", 2000, { date: "2026-03-02" })];
  assert.deepEqual(M.propose(row(2500, "RE-203 RE-202 RE-201"), book({ invoices: list })).parts.map((p) => [p.inv, p.amt]), [["RE-201", 1000], ["RE-202", 1500]]);
});

test("an amount of zero is neither a refund nor a payment", () => {
  const b = book({ invoices: [inv("RE-301", 10000)], payments: [{ inv: "RE-301", type: "pay", amt: 10000 }] });
  const p = M.propose(row(0, "RE-301"), b);
  assert.deepEqual([p.post, p.parts, p.reasons.map((x) => x[0])], ["open", [], ["invoice_in_text", "invoice_settled"]]);
  assert.deepEqual(M.propose(row(0, "x", { cat: "Material", rate: 0 }), b).reasons.map((x) => x[0]), ["rule"]);
  assert.deepEqual(M.propose(row(0, "x", { cat: "Beratung", rate: 0 }), b).post, "exp");
  assert.deepEqual(M.propose(row(1, "x", { cat: "Material", rate: 0 }), b).reasons.map((x) => x[0]), ["rule", "expense_refund"]);
  assert.deepEqual(M.propose(row(-1, "x", { cat: "Beratung", rate: 0 }), b).reasons.map((x) => x[0]), ["rule", "income_refund"]);
});

test("money back for a settled invoice is a refund, money in is not", () => {
  const b = () => book({ invoices: [inv("RE-401", 10000)], payments: [{ inv: "RE-401", type: "pay", amt: 10000 }] });
  assert.deepEqual(M.propose(row(-2500, "RE-401"), b()).parts, [{ inv: "RE-401", amt: 2500, type: "ref" }]);
  assert.equal(M.propose(row(-2500, "RE-401", { codes: ["reversal"] }), b()).reasons[1][0], "chargeback");
  assert.equal(M.propose(row(2500, "RE-401"), b()).post, "open");
});

test("three open invoices of the same amount are named as candidates", () => {
  const b = book({ invoices: [1, 2, 3, 4].map((n) => inv("RE-50" + n, 7000, { cust: "Fremd" + n })) }), p = M.propose(row(7000, "ohne Nummer"), b);
  assert.deepEqual([p.post, p.reasons], ["open", [["amount_candidates", "RE-501, RE-502, RE-503"]]]);
});

test("discount: exactly at the limit yes, one cent more is a partial payment, never after a first payment", () => {
  const b = (paid) => book({ invoices: [inv("RE-601", 10000)], payments: paid ? [{ inv: "RE-601", type: "pay", amt: paid }] : [] });
  assert.deepEqual(M.propose(row(9700, "RE-601"), b()).reasons[1], ["discount", 300]);
  assert.deepEqual(M.propose(row(9699, "RE-601"), b()).reasons[1], ["partial", 301]);
  assert.deepEqual(M.propose(row(8900, "RE-601"), b(1000)).reasons[1], ["partial", 100]);
  assert.deepEqual(M.propose(row(9001, "RE-601"), b(1000)).reasons[1], ["overpaid", 1]);
});

test("entries made by hand: five days apart is asked, six is not", () => {
  const b = () => book({ recorded: [{ id: "E1", date: "2026-04-01", cents: 500 }] });
  assert.equal(M.propose(row(500, "x", { date: "2026-04-06" }), b()).known.id, "E1");
  assert.equal(M.propose(row(500, "x", { date: "2026-03-27" }), b()).known.id, "E1");
  assert.equal(M.propose(row(500, "x", { date: "2026-04-07" }), b()).known, undefined);
  assert.equal(M.propose(row(501, "x", { date: "2026-04-01" }), b()).known, undefined);
});

test("hints name the first text, the usual amount and the period", () => {
  const rows = ["01", "02", "03", "04", "05"].map((m, i) => ({ date: `2026-${m}-05`, cents: i === 4 ? -40000 : -1000, text: "Abo " + (i + 1), id_: i }));
  const out = M.insights(rows);
  assert.deepEqual(out.find((x) => x.type === "unusual"), { type: "unusual", text: "Abo 1", dir: "out", amount: 40000, usual: 1000, date: "2026-05-05", id: 4 });
  const steady = M.insights(rows.map((r) => ({ ...r, cents: r.id_ === 4 ? -1100 : -1000 })));
  assert.deepEqual(steady.map((x) => [x.type, x.text, x.period, x.amount, x.count, x.usual]), [["rising", "Abo 1", undefined, 1100, undefined, 1000], ["recurring", "Abo 1", "month", 1000, 5, undefined]]);
  assert.deepEqual(M.insights(rows.slice(0, 2)), []);
  const inRows = (last) => [["2026-01-05", 1000], ["2026-02-05", 1000], ["2026-03-05", 1000]].map(([date, cents], i) => ({ date, cents, text: "Miete", id_: i })).concat({ date: last, cents: -1, text: "x", id_: 9 });
  assert.ok(M.insights(inRows("2026-04-15")).some((x) => x.type === "missing"));
  assert.ok(!M.insights(inRows("2026-04-14")).some((x) => x.type === "missing"));
  const share = M.insights([["A", 4100], ["B", 3000], ["C", 2900]].map(([text, cents], i) => ({ date: "2026-01-01", cents, text, id_: i })));
  assert.deepEqual(share, [{ type: "dependency", text: "A", share: 41 }]);
});

test("new rows start without posting and unknown rows are ignored when editing", async () => {
  const s = new Session(S);
  s.addFile("a.csv", csv([["01.04.2026", "5,00", "A", "", ""]]));
  const r = s.rows[0];
  assert.deepEqual([r.post, r.exp, r.kind, r.doc, r.conf, r.manual, r.asked, r.known, r.take, r.parts, r.reasons], ["open", 0, -1, "", 0, 0, false, null, 1, [], []]);
  s.edit([0, 99], { take: 0 });
  assert.equal(s.rows[0].take, 0);
  s.undo();
  assert.equal(s.rows[0].take, 1);
  assert.throws(() => s.edit([0], { post: "pay", invoice: "R1" }), { code: "invoice_unknown" });
  for (const rate of [-0.01, 0.31, "0.19", NaN]) assert.throws(() => s.edit([0], { rate }), { code: "rate_invalid" });
  s.edit([0], { rate: 0.3 });
  assert.equal(s.rows[0].net, 385);
});

test("columns for the manual mapping come from the first real header line", () => {
  const s = new Session(S), h = s.header(enc("Kontoauszug\n\nDatum;Betrag\n01.01.2026;5,00\n"));
  assert.deepEqual(h, { delimiter: ";", row: 2, cells: ["Datum", "Betrag"], sample: ["01.01.2026", "5,00"] });
  assert.equal(s.header(enc("nur Text\nnoch einer")).row, 0);
  s.addFile("a.csv", csv([["01.04.2026", "5,00", "A", "", ""]]));
  assert.deepEqual([s.headerOf(0).row, s.headerOf(0).cells[0], s.headerOf(1)], [0, "Datum", null]);
});

test("new rules replace the findings of the old ones", () => {
  const s = new Session(S);
  s.configure({ rules: [{ kw: "MIETE", scope: "both", cat: "Miete", rate: 0.9 }] });
  s.addFile("a.csv", csv([["01.04.2026", "-5,00", "Miete", "", ""], ["01.04.2026", "-6,00", "Rest", "", ""]]));
  assert.deepEqual(s.rows.map((r) => r.codes), [["rate_invalid"], ["no_rule"]]);
  s.setRules([{ kw: "MIETE", scope: "both", cat: "Miete", rate: 0.19 }, { kw: "REST", scope: "both", cat: "Material", rate: 0 }]);
  assert.deepEqual(s.rows.map((r) => [r.codes, r.status]), [[[], "ok"], [[], "ok"]]);
  s.setRules([]);
  assert.deepEqual(s.rows.map((r) => [r.codes, r.status]), [[["no_rule"], "review"], [["no_rule"], "review"]]);
});

test("master data and odd cells of the workbook are read as they are", async () => {
  const s = await open();
  assert.deepEqual([s.book.data.customers, s.book.data.suppliers], [["Bergmann Technik", "Atelier Brandt"], ["Stahl Nord"]]);
  const sheet = S.sheets.set.de, wb = await Z.Workbook.open(BOOK, S), t = wb.tables.get("tblInv");
  const column = t.columns.findIndex((c) => c.name === S.tables.tblInv.cols.date.de), cell = `${t.sheet}!${Z.colName(t.ref.c1 + column)}${t.ref.r1 + 1}`;
  const odd = await open(null, changed({ [cell]: "gestern" }));
  assert.deepEqual([odd.book.data.invoices[0].date, odd.book.data.invoices[0].canc], ["", true], "a text is no date, the invoice does not count");
  await assert.rejects(open(null, changed({ [`${sheet}!B6`]: "=\"EUR\"" })), { code: "not_calculated", detail: `${sheet}!B6` });
});

test("rows to decide are counted, not planned", async () => {
  const s = await open([["10.04.2026", "1.190,00", "Bergmann", "R1", ""], ["15.04.2026", "-5,00", "Übertrag", "", ""]]);
  const p = s.planInfo();
  assert.deepEqual([p.undecided, p.rows, p.sums], [1, 1, { pay: { n: 1, sum: 119000 } }]);
  assert.deepEqual([s.rows[0].codes, s.rows[0].status], [[], "ok"], "a payment needs no category");
});

test("the limit for the sum of all transactions is reached exactly, not one cent earlier", async () => {
  const rows = [["14.04.2026", "7,77", "Fremd", "?", ""]], s = await open(rows);
  s.book.known = [{ cents: E.MAX_SUM - 777 }];
  assert.equal((await s.takeover()).protocol.rows, 1);
  s.book.known = [{ cents: E.MAX_SUM - 776 }];
  await assert.rejects(s.takeover(), { code: "sum_too_large" });
});

test("a paid expense must still exist with the same amount", async () => {
  const rows = [["11.04.2026", "-238,00", "Lieferant", "L-4711", ""]], s = await open(rows), row = s.rows[0].exp;
  s.rows[0].exp = 999;
  await assert.rejects(s.takeover(), { code: "control_total" });
  s.rows[0].exp = row;
  s.book.data.expenses.find((e) => e.row === row).gross = 23801;
  await assert.rejects(s.takeover(), { code: "control_total" });
});

test("the bank sheet names the document that belongs to each transaction", async () => {
  const s = await open([["10.04.2026", "1.190,00", "Bergmann", "R1", "K1"], ["11.04.2026", "-238,00", "Lieferant", "L-4711", "K1"], ["12.04.2026", "-85,00", "Vermieter", "MIETE", "K1"], ["13.04.2026", "-20,00", "Inhaber", "Privatentnahme", "K1"], ["14.04.2026", "7,77", "Fremd", "?", "K1"], ["15.04.2026", "8,88", "Weg", "?", "K1"]]);
  s.edit([5], { take: 0 });
  const { bytes } = await s.takeover(), wb = await Z.Workbook.open(bytes), lines = [], place = {};
  await wb.readList(S.sheets.bdata.de, S.bankHeaderRow, (v) => lines.push(v), (h) => S.bank.forEach((c) => { place[c.key] = h.indexOf(c.de); }));
  const col = (k) => lines.map((v) => v[place[k]]);
  assert.deepEqual(col("ref"), ["IMP-000001", "IMP-000002", "IMP-000003", "IMP-000004", "IMP-000005", "IMP-000006"]);
  assert.deepEqual(col("doc").map((x) => x || ""), ["R1", "A2", "IMP-000003", "IMP-000004", "", ""]);
  assert.deepEqual(col("amt"), [1190, -238, -85, -20, 7.77, 8.88]);
  assert.deepEqual(col("account"), Array(6).fill("K1"));
});

test("progress is reported at the start and every 20,000 rows", () => {
  const calls = [];
  E.run(enc("Datum;Betrag\n" + "01.01.2026;1\n".repeat(20001)), { onProgress: (...a) => calls.push(a) });
  assert.deepEqual(calls.filter((c) => c[0] === "check").map((c) => c[1]), [0, 20000, 20001]);
});
