import { defineConfig, loadEnv } from "vite";
import tailwind from "@tailwindcss/vite";
export default defineConfig(async ({ mode }) => {
  const { DARZI_DEV_PORT } = loadEnv(mode, import.meta.dirname, "DARZI_");
  let target = "http://127.0.0.1:8000";
  if (/^\d+$/.test(DARZI_DEV_PORT)) {
    const local = "http://127.0.0.1:" + DARZI_DEV_PORT;
    const health = await fetch(local + "/api/health", {
      signal: AbortSignal.timeout(1500),
    })
      .then((r) => r.json())
      .catch(() => null);
    if (health?.provider) target = local;
  }
  return {
    plugins: [tailwind()],
    server: {
      strictPort: true,
      proxy: { "/api": { target, ws: true } },
    },
  };
});
