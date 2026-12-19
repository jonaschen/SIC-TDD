import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  // Relative base so the static build works from any path (e.g. GitHub Pages).
  base: "./",
  plugins: [react()],
  worker: { format: "es" },
  build: { chunkSizeWarningLimit: 800 },
  test: { include: ["tests/unit/**/*.test.ts"], environment: "node" },
});
