// Property tests of the import engine with fast-check. Run: node --test 24_DEV_TOOLS/tests/engine.property.test.js
// More cases: FC_RUNS=20000. A failure prints the smallest input that breaks the rule together with its seed.
const test = require("node:test"), assert = require("node:assert/strict"), path = require("node:path"), fc = require("fast-check");
const engine = path.join(__dirname, "..", "..", "12_SOURCE_CODE", "src", "engine");
const E = require(path.join(engine, "engine.js")), M = require(path.join(engine, "match.js"));
fc.configureGlobal({ numRuns: +(process.env.FC_RUNS || 2000) });

const bytes = (s) => new Uint8Array(Buffer.from(s, "utf8"));
const run = (s, more) => E.run(typeof s === "string" ? bytes(s) : s, { rules: [], ...more });
const german = (c) => (c < 0 ? "-" : "") + String(Math.floor(Math.abs(c) / 100)).replace(/\B(?=(\d{3})+$)/g, ".") + "," + String(Math.abs(c) % 100).padStart(2, "0");
const english = (c) => (c < 0 ? "-" : "") + String(Math.floor(Math.abs(c) / 100)).replace(/\B(?=(\d{3})+$)/g, ",") + "." + String(Math.abs(c) % 100).padStart(2, "0");
const cents = fc.integer({ min: -(10 ** 11), max: 10 ** 11 }).filter((c) => c !== 0);
const day = fc.tuple(fc.integer({ min: 1, max: 12 }), fc.integer({ min: 1, max: 28 })).map(([m, d]) => [String(d).padStart(2, "0"), String(m).padStart(2, "0")]);
const rowsOf = fc.array(fc.tuple(day, cents), { minLength: 1, maxLength: 30 });
const csv = (rows, money) => "Buchungstag;Betrag;Buchungstext\n" + rows.map(([[d, m], c], i) => `${d}.${m}.2026;${money(c)};Kunde ${i}`).join("\n") + "\n";
const quoted = (s) => '"' + s.replace(/"/g, '""') + '"';

test("amounts and dates survive the German and the English notation to the cent", () => {
  fc.assert(fc.property(rowsOf, fc.constantFrom([german, ","], [english, "."]), (rows, [money, decimal]) => {
    const res = run(csv(rows, money), { decimal });
    assert.deepEqual(res.rows.map((r) => [r.date, r.cents]), rows.map(([[d, m], c]) => [`2026-${m}-${d}`, c]));
  }));
});

test("totals always equal the sum of the rows", () => {
  fc.assert(fc.property(rowsOf, (rows) => {
    const { totals: t, rows: out } = run(csv(rows, german)), used = out.filter((r) => r.status === "ok" || r.status === "review");
    assert.equal(t.read, rows.length);
    assert.equal(t.net, used.reduce((s, r) => s + r.cents, 0));
    assert.equal(t.income - t.expense, t.net);
  }));
});

test("any text in a bank file stays text and never changes the amount", () => {
  fc.assert(fc.property(fc.string({ unit: "grapheme", maxLength: 60 }).filter((s) => !/[\0\r\n]/.test(s)), cents, (text, c) => {
    const res = run(`Buchungstag;Buchungstext;Betrag\n01.03.2026;${quoted(text)};${german(c)}\n02.03.2026;Kunde;1,00\n`, { delimiter: ";" });
    assert.equal(res.rows.length, 2);
    assert.equal(res.rows[0].cents, c);
  }));
});

test("no input crashes the engine", () => {
  const mt = fc.array(fc.constantFrom(":20:X", ":25:DE1", ":60F:C260101EUR1,00", ":61:2601020102C5,00NTRF", ":61:", ":86:166?20SVWZ+", "?32", ":62F:C260101EUR", "-", "{1:", ":61:9999999999D,"), { maxLength: 15 }).map((l) => ":20:A\n:61:2601010101C1,00NTRF\n" + l.join("\n"));
  const xml = fc.array(fc.constantFrom("<Ntry>", "</Ntry>", "<Amt Ccy='EUR'>", "1.00", "</Amt>", "<!DOCTYPE x>", "&#x0;", "&lt;", "<![CDATA[", "<CdtDbtInd>DBIT</CdtDbtInd>", "<", ">"), { maxLength: 25 }).map((l) => "<Document><BkToCstmrStmt><Stmt>" + l.join("") + "</Stmt></BkToCstmrStmt></Document>");
  fc.assert(fc.property(fc.oneof(fc.uint8Array({ maxLength: 300 }), fc.string({ maxLength: 300 }).map(bytes), mt.map(bytes), xml.map(bytes)), (data) => {
    const res = run(data);
    assert.ok(res && (res.error || Array.isArray(res.rows)));
  }));
});

test("reading the same file again adds nothing", () => {
  fc.assert(fc.property(rowsOf, (rows) => {
    const file = csv(rows, german), first = run(file).rows;
    const known = first.map(({ account, date, cents: c, text, purpose, id, e2e, ref }) => ({ account, date, cents: c, text, purpose, id, e2e, ref }));
    assert.ok(run(file, { known }).rows.every((r) => r.status === "dup"));
  }));
});

test("tax is exact, rounded half away from zero and symmetric", () => {
  fc.assert(fc.property(fc.integer({ min: 0, max: 10 ** 13 }), fc.constantFrom(0, 7, 19), (net, percent) => {
    const exact = Number((BigInt(net) * BigInt(percent) * 2n + 100n) / 200n);
    assert.equal(M.taxOf(net, percent / 100), exact);
    assert.equal(M.taxOf(-net, percent / 100) + 0, -exact + 0);
  }));
});
