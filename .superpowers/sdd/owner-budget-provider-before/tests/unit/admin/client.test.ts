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
  downloadTimeoutMs?: number;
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
        "Content-Disposition": 'attachment; filename="profile-export.ttbk"',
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

function controlled<T>() {
  let resolve!: (value: T) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((yes, no) => {resolve = yes; reject = no;});
  return {promise, resolve, reject};
}

describe("scoped download cancellation", () => {
  const route = "/api/v1/downloads/{one_time_token}";
  const wire = {path: {one_time_token: "download-token-0000000000000000001"}};
  const fixture = (nonce: string, bytes = new Uint8Array([1, 2, 3])) => new Response(bytes, {
    headers: {"Content-Type": "application/octet-stream", "Content-Disposition": 'attachment; filename="profile-export.ttbk"', "DPoP-Nonce": nonce},
  });
  const drain = async () => {for (let index = 0; index < 50; index++) await Promise.resolve();};

  it("rejects an already aborted caller without signing or I/O and keeps authority", async () => {
    const scope = new AbortController(); scope.abort("private reason");
    const signProof = vi.fn(async () => "proof.signature");
    const transport = vi.fn(async () => fixture(secondNonce));
    const client = clientFromOptions({baseOrigin, token, proofNonce: initialNonce, signProof, transport});
    const result = client.downloadArtifact(route, wire, {signal: scope.signal}).catch((error: unknown) => error);
    try {
      await drain();
      expect(await result).toMatchObject({message: "download cancelled"});
      expect(signProof).not.toHaveBeenCalled(); expect(transport).not.toHaveBeenCalled();
      expect(client.isAuthenticated()).toBe(true);
    } finally {client.clear();}
  });

  it("promptly cancels a queued caller while retaining the internal download order", async () => {
    const firstCancel = vi.fn();
    const firstResponse = hangingDownloadResponse(secondNonce, firstCancel);
    const calls: LoopbackTransportRequest[] = [];
    const client = clientFromOptions({baseOrigin, token, proofNonce: initialNonce,
      signProof: async () => "proof.signature", transport: async request => {
        calls.push(request); return calls.length === 1 ? firstResponse : fixture(thirdNonce);
      }});
    const firstScope = new AbortController();
    const first = client.downloadArtifact(route, wire, {signal: firstScope.signal}).catch((e: unknown) => e);
    await drain();
    const scope = new AbortController();
    const queued = client.downloadArtifact(route, wire, {signal: scope.signal}).catch((e: unknown) => e);
    const third = client.downloadArtifact(route, wire).catch((e: unknown) => e);
    try {
      scope.abort(); await drain();
      expect(await promiseState(queued)).toBe("fulfilled");
      expect(await queued).toMatchObject({message: "download cancelled"});
      expect(calls).toHaveLength(1); expect(firstResponse.body?.locked).toBe(true);
      firstScope.abort(); await first;
      expect(await third).toMatchObject({bytes: new Uint8Array([1, 2, 3])});
      expect(calls).toHaveLength(2); expect(firstCancel).toHaveBeenCalledOnce();
      expect(client.isAuthenticated()).toBe(true);
    } finally {client.clear();}
  });

  it.each(["control queue", "proof signing"] as const)("preserves the unsent nonce when cancelled during %s", async phase => {
    const signing = controlled<string>(); const started = controlled<void>();
    const proofs: LoopbackProofInput[] = []; const calls: LoopbackTransportRequest[] = [];
    const client = clientFromOptions({baseOrigin, token, proofNonce: initialNonce,
      signProof: async input => {proofs.push(input); if (proofs.length === 1) {started.resolve(); return signing.promise;} return "proof.signature";},
      transport: async request => {calls.push(request); return jsonResponse(200, {}, calls.length === 1 ? secondNonce : thirdNonce);}});
    const blocker = phase === "control queue" ? client.read("/api/v1/overview") : undefined;
    const scope = new AbortController();
    const result = client.downloadArtifact(route, wire, {signal: scope.signal}).catch((e: unknown) => e);
    await started.promise;
    try {
      scope.abort(); await drain();
      expect(await promiseState(result)).toBe("fulfilled");
      expect(await result).toMatchObject({message: "download cancelled"});
      expect(calls).toHaveLength(0); expect(client.isAuthenticated()).toBe(true);
      signing.resolve("proof.signature"); await blocker; await drain();
      await client.read("/api/v1/overview");
      expect(calls.every(call => call.url.endsWith("/overview"))).toBe(true);
      expect(proofs.at(-1)?.proofNonce).toBe(phase === "control queue" ? secondNonce : initialNonce);
    } finally {signing.resolve("proof.signature"); client.clear(); await blocker?.catch(() => undefined);}
  });

  it.each(["reject", "late response"] as const)("clears uncertain authority immediately after dispatch with %s", async outcome => {
    const pending = controlled<Response>(); const dispatched = controlled<AbortSignal>(); const cancel = vi.fn();
    const cleared = vi.fn(); const scope = new AbortController();
    const client = clientFromOptions({baseOrigin, token, proofNonce: initialNonce,
      onAuthenticationCleared: cleared, signProof: async () => "proof.signature",
      transport: async request => {dispatched.resolve(request.signal); return pending.promise;}});
    const result = client.downloadArtifact(route, wire, {signal: scope.signal}).catch((e: unknown) => e);
    const signal = await dispatched.promise;
    try {
      scope.abort("never expose this"); await drain();
      expect(await promiseState(result)).toBe("fulfilled");
      expect(await result).toMatchObject({message: "download cancelled"});
      expect(signal.aborted).toBe(true); expect(client.isAuthenticated()).toBe(false);
      expect(cleared).toHaveBeenCalledOnce();
      if (outcome === "reject") pending.reject(new Error("transport cancelled"));
      else pending.resolve(hangingDownloadResponse(secondNonce, cancel));
      await drain();
      expect(client.isAuthenticated()).toBe(false); expect(cleared).toHaveBeenCalledOnce();
      expect(cancel).toHaveBeenCalledTimes(outcome === "reject" ? 0 : 1);
    } finally {pending.resolve(hangingDownloadResponse(secondNonce, cancel)); client.clear();}
  });

  it.each(["nonce acceptance", "metadata handoff", "body read"] as const)("preserves fresh authority and cancels the owned stream at %s", async phase => {
    const scope = new AbortController(); const cancel = vi.fn();
    const response = hangingDownloadResponse(secondNonce, cancel);
    const proofs: LoopbackProofInput[] = [];
    const get = response.headers.get.bind(response.headers);
    vi.spyOn(response.headers, "get").mockImplementation(name => {
      const value = get(name);
      if ((phase === "nonce acceptance" && name.toLowerCase() === "dpop-nonce") ||
          (phase === "metadata handoff" && name.toLowerCase() === "content-disposition")) queueMicrotask(() => scope.abort());
      return value;
    });
    const client = clientFromOptions({baseOrigin, token, proofNonce: initialNonce,
      signProof: async input => {proofs.push(input); return "proof.signature";},
      transport: async request => request.url.includes("/downloads/") ? response : jsonResponse(200, {}, thirdNonce)});
    const result = client.downloadArtifact(route, wire, {signal: scope.signal}).catch((e: unknown) => e);
    try {
      await drain(); if (phase === "body read") {expect(response.body?.locked).toBe(true); scope.abort();}
      await drain(); expect(await promiseState(result)).toBe("fulfilled");
      expect(await result).toMatchObject({message: "download cancelled"});
      expect(cancel).toHaveBeenCalledOnce(); expect(client.isAuthenticated()).toBe(true);
      await client.read("/api/v1/overview"); expect(proofs.at(-1)?.proofNonce).toBe(secondNonce);
    } finally {client.clear();}
  });

  it("cleans a metadata response while its error body is pending", async () => {
    const scope = new AbortController(); const cancel = vi.fn();
    const response = hangingJsonResponse(400, secondNonce, cancel);
    const client = clientFromOptions({baseOrigin, token, proofNonce: initialNonce,
      signProof: async () => "proof.signature", transport: async () => response});
    const result = client.downloadArtifact(route, wire, {signal: scope.signal}).catch((e: unknown) => e);
    try {
      await drain(); expect(response.body?.locked).toBe(true); scope.abort(); await drain();
      expect(await promiseState(result)).toBe("fulfilled");
      expect(cancel).toHaveBeenCalledOnce(); expect(client.isAuthenticated()).toBe(true);
    } finally {client.clear();}
  });

  it("removes caller listeners after completion and abort cannot revoke completed bytes or authority", async () => {
    const scope = new AbortController();
    const add = vi.spyOn(scope.signal, "addEventListener"); const remove = vi.spyOn(scope.signal, "removeEventListener");
    const client = clientFromOptions({baseOrigin, token, proofNonce: initialNonce,
      signProof: async () => "proof.signature", transport: async () => fixture(secondNonce)});
    const artifact = await client.downloadArtifact(route, wire, {signal: scope.signal});
    expect(add).toHaveBeenCalledOnce(); expect(remove).toHaveBeenCalledOnce();
    expect(remove.mock.calls[0][1]).toBe(add.mock.calls[0][1]);
    scope.abort(); expect(artifact.bytes).toEqual(new Uint8Array([1, 2, 3])); expect(client.isAuthenticated()).toBe(true);
  });

  it("erases completed bytes when scoped abort wins the final caller handoff", async () => {
    const scope = new AbortController();
    const client = clientFromOptions({baseOrigin, token, proofNonce: initialNonce,
      signProof: async () => "proof.signature", transport: async () => fixture(secondNonce)});
    const originalThen = Promise.prototype.then;
    let intercepted: Uint8Array | undefined;
    Promise.prototype.then = function (this: Promise<unknown>,
      onFulfilled?: ((value: unknown) => unknown) | null,
      onRejected?: ((reason: unknown) => unknown) | null) {
      return originalThen.call(this, (value: unknown) => {
        const result = onFulfilled ? onFulfilled(value) : value;
        if (onFulfilled && result === value && !intercepted &&
          typeof value === "object" && value !== null && "bytes" in value && value.bytes instanceof Uint8Array) {
          intercepted = value.bytes;
          queueMicrotask(() => scope.abort());
        }
        return result;
      }, onRejected);
    } as typeof Promise.prototype.then;
    try {
      await expect(client.downloadArtifact(route, wire, {signal: scope.signal})).rejects.toThrow("download cancelled");
      await drain();
      expect(intercepted).toEqual(new Uint8Array([0, 0, 0]));
      expect(client.isAuthenticated()).toBe(true);
    } finally {Promise.prototype.then = originalThen; client.clear();}
  });

  it("erases completed bytes when scoped abort wins the body-result handoff", async () => {
    const scope = new AbortController();
    const client = clientFromOptions({baseOrigin, token, proofNonce: initialNonce,
      signProof: async () => "proof.signature", transport: async () => fixture(secondNonce)});
    const originalThen = Promise.prototype.then;
    let intercepted: Uint8Array | undefined;
    Promise.prototype.then = function (this: Promise<unknown>,
      onFulfilled?: ((value: unknown) => unknown) | null,
      onRejected?: ((reason: unknown) => unknown) | null) {
      return originalThen.call(this, (value: unknown) => {
        if (value instanceof Uint8Array && !intercepted) {
          intercepted = value;
          queueMicrotask(() => scope.abort());
        }
        return onFulfilled ? onFulfilled(value) : value;
      }, onRejected);
    } as typeof Promise.prototype.then;
    try {
      await expect(client.downloadArtifact(route, wire, {signal: scope.signal})).rejects.toThrow("download cancelled");
      await drain();
      expect(intercepted).toEqual(new Uint8Array([0, 0, 0]));
      expect(client.isAuthenticated()).toBe(true);
    } finally {Promise.prototype.then = originalThen; client.clear();}
  });

  it("keeps generated request options closed and rejects invalid scoped signals before I/O", () => {
    const transport = vi.fn(async () => fixture(secondNonce));
    const client = clientFromOptions({baseOrigin, token, proofNonce: initialNonce,
      signProof: async () => "proof.signature", transport});
    expect(() => client.downloadArtifact(route, {...wire, signal: new AbortController().signal} as never)).toThrow();
    for (const signal of [null, true, {}, "signal"]) {
      expect(() => client.downloadArtifact(route, wire, {signal: signal as never})).toThrow("AbortSignal");
    }
    expect(transport).not.toHaveBeenCalled(); expect(client.isAuthenticated()).toBe(true);
  });
});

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
  it("reports only whether in-memory owner authentication is still present", () => {
    const client = clientFor([], [], []) as TuntunClient & {
      isAuthenticated: () => boolean;
    };

    expect(client.isAuthenticated()).toBe(true);
    client.clear();
    expect(client.isAuthenticated()).toBe(false);
  });

  it("reports a concrete authentication transition exactly once", async () => {
    const onAuthenticationCleared = vi.fn();
    const client = clientFromOptions({
      baseOrigin,
      token,
      proofNonce: initialNonce,
      onAuthenticationCleared,
      signProof: async () => "proof.signature",
      transport: async () => {
        throw new Error("transport failed");
      },
    });

    await expect(client.read("/api/v1/overview")).rejects.toThrow(
      "request outcome is ambiguous; session is cleared",
    );
    expect(onAuthenticationCleared).toHaveBeenCalledOnce();

    client.clear();
    expect(onAuthenticationCleared).toHaveBeenCalledOnce();
  });

  it("does not let an authentication observer replace the protocol failure", async () => {
    const client = clientFromOptions({
      baseOrigin,
      token,
      proofNonce: initialNonce,
      onAuthenticationCleared: () => {
        throw new Error("observer failed");
      },
      signProof: async () => "proof.signature",
      transport: async () => {
        throw new Error("transport failed");
      },
    });

    await expect(client.read("/api/v1/overview")).rejects.toThrow(
      "request outcome is ambiguous; session is cleared",
    );
    expect(client.isAuthenticated()).toBe(false);
  });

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

  it("preserves exact profile label bytes across prepare and retry", async () => {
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
            display_text: "Delete Cafe\u0301 exactly.",
          },
          secondNonce,
        ),
        jsonResponse(200, {state: "accepted"}, thirdNonce),
      ],
      calls,
      proofs,
    );
    const decomposed = "Cafe\u0301";

    await expect(
      client.mutate(
        "POST",
        "/api/v1/profiles/{profile_id}/exports",
        {
          path: {profile_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588f"},
          body: {
            exact_label: decomposed,
            desired_export: {format: "ttbk", scope: "whole_profile"},
          },
        },
        async (required) => {
          expect(required.display_text).toBe("Delete Cafe\u0301 exactly.");
          return stepUpGrantId;
        },
      ),
    ).resolves.toEqual({state: "accepted"});

    const bodies = calls.map(({body}) => decoder.decode(body));
    expect(bodies).toEqual([
      `{"desired_export":{"format":"ttbk","scope":"whole_profile"},"exact_label":"Café","idempotency_key":"${idempotencyKey}","step_up_grant_id":null}`,
      `{"desired_export":{"format":"ttbk","scope":"whole_profile"},"exact_label":"Café","idempotency_key":"${idempotencyKey}","step_up_grant_id":"${stepUpGrantId}"}`,
    ]);
    expect(calls.map(({headers}) => headers["Idempotency-Key"])).toEqual([
      idempotencyKey,
      idempotencyKey,
    ]);
    expect(proofs.map(({body}) => decoder.decode(body))).toEqual(bodies);
    expect(new TextEncoder().encode(bodies[0])).toEqual(
      new TextEncoder().encode(
        `{"desired_export":{"format":"ttbk","scope":"whole_profile"},"exact_label":"${decomposed}","idempotency_key":"${idempotencyKey}","step_up_grant_id":null}`,
      ),
    );
  });

  it("rejects invalid profile exact labels and export fields before transport", async () => {
    const invalidLabels = [
      "",
      "x".repeat(129),
      "line\nfeed",
      "delete\u007f",
      "delete\u0085",
      "bad\ud800",
    ];

    for (const exactLabel of invalidLabels) {
      const calls: LoopbackTransportRequest[] = [];
      const proofs: LoopbackProofInput[] = [];
      const client = clientFor([], calls, proofs);
      const mutate = client.mutate.bind(client) as unknown as UnsafeMutate;
      await expect(
        mutate(
          "DELETE",
          "/api/v1/profiles/{profile_id}",
          {
            path: {profile_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588f"},
            body: {exact_label: exactLabel},
          },
          async () => stepUpGrantId,
        ),
      ).rejects.toThrow("request body field is invalid: exact_label");
      expect(proofs).toEqual([]);
      expect(calls).toEqual([]);
    }

    for (const body of [
      {exact_label: "Adult profile"},
      {exact_label: "Adult profile", desired_export: {format: "json", scope: "whole_profile"}},
      {exact_label: "Adult profile", desired_export: {format: "ttbk", scope: "profile_metadata"}},
      {
        exact_label: "Adult profile",
        desired_export: {format: "ttbk", scope: "whole_profile", profile_id: idempotencyKey},
      },
    ]) {
      const calls: LoopbackTransportRequest[] = [];
      const proofs: LoopbackProofInput[] = [];
      const client = clientFor([], calls, proofs);
      const mutate = client.mutate.bind(client) as unknown as UnsafeMutate;
      await expect(
        mutate(
          "POST",
          "/api/v1/profiles/{profile_id}/exports",
          {
            path: {profile_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588f"},
            body,
          },
          async () => stepUpGrantId,
        ),
      ).rejects.toThrow(/request body field (?:is missing|is invalid|is not generated)/);
      expect(proofs).toEqual([]);
      expect(calls).toEqual([]);
    }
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
          consent_health: [
            "unavailable",
            "stale",
            "review_due",
            "current",
            "blocked",
          ],
          created_after: "2026-08-27T08:00:00Z",
          created_before: "2026-08-28T08:00:00Z",
          cursor: "cursor_0123456789abcdef",
          expires_before: "2027-08-27T08:00:00Z",
          kinds: ["working", "episodic"],
          limit: 10,
          profile_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588f",
          review_before: "2026-09-27T08:00:00Z",
          sensitivity_bands: ["personal", "low"],
          states: ["expired", "active"],
        },
      }),
    ).resolves.toEqual({items: []});

    expect(calls.map(({url}) => url)).toEqual([
      `${baseOrigin}/api/v1/profiles/018f6d41-7b0d-7bb7-8c2a-64e7cbf2588f`,
      `${baseOrigin}/api/v1/audit?categories=auth&categories=download&limit=25&outcomes=allowed&outcomes=redacted`,
      `${baseOrigin}/api/v1/memories?consent_health=blocked&consent_health=current&consent_health=review_due&consent_health=stale&consent_health=unavailable&created_after=2026-08-27T08%3A00%3A00Z&created_before=2026-08-28T08%3A00%3A00Z&cursor=cursor_0123456789abcdef&expires_before=2027-08-27T08%3A00%3A00Z&kinds=episodic&kinds=working&limit=10&profile_id=018f6d41-7b0d-7bb7-8c2a-64e7cbf2588f&review_before=2026-09-27T08%3A00%3A00Z&sensitivity_bands=low&sensitivity_bands=personal&states=active&states=expired`,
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

  it("signs the exact backup cursor URL and rejects every non-cursor query before signing", async () => {
    const calls: LoopbackTransportRequest[] = [];
    const proofs: LoopbackProofInput[] = [];
    const cursor = `curh_v1_${"A".repeat(116)}`;
    const client = clientFor(
      [
        jsonResponse(200, {items: [], next_cursor: cursor}, secondNonce),
        jsonResponse(200, {items: [], next_cursor: null}, thirdNonce),
        jsonResponse(200, {items: [], next_cursor: null}, fourthNonce),
      ],
      calls,
      proofs,
    );

    await expect(
      client.read("/api/v1/backups", {query: {cursor}}),
    ).resolves.toEqual({items: [], next_cursor: cursor});
    await expect(
      client.read("/api/v1/backups", {query: {cursor: null}}),
    ).resolves.toEqual({items: [], next_cursor: null});
    await expect(client.read("/api/v1/backups")).resolves.toEqual({
      items: [],
      next_cursor: null,
    });

    expect(calls.map(({url}) => url)).toEqual([
      `${baseOrigin}/api/v1/backups?cursor=${cursor}`,
      `${baseOrigin}/api/v1/backups`,
      `${baseOrigin}/api/v1/backups`,
    ]);
    expect(proofs.map(({url}) => url)).toEqual(calls.map(({url}) => url));

    const unsafeRequest = client.request.bind(client) as unknown as UnsafeRequest;
    await expect(
      unsafeRequest("GET", "/api/v1/backups", {query: {limit: 100}}),
    ).rejects.toThrow("query parameter is not registered: limit");
    await expect(
      unsafeRequest("GET", "/api/v1/backups", {query: {debug: true}}),
    ).rejects.toThrow("query parameter is not registered: debug");
    expect(calls).toHaveLength(3);
    expect(proofs).toHaveLength(3);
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
    await expect(
      request("GET", "/api/v1/memories", {
        query: {
          consent_health: [
            "blocked",
            "current",
            "review_due",
            "stale",
            "unavailable",
            "current",
          ],
        },
      }),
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
            "Content-Disposition": 'attachment; filename="profile-export.ttbk"',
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
              "Content-Disposition": 'attachment; filename="export.bin"',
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

  it("returns only validated server-declared download artifact metadata", async () => {
    const client = clientFor(
      [
        new Response('{"kind":"profile_export"}', {
          status: 200,
          headers: {
            "Content-Disposition": 'attachment; filename="Profile_2026-09-20.ttbk"',
            "Content-Type": "application/json; charset=utf-8",
            "DPoP-Nonce": secondNonce,
          },
        }),
      ],
      [],
      [],
    );

    await expect(
      client.downloadArtifact("/api/v1/downloads/{one_time_token}", {
        path: {one_time_token: "download-token-0000000000000000001"},
      }),
    ).resolves.toMatchObject({
      filename: "Profile_2026-09-20.ttbk",
      mediaType: "application/json",
    });
  });

  it("rejects unsafe download disposition metadata and cancels each body", async () => {
    const invalidDispositions: ReadonlyArray<string | undefined> = [
      undefined,
      'inline; filename="export.ttbk"',
      'attachment; filename="export.ttbk"; size=8',
      "attachment; filename*=UTF-8''export.ttbk",
      'attachment; filename="export\\".ttbk"',
      'attachment; filename="../export.ttbk"',
      'attachment; filename="folder/export.ttbk"',
      'attachment; filename="folder\\export.ttbk"',
      'attachment; filename="export%2Fttbk"',
      'attachment; filename="export-é.ttbk"',
      `attachment; filename="${"a".repeat(128)}"`,
      'attachment; filename="export.ttbk", attachment; filename="again.ttbk"',
    ];

    for (const disposition of invalidDispositions) {
      const cancel = vi.fn<() => void>();
      const headers: Record<string, string> = {
        "Content-Type": "application/octet-stream",
        "DPoP-Nonce": secondNonce,
      };
      if (disposition !== undefined) headers["Content-Disposition"] = disposition;
      const client = clientFor(
        [
          new Response(new ReadableStream<Uint8Array>({cancel}), {
            status: 200,
            headers,
          }),
        ],
        [],
        [],
      );

      await expect(
        client.downloadArtifact("/api/v1/downloads/{one_time_token}", {
          path: {one_time_token: "download-token-0000000000000000001"},
        }),
        disposition,
      ).rejects.toThrow("download filename metadata is invalid");
      await flushMicrotasks();
      expect(cancel, disposition).toHaveBeenCalledOnce();
    }
  });

  it("keeps non-success download error parsing under the request deadline", async () => {
    vi.useFakeTimers();
    const cancel = vi.fn<() => void>();
    const client = clientFromOptions({
      baseOrigin,
      token,
      proofNonce: initialNonce,
      requestTimeoutMs: 100,
      downloadTimeoutMs: 5_000,
      signProof: async () => "proof.download.error.signature",
      transport: async () => hangingJsonResponse(503, secondNonce, cancel),
    });

    const observed = client
      .downloadArtifact("/api/v1/downloads/{one_time_token}", {
        path: {one_time_token: "download-token-0000000000000000001"},
      })
      .catch((error: unknown) => error);
    await flushMicrotasks();
    await vi.advanceTimersByTimeAsync(101);

    await expect(observed).resolves.toBeInstanceOf(TuntunClientProtocolError);
    expect(cancel).toHaveBeenCalledOnce();
    expect(vi.getTimerCount()).toBe(0);
  });

  it("rejects declared, observed, and mismatched download lengths and unlocks bodies", async () => {
    const oneMiB = new Uint8Array(1024 * 1024);
    let observedChunks = 0;
    const cases = [
      new Response(new ReadableStream<Uint8Array>({pull() { /* never read */ }}), {
        status: 200,
        headers: {
          "Content-Disposition": 'attachment; filename="declared.bin"',
          "Content-Length": String(512 * 1024 * 1024 + 1),
          "Content-Type": "application/octet-stream",
          "DPoP-Nonce": secondNonce,
        },
      }),
      new Response(
        new ReadableStream<Uint8Array>({
          pull(controller) {
            observedChunks += 1;
            controller.enqueue(oneMiB);
            if (observedChunks === 513) controller.close();
          },
        }),
        {
          status: 200,
          headers: {
            "Content-Disposition": 'attachment; filename="observed.bin"',
            "Content-Type": "application/octet-stream",
            "DPoP-Nonce": secondNonce,
          },
        },
      ),
      new Response("abc", {
        status: 200,
        headers: {
          "Content-Disposition": 'attachment; filename="mismatch.bin"',
          "Content-Length": "2",
          "Content-Type": "application/octet-stream",
          "DPoP-Nonce": secondNonce,
        },
      }),
    ];

    for (const [index, response] of cases.entries()) {
      const client = clientFor([response], [], []);
      await expect(
        client.downloadArtifact("/api/v1/downloads/{one_time_token}", {
          path: {one_time_token: "download-token-0000000000000000001"},
        }),
        String(index),
      ).rejects.toThrow(index === 2 ? "does not match body" : "fixed byte limit");
      await flushMicrotasks();
      expect(response.body?.locked, String(index)).toBe(false);
    }
  });

  it("does not let never-settling cleanup block the serialized request queue", async () => {
    const cancel = vi.fn(() => pendingPromise<void>());
    const calls: LoopbackTransportRequest[] = [];
    const client = clientFromOptions({
      baseOrigin,
      token,
      proofNonce: initialNonce,
      signProof: async ({proofNonce}) => `proof.${proofNonce}.signature`,
      transport: async (request) => {
        calls.push(request);
        if (calls.length === 1) {
          return new Response(new ReadableStream<Uint8Array>({cancel}), {
            status: 200,
            headers: {
              "Content-Disposition": 'inline; filename="unsafe.bin"',
              "Content-Type": "application/octet-stream",
              "DPoP-Nonce": secondNonce,
            },
          });
        }
        return jsonResponse(200, {status: "ok"}, thirdNonce);
      },
    });

    const rejected = client.downloadArtifact("/api/v1/downloads/{one_time_token}", {
      path: {one_time_token: "download-token-0000000000000000001"},
    });
    const queued = client.request("GET", "/api/v1/overview");

    await expect(rejected).rejects.toThrow("download filename metadata is invalid");
    await expect(queued).resolves.toEqual({status: "ok"});
    expect(cancel).toHaveBeenCalledOnce();
    expect(calls).toHaveLength(2);
  });

  it("cancels rejected status and nonce download bodies without masking errors", async () => {
    for (const [name, status, nonce, expected] of [
      ["status", 201, secondNonce, "status does not match generated contract"],
      ["nonce", 200, initialNonce, "fresh proof nonce"],
    ] as const) {
      const cancel = vi.fn<() => void>();
      const response = new Response(new ReadableStream<Uint8Array>({cancel}), {
        status,
        headers: {
          "Content-Disposition": 'attachment; filename="profile-export.ttbk"',
          "Content-Type": "application/octet-stream",
          "DPoP-Nonce": nonce,
        },
      });
      const client = clientFor([response], [], []);

      await expect(
        client.downloadArtifact("/api/v1/downloads/{one_time_token}", {
          path: {one_time_token: "download-token-0000000000000000001"},
        }),
        name,
      ).rejects.toThrow(expected);
      await flushMicrotasks();
      expect(cancel, name).toHaveBeenCalledOnce();
      expect(response.body?.locked, name).toBe(false);
    }
  });

  it("promptly aborts an active download when the owner session is cleared", async () => {
    vi.useFakeTimers();
    const cancel = vi.fn<() => void>();
    let transportSignal: AbortSignal | undefined;
    const response = hangingDownloadResponse(secondNonce, cancel);
    const client = clientFromOptions({
      baseOrigin,
      token,
      proofNonce: initialNonce,
      downloadTimeoutMs: 5_000,
      signProof: async () => "proof.download.clear.signature",
      transport: async (request) => {
        transportSignal = request.signal;
        return response;
      },
    });

    const observed = client
      .downloadArtifact("/api/v1/downloads/{one_time_token}", {
        path: {one_time_token: "download-token-0000000000000000001"},
      })
      .catch((error: unknown) => error);
    for (let index = 0; index < 20 && response.body?.locked !== true; index += 1) {
      await Promise.resolve();
    }
    expect(response.body?.locked).toBe(true);
    client.clear();
    await flushMicrotasks();

    await expect(observed).resolves.toMatchObject({
      message: expect.stringContaining("session was cleared during download"),
    });
    await flushMicrotasks();
    expect(transportSignal?.aborted).toBe(true);
    expect(cancel).toHaveBeenCalledOnce();
    expect(response.body?.locked).toBe(false);
    expect(client.isAuthenticated()).toBe(false);
    expect(vi.getTimerCount()).toBe(0);
  });

  it("aborts a download promptly while proof signing is still pending", async () => {
    const transport = vi.fn<(request: LoopbackTransportRequest) => Promise<Response>>();
    const client = clientFromOptions({
      baseOrigin,
      token,
      proofNonce: initialNonce,
      signProof: async () => pendingPromise<string>(),
      transport,
    });
    const observed = client
      .downloadArtifact("/api/v1/downloads/{one_time_token}", {
        path: {one_time_token: "download-token-0000000000000000001"},
      })
      .catch((error: unknown) => error);
    await flushMicrotasks();

    client.clear();
    await flushMicrotasks();

    expect(await promiseState(observed)).toBe("fulfilled");
    await expect(observed).resolves.toMatchObject({
      message: expect.stringContaining("session was cleared during download"),
    });
    expect(transport).not.toHaveBeenCalled();
  });

  it("cancels a late download response without rotating auth after clear", async () => {
    let resolveTransport: ((response: Response) => void) | undefined;
    const transportResult = new Promise<Response>((resolve) => {
      resolveTransport = resolve;
    });
    const client = clientFromOptions({
      baseOrigin,
      token,
      proofNonce: initialNonce,
      signProof: async () => "proof.download.late.signature",
      transport: async () => transportResult,
    });
    const observed = client
      .downloadArtifact("/api/v1/downloads/{one_time_token}", {
        path: {one_time_token: "download-token-0000000000000000001"},
      })
      .catch((error: unknown) => error);
    await flushMicrotasks();

    client.clear();
    await flushMicrotasks();
    expect(await promiseState(observed)).toBe("fulfilled");

    const cancel = vi.fn<() => void>();
    resolveTransport?.(
      new Response(new ReadableStream<Uint8Array>({cancel}), {
        status: 200,
        headers: {
          "Content-Disposition": 'attachment; filename="late.bin"',
          "Content-Type": "application/octet-stream",
          "DPoP-Nonce": secondNonce,
        },
      }),
    );
    await flushMicrotasks();

    expect(cancel).toHaveBeenCalledOnce();
    expect(client.isAuthenticated()).toBe(false);
  });

  it("fails closed when logout interrupts a download with pending headers", async () => {
    let resolveTransport: ((response: Response) => void) | undefined;
    const transportResult = new Promise<Response>((resolve) => {
      resolveTransport = resolve;
    });
    const calls: LoopbackTransportRequest[] = [];
    const client = clientFromOptions({
      baseOrigin,
      token,
      proofNonce: initialNonce,
      signProof: async () => "proof.download.logout.pending.signature",
      transport: async (request) => {
        calls.push(request);
        return transportResult;
      },
    });
    const active = client
      .downloadArtifact("/api/v1/downloads/{one_time_token}", {
        path: {one_time_token: "download-token-0000000000000000001"},
      })
      .catch((error: unknown) => error);
    await flushMicrotasks();
    expect(calls).toHaveLength(1);

    const logout = client.logout().catch((error: unknown) => error);
    await expect(active).resolves.toBeInstanceOf(TuntunClientProtocolError);
    await expect(logout).resolves.toBeInstanceOf(TuntunClientProtocolError);
    expect(calls).toHaveLength(1);
    expect(client.isAuthenticated()).toBe(false);

    const cancel = vi.fn<() => void>();
    resolveTransport?.(
      new Response(new ReadableStream<Uint8Array>({cancel}), {
        status: 200,
        headers: {
          "Content-Disposition": 'attachment; filename="late.bin"',
          "Content-Type": "application/octet-stream",
          "DPoP-Nonce": secondNonce,
        },
      }),
    );
    await flushMicrotasks();
    expect(cancel).toHaveBeenCalledOnce();
  });

  it("uses a fresh nonce for logout while a non-success download body is pending", async () => {
    const cancel = vi.fn<() => void>();
    const errorResponse = hangingJsonResponse(503, secondNonce, cancel);
    const calls: LoopbackTransportRequest[] = [];
    const proofs: LoopbackProofInput[] = [];
    const client = clientFromOptions({
      baseOrigin,
      token,
      proofNonce: initialNonce,
      signProof: async (input) => {
        proofs.push(input);
        return `proof.${input.proofNonce}.signature`;
      },
      transport: async (request) => {
        calls.push(request);
        return calls.length === 1 ? errorResponse : noContentResponse(thirdNonce);
      },
    });
    const artifact = client
      .downloadArtifact("/api/v1/downloads/{one_time_token}", {
        path: {one_time_token: "download-token-0000000000000000001"},
      })
      .catch((error: unknown) => error);
    for (let index = 0; index < 20 && errorResponse.body?.locked !== true; index += 1) {
      await Promise.resolve();
    }
    expect(errorResponse.body?.locked).toBe(true);

    const logout = client.logout();

    await expect(artifact).resolves.toBeInstanceOf(TuntunClientProtocolError);
    await expect(logout).resolves.toBeUndefined();
    expect(calls.map(({url}) => url)).toEqual([
      `${baseOrigin}/api/v1/downloads/download-token-0000000000000000001`,
      `${baseOrigin}/api/v1/auth/logout`,
    ]);
    expect(proofs.map(({proofNonce}) => proofNonce)).toEqual([initialNonce, secondNonce]);
    expect(cancel).toHaveBeenCalledOnce();
    expect(errorResponse.body?.locked).toBe(false);
    expect(client.isAuthenticated()).toBe(false);
  });

  it("cancels a response when clear wins the metadata handoff microtask", async () => {
    vi.useFakeTimers();
    const cancel = vi.fn<() => void>();
    const response = new Response(new ReadableStream<Uint8Array>({cancel}), {
      status: 200,
      headers: {
        "Content-Disposition": 'attachment; filename="profile-export.ttbk"',
        "Content-Type": "application/octet-stream",
        "DPoP-Nonce": secondNonce,
      },
    });
    const originalGet = response.headers.get.bind(response.headers);
    let scheduledClear = false;
    vi.spyOn(response.headers, "get").mockImplementation((name: string) => {
      const value = originalGet(name);
      if (name.toLowerCase() === "content-disposition" && !scheduledClear) {
        scheduledClear = true;
        queueMicrotask(() => client.clear());
      }
      return value;
    });
    const client = clientFromOptions({
      baseOrigin,
      token,
      proofNonce: initialNonce,
      signProof: async () => "proof.download.metadata.handoff.signature",
      transport: async () => response,
    });

    await expect(
      client.downloadArtifact("/api/v1/downloads/{one_time_token}", {
        path: {one_time_token: "download-token-0000000000000000001"},
      }),
    ).rejects.toThrow("session was cleared during download");
    await flushMicrotasks();

    expect(cancel).toHaveBeenCalledOnce();
    expect(response.body?.locked).toBe(false);
    expect(client.isAuthenticated()).toBe(false);
    expect(vi.getTimerCount()).toBe(0);
  });

  it.each(["nonce acceptance", "final header handoff"] as const)(
    "retains response cleanup ownership when clear wins %s",
    async (boundary) => {
      vi.useFakeTimers();
      const cancel = vi.fn<() => void>();
      const response = new Response(new ReadableStream<Uint8Array>({cancel}), {
        status: 200,
        headers: {
          "Content-Disposition": 'attachment; filename="profile-export.ttbk"',
          "Content-Type": "application/octet-stream",
          "DPoP-Nonce": secondNonce,
        },
      });
      let signal: AbortSignal | undefined;
      const client = clientFromOptions({
        baseOrigin,
        token,
        proofNonce: initialNonce,
        signProof: async () => "proof.download.ownership.signature",
        transport: async (request) => {
          signal = request.signal;
          return response;
        },
      });
      let scheduledClear = false;
      let untouchedAtClear = false;
      const scheduleClear = (): void => {
        if (scheduledClear) return;
        scheduledClear = true;
        queueMicrotask(() => {
          untouchedAtClear = !response.bodyUsed && response.body?.locked === false;
          client.clear();
        });
      };
      const originalThen = Promise.prototype.then;
      if (boundary === "nonce acceptance") {
        const originalGet = response.headers.get.bind(response.headers);
        vi.spyOn(response.headers, "get").mockImplementation((name: string) => {
          const value = originalGet(name);
          if (name.toLowerCase() === "dpop-nonce") scheduleClear();
          return value;
        });
      } else {
        // Run the real successful handoff continuation, then queue clear before
        // its abort waiter receives the returned result. Promise adoption and
        // queue-tail callbacks return void and do not trigger this boundary.
        Promise.prototype.then = function (
          this: Promise<unknown>,
          onFulfilled?: ((value: unknown) => unknown) | null,
          onRejected?: ((reason: unknown) => unknown) | null,
        ) {
          return originalThen.call(this, (value: unknown) => {
            const result = onFulfilled ? onFulfilled(value) : value;
            if (
              onFulfilled && result === value &&
              typeof value === "object" && value !== null &&
              "response" in value && value.response === response
            ) scheduleClear();
            return result;
          }, onRejected);
        } as typeof Promise.prototype.then;
      }

      try {
        const artifact = client.downloadArtifact("/api/v1/downloads/{one_time_token}", {
          path: {one_time_token: "download-token-0000000000000000001"},
        }).catch((error: unknown) => error);
        await vi.advanceTimersByTimeAsync(0);

        expect(await promiseState(artifact)).toBe("fulfilled");
        await expect(artifact).resolves.toBeInstanceOf(TuntunClientProtocolError);
        expect(scheduledClear).toBe(true);
        expect(untouchedAtClear).toBe(true);
        expect(signal?.aborted).toBe(true);
        expect(client.isAuthenticated()).toBe(false);
        expect(vi.getTimerCount()).toBe(0);
        expect(response.body?.locked).toBe(false);
        expect(cancel).toHaveBeenCalledOnce();
      } finally {
        Promise.prototype.then = originalThen;
      }
    },
  );

  it("cancels a queued download header phase before it can sign or send", async () => {
    let releaseFirstProof: (() => void) | undefined;
    const firstProofReleased = new Promise<void>((resolve) => {
      releaseFirstProof = resolve;
    });
    const proofs: LoopbackProofInput[] = [];
    const transport = vi.fn<(request: LoopbackTransportRequest) => Promise<Response>>();
    const client = clientFromOptions({
      baseOrigin,
      token,
      proofNonce: initialNonce,
      signProof: async (input) => {
        proofs.push(input);
        await firstProofReleased;
        return "proof.download.queued.signature";
      },
      transport,
    });
    const blocker = client.request("GET", "/api/v1/overview").catch(() => undefined);
    const observed = client
      .downloadArtifact("/api/v1/downloads/{one_time_token}", {
        path: {one_time_token: "download-token-0000000000000000001"},
      })
      .catch((error: unknown) => error);
    await flushMicrotasks();
    expect(proofs).toHaveLength(1);

    client.clear();
    await flushMicrotasks();
    expect(await promiseState(observed)).toBe("fulfilled");
    releaseFirstProof?.();
    await blocker;
    await flushMicrotasks();

    expect(proofs).toHaveLength(1);
    expect(transport).not.toHaveBeenCalled();
    await expect(observed).resolves.toBeInstanceOf(TuntunClientProtocolError);
  });

  it("rejects a queued download promptly after clear while an earlier transport is late", async () => {
    let resolveTransport: ((response: Response) => void) | undefined;
    const transportResult = new Promise<Response>((resolve) => {
      resolveTransport = resolve;
    });
    const calls: LoopbackTransportRequest[] = [];
    const proofs: LoopbackProofInput[] = [];
    const client = clientFromOptions({
      baseOrigin,
      token,
      proofNonce: initialNonce,
      signProof: async (input) => {
        proofs.push(input);
        return "proof.download.clear.queue.signature";
      },
      transport: async (request) => {
        calls.push(request);
        return transportResult;
      },
    });
    const first = client
      .downloadArtifact("/api/v1/downloads/{one_time_token}", {
        path: {one_time_token: "download-token-0000000000000000001"},
      })
      .catch((error: unknown) => error);
    const second = client
      .downloadArtifact("/api/v1/downloads/{one_time_token}", {
        path: {one_time_token: "download-token-0000000000000000002"},
      })
      .catch((error: unknown) => error);
    await flushMicrotasks();
    expect(calls).toHaveLength(1);

    client.clear();
    await flushMicrotasks();

    expect(await promiseState(first)).toBe("fulfilled");
    expect(await promiseState(second)).toBe("fulfilled");
    expect(proofs).toHaveLength(1);
    expect(calls).toHaveLength(1);

    const cancel = vi.fn<() => void>();
    resolveTransport?.(
      new Response(new ReadableStream<Uint8Array>({cancel}), {
        status: 200,
        headers: {
          "Content-Disposition": 'attachment; filename="late.bin"',
          "Content-Type": "application/octet-stream",
          "DPoP-Nonce": secondNonce,
        },
      }),
    );
    await flushMicrotasks();
    expect(cancel).toHaveBeenCalledOnce();
  });

  it("releases nonce serialization after headers while the download body is pending", async () => {
    const calls: LoopbackTransportRequest[] = [];
    const proofs: LoopbackProofInput[] = [];
    const client = clientFromOptions({
      baseOrigin,
      token,
      proofNonce: initialNonce,
      signProof: async (input) => {
        proofs.push(input);
        return `proof.${input.proofNonce}.signature`;
      },
      transport: async (request) => {
        calls.push(request);
        if (calls.length === 1) return hangingDownloadResponse(secondNonce, () => undefined);
        return jsonResponse(200, {state: "enabled"}, thirdNonce);
      },
    });
    const download = client
      .downloadArtifact("/api/v1/downloads/{one_time_token}", {
        path: {one_time_token: "download-token-0000000000000000001"},
      })
      .catch((error: unknown) => error);
    await flushMicrotasks();

    const privacyActivation = client.mutate("POST", "/api/v1/privacy/activate", {
      body: {reason_code: "owner_console"},
    });
    await vi.waitFor(() => expect(calls).toHaveLength(2));

    expect(calls.map(({url}) => url)).toEqual([
      `${baseOrigin}/api/v1/downloads/download-token-0000000000000000001`,
      `${baseOrigin}/api/v1/privacy/activate`,
    ]);
    await expect(privacyActivation).resolves.toEqual({state: "enabled"});
    expect(proofs.map(({proofNonce}) => proofNonce)).toEqual([initialNonce, secondNonce]);
    client.clear();
    await expect(download).resolves.toBeInstanceOf(TuntunClientProtocolError);
  });

  it("preempts active and queued downloads so logout uses the fresh header nonce", async () => {
    vi.useFakeTimers();
    const cancel = vi.fn<() => void>();
    const activeResponse = hangingDownloadResponse(secondNonce, cancel);
    const calls: LoopbackTransportRequest[] = [];
    const proofs: LoopbackProofInput[] = [];
    const client = clientFromOptions({
      baseOrigin,
      token,
      proofNonce: initialNonce,
      downloadTimeoutMs: 5_000,
      signProof: async (input) => {
        proofs.push(input);
        return `proof.${input.proofNonce}.signature`;
      },
      transport: async (request) => {
        calls.push(request);
        if (request.url.endsWith("/api/v1/auth/logout")) {
          return noContentResponse(thirdNonce);
        }
        if (calls.length > 1) {
          throw new Error("queued download reached transport ahead of logout");
        }
        return activeResponse;
      },
    });

    const active = client
      .downloadArtifact("/api/v1/downloads/{one_time_token}", {
        path: {one_time_token: "download-token-0000000000000000001"},
      })
      .catch((error: unknown) => error);
    for (let index = 0; index < 20 && activeResponse.body?.locked !== true; index += 1) {
      await Promise.resolve();
    }
    expect(calls).toHaveLength(1);
    expect(activeResponse.body?.locked).toBe(true);
    const queued = client
      .downloadArtifact("/api/v1/downloads/{one_time_token}", {
        path: {one_time_token: "download-token-0000000000000000002"},
      })
      .catch((error: unknown) => error);
    const logout = client.logout();
    for (let index = 0; index < 20 && calls.length < 2; index += 1) {
      await Promise.resolve();
    }

    expect(calls.map(({url}) => url)).toEqual([
      `${baseOrigin}/api/v1/downloads/download-token-0000000000000000001`,
      `${baseOrigin}/api/v1/auth/logout`,
    ]);
    await expect(active).resolves.toMatchObject({
      message: expect.stringContaining("cancelled for logout"),
    });
    await expect(queued).resolves.toMatchObject({
      message: expect.stringContaining("logout is pending"),
    });
    await expect(logout).resolves.toBeUndefined();
    expect(proofs.map(({proofNonce}) => proofNonce)).toEqual([initialNonce, secondNonce]);
    expect(cancel).toHaveBeenCalledOnce();
    expect(client.isAuthenticated()).toBe(false);
    expect(vi.getTimerCount()).toBe(0);
  });

  it("does not publish body bytes when logout races completed stream delivery", async () => {
    let bodyController: ReadableStreamDefaultController<Uint8Array> | undefined;
    const response = new Response(
      new ReadableStream<Uint8Array>({
        start(controller) {
          bodyController = controller;
        },
      }),
      {
        status: 200,
        headers: {
          "Content-Disposition": 'attachment; filename="profile-export.ttbk"',
          "Content-Type": "application/octet-stream",
          "DPoP-Nonce": secondNonce,
        },
      },
    );
    const calls: LoopbackTransportRequest[] = [];
    const client = clientFromOptions({
      baseOrigin,
      token,
      proofNonce: initialNonce,
      signProof: async ({proofNonce}) => `proof.${proofNonce}.signature`,
      transport: async (request) => {
        calls.push(request);
        return calls.length === 1 ? response : noContentResponse(thirdNonce);
      },
    });
    const artifact = client
      .downloadArtifact("/api/v1/downloads/{one_time_token}", {
        path: {one_time_token: "download-token-0000000000000000001"},
      })
      .catch((error: unknown) => error);
    for (let index = 0; index < 20 && response.body?.locked !== true; index += 1) {
      await Promise.resolve();
    }
    expect(response.body?.locked).toBe(true);

    bodyController?.enqueue(new TextEncoder().encode("complete"));
    bodyController?.close();
    const logout = client.logout();

    await expect(artifact).resolves.toMatchObject({
      message: expect.stringContaining("cancelled for logout"),
    });
    await expect(logout).resolves.toBeUndefined();
    expect(calls.map(({url}) => url)).toEqual([
      `${baseOrigin}/api/v1/downloads/download-token-0000000000000000001`,
      `${baseOrigin}/api/v1/auth/logout`,
    ]);
  });

  it("accepts a streamed 2 MiB profile archive within the C14 download bound", async () => {
    const archive = new Uint8Array(2 * 1024 * 1024);
    archive[0] = 0x54;
    archive[archive.byteLength - 1] = 0x4e;
    const client = clientFor(
      [
        new Response(archive, {
          status: 200,
          headers: {
            "Content-Disposition": 'attachment; filename="profile-export.ttbk"',
            "Content-Type": "application/octet-stream",
            "DPoP-Nonce": secondNonce,
          },
        }),
      ],
      [],
      [],
    );

    const downloaded = await client.download("/api/v1/downloads/{one_time_token}", {
      path: {one_time_token: "download-token-0000000000000000001"},
    });

    expect(downloaded).toHaveLength(archive.byteLength);
    expect(downloaded[0]).toBe(0x54);
    expect(downloaded[downloaded.byteLength - 1]).toBe(0x4e);
  });

  it("allows a download body to run beyond ten seconds under its independent deadline", async () => {
    vi.useFakeTimers();
    const client = clientFromOptions({
      baseOrigin,
      token,
      proofNonce: initialNonce,
      requestTimeoutMs: 100,
      downloadTimeoutMs: 20_000,
      signProof: async () => "proof.download.deadlines.signature",
      transport: async () => {
        let timer: ReturnType<typeof setTimeout> | undefined;
        return new Response(
          new ReadableStream<Uint8Array>({
            start(controller) {
              timer = setTimeout(() => {
                controller.enqueue(new TextEncoder().encode("download"));
                controller.close();
              }, 10_100);
            },
            cancel() {
              if (timer !== undefined) clearTimeout(timer);
            },
          }),
          {
            status: 200,
            headers: {
              "Content-Disposition": 'attachment; filename="profile-export.ttbk"',
              "Content-Type": "application/octet-stream",
              "DPoP-Nonce": secondNonce,
            },
          },
        );
      },
    });

    const observed = client.download("/api/v1/downloads/{one_time_token}", {
      path: {one_time_token: "download-token-0000000000000000001"},
    });
    await flushMicrotasks();
    await vi.advanceTimersByTimeAsync(10_101);

    await expect(observed.then((bytes) => decoder.decode(bytes))).resolves.toBe("download");
    expect(vi.getTimerCount()).toBe(0);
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
            "Content-Disposition": 'attachment; filename="minimum.bin"',
            "Content-Type": "application/octet-stream",
            "DPoP-Nonce": secondNonce,
          },
        }),
        new Response("maximum", {
          status: 200,
          headers: {
            "Content-Disposition": 'attachment; filename="maximum.bin"',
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
        {path: {memory_id: "memh_v1_alpha000"}, body: {}},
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

  it("applies the nonrenewable download deadline to one-time body consumption", async () => {
    vi.useFakeTimers();
    const calls: LoopbackTransportRequest[] = [];
    const cancels = vi.fn<() => void>();
    const client = clientFromOptions({
      baseOrigin,
      token,
      proofNonce: initialNonce,
      downloadTimeoutMs: 100,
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
    expect(client.isAuthenticated()).toBe(false);
    await expect(client.request("GET", "/api/v1/privacy")).rejects.toThrow(
      "session is cleared",
    );
  });

  it("does not renew the fixed download deadline when chunks keep arriving", async () => {
    vi.useFakeTimers();
    const cancel = vi.fn<() => void>();
    let interval: ReturnType<typeof setInterval> | undefined;
    const client = clientFromOptions({
      baseOrigin,
      token,
      proofNonce: initialNonce,
      requestTimeoutMs: 100,
      downloadTimeoutMs: 200,
      signProof: async () => "proof.download.trickle.signature",
      transport: async () =>
        new Response(
          new ReadableStream<Uint8Array>({
            start(controller) {
              interval = setInterval(() => controller.enqueue(new Uint8Array([1])), 50);
            },
            cancel() {
              if (interval !== undefined) clearInterval(interval);
              cancel();
            },
          }),
          {
            status: 200,
            headers: {
              "Content-Disposition": 'attachment; filename="trickle.bin"',
              "Content-Type": "application/octet-stream",
              "DPoP-Nonce": secondNonce,
            },
          },
        ),
    });

    const observed = client
      .downloadArtifact("/api/v1/downloads/{one_time_token}", {
        path: {one_time_token: "download-token-0000000000000000001"},
      })
      .catch((error: unknown) => error);
    await flushMicrotasks();
    await vi.advanceTimersByTimeAsync(201);

    await expect(observed).resolves.toMatchObject({
      message: expect.stringContaining("download timed out"),
    });
    expect(cancel).toHaveBeenCalledOnce();
    expect(client.isAuthenticated()).toBe(false);
    expect(vi.getTimerCount()).toBe(0);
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

  it("rejects configured download deadlines outside the fixed bounds", () => {
    const options = (downloadTimeoutMs: number): ClientOptionsForTest => ({
      baseOrigin,
      token,
      proofNonce: initialNonce,
      downloadTimeoutMs,
      signProof: async () => "proof.timeout.signature",
      transport: async () => jsonResponse(200, {}, secondNonce),
    });

    expect(() => clientFromOptions(options(99))).toThrow("download timeout");
    expect(() => clientFromOptions(options(600_001))).toThrow("download timeout");
    expect(() => clientFromOptions(options(100))).not.toThrow();
    expect(() => clientFromOptions(options(600_000))).not.toThrow();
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
