import {expect, test} from "@playwright/test";

import type {ManagementViews} from "../../apps/admin/src/app";
import {loginWithMockPasskey, mockAdminGet} from "./admin-api-fixtures";

type AccessConfigView = ManagementViews["access"];
type PrivacyApiView = ManagementViews["privacy"];

test("privacy planes do not derive cloud egress from edge acknowledgement", async ({
  page,
}) => {
  await mockAdminGet(page, "/api/v1/privacy", {
    edge_acknowledged: false,
    local_authority_closed: true,
    missing_acknowledgements: ["reachy"],
    state: "degraded_local_blocked",
    updated_at: "2026-08-27T09:00:00Z",
  } satisfies PrivacyApiView);
  await mockAdminGet(page, "/api/v1/access", {
    access_mode: "loopback",
    lan_https: null,
    updated_at: "2026-08-27T09:00:00Z",
  } satisfies AccessConfigView);

  await loginWithMockPasskey(page);
  await page.goto("/#/privacy-access");

  await expect(page.getByText("Microphone capture")).toBeVisible();
  await expect(page.getByText("new capture blocked by local authority")).toBeVisible();
  await expect(page.getByText("Reachy camera processing")).toBeVisible();
  await expect(page.getByText("stop unverified at Reachy")).toBeVisible();
  await expect(page.getByText("Cloud egress", {exact: true})).toBeVisible();
  await expect(page.getByText("new cloud egress blocked by local authority")).toBeVisible();
  await expect(page.getByText("Edge acknowledgement")).toBeVisible();
  await expect(page.getByText("not acknowledged")).toBeVisible();
  await expect(page.getByText("Durable retention")).toBeVisible();
  await expect(page.getByText("Recorder continuations")).toBeVisible();
  await expect(page.getByText("Remote sessions")).toBeVisible();
});
