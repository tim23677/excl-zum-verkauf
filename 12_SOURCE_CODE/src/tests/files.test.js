// Damaged, hostile and unusual workbooks: every guard of the reader, the writer and the move of data. Run: node --test files.test.js
const test = require("node:test"), assert = require("node:assert/strict"), fs = require("fs"), os = require("os"), path = require("path"), { execFileSync } = require("child_process");
const Z = require("../engine/xlsx.js"), X = require("../engine/export.js"), G = require("../engine/migrate.js"), { createHandler, serve } = require("../engine/worker.js"), { Session } = require("../engine/session.js");
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "files-")), at = (n) => path.join(tmp, n);
execFileSync("python3", [path.join(__dirname, "make_books.py"), at("b.xlsx"), at("s.json")], { stdio: "pipe" });
const S = JSON.parse(fs.readFileSync(at("s.json"), "utf8")), BOOK = new Uint8Array(fs.readFileSync(at("b.xlsx"))), FIX = path.join(__dirname, "fixtures", "v5");
test.after(() => fs.rmSync(tmp, { recursive: true, force: true }));
const enc = (s) => new TextEncoder().encode(s), dec = (b) => new TextDecoder().decode(b);
const view = (b) => new DataView(b.buffer, b.byteOffset, b.byteLength);
const find = (b, sig, from = 0) => { const d = view(b); for (let i = from; i + 4 <= b.length; i++) if (d.getUint32(i, true) === sig) return i; return -1; };
const code = (c, detail) => (x) => { assert.equal(x.code, c); if (detail !== undefined) assert.equal(x.detail, detail); return true; };
const zipped = (files) => Z.writeZip(Object.entries(files));
/* a ZIP with one part whose directory fields are changed: offset in the central entry -> [bytes, value] */
const patched = async (change, content = "abc") => { const b = await zipped({ "a.txt": content }), d = view(b), c = find(b, 0x02014b50); change({ b, d, c, l: 0, e: find(b, 0x06054b50) }); return b; };

test("damaged and hostile ZIP directories are refused with the right reason", async () => {
  const no = async (change, reason) => { const b = await patched(change); assert.throws(() => Z.openZip(b), code(reason)); };
  assert.throws(() => Z.openZip(enc("no zip")), code("not_a_zip"));
  assert.throws(() => Z.openZip(enc("no zip, but long enough to look for the end")), code("not_a_zip"));
  await no(({ d, e }) => d.setUint16(e + 10, 0xffff, true), "zip_too_big");
  await no(({ d, e }) => d.setUint32(e + 16, 0xffffffff, true), "zip_too_big");
  await no(({ d, c }) => d.setUint32(c, 1, true), "zip_damaged");
  await no(({ d, c }) => d.setUint16(c + 8, 1, true), "zip_encrypted");
  await no(({ d, c }) => d.setUint16(c + 10, 9, true), "zip_method");
  await no(({ d, c }) => d.setUint32(c + 24, Z.LIMIT.part + 1, true), "zip_bomb");
  await no(({ d, c }) => d.setUint32(c + 24, 10485761, true), "zip_bomb");
  await no(({ d, l }) => d.setUint32(l, 7, true), "zip_damaged");
  await no(({ d, c }) => d.setUint32(c + 20, 1e6, true), "zip_damaged");
  await no(({ d, c }) => d.setUint32(c + 42, 0xfffffff0, true), "zip_damaged");
  await no(({ d, e }) => { d.setUint16(e + 8, 0, true); d.setUint16(e + 10, 0, true); }, "zip_damaged");           // more entries than stated
  for (const name of ["/etc/x", "a/../b", "c:\\x", "a\\b", "C:x"]) await assert.rejects(async () => Z.openZip(await zipped({ [name]: "x" })), code("zip_unsafe", name));
  assert.throws(() => Z.openZip(Buffer.concat([])), code("not_a_zip"));
});

test("the content of a part is checked for length and checksum", async () => {
  const read = async (change, how) => { const z = Z.openZip(await patched(change, "abc".repeat(200))).get("a.txt"); return how ? z.each(() => {}) : z.data(); };
  for (const how of [false, true]) {
    await assert.rejects(read(({ d, c }) => d.setUint32(c + 16, 5, true), how), code("zip_damaged", "a.txt"));
    await assert.rejects(read(({ d, c }) => d.setUint32(c + 24, 601, true), how), code("zip_damaged", "a.txt"));
    await assert.rejects(read(({ d, c }) => d.setUint32(c + 24, 599, true), how), code("zip_bomb"));
    await assert.rejects(read(({ b }) => b.fill(255, 36, 40), how), code("zip_damaged"));
  }
  const good = Z.openZip(await zipped({ "a.txt": "abc" })).get("a.txt"), parts = [];
  await assert.rejects(good.each(() => { throw new Error("inner"); }), code("unexpected", "inner"));
  await good.each((c) => parts.push(dec(c)));
  assert.equal(await good.data(), await good.data(), "unpacked once");
  await good.each((c) => parts.push(dec(c)));
  assert.deepEqual(parts, ["abc", "abc"]);
  /* stored instead of packed */
  const raw = { packed: enc("xyz"), method: 0, crc: Z.crc32(enc("xyz")), size: 3 }, stored = Z.openZip(await zipped({ "s.txt": raw })).get("s.txt");
  assert.equal(dec(await stored.data()), "xyz");
});

/* smallest possible workbook, parts can be replaced */
const RELS = (list) => `<Relationships>${list.map(([id, type, target, more]) => `<Relationship Id="${id}" Type="http://x/${type}" Target="${target}"${more || ""}/>`).join("")}</Relationships>`;
const mini = (more = {}) => zipped(Object.fromEntries(Object.entries({
  "[Content_Types].xml": "<Types/>",
  "xl/workbook.xml": '<workbook><sheets><sheet name="A" sheetId="1" r:id="r1"/></sheets></workbook>',
  "xl/_rels/workbook.xml.rels": RELS([["r1", "worksheet", "worksheets/s1.xml"]]),
  "xl/worksheets/s1.xml": '<worksheet><dimension ref="A1:B3"/><sheetData><row r="1"><c r="A1" t="inlineStr"><is><t>K</t></is></c><c r="B1" t="inlineStr"><is><t>V</t></is></c></row><row r="2"><c r="A2"><v>1</v></c><c r="B2" t="b"><v>1</v></c></row></sheetData></worksheet>',
  "xl/worksheets/_rels/s1.xml.rels": RELS([["t1", "table", "../tables/t1.xml"], ["l1", "hyperlink", "https://example.invalid", ' TargetMode="External"']]),
  "xl/tables/t1.xml": '<table id="1" name="T" displayName="T" ref="A1:B2"><autoFilter ref="A1:B2"/><tableColumns count="2"><tableColumn id="1" name="K"/><tableColumn id="2" name="V"/></tableColumns></table>',
  "xl/styles.xml": "<styleSheet/>", ...more,
}).filter(([, v]) => v !== null)));
const open = async (more) => Z.Workbook.open(await mini(more));
const sheetXml = (data) => ({ "xl/worksheets/s1.xml": `<worksheet><dimension ref="A1"/>${data}</worksheet>` });

test("files that are no usable workbook are refused", async () => {
  await assert.rejects(open({ "xl/workbook.xml": null }), code("not_a_workbook"));
  await assert.rejects(open({ "xl/vbaProject.bin": "x" }), code("has_macros"));
  await assert.rejects(open({ "xl/workbook.xml": "<workbook/>" }), code("not_a_workbook"));
  await assert.rejects(open({ "xl/workbook.xml": '<workbook><workbookPr date1904="1"/><sheets><sheet name="A" r:id="r1"/></sheets></workbook>' }), code("date1904"));
  await assert.rejects(open({ "xl/workbook.xml": '<!DOCTYPE x><workbook/>' }), code("xml_forbidden", "xl/workbook.xml"));
  await assert.rejects(open({ "xl/tables/t1.xml": "<none/>" }), code("not_a_workbook", "xl/tables/t1.xml"));
  await assert.rejects(open({ "xl/tables/t1.xml": null }), code("zip_damaged", "xl/tables/t1.xml"));
  await assert.rejects(open({ "xl/tables/t1.xml": '<table ref="A1:B2"><tableColumn name="K">' }), code("zip_damaged", "tableColumn"));
  await assert.rejects(open({ "xl/tables/t1.xml": '<table ref="A1:B2"><tableColumn name="K"' }), code("zip_damaged"));
  assert.equal((await open({ "xl/tables/t1.xml": '<table id="1" name="Old" ref="A1:B2"><tableColumn name="K"/></table>' })).tables.has("Old"), true, "older files only have the attribute name");
});

test("cells of every type are read, unusual ones without guessing", async () => {
  const wb = await open({ ...sheetXml('<sheetData><row r="1"><c r="A1" t="b"><v>0</v></c><c r="B1" t="s"><v>9</v></c><c r="C1" t="e"><v>#REF!</v></c><c r="D1"><v>abc</v></c><c r="E1"><v></v></c><c r="F1" t="s"><v>0</v></c><c><v>5</v></c><c r="G1" t="str"><v>a&amp;b &#65;&#x42;&bogus;</v></c><c r="H1" t="inlineStr"><is><r><t>a</t></r><rPh><t>no</t></rPh><r><t>b_x0041_</t></r></is></c></row><rowBreaks count="1"/></sheetData>'),
    "xl/sharedStrings.xml": "<sst><si><t>x</t></si></sst>", "xl/worksheets/_rels/s1.xml.rels": null });
  const c = await wb.cells("A");
  assert.deepEqual([..."ABCDEFGH"].map((k) => c.get(k + "1").v), [false, "", "#REF!", null, null, "x", "a&b AB&bogus;", "abA"]);
  assert.equal(c.get("C1").err, true);
  assert.equal(c.size, 8);
  assert.equal((await wb.cells("missing")).size, 0);
  assert.deepEqual([await wb.tableRows("missing"), await wb.readList("missing", 3, () => {})], [[], { headers: [], last: 3 }]);
  await assert.rejects((await open(sheetXml('<sheetData><row r="1"><c r="A1">'))).cells("A"), code("zip_damaged", "row"));
  await assert.rejects((await open({ "xl/worksheets/s1.xml": null, "xl/worksheets/_rels/s1.xml.rels": null })).cells("A"), code("zip_damaged"));
  await assert.rejects((await open({ "xl/worksheets/s1.xml": null, "xl/worksheets/_rels/s1.xml.rels": null })).readList("A", 1, () => {}), code("zip_damaged"));
});

test("a plain list is read with booleans, texts and gaps", async () => {
  const wb = await open(sheetXml('<sheetData><row r="1"><c r="A1"><v>9</v></c></row><row r="2"><c r="A2" t="inlineStr"><is><t>K</t></is></c><c r="C2" t="inlineStr"><is><t>L</t></is></c></row><row r="3"/><row r="4"><c r="C4" t="inlineStr"><is><t>a&amp;b</t></is></c><c r="B4" t="b"><v>1</v></c></row><row r="5"><c r="A5" t="inlineStr"><is><t></t></is></c></row></sheetData>')), rows = [];
  assert.deepEqual(await wb.readList("A", 2, (v, r) => rows.push([r, Array.from(v)])), { headers: ["K", "", "L"], last: 4 });
  assert.deepEqual(rows, [[4, [undefined, true, "a&b"]]]);
});

test("rows are added to a table, and nothing below it is overwritten", async () => {
  const wb = await open();
  assert.deepEqual(await wb.appendRows("T", []), { first: 0, count: 0 });
  await assert.rejects(wb.appendRows("none", [{}]), code("table_missing", "none"));
  await assert.rejects(wb.appendRows("T", [{ Q: 1 }]), code("column_missing", "T/Q"));
  await assert.rejects(wb.updateRows("T", [{ row: 2, values: { Q: 1 } }]), code("column_missing", "T/Q"));
  assert.deepEqual(await wb.appendRows("T", [{ K: 2, V: false }, { K: "=x", V: true }]), { first: 3, count: 2 });
  assert.equal(Z.parseRef("no"), null);
  const again = await Z.Workbook.open(await wb.save());
  assert.deepEqual((await again.tableRows("T")).map((r) => ({ ...r.values })), [{ K: 1, V: true }, { K: 2, V: false }, { K: "=x", V: true }]);
  assert.deepEqual(again.tables.get("T").ref, { c1: 1, r1: 1, c2: 2, r2: 4 });
  const blocked = await open(sheetXml('<sheetData><row r="1"/><row r="2"><c r="A2"><v>1</v></c></row><row r="4"><c r="B4" t="inlineStr"><is><t>note</t></is></c></row></sheetData>'));
  await assert.rejects(blocked.appendRows("T", [{ K: 1 }, { K: 2 }]), code("table_blocked", "A!B4"));
  assert.equal((await blocked.appendRows("T", [{ K: 1 }])).count, 1, "one row still fits");
  const total = await open({ "xl/tables/t1.xml": '<table name="T" displayName="T" ref="A1:B2" totalsRowCount="1"><tableColumn name="K"/><tableColumn name="V"/></table>' });
  await assert.rejects(total.appendRows("T", [{ K: 1 }]), code("table_blocked"));
  const last = await open({ "xl/tables/t1.xml": '<table name="T" displayName="T" ref="A1048575:B1048576"><tableColumn name="K"/></table>', ...sheetXml('<sheetData><row r="1048576"><c r="A1048576"><v>1</v></c></row></sheetData>') });
  await assert.rejects(last.appendRows("T", [{ K: 1 }]), code("sheet_full", "A"));
  const none = await open(sheetXml("<sheetData/>"));
  await assert.rejects(none.appendRows("T", [{ K: 1 }]), code("table_missing", "T"));
  await assert.rejects(wb.appendRows("T", [{ K: Infinity }]), code("bad_number"));
});

test("formulas of a table column are only copied when they work in every row", async () => {
  const table = (f) => ({ "xl/tables/t1.xml": `<table name="T" displayName="T" ref="A1:B2"><tableColumn name="K"/><tableColumn name="V"><calculatedColumnFormula>${f}</calculatedColumnFormula></tableColumn></table>` });
  const data = (f) => sheetXml(`<sheetData><row r="2"><c r="A2"><v>1</v></c><c r="B2"><f>${f}</f><v>2</v></c></row></sheetData>`);
  const result = async (column, cell) => { const wb = await open({ ...table(column), ...data(cell) }); await wb.appendRows("T", [{ K: 2 }]); return (await wb.tableRows("T")).at(-1).formulas.V; };
  assert.equal(await result("T[[#This Row],[K]]*2", "T[[#This Row],[K]]*3"), "T[[#This Row],[K]]*3");
  assert.equal(await result("T[[#This Row],[K]]*2", "A2*3"), "T[[#This Row],[K]]*2", "a relative formula in the last row falls back to the column");
  assert.equal(await result("T[[#This Row],[K]]*2", ""), "T[[#This Row],[K]]*2");
  await assert.rejects(result("A2*2", "A2*3"), code("formula_relative", "T/V"));
  assert.equal(Z.isRowIndependent("$A$1*'B 2'!C3"), false);
  assert.equal(Z.isRowIndependent('"A1"&amp;LOG10(2)'), true);
});

test("cells are written into empty and partly filled sheets in the right order", async () => {
  const wb = await open(sheetXml("<sheetData/>")), put = (o) => new Map(Object.entries(o).map(([r, l]) => [+r, new Map(Object.entries(l).map(([c, v]) => [+c, { v }]))]));
  await wb.setCells("A", put({ 5: { 2: "b", 1: 1 }, 3: { 1: null } }));
  await wb.setCells("A", put({ 4: { 1: true }, 5: { 3: { date: "2026-01-01" } }, 9: { 1: "x" } }));
  const xml = await wb.text("xl/worksheets/s1.xml");
  assert.deepEqual([...xml.matchAll(/<c r="([A-Z]+\d+)"/g)].map((m) => m[1]), ["A3", "A4", "A5", "B5", "C5", "A9"]);
  assert.ok(xml.includes('<c r="A4" t="b"><v>1</v></c>') && xml.includes('<c r="C5"><v>46023</v></c>'));
  await assert.rejects((await open(sheetXml(""))).setCells("A", put({ 1: { 1: 1 } })), code("not_a_workbook", "A"));
});

test("long lists: wrong count, full sheet and missing sheet data stop the work", async () => {
  const rows = [[1], ["x"]], wb = await open(sheetXml('<sheetData><row r="1"><c r="A1"><v>1</v></c></row><row r="2"/><row r="3"/></sheetData><autoFilter ref="A1:A2"/>'));
  await wb.appendList("A", 1, 1, () => rows, 2);
  const again = await Z.Workbook.open(await wb.save()), seen = [];
  assert.equal((await again.readList("A", 1, (v) => seen.push(v))).last, 3);
  assert.deepEqual(seen, [[1], ["x"]]);
  assert.ok((await again.text("xl/worksheets/s1.xml")).includes('<autoFilter ref="A1:A3"/>'));
  await wb.appendList("A", 1, 1, () => rows, 3);
  await assert.rejects(wb.save(), code("control_total", "A"));
  await assert.rejects(wb.appendList("A", 1, 1048575, () => rows, 2), code("sheet_full", "A"));
  await assert.rejects((await open(sheetXml(""))).appendList("A", 1, 1, () => rows, 2), code("not_a_workbook", "A"));
});

test("the calculation chain is removed with everything that points to it", async () => {
  const wb = await open({ "xl/calcChain.xml": "<calcChain/>", "[Content_Types].xml": '<Types><Override PartName="/xl/calcChain.xml" ContentType="x"/><Override PartName="/a"/></Types>',
    "xl/_rels/workbook.xml.rels": RELS([["r1", "worksheet", "/xl/worksheets/s1.xml"], ["r2", "calcChain", "calcChain.xml"]]) });
  const z = Z.openZip(await wb.save()), text = async (n) => dec(await z.get(n).data());
  assert.equal(z.has("xl/calcChain.xml"), false);
  assert.equal(await text("[Content_Types].xml"), '<Types><Override PartName="/a"/></Types>');
  assert.ok(!(await text("xl/_rels/workbook.xml.rels")).includes("calcChain"));
  assert.ok((await text("xl/workbook.xml")).includes('fullCalcOnLoad="1"'));
  const shared = await open({ "xl/sharedStrings.xml": "<sst/>" });
  shared.shareText("neu");
  await assert.rejects(shared.save(), code("not_a_workbook", "xl/sharedStrings.xml"));
});

test("very long texts are shortened in the same way when they are written and compared", () => {
  const long = "a".repeat(32001);
  assert.equal(Z.storedValue(long).length, 32000);
  assert.ok(Z.cellXml("A1", { v: long }).includes(">" + "a".repeat(32000) + "<"));
  assert.deepEqual([null, undefined, "", "\u0001", { text: "t" }, { date: "1900-01-01" }, 0, false].map((v) => Z.storedValue(v)), [undefined, undefined, undefined, undefined, "t", 2, 0, false]);
  assert.throws(() => Z.cellXml("A1", { v: NaN }), code("bad_number", "A1"));
});

test("errors in input cells are named instead of counted as zero", async () => {
  const t = S.tables.tblInv.cols, wb = await Z.Workbook.open(BOOK, S), ref = wb.tables.get("tblInv").ref, sheet = wb.tables.get("tblInv").sheet, col = wb.tables.get("tblInv").columns.findIndex((c) => c.name === t.net.de) + ref.c1, cell = Z.colName(col) + (ref.r1 + 1);
  const spoil = async (xml) => { const z = Z.openZip(BOOK), out = [], p = wb.sheets.get(sheet); for (const [n, e] of z) out.push([n, n === p ? dec(await e.data()).replace(new RegExp(`<c r="${cell}"[^>]*>.*?</c>`), xml) : e]); return Z.writeZip(out); };
  const link = async (xml) => new Session(S).linkWorkbook("b.xlsx", await spoil(xml));
  await assert.rejects(link(`<c r="${cell}" t="e"><v>#REF!</v></c>`), code("cell_error", sheet + "!" + cell));
  await assert.rejects(link(`<c r="${cell}" t="e"><f>1/0</f><v>#DIV/0!</v></c>`), code("cell_error", sheet + "!" + cell));
  await assert.rejects(link(`<c r="${cell}"><f>119/1.19</f></c>`), code("not_calculated", sheet + "!" + cell));
  assert.equal((await link(`<c r="${cell}"><f>1190/1.19</f><v>1000</v></c>`)).book.invoices[0].open, 119000);
});

test("moving data: a full target, another language and a foreign file are refused", async () => {
  const lite = new Uint8Array(fs.readFileSync(path.join(FIX, "bcp_lite_de_demo.xlsx"))), foreign = await mini();
  await assert.rejects(G.migrate(S, lite, BOOK), code("target_not_empty"));
  await assert.rejects(G.migrate(S, foreign, BOOK), code("not_our_workbook"));
  await assert.rejects(G.migrate(S, BOOK, foreign), code("not_our_workbook"));
  await assert.rejects(G.migrate(S, BOOK, lite), code("target_old"));
  await assert.rejects(G.inspect(S, foreign), code("not_our_workbook"));
});

test("a backup is described with rows, totals, checksum and lost formulas", async () => {
  const info = await G.inspect(S, BOOK);
  assert.deepEqual([info.edition, info.lang, info.size, info.bankRows, info.bankSum], ["Professional", "de", BOOK.length, 0, 0]);
  assert.match(info.sha256, /^[0-9a-f]{64}$/);
  assert.match(info.version, /^\d+\.\d+\.\d+$/);
  const inv = info.tables.find((t) => t.name === "tblInv");
  assert.deepEqual([inv.rows, inv.lost], [4, 0]);
  const wb = await Z.Workbook.open(BOOK, S), t = wb.tables.get("tblInv"), j = t.columns.findIndex((c) => c.formula !== null);
  await wb.setCells(t.sheet, new Map([[t.ref.r1 + 1, new Map([[t.ref.c1 + j, { v: 5 }]])]]));
  assert.equal((await G.inspect(S, await wb.save())).tables.find((x) => x.name === "tblInv").lost, 1);
  const s = new Session(S);
  await s.linkWorkbook("b.xlsx", BOOK);
  s.addFile("a.csv", enc("Datum;Betrag;Name\n01.04.2026;5,55;A\n02.04.2026;-1,05;B\n"));
  const full = (await s.takeover()).bytes, after = await G.inspect(S, full);
  assert.deepEqual([after.bankRows, after.bankSum], [2, 4.5]);
  /* bank rows move with the workbook and are found again */
  execFileSync("python3", ["-c", "import sys;sys.path.insert(0,sys.argv[1]);import build as B,demo\nB.build(sys.argv[2],'ultimate','de','blank',ds=demo.make('de','ultimate','blank'))\nB.build(sys.argv[3],'lite','de','blank',ds=demo.make('de','lite','blank'))", path.join(__dirname, "..", "generator"), at("u.xlsx"), at("l.xlsx")], { stdio: "pipe" });
  const { bytes, log } = await G.migrate(S, full, new Uint8Array(fs.readFileSync(at("u.xlsx"))));
  assert.deepEqual([log.from.split(" ")[0], log.to.split(" ")[0], log.bank], ["Professional", "Ultimate", { rows: 2, sum: 4.5 }]);
  assert.deepEqual([(await G.inspect(S, bytes)).bankRows, (await G.inspect(S, bytes)).bankSum], [2, 4.5]);
  await assert.rejects(G.migrate(S, BOOK, bytes), code("target_not_empty"));
  /* into the smaller edition: everything that has no place is named */
  const small = await G.migrate(S, full, new Uint8Array(fs.readFileSync(at("l.xlsx"))));
  const kinds = new Set(small.log.missed.map((m) => m[0]));
  assert.ok(kinds.has("table") && kinds.has("column") && kinds.has("sheet"), [...kinds].join());
  assert.ok(small.log.missed.some((m) => m[0] === "sheet" && m[1] === S.sheets.bdata.de && m[2] === 2));
});

test("exports: text formats, comma and point, invalid rows and rare values", () => {
  const rows = [{ codes: ["date_invalid"], status: "error", date: null, rawDate: "=31.02.", cents: null, rawAmount: "x", text: '"A', purpose: "", cat: "", account: "", e2e: "", rate: null, net: null, line: 2, id: "", ref: "", cur: "", orig: null },
    { codes: [], status: "ok", date: "2026-01-02", cents: -123456, text: "B; =C", purpose: "p", cat: "Miete", account: "1", e2e: "", rate: 0.075, net: -114843, line: 3, id: "", ref: "", cur: "USD", orig: -100 }];
  const tsv = X.toTSV(rows, S, "de", ",", "EUR").split("\r\n").map((l) => l.split("\t")), csv = dec(X.toCSV(rows, S, "en", ".", "EUR"));
  const col = (k) => S.bank.findIndex((c) => c.key === k);
  assert.deepEqual([tsv[0][col("date")], tsv[0][col("amt")], tsv[0][col("text")]], ["· =31.02.", "x", '· "A']);
  assert.deepEqual([tsv[1][col("amt")], tsv[1][col("rate")], tsv[1][col("net")], tsv[1][col("cur")]], ["-1234,56", "7,5%", "-1148,43", "EUR"]);
  assert.ok(csv.includes('"B; · =C"') && csv.includes("-1234.56") && csv.includes("7.5%"));
  const many = X.toCSV(Array.from({ length: 9000 }, () => rows[1]), S, "de", ",", "EUR");
  assert.equal(dec(many).split("\r\n").length, 9002, "written in several pieces");
});

test("the worker answers in order, with codes for known and unknown errors", async () => {
  const sent = [], scope = { postMessage: (m, t) => sent.push([m, t]) };
  serve(scope);
  scope.onmessage({ data: { id: 0, method: "summary" } });
  await new Promise((r) => { setTimeout(r, 20); });
  assert.equal(sent[0][0].error.code, "unexpected", "before the schema there is no session");
  scope.onmessage({ data: { schema: S } });
  for (const [id, method, args] of [[1, "nix"], [2, "link", { name: "x", bytes: enc("x") }], [3, "link", { name: "b", bytes: BOOK }], [4, "addFile", { name: "a.csv", bytes: enc("Datum;Betrag;Name\n01.04.2026;5,00;A") }], [5, "query", {}], [6, "headerOf", { index: 0 }], [7, "reprocess", { index: 0, opts: {} }],
    [8, "insights"], [9, "plan"], [10, "edit", { query: {}, patch: { cat: "Beratung", rate: 0 } }], [11, "undo"], [12, "redo"], [13, "export", { kind: "csv", lang: "de" }], [14, "takeover"], [15, "inspect", { bytes: BOOK }], [16, "migrate", { from: BOOK, to: BOOK }], [17, "setRules", { rules: [] }], [18, "configure", { rates: {} }], [19, "removeFile", { index: 0 }], [20, "unlink"], [21, "reset"], [22, "summary"]]) scope.onmessage({ data: { id, method, args } });
  for (let i = 0; i < 200 && sent.filter((m) => m[0].id !== undefined).length < 23; i++) await new Promise((r) => { setTimeout(r, 25); });
  const answers = new Map(sent.filter((m) => m[0].id !== undefined).map((m) => [m[0].id, m]));
  assert.deepEqual([...answers.keys()], Array.from({ length: 23 }, (_, i) => i));
  assert.deepEqual([1, 2, 16].map((i) => answers.get(i)[0].error.code), ["unexpected", "not_a_zip", "target_not_empty"]);
  assert.deepEqual([...answers.values()].filter((m) => m[0].error).map((m) => m[0].id), [0, 1, 2, 16]);
  assert.equal(answers.get(14)[1].length, 1, "the new file is handed over, not copied");
  assert.equal(answers.get(22)[0].result.read, 0);
  await assert.rejects(createHandler(S, () => {})("__proto__"), /unknown method/);
});

test("bank formats: rare but valid notations, and refusals", () => {
  const camt = (body, root = "BkToCstmrStmt", node = "Stmt") => enc(`\ufeff<?xml version="1.0" encoding="UTF-8"?>\n<!-- c --><Document xmlns="urn:iso"><${root}><${node}>${body}</${node}></${root}></Document>`);
  const ntry = "<Ntry><Amt Ccy='EUR'>5.00</Amt><CdtDbtInd>CRDT</CdtDbtInd><Sts>BOOK</Sts><BookgDt><Dt>2026-01-02</Dt></BookgDt><NtryDtls><TxDtls><RmtInf><Ustrd>&#65;&#x42; &amp; C</Ustrd></RmtInf></TxDtls></NtryDtls></Ntry>";
  const E = require("../engine/engine.js");
  assert.deepEqual([E.run(camt(ntry), {}).rows[0].purpose, E.run(camt(ntry, "BkToCstmrAcctRpt", "Rpt"), {}).rows.length], ["AB & C", 1]);
  const open = '<?xml version="1.0"?>', doc = '<Document xmlns="urn:iso:std:iso:20022:tech:xsd:camt.053.001.08"><!-- BkToCstmrStmt -->';
  for (const bad of [open + doc + "<!ENTITY x 'y'><BkToCstmrStmt/></Document>", open + "<!DOCTYPE a>" + doc + "<BkToCstmrStmt/></Document>"]) assert.equal(E.run(enc(bad), {}).error, "xml_forbidden");
  for (const bad of ["<BkToCstmrStmt></Document>", "&#0;</Document>", "&nope;</Document>", "<BkToCstmrStmt>", "</Document><Document/>", "<BkToCstmrStmt a=1/></Document>", "<BkToCstmrStmt a='1' a='2'/></Document>", "<Other/></Document>"]) assert.equal(E.run(enc(open + doc + bad), {}).error, "xml_invalid", bad);
});

test("findings of the security review stay fixed", async () => {
  /* a quotation mark behind the separator must not open the way for a formula */
  const row = { codes: [], status: "ok", date: "2026-01-02", cents: 100, text: 'Firma",""=HYPERLINK(1+1),""x', purpose: "a;\t =1+1", cat: "", account: "", e2e: "", rate: null, net: null, line: 1, id: "", ref: "", cur: "EUR", orig: null };
  for (const [lang, dot] of [["de", ","], ["en", "."]]) for (const piece of dec(X.toCSV([row], S, lang, dot, "EUR")).split(/[,;\t\r\n]/)) assert.doesNotMatch(piece, /^[\s"]*[=+@]/);
  /* a column that no sheet has */
  const far = (cell) => sheetXml(`<sheetData><row r="2">${cell}</row></sheetData>`);
  for (const cell of ['<c r="ZZZZZZ2"><v>1</v></c>', '<c r="ZZZZ2" t="str"><v>x</v></c>', '<c r="XFE2" t="str"><v>x</v></c>', '<c t="str"><v>x</v></c>']) await assert.rejects((await open(far(cell))).readList("A", 2, () => {}), code("zip_damaged", "A"));
  /* names that every object has */
  const t = S.tables.tblRule.cols, wb = await Z.Workbook.open(BOOK, S), rule = wb.tables.get("tblRule"), column = rule.columns.findIndex((c) => c.name === t.scope.de);
  await wb.setCells(rule.sheet, new Map([[rule.ref.r1 + 1, new Map([[rule.ref.c1 + column, { v: "constructor" }]])]]));
  const s = new Session(S);
  assert.equal((await s.linkWorkbook("b.xlsx", await wb.save())).rules[0].scope, "both");
});

test("an empty file is called empty", () => {
  const s = new Session(S);
  for (const text of ["", "\n\n", ";;;\n", "\ufeff"]) assert.deepEqual(s.addFile("a.csv", enc(text)), { error: "file_empty", header: null }, JSON.stringify(text));
  for (const text of ["nur text", "\nKontoauszug\nBuchung 5\n"]) assert.equal(s.addFile("a.csv", enc(text)).error, "no_header");
});
