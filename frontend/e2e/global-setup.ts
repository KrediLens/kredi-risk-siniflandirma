import type { FullConfig } from "@playwright/test";

/** Sınamalar başlamadan yığının ayakta olduğunu denetler; değilse ne yapılacağını söyler. */
export default async function globalSetup(config: FullConfig) {
  const baseURL = config.projects[0].use.baseURL ?? "http://localhost:3000";
  let detail = "";
  try {
    const res = await fetch(`${baseURL}/api/health`);
    if (res.ok) {
      const health = (await res.json()) as { database?: string };
      if (health.database === "ok") return;
      detail = `veritabanı durumu: ${health.database}`;
    } else {
      detail = `HTTP ${res.status}`;
    }
  } catch (e) {
    detail = e instanceof Error ? e.message : String(e);
  }
  throw new Error(
    `Uçtan uca sınamalar için yığın hazır değil (${baseURL}/api/health → ${detail}).\n` +
      "Önce yığını başlatın: depo kökünde `docker compose up -d --wait`.",
  );
}
