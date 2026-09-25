# Browser proof wire — task 1 brief

ROOT reviewed every code step against the adopted spec: no placeholders or signature mismatch. This minor compatibility repair changes only the three listed production/test paths; preserve the existing dirty source. The authoritative beforeimage is .superpowers/sdd/browser-proof-wire-owner-console-client.before.ts SHA256 6f019de79445be4ca8013bb01d9705bac17c4f3a49664053813349cc3e14737c. HEAD remains f779ee813929fdcf142d4adc681d2704c83f3a09. No commits or other Git writes. Use apply_patch. TDD RED must precede any production edit. Do not treat setup/import errors as RED; fix harness-only mistakes then repeat. You own ALL runtime during explicit ROOT handoff, run only the two pytest commands below and focused Ruff check/format for the new Python file; no tsc/Vitest dependencies available. Use existing node on PATH and .venv/bin/python only. No installs/downloads/sync/uv run, listeners/network/browser/native/installed DB/Keychain/clock/settings/real credentials/providers/devices/VPN. Save full report in .superpowers/sdd/browser-proof-wire-task-1-report.md including actual commands/results/raw relevant RED/GREEN, paths, hash, concerns and explicit all-terminal runtime handback. Keep inherited warnings unsuppressed. Do not edit progress/spec/plan/beforeimage or other source/tests. No fullPhase1/home/recovery completion claim.

# Browser proof wire compatibility implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. A single designated implementer owns runtime during ROOT's explicit handoff.

**Goal:** Make the actual browser client's assertion/JWK serialization and default proof signer satisfy the already accepted Python server wire contract.

**Architecture:** Correct only the browser wire encoders. A scoped native Node harness imports the actual TypeScript client, supplies synthetic browser inputs and fake fetch, and returns captured requests to pytest; pytest runs the real server DTO, JWK and DPoP validators. The test deliberately does not require a listener, frontend package install, private credentials or a physical WebAuthn ceremony.

**Tech Stack:** Existing TypeScript client, existing Python pytest/Pydantic/cryptography dependencies, existing Node native TypeScript transform and synchronous module resolver hooks.

Adopted specification: `docs/superpowers/specs/2026-09-23-owner-browser-proof-wire.md`.
ROOT's exact production beforeimage is
`.superpowers/sdd/browser-proof-wire-owner-console-client.before.ts`; preserve it
for independent scope review. ROOT already recorded eight passing existing
`test_loopback_dpop.py` tests (command `c1544b`) with the inherited LangChain warning.

## Global constraints

- No configuration, package/dependency, lockfile, CI, server guard, RP/origin or Node-floor change.
- No Git writes, installation, network, listeners, native authentication, installed-state/Keychain/credential access, Reachy, or VPN work.
- One designated implementer runs the source-audited tests/statics below during exclusive runtime handoff. ROOT and other agents remain source-only until explicit all-terminal handback.
- Current local Node 24.2 was independently checked by ROOT: actual client imports work with `--experimental-transform-types` and scoped extensionless-import resolution. Strip-only fails on TypeScript parameter properties in `bounded-json.ts`/`bounded-event-stream.ts`.
- CI selects Node major 22. Recent 22 has the needed native features; missing features produce an explicit targeted test failure, never a silent skip or raised project floor. Preserve Node's experimental warning; do not pass suppression flags.
- Installed owner HTTP/per-listener composition and recovery authority integration remain separate holds/work. This task repairs the existing called client protocol only.

---

## Source contract and changed files

The production path is `apps/admin/src/main.tsx` → `AdminRoot` → default
`createAdminApiClient` → `loginWithPasskey`/`defaultSignProof` → `TuntunClient` →
`browserLoopbackTransport`. Existing browser tests commonly inject a fake signer
and a successful fetch response, so they do not establish server compatibility.

Authoritative server contracts are `api/auth_dtos.py:31–38,56–74,103–110` (canonical
standard base64), `services/auth/dpop.py:106–126` (only `crv,kty,x,y`), and
`dpop.py:63–102,139–167` (prefix, canonical payload, raw-payload signature). Paths
in this paragraph are below `apps/core/src/tuntun_core/`.

### Task 1: Repair the browser wire and exercise it against the real Python validators

**Files:**

- Modify: `apps/admin/src/api/owner-console-client.ts` — only proof export/signing and API assertion base64 helpers.
- Create: `tests/support/owner_browser_wire_harness.mjs` — restricted native TS import and synthetic browser transport capture.
- Create: `tests/security/test_owner_browser_wire.py` — independent actual-client/actual-server wire regressions.

**Interfaces:**

- Consumes actual exported `createAdminApiClient`, its `loginWithPasskey()`, `read("overview")`, and `completeStepUp(required)` methods. No `initialSession`, `signProof` or injected client implementation is used.
- Consumes actual `PasskeyAssertionRequest`, `BoundPasskeyAssertionRequest`, `canonicalize_p256_jwk_json`, `LoopbackProofRequest`, and `LoopbackDpopVerifier.verify`.
- Produces the unchanged public client API with corrected serialized values; no new production exports.
- Harness stdin is one synthetic JSON fixture; stdout is one JSON capture. Node stderr remains available in the ROOT test evidence. No files or sockets are written by the harness.

- [ ] **Step 1: Add the complete native browser-client harness.**

Create `tests/support/owner_browser_wire_harness.mjs` with exactly:

```javascript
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
```

The only runtime imports under the seven source modules are the listed relative
modules. Generated OpenAPI imports are type-only and erased by native transform.
The harness uses real WebCrypto for the production client's key creation/export and
signature generation. Browser WebAuthn and HTTP responses are explicit synthetic
fixtures; the test does not claim a real authenticator or authenticated server session.

- [ ] **Step 2: Add independent cross-language regressions.**

Create `tests/security/test_owner_browser_wire.py` with exactly:

```python
from __future__ import annotations

import base64
import hashlib
import json
import shutil
import subprocess
import sys
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from tuntun_core.api.auth_dtos import (
    BoundPasskeyAssertionRequest,
    PasskeyAssertionApi,
    PasskeyAssertionRequest,
)
from tuntun_core.api.owner_auth import LoopbackProofRequest
from tuntun_core.services.auth.dpop import (
    LoopbackDpopRejected,
    LoopbackDpopVerifier,
    canonicalize_p256_jwk_json,
)

ROOT = Path(__file__).resolve().parents[2]
NOW = datetime(2026, 9, 23, 12, 0, tzinfo=UTC)
ORIGIN = "http://127.0.0.1:8787"
TOKEN = "tkn_" + "t" * 39
NONCES = tuple("nonce_" + marker * 43 for marker in "abcde")
CHALLENGE = b"\xfb\xff" + bytes(range(30))
CREDENTIAL_ID = b"\xff\xfb" + bytes(range(30))
USER_HANDLE = b"\xfb\xff\xfe\xfc"
PREPARED_ID = "00000000-0000-4000-8000-000000000001"
IDEMPOTENCY_KEY = "00000000-0000-4000-8000-000000000002"


def _b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode("ascii")


def _b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _json_bytes(value: object) -> bytes:
    return json.dumps(value, separators=(",", ":"), sort_keys=True).encode("utf-8")


def _assertion_fixture() -> dict[str, str]:
    return {
        "authenticator_data_b64": _b64(b"\xfb\xff" + bytes(range(35))),
        "client_data_json_b64": _b64(
            _json_bytes(
                {
                    "challenge": _b64url(CHALLENGE),
                    "crossOrigin": False,
                    "origin": ORIGIN,
                    "type": "webauthn.get",
                }
            )
        ),
        "credential_id_b64": _b64(CREDENTIAL_ID),
        "signature_b64": _b64(b"\xfb\xff\xfe\x00\x01"),
        "user_handle_b64": _b64(USER_HANDLE),
    }


@pytest.fixture(scope="module")
def browser_wire() -> dict[str, Any]:
    node = shutil.which("node")
    assert node is not None, "Node native TypeScript runtime required; no install is attempted"
    options = {
        "allowCredentials": [{"id": _b64url(CREDENTIAL_ID), "type": "public-key"}],
        "challenge": _b64url(CHALLENGE),
        "rpId": "127.0.0.1",
        "timeout": 120_000,
        "userVerification": "required",
    }
    fixture = {
        "assertion": _assertion_fixture(),
        "grant": {
            "expires_at": "2026-09-23T12:02:00Z",
            "step_up_grant_id": "00000000-0000-4000-8000-000000000003",
        },
        "next_nonces": list(NONCES[1:]),
        "now_ms": int(NOW.timestamp()) * 1000,
        "options": {
            "expires_at": "2026-09-23T12:02:00Z",
            "public_key_options_json_b64": _b64(_json_bytes(options)),
        },
        "origin": ORIGIN,
        "overview": {
            "active_profile_count": 1,
            "consent_health": "ok",
            "generated_at": "2026-09-23T12:00:00Z",
            "pending_operation_count": 0,
            "profile_count": 1,
        },
        "required": {
            "code": "step_up_required",
            "display_text": "Verify the fixture operation.",
            "idempotency_key": IDEMPOTENCY_KEY,
            "prepared_mutation_id": PREPARED_ID,
            "required_assurance": "passkey_verified",
        },
        "session": {
            "absolute_expires_at": "2026-09-23T13:00:00Z",
            "access_mode": "loopback",
            "csrf_token": None,
            "idle_expires_at": "2026-09-23T12:30:00Z",
            "loopback_token": TOKEN,
            "proof_nonce": NONCES[0],
        },
    }
    completed = subprocess.run(
        [
            node,
            "--experimental-transform-types",
            str(ROOT / "tests/support/owner_browser_wire_harness.mjs"),
        ],
        cwd=ROOT,
        input=json.dumps(fixture),
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    if completed.stderr:
        print(completed.stderr, file=sys.stderr, end="")
    assert completed.returncode == 0, (
        "Native TS client harness failed; compatible existing Node is required, "
        "and no dependency installation or skip is permitted.\n"
        + completed.stdout
        + completed.stderr
    )
    assert len(completed.stdout.encode("utf-8")) <= 65_536
    result = json.loads(completed.stdout)
    assert type(result) is dict
    return result


def test_browser_assertion_binaries_match_strict_server_dtos(
    browser_wire: dict[str, Any],
) -> None:
    expected = _assertion_fixture()
    login_assertion = PasskeyAssertionApi.model_validate(
        browser_wire["login_request"]["assertion"]
    )
    assert login_assertion.model_dump(mode="json") == expected
    step_up_body = base64.b64decode(
        browser_wire["protected_requests"][2]["body_b64"], validate=True
    )
    step_up = BoundPasskeyAssertionRequest.model_validate_json(step_up_body, strict=True)
    assert step_up.assertion.model_dump(mode="json") == {**expected, "user_handle_b64": None}
    assert str(step_up.prepared_mutation_id) == PREPARED_ID
    assert str(step_up.idempotency_key) == IDEMPOTENCY_KEY
    assert "+" in expected["signature_b64"] and "/" in expected["signature_b64"]
    assert expected["credential_id_b64"].endswith("=")
    assert browser_wire["native_options"] == [
        {
            "allowed_ids_b64": [_b64(CREDENTIAL_ID)],
            "challenge_b64": _b64(CHALLENGE),
            "rp_id": "127.0.0.1",
            "user_verification": "required",
        }
    ] * 2


def test_browser_proof_jwk_has_only_public_server_fields(
    browser_wire: dict[str, Any],
) -> None:
    encoded = browser_wire["login_request"]["proof_public_key_p256_jwk_b64"]
    raw = base64.b64decode(encoded, validate=True)
    assert _b64(raw) == encoded
    jwk = json.loads(raw)
    assert set(jwk) == {"crv", "kty", "x", "y"}
    assert canonicalize_p256_jwk_json(raw) == _json_bytes(jwk)
    request = PasskeyAssertionRequest.model_validate(browser_wire["login_request"])
    assert request.proof_public_key_p256_jwk_b64 == encoded


def _proof_requests(browser_wire: dict[str, Any]) -> list[LoopbackProofRequest]:
    return [
        LoopbackProofRequest(
            token=item["token"],
            proof=item["proof"],
            method=item["method"],
            canonical_url=item["url"],
            body=base64.b64decode(item["body_b64"], validate=True),
        )
        for item in browser_wire["protected_requests"]
    ]


def _proof_verifier(browser_wire: dict[str, Any]) -> LoopbackDpopVerifier:
    encoded = browser_wire["login_request"]["proof_public_key_p256_jwk_b64"]
    raw = base64.b64decode(encoded, validate=True)
    assert _b64(raw) == encoded
    return LoopbackDpopVerifier(proof_public_key_p256_jwk_json=raw)


def test_default_browser_proofs_match_server_and_rotate_nonce(
    browser_wire: dict[str, Any],
) -> None:
    requests = _proof_requests(browser_wire)
    assert len(requests) == 4
    assert [request.method for request in requests] == ["GET", "POST", "POST", "GET"]
    assert [request.canonical_url for request in requests] == [
        ORIGIN + "/api/v1/overview",
        ORIGIN + "/api/v1/auth/step-up/passkey/options",
        ORIGIN + "/api/v1/auth/step-up/passkey/verify",
        ORIGIN + "/api/v1/overview",
    ]
    assert requests[0].body == requests[3].body == b""
    for request in requests[1:3]:
        assert request.body and _json_bytes(json.loads(request.body)) == request.body
    assert all(request.proof.startswith("tuntun-dpop-v1.") for request in requests)
    verifier = _proof_verifier(browser_wire)
    jti_hashes = set()
    for index, request in enumerate(requests):
        verified = verifier.verify(request, expected_nonce=NONCES[index], now=NOW)
        assert verified.token_sha256 == hashlib.sha256(TOKEN.encode("ascii")).digest()
        assert verified.iat == int(NOW.timestamp())
        jti_hashes.add(verified.jti_sha256)
        prefix, payload_b64url, signature_b64url = request.proof.split(".")
        assert prefix == "tuntun-dpop-v1"
        payload = base64.urlsafe_b64decode(payload_b64url + "=" * (-len(payload_b64url) % 4))
        signature = base64.urlsafe_b64decode(
            signature_b64url + "=" * (-len(signature_b64url) % 4)
        )
        assert len(signature) == 64
        assert list(json.loads(payload)) == [
            "ath", "body_sha256", "htm", "htu", "iat", "jti", "nonce", "v"
        ]
        assert _json_bytes(json.loads(payload)) == payload
    assert len(jti_hashes) == 4


def test_real_browser_post_proof_rejects_request_and_nonce_tampering(
    browser_wire: dict[str, Any],
) -> None:
    request = _proof_requests(browser_wire)[2]
    verifier = _proof_verifier(browser_wire)
    verifier.verify(request, expected_nonce=NONCES[2], now=NOW)
    for altered, error in (
        (replace(request, method="PUT"), "method"),
        (replace(request, canonical_url=request.canonical_url + "?other=1"), "url"),
        (replace(request, token="tkn_" + "x" * 39), "token"),
        (replace(request, body=request.body + b" "), "body"),
    ):
        with pytest.raises(LoopbackDpopRejected, match=error):
            verifier.verify(altered, expected_nonce=NONCES[2], now=NOW)
    with pytest.raises(LoopbackDpopRejected, match="nonce"):
        verifier.verify(request, expected_nonce=NONCES[1], now=NOW)
```

The three primary tests fail independently on old source: API assertion base64,
the outer JWK encoding/extra WebCrypto JWK keys, and wrong proof prefix. The proof
prefix assertion runs before constructing its strict JWK verifier, so it diagnoses
its own producer error without accepting or normalizing any broken producer output.
Every positive path uses the actual serialized values unchanged. The fourth test passes
the real signature first, then checks changed method/URL/token/body/nonce rejection.
Nonce rotation and distinct JTIs are exercised, while durable server replay storage
remains covered by existing server tests; the pure verifier is not a replay store.

- [ ] **Step 3: Implementer runs the intended RED checks.**

```sh
.venv/bin/python -m pytest tests/security/test_owner_browser_wire.py -q -s
```

Expected: four test failures, including the independent assertion-base64, JWK-key
set and `tuntun-dpop-v1` assertions. A harness import/capability failure is a setup
failure, not the intended RED proof. Resolve only source-harness mistakes or use
the already available compatible Node selected by ROOT; do not install dependencies,
skip tests or change supported project versions. ROOT's proven Node import spike
already establishes the native transformation approach.

- [ ] **Step 4: Replace the two production proof functions.**

In `apps/admin/src/api/owner-console-client.ts`, replace the complete existing
`exportProofPublicKey` and `createDpopProof` functions with:

```typescript
async function exportProofPublicKey(publicKey: CryptoKey): Promise<string> {
  const jwk = await globalThis.crypto.subtle.exportKey("jwk", publicKey);
  if (jwk.crv !== "P-256" || jwk.kty !== "EC" ||
      typeof jwk.x !== "string" || typeof jwk.y !== "string") {
    throw new TuntunClientProtocolError("proof public key is invalid");
  }
  const publicJwk = {crv: jwk.crv, kty: jwk.kty, x: jwk.x, y: jwk.y};
  return bytesToBase64(new TextEncoder().encode(JSON.stringify(publicJwk)));
}

async function createDpopProof(
  input: LoopbackProofInput,
  privateKey: CryptoKey,
): Promise<string> {
  const tokenHash = await globalThis.crypto.subtle.digest(
    "SHA-256",
    new TextEncoder().encode(input.token),
  );
  const bodyBytes = new ArrayBuffer(input.body.byteLength);
  new Uint8Array(bodyBytes).set(input.body);
  const bodyHash = await globalThis.crypto.subtle.digest("SHA-256", bodyBytes);
  // Fixed ASCII fields in canonical key order match the server's v1 payload.
  const payload = new TextEncoder().encode(JSON.stringify({
    ath: bytesToBase64Url(new Uint8Array(tokenHash)),
    body_sha256: bytesToBase64Url(new Uint8Array(bodyHash)),
    htm: input.method,
    htu: input.url,
    iat: Math.floor(Date.now() / 1000),
    jti: globalThis.crypto.randomUUID(),
    nonce: input.proofNonce,
    v: 1,
  }));
  const signature = await globalThis.crypto.subtle.sign(
    {hash: "SHA-256", name: "ECDSA"},
    privateKey,
    payload,
  );
  return `tuntun-dpop-v1.${bytesToBase64Url(payload)}.${bytesToBase64Url(new Uint8Array(signature))}`;
}
```

The fixed field set is canonical because the keys are explicitly sorted and values
are bounded ASCII protocol fields/numbers provided by `TuntunClient`. The transport
still supplies exact method, URL and request bytes. Hashes/proof segments remain
unpadded base64url; only the outer API JWK switches to standard padded base64.

- [ ] **Step 5: Replace the API assertion encoding helpers.**

Leave `decodePasskeyRequestOptions` and `base64UrlToBytes` unchanged, preserving
native WebAuthn option/challenge/credential-ID decoding. Replace the complete block
from `encodeAssertion` through `bytesToBase64Url` (ending immediately before
`base64UrlToBytes`) with:

```typescript
function encodeAssertion(
  credential: Credential | null,
): Schema<"tuntun_core.api.auth_dtos.PasskeyAssertionApi"> {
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
    authenticator_data_b64: bufferSourceToBase64(response.authenticatorData),
    client_data_json_b64: bufferSourceToBase64(response.clientDataJSON),
    credential_id_b64: bufferSourceToBase64(credential.rawId),
    signature_b64: bufferSourceToBase64(response.signature),
    user_handle_b64:
      response.userHandle === null || response.userHandle === undefined
        ? null
        : bufferSourceToBase64(response.userHandle),
  };
}

function bufferSourceToBase64(value: unknown): string {
  if (value instanceof ArrayBuffer) return bytesToBase64(new Uint8Array(value));
  if (ArrayBuffer.isView(value)) {
    return bytesToBase64(
      new Uint8Array(value.buffer, value.byteOffset, value.byteLength),
    );
  }
  throw new TuntunClientProtocolError("passkey binary field is invalid");
}

function bytesToBase64(bytes: Uint8Array): string {
  let binary = "";
  for (const byte of bytes) binary += String.fromCharCode(byte);
  return btoa(binary);
}

function bytesToBase64Url(bytes: Uint8Array): string {
  return bytesToBase64(bytes).replaceAll("+", "-").replaceAll("/", "_").replace(/=+$/u, "");
}
```

This removes the now-unused `stringToBase64Url`. `encodeAssertion` is shared by
ordinary login and passkey step-up; the regression exercises both, a nullable handle,
and a nonzero-offset DataView so the helper cannot accidentally encode unrelated
bytes from the underlying buffer.

- [ ] **Step 6: Implementer runs bounded GREEN and existing server guard regressions.**

```sh
.venv/bin/python -m pytest tests/security/test_owner_browser_wire.py tests/security/test_loopback_dpop.py -q -s
```

Expected: all selected tests pass; the new test file contributes four passed tests
and no skips. Preserve the native Node experimental warning in command evidence.
The four new tests and existing `test_loopback_dpop.py` are mandatory. No frontend dependency
install is needed. Existing Vitest/typecheck remain unavailable until their actual
dependencies are available; native TS transformation does not claim a full typecheck.

- [ ] **Step 7: Source review and bounded handoff.**

Confirm the diff touches only the three listed source/test files, the client still
uses its existing non-extractable private key, server DTO/canonicalization/proof/RP
guards have no changes, and the native import hook is scoped to exact source modules.
Report ROOT's actual RED/GREEN evidence and the frontend-tooling limitation. Do not
commit, install, start a listener, claim attended recovery, or modify recovery design
as part of this task. Any later Git operation remains under its existing hold.

## Plan self-review

Coverage is complete for the requested wire repair: outer base64, exact public JWK,
raw canonical DPoP payload, unchanged inner base64url/native options, actual default
client caller, independent failures, real Python validators, GET and nonempty POST
proof binding, nonce rotation and tampering. The native loader uses ROOT's confirmed
transform approach, adds no packages/configuration, and cannot silently skip. This
is a complete one-task plan. ROOT self-reviewed the strict positive wire paths, actual client methods, fixture DTOs, bounded loader and preserved holds; execution follows explicit single-owner handoff.
