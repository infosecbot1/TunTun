import {expect, test} from "@playwright/test";

import type {ManagementViews} from "../../apps/admin/src/app";
import {loginWithMockPasskey, mockAdminGet} from "./admin-api-fixtures";

type BackupListView = ManagementViews["backups"];

test("restore requires exact label and fresh passkey", async ({page}) => {
  await mockAdminGet(page, "/api/v1/backups", {
    items: [
      {
        backup_handle: "backup_handle_e2e",
        chunk_count_band: "few",
        completed_at: "2026-08-27T09:03:00Z",
        confirmation_label: "backup-2026-08-27",
        created_at: "2026-08-27T09:00:00Z",
        expires_at: "2026-09-26T09:00:00Z",
        integrity_state: "verified",
        manifest_hash_hex:
          "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
        size_band: "small",
        state: "verified",
      },
    ],
    next_cursor: null,
  } satisfies BackupListView);

  await loginWithMockPasskey(page);
  await page.goto("/#/backups");

  await page.getByRole("button", {name: "Restore backup-2026-08-27"}).click();

  await expect(page.getByLabel("Type backup-2026-08-27")).toBeVisible();
  await expect(
    page.getByRole("button", {name: "Verify passkey and restore"}),
  ).toBeDisabled();
});
