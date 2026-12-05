import { expect, test } from "@playwright/test";
import { fillSample, submitSample } from "./helpers";

test.describe("tutar alanlarında binlik ayırıcı", () => {
  test("tutar odaktan çıkınca binlik ayırıcıyla yazılır ve sayı olarak gönderilir", async ({ page }) => {
    await fillSample(page);
    const amount = page.getByLabel("Kredi tutarı ($)");
    await amount.fill("25000");
    await amount.blur();
    await expect(amount).toHaveValue("25.000");

    const income = page.getByLabel("Yıllık gelir ($)");
    await income.fill("1250000,5");
    await income.blur();
    await expect(income).toHaveValue("1.250.000,5");

    const requestPromise = page.waitForRequest((r) => r.url().endsWith("/api/predict"));
    await page.getByRole("button", { name: "Başvuruyu değerlendir" }).click();
    const body = (await requestPromise).postDataJSON();
    expect(body.loan_amnt).toBe(25000);
    expect(body.annual_inc).toBe(1250000.5);
  });

  test("sayı olmayan tutar değiştirilmez ve hata olarak bildirilir", async ({ page }) => {
    await fillSample(page);
    const amount = page.getByLabel("Kredi tutarı ($)");
    await amount.fill("on bin");
    await amount.blur();
    await expect(amount).toHaveValue("on bin");
    await page.getByRole("button", { name: "Başvuruyu değerlendir" }).click();
    await expect(page.locator("#loan_amnt-hata")).toHaveText("Geçerli bir sayı girin.");
  });

  test("oran alanında nokta ondalık ayırıcıdır", async ({ page }) => {
    await fillSample(page);
    await page.getByLabel("Borç/gelir oranı (%)").fill("12.5");
    const requestPromise = page.waitForRequest((r) => r.url().endsWith("/api/predict"));
    await page.getByRole("button", { name: "Başvuruyu değerlendir" }).click();
    expect((await requestPromise).postDataJSON().dti).toBe(12.5);
  });
});

test.describe("form değerlerinin korunması", () => {
  test("sayfa yenilenince girilen değerler durur; Temizle siler", async ({ page }) => {
    await fillSample(page);
    await page.getByLabel("FICO puanı").fill("710");
    await page.getByLabel("Kredi amacı").selectOption("car");
    await page.reload();
    await expect(page.getByLabel("FICO puanı")).toHaveValue("710");
    await expect(page.getByLabel("Kredi amacı")).toHaveValue("car");
    await expect(page.getByLabel("Kredi tutarı ($)")).toHaveValue("10.000");

    await page.getByRole("button", { name: "Temizle" }).click();
    await expect(page.getByLabel("FICO puanı")).toHaveValue("");
    await page.reload();
    await expect(page.getByLabel("Kredi tutarı ($)")).toHaveValue("");
  });

  test("sonuçtan 'Bilgileri düzenle' değerleri korur, 'Yeni başvuru' boş form açar", async ({ page }) => {
    await submitSample(page);
    await page.getByRole("link", { name: "Bilgileri düzenle" }).click();
    await expect(page).toHaveURL(/\/basvuru$/);
    await expect(page.getByLabel("Yıllık gelir ($)")).toHaveValue("60.000");
    await expect(page.getByLabel("En eski kredi hesabının açılış tarihi")).toHaveValue("2005-03-01");

    await page.goBack();
    await page.getByRole("main").getByRole("link", { name: "Yeni başvuru" }).click();
    await expect(page).toHaveURL(/\/basvuru$/);
    await expect(page.getByLabel("Yıllık gelir ($)")).toHaveValue("");
  });
});

test.describe("yazdırma görünümü", () => {
  test("yazdırmada gezinme, düğmeler ve terimler gizlenir; sonuç ve uyarı kalır", async ({ page }) => {
    const result = await submitSample(page);
    await expect(page.getByRole("button", { name: "Yazdır / PDF olarak kaydet" })).toBeVisible();

    await page.emulateMedia({ media: "print" });
    await expect(page.getByRole("navigation", { name: "Ana gezinme" })).toBeHidden();
    await expect(page.getByRole("button", { name: "Yazdır / PDF olarak kaydet" })).toBeHidden();
    await expect(page.getByRole("link", { name: "Bilgileri düzenle" })).toBeHidden();
    await expect(page.getByText("Terimlerin açıklaması", { exact: true })).toBeHidden();

    await expect(page.getByText(new RegExp(`${result.risk_group} risk$`))).toBeVisible();
    await expect(page.getByText(`Tahmin no ${result.prediction_id}`)).toBeVisible();
    await expect(page.getByRole("region", { name: "Girilen bilgiler" })).toBeVisible();
    await expect(page.getByText("onay ya da red kararı değildir").first()).toBeVisible();
    if (result.is_mock_model || result.thresholds_provisional) {
      await expect(page.getByText("Bu sonuç gerçek değildir")).toBeVisible();
    }
  });

  test("yazdır düğmesi tarayıcının yazdırma penceresini çağırır", async ({ page }) => {
    await submitSample(page);
    await page.evaluate(() => {
      (window as unknown as { printed: number }).printed = 0;
      window.print = () => {
        (window as unknown as { printed: number }).printed += 1;
      };
    });
    await page.getByRole("button", { name: "Yazdır / PDF olarak kaydet" }).click();
    expect(await page.evaluate(() => (window as unknown as { printed: number }).printed)).toBe(1);
  });

  test("beşten fazla etken varsa kalanlar yazdırmada açık basılır", async ({ page }) => {
    await page.route("**/api/predict", async (route) => {
      const response = await route.fetch();
      const body = await response.json();
      if (!body.explanation) return route.fulfill({ response, json: body });
      const base = body.explanation.factors[0];
      const factors = Array.from({ length: 8 }, (_, i) => ({ ...base, feature: `etken_${i}`, label: `Deneme etkeni ${i + 1}` }));
      await route.fulfill({ response, json: { ...body, explanation: { ...body.explanation, factors } } });
    });
    const result = await submitSample(page);
    test.skip(!result.explanation, "arka uç gerekçe üretmedi");

    await expect(page.getByText("Diğer 3 etkeni göster")).toBeVisible();
    await expect(page.getByText("Deneme etkeni 8").first()).toBeHidden();
    await page.emulateMedia({ media: "print" });
    await expect(page.getByText("Diğer 3 etkeni göster")).toBeHidden();
    await expect(page.getByText("Deneme etkeni 8").last()).toBeVisible();
  });
});

test.describe("terim açıklamaları ve bulunamayan sayfa", () => {
  test("terim açıklamaları kapalı gelir ve açılınca tanımları gösterir", async ({ page }) => {
    await page.goto("/modeller");
    const definition = page.getByText("Beklenen kalibrasyon hatası", { exact: false });
    await expect(definition).toBeHidden();
    await page.getByText("Ölçütlerin açıklaması").click();
    await expect(definition).toBeVisible();

    await page.goto("/basvuru");
    await page.getByText("Formdaki terimlerin açıklaması").click();
    await expect(page.getByRole("term").filter({ hasText: "Borç/gelir oranı" })).toBeVisible();
  });

  test("olmayan adres 404 döner ve ana sayfaya yönlendirir", async ({ page }) => {
    const response = await page.goto("/boyle-bir-sayfa-yok");
    expect(response?.status()).toBe(404);
    await expect(page.getByRole("heading", { name: "Sayfa bulunamadı" })).toBeVisible();
    await page.getByRole("link", { name: "Ana sayfaya dön" }).click();
    await expect(page).toHaveURL(/\/$/);
  });
});
