import { defineConfig } from "vite";

// GitHub Pages serves this repository as it is, so the build is written beside the source:
// 3d/index.html and 3d/assets/. Relative URLs keep it working under any path.
export default defineConfig({
  base: "./",
  build: { outDir: "..", emptyOutDir: false, assetsInlineLimit: 0, chunkSizeWarningLimit: 800 },
});
