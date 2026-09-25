import {expect, test} from "@playwright/test";

import type {ManagementViews} from "../../apps/admin/src/app";
import {
  completePrivacyEffects,
  loginWithMockPasskey,
  mockAdminGet,
} from "./admin-api-fixtures";

type AccessConfigView = ManagementViews["access"];
type ApprovalListView = ManagementViews["approvals"];
type AuditListView = ManagementViews["audit"];
type OwnerOfflineStatusView = ManagementViews["offline"];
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
    gesture_tests: [{display_text: "Nod once.", gesture: "nod"}],
    privacy_closed: false,
    transport_configured: true,
    transport_ready: true,
    authenticated_session_available: true,
    state: "ready",
    observed_at: "2026-08-27T09:00:00Z",
  } satisfies ReachyView);
  await mockAdminGet(page, "/api/v1/offline", {
    offline_asr_available: true,
    initialization_state: "ready",
    privacy_closed: false,
    asr_observed_at: "2026-08-27T08:59:00Z",
    prompt_catalog_version: "guest-1",
    prompt_tests: [
      {prompt_id: "guest_cloud_stt", language: "en", catalog_version: "guest-1", display_text: "Cloud STT consent prompt."},
      {prompt_id: "guest_cloud_stt", language: "hi", catalog_version: "guest-1", display_text: "Cloud STT Hindi consent prompt."},
      {prompt_id: "guest_cloud_stt", language: "hinglish", catalog_version: "guest-1", display_text: "Cloud STT Hinglish consent prompt."},
      {prompt_id: "guest_cloud_reasoning", language: "en", catalog_version: "guest-1", display_text: "Cloud reasoning consent prompt."},
      {prompt_id: "guest_cloud_reasoning", language: "hi", catalog_version: "guest-1", display_text: "Cloud reasoning Hindi consent prompt."},
      {prompt_id: "guest_cloud_reasoning", language: "hinglish", catalog_version: "guest-1", display_text: "Cloud reasoning Hinglish consent prompt."},
      {prompt_id: "guest_cloud_tts", language: "en", catalog_version: "guest-1", display_text: "Cloud TTS consent prompt."},
      {prompt_id: "guest_cloud_tts", language: "hi", catalog_version: "guest-1", display_text: "Cloud TTS Hindi consent prompt."},
      {prompt_id: "guest_cloud_tts", language: "hinglish", catalog_version: "guest-1", display_text: "Cloud TTS Hinglish consent prompt."},
    ],
    state: "ready",
    observed_at: "2026-08-27T09:00:00Z",
  } satisfies OwnerOfflineStatusView);
  await mockAdminGet(page, "/api/v1/privacy", {
    edge_acknowledged: true,
    local_authority_closed: true,
    missing_acknowledgements: [],
    privacy_effects: completePrivacyEffects(),
    state: "active",
    updated_at: "2026-08-27T09:00:00Z",
  } satisfies PrivacyApiView);
  await mockAdminGet(page, "/api/v1/access", {
    access_mode: "loopback",
    lan_https: null,
    observed_at: "2026-08-27T09:00:00Z",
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
  for (const label of [
    "Conversation capture",
    "Tuntun Home dispatch",
    "Camera outcomes",
    "Room media display",
    "Private AI, desktop, robot",
    "Remote plugin",
    "Shared display projection",
  ] as const) {
    await expect(page.getByText(label, {exact: true})).toBeVisible();
  }
  await expect(page.getByRole("article", {name: "Owner access configuration"})).toBeVisible();
  await expect(page.getByText("Loopback only")).toBeVisible();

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
