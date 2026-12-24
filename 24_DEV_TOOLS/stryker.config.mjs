// Mutation test of the import engine. Start it with run.py (working directory 12_SOURCE_CODE/src). BCP_MUTATE limits it to some files.
import { fileURLToPath } from "node:url";
const here = (p) => fileURLToPath(new URL(p, import.meta.url));
export default {
  plugins: [here("node_modules/@stryker-mutator/tap-runner/dist/src/index.js")],
  testRunner: "tap",
  tap: { testFiles: ["tests/engine.test.js", "tests/session.test.js", "tests/integrity.test.js", "tests/boundary.test.js", "tests/robust.test.js", "tests/details.test.js", "tests/files.test.js"] },
  coverageAnalysis: "perTest",
  mutate: (process.env.BCP_MUTATE || "engine/match.js,engine/parse.js,engine/engine.js,engine/session.js,engine/formats.js,engine/xlsx.js,engine/migrate.js,engine/export.js,engine/worker.js").split(","),
  ignorePatterns: ["build", "assets", "tests/fixtures", "**/__pycache__"],
  tempDirName: here(".stryker-tmp"),
  reporters: ["clear-text", "json", "html"],
  clearTextReporter: { allowColor: false, reportTests: false },
  jsonReporter: { fileName: here("reports/mutation.json") },
  htmlReporter: { fileName: here("reports/mutation.html") },
  concurrency: 2,
  timeoutMS: 20000,
};
