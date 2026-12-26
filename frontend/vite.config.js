import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  // The existing CRA codebase contains JSX in .js files. CRA handled this
  // automatically; tell Vite/esbuild to keep doing so during dev, tests, and builds.
  esbuild: {
    loader: "jsx",
    include: /src\\.*\\.js$/,
    exclude: [],
  },
  // Django serves build/index.html; WhiteNoise serves /static/*.
  // Docker relocates build/static to build/root/static after this build.
  base: "/",
  build: {
    outDir: "build",
    assetsDir: "static",
    emptyOutDir: true,
    sourcemap: false,
  },
  server: {
    host: "0.0.0.0",
    port: 3000,
    strictPort: true,
    proxy: {
      "/api": "http://localhost:8000",
      "/accounts": "http://localhost:8000",
      "/admin": "http://localhost:8000",
      "/media": "http://localhost:8000",
    },
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./src/setupTests.js"],
    css: true,
  },
});
