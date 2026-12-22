/* Import benchmark. Usage: node bench_import.js ENGINE_DIR ROWS RUNS  (one process per engine and size, so peak RSS is per case). */
"use strict";
const path = require("path");
const [dir, rowsArg, runsArg] = process.argv.slice(2);
const E = require(path.resolve(dir, "engine.js")), X = require(path.resolve(dir, "export.js"));
const rows = +rowsArg, runs = +runsArg;
const names = ["Kunde Alpha GmbH", "Miete Büro", "Stadtwerke Strom", "Telekom", "Material Nord KG", "Versicherung AG"];
const out = ["Buchungstag;Betrag;Name;Verwendungszweck"];
for (let i = 0; i < rows; i++) {
  const d = String(1 + (i % 28)).padStart(2, "0") + "." + String(1 + (i % 12)).padStart(2, "0") + ".2026";
  const amount = (i % 3 === 0 ? "" : "-") + (1 + (i * 37) % 4000) + "," + String(i % 100).padStart(2, "0");
  out.push(`${d};${amount};${names[i % names.length]};Rechnung ${i}`);
}
const bytes = new Uint8Array(Buffer.from(out.join("\r\n"), "utf-8"));
const rules = [{ kw: "kunde", cat: "Dienstleistungen", rate: 0.19 }, { kw: "miete", cat: "Miete", rate: 0 }, { kw: "strom", cat: "Sonstiges", rate: 0.19 }];
const t = {}, add = (k, v) => (t[k] = t[k] || []).push(v);
(async () => {
  const cpu0 = process.cpuUsage(), wall0 = process.hrtime.bigint();
  for (let k = 0; k < runs; k++) {
    let a = process.hrtime.bigint();
    const lap = (name) => { const b = process.hrtime.bigint(); add(name, Number(b - a) / 1e6); a = b; };
    const s = E.decode(bytes); let n = 0; E.parseCSV(s, ";", () => { n++; }); lap("parse");
    const res = E.run(bytes, { rules }); lap("import");
    if (res.error || res.rows.length !== rows) throw new Error("wrong result " + (res.error || res.rows.length));
    X.toTSV(res, "de", false); lap("tsv");
    await X.toXLSX(res, "de", false); lap("xlsx");
  }
  const cpu = process.cpuUsage(cpu0), wall = Number(process.hrtime.bigint() - wall0) / 1000;
  const stat = (v) => { const s = v.slice().sort((x, y) => x - y); return { median: +s[s.length >> 1].toFixed(1), min: +s[0].toFixed(1), max: +s[s.length - 1].toFixed(1) }; };
  const r = { rows, runs, bytes: bytes.length, peakRssMB: Math.round(process.resourceUsage().maxRSS / 1024), cpuPerWall: +((cpu.user + cpu.system) / wall).toFixed(2) };
  for (const k of Object.keys(t)) r[k] = stat(t[k]);
  console.log(JSON.stringify(r));
})();
