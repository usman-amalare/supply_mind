import { expect, test } from "@playwright/test";

/**
 * Full browser→API workflows. Skipped unless E2E_FULL=1 and API is reachable.
 * Does not call live paid AI providers.
 */
const runFull = process.env.E2E_FULL === "1";

test.describe("full product workflow", () => {
  test.skip(!runFull, "Set E2E_FULL=1 with a running API + migrated database");

  test("register, onboard, and reach workspace overview", async ({ page }) => {
    const stamp = Date.now();
    const email = `e2e-${stamp}@example.com`;
    const password = `E2ePass!${stamp}`;

    await page.goto("/sign-up");
    await page.getByLabel(/email/i).fill(email);
    await page.getByLabel(/^password$/i).fill(password);
    const confirm = page.getByLabel(/confirm password/i);
    if (await confirm.count()) {
      await confirm.fill(password);
    }
    await page.getByRole("button", { name: /create|sign up|register/i }).click();

    await expect(page).toHaveURL(/\/app(\/onboarding)?/, { timeout: 30_000 });

    if (page.url().includes("/onboarding")) {
      const business = page.getByLabel(/business|company|workspace/i).first();
      if (await business.count()) {
        await business.fill(`E2E Co ${stamp}`);
      }
      const continueBtn = page.getByRole("button", { name: /continue|next|save/i }).first();
      if (await continueBtn.count()) {
        await continueBtn.click();
      }
    }

    await page.goto("/app");
    await expect(page.getByText(/authenticated workspace|overview|products/i).first()).toBeVisible({
      timeout: 30_000,
    });
  });
});
