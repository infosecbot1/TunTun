import type {Page, Route} from "@playwright/test";

export async function mockAdminGet(
  page: Page,
  path: string,
  body: unknown,
): Promise<void> {
  await page.route(`**${path}`, async (route: Route) => {
    await route.fulfill({
      body: JSON.stringify(body),
      contentType: "application/json",
      headers: {"Cache-Control": "no-store"},
      status: 200,
    });
  });
}
