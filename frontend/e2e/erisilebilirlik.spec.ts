import { AxeBuilder } from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import { expectNoHorizontalOverflow, submitSample } from "./helpers";

const TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"];

/** Kendiliğinden saptanabilen erişilebilirlik ihlali ve yatay taşma olmamalı. */
async function audit(page: Page) {
  await page.waitForLoadState("networkidle");
  const results = await new AxeBuilder({ page }).withTags(TAGS).analyze();
  const summary = results.violations.map((v) => `${v.id} (${v.impact}): ${v.nodes.map((n) => n.target.join(" ")).join(" | ")}`);
  expect(summary, "axe ihlalleri").toEqual([]);
  await expectNoHorizontalOverflow(page);
}

test.describe("erişilebilirlik ve dar ekran", () => {
  test("ana sayfa", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByText("Model sürümü")).toBeVisible();
    await audit(page);
  });

  test("yeni başvuru: boş form ve hata durumu", async ({ page }) => {
    await page.goto("/basvuru");
    await audit(page);
    await page.getByRole("button", { name: "Başvuruyu değerlendir" }).click();
    await expect(page.getByText("Form gönderilemedi")).toBeVisible();
    await audit(page);
  });

  test("yeni başvuru: kredi raporu bölümü açıkken ve hatalıyken", async ({ page }) => {
    await page.goto("/basvuru");
    await page.getByRole("button", { name: "Örnek değerlerle doldur" }).click();
    await expect(page.locator("#total_bc_limit")).toBeVisible();
    await audit(page);
    await page.locator("#percent_bc_gt_75").fill("150");
    await page.getByRole("button", { name: "Başvuruyu değerlendir" }).click();
    await expect(page.locator("#percent_bc_gt_75-hata")).toBeVisible();
    await audit(page);
  });

  test("sonuç: gerekçe açıkken", async ({ page }) => {
    await submitSample(page);
    const more = page.getByText(/Diğer \d+ etkeni göster/);
    if (await more.count()) await more.click();
    await audit(page);
  });

  test("portföy paneli: tablo açıkken", async ({ page }) => {
    await submitSample(page);
    await page.goto("/portfoy");
    await page.getByText("Tablo olarak göster").click();
    await audit(page);
  });

  test("başvuru geçmişi", async ({ page }) => {
    await submitSample(page);
    await page.goto("/gecmis");
    await expect(page.getByRole("region", { name: "Başvuru geçmişi tablosu" })).toBeVisible();
    await audit(page);
  });

  test("simülatör: başlangıç ve değişiklik sonrası", async ({ page }) => {
    await page.goto("/simulator");
    await expect(page.getByTestId("karsilastirma")).toContainText("henüz değişiklik yok");
    await audit(page);
    const box = page.getByLabel("FICO puanı, sayı olarak");
    await box.fill("abc");
    await box.press("Enter");
    await expect(page.locator("#sim-fico-hata")).toBeVisible();
    await box.fill("760");
    await box.press("Enter");
    await expect(page.getByTestId("karsilastirma")).toContainText("Başlangıç:");
    await expect(page.getByTestId("senaryo-sonucu")).toHaveAttribute("aria-busy", "false");
    await audit(page);
  });

  test("model karşılaştırma", async ({ page }) => {
    await page.goto("/modeller");
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await audit(page);
  });

  test("terim açıklamaları açıkken ve bulunamayan sayfada", async ({ page }) => {
    await page.goto("/basvuru");
    await page.getByText("Formdaki terimlerin açıklaması").click();
    await audit(page);
    await page.goto("/boyle-bir-sayfa-yok");
    await expect(page.getByRole("heading", { name: "Sayfa bulunamadı" })).toBeVisible();
    await audit(page);
  });

  test("geniş tablolar klavyeyle kaydırılabilen adlandırılmış bölgelerdir", async ({ page }) => {
    await page.goto("/modeller");
    const region = page.getByRole("region", { name: "Model ölçütleri tablosu" });
    const unavailable = page.getByRole("alert").filter({ hasText: "Model ölçütleri" });
    await expect(region.or(unavailable)).toBeVisible();
    test.skip((await region.count()) === 0, "ölçüt dosyası sunulmuyor");
    await expect(region).toHaveAttribute("tabindex", "0");
    await region.focus();
    await expect(region).toBeFocused();
  });
});
