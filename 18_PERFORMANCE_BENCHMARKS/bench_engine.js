"use strict";
// Times the V5 import engine on one CSV file. Usage: node bench_engine.js ENGINE_DIR FILE.csv [ROWS_OUT.json]
const fs = require("fs");
const path = require("path");
const E = require(path.resolve(process.argv[2], "engine.js"));
const X = require(path.resolve(process.argv[2], "export.js"));
const bytes = new Uint8Array(fs.readFileSync(process.argv[3]));
const rules = [{ kw: "Buchung 1", scope: "both", cat: "Sonstiges", rate: 0.19 }, { kw: "Buchung 2", scope: "both", cat: "Material", rate: 0.07 }];
const t0 = process.hrtime.bigint();
const res = E.run(bytes, { rules });
const t1 = process.hrtime.bigint();
const tsv = X.toTSV(res, "de", true);
const t2 = process.hrtime.bigint();
if (process.argv[4]) {
  fs.writeFileSync(process.argv[4], JSON.stringify(res.rows.filter((r) => r.status !== "error").map((r) => [r.date, r.cents, r.text, r.purpose, r.cat, r.rate, r.net, r.dup])));
}
console.log(JSON.stringify({
  parse_categorise_s: Number(t1 - t0) / 1e9, export_tsv_s: Number(t2 - t1) / 1e9, rows: res.totals.read, errors: res.totals.error,
  tsv_bytes: Buffer.byteLength(tsv), peak_rss_mb: Math.round(process.resourceUsage().maxRSS / 1024),
}));
