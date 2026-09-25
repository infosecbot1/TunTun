import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import * as moduleApi from "node:module";
import {extname} from "node:path";

assert.equal(
  typeof moduleApi.registerHooks,
  "function",
  "This targeted test requires native TypeScript transform and registerHooks; no install is attempted.",
);
const apiRoot = new URL("../../apps/admin/src/api/", import.meta.url);
const allowedModules = new Set([
  "owner-console-client.ts",
  "client.ts",
  "bounded-event-stream.ts",
  "bounded-json.ts",
  "consent-contract.ts",
  "profile-lifecycle-contract.ts",
  "status-events.ts",
].map((name) => new URL(name, apiRoot).href));

moduleApi.registerHooks({
  resolve(specifier, context, nextResolve) {
    if (context.parentURL?.startsWith(apiRoot.href)) {
      assert(allowedModules.has(context.parentURL), "unexpected client parent module");
      assert(specifier.startsWith("./"), "unexpected client runtime dependency");
      const target = new URL(
        extname(specifier) === "" ? `${specifier}.ts` : specifier,
        context.parentURL,
      );
      assert(allowedModules.has(target.href), "client import escaped scoped source modules");
      return nextResolve(target.href, context);
    }
    return nextResolve(specifier, context);
  },
});

const inputText = readFileSync(0, "utf8");
assert(Buffer.byteLength(inputText, "utf8") <= 65_536, "fixture is too large");
const fixture = JSON.parse(inputText);
assert.equal(typeof globalThis.crypto?.subtle?.sign, "function");
Date.now = () => fixture.now_ms;

function canonicalJson(value) {
  if (value === null || typeof value !== "object") return JSON.stringify(value);
  if (Array.isArray(value)) return `[${value.map(canonicalJson).join(",")}]`;
  return `{${Object.keys(value).sort().map(
    (key) => `${JSON.stringify(key)}:${canonicalJson(value[key])}`,
  ).join(",")}}`;
}

function jsonResponse(value, nonce) {
  return new Response(canonicalJson(value), {
    status: 200,
    headers: {
      "Cache-Control": "no-store",
      "Content-Type": "application/json",
      ...(nonce === undefined ? {} : {"DPoP-Nonce": nonce}),
    },
  });
}

function bytes(value) {
  if (value === undefined || value === null) return new Uint8Array();
  if (typeof value === "string") return new TextEncoder().encode(value);
  if (value instanceof ArrayBuffer) return new Uint8Array(value);
  if (ArrayBuffer.isView(value)) {
    return new Uint8Array(value.buffer, value.byteOffset, value.byteLength);
  }
  throw new TypeError("unexpected fixture buffer");
}

function b64(value) {
  return Buffer.from(bytes(value)).toString("base64");
}

function bufferFromB64(encoded, view = false) {
  const raw = Uint8Array.from(Buffer.from(encoded, "base64"));
  if (!view) return raw.buffer;
  const padded = new Uint8Array(raw.length + 8).fill(0x7f);
  padded.set(raw, 4);
  return new DataView(padded.buffer, 4, raw.length);
}

const nativeOptions = [];
Object.defineProperty(globalThis, "navigator", {
  configurable: true,
  value: {
    credentials: {
      async get({publicKey}) {
        nativeOptions.push({
          challenge_b64: b64(publicKey.challenge),
          allowed_ids_b64: publicKey.allowCredentials.map((item) => b64(item.id)),
          rp_id: publicKey.rpId,
          user_verification: publicKey.userVerification,
        });
        const secondCeremony = nativeOptions.length === 2;
        assert(nativeOptions.length <= 2, "unexpected additional WebAuthn ceremony");
        return {
          type: "public-key",
          rawId: bufferFromB64(fixture.assertion.credential_id_b64),
          response: {
            authenticatorData: bufferFromB64(fixture.assertion.authenticator_data_b64),
            clientDataJSON: bufferFromB64(fixture.assertion.client_data_json_b64, true),
            signature: bufferFromB64(fixture.assertion.signature_b64),
            userHandle: secondCeremony
              ? null
              : bufferFromB64(fixture.assertion.user_handle_b64, true),
          },
        };
      },
    },
  },
});

const calls = [];
const protectedRequests = [];
let loginRequest = null;
let stepUpRequest = null;
globalThis.fetch = async (input, init = {}) => {
  const url = String(input);
  assert.equal(new URL(url).origin, fixture.origin, "unexpected network destination");
  assert.equal(init.credentials, "omit");
  assert.equal(init.cache, "no-store");
  assert.equal(init.redirect, "error");
  assert.equal(init.referrerPolicy, "no-referrer");
  const path = new URL(url).pathname;
  const body = bytes(init.body);
  const headers = new Headers(init.headers);
  calls.push({method: init.method, path});
  if (path === "/api/v1/auth/login/passkey/options") {
    assert.equal(headers.get("Authorization"), null);
    assert.equal(headers.get("DPoP"), null);
    return jsonResponse(fixture.options);
  }
  if (path === "/api/v1/auth/login/passkey/verify") {
    assert.equal(headers.get("Authorization"), null);
    assert.equal(headers.get("DPoP"), null);
    loginRequest = JSON.parse(new TextDecoder().decode(body));
    return jsonResponse(fixture.session);
  }

  const authorization = headers.get("Authorization");
  assert.equal(authorization, `Tuntun ${fixture.session.loopback_token}`);
  const proof = headers.get("DPoP");
  assert.equal(typeof proof, "string");
  assert(protectedRequests.length < fixture.next_nonces.length);
  protectedRequests.push({
    body_b64: b64(body),
    method: init.method,
    proof,
    token: authorization.slice("Tuntun ".length),
    url,
  });
  const nextNonce = fixture.next_nonces[protectedRequests.length - 1];
  if (path === "/api/v1/overview") {
    assert.equal(init.method, "GET");
    return jsonResponse(fixture.overview, nextNonce);
  }
  if (path === "/api/v1/auth/step-up/passkey/options") {
    assert.equal(init.method, "POST");
    return jsonResponse(fixture.options, nextNonce);
  }
  if (path === "/api/v1/auth/step-up/passkey/verify") {
    assert.equal(init.method, "POST");
    stepUpRequest = JSON.parse(new TextDecoder().decode(body));
    return jsonResponse(fixture.grant, nextNonce);
  }
  throw new Error(`unexpected local fixture route: ${path}`);
};

const {createAdminApiClient} = await import(new URL("owner-console-client.ts", apiRoot).href);
const client = createAdminApiClient({baseOrigin: fixture.origin});
await client.loginWithPasskey();
assert.equal(client.isAuthenticated(), true);
await client.read("overview");
assert.equal(await client.completeStepUp(fixture.required), fixture.grant.step_up_grant_id);
await client.read("overview");
assert.equal(client.isAuthenticated(), true);
assert.equal(nativeOptions.length, 2);
assert.equal(protectedRequests.length, 4);
assert(loginRequest !== null && stepUpRequest !== null);
process.stdout.write(JSON.stringify({
  calls,
  login_request: loginRequest,
  native_options: nativeOptions,
  protected_requests: protectedRequests,
  step_up_request: stepUpRequest,
}));
