import AxeBuilder from "@axe-core/playwright";
import {expect, test, type Page} from "@playwright/test";

import {installMockPasskeyLogin} from "./admin-api-fixtures";

const labels = {
  en: {
    loginButton: "Use owner passkey",
    ownerHeading: "Tuntun owner console",
    routeHeadings: {
      approvals: "Approvals",
      audit: "Audit",
      backups: "Backups",
      family: "Family + memory",
      home: "Home",
      "ai-budget": "AI & budget",
      memory: "Memory",
      "people-identity": "People & identity",
      privacy: "Privacy",
      "privacy-access": "Privacy & access",
      "reachy-offline": "Reachy & offline",
      system: "System",
    },
  },
  hi: {
    loginButton: "मालिक पासकी का उपयोग करें",
    ownerHeading: "टुनटुन मालिक कंसोल",
    routeHeadings: {
      approvals: "अनुमोदन",
      audit: "ऑडिट",
      backups: "बैकअप",
      family: "परिवार और स्मृति",
      home: "होम",
      "ai-budget": "एआई और बजट",
      memory: "स्मृति",
      "people-identity": "लोग और पहचान",
      privacy: "गोपनीयता",
      "privacy-access": "गोपनीयता और पहुंच",
      "reachy-offline": "रीची और ऑफलाइन",
      system: "सिस्टम",
    },
  },
} as const;

const routes = [
  "home",
  "family",
  "approvals",
  "people-identity",
  "memory",
  "ai-budget",
  "reachy-offline",
  "privacy",
  "privacy-access",
  "backups",
  "audit",
  "system",
] as const;

const viewports = [
  {height: 900, name: "desktop", width: 1280},
  {height: 844, name: "mobile", width: 390},
] as const;

for (const locale of ["en", "hi"] as const) {
  for (const viewport of viewports) {
    test(`owner console is accessible in ${locale} at ${viewport.name}`, async ({
      page,
    }) => {
      await page.setViewportSize(viewport);
      await setBrowserLanguage(page, locale === "hi" ? "hi-IN" : "en-US");
      await installMockPasskeyLogin(page);
      await page.goto("/");

      await expect(page.locator("html")).toHaveAttribute("lang", locale);
      await expect(
        page.getByRole("button", {name: labels[locale].loginButton}),
      ).toBeVisible();
      await expectNoCriticalAxeViolations(page);

      await page.getByRole("button", {name: labels[locale].loginButton}).click();
      await expect(
        page.getByRole("heading", {name: labels[locale].ownerHeading}),
      ).toBeVisible();

      for (const route of routes) {
        await page.locator(`a[href="#/${route}"]`).click();
        await expect(page).toHaveURL(new RegExp(`#/${route}$`, "u"));
        await expect(
          page.getByRole("heading", {
            exact: true,
            name: labels[locale].routeHeadings[route],
          }),
        ).toBeVisible();
        await expectNoCriticalAxeViolations(page);
      }
    });
  }
}

async function setBrowserLanguage(page: Page, language: string): Promise<void> {
  await page.addInitScript((value) => {
    Object.defineProperty(window.navigator, "language", {
      configurable: true,
      get: () => value,
    });
    Object.defineProperty(window.navigator, "languages", {
      configurable: true,
      get: () => [value],
    });
  }, language);
}

async function expectNoCriticalAxeViolations(page: Page): Promise<void> {
  const result = await new AxeBuilder({page}).analyze();
  expect(
    result.violations.filter(
      ({impact}) => impact === "serious" || impact === "critical",
    ),
  ).toHaveLength(0);
}
