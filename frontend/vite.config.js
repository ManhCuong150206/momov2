import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { fileURLToPath, URL } from "node:url";

const target = "http://localhost:8000";
const paths = ["/auth", "/wallet", "/transactions", "/assistant", "/cases", "/staff", "/events", "/demo", "/health"];

export default defineConfig({
  plugins: [react()],
  resolve: { alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) } },
  server: { proxy: Object.fromEntries(paths.map((p) => [p, target])) },
});
