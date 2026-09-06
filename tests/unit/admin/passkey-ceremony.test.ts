import {describe, expect, it} from "vitest";

import {
  decodeAssertionOptions,
  decodeRegistrationOptions,
  encodeAssertionCredential,
  encodeRegistrationCredential,
  exportLoopbackProofPublicKeyB64,
  generateLoopbackProofKeyPair,
  signLoopbackDpopProof,
} from "../../../apps/admin/src/api/passkeys";
import type {components} from "../../../apps/admin/src/api/generated/admin-v1";

type PasskeyOptionsView =
  components["schemas"]["tuntun_core.api.auth_dtos.PasskeyOptionsView"];
type PasskeyOptionsPayload = Omit<PasskeyOptionsView, "$defs">;

const toBase64 = (bytes: Uint8Array): string =>
  globalThis.btoa(String.fromCharCode(...bytes));

const fromUtf8 = (value: string): Uint8Array<ArrayBuffer> =>
  copyBytes(new TextEncoder().encode(value));

const optionsView = (payload: unknown): PasskeyOptionsPayload => ({
  public_key_options_json_b64: toBase64(fromUtf8(JSON.stringify(payload))),
  expires_at: "2026-09-05T12:02:00Z",
});

const bytes = (...values: number[]): Uint8Array<ArrayBuffer> => copyBytes(new Uint8Array(values));

const base64UrlToBytes = (value: string): Uint8Array<ArrayBuffer> => {
  const padded = value.padEnd(value.length + ((4 - (value.length % 4)) % 4), "=");
  return fromBase64(padded.replace(/-/g, "+").replace(/_/g, "/"));
};

const fromBase64 = (value: string): Uint8Array<ArrayBuffer> => {
  const binary = globalThis.atob(value);
  const result = new Uint8Array(binary.length);
  for (let index = 0; index < binary.length; index += 1) {
    result[index] = binary.charCodeAt(index);
  }
  return result;
};

const utf8 = (value: string): Uint8Array<ArrayBuffer> => fromUtf8(value);

const copyBytes = (value: Uint8Array): Uint8Array<ArrayBuffer> => {
  const result = new Uint8Array(value.byteLength);
  result.set(value);
  return result;
};

const toArrayBuffer = (value: Uint8Array): ArrayBuffer => copyBytes(value).buffer;

const sourceBytes = (source: BufferSource): Uint8Array<ArrayBuffer> => {
  if (ArrayBuffer.isView(source)) {
    return copyBytes(new Uint8Array(source.buffer, source.byteOffset, source.byteLength));
  }
  return copyBytes(new Uint8Array(source));
};

describe("passkey browser ceremony helpers", () => {
  it("decodes registration options into ArrayBuffer fields for navigator.credentials.create", () => {
    const options = decodeRegistrationOptions(
      optionsView({
        rp: {id: "localhost", name: "Tuntun"},
        user: {id: "AQIDBA", name: "owner", displayName: "Owner"},
        challenge: "BQYHCA",
        pubKeyCredParams: [{type: "public-key", alg: -7}],
        timeout: 120000,
        authenticatorSelection: {
          residentKey: "preferred",
          userVerification: "required",
        },
        excludeCredentials: [
          {type: "public-key", id: "CQoL", transports: ["internal", "hybrid"]},
        ],
        attestation: "none",
      }),
    );

    expect(sourceBytes(options.challenge)).toEqual(bytes(5, 6, 7, 8));
    expect(sourceBytes(options.user.id)).toEqual(bytes(1, 2, 3, 4));
    expect(sourceBytes(options.excludeCredentials?.[0]?.id ?? new ArrayBuffer(0))).toEqual(
      bytes(9, 10, 11),
    );
    expect(options.authenticatorSelection?.userVerification).toBe("required");
    expect(options.attestation).toBe("none");
  });

  it("decodes assertion options and preserves allowCredential transports", () => {
    const options = decodeAssertionOptions(
      optionsView({
        challenge: "AQID",
        timeout: 120000,
        rpId: "localhost",
        allowCredentials: [
          {type: "public-key", id: "BAUG", transports: ["usb", "internal"]},
        ],
        userVerification: "required",
      }),
    );

    expect(sourceBytes(options.challenge)).toEqual(bytes(1, 2, 3));
    expect(options.rpId).toBe("localhost");
    expect(sourceBytes(options.allowCredentials?.[0]?.id ?? new ArrayBuffer(0))).toEqual(
      bytes(4, 5, 6),
    );
    expect(options.allowCredentials?.[0]?.transports).toEqual(["usb", "internal"]);
  });

  it("encodes platform registration and assertion results into canonical DTO base64", () => {
    const registration = encodeRegistrationCredential({
      id: "ignored-browser-text-id",
      rawId: toArrayBuffer(bytes(1, 2)),
      type: "public-key",
      response: {
        clientDataJSON: toArrayBuffer(bytes(3, 4)),
        attestationObject: toArrayBuffer(bytes(5, 6)),
        getTransports: () => ["internal", "hybrid"],
      } as AuthenticatorAttestationResponse,
      getClientExtensionResults: () => ({}),
      authenticatorAttachment: "platform",
    } as unknown as PublicKeyCredential);

    const assertion = encodeAssertionCredential({
      id: "ignored-browser-text-id",
      rawId: toArrayBuffer(bytes(7, 8)),
      type: "public-key",
      response: {
        clientDataJSON: toArrayBuffer(bytes(9, 10)),
        authenticatorData: toArrayBuffer(bytes(11, 12)),
        signature: toArrayBuffer(bytes(13, 14)),
        userHandle: toArrayBuffer(bytes(15, 16)),
      } as AuthenticatorAssertionResponse,
      getClientExtensionResults: () => ({}),
      authenticatorAttachment: "platform",
    } as unknown as PublicKeyCredential);

    expect(registration).toEqual({
      credential_id_b64: "AQI=",
      client_data_json_b64: "AwQ=",
      attestation_object_b64: "BQY=",
      transports: ["internal", "hybrid"],
    });
    expect(assertion).toEqual({
      credential_id_b64: "Bwg=",
      client_data_json_b64: "CQo=",
      authenticator_data_b64: "Cww=",
      signature_b64: "DQ4=",
      user_handle_b64: "DxA=",
    });
  });

  it("creates non-exportable loopback proof keys and signs DPoP payloads", async () => {
    const keyPair = await generateLoopbackProofKeyPair();
    const publicKeyB64 = await exportLoopbackProofPublicKeyB64(keyPair.publicKey);
    const publicJwk = JSON.parse(
      new TextDecoder().decode(fromBase64(publicKeyB64)),
    ) as JsonWebKey;

    const proof = await signLoopbackDpopProof({
      privateKey: keyPair.privateKey,
      token: "tkn_aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
      nonce: "nonce_bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
      method: "POST",
      url: "http://127.0.0.1:8787/api/v1/overview",
      body: utf8('{"ok":true}'),
      jti: "00000000-0000-4000-8000-000000000123",
      now: new Date("2026-09-05T12:00:00Z"),
    });
    const [, payloadB64, signatureB64] = proof.split(".");
    const payloadBytes = base64UrlToBytes(payloadB64 ?? "");
    const signature = base64UrlToBytes(signatureB64 ?? "");
    const payload = JSON.parse(new TextDecoder().decode(payloadBytes)) as Record<string, unknown>;
    const verifyKey = await crypto.subtle.importKey(
      "jwk",
      publicJwk,
      {name: "ECDSA", namedCurve: "P-256"},
      false,
      ["verify"],
    );

    expect(keyPair.privateKey.extractable).toBe(false);
    expect(Object.keys(publicJwk).sort()).toEqual(["crv", "kty", "x", "y"]);
    expect(proof.startsWith("tuntun-dpop-v1.")).toBe(true);
    expect(payload["htm"]).toBe("POST");
    expect(payload["htu"]).toBe("http://127.0.0.1:8787/api/v1/overview");
    expect(payload["nonce"]).toBe("nonce_bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb");
    expect(signature.byteLength).toBe(64);
    await expect(
      crypto.subtle.verify(
        {name: "ECDSA", hash: "SHA-256"},
        verifyKey,
        signature,
        payloadBytes,
      ),
    ).resolves.toBe(true);
  });
});
