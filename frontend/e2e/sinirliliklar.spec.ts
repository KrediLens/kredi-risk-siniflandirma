import { AxeBuilder } from "@axe-core/playwright";
import { expect, test, type Page } from "./fixtures";
import { expectNoHorizontalOverflow, patchStoredResult, submitSample } from "./helpers";
import type { ApplicationList, ApplicationListItem } from "../lib/types";

async function expectAccessible(page: Page) {
  const results = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
  expect(results.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(" | ")}`)).toEqual([]);
}

test.describe("modelin sınırlılıkları", () => {
  test("ana sayfadaki bağlantı model sayfasındaki sınırlılıklar bölümünü açar", async ({ page }) => {
    // Üstteki tablolar geç gelince bölüm ekranın dışına itilmemeli: ölçüt yanıtı bilerek geciktirilir.
    await page.route("**/api/models/metrics", async (route) => {
      await new Promise((r) => setTimeout(r, 1500));
      await route.continue();
    });
    await page.goto("/");
    await page.getByRole("link", { name: "Modelin amaçlanan kullanımı ve sınırlılıkları" }).click();
    await page.waitForURL("**/modeller#sinirliliklar");
    const section = page.getByRole("region", { name: "Amaçlanan kullanım ve sınırlılıklar" });
    await expect(page.getByRole("heading", { name: "Doğrulama kümesi ölçüt tablosu" })).toBeVisible();
    await expect(section).toBeInViewport();
    await expect(section.getByRole("heading", { name: "Ne için kullanılmamalı" })).toBeVisible();
    await expect(section.getByText("Ayırt etme gücü sınırlı")).toBeVisible();
    await expectNoHorizontalOverflow(page);
    await expectAccessible(page);
  });

  test("bölüm ölçüt dosyası sunulamadığında da görünür", async ({ page }) => {
    await page.route("**/api/models/metrics", (route) => route.fulfill({ status: 503, json: { detail: "Ölçüt dosyası yok." } }));
    await page.goto("/modeller");
    await expect(page.getByRole("region", { name: "Amaçlanan kullanım ve sınırlılıklar" })).toBeVisible();
  });
});

test.describe("alt grup notu: sonuç sayfası", () => {
  test("küçük işletme kredisinde modelin bu grupta zayıf olduğu söylenir", async ({ page }) => {
    await patchStoredResult(page, (d) => ({ ...d, application: { ...d.application, purpose: "small_business" } }));
    await submitSample(page);
    const note = page.getByTestId("alt-grup-notu");
    await expect(note).toContainText("Küçük işletme kredilerinde model daha az güvenilir");
    await expect(note).toContainText("0,597");
    await expectNoHorizontalOverflow(page);
    await expectAccessible(page);
    await note.getByRole("link", { name: "Modelin sınırlılıkları" }).click();
    await page.waitForURL("**/modeller#sinirliliklar");
  });

  test("başka amaçlı kredide not gösterilmez", async ({ page }) => {
    await submitSample(page);
    await expect(page.getByTestId("alt-grup-notu")).toHaveCount(0);
  });
});

test.describe("portföydeki yeri", () => {
  test("aynı olasılıkta çok başvuru olunca noktalar grafiğin dışına taşmaz", async ({ page }) => {
    const version = "deneme-modeli";
    const items: ApplicationListItem[] = Array.from({ length: 60 }, (_, i) => ({
      id: 9000 + i,
      created_at: "2026-11-20T09:30:00Z",
      loan_amnt: 10000,
      purpose: "car",
      annual_inc: 60000,
      fico_range_low: 700,
      fico_range_high: 704,
      prediction: {
        prediction_id: 9000 + i,
        probability_default: 0.104,
        risk_group: "Düşük",
        model_version: version,
        is_mock_model: false,
        created_at: "2026-11-20T09:30:00Z",
      },
    }));
    await page.route("**/api/applications?limit=200", (route) =>
      route.fulfill({ json: { total: items.length, limit: 200, offset: 0, items } satisfies ApplicationList }),
    );
    await patchStoredResult(page, (d) => ({
      ...d,
      prediction: d.prediction && {
        ...d.prediction,
        is_mock_model: false,
        thresholds_provisional: false,
        model_version: version,
        thresholds: { low: 0.1075, high: 0.2643 },
      },
    }));
    await submitSample(page);
    const chart = page.getByTestId("portfoy-yer-grafik");
    await expect(chart).toBeVisible();
    const box = (await chart.boundingBox())!;
    const dots = page.getByTestId("portfoy-yer-nokta");
    expect(await dots.count()).toBeGreaterThan(0);
    for (const dot of await dots.all()) {
      const b = (await dot.boundingBox())!;
      expect(b.y, "nokta grafiğin üstüne taşıyor").toBeGreaterThanOrEqual(box.y - 1);
    }
    // Çizilmeyen noktalar sayıdan düşmez: grup kutusu 60 başvurunun hepsini sayar.
    await expect(page.getByRole("region", { name: "Portföydeki yeri" })).toContainText("60");
  });
});
