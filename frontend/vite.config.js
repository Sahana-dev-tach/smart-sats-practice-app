import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Where the FastAPI backend runs during development.
const backendUrl = process.env.BACKEND_URL || "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    // The app calls /api/...; Vite forwards those calls to FastAPI.
    // The browser only ever talks to one address, so no CORS set-up is needed.
    proxy: {
      "/api": {
        target: backendUrl,
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ""),
      },
    },
  },
  preview: {
    port: 4173,
    proxy: {
      "/api": {
        target: backendUrl,
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ""),
      },
    },
  },
  test: {
    environment: "jsdom",
    setupFiles: "./src/test/setup.js",
    // On this Windows set-up the default pools sometimes failed to start
    // ("failed to find the current suite"); vmThreads starts reliably and
    // sets up jsdom once per worker, which is also faster.
    pool: "vmThreads",
  },
});
