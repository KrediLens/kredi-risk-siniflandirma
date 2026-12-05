import { expect, test } from "@playwright/test";
import { fillSample, formatPercent, submitSample } from "./helpers";

test.describe("yeni başvuru formu", () => {
  test("boş form gönderilmez; hata özeti odağı alır ve alanlara bağlanır", async ({ page }) => {
    let called = false;
    await page.route("**/api/predict", (route) => {
      called = true;
      return route.continue();
    });
    await page.goto("/basvuru");
    await page.getByRole("button", { name: "Başvuruyu değerlendir" }).click();

    const summary = page.getByRole("alert").filter({ hasText: "Form gönderilemedi" });
    await expect(summary).toContainText("10 alan düzeltilmeli");
    await expect(summary).toBeFocused();
    await expect(page.getByLabel("Kredi tutarı ($)")).toHaveAttribute("aria-invalid", "true");
    // İsteğe bağlı alanlar hata vermez.
    await expect(page.getByLabel(/Kart limiti kullanım oranı/)).not.toHaveAttribute("aria-invalid", "true");

    await summary.getByRole("link", { name: "FICO puanı" }).click();
    await expect(page).toHaveURL(/#fico$/);
    expect(called, "geçersiz form arka uca gönderilmemeli").toBe(false);
  });

  test("sınır dışı değer alanın altında açıklanır ve düzeltilince kaybolur", async ({ page }) => {
    await fillSample(page);
    const fico = page.getByLabel("FICO puanı");
    await fico.fill("900");
    await page.getByRole("button", { name: "Başvuruyu değerlendir" }).click();
    await expect(page.locator("#fico-hata")).toHaveText("En çok 850 olabilir.");
    await expect(fico).toHaveAttribute("aria-describedby", /fico-hata/);

    await fico.fill("700");
    await expect(page.locator("#fico-hata")).toHaveCount(0);
  });

  test("ondalık için virgül kabul edilir ve arka uca sayı olarak gider", async ({ page }) => {
    await fillSample(page);
    await page.getByLabel("Borç/gelir oranı (%)").fill("22,75");
    const requestPromise = page.waitForRequest((r) => r.url().endsWith("/api/predict"));
    await page.getByRole("button", { name: "Başvuruyu değerlendir" }).click();
    const body = (await requestPromise).postDataJSON();
    expect(body.dti).toBe(22.75);
    // Binlik ayırıcıyla yazılan tutarlar sayı olarak gider.
    expect(body.loan_amnt).toBe(10000);
    expect(body.annual_inc).toBe(60000);
    expect(body.fico_range_low).toBe(692);
    expect(body.fico_range_high).toBe(692);
    expect(body.revol_util).toBe(55);
    // Sızıntı sütunları hiçbir koşulda gönderilmez.
    for (const leaky of ["grade", "sub_grade", "int_rate", "installment"]) expect(body).not.toHaveProperty(leaky);
  });

  test("arka ucun 422 yanıtındaki alan hatası ilgili alanın altında gösterilir", async ({ page }) => {
    await page.route("**/api/predict", (route) =>
      route.fulfill({
        status: 422,
        contentType: "application/json",
        body: JSON.stringify({ detail: [{ loc: ["body", "dti"], msg: "Sunucu bu değeri kabul etmedi", type: "value_error" }] }),
      }),
    );
    await fillSample(page);
    await page.getByRole("button", { name: "Başvuruyu değerlendir" }).click();
    await expect(page.locator("#dti-hata")).toHaveText("Sunucu bu değeri kabul etmedi");
    await expect(page).toHaveURL(/\/basvuru$/);
  });

  test("arka uca ulaşılamazsa hata gösterilir ve girilen değerler korunur", async ({ page }) => {
    await page.route("**/api/predict", (route) =>
      route.fulfill({
        status: 502,
        headers: { "x-request-id": "e2e-istek-42" },
        contentType: "application/json",
        body: JSON.stringify({ detail: "Arka uç servisine ulaşılamadı." }),
      }),
    );
    await fillSample(page);
    await page.getByRole("button", { name: "Başvuruyu değerlendir" }).click();

    const alert = page.getByRole("alert").filter({ hasText: "Başvuru değerlendirilemedi" });
    await expect(alert).toContainText("Arka uç servisine ulaşılamadı.");
    await expect(alert).toContainText("e2e-istek-42");
    await expect(page.getByLabel("Yıllık gelir ($)")).toHaveValue("60.000");
    await expect(page.getByRole("button", { name: "Başvuruyu değerlendir" })).toBeEnabled();
  });
});

test.describe("sonuç sayfası", () => {
  test("geçerli başvuru risk grubunu, olasılığı, gerekçeyi ve girilen bilgileri gösterir", async ({ page }) => {
    const result = await submitSample(page);

    // Rozet simgeyle başlar ("! Orta risk"); grup adı yazıyla da verilir.
    await expect(page.getByText(new RegExp(`${result.risk_group} risk$`))).toBeVisible();
    await expect(page.getByText(formatPercent(result.probability_default), { exact: true })).toBeVisible();
    await expect(page.getByText(`Tahmin no ${result.prediction_id}`)).toBeVisible();
    await expect(page.getByText("onay ya da red kararı değildir").first()).toBeVisible();

    // Uyarı, yanıt sahte model ya da geçici eşik bildiriyorsa görünür; bildirmiyorsa görünmez.
    const warning = page.getByRole("alert").filter({ hasText: "Bu sonuç gerçek değildir" });
    await expect(warning).toHaveCount(result.is_mock_model || result.thresholds_provisional ? 1 : 0);

    const reasons = page.getByRole("region", { name: "Sonucun gerekçesi" });
    if (result.explanation) {
      await expect(reasons.getByRole("listitem")).not.toHaveCount(0);
      await expect(reasons.getByText(/Riski (artırıyor|azaltıyor)/).first()).toBeVisible();
    } else {
      await expect(reasons.getByText("gerekçe üretilemedi")).toBeVisible();
    }

    const inputs = page.getByRole("region", { name: "Girilen bilgiler" });
    await expect(inputs.getByText("10.000 $")).toBeVisible();
    await expect(inputs.getByText("Borç birleştirme")).toBeVisible();
    await expect(inputs.getByText("1 Mart 2005")).toBeVisible();
  });

  test("sonuç sayfa yenilenince durur; bilinmeyen numara açıklamayla karşılanır", async ({ page }) => {
    const result = await submitSample(page);
    await page.reload();
    await expect(page.getByText(`Tahmin no ${result.prediction_id}`)).toBeVisible();

    await page.goto("/sonuc/987654321");
    await expect(page.getByRole("heading", { name: "Sonuç bulunamadı" })).toBeVisible();
    await page.getByRole("link", { name: "Yeni başvuru" }).last().click();
    await expect(page).toHaveURL(/\/basvuru$/);
  });

  test("gerekçe üretilemediğinde sonuç yine gösterilir", async ({ page }) => {
    await page.route("**/api/predict", async (route) => {
      const response = await route.fetch();
      const body = await response.json();
      await route.fulfill({ response, json: { ...body, explanation: null } });
    });
    await submitSample(page);
    await expect(page.getByRole("region", { name: "Risk değerlendirmesi" }).getByText("Geri ödenmeme olasılığı")).toBeVisible();
    await expect(page.getByRole("region", { name: "Sonucun gerekçesi" })).toContainText("gerekçe üretilemedi");
  });
});
