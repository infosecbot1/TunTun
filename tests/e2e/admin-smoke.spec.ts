import {expect, test} from "@playwright/test";

test("serves the Phase 1 owner console shell", async ({page}) => {
  await page.goto("/");
  await expect(page.getByRole("heading", {name: "Tuntun owner console"})).toBeVisible();
  await expect(page.getByRole("heading", {exact: true, name: "Reachy"})).toBeVisible();
  await expect(page.getByText("Core not connected")).toBeVisible();
  await expect(
    page.locator('[aria-label="Phase 1 status ledger"]').getByText("Not verified"),
  ).toHaveCount(6);

  await page.getByRole("link", {name: "Privacy"}).click();
  await expect(page).toHaveURL(/#\/privacy$/);
  await expect(page.getByRole("heading", {exact: true, name: "Privacy"})).toBeVisible();

  await expect(
    page
      .getByRole("region", {name: "Privacy Shield control"})
      .getByRole("button", {name: "Connect Core to activate"}),
  ).toBeDisabled();
  await expect(page.getByText("Privacy Shield active")).toHaveCount(0);
});
