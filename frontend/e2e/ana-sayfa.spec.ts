import { expect, test } from "@playwright/test";

test("ana sayfa servis durumunu ve gezinmeyi gösterir", async ({ page, request }) => {
  const health = await (await request.get("/api/health")).json();
  await page.goto("/");

  await expect(page.getByRole("heading", { level: 1 })).toContainText("risk değerlendirmesi");
  const status = page.getByRole("region", { name: "Servis durumu" });
  await expect(status.getByText(health.model_version)).toBeVisible();
  await expect(status.getByText("✓ Bağlı")).toBeVisible();
  // Sahte model uyarısı yalnızca arka uç sahte modelle çalışıyorsa görünür.
  await expect(status.getByText("Sahte (mock) model yüklü")).toHaveCount(health.is_mock_model ? 1 : 0);

  const nav = page.getByRole("navigation", { name: "Ana gezinme" });
  await expect(nav.getByRole("link", { name: "Ana sayfa" })).toHaveAttribute("aria-current", "page");
  for (const [name, path, heading] of [
    ["Yeni başvuru", "/basvuru", "Yeni başvuru"],
    ["Başvuru geçmişi", "/gecmis", "Başvuru geçmişi"],
    ["Simülatör", "/simulator", "Senaryo simülatörü"],
    ["Portföy paneli", "/portfoy", "Portföy paneli"],
    ["Model karşılaştırma", "/modeller", "Model karşılaştırma"],
  ]) {
    await nav.getByRole("link", { name }).click();
    await expect(page).toHaveURL(new RegExp(`${path}$`));
    await expect(page.getByRole("heading", { level: 1, name: heading })).toBeVisible();
    await expect(nav.getByRole("link", { name })).toHaveAttribute("aria-current", "page");
  }
});

test("arka uç yanıt vermezse ana sayfa bunu söyler", async ({ page }) => {
  await page.route("**/api/health", (route) => route.abort());
  await page.goto("/");
  await expect(page.getByText("Arka uca ulaşılamıyor")).toBeVisible();
});

test("içeriğe geç bağlantısı klavyeyle ilk odaklanan öğedir", async ({ page, browserName }) => {
  test.skip(browserName === "webkit", "WebKit, Tab ile bağlantılara varsayılan olarak odaklanmaz");
  await page.goto("/");
  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: "İçeriğe geç" })).toBeFocused();
});
