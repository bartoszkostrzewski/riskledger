/// <reference types="vitest/config" />
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    host: true,
    port: 5173,
    // Docker Desktop na Windows nie przekazuje zdarzeń systemu plików z bind mountów – stąd polling.
    watch: process.env.DOCKER === "true" ? { usePolling: true, interval: 300 } : undefined,
  },
  test: {
    // jsdom zamiast przeglądarki: szybkie testy komponentów; API zawsze podmienione (bez sieci).
    environment: "jsdom",
    setupFiles: ["./src/test/setup.ts"],
    include: ["src/**/*.test.{ts,tsx}"],
    restoreMocks: true,
    unstubGlobals: true,   // podmieniony fetch nie przecieka między testami
  },
});
