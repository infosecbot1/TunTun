import {expect, type Page, type Route} from "@playwright/test";

export const mockLoopbackToken = `loopback-token-e2e-${"t".repeat(24)}`;

const initialProofNonce = `nonce-e2e-${"n".repeat(33)}`;
let proofNonceCounter = 0;

export function freshDpopNonceHeaders(): Record<string, string> {
  proofNonceCounter += 1;
  return {"DPoP-Nonce": `nonce-e2e-${String(proofNonceCounter).padStart(33, "0")}`};
}

export async function mockAdminGet(
  page: Page,
  path: string,
  body: unknown,
): Promise<void> {
  await page.route(`**${path}`, async (route: Route) => {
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
  await page.route(`**${path}`, async (route: Route) => {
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

export async function installMockPasskeyLogin(page: Page): Promise<void> {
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

export async function loginWithMockPasskey(page: Page): Promise<void> {
  await installMockPasskeyLogin(page);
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
