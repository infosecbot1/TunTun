import {afterEach, describe, expect, it, vi} from "vitest";

import type {LoopbackProofInput} from "./client";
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

function session(): LoopbackSessionView {
  return {
    absolute_expires_at: "2026-08-27T10:00:00Z",
    access_mode: "loopback",
    csrf_token: null,
    idle_expires_at: "2026-08-27T09:30:00Z",
    loopback_token: token,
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

  it("keeps approval impact bands narrower than memory-only unavailable bands", async () => {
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
      summary: "Approve server-prepared unit test action",
    };
    const pages = [
      {items: [{...approval, storage_impact: "unavailable"}], next_cursor: null},
      {items: [{...approval, count_impact: "unavailable"}], next_cursor: null},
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

    await expect(client.read("approvals")).rejects.toThrow(
      "approvals response is invalid",
    );
    await expect(client.read("approvals")).rejects.toThrow(
      "approvals response is invalid",
    );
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
          : jsonResponse(200, {state: "accepted"}, fifthNonce);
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
    ).resolves.toEqual({state: "accepted"});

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
      required_assurance: "confirmed",
    } as const;
    const fetchImpl: FetchLike = vi.fn(async (input, init) => {
      calls.push({url: String(input), init});
      return calls.length === 1
        ? jsonResponse(428, prepared, secondNonce)
        : jsonResponse(200, {state: "accepted"}, thirdNonce);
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
    ).resolves.toEqual({state: "accepted"});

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
