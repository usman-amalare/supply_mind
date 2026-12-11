import { expect, test } from "@playwright/test";

test.describe("public surfaces", () => {
  test("landing page shows SupplyMind brand", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByRole("link", { name: /supplymind/i }).first()).toBeVisible();
  });

  test("sign-in and sign-up pages render", async ({ page }) => {
    await page.goto("/sign-in");
    await expect(page.getByRole("heading", { name: /sign in/i })).toBeVisible();
    await page.goto("/sign-up");
    await expect(page.getByRole("heading", { name: /create your account/i })).toBeVisible();
  });

  test("unauthenticated /app does not show workspace shell", async ({ page }) => {
    await page.goto("/app");
    // Without a reachable API: session-error card. With live API 401: /sign-in.
    await expect(page.getByRole("heading", { name: /session check failed/i })).toBeVisible({
      timeout: 20_000,
    });
    await expect(page.getByRole("link", { name: /^sign in$/i })).toBeVisible();
    await expect(page.getByText(/authenticated workspace/i)).toHaveCount(0);
  });

  test("admin gate denies unauthenticated access", async ({ page }) => {
    await page.goto("/admin");
    // Without a session: sign-in redirect or access check UI (no workspace shell).
    await expect(
      page.getByText(/checking platform access|sign in|access denied/i).first(),
    ).toBeVisible({ timeout: 20_000 });
  });
});
