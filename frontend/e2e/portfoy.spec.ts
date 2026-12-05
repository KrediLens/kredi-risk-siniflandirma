import { expect, test } from "@playwright/test";
import { submitSample } from "./helpers";
import type { StatsSummary } from "../lib/types";

const emptySummary: StatsSummary = {
  filters: { start: null, end: null, model_version: null, include_mock: true },
  total: 0,
  mock_predictions: 0,
  mean_probability: null,
  groups: [
    { risk_group: "Düşük", count: 0, share: 0, mean_probability: null },
    { risk_group: "Orta", count: 0, share: 0, mean_probability: null },
    { risk_group: "Yüksek", count: 0, share: 0, mean_probability: null },
  ],
  daily: [],
  by_model_version: {},
};

test("yeni başvuru portföy panelindeki toplamı artırır; sayılar arka uçla aynıdır", async ({ page, request }) => {
  const before = (await (await request.get("/api/stats/summary")).json()) as StatsSummary;
  await submitSample(page);

  await page.goto("/portfoy");
  const table = page.getByRole("region", { name: "Risk gruplarına göre dağılım tablosu" });
  await expect(table).toBeVisible();

  // Başka sınamalar da koşut olarak başvuru girdiği için tam eşitlik yerine artış denetlenir.
  const after = (await (await request.get("/api/stats/summary")).json()) as StatsSummary;
  expect(after.total).toBeGreaterThan(before.total);

  // Tablodaki üç satırın toplamı, aynı anda okunan özetle tutarlıdır.
  const rows = table.getByRole("row").filter({ has: page.getByRole("rowheader") });
  await expect(rows).toHaveCount(3);
  const counts = await rows.evaluateAll((trs) => trs.map((tr) => Number((tr.children[2].textContent ?? "").replace(/\./g, ""))));
  expect(counts.reduce((a, b) => a + b, 0)).toBeGreaterThanOrEqual(after.total);

  await expect(page.getByRole("img", { name: /Günlere göre tahmin sayısı/ })).toBeVisible();
  await page.getByText("Tablo olarak göster").click();
  await expect(page.getByRole("region", { name: "Günlere göre tahmin sayısı tablosu" }).getByRole("row")).not.toHaveCount(1);
});

test("kayıt yokken boş durum gösterilir ve yeni başvuruya yönlendirir", async ({ page }) => {
  await page.route("**/api/stats/summary*", (route) => route.fulfill({ json: emptySummary }));
  await page.goto("/portfoy");
  await expect(page.getByText("Henüz kayıtlı tahmin yok")).toBeVisible();
  await page.getByRole("main").getByRole("link", { name: "Yeni başvuru" }).click();
  await expect(page).toHaveURL(/\/basvuru$/);
});

test("süzgeçler arka uca iletilir; sonuç yoksa süzgeçleri temizleme önerilir", async ({ page }) => {
  await page.goto("/portfoy");
  const requestPromise = page.waitForRequest((r) => r.url().includes("/api/stats/summary?") && r.url().includes("start=2031-01-01"));
  await page.getByLabel("Başlangıç").fill("2031-01-01");
  await requestPromise;
  await expect(page.getByText("Bu süzgeçlere uyan tahmin yok")).toBeVisible();

  await page.getByLabel("Bitiş").fill("2030-01-01");
  await expect(page.getByText("Başlangıç günü bitiş gününden sonra olamaz.")).toBeVisible();

  await page.getByRole("button", { name: "Süzgeçleri temizle" }).click();
  await expect(page.getByLabel("Başlangıç")).toHaveValue("");
  await expect(page.getByText("Başlangıç günü bitiş gününden sonra olamaz.")).toHaveCount(0);

  const mockRequest = page.waitForRequest((r) => r.url().includes("include_mock=false"));
  await page.getByLabel("Sahte model tahminlerini dahil et").uncheck();
  await mockRequest;
});

test("özet alınamazsa hata, istek numarası ve yeniden deneme gösterilir", async ({ page }) => {
  let fail = true;
  await page.route("**/api/stats/summary*", (route) =>
    fail
      ? route.fulfill({
          status: 500,
          headers: { "x-request-id": "e2e-istek-7" },
          contentType: "application/json",
          body: JSON.stringify({ detail: "Sunucu hatası" }),
        })
      : route.fulfill({ json: emptySummary }),
  );
  await page.goto("/portfoy");
  const alert = page.getByRole("alert").filter({ hasText: "Portföy özeti alınamadı" });
  await expect(alert).toContainText("Sunucu hatası");
  await expect(alert).toContainText("e2e-istek-7");

  fail = false;
  await alert.getByRole("button", { name: "Yeniden dene" }).click();
  await expect(alert).toHaveCount(0);
  await expect(page.getByText("Henüz kayıtlı tahmin yok")).toBeVisible();
});
