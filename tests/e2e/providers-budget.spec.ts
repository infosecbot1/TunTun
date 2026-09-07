import {expect, test} from "@playwright/test";

import type {ManagementViews} from "../../apps/admin/src/app";
import {
  freshDpopNonceHeaders,
  loginWithMockPasskey,
  mockAdminGet,
} from "./admin-api-fixtures";

type BudgetView = ManagementViews["budget"];
type ProviderListView = ManagementViews["providers"];

test("hard-cap and Qwen changes require bound passkey", async ({page}) => {
  await mockAdminGet(page, "/api/v1/budget", {
    generated_at: "2026-08-27T09:00:00Z",
    hard_limit_micros_sgd: 100_000_000,
    month_key: "2026-08",
    pricing_state: "current",
    projected_micros_sgd: 48_000_000,
    provider_review_state: "current",
    reserved_micros_sgd: 5_000_000,
    soft_limit_micros_sgd: 100_000_000,
    spent_micros_sgd: 30_000_000,
    state: "ok",
    timezone: "Asia/Singapore",
    updated_at: "2026-08-27T09:01:00Z",
  } satisfies BudgetView);
  await mockAdminGet(page, "/api/v1/providers", {
    providers: [
      {
        availability: "enabled",
        enabled: true,
        hard_limit: {
          currency: "USD",
          enforcement_status: "enforcing",
          interval: "provider_month",
          project_identity_state: "bound",
          runtime_admin_key_present: false,
          runtime_credential_kind: "project_service_account",
          threshold_micros_usd: 20_000_000,
        },
        pricing: {
          effective_at: "2026-08-27T00:00:00Z",
          expires_at: "2026-09-26T00:00:00Z",
          fx_source_sha256: null,
          fx_version: "sgd-usd-2026-08-27",
          price_source_sha256: null,
          pricing_version: "qwen-plus-2026-08-27",
          state: "current",
        },
        provider: "qwen",
        review: {
          accepted: true,
          dashboard_sha256: null,
          expires_at: "2026-09-26T00:00:00Z",
          reviewed_at: "2026-08-27T00:00:00Z",
          source_sha256: null,
          state: "current",
        },
        routes: [
          {
            availability: "enabled",
            category: "llm",
            configured_model: "qwen-plus",
            pricing_state: "current",
            purpose: "cloud_reasoning",
            review_state: "current",
          },
        ],
        updated_at: "2026-08-27T09:00:00Z",
      },
    ],
  } satisfies ProviderListView);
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
