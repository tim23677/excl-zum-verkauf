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

/* ---- second mutation test (6.2.0): faults that went unnoticed */
const mt = (closing, line = ":61:2603020302C100,00NTRFNONREF") => enc([":20:X", ":25:DE1/2", ":28C:1/1", ":60F:C260301EUR0,00", line, ":86:166?00Text?20Zahlung?32Meier", ...(closing === null ? [] : [":62F:" + closing])].join("\r\n") + "\r\n");

test("a closing balance that is cut off anywhere is noticed", () => {
  for (const cut of ["C", "C26", "C26033", "C260331", "C260331E", "C260331EU", "C260331EUR", "C260331EUR10"]) assert.equal(E.run(mt(cut), {}).error, "file_incomplete", cut);
  assert.equal(E.run(mt("C260331EUR100,00"), {}).error, undefined);
});

test("an unreadable transaction of a statement is an error, not a reversal", () => {
  const r = E.run(mt("C260331EUR100,00", ":61:26XX020302C100,00NTRFNONREF"), {}).rows[0];
  assert.deepEqual([r.status, r.codes.includes("reversal"), r.cents], ["error", false, null]);
});

test("CAMT with a prefix in front of every name, OFX with an open CDATA section", () => {
  const ntry = "<Ntry><Amt Ccy='EUR'>5.00</Amt><CdtDbtInd>CRDT</CdtDbtInd><Sts>BOOK</Sts><BookgDt><Dt>2026-01-02</Dt></BookgDt></Ntry>";
  const plain = `<Document xmlns="urn:iso:std:iso:20022:tech:xsd:camt.053.001.08"><BkToCstmrStmt><Stmt>${ntry}</Stmt></BkToCstmrStmt></Document>`;
  const named = plain.replace(/<(\/?)([A-Z])/g, "<$1ns2:$2").replace("xmlns=", "xmlns:ns2=");
  assert.deepEqual(E.run(enc('<?xml version="1.0"?>' + named), {}).rows.map((r) => r.cents), [500]);
  const ofx = (name) => enc(`OFXHEADER:100\nDATA:OFXSGML\n\n<OFX><BANKMSGSRSV1><STMTTRNRS><STMTRS><CURDEF>EUR<BANKTRANLIST><STMTTRN><TRNTYPE>CREDIT<DTPOSTED>20260102<TRNAMT>5.00<FITID>1<NAME>${name}</STMTTRN></BANKTRANLIST></STMTRS></STMTTRNRS></BANKMSGSRSV1></OFX>`);
  assert.equal(E.run(ofx("<![CDATA[Meier & Co]]>"), {}).rows[0].text, "Meier & Co");
  assert.equal(E.run(ofx("<![CDATA[Meier & Co"), {}).error, "ofx_invalid");
});

test("a column of S and H without a title is found below introductory lines and damaged records", () => {
  const s = E.run(enc('Auszug;Nr;1;x\nDatum;Betrag;;Name\n01.03.2026;5,00;S;A\n02.03.2026;6,00;H;B\n'), {});
  assert.deepEqual(s.rows.map((r) => r.cents), [-500, 600]);
  const damaged = E.run(enc('Datum;Betrag;;Name\n01.03.2026;5,00;S;A\n02.03.2026;"6,00"x;Q;B\n03.03.2026;7,00;H;C\n'), {});
  assert.deepEqual(damaged.rows.map((r) => [r.status === "error", r.cents]), [[false, -500], [true, null], [false, 700]]);
});

test("the year in front is recognised in a statement that covers three years", () => {
  const r = E.run(enc("Datum;Betrag;Name\n24-01-05;1,00;A\n25-06-17;2,00;B\n26-02-28;3,00;C\n"), {});
  assert.deepEqual([r.dateOrder, r.dateAmbiguous, r.rows.map((x) => x.date)], ["YMD", false, ["2024-01-05", "2025-06-17", "2026-02-28"]]);
});

test("tax is exact for large round amounts", () => {
  for (const [net, rate, tax] of [[19000000, 0.19, 3610000], [7000000, 0.07, 490000], [-19000000, 0.19, -3610000], [50, 0.19, 10], [0, 0.19, 0]]) assert.equal(Math.abs(M.taxOf(net, rate) - tax), 0, String(net));
});

test("a settled document in the text takes no part in the payment, one with a single cent left does", () => {
  const b = (left) => book({ invoices: [inv("RE-701", 10000), inv("RE-702", 5000)], payments: [{ inv: "RE-702", type: "pay", amt: 5000 - left }] });
  assert.deepEqual(M.propose(row(10000, "RE-701 RE-702"), b(0)).parts, [{ inv: "RE-701", amt: 10000, type: "pay" }]);
  assert.deepEqual(M.propose(row(10001, "RE-701 RE-702"), b(1)).parts.map((p) => p.amt), [10000, 1]);
  const credit = book({ invoices: [inv("RE-701", 10000), inv("RE-702", 5000), inv("GS-703", 1, { type: "cn" })], payments: [{ inv: "RE-702", type: "pay", amt: 4999 }] });
  assert.deepEqual(M.propose(row(10000, "RE-701 RE-702 GS-703"), credit).parts.map((p) => [p.inv, p.amt, p.type]), [["RE-701", 10000, "pay"], ["RE-702", 1, "pay"], ["GS-703", 1, "ref"]]);
});

test("only a certain payment outweighs an entry made by hand", () => {
  const recorded = [{ id: "E9", inv: "", date: "2026-04-01", cents: 4000 }];
  const part = M.propose(row(4000, "RE-801"), book({ invoices: [inv("RE-801", 10000)], recorded }));
  assert.deepEqual([part.post, part.conf, part.reasons[0]], ["pay", 1, ["already_recorded", "E9"]]);
  const full = M.propose(row(10000, "RE-801"), book({ invoices: [inv("RE-801", 10000)], recorded: [{ ...recorded[0], cents: 10000 }] }));
  assert.deepEqual([full.conf, full.known], [3, undefined]);
  const own = book({ recorded }); own.ownAccounts.add("DE1");
  assert.deepEqual(M.propose(row(4000, "x", { iban: "DE1" }), own).reasons[0], ["already_recorded", "E9"]);
  assert.equal(M.propose(row(5, "nichts"), book()).exp, 0);
  assert.equal(M.propose(row(0, "Darlehen"), book()).kind, M.KIND.loanOut);
});

test("hints do not depend on the order of the rows, and need both a factor and an amount", () => {
  const rows = (list, text = "Abo") => list.map(([date, cents], i) => ({ date, cents, text, id_: i })), months = (a) => rows(a.map((c, i) => [`2026-0${i + 1}-05`, c]));
  const list = months([-1000, -1000, -1000, -1000]);
  assert.deepEqual(M.insights([list[2], list[0], list[3], list[1]]).map((x) => x.type), ["recurring"]);
  assert.deepEqual(M.insights(months([-10, -10, -10, -10, -100])).filter((x) => x.type === "unusual"), [], "ten times, but less than 50");
  assert.deepEqual(M.insights(months([-100000, -100000, -100000, -100000, -106000])).filter((x) => x.type === "unusual"), [], "60 more, but nearly the same");
  assert.equal(M.insights(months([-10000, -11400, -11400])).find((x) => x.type === "rising").usual, 10700);
  const share = M.insights([["A", 4500], ["B", 4500], ["C", 1000]].map(([text, cents], i) => ({ date: "2026-01-01", cents, text, id_: i })));
  assert.deepEqual(share.map((x) => x.text), ["A", "B"]);
});

test("one cent of income is income, rows left out give no hints, unreadable rows are found by their text", () => {
  const s = new Session(S);
  s.addFile("a.csv", csv([["01.01.2026", "0,01", "A", "", ""], ["05.02.2026", "-9,00", "Abo", "", ""], ["05.03.2026", "-9,00", "Abo", "", ""], ["05.04.2026", "-9,00", "Abo", "", ""], ["99.99.2026", "1,00", "Kaputt", "Sonderwort", ""]]));
  s.edit([0, 1, 2, 3], { take: 1 });
  const sum = s.summary();
  assert.deepEqual([sum.income, sum.expense, sum.accounts[""].in], [1, 2700, 1]);
  assert.deepEqual(s.insights().map((x) => x.type), ["recurring"]);
  s.edit([1, 2, 3], { take: 0 });
  assert.deepEqual(s.insights(), []);
  assert.deepEqual(s.query({ search: "sonderwort" }).rows.map((r) => r.line), [6]);
});

test("two hundred steps can be undone, the oldest one is dropped after that", () => {
  const s = new Session(S);
  s.addFile("a.csv", csv([["01.01.2026", "1,00", "A", "", ""]]));
  const undo = (steps) => { for (let i = 1; i <= steps; i++) s.edit([0], { cat: "K" + i }); let n = 0; while (s.summary().canUndo) { s.undo(); n++; } return [n, s.rows[0].cat]; };
  assert.deepEqual(undo(200), [200, ""]);
  assert.deepEqual(undo(201), [200, "K1"]);
});

test("the unknown invoice is named", async () => {
  const s = await open([["01.04.2026", "5,00", "A", "", ""]]);
  assert.throws(() => s.edit([0], { post: "pay", invoice: "X9" }), { code: "invoice_unknown", detail: "X9" });
});

test("entries without a number are named by invoice or description", async () => {
  const wb = await Z.Workbook.open(BOOK, S), cells = {};
  for (const [table, col] of [["tblPay", "id"], ["tblInc", "id"], ["tblCash", "id"]]) {
    const t = wb.tables.get(table), c = t.columns.findIndex((x) => x.name === S.tables[table].cols[col].de);
    for (let r = t.ref.r1 + 1; r <= t.ref.r1 + 3; r++) cells[`${t.sheet}!${Z.colName(t.ref.c1 + c)}${r}`] = null;
  }
  const s = await open(null, changed(cells)), ids = s.book.data.recorded.map((e) => e.id);
  assert.ok(ids.includes("R2") && ids.includes("bar"), ids.join());
});

test("the columns for the manual mapping are read from the start of a large file, also without a header line", () => {
  const s = new Session(S), head = "Spalte ä;Zwei\n", big = new Uint8Array(262145).fill(120);
  big.set(enc(head)); big[262143] = 0xc3; big[262144] = 0xa4;                 // the cut goes through a letter
  assert.deepEqual(s.header(big).cells, ["Spalte ä", "Zwei"]);
  const opts = { mapping: { date: 0, amount: 1 } }, t = new Session(S);
  t.addFile("a.csv", enc("01.03.2026;5,00\n02.03.2026;6,00\n"), opts);
  assert.deepEqual([t.headerOf(0).row, t.headerOf(0).cells], [0, ["01.03.2026", "5,00"]]);
});

test("references: a word of four characters, at the very end of the text, in a long list", () => {
  const expenses = Array.from({ length: 200 }, (_, i) => ({ row: i + 2, id: "B" + (7000 + i), supp: "", desc: "", ref: String(1000 + i), bank: "", paid: false, gross: 5000 }));
  const p = M.propose(row(-5000, "Beleg 1150"), book({ expenses }));
  assert.deepEqual([p.post, p.exp, p.reasons[1]], ["paid", 152, ["reference_in_text", "B7150"]]);
});

test("the usual amount is the middle one, whatever the order", () => {
  const rows = [-1000, -1100, -40000, -1200, -1050].map((cents, i) => ({ date: `2026-0${i + 1}-05`, cents, text: "Abo", id_: i }));
  assert.deepEqual(M.insights(rows).filter((x) => x.type === "unusual").map((x) => [x.amount, x.usual]), [[40000, 1100]]);
});

test("the last year may equal the first day, and four-digit years at the end prove the order", () => {
  const order = (...dates) => { const r = E.run(enc("Datum;Betrag;Name\n" + dates.map((d, i) => `${d};${i + 1},00;A${i}`).join("\n") + "\n"), {}); return [r.dateOrder, r.dateAmbiguous]; };
  assert.deepEqual(order("26-01-26", "26-03-30"), ["YMD", false]);
  assert.deepEqual(order("13/04/2026", "05/04/2026"), ["DMY", false]);
});

test("a file that begins with a letter in two bytes, or with a separator in quotes", () => {
  const P = require("../engine/parse.js");
  assert.equal(P.decode(new Uint8Array([0xc3, 0xbc, 0x20, 0xfc])).mixed, P.decode(new Uint8Array([0x20, 0xc3, 0xbc, 0x20, 0xfc])).mixed);
  assert.deepEqual(P.decode(new Uint8Array([0xc3, 0xbc, 0x20, 0xfc])), { ...P.decode(new Uint8Array([0x20, 0xc3, 0xbc, 0x20, 0xfc])), text: P.decode(new Uint8Array([0xc3, 0xbc, 0x20, 0xfc])).text });
  const out = [];
  P.parseCSV('"a;b";c\n', ";", (c) => { out.push(c); return true; });
  assert.deepEqual(out, [["a;b", "c"]]);
});

test("text outside the root element is refused", () => {
  const ntry = "<Ntry><Amt Ccy='EUR'>5.00</Amt><CdtDbtInd>CRDT</CdtDbtInd><Sts>BOOK</Sts><BookgDt><Dt>2026-01-02</Dt></BookgDt></Ntry>";
  const doc = `<Document xmlns="urn:iso:std:iso:20022:tech:xsd:camt.053.001.08"><BkToCstmrStmt><Stmt>${ntry}</Stmt></BkToCstmrStmt></Document>`;
  assert.equal(E.run(enc('<?xml version="1.0"?>' + doc), {}).rows.length, 1);
  assert.equal(E.run(enc('<?xml version="1.0"?>Rest' + doc), {}).error, "xml_invalid");
});

test("the mark of this program is only taken away in front of a formula character", () => {
  const known = (text) => E.run(csv([["01.04.2026", "5,00", "Meier", "", ""]]), { known: [{ account: "", date: "2026-04-01", cents: 500, text, purpose: "", id: "", e2e: "", ref: "" }] }).rows[0].status;
  assert.equal(known("Meier"), "dup");
  assert.notEqual(known("· Meier"), "dup");
});

test("rows that cannot be read do not count in the sum of the view", () => {
  const s = new Session(S);
  s.addFile("a.csv", csv([["01.04.2026", "5,00", "A", "", ""], ["99.99.2026", "7,00", "B", "", ""]]));
  assert.deepEqual([s.rows[1].status, s.rows[1].cents, s.query({}).sum], ["error", 700, 500]);
});

test("money in and money out both count towards the limit of the sum", async () => {
  const s = await open([["14.04.2026", "7,77", "Fremd", "?", ""]]);
  s.book.known = [{ cents: -(E.MAX_SUM - 776) }];
  await assert.rejects(s.takeover(), { code: "sum_too_large" });
});

test("a posting without its target is left open and named", async () => {
  const s = await open([["10.04.2026", "-20,00", "Inhaber", "Privatentnahme", ""], ["11.04.2026", "-238,00", "Lieferant", "L-4711", ""]]);
  assert.deepEqual(s.planInfo().sums, { cash: { n: 1, sum: -2000 }, paid: { n: 1, sum: -23800 } });
  s.rows[0].kind = -1; s.rows[1].exp = 0;
  assert.deepEqual(s.planInfo().sums, { open: { n: 2, sum: -25800 } });
});

test("the settings of a file stay with it, progress of reading is reported every 50,000 rows", () => {
  const s = new Session(S), opts = { mapping: { date: 0, amount: 1 } };
  s.addFile("a.csv", enc("01.03.2026;5,00\n"), opts);
  assert.deepEqual(s.files[0].opts, opts);
  s.reprocess();
  assert.equal(s.rows.length, 1);
  const calls = [];
  E.run(enc("Datum;Betrag\n" + "01.01.2026;1\n".repeat(50001)), { onProgress: (...a) => calls.push(a) });
  assert.deepEqual(calls.filter((c) => c[0] === "read").map((c) => c[1]), [50000]);
});
