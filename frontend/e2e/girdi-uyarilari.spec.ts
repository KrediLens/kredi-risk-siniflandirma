import { AxeBuilder } from "@axe-core/playwright";
import { expect, test, type Page, type Request } from "./fixtures";
import { patchStoredResult, submitSample } from "./helpers";
import type { InputWarning, PredictionResponse } from "../lib/types";

const isPredict = (r: Request) => new URL(r.url()).pathname === "/api/predict";

const WARNING: InputWarning = {
  field: "loan_amnt",
  label: "Kredi tutarı",
  group: null,
  kind: "above",
  value: 40000,
  unit: "$",
  warn_below: 1000,
  warn_above: 35000,
  message: "Kredi tutarı (40.000 $) eğitim verisindeki olağan aralığın üstünde (1.000 $ – 35.000 $).",
};

/** Yeni uyarı kutularında kendiliğinden saptanabilen erişilebilirlik ihlali (ör. düşük kontrast) olmamalı. */
async function expectAccessible(page: Page) {
  const results = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
  expect(results.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(" | ")}`)).toEqual([]);
}

/** Simülatörü açar ve başlangıç sonucunu bekler. */
async function openSimulator(page: Page) {
  const baseline = page.waitForResponse((r) => isPredict(r.request()));
  await page.goto("/simulator");
  await baseline;
  await expect(page.getByTestId("karsilastirma")).toContainText("henüz değişiklik yok");
}

/** Sayı kutusuna değer yazar ve o değerle atılan isteğin yanıtını döndürür. */
async function setBox(page: Page, label: string, value: string) {
  const responsePromise = page.waitForResponse((r) => isPredict(r.request()));
  const box = page.getByLabel(`${label}, sayı olarak`);
  await box.fill(value);
  await box.press("Enter");
  return (await (await responsePromise).json()) as PredictionResponse;
}

test.describe("girdi uyarıları: sonuç sayfası", () => {
  test("uyarı varsa arka ucun cümlesi gösterilir", async ({ page }) => {
    await patchStoredResult(page, (d) => ({ ...d, input_warnings: [WARNING], input_warnings_checked: true }));
    await submitSample(page);
    const box = page.getByRole("region", { name: "Model güvenilirliği" });
    await expect(box.getByText(WARNING.message)).toBeVisible();
    await expect(box.getByText("Tüm girdiler eğitim verisindeki olağan aralıkta.")).toHaveCount(0);
  });

  test("denetim yapılamadıysa 'hepsi olağan' denmez, yapılamadığı söylenir", async ({ page }) => {
    await patchStoredResult(page, (d) => ({ ...d, input_warnings: [], input_warnings_checked: false }));
    await submitSample(page);
    const box = page.getByRole("region", { name: "Model güvenilirliği" });
    await expect(box.getByText("Girdi denetimi yapılamadı")).toBeVisible();
    await expect(box.getByText("Tüm girdiler eğitim verisindeki olağan aralıkta.")).toHaveCount(0);
  });

  test("denetim yapıldı ve uyarı yoksa girdilerin olağan olduğu yazılır", async ({ page }) => {
    await patchStoredResult(page, (d) => ({ ...d, input_warnings: [], input_warnings_checked: true }));
    await submitSample(page);
    const box = page.getByRole("region", { name: "Model güvenilirliği" });
    await expect(box.getByText("Tüm girdiler eğitim verisindeki olağan aralıkta.")).toBeVisible();
  });
});

test.describe("girdi uyarıları: simülatör", () => {
  test("olağan aralığın dışındaki değerde arka ucun uyarısı görünür, değer düzelince kaybolur", async ({ page }) => {
    await openSimulator(page);
    await expect(page.getByTestId("girdi-denetimi")).toHaveCount(0);

    const body = await setBox(page, "Kredi tutarı ($)", "40000");
    test.skip(body.input_warnings_checked === false, "arka uçta aralık tablosu yüklü değil");
    const warning = body.input_warnings?.find((w) => w.field === "loan_amnt");
    expect(warning, "arka uç kredi tutarı için uyarı döndürmeli").toBeTruthy();
    await expect(page.getByTestId("girdi-denetimi").getByText(warning!.message)).toBeVisible();
    await expectAccessible(page);

    // Başlangıç değerine (10.000 $) dönülürse istek atılmaz; aralık içinde başka bir değer yazılır.
    const back = await setBox(page, "Kredi tutarı ($)", "12000");
    expect(back.input_warnings ?? []).toEqual([]);
    await expect(page.getByTestId("girdi-denetimi")).toHaveCount(0);
  });

  test("denetim yapılamadıysa bu söylenir", async ({ page }) => {
    await page.route("**/api/predict?*", async (route) => {
      const response = await route.fetch();
      if (!response.ok()) return route.fulfill({ response });
      const json = (await response.json()) as PredictionResponse;
      await route.fulfill({ response, json: { ...json, input_warnings: [], input_warnings_checked: false } });
    });
    await openSimulator(page);
    await expect(page.getByTestId("girdi-denetimi").getByText("Girdi denetimi yapılamadı")).toBeVisible();
    await expectAccessible(page);
  });
});
