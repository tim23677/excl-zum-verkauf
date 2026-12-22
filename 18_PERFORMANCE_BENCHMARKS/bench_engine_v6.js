"use strict";
// Times one import run. Usage: node bench_engine_v6.js v5|v6 ENGINE_DIR FILE.csv [WORKBOOK_IN SCHEMA WORKBOOK_OUT | ROWS_OUT]
const fs = require("fs"), path = require("path");
const [version, dir, csv, a, b, c] = process.argv.slice(2);
const bytes = new Uint8Array(fs.readFileSync(csv)), now = () => Number(process.hrtime.bigint()) / 1e9;
const rules = [{ kw: "Buchung 1", scope: "both", cat: "Sonstiges", rate: 0.19 }, { kw: "Buchung 2", scope: "both", cat: "Material", rate: 0.07 }];
(async () => {
  const out = {};
  const E = require(path.resolve(dir, "engine.js"));
  let t = now();
  if (version === "v5") {
    const X = require(path.resolve(dir, "export.js")), res = E.run(bytes, { rules });
    out.import_s = now() - t; t = now();
    out.export_bytes = Buffer.byteLength(X.toTSV(res, "de", true)); out.export_s = now() - t;
    Object.assign(out, { rows: res.totals.read, errors: res.totals.error, income: res.totals.income, expense: res.totals.expense });
    if (a) fs.writeFileSync(a, JSON.stringify(res.rows.filter((r) => r.status !== "error").map((r) => [r.date, r.cents, r.text, r.purpose, r.cat, r.rate, r.net])));
  } else {
    const { Session } = require(path.resolve(dir, "session.js"));
    const s = new Session(JSON.parse(fs.readFileSync(b || a, "utf8")));
    if (!c) {
      s.settings.rules = rules;
      t = now(); const r = s.addFile("bench.csv", bytes); out.import_s = now() - t;
      for (const x of s.rows) if (x.take === 2) x.take = 1;
      t = now(); out.export_bytes = Buffer.byteLength((await s.export("tsv", "de", ",")).text); out.export_s = now() - t;
      Object.assign(out, { rows: r.summary.read, errors: r.summary.error, income: s.rows.reduce((n, x) => n + (x.cents > 0 ? x.cents : 0), 0), expense: s.rows.reduce((n, x) => n - (x.cents < 0 ? x.cents : 0), 0) });
    } else {
      // full way of version 6: connect the workbook, import, match, write a new workbook and read it back; rows stay "open" in the bank sheet
      t = now(); await s.linkWorkbook("bench.xlsx", new Uint8Array(fs.readFileSync(a))); out.link_s = now() - t;
      s.settings.rules = rules;
      t = now(); s.addFile("bench.csv", bytes); out.import_s = now() - t;
      for (const x of s.rows) { x.take = 1; x.post = "open"; x.parts = []; }
      t = now(); const r = await s.takeover(); out.takeover_s = now() - t; out.rows = r.protocol.rows;
      fs.writeFileSync(c, r.bytes);
    }
  }
  out.peak_rss_mb = Math.round(process.resourceUsage().maxRSS / 1024);
  out.cpu_s = Math.round((process.resourceUsage().userCPUTime + process.resourceUsage().systemCPUTime) / 1e4) / 100;
  console.log(JSON.stringify(out));
})();
