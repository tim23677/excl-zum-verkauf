// No transaction may disappear, be confused with another one or lose a cent. Run: node --test integrity.test.js
const test = require("node:test"), assert = require("node:assert/strict"), path = require("path"), fs = require("fs"), os = require("os"), { execFileSync } = require("child_process");
const E = require("../engine/engine.js"), P = require("../engine/parse.js"), X = require("../engine/export.js"), Z = require("../engine/xlsx.js");
const { Session } = require("../engine/session.js");
const dir = fs.mkdtempSync(path.join(os.tmpdir(), "bcp-integrity-")), bookFile = path.join(dir, "b.xlsx"), schemaFile = path.join(dir, "s.json");
execFileSync("python3", [path.join(__dirname, "make_books.py"), bookFile, schemaFile]);
const S = JSON.parse(fs.readFileSync(schemaFile, "utf8")), BOOK = new Uint8Array(fs.readFileSync(bookFile));
test.after(() => fs.rmSync(dir, { recursive: true, force: true }));
const enc = (s) => new TextEncoder().encode(s);
const ofx = (list) => enc("<OFX><CURDEF>EUR<STMTRS><CURDEF>EUR<ACCTID>K1" + list.map(([id, d, a, n, m]) => `<STMTTRN><DTPOSTED>${d}<TRNAMT>${a}<FITID>${id}<NAME>${n}<MEMO>${m || ""}</STMTTRN>`).join("") + "</STMTRS></OFX>");
const csv = (rows, head) => enc((head || "Datum;Name;Verwendungszweck;Betrag") + "\n" + rows.map((r) => r.join(";")).join("\n"));
const keep = (rows) => rows.map(({ account, date, cents, text, purpose, id, e2e, ref }) => ({ account, date, cents, text, purpose, id, e2e, ref }));
const statuses = (rows, known, more) => E.run(csv(rows), { known, ...more }).rows.map((r) => r.status + ":" + r.codes.filter((c) => c.startsWith("dup") || c === "id_conflict").join());

test("separators inside texts never make two transactions equal", () => {
  /* the reported case: name "A|B" + purpose "C" against name "A" + purpose "B|C" */
  const first = keep(E.run(csv([["01.03.2026", "A|B", "C", "100,00"]]), {}).rows);
  assert.deepEqual(statuses([["01.03.2026", "A", "B|C", "100,00"]], first), ["review:"], "a different transaction must not be dropped as a duplicate");
  assert.deepEqual(statuses([["01.03.2026", "A|B", "C", "100,00"]], first), ["dup:dup_repeat"], "the same transaction is still recognised");
  const parts = ["A", "|", "A|", "|A", "A|B", "1:A", "", "\u0001", "ß", "SS", "é", "e\u0301", "😀", "\\|"];
  for (const t1 of parts) for (const p1 of parts) {
    const known = [{ account: "", date: "2026-03-01", cents: 10000, text: E.clean(t1), purpose: E.clean(p1), id: "", e2e: "", ref: "" }];
    for (const t2 of parts) for (const p2 of parts) {
      const same = E.clean(t1).toUpperCase() === E.clean(t2).toUpperCase() && E.clean(p1).toUpperCase() === E.clean(p2).toUpperCase();
      const [row] = E.run(csv([["01.03.2026", t2, p2, "100,00"]]), { known }).rows;
      assert.equal(row.status === "dup", same, JSON.stringify([t1, p1, t2, p2, row.codes]));
    }
  }
});

test("account, transaction id and bank reference are compared field by field", () => {
  const head = "Datum;Betrag;Name;Auftragskonto;Transaktions-ID;Bankreferenz", run = (row, known) => E.run(csv([row], head), { known }).rows[0];
  const k = (account, id, ref) => ({ account, date: "2026-03-01", cents: 500, text: "ALT", purpose: "", id, e2e: "", ref });
  assert.equal(run(["01.03.2026", "5,00", "Neu", "A", "B|C", ""], [k("A|B", "C", "")]).status, "review");
  assert.equal(run(["01.03.2026", "5,00", "Neu", "A|B", "C", ""], [k("A|B", "C", "")]).codes[0], "dup_id");
  assert.equal(run(["01.03.2026", "5,00", "Neu", "A", "", "R1"], [k("A", "", "R1")]).codes[0], "dup_ref");
  assert.equal(run(["01.03.2026", "5,00", "Neu", "A", "", "R1"], [k("A|2026-03-01", "", "R1")]).status, "review");
});

test("a reversal is only paired with the same name and the opposite amount", () => {
  const rows = E.run(csv([["01.03.2026", "X|5", "", "0,05"], ["02.03.2026", "X", "Storno", "-0,05"], ["03.03.2026", "X|5", "Storno", "-0,05"]]), {}).rows;
  assert.deepEqual(rows.map((r) => r.pairLine), [4, null, 2]);
});

test("equal payments inside one file are kept and the user is asked", () => {
  const rows = E.run(csv([["01.03.2026", "Bäcker", "Brötchen", "-3,20"], ["01.03.2026", "Bäcker", "Brötchen", "-3,20"], ["01.03.2026", "Bäcker", "Brötchen", "-3,20"]]), {}).rows;
  assert.deepEqual(rows.map((r) => r.dup), [0, 1, 1]);
  assert.equal(rows.filter((r) => r.status === "dup").length, 0, "nothing is dropped silently");
  const again = E.run(csv([["01.03.2026", "Bäcker", "Brötchen", "-3,20"], ["01.03.2026", "Bäcker", "Brötchen", "-3,20"]]), { known: keep(rows).slice(0, 1) }).rows;
  assert.deepEqual(again.map((r) => r.codes[0]), ["dup_repeat", "dup_possible"], "one known entry explains one row, the second one is a question");
});

test("the same payment in two bank formats leads to a question, with and without transaction ids", () => {
  const known = keep(E.run(csv([["01.03.2026", "Bergmann Technik GmbH", "RE 7", "119,00"]]), {}).rows);
  const row = (id, name) => E.run(ofx([[id, "20260301", "119.00", name]]), { known }).rows[0];
  assert.ok(row("F1", "BERGMANN TECHNIK GMBH").codes.includes("dup_possible"));
  assert.ok(row("F1", "Bergmann Technik").codes.includes("dup_possible"), "banks shorten names");
  assert.ok(!row("F1", "Atelier Brandt").codes.includes("dup_possible"));
  assert.ok(!E.run(ofx([["F1", "20260302", "119.00", "Bergmann Technik GmbH"]]), { known }).rows[0].codes.includes("dup_possible"), "another day");
  const withId = known.map((k) => ({ ...k, id: "OTHER", account: "K1" }));
  assert.ok(!E.run(ofx([["F1", "20260301", "119.00", "Bergmann Technik GmbH"]]), { known: withId }).rows[0].codes.includes("dup_possible"), "two different ids are two transactions");
  const back = E.run(csv([["01.03.2026", "Bergmann Technik GmbH", "", "119,00"]]), { known: withId }).rows[0];
  assert.ok(back.codes.includes("dup_possible"), "file without account against a known entry with account");
});

test("amounts outside of the exact range are refused with a reason", () => {
  const one = (v, o) => E.run(csv([["01.03.2026", "x", "", v]]), o || {}).rows[0];
  assert.equal(one("1000000000000,00").cents, 1e14);
  assert.deepEqual(one("1000000000000,01").codes, ["amount_invalid"]);
  const usd = csv([["01.03.2026", "x", "", "900000000000,00"]], "Datum;Name;Verwendungszweck;Betrag in USD");
  assert.deepEqual(E.run(usd, { rates: { USD: "999999999" } }).rows[0].codes, ["amount_too_large"]);
  assert.equal(E.run(usd, { rates: { USD: "0.5" } }).rows[0].cents, 45e12);
  assert.equal(P.convert(1e14, "1.00000001"), null);
  assert.equal(P.convert(99999999999999, "1"), 99999999999999);
  assert.equal(P.convert(-3, "0.5"), -2, "half away from zero, also for money out");
});

test("totals stay exact up to 15 digits, beyond that rows are refused instead of rounded", () => {
  const big = "999999999999,99", rows = [];
  for (let i = 0; i < 12; i++) rows.push(["01.03.2026", "Kunde " + i, "", i % 2 ? big : "-" + big]);
  const res = E.run(csv(rows), {}), good = res.rows.filter((r) => r.status !== "error");
  const exact = good.reduce((n, r) => n + BigInt(Math.abs(r.cents)), 0n);
  assert.equal(BigInt(res.totals.income) + BigInt(res.totals.expense), exact);
  assert.ok(exact <= BigInt(E.MAX_SUM) && res.totals.income + res.totals.expense <= Number.MAX_SAFE_INTEGER);
  assert.ok(res.rows.slice(good.length).every((r) => r.codes[0] === "sum_too_large"));
  assert.equal(good.length, 10);
  assert.equal(res.totals.read, res.totals.ok + res.totals.review + res.totals.error + res.totals.dup);
});

test("the limit of the totals counts all files and the workbook together", async () => {
  const s = new Session(S), file = (n) => csv([["01.03.2026", "Kunde " + n, "", "600000000000,00"], ["02.03.2026", "Kunde " + n, "", "390000000000,00"]]);
  for (let i = 0; i < 12; i++) s.addFile(i + ".csv", file(i));
  const sum = s.summary();
  assert.ok(sum.income + sum.expense <= E.MAX_SUM);
  assert.ok(sum.codes.sum_too_large > 0);
});

/* ---------------------------------------------------------------- takeover: every row, every field */
const mixed = () => csv([["01.04.2026", "=Formel & <Tag>", "\"Zitat \"\"x\"\"\"", "12,34"], ["02.04.2026", "Zeile  mit   Lücken", "ä|ö|ü 😀", "-0,01"], ["03.04.2026", "Stahl Nord", "L-4711", "-238,00"], ["04.04.2026", "MIETE April", "", "-800,00"], ["05.04.2026", "MIETE April", "", "-800,00"]]);
async function ready() {
  const s = new Session(S);
  await s.linkWorkbook("b.xlsx", BOOK);
  s.addFile("a.csv", mixed());
  s.edit(s.rows.filter((r) => r.take === 2).map((r) => r.id_), { take: 1 });
  return s;
}

test("the new workbook is compared with the import field by field", async () => {
  const s = await ready(), { bytes, protocol } = await s.takeover(), t = new Session(S);
  await t.linkWorkbook("b.xlsx", bytes);
  assert.equal(protocol.checked, 5);
  assert.deepEqual(t.book.known.map((k) => [k.date, k.cents, k.text, k.purpose]), s.rows.map((r) => [r.date, r.cents, X.plainText(X.safeText(r.text)), r.purpose]));
});

test("a single wrong field in the written file is noticed even when all totals are right", async () => {
  const real = Z.Workbook.prototype.save, faults = [
    ["swapped amounts", "Bankdaten", (x) => x.replace("<v>-800</v>", "<v>-799</v>").replace("<v>-800</v>", "<v>-801</v>")],
    ["swapped texts", "Bankdaten", (x) => x.replace("Zeile mit L", "Zeile mlt L")],
    ["other date", "Bankdaten", (x) => { const m = /<c r="A(\d+)"([^>]*)><v>(\d+)<\/v>/g; let last; for (const k of x.matchAll(m)) last = k; return x.slice(0, last.index) + `<c r="A${last[1]}"${last[2]}><v>${+last[3] + 1}</v>` + x.slice(last.index + last[0].length); }],
    ["other category in the ledger", "Ausgaben", (x) => { const p = x.lastIndexOf(">Miete<"); return x.slice(0, p) + ">Mlete<" + x.slice(p + 7); }],
    ["other reference in the ledger", "Ausgaben", (x) => { const p = x.lastIndexOf(">IMP-000004<"); return x.slice(0, p) + ">IMP-000005<" + x.slice(p + 12); }],
  ];
  for (const [what, sheet, damage] of faults) {
    Z.Workbook.prototype.save = async function () {
      const bytes = await real.call(this), wb = await Z.Workbook.open(bytes, S), part = wb.sheets.get(sheet), files = [];
      const before = new TextDecoder().decode(await wb.need(part)), after = damage(before);
      assert.notEqual(after, before, what + ": the test must change something");
      for (const [n, e] of wb.zip) files.push([n, n === part ? after : e]);
      return Z.writeZip(files);
    };
    try { await assert.rejects((await ready()).takeover(), (e) => e.code === "verify_failed", what); } finally { Z.Workbook.prototype.save = real; }
  }
});

test("amounts in the workbook that cannot be exact are named", async () => {
  const wb = await Z.Workbook.open(BOOK, S);
  await wb.appendRows("tblPay", [{ Rechnungsnr: undefined }].map(() => ({ "Zahlungs-ID": "Z9", "Rechnungsnr.": "R1", "Betrag brutto (positiv)": 12345678901234567 })));
  await assert.rejects(new Session(S).linkWorkbook("b.xlsx", await wb.save()), (e) => e.code === "amount_range");
});

test("a workbook with unclosed rows ends at once with a message", async () => {
  const wb = await Z.Workbook.open(BOOK, S), part = wb.sheets.get("Bankdaten"), files = [];
  for (const [n, e] of wb.zip) files.push([n, n === part ? "<worksheet><sheetData>" + '<row r="1">'.repeat(400000) + "</sheetData></worksheet>" : e]);
  const bytes = await Z.writeZip(files), start = Date.now();
  await assert.rejects(new Session(S).linkWorkbook("b.xlsx", bytes), (e) => e.code === "zip_damaged");
  assert.ok(Date.now() - start < 5000);
});

test("row breaks are no rows, and pieces of any size give the same rows", async () => {
  const wb = await Z.Workbook.open(BOOK, S), out = [];
  await wb.readList("Bankdaten", S.bankHeaderRow, (v, r) => out.push([r, ...v]));
  const part = wb.sheets.get("Bankdaten"), text = new TextDecoder().decode(await wb.need(part)), row = '<row r="6"><c r="A6"><v>46000</v></c><c r="C6" t="inlineStr"><is><t>ä€😀 &amp; &lt;b&gt;</t></is></c></row>';
  const changed = text.replace("</sheetData>", row + "</sheetData>").replace("</worksheet>", '<rowBreaks count="1"><brk id="5"/></rowBreaks></worksheet>'), files = [];
  for (const [n, e] of wb.zip) files.push([n, n === part ? changed : e]);
  const again = await Z.Workbook.open(await Z.writeZip(files), S), found = [];
  await again.readList("Bankdaten", S.bankHeaderRow, (v, r) => found.push([r, v[0], v[2]]));
  assert.deepEqual(found, [[6, 46000, "ä€😀 & <b>"]]);
});

test("transactions of a move between workbooks arrive field by field", async () => {
  const G = require("../engine/migrate.js"), blank = path.join(dir, "blank.xlsx");
  execFileSync("python3", ["-c", "import sys;sys.path.insert(0,sys.argv[1]);import build;build.build(sys.argv[2],'ultimate','de','blank')", path.join(__dirname, "..", "generator"), blank]);
  const s = new Session(S);
  await s.linkWorkbook("b.xlsx", BOOK);
  s.addFile("a.csv", mixed());
  s.edit(s.rows.filter((r) => r.take === 2).map((r) => r.id_), { take: 1 });
  const from = (await s.takeover()).bytes, target = new Uint8Array(fs.readFileSync(blank)), { bytes, log } = await G.migrate(S, from, target);
  assert.equal(log.bank.rows, 5);
  const t = new Session(S);
  await t.linkWorkbook("n.xlsx", bytes);
  assert.deepEqual(t.book.known.map((k) => [k.date, k.cents, k.text]), s.rows.map((r) => [r.date, r.cents, X.plainText(X.safeText(r.text))]));
  const real = Z.Workbook.prototype.save;
  Z.Workbook.prototype.save = async function () {
    const good = await real.call(this), wb = await Z.Workbook.open(good, S), part = wb.sheets.get("Ausgaben"), files = [], text = new TextDecoder().decode(await wb.need(part)), bad = text.replace(">Stahl Nord<", ">Stahl Nerd<");
    assert.notEqual(bad, text);
    for (const [n, e] of wb.zip) files.push([n, n === part ? bad : e]);
    return Z.writeZip(files);
  };
  try { await assert.rejects(G.migrate(S, from, target), (e) => e.code === "verify_failed"); } finally { Z.Workbook.prototype.save = real; }
});
