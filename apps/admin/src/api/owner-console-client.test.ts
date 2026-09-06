import {afterEach, describe, expect, it, vi} from "vitest";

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
});
