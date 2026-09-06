import AxeBuilder from "@axe-core/playwright";
import {expect, test} from "@playwright/test";

test("has no baseline accessibility violations at any axe severity", async ({page}) => {
  await page.goto("/");
  const result = await new AxeBuilder({page}).analyze();
  expect(result.violations).toHaveLength(0);
});
