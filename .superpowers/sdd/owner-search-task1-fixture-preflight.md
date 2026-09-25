# Owner Search Task 1 fixture preflight

Date: 2026-09-22

## Scope and status

This is bounded static preparation for the future connected `503`-to-`200` RED. It
does not create the test, run the test, release the implementation increment, or
claim an implementation result. The owner-approval acceptance prerequisite in
`owner-search-plan-draft.md` remains in force.

Evidence was limited to shell text/search reads of the specified plan/review, the
existing `tests/integration/test_owner_overview_http.py` fixture, and the helpers it
actually calls. The six live files excluded by the assignment were not read. Where
container constructor facts were needed, the immutable
`.superpowers/sdd/owner-approval-final-corrections-before/apps/core/src/tuntun_core/bootstrap/container.py`
copy was used. No Python/import, SQL, test, runtime, Git, network, browser, live, or
authority action was performed.

## Exact minimal dependency and call map

### 1. Pytest-owned storage and catalogue inputs

`tests/integration/test_owner_overview_http.py:43-45` marks the module async and
loads only `tests.integration.storage.conftest` plus `tests.fixtures.budget`. Its
runtime consumes `migrated_database`, built-in `tmp_path`, and `catalog`.

- `migrated_database` creates `tmp_path/private/foundation.db`, applies the real
  Alembic head, opens the SQLCipher engine, and, after the consuming fixture has
  exited, disposes the engine and removes the database/WAL/SHM files
  (`tests/integration/storage/conftest.py:23-39`).
- `catalog` is the real bounded test `PriceCatalog`; its validity interval is
  2026-08-01 through 2026-09-26 and includes the fixture clock's 2026-09-05 instant
  (`tests/fixtures/budget.py:11-16`,
  `tests/integration/storage/test_production_owner_passkeys.py:76-105`).

### 2. Real owner/passkey state and encrypted label

Reuse the sequence at `tests/integration/test_owner_overview_http.py:97-114`
without substituting a fabricated principal:

1. Take `engine = migrated_database.engine`.
2. Generate the credential private key with
   `ec.generate_private_key(ec.SECP256R1())`.
3. Call `passkeys._seed_owner_and_passkey(engine, passkey)`. It inserts the one
   household, active owner subject, `current_owner_authority`, and active
   `owner_admin` WebAuthn credential, with authority/profile/credential generation
   1 and credential sign count 0
   (`tests/integration/storage/test_production_owner_passkeys.py:232-296`).
4. The seed helper uses its localhost RP/origin defaults, so immediately update
   `webauthn_credentials.rp_id` and `.origin` to
   `support._HTTP_RP_ID == "127.0.0.1"` and
   `support._HTTP_ORIGIN == "http://127.0.0.1:8787"`
   (`tests/integration/test_owner_overview_http.py:102-106`,
   `tests/integration/storage/test_owner_profile_mutations.py:56-62`).
5. Create exactly one `keys = task1_test_identity_keys()` and
   `clock = metadata_support.Clock()`. That clock is the mutable production-passkey
   clock at 2026-09-05T12:00:00Z
   (`tests/integration/storage/test_owner_metadata_views.py:30-32`,
   `tests/integration/storage/test_production_owner_passkeys.py:76-105`).
6. Build `ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id)` and
   replace the seeded owner's label with
   `crypto.seal_display_label(household, owner, 1, "Synthetic owner")`
   (`tests/integration/test_owner_overview_http.py:107-113`).
7. Construct the one shared `AsyncUnitOfWorkFactory(engine)` only after those seed
   transactions (`tests/integration/test_owner_overview_http.py:114`).

The called passkey helpers are concrete, not fixture shims: `_user_handle` hashes
`"{household}:{subject}:1:1"` and truncates to 32 bytes
(`test_production_owner_passkeys.py:199-201`); `_assertion` signs genuine WebAuthn
authenticator data and client data, defaulting to sign count 2
(`test_production_owner_passkeys.py:1297-1329`); and
`_proof_public_key_b64` exports the DPoP P-256 public key as base64-encoded canonical
JWK JSON (`test_production_owner_passkeys.py:217-229`).

### 3. Existing production container helper

Call the existing `_build_container` exactly as overview does
(`tests/integration/test_owner_overview_http.py:115-124`):

```text
_build_container(
    tmp_path,
    factory,
    clock,
    catalog,
    BudgetEvidenceService(bytes(range(32)), "overview-http-budget-v1", clock),
    enabled=True,
)
```

The helper creates a private application state root, copies the real provider
defaults to a mode-0600 file, installs the test production runtime identity only
around `ProductionContainer.build`, and passes the real factory, clock, catalogue,
identity key provider, reachy/timer fakes, budget evidence, enabled privacy ports,
and privacy audit appender
(`tests/integration/privacy/test_runtime_observation_composition.py:114-146`,
`tests/fixtures/provider_egress.py:103-107`,
`packages/testing/src/tuntun_testing/openai_runtime_identity.py:175-221`).
The helper returns the actual `ProductionContainer`; it is not a reduced owner-read
stub.

From that container Task 1 needs only:

```text
production.task1_identity
production.action_memory
production.require_owner_provider_budget_read_sources()
production.owner_reachy_access_read_sources(boundary)
production.owner_offline_read_sources(boundary)
production.owner_privacy_read_sources(boundary)
production.core_process_lease
```

The frozen container copy confirms the source methods and their shared privacy
authority construction at lines 2226-2266. It also confirms that
`ProductionContainer.build` releases its newly acquired lease itself if construction
raises (`.../bootstrap/container.py:2675-2678`), before the fixture has received a
`production` object.

### 4. Exact production auth, owner-read, and app composition

Create one exact boundary object:

```text
OwnerApiBoundaryConfig(
    access_mode="loopback",
    allowed_host="127.0.0.1:8787",
    allowed_origin=support._HTTP_ORIGIN,
)
```

Then require `production.task1_identity` and `production.action_memory` to be
non-null and compose auth exactly as
`tests/integration/test_owner_overview_http.py:125-141`:

```text
build_production_owner_auth_ports(
    uow_factory=factory,
    clock=clock,
    relying_party=WebAuthnRelyingParty(
        rp_id=support._HTTP_RP_ID,
        origin=support._HTTP_ORIGIN,
        rp_name="Tuntun",
    ),
    local_authentication=identity.identity_services.authentication,
    binding_root=keys.action_parameters.root_key,
    binding_key_id=keys.action_parameters.key_id,
)
```

`build_production_owner_auth_ports` makes one
`ProductionOwnerPasskeyAuthService` and installs that same object in all five auth
slots (`services/auth/owner_passkeys.py:1321-1353`). This identity is enforced by
`build_owner_read_ports` (`bootstrap/owner_read_views.py:81-87`); a fake auth port or
separately constructed session authority will fail composition.

Compose reads with the exact keyword set at
`tests/integration/test_owner_overview_http.py:142-156`:

```text
build_owner_read_ports(
    household_id=household,
    async_uow_factory=factory,
    clock=clock,
    keys=keys,
    auth=auth,
    memory_queries=actions.memory_queries,
    action_proposals=actions.action_proposals,
    consents=identity.identity_services.consents,
    provider_budget_read_sources=production.require_owner_provider_budget_read_sources(),
    reachy_access_read_sources=production.owner_reachy_access_read_sources(boundary),
    offline_read_sources=production.owner_offline_read_sources(boundary),
    privacy_read_sources=production.owner_privacy_read_sources(boundary),
    approval_history_keys=ApprovalHistoryVerificationKeys(keys.action_parameters),
)
```

The builder requires exact concrete types, the same UoW factory bound into auth, the
same boundary object and privacy-authority object across the reachy/offline/privacy
source bundles, and object identity between
`approval_history_keys.request_decision_material` and `keys.action_parameters`
(`bootstrap/owner_read_views.py:36-92`). It currently binds
`owner_search_reader=unavailable`, whose body raises
`PermissionError("owner_read_source_unavailable")`
(`bootstrap/owner_read_views.py:177-201`).

Finally create exactly
`create_owner_app(OwnerAppDependencies(boundary=boundary, auth=auth, reads=reads))`
(`test_owner_overview_http.py:157`). Do not add placeholder defaults explicitly:
`OwnerAppDependencies` supplies downloads, profile mutations, status, and static
defaults, and rejects a boundary object different from `reads.bound_boundary`
(`api/owner_app.py:24-53`). `create_owner_app` registers auth and owner-read routes,
including the existing `/api/v1/search` route (`api/owner_app.py:56-90`,
`api/routes/owner_reads.py:351-366,504-510`).

### 5. Real passkey login before fixture publication

Use the existing in-process transport and login sequence
(`tests/integration/test_owner_overview_http.py:158-180`):

```text
proof_key = ec.generate_private_key(ec.SECP256R1())
httpx.AsyncClient(
    transport=httpx.ASGITransport(app=app, client=("127.0.0.1", 47000)),
    base_url=support._HTTP_ORIGIN,
    headers={"Origin": support._HTTP_ORIGIN},
)
POST /api/v1/auth/login/passkey/options with json={}
POST /api/v1/auth/login/passkey/verify with:
    assertion = passkeys._assertion(...).model_dump(mode="json")
    proof_public_key_p256_jwk_b64 = passkeys._proof_public_key_b64(proof_key)
```

Decode `public_key_options_json_b64` with ordinary base64, then decode its WebAuthn
`challenge` using `passkeys._unb64url`. The assertion must use the seeded passkey,
`passkeys._user_handle(household, owner)`, and the HTTP RP/origin overrides. Assert
both login responses are 200. Only after verification succeeds may the runtime be
yielded, carrying `login.json()["loopback_token"]` and
`login.json()["proof_nonce"]` (`test_owner_overview_http.py:164-196`).

### 6. Arbitrary exact-path signed GET adaptation

The only required adaptation of `Runtime.signed` is to accept `path: str` and use
that same exact value in both the proof and `client.get(path)`. Preserve the existing
proof construction at `tests/integration/test_owner_overview_http.py:69-94`:

```text
payload = canonical compact/sorted JSON bytes containing:
    ath         = b64url(SHA256(token ASCII bytes))
    body_sha256 = b64url(SHA256(b""))
    htm         = "GET"
    htu         = support._HTTP_ORIGIN + path
    iat         = int(clock.now().timestamp())
    jti         = str(uuid4())
    nonce       = current runtime nonce
    v           = 1
signature = proof_key.sign(payload, ECDSA(SHA256))
DPoP = "tuntun-dpop-v1.{b64url(payload)}.{b64url(signature)}"
GET path with Authorization: "Tuntun {token}" and DPoP: proof
runtime nonce = response.headers.get("dpop-nonce", prior nonce)
```

The query string is part of the authenticated canonical URL. For Task 1, sign and
send the identical literal
`/api/v1/search?query=Home&limit=8`; do not sign only `/api/v1/search`, reorder the
query, or use a separately reconstructed URL. `owner_context` verifies against
`str(request.url)` and the empty request body (`api/owner_auth.py:338-373`). After a
proof is consumed, `OwnerProofNonceMiddleware` publishes the next nonce on the
response, including an authenticated route failure; the client-side update therefore
must occur for every returned signed response, not only for 200 responses
(`api/owner_auth.py:90-161`).

### 7. Why the future connected RED is exactly a 503

The route parses the real `OwnerSearchFilter`, whose `limit` is 1 through 20 with
default 8 (`api/owner_admin_dtos.py:145-161`), then invokes `ports.search` through
the strict filtered-reader wrapper (`api/routes/owner_reads.py:351-366`). Current
composition reaches the concrete placeholder described above. Its `PermissionError`
is mapped by `require_exact_owner_filtered_read_model` to HTTP 503 with
`{"detail":{"code":"owner_read_unavailable"}}` and `Cache-Control: no-store`
(`api/owner_reads.py:503-546`). Thus a future assertion for the planned 200/Home
payload is connected only if seed, production build, login, DPoP, query parsing, and
route lookup all succeeded first.

## Guaranteed cleanup ownership and ordering

Copy the complete `finally` protocol at
`tests/integration/test_owner_overview_http.py:197-217`, including `sys.exception()`
and `BaseException` handling:

1. The nested `async with httpx.AsyncClient(...)` exits first, because the yield is
   inside it.
2. At the top of the outer `finally`, capture `primary = sys.exception()` and start
   an empty ordered cleanup-error list.
3. If `production is not None`, call the synchronous
   `production.core_process_lease.release_after_shutdown()`; capture any
   `BaseException` instead of skipping the next cleanup.
4. Always `await factory.aclose()` next and capture any `BaseException`.
5. If there was a primary exception or cancellation, add every cleanup failure as a
   note to that primary; allow the primary to continue unwinding.
6. If there was no primary, raise the first cleanup failure and add each later
   cleanup failure as an `Additional cleanup` note.
7. After this context manager finishes, the outer `migrated_database` fixture owns
   engine disposal and database/WAL/SHM removal.

This preserves primary/secondary failure visibility and does not detach cleanup.
There is no separate logout in the reference fixture; Task 1's mandated ownership is
the client context, production lease, UoW factory, then migrated database teardown.

## Expected fixture pitfalls before the RED

1. **Wrong RP/origin after seed:** `_seed_owner_and_passkey` stores localhost values.
   Omitting the update to `127.0.0.1` makes passkey verification fail before search.
2. **Publishing before login completes:** the runtime must be yielded only after both
   login calls return 200 and the token/initial proof nonce are available.
3. **Signing a different target:** DPoP `htu` must include the exact path and query
   sent by HTTPX. Signing the path without `?query=Home&limit=8` yields 401, not the
   desired connected 503.
4. **Stale nonce after an error:** the expected 503 still carries the consumed
   proof's next nonce. Update from every signed response so subsequent assertions do
   not fail authentication.
5. **Different boundary instances:** the three production source bundles and
   `OwnerAppDependencies` must receive the same `boundary` object by identity, not
   merely equal configurations.
6. **Different auth service/factory:** all auth slots must be the one service returned
   by `build_production_owner_auth_ports`, using the same exact `factory` later passed
   to `build_owner_read_ports`.
7. **Recreating key material for approval history:** construct
   `ApprovalHistoryVerificationKeys(keys.action_parameters)` from the same `keys`
   object used in the read build; another equal key-material instance fails the
   builder's identity check.
8. **Replacing production graph pieces with light fakes:** the read builder requires
   exact `LocalMemoryQueryService`, `ActionProposalService`, `ConsentService`, and
   source-bundle types. Take them from `production` as the overview fixture does.
9. **Importing future search implementation:** Task 1 needs no search module import.
   The existing public route plus current `owner_search_reader=unavailable` is the
   required connected failure path.
10. **Cleanup masked by cancellation or setup error:** initialize `production = None`
    before the `try`, retain the reference fixture's `BaseException` collection, and
    do not put factory close behind successful lease release. Container construction
    failures already release their internally acquired lease in the frozen
    production constructor.
11. **Closing the engine too early:** the runtime closes only the async UoW factory;
    the pytest `migrated_database` fixture disposes/removes the database after the
    runtime context exits.
12. **Changing feature-state inputs speculatively:** `_build_container` does not pass
    `task1_search_feature_state`; the frozen constructor default is `"absent"`
    (`.../bootstrap/container.py:2268-2282`). The connected owner-search HTTP route is
    already registered independently. Do not invent a Task 1 container keyword.

## Minimal reuse boundary

The future Task 1 test file can copy only the imports and runtime fields needed for
the sequence above. It does not need overview-only mutation helpers, overview reader
introspection, consent support, or later tests from
`test_owner_overview_http.py`. The required reusable seam is precisely: migrated DB
and catalogue plugins; identity/passkey helpers; production `_build_container`;
`ProfileCrypto`; one UoW factory; production auth/read/app constructors; P-256/hash/
JSON DPoP construction; HTTPX ASGI transport; and the full cleanup protocol.
