import { expect, test } from "./fixtures";
import { formatPercent, patchStoredResult, submitSample } from "./helpers";
import type { ApplicationList, ApplicationListItem } from "../lib/types";

const item = (id: number, overrides: Partial<ApplicationListItem> = {}): ApplicationListItem => ({
  id,
  created_at: "2026-11-20T09:30:00Z",
  loan_amnt: 10000 + id,
  purpose: "car",
  annual_inc: 60000,
  fico_range_low: 700,
  fico_range_high: 704,
  prediction: {
    prediction_id: id,
    probability_default: 0.05,
    risk_group: "Düşük",
    model_version: "deneme-modeli",
    is_mock_model: false,
    created_at: "2026-11-20T09:30:00Z",
  },
  ...overrides,
});

test.describe("başvuru geçmişi", () => {
  test("yeni başvuru geçmişte görünür ve satırdan sonucu açılır", async ({ page }) => {
    const result = await submitSample(page);
    await page.getByRole("link", { name: "Başvuru geçmişi" }).last().click();
    await expect(page).toHaveURL(/\/gecmis$/);

    const row = page.getByRole("row").filter({ has: page.getByRole("rowheader", { name: String(result.application_id), exact: true }) });
    await expect(row).toContainText("10.000 $");
    await expect(row).toContainText("Borç birleştirme");
    await expect(row).toContainText(formatPercent(result.probability_default));
    await expect(row).toContainText(`${result.risk_group} risk`);
    await expect(row.getByText("Sahte model")).toHaveCount(result.is_mock_model ? 1 : 0);

    await row.getByRole("link", { name: `Sonucu aç (başvuru ${result.application_id})` }).click();
    await expect(page).toHaveURL(new RegExp(`/sonuc/${result.application_id}$`));
    await expect(page.getByText(`Başvuru no ${result.application_id}`)).toBeVisible();
  });

  test("sonuç bağlantısı başka bir sekmede de açılır", async ({ page, context }) => {
    const result = await submitSample(page);
    const other = await context.newPage();
    // Yeni sekmenin oturum deposu boştur; sonuç veritabanından gelir.
    await other.goto(`/sonuc/${result.application_id}`);
    await expect(other.getByText(`Başvuru no ${result.application_id}`)).toBeVisible();
    await expect(other.getByText(formatPercent(result.probability_default), { exact: true })).toBeVisible();
    await expect(other.getByRole("region", { name: "Girilen bilgiler" }).getByText("1 Mart 2005")).toBeVisible();
  });

  test("geçmişten açılan başvuru 'Bilgileri düzenle' ile forma kendi değerleriyle gelir", async ({ page }) => {
    await page.goto("/basvuru");
    await page.getByRole("button", { name: "Örnek değerlerle doldur" }).click();
    await page.getByLabel("Kredi tutarı ($)").fill("18.500");
    await page.getByLabel("Borç/gelir oranı (%)").fill("21,25");
    const responsePromise = page.waitForResponse((r) => r.url().endsWith("/api/predict"));
    await page.getByRole("button", { name: "Başvuruyu değerlendir" }).click();
    const id = (await (await responsePromise).json()).application_id;
    await page.waitForURL(`**/sonuc/${id}`);

    // Formu başka değerlerle bırak; düzenle bağlantısı kayıtlı başvurunun değerlerini getirmeli.
    await page.goto("/basvuru");
    await page.getByLabel("Kredi tutarı ($)").fill("999");
    await page.goto(`/sonuc/${id}`);
    await page.getByRole("link", { name: "Bilgileri düzenle" }).click();
    await expect(page).toHaveURL(/\/basvuru$/);
    await expect(page.getByLabel("Kredi tutarı ($)")).toHaveValue("18.500");
    await expect(page.getByLabel("Borç/gelir oranı (%)")).toHaveValue("21,25");
    await expect(page.getByLabel("FICO puanı")).toHaveValue("692");
    await expect(page.getByLabel("Kredi amacı")).toHaveValue("debt_consolidation");
  });

  test("sayfalama: sonraki ve önceki sayfa doğru aralığı ister", async ({ page }) => {
    const total = 45;
    const offsets: number[] = [];
    await page.route("**/api/applications?*", (route) => {
      const url = new URL(route.request().url());
      const limit = Number(url.searchParams.get("limit"));
      const offset = Number(url.searchParams.get("offset"));
      offsets.push(offset);
      const count = Math.max(0, Math.min(limit, total - offset));
      const body: ApplicationList = { total, limit, offset, items: Array.from({ length: count }, (_, i) => item(total - offset - i)) };
      return route.fulfill({ json: body });
    });
    await page.goto("/gecmis");
    const paging = page.getByRole("navigation", { name: "Sayfalama" });
    await expect(paging).toContainText("1–20 arası gösteriliyor; toplam 45 başvuru.");
    await expect(paging.getByRole("button", { name: "Önceki" })).toBeDisabled();

    await paging.getByRole("button", { name: "Sonraki" }).click();
    await expect(paging).toContainText("21–40 arası");
    await paging.getByRole("button", { name: "Sonraki" }).click();
    await expect(paging).toContainText("41–45 arası");
    await expect(paging.getByRole("button", { name: "Sonraki" })).toBeDisabled();
    await expect(page.getByRole("row")).toHaveCount(6); // başlık + 5 kayıt

    await paging.getByRole("button", { name: "Önceki" }).click();
    await expect(paging).toContainText("21–40 arası");
    expect(offsets).toEqual([0, 20, 40, 20]);
  });

  test("tahmini olmayan ve etiketi bilinmeyen kayıtlar tabloyu bozmaz", async ({ page }) => {
    const body: ApplicationList = {
      total: 2,
      limit: 20,
      offset: 0,
      items: [item(2, { prediction: null }), item(1, { purpose: "yeni_bir_amac", fico_range_high: 700 })],
    };
    await page.route("**/api/applications?*", (route) => route.fulfill({ json: body }));
    await page.goto("/gecmis");
    const rows = page.getByRole("row");
    await expect(rows.nth(1)).toContainText("Tahmin yok");
    await expect(rows.nth(1)).toContainText("700–704");
    await expect(rows.nth(2)).toContainText("yeni_bir_amac");
    await expect(rows.nth(2)).toContainText("20 Kasım 2026");
    // Yalnızca sayfa içeriğinde aranır: sahte modelle çalışırken yan menüdeki durum kutusu da "Sahte model yüklü" yazar.
    await expect(page.getByRole("main").getByText("Sahte model")).toHaveCount(0);
  });

  test("kayıt yokken boş durum, hata olursa yeniden deneme gösterilir", async ({ page }) => {
    let fail = true;
    await page.route("**/api/applications?*", (route) =>
      fail
        ? route.fulfill({
            status: 500,
            headers: { "x-request-id": "e2e-gecmis-1" },
            contentType: "application/json",
            body: JSON.stringify({ detail: "Sunucu hatası" }),
          })
        : route.fulfill({ json: { total: 0, limit: 20, offset: 0, items: [] } satisfies ApplicationList }),
    );
    await page.goto("/gecmis");
    const alert = page.getByRole("alert").filter({ hasText: "Başvuru geçmişi alınamadı" });
    await expect(alert).toContainText("e2e-gecmis-1");

    fail = false;
    await alert.getByRole("button", { name: "Yeniden dene" }).click();
    await expect(page.getByText("Henüz kayıtlı başvuru yok")).toBeVisible();
    await page.getByRole("main").getByRole("link", { name: "Yeni başvuru" }).click();
    await expect(page).toHaveURL(/\/basvuru$/);
  });
});

test.describe("sonuç sayfası: kayıttan okuma", () => {
  test("eşiklerin geçici olup olmadığı bilinmiyorsa bu ayrıca belirtilir", async ({ page }) => {
    await patchStoredResult(page, (d) => ({
      ...d,
      prediction: d.prediction && { ...d.prediction, is_mock_model: false, thresholds_provisional: null },
    }));
    await submitSample(page);
    await expect(page.getByRole("note").filter({ hasText: "kaydedilmemiş" })).toBeVisible();
    await expect(page.getByText("Bu sonuç gerçek değildir")).toHaveCount(0);
  });

  test("gerçek model ve kalibre eşikle üretilmiş kayıtta uyarı çıkmaz", async ({ page }) => {
    await patchStoredResult(page, (d) => ({
      ...d,
      prediction: d.prediction && { ...d.prediction, is_mock_model: false, thresholds_provisional: false },
    }));
    await submitSample(page);
    await expect(page.getByText("Bu sonuç gerçek değildir")).toHaveCount(0);
    await expect(page.getByText("kaydedilmemiş")).toHaveCount(0);
  });

  test("tahmini olmayan başvuru ve sunucu hatası açıklamayla karşılanır", async ({ page }) => {
    const result = await submitSample(page);
    await patchStoredResult(page, (d) => ({ ...d, prediction: null }));
    await page.reload();
    await expect(page.getByText("Bu başvurunun kayıtlı bir tahmini yok")).toBeVisible();

    await page.unrouteAll();
    let fail = true;
    await page.route(/\/api\/applications\/\d+$/, (route) =>
      fail
        ? route.fulfill({ status: 500, contentType: "application/json", body: JSON.stringify({ detail: "Sunucu hatası" }) })
        : route.continue(),
    );
    await page.reload();
    const alert = page.getByRole("alert").filter({ hasText: "Sonuç alınamadı" });
    await expect(alert).toBeVisible();
    fail = false;
    await alert.getByRole("button", { name: "Yeniden dene" }).click();
    await expect(page.getByText(`Başvuru no ${result.application_id}`)).toBeVisible();
  });

  test("sayı olmayan numara arka uca sorulmadan 'bulunamadı' gösterir", async ({ page }) => {
    let asked = false;
    await page.route("**/api/applications/**", (route) => {
      asked = true;
      return route.continue();
    });
    await page.goto("/sonuc/abc");
    await expect(page.getByRole("heading", { name: "Sonuç bulunamadı" })).toBeVisible();
    expect(asked).toBe(false);
  });
});
