import { test as base, type Page } from "@playwright/test";

export { expect } from "@playwright/test";
export type { Page, Request } from "@playwright/test";

/** Sayfa React'e bağlanana kadar bekler (components/HydrationMark.tsx). Bağlanmazsa sınamanın kendisi hata verir. */
export async function waitForHydration(page: Page) {
  await page.waitForSelector("html[data-hazir]", { state: "attached", timeout: 15_000 }).catch(() => undefined);
}

/**
 * page.goto ve page.reload, sayfa yüklendikten sonra React'in bağlanmasını da bekler. Hızlı tarayıcılarda fark
 * yaratmaz; yavaş olanlarda (ör. Windows'ta WebKit) tıklamaların boşa gitmesini önler.
 */
export const test = base.extend({
  page: async ({ page }, provide) => {
    const goto = page.goto.bind(page);
    const reload = page.reload.bind(page);
    page.goto = async (...args: Parameters<Page["goto"]>) => {
      const response = await goto(...args);
      await waitForHydration(page);
      return response;
    };
    page.reload = async (...args: Parameters<Page["reload"]>) => {
      const response = await reload(...args);
      await waitForHydration(page);
      return response;
    };
    await provide(page);
  },
});
