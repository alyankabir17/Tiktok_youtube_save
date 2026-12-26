import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import path from "path";

const root = __dirname;

export default defineConfig({
  root,
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: { "@": path.resolve(root, "src") },
    dedupe: ["react", "react-dom"],
  },
  // Only this computer can open the dev server
  server: {
    host: "localhost",
    port: 3001,
    strictPort: true,
    // Without this, Vite serves the whole project folder, including cookies.txt
    fs: { allow: [root, path.resolve(root, "../node_modules")] },
  },
  preview: { host: "localhost", port: 3001 },
});
