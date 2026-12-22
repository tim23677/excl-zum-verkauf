// Test helper: runs a list of session steps in Node. Usage: node session_cli.js SCHEMA.json STEPS.json
// Steps: [method, args]; "@path" strings become file bytes; {"save": path} after a step writes result.bytes. Prints all results as JSON.
const fs = require("fs"), path = require("path");
const { createHandler } = require("../engine/worker.js");
const [schema, steps] = process.argv.slice(2, 4).map((f) => JSON.parse(fs.readFileSync(f, "utf8")));
const load = (v) => (typeof v === "string" && v[0] === "@" ? new Uint8Array(fs.readFileSync(v.slice(1))) : v);
(async () => {
  const call = createHandler(schema, () => {}), out = [];
  for (const [method, args, save] of steps) {
    try {
      const r = await call(method, Object.fromEntries(Object.entries(args || {}).map(([k, v]) => [k, load(v)])));
      if (save) fs.writeFileSync(path.resolve(save), r.bytes);
      out.push(r && r.bytes ? { ...r, bytes: r.bytes.length } : r);
    } catch (e) { out.push({ failed: e.code || String(e.stack || e), detail: e.detail || "" }); }
  }
  process.stdout.write(JSON.stringify(out));
})();
