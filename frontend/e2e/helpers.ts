import { expect, type Page } from "@playwright/test";
import type { PredictionResponse } from "../lib/types";

/** Formu örnek değerlerle doldurur (gönderilmez). */
export async function fillSample(page: Page) {
  await page.goto("/basvuru");
  await page.getByRole("button", { name: "Örnek değerlerle doldur" }).click();
  await expect(page.getByLabel("FICO puanı")).toHaveValue("692");
}

/** Örnek başvuruyu gönderir, sonuç sayfasını bekler ve arka ucun yanıtını döndürür. */
export async function submitSample(page: Page): Promise<PredictionResponse> {
  await fillSample(page);
  const responsePromise = page.waitForResponse((r) => r.url().endsWith("/api/predict") && r.request().method() === "POST");
  await page.getByRole("button", { name: "Başvuruyu değerlendir" }).click();
  const response = await responsePromise;
  expect(response.status()).toBe(200);
  const body = (await response.json()) as PredictionResponse;
  await page.waitForURL(`**/sonuc/${body.prediction_id}`);
  await expect(page.getByRole("heading", { name: "Başvuru sonucu" })).toBeVisible();
  return body;
}

/** Sayfa yatayda taşmıyor mu (geniş tablolar kendi bölgelerinde kayar). */
export async function expectNoHorizontalOverflow(page: Page) {
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow, "sayfa yatayda taşıyor").toBeLessThanOrEqual(0);
}

const percent1 = new Intl.NumberFormat("tr-TR", { style: "percent", minimumFractionDigits: 1, maximumFractionDigits: 1 });
export const formatPercent = (ratio: number) => percent1.format(ratio);
