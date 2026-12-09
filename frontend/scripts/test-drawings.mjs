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
// tests/drawings (D1 on) and tests/ui (R0 on: shared components, rendered to static markup)
const entries = ["drawings", "ui"].flatMap((sub) => {
  const dir = join(root, "tests", sub);
  try { return readdirSync(dir).filter((f) => f.endsWith(".test.ts")).map((f) => join(dir, f)); } catch { return []; }
});
const out = mkdtempSync(join(tmpdir(), "drawings-tests-"));
try {
  await build({ entryPoints: entries, bundle: true, platform: "node", format: "esm", outdir: out, outbase: join(root, "tests"), sourcemap: "inline", logLevel: "error",
                define: { "import.meta.env.MODE": '"test"' },
                // react-dom/server (tests/ui) requires Node built-ins at run time; give the ESM bundle a require
                banner: { js: `import { createRequire as __cr } from "node:module"; const require = __cr(${JSON.stringify(join(root, "package.json"))});` } });
  // two source folders: esbuild keeps them as subfolders of `out`
  const files = readdirSync(out, { recursive: true }).map(String).filter((f) => f.endsWith(".js")).map((f) => join(out, f));
  const r = spawnSync(process.execPath, ["--test", "--test-reporter=spec", ...files], { stdio: "inherit", env: { ...process.env, DRAWINGS_TEST_ROOT: root } });
  process.exitCode = r.status ?? 1;
} finally {
  rmSync(out, { recursive: true, force: true });
}
