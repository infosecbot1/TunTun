import {expect, type Page, type Route} from "@playwright/test";

import type {
  OwnerConsoleCapabilitiesView,
  OwnerSearchView,
  PasskeyListView,
  PrivacyView,
  SearchStatusView,
} from "../../apps/admin/src/api/owner-console-client";

export const mockLoopbackToken = `loopback-token-e2e-${"t".repeat(24)}`;

const initialProofNonce = `nonce-e2e-${"n".repeat(33)}`;
let proofNonceCounter = 0;

const readPaths = [
  "/api/v1/access",
  "/api/v1/approvals",
  "/api/v1/audit",
  "/api/v1/backups",
  "/api/v1/budget",
  "/api/v1/capabilities",
  "/api/v1/credentials/passkeys",
  "/api/v1/memories",
  "/api/v1/offline",
  "/api/v1/overview",
  "/api/v1/privacy",
  "/api/v1/profiles",
  "/api/v1/providers",
  "/api/v1/reachy",
  "/api/v1/search",
  "/api/v1/search/status",
] as const;

const mutationPaths = [
  "/api/v1/access",
  "/api/v1/approvals/{approval_id}/approve",
  "/api/v1/approvals/{approval_id}/reject",
  "/api/v1/audit/verify",
  "/api/v1/backups",
  "/api/v1/backups/{backup_id}/restore",
  "/api/v1/backups/{backup_id}/verify",
  "/api/v1/budget",
  "/api/v1/identity/enrollments",
  "/api/v1/memories/{memory_id}",
  "/api/v1/memories/{memory_id}/expire",
  "/api/v1/offline/prompts/test",
  "/api/v1/privacy/activate",
  "/api/v1/privacy/deactivate",
  "/api/v1/providers/{provider}",
  "/api/v1/providers/{provider}/review",
  "/api/v1/reachy/gestures/{gesture}/test",
] as const;

const privacyEffectIds = [
  "p1.conversation_capture",
  "p2.tuntun_home_dispatch",
  "p3.camera_outcomes",
  "p4.room_media_display",
  "p5.private_ai_desktop_robot",
  "p6.remote_plugin",
  "shared_display_projection",
] as const;

type PrivacyEffect = PrivacyView["privacy_effects"][number];

export function completePrivacyEffects(
  overrides: Partial<Record<PrivacyEffect["effect_id"], Partial<PrivacyEffect>>> = {},
): PrivacyView["privacy_effects"] {
  return privacyEffectIds.map((effectId) => ({
    acknowledged_at: "2026-08-27T09:00:02Z",
    authority_revoked_at: "2026-08-27T09:00:00Z",
    controller: "privacy_controller",
    deadline_at: "2026-08-27T09:00:05Z",
    physically_verified_at: "2026-08-27T09:00:03Z",
    privacy_generation: 42,
    reason_code: "privacy_shield",
    safe_message_id: `privacy.effect.${effectId}`,
    state: "physically_verified",
    stop_requested_at: "2026-08-27T09:00:01Z",
    ...overrides[effectId],
    effect_id: effectId,
  }));
}

type MockPasskeyLoginOptions = {
  capabilities?: Partial<OwnerConsoleCapabilitiesView>;
  passkeys?: PasskeyListView;
  searchResults?: (query: string) => OwnerSearchView;
  searchStatus?: SearchStatusView;
};

export function controlledSearchStatus(): SearchStatusView {
  return {
    actual_cost_micro_sgd: 1_000,
    citation_status: "validated",
    cloud_state: "ONLINE_ALLOWED",
    health: "healthy",
    latest_receipt_id: null,
    mode: {
      controlled_available: true,
      experimental_available: false,
      experimental_expires_at: null,
      pass_cap: 1,
      reason_code: "search_authorized",
      schema_version: "1.0",
      source_cap: 8,
      web_mode: "controlled",
    },
    observed_at: "2026-08-27T09:00:00Z",
    pricing_version: "openai-search-pricing-v1",
    provider_review_age_seconds: 60,
    provider_review_version: "openai-search-review-v1",
    reserved_cost_micro_sgd: 2_000,
    schema_version: "1.0",
    search_tool_version: "web-search-v1",
    valid_until: "2026-08-27T09:00:30Z",
  };
}

export function defaultOwnerCapabilities(
  overrides: Partial<OwnerConsoleCapabilitiesView> = {},
): OwnerConsoleCapabilitiesView {
  return {
    access_mode: "loopback",
    event_stream_paths: ["/api/v1/status/events"],
    feature_manifest_available: false,
    generated_at: "2026-08-27T09:00:00Z",
    lan_https_available: true,
    mutation_paths: [...mutationPaths],
    owner_search_available: true,
    read_paths: [...readPaths],
    ...overrides,
  };
}

export function freshDpopNonceHeaders(): Record<string, string> {
  proofNonceCounter += 1;
  return {"DPoP-Nonce": `nonce-e2e-${String(proofNonceCounter).padStart(33, "0")}`};
}

export async function mockAdminGet(
  page: Page,
  path: string,
  body: unknown,
): Promise<void> {
  await page.route(ownerApiPathPattern(path), async (route: Route) => {
    if (route.request().method() !== "GET") {
      await route.fallback();
      return;
    }
    await route.fulfill({
      body: canonicalJson(body),
      contentType: "application/json",
      headers: {"Cache-Control": "no-store", ...freshDpopNonceHeaders()},
      status: 200,
    });
  });
}

export async function mockAdminMutation(
  page: Page,
  method: "DELETE" | "PATCH" | "POST" | "PUT",
  path: string,
  body: unknown,
  status = 200,
): Promise<void> {
  await page.route(ownerApiPathPattern(path), async (route: Route) => {
    if (route.request().method() !== method) {
      await route.fallback();
      return;
    }
    await route.fulfill({
      body: canonicalJson(body),
      contentType: "application/json",
      headers: {"Cache-Control": "no-store", ...freshDpopNonceHeaders()},
      status,
    });
  });
}

export async function mockAdminGetFailure(
  page: Page,
  path: string,
  status = 503,
): Promise<void> {
  await page.route(ownerApiPathPattern(path), async (route: Route) => {
    if (route.request().method() !== "GET") {
      await route.fallback();
      return;
    }
    await route.fulfill({
      body: canonicalJson({code: "owner_api_unavailable"}),
      contentType: "application/json",
      headers: {"Cache-Control": "no-store", ...freshDpopNonceHeaders()},
      status,
    });
  });
}

export async function installMockPasskeyLogin(
  page: Page,
  options: MockPasskeyLoginOptions = {},
): Promise<void> {
  proofNonceCounter = 0;
  await page.addInitScript(() => {
    const bytes = (values: number[]) => new Uint8Array(values).buffer;
    Object.defineProperty(window.navigator, "credentials", {
      configurable: true,
      value: {
        async get() {
          return {
            rawId: bytes([1, 2, 3, 4]),
            response: {
              authenticatorData: bytes([5, 6, 7, 8]),
              clientDataJSON: bytes([9, 10, 11, 12]),
              signature: bytes([13, 14, 15, 16]),
              userHandle: null,
            },
            type: "public-key",
          };
        },
      },
    });
  });
  await page.route("**/api/v1/auth/login/passkey/options", async (route) => {
    await route.fulfill({
      body: canonicalJson({
        expires_at: "2026-08-27T09:05:00Z",
        public_key_options_json_b64: base64Url(
          JSON.stringify({
            allowCredentials: [{id: "AQIDBA", type: "public-key"}],
            challenge: "BQYHCA",
            rpId: "127.0.0.1",
            timeout: 60_000,
            userVerification: "required",
          }),
        ),
      }),
      contentType: "application/json",
      headers: {"Cache-Control": "no-store"},
      status: 200,
    });
  });
  await page.route("**/api/v1/auth/login/passkey/verify", async (route) => {
    const body = route.request().postDataJSON() as Record<string, unknown>;
    expect(JSON.stringify(body)).not.toMatch(
      /action_binding|policy_version|parameter_commitment/,
    );
    expect(typeof body.proof_public_key_p256_jwk_b64).toBe("string");
    await route.fulfill({
      body: canonicalJson({
        absolute_expires_at: "2026-08-27T10:00:00Z",
        access_mode: "loopback",
        csrf_token: null,
        idle_expires_at: "2026-08-27T09:30:00Z",
        loopback_token: mockLoopbackToken,
        proof_nonce: initialProofNonce,
      }),
      contentType: "application/json",
      headers: {"Cache-Control": "no-store"},
      status: 200,
    });
  });
  await mockAdminGet(page, "/api/v1/overview", {
    active_profile_count: 0,
    consent_health: "ok",
    generated_at: "2026-08-27T09:00:00Z",
    pending_operation_count: 0,
    profile_count: 0,
  });
  await mockAdminGet(page, "/api/v1/capabilities", {
    ...defaultOwnerCapabilities(options.capabilities),
  });
  await mockAdminGet(
    page,
    "/api/v1/credentials/passkeys",
    options.passkeys ?? {passkeys: []},
  );
  await mockAdminGet(
    page,
    "/api/v1/search/status",
    options.searchStatus ?? controlledSearchStatus(),
  );
  await page.route("**/api/v1/search?*", async (route) => {
    if (route.request().method() !== "GET") {
      await route.fallback();
      return;
    }
    const url = new URL(route.request().url());
    const query = url.searchParams.get("query") ?? "";
    const body =
      options.searchResults?.(query) ??
      ({
        query,
        results: [],
        truncated: false,
      } satisfies OwnerSearchView);
    await route.fulfill({
      body: canonicalJson(body),
      contentType: "application/json",
      headers: {"Cache-Control": "no-store", ...freshDpopNonceHeaders()},
      status: 200,
    });
  });
  await page.route("**/api/v1/status/events", async (route) => {
    const headers = route.request().headers();
    expect(headers.authorization).toBe(`Tuntun ${mockLoopbackToken}`);
    expect(headers.dpop).toBeTruthy();
    await route.fulfill({
      body: `data: ${canonicalJson({
        event_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588b",
        kind: "overview_changed",
        occurred_at: "2026-08-27T09:00:00Z",
        profile_class: null,
        profile_id: null,
        sequence: 1,
        summary: "Status stream connected",
      })}\n\n`,
      headers: {
        "Cache-Control": "no-store",
        "Content-Type": "text/event-stream",
        ...freshDpopNonceHeaders(),
      },
      status: 200,
    });
  });
}

export async function loginWithMockPasskey(
  page: Page,
  options: MockPasskeyLoginOptions = {},
): Promise<void> {
  await installMockPasskeyLogin(page, options);
  await page.goto("/");
  await page.getByRole("button", {name: "Use owner passkey"}).click();
  await expect(page.getByRole("heading", {name: "Tuntun owner console"})).toBeVisible();
}

function base64Url(value: string): string {
  return btoa(value)
    .replaceAll("+", "-")
    .replaceAll("/", "_")
    .replace(/=+$/u, "");
}

function ownerApiPathPattern(path: string): RegExp {
  return new RegExp(`${escapeRegExp(path)}(?:\\?.*)?$`, "u");
}

function escapeRegExp(value: string): string {
  return value.replace(/[.*+?^${}()|[\]\\]/gu, "\\$&");
}

function canonicalJson(value: unknown): string {
  if (
    value === null ||
    typeof value === "boolean" ||
    typeof value === "number" ||
    typeof value === "string"
  ) {
    return JSON.stringify(value);
  }
  if (Array.isArray(value)) {
    return `[${value.map((item) => canonicalJson(item)).join(",")}]`;
  }
  if (typeof value === "object" && value !== null) {
    const record = value as Record<string, unknown>;
    return `{${Object.keys(record)
      .sort()
      .map((key) => `${JSON.stringify(key)}:${canonicalJson(record[key])}`)
      .join(",")}}`;
  }
  throw new TypeError("test fixture must be JSON");
}
