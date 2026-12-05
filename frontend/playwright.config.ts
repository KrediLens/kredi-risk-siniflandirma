import { defineConfig, devices } from "@playwright/test";

/**
 * Uçtan uca sınamalar çalışan bir yığına karşı koşar (web + API + veritabanı).
 * Yığını önce başlatın: depo kökünde `docker compose up -d --wait` ya da yerelde arka uç + `npm start`.
 * Başka bir adres için: E2E_BASE_URL=http://sunucu:3000 npm run e2e
 */
export default defineConfig({
  testDir: "./e2e",
  globalSetup: "./e2e/global-setup.ts",
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [["github"], ["html", { open: "never" }]] : [["list"]],
  use: {
    baseURL: process.env.E2E_BASE_URL ?? "http://localhost:3000",
    locale: "tr-TR",
    timezoneId: "Europe/Istanbul",
    trace: "retain-on-failure",
  },
  // Üç tarayıcı ayarı: masaüstü Chromium, dar ekran (telefon) Chromium, masaüstü WebKit.
  projects: [
    { name: "masaustu-chromium", use: { ...devices["Desktop Chrome"] } },
    { name: "mobil-chromium", use: { ...devices["Pixel 7"] } },
    { name: "masaustu-webkit", use: { ...devices["Desktop Safari"] } },
  ],
});
