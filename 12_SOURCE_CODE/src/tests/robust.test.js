// Damaged files, encodings, date formats, worst cases of the running time. Run: node --test robust.test.js
const test = require("node:test"), assert = require("node:assert/strict");
const E = require("../engine/engine.js"), P = require("../engine/parse.js"), F = require("../engine/formats.js"), M = require("../engine/match.js"), { Session } = require("../engine/session.js");
const enc = (s) => new TextEncoder().encode(s), bytes = (...a) => new Uint8Array(Buffer.concat(a.map((x) => (typeof x === "string" ? Buffer.from(x) : Buffer.from(x)))));
const run = (s, o) => E.run(typeof s === "string" ? enc(s) : s, { rules: [], ...o });

/* ---------------------------------------------------------------- OFX */
const HEAD = "OFXHEADER:100\r\nDATA:OFXSGML\r\n\r\n<OFX><SIGNONMSGSRSV1><SONRS><STATUS><CODE>0<SEVERITY>INFO</STATUS></SONRS></SIGNONMSGSRSV1><BANKMSGSRSV1><STMTTRNRS><TRNUID>1<STMTRS><CURDEF>EUR<BANKACCTFROM><BANKID>1<ACCTID>K1</BANKACCTFROM><BANKTRANLIST><DTSTART>20260101\r\n";
const TRN = (more) => `<STMTTRN>\r\n<TRNTYPE>DEBIT\r\n<DTPOSTED>20260102120000\r\n<TRNAMT>-500.00\r\n<FITID>A1\r\n<NAME>Miete\r\n${more || ""}</STMTTRN>\r\n`;
const TAIL = "</BANKTRANLIST><LEDGERBAL><BALAMT>1200.50<DTASOF>20260131</LEDGERBAL></STMTRS></STMTTRNRS></BANKMSGSRSV1></OFX>\r\n";
const XML = '<?xml version="1.0" encoding="UTF-8"?>\n<?OFX OFXHEADER="200" VERSION="211"?>\n<OFX><BANKMSGSRSV1><STMTTRNRS><STMTRS><CURDEF>EUR</CURDEF><BANKACCTFROM><ACCTID>K1</ACCTID></BANKACCTFROM><BANKTRANLIST><STMTTRN><TRNTYPE>DEBIT</TRNTYPE><DTPOSTED>20260102</DTPOSTED><TRNAMT>-500.00</TRNAMT><FITID>A1</FITID><NAME>Miete &amp; Co</NAME></STMTTRN></BANKTRANLIST></STMTRS></STMTTRNRS></BANKMSGSRSV1></OFX>';

test("OFX 1.x and 2.x: complete files are read, the closing balance is shown but not called checked", () => {
  const r = run(HEAD + TRN("<MEMO>\r\n") + TAIL), x = run(XML).rows[0];
  assert.deepEqual(r.rows.map((a) => [a.date, a.cents, a.text, a.purpose, a.id, a.account]), [["2026-01-02", -50000, "Miete", "", "A1", "K1"]]);
  assert.deepEqual(r.balances, [{ account: "K1", open: null, close: 120050, sum: -50000, ok: null }]);
  assert.deepEqual([x.date, x.cents, x.text, x.account], ["2026-01-02", -50000, "Miete & Co", "K1"]);
  assert.equal(run(HEAD.replace("<OFX>", "<ofx>") + TRN() + TAIL.replace("</OFX>", "</ofx>")).rows.length, 1);
});

test("OFX: a file that was cut off anywhere is refused as a whole", () => {
  for (const full of [HEAD + TRN() + TRN().replace("A1", "A2") + TAIL, XML]) {
    const s = full.trimEnd();
    for (let n = s.indexOf("<OFX>") + 6; n < s.length; n++) {
      const r = run(s.slice(0, n));
      assert.ok(r.error === "file_incomplete" || r.error === "no_header", `${n}: ${JSON.stringify(r).slice(0, 80)}`);
    }
  }
});

test("OFX: a piece missing in the middle never leads to a wrong amount in silence", () => {
  const two = HEAD + TRN() + TRN().replace("A1", "A2").replace("-500.00", "-77.00") + TAIL;
  const good = JSON.stringify(run(two).rows.map((r) => r.cents));
  assert.equal(run(two.replace(/<FITID>A1[\s\S]*?<TRNTYPE>DEBIT\r\n/, "")).error, "ofx_invalid", "two transactions melted into one");
  assert.equal(run(two.replace("</STMTTRN>", "")).error, "ofx_invalid");
  assert.equal(run(two.replace("</STMTTRN>", "</STMTTRN>x")).error, "ofx_invalid");
  assert.equal(run(two.replace("</BANKACCTFROM>", "")).error, "ofx_invalid");
  assert.equal(run(two.replace("<STMTTRN>", "")).error, "ofx_invalid");
  assert.equal(run(two.replace("<NAME>Miete", "<NAME>Miete <STMTT")).error, "ofx_invalid");
  assert.equal(run(XML.replace("</NAME>", "")).error, "ofx_invalid", "XML needs every end tag");
  assert.equal(good, "[-50000,-7700]");
});

test("OFX: missing fields and other content are named", () => {
  const without = (t) => run(HEAD + TRN().replace(new RegExp(`<${t}>[^<]*`), "") + TAIL);
  assert.deepEqual(without("TRNAMT").rows[0].codes, ["amount_invalid"]);
  assert.deepEqual(without("DTPOSTED").rows[0].codes, ["date_invalid"]);
  assert.deepEqual(run(HEAD.replace("<ACCTID>K1", "") + TRN() + TAIL).warnings, ["account_missing"]);
  assert.deepEqual(run(HEAD + TRN() + TAIL.replace("1200.50", "?")).warnings, ["balance_unreadable"]);
  assert.equal(run("<OFX><INVSTMTMSGSRSV1></INVSTMTMSGSRSV1></OFX>").error, "ofx_no_statement");
  assert.equal(run(HEAD + "<!DOCTYPE x>" + TAIL).error, "xml_forbidden");
  assert.equal(run(HEAD + TRN("<PENDING>x</PENDING>") + "</BANKTRANLIST><BANKTRANLISTP><STMTTRNP><TRNAMT>1</STMTTRNP></BANKTRANLISTP>" + TAIL.replace("</BANKTRANLIST>", "")).pending, 1);
  assert.deepEqual(["1,234.56", "1 5", "EUR 5", "", "-"].map((a) => run(HEAD + TRN().replace("-500.00", a) + TAIL).rows[0].cents), [null, null, null, null, null]);
  assert.deepEqual(["+5", "-5,5", ".5", "5.5000", "-0.00"].map((a) => run(HEAD + TRN().replace("-500.00", a) + TAIL).rows[0].cents), [500, -550, 50, 550, 0]);
});

test("OFX: names behind other tags, foreign currency, counter account, bare ampersand", () => {
  const r = run(HEAD + TRN("<PAYEE><NAME>Nord</PAYEE><BANKACCTTO><BANKID>2<ACCTID>DE9</BANKACCTTO><CURRENCY><CURRATE>1.1<CURSYM>USD</CURRENCY><MEMO>M & S &#228; &quot;x&quot;").replace("<NAME>Miete", "") + TAIL).rows[0];
  assert.deepEqual([r.text, r.iban, r.cur, r.purpose], ["Nord", "DE9", "USD", 'M & S ä "x"']);
  assert.equal(run(HEAD + TRN("<MEMO><![CDATA[a < b]]>") + TAIL).rows[0].purpose, "a < b");
  assert.throws(() => F.parseSgml("<A>".repeat(100) + "</A>".repeat(100)));
  assert.equal(run("Datum;Betrag;Zweck\n01.02.2026;5,00;<OFX> im Text").rows.length, 1, "a CSV file stays a CSV file");
});

test("MT940: a statement without its closing balance is incomplete; text with a question mark stays whole", () => {
  const mt = (tail, f86) => `:20:S\r\n:25:DE1\r\n:60F:C260101EUR0,00\r\n:61:2601020102C10,00NTRFNONREF//B1\r\n:86:${f86 || "166?20Hallo?32K"}\r\n${tail}`;
  assert.equal(run(mt("")).error, "file_incomplete");
  assert.equal(run(mt(":62F:C260102EUR10,00\r\n-")).balances[0].ok, true);
  assert.equal(run(mt(":62F:C260102EUR10,00\r\n-}{5:{MAC:1}}\u0003")).rows[0].purpose, "Hallo");
  assert.equal(run(mt(":60F:C260101EUR0,00\r\n:62F:C260102EUR10,00\r\n-")).error, "file_incomplete");
  assert.equal(run(mt(":62F:C260102EUR10,00\r\n-", "166?20Offen? Danke ?21und Gruß?32K")).rows[0].purpose, "Offen? Danke und Gruß");
  assert.equal(run(mt(":62F:C260102EUR10,00\r\n-", "166?20A?32K\r\n:86:166?20B?32L")).rows[0].purpose, "A", "only the first text belongs to the transaction");
});

test("CAMT: dates with a time zone, unclear direction, control characters", () => {
  const camt = (date, dir, more) => `<Document><BkToCstmrStmt><Stmt><Ntry><Amt Ccy="EUR">5.00</Amt><CdtDbtInd>${dir}</CdtDbtInd><BookgDt><Dt>${date}</Dt></BookgDt><AddtlNtryInf>x${more || ""}</AddtlNtryInf></Ntry></Stmt></BkToCstmrStmt></Document>`;
  assert.deepEqual(["2026-01-02+01:00", "2026-01-02Z", "2026-01-02", "26-01-02", "2026-01-02x"].map((d) => run(camt(d, "CRDT")).rows[0].date), ["2026-01-02", "2026-01-02", "2026-01-02", null, null]);
  assert.deepEqual(run(camt("2026-01-02", "XX")).rows[0].codes, ["sign_invalid"]);
  assert.equal(run(camt("2026-01-02", "CRDT", "\u0002")).error, "xml_invalid");
});

/* ---------------------------------------------------------------- encodings */
const CSV = "Datum;Betrag;Name;Bankreferenz\n01.01.2026;10,00;Müller;R1\n";
test("encodings: every regular one is recognised", () => {
  const le = Buffer.from(CSV, "utf16le"), be = Buffer.from(le).swap16();
  const all = [["utf-8", enc(CSV)], ["utf-8", bytes([0xef, 0xbb, 0xbf], CSV)], ["utf-16le", bytes([0xff, 0xfe], le)], ["utf-16be", bytes([0xfe, 0xff], be)], ["utf-16le", bytes(le)], ["utf-16be", bytes(be)], ["windows-1252", bytes(Buffer.from(CSV, "latin1"))]];
  for (const [name, data] of all) { const r = run(data); assert.deepEqual([r.encoding, r.warnings, r.rows[0].text, r.rows[0].cents], [name, [], "Müller", 1000], name); }
});

test("encodings: damaged bytes are never dropped in silence", () => {
  assert.equal(run(CSV.replace("10,00", "1\u00000,00")).error, "encoding_invalid", "a NUL character inside an amount");
  assert.equal(run(CSV.replace("R1", "R\u00001")).error, "encoding_invalid");
  const le = Buffer.from(CSV, "utf16le");
  assert.equal(run(bytes([0xff, 0xfe], le.subarray(0, le.length - 1))).error, "encoding_invalid", "half a character");
  assert.equal(run(bytes([0xff, 0xfe], le, [0x00, 0xd8])).error, "encoding_invalid", "half a surrogate pair");
  assert.equal(run(bytes([0xef, 0xbb, 0xbf], CSV, [0xff])).error, "encoding_invalid");
  assert.equal(run(bytes(le.subarray(0, 40), [0x41], le.subarray(40))).error, "encoding_invalid", "UTF-16 out of step");
  const mixed = run(bytes(CSV, [0xff]));
  assert.deepEqual([mixed.encoding, mixed.warnings], ["windows-1252", ["encoding_unsure"]]);
  assert.deepEqual(run(bytes(Buffer.from(CSV.replace("Müller", "10 €").replace("€", "\u0080"), "latin1"))).warnings, []);
  assert.deepEqual(run(bytes(Buffer.from(CSV.replace("Müller", "A\u0081"), "latin1"))).warnings, ["encoding_unsure"]);
  assert.deepEqual(P.decode(enc("ü").subarray(0, 1), true).text, "", "the preview of a large file may end inside a character");
});

test("control characters in references are reported on their row", () => {
  const r = run("Datum;Betrag;Name;Bankreferenz;Notiz\n01.01.2026;1;A;R\u00021;\n01.01.2026;2;A;R2;\u0002\n01.01.2026;3\u0002;A;R3;");
  assert.deepEqual(r.rows.map((x) => [x.ref, x.codes.join()]), [["R1", "no_rule,control_char"], ["R2", "no_rule"], ["R3", "amount_invalid"]]);
});

/* ---------------------------------------------------------------- dates */
const dates = (...a) => { const r = run("Datum;Betrag\n" + a.map((x) => x + ";1").join("\n")); return { order: r.dateOrder, ask: r.dateAmbiguous, mixed: r.dateMixed, choices: r.dateChoices.join(), d: r.rows.map((x) => x.date) }; };
test("dates: proven orders need no question", () => {
  assert.deepEqual(dates("31.12.2025", "01.02.2026"), { order: "DMY", ask: false, mixed: false, choices: "", d: ["2025-12-31", "2026-02-01"] });
  assert.deepEqual(dates("01.02.2026").ask, false, "points mean day first");
  assert.deepEqual(dates("12/31/2025", "01/02/2026").d, ["2025-12-31", "2026-01-02"]);
  assert.deepEqual(dates("31/12/2025", "01/02/2026").d, ["2025-12-31", "2026-02-01"]);
  assert.deepEqual(dates("2026-02-01", "20260202", "2026-02-03T23:59:00Z", "2026-02-04 7:15").d, ["2026-02-01", "2026-02-02", "2026-02-03", "2026-02-04"]);
  assert.deepEqual(dates("29/02/2024", "29/02/2025", "31/04/2026").d, ["2024-02-29", null, null]);
});
test("dates: year first with two digits is not read as day first", () => {
  assert.deepEqual(dates("26-12-01", "26-12-31"), { order: "YMD", ask: false, mixed: false, choices: "", d: ["2026-12-01", "2026-12-31"] });
  assert.deepEqual(dates("25-12-31", "26-01-15").d, ["2025-12-31", "2026-01-15"], "turn of the year");
  assert.deepEqual(dates("01-12-26", "31-12-26").d, ["2026-12-01", "2026-12-31"]);
  assert.deepEqual([dates("26-12-27").ask, dates("26-12-27").choices], [true, "DMY,YMD"]);
  assert.equal(run("Datum;Betrag\n26-12-27;1", { dateOrder: "YMD" }).rows[0].date, "2026-12-27");
  assert.equal(run("Datum;Betrag\n26-12-27;1", { dateOrder: "DMY" }).rows[0].date, "2027-12-26");
});
test("dates: contradicting or unproven values are a question, and nothing is taken over before the answer", () => {
  const mixed = dates("31/01/2026", "01/31/2026", "02/03/2026");
  assert.deepEqual([mixed.ask, mixed.mixed, mixed.choices], [true, true, "DMY,MDY"]);
  assert.deepEqual([dates("31.12.2025", "02/03/2026").ask, dates("31.12.2025", "02/03/2026").mixed], [true, false], "points prove nothing about slashes");
  assert.equal(dates("01.02.2026", "02/03/2026").ask, true);
  assert.deepEqual([dates("01.02.2026", "12/31/2026").ask, dates("01.02.2026", "12/31/2026").mixed], [true, true]);
  assert.equal(dates("02/03/2026").ask, true);
  assert.equal(dates("99/99/2026", "02/03/2026").ask, true, "an impossible value proves nothing");
  assert.equal(dates("31.12.2026 - 02.01.2027").d[0], null, "a period is no date");
  const s = new Session({ tables: {}, sheets: {}, bank: [] });
  s.addFile("a.csv", enc("Datum;Betrag\n31/01/2026;1\n01/31/2026;1\n02/03/2026;1"));
  assert.deepEqual(s.rows.map((r) => r.take), [2, 0, 2]);
  assert.equal(s.plan().undecided, 2);
});

/* ---------------------------------------------------------------- running time of the worst cases */
const seconds = (f) => { const t = performance.now(); f(); return (performance.now() - t) / 1000; };
const known = (n, f) => Array.from({ length: n }, (_, i) => ({ account: "", date: "2026-01-01", cents: 500, text: "", purpose: "", id: "", e2e: "", ref: "", ...f(i) }));
const lines = (n, f) => enc("Datum;Betrag;Name;End-to-End-Referenz;Transaktions-ID\n" + Array.from({ length: n }, (_, i) => f(i)).join("\n"));
test("very many equal amounts on one day stay fast", () => {
  const n = 40000;
  const cases = [[lines(n, (i) => `01.01.2026;5;Zahler ${i} neu;;`), known(n, (i) => ({ text: "Kunde " + i }))], [lines(n, (i) => `01.01.2026;5;K;;N${i}`), known(n, (i) => ({ text: "K", id: "O" + i }))],
    [lines(n, (i) => `01.01.2026;5;K;E${i};`), []], [lines(n, (i) => `01.01.2026;5;K;;T${i}`), []], [lines(n, (i) => `01.01.2026;5;${"A".repeat(6 + (i % 300))};;`), known(n, (i) => ({ text: "A".repeat(6 + (i % 300)) + "B" + i }))]];
  cases.forEach(([data, list], k) => { const t = seconds(() => run(data, { known: list })); assert.ok(t < 5, `case ${k}: ${t.toFixed(1)} s, the old search needed more than 40 s`); });
});

test("index of equal amounts and simple search give the same answers", () => {
  let seed = 7;
  const rnd = (n) => { seed = (seed * 1103515245 + 12345) % 2147483648; return Math.floor((seed / 2147483648) * n); };
  const W = ["MUSTER", "HANDEL", "NORD", "SUED", "MEIER", "MUSTERMANN", "GMBH", "AB", "NR1", "NR12"], name = () => Array.from({ length: rnd(4) }, () => W[rnd(W.length)]).join(rnd(2) ? " " : "-");
  for (let round = 0; round < 40; round++) {
    const book = new M.SameAmount((x) => x.cust), items = Array.from({ length: 60 + rnd(60) }, (_, i) => ({ id: i, cust: name(), keys: rnd(3) ? [] : ["R" + (1000 + rnd(50))] }));
    items.forEach((x) => book.add(x));
    for (let k = 0; k < 60; k++) {
      const hay = name() + " X" + name() + " R" + (1000 + rnd(50));
      const plain = book.list.map((i) => ({ i, s: M.nameScore(i.cust, hay) })).sort((a, b) => b.s - a.s).slice(0, 3), packed = M.key(hay);
      assert.deepEqual(book.best(hay).map((x) => [x.i.id, x.s]), plain.map((x) => [x.i.id, x.s]));
      assert.equal(book.reference(packed), book.list.find((e) => e.keys.some((q) => packed.includes(q))) || null);
      const x = book.list[rnd(book.list.length)];
      if (rnd(3)) { book.remove(x); if (rnd(2)) book.add(x); }
    }
  }
});

test("matching with very many invoices of the same amount stays fast", () => {
  const n = 6000, s = new Session({ tables: {}, sheets: {} });
  s.book = { data: { invoices: Array.from({ length: n }, (_, i) => ({ id: "RE-" + (100000 + i), type: "inv", date: "2026-01-01", cust: "Firma Nr" + i, net: 10000, rate: 0.19, canc: false })), payments: [], expenses: [], customers: [], suppliers: [], recorded: [], categories: null }, known: [], bankRows: 0 };
  const t = seconds(() => s.addFile("a.csv", lines(n, (i) => `05.01.2026;119;Firma Nr${i};;`)));
  assert.ok(t < 4, t.toFixed(1) + " s");
  assert.deepEqual([s.rows[17].doc, s.rows[17].conf], ["RE-100017", 2]);
});

test("very long lists with common words give the same candidates and stay fast", () => {
  let seed = 11;
  const rnd = (n) => { seed = (seed * 1103515245 + 12345) & 0x7fffffff; return seed % n; };
  const often = ["FIRMA", "BAU", "NORD", "KÖLN"], word = () => (rnd(5) < 3 ? often[rnd(4)] : "W" + rnd(300));
  const name = () => Array.from({ length: rnd(4) }, word).join(" "), make = (id) => ({ id, row: id, cust: name(), keys: rnd(3) ? ["K" + (1000 + rnd(60))] : [] });
  const book = new M.SameAmount((x) => x.cust), plain = Array.from({ length: 1500 }, (_, i) => make(i));
  plain.forEach((x) => book.add(x));
  for (let k = 0; k < 600; k++) {
    const hay = Array.from({ length: 1 + rnd(4) }, word).join(rnd(4) ? " " : ""), packed = "XK" + (1000 + rnd(70)) + "9";
    const want = plain.map((i) => ({ i, s: M.nameScore(i.cust, hay) })).sort((a, b) => b.s - a.s).slice(0, 3);
    assert.deepEqual(book.best(hay).map((x) => [x.i.id, x.s]), want.map((x) => [x.i.id, x.s]));
    assert.equal(book.reference(packed), plain.find((e) => e.keys.some((q) => packed.includes(q))) || null);
    if (rnd(10) < 8) {
      const n = rnd(2) ? rnd(plain.length) : 0, [x] = plain.splice(n, 1);
      assert.equal(book.withRow(x.row), x);
      book.remove(x);
      book.remove(x);
      assert.equal(book.withRow(x.row), undefined);
    } else { const x = make(5000 + k); plain.push(x); book.add(x); }
    assert.equal(book.size, plain.length);
  }
  assert.deepEqual(book.list, plain);
  // the ranking for a common word is made once, not once per transaction
  const many = new M.SameAmount((x) => x.cust);
  for (let i = 0; i < 20000; i++) many.add({ id: i, cust: "FIRMA NR" + i });
  many.best("FIRMA NR1");
  const kept = many.index.kept;
  for (let i = 0; i < 20000; i++) { const [b] = many.best("FIRMA NR" + i + " RECHNUNG"); assert.equal(b.i.id, i); many.remove(b.i); }
  assert.ok(kept > 0 && many.size === 0);
});

test("crafted files stay linear: slashes, many references, long texts, long numbers", () => {
  const quick = (what, f, limit = 3000) => { const a = performance.now(); f(); const ms = performance.now() - a; assert.ok(ms < limit, `${what}: ${Math.round(ms)} ms`); };
  quick("MT940 slashes", () => E.run(enc(":20:X\n:25:1\n:60F:C260101EUR0,00\n:61:2601020102C5,00NTRFX\n:86:/NAME/" + "/".repeat(300000) + "x\n:62F:C260102EUR5,00\n-"), {}));
  quick("MT940 repeated marks", () => E.run(enc(":20:X\n:60F:C260101EUR0,00\n:61:2601020102C5,00NTRF\n:86:" + "EREF+".repeat(80000) + "\n:62F:C260101EUR5,00\n"), {}));
  quick("MT940 empty balances and blanks", () => E.run(enc(":20:X\n:60F:C260101EUR0,00\n" + ":62F:\n".repeat(20000) + " ".repeat(2e6)), {}));
  const strd = Array.from({ length: 30000 }, (_, i) => `<Strd><CdtrRefInf><Ref>RF${i}</Ref></CdtrRefInf></Strd>`).join("");
  quick("CAMT references", () => {
    const r = E.run(enc(`<?xml version="1.0"?><Document><BkToCstmrStmt><Stmt><Ntry><Amt Ccy="EUR">5.00</Amt><CdtDbtInd>CRDT</CdtDbtInd><Sts>BOOK</Sts><BookgDt><Dt>2026-01-02</Dt></BookgDt><NtryDtls><TxDtls><RmtInf><Ustrd>RF7 a</Ustrd>${strd}</RmtInf></TxDtls></NtryDtls></Ntry></Stmt></BkToCstmrStmt></Document>`), {});
    assert.ok(r.rows[0].purpose.startsWith("RF7 a RF0 RF1 RF2 RF3 RF4 RF5 RF6 RF8"), "a reference that is already written is not repeated");
  });
  const book = new M.SameAmount((x) => x.cust);
  for (let i = 0; i < 2000; i++) book.add({ id: i, cust: "N" + String(i).padEnd(5 + (i % 60), "x") });
  quick("long texts, many lengths of names", () => { for (let i = 0; i < 300; i++) book.best(("LANGER TEXT " + i + " ").repeat(200)); });
  assert.equal(book.best("ZAHLUNG N77" + "X".repeat(20))[0].i.id, 77);
  quick("long invoice numbers", () => {
    const b = M.buildBook({ invoices: Array.from({ length: 20 }, (_, i) => ({ id: "R" + i + "9".repeat(30000), type: "inv", date: "2026-01-01", cust: "K", net: 100, rate: 0, canc: false })), payments: [], expenses: [], recorded: [] });
    assert.equal(b.invoices.size, 20);
  }, 1000);
  /* an empty element that is never closed, followed by very many transactions */
  const many = "<OFX><BANKMSGSRSV1><STMTTRNRS><STMTRS><CURDEF>EUR<BANKACCTFROM><ACCTID>1</BANKACCTFROM><BANKTRANLIST><DTEND>" + "<STMTTRN><DTPOSTED>20260102<TRNAMT>1.00<FITID>A</STMTTRN>".repeat(130000) + "</BANKTRANLIST></STMTRS></STMTTRNRS></BANKMSGSRSV1></OFX>";
  assert.equal(E.run(enc(many), {}).totals.read, 130000);
});

test("party of a category rule: long lists give the same name as comparing one by one", () => {
  const words = ["Nord", "Süd", "Bau", "Holz", "Metall", "Technik", "GmbH", "AG", "x"];
  let seed = 7;
  const rnd = (n) => (seed = (seed * 48271) % 2147483647) % n;
  const name = () => Array.from({ length: 1 + rnd(3) }, () => words[rnd(words.length)]).join(" ") + (rnd(3) ? " " + (100 + rnd(400)) : "");
  const row = (text) => ({ cents: -1000, date: "2026-01-15", text, purpose: "", e2e: "", iban: "", cat: "Miete", rate: 0.19, ruleNo: 1, orig: null, codes: [] });
  for (let k = 0; k < 20; k++) {
    const list = [...new Set(Array.from({ length: 300 }, name))], long = M.buildBook({ invoices: [], payments: [], expenses: [], suppliers: list });
    for (let i = 0; i < 100; i++) {
      const text = name() + " " + name(), first = list.find((n) => M.nameScore(n, text.toUpperCase()) === 1);
      assert.equal(M.propose(row(text), long).party, first || "", text);
    }
  }
  const many = M.buildBook({ invoices: [], payments: [], expenses: [], suppliers: Array.from({ length: 20000 }, (_, i) => `Lieferant ${i}x GmbH`) }), a = performance.now();
  for (let i = 0; i < 20000; i++) M.propose(row("Unbekannt AG"), many);
  assert.ok(performance.now() - a < 5000, "20,000 suppliers and 20,000 transactions");
});
