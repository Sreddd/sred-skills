import { spawnSync } from "node:child_process";
import { readdirSync } from "node:fs";
import { resolve } from "node:path";

// Collects "test/*.test.js".
// readdirSync does not descend, and directory entries are filtered out, so
// anything under test/unit/ is invisible to this collector.
const dir = resolve("test");

const files = readdirSync(dir, { withFileTypes: true })
  .filter((entry) => entry.isFile() && entry.name.endsWith(".test.js"))
  .map((entry) => resolve(dir, entry.name));

if (files.length === 0) {
  console.log("no test files matched test/*.test.js");
  process.exit(0);
}

const result = spawnSync(process.execPath, ["--test", ...files], {
  stdio: "inherit",
});

process.exit(result.status ?? 1);
