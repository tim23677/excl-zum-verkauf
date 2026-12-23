"use strict";
// Worst cases of duplicate search and matching: many rows with the same day and the same amount. Usage: node bench_worst.js SRC_DIR CASE ROWS
const path = require("path");
const [dir, kind, count] = [path.resolve(process.argv[2]), process.argv[3], Number(process.argv[4])];
const E = require(dir + "/engine/engine.js"), { Session } = require(dir + "/engine/session.js");
const file = (f) => new TextEncoder().encode("Datum;Betrag;Name;End-to-End-Referenz;Transaktions-ID\n" + Array.from({ length: count }, (_, i) => f(i)).join("\n"));
const known = (f) => Array.from({ length: count }, (_, i) => ({ account: "", date: "2026-01-01", cents: 500, text: "K", purpose: "", id: "", e2e: "", ref: "", ...f(i) }));
const book = (part) => ({ data: { invoices: [], payments: [], expenses: [], customers: [], suppliers: [], recorded: [], categories: { inc: [], exp: [] }, ...part }, known: [], bankRows: 0 });
const invoices = () => Array.from({ length: count }, (_, i) => ({ id: "RE-" + (1000000 + i), type: "inv", date: "2026-01-01", cust: "Firma Nr" + i, net: 10000, rate: 0.19, canc: false }));
const cases = {
  other_names: () => [file((i) => `01.01.2026;5;Zahler ${i} neu;;`), { known: known((i) => ({ text: "Kunde " + i })) }],
  other_ids: () => [file((i) => `01.01.2026;5;K;;N${i}`), { known: known((i) => ({ id: "O" + i })) }],
  same_text: () => [file((i) => `01.01.2026;5;K;E${i};`), {}],
  equal_invoices: () => [file((i) => `05.01.2026;119,00;Firma Nr${i};;`), null],
};
const [bytes, options] = cases[kind]();
let run = () => E.run(bytes, options).rows.length;
if (!options) {
  const s = new Session({ tables: {}, sheets: {} });
  s.book = book({ invoices: invoices() });
  run = () => { s.addFile("a.csv", bytes); return s.rows.length; };
}
const began = process.hrtime.bigint(), rows = run();
console.log(JSON.stringify({ seconds: Number(process.hrtime.bigint() - began) / 1e9, rows, peak_rss_mb: Math.round(process.resourceUsage().maxRSS / 1024) }));
