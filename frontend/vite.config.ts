import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5174,
    // never drift to 5175: the backend accepts saves only from PUBLIC_URL (localhost:5174), so a second
    // copy on another port would load but refuse every save. A second start now fails instead.
    strictPort: true,
    proxy: {
      "/api": {
        target: "http://localhost:3002",
        changeOrigin: true,
        xfwd: true,   // the backend's audit log records the visitor's address, not the proxy's
      },
    },
  },
  build: {
    chunkSizeWarningLimit: 600,
    rollupOptions: {
      output: {
        manualChunks: {
          "vendor-react": ["react", "react-dom"],
          "vendor-charts": ["recharts"],
        },
      },
    },
  },
});
