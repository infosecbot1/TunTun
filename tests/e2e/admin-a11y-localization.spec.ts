import AxeBuilder from "@axe-core/playwright";
import {expect, test, type Page} from "@playwright/test";

import {installMockPasskeyLogin, mockAdminGet} from "./admin-api-fixtures";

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

const environments = [
  {
    colorScheme: "light",
    forcedColors: "none",
    height: 900,
    name: "desktop-light",
    reducedMotion: "no-preference",
    textZoomPercent: 100,
    width: 1280,
  },
  {
    colorScheme: "dark",
    forcedColors: "none",
    height: 900,
    name: "desktop-dark-reduced-motion",
    reducedMotion: "reduce",
    textZoomPercent: 100,
    width: 1280,
  },
  {
    colorScheme: "light",
    forcedColors: "active",
    height: 844,
    name: "mobile-high-contrast",
    reducedMotion: "no-preference",
    textZoomPercent: 100,
    width: 390,
  },
  {
    colorScheme: "dark",
    forcedColors: "active",
    height: 900,
    name: "minimum-320-zoom200",
    reducedMotion: "reduce",
    textZoomPercent: 200,
    width: 320,
  },
] as const;

for (const locale of ["en", "hi"] as const) {
  for (const environment of environments) {
    test(`owner console is accessible in ${locale} at ${environment.name}`, async ({
      page,
    }) => {
      await page.setViewportSize({height: environment.height, width: environment.width});
      await page.emulateMedia({
        colorScheme: environment.colorScheme,
        forcedColors: environment.forcedColors,
        reducedMotion: environment.reducedMotion,
      });
      await setBrowserLanguage(page, locale === "hi" ? "hi-IN" : "en-US");
      await installMockPasskeyLogin(page);
      await page.goto("/");
      await applyTextZoom(page, environment.textZoomPercent);

      await expect(page.locator("html")).toHaveAttribute("lang", locale);
      await expect(
        page.getByRole("button", {name: labels[locale].loginButton}),
      ).toBeVisible();
      await expectNoAxeViolations(page);

      await page.getByRole("button", {name: labels[locale].loginButton}).click();
      await expect(
        page.getByRole("heading", {name: labels[locale].ownerHeading}),
      ).toBeVisible();
      await expect(page.getByRole("searchbox", {name: /Search owner console|मालिक कंसोल खोजें/u})).toBeVisible();
      await expectNoHorizontalPageOverflow(page);
      await expectKeyboardNavigationWorks(page, locale);

      for (const route of routes) {
        await page.locator(`a[href="#/${route}"]`).click();
        await expect(page).toHaveURL(new RegExp(`#/${route}$`, "u"));
        await expect(
          page.getByRole("heading", {
            exact: true,
            name: labels[locale].routeHeadings[route],
          }),
        ).toBeVisible();
        await expect(page.getByText(new RegExp(`Help:|सहायता:`, "u"))).toBeVisible();
        await expectNoHorizontalPageOverflow(page);
        await expectNoAxeViolations(page);
      }
    });
  }
}

test("prepared-action dialog traps focus and restores it after Escape", async ({page}) => {
  await installMockPasskeyLogin(page);
  await mockAdminGet(page, "/api/v1/backups", {
    items: [
      {
        backup_handle: "backh_v1_backup_0001",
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
  });
  await page.goto("/");
  await page.getByRole("button", {name: labels.en.loginButton}).click();
  await page.getByRole("link", {name: "Backups"}).click();
  await page.getByRole("button", {name: /Restore/u}).focus();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("dialog", {name: "Confirm restore"})).toBeVisible();
  await expect(page.getByLabel(/Type/u)).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(page.getByRole("button", {name: "Verify passkey and restore"})).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog", {name: "Confirm restore"})).toHaveCount(0);
  await expect(page.getByRole("button", {name: /Restore/u})).toBeFocused();
});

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

async function applyTextZoom(page: Page, zoomPercent: number): Promise<void> {
  if (zoomPercent === 100) return;
  await page.addStyleTag({
    content: `html { font-size: ${zoomPercent}%; }`,
  });
}

async function expectKeyboardNavigationWorks(page: Page, locale: keyof typeof labels): Promise<void> {
  await page.keyboard.press("Tab");
  await expect(page.locator(".skip-link")).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(page.getByRole("combobox", {name: /Language|भाषा/u})).toBeFocused();
  await page.getByRole("searchbox", {name: /Search owner console|मालिक कंसोल खोजें/u}).fill(
    labels[locale].routeHeadings.privacy,
  );
  await expect(page.getByRole("link", {name: labels[locale].routeHeadings.privacy})).toBeVisible();
}

async function expectNoHorizontalPageOverflow(page: Page): Promise<void> {
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect(overflow).toBeLessThanOrEqual(1);
}

async function expectNoAxeViolations(page: Page): Promise<void> {
  const result = await new AxeBuilder({page}).analyze();
  expect(result.violations).toHaveLength(0);
}
