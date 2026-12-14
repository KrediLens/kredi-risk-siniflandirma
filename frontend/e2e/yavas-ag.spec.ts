import { AxeBuilder } from "@axe-core/playwright";
import { expect, test, type Page } from "./fixtures";
import { expectNoHorizontalOverflow, fillSample, submitSample } from "./helpers";

/** Yavaş bağlantı öykünmesi: eşleşen isteklerin yanıtı bu kadar geciktirilir (ms). */
const DELAY = 1500;

/** Eşleşen API isteklerini geciktirir; istek arka uca yine gider, yanıt gerçektir. */
async function slow(page: Page, pattern: string | RegExp) {
  await page.route(pattern, async (route) => {
    await new Promise((r) => setTimeout(r, DELAY));
    await route.continue().catch(() => undefined); // sayfa bu arada kapandıysa yoksay
  });
}

/**
 * Yanıt beklenirken: durum yazıyla söylenir, iskelet görünür, sayfa taşmaz ve erişilebilirlik ihlali yoktur.
 * Yanıt gelince yer tutucu kaybolur.
 */
async function expectSkeletonThenContent(page: Page, label: string, content: () => Promise<void>) {
  const status = page.getByRole("status").filter({ hasText: label });
  await expect(status).toBeVisible();
  await expect(status).toHaveAttribute("aria-busy", "true");
  await expect(status.getByTestId("iskelet")).toBeVisible();
  await expectNoHorizontalOverflow(page);
  const results = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
  expect(results.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(" | ")}`)).toEqual([]);

  await content();
  await expect(status).toHaveCount(0);
}

test.describe("yavaş ağ: yer tutucular", () => {
  test("başvuru geçmişi", async ({ page }) => {
    await submitSample(page);
    await slow(page, "**/api/applications?*");
    await page.goto("/gecmis");
    await expectSkeletonThenContent(page, "Başvurular yükleniyor…", async () => {
      await expect(page.getByRole("navigation", { name: "Sayfalama" })).toBeVisible();
    });
  });

  test("sonuç sayfası", async ({ page }) => {
    const result = await submitSample(page);
    await slow(page, /\/api\/applications\/\d+$/);
    await page.goto(`/sonuc/${result.application_id}`);
    await expectSkeletonThenContent(page, "Sonuç yükleniyor…", async () => {
      await expect(page.getByRole("heading", { name: "Başvuru sonucu" })).toBeVisible();
    });
  });

  test("portföy paneli", async ({ page }) => {
    await submitSample(page);
    await slow(page, "**/api/stats/summary*");
    await page.goto("/portfoy");
    await expectSkeletonThenContent(page, "Portföy özeti yükleniyor…", async () => {
      await expect(page.locator("#grup-baslik")).toBeVisible();
    });
  });

  test("model karşılaştırma", async ({ page, request }) => {
    const probe = await request.get("/api/models/metrics");
    test.skip(probe.status() === 503, "ölçüt dosyası sunulmuyor (503)");
    await slow(page, "**/api/models/metrics");
    await page.goto("/modeller");
    await expectSkeletonThenContent(page, "Model ölçütleri yükleniyor…", async () => {
      await expect(page.locator("#tablo-baslik")).toBeVisible();
    });
  });

  test("simülatör: kayıtlı başvuruyla açılırken", async ({ page }) => {
    const result = await submitSample(page);
    await slow(page, /\/api\/applications\/\d+$/);
    await page.goto(`/simulator?basvuru=${result.application_id}`);
    await expectSkeletonThenContent(page, "Başvuru yükleniyor…", async () => {
      await expect(page.getByTestId("karsilastirma")).toContainText("henüz değişiklik yok");
    });
  });
});

test.describe("yavaş ağ: başvuru gönderimi", () => {
  test("yanıt beklenirken düğme kilitlenir, çift gönderim olmaz ve sonuç açılır", async ({ page }) => {
    await fillSample(page);
    let sent = 0;
    page.on("request", (r) => {
      if (r.method() === "POST" && new URL(r.url()).pathname === "/api/predict") sent += 1;
    });
    await slow(page, "**/api/predict");

    await page.getByRole("button", { name: "Başvuruyu değerlendir" }).click();
    const busy = page.getByRole("button", { name: "Değerlendiriliyor…" });
    await expect(busy).toBeDisabled();
    await busy.click({ force: true }).catch(() => undefined); // kilitli düğmeye ikinci tıklama

    await page.waitForURL("**/sonuc/*");
    await expect(page.getByRole("heading", { name: "Başvuru sonucu" })).toBeVisible();
    expect(sent, "yavaş yanıtta başvuru bir kez gönderilmeli").toBe(1);
  });
});
