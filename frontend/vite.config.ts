import path from "node:path";
import tailwindcss from "@tailwindcss/vite";
import { tanstackRouter } from "@tanstack/router-plugin/vite";
import react from "@vitejs/plugin-react";
import type { Connect, Plugin } from "vite";
import { defineConfig } from "vite";

function rewriteGames(
  req: Connect.IncomingMessage,
  _res: unknown,
  next: Connect.NextFunction,
) {
  const url = req.url ?? "";
  const pathname = url.split("?")[0];
  if (pathname === "/games" || pathname.startsWith("/games/")) {
    req.url = "/app.html" + url.slice(pathname.length);
  }
  next();
}

// A production host needs the same rewrite: /games/* serves app.html.
function gamesToApp(): Plugin {
  return {
    name: "games-to-app",
    configureServer: (server) => void server.middlewares.use(rewriteGames),
    configurePreviewServer: (server) =>
      void server.middlewares.use(rewriteGames),
  };
}

const proxy = { "/api": "http://127.0.0.1:8000" };

export default defineConfig({
  appType: "mpa",
  plugins: [
    tanstackRouter({ target: "react", autoCodeSplitting: true }),
    react(),
    tailwindcss(),
    gamesToApp(),
  ],
  resolve: { alias: { "@": path.resolve(import.meta.dirname, "src") } },
  server: { proxy },
  preview: { proxy },
  build: { rollupOptions: { input: "app.html" } },
});
