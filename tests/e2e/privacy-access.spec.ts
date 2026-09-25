import {expect, test} from "@playwright/test";

import type {ManagementViews} from "../../apps/admin/src/app";
import {loginWithMockPasskey, mockAdminGet} from "./admin-api-fixtures";

type AccessConfigView = ManagementViews["access"];
type PrivacyApiView = ManagementViews["privacy"];

test("privacy planes render independent Core effect statuses", async ({
  page,
}) => {
  await mockAdminGet(page, "/api/v1/privacy", {
    edge_acknowledged: false,
    local_authority_closed: true,
    missing_acknowledgements: ["reachy"],
    privacy_effects: [
      {
        acknowledged_at: "2026-08-27T09:00:02Z",
        authority_revoked_at: "2026-08-27T09:00:00Z",
        controller: "microphone_pipeline",
        deadline_at: "2026-08-27T09:00:05Z",
        effect_id: "p1.conversation_capture",
        physically_verified_at: "2026-08-27T09:00:03Z",
        privacy_generation: 42,
        reason_code: "privacy_shield",
        safe_message_id: "privacy.effect.conversation_capture",
        state: "physically_verified",
        stop_requested_at: "2026-08-27T09:00:01Z",
      },
      {
        acknowledged_at: null,
        authority_revoked_at: "2026-08-27T09:00:00Z",
        controller: "home_dispatch",
        deadline_at: "2026-08-27T09:00:05Z",
        effect_id: "p2.tuntun_home_dispatch",
        physically_verified_at: null,
        privacy_generation: 42,
        reason_code: "privacy_shield",
        safe_message_id: "privacy.effect.tuntun_home_dispatch",
        state: "stop_requested",
        stop_requested_at: "2026-08-27T09:00:01Z",
      },
      {
        acknowledged_at: null,
        authority_revoked_at: "2026-08-27T09:00:00Z",
        controller: "camera_outcomes",
        deadline_at: "2026-08-27T09:00:05Z",
        effect_id: "p3.camera_outcomes",
        physically_verified_at: null,
        privacy_generation: 42,
        reason_code: "privacy_timeout",
        safe_message_id: "privacy.effect.camera_outcomes",
        state: "unverified",
        stop_requested_at: "2026-08-27T09:00:01Z",
      },
      {
        acknowledged_at: "2026-08-27T09:00:02Z",
        authority_revoked_at: "2026-08-27T09:00:00Z",
        controller: "room_media",
        deadline_at: "2026-08-27T09:00:05Z",
        effect_id: "p4.room_media_display",
        physically_verified_at: null,
        privacy_generation: 42,
        reason_code: "privacy_shield",
        safe_message_id: "privacy.effect.room_media_display",
        state: "acknowledged",
        stop_requested_at: "2026-08-27T09:00:01Z",
      },
      {
        acknowledged_at: null,
        authority_revoked_at: "2026-08-27T09:00:00Z",
        controller: "desktop_robot",
        deadline_at: "2026-08-27T09:00:05Z",
        effect_id: "p5.private_ai_desktop_robot",
        physically_verified_at: null,
        privacy_generation: 42,
        reason_code: "privacy_shield",
        safe_message_id: "privacy.effect.private_ai_desktop_robot",
        state: "authority_revoked",
        stop_requested_at: null,
      },
      {
        acknowledged_at: null,
        authority_revoked_at: "2026-08-27T09:00:00Z",
        controller: "remote_plugin",
        deadline_at: "2026-08-27T09:00:05Z",
        effect_id: "p6.remote_plugin",
        physically_verified_at: null,
        privacy_generation: 42,
        reason_code: "privacy_shield",
        safe_message_id: "privacy.effect.remote_plugin",
        state: "authority_revoked",
        stop_requested_at: null,
      },
      {
        acknowledged_at: null,
        authority_revoked_at: "2026-08-27T09:00:00Z",
        controller: "shared_display",
        deadline_at: "2026-08-27T09:00:05Z",
        effect_id: "shared_display_projection",
        physically_verified_at: null,
        privacy_generation: 42,
        reason_code: "privacy_shield",
        safe_message_id: "privacy.effect.shared_display_projection",
        state: "authority_revoked",
        stop_requested_at: null,
      },
    ],
    state: "degraded_local_blocked",
    updated_at: "2026-08-27T09:00:00Z",
  } satisfies PrivacyApiView);
  await mockAdminGet(page, "/api/v1/access", {
    access_mode: "loopback",
    lan_https: null,
    observed_at: "2026-08-27T09:00:00Z",
  } satisfies AccessConfigView);

  await loginWithMockPasskey(page, {
    passkeys: {
      passkeys: [
        {
          capability: "owner_admin",
          created_at: "2026-08-27T08:00:00Z",
          credential_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588f",
          factor: "passkey",
          last_used_at: null,
        },
      ],
    },
  });
  await page.goto("/#/privacy-access");

  await expect(page.getByText("Conversation capture")).toBeVisible();
  await expect(page.getByText("physically verified")).toBeVisible();
  await expect(page.getByText("Tuntun home dispatch")).toBeVisible();
  await expect(page.getByText("stop requested")).toBeVisible();
  await expect(page.getByText("Camera outcomes")).toBeVisible();
  await expect(page.getByText("unverified")).toBeVisible();
  await expect(page.getByText("Room media display")).toBeVisible();
  await expect(page.getByText("acknowledged")).toBeVisible();
  await expect(page.getByText("Private AI, desktop, robot")).toBeVisible();
  await expect(page.getByText("Remote plugin")).toBeVisible();
  await expect(page.getByText("Shared display projection")).toBeVisible();
  await expect(page.getByText("authority revoked")).toHaveCount(3);
  await expect(page.getByRole("heading", {name: "Owner passkeys"})).toBeVisible();
  await expect(page.getByText("Owner administration")).toBeVisible();
  await expect(page.getByText("…cbf2588f")).toBeVisible();
  await expect(
    page.getByText("new cloud egress blocked by local authority"),
  ).toHaveCount(0);
});
