import { expect, test } from "@playwright/test";

test.describe("public routing and responsive header", () => {
  test("sends public login actions to the canonical authentication route", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("button", { name: "Login" }).click();
    await expect(page).toHaveURL(/\/login$/);
    await expect(page.getByRole("heading", { name: "Login" })).toBeVisible();
  });

  test("redirects the compatibility gateway route to canonical login", async ({ page }) => {
    await page.goto("/gateway");
    await expect(page).toHaveURL(/\/login$/);
    await expect(page.getByRole("heading", { name: "Login" })).toBeVisible();
  });

  test("keeps public navigation aligned and reachable at desktop and mobile widths", async ({ page }) => {
    for (const width of [1280, 768, 390]) {
      await page.setViewportSize({ width, height: 844 });
      await page.goto("/");

      const header = page.locator(".public-care > header");
      const navigation = header.getByRole("navigation");
      await expect(header).toBeVisible();
      await expect(navigation).toBeVisible();
      await expect(navigation.getByRole("button", { name: "Home" })).toBeVisible();

      const layout = await page.evaluate(() => ({
        viewportWidth: document.documentElement.clientWidth,
        documentWidth: document.documentElement.scrollWidth,
      }));
      expect(layout.documentWidth).toBeLessThanOrEqual(layout.viewportWidth);
    }
  });

  test("retains dark mode and Urdu right-to-left language controls", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("button", { name: "Dark mode" }).click();
    await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");

    await page.getByRole("combobox", { name: "Language" }).selectOption("3");
    await expect(page.locator("html")).toHaveAttribute("lang", "ur");
    await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
  });
});
