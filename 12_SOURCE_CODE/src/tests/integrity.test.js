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

/* ---- found by the independent audit of 6.1.0 */
const own = "Datum;Betrag;Name;Verwendungszweck;Transaktions-ID", withAccount = own + ";Auftragskonto";
const session = async (bytes) => { const s = new Session(S); await s.linkWorkbook("b.xlsx", bytes || BOOK); return s; };
const takeAll = async (s) => { s.edit(s.rows.filter((r) => r.take === 2).map((r) => r.id_), { take: 1 }); return (await s.takeover()).bytes; };

test("names that begin with a formula character are recognised again", async () => {
  const file = csv([["12.04.2026", "-85,00", "+Vermieter Haus", "MIETE April", ""], ["12.04.2026", "-86,00", "@home GmbH", "-x", ""], ["12.04.2026", "-87,00", "Müller", "+49 221 55", ""], ["12.04.2026", "-88,00", "  =Fit  Studio", "a", ""], ["12.04.2026", "-89,00", "· -Fit", "a", ""]], own);
  const s = await session(await (async () => { const a = await session(); a.addFile("a.csv", file); return takeAll(a); })());
  s.addFile("a.csv", file);
  assert.deepEqual(s.rows.map((r) => [r.status, r.codes[0], r.take]), s.rows.map(() => ["dup", "dup_repeat", 0]));
});

test("the same transaction id with and without an account is a question", async () => {
  const a = csv([["01.06.2026", "-77,00", "Kunde Eins", "Beitrag", "TX1"]], own), b = csv([["01.06.2026", "-77,00", "Anderer Name", "Beitrag", "TX1", "DE1"]], withAccount), c = csv([["01.06.2026", "-77,00", "Kunde Eins", "Beitrag", "TX2", "DE1"]], withAccount);
  for (const [first, second] of [[a, b], [b, a]]) {
    const s = await session();
    s.addFile("1.csv", first); s.addFile("2.csv", second);
    assert.ok(s.rows[1].codes.includes("dup_possible") && s.rows[1].take === 2);
    const again = await session(await (async () => { const x = await session(); x.addFile("1.csv", first); return takeAll(x); })());
    again.addFile("2.csv", second);
    assert.equal(again.rows[0].take, 2);
  }
  const s = await session();
  s.addFile("1.csv", a); s.addFile("2.csv", c);
  assert.equal(s.rows[1].take, 1, "another id is another transaction");
});

test("an invoice or expense is never settled twice without the decision of the user", async () => {
  const pay = (d) => csv([[d, "1190,00", "Bergmann", "R1", ""]], own), bill = (d) => csv([[d, "-238,00", "Lieferant", "L-4711", ""]], own);
  for (const [file, kind] of [[pay, "pay"], [bill, "paid"]]) for (const back of ["edit", "undo"]) {
    const s = await session();
    s.addFile("a.csv", file("10.04.2026")); s.edit([0], { take: 0 }); s.addFile("b.csv", file("12.04.2026"));
    if (back === "edit") s.edit([0], { take: 1 }); else s.undo();
    const p = s.planInfo();
    assert.equal(p.sums[kind].n, 1, kind + " " + back); assert.equal(p.incomplete, 1);
    const { protocol } = await s.takeover();
    assert.equal(protocol.payments + protocol.settled, 1);
  }
  const s = await session();
  s.addFile("a.csv", pay("10.04.2026")); s.addFile("a2.csv", pay("10.04.2026"));
  s.edit([1], { take: 1 }); s.edit([1], { post: "pay", invoice: "R1" });
  assert.equal(s.planInfo().sums.pay.n, 1, "the assignment by hand counts, the proposal gives way");
  const t = await session();
  t.addFile("a.csv", csv([["10.04.2026", "1190,00", "Bergmann", "R1", ""], ["12.04.2026", "1190,00", "Bergmann", "R1 zweite", ""]], own));
  t.edit([0], { take: 0 }); t.setRules([]);
  assert.deepEqual(t.rows.map((r) => r.post === "pay"), [false, true], "a row that is left out does not use up its invoice");
});

test("texts that look like an escape of the file format stay as they are", async () => {
  const file = csv([["01.06.2026", "-5,00", "A_x0041_B", "_x000D_ _x005F_ x_x41_", ""]], own), s = await session();
  s.addFile("a.csv", file);
  const bytes = await takeAll(s), t = await session(bytes);
  assert.deepEqual([t.book.known.at(-1).text, t.book.known.at(-1).purpose], ["A_x0041_B", "_x000D_ _x005F_ x_x41_"]);
  const wb = await Z.Workbook.open(bytes, S), raw = new TextDecoder().decode(await wb.need(wb.sheets.get("Bankdaten")));
  assert.ok(raw.includes("A_x005F_x0041_B"), "Excel would otherwise show AAB");
});

test("damaged workbooks end quickly, also with many unclosed elements", async () => {
  const wb = await Z.Workbook.open(BOOK, S), part = wb.sheets.get("Bankdaten"), many = 300000;
  for (const [name, text] of [["xl/sharedStrings.xml", "<sst>" + "<si>".repeat(many)], ["xl/sharedStrings.xml", "<sst><si>" + "<t>".repeat(many) + "</si></sst>"], ["xl/sharedStrings.xml", "<sst><si><rPh></rPh>" + "<rPh>".repeat(many) + "</si></sst>"],
    [part, '<worksheet><sheetData><row r="1">' + "<c>".repeat(many) + "</row></sheetData></worksheet>"], [part, '<worksheet><sheetData><row r="1"><c r="A1">' + "<v>".repeat(many) + "</c></row></sheetData></worksheet>"]]) {
    const files = [];
    for (const [n, e] of wb.zip) if (n !== name) files.push([n, e]);
    files.push([name, text]);
    const start = Date.now();
    await new Session(S).linkWorkbook("b.xlsx", await Z.writeZip(files)).catch((e) => assert.ok(e.code, String(e)));
    assert.ok(Date.now() - start < 3000, name + text.slice(0, 30) + (Date.now() - start));
  }
});

test("exports are safe with every list separator", () => {
  const rows = E.run(csv([["01.03.2026", "Muster,=1+41", "a;=2+2", "-1,00"], ["01.03.2026", "ok", "x\t=3", "-1,00"]].map((r) => r.map((v) => (/;/.test(v) ? `"${v}"` : v)))), {}).rows;
  for (const lang of ["de", "en"]) {
    const text = new TextDecoder().decode(X.toCSV(rows, S, lang, lang === "de" ? "," : ".", "EUR"));
    for (const sep of [",", ";", "\t"]) for (const line of text.split("\r\n")) for (const field of line.split(sep)) assert.ok(!/^"?\s*[=+@]/.test(field), JSON.stringify([lang, sep, field]));
  }
});

test("tables with names of built-in properties are harmless", async () => {
  const wb = await Z.Workbook.open(BOOK, S), files = [];
  for (const [n, e] of wb.zip) files.push([n, /^xl\/tables\//.test(n) ? new TextDecoder().decode(await e.data()).replace(/displayName="tblCust"/, 'displayName="constructor"') : e]);
  const other = await Z.Workbook.open(await Z.writeZip(files), S);
  assert.ok(other.tables.has("constructor"));
  assert.equal({}.polluted, undefined);
});

test("a formula typed into an input field is moved with its value and named in the protocol", async () => {
  const G = require("../engine/migrate.js"), a = path.join(dir, "from.xlsx"), b = path.join(dir, "to.xlsx");
  execFileSync("python3", ["-c", "import sys;sys.path.insert(0,sys.argv[1]);import build;[build.build(p,'ultimate','de','blank') for p in sys.argv[2:]]", path.join(__dirname, "..", "generator"), a, b]);
  execFileSync("python3", ["-c", `
import sys, zipfile, re
p = sys.argv[1]
z = zipfile.ZipFile(p); parts = {n: z.read(n) for n in z.namelist()}; z.close()
wb = parts['xl/workbook.xml'].decode(); rels = parts['xl/_rels/workbook.xml.rels'].decode()
rid = re.search(r'<sheet name="Break-even"[^>]*r:id="(\\w+)"', wb)[1]
name = 'xl/' + next(re.search(r'Target="([^"]+)"', m)[1] for m in re.findall(r'<Relationship [^>]*>', rels) if f'Id="{rid}"' in m)
s = parts[name].decode(); n = re.sub(r'<c r="B5"( s="\\d+")?(?:/>|>.*?</c>)', r'<c r="B5"\\1><f>4200+500</f><v>4700</v></c>', s, count=1)
assert n != s
parts[name] = n.encode()
with zipfile.ZipFile(p, 'w', zipfile.ZIP_DEFLATED) as z:
    for k, v in parts.items(): z.writestr(k, v)
`, a]);
  const { bytes, log } = await G.migrate(S, new Uint8Array(fs.readFileSync(a)), new Uint8Array(fs.readFileSync(b))), wb = await Z.Workbook.open(bytes, S, true);
  assert.equal((await wb.cells("Break-even")).get("B5").v, 4700);
  assert.deepEqual(log.missed, [["formula", "Break-even!B5", 1]]);
});

/* ---- found by the second round of the audit */
test("confirmed overpayments, refunds and chargebacks are booked whatever the order of the file is", async () => {
  const yes = (s) => s.edit(s.rows.filter((r) => r.take === 2).map((r) => r.id_), { take: 1 });
  const cases = [["overpaid", [[["01.04.2026", "1000,00", "Bergmann", "R1", ""], ["05.04.2026", "290,00", "Bergmann", "R1", ""]]]],
    ["refunds newest first", [[["09.04.2026", "-100,00", "Bergmann", "Gutschrift R1", ""], ["05.04.2026", "-200,00", "Bergmann", "Gutschrift R1", ""], ["01.04.2026", "1190,00", "Bergmann", "R1", ""]]]],
    ["chargeback and new payment", [[["01.04.2026", "1190,00", "Bergmann", "R1", ""]], [["09.04.2026", "1190,00", "Bergmann", "R1", ""], ["05.04.2026", "-1190,00", "Bergmann", "Rücklastschrift R1", ""]]]]];
  for (const [name, files] of cases) {
    const s = await session();
    /* the invoice number has only two characters in this test book, so the assignment is made as the proposal would make it */
    files.forEach((f, i) => s.addFile(i + ".csv", csv(f, own)));
    yes(s);
    for (const r of s.rows) Object.assign(r, { post: "pay", manual: 0, conf: 1, parts: [{ inv: "R1", amt: Math.abs(r.cents), type: r.cents > 0 ? "pay" : "ref" }], doc: "R1", reasons: name === "overpaid" && r.cents === 29000 ? [["invoice_in_text", "R1"], ["overpaid", 10000]] : [["invoice_in_text", "R1"]] });
    s.checkUse();
    assert.equal(s.planInfo().incomplete, 0, name);
  }
});

test("corrections of the forecast stay in their month when both files show other months", async () => {
  const G = require("../engine/migrate.js"), a = path.join(dir, "fa.xlsx"), b = path.join(dir, "fb.xlsx");
  execFileSync("python3", ["-c", "import sys,datetime as d;sys.path.insert(0,sys.argv[1]);import build,demo\nfor p,day in ((sys.argv[2],d.date(2027,2,15)),(sys.argv[3],d.date(2026,12,1))):\n ds=demo.make('de','ultimate','blank');ds['asof']=day;build.build(p,'ultimate','de','blank',ds=ds)", path.join(__dirname, "..", "generator"), a, b]);
  /* both files with stored month labels, as programs save them; the months overlap */
  const labelled = async (file, first, fill) => {
    let w = await Z.Workbook.open(new Uint8Array(fs.readFileSync(file)), S);
    if (fill) await w.setCells("Prognose", new Map([...Array(12)].map((_, i) => [i + 11, new Map([[4, { v: 1011 + i }]])])));
    w = await Z.Workbook.open(await w.save(), S, true);                   // saving removes stored results, so the labels are put in afterwards
    const part = w.sheets.get("Prognose"), files = [];
    let n = 0;
    const text = (await w.text(part)).replace(/<c r="A(1[1-9]|2[0-2])"([^>]*)>(<f>.*?<\/f>).*?<\/c>/g, (m, r, at, f) => { n++; return `<c r="A${r}"${at.replace(/ t="\w+"/, "")} t="str">${f}<v>M ${first + +r}</v></c>`; });
    assert.equal(n, 12);
    for (const [name, e] of w.zip) files.push([name, name === part ? text : e]);
    return Z.writeZip(files);
  };
  const { bytes } = await G.migrate(S, await labelled(a, 2, true), await labelled(b, 0, false)), cells = await (await Z.Workbook.open(bytes, S, true)).cells("Prognose");
  assert.deepEqual([...Array(12)].map((_, i) => cells.get("D" + (i + 11)).v), [...Array(12)].map((_, i) => 1011 + i));
});

/* ---- found by the third round of the audit */
test("the final balance of an invoice decides, not the order of the transactions", async () => {
  const pay = (cents, type, more) => ({ cents, type, ...more }), check = async (list) => {
    const s = await session();
    s.addFile("a.csv", csv(list.map((x) => [x.date || "10.04.2026", String(x.cents / 100).replace(".", ","), "Kunde " + x.cents, "z", ""]), own));
    s.rows.forEach((r, i) => Object.assign(r, { take: 1, post: "pay", conf: 1, manual: list[i].hand ? 2 : 0, codes: [], parts: [{ inv: "R1", amt: Math.abs(r.cents), type: r.cents > 0 ? "pay" : "ref" }], reasons: list[i].over ? [["overpaid", list[i].over]] : [["amount_equal"]] }));
    s.checkUse();
    return s.rows.map((r) => (r.codes.includes("used_twice") ? 0 : 1)).join("");
  };
  const G = 119000;                                                                                   // R1 is open with 1,190.00
  assert.equal(await check([pay(G), pay(G + 500, "", { over: 500, date: "12.04.2026" })]), "10", "a confirmed surplus of 5.00 does not allow a second payment");
  assert.equal(await check([pay(G + 500, "", { over: 500 })]), "1");
  assert.equal(await check([pay(G - 30000), pay(40000, "", { over: 10000 })]), "11");
  assert.equal(await check([pay(G), pay(G), pay(-G)]), "111", "payment, new payment and chargeback on one day in any order");
  assert.equal(await check([pay(-G), pay(G), pay(G)]), "111");
  assert.equal(await check([pay(G, "", { date: "01.04.2026" }), pay(-G, "", { date: "05.04.2026" }), pay(G, "", { hand: true, date: "09.04.2026" })]), "111", "an assignment by hand does not push out the original payment");
  assert.equal(await check([pay(G), pay(G, "", { hand: true })]), "01", "the proposal gives way to the assignment by hand");
  assert.equal(await check([pay(G, "", { hand: true }), pay(G, "", { hand: true })]), "11", "what was assigned by hand stays");
  assert.equal(await check([pay(G), pay(-10000), pay(-20000), pay(G)]), "1110");
});
