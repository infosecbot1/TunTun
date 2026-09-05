import {expect, test} from "@playwright/test";

import {loginWithMockPasskey} from "./admin-api-fixtures";

test("serves a protected Phase 1 owner console shell", async ({page}) => {
  await page.goto("/");
  await expect(page.getByRole("heading", {name: "Sign in"})).toBeVisible();
  await expect(page.getByRole("button", {name: "Use owner passkey"})).toBeVisible();

  await loginWithMockPasskey(page);

  await expect(page.getByRole("heading", {name: "Tuntun owner console"})).toBeVisible();
  await expect(page.getByRole("heading", {exact: true, name: "Reachy"})).toBeVisible();
  await expect(page.getByText(/Core evidence loaded|Status stream connected/)).toBeVisible();
  await expect(
    page.locator('[aria-label="Phase 1 status ledger"]').getByText("Not verified"),
  ).toHaveCount(6);

  await page.getByRole("link", {exact: true, name: "Privacy"}).click();
  await expect(page).toHaveURL(/#\/privacy$/);
  await expect(page.getByRole("heading", {exact: true, name: "Privacy"})).toBeVisible();

  await expect(
    page
      .getByRole("region", {name: "Privacy Shield control"})
      .getByRole("button", {name: "Activate Privacy Shield"}),
  ).toBeVisible();
  await expect(page.getByText("Privacy Shield active")).toHaveCount(0);
});
