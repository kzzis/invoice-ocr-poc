import { defineConfig, type PluginOption } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig(async () => {
  const plugins: PluginOption[] = [react()];
  // Phones only allow live camera access on HTTPS.
  // `HTTPS=1 npm run dev -- --host` serves a self-signed certificate on your LAN address.
  if (process.env.HTTPS) {
    plugins.push((await import("@vitejs/plugin-basic-ssl")).default());
  }
  return {
    plugins,
    // The browser only talks to Vite; /api is forwarded to the C# backend (no CORS needed).
    server: { proxy: { "/api": "http://localhost:5080" } },
  };
});
