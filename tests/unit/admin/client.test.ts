import {afterEach, describe, expect, it, vi} from "vitest";

import {
  browserLoopbackTransport,
  TuntunClient,
  TuntunClientProtocolError,
  type LoopbackProofInput,
  type LoopbackTransportRequest,
  type OwnerApiMethod,
  type StepUpRequired,
} from "../../../apps/admin/src/api/client";
import type {components} from "../../../apps/admin/src/api/generated/admin-v1";

const token = "t".repeat(43);
const initialNonce = "n".repeat(43);
const secondNonce = "o".repeat(43);
const thirdNonce = "p".repeat(43);
const fourthNonce = "q".repeat(43);
const fifthNonce = "r".repeat(43);
const baseOrigin = "http://127.0.0.1:8787";
const idempotencyKey = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588b";
const preparedMutationId = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588c";
const stepUpGrantId = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588d";
const backupHandle = "backh_v1_backup_0001";
const backupConfirmationLabel = "backup-safe-label";
const decoder = new TextDecoder();
const parserRewrittenOwnerApiPaths = [
  "/api/v1/audit\n",
  "/api/v1/audit\r",
  "/api/v1/audit\t",
  "/api/v1/audit ",
  "/api/v1/audit x",
  "/api/v1/audit\u0000x",
  "/api/v1/audit\u001fx",
  "/api/v1/audit\u007fx",
  "/api/v1/audit?filter=needs space",
  "/api/v1/audit?filter=line\nbreak",
  "/api/v1/../audit",
  "/api/v1\\audit",
] as const;
const preRejectedOwnerApiPathHazards = [
  "/api/v1/audit%2fsecret",
  "/api/v1/audit%2Fsecret",
  "/api/v1/audit%00secret",
  "/api/v1/audit#fragment",
  "/api/v1//audit",
  "/api/v1/./audit",
] as const;
const invalidOwnerApiPaths = [
  ...parserRewrittenOwnerApiPaths,
  ...preRejectedOwnerApiPathHazards,
] as const;
const parserRewrittenOwnerApiPathSet: ReadonlySet<string> = new Set(
  parserRewrittenOwnerApiPaths,
);
type ClientOptionsForTest = ConstructorParameters<typeof TuntunClient>[0] & {
  requestTimeoutMs?: number;
};
type UnsafeRaw = (
  method: OwnerApiMethod,
  path: string,
  options?: unknown,
) => Promise<Response>;
type UnsafeRequest = <T>(
  method: OwnerApiMethod,
  path: string,
  options?: unknown,
) => Promise<T>;
type UnsafeMutate = (
  method: "DELETE" | "PATCH" | "POST" | "PUT",
  path: string,
  options: unknown,
  stepUp?: (required: StepUpRequired) => Promise<string>,
) => Promise<unknown>;
type UnsafeDownload = (path: string, options?: unknown) => Promise<Uint8Array>;
type RequestWithSignal = LoopbackTransportRequest & {signal: AbortSignal};
type PasskeyRegistrationOptionsRequest =
  components["schemas"]["tuntun_core.api.auth_dtos.PasskeyRegistrationOptionsRequest"];
type OwnerCredentialCapability = PasskeyRegistrationOptionsRequest["capability"];
const ownerCredentialCapabilities: readonly OwnerCredentialCapability[] = [
  "owner_admin",
  "adult_self_consent",
  "profile_persona",
];

function loopbackRequest(
  request: Readonly<{
    method: OwnerApiMethod;
    url: string;
    headers: Readonly<Record<string, string>>;
    body?: Uint8Array;
    credentials?: "omit" | "include";
    redirect?: "error" | "follow";
    cache?: "no-store" | "default";
    referrerPolicy?: "no-referrer" | "unsafe-url";
    signal?: AbortSignal;
  }>,
): LoopbackTransportRequest {
  return {
    body: new Uint8Array(),
    credentials: "omit",
    redirect: "error",
    cache: "no-store",
    referrerPolicy: "no-referrer",
    signal: new AbortController().signal,
    ...request,
  } as unknown as LoopbackTransportRequest;
}

function jsonResponse(status: number, value: unknown, nextNonce: string): Response {
  return new Response(canonicalJson(value), {
    status,
    headers: {
      "Content-Type": "application/json",
      "DPoP-Nonce": nextNonce,
    },
  });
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

function noContentResponse(nextNonce: string): Response {
  return new Response(null, {
    status: 204,
    headers: {"DPoP-Nonce": nextNonce},
  });
}

function hangingJsonResponse(
  status: number,
  nextNonce: string,
  onCancel: () => void,
): Response {
  return new Response(
    new ReadableStream<Uint8Array>({
      cancel: onCancel,
    }),
    {
      status,
      headers: {
        "Content-Type": "application/json",
        "DPoP-Nonce": nextNonce,
      },
    },
  );
}

function hangingDownloadResponse(nextNonce: string, onCancel: () => void): Response {
  return new Response(
    new ReadableStream<Uint8Array>({
      cancel: onCancel,
    }),
    {
      status: 200,
      headers: {
        "Content-Type": "application/octet-stream",
        "DPoP-Nonce": nextNonce,
      },
    },
  );
}

async function flushMicrotasks(): Promise<void> {
  await Promise.resolve();
  await Promise.resolve();
  await Promise.resolve();
}

async function promiseState(
  promise: Promise<unknown>,
): Promise<"fulfilled" | "rejected" | "pending"> {
  let state: "fulfilled" | "rejected" | "pending" = "pending";
  void promise.then(
    () => {
      state = "fulfilled";
    },
    () => {
      state = "rejected";
    },
  );
  await flushMicrotasks();
  return state;
}

function pendingPromise<T>(): Promise<T> {
  return new Promise<T>(() => {
    // Intentionally never settles.
  });
}

function clientFromOptions(options: ClientOptionsForTest): TuntunClient {
  return new TuntunClient(options as ConstructorParameters<typeof TuntunClient>[0]);
}

function clientFor(
  responses: Response[],
  calls: LoopbackTransportRequest[],
  proofs: LoopbackProofInput[],
): TuntunClient {
  return new TuntunClient({
    baseOrigin,
    token,
    proofNonce: initialNonce,
    idempotencyKey: () => idempotencyKey,
    signProof: async (input) => {
      proofs.push(input);
      return `proof.${proofs.length}.signature`;
    },
    transport: async (request) => {
      calls.push(request);
      const response = responses.shift();
      if (response === undefined) throw new Error("unexpected transport call");
      return response;
    },
  });
}

function expectUrlParserWouldRewrite(path: string): void {
  const parsed = new URL(path, baseOrigin);
  expect(
    `${parsed.pathname}${parsed.search}` !== path ||
      parsed.href !== `${baseOrigin}${path}`,
    path,
  ).toBe(true);
}

afterEach(() => {
  vi.restoreAllMocks();
  vi.useRealTimers();
});

describe("TuntunClient", () => {
  it("accepts the backend opaque visible-ASCII token domain exactly", () => {
    const opaqueToken = "+/=" + "x".repeat(40);
    const opaqueNonce = "!~" + "y".repeat(41);

    expect(
      () =>
        new TuntunClient({
          baseOrigin,
          token: opaqueToken,
          proofNonce: opaqueNonce,
          signProof: async () => "proof.signature",
          transport: async () => jsonResponse(200, {}, secondNonce),
        }),
    ).not.toThrow();
    expect(
      () =>
        new TuntunClient({
          baseOrigin,
          token: "x".repeat(42) + "\n",
          proofNonce: opaqueNonce,
          signProof: async () => "proof.signature",
          transport: async () => jsonResponse(200, {}, secondNonce),
        }),
    ).toThrow("loopback token is invalid");
  });

  it("admits only exact RFC1918 private unicast HTTPS origins for LAN mode", () => {
    const validOrigins = [
      "https://10.0.0.7:8443",
      "https://172.16.0.1:8443",
      "https://172.31.255.254:8443",
      "https://192.168.1.25:8443",
    ];
    const invalidOrigins = [
      "https://169.254.1.5:8443",
      "https://127.0.0.1:8443",
      "https://224.0.0.1:8443",
      "https://192.0.0.1:8443",
      "https://8.8.8.8:8443",
      "https://tuntun.local:8443",
      "https://tuntun.lan:8443",
      "https://tuntun:8443",
      "http://192.168.1.25:8443",
      "https://192.168.1.25",
    ];

    for (const origin of validOrigins) {
      expect(
        () =>
          new TuntunClient({
            accessMode: "lan_https",
            baseOrigin: origin,
            csrfToken: "c".repeat(43),
            transport: async () => jsonResponse(200, {}, secondNonce),
          }),
      ).not.toThrow();
    }
    for (const origin of invalidOrigins) {
      expect(
        () =>
          new TuntunClient({
            accessMode: "lan_https",
            baseOrigin: origin,
            csrfToken: "c".repeat(43),
            transport: async () => jsonResponse(200, {}, secondNonce),
          }),
        origin,
      ).toThrow("LAN HTTPS origin must be an approved private LAN origin");
    }
  });

  it("rejects HEAD because it is absent from the frozen owner route contract", () => {
    const calls: LoopbackTransportRequest[] = [];
    const proofs: LoopbackProofInput[] = [];
    const client = clientFor([], calls, proofs);
    const raw = client.raw as unknown as UnsafeRaw;

    expect(() =>
      raw("HEAD" as unknown as OwnerApiMethod, "/api/v1/overview"),
    ).toThrow("method is not allowed");
    expect(calls).toEqual([]);
    expect(proofs).toEqual([]);
  });

  it("keeps browser credential and redirect policy fixed at runtime", async () => {
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValue(jsonResponse(200, {status: "ok"}, secondNonce));
    const forgedCredentialRequest = loopbackRequest({
      method: "GET",
      url: `${baseOrigin}/api/v1/overview`,
      headers: {
        Accept: "application/json",
        Authorization: `Tuntun ${token}`,
        DPoP: "proof.signature",
      },
      body: new Uint8Array(),
      credentials: "include",
      redirect: "error",
      cache: "no-store",
      referrerPolicy: "no-referrer",
    });

    await expect(
      browserLoopbackTransport(baseOrigin)(forgedCredentialRequest),
    ).rejects.toThrow("transport credentials are invalid");
    expect(fetchMock).not.toHaveBeenCalled();

    const forgedRequest = loopbackRequest({
      method: "GET",
      url: `${baseOrigin}/api/v1/overview`,
      headers: {
        Accept: "application/json",
        Authorization: `Tuntun ${token}`,
        DPoP: "proof.signature",
      },
      body: new Uint8Array(),
      credentials: "omit",
      redirect: "follow",
      cache: "default",
      referrerPolicy: "unsafe-url",
    });

    await browserLoopbackTransport(baseOrigin)(forgedRequest);

    expect(fetchMock).toHaveBeenCalledWith(
      forgedRequest.url,
      expect.objectContaining({
        credentials: "omit",
        redirect: "error",
        cache: "no-store",
        referrerPolicy: "no-referrer",
        signal: (forgedRequest as RequestWithSignal).signal,
      }),
    );
  });

  it("rejects direct browser transport targets outside the exact loopback API before fetch", async () => {
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValue(jsonResponse(200, {status: "ok"}, secondNonce));
    const forgedRequests = [
      {
        url: "https://evil.example/api/v1/overview",
        headers: {Authorization: `Tuntun ${token}`, DPoP: "proof.signature"},
      },
      {
        url: "http://localhost:8787/api/v1/overview",
        headers: {Authorization: `Tuntun ${token}`, DPoP: "proof.signature"},
      },
      {
        url: `${baseOrigin}/outside`,
        headers: {Authorization: `Tuntun ${token}`, DPoP: "proof.signature"},
      },
    ] as const;

    for (const {url, headers} of forgedRequests) {
      await expect(
        browserLoopbackTransport(baseOrigin)(loopbackRequest({
          method: "GET",
          url,
          headers,
        })),
      ).rejects.toBeInstanceOf(TuntunClientProtocolError);
    }
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("rejects direct browser transport calls to the wrong loopback port before fetch", async () => {
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValue(jsonResponse(200, {status: "ok"}, secondNonce));

    await expect(
      browserLoopbackTransport(baseOrigin)(loopbackRequest({
        method: "GET",
        url: "http://127.0.0.1:8788/api/v1/overview",
        headers: {Authorization: `Tuntun ${token}`, DPoP: "proof.signature"},
      })),
    ).rejects.toBeInstanceOf(TuntunClientProtocolError);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("rejects direct browser transport non-canonical loopback API URLs before fetch", async () => {
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValue(jsonResponse(200, {status: "ok"}, secondNonce));

    for (const path of invalidOwnerApiPaths) {
      if (!path.startsWith("/")) continue;
      if (parserRewrittenOwnerApiPathSet.has(path)) {
        expectUrlParserWouldRewrite(path);
      }
      await expect(
        browserLoopbackTransport(baseOrigin)(loopbackRequest({
          method: "GET",
          url: `${baseOrigin}${path}`,
          headers: {
            Accept: "application/json",
            Authorization: `Tuntun ${token}`,
            DPoP: "proof.signature",
          },
        })),
        path,
      ).rejects.toBeInstanceOf(TuntunClientProtocolError);
    }
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("rejects direct browser transport caller-controlled auth headers before fetch", async () => {
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValue(jsonResponse(200, {status: "ok"}, secondNonce));
    const forgedHeaders: ReadonlyArray<Readonly<Record<string, string>>> = [
      {Accept: "application/json"},
      {Authorization: `Bearer ${token}`, DPoP: "proof.signature"},
      {Authorization: `Tuntun ${token}`, DPoP: "proof.signature", Cookie: "sid=leak"},
      {Authorization: `Tuntun ${token}`, DPoP: "proof\nsignature"},
    ];

    for (const headers of forgedHeaders) {
      await expect(
        browserLoopbackTransport(baseOrigin)(loopbackRequest({
          method: "GET",
          url: `${baseOrigin}/api/v1/overview`,
          headers,
        })),
      ).rejects.toBeInstanceOf(TuntunClientProtocolError);
    }
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("reuses one idempotency key and unchanged payload across one prepared 428", async () => {
    const calls: LoopbackTransportRequest[] = [];
    const proofs: LoopbackProofInput[] = [];
    const client = clientFor(
      [
        jsonResponse(
          428,
          {
            code: "step_up_required",
            prepared_mutation_id: preparedMutationId,
            idempotency_key: idempotencyKey,
            required_assurance: "passkey_verified",
            display_text: "Change the AI hard limit to S$150.00.",
          },
          secondNonce,
        ),
        jsonResponse(200, {state: "saved"}, thirdNonce),
      ],
      calls,
      proofs,
    );
    const payload = {hard_limit_micros_sgd: 150_000_000};

    const result = await client.mutate(
      "PATCH",
      "/api/v1/budget",
      {body: payload},
      async (required) => {
        expect(required.prepared_mutation_id).toBe(preparedMutationId);
        expect(required.required_assurance).toBe("passkey_verified");
        payload.hard_limit_micros_sgd = 100_000_000;
        return stepUpGrantId;
      },
    );

    expect(result).toEqual({state: "saved"});
    expect(calls).toHaveLength(2);
    expect(calls.map(({headers}) => headers["Idempotency-Key"])).toEqual([
      idempotencyKey,
      idempotencyKey,
    ]);
    expect(calls.map(({body}) => decoder.decode(body))).toEqual([
      `{"hard_limit_micros_sgd":150000000,"idempotency_key":"${idempotencyKey}","step_up_grant_id":null}`,
      `{"hard_limit_micros_sgd":150000000,"idempotency_key":"${idempotencyKey}","step_up_grant_id":"${stepUpGrantId}"}`,
    ]);
    expect(proofs.map(({proofNonce}) => proofNonce)).toEqual([
      initialNonce,
      secondNonce,
    ]);
    expect(proofs.map(({body}) => decoder.decode(body))).toEqual(
      calls.map(({body}) => decoder.decode(body)),
    );
    expect(JSON.stringify(calls)).not.toMatch(
      /action_binding|policy_version|parameter_commitment/,
    );
  });

  it("keeps transport body bytes isolated from proof signer mutation", async () => {
    const signerBodySnapshots: Uint8Array[] = [];
    const transportBodySnapshots: Uint8Array[] = [];
    const client = new TuntunClient({
      baseOrigin,
      token,
      proofNonce: initialNonce,
      idempotencyKey: () => idempotencyKey,
      signProof: async (input) => {
        signerBodySnapshots.push(Uint8Array.from(input.body));
        input.body[0] = "[".charCodeAt(0);
        signerBodySnapshots.push(Uint8Array.from(input.body));
        return "proof.mutated.body.signature";
      },
      transport: async (request) => {
        transportBodySnapshots.push(Uint8Array.from(request.body));
        return jsonResponse(200, {state: "saved"}, secondNonce);
      },
    });
    const expectedBody =
      `{"hard_limit_micros_sgd":150000000,"idempotency_key":"${idempotencyKey}",` +
      `"step_up_grant_id":null}`;

    await expect(
      client.mutate(
        "PATCH",
        "/api/v1/budget",
        {body: {hard_limit_micros_sgd: 150_000_000}},
        async () => stepUpGrantId,
      ),
    ).resolves.toEqual({state: "saved"});

    expect(signerBodySnapshots.map((body) => decoder.decode(body))).toEqual([
      expectedBody,
      expectedBody.replace("{", "["),
    ]);
    expect(transportBodySnapshots.map((body) => decoder.decode(body))).toEqual([
      expectedBody,
    ]);
  });

  it("serializes requests so a proof nonce is never reused", async () => {
    const calls: LoopbackTransportRequest[] = [];
    const proofs: LoopbackProofInput[] = [];
    let releaseFirst: (() => void) | undefined;
    const firstReleased = new Promise<void>((resolve) => {
      releaseFirst = resolve;
    });
    const responses = [
      jsonResponse(200, {request: 1}, secondNonce),
      jsonResponse(200, {request: 2}, thirdNonce),
    ];
    const client = new TuntunClient({
      baseOrigin,
      token,
      proofNonce: initialNonce,
      idempotencyKey: () => idempotencyKey,
      signProof: async (input) => {
        proofs.push(input);
        return `proof.${proofs.length}.signature`;
      },
      transport: async (request) => {
        calls.push(request);
        if (calls.length === 1) await firstReleased;
        return responses[calls.length - 1];
      },
    });

    const first = client.request("GET", "/api/v1/overview");
    const second = client.request("GET", "/api/v1/privacy");
    await vi.waitFor(() => expect(calls).toHaveLength(1));
    releaseFirst?.();

    await expect(first).resolves.toEqual({request: 1});
    await expect(second).resolves.toEqual({request: 2});
    expect(proofs.map(({proofNonce}) => proofNonce)).toEqual([
      initialNonce,
      secondNonce,
    ]);
  });

  it("snapshots queued mutation bodies before caller mutation", async () => {
    const calls: LoopbackTransportRequest[] = [];
    let releaseFirst: (() => void) | undefined;
    const firstReleased = new Promise<void>((resolve) => {
      releaseFirst = resolve;
    });
    const responses = [
      jsonResponse(200, {request: 1}, secondNonce),
      jsonResponse(200, {request: 2}, thirdNonce),
    ];
    const client = new TuntunClient({
      baseOrigin,
      token,
      proofNonce: initialNonce,
      idempotencyKey: () => idempotencyKey,
      signProof: async ({proofNonce}) => `proof.${proofNonce}.signature`,
      transport: async (request) => {
        calls.push(request);
        if (calls.length === 1) await firstReleased;
        return responses[calls.length - 1];
      },
    });
    const mutableBody = {hard_limit_micros_sgd: 150_000_000};

    const first = client.request("GET", "/api/v1/overview");
    const second = client.mutate(
      "PATCH",
      "/api/v1/budget",
      {body: mutableBody},
      async () => stepUpGrantId,
    );
    mutableBody.hard_limit_micros_sgd = 100_000_000;
    await vi.waitFor(() => expect(calls).toHaveLength(1));
    releaseFirst?.();

    await first;
    await second;
    expect(decoder.decode(calls[1].body)).toBe(
      `{"hard_limit_micros_sgd":150000000,"idempotency_key":"${idempotencyKey}","step_up_grant_id":null}`,
    );
  });

  it("does not reach transport when the session is cleared during proof signing", async () => {
    const transport = vi.fn<(request: LoopbackTransportRequest) => Promise<Response>>();
    let releaseProof: (() => void) | undefined;
    const proofReleased = new Promise<void>((resolve) => {
      releaseProof = resolve;
    });
    const signProof = vi.fn(async () => {
      await proofReleased;
      return "proof.after-clear.signature";
    });
    const client = new TuntunClient({
      baseOrigin,
      token,
      proofNonce: initialNonce,
      signProof,
      transport,
    });

    const pending = client.request("GET", "/api/v1/overview");
    await vi.waitFor(() => expect(signProof).toHaveBeenCalledOnce());
    client.clear();
    releaseProof?.();

    await expect(pending).rejects.toThrow("cleared during request");
    expect(transport).not.toHaveBeenCalled();
  });

  it("uses only same-origin API paths and an omit-credentials transport", async () => {
    const calls: LoopbackTransportRequest[] = [];
    const proofs: LoopbackProofInput[] = [];
    const localSet = vi.spyOn(Storage.prototype, "setItem");
    const client = clientFor(
      [jsonResponse(200, {status: "ok"}, secondNonce)],
      calls,
      proofs,
    );

    await expect(
      client.request("GET", "/api/v1/audit", {query: {limit: 25}}),
    ).resolves.toEqual({status: "ok"});
    expect(calls[0]).toMatchObject({
      method: "GET",
      url: `${baseOrigin}/api/v1/audit?limit=25`,
      credentials: "omit",
      redirect: "error",
      cache: "no-store",
    });
    expect(calls[0].headers.Authorization).toBe(`Tuntun ${token}`);
    expect(calls[0].headers.DPoP).toBe("proof.1.signature");
    expect(localSet).not.toHaveBeenCalled();

    const request = client.request.bind(client) as unknown as UnsafeRequest;
    for (const path of (
      [
        "https://evil.example/api/v1/audit",
        "//evil.example/api/v1/audit",
        "/outside",
        "/api/v1/audit#fragment",
        "/api/v1//audit",
        "/api/v1/audit%2fsecret",
      ] as const
    )) {
      await expect(request("GET", path)).rejects.toBeInstanceOf(
        TuntunClientProtocolError,
      );
    }
    expect(calls).toHaveLength(1);
  });

  it("rejects public routes absent from the generated contract before signing", async () => {
    const calls: LoopbackTransportRequest[] = [];
    const proofs: LoopbackProofInput[] = [];
    const client = clientFor([], calls, proofs);
    const raw = client.raw.bind(client) as unknown as UnsafeRaw;
    const request = client.request.bind(client) as unknown as UnsafeRequest;
    const mutate = client.mutate.bind(client) as unknown as UnsafeMutate;

    await expect(request("GET", "/api/v1/not-a-route")).rejects.toThrow(
      "owner API route is not registered",
    );
    await expect(
      mutate(
        "PATCH",
        "/api/v1/not-a-route",
        {body: {hard_limit_micros_sgd: 150_000_000}},
        async () => stepUpGrantId,
      ),
    ).rejects.toThrow("owner API mutation route is not registered");
    expect(() => raw("GET", "/api/v1/overview")).toThrow(
      "raw GET route is not allowed",
    );
    expect(proofs).toEqual([]);
    expect(calls).toEqual([]);
  });

  it("materializes generated route templates and canonical query objects exactly", async () => {
    const calls: LoopbackTransportRequest[] = [];
    const proofs: LoopbackProofInput[] = [];
    const client = clientFor(
      [
        jsonResponse(200, {profile_id: "p"}, secondNonce),
        jsonResponse(200, {items: []}, thirdNonce),
        jsonResponse(200, {items: []}, fourthNonce),
      ],
      calls,
      proofs,
    );
    const request = client.request.bind(client) as unknown as UnsafeRequest;

    await expect(
      request("GET", "/api/v1/profiles/{profile_id}", {
        path: {profile_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588f"},
      }),
    ).resolves.toEqual({profile_id: "p"});
    await expect(
      request("GET", "/api/v1/audit", {
        query: {
          categories: ["download", "auth"],
          cursor: null,
          limit: 25,
          outcomes: ["redacted", "allowed"],
        },
      }),
    ).resolves.toEqual({items: []});
    await expect(
      request("GET", "/api/v1/memories", {
        query: {
          consent_health: ["stale", "current"],
          kinds: ["working", "episodic"],
          limit: 10,
          sensitivity_bands: ["personal", "low"],
          states: ["expired", "active"],
        },
      }),
    ).resolves.toEqual({items: []});

    expect(calls.map(({url}) => url)).toEqual([
      `${baseOrigin}/api/v1/profiles/018f6d41-7b0d-7bb7-8c2a-64e7cbf2588f`,
      `${baseOrigin}/api/v1/audit?categories=auth&categories=download&limit=25&outcomes=allowed&outcomes=redacted`,
      `${baseOrigin}/api/v1/memories?consent_health=current&consent_health=stale&kinds=episodic&kinds=working&limit=10&sensitivity_bands=low&sensitivity_bands=personal&states=active&states=expired`,
    ]);
    expect(proofs.map(({url}) => url)).toEqual(calls.map(({url}) => url));
  });

  it("round-trips BackupView handles in backup routes and rejects confirmation labels", async () => {
    const calls: LoopbackTransportRequest[] = [];
    const proofs: LoopbackProofInput[] = [];
    const client = clientFor(
      [
        jsonResponse(200, {state: "verified"}, secondNonce),
        jsonResponse(200, {state: "restored"}, thirdNonce),
      ],
      calls,
      proofs,
    );
    const mutate = client.mutate.bind(client) as unknown as UnsafeMutate;

    await expect(
      mutate(
        "POST",
        "/api/v1/backups/{backup_id}/verify",
        {path: {backup_id: backupHandle}, body: {}},
        async () => stepUpGrantId,
      ),
    ).resolves.toEqual({state: "verified"});
    await expect(
      mutate(
        "POST",
        "/api/v1/backups/{backup_id}/restore",
        {
          path: {backup_id: backupHandle},
          body: {exact_label: backupConfirmationLabel},
        },
        async () => stepUpGrantId,
      ),
    ).resolves.toEqual({state: "restored"});

    expect(calls.map(({url}) => url)).toEqual([
      `${baseOrigin}/api/v1/backups/${backupHandle}/verify`,
      `${baseOrigin}/api/v1/backups/${backupHandle}/restore`,
    ]);
    expect(proofs.map(({url}) => url)).toEqual(calls.map(({url}) => url));

    const invalidCalls: LoopbackTransportRequest[] = [];
    const invalidProofs: LoopbackProofInput[] = [];
    const invalidClient = clientFor(
      [jsonResponse(200, {state: "unexpected"}, secondNonce)],
      invalidCalls,
      invalidProofs,
    );
    const invalidMutate = invalidClient.mutate.bind(invalidClient) as unknown as UnsafeMutate;

    await expect(
      invalidMutate(
        "POST",
        "/api/v1/backups/{backup_id}/verify",
        {path: {backup_id: backupConfirmationLabel}, body: {}},
        async () => stepUpGrantId,
      ),
    ).rejects.toThrow("path parameter is invalid: backup_id");
    expect(invalidProofs).toEqual([]);
    expect(invalidCalls).toEqual([]);
  });

  it("rejects path parameter and query escape hatches before signing", async () => {
    const calls: LoopbackTransportRequest[] = [];
    const proofs: LoopbackProofInput[] = [];
    const client = clientFor([], calls, proofs);
    const request = client.request.bind(client) as unknown as UnsafeRequest;

    for (const options of [
      {},
      {path: {}},
      {path: {profile_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588f", extra: "x"}},
      {path: {profile_id: "../escape"}},
      {path: {profile_id: "has/slash"}},
      {path: {profile_id: "has\\backslash"}},
      {path: {profile_id: "has space"}},
      {path: {profile_id: "has\nnewline"}},
    ]) {
      await expect(
        request("GET", "/api/v1/profiles/{profile_id}", options),
        JSON.stringify(options),
      ).rejects.toThrow("path parameter");
    }
    await expect(
      request("GET", "/api/v1/audit", {query: {limit: 25, debug: true}}),
    ).rejects.toThrow("query parameter is not registered");
    await expect(
      request("GET", "/api/v1/audit", {query: {limit: 101}}),
    ).rejects.toThrow("query parameter is invalid");
    await expect(
      request("GET", "/api/v1/audit", {query: {categories: ["auth", "auth"]}}),
    ).rejects.toThrow("query parameter has duplicate values");
    await expect(
      request("GET", "/api/v1/audit", {query: {categories: ["auth,download"]}}),
    ).rejects.toThrow("query parameter is invalid");
    await expect(
      request("GET", "/api/v1/audit", {query: {categories: ["auth%2Cdownload"]}}),
    ).rejects.toThrow("query parameter is invalid");
    await expect(
      request("GET", "/api/v1/memories", {query: {kinds: ["episodic,working"]}}),
    ).rejects.toThrow("query parameter is invalid");
    await expect(
      request("GET", "/api/v1/memories", {query: {kinds: ["episodic%2Cworking"]}}),
    ).rejects.toThrow("query parameter is invalid");
    expect(proofs).toEqual([]);
    expect(calls).toEqual([]);
  });

  it("rejects oversized URLs and request bodies before proof signing", async () => {
    const calls: LoopbackTransportRequest[] = [];
    const proofs: LoopbackProofInput[] = [];
    const client = clientFor([], calls, proofs);
    const request = client.request.bind(client) as unknown as UnsafeRequest;
    const mutate = client.mutate.bind(client) as unknown as UnsafeMutate;

    await expect(
      request("GET", "/api/v1/audit", {query: {cursor: "x".repeat(9 * 1024)}}),
    ).rejects.toBeInstanceOf(TuntunClientProtocolError);
    await expect(
      mutate(
        "POST",
        "/api/v1/profiles",
        {body: {desired_profile: {display_name: "x".repeat(1024 * 1024)}}},
        async () => stepUpGrantId,
      ),
    ).rejects.toThrow("request body exceeds proof bound");
    expect(proofs).toEqual([]);
    expect(calls).toEqual([]);
  });

  it("rejects generated DTO extra fields and generated bounds before signing", async () => {
    const calls: LoopbackTransportRequest[] = [];
    const proofs: LoopbackProofInput[] = [];
    const client = clientFor([], calls, proofs);
    const request = client.request.bind(client) as unknown as UnsafeRequest;
    const mutate = client.mutate.bind(client) as unknown as UnsafeMutate;

    await expect(
      request("POST", "/api/v1/auth/step-up/pin", {
        body: {
          prepared_mutation_id: preparedMutationId,
          idempotency_key: idempotencyKey,
          pin: "12345678",
          response: "confirm",
        },
      }),
    ).rejects.toThrow("request body field is not generated");
    await expect(
      mutate("PATCH", "/api/v1/budget", {
        body: {hard_limit_micros_sgd: 99_999_999},
      }, async () => stepUpGrantId),
    ).rejects.toThrow("request body field is invalid");
    await expect(
      mutate("POST", "/api/v1/privacy/activate", {
        body: {reason_code: "owner_console", extra: "x"},
      }),
    ).rejects.toThrow("request body field is not generated");
    await expect(
      mutate("POST", "/api/v1/privacy/activate", {
        body: {reason_code: "watchdog"},
      }),
    ).rejects.toThrow("request body field is invalid");
    expect(proofs).toEqual([]);
    expect(calls).toEqual([]);
  });

  it("sends each generated passkey registration capability through signed transport", async () => {
    for (const capability of ownerCredentialCapabilities) {
      const calls: LoopbackTransportRequest[] = [];
      const proofs: LoopbackProofInput[] = [];
      const client = clientFor(
        [
          jsonResponse(
            200,
            {
              public_key_options_json_b64: "b3B0aW9ucw==",
              expires_at: "2026-09-05T00:00:00Z",
            },
            secondNonce,
          ),
        ],
        calls,
        proofs,
      );
      const mutate = client.mutate.bind(client) as unknown as UnsafeMutate;

      await expect(
        mutate(
          "POST",
          "/api/v1/credentials/passkeys/registration/options",
          {body: {capability}},
          async () => {
            throw new Error("step-up should not be requested");
          },
        ),
        capability,
      ).resolves.toEqual({
        public_key_options_json_b64: "b3B0aW9ucw==",
        expires_at: "2026-09-05T00:00:00Z",
      });

      expect(calls, capability).toHaveLength(1);
      expect(proofs, capability).toHaveLength(1);
      expect(calls[0]).toMatchObject({
        method: "POST",
        url: `${baseOrigin}/api/v1/credentials/passkeys/registration/options`,
      });
      expect(decoder.decode(calls[0].body), capability).toBe(
        `{"capability":"${capability}","idempotency_key":"${idempotencyKey}","step_up_grant_id":null}`,
      );
      expect(decoder.decode(proofs[0].body), capability).toBe(
        decoder.decode(calls[0].body),
      );
    }
  });

  it("rejects malformed passkey registration capabilities before signing", async () => {
    const invalidCapabilities = [
      "",
      "watchdog",
      "owner_admin,profile_persona",
      "owner_admin%2Cprofile_persona",
      42,
      true,
      null,
      ["owner_admin"],
      {capability: "owner_admin"},
    ];

    for (const capability of invalidCapabilities) {
      const calls: LoopbackTransportRequest[] = [];
      const proofs: LoopbackProofInput[] = [];
      const client = clientFor([], calls, proofs);
      const mutate = client.mutate.bind(client) as unknown as UnsafeMutate;

      await expect(
        mutate(
          "POST",
          "/api/v1/credentials/passkeys/registration/options",
          {body: {capability}},
          async () => stepUpGrantId,
        ),
        JSON.stringify(capability),
      ).rejects.toThrow("request body field is invalid: capability");
      expect(proofs, JSON.stringify(capability)).toEqual([]);
      expect(calls, JSON.stringify(capability)).toEqual([]);
    }
  });

  it("limits raw GET to generated SSE and consumes one-time downloads boundedly", async () => {
    const calls: LoopbackTransportRequest[] = [];
    const proofs: LoopbackProofInput[] = [];
    const client = clientFor(
      [
        new Response("data: {}\n\n", {
          status: 200,
          headers: {
            "Content-Type": "text/event-stream",
            "DPoP-Nonce": secondNonce,
          },
        }),
        new Response("download", {
          status: 200,
          headers: {
            "Content-Type": "application/octet-stream",
            "DPoP-Nonce": thirdNonce,
          },
        }),
      ],
      calls,
      proofs,
    );
    const raw = client.raw.bind(client) as unknown as UnsafeRaw;
    const download = (client as unknown as {download: UnsafeDownload}).download.bind(client);

    await client.raw("GET", "/api/v1/status/events");
    const downloaded = await download("/api/v1/downloads/{one_time_token}", {
      path: {one_time_token: "download-token-0000000000000000001"},
    });

    expect(decoder.decode(downloaded)).toBe("download");
    expect(calls.map(({url}) => url)).toEqual([
      `${baseOrigin}/api/v1/status/events`,
      `${baseOrigin}/api/v1/downloads/download-token-0000000000000000001`,
    ]);
    expect(calls.map(({headers}) => headers.Accept)).toEqual([
      "text/event-stream",
      "application/json, application/octet-stream",
    ]);
    expect(proofs.map(({url}) => url)).toEqual(calls.map(({url}) => url));
    expect(() =>
      raw("GET", "/api/v1/downloads/{one_time_token}", {
        path: {one_time_token: "download-token-0000000000000000001"},
      }),
    ).toThrow("raw GET route is not allowed");
  });

  it("accepts generated one-time download media variants without content sniffing", async () => {
    for (const [contentType, body] of [
      ["application/json", "{\"kind\":\"audit_export\",\"items\":[]}"],
      ["application/octet-stream", "download"],
    ] as const) {
      const calls: LoopbackTransportRequest[] = [];
      const proofs: LoopbackProofInput[] = [];
      const client = clientFor(
        [
          new Response(body, {
            status: 200,
            headers: {
              "Content-Type": contentType,
              "DPoP-Nonce": secondNonce,
            },
          }),
        ],
        calls,
        proofs,
      );
      const download = (client as unknown as {download: UnsafeDownload}).download.bind(client);

      const downloaded = await download("/api/v1/downloads/{one_time_token}", {
        path: {one_time_token: "download-token-0000000000000000001"},
      });

      expect(decoder.decode(downloaded), contentType).toBe(body);
      expect(calls[0].headers.Accept, contentType).toBe(
        "application/json, application/octet-stream",
      );
      expect(proofs[0].url, contentType).toBe(calls[0].url);
    }

    const client = clientFor(
      [
        new Response("not a generated download", {
          status: 200,
          headers: {
            "Content-Type": "text/plain",
            "DPoP-Nonce": secondNonce,
          },
        }),
      ],
      [],
      [],
    ) as unknown as {download: UnsafeDownload};

    await expect(
      client.download("/api/v1/downloads/{one_time_token}", {
        path: {one_time_token: "download-token-0000000000000000001"},
      }),
    ).rejects.toThrow("response media does not match generated contract");
  });

  it("enforces the generated one-time download token grammar before signing", async () => {
    const invalidTokens = [
      ".".repeat(32),
      "!".repeat(32),
      "a".repeat(31) + "\u00e9",
      "a".repeat(31) + " ",
      "a".repeat(31) + "/",
      "",
      "a".repeat(513),
    ];

    for (const oneTimeToken of invalidTokens) {
      const calls: LoopbackTransportRequest[] = [];
      const proofs: LoopbackProofInput[] = [];
      const client = clientFor([], calls, proofs);
      const download = (client as unknown as {download: UnsafeDownload}).download.bind(client);

      await expect(
        (async () =>
          download("/api/v1/downloads/{one_time_token}", {
            path: {one_time_token: oneTimeToken},
          }))(),
        JSON.stringify(oneTimeToken),
      ).rejects.toThrow("path parameter is invalid: one_time_token");
      expect(proofs, JSON.stringify(oneTimeToken)).toEqual([]);
      expect(calls, JSON.stringify(oneTimeToken)).toEqual([]);
    }

    const minimumToken = "AZaz09_-".repeat(4);
    const maximumToken = "A".repeat(510) + "_-";
    const calls: LoopbackTransportRequest[] = [];
    const proofs: LoopbackProofInput[] = [];
    const client = clientFor(
      [
        new Response("minimum", {
          status: 200,
          headers: {
            "Content-Type": "application/octet-stream",
            "DPoP-Nonce": secondNonce,
          },
        }),
        new Response("maximum", {
          status: 200,
          headers: {
            "Content-Type": "application/octet-stream",
            "DPoP-Nonce": thirdNonce,
          },
        }),
      ],
      calls,
      proofs,
    );
    const download = (client as unknown as {download: UnsafeDownload}).download.bind(client);

    expect(
      decoder.decode(
        await download("/api/v1/downloads/{one_time_token}", {
          path: {one_time_token: minimumToken},
        }),
      ),
    ).toBe("minimum");
    expect(
      decoder.decode(
        await download("/api/v1/downloads/{one_time_token}", {
          path: {one_time_token: maximumToken},
        }),
      ),
    ).toBe("maximum");
    expect(proofs.map(({url}) => url)).toEqual([
      `${baseOrigin}/api/v1/downloads/${minimumToken}`,
      `${baseOrigin}/api/v1/downloads/${maximumToken}`,
    ]);
    expect(calls.map(({url}) => url)).toEqual(proofs.map(({url}) => url));
  });

  it("requires exact generated success status and media before returning results", async () => {
    const read = clientFor([noContentResponse(secondNonce)], [], []);
    await expect(read.request("GET", "/api/v1/overview")).rejects.toThrow(
      "response status does not match generated contract",
    );

    const deleteMemory = clientFor(
      [jsonResponse(200, {deleted: true}, secondNonce)],
      [],
      [],
    );
    await expect(
      deleteMemory.mutate(
        "DELETE",
        "/api/v1/memories/{memory_id}",
        {path: {memory_id: "memh_v1_alpha"}, body: {}},
        async () => stepUpGrantId,
      ),
    ).rejects.toThrow("response status does not match generated contract");

    const sse = clientFor(
      [
        new Response("{}", {
          status: 200,
          headers: {
            "Content-Type": "application/json",
            "DPoP-Nonce": secondNonce,
          },
        }),
      ],
      [],
      [],
    );
    await expect(sse.raw("GET", "/api/v1/status/events")).rejects.toThrow(
      "response media does not match generated contract",
    );

    const downloadClient = clientFor(
      [
        new Response("data: {}\n\n", {
          status: 200,
          headers: {
            "Content-Type": "text/event-stream",
            "DPoP-Nonce": secondNonce,
          },
        }),
      ],
      [],
      [],
    ) as unknown as {download: UnsafeDownload};
    const download = downloadClient.download.bind(downloadClient);
    await expect(
      download("/api/v1/downloads/{one_time_token}", {
        path: {one_time_token: "download-token-0000000000000000001"},
      }),
    ).rejects.toThrow("response media does not match generated contract");
  });

  it("applies the nonrenewable request deadline to one-time download body consumption", async () => {
    vi.useFakeTimers();
    const calls: LoopbackTransportRequest[] = [];
    const cancels = vi.fn<() => void>();
    const client = clientFromOptions({
      baseOrigin,
      token,
      proofNonce: initialNonce,
      requestTimeoutMs: 100,
      signProof: async () => "proof.download.timeout.signature",
      transport: async (request) => {
        calls.push(request);
        return hangingDownloadResponse(secondNonce, cancels);
      },
    });
    const download = (client as unknown as {download: UnsafeDownload}).download.bind(client);

    const observed = download("/api/v1/downloads/{one_time_token}", {
      path: {one_time_token: "download-token-0000000000000000001"},
    }).catch((error: unknown) => error);

    await flushMicrotasks();
    expect(calls).toHaveLength(1);
    await vi.advanceTimersByTimeAsync(101);
    await expect(promiseState(observed)).resolves.toBe("fulfilled");
    const error = await observed;

    expect(error).toBeInstanceOf(TuntunClientProtocolError);
    expect((error as Error).message).toContain("timed out");
    expect(cancels).toHaveBeenCalledOnce();
    expect(vi.getTimerCount()).toBe(0);
    await expect(client.request("GET", "/api/v1/privacy")).rejects.toThrow(
      "session is cleared",
    );
  });

  it("request rejects non-generated owner API paths before signing", async () => {
    const calls: LoopbackTransportRequest[] = [];
    const proofs: LoopbackProofInput[] = [];
    const client = clientFor(
      invalidOwnerApiPaths.map(() =>
        jsonResponse(200, {status: "unexpected"}, secondNonce),
      ),
      calls,
      proofs,
    );
    const request = client.request.bind(client) as unknown as UnsafeRequest;

    for (const path of invalidOwnerApiPaths) {
      if (parserRewrittenOwnerApiPathSet.has(path)) {
        expectUrlParserWouldRewrite(path);
      }
      await expect(request("GET", path), path).rejects.toThrow(
        "owner API route is not registered",
      );
    }
    expect(proofs).toEqual([]);
    expect(calls).toEqual([]);
  });

  it("raw rejects non-generated owner API paths before signing", async () => {
    const calls: LoopbackTransportRequest[] = [];
    const proofs: LoopbackProofInput[] = [];
    const client = clientFor(
      invalidOwnerApiPaths.map(() =>
        new Response("data: {}\n\n", {
          status: 200,
          headers: {
            "Content-Type": "text/event-stream",
            "DPoP-Nonce": secondNonce,
          },
        }),
      ),
      calls,
      proofs,
    );
    const raw = client.raw.bind(client) as unknown as UnsafeRaw;

    for (const path of invalidOwnerApiPaths) {
      if (parserRewrittenOwnerApiPathSet.has(path)) {
        expectUrlParserWouldRewrite(path);
      }
      expect(
        () => raw("GET", path),
        path,
      ).toThrow("raw GET route is not allowed");
    }
    expect(proofs).toEqual([]);
    expect(calls).toEqual([]);
  });

  it("mutate rejects non-generated owner API paths before signing", async () => {
    const calls: LoopbackTransportRequest[] = [];
    const proofs: LoopbackProofInput[] = [];
    const client = clientFor(
      invalidOwnerApiPaths.map(() =>
        jsonResponse(200, {status: "unexpected"}, secondNonce),
      ),
      calls,
      proofs,
    );
    const mutate = client.mutate.bind(client) as unknown as UnsafeMutate;

    for (const path of invalidOwnerApiPaths) {
      if (parserRewrittenOwnerApiPathSet.has(path)) {
        expectUrlParserWouldRewrite(path);
      }
      await expect(
        mutate(
          "PATCH",
          path,
          {body: {hard_limit_micros_sgd: 150_000_000}},
          async () => stepUpGrantId,
        ),
        path,
      ).rejects.toThrow("owner API mutation route is not registered");
    }
    expect(proofs).toEqual([]);
    expect(calls).toEqual([]);
  });

  it("sets fixed raw Accept headers without caller-controlled header input", async () => {
    const calls: LoopbackTransportRequest[] = [];
    const proofs: LoopbackProofInput[] = [];
    const client = clientFor(
      [
        new Response("data: {}\n\n", {
          status: 200,
          headers: {
            "Content-Type": "text/event-stream",
            "DPoP-Nonce": secondNonce,
          },
        }),
      ],
      calls,
      proofs,
    );
    const raw = client.raw.bind(client) as unknown as UnsafeRaw;

    await client.raw("GET", "/api/v1/status/events");
    expect(calls[0].headers.Accept).toBe("text/event-stream");

    expect(() =>
      raw("GET", "/api/v1/status/events", {
        Cookie: "tuntun_session=forbidden",
      }),
    ).toThrow("request option is not generated");
    expect(calls).toHaveLength(1);
  });

  it("permits only exact authenticated step-up protocol POST routes through request", async () => {
    const calls: LoopbackTransportRequest[] = [];
    const proofs: LoopbackProofInput[] = [];
    const requestBody = {prepared_mutation_id: preparedMutationId, idempotency_key: idempotencyKey};
    const client = clientFor(
      [
        jsonResponse(200, {step_up_grant_id: stepUpGrantId}, secondNonce),
        jsonResponse(200, {step_up_grant_id: stepUpGrantId}, thirdNonce),
        jsonResponse(
          200,
          {public_key_options_json_b64: "AA==", expires_at: "2026-09-05T00:00:00Z"},
          fourthNonce,
        ),
        jsonResponse(200, {step_up_grant_id: stepUpGrantId}, fifthNonce),
      ],
      calls,
      proofs,
    );
    const request = client.request.bind(client) as unknown as UnsafeRequest;

    await expect(
      request<{step_up_grant_id: string}>(
        "POST",
        "/api/v1/auth/step-up/confirmation",
        {body: {...requestBody, response: "confirm"}},
      ),
    ).resolves.toEqual({step_up_grant_id: stepUpGrantId});
    await expect(
      request<{step_up_grant_id: string}>("POST", "/api/v1/auth/step-up/pin", {
        body: {
          ...requestBody,
          pin: "12345678",
        },
      }),
    ).resolves.toEqual({step_up_grant_id: stepUpGrantId});
    await expect(
      request<{public_key_options_json_b64: string}>(
        "POST",
        "/api/v1/auth/step-up/passkey/options",
        {body: requestBody},
      ),
    ).resolves.toEqual({
      public_key_options_json_b64: "AA==",
      expires_at: "2026-09-05T00:00:00Z",
    });
    await expect(
      request<{step_up_grant_id: string}>(
        "POST",
        "/api/v1/auth/step-up/passkey/verify",
        {
          body: {
            ...requestBody,
            assertion: {client_data_json_b64: "Y2xpZW50", signature_b64: "c2ln"},
          },
        },
      ),
    ).resolves.toEqual({step_up_grant_id: stepUpGrantId});

    expect(calls.map(({method, url}) => [method, url])).toEqual([
      ["POST", `${baseOrigin}/api/v1/auth/step-up/confirmation`],
      ["POST", `${baseOrigin}/api/v1/auth/step-up/pin`],
      ["POST", `${baseOrigin}/api/v1/auth/step-up/passkey/options`],
      ["POST", `${baseOrigin}/api/v1/auth/step-up/passkey/verify`],
    ]);
    expect(calls.map(({headers}) => headers["Idempotency-Key"])).toEqual([
      undefined,
      undefined,
      undefined,
      undefined,
    ]);
    expect(calls.map(({body}) => decoder.decode(body))).toEqual([
      `{"idempotency_key":"${idempotencyKey}","prepared_mutation_id":"${preparedMutationId}","response":"confirm"}`,
      `{"idempotency_key":"${idempotencyKey}","pin":"12345678","prepared_mutation_id":"${preparedMutationId}"}`,
      `{"idempotency_key":"${idempotencyKey}","prepared_mutation_id":"${preparedMutationId}"}`,
      `{"assertion":{"client_data_json_b64":"Y2xpZW50","signature_b64":"c2ln"},"idempotency_key":"${idempotencyKey}","prepared_mutation_id":"${preparedMutationId}"}`,
    ]);
    expect(proofs.map(({body}) => decoder.decode(body))).toEqual(
      calls.map(({body}) => decoder.decode(body)),
    );
    expect(JSON.stringify(calls)).not.toMatch(
      /action_binding|policy_version|parameter_commitment|step_up_grant_id/,
    );
  });

  it("logs out with an exact no-content protocol POST and clears retained credentials", async () => {
    const calls: LoopbackTransportRequest[] = [];
    const proofs: LoopbackProofInput[] = [];
    const client = clientFor([noContentResponse(secondNonce)], calls, proofs);
    const logout = (client as unknown as {logout: () => Promise<void>}).logout;

    await expect(logout.call(client)).resolves.toBeUndefined();

    expect(calls).toHaveLength(1);
    expect(calls[0]).toMatchObject({
      method: "POST",
      url: `${baseOrigin}/api/v1/auth/logout`,
    });
    expect(calls[0].body.byteLength).toBe(0);
    expect(calls[0].headers["Content-Type"]).toBeUndefined();
    expect(proofs.map(({proofNonce}) => proofNonce)).toEqual([initialNonce]);
    await expect(client.request("GET", "/api/v1/overview")).rejects.toThrow(
      "session is cleared",
    );
  });

  it("keeps public raw and request mutation surfaces closed before proof signing", async () => {
    const calls: LoopbackTransportRequest[] = [];
    const proofs: LoopbackProofInput[] = [];
    const client = clientFor([], calls, proofs);
    const raw = client.raw.bind(client) as unknown as UnsafeRaw;
    const request = client.request.bind(client) as unknown as UnsafeRequest;

    expect(() =>
      raw("PATCH", "/api/v1/budget", {body: {hard_limit_micros_sgd: 150_000_000}}),
    ).toThrow("raw requests are read-only");
    expect(() =>
      raw("GET", "/api/v1/status/events", {body: {subject_id: idempotencyKey}}),
    ).toThrow("raw requests are bodyless");
    await expect(
      request("POST", "/api/v1/privacy/activate", {body: {enabled: true}}),
    ).rejects.toThrow("protocol POST route is not allowed");
    await expect(
      request("POST", "/api/v1/auth/step-up/pin?debug=true", {
        body: {
          prepared_mutation_id: preparedMutationId,
          idempotency_key: idempotencyKey,
          pin: "12345678",
        },
      }),
    ).rejects.toThrow("protocol POST route is not allowed");
    await expect(
      request("POST", "/api/v1/auth/step-up/pin", {
        body: {
          prepared_mutation_id: preparedMutationId,
          idempotency_key: idempotencyKey,
          nested: {policy_version: 1},
        },
      }),
    ).rejects.toThrow("server-authority field");
    await expect(
      request("POST", "/api/v1/auth/step-up/pin", {body: "not-an-object"}),
    ).rejects.toThrow("protocol POST body must be a JSON object");
    await expect(
      request("GET", "/api/v1/overview", {body: {subject_id: idempotencyKey}}),
    ).rejects.toThrow("read requests are bodyless GET");
    expect(proofs).toEqual([]);
    expect(calls).toEqual([]);
  });

  it("rejects browser-authored authority fields before signing or transport", async () => {
    const calls: LoopbackTransportRequest[] = [];
    const proofs: LoopbackProofInput[] = [];
    const client = clientFor([], calls, proofs);
    const mutate = client.mutate.bind(client) as unknown as UnsafeMutate;

    await expect(
      mutate(
        "PATCH",
        "/api/v1/budget",
        {body: {desired_budget: {hard_limit_micros_sgd: 150_000_000, policy_version: 9}}},
        async () => stepUpGrantId,
      ),
    ).rejects.toThrow("server-authority field");
    expect(proofs).toEqual([]);
    expect(calls).toEqual([]);
  });

  it("fails closed and clears the session when the server nonce is absent or reused", async () => {
    for (const headers of [
      new Headers({"Content-Type": "application/json"}),
      new Headers({"Content-Type": "application/json", "DPoP-Nonce": initialNonce}),
    ]) {
      const calls: LoopbackTransportRequest[] = [];
      const proofs: LoopbackProofInput[] = [];
      const client = clientFor(
        [new Response("{}", {status: 200, headers})],
        calls,
        proofs,
      );

      await expect(client.request("GET", "/api/v1/overview")).rejects.toThrow(
        "fresh proof nonce",
      );
      await expect(client.request("GET", "/api/v1/overview")).rejects.toThrow(
        "session is cleared",
      );
      expect(calls).toHaveLength(1);
    }
  });

  it("bounds and validates response bytes before JSON parsing", async () => {
    const cases = [
      new Response("{}", {
        status: 200,
        headers: {
          "Content-Type": "application/json",
          "Content-Length": String(1024 * 1024 + 1),
          "DPoP-Nonce": secondNonce,
        },
      }),
      new Response("{}", {
        status: 200,
        headers: {
          "Content-Type": "application/json",
          "Content-Length": "3",
          "DPoP-Nonce": secondNonce,
        },
      }),
      new Response(new Uint8Array([0xff]), {
        status: 200,
        headers: {
          "Content-Type": "application/json",
          "DPoP-Nonce": secondNonce,
        },
      }),
    ];

    for (const response of cases) {
      const calls: LoopbackTransportRequest[] = [];
      const proofs: LoopbackProofInput[] = [];
      const client = clientFor([response], calls, proofs);
      await expect(client.request("GET", "/api/v1/overview")).rejects.toBeInstanceOf(
        TuntunClientProtocolError,
      );
    }
  });

  it("clears the session after an ambiguous transport failure", async () => {
    const transport = vi.fn(async () => {
      throw new Error("connection reset after write");
    });
    const client = new TuntunClient({
      baseOrigin,
      token,
      proofNonce: initialNonce,
      signProof: async () => "proof.transport.signature",
      transport,
    });

    await expect(
      client.mutate("POST", "/api/v1/privacy/activate", {
        body: {reason_code: "owner_console"},
      }),
    ).rejects.toThrow("outcome is ambiguous");
    await expect(client.request("GET", "/api/v1/overview")).rejects.toThrow(
      "session is cleared",
    );
    expect(transport).toHaveBeenCalledOnce();
  });

  it("rejects configured request deadlines outside the fixed bounds", () => {
    const options = (requestTimeoutMs: number): ClientOptionsForTest => ({
      baseOrigin,
      token,
      proofNonce: initialNonce,
      requestTimeoutMs,
      signProof: async () => "proof.timeout.signature",
      transport: async () => jsonResponse(200, {}, secondNonce),
    });

    expect(() => clientFromOptions(options(99))).toThrow("request timeout");
    expect(() => clientFromOptions(options(30_001))).toThrow("request timeout");
    expect(() => clientFromOptions(options(100))).not.toThrow();
    expect(() => clientFromOptions(options(30_000))).not.toThrow();
  });

  it("times out a hung proof signer, clears the session, and unblocks the nonce queue", async () => {
    vi.useFakeTimers();
    const proofs: LoopbackProofInput[] = [];
    const transport = vi.fn<(request: LoopbackTransportRequest) => Promise<Response>>();
    const client = clientFromOptions({
      baseOrigin,
      token,
      proofNonce: initialNonce,
      requestTimeoutMs: 100,
      signProof: async (input) => {
        proofs.push(input);
        return pendingPromise();
      },
      transport,
    });

    const pending = client.request("GET", "/api/v1/overview");
    const observed = pending.catch((error: unknown) => error);

    await flushMicrotasks();
    expect(proofs).toHaveLength(1);
    await vi.advanceTimersByTimeAsync(101);
    await expect(promiseState(observed)).resolves.toBe("fulfilled");
    const error = await observed;

    expect(error).toBeInstanceOf(TuntunClientProtocolError);
    expect((error as Error).message).toContain("timed out");
    expect(transport).not.toHaveBeenCalled();
    expect(vi.getTimerCount()).toBe(0);
    await expect(client.request("GET", "/api/v1/privacy")).rejects.toThrow(
      "session is cleared",
    );
  });

  it("times out and aborts a hung transport without permanently wedging the nonce queue", async () => {
    vi.useFakeTimers();
    const calls: LoopbackTransportRequest[] = [];
    let transportSignal: AbortSignal | undefined;
    const client = clientFromOptions({
      baseOrigin,
      token,
      proofNonce: initialNonce,
      requestTimeoutMs: 100,
      signProof: async () => "proof.timeout.signature",
      transport: async (request) => {
        calls.push(request);
        transportSignal = (request as RequestWithSignal).signal;
        return pendingPromise();
      },
    });

    const pending = client.request("GET", "/api/v1/overview");
    const observed = pending.catch((error: unknown) => error);

    await flushMicrotasks();
    expect(calls).toHaveLength(1);
    expect(transportSignal).toBeInstanceOf(AbortSignal);
    expect(transportSignal?.aborted).toBe(false);
    await vi.advanceTimersByTimeAsync(101);
    expect(transportSignal?.aborted).toBe(true);
    await expect(promiseState(observed)).resolves.toBe("fulfilled");
    const error = await observed;

    expect(error).toBeInstanceOf(TuntunClientProtocolError);
    expect((error as Error).message).toContain("timed out");
    expect(vi.getTimerCount()).toBe(0);
    await expect(client.request("GET", "/api/v1/privacy")).rejects.toThrow(
      "session is cleared",
    );
  });

  it("applies the request deadline to success, error, and 428 body reads", async () => {
    vi.useFakeTimers();
    const bodyReadCases: ReadonlyArray<
      Readonly<{
        name: string;
        start: (
          client: TuntunClient,
          stepUp: (required: StepUpRequired) => Promise<string>,
        ) => Promise<unknown>;
      }>
    > = [
      {
        name: "success",
        start: (client) => client.request("GET", "/api/v1/overview"),
      },
      {
        name: "error",
        start: (client) => client.request("GET", "/api/v1/overview"),
      },
      {
        name: "428",
        start: (client, stepUp) =>
          client.mutate(
            "PATCH",
            "/api/v1/budget",
            {body: {hard_limit_micros_sgd: 150_000_000}},
            stepUp,
          ),
      },
    ];

    for (const [index, {name, start}] of bodyReadCases.entries()) {
      const cancels = vi.fn<() => void>();
      const calls: LoopbackTransportRequest[] = [];
      const stepUp = vi.fn(async () => stepUpGrantId);
      const client = clientFromOptions({
        baseOrigin,
        token,
        proofNonce: initialNonce,
        requestTimeoutMs: 100,
        signProof: async () => `proof.${name}.signature`,
        transport: async (request) => {
          calls.push(request);
          return hangingJsonResponse(
            index === 0 ? 200 : index === 1 ? 500 : 428,
            secondNonce,
            cancels,
          );
        },
      });

      const observed = start(client, stepUp).catch((error: unknown) => error);

      await flushMicrotasks();
      expect(calls, name).toHaveLength(1);
      await vi.advanceTimersByTimeAsync(101);
      await expect(promiseState(observed), name).resolves.toBe("fulfilled");
      const error = await observed;

      expect(error, name).toBeInstanceOf(TuntunClientProtocolError);
      expect((error as Error).message, name).toContain("timed out");
      expect(cancels, name).toHaveBeenCalledOnce();
      expect(stepUp, name).not.toHaveBeenCalled();
      expect(vi.getTimerCount(), name).toBe(0);
      await expect(client.request("GET", "/api/v1/privacy"), name).rejects.toThrow(
        "session is cleared",
      );
      expect(calls, name).toHaveLength(1);
    }
  });

  it("clears logout credentials in finally for failed, malformed, timeout, and protocol outcomes", async () => {
    const cases: ReadonlyArray<
      Readonly<{
        name: string;
        requestTimeoutMs?: number;
        signProof: () => Promise<string>;
        transport: (request: LoopbackTransportRequest) => Promise<Response>;
        advance?: () => Promise<void>;
      }>
    > = [
      {
        name: "non-OK",
        signProof: async () => "proof.logout.nonok.signature",
        transport: async () =>
          jsonResponse(500, {status: "server_error"}, secondNonce),
      },
      {
        name: "malformed streaming response",
        signProof: async () => "proof.logout.streaming.signature",
        transport: async () =>
          new Response(new ReadableStream<Uint8Array>(), {
            status: 200,
            headers: {
              "Content-Type": "text/event-stream",
              "DPoP-Nonce": secondNonce,
            },
          }),
      },
      {
        name: "timeout",
        requestTimeoutMs: 100,
        signProof: async () => "proof.logout.timeout.signature",
        transport: async () => pendingPromise(),
        advance: async () => {
          await vi.advanceTimersByTimeAsync(101);
        },
      },
      {
        name: "protocol",
        signProof: async () => "proof\ninvalid",
        transport: async () => noContentResponse(secondNonce),
      },
    ];

    for (const {name, requestTimeoutMs, signProof, transport, advance} of cases) {
      if (advance !== undefined) vi.useFakeTimers();
      const calls: LoopbackTransportRequest[] = [];
      let signProofCalls = 0;
      const client = clientFromOptions({
        baseOrigin,
        token,
        proofNonce: initialNonce,
        requestTimeoutMs,
        signProof: async () => {
          signProofCalls += 1;
          if (signProofCalls === 1) return signProof();
          return "proof.after-logout.signature";
        },
        transport: async (request) => {
          calls.push(request);
          if (calls.length === 1) return transport(request);
          return jsonResponse(200, {status: "still-authenticated"}, thirdNonce);
        },
      });

      const observed = client.logout().catch((error: unknown) => error);
      await flushMicrotasks();
      await advance?.();
      await expect(observed, name).resolves.toBeInstanceOf(Error);
      await expect(client.request("GET", "/api/v1/overview"), name).rejects.toThrow(
        "session is cleared",
      );
      expect(calls, name).toHaveLength(name === "protocol" ? 0 : 1);
      if (advance !== undefined) vi.useRealTimers();
    }
  });

  it("does not retry when step-up returns a malformed grant identifier", async () => {
    const calls: LoopbackTransportRequest[] = [];
    const proofs: LoopbackProofInput[] = [];
    const client = clientFor(
      [
        jsonResponse(
          428,
          {
            code: "step_up_required",
            prepared_mutation_id: preparedMutationId,
            idempotency_key: idempotencyKey,
            required_assurance: "confirmed",
            display_text: "Confirm.",
          },
          secondNonce,
        ),
      ],
      calls,
      proofs,
    );

    await expect(
      client.mutate(
        "PATCH",
        "/api/v1/budget",
        {body: {hard_limit_micros_sgd: 150_000_000}},
        async () => "not-a-grant",
      ),
    ).rejects.toThrow("step-up grant id is invalid");
    expect(calls).toHaveLength(1);
  });

  it("rejects malformed 428 bodies and a second preparation response", async () => {
    const malformedCalls: LoopbackTransportRequest[] = [];
    const malformedProofs: LoopbackProofInput[] = [];
    const malformed = clientFor(
      [
        jsonResponse(
          428,
          {
            code: "step_up_required",
            prepared_mutation_id: preparedMutationId,
            idempotency_key: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588e",
            required_assurance: "confirmed",
            display_text: "Confirm.",
          },
          secondNonce,
        ),
      ],
      malformedCalls,
      malformedProofs,
    );
    await expect(
      malformed.mutate(
        "PATCH",
        "/api/v1/budget",
        {body: {hard_limit_micros_sgd: 150_000_000}},
        async () => stepUpGrantId,
      ),
    ).rejects.toThrow("idempotency mismatch");

    const repeatedCalls: LoopbackTransportRequest[] = [];
    const repeatedProofs: LoopbackProofInput[] = [];
    const required = {
      code: "step_up_required",
      prepared_mutation_id: preparedMutationId,
      idempotency_key: idempotencyKey,
      required_assurance: "confirmed",
      display_text: "Confirm.",
    };
    const repeated = clientFor(
      [
        jsonResponse(428, required, secondNonce),
        jsonResponse(428, required, thirdNonce),
      ],
      repeatedCalls,
      repeatedProofs,
    );
    await expect(
      repeated.mutate(
        "PATCH",
        "/api/v1/budget",
        {body: {hard_limit_micros_sgd: 150_000_000}},
        async () => stepUpGrantId,
      ),
    ).rejects.toThrow("prepared mutation changed or expired");
  });

  it("clear makes retained client references unusable", async () => {
    const calls: LoopbackTransportRequest[] = [];
    const proofs: LoopbackProofInput[] = [];
    const client = clientFor([], calls, proofs);

    client.clear();

    await expect(client.request("GET", "/api/v1/overview")).rejects.toThrow(
      "session is cleared",
    );
    expect(calls).toEqual([]);
  });
});
