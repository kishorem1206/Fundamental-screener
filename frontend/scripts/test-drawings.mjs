// Drawing-engine unit tests (D1): bundles tests/drawings/*.test.ts with the esbuild Vite already ships, then runs
// them with Node's built-in test runner. No extra dependency.
//   npm run test:drawings                 # run
//   UPDATE_SNAPSHOTS=1 npm run test:drawings   # rewrite the geometry snapshot (review the diff before committing)
import { build } from "esbuild";
import { spawnSync } from "node:child_process";
import { mkdtempSync, readdirSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";

const root = resolve(import.meta.dirname, "..");
const dir = join(root, "tests", "drawings");
const entries = readdirSync(dir).filter((f) => f.endsWith(".test.ts")).map((f) => join(dir, f));
const out = mkdtempSync(join(tmpdir(), "drawings-tests-"));
try {
  await build({ entryPoints: entries, bundle: true, platform: "node", format: "esm", outdir: out, sourcemap: "inline", logLevel: "error",
                define: { "import.meta.env.MODE": '"test"' } });
  const files = readdirSync(out).filter((f) => f.endsWith(".js")).map((f) => join(out, f));
  const r = spawnSync(process.execPath, ["--test", "--test-reporter=spec", ...files], { stdio: "inherit", env: { ...process.env, DRAWINGS_TEST_ROOT: root } });
  process.exitCode = r.status ?? 1;
} finally {
  rmSync(out, { recursive: true, force: true });
}
