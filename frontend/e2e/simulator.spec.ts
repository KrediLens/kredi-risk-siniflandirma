import { expect, test, type Page, type Request } from "@playwright/test";
import { formatPercent } from "./helpers";
import type { PredictionResponse } from "../lib/types";

const isPredict = (r: Request) => new URL(r.url()).pathname === "/api/predict";

/** Sayfanın attığı /predict isteklerini toplar. */
function collectPredicts(page: Page): Request[] {
  const requests: Request[] = [];
  page.on("request", (r) => isPredict(r) && requests.push(r));
  return requests;
}

/** Simülatörü açar ve başlangıç sonucunun geldiğini bekler. */
async function openSimulator(page: Page, query = "") {
  const baselinePromise = page.waitForResponse((r) => isPredict(r.request()));
  await page.goto(`/simulator${query}`);
  const baseline = (await (await baselinePromise).json()) as PredictionResponse;
  await expect(page.getByTestId("karsilastirma")).toContainText("henüz değişiklik yok");
  return baseline;
}

/** Sayı kutusuna değer yazar ve o değerle atılan isteğin yanıtını döndürür. */
async function setBox(page: Page, label: string, value: string) {
  const responsePromise = page.waitForResponse((r) => isPredict(r.request()));
  const box = page.getByLabel(`${label}, sayı olarak`);
  await box.fill(value);
  await box.press("Enter");
  const response = await responsePromise;
  return { request: response.request(), body: (await response.json()) as PredictionResponse };
}

test.describe("senaryo simülatörü", () => {
  test("örnek başvuruyla açılır ve başlangıç sonucunu gösterir", async ({ page }) => {
    const baseline = await openSimulator(page);
    await expect(page.getByRole("note").filter({ hasText: "Örnek başvuru kullanılıyor." })).toBeVisible();
    const result = page.getByRole("region", { name: "Senaryonun sonucu" });
    await expect(result.getByText(formatPercent(baseline.probability_default), { exact: true })).toBeVisible();
    await expect(result.getByText(new RegExp(`${baseline.risk_group} risk$`))).toBeVisible();
    await expect(page.getByLabel("FICO puanı, sayı olarak")).toHaveValue("692");
    await expect(page.getByRole("button", { name: "Başlangıç değerlerine dön" })).toBeDisabled();
    await expect(page.getByRole("alert").filter({ hasText: "Bu sonuç gerçek değildir" })).toHaveCount(
      baseline.is_mock_model || baseline.thresholds_provisional ? 1 : 0,
    );
  });

  test("bir değer değişince sonuç ve karşılaştırma arka ucun yanıtıyla güncellenir", async ({ page }) => {
    const baseline = await openSimulator(page);
    const { request, body } = await setBox(page, "FICO puanı", "760");

    const sent = request.postDataJSON();
    expect(sent.fico_range_low).toBe(760);
    expect(sent.fico_range_high).toBe(760);
    expect(sent.loan_amnt).toBe(10000);

    const result = page.getByRole("region", { name: "Senaryonun sonucu" });
    await expect(result.getByText(formatPercent(body.probability_default), { exact: true })).toBeVisible();
    await expect(result.getByText(new RegExp(`${body.risk_group} risk$`))).toBeVisible();

    // Yön ve grup değişimi yanıtlardan hesaplanır; hangi yöne gideceği modele bağlıdır.
    const points = (body.probability_default - baseline.probability_default) * 100;
    const comparison = page.getByTestId("karsilastirma");
    await expect(comparison).toContainText(`Başlangıç: ${formatPercent(baseline.probability_default)}`);
    await expect(comparison).toContainText(Math.abs(points) < 0.05 ? "değişmedi" : points > 0 ? "puan arttı" : "puan azaldı");
    await expect(comparison).toContainText(
      body.risk_group === baseline.risk_group ? "risk grubu aynı kaldı" : `${baseline.risk_group} → ${body.risk_group}`,
    );
    await expect(result.getByText("FICO puanı: 692 → 760")).toBeVisible();
    await expect(page.getByLabel("FICO puanı", { exact: true })).toHaveValue("760");
  });

  test("bütün istekler kayıtsız kipte gider ve yanıtlar kaydedilmemiş gelir", async ({ page }) => {
    const requests = collectPredicts(page);
    await openSimulator(page);
    const a = await setBox(page, "Borç/gelir oranı (%)", "32,5");
    const b = await setBox(page, "Kredi tutarı ($)", "25.000");
    expect(a.request.postDataJSON().dti).toBe(32.5);
    expect(b.request.postDataJSON().loan_amnt).toBe(25000);

    expect(requests.length).toBeGreaterThanOrEqual(3);
    for (const r of requests) expect(new URL(r.url()).searchParams.get("save")).toBe("false");
    for (const body of [a.body, b.body]) {
      expect(body.saved).toBe(false);
      expect(body.prediction_id).toBeNull();
      expect(body.application_id).toBeNull();
    }
  });

  test("kaydırıcı art arda oynatılınca tek istek atılır", async ({ page }) => {
    await openSimulator(page);
    const requests = collectPredicts(page);
    const slider = page.getByLabel("FICO puanı", { exact: true });
    await slider.focus();
    const responsePromise = page.waitForResponse((r) => isPredict(r.request()));
    for (let i = 0; i < 12; i += 1) await page.keyboard.press("ArrowRight");
    const response = await responsePromise;
    expect(response.request().postDataJSON().fico_range_low).toBe(704);
    await expect(page.getByLabel("FICO puanı, sayı olarak")).toHaveValue("704");
    await expect(page.getByTestId("karsilastirma")).toContainText("Başlangıç:");
    // On iki adım için on iki istek değil; gecikme ve iptal sayesinde en çok iki.
    expect(requests.length).toBeLessThanOrEqual(2);
  });

  test("başlangıç değerlerine dön değişiklikleri geri alır", async ({ page }) => {
    const baseline = await openSimulator(page);
    await setBox(page, "FICO puanı", "640");
    await page.getByLabel("Kredi amacı").selectOption("small_business");
    await expect(page.getByText("Kredi amacı: Borç birleştirme → Küçük işletme")).toBeVisible();

    await page.getByRole("button", { name: "Başlangıç değerlerine dön" }).click();
    await expect(page.getByTestId("karsilastirma")).toContainText("henüz değişiklik yok");
    await expect(page.getByLabel("FICO puanı, sayı olarak")).toHaveValue("692");
    await expect(page.getByLabel("Kredi amacı")).toHaveValue("debt_consolidation");
    await expect(page.getByText("Değiştirilenler")).toHaveCount(0);
    await expect(
      page.getByRole("region", { name: "Senaryonun sonucu" }).getByText(formatPercent(baseline.probability_default), { exact: true }),
    ).toBeVisible();
  });

  test("geçersiz değer senaryoya yansımaz ve istek atılmaz", async ({ page }) => {
    await openSimulator(page);
    const requests = collectPredicts(page);
    const box = page.getByLabel("FICO puanı, sayı olarak");
    for (const bad of ["900", "abc", "700,5", ""]) {
      await box.fill(bad);
      await box.press("Enter");
      await expect(page.locator("#sim-fico-hata")).toContainText("300 ile 850 arasında");
      await expect(box).toHaveValue(bad);
    }
    await expect(page.getByTestId("karsilastirma")).toContainText("henüz değişiklik yok");
    await page.waitForTimeout(600); // gecikme süresinden uzun: istek atılacak olsaydı atılmış olurdu
    expect(requests).toHaveLength(0);

    await box.fill("700");
    await box.press("Enter");
    await expect(page.locator("#sim-fico-hata")).toHaveCount(0);
    await expect(page.getByTestId("karsilastirma")).toContainText("Başlangıç:");
  });

  test("isteğe bağlı oran boş bırakılabilir ve arka uca boş gider", async ({ page }) => {
    await openSimulator(page);
    const { request } = await setBox(page, "Kart limiti kullanım oranı (%)", "");
    expect(request.postDataJSON().revol_util).toBeNull();
    await expect(page.getByText("Kart limiti kullanım oranı: %55 → bilinmiyor")).toBeVisible();
  });

  test("kredi raporu alanı değişince yeni tahmin istenir; boşaltılınca boş gider", async ({ page }) => {
    await openSimulator(page);
    const box = page.getByLabel("Toplam döner kredi bakiyesi ($)");
    await expect(box).toHaveValue("8.200"); // örnek başvuru kredi raporu alanlarını da taşır; bölüm açık gelir

    let responsePromise = page.waitForResponse((r) => isPredict(r.request()));
    await box.fill("9.500");
    await box.press("Enter");
    let sent = (await responsePromise).request().postDataJSON();
    expect(sent.revol_bal).toBe(9500);
    expect(sent.total_bc_limit).toBe(12000); // değişmeyen alanlar da gönderilir
    expect(sent.mths_since_last_delinq).toBeNull();
    const result = page.getByRole("region", { name: "Senaryonun sonucu" });
    await expect(result.getByText("Toplam döner kredi bakiyesi: 8.200 $ → 9.500 $")).toBeVisible();
    await expect(page.getByTestId("karsilastirma")).toContainText("Başlangıç:");

    responsePromise = page.waitForResponse((r) => isPredict(r.request()));
    await box.fill("");
    await box.press("Enter");
    sent = (await responsePromise).request().postDataJSON();
    expect(sent.revol_bal).toBeNull();
    await expect(result.getByText("Toplam döner kredi bakiyesi: 8.200 $ → bilinmiyor")).toBeVisible();

    await page.getByRole("button", { name: "Başlangıç değerlerine dön" }).click();
    await expect(box).toHaveValue("8.200");
    await expect(page.getByTestId("karsilastirma")).toContainText("henüz değişiklik yok");
  });

  test("geçersiz kredi raporu değeri senaryoya yansımaz ve istek atılmaz", async ({ page }) => {
    await openSimulator(page);
    const requests = collectPredicts(page);
    const box = page.getByLabel("Taksitli hesap sayısı");
    for (const bad of ["abc", "2,5", "-1", "1001"]) {
      await box.fill(bad);
      await box.press("Enter");
      await expect(page.locator("#sim-num_il_tl-hata")).toContainText("0 ile 1.000 arasında");
      await expect(box).toHaveValue(bad);
    }
    await page.waitForTimeout(600); // gecikme süresinden uzun
    expect(requests).toHaveLength(0);
    // Başlangıca dönülünce yarım kalan metin de silinir (düğme etkin olsun diye önce geçerli bir değişiklik yapılır).
    await page.getByLabel("FICO puanı, sayı olarak").fill("700");
    await page.getByLabel("FICO puanı, sayı olarak").press("Enter");
    await page.getByRole("button", { name: "Başlangıç değerlerine dön" }).click();
    await expect(box).toHaveValue("8");
    await expect(page.locator("#sim-num_il_tl-hata")).toHaveCount(0);
  });

  test("sonuç sayfasından açılınca o başvurunun değerleriyle başlar", async ({ page }) => {
    await page.goto("/basvuru");
    await page.getByRole("button", { name: "Örnek değerlerle doldur" }).click();
    await page.getByLabel("Kredi tutarı ($)").fill("18.500");
    await page.getByLabel("FICO puanı").fill("655");
    const savedPromise = page.waitForResponse((r) => isPredict(r.request()));
    await page.getByRole("button", { name: "Başvuruyu değerlendir" }).click();
    const saved = (await (await savedPromise).json()) as PredictionResponse;
    await page.waitForURL(`**/sonuc/${saved.application_id}`);

    const baselinePromise = page.waitForResponse((r) => isPredict(r.request()) && r.url().includes("save=false"));
    await page.getByRole("link", { name: "Simülatörde aç" }).click();
    await expect(page).toHaveURL(new RegExp(`/simulator\\?basvuru=${saved.application_id}$`));
    const baseline = (await (await baselinePromise).json()) as PredictionResponse;

    await expect(page.getByRole("link", { name: `${saved.application_id} numaralı başvuru` })).toBeVisible();
    await expect(page.getByLabel("Kredi tutarı ($), sayı olarak")).toHaveValue("18500");
    await expect(page.getByLabel("FICO puanı, sayı olarak")).toHaveValue("655");
    // Kimlikle seçilir: Next.js önceki sayfayı (formu) bellekte tuttuğu için aynı etiket iki kez bulunabilir.
    await expect(page.locator("#sim-total_bc_limit")).toHaveValue("12.000");
    // Kayıtlı başvuru aynı tarihle yeniden hesaplanır: simülatörün başlangıcı kayıtlı sonuçla aynıdır.
    expect(baseline.probability_default).toBeCloseTo(saved.probability_default, 10);
    expect(baseline.risk_group).toBe(saved.risk_group);
  });

  test("bulunamayan ya da geçersiz numarada örnek başvuruya düşer", async ({ page }) => {
    await openSimulator(page, "?basvuru=987654321");
    await expect(page.getByRole("note").filter({ hasText: "987654321 numaralı başvuru bulunamadı" })).toBeVisible();
    await openSimulator(page, "?basvuru=abc");
    await expect(page.getByRole("note").filter({ hasText: "geçerli bir başvuru numarası değil" })).toBeVisible();
  });

  test("arka uç hata verirse açıklama ve yeniden deneme gösterilir", async ({ page }) => {
    await openSimulator(page);
    let fail = true;
    await page.route("**/api/predict?*", (route) =>
      fail
        ? route.fulfill({
            status: 500,
            headers: { "x-request-id": "e2e-sim-1" },
            contentType: "application/json",
            body: JSON.stringify({ detail: "Sunucu hatası" }),
          })
        : route.continue(),
    );
    const box = page.getByLabel("FICO puanı, sayı olarak");
    await box.fill("720");
    await box.press("Enter");
    const alert = page.getByRole("alert").filter({ hasText: "Senaryo hesaplanamadı" });
    await expect(alert).toContainText("e2e-sim-1");

    fail = false;
    await page.getByRole("button", { name: "Yeniden dene" }).click();
    await expect(alert).toHaveCount(0);
    await expect(page.getByTestId("karsilastirma")).toContainText("Başlangıç:");
  });
});
