// Exact limits of amounts, dates, matching and hints. Added for faults that the mutation test found unnoticed. Run: node --test boundary.test.js
const test = require("node:test"), assert = require("node:assert/strict"), path = require("path"), fs = require("fs"), os = require("os"), { execFileSync } = require("child_process");
const E = require("../engine/engine.js"), P = require("../engine/parse.js"), M = require("../engine/match.js"), Z = require("../engine/xlsx.js"), { Session } = require("../engine/session.js");
const enc = (s) => new TextEncoder().encode(s), csv = (rows, head) => enc((head || "Datum;Name;Verwendungszweck;Betrag") + "\n" + rows.map((r) => r.join(";")).join("\n"));
const row = (cents, text, more) => ({ date: "2026-04-10", cents, text, purpose: "", cat: "", rate: null, orig: null, codes: [], ruleNo: 0, ...more });
const bookOf = (more) => M.buildBook({ invoices: [], payments: [], expenses: [], customers: [], suppliers: [], ...more });
const inv = (id, net, more) => ({ id, type: "inv", date: "2026-03-01", cust: "Bergmann Technik", net, rate: 0, canc: false, ...more });

test("dates: leap years of the calendar", () => {
  const ok = (s) => P.parseDate(s, "DMY") === s.slice(6) + "-02-29";
  assert.deepEqual(["29.02.2020", "29.02.2024", "29.02.2000", "29.02.2100", "29.02.2025", "29.02.2110"].map(ok), [true, true, true, false, false, false]);
});

test("amounts: signs, brackets and markers", () => {
  const read = (s) => { const c = P.splitAmount(s, {}); return c.bad ? "bad" : [c.sign, c.mark, P.toMinor(c.body, ",")]; };
  assert.deepEqual(["5,00", "+5,00", "-5,00", "\u22125,00", "5,00-", "(5,00)", "5,00 S", "5,00 H"].map(read), [[0, 0, 500], [1, 0, 500], [-1, 0, 500], [-1, 0, 500], [-1, 0, 500], [-1, 0, 500], [0, -1, 500], [0, 1, 500]]);
  assert.deepEqual(["((5,00))", "(5,00", "5,00)", "5,00 S S", "5,00 S H", "S 5,00", "+-5,00", "-(5,00)"].map(read).filter((x) => x !== "bad"), []);
  assert.equal(P.convert(1e14, "1"), 1e14, "the largest amount itself is allowed");
  assert.equal(P.convert(1e14 + 1, "1"), null);
});

test("CSV: byte order mark, quote at the end of the file", () => {
  const rows = [["01.03.2026", "Müller", '"a;b"', "-1,00"]];
  assert.equal(E.run(new Uint8Array([0xef, 0xbb, 0xbf, ...csv(rows)]), {}).rows[0].text, "Müller");
  assert.deepEqual(P.firstRecords('a;"b"', ";", 5).map((r) => r.cells), [["a", "b"]]);
  assert.equal(P.firstRecords('a;"b', ";", 5)[0].fault, "quote");
  assert.deepEqual(P.firstRecords('a;"b\nc"', ";", 5).map((r) => r.cells), [["a", "b\nc"]]);
});

test("invoices: refund only after a payment, discount from one cent, difference named exactly", () => {
  const p = (cents, text, more) => M.propose(row(cents, text), bookOf(more));
  assert.equal(p(-5000, "Bergmann RE-1", { invoices: [inv("RE-1", 10000)] }).post, "open", "nothing was paid, so nothing can be refunded");
  assert.equal(p(-1, "Bergmann RE-1", { invoices: [inv("RE-1", 10000)], payments: [{ inv: "RE-1", type: "pay", amt: 1 }] }).reasons[1][0], "refund");
  const one = p(9999, "Bergmann RE-1", { invoices: [inv("RE-1", 10000)] });
  assert.deepEqual([one.reasons[1], one.parts.map((x) => [x.amt, x.type])], [["discount", 1], [[9999, "pay"], [1, "disc"]]]);
  assert.deepEqual(p(9700, "Bergmann RE-1", { invoices: [inv("RE-1", 10000)] }).reasons[1], ["discount", 300], "3 % is still a discount");
  assert.deepEqual(p(9699, "Bergmann RE-1", { invoices: [inv("RE-1", 10000)] }).reasons[1], ["partial", 301]);
  const two = { invoices: [inv("RE-1", 10000), inv("RE-2", 5000)] };
  assert.deepEqual(p(12000, "Bergmann RE-1 RE-2", two).reasons[1], ["partial", 3000]);
  assert.deepEqual(p(16000, "Bergmann RE-1 RE-2", two).reasons[1], ["overpaid", 1000]);
  assert.deepEqual(p(12000, "Bergmann RE-1 RE-2", two).parts.map((x) => x.amt), [10000, 2000]);
});

test("categories: the smallest refund goes to its own side", () => {
  const book = bookOf({ categories: { inc: ["Beratung"], exp: ["Material"] } }), p = (cents, cat) => M.propose(row(cents, "x", { cat, rate: 0.19 }), book);
  assert.deepEqual([p(1, "Material").post, p(-1, "Beratung").post, p(1, "Beratung").post, p(-1, "Material").post], ["exp", "inc", "inc", "exp"]);
});

test("hints: periods, rising amounts and missing payments at their limits", () => {
  const day = (n) => new Date(Date.UTC(2026, 0, 1) + n * 864e5).toISOString().slice(0, 10);
  const list = (gap, amounts, last) => [...amounts.map((c, i) => row(c, "Strom", { date: day(i * gap), id_: i })), ...(last === undefined ? [] : [row(-1, "Anders", { date: day(last) })])];
  const types = (rows) => M.insights(rows).map((x) => x.type);
  assert.deepEqual(types(list(3, [-500, -500, -500, -500])), [], "every three days is no known period");
  assert.deepEqual(types(list(5, [-500, -500, -500])), ["recurring"]);
  assert.deepEqual(types(list(30, [-2000, -2000, -2100])), ["recurring"], "exactly 5 % more");
  assert.deepEqual(types(list(30, [-2000, -2000, -2101])), ["rising", "recurring"]);
  assert.deepEqual(types(list(30, [-1000, -1000, -1099])), ["recurring"], "less than one euro");
  assert.deepEqual(types(list(30, [-1000, -1000, -1100])), ["rising", "recurring"]);
  assert.deepEqual(types(list(7, [500, 500, 500], 14 + 14)), ["recurring"]);
  assert.deepEqual(types(list(7, [500, 500, 500], 14 + 15)), ["missing", "recurring"]);
});

test("session: totals of the view, category by hand, order on one day, volume of earlier files", async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "bcp-boundary-")), file = path.join(dir, "b.xlsx"), schema = path.join(dir, "s.json");
  try {
    execFileSync("python3", [path.join(__dirname, "make_books.py"), file, schema]);
    const S = JSON.parse(fs.readFileSync(schema, "utf8")), s = new Session(S);
    assert.deepEqual([s.summary().canUndo, s.summary().canRedo], [false, false]);
    await s.linkWorkbook("b.xlsx", new Uint8Array(fs.readFileSync(file)));
    s.addFile("a.csv", csv([["10.04.2026", "Unbekannt", "", "-23,80"], ["10.04.2026", "X", "", "0,00"], ["10.04.2026", "Bergmann", "R1", "1190,00"], ["10.04.2026", "Bergmann", "R1 nochmal", "1190,00"], ["10.04.2026", "bar", "", "100,00"]]));
    assert.equal(s.query({}).sum, -2380 + 119000 * 2 + 10000, "rows with an error do not count");
    assert.deepEqual([s.rows[2].post, s.rows[3].post], ["pay", "open"], "of two equal payments on one day the first one in the file settles the invoice");
    s.edit([0], { cat: "Material" });
    assert.deepEqual([s.rows[0].post, s.rows[0].conf], ["exp", 3]);
    s.edit([0], { rate: 0.19 });
    s.edit(s.rows.filter((r) => r.take === 2).map((r) => r.id_), { take: 0 });
    const { bytes, protocol } = await s.takeover(), wb = await Z.Workbook.open(bytes, S, true), name = (k) => S.tables.tblExp.cols[k].de;
    const last = (await wb.tableRows("tblExp")).filter((r) => !r.empty).at(-1).values;
    assert.deepEqual([last[name("net")], last[name("rate")], last[name("gin")], last[name("bank")]], [20, 0.19, 23.8, last[name("id")]]);
    const again = new Session(S);
    await again.linkWorkbook("n.xlsx", bytes);
    const bank = await wb.readList(S.sheets.bdata.de, S.bankHeaderRow, () => {}), docs = [];
    await wb.readList(S.sheets.bdata.de, S.bankHeaderRow, (v) => docs.push(v[bank.headers.indexOf(S.bank.find((c) => c.key === "doc").de)]));
    assert.equal(docs.length, protocol.rows);
    assert.equal(docs[0], protocol.first, "a new expense is named by its reference");
    const half = new Session(S), big = csv([["10.04.2026", "x", "", "1000000000000,00"]]);
    for (let i = 0; i < 9; i++) half.addFile(i + ".csv", csv([["10.04.2026", "x" + i, "", "1000000000000,00"]]));
    assert.deepEqual(half.addFile("last.csv", big) && half.rows.at(-1).codes, ["sum_too_large"]);
  } finally { fs.rmSync(dir, { recursive: true, force: true }); }
});

test("bank files: a balance needs both ends, the value date is kept", () => {
  const mt = (close) => enc(":20:S\r\n:25:10020030/123\r\n:28C:1/1\r\n:60F:C260401EUR100,00\r\n:61:2604030402C10,00NTRFNONREF\r\n:86:166?00GUTSCHRIFT?20Test?32Kunde\r\n" + close + "-\r\n");
  assert.deepEqual(E.run(mt(":62F:C260402EUR110,00\r\n"), {}).balances.map((b) => [b.open, b.close, b.sum, b.ok]), [[10000, 11000, 1000, true]]);
  assert.equal(E.run(mt(":62F:C260402EUR110,00\r\n"), {}).rows[0].valueDate, "2026-04-03");
  assert.deepEqual(E.run(mt(""), {}), { error: "file_incomplete" }, "without a closing balance the end of the file is missing");
  const ofx = (more) => E.run(enc(`<OFX><CURDEF>EUR<STMTRS><CURDEF>EUR<ACCTID>K1<STMTTRN><DTPOSTED>20260402${more}<TRNAMT>1.00<FITID>A<NAME>x</STMTTRN></STMTRS></OFX>`), {}).rows[0].valueDate;
  assert.deepEqual([ofx("<DTUSER>20260403"), ofx("")], ["2026-04-03", ""]);
});

test("MT940 with slash codes: name, account, reference and purpose are separated", () => {
  const row = (f86) => E.run(enc(`:20:S\r\n:25:NL1\r\n:60F:C261030EUR0,00\r\n:61:2611021102C10,00NTRFNONREF//B1\r\n:86:${f86}\r\n:62F:C261102EUR10,00\r\n-\r\n`), { rules: [] }).rows[0];
  const four = (f86) => { const r = row(f86); return [r.text, r.iban, r.purpose, r.e2e]; };
  assert.deepEqual(four("/TRTP/SEPA OVERBOEKING/IBAN/DE89370400440532013000/BIC/COBADEFFXXX/NAME/Example Tra\r\nding GmbH/REMI/USTD//Invoice 118/EREF/INV-118"), ["Example Trading GmbH", "DE89370400440532013000", "Invoice 118", "INV-118"]);
  assert.deepEqual(four("/EREF/E-1//CNTP/NL91ABNA0417164300/ABNANL2A/Veld BV/Eindhoven//REMI/USTD//Invoice 5/"), ["Veld BV", "NL91ABNA0417164300", "Invoice 5", "E-1"]);
  assert.deepEqual(four("/CNTP/NL1/ABNANL2A/A/B Handel BV/Ede//REMI/STRD/ISO/RF18539007547034/"), ["A/B Handel BV", "NL1", "RF18539007547034", ""]);
  assert.deepEqual(four("/ORDP//NAME/A/S Nord/REMI/Rate 1/2 /NAME/ Rest/CSID/X1"), ["A/S Nord", "", "Rate 1/2 /NAME/ Rest", ""], "a code that was used before is text");
  assert.deepEqual(four("/TRTP/KOSTEN/NAME/Bank"), ["Bank", "", "/TRTP/KOSTEN/NAME/Bank", ""], "without a purpose nothing is dropped");
  assert.deepEqual(four("Rechnung /NAME/ 7/REMI/x"), ["", "", "Rechnung /NAME/ 7/REMI/x", ""], "free text stays free text");
  assert.deepEqual(four("/ABC/DEF"), ["", "", "/ABC/DEF", ""]);
  assert.deepEqual(four("/NAME/ Kunde / /IBAN/ DE1 //REMI/USTD//  Teil 1 //"), ["Kunde", "DE1", "Teil 1", ""], "blanks and closing slashes are not content");
  assert.deepEqual([four("/REMI/USTD/B")[2], four("/REMI/A USTD//B")[2]], ["B", "A USTD//B"], "the kind of purpose is only a kind at the beginning");
});

test("CAMT: structured references and document numbers belong to the purpose", () => {
  const purpose = (rmt) => E.run(enc(`<Document><BkToCstmrStmt><Stmt><Acct><Id><IBAN>DE1</IBAN></Id></Acct><Ntry><Amt Ccy="EUR">5.00</Amt><CdtDbtInd>CRDT</CdtDbtInd><BookgDt><Dt>2026-11-02</Dt></BookgDt><NtryDtls><TxDtls><RmtInf>${rmt}</RmtInf></TxDtls></NtryDtls><AddtlNtryInf>Gutschrift</AddtlNtryInf></Ntry></Stmt></BkToCstmrStmt></Document>`), { rules: [] }).rows[0].purpose;
  const ref = (x) => `<Strd><CdtrRefInf><Tp><CdOrPrtry><Cd>SCOR</Cd></CdOrPrtry></Tp><Ref>${x}</Ref></CdtrRefInf></Strd>`;
  assert.equal(purpose(ref("RF18")), "RF18");
  assert.equal(purpose("<Ustrd>Danke</Ustrd>" + ref("RF18")), "Danke RF18");
  assert.equal(purpose("<Ustrd>zu RF18 Teil</Ustrd>" + ref("RF18")), "zu RF18 Teil", "no reference twice");
  assert.equal(purpose("<Strd><RfrdDocInf><Nb>RE-7</Nb></RfrdDocInf><RfrdDocInf><Nb>RE-8</Nb></RfrdDocInf></Strd>" + ref("RF18")), "RE-7 RE-8 RF18");
  assert.equal(purpose("<Strd></Strd>"), "Gutschrift");
  assert.equal(purpose("<Ustrd></Ustrd><Ustrd>A</Ustrd><Ustrd>B</Ustrd>" + ref("B")), "A B");
  assert.equal(purpose("<Ustrd>A  B</Ustrd>" + ref("AB")), "A B AB");
});

test("MT940: every page is checked against its own balances, unreadable balances are not checked", () => {
  const page = (open, amount, close) => `:20:S\r\n:25:DE1\r\n${open}\r\n:61:2611021102C${amount}NTRFNONREF\r\n${close}\r\n-\r\n`;
  const ok = (s) => E.run(enc(s), { rules: [] }).balances.map((b) => [b.open, b.sum, b.close, b.ok]);
  assert.deepEqual(ok(page(":60F:C261101EUR1,00", "2,00", ":62M:C261102EUR3,00") + page(":60M:C261102EUR3,00", "4,00", ":62F:C261102EUR7,00")), [[100, 200, 300, true], [300, 400, 700, true]]);
  assert.deepEqual(ok(page(":60F:C261101EUR1,00", "2,00", ":62F:C261102EUR3,01")), [[100, 200, 301, false]]);
  assert.deepEqual(ok(page(":60F:C261101EUR1,00", "2.00", ":62F:C261102EUR1,00")), [[100, 0, 100, false]], "an unreadable amount never counts as agreed");
  assert.deepEqual(ok(page(":60F:C261101EUR1,00", "2,00", ":62F:?")), []);
  assert.deepEqual(ok(page(":60F:?", "2,00", ":62F:C261102EUR3,00")), []);
  assert.equal(E.run(enc(page(":60F:C261101EUR1,00", "2,00", ":64:C261102EUR3,00")), { rules: [] }).error, "file_incomplete", "the available balance is not the closing balance");
});
