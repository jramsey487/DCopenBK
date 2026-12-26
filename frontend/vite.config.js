import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";

const sourceWithJsx = /src\/.*\.[jt]sx?$/;

export default defineConfig({
  plugins: [react()],

  // This legacy codebase contains JSX in both .js and .jsx files.
  // Apply the loader both to normal transforms and dependency scanning:
  // Vite uses a separate esbuild instance for optimizeDeps.
  esbuild: {
    loader: "jsx",
    include: sourceWithJsx,
    exclude: [],
  },
  optimizeDeps: {
    esbuildOptions: {
      loader: {
        ".js": "jsx",
      },
    },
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
