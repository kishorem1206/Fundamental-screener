// Browser tests of the drawing tools (D1): a second dev server on 5184 in `e2e` mode, talking to a bench backend on
// 3012 that backend/scripts/e2e_drawings.sh starts. The everyday server (5174 → 3002, production) is untouched.
//   npx vite --config vite.e2e.config.ts --mode e2e
import { defineConfig, mergeConfig } from "vite";
import base from "./vite.config";

export default mergeConfig(base, defineConfig({
  server: {
    port: 5184,
    strictPort: true,
    proxy: { "/api": { target: "http://localhost:3012", changeOrigin: true, xfwd: true } },
  },
}), false);
