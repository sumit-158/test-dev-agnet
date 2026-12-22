import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  build: {
    outDir: "../backend/static",
    // Vite empties a folder outside the project root only when told to; old bundles would pile up.
    emptyOutDir: true,
  },
  server: { proxy: { "/api": "http://localhost:8000" } },
  // Testing Library removes the rendered page after each test only when `afterEach` is global.
  test: { environment: "jsdom", globals: true },
});
