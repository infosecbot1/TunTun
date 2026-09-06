import AxeBuilder from "@axe-core/playwright";
import {expect, test, type Page} from "@playwright/test";

import type {ManagementViews} from "../../apps/admin/src/app";
import type {OwnerSearchView} from "../../apps/admin/src/api/owner-console-client";
import {
  defaultOwnerCapabilities,
  installMockPasskeyLogin,
  mockAdminGet,
  mockAdminGetFailure,
} from "./admin-api-fixtures";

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

type Locale = keyof typeof labels;
type MatrixCase = {
  colorScheme: "dark" | "light";
  forcedColors: "active" | "none";
  height: number;
  locale: Locale;
  name: string;
  reducedMotion: "no-preference" | "reduce";
  textZoomPercent: 100 | 200;
  width: 320 | 1280;
};

const matrixCases = buildMatrixCases();

for (const environment of matrixCases) {
  test(`owner console is accessible in ${environment.name}`, async ({page}) => {
    test.slow();
    await configureEnvironment(page, environment);
    await installMockPasskeyLogin(page);
    await page.goto("/");
    await applyTextZoom(page, environment.textZoomPercent);

    await expect(page.locator("html")).toHaveAttribute("lang", environment.locale);
    await expect(
      page.getByRole("button", {name: labels[environment.locale].loginButton}),
    ).toBeVisible();
    await expectNoAxeViolations(page);

    await page
      .getByRole("button", {name: labels[environment.locale].loginButton})
      .click();
    await expect(
      page.getByRole("heading", {name: labels[environment.locale].ownerHeading}),
    ).toBeVisible();
    await expect(
      page.getByRole("searchbox", {
        name: /Search owner console|मालिक कंसोल खोजें/u,
      }),
    ).toBeVisible();
    await expectNoHorizontalPageOverflow(page);
    await expectKeyboardNavigationWorks(page, environment.locale);

    for (const route of routes) {
      await page.locator(`a[href="#/${route}"]`).click();
      await expect(page).toHaveURL(new RegExp(`#/${route}$`, "u"));
      await expect(
        page.getByRole("heading", {
          exact: true,
          name: labels[environment.locale].routeHeadings[route],
        }),
      ).toBeVisible();
      await expect(page.getByText(/Help:|सहायता:/u)).toBeVisible();
      await expectNoHorizontalPageOverflow(page);
      await expectNoAxeViolations(page);
    }
  });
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
  const confirmationInput = page.getByLabel(/Type/u);
  const restoreButton = page.getByRole("button", {
    name: "Verify passkey and restore",
  });
  const closeButton = page.getByRole("button", {name: "Close"});

  await expect(confirmationInput).toBeFocused();
  await confirmationInput.fill("backup-2026-08-27");
  await expect(restoreButton).toBeEnabled();
  await page.keyboard.press("Tab");
  await expect(restoreButton).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(closeButton).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(confirmationInput).toBeFocused();
  await page.keyboard.press("Shift+Tab");
  await expect(closeButton).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog", {name: "Confirm restore"})).toHaveCount(0);
  await expect(page.getByRole("button", {name: /Restore/u})).toBeFocused();
});

test("mixed English and Hindi owner search stays reachable at 320px with 200% zoom", async ({
  page,
}) => {
  await configureEnvironment(page, {
    colorScheme: "dark",
    forcedColors: "active",
    height: 900,
    locale: "hi",
    name: "mixed-script-narrow",
    reducedMotion: "reduce",
    textZoomPercent: 200,
    width: 320,
  });
  await installMockPasskeyLogin(page, {
    searchResults: (query) =>
      ({
        query,
        results: [
          {
            description: "Shared display projection",
            kind: "device",
            label: "Reachy कैमरा",
            result_id: "device:shared-display",
            target_route: "privacy-access",
          },
        ],
        truncated: false,
      }) satisfies OwnerSearchView,
  });
  await page.goto("/");
  await applyTextZoom(page, 200);
  await page.getByRole("button", {name: labels.hi.loginButton}).click();

  const searchBox = page.getByRole("searchbox", {
    name: /Search owner console|मालिक कंसोल खोजें/u,
  });
  await searchBox.fill("Reachy कैमरा");
  const resultButton = page.getByRole("button", {
    name: /Reachy कैमरा\s*Shared display projection/u,
  });

  await expect(resultButton).toBeVisible();
  await expectNoHorizontalPageOverflow(page);
  await expect(page.locator(".owner-workspace")).toContainText("Reachy कैमरा");
  await expect(page.locator(".owner-workspace")).toContainText(
    "Shared display projection",
  );
  await page.keyboard.press("Tab");
  await expect(resultButton).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/#\/privacy-access$/u);
  await expect(
    page.getByRole("heading", {exact: true, name: labels.hi.routeHeadings["privacy-access"]}),
  ).toBeVisible();
});

test("captures reference route states without private data", async ({page}) => {
  test.slow();
  const referenceStates: ReferenceState[] = [];
  await configureEnvironment(page, {
    colorScheme: "light",
    forcedColors: "none",
    height: 900,
    locale: "en",
    name: "reference-states",
    reducedMotion: "reduce",
    textZoomPercent: 100,
    width: 1280,
  });
  await installMockPasskeyLogin(page, {
    capabilities: defaultOwnerCapabilities({
      event_stream_paths: [],
      owner_search_available: true,
    }),
  });

  const releaseMemoryRead: {current: (() => void) | null} = {current: null};
  await page.route("**/api/v1/memories", async (route) => {
    await new Promise<void>((resolve) => {
      releaseMemoryRead.current = resolve;
    });
    await route.abort();
  });
  await mockAdminGet(page, "/api/v1/backups", {
    items: [],
    next_cursor: null,
  } satisfies ManagementViews["backups"]);
  await mockAdminGetFailure(page, "/api/v1/profiles");
  await mockAdminGet(page, "/api/v1/budget", staleBudgetView());
  await mockAdminGet(page, "/api/v1/providers", staleProviderListView());
  await mockAdminGet(page, "/api/v1/privacy", degradedPrivacyView());
  await mockAdminGet(page, "/api/v1/access", loopbackAccessView());
  await mockAdminGet(page, "/api/v1/approvals", pendingApprovalListView());

  await page.goto("/");
  await page.getByRole("button", {name: labels.en.loginButton}).click();
  await expect(page.getByRole("heading", {name: labels.en.ownerHeading})).toBeVisible();
  referenceStates.push(await captureReferenceState(page, "default"));

  await page.goto("/#/backups");
  await expect(page.getByText("No backups returned by Core.")).toBeVisible();
  referenceStates.push(await captureReferenceState(page, "empty"));

  await page.goto("/#/people-identity");
  await expect(page.getByText("Owner API unavailable")).toBeVisible();
  referenceStates.push(await captureReferenceState(page, "error"));

  await page.goto("/#/ai-budget");
  await expect(page.getByText("stale").first()).toBeVisible();
  referenceStates.push(await captureReferenceState(page, "stale"));

  await page.goto("/#/privacy-access");
  await expect(page.getByText("Shared display projection")).toBeVisible();
  await expect(page.getByText("unverified")).toBeVisible();
  referenceStates.push(await captureReferenceState(page, "degraded"));

  await page.goto("/#/privacy");
  await expect(
    page.getByRole("heading", {exact: true, name: "Privacy Shield active"}),
  ).toBeVisible();
  referenceStates.push(await captureReferenceState(page, "privacy-on"));

  await page.goto("/#/approvals");
  await expect(page.getByRole("button", {name: "Approve"})).toBeDisabled();
  await expect(page.getByText("Controls disabled until owner authority is fresh")).toBeVisible();
  referenceStates.push(await captureReferenceState(page, "authorization"));

  await page.goto("/#/memory");
  await expect(page.getByText("Loading owner API")).toBeVisible();
  referenceStates.push(await captureReferenceState(page, "loading"));
  releaseMemoryRead.current?.();
  await page.unroute("**/api/v1/memories");

  expect(JSON.stringify(referenceStates, null, 2)).toMatchSnapshot(
    "reference-owner-route-states.txt",
  );
});

type ReferenceState = {
  disabledButtons: string[];
  hash: string;
  id: string;
  mainHeading: string;
  routeLinkText: string;
  searchResultText: string;
  workspaceText: string;
};

function staleBudgetView(): ManagementViews["budget"] {
  return {
    generated_at: "2026-08-27T09:00:00Z",
    hard_limit_micros_sgd: 100_000_000,
    month_key: "2026-08",
    pricing_state: "stale",
    projected_micros_sgd: 89_000_000,
    provider_review_state: "stale",
    reserved_micros_sgd: 5_000_000,
    soft_limit_micros_sgd: 100_000_000,
    spent_micros_sgd: 80_000_000,
    state: "soft_warning",
    timezone: "Asia/Singapore",
    updated_at: "2026-08-27T09:01:00Z",
  };
}

function staleProviderListView(): ManagementViews["providers"] {
  return {
    providers: [
      {
        availability: "review_required",
        enabled: false,
        hard_limit: {
          currency: "USD",
          enforcement_status: "enforcing",
          interval: "provider_month",
          project_identity_state: "bound",
          runtime_admin_key_present: false,
          runtime_credential_kind: "project_service_account",
          threshold_micros_usd: 20_000_000,
        },
        pricing: {
          effective_at: "2026-08-27T00:00:00Z",
          expires_at: "2026-09-26T00:00:00Z",
          fx_source_sha256: null,
          fx_version: "sgd-usd-2026-08-27",
          price_source_sha256: null,
          pricing_version: "qwen-plus-2026-08-27",
          state: "stale",
        },
        provider: "qwen",
        review: {
          accepted: false,
          dashboard_sha256: null,
          expires_at: "2026-09-26T00:00:00Z",
          reviewed_at: "2026-08-27T00:00:00Z",
          source_sha256: null,
          state: "stale",
        },
        routes: [],
        updated_at: "2026-08-27T09:00:00Z",
      },
    ],
  };
}

function degradedPrivacyView(): ManagementViews["privacy"] {
  return {
    edge_acknowledged: true,
    local_authority_closed: true,
    missing_acknowledgements: ["outputs"],
    privacy_effects: [
      {
        acknowledged_at: "2026-08-27T09:00:02Z",
        authority_revoked_at: "2026-08-27T09:00:00Z",
        controller: "reachy_core",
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
        controller: "outputs",
        deadline_at: "2026-08-27T09:00:05Z",
        effect_id: "shared_display_projection",
        physically_verified_at: null,
        privacy_generation: 42,
        reason_code: "privacy_timeout",
        safe_message_id: "privacy.effect.shared_display_projection",
        state: "unverified",
        stop_requested_at: "2026-08-27T09:00:01Z",
      },
    ],
    state: "degraded_local_blocked",
    updated_at: "2026-08-27T09:00:03Z",
  };
}

function loopbackAccessView(): ManagementViews["access"] {
  return {
    access_mode: "loopback",
    lan_https: null,
    updated_at: "2026-08-27T09:00:00Z",
  };
}

function pendingApprovalListView(): ManagementViews["approvals"] {
  return {
    items: [
      {
        approval_id: "appr_visual_test_00001",
        consent_health: "ok",
        count_impact: "single",
        created_at: "2026-08-27T09:00:00Z",
        expires_at: "2026-08-27T10:00:00Z",
        kind: "sensitive_change",
        requires_step_up: true,
        reviewed_at: null,
        risk: "medium",
        sensitivity: "moderate",
        state: "pending",
        storage_impact: "low",
        summary: "Confirm a server-prepared privacy state change",
      },
    ],
    next_cursor: null,
  };
}

function buildMatrixCases(): MatrixCase[] {
  const cases: MatrixCase[] = [];
  for (const locale of ["en", "hi"] as const) {
    for (const colorScheme of ["light", "dark"] as const) {
      for (const viewport of [
        {height: 900, name: "wide", textZoomPercent: 100, width: 1280},
        {height: 900, name: "narrow-320-zoom200", textZoomPercent: 200, width: 320},
      ] as const) {
        for (const forcedColors of ["none", "active"] as const) {
          for (const reducedMotion of ["no-preference", "reduce"] as const) {
            cases.push({
              colorScheme,
              forcedColors,
              height: viewport.height,
              locale,
              name: `${locale}-${colorScheme}-${viewport.name}-${forcedColors}-${reducedMotion}`,
              reducedMotion,
              textZoomPercent: viewport.textZoomPercent,
              width: viewport.width,
            });
          }
        }
      }
    }
  }
  return cases;
}

async function configureEnvironment(
  page: Page,
  environment: MatrixCase,
): Promise<void> {
  await page.setViewportSize({
    height: environment.height,
    width: environment.width,
  });
  await page.emulateMedia({
    colorScheme: environment.colorScheme,
    forcedColors: environment.forcedColors,
    reducedMotion: environment.reducedMotion,
  });
  await setBrowserLanguage(page, environment.locale === "hi" ? "hi-IN" : "en-US");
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

async function captureReferenceState(
  page: Page,
  id: string,
): Promise<ReferenceState> {
  const state = await page.evaluate(() => {
    const normalize = (value: string | null | undefined): string =>
      (value ?? "").replace(/\s+/gu, " ").trim();
    const workspace = document.querySelector<HTMLElement>(".owner-workspace");
    const activeRoute = document.querySelector<HTMLElement>(
      ".route-button[aria-current='page']",
    );
    const disabledButtons = Array.from(
      document.querySelectorAll<HTMLButtonElement>(".owner-workspace button:disabled"),
    )
      .map((button) => normalize(button.textContent))
      .filter((text) => text.length > 0)
      .sort((left, right) => left.localeCompare(right, "en"));
    const searchResults = document.querySelector<HTMLElement>(
      "#owner-console-search-results",
    );
    return {
      disabledButtons,
      hash: window.location.hash,
      mainHeading: normalize(workspace?.querySelector(".owner-page h2")?.textContent),
      routeLinkText: normalize(activeRoute?.textContent),
      searchResultText: normalize(searchResults?.textContent),
      workspaceText: normalize(workspace?.textContent).slice(0, 900),
    };
  });
  return {id, ...state};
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
  await page
    .getByRole("searchbox", {name: /Search owner console|मालिक कंसोल खोजें/u})
    .fill(labels[locale].routeHeadings.privacy);
  await expect(page.locator("#owner-console-search-results")).toBeVisible();
}

async function expectNoHorizontalPageOverflow(page: Page): Promise<void> {
  const {offenders, overflow} = await page.evaluate(() => {
    const scrollWidth = Math.max(
      document.body.scrollWidth,
      document.documentElement.scrollWidth,
    );
    const overflowingElements = Array.from(document.querySelectorAll<HTMLElement>("*"))
      .map((element) => {
        const rect = element.getBoundingClientRect();
        const styles = window.getComputedStyle(element);
        return {
          className:
            typeof element.className === "string" ? element.className : "",
          display: styles.display,
          id: element.id,
          left: Math.round(rect.left),
          minWidth: styles.minWidth,
          overflowWrap: styles.overflowWrap,
          parentClassName:
            element.parentElement !== null &&
            typeof element.parentElement.className === "string"
              ? element.parentElement.className
              : "",
          right: Math.round(rect.right),
          tagName: element.tagName.toLocaleLowerCase(),
          text: element.textContent?.trim().slice(0, 48) ?? "",
          whiteSpace: styles.whiteSpace,
          width: Math.round(rect.width),
        };
      })
      .filter(({right, width}) => width > 0 && right > window.innerWidth + 1)
      .slice(0, 5);
    return {
      offenders: overflowingElements,
      overflow: scrollWidth - window.innerWidth,
    };
  });
  expect(overflow, JSON.stringify(offenders, null, 2)).toBeLessThanOrEqual(1);
}

async function expectNoAxeViolations(page: Page): Promise<void> {
  const result = await new AxeBuilder({page}).analyze();
  expect(result.violations).toHaveLength(0);
}
