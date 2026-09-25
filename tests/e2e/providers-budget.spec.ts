import {expect, test} from "@playwright/test";

import {ownerBudgetView, ownerProviderView} from "../unit/admin/provider-budget-fixtures";
import {
  freshDpopNonceHeaders,
  loginWithMockPasskey,
  mockAdminGet,
} from "./admin-api-fixtures";

test("hard-cap and Qwen changes require bound passkey", async ({page}) => {
  await mockAdminGet(page, "/api/v1/budget", ownerBudgetView({hard_limit_micros_sgd: 100_000_000}));
  await mockAdminGet(page, "/api/v1/providers", ownerProviderView(true));
  await page.route("**/api/v1/budget", async (route) => {
    if (route.request().method() !== "PATCH") {
      await route.fallback();
      return;
    }
    const idempotencyKey = route.request().headers()["idempotency-key"] ?? "";
    await route.fulfill({
      body: JSON.stringify({
        code: "step_up_required",
        display_text: "Change AI hard limit to S$150.00",
        idempotency_key: idempotencyKey,
        prepared_mutation_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588c",
        required_assurance: "confirmed",
      }),
      contentType: "application/json",
      headers: {"Cache-Control": "no-store", ...freshDpopNonceHeaders()},
      status: 428,
    });
  });

  await loginWithMockPasskey(page);
  await page.goto("/#/ai-budget");

  const searchBoundary = page.getByLabel("Web search boundary");
  await expect(
    searchBoundary.getByRole("heading", {name: "Controlled search"}),
  ).toBeVisible();
  await expect(searchBoundary.getByText("Online allowed")).toBeVisible();
  await expect(searchBoundary.getByText("8 sources / 1 pass")).toBeVisible();
  await expect(searchBoundary.getByText(/SGD\s+0\.002000/u)).toBeVisible();
  await expect(searchBoundary.getByText(/SGD\s+0\.001000/u)).toBeVisible();
  await expect(
    searchBoundary.getByText(
      "Queries and page content stay ephemeral. store=false is not Zero Data Retention.",
    ),
  ).toBeVisible();
  await expect(
    searchBoundary.getByText("Experimental research is not included in this build."),
  ).toBeVisible();
  await expect(
    searchBoundary.getByRole("button", {name: /experimental research/iu}),
  ).toHaveCount(0);
  await expect(searchBoundary.getByRole("link")).toHaveCount(0);

  await page.getByLabel("Hard limit").fill("150");
  await page.getByRole("button", {name: "Save"}).click();

  await expect(
    page.getByRole("dialog", {name: "Server-prepared action"}),
  ).toBeVisible();
  await expect(page.getByText("Change AI hard limit to S$150.00")).toBeVisible();
  await expect(page.getByText(/Server-staged action/i)).toHaveCount(0);
});
