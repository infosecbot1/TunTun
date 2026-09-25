import {afterEach, describe, expect, it, vi} from "vitest";

import {TuntunClient, type LoopbackProofInput} from "./client";
import type {components} from "./generated/admin-v1";
import {
  createAdminApiClient,
  type FetchLike,
  type LoopbackSessionView,
} from "./owner-console-client";

const token = "t".repeat(43);
const csrfToken = "c".repeat(43);
const initialNonce = "n".repeat(43);
const secondNonce = "o".repeat(43);
const thirdNonce = "p".repeat(43);
const fourthNonce = "q".repeat(43);
const fifthNonce = "r".repeat(43);
const backupCursor = `curh_v1_${"A".repeat(116)}`;
type AuthorizedBodyMemoryView = Omit<
  components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryBodyView"],
  "$defs"
>;

function deferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((resolvePromise, rejectPromise) => {
    resolve = resolvePromise;
    reject = rejectPromise;
  });
  return {promise, reject, resolve};
}

function backupSummary(overrides: Record<string, unknown> = {}) {
  return {
    backup_handle: "backh_v1_backup_0001",
    chunk_count_band: "few",
    completed_at: "2026-09-20T09:03:00Z",
    confirmation_label: "backup-2026-09-20",
    created_at: "2026-09-20T09:00:00Z",
    expires_at: null,
    integrity_state: "not_verified",
    manifest_hash_hex: null,
    size_band: "small",
    state: "available",
    ...overrides,
  };
}

function memorySummary(overrides: Record<string, unknown> = {}) {
  return {
    consent_health: {next_review_at: null, state: "current"},
    count_impact: {pending_lifecycle_actions: 0, related_count_band: "single"},
    created_at: "2026-08-27T09:00:00Z",
    expires_at: null,
    kind: "semantic",
    memory_handle: "memh_v1_memory_0001",
    projection_kind: "opaque_admin",
    review_at: null,
    sensitivity_band: "personal",
    state: "active",
    storage_impact: {pending_erasure: false, storage_band: "low"},
    ...overrides,
  };
}

function authorizedBodyMemory(): AuthorizedBodyMemoryView {
  return {
    audience: "subject_private",
    consent_health: {next_review_at: null, state: "current"},
    content: {
      kind: "semantic",
      object: "mangoes",
      predicate: "likes",
      subject: "speaker",
    },
    count_impact: {pending_lifecycle_actions: 0, related_count_band: "single"},
    created_at: "2026-08-27T09:00:00Z",
    expires_at: null,
    kind: "semantic",
    memory_handle: "memh_v1_memory_body_0001",
    projection_kind: "authorized_body",
    review_at: null,
    sensitivity: "personal",
    state: "active",
    storage_impact: {pending_erasure: false, storage_band: "low"},
  };
}

function jsonResponse(status: number, value: unknown, nonce?: string): Response {
  return new Response(canonicalJson(value), {
    status,
    headers: {
      "Cache-Control": "no-store",
      "Content-Type": "application/json",
      ...(nonce === undefined ? {} : {"DPoP-Nonce": nonce}),
    },
  });
}

function canonicalJson(value: unknown): string {
  if (value === null || typeof value === "boolean" || typeof value === "number" || typeof value === "string") {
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

function overviewFixture(overrides: Record<string, unknown> = {}) {
  return {
    active_profile_count: 1,
    consent_health: "ok",
    generated_at: "2026-09-21T08:00:00Z",
    pending_operation_count: 0,
    profile_count: 1,
    ...overrides,
  };
}

function session(marker = "t"): LoopbackSessionView {
  return {
    absolute_expires_at: "2026-08-27T10:00:00Z",
    access_mode: "loopback",
    csrf_token: null,
    idle_expires_at: "2026-08-27T09:30:00Z",
    loopback_token: marker.repeat(43),
    proof_nonce: initialNonce,
  };
}

function searchStatusFixture() {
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

function reachyStatusFixture(overrides: Record<string, unknown> = {}) {
  return {
    authenticated_session_available: true,
    gesture_tests: [{display_text: "Nod once.", gesture: "nod"}],
    observed_at: "2026-09-21T04:30:00Z",
    privacy_closed: false,
    state: "ready",
    transport_configured: true,
    transport_ready: true,
    ...overrides,
  };
}

function offlineStatusFixture(overrides: Record<string, unknown> = {}) {
  const prompt_tests = ([
    ["guest_cloud_stt", "STT"],
    ["guest_cloud_reasoning", "reasoning"],
    ["guest_cloud_tts", "TTS"],
  ] as const).flatMap(([prompt_id, label]) => ([
    ["en", ""], ["hi", " Hindi"], ["hinglish", " Hinglish"],
  ] as const).map(([language, languageLabel]) => ({
    prompt_id, language, catalog_version: "guest-1",
    display_text: `Cloud ${label}${languageLabel} consent prompt.`,
  })));
  return {
    state: "ready", initialization_state: "ready", offline_asr_available: true,
    privacy_closed: false, prompt_catalog_version: "guest-1", prompt_tests,
    asr_observed_at: "2026-09-21T04:30:00Z", observed_at: "2026-09-21T04:31:00Z",
    ...overrides,
  };
}

const reachyStates = [
  "not_configured",
  "ready",
  "privacy_blocked",
  "unavailable",
  "degraded",
] as const;

function truthfulReachyStatusFixtures() {
  return [
    reachyStatusFixture({
      authenticated_session_available: null,
      privacy_closed: null,
      state: "not_configured",
      transport_configured: false,
      transport_ready: null,
    }),
    reachyStatusFixture({
      authenticated_session_available: null,
      privacy_closed: false,
      state: "not_configured",
      transport_configured: false,
      transport_ready: null,
    }),
    reachyStatusFixture({
      authenticated_session_available: null,
      privacy_closed: true,
      state: "not_configured",
      transport_configured: false,
      transport_ready: null,
    }),
    reachyStatusFixture({
      authenticated_session_available: null,
      privacy_closed: null,
      state: "degraded",
      transport_ready: false,
    }),
    reachyStatusFixture({
      authenticated_session_available: false,
      privacy_closed: true,
      state: "degraded",
      transport_ready: false,
    }),
    reachyStatusFixture({
      authenticated_session_available: true,
      privacy_closed: false,
      state: "degraded",
      transport_ready: false,
    }),
    reachyStatusFixture({
      authenticated_session_available: null,
      privacy_closed: null,
      state: "unavailable",
      transport_ready: null,
    }),
    reachyStatusFixture({
      authenticated_session_available: true,
      privacy_closed: true,
      state: "unavailable",
      transport_ready: null,
    }),
    reachyStatusFixture({
      authenticated_session_available: false,
      privacy_closed: false,
      state: "unavailable",
    }),
    reachyStatusFixture({
      authenticated_session_available: null,
      privacy_closed: true,
      state: "unavailable",
    }),
    reachyStatusFixture({
      authenticated_session_available: true,
      privacy_closed: null,
      state: "unavailable",
    }),
    reachyStatusFixture({privacy_closed: true, state: "privacy_blocked"}),
    reachyStatusFixture(),
  ];
}

function providerListFixture() {
  const review = {
    dashboard_sha256: "b".repeat(64),
    expires_at: "2026-12-19T08:00:00.123456Z",
    hard_limit_micros_usd: 100_000_000,
    reviewed_at: "2026-09-20T08:00:00.123456Z",
    source_sha256: "a".repeat(64),
    state: "current",
  };
  const price = (source: string) => ({
    effective_at: "2026-09-20T08:00:00Z",
    expires_at: "2026-10-21T08:00:00Z",
    pricing_version: "मूल्य-価格-2026-09-21",
    source_sha256: source.repeat(64),
    state: "current",
  });
  const activation = {
    expires_at: "2026-09-21T09:00:00Z",
    issued_at: "2026-09-21T07:00:00Z",
    state: "current",
  };
  return {
    fx: {
      effective_at: "2026-09-20T08:00:00Z",
      expires_at: "2026-09-22T08:00:00Z",
      fx_version: "मास-汇率-2026-09-21",
      micros_sgd_per_usd: 1_350_000,
      source_sha256: "f".repeat(64),
      state: "current",
    },
    generated_at: "2026-09-21T08:00:00Z",
    providers: [{
      availability: "ready",
      configuration_enabled: null,
      provider: "openai",
      review,
      routes: [
        {
          activation,
          availability: "ready",
          category: "stt",
          model: "gpt-transcribe",
          pricing: price("c"),
          purpose: "cloud_stt",
          review_state: "current",
        },
        {
          activation: {expires_at: null, issued_at: null, state: "not_required"},
          availability: "ready",
          category: "llm",
          model: "gpt-5.6-sol",
          pricing: price("d"),
          purpose: "cloud_reasoning",
          review_state: "current",
        },
        {
          activation,
          availability: "ready",
          category: "tts",
          model: "tts-1",
          pricing: price("e"),
          purpose: "cloud_tts",
          review_state: "current",
        },
      ],
      toggle_supported: false,
      updated_at: null,
    }],
    runtime_identity_observed_at: "2026-09-21T07:59:59Z",
  };
}

function budgetFixture() {
  return {
    accounting_state: "recorded",
    freeze: {reason_code: null, recorded_at: null, state: "none"},
    generated_at: "2026-09-21T08:00:00Z",
    hard_limit_micros_sgd: 150_000_000,
    month_key: "2026-09",
    pricing_state: "current",
    projected_micros_sgd: 50_000_000,
    provider_review_state: "current",
    reserved_micros_sgd: 10_000_000,
    soft_limit_micros_sgd: 100_000_000,
    spent_micros_sgd: 40_000_000,
    state: "ok",
    timezone: "Asia/Singapore",
    updated_at: null,
  };
}

function lanSession(): LoopbackSessionView {
  return {
    absolute_expires_at: "2026-08-27T10:00:00Z",
    access_mode: "lan_https",
    csrf_token: csrfToken,
    idle_expires_at: "2026-08-27T09:30:00Z",
    loopback_token: null,
    proof_nonce: null,
  };
}

function passkeyOptions() {
  return {
    expires_at: "2026-08-27T09:05:00Z",
    public_key_options_json_b64: btoa(
      JSON.stringify({
        allowCredentials: [{id: "AQIDBA", type: "public-key"}],
        challenge: "BQYHCA",
        rpId: "127.0.0.1",
        userVerification: "required",
      }),
    )
      .replaceAll("+", "-")
      .replaceAll("/", "_")
      .replace(/=+$/u, ""),
  };
}

function credential(): PublicKeyCredential {
  const bytes = (values: number[]) => new Uint8Array(values).buffer;
  return {
    rawId: bytes([1, 2, 3, 4]),
    response: {
      authenticatorData: bytes([5, 6, 7, 8]),
      clientDataJSON: bytes([9, 10, 11, 12]),
      signature: bytes([13, 14, 15, 16]),
      userHandle: null,
    },
    type: "public-key",
  } as unknown as PublicKeyCredential;
}

afterEach(() => {
  vi.restoreAllMocks();
  localStorage.clear();
  sessionStorage.clear();
});

describe("owner console browser client", () => {
  it("uses secure same-origin cookie and CSRF transport for commissioned LAN HTTPS sessions", async () => {
    const calls: Array<Readonly<{url: string; init: RequestInit | undefined}>> = [];
    const signProof = vi.fn(async () => "proof.signature");
    const fetchImpl: FetchLike = vi.fn(async (input, init) => {
      const url = String(input);
      calls.push({url, init});
      if (url === "https://192.168.1.25:8443/api/v1/overview") {
        return jsonResponse(
          200,
          {
            active_profile_count: 0,
            consent_health: "ok",
            generated_at: "2026-08-27T09:00:00Z",
            pending_operation_count: 0,
            profile_count: 0,
          },
          secondNonce,
        );
      }
      throw new Error(`unexpected URL ${url}`);
    });

    const client = createAdminApiClient({
      baseOrigin: "https://192.168.1.25:8443",
      fetch: fetchImpl,
      initialSession: lanSession(),
      signProof,
    });

    await expect(client.read("overview")).resolves.toEqual({
      active_profile_count: 0,
      consent_health: "ok",
      generated_at: "2026-08-27T09:00:00Z",
      pending_operation_count: 0,
      profile_count: 0,
    });
    const headers = new Headers(calls[0].init?.headers);
    expect(calls[0].init).toEqual(
      expect.objectContaining({
        cache: "no-store",
        credentials: "include",
        redirect: "error",
        referrerPolicy: "no-referrer",
      }),
    );
    expect(headers.get("X-CSRF-Token")).toBe(csrfToken);
    expect(headers.get("Authorization")).toBeNull();
    expect(headers.get("DPoP")).toBeNull();
    expect(signProof).not.toHaveBeenCalled();
  });

  it("logs in with fixed generated passkey routes and keeps credentials in memory", async () => {
    Object.defineProperty(window, "location", {
      configurable: true,
      value: new URL("http://127.0.0.1:4173/"),
    });
    Object.defineProperty(window.navigator, "credentials", {
      configurable: true,
      value: {get: vi.fn().mockResolvedValue(credential())},
    });
    const calls: Array<Readonly<{url: string; init: RequestInit | undefined}>> = [];
    const fetchImpl: FetchLike = vi.fn(async (input, init) => {
      const url = String(input);
      calls.push({url, init});
      if (url.endsWith("/api/v1/auth/login/passkey/options")) {
        return jsonResponse(200, passkeyOptions());
      }
      if (url.endsWith("/api/v1/auth/login/passkey/verify")) {
        return jsonResponse(200, session());
      }
      if (url.endsWith("/api/v1/overview")) {
        return jsonResponse(
          200,
          {
            active_profile_count: 0,
            consent_health: "ok",
            generated_at: "2026-08-27T09:00:00Z",
            pending_operation_count: 0,
            profile_count: 0,
          },
          secondNonce,
        );
      }
      throw new Error(`unexpected URL ${url}`);
    });
    vi.spyOn(globalThis, "fetch").mockImplementation(fetchImpl);
    const client = createAdminApiClient({
      baseOrigin: "http://127.0.0.1:4173",
      signProof: async () => "proof.signature",
    });

    await client.loginWithPasskey();
    await client.read("overview");

    expect(calls.map(({url}) => new URL(url, window.location.origin).pathname)).toEqual([
      "/api/v1/auth/login/passkey/options",
      "/api/v1/auth/login/passkey/verify",
      "/api/v1/overview",
    ]);
    expect(calls[0].init).toEqual(
      expect.objectContaining({
        cache: "no-store",
        credentials: "omit",
        redirect: "error",
        referrerPolicy: "no-referrer",
      }),
    );
    expect(new Headers(calls[2].init?.headers).get("Authorization")).toBe(
      `Tuntun ${token}`,
    );
    expect(new Headers(calls[2].init?.headers).get("DPoP")).toBe("proof.signature");
    expect(localStorage.length).toBe(0);
    expect(sessionStorage.length).toBe(0);
  });

  it("keeps a newer same-facade login when an older verification completes late", async () => {
    Object.defineProperty(window.navigator, "credentials", {
      configurable: true,
      value: {get: vi.fn().mockResolvedValue(credential())},
    });
    const oldVerification = deferred<Response>();
    const oldVerificationDispatched = deferred<void>();
    const authorizationHeaders: string[] = [];
    let verificationCount = 0;
    const fetchImpl: FetchLike = vi.fn(async (input, init) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/login/passkey/options")) {
        return jsonResponse(200, passkeyOptions());
      }
      if (url.endsWith("/api/v1/auth/login/passkey/verify")) {
        verificationCount += 1;
        if (verificationCount === 1) {
          oldVerificationDispatched.resolve();
          return oldVerification.promise;
        }
        return jsonResponse(200, session("u"));
      }
      if (url.endsWith("/api/v1/overview")) {
        authorizationHeaders.push(
          new Headers(init?.headers).get("Authorization") ?? "",
        );
        return jsonResponse(
          200,
          {
            active_profile_count: 0,
            consent_health: "ok",
            generated_at: "2026-08-27T09:00:00Z",
            pending_operation_count: 0,
            profile_count: 0,
          },
          secondNonce,
        );
      }
      throw new Error(`unexpected URL ${url}`);
    });
    const client = createAdminApiClient({
      baseOrigin: "http://127.0.0.1:4173",
      fetch: fetchImpl,
      signProof: async () => "proof.signature",
    });
    const revisions: number[] = [];
    client.subscribeSessionChanges((revision) => revisions.push(revision));

    const oldLogin = client.loginWithPasskey();
    await oldVerificationDispatched.promise;
    await client.loginWithPasskey();
    oldVerification.resolve(jsonResponse(200, session()));
    await oldLogin;
    await client.read("overview");

    expect(client.isAuthenticated()).toBe(true);
    expect(client.sessionRevision()).toBe(1);
    expect(revisions).toEqual([1]);
    expect(authorizationHeaders).toEqual([`Tuntun ${"u".repeat(43)}`]);
  });

  it("stops a signed-out login before the credential prompt after clearSession", async () => {
    const credentialsGet = vi.fn().mockResolvedValue(credential());
    Object.defineProperty(window.navigator, "credentials", {
      configurable: true,
      value: {get: credentialsGet},
    });
    const optionsResponse = deferred<Response>();
    const optionsDispatched = deferred<void>();
    const fetchImpl: FetchLike = vi.fn(async (input) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/login/passkey/options")) {
        optionsDispatched.resolve();
        return optionsResponse.promise;
      }
      throw new Error(`unexpected URL ${url}`);
    });
    const client = createAdminApiClient({
      baseOrigin: "http://127.0.0.1:4173",
      fetch: fetchImpl,
      signProof: async () => "proof.signature",
    });

    const login = client.loginWithPasskey();
    await optionsDispatched.promise;
    client.clearSession();
    optionsResponse.resolve(jsonResponse(200, passkeyOptions()));
    await login;

    expect(credentialsGet).not.toHaveBeenCalled();
    expect(fetchImpl).toHaveBeenCalledOnce();
    expect(client.isAuthenticated()).toBe(false);
    expect(client.sessionRevision()).toBe(0);
  });

  it("does not install a pending signed-out login after logout is invoked", async () => {
    Object.defineProperty(window.navigator, "credentials", {
      configurable: true,
      value: {get: vi.fn().mockResolvedValue(credential())},
    });
    const verification = deferred<Response>();
    const verificationDispatched = deferred<void>();
    const fetchImpl: FetchLike = vi.fn(async (input) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/login/passkey/options")) {
        return jsonResponse(200, passkeyOptions());
      }
      if (url.endsWith("/api/v1/auth/login/passkey/verify")) {
        verificationDispatched.resolve();
        return verification.promise;
      }
      throw new Error(`unexpected URL ${url}`);
    });
    const client = createAdminApiClient({
      baseOrigin: "http://127.0.0.1:4173",
      fetch: fetchImpl,
      signProof: async () => "proof.signature",
    });

    const login = client.loginWithPasskey();
    await verificationDispatched.promise;
    await client.logout();
    verification.resolve(jsonResponse(200, session()));
    await login;

    expect(client.isAuthenticated()).toBe(false);
    expect(client.sessionRevision()).toBe(0);
  });

  it.each(["login_first", "logout_first"] as const)(
    "lets a login started after logout survive when %s completes first",
    async (completionOrder) => {
      Object.defineProperty(window.navigator, "credentials", {
        configurable: true,
        value: {get: vi.fn().mockResolvedValue(credential())},
      });
      const logoutResponse = deferred<Response>();
      const logoutDispatched = deferred<void>();
      const verification = deferred<Response>();
      const verificationDispatched = deferred<void>();
      const fetchImpl: FetchLike = vi.fn(async (input) => {
        const url = String(input);
        if (url.endsWith("/api/v1/auth/logout")) {
          logoutDispatched.resolve();
          return logoutResponse.promise;
        }
        if (url.endsWith("/api/v1/auth/login/passkey/options")) {
          return jsonResponse(200, passkeyOptions());
        }
        if (url.endsWith("/api/v1/auth/login/passkey/verify")) {
          verificationDispatched.resolve();
          return verification.promise;
        }
        throw new Error(`unexpected URL ${url}`);
      });
      const client = createAdminApiClient({
        baseOrigin: "http://127.0.0.1:4173",
        fetch: fetchImpl,
        initialSession: session(),
        signProof: async () => "proof.signature",
      });

      const logout = client.logout();
      await logoutDispatched.promise;
      const login = client.loginWithPasskey();
      await verificationDispatched.promise;
      const resolveLogout = () =>
        logoutResponse.resolve(
          new Response(null, {
            status: 204,
            headers: {"Cache-Control": "no-store", "DPoP-Nonce": secondNonce},
          }),
        );
      const resolveLogin = () =>
        verification.resolve(jsonResponse(200, session("u")));
      if (completionOrder === "login_first") {
        resolveLogin();
        await login;
        expect(client.isAuthenticated()).toBe(true);
        resolveLogout();
        await logout;
      } else {
        resolveLogout();
        await logout;
        expect(client.isAuthenticated()).toBe(false);
        resolveLogin();
        await login;
      }

      expect(client.isAuthenticated()).toBe(true);
    },
  );

  it("cancels public login JSON before buffering beyond the byte cap", async () => {
    Object.defineProperty(window, "location", {
      configurable: true,
      value: new URL("http://127.0.0.1:4173/"),
    });
    const encoder = new TextEncoder();
    let wasCancelled = false;
    let pulls = 0;
    const oversizedBody = new ReadableStream<Uint8Array>({
      cancel() {
        wasCancelled = true;
      },
      pull(controller) {
        pulls += 1;
        controller.enqueue(encoder.encode("x".repeat(4096)));
        if (pulls > 70) controller.close();
      },
    });
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(oversizedBody, {
        status: 200,
        headers: {"Content-Type": "application/json"},
      }),
    );
    const client = createAdminApiClient({
      baseOrigin: "http://127.0.0.1:4173",
      signProof: async () => "proof.signature",
    });

    await expect(client.loginWithPasskey()).rejects.toThrow(
      "browser JSON size invalid",
    );
    expect(wasCancelled).toBe(true);
    expect(pulls).toBeLessThan(70);
  });

  it("posts generated PIN step-up proof to the prepared mutation PIN route", async () => {
    Object.defineProperty(window, "location", {
      configurable: true,
      value: new URL("http://127.0.0.1:4173/"),
    });
    const calls: Array<Readonly<{url: string; init: RequestInit | undefined}>> = [];
    const fetchImpl: FetchLike = vi.fn(async (input, init) => {
      const url = String(input);
      calls.push({url, init});
      if (url.endsWith("/api/v1/auth/step-up/pin")) {
        return jsonResponse(
          200,
          {step_up_grant_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588d"},
          secondNonce,
        );
      }
      throw new Error(`unexpected URL ${url}`);
    });
    const options = {
      baseOrigin: "http://127.0.0.1:4173",
      fetch: fetchImpl,
      initialSession: session(),
      signProof: async () => "proof.signature",
      stepUpPin: async () => "123456",
    } as Parameters<typeof createAdminApiClient>[0] & {
      stepUpPin: () => Promise<string>;
    };
    const client = createAdminApiClient(options);

    await expect(
      client.completeStepUp({
        code: "step_up_required",
        display_text: "Enter the server-prepared PIN.",
        idempotency_key: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588b",
        prepared_mutation_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588c",
        required_assurance: "pin_verified",
      }),
    ).resolves.toBe("018f6d41-7b0d-7bb7-8c2a-64e7cbf2588d");
    expect(new URL(calls[0].url).pathname).toBe("/api/v1/auth/step-up/pin");
    await expect(new Response(calls[0].init?.body).text()).resolves.toBe(
      '{"idempotency_key":"018f6d41-7b0d-7bb7-8c2a-64e7cbf2588b","pin":"123456","prepared_mutation_id":"018f6d41-7b0d-7bb7-8c2a-64e7cbf2588c"}',
    );
  });

  it("reports skipped SSE sequences as stale and stops dispatching events", async () => {
    Object.defineProperty(window, "location", {
      configurable: true,
      value: new URL("http://127.0.0.1:4173/"),
    });
    const fetchImpl: FetchLike = vi.fn(async () =>
      new Response(
        'data: {"event_id":"018f6d41-7b0d-7bb7-8c2a-64e7cbf2588b","kind":"overview_changed","occurred_at":"2026-08-27T09:00:00Z","profile_class":null,"profile_id":null,"sequence":2,"summary":"Skipped"}\n\n',
        {
          status: 200,
          headers: {
            "Content-Type": "text/event-stream",
            "DPoP-Nonce": secondNonce,
          },
        },
      ),
    );
    vi.spyOn(globalThis, "fetch").mockImplementation(fetchImpl);
    const onEvent = vi.fn();
    const onStale = vi.fn();
    const client = createAdminApiClient({
      baseOrigin: "http://127.0.0.1:4173",
      initialSession: session(),
      signProof: async () => "proof.signature",
    });

    const stop = client.subscribeStatusEvents(onEvent, {
      maxReconnects: 0,
      onStale,
    });

    await vi.waitFor(() => {
      expect(onStale).toHaveBeenCalledWith("stale_sequence");
    });
    expect(onEvent).not.toHaveBeenCalled();
    stop();
  });

  it("resumes status SSE with Last-Event-ID and deduplicates the replayed event", async () => {
    vi.useFakeTimers();
    Object.defineProperty(window, "location", {
      configurable: true,
      value: new URL("http://127.0.0.1:4173/"),
    });
    const firstEventId = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588b";
    const secondEventId = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588c";
    const event = (event_id: string, sequence: number, summary: string) =>
      JSON.stringify({
        event_id,
        kind: "overview_changed",
        occurred_at: "2026-08-27T09:00:00Z",
        profile_class: null,
        profile_id: null,
        sequence,
        summary,
      });
    const calls: Array<Readonly<{url: string; init: RequestInit | undefined}>> = [];
    const fetchImpl: FetchLike = vi.fn(async (input, init) => {
      const callIndex = calls.length;
      const url = String(input);
      calls.push({url, init});
      if (callIndex === 0) {
        return new Response(`id: ${firstEventId}\ndata: ${event(firstEventId, 1, "one")}\n\n`, {
          status: 200,
          headers: {
            "Content-Type": "text/event-stream",
            "DPoP-Nonce": secondNonce,
          },
        });
      }
      if (callIndex === 1) {
        return new Response(
          `id: ${firstEventId}\ndata: ${event(firstEventId, 1, "one replay")}\n\n` +
            `id: ${secondEventId}\ndata: ${event(secondEventId, 2, "two")}\n\n`,
          {
            status: 200,
            headers: {
              "Content-Type": "text/event-stream",
              "DPoP-Nonce": thirdNonce,
            },
          },
        );
      }
      throw new Error(`unexpected URL ${url}`);
    });
    vi.spyOn(globalThis, "fetch").mockImplementation(fetchImpl);
    const onEvent = vi.fn();
    const onStale = vi.fn();
    const client = createAdminApiClient({
      baseOrigin: "http://127.0.0.1:4173",
      initialSession: session(),
      signProof: async () => "proof.signature",
    });

    const stop = client.subscribeStatusEvents(onEvent, {
      maxReconnects: 1,
      onStale,
    });

    await vi.waitFor(() => expect(onEvent).toHaveBeenCalledTimes(1));
    await vi.advanceTimersByTimeAsync(500);
    await vi.waitFor(() => expect(onEvent).toHaveBeenCalledTimes(2));
    expect(new Headers(calls[1].init?.headers).get("Last-Event-ID")).toBe(
      firstEventId,
    );
    expect(onEvent.mock.calls.map(([seen]) => seen.event_id)).toEqual([
      firstEventId,
      secondEventId,
    ]);
    expect(onStale).not.toHaveBeenCalled();
    stop();
  });

  it("rejects noncanonical read JSON and route-specific extra fields before projection", async () => {
    Object.defineProperty(window, "location", {
      configurable: true,
      value: new URL("http://127.0.0.1:4173/"),
    });
    const fetchImpl: FetchLike = vi
      .fn()
      .mockResolvedValueOnce(
        new Response('{"profile_count":0,"active_profile_count":0}', {
          status: 200,
          headers: {
            "Content-Type": "application/json",
            "DPoP-Nonce": secondNonce,
          },
        }),
      )
      .mockResolvedValueOnce(
        new Response(
          '{"active_profile_count":0,"consent_health":"ok","debug":true,"generated_at":"2026-08-27T09:00:00Z","pending_operation_count":0,"profile_count":0}',
          {
            status: 200,
            headers: {
              "Content-Type": "application/json",
              "DPoP-Nonce": thirdNonce,
            },
          },
        ),
      );
    vi.spyOn(globalThis, "fetch").mockImplementation(fetchImpl);
    const client = createAdminApiClient({
      baseOrigin: "http://127.0.0.1:4173",
      initialSession: session(),
      signProof: async () => "proof.signature",
    });

    await expect(client.read("overview")).rejects.toThrow(
      "browser JSON is not canonical",
    );
    await expect(client.read("overview")).rejects.toThrow(
      "overview response is invalid",
    );
  });

  it("rejects overview values outside the generated DTO bounds and invariants", async () => {
    Object.defineProperty(window, "location", {
      configurable: true,
      value: new URL("http://127.0.0.1:4173/"),
    });
    const invalid = [
      overviewFixture({active_profile_count: -1}),
      overviewFixture({active_profile_count: 17, profile_count: 16}),
      overviewFixture({profile_count: -1, active_profile_count: 0}),
      overviewFixture({profile_count: 17}),
      overviewFixture({active_profile_count: 2, profile_count: 1}),
      overviewFixture({pending_operation_count: -1}),
      overviewFixture({pending_operation_count: 129}),
      overviewFixture({consent_health: "current"}),
      overviewFixture({consent_health: ""}),
      overviewFixture({generated_at: ""}),
      overviewFixture({generated_at: "not-a-date"}),
      overviewFixture({generated_at: "2026-09-21T08:00:00"}),
      overviewFixture({generated_at: "2026-02-30T08:00:00Z"}),
    ];

    for (const payload of invalid) {
      const client = createAdminApiClient({
        baseOrigin: "http://127.0.0.1:4173",
        fetch: vi.fn().mockResolvedValueOnce(jsonResponse(200, payload, secondNonce)),
        initialSession: session(),
        signProof: async () => "proof.signature",
      });
      await expect(client.read("overview")).rejects.toThrow(
        "overview response is invalid",
      );
    }
  });

  it("rejects overview count types and exact-key violations", async () => {
    Object.defineProperty(window, "location", {
      configurable: true,
      value: new URL("http://127.0.0.1:4173/"),
    });
    const invalid: Record<string, unknown>[] = [];
    for (const field of [
      "active_profile_count",
      "profile_count",
      "pending_operation_count",
    ]) {
      for (const value of ["1", true, null]) {
        invalid.push(overviewFixture({[field]: value}));
      }
    }
    invalid.push(overviewFixture({consent_health: null}));
    invalid.push(overviewFixture({consent_health: true}));
    const missing = overviewFixture();
    Reflect.deleteProperty(missing, "profile_count");
    invalid.push(missing);
    invalid.push(overviewFixture({debug: true}));

    for (const payload of invalid) {
      const client = createAdminApiClient({
        baseOrigin: "http://127.0.0.1:4173",
        fetch: vi.fn().mockResolvedValueOnce(jsonResponse(200, payload, secondNonce)),
        initialSession: session(),
        signProof: async () => "proof.signature",
      });
      await expect(client.read("overview")).rejects.toThrow(
        "overview response is invalid",
      );
    }
  });

  it("retains the canonical JSON rejection for fractional and unsafe overview counts", async () => {
    Object.defineProperty(window, "location", {
      configurable: true,
      value: new URL("http://127.0.0.1:4173/"),
    });
    for (const field of [
      "active_profile_count",
      "profile_count",
      "pending_operation_count",
    ]) {
      for (const value of [1.5, Number.MAX_SAFE_INTEGER + 1]) {
        const client = createAdminApiClient({
          baseOrigin: "http://127.0.0.1:4173",
          fetch: vi
            .fn()
            .mockResolvedValueOnce(
              jsonResponse(200, overviewFixture({[field]: value}), secondNonce),
            ),
          initialSession: session(),
          signProof: async () => "proof.signature",
        });
        await expect(client.read("overview")).rejects.toThrow(
          "browser JSON number invalid",
        );
      }
    }
  });

  it("accepts every bounded overview health and aware timestamp form", async () => {
    Object.defineProperty(window, "location", {
      configurable: true,
      value: new URL("http://127.0.0.1:4173/"),
    });
    const valid = [
      overviewFixture({active_profile_count: 0, profile_count: 0}),
      overviewFixture({
        active_profile_count: 16,
        pending_operation_count: 128,
        profile_count: 16,
      }),
      overviewFixture({consent_health: "needs_attention"}),
      overviewFixture({consent_health: "unavailable"}),
      overviewFixture({generated_at: "2026-09-21T16:00:00+08:00"}),
      overviewFixture({generated_at: "2026-09-21T02:30:00-05:30"}),
      overviewFixture({generated_at: "2028-02-29T08:00:00.123456Z"}),
    ];

    for (const payload of valid) {
      const client = createAdminApiClient({
        baseOrigin: "http://127.0.0.1:4173",
        fetch: vi.fn().mockResolvedValueOnce(jsonResponse(200, payload, secondNonce)),
        initialSession: session(),
        signProof: async () => "proof.signature",
      });
      await expect(client.read("overview")).resolves.toEqual(payload);
    }
  });

  it("accepts the generated profile list DTO shape instead of a generic item list", async () => {
    Object.defineProperty(window, "location", {
      configurable: true,
      value: new URL("http://127.0.0.1:4173/"),
    });
    const profileList = {
      next_cursor: null,
      profiles: [
        {
          active: true,
          consent_health: "ok",
          display_label: "Adult subject A",
          profile_class: "adult",
          profile_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588f",
          updated_at: "2026-08-27T09:00:00Z",
        },
      ],
    };
    const fetchImpl: FetchLike = vi.fn(async (input) => {
      const url = String(input);
      if (url.endsWith("/api/v1/profiles")) {
        return jsonResponse(200, profileList, secondNonce);
      }
      throw new Error(`unexpected URL ${url}`);
    });
    vi.spyOn(globalThis, "fetch").mockImplementation(fetchImpl);
    const client = createAdminApiClient({
      baseOrigin: "http://127.0.0.1:4173",
      initialSession: session(),
      signProof: async () => "proof.signature",
    });

    await expect(client.read("profiles")).resolves.toEqual(profileList);
  });

  it("accepts only truthful opaque memory list projections", async () => {
    Object.defineProperty(window, "location", {
      configurable: true,
      value: new URL("http://127.0.0.1:4173/"),
    });
    const currentWithoutReview = memorySummary();
    const unavailable = memorySummary({
      consent_health: {next_review_at: null, state: "unavailable"},
      count_impact: {
        pending_lifecycle_actions: 0,
        related_count_band: "unavailable",
      },
      storage_impact: {pending_erasure: false, storage_band: "unavailable"},
    });
    const equivalentOffsetInstants = memorySummary({
      consent_health: {
        next_review_at: "2026-08-27T08:00:00.000500Z",
        state: "current",
      },
      created_at: "2026-08-27T09:00:00.000500+01:00",
      review_at: "2026-08-27T08:00:00.000500Z",
    });
    const pendingDeleteWithAction = memorySummary({
      count_impact: {pending_lifecycle_actions: 1, related_count_band: "single"},
      state: "pending_delete",
    });
    const maximumPendingActions = memorySummary({
      count_impact: {pending_lifecycle_actions: 64, related_count_band: "single"},
    });
    const validPages = [
      currentWithoutReview,
      unavailable,
      equivalentOffsetInstants,
      pendingDeleteWithAction,
      maximumPendingActions,
    ].map((item) => ({items: [item], next_cursor: null}));
    const responseRejectedItems = [
      authorizedBodyMemory(),
      memorySummary({
        content: {
          kind: "semantic",
          object: "mangoes",
          predicate: "likes",
          subject: "speaker",
        },
      }),
      memorySummary({audience: "subject_private"}),
      memorySummary({sensitivity: "personal"}),
    ];
    const malformedItems = [
      memorySummary({memory_handle: "memh_v1_short"}),
      memorySummary({memory_handle: `memh_v1_${"a".repeat(121)}`}),
      memorySummary({memory_handle: "memh_v1_bad-handle"}),
      memorySummary({created_at: "2026-08-27T09:00:00"}),
      memorySummary({review_at: "not-a-date"}),
      memorySummary({expires_at: "2026-08-27"}),
      memorySummary({review_at: "2026-08-27T08:59:59Z"}),
      memorySummary({expires_at: "2026-08-27T08:59:59Z"}),
      memorySummary({
        expires_at: "2026-08-27T09:30:00Z",
        review_at: "2026-08-27T10:00:00Z",
      }),
      memorySummary({state: "expired"}),
      memorySummary({
        storage_impact: {pending_erasure: true, storage_band: "low"},
      }),
      memorySummary({state: "pending_delete"}),
      memorySummary({
        consent_health: {next_review_at: null, state: "review_due"},
      }),
      memorySummary({consent_health: {next_review_at: null, state: "stale"}}),
      memorySummary({
        consent_health: {
          next_review_at: "2026-09-27T09:00:00Z",
          state: "blocked",
        },
      }),
      memorySummary({
        consent_health: {
          next_review_at: "2026-09-27T09:00:00Z",
          state: "unavailable",
        },
      }),
      memorySummary({
        consent_health: {
          next_review_at: "2026-08-27T08:59:59Z",
          state: "current",
        },
      }),
      memorySummary({
        consent_health: {
          next_review_at: "2026-08-27T09:00:00.0008Z",
          state: "current",
        },
        created_at: "2026-08-27T09:00:00.0009Z",
      }),
      memorySummary({
        count_impact: {pending_lifecycle_actions: -1, related_count_band: "single"},
      }),
      memorySummary({
        count_impact: {pending_lifecycle_actions: 65, related_count_band: "single"},
      }),
      memorySummary({
        count_impact: {pending_lifecycle_actions: 1.5, related_count_band: "single"},
      }),
      memorySummary({
        storage_impact: {
          pending_erasure: false,
          private_value: "must-not-pass",
          storage_band: "low",
        },
      }),
      memorySummary({
        count_impact: {
          pending_lifecycle_actions: 0,
          private_value: "must-not-pass",
          related_count_band: "single",
        },
      }),
      memorySummary({
        consent_health: {
          next_review_at: null,
          private_value: "must-not-pass",
          state: "current",
        },
      }),
    ];
    const pages = [
      ...validPages,
      ...responseRejectedItems.map((item) => ({items: [item], next_cursor: null})),
      ...malformedItems.map((item) => ({items: [item], next_cursor: null})),
    ];
    let responseIndex = 0;
    const fetchImpl: FetchLike = vi.fn(async () => {
      const index = responseIndex;
      responseIndex += 1;
      return jsonResponse(
        200,
        pages[index],
        `${String(index).padStart(2, "0")}${"z".repeat(41)}`,
      );
    });
    vi.spyOn(globalThis, "fetch").mockImplementation(fetchImpl);
    const client = createAdminApiClient({
      baseOrigin: "http://127.0.0.1:4173",
      initialSession: session(),
      signProof: async () => "proof.signature",
    });

    for (const page of validPages) {
      await expect(client.read("memories")).resolves.toEqual(page);
    }
    for (let index = 0; index < responseRejectedItems.length; index += 1) {
      await expect(client.read("memories")).rejects.toThrow(
        "memories response is invalid",
      );
    }
    for (let index = 0; index < malformedItems.length; index += 1) {
      await expect(client.read("memories")).rejects.toThrow();
    }
  });

  it("accepts unavailable approval display bands", async () => {
    Object.defineProperty(window, "location", {
      configurable: true,
      value: new URL("http://127.0.0.1:4173/"),
    });
    const approval = {
      approval_id: "appr_unit_test_00001",
      consent_health: "ok",
      count_impact: "single",
      created_at: "2026-08-27T09:00:00Z",
      expires_at: "2026-08-27T10:00:00Z",
      kind: "memory",
      requires_step_up: true,
      reviewed_at: null,
      risk: "low",
      sensitivity: "low",
      state: "pending",
      storage_impact: "low",
      summary: "approval.memory.guardian_review",
    };
    const pages = [
      {items: [{...approval, storage_impact: "unavailable"}], next_cursor: null},
      {items: [{...approval, count_impact: "unavailable"}], next_cursor: null},
      {items: [{...approval, risk: "unavailable"}], next_cursor: null},
      {items: [{...approval, sensitivity: "unavailable"}], next_cursor: null},
    ];
    let responseIndex = 0;
    vi.spyOn(globalThis, "fetch").mockImplementation(async () => {
      const index = responseIndex;
      responseIndex += 1;
      return jsonResponse(200, pages[index], `${index}${"y".repeat(42)}`);
    });
    const client = createAdminApiClient({
      baseOrigin: "http://127.0.0.1:4173",
      initialSession: session(),
      signProof: async () => "proof.signature",
    });

    for (const page of pages) {
      await expect(client.read("approvals")).resolves.toEqual(page);
    }
  });

  it("enforces exact approval lifecycle, handles, summaries, and cursors", async () => {
    Object.defineProperty(window, "location", {
      configurable: true,
      value: new URL("http://127.0.0.1:4173/"),
    });
    const approval = {
      approval_id: `appr_r1_${"A".repeat(106)}`,
      consent_health: "unavailable",
      count_impact: "unavailable",
      created_at: "2026-09-21T09:00:00+08:00",
      expires_at: "2026-09-21T02:00:00.000001Z",
      kind: "provider",
      requires_step_up: false,
      reviewed_at: null,
      risk: "unavailable",
      sensitivity: "unavailable",
      state: "closed",
      storage_impact: "unavailable",
      summary: "approval.closed.unknown",
    };
    const validPages = [
      {items: [approval], next_cursor: "A".repeat(16)},
      {items: [{...approval, state: "approved"}], next_cursor: null},
      {
        items: [{...approval, reviewed_at: "2026-09-21T01:00:00.0000009Z", state: "rejected"}],
        next_cursor: null,
      },
      {
        items: [{
          ...approval,
          created_at: "2026-09-21T01:00:00.0000009Z",
          expires_at: "2026-09-21T01:00:00.0000011Z",
          state: "pending",
        }],
        next_cursor: null,
      },
      {
        items: [{
          ...approval,
          created_at: "2026-09-21T01:00:00.0000009Z",
          expires_at: "2026-09-21T01:00:01Z",
          reviewed_at: "2026-09-21T09:00:00.0000001+08:00",
          state: "approved",
        }],
        next_cursor: null,
      },
      {
        items: [{
          ...approval,
          created_at: "2026-09-21T01:00:00Z",
          expires_at: "2026-09-21T01:00:01.0000011Z",
          reviewed_at: "2026-09-21T01:00:01.0000009Z",
          state: "rejected",
        }],
        next_cursor: null,
      },
      {items: [{...approval, summary: "😀".repeat(256)}], next_cursor: null},
      {items: [{...approval, summary: "e\u0301".repeat(256)}], next_cursor: null},
    ];
    const invalidPages = [
      {items: [{...approval, approval_id: "appr_invalid!"}], next_cursor: null},
      {items: [{...approval, summary: "unsafe\nsummary"}], next_cursor: null},
      {items: [{...approval, summary: "😀".repeat(257)}], next_cursor: null},
      {items: [{...approval, created_at: "2026-09-21T09:00:00"}], next_cursor: null},
      {items: [{...approval, reviewed_at: "2026-09-21T01:00:00Z", state: "pending"}], next_cursor: null},
      {items: [{...approval, expires_at: null, state: "expired"}], next_cursor: null},
      {items: [{...approval, reviewed_at: "2026-09-21T01:00:00Z"}], next_cursor: null},
      {
        items: [{...approval, reviewed_at: "2026-09-21T02:00:00.000001Z", state: "approved"}],
        next_cursor: null,
      },
      {
        items: [{
          ...approval,
          created_at: "2026-09-21T01:00:00.0000001Z",
          expires_at: "2026-09-21T01:00:00.0000009Z",
          state: "pending",
        }],
        next_cursor: null,
      },
      {
        items: [{
          ...approval,
          created_at: "2026-09-21T01:00:00.0000019Z",
          expires_at: "2026-09-21T01:00:00.0000011Z",
          state: "pending",
        }],
        next_cursor: null,
      },
      {
        items: [{
          ...approval,
          created_at: "2026-09-21T01:00:00Z",
          expires_at: "2026-09-21T01:00:01.0000009Z",
          reviewed_at: "2026-09-21T01:00:01.0000001Z",
          state: "rejected",
        }],
        next_cursor: null,
      },
      {items: [approval], next_cursor: "short"},
      {items: [approval], next_cursor: "A".repeat(513)},
      {items: [approval], next_cursor: "A".repeat(15) + "!"},
      {items: [{...approval, extra: true}], next_cursor: null},
    ];
    const pages = [...validPages, ...invalidPages];
    let responseIndex = 0;
    vi.spyOn(globalThis, "fetch").mockImplementation(async () => {
      const index = responseIndex;
      responseIndex += 1;
      return jsonResponse(
        200,
        pages[index],
        `${index.toString(36).padStart(2, "0")}${"v".repeat(41)}`,
      );
    });
    const client = createAdminApiClient({
      baseOrigin: "http://127.0.0.1:4173",
      initialSession: session(),
      signProof: async () => "proof.signature",
    });

    for (const page of validPages) {
      await expect(client.read("approvals")).resolves.toEqual(page);
    }
    for (let index = 0; index < invalidPages.length; index += 1) {
      await expect(client.read("approvals")).rejects.toThrow("approvals response is invalid");
    }
  });

  it("signs unavailable-risk and closed-state approval filters into the exact URL", async () => {
    const urls: string[] = [];
    const client = new TuntunClient({
      baseOrigin: "http://127.0.0.1:4173",
      proofNonce: initialNonce,
      signProof: async () => "proof.signature",
      token,
      transport: async (request) => {
        urls.push(request.url);
        return jsonResponse(200, {items: [], next_cursor: null}, secondNonce);
      },
    });

    await expect(
      client.read("/api/v1/approvals", {
        query: {risk: "unavailable", state: "closed"},
      }),
    ).resolves.toEqual({items: [], next_cursor: null});
    expect(urls).toEqual([
      "http://127.0.0.1:4173/api/v1/approvals?risk=unavailable&state=closed",
    ]);
  });

  it("loads first and cursor backup pages through exact signed URLs", async () => {
    const calls: Array<Readonly<{url: string; init: RequestInit | undefined}>> = [];
    const signedUrls: string[] = [];
    const firstPage = {items: [backupSummary()], next_cursor: backupCursor};
    const nextPage = {
      items: [
        backupSummary({
          backup_handle: "backh_v1_backup_0002",
          confirmation_label: "post-deletion-0123456789ab-cdef01234567",
        }),
      ],
      next_cursor: null,
    };
    const fetchImpl: FetchLike = vi
      .fn()
      .mockImplementationOnce(async (input, init) => {
        calls.push({url: String(input), init});
        return jsonResponse(200, firstPage, secondNonce);
      })
      .mockImplementationOnce(async (input, init) => {
        calls.push({url: String(input), init});
        return jsonResponse(200, nextPage, thirdNonce);
      });
    const client = createAdminApiClient({
      baseOrigin: "http://127.0.0.1:4173",
      fetch: fetchImpl,
      initialSession: session(),
      signProof: async (input) => {
        signedUrls.push(input.url);
        return "proof.signature";
      },
    });

    const first = await client.backupPage();
    const next = await client.backupPage(first.next_cursor);

    expect(first).toEqual(firstPage);
    expect(next).toEqual(nextPage);
    expect(calls.map(({url}) => url)).toEqual([
      "http://127.0.0.1:4173/api/v1/backups",
      `http://127.0.0.1:4173/api/v1/backups?cursor=${backupCursor}`,
    ]);
    expect(signedUrls).toEqual(calls.map(({url}) => url));
  });

  it("omits absent and null backup cursors and keeps read(backups) compatible", async () => {
    const calls: string[] = [];
    const page = {items: [], next_cursor: null};
    const fetchImpl: FetchLike = vi.fn(async (input) => {
      calls.push(String(input));
      return jsonResponse(
        200,
        page,
        calls.length === 1 ? secondNonce : calls.length === 2 ? thirdNonce : fourthNonce,
      );
    });
    const client = createAdminApiClient({
      baseOrigin: "http://127.0.0.1:4173",
      fetch: fetchImpl,
      initialSession: session(),
      signProof: async () => "proof.signature",
    });

    await expect(client.backupPage()).resolves.toEqual(page);
    await expect(client.backupPage(null)).resolves.toEqual(page);
    await expect(client.read("backups")).resolves.toEqual(page);
    expect(calls).toEqual([
      "http://127.0.0.1:4173/api/v1/backups",
      "http://127.0.0.1:4173/api/v1/backups",
      "http://127.0.0.1:4173/api/v1/backups",
    ]);
  });

  it("accepts coherent unavailable backup summaries and exact post-deletion labels", async () => {
    const page = {
      items: [
        backupSummary({
          chunk_count_band: null,
          completed_at: null,
          confirmation_label: null,
          integrity_state: "unavailable",
          size_band: null,
          state: "creating",
        }),
        backupSummary({
          backup_handle: "backh_v1_backup_0002",
          chunk_count_band: null,
          confirmation_label: null,
          integrity_state: "failed",
          size_band: null,
          state: "failed",
        }),
        backupSummary({
          backup_handle: "backh_v1_backup_0003",
          confirmation_label: "post-deletion-0123456789ab-cdef01234567",
        }),
      ],
      next_cursor: null,
    };
    const client = createAdminApiClient({
      baseOrigin: "http://127.0.0.1:4173",
      fetch: vi.fn(async () => jsonResponse(200, page, secondNonce)),
      initialSession: session(),
      signProof: async () => "proof.signature",
    });

    await expect(client.backupPage()).resolves.toEqual(page);
  });

  it("accepts public DTO legacy bands and temporally valid expiry metadata", async () => {
    const page = {
      items: [
        backupSummary({chunk_count_band: "none", size_band: "empty"}),
        backupSummary({
          backup_handle: "backh_v1_backup_expired_0002",
          expires_at: "2026-09-20T10:00:00Z",
          state: "expired",
        }),
      ],
      next_cursor: null,
    };
    const client = createAdminApiClient({
      baseOrigin: "http://127.0.0.1:4173",
      fetch: vi.fn(async () => jsonResponse(200, page, secondNonce)),
      initialSession: session(),
      signProof: async () => "proof.signature",
    });

    await expect(client.backupPage()).resolves.toEqual(page);
  });

  it("rejects malformed, oversized, and incoherent backup pages", async () => {
    const missingLabel: Record<string, unknown> = backupSummary();
    delete missingLabel.confirmation_label;
    const invalidItems = [
      missingLabel,
      backupSummary({confirmation_label: "unknown-label"}),
      backupSummary({confirmation_label: "post-deletion-0123456789AB-cdef01234567"}),
      backupSummary({completed_at: null}),
      backupSummary({
        completed_at: "2026-09-20T08:59:59Z",
      }),
      backupSummary({
        completed_at: "2026-09-20T09:03:00Z",
        state: "creating",
      }),
      backupSummary({confirmation_label: null}),
      backupSummary({backup_handle: "backh_v1_A"}),
      backupSummary({expires_at: "not-a-time"}),
      backupSummary({expires_at: "2026-09-20T08:59:59Z"}),
      backupSummary({expires_at: "2026-09-20T09:02:59Z"}),
      backupSummary({state: "expired"}),
      backupSummary({
        chunk_count_band: null,
        confirmation_label: null,
        integrity_state: "unavailable",
        size_band: null,
        state: "available",
      }),
      backupSummary({
        chunk_count_band: null,
        confirmation_label: null,
        integrity_state: "failed",
        manifest_hash_hex: "0".repeat(64),
        size_band: null,
        state: "failed",
      }),
    ];
    const pages = [
      ...invalidItems.map((item) => ({items: [item], next_cursor: null})),
      {
        items: Array.from({length: 101}, (_, index) =>
          backupSummary({backup_handle: `backh_v1_backup_${String(index).padStart(4, "0")}`}),
        ),
        next_cursor: null,
      },
    ];

    for (const page of pages) {
      const client = createAdminApiClient({
        baseOrigin: "http://127.0.0.1:4173",
        fetch: vi.fn(async () => jsonResponse(200, page, secondNonce)),
        initialSession: session(),
        signProof: async () => "proof.signature",
      });
      await expect(client.backupPage(), JSON.stringify(page)).rejects.toThrow(
        "backups response is invalid",
      );
    }
  });

  it("rejects a backup page that completes after the concrete request client is replaced", async () => {
    Object.defineProperty(window.navigator, "credentials", {
      configurable: true,
      value: {get: vi.fn().mockResolvedValue(credential())},
    });
    const pendingBackup = deferred<Response>();
    const fetchImpl: FetchLike = vi.fn(async (input) => {
      const url = String(input);
      if (url.endsWith("/api/v1/backups")) return pendingBackup.promise;
      if (url.endsWith("/api/v1/auth/login/passkey/options")) {
        return jsonResponse(200, passkeyOptions());
      }
      if (url.endsWith("/api/v1/auth/login/passkey/verify")) {
        return jsonResponse(200, session());
      }
      throw new Error(`unexpected URL ${url}`);
    });
    const client = createAdminApiClient({
      baseOrigin: "http://127.0.0.1:4173",
      fetch: fetchImpl,
      initialSession: session(),
      signProof: async () => "proof.signature",
    });

    const latePage = client.backupPage();
    await vi.waitFor(() => expect(fetchImpl).toHaveBeenCalledOnce());
    await client.loginWithPasskey();
    pendingBackup.resolve(
      jsonResponse(200, {items: [backupSummary()], next_cursor: null}, secondNonce),
    );

    await expect(latePage).rejects.toThrow(
      "owner session changed during backup request",
    );
  });

  it("ignores a late authentication failure from a replaced concrete client", async () => {
    Object.defineProperty(window.navigator, "credentials", {
      configurable: true,
      value: {get: vi.fn().mockResolvedValue(credential())},
    });
    const pendingBackup = deferred<Response>();
    const fetchImpl: FetchLike = vi.fn(async (input) => {
      const url = String(input);
      if (url.endsWith("/api/v1/backups")) return pendingBackup.promise;
      if (url.endsWith("/api/v1/auth/login/passkey/options")) {
        return jsonResponse(200, passkeyOptions());
      }
      if (url.endsWith("/api/v1/auth/login/passkey/verify")) {
        return jsonResponse(200, session());
      }
      throw new Error(`unexpected URL ${url}`);
    });
    const client = createAdminApiClient({
      baseOrigin: "http://127.0.0.1:4173",
      fetch: fetchImpl,
      initialSession: session(),
      signProof: async () => "proof.signature",
    });
    const revisions: number[] = [];
    client.subscribeSessionChanges((revision) => revisions.push(revision));

    const latePage = client.backupPage();
    await vi.waitFor(() => expect(fetchImpl).toHaveBeenCalledOnce());
    await client.loginWithPasskey();
    pendingBackup.reject(new Error("old client transport failed"));

    await expect(latePage).rejects.toThrow(
      "request outcome is ambiguous; session is cleared",
    );
    expect(client.isAuthenticated()).toBe(true);
    expect(client.sessionRevision()).toBe(1);
    expect(revisions).toEqual([1]);
  });

  it("publishes monotonic in-memory session revisions for clear and client replacement", async () => {
    Object.defineProperty(window.navigator, "credentials", {
      configurable: true,
      value: {get: vi.fn().mockResolvedValue(credential())},
    });
    const fetchImpl: FetchLike = vi.fn(async (input) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/login/passkey/options")) {
        return jsonResponse(200, passkeyOptions());
      }
      if (url.endsWith("/api/v1/auth/login/passkey/verify")) {
        return jsonResponse(200, session());
      }
      throw new Error(`unexpected URL ${url}`);
    });
    const client = createAdminApiClient({
      baseOrigin: "http://127.0.0.1:4173",
      fetch: fetchImpl,
      initialSession: session(),
      signProof: async () => "proof.signature",
    });
    const revisions: number[] = [];
    const unsubscribe = client.subscribeSessionChanges((revision) => {
      revisions.push(revision);
    });

    expect(client.sessionRevision()).toBe(0);
    client.clearSession();
    expect(client.sessionRevision()).toBe(1);
    await client.loginWithPasskey();
    expect(client.sessionRevision()).toBe(2);
    expect(revisions).toEqual([1, 2]);

    unsubscribe();
    client.clearSession();
    expect(client.sessionRevision()).toBe(3);
    expect(revisions).toEqual([1, 2]);
  });

  it("publishes one revision for logout and backup transport invalidation", async () => {
    const logoutClient = createAdminApiClient({
      baseOrigin: "http://127.0.0.1:4173",
      fetch: vi.fn(async () => new Response(null, {
        status: 204,
        headers: {
          "Cache-Control": "no-store",
          "DPoP-Nonce": secondNonce,
        },
      })),
      initialSession: session(),
      signProof: async () => "proof.signature",
    });
    const logoutRevisions: number[] = [];
    logoutClient.subscribeSessionChanges((revision) => logoutRevisions.push(revision));

    await logoutClient.logout();
    logoutClient.clearSession();
    expect(logoutRevisions).toEqual([1]);

    const failedBackupClient = createAdminApiClient({
      baseOrigin: "http://127.0.0.1:4173",
      fetch: vi.fn(async () => {
        throw new Error("backup transport failed");
      }),
      initialSession: session(),
      signProof: async () => "proof.signature",
    });
    const backupRevisions: number[] = [];
    failedBackupClient.subscribeSessionChanges((revision) => {
      backupRevisions.push(revision);
    });

    await expect(failedBackupClient.backupPage()).rejects.toThrow(
      "request outcome is ambiguous; session is cleared",
    );
    failedBackupClient.clearSession();
    expect(backupRevisions).toEqual([1]);
  });

  it("reads and validates the composed passkey inventory route", async () => {
    Object.defineProperty(window, "location", {
      configurable: true,
      value: new URL("http://127.0.0.1:4173/"),
    });
    const passkeyList = {
      passkeys: [
        {
          capability: "owner_admin",
          created_at: "2026-08-27T09:00:00Z",
          credential_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588f",
          factor: "passkey",
          last_used_at: "2026-08-27T09:15:00Z",
        },
      ],
    };
    const fetchImpl: FetchLike = vi
      .fn()
      .mockImplementationOnce(async (input) => {
        expect(String(input)).toBe(
          "http://127.0.0.1:4173/api/v1/credentials/passkeys",
        );
        return jsonResponse(200, passkeyList, secondNonce);
      })
      .mockImplementationOnce(async () =>
        jsonResponse(
          200,
          {
            passkeys: [
              {
                ...passkeyList.passkeys[0],
                unexpected: true,
              },
            ],
          },
          thirdNonce,
        ),
      );
    const client = createAdminApiClient({
      baseOrigin: "http://127.0.0.1:4173",
      fetch: fetchImpl,
      initialSession: session(),
      signProof: async () => "proof.signature",
    });

    await expect(client.read("passkeys")).resolves.toEqual(passkeyList);
    await expect(client.read("passkeys")).rejects.toThrow(
      "passkeys response is invalid",
    );
  });

  it("reads authoritative owner console capabilities from the generated route", async () => {
    Object.defineProperty(window, "location", {
      configurable: true,
      value: new URL("http://127.0.0.1:4173/"),
    });
    const capabilities = {
      access_mode: "loopback",
      event_stream_paths: [],
      feature_manifest_available: false,
      generated_at: "2026-08-27T09:00:00Z",
      lan_https_available: false,
      mutation_paths: [],
      owner_search_available: true,
      read_paths: ["/api/v1/capabilities", "/api/v1/overview", "/api/v1/search"],
    };
    const fetchImpl: FetchLike = vi.fn(async (input) => {
      const url = String(input);
      if (url.endsWith("/api/v1/capabilities")) {
        return jsonResponse(200, capabilities, secondNonce);
      }
      throw new Error(`unexpected URL ${url}`);
    });
    vi.spyOn(globalThis, "fetch").mockImplementation(fetchImpl);
    const client = createAdminApiClient({
      baseOrigin: "http://127.0.0.1:4173",
      initialSession: session(),
      signProof: async () => "proof.signature",
    });

    await expect(client.capabilities()).resolves.toEqual(capabilities);
  });

  it("searches owner records and devices through the bounded server route", async () => {
    Object.defineProperty(window, "location", {
      configurable: true,
      value: new URL("http://127.0.0.1:4173/"),
    });
    const calls: Array<Readonly<{url: string; init: RequestInit | undefined}>> = [];
    const search = {
      query: "Adult",
      results: [
        {
          description: "Profile record",
          kind: "owner_record",
          label: "Adult profile",
          result_id: "owner_record:profile:adult",
          target_route: "people-identity",
        },
        {
          description: "Recorder status",
          kind: "device",
          label: "Front camera",
          result_id: "device:camera:front",
          target_route: "privacy-access",
        },
      ],
      truncated: false,
    };
    const fetchImpl: FetchLike = vi.fn(async (input, init) => {
      const url = String(input);
      calls.push({url, init});
      if (url.endsWith("/api/v1/search?limit=2&query=Adult")) {
        return jsonResponse(200, search, secondNonce);
      }
      throw new Error(`unexpected URL ${url}`);
    });
    vi.spyOn(globalThis, "fetch").mockImplementation(fetchImpl);
    const client = createAdminApiClient({
      baseOrigin: "http://127.0.0.1:4173",
      initialSession: session(),
      signProof: async () => "proof.signature",
    });

    await expect(client.searchOwnerConsole("Adult", 2)).resolves.toEqual(search);
    expect(new Headers(calls[0].init?.headers).get("Authorization")).toBe(
      `Tuntun ${token}`,
    );
  });

  it("accepts only the content-minimal owner search status projection", async () => {
    Object.defineProperty(window, "location", {
      configurable: true,
      value: new URL("http://127.0.0.1:4173/"),
    });
    const status = searchStatusFixture();
    const fetchImpl: FetchLike = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse(200, status, secondNonce))
      .mockResolvedValueOnce(
        jsonResponse(
          200,
          {...status, query_fragment: "private-query-sentinel"},
          thirdNonce,
        ),
      );
    const client = createAdminApiClient({
      baseOrigin: "http://127.0.0.1:4173",
      fetch: fetchImpl,
      initialSession: session(),
      signProof: async () => "proof.signature",
    });

    await expect(client.read("searchStatus")).resolves.toEqual(status);
    await expect(client.read("searchStatus")).rejects.toThrow(
      "searchStatus response is invalid",
    );
    expect(fetchImpl).toHaveBeenNthCalledWith(
      1,
      "http://127.0.0.1:4173/api/v1/search/status",
      expect.objectContaining({cache: "no-store", method: "GET"}),
    );
  });

  it("rejects incoherent or out-of-bounds search status evidence", async () => {
    Object.defineProperty(window, "location", {
      configurable: true,
      value: new URL("http://127.0.0.1:4173/"),
    });
    const base = searchStatusFixture();
    const invalidStatuses = [
      {...base, reserved_cost_micro_sgd: -1},
      {...base, valid_until: base.observed_at},
      {...base, observed_at: "2026-02-30T09:00:00Z"},
      {...base, observed_at: "0000-01-01T09:00:00Z"},
      {...base, latest_receipt_id: "not-a-canonical-uuid"},
      {...base, cloud_state: "OFFLINE_ONLY"},
      {...base, mode: {...base.mode, reason_code: "private query sentinel"}},
      {...base, mode: {...base.mode, source_cap: 21}},
      {...base, mode: {...base.mode, pass_cap: 5}},
      {...base, mode: {...base.mode, experimental_expires_at: "not-a-time"}},
    ];

    for (const invalidStatus of invalidStatuses) {
      const client = createAdminApiClient({
        baseOrigin: "http://127.0.0.1:4173",
        fetch: vi.fn().mockResolvedValueOnce(
          jsonResponse(200, invalidStatus, secondNonce),
        ),
        initialSession: session(),
        signProof: async () => "proof.signature",
      });
      await expect(client.read("searchStatus")).rejects.toThrow(
        "searchStatus response is invalid",
      );
    }
  });

  it("rejects malformed nested generated list DTO items before projection", async () => {
    Object.defineProperty(window, "location", {
      configurable: true,
      value: new URL("http://127.0.0.1:4173/"),
    });
    const fetchImpl: FetchLike = vi
      .fn()
      .mockResolvedValueOnce(
        jsonResponse(
          200,
          {
            items: [
              {
                approval_id: "appr_unit_test_00001",
                kind: "memory",
                state: "pending",
              },
            ],
            next_cursor: null,
          },
          secondNonce,
        ),
      )
      .mockResolvedValueOnce(
        jsonResponse(
          200,
          {
            providers: [
              {
                availability: "enabled",
                enabled: true,
                provider: "openai",
                updated_at: "2026-08-27T09:00:00Z",
              },
            ],
          },
          thirdNonce,
        ),
      );
    vi.spyOn(globalThis, "fetch").mockImplementation(fetchImpl);
    const client = createAdminApiClient({
      baseOrigin: "http://127.0.0.1:4173",
      initialSession: session(),
      signProof: async () => "proof.signature",
    });

    await expect(client.read("approvals")).rejects.toThrow(
      "approvals response is invalid",
    );
    await expect(client.read("providers")).rejects.toThrow(
      "providers response is invalid",
    );
  });

  it("accepts the exact GET-specific provider and budget projections", async () => {
    Object.defineProperty(window, "location", {
      configurable: true,
      value: new URL("http://127.0.0.1:4173/"),
    });
    const providers = providerListFixture();
    const budget = budgetFixture();
    const fetchImpl: FetchLike = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse(200, providers, secondNonce))
      .mockResolvedValueOnce(jsonResponse(200, budget, thirdNonce));
    const client = createAdminApiClient({
      baseOrigin: "http://127.0.0.1:4173",
      fetch: fetchImpl,
      initialSession: session(),
      signProof: async () => "proof.signature",
    });

    await expect(client.read("providers")).resolves.toEqual(providers);
    await expect(client.read("budget")).resolves.toEqual(budget);
  });

  it("preserves route-specific review facts under the aggregate precedence", async () => {
    Object.defineProperty(window, "location", {
      configurable: true,
      value: new URL("http://127.0.0.1:4173/"),
    });
    const providers = structuredClone(providerListFixture());
    providers.providers[0].availability = "blocked";
    providers.providers[0].review.state = "not_covered";
    providers.providers[0].routes[1].availability = "blocked";
    providers.providers[0].routes[1].review_state = "not_covered";
    const client = createAdminApiClient({
      baseOrigin: "http://127.0.0.1:4173",
      fetch: vi.fn().mockResolvedValueOnce(jsonResponse(200, providers, secondNonce)),
      initialSession: session(),
      signProof: async () => "proof.signature",
    });

    await expect(client.read("providers")).resolves.toEqual(providers);
  });

  it("accepts known freeze hard stops when accounting is unreadable", async () => {
    Object.defineProperty(window, "location", {
      configurable: true,
      value: new URL("http://127.0.0.1:4173/"),
    });
    const freezes = [
      {reason_code: null, recorded_at: null, state: "invalid"},
      {
        reason_code: "provider_usage_partial_unknown_overage",
        recorded_at: "2026-09-21T07:59:59Z",
        state: "present",
      },
    ];
    for (const freeze of freezes) {
      const budget = {
        ...budgetFixture(),
        accounting_state: "unavailable",
        freeze,
        projected_micros_sgd: null,
        reserved_micros_sgd: null,
        spent_micros_sgd: null,
        state: "hard_stopped",
      };
      const client = createAdminApiClient({
        baseOrigin: "http://127.0.0.1:4173",
        fetch: vi.fn().mockResolvedValueOnce(jsonResponse(200, budget, secondNonce)),
        initialSession: session(),
        signProof: async () => "proof.signature",
      });
      await expect(client.read("budget")).resolves.toEqual(budget);
    }
  });

  it("rejects provider projections with partial, unknown, or inconsistent evidence", async () => {
    Object.defineProperty(window, "location", {
      configurable: true,
      value: new URL("http://127.0.0.1:4173/"),
    });
    const invalidProviders: unknown[] = [];
    const addMutation = (mutate: (value: ReturnType<typeof providerListFixture>) => void) => {
      const value = structuredClone(providerListFixture());
      mutate(value);
      invalidProviders.push(value);
    };
    addMutation((value) => {
      Object.assign(value, {unknown: true});
    });
    addMutation((value) => {
      delete (value as Partial<typeof value>).runtime_identity_observed_at;
    });
    addMutation((value) => {
      value.runtime_identity_observed_at = null as unknown as string;
    });
    addMutation((value) => {
      value.runtime_identity_observed_at = null as unknown as string;
      value.providers[0].availability = "blocked";
      value.providers[0].review.state = "not_covered";
      value.providers[0].routes[1].availability = "blocked";
      value.providers[0].routes[1].review_state = "not_covered";
    });
    addMutation((value) => {
      value.providers[0].review.expires_at = "2026-12-19T08:00:00.123457Z";
    });
    addMutation((value) => {
      value.fx.micros_sgd_per_usd = true as unknown as number;
    });
    addMutation((value) => {
      value.fx.micros_sgd_per_usd = 1_350_000.5;
    });
    addMutation((value) => {
      value.fx.state = "stale";
      value.fx.expires_at = "2026-09-21T07:59:59Z";
    });
    addMutation((value) => {
      value.providers[0].review.source_sha256 = null as unknown as string;
    });
    addMutation((value) => {
      value.providers[0].routes[0].pricing.source_sha256 = "d".repeat(64);
      value.providers[0].routes[1].pricing.source_sha256 = "d".repeat(64);
      value.providers[0].routes[1].purpose = "cloud_stt";
    });
    addMutation((value) => {
      value.providers[0].routes[1].activation.state = "current";
    });
    addMutation((value) => {
      value.providers[0].availability = "blocked";
      value.providers[0].review.state = "not_covered";
      value.providers[0].routes[0].availability = "blocked";
      value.providers[0].routes[0].review_state = "stale";
      value.providers[0].routes[1].availability = "blocked";
      value.providers[0].routes[1].review_state = "not_covered";
    });
    addMutation((value) => {
      value.providers[0].routes[2].activation.state = "unavailable";
    });
    addMutation((value) => {
      value.providers[0].updated_at = "2026-09-21T08:00:00Z" as unknown as null;
    });

    for (const invalid of invalidProviders) {
      const client = createAdminApiClient({
        baseOrigin: "http://127.0.0.1:4173",
        fetch: vi.fn().mockResolvedValueOnce(jsonResponse(200, invalid, secondNonce)),
        initialSession: session(),
        signProof: async () => "proof.signature",
      });
      await expect(client.read("providers")).rejects.toThrow();
    }
  });

  it("rejects budget projections with unsafe totals or incoherent state", async () => {
    Object.defineProperty(window, "location", {
      configurable: true,
      value: new URL("http://127.0.0.1:4173/"),
    });
    const invalidBudgets: unknown[] = [];
    const addMutation = (mutate: (value: ReturnType<typeof budgetFixture>) => void) => {
      const value = structuredClone(budgetFixture());
      mutate(value);
      invalidBudgets.push(value);
    };
    addMutation((value) => {
      Object.assign(value, {unknown: true});
    });
    addMutation((value) => {
      value.spent_micros_sgd = true as unknown as number;
    });
    addMutation((value) => {
      value.spent_micros_sgd = 1.5;
    });
    addMutation((value) => {
      value.projected_micros_sgd = 9_000_000_000_000_001;
    });
    addMutation((value) => {
      value.projected_micros_sgd = 49_999_999;
    });
    addMutation((value) => {
      value.accounting_state = "unavailable";
    });
    addMutation((value) => {
      value.freeze = {
        reason_code: "privacy_shield",
        recorded_at: "2026-09-21T07:59:59Z",
        state: "present",
      } as unknown as typeof value.freeze;
    });
    addMutation((value) => {
      value.freeze = {
        reason_code: null,
        recorded_at: null,
        state: "invalid",
      } as typeof value.freeze;
      value.state = "hard_stopped";
    });
    addMutation((value) => {
      value.provider_review_state = "stale";
    });
    addMutation((value) => {
      value.updated_at = "2026-09-21T08:00:00Z" as unknown as null;
    });

    for (const invalid of invalidBudgets) {
      const client = createAdminApiClient({
        baseOrigin: "http://127.0.0.1:4173",
        fetch: vi.fn().mockResolvedValueOnce(jsonResponse(200, invalid, secondNonce)),
        initialSession: session(),
        signProof: async () => "proof.signature",
      });
      await expect(client.read("budget")).rejects.toThrow();
    }
  });

  it("rejects active privacy state without the complete canonical effect registry", async () => {
    Object.defineProperty(window, "location", {
      configurable: true,
      value: new URL("http://127.0.0.1:4173/"),
    });
    const fetchImpl: FetchLike = vi.fn(async () =>
      jsonResponse(
        200,
        {
          edge_acknowledged: true,
          local_authority_closed: true,
          missing_acknowledgements: [],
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
          ],
          state: "active",
          updated_at: "2026-08-27T09:00:03Z",
        },
        secondNonce,
      ),
    );
    const client = createAdminApiClient({
      baseOrigin: "http://127.0.0.1:4173",
      fetch: fetchImpl,
      initialSession: session(),
      signProof: async () => "proof.signature",
    });

    await expect(client.read("privacy")).rejects.toThrow(
      "privacy response is invalid",
    );
  });

  it("runs prepared mutations through C15 route templates", async () => {
    Object.defineProperty(window, "location", {
      configurable: true,
      value: new URL("http://127.0.0.1:4173/"),
    });
    const calls: Array<Readonly<{url: string; init: RequestInit | undefined}>> = [];
    const fetchImpl: FetchLike = vi.fn(async (input, init) => {
      const url = String(input);
      calls.push({url, init});
      if (url.endsWith("/api/v1/approvals/appr_unit_test_00001/approve")) {
        return jsonResponse(200, {state: "accepted"}, secondNonce);
      }
      throw new Error(`unexpected URL ${url}`);
    });
    vi.spyOn(globalThis, "fetch").mockImplementation(fetchImpl);
    const client = createAdminApiClient({
      baseOrigin: "http://127.0.0.1:4173",
      fetch: fetchImpl,
      idempotencyKey: () => "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588b",
      initialSession: session(),
      signProof: async () => "proof.signature",
    });

    await expect(
      client.mutate(
        {
          method: "POST",
          path: "/api/v1/approvals/{approval_id}/approve",
          pathParams: {approval_id: "appr_unit_test_00001"},
          payload: {desired_decision: {confirmed: true}},
        },
        async () => "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588d",
      ),
    ).resolves.toEqual({state: "accepted"});
    expect(new Headers(calls[0].init?.headers).get("Idempotency-Key")).toBe(
      "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588b",
    );
    await expect(new Response(calls[0].init?.body).text()).resolves.toBe(
      '{"desired_decision":{"confirmed":true},"idempotency_key":"018f6d41-7b0d-7bb7-8c2a-64e7cbf2588b","step_up_grant_id":null}',
    );
    await expect(
      client.mutate(
        {
          method: "POST",
          path: "/api/v1/approvals/appr_unit_test_00001/approve" as never,
          pathParams: {approval_id: "appr_unit_test_00001"},
          payload: {desired_decision: {confirmed: true}},
        },
        async () => "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588d",
      ),
    ).rejects.toThrow();
  });

  it.each(["export", "delete"] as const)("rejects invalid %s results through the real facade", async (operation) => {
    const fetchImpl = vi.fn(async () => jsonResponse(200, {state: "accepted"}, secondNonce));
    const client = createAdminApiClient({baseOrigin: "http://127.0.0.1:4173", fetch: fetchImpl,
      initialSession: session(), signProof: async () => "proof.signature"});
    const target = {profile_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588f"};
    await expect(client.mutate(operation === "export" ? {
      method: "POST", path: "/api/v1/profiles/{profile_id}/exports", pathParams: target,
      payload: {exact_label: "Cafe\u0301", desired_export: {format: "ttbk", scope: "whole_profile"}},
    } : {method: "DELETE", path: "/api/v1/profiles/{profile_id}", pathParams: target,
      payload: {exact_label: "Cafe\u0301"}}, async () => "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588d",
    )).rejects.toThrow(`profile ${operation} response is invalid`);
    expect(fetchImpl).toHaveBeenCalledOnce();
  });

  it("loads opaque profile continuation pages with cursor only and delegates first-page reads", async () => {
    const cursor = "profile_page_A-0123456789";
    const proofs: LoopbackProofInput[] = [];
    const calls: string[] = [];
    const client = createAdminApiClient({baseOrigin: "http://127.0.0.1:4173",
      initialSession: session(), signProof: async input => {proofs.push(input); return "proof.signature";},
      fetch: async input => {calls.push(String(input)); return jsonResponse(200,
        {profiles: [], next_cursor: calls.length === 1 ? cursor : null},
        [secondNonce, thirdNonce, fourthNonce][calls.length - 1]);},
    });
    expect(await client.profilePage()).toEqual({profiles: [], next_cursor: cursor});
    expect(await client.profilePage(cursor)).toEqual({profiles: [], next_cursor: null});
    expect(await client.read("profiles")).toEqual({profiles: [], next_cursor: null});
    expect(calls).toEqual(["http://127.0.0.1:4173/api/v1/profiles",
      `http://127.0.0.1:4173/api/v1/profiles?cursor=${cursor}`, "http://127.0.0.1:4173/api/v1/profiles"]);
    expect(proofs.map(input => input.proofNonce)).toEqual([initialNonce, secondNonce, thirdNonce]);
  });

  it("loads and guards profile consents through the real nonce transport", async () => {
    const profileId = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588f";
    const proofs: LoopbackProofInput[] = [];
    const fetchImpl: FetchLike = vi.fn(async () =>
      jsonResponse(200, {
        consents: [{
          display_text: "Face recognition: No consent decision is recorded.",
          expires_at: null,
          granted_at: null,
          purpose: "face",
          state: "missing",
          updated_at: null,
        }],
        profile_id: profileId,
      }, secondNonce));
    const client = createAdminApiClient({
      baseOrigin: "http://127.0.0.1:4173",
      fetch: fetchImpl,
      initialSession: session(),
      signProof: async input => {proofs.push(input); return "proof.signature";},
    });

    const response = await client.profileConsents(profileId);

    expect(response.profile_id).toBe(profileId);
    expect(response.consents[0].updated_at).toBeNull();
    expect(fetchImpl).toHaveBeenCalledOnce();
    expect(String(vi.mocked(fetchImpl).mock.calls[0][0])).toBe(
      `http://127.0.0.1:4173/api/v1/profiles/${profileId}/consents`,
    );
    expect(proofs.map(input => input.proofNonce)).toEqual([initialNonce]);
  });

  it("rejects a noncanonical profile id before consent request I/O", async () => {
    const fetchImpl = vi.fn<FetchLike>();
    const client = createAdminApiClient({
      baseOrigin: "http://127.0.0.1:4173",
      fetch: fetchImpl,
      initialSession: session(),
      signProof: async () => "proof.signature",
    });

    await expect(client.profileConsents("018F6D41-7B0D-7BB7-8C2A-64E7CBF2588F"))
      .rejects.toThrow("profile id is invalid");
    expect(fetchImpl).not.toHaveBeenCalled();
  });

  it("rejects a malformed consent payload after the transport succeeds", async () => {
    const profileId = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588f";
    const client = createAdminApiClient({
      baseOrigin: "http://127.0.0.1:4173",
      fetch: async () => jsonResponse(200, {consents: [], profile_id: `${profileId}0`}, secondNonce),
      initialSession: session(),
      signProof: async () => "proof.signature",
    });

    await expect(client.profileConsents(profileId)).rejects.toThrow(
      "consent response is invalid",
    );
  });

  it.each(["success", "failure"] as const)(
    "fences an old-session consent request %s",
    async outcome => {
      Object.defineProperty(window.navigator, "credentials", {configurable: true,
        value: {get: vi.fn().mockResolvedValue(credential())}});
      const profileId = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588f";
      const pending = deferred<Response>();
      const dispatched = deferred<void>();
      const client = createAdminApiClient({
        baseOrigin: "http://127.0.0.1:4173",
        initialSession: session(),
        signProof: async () => "proof.signature",
        fetch: async input => {
          const url = String(input);
          if (url.endsWith(`/profiles/${profileId}/consents`)) {
            dispatched.resolve();
            return pending.promise;
          }
          if (url.endsWith("/options")) return jsonResponse(200, passkeyOptions());
          if (url.endsWith("/verify")) return jsonResponse(200, session("u"));
          throw new Error("unexpected request");
        },
      });
      const request = client.profileConsents(profileId);
      await dispatched.promise;
      await client.loginWithPasskey();
      if (outcome === "success") {
        pending.resolve(jsonResponse(200, {consents: [], profile_id: profileId}, secondNonce));
      } else {
        pending.reject(new Error("old request failed"));
      }

      await expect(request).rejects.toThrow("owner session changed during consent request");
      expect(client.isAuthenticated()).toBe(true);
    },
  );

  it.each([{profiles: [], next_cursor: "bad cursor"}, {profiles: [], next_cursor: "a".repeat(513)},
    {profiles: [], next_cursor: null, extra: true}, {items: [], next_cursor: null}])(
    "rejects invalid profile page %#", async page => {
      const client = createAdminApiClient({baseOrigin: "http://127.0.0.1:4173", initialSession: session(),
        signProof: async () => "proof.signature", fetch: async () => jsonResponse(200, page, secondNonce)});
      await expect(client.profilePage()).rejects.toThrow("response");
    });

  it.each(["profilePage", "read"] as const)("fences same-facade session replacement in %s", async method => {
    Object.defineProperty(window.navigator, "credentials", {configurable: true,
      value: {get: vi.fn().mockResolvedValue(credential())}});
    const pending = deferred<Response>();
    const dispatched = deferred<void>();
    const client = createAdminApiClient({baseOrigin: "http://127.0.0.1:4173", initialSession: session(),
      signProof: async () => "proof.signature", fetch: async input => {
        const url = String(input);
        if (url.endsWith("/api/v1/profiles")) {dispatched.resolve(); return pending.promise;}
        if (url.endsWith("/options")) return jsonResponse(200, passkeyOptions());
        if (url.endsWith("/verify")) return jsonResponse(200, session());
        throw new Error("unexpected request");
      }});
    const page = method === "read" ? client.read("profiles") : client.profilePage();
    await dispatched.promise;
    await client.loginWithPasskey();
    pending.resolve(jsonResponse(200, {profiles: [], next_cursor: null}, secondNonce));
    await expect(page).rejects.toThrow("owner session changed during profile request");
    expect(client.isAuthenticated()).toBe(true);
  });

  it("validates generated profile summary bounds without normalizing display labels", async () => {
    const summary = {active: true, consent_health: "ok", display_label: "Cafe\u0301",
      profile_class: "adult", profile_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588f", updated_at: "2026-09-20T09:00:00Z"};
    const invalid = [
      {profiles: Array.from({length: 101}, () => summary), next_cursor: null},
      ...[{profile_id: "invalid"}, {updated_at: "not a timestamp"}, {display_label: ""},
        {display_label: "a".repeat(129)}, {display_label: "label\n"}, {display_label: "label\u007f"},
        {active: "true"}, {extra: true}].map(override => ({profiles: [{...summary, ...override}], next_cursor: null})),
    ];
    for (const page of invalid) {
      const client = createAdminApiClient({baseOrigin: "http://127.0.0.1:4173", initialSession: session(),
        signProof: async () => "proof.signature", fetch: async () => jsonResponse(200, page, secondNonce)});
      await expect(client.profilePage()).rejects.toThrow("profiles response is invalid");
    }
    for (const display_label of [summary.display_label, "😀".repeat(128), " label "]) {
      const client = createAdminApiClient({baseOrigin: "http://127.0.0.1:4173", initialSession: session(),
        signProof: async () => "proof.signature", fetch: async () => jsonResponse(200,
          {profiles: [{...summary, display_label}], next_cursor: null}, secondNonce)});
      expect((await client.profilePage()).profiles[0].display_label).toBe(display_label);
    }
  });

  it("exports a profile with exact label bytes through the bound step-up retry", async () => {
    Object.defineProperty(window, "location", {
      configurable: true,
      value: new URL("http://127.0.0.1:4173/"),
    });
    Object.defineProperty(window.navigator, "credentials", {
      configurable: true,
      value: {get: vi.fn().mockResolvedValue(credential())},
    });
    const calls: Array<Readonly<{url: string; init: RequestInit | undefined}>> = [];
    const idempotencyKey = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588b";
    const preparedMutationId = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588c";
    const stepUpGrantId = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588d";
    const profileId = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588f";
    const exactLabel = "Cafe\u0301";
    const prepared = {
      code: "step_up_required",
      display_text: `Export ${exactLabel} exactly.`,
      idempotency_key: idempotencyKey,
      prepared_mutation_id: preparedMutationId,
      required_assurance: "passkey_verified",
    } as const;
    let exportAttempts = 0;
    const fetchImpl: FetchLike = vi.fn(async (input, init) => {
      const url = String(input);
      calls.push({url, init});
      if (url.endsWith(`/api/v1/profiles/${profileId}/exports`)) {
        exportAttempts += 1;
        return exportAttempts === 1
          ? jsonResponse(428, prepared, secondNonce)
          : jsonResponse(200, {one_time_token: token, expires_in_seconds: 60}, fifthNonce);
      }
      if (url.endsWith("/api/v1/auth/step-up/passkey/options")) {
        return jsonResponse(200, passkeyOptions(), thirdNonce);
      }
      if (url.endsWith("/api/v1/auth/step-up/passkey/verify")) {
        return jsonResponse(
          200,
          {step_up_grant_id: stepUpGrantId},
          fourthNonce,
        );
      }
      throw new Error(`unexpected URL ${url}`);
    });
    const proofNonces: string[] = [];
    const signProof = vi.fn(async (input: LoopbackProofInput) => {
      proofNonces.push(input.proofNonce);
      return "proof.signature";
    });
    const client = createAdminApiClient({
      baseOrigin: "http://127.0.0.1:4173",
      fetch: fetchImpl,
      idempotencyKey: () => idempotencyKey,
      initialSession: session(),
      signProof,
    });
    const stepUp = vi.fn(async (required) => {
      expect(required).toEqual(prepared);
      return client.completeStepUp(required);
    });

    await expect(
      client.mutate(
        {
          method: "POST",
          path: "/api/v1/profiles/{profile_id}/exports",
          pathParams: {profile_id: profileId},
          payload: {
            desired_export: {format: "ttbk", scope: "whole_profile"},
            exact_label: exactLabel,
          },
        },
        stepUp,
      ),
    ).resolves.toEqual({one_time_token: token, expires_in_seconds: 60});

    expect(stepUp).toHaveBeenCalledOnce();
    expect(calls.map(({url}) => new URL(url).pathname)).toEqual([
      `/api/v1/profiles/${profileId}/exports`,
      "/api/v1/auth/step-up/passkey/options",
      "/api/v1/auth/step-up/passkey/verify",
      `/api/v1/profiles/${profileId}/exports`,
    ]);
    expect(calls.map(({init}) => init?.method)).toEqual([
      "POST",
      "POST",
      "POST",
      "POST",
    ]);
    expect(
      [calls[0], calls[3]].map(({init}) =>
        new Headers(init?.headers).get("Idempotency-Key"),
      ),
    ).toEqual([idempotencyKey, idempotencyKey]);
    const bodies = await Promise.all(
      [calls[0], calls[3]].map(({init}) => new Response(init?.body).text()),
    );
    expect(bodies).toEqual([
      `{"desired_export":{"format":"ttbk","scope":"whole_profile"},"exact_label":"${exactLabel}","idempotency_key":"${idempotencyKey}","step_up_grant_id":null}`,
      `{"desired_export":{"format":"ttbk","scope":"whole_profile"},"exact_label":"${exactLabel}","idempotency_key":"${idempotencyKey}","step_up_grant_id":"${stepUpGrantId}"}`,
    ]);
    expect(new TextEncoder().encode(bodies[0])).toEqual(
      new TextEncoder().encode(
        `{"desired_export":{"format":"ttbk","scope":"whole_profile"},"exact_label":"Cafe\u0301","idempotency_key":"${idempotencyKey}","step_up_grant_id":null}`,
      ),
    );
    expect(bodies.join(" ")).not.toMatch(
      /action_binding|caller|parameter_commitment|policy_version/,
    );
    expect(proofNonces).toEqual([
      initialNonce,
      secondNonce,
      thirdNonce,
      fourthNonce,
    ]);
  });

  it("deletes a profile with exact label bytes through the bound step-up retry", async () => {
    const calls: Array<Readonly<{url: string; init: RequestInit | undefined}>> = [];
    const idempotencyKey = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588b";
    const preparedMutationId = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588c";
    const stepUpGrantId = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588d";
    const profileId = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588f";
    const exactLabel = "Cafe\u0301";
    const prepared = {
      code: "step_up_required",
      display_text: `Delete ${exactLabel} exactly.`,
      idempotency_key: idempotencyKey,
      prepared_mutation_id: preparedMutationId,
      required_assurance: "passkey_verified",
    } as const;
    const fetchImpl: FetchLike = vi.fn(async (input, init) => {
      calls.push({url: String(input), init});
      return calls.length === 1
        ? jsonResponse(428, prepared, secondNonce)
        : jsonResponse(200, {operation_id: idempotencyKey, state: "executed"}, thirdNonce);
    });
    const client = createAdminApiClient({
      baseOrigin: "http://127.0.0.1:4173",
      fetch: fetchImpl,
      idempotencyKey: () => idempotencyKey,
      initialSession: session(),
      signProof: async () => "proof.signature",
    });
    const stepUp = vi.fn(async (required) => {
      expect(required).toEqual(prepared);
      return stepUpGrantId;
    });

    await expect(
      client.mutate(
        {
          method: "DELETE",
          path: "/api/v1/profiles/{profile_id}",
          pathParams: {profile_id: profileId},
          payload: {exact_label: exactLabel},
        },
        stepUp,
      ),
    ).resolves.toEqual({operation_id: idempotencyKey, state: "executed"});

    expect(stepUp).toHaveBeenCalledOnce();
    expect(calls.map(({url}) => new URL(url).pathname)).toEqual([
      `/api/v1/profiles/${profileId}`,
      `/api/v1/profiles/${profileId}`,
    ]);
    expect(calls.map(({init}) => init?.method)).toEqual(["DELETE", "DELETE"]);
    const bodies = await Promise.all(
      calls.map(({init}) => new Response(init?.body).text()),
    );
    expect(bodies).toEqual([
      `{"exact_label":"${exactLabel}","idempotency_key":"${idempotencyKey}","step_up_grant_id":null}`,
      `{"exact_label":"${exactLabel}","idempotency_key":"${idempotencyKey}","step_up_grant_id":"${stepUpGrantId}"}`,
    ]);
    expect(new TextEncoder().encode(bodies[0])).toEqual(
      new TextEncoder().encode(
        `{"exact_label":"Cafe\u0301","idempotency_key":"${idempotencyKey}","step_up_grant_id":null}`,
      ),
    );
    expect(bodies.join(" ")).not.toMatch(
      /action_binding|caller|parameter_commitment|policy_version/,
    );
  });

  it("rejects wrong profile lifecycle methods and invalid inputs before fetch", async () => {
    const fetchImpl: FetchLike = vi.fn();
    const client = createAdminApiClient({
      baseOrigin: "http://127.0.0.1:4173",
      fetch: fetchImpl,
      idempotencyKey: () => "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588b",
      initialSession: session(),
      signProof: async () => "proof.signature",
    });
    const stepUp = async () => "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588d";

    await expect(
      client.mutate(
        {
          method: "DELETE" as never,
          path: "/api/v1/profiles/{profile_id}/exports",
          pathParams: {profile_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588f"},
          payload: {
            desired_export: {format: "ttbk", scope: "whole_profile"},
            exact_label: "Adult profile",
          },
        },
        stepUp,
      ),
    ).rejects.toThrow("owner UI mutation method mismatch");
    await expect(
      client.mutate(
        {
          method: "DELETE",
          path: "/api/v1/profiles/{profile_id}",
          pathParams: {profile_id: "not-a-uuid"},
          payload: {exact_label: "Adult profile"},
        },
        stepUp,
      ),
    ).rejects.toThrow("path parameter is invalid: profile_id");
    await expect(
      client.mutate(
        {
          method: "POST",
          path: "/api/v1/profiles/{profile_id}/exports",
          pathParams: {profile_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588f"},
          payload: {
            desired_export: {format: "ttbk", scope: "whole_profile"},
            exact_label: "line\nfeed",
          },
        },
        stepUp,
      ),
    ).rejects.toThrow("request body field is invalid: exact_label");
    await expect(
      client.mutate(
        {
          method: "POST",
          path: "/api/v1/profiles/{profile_id}/exports",
          pathParams: {profile_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588f"},
          payload: {
            desired_export: {format: "json" as never, scope: "whole_profile"},
            exact_label: "Adult profile",
          },
        },
        stepUp,
      ),
    ).rejects.toThrow("request body field is invalid: desired_export");

    expect(fetchImpl).not.toHaveBeenCalled();
  });

  it("returns validated one-time download metadata from one authenticated fetch", async () => {
    const calls: Array<Readonly<{url: string; init: RequestInit | undefined}>> = [];
    const bytes = new TextEncoder().encode("profile archive");
    const fetchImpl: FetchLike = vi.fn(async (input, init) => {
      calls.push({url: String(input), init});
      return new Response(bytes, {
        status: 200,
        headers: {
          "Content-Disposition": 'attachment; filename="profile-export.ttbk"',
          "Content-Type": "application/octet-stream",
          "DPoP-Nonce": secondNonce,
        },
      });
    });
    const client = createAdminApiClient({
      baseOrigin: "http://127.0.0.1:4173",
      fetch: fetchImpl,
      initialSession: session(),
      signProof: async () => "proof.signature",
    });

    const artifact = await client.downloadOneTime(
      "download-token-0000000000000000001",
      {signal: new AbortController().signal},
    );

    expect(Array.from(artifact.bytes)).toEqual(Array.from(bytes));
    expect(artifact.filename).toBe("profile-export.ttbk");
    expect(artifact.mediaType).toBe("application/octet-stream");

    expect(calls).toHaveLength(1);
    expect(new URL(calls[0].url).pathname).toBe(
      "/api/v1/downloads/download-token-0000000000000000001",
    );
    expect(calls[0].init?.method).toBe("GET");
    const headers = new Headers(calls[0].init?.headers);
    expect(headers.get("Authorization")).toBe(`Tuntun ${token}`);
    expect(headers.get("DPoP")).toBe("proof.signature");
    expect(headers.get("Accept")).toBe(
      "application/json, application/octet-stream",
    );
    expect(localStorage.length).toBe(0);
    expect(sessionStorage.length).toBe(0);
  });

  it.each(["activation", "logout"] as const)("propagates scoped download cancellation and permits %s with the fresh nonce", async control => {
    const scope = new AbortController(); const cancel = vi.fn();
    const bodyRead = deferred<void>();
    const response = new Response(new ReadableStream<Uint8Array>({
      cancel,
      pull() {bodyRead.resolve();},
    }, {highWaterMark: 0}), {
      headers: {"Content-Type": "application/octet-stream", "Content-Disposition": 'attachment; filename="profile-export.ttbk"', "DPoP-Nonce": secondNonce},
    });
    const calls: Array<{url: string; init?: RequestInit}> = [];
    const proofs: LoopbackProofInput[] = [];
    const privacy = {state: "failed_local_authority", edge_acknowledged: false, local_authority_closed: false,
      missing_acknowledgements: [], privacy_effects: [], updated_at: "2026-09-20T09:00:00Z"};
    const client = createAdminApiClient({baseOrigin: "http://127.0.0.1:4173", initialSession: session(),
      signProof: async input => {proofs.push(input); return "proof.signature";},
      fetch: async (input, init) => {
        const url = String(input); calls.push({url, init});
        if (url.includes("/downloads/")) return response;
        if (url.endsWith("/privacy/activate")) return jsonResponse(200, privacy, thirdNonce);
        if (url.endsWith("/auth/logout")) return new Response(null, {status: 204, headers: {"DPoP-Nonce": thirdNonce}});
        throw new Error("unexpected request");
      }});
    const result = client.downloadOneTime(token, {signal: scope.signal}).catch((e: unknown) => e);
    try {
      await bodyRead.promise;
      expect(response.body?.locked).toBe(true);
      scope.abort("private reason");
      expect(await result).toMatchObject({message: "download cancelled"});
      expect(calls[0].init?.signal?.aborted).toBe(true);
      expect(client.isAuthenticated()).toBe(true);
      if (control === "activation") await expect(client.activatePrivacyShield()).resolves.toEqual(privacy);
      else await client.logout();
      expect(calls).toHaveLength(2);
      expect(calls.filter(call => call.url.includes("/downloads/"))).toHaveLength(1);
      expect(proofs.map(proof => proof.proofNonce)).toEqual([initialNonce, secondNonce]);
      expect(cancel).toHaveBeenCalledOnce();
      expect(client.isAuthenticated()).toBe(control === "activation");
    } finally {client.clearSession();}
  });

  it("keeps the generic 512 MiB bound through scoped facade downloads", async () => {
    const cancelled = vi.fn();
    const client = createAdminApiClient({baseOrigin: "http://127.0.0.1:4173", initialSession: session(),
      signProof: async () => "proof.signature", fetch: async () => new Response(new ReadableStream({cancel: cancelled}), {
        headers: {"Content-Type": "application/octet-stream", "Content-Disposition": 'attachment; filename="backup.ttbk"',
          "Content-Length": String(512 * 1024 * 1024 + 1), "DPoP-Nonce": secondNonce},
      })});
    await expect(client.downloadOneTime(token, {signal: new AbortController().signal})).rejects.toThrow("download exceeds the fixed byte limit");
    expect(cancelled).toHaveBeenCalledOnce(); expect(client.isAuthenticated()).toBe(true);
  });

  it("accepts every truthful Reachy observation state and exact loopback access observation", async () => {
    for (const payload of truthfulReachyStatusFixtures()) {
      const client = createAdminApiClient({
        baseOrigin: "http://127.0.0.1:4173",
        fetch: vi.fn().mockResolvedValueOnce(jsonResponse(200, payload, secondNonce)),
        initialSession: session(),
        signProof: async () => "proof.signature",
      });
      await expect(client.read("reachy")).resolves.toEqual(payload);
    }

    const access = {
      access_mode: "loopback",
      lan_https: null,
      observed_at: "2026-09-21T04:30:00+00:00",
    };
    const client = createAdminApiClient({
      baseOrigin: "http://127.0.0.1:4173",
      fetch: vi.fn().mockResolvedValueOnce(jsonResponse(200, access, secondNonce)),
      initialSession: session(),
      signProof: async () => "proof.signature",
    });
    await expect(client.read("access")).resolves.toEqual(access);
  });

  it("accepts only consistent offline initialization and privacy observations", async () => {
    for (const initialization_state of ["not_configured", "unverified", "checking", "ready", "unavailable", "stale", "stopped"]) {
      for (const privacy_closed of [true, false, null]) {
        const offline_asr_available = initialization_state === "ready" && privacy_closed !== null;
        const state = offline_asr_available ? (privacy_closed ? "privacy_blocked" : "ready") : "unavailable";
        const payload = offlineStatusFixture({initialization_state, privacy_closed, offline_asr_available, state});
        const client = createAdminApiClient({baseOrigin: "http://127.0.0.1:4173",
          fetch: vi.fn().mockResolvedValueOnce(jsonResponse(200, payload, secondNonce)),
          initialSession: session(), signProof: async () => "proof.signature"});
        await expect(client.read("offline")).resolves.toEqual(payload);
      }
    }
  });

  it("rejects malformed offline observations, contradictory facts and legacy GETs", async () => {
    const invalid: Record<string, unknown>[] = [];
    for (const initialization_state of ["not_configured", "unverified", "checking", "ready", "unavailable", "stale", "stopped"]) {
      for (const privacy_closed of [true, false, null]) {
        const available = initialization_state === "ready" && privacy_closed !== null;
        const state = available ? (privacy_closed ? "privacy_blocked" : "ready") : "unavailable";
        for (const wrong of ["ready", "privacy_blocked", "unavailable"].filter(value => value !== state)) {
          invalid.push(offlineStatusFixture({initialization_state, privacy_closed, state: wrong, offline_asr_available: available}));
        }
        invalid.push(offlineStatusFixture({initialization_state, privacy_closed, state, offline_asr_available: !available}));
      }
    }
    const canonical = offlineStatusFixture();
    for (const key of Object.keys(canonical)) {
      const missing = {...canonical}; Reflect.deleteProperty(missing, key); invalid.push(missing);
    }
    invalid.push(
      offlineStatusFixture({privacy_closed: 0}), offlineStatusFixture({offline_asr_available: "true"}),
      offlineStatusFixture({initialization_state: "initialized"}), offlineStatusFixture({state: "ok"}),
      offlineStatusFixture({observed_at: "2026-09-21T04:29:59.999999Z"}),
      offlineStatusFixture({asr_observed_at: "2026-09-21T04:31:00.000001Z"}),
      offlineStatusFixture({observed_at: "2026-02-30T00:00:00Z"}),
      offlineStatusFixture({observed_at: "2026-09-21T12:31:00+08:00"}),
      offlineStatusFixture({asr_observed_at: "2026-09-21T04:30:00"}),
      offlineStatusFixture({asr_observed_at: "garbage"}),
      offlineStatusFixture({prompt_catalog_version: "guest-2"}),
      offlineStatusFixture({prompt_tests: canonical.prompt_tests.slice(0, 1)}),
      offlineStatusFixture({prompt_tests: [...canonical.prompt_tests].reverse()}),
      offlineStatusFixture({prompt_tests: canonical.prompt_tests.map(item => ({...item, display_text: "Changed"}))}),
      offlineStatusFixture({prompt_tests: canonical.prompt_tests.map(item => ({...item, private: "secret"}))}),
      offlineStatusFixture({private: "secret"}), offlineStatusFixture({updated_at: canonical.observed_at}),
      {state: "ready", offline_asr_available: true, prompt_catalog_version: "guest-1",
        prompt_tests: canonical.prompt_tests, updated_at: canonical.observed_at},
    );
    for (const payload of invalid) {
      const client = createAdminApiClient({baseOrigin: "http://127.0.0.1:4173",
        fetch: vi.fn().mockResolvedValueOnce(jsonResponse(200, payload, secondNonce)),
        initialSession: session(), signProof: async () => "proof.signature"});
      await expect(client.read("offline")).rejects.toThrow("offline response is invalid");
    }
  });

  it("rejects illegal Reachy facts, non-UTC times, malformed registries, and legacy GET shapes", async () => {
    const invalidReachy: Record<string, unknown>[] = [];
    for (const truthful of truthfulReachyStatusFixtures()) {
      for (const state of reachyStates) {
        if (state !== truthful.state) invalidReachy.push({...truthful, state});
      }
    }
    invalidReachy.push(
      reachyStatusFixture({
        authenticated_session_available: null,
        state: "not_configured",
        transport_configured: false,
        transport_ready: true,
      }),
      reachyStatusFixture({transport_configured: 1}),
      reachyStatusFixture({transport_ready: "true"}),
      reachyStatusFixture({authenticated_session_available: 1}),
      reachyStatusFixture({privacy_closed: 0}),
      reachyStatusFixture({gesture_tests: []}),
      reachyStatusFixture({
        gesture_tests: [{display_text: "Wrong label.", gesture: "nod"}],
      }),
      reachyStatusFixture({
        gesture_tests: [
          {display_text: "Nod once.", gesture: "nod"},
          {display_text: "Nod once.", gesture: "nod"},
        ],
      }),
      reachyStatusFixture({observed_at: "2026-09-21T12:30:00+08:00"}),
      reachyStatusFixture({observed_at: "2026-02-30T04:30:00Z"}),
      reachyStatusFixture({ready: true}),
      {
        gesture_tests: [{display_text: "Nod once.", gesture: "nod"}],
        privacy_blocked: false,
        ready: true,
        state: "ready",
        updated_at: "2026-09-21T04:30:00Z",
      },
    );
    for (const field of [
      "transport_ready",
      "authenticated_session_available",
      "privacy_closed",
    ] as const) {
      const missingNullable = reachyStatusFixture();
      Reflect.deleteProperty(missingNullable, field);
      invalidReachy.push(missingNullable);
    }

    for (const payload of invalidReachy) {
      const client = createAdminApiClient({
        baseOrigin: "http://127.0.0.1:4173",
        fetch: vi.fn().mockResolvedValueOnce(jsonResponse(200, payload, secondNonce)),
        initialSession: session(),
        signProof: async () => "proof.signature",
      });
      await expect(client.read("reachy")).rejects.toThrow(
        "reachy response is invalid",
      );
    }

    const invalidAccess = [
      {access_mode: "lan_https", lan_https: null, observed_at: "2026-09-21T04:30:00Z"},
      {access_mode: "loopback", observed_at: "2026-09-21T04:30:00Z"},
      {access_mode: "loopback", lan_https: {}, observed_at: "2026-09-21T04:30:00Z"},
      {access_mode: "loopback", lan_https: null, observed_at: "2026-09-21T12:30:00+08:00"},
      {access_mode: "loopback", lan_https: null, updated_at: "2026-09-21T04:30:00Z"},
    ];
    for (const payload of invalidAccess) {
      const client = createAdminApiClient({
        baseOrigin: "http://127.0.0.1:4173",
        fetch: vi.fn().mockResolvedValueOnce(jsonResponse(200, payload, secondNonce)),
        initialSession: session(),
        signProof: async () => "proof.signature",
      });
      await expect(client.read("access")).rejects.toThrow(
        "access response is invalid",
      );
    }
  });

  it("reports unauthenticated after the low-level session is cleared", async () => {
    const client = createAdminApiClient({
      baseOrigin: "http://127.0.0.1:4173",
      fetch: vi.fn().mockRejectedValue(new Error("transport failed")),
      initialSession: session(),
      signProof: async () => "proof.signature",
    });

    expect(client.isAuthenticated()).toBe(true);
    await expect(client.read("overview")).rejects.toThrow(
      "request outcome is ambiguous; session is cleared",
    );
    expect(client.isAuthenticated()).toBe(false);
  });
});
