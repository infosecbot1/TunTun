import {expect, test} from "@playwright/test";

import {loginWithMockPasskey, mockLoopbackToken} from "./admin-api-fixtures";

test("loopback credentials are memory-only", async ({context, page}) => {
  const requestedUrls: string[] = [];
  page.on("request", (request) => requestedUrls.push(request.url()));

  await loginWithMockPasskey(page);

  expect(await page.evaluate(() => [localStorage.length, sessionStorage.length])).toEqual([
    0,
    0,
  ]);
  expect(await context.cookies()).toEqual([]);
  expect(requestedUrls.join("\n")).not.toContain(mockLoopbackToken);

  await page.reload();

  await expect(page.getByRole("heading", {name: "Sign in"})).toBeVisible();
  expect(await page.evaluate(() => [localStorage.length, sessionStorage.length])).toEqual([
    0,
    0,
  ]);
  expect(await context.cookies()).toEqual([]);
});
