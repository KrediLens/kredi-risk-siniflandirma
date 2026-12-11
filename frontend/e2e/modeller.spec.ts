import { expect, test } from "./fixtures";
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
  // Test sonuçları sunuluyorsa not okuru o bölüme yönlendirir; sunulmuyorsa doğrulama dosyasının bayrağı yazılır.
  const testResponse = await request.get("/api/models/test-results");
  if (testResponse.ok()) {
    const test = await testResponse.json();
    await expect(note).toContainText("test kümesi bölümündedir");
    const section = page.getByTestId("test-sonuclari");
    await expect(section).toContainText("Test kümesi sonuçları (2015)");
    if (test.hypotheses?.H3) {
      const f4 = new Intl.NumberFormat("tr-TR", { minimumFractionDigits: 4, maximumFractionDigits: 4 });
      await expect(section.getByRole("row").filter({ hasText: "H3" })).toContainText(f4.format(test.hypotheses.H3.roc_auc));
      await expect(section).toContainText(test.hypotheses.H3.met ? "Karşılandı" : "Karşılanmadı");
    }
  } else {
    await expect(note).toContainText(data.test_set_opened ? "Test kümesi açılmıştır" : "Test kümesi henüz açılmadı");
    await expect(page.getByTestId("test-sonuclari")).toHaveCount(0);
  }
  await expect(page.getByText("Eksen sıfırdan başlamaz")).toBeVisible();
  await expect(page.getByText(data.source)).toBeVisible();

  // Ana model yalnızca dosya bildiriyorsa (T5.1 sonrası dosyalar) gösterilir; adı ve farkı dosyadan gelir.
  const mainNote = page.getByTestId("ana-model");
  if (data.main_model) {
    const main = data.models.find((m) => m.name === data.main_model?.name);
    await expect(mainNote).toContainText("Ana model:");
    await expect(rows.filter({ hasText: data.main_model.name }).getByText("Ana model", { exact: true })).toBeVisible();
    await expect(mainNote).toContainText(data.main_model.changed ? "önceki ana model" : "ana model değişmedi");
    const diff = main?.diff_vs_main?.roc_auc;
    if (data.main_model.changed && diff) {
      const signed = new Intl.NumberFormat("tr-TR", { minimumFractionDigits: 3, maximumFractionDigits: 3, signDisplay: "exceptZero" });
      await expect(mainNote).toContainText(`ROC-AUC farkı ${signed.format(diff.diff)}`);
    }
  } else {
    await expect(mainNote).toHaveCount(0);
  }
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
