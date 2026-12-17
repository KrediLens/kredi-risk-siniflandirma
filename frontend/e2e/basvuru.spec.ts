import { expect, test } from "./fixtures";
import { fillSample, formatPercent, patchStoredResult, submitSample } from "./helpers";
import { BUREAU_FIELDS } from "../lib/types";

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

test.describe("kredi raporu alanları", () => {
  test("bölüm kapalı açılır; alanlar boşken başvuru gönderilir ve hepsi boş gider", async ({ page }) => {
    await page.goto("/basvuru");
    const limit = page.getByLabel("Toplam kredi kartı limiti ($)");
    await expect(limit).toBeHidden();
    await page.getByText("Kredi raporu bilgileri").click();
    await expect(limit).toBeVisible();

    await fillSample(page);
    for (const field of BUREAU_FIELDS) await page.locator(`#${field}`).fill("");
    const requestPromise = page.waitForRequest((r) => r.url().endsWith("/api/predict"));
    await page.getByRole("button", { name: "Başvuruyu değerlendir" }).click();
    const body = (await requestPromise).postDataJSON();
    for (const field of BUREAU_FIELDS) expect(body[field], field).toBeNull();

    await expect(page.getByRole("heading", { name: "Başvuru sonucu" })).toBeVisible();
    await expect(page.getByRole("region", { name: "Girilen bilgiler" })).toContainText("Kredi raporu bilgisi girilmedi.");
  });

  test("doldurulan alanlar sayı olarak gider; sonuçta ve düzenlemede geri gelir", async ({ page }) => {
    await fillSample(page);
    await expect(page.getByLabel("Toplam kredi kartı limiti ($)")).toHaveValue("12.000");
    const requestPromise = page.waitForRequest((r) => r.url().endsWith("/api/predict"));
    await page.getByRole("button", { name: "Başvuruyu değerlendir" }).click();
    const body = (await requestPromise).postDataJSON();
    expect(body.total_bc_limit).toBe(12000);
    expect(body.bc_util).toBe(62.5);
    expect(body.acc_open_past_24mths).toBe(4);
    expect(body.mo_sin_old_il_acct).toBe(126);
    expect(body.mths_since_last_delinq).toBeNull(); // boş = kayıtlı gecikme yok

    await expect(page.getByRole("heading", { name: "Başvuru sonucu" })).toBeVisible();
    const rows = page.getByTestId("kredi-raporu-girdileri");
    await expect(rows.locator("div").filter({ hasText: "Toplam kredi kartı limiti" })).toContainText("12.000 $");
    await expect(rows.locator("div").filter({ hasText: "Kredi kartı kullanım oranı" })).toContainText("%62,5");
    await expect(rows.locator("div").filter({ hasText: "En eski taksitli hesabın yaşı" })).toContainText("126 ay");
    await expect(rows.locator("div").filter({ hasText: "Son gecikmeden bu yana geçen ay" })).toContainText("kayıtlı gecikme yok");

    await page.getByRole("link", { name: "Bilgileri düzenle" }).click();
    await expect(page).toHaveURL(/\/basvuru$/);
    // Değer taşıyan bölüm açık gelir.
    await expect(page.getByLabel("Toplam kredi kartı limiti ($)")).toHaveValue("12.000");
    await expect(page.getByLabel("Kredi kartı kullanım oranı (%)")).toHaveValue("62,5");
    await expect(page.getByLabel("Son gecikmeden bu yana geçen ay")).toHaveValue("");
  });

  test("geçersiz değer gönderilmez; bölüm kapalıysa açılır ve hata alanın altında yazar", async ({ page }) => {
    let called = false;
    await page.route("**/api/predict", (route) => {
      called = true;
      return route.continue();
    });
    await fillSample(page);
    const share = page.getByLabel("Kullanımı %75'i aşan kart payı (%)");
    await share.fill("150");
    await page.getByLabel("Taksitli hesap sayısı").fill("2,5");
    await page.getByText("Kredi raporu bilgileri").first().click(); // bölümü kapat
    await expect(share).toBeHidden();
    await page.getByRole("button", { name: "Başvuruyu değerlendir" }).click();

    const summary = page.getByRole("alert").filter({ hasText: "Form gönderilemedi" });
    await expect(summary).toContainText("2 alan düzeltilmeli");
    await expect(share).toBeVisible();
    await expect(page.locator("#percent_bc_gt_75-hata")).toHaveText("En çok 100 olabilir.");
    await expect(page.locator("#num_il_tl-hata")).toHaveText("Tam sayı girin.");
    expect(called, "geçersiz form arka uca gönderilmemeli").toBe(false);

    await share.fill("50");
    await expect(page.locator("#percent_bc_gt_75-hata")).toHaveCount(0);
  });
});

test.describe("sonuç sayfası", () => {
  test("geçerli başvuru risk grubunu, olasılığı, gerekçeyi ve girilen bilgileri gösterir", async ({ page }) => {
    const result = await submitSample(page);

    // Rozet simgeyle başlar ("! Orta risk"); grup adı yazıyla da verilir.
    await expect(page.getByText(new RegExp(`${result.risk_group} risk$`))).toBeVisible();
    await expect(page.getByText(formatPercent(result.probability_default), { exact: true })).toBeVisible();
    await expect(page.getByText(`Başvuru no ${result.application_id}`)).toBeVisible();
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
    await expect(page.getByText(`Başvuru no ${result.application_id}`)).toBeVisible();

    await page.goto("/sonuc/987654321");
    await expect(page.getByRole("heading", { name: "Sonuç bulunamadı" })).toBeVisible();
    await page.getByRole("link", { name: "Yeni başvuru" }).last().click();
    await expect(page).toHaveURL(/\/basvuru$/);
  });

  test("gerekçe üretilemediğinde sonuç yine gösterilir", async ({ page }) => {
    await patchStoredResult(page, (d) => ({ ...d, prediction: d.prediction && { ...d.prediction, explanation: null } }));
    await submitSample(page);
    await expect(page.getByRole("region", { name: "Risk değerlendirmesi" }).getByText("Geri ödenmeme olasılığı")).toBeVisible();
    await expect(page.getByRole("region", { name: "Sonucun gerekçesi" })).toContainText("gerekçe üretilemedi");
  });
});

test.describe("Örnek başvuru düğmeleri", () => {
  test("üç düğme formu üç farklı örnekle doldurur", async ({ page }) => {
    await page.goto("/basvuru");
    const group = page.getByRole("group", { name: "Örnek değerlerle doldur" });
    const fico = page.getByLabel("FICO puanı");
    const amount = page.getByLabel("Kredi tutarı ($)");

    await group.getByRole("button", { name: "Düşük risk örneği" }).click();
    await expect(fico).toHaveValue("692");
    await expect(amount).toHaveValue("10.000");

    await group.getByRole("button", { name: "Orta risk örneği" }).click();
    await expect(fico).toHaveValue("682");
    await expect(amount).toHaveValue("15.000");

    await group.getByRole("button", { name: "Yüksek risk örneği" }).click();
    await expect(fico).toHaveValue("672");
    await expect(amount).toHaveValue("18.000");
    // Örnekler hata üretmez: doğrulama özetinin çıkmadığı, gönder düğmesinin açık kaldığı görülür.
    await expect(page.getByRole("button", { name: "Başvuruyu değerlendir" })).toBeEnabled();
  });
});
