import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

const target = "http://localhost:8000";
const paths = ["/auth", "/wallet", "/transactions", "/assistant", "/cases", "/staff", "/events", "/demo", "/health"];

export default defineConfig({
  plugins: [react()],
  server: { proxy: Object.fromEntries(paths.map((p) => [p, target])) },
});
