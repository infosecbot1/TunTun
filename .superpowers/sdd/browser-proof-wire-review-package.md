# Browser proof wire task-scoped review package

Uncommitted; HEAD f779ee813929fdcf142d4adc681d2704c83f3a09.
Baseline is exact dirty-file beforeimage SHA2566f019de79445be4ca8013bb01d9705bac17c4f3a49664053813349cc3e14737c, not Git HEAD. New test files were absent.
Note: actual Git HEAD is f779ee813929fdcf142d4adc681d2704c83f3a09; no commits made.


```diff
diff --git a/.superpowers/sdd/browser-proof-wire-owner-console-client.before.ts b/apps/admin/src/api/owner-console-client.ts
index 26c05ee..25668d6 100644
--- a/.superpowers/sdd/browser-proof-wire-owner-console-client.before.ts
+++ b/apps/admin/src/api/owner-console-client.ts
@@ -1139,53 +1139,62 @@ async function createProofKey(): Promise<ProofKeyState> {
     ["sign", "verify"],
   );
   return {
     privateKey: pair.privateKey,
     publicKey: pair.publicKey,
   };
 }
 
 async function exportProofPublicKey(publicKey: CryptoKey): Promise<string> {
   const jwk = await globalThis.crypto.subtle.exportKey("jwk", publicKey);
-  return stringToBase64Url(JSON.stringify(jwk));
+  if (
+    jwk.crv !== "P-256" ||
+    jwk.kty !== "EC" ||
+    typeof jwk.x !== "string" ||
+    typeof jwk.y !== "string"
+  ) {
+    throw new TuntunClientProtocolError("proof public key is invalid");
+  }
+  const publicJwk = {crv: jwk.crv, kty: jwk.kty, x: jwk.x, y: jwk.y};
+  return bytesToBase64(new TextEncoder().encode(JSON.stringify(publicJwk)));
 }
 
 async function createDpopProof(
   input: LoopbackProofInput,
   privateKey: CryptoKey,
 ): Promise<string> {
-  const header = stringToBase64Url(JSON.stringify({alg: "ES256", typ: "dpop+jwt"}));
   const tokenHash = await globalThis.crypto.subtle.digest(
     "SHA-256",
     new TextEncoder().encode(input.token),
   );
   const bodyBytes = new ArrayBuffer(input.body.byteLength);
   new Uint8Array(bodyBytes).set(input.body);
   const bodyHash = await globalThis.crypto.subtle.digest("SHA-256", bodyBytes);
-  const payload = stringToBase64Url(
+  // Fixed ASCII fields in canonical key order match the server's v1 payload.
+  const payload = new TextEncoder().encode(
     JSON.stringify({
       ath: bytesToBase64Url(new Uint8Array(tokenHash)),
-      bht: bytesToBase64Url(new Uint8Array(bodyHash)),
+      body_sha256: bytesToBase64Url(new Uint8Array(bodyHash)),
       htm: input.method,
       htu: input.url,
       iat: Math.floor(Date.now() / 1000),
       jti: globalThis.crypto.randomUUID(),
       nonce: input.proofNonce,
+      v: 1,
     }),
   );
-  const signingInput = `${header}.${payload}`;
   const signature = await globalThis.crypto.subtle.sign(
     {hash: "SHA-256", name: "ECDSA"},
     privateKey,
-    new TextEncoder().encode(signingInput),
+    payload,
   );
-  return `${signingInput}.${bytesToBase64Url(new Uint8Array(signature))}`;
+  return `tuntun-dpop-v1.${bytesToBase64Url(payload)}.${bytesToBase64Url(new Uint8Array(signature))}`;
 }
 
 function decodePasskeyRequestOptions(encoded: string): PublicKeyCredentialRequestOptions {
   const parsed = JSON.parse(
     new TextDecoder().decode(base64UrlToBytes(encoded)),
   ) as Record<string, unknown>;
   return {
     ...parsed,
     allowCredentials: Array.isArray(parsed.allowCredentials)
       ? parsed.allowCredentials.map((credential) => {
@@ -1208,49 +1217,49 @@ function encodeAssertion(
   if (
     !isRecord(credential) ||
     credential.type !== "public-key" ||
     !("rawId" in credential) ||
     !isRecord(credential.response)
   ) {
     throw new TuntunClientProtocolError("passkey assertion response is invalid");
   }
   const response = credential.response;
   return {
-    authenticator_data_b64: bufferSourceToBase64Url(response.authenticatorData),
-    client_data_json_b64: bufferSourceToBase64Url(response.clientDataJSON),
-    credential_id_b64: bufferSourceToBase64Url(credential.rawId),
-    signature_b64: bufferSourceToBase64Url(response.signature),
+    authenticator_data_b64: bufferSourceToBase64(response.authenticatorData),
+    client_data_json_b64: bufferSourceToBase64(response.clientDataJSON),
+    credential_id_b64: bufferSourceToBase64(credential.rawId),
+    signature_b64: bufferSourceToBase64(response.signature),
     user_handle_b64:
       response.userHandle === null || response.userHandle === undefined
         ? null
-        : bufferSourceToBase64Url(response.userHandle),
+        : bufferSourceToBase64(response.userHandle),
   };
 }
 
-function bufferSourceToBase64Url(value: unknown): string {
-  if (value instanceof ArrayBuffer) return bytesToBase64Url(new Uint8Array(value));
+function bufferSourceToBase64(value: unknown): string {
+  if (value instanceof ArrayBuffer) return bytesToBase64(new Uint8Array(value));
   if (ArrayBuffer.isView(value)) {
-    return bytesToBase64Url(
+    return bytesToBase64(
       new Uint8Array(value.buffer, value.byteOffset, value.byteLength),
     );
   }
   throw new TuntunClientProtocolError("passkey binary field is invalid");
 }
 
-function stringToBase64Url(value: string): string {
-  return bytesToBase64Url(new TextEncoder().encode(value));
+function bytesToBase64(bytes: Uint8Array): string {
+  let binary = "";
+  for (const byte of bytes) binary += String.fromCharCode(byte);
+  return btoa(binary);
 }
 
 function bytesToBase64Url(bytes: Uint8Array): string {
-  let binary = "";
-  for (const byte of bytes) binary += String.fromCharCode(byte);
-  return btoa(binary).replaceAll("+", "-").replaceAll("/", "_").replace(/=+$/u, "");
+  return bytesToBase64(bytes).replaceAll("+", "-").replaceAll("/", "_").replace(/=+$/u, "");
 }
 
 function base64UrlToBytes(value: string): Uint8Array {
   const padded = value.replaceAll("-", "+").replaceAll("_", "/").padEnd(
     Math.ceil(value.length / 4) * 4,
     "=",
   );
   const binary = atob(padded);
   return Uint8Array.from(binary, (character) => character.charCodeAt(0));
 }

```

```diff
diff --git a/tests/security/test_owner_browser_wire.py b/tests/security/test_owner_browser_wire.py
new file mode 100644
index 0000000..1e2e685
--- /dev/null
+++ b/tests/security/test_owner_browser_wire.py
@@ -0,0 +1,264 @@
+from __future__ import annotations
+
+import base64
+import hashlib
+import json
+import shutil
+import subprocess
+import sys
+from dataclasses import replace
+from datetime import UTC, datetime
+from pathlib import Path
+from typing import Any
+
+import pytest
+from tuntun_core.api.auth_dtos import (
+    BoundPasskeyAssertionRequest,
+    PasskeyAssertionApi,
+    PasskeyAssertionRequest,
+)
+from tuntun_core.api.owner_auth import LoopbackProofRequest
+from tuntun_core.services.auth.dpop import (
+    LoopbackDpopRejected,
+    LoopbackDpopVerifier,
+    canonicalize_p256_jwk_json,
+)
+
+ROOT = Path(__file__).resolve().parents[2]
+NOW = datetime(2026, 9, 23, 12, 0, tzinfo=UTC)
+ORIGIN = "http://127.0.0.1:8787"
+TOKEN = "tkn_" + "t" * 39
+NONCES = tuple("nonce_" + marker * 43 for marker in "abcde")
+CHALLENGE = b"\xfb\xff" + bytes(range(30))
+CREDENTIAL_ID = b"\xff\xfb" + bytes(range(30))
+USER_HANDLE = b"\xfb\xff\xfe\xfc"
+PREPARED_ID = "00000000-0000-4000-8000-000000000001"
+IDEMPOTENCY_KEY = "00000000-0000-4000-8000-000000000002"
+
+
+def _b64(raw: bytes) -> str:
+    return base64.b64encode(raw).decode("ascii")
+
+
+def _b64url(raw: bytes) -> str:
+    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")
+
+
+def _json_bytes(value: object) -> bytes:
+    return json.dumps(value, separators=(",", ":"), sort_keys=True).encode("utf-8")
+
+
+def _assertion_fixture() -> dict[str, str]:
+    return {
+        "authenticator_data_b64": _b64(b"\xfb\xff" + bytes(range(35))),
+        "client_data_json_b64": _b64(
+            _json_bytes(
+                {
+                    "challenge": _b64url(CHALLENGE),
+                    "crossOrigin": False,
+                    "origin": ORIGIN,
+                    "type": "webauthn.get",
+                }
+            )
+        ),
+        "credential_id_b64": _b64(CREDENTIAL_ID),
+        "signature_b64": _b64(b"\xfb\xff\xfe\x00\x01"),
+        "user_handle_b64": _b64(USER_HANDLE),
+    }
+
+
+@pytest.fixture(scope="module")
+def browser_wire() -> dict[str, Any]:
+    node = shutil.which("node")
+    assert node is not None, "Node native TypeScript runtime required; no install is attempted"
+    options = {
+        "allowCredentials": [{"id": _b64url(CREDENTIAL_ID), "type": "public-key"}],
+        "challenge": _b64url(CHALLENGE),
+        "rpId": "127.0.0.1",
+        "timeout": 120_000,
+        "userVerification": "required",
+    }
+    fixture = {
+        "assertion": _assertion_fixture(),
+        "grant": {
+            "expires_at": "2026-09-23T12:02:00Z",
+            "step_up_grant_id": "00000000-0000-4000-8000-000000000003",
+        },
+        "next_nonces": list(NONCES[1:]),
+        "now_ms": int(NOW.timestamp()) * 1000,
+        "options": {
+            "expires_at": "2026-09-23T12:02:00Z",
+            "public_key_options_json_b64": _b64(_json_bytes(options)),
+        },
+        "origin": ORIGIN,
+        "overview": {
+            "active_profile_count": 1,
+            "consent_health": "ok",
+            "generated_at": "2026-09-23T12:00:00Z",
+            "pending_operation_count": 0,
+            "profile_count": 1,
+        },
+        "required": {
+            "code": "step_up_required",
+            "display_text": "Verify the fixture operation.",
+            "idempotency_key": IDEMPOTENCY_KEY,
+            "prepared_mutation_id": PREPARED_ID,
+            "required_assurance": "passkey_verified",
+        },
+        "session": {
+            "absolute_expires_at": "2026-09-23T13:00:00Z",
+            "access_mode": "loopback",
+            "csrf_token": None,
+            "idle_expires_at": "2026-09-23T12:30:00Z",
+            "loopback_token": TOKEN,
+            "proof_nonce": NONCES[0],
+        },
+    }
+    completed = subprocess.run(
+        [
+            node,
+            "--experimental-transform-types",
+            str(ROOT / "tests/support/owner_browser_wire_harness.mjs"),
+        ],
+        cwd=ROOT,
+        input=json.dumps(fixture),
+        capture_output=True,
+        text=True,
+        check=False,
+        timeout=30,
+    )
+    if completed.stderr:
+        print(completed.stderr, file=sys.stderr, end="")
+    assert completed.returncode == 0, (
+        "Native TS client harness failed; compatible existing Node is required, "
+        "and no dependency installation or skip is permitted.\n"
+        + completed.stdout
+        + completed.stderr
+    )
+    assert len(completed.stdout.encode("utf-8")) <= 65_536
+    result = json.loads(completed.stdout)
+    assert type(result) is dict
+    return result
+
+
+def test_browser_assertion_binaries_match_strict_server_dtos(
+    browser_wire: dict[str, Any],
+) -> None:
+    expected = _assertion_fixture()
+    login_assertion = PasskeyAssertionApi.model_validate(browser_wire["login_request"]["assertion"])
+    assert login_assertion.model_dump(mode="json") == expected
+    # The HTTP route validates JSON, where strict UUID fields are wire strings.
+    step_up_body = base64.b64decode(
+        browser_wire["protected_requests"][2]["body_b64"], validate=True
+    )
+    step_up = BoundPasskeyAssertionRequest.model_validate_json(step_up_body, strict=True)
+    assert step_up.assertion.model_dump(mode="json") == {**expected, "user_handle_b64": None}
+    assert str(step_up.prepared_mutation_id) == PREPARED_ID
+    assert str(step_up.idempotency_key) == IDEMPOTENCY_KEY
+    assert "+" in expected["signature_b64"] and "/" in expected["signature_b64"]
+    assert expected["credential_id_b64"].endswith("=")
+    assert (
+        browser_wire["native_options"]
+        == [
+            {
+                "allowed_ids_b64": [_b64(CREDENTIAL_ID)],
+                "challenge_b64": _b64(CHALLENGE),
+                "rp_id": "127.0.0.1",
+                "user_verification": "required",
+            }
+        ]
+        * 2
+    )
+
+
+def test_browser_proof_jwk_has_only_public_server_fields(
+    browser_wire: dict[str, Any],
+) -> None:
+    encoded = browser_wire["login_request"]["proof_public_key_p256_jwk_b64"]
+    raw = base64.b64decode(encoded, validate=True)
+    assert _b64(raw) == encoded
+    jwk = json.loads(raw)
+    assert set(jwk) == {"crv", "kty", "x", "y"}
+    assert canonicalize_p256_jwk_json(raw) == _json_bytes(jwk)
+    request = PasskeyAssertionRequest.model_validate(browser_wire["login_request"])
+    assert request.proof_public_key_p256_jwk_b64 == encoded
+
+
+def _proof_requests(browser_wire: dict[str, Any]) -> list[LoopbackProofRequest]:
+    return [
+        LoopbackProofRequest(
+            token=item["token"],
+            proof=item["proof"],
+            method=item["method"],
+            canonical_url=item["url"],
+            body=base64.b64decode(item["body_b64"], validate=True),
+        )
+        for item in browser_wire["protected_requests"]
+    ]
+
+
+def _proof_verifier(browser_wire: dict[str, Any]) -> LoopbackDpopVerifier:
+    encoded = browser_wire["login_request"]["proof_public_key_p256_jwk_b64"]
+    raw = base64.b64decode(encoded, validate=True)
+    assert _b64(raw) == encoded
+    return LoopbackDpopVerifier(proof_public_key_p256_jwk_json=raw)
+
+
+def test_default_browser_proofs_match_server_and_rotate_nonce(
+    browser_wire: dict[str, Any],
+) -> None:
+    requests = _proof_requests(browser_wire)
+    assert len(requests) == 4
+    assert [request.method for request in requests] == ["GET", "POST", "POST", "GET"]
+    assert [request.canonical_url for request in requests] == [
+        ORIGIN + "/api/v1/overview",
+        ORIGIN + "/api/v1/auth/step-up/passkey/options",
+        ORIGIN + "/api/v1/auth/step-up/passkey/verify",
+        ORIGIN + "/api/v1/overview",
+    ]
+    assert requests[0].body == requests[3].body == b""
+    for request in requests[1:3]:
+        assert request.body and _json_bytes(json.loads(request.body)) == request.body
+    assert all(request.proof.startswith("tuntun-dpop-v1.") for request in requests)
+    verifier = _proof_verifier(browser_wire)
+    jti_hashes = set()
+    for index, request in enumerate(requests):
+        verified = verifier.verify(request, expected_nonce=NONCES[index], now=NOW)
+        assert verified.token_sha256 == hashlib.sha256(TOKEN.encode("ascii")).digest()
+        assert verified.iat == int(NOW.timestamp())
+        jti_hashes.add(verified.jti_sha256)
+        prefix, payload_b64url, signature_b64url = request.proof.split(".")
+        assert prefix == "tuntun-dpop-v1"
+        payload = base64.urlsafe_b64decode(payload_b64url + "=" * (-len(payload_b64url) % 4))
+        signature = base64.urlsafe_b64decode(signature_b64url + "=" * (-len(signature_b64url) % 4))
+        assert len(signature) == 64
+        assert list(json.loads(payload)) == [
+            "ath",
+            "body_sha256",
+            "htm",
+            "htu",
+            "iat",
+            "jti",
+            "nonce",
+            "v",
+        ]
+        assert _json_bytes(json.loads(payload)) == payload
+    assert len(jti_hashes) == 4
+
+
+def test_real_browser_post_proof_rejects_request_and_nonce_tampering(
+    browser_wire: dict[str, Any],
+) -> None:
+    request = _proof_requests(browser_wire)[2]
+    verifier = _proof_verifier(browser_wire)
+    verifier.verify(request, expected_nonce=NONCES[2], now=NOW)
+    for altered, error in (
+        (replace(request, method="PUT"), "method"),
+        (replace(request, canonical_url=request.canonical_url + "?other=1"), "url"),
+        (replace(request, token="tkn_" + "x" * 39), "token"),
+        (replace(request, body=request.body + b" "), "body"),
+    ):
+        with pytest.raises(LoopbackDpopRejected, match=error):
+            verifier.verify(altered, expected_nonce=NONCES[2], now=NOW)
+    with pytest.raises(LoopbackDpopRejected, match="nonce"):
+        verifier.verify(request, expected_nonce=NONCES[1], now=NOW)

```

```diff
diff --git a/tests/support/owner_browser_wire_harness.mjs b/tests/support/owner_browser_wire_harness.mjs
new file mode 100644
index 0000000..d7b9fa9
--- /dev/null
+++ b/tests/support/owner_browser_wire_harness.mjs
@@ -0,0 +1,189 @@
+import assert from "node:assert/strict";
+import {readFileSync} from "node:fs";
+import * as moduleApi from "node:module";
+import {extname} from "node:path";
+
+assert.equal(
+  typeof moduleApi.registerHooks,
+  "function",
+  "This targeted test requires native TypeScript transform and registerHooks; no install is attempted.",
+);
+const apiRoot = new URL("../../apps/admin/src/api/", import.meta.url);
+const allowedModules = new Set([
+  "owner-console-client.ts",
+  "client.ts",
+  "bounded-event-stream.ts",
+  "bounded-json.ts",
+  "consent-contract.ts",
+  "profile-lifecycle-contract.ts",
+  "status-events.ts",
+].map((name) => new URL(name, apiRoot).href));
+
+moduleApi.registerHooks({
+  resolve(specifier, context, nextResolve) {
+    if (context.parentURL?.startsWith(apiRoot.href)) {
+      assert(allowedModules.has(context.parentURL), "unexpected client parent module");
+      assert(specifier.startsWith("./"), "unexpected client runtime dependency");
+      const target = new URL(
+        extname(specifier) === "" ? `${specifier}.ts` : specifier,
+        context.parentURL,
+      );
+      assert(allowedModules.has(target.href), "client import escaped scoped source modules");
+      return nextResolve(target.href, context);
+    }
+    return nextResolve(specifier, context);
+  },
+});
+
+const inputText = readFileSync(0, "utf8");
+assert(Buffer.byteLength(inputText, "utf8") <= 65_536, "fixture is too large");
+const fixture = JSON.parse(inputText);
+assert.equal(typeof globalThis.crypto?.subtle?.sign, "function");
+Date.now = () => fixture.now_ms;
+
+function canonicalJson(value) {
+  if (value === null || typeof value !== "object") return JSON.stringify(value);
+  if (Array.isArray(value)) return `[${value.map(canonicalJson).join(",")}]`;
+  return `{${Object.keys(value).sort().map(
+    (key) => `${JSON.stringify(key)}:${canonicalJson(value[key])}`,
+  ).join(",")}}`;
+}
+
+function jsonResponse(value, nonce) {
+  return new Response(canonicalJson(value), {
+    status: 200,
+    headers: {
+      "Cache-Control": "no-store",
+      "Content-Type": "application/json",
+      ...(nonce === undefined ? {} : {"DPoP-Nonce": nonce}),
+    },
+  });
+}
+
+function bytes(value) {
+  if (value === undefined || value === null) return new Uint8Array();
+  if (typeof value === "string") return new TextEncoder().encode(value);
+  if (value instanceof ArrayBuffer) return new Uint8Array(value);
+  if (ArrayBuffer.isView(value)) {
+    return new Uint8Array(value.buffer, value.byteOffset, value.byteLength);
+  }
+  throw new TypeError("unexpected fixture buffer");
+}
+
+function b64(value) {
+  return Buffer.from(bytes(value)).toString("base64");
+}
+
+function bufferFromB64(encoded, view = false) {
+  const raw = Uint8Array.from(Buffer.from(encoded, "base64"));
+  if (!view) return raw.buffer;
+  const padded = new Uint8Array(raw.length + 8).fill(0x7f);
+  padded.set(raw, 4);
+  return new DataView(padded.buffer, 4, raw.length);
+}
+
+const nativeOptions = [];
+Object.defineProperty(globalThis, "navigator", {
+  configurable: true,
+  value: {
+    credentials: {
+      async get({publicKey}) {
+        nativeOptions.push({
+          challenge_b64: b64(publicKey.challenge),
+          allowed_ids_b64: publicKey.allowCredentials.map((item) => b64(item.id)),
+          rp_id: publicKey.rpId,
+          user_verification: publicKey.userVerification,
+        });
+        const secondCeremony = nativeOptions.length === 2;
+        assert(nativeOptions.length <= 2, "unexpected additional WebAuthn ceremony");
+        return {
+          type: "public-key",
+          rawId: bufferFromB64(fixture.assertion.credential_id_b64),
+          response: {
+            authenticatorData: bufferFromB64(fixture.assertion.authenticator_data_b64),
+            clientDataJSON: bufferFromB64(fixture.assertion.client_data_json_b64, true),
+            signature: bufferFromB64(fixture.assertion.signature_b64),
+            userHandle: secondCeremony
+              ? null
+              : bufferFromB64(fixture.assertion.user_handle_b64, true),
+          },
+        };
+      },
+    },
+  },
+});
+
+const calls = [];
+const protectedRequests = [];
+let loginRequest = null;
+let stepUpRequest = null;
+globalThis.fetch = async (input, init = {}) => {
+  const url = String(input);
+  assert.equal(new URL(url).origin, fixture.origin, "unexpected network destination");
+  assert.equal(init.credentials, "omit");
+  assert.equal(init.cache, "no-store");
+  assert.equal(init.redirect, "error");
+  assert.equal(init.referrerPolicy, "no-referrer");
+  const path = new URL(url).pathname;
+  const body = bytes(init.body);
+  const headers = new Headers(init.headers);
+  calls.push({method: init.method, path});
+  if (path === "/api/v1/auth/login/passkey/options") {
+    assert.equal(headers.get("Authorization"), null);
+    assert.equal(headers.get("DPoP"), null);
+    return jsonResponse(fixture.options);
+  }
+  if (path === "/api/v1/auth/login/passkey/verify") {
+    assert.equal(headers.get("Authorization"), null);
+    assert.equal(headers.get("DPoP"), null);
+    loginRequest = JSON.parse(new TextDecoder().decode(body));
+    return jsonResponse(fixture.session);
+  }
+
+  const authorization = headers.get("Authorization");
+  assert.equal(authorization, `Tuntun ${fixture.session.loopback_token}`);
+  const proof = headers.get("DPoP");
+  assert.equal(typeof proof, "string");
+  assert(protectedRequests.length < fixture.next_nonces.length);
+  protectedRequests.push({
+    body_b64: b64(body),
+    method: init.method,
+    proof,
+    token: authorization.slice("Tuntun ".length),
+    url,
+  });
+  const nextNonce = fixture.next_nonces[protectedRequests.length - 1];
+  if (path === "/api/v1/overview") {
+    assert.equal(init.method, "GET");
+    return jsonResponse(fixture.overview, nextNonce);
+  }
+  if (path === "/api/v1/auth/step-up/passkey/options") {
+    assert.equal(init.method, "POST");
+    return jsonResponse(fixture.options, nextNonce);
+  }
+  if (path === "/api/v1/auth/step-up/passkey/verify") {
+    assert.equal(init.method, "POST");
+    stepUpRequest = JSON.parse(new TextDecoder().decode(body));
+    return jsonResponse(fixture.grant, nextNonce);
+  }
+  throw new Error(`unexpected local fixture route: ${path}`);
+};
+
+const {createAdminApiClient} = await import(new URL("owner-console-client.ts", apiRoot).href);
+const client = createAdminApiClient({baseOrigin: fixture.origin});
+await client.loginWithPasskey();
+assert.equal(client.isAuthenticated(), true);
+await client.read("overview");
+assert.equal(await client.completeStepUp(fixture.required), fixture.grant.step_up_grant_id);
+await client.read("overview");
+assert.equal(client.isAuthenticated(), true);
+assert.equal(nativeOptions.length, 2);
+assert.equal(protectedRequests.length, 4);
+assert(loginRequest !== null && stepUpRequest !== null);
+process.stdout.write(JSON.stringify({
+  calls,
+  login_request: loginRequest,
+  native_options: nativeOptions,
+  protected_requests: protectedRequests,
+  step_up_request: stepUpRequest,
+}));

```
