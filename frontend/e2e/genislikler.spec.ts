import { expect, test, type Page } from "@playwright/test";
import { expectNoHorizontalOverflow, submitSample } from "./helpers";

/** Denetlenen genişlikler: telefon, tablet, dizüstü. */
const WIDTHS = [360, 768, 1280];
/** Dokunma hedefinin en küçük kenarı (piksel). */
const MIN_TARGET = 44;

type Finding = { small: string[]; clipped: string[] };

/**
 * Görünen denetimlerden MIN_TARGET'tan küçük olanları ve metni kesilen öğeleri döndürür.
 * Kapsam dışı: metin içindeki bağlantılar (satır içi), ekran okuyucuya özel gizli öğeler (sr-only),
 * kaydırıcı ve onay kutusu (kendi etiketleriyle birlikte tıklanır).
 */
async function inspect(page: Page): Promise<Finding> {
  return page.evaluate((min) => {
    const label = (el: Element) => `${el.tagName.toLowerCase()} "${(el.textContent || el.id || "").trim().slice(0, 24)}"`;
    const small: string[] = [];
    for (const el of document.querySelectorAll<HTMLElement>("a, button, input, select, summary")) {
      const box = el.getBoundingClientRect();
      const style = getComputedStyle(el);
      if (box.width <= 1 || box.height <= 1 || style.visibility === "hidden") continue;
      if (el.tagName === "A" && style.display === "inline") continue;
      const type = el.getAttribute("type");
      if (type === "range" || type === "checkbox" || type === "radio") continue;
      if (box.height < min || box.width < min) small.push(`${label(el)} ${Math.round(box.width)}x${Math.round(box.height)}`);
    }
    const clipped: string[] = [];
    for (const el of document.querySelectorAll<HTMLElement>("h1, h2, h3, th, td, label, button, a, p, dt, dd, span")) {
      const box = el.getBoundingClientRect();
      if (box.width <= 1 || box.height <= 1) continue;
      const style = getComputedStyle(el);
      const hides = style.overflowX === "hidden" || style.overflowX === "clip" || style.textOverflow === "ellipsis";
      if (hides && el.scrollWidth > el.clientWidth + 1) clipped.push(label(el));
    }
    return { small, clipped };
  }, MIN_TARGET);
}

async function audit(page: Page, where: string) {
  await page.waitForLoadState("networkidle");
  await expectNoHorizontalOverflow(page);
  const found = await inspect(page);
  expect(found.small, `${where}: ${MIN_TARGET} pikselden küçük dokunma hedefi`).toEqual([]);
  expect(found.clipped, `${where}: kesilen metin`).toEqual([]);
}

test.describe("yedi sayfa üç genişlikte", () => {
  // Genişlik tarayıcıdan bağımsız olarak burada verilir; üç tarayıcı ayarında yinelemeye gerek yoktur.
  test.beforeEach(({}, testInfo) => {
    test.skip(testInfo.project.name !== "masaustu-chromium", "genişlik denetimi tek ayarda koşar");
  });

  for (const width of WIDTHS) {
    test(`${width} piksel: yatay taşma, kesilen metin ve küçük dokunma hedefi yok`, async ({ page }) => {
      await page.setViewportSize({ width, height: 800 });

      await page.goto("/");
      await expect(page.getByText("Model sürümü")).toBeVisible();
      await audit(page, "ana sayfa");

      // Form, kredi raporu bölümü açıkken; ardından aynı başvurunun sonuç sayfası.
      const { application_id: id } = await submitSample(page);
      await audit(page, "sonuç");

      await page.goto("/basvuru");
      await page.getByRole("button", { name: "Örnek değerlerle doldur" }).click();
      await expect(page.locator("#total_bc_limit")).toBeVisible();
      await page.getByText("Formdaki terimlerin açıklaması").click();
      await audit(page, "yeni başvuru");

      await page.goto(`/simulator?basvuru=${id}`);
      await expect(page.getByTestId("senaryo-sonucu")).toHaveAttribute("aria-busy", "false");
      await audit(page, "simülatör");

      await page.goto("/gecmis");
      await expect(page.getByRole("region", { name: "Başvuru geçmişi tablosu" })).toBeVisible();
      await audit(page, "başvuru geçmişi");

      await page.goto("/portfoy");
      await page.getByText("Tablo olarak göster").click();
      await audit(page, "portföy paneli");

      await page.goto("/modeller");
      await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
      await audit(page, "model karşılaştırma");
    });
  }
});
