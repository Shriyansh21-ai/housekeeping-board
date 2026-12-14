import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";

// Dev proxy: the SPA calls /api/* and Vite forwards to the FastAPI dev server on
// 127.0.0.1:8000, so there is no CORS setup and the same paths work in production.
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
      },
    },
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./src/test/setup.ts"],
    css: true,
  },
});
