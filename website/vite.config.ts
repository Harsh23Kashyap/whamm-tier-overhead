import { defineConfig } from "vite";

// SITE_BASE is the path the host serves the site under, set when the site is deployed.
export default defineConfig({
  base: process.env.SITE_BASE ?? "./",
  build: { outDir: "dist", emptyOutDir: true, assetsInlineLimit: 0, modulePreload: { polyfill: false }, rollupOptions: { input: { main: "index.html", notfound: "404.html" } } },
});
