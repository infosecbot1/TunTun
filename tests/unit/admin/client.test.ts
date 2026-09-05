import {afterEach, describe, expect, it, vi} from "vitest";

import {
  browserLoopbackTransport,
  TuntunClient,
  TuntunClientProtocolError,
  type LoopbackProofInput,
  type LoopbackTransportRequest,
  type OwnerApiMethod,
} from "../../../apps/admin/src/api/client";

const token = "t".repeat(43);
const initialNonce = "n".repeat(43);
const secondNonce = "o".repeat(43);
const thirdNonce = "p".repeat(43);
const baseOrigin = "http://127.0.0.1:8787";
const idempotencyKey = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588b";
const preparedMutationId = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588c";
const stepUpGrantId = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588d";
const decoder = new TextDecoder();
type UnsafeRaw = (
  method: OwnerApiMethod,
  path: string,
  body?: unknown,
  additionalHeaders?: Readonly<Record<string, string>>,
) => Promise<Response>;
type UnsafeRequest = <T>(
  method: OwnerApiMethod,
  path: string,
  body?: unknown,
) => Promise<T>;

function jsonResponse(status: number, value: unknown, nextNonce: string): Response {
  return new Response(JSON.stringify(value), {
    status,
    headers: {
      "Content-Type": "application/json",
      "DPoP-Nonce": nextNonce,
    },
  });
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

afterEach(() => {
  vi.restoreAllMocks();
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
    const forgedRequest = {
      method: "GET",
      url: `${baseOrigin}/api/v1/overview`,
      headers: {
        Accept: "application/json",
        Authorization: `Tuntun ${token}`,
        DPoP: "proof.signature",
      },
      body: new Uint8Array(),
      credentials: "include",
      redirect: "follow",
      cache: "default",
      referrerPolicy: "unsafe-url",
    } as unknown as LoopbackTransportRequest;

    await browserLoopbackTransport(baseOrigin)(forgedRequest);

    expect(fetchMock).toHaveBeenCalledWith(
      forgedRequest.url,
      expect.objectContaining({
        credentials: "omit",
        redirect: "error",
        cache: "no-store",
        referrerPolicy: "no-referrer",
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
        browserLoopbackTransport(baseOrigin)({
          method: "GET",
          url,
          headers,
          body: new Uint8Array(),
          credentials: "omit",
          redirect: "error",
          cache: "no-store",
          referrerPolicy: "no-referrer",
        }),
      ).rejects.toBeInstanceOf(TuntunClientProtocolError);
    }
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("rejects direct browser transport calls to the wrong loopback port before fetch", async () => {
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValue(jsonResponse(200, {status: "ok"}, secondNonce));

    await expect(
      browserLoopbackTransport(baseOrigin)({
        method: "GET",
        url: "http://127.0.0.1:8788/api/v1/overview",
        headers: {Authorization: `Tuntun ${token}`, DPoP: "proof.signature"},
        body: new Uint8Array(),
        credentials: "omit",
        redirect: "error",
        cache: "no-store",
        referrerPolicy: "no-referrer",
      }),
    ).rejects.toBeInstanceOf(TuntunClientProtocolError);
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
        browserLoopbackTransport(baseOrigin)({
          method: "GET",
          url: `${baseOrigin}/api/v1/overview`,
          headers,
          body: new Uint8Array(),
          credentials: "omit",
          redirect: "error",
          cache: "no-store",
          referrerPolicy: "no-referrer",
        }),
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

    const result = await client.mutate<{state: string}>(
      "PATCH",
      "/api/v1/budget",
      payload,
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

    const first = client.request<{request: number}>("GET", "/api/v1/overview");
    const second = client.request<{request: number}>("GET", "/api/v1/privacy");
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
    const mutableBody = {value: 1};

    const first = client.request("GET", "/api/v1/overview");
    const second = client.mutate(
      "POST",
      "/api/v1/offline/prompts/test",
      mutableBody,
      async () => stepUpGrantId,
    );
    mutableBody.value = 2;
    await vi.waitFor(() => expect(calls).toHaveLength(1));
    releaseFirst?.();

    await first;
    await second;
    expect(decoder.decode(calls[1].body)).toBe(
      `{"idempotency_key":"${idempotencyKey}","step_up_grant_id":null,"value":1}`,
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
      client.request("GET", "/api/v1/audit?limit=25"),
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
      await expect(client.request("GET", path)).rejects.toBeInstanceOf(
        TuntunClientProtocolError,
      );
    }
    expect(calls).toHaveLength(1);
  });

  it("permits only the fixed event-stream Accept override", async () => {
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

    await client.raw("GET", "/api/v1/status/events", undefined, {
      Accept: "text/event-stream",
    });
    expect(calls[0].headers.Accept).toBe("text/event-stream");

    expect(() =>
      client.raw("GET", "/api/v1/status/events", undefined, {
        Accept: "text/html",
      }),
    ).toThrow("caller-controlled header");
    expect(() =>
      client.raw("GET", "/api/v1/status/events", undefined, {
        Cookie: "tuntun_session=forbidden",
      }),
    ).toThrow("caller-controlled header");
    expect(calls).toHaveLength(1);
  });

  it("keeps public raw and request surfaces bodyless/read-only before proof signing", async () => {
    const calls: LoopbackTransportRequest[] = [];
    const proofs: LoopbackProofInput[] = [];
    const client = clientFor([], calls, proofs);
    const raw = client.raw as unknown as UnsafeRaw;
    const request = client.request as unknown as UnsafeRequest;

    expect(() =>
      raw("PATCH", "/api/v1/budget", {hard_limit_micros_sgd: 150_000_000}),
    ).toThrow("raw requests are read-only");
    expect(() =>
      raw("GET", "/api/v1/overview", {subject_id: idempotencyKey}),
    ).toThrow("raw requests are bodyless");
    await expect(
      request("POST", "/api/v1/privacy/activate", {enabled: true}),
    ).rejects.toThrow("read requests are bodyless GET");
    await expect(
      request("GET", "/api/v1/overview", {subject_id: idempotencyKey}),
    ).rejects.toThrow("read requests are bodyless GET");
    expect(proofs).toEqual([]);
    expect(calls).toEqual([]);
  });

  it("rejects browser-authored authority fields before signing or transport", async () => {
    const calls: LoopbackTransportRequest[] = [];
    const proofs: LoopbackProofInput[] = [];
    const client = clientFor([], calls, proofs);

    await expect(
      client.mutate(
        "PATCH",
        "/api/v1/budget",
        {desired_budget: {hard_limit_micros_sgd: 150_000_000, policy_version: 9}},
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
      client.mutate("POST", "/api/v1/privacy/activate", {}, async () => stepUpGrantId),
    ).rejects.toThrow("outcome is ambiguous");
    await expect(client.request("GET", "/api/v1/overview")).rejects.toThrow(
      "session is cleared",
    );
    expect(transport).toHaveBeenCalledOnce();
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
      client.mutate("PATCH", "/api/v1/budget", {}, async () => "not-a-grant"),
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
      malformed.mutate("PATCH", "/api/v1/budget", {}, async () => stepUpGrantId),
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
      repeated.mutate("PATCH", "/api/v1/budget", {}, async () => stepUpGrantId),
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
