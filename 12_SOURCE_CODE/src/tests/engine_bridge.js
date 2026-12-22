// Test helper: reads one JSON request per line {data: base64, options}, writes one JSON result per line.
const E = require("../engine/engine.js");
require("readline").createInterface({ input: process.stdin }).on("line", (l) => {
  const q = JSON.parse(l);
  let out;
  try { out = E.run(new Uint8Array(Buffer.from(q.data, "base64")), q.options); delete out.mapping; for (const r of out.rows || []) delete r.amb; }
  catch (e) { out = { crash: String(e.stack || e) }; }
  process.stdout.write(JSON.stringify(out) + "\n");
});
