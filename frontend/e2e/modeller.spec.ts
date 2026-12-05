import { expect, test } from "@playwright/test";
import type { ModelMetricsResponse } from "../lib/types";

const f3 = new Intl.NumberFormat("tr-TR", { minimumFractionDigits: 3, maximumFractionDigits: 3 });

test("model karşılaştırma sayfasındaki sayılar ölçüt uç noktasıyla aynıdır", async ({ page, request }) => {
  const response = await request.get("/api/models/metrics");
  test.skip(response.status() === 503, "ölçüt dosyası sunulmuyor (503)");
  const data = (await response.json()) as ModelMetricsResponse;

  await page.goto("/modeller");
  const table = page.getByRole("region", { name: "Model ölçütleri tablosu" });
  const rows = table.getByRole("row").filter({ has: page.getByRole("rowheader") });
  await expect(rows).toHaveCount(data.models.length);

  // Her modelin ROC-AUC ve KS değeri tabloda, uç noktadaki değerin üç basamağa yuvarlanmış hâlidir.
  for (const [i, model] of data.models.entries()) {
    const metrics = model.metrics[data.evaluation_set];
    const row = rows.nth(i);
    await expect(row).toContainText(model.name);
    if (typeof metrics?.roc_auc === "number") await expect(row.getByRole("cell").nth(1)).toHaveText(f3.format(metrics.roc_auc));
    if (typeof metrics?.ks === "number") await expect(row.getByRole("cell").nth(3)).toHaveText(f3.format(metrics.ks));
  }

  const note = page.getByRole("note");
  await expect(note).toContainText("doğrulama kümesinde");
  await expect(note).toContainText(data.test_set_opened ? "Test kümesi açılmıştır" : "Test kümesi henüz açılmadı");
  await expect(page.getByText("Eksen sıfırdan başlamaz")).toBeVisible();
  await expect(page.getByText(data.source)).toBeVisible();
});

test("ölçüt dosyası yoksa (503) açıklama ve yeniden deneme gösterilir", async ({ page }) => {
  let fail = true;
  await page.route("**/api/models/metrics", (route) =>
    fail
      ? route.fulfill({ status: 503, contentType: "application/json", body: JSON.stringify({ detail: "Ölçüt dosyası bulunamadı" }) })
      : route.continue(),
  );
  await page.goto("/modeller");
  const alert = page.getByRole("alert").filter({ hasText: "Model ölçütleri şu an sunulamıyor" });
  await expect(alert).toContainText("Ölçüt dosyası bulunamadı");

  fail = false;
  await alert.getByRole("button", { name: "Yeniden dene" }).click();
  await expect(alert).toHaveCount(0);
});
