import {expect, test} from "@playwright/test";

import type {ManagementViews} from "../../apps/admin/src/app";
import {loginWithMockPasskey, mockAdminGet} from "./admin-api-fixtures";

type MemoryListView = ManagementViews["memories"];

test("owner administration exposes only the non-oracular lifecycle projection", async ({
  page,
}) => {
  await mockAdminGet(page, "/api/v1/memories", {
    items: [
      {
        consent_health: {
          next_review_at: "2026-09-26T08:00:00Z",
          state: "current",
        },
        count_impact: {
          pending_lifecycle_actions: 0,
          related_count_band: "single",
        },
        created_at: "2026-08-27T08:00:00Z",
        expires_at: "2026-11-25T08:00:00Z",
        kind: "semantic",
        memory_handle: "memh_v1_memory_opaque_e2e",
        projection_kind: "opaque_admin",
        review_at: "2026-09-26T08:00:00Z",
        sensitivity_band: "personal",
        state: "active",
        storage_impact: {pending_erasure: false, storage_band: "low"},
      },
    ],
    next_cursor: null,
  } satisfies MemoryListView);

  await loginWithMockPasskey(page);
  await page.goto("/#/memory");

  await expect(page.getByRole("heading", {name: "Memory"})).toBeVisible();
  await expect(page.getByText("Private body sentinel")).toHaveCount(0);
  await expect(page.getByText("Body hidden - subject access required")).toBeVisible();
  await expect(page.getByTestId("memory-content-length")).toHaveCount(0);
  await expect(page.getByTestId("memory-content-commitment")).toHaveCount(0);
  await expect(page.getByTestId("memory-source-provenance")).toHaveCount(0);
  await expect(page.getByTestId("memory-audience-detail")).toHaveCount(0);
});
