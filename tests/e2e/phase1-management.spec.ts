import {expect, test} from "@playwright/test";

import type {ManagementViews} from "../../apps/admin/src/app";
import {loginWithMockPasskey, mockAdminGet} from "./admin-api-fixtures";

type AccessConfigView = ManagementViews["access"];
type ApprovalListView = ManagementViews["approvals"];
type AuditListView = ManagementViews["audit"];
type OfflineCapabilityView = ManagementViews["offline"];
type PrivacyApiView = ManagementViews["privacy"];
type ReachyView = ManagementViews["reachy"];

test("remaining Phase 1 management routes are privacy-safe and storage-free", async ({
  context,
  page,
}) => {
  await mockAdminGet(page, "/api/v1/approvals", {
    items: [],
    next_cursor: null,
  } satisfies ApprovalListView);
  await mockAdminGet(page, "/api/v1/reachy", {
    gesture_tests: [{display_text: "Nod readiness check", gesture: "nod"}],
    privacy_blocked: false,
    ready: true,
    state: "ready",
    updated_at: "2026-08-27T09:00:00Z",
  } satisfies ReachyView);
  await mockAdminGet(page, "/api/v1/offline", {
    offline_asr_available: true,
    prompt_catalog_version: "guest-1",
    prompt_tests: [
      {
        catalog_version: "guest-1",
        display_text: "Cloud STT remains disabled in offline test",
        language: "en",
        prompt_id: "guest_cloud_stt",
      },
    ],
    state: "ready",
    updated_at: "2026-08-27T09:00:00Z",
  } satisfies OfflineCapabilityView);
  await mockAdminGet(page, "/api/v1/privacy", {
    edge_acknowledged: true,
    local_authority_closed: true,
    missing_acknowledgements: [],
    privacy_effects: [
      {
        acknowledged_at: "2026-08-27T09:00:02Z",
        authority_revoked_at: "2026-08-27T09:00:00Z",
        controller: "reachy_core",
        deadline_at: "2026-08-27T09:00:05Z",
        effect_id: "p1.conversation_capture",
        physically_verified_at: "2026-08-27T09:00:03Z",
        privacy_generation: 1,
        reason_code: "privacy_shield",
        safe_message_id: "privacy.effect.conversation_capture",
        state: "physically_verified",
        stop_requested_at: "2026-08-27T09:00:01Z",
      },
    ],
    state: "active",
    updated_at: "2026-08-27T09:00:00Z",
  } satisfies PrivacyApiView);
  await mockAdminGet(page, "/api/v1/access", {
    access_mode: "lan_https",
    lan_https: {
      csrf_required: true,
      https_required: true,
      passkey_required: true,
    },
    updated_at: "2026-08-27T09:00:00Z",
  } satisfies AccessConfigView);
  await mockAdminGet(page, "/api/v1/audit", {
    items: [
      {
        audit_handle: "audit_e2e_01",
        category: "privacy",
        integrity_state: "verified",
        occurred_at: "2026-08-27T09:00:00Z",
        outcome: "executed",
        public_hash_hex:
          "abcdefabcdefabcdefabcdefabcdefabcdefabcdefabcdefabcdefabcdefabcd",
        reason_code: "privacy_shield_confirmed",
      },
    ],
    next_cursor: null,
  } satisfies AuditListView);

  await loginWithMockPasskey(page);
  for (const route of [
    "approvals",
    "reachy-offline",
    "privacy-access",
    "audit",
  ]) {
    await page.goto(`/#/${route}`);
    await expect(page.getByRole("main")).toBeVisible();
  }

  await expect(page.getByRole("heading", {name: "Audit"})).toBeVisible();
  await expect(page.getByText(/prompt|transcript|memory_body/i)).toHaveCount(0);
  await expect(page.getByRole("button", {name: "Verify chain"})).toBeVisible();

  await page.goto("/#/reachy-offline");
  await expect(page.getByRole("button", {name: "Test safe gesture"})).toBeVisible();
  await expect(page.getByText("No administrative configuration by voice")).toBeVisible();

  await page.goto("/#/privacy-access");
  await expect(page.getByText("Microphone capture")).toBeVisible();
  await expect(page.getByText("Cloud egress", {exact: true})).toBeVisible();
  await expect(page.getByText("Remote sessions")).toBeVisible();

  expect(await page.evaluate(() => [localStorage.length, sessionStorage.length])).toEqual([
    0,
    0,
  ]);
  expect(await context.cookies()).toEqual([]);
});

test("production default does not render synthetic records without API data", async ({
  context,
  page,
}) => {
  await loginWithMockPasskey(page);
  await page.goto("/#/backups");

  await expect(page.getByRole("heading", {name: "Backups"})).toBeVisible();
  await expect(page.getByText("Owner API unavailable")).toBeVisible();
  await expect(page.getByText("backup-2026-08-27")).toHaveCount(0);
  await expect(page.getByText("eligible-generation-p1-r0")).toHaveCount(0);

  await page.goto("/#/memory");

  await expect(page.getByRole("heading", {name: "Memory"})).toBeVisible();
  await expect(page.getByText("Owner API unavailable")).toBeVisible();
  await expect(page.getByText("Private body sentinel")).toHaveCount(0);
  await expect(page.getByText("memory-proposal-2026-08-27-a")).toHaveCount(0);
  await expect(page.getByText("Adult subject A")).toHaveCount(0);
  expect(await page.evaluate(() => [localStorage.length, sessionStorage.length])).toEqual([
    0,
    0,
  ]);
  expect(await context.cookies()).toEqual([]);
});
