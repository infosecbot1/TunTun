import {expect, test} from "@playwright/test";

import type {ManagementViews} from "../../apps/admin/src/app";
import {loginWithMockPasskey, mockAdminGet} from "./admin-api-fixtures";

type ProfileListView = ManagementViews["profiles"];

test("identity management exposes explicit enrollment but no unknown-person review", async ({
  page,
}) => {
  const urls: string[] = [];
  page.on("request", (request) => urls.push(request.url()));
  await mockAdminGet(page, "/api/v1/profiles", {
    next_cursor: null,
    profiles: [
      {
        active: true,
        consent_health: "ok",
        display_label: "Owner profile",
        profile_class: "owner",
        profile_id: "00000000-0000-4000-8000-000000000101",
        updated_at: "2026-08-27T09:00:00Z",
      },
    ],
  } satisfies ProfileListView);

  await loginWithMockPasskey(page);
  await page.goto("/#/people-identity");

  await expect(
    page.getByRole("heading", {name: "People & identity"}),
  ).toBeVisible();
  await expect(
    page.getByRole("button", {name: "Start face enrollment"}),
  ).toBeVisible();
  await expect(page.getByText("Owner passkey plus physical Reachy presence")).toBeVisible();
  await expect(
    page.getByText(/candidate currently|unknown person|encounter history/i),
  ).toHaveCount(0);
  expect(
    urls.filter((url) =>
      new URL(url).pathname.startsWith("/api/") &&
      /identity\/candidates|camera|frame|image|stream/.test(new URL(url).pathname),
    ),
  ).toEqual([]);
  await expect(page.locator("img,video,canvas")).toHaveCount(0);
});
