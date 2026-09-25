# Owner overview HTTP: bounded accepted-custody inventory

Source-only inventory of `tests/integration/test_owner_overview_http.py` in full (471 lines). No Python/import/static/runtime/native/listener/network operation or source edit was performed. There is no migration patch or acceptance claim here.

## Result

The module contains **8 async test definitions / 12 parameter-expanded cases**. Its HTTP transport is already in-process `httpx.ASGITransport`, not a listening socket. However, no existing accepted fixture is a drop-in replacement for its legacy full production composition. A real HTTP login/DPoP/overview-reader route is feasible on the accepted empty identity factory using existing services and seeds; constructing the surrounding `OwnerReadPorts` without the original full production graph is an explicit composition-design decision, not an approved fixture rename. The final preparation/claim definition additionally requires the real lifecycle action-memory runtime and sealed production read sources.

## Exact test inventory

| Definition (line) | Cases | Original obligations |
| --- | ---: | --- |
| `test_signed_overview_uses_actual_production_reader` (220) | 1 | Real login and signed GET; 200; exact generated timestamp, total/active counts 1/1, consent `ok`, pending 0; `cache-control: no-store`. |
| `test_no_auth_is_401` (234) | 1 | Existing fixture still performs actual login first; subsequent GET without auth is 401. Do not silently replace this with an app without real auth wiring. |
| `test_actual_signed_consent_health` (241) | 2: revoked, expired | Actual signed FACE receipt with expiry equal to clock now; signed 200; revoked maps to `ok`, expired to `needs_attention`. Current stale async helper call is noted below. |
| `test_total_active_and_foreign_scope_without_labels` (253) | 1 | Seed active and inactive local profiles plus a foreign household/profile; real decrypt trap; signed 200; total 3, active 2; neither label appears. |
| `test_source_fault_is_generic_unavailable` (280) | 3: corrupt_consent, overflow, future_metadata | Real HMAC corruption, 16 extra subjects (17 total), or owner updated-at now+1 second; 503 and exact generic error body; no profile_count disclosure. Current corrupt-consent helper call is stale. |
| `test_terminal_route_auth_revocation_is_401` (304) | 1 | Reader is exact `SqlOwnerOverviewReader`; two actual delegated authorizations on the same reader UOW; factory active owner absent before post-reader session revocation; actual revalidation then 401, no count, exactly one revocation. |
| `test_nonce_writes_preserved_reader_uow_rolls_back` (343) | 1 | Exact factory/clock/auth-session/real-consent object identities; two delegated authorizations per read on one UOW; that reader UOW rolls back and never commits; auth/proof originals do commit; real nonce rotation; second signed request succeeds. |
| `test_real_preparation_and_external_pending_after_expiry` (385) | 2: external=False/True | Capture genuinely authorized context from real HTTP read; actual profile-deletion preparation with exact label; pending count 1; optional real bound passkey step-up, consumed grant, created claim, real external_pending write/commit; advance past preparation expiry but before session idle expiry; final count equals int(external). |

This gives a possible first group of **7 definitions / 10 cases** and a distinct final **1 definition / 2 cases**. These are design/dependency groups, not authorization to weaken or omit the latter cases.

## Current fixture and request chain

`runtime()` (97–217) takes the unrelated `migrated_database` engine, generates an EC passkey, calls `passkeys._seed_owner_and_passkey`, changes its credential RP/origin to `127.0.0.1` / `http://127.0.0.1:8787`, seals the owner label, allocates a new `AsyncUnitOfWorkFactory`, and calls privacy-test `_build_container(..., enabled=True)`.

That helper (`test_runtime_observation_composition.py:114`) creates private application paths/defaults, enters `installed_test_production_openai_runtime_identity`, and calls actual `ProductionContainer.build`. Current production composition (`bootstrap/container.py:2781–2803`, `2873–2899`) resolves the installed release layout, constructs `ClosedEnrollmentAuthority(..., execution_provenance="installed_intact")`, acquires the core-process lease, installs accounting/identity/action facades and builds the full identity/action-memory graph. These are not the accepted offline fixture's already-bound lifetime/authority. Calling it after an accepted identity factory is yielded would also replay repository composition after it is already installed (and, in identity_base, after registration has closed). Do not use it as a second composition step or substitute its provenance/layout checks.

The module then builds real `OwnerAuthPorts` and `build_owner_read_ports` with the same factory/clock/keys, real identity consents and action-memory query/proposal services, and production-owned provider-budget/reachy/offline/privacy sources. It creates the real owner app and an in-process client with the exact original client address, Host/base URL and Origin.

Every case's fixture performs real POST options and POST verification through the app. The assertion is cryptographically signed with the test EC key; the production verifier issues a real loopback token, nonce and persisted session. `Runtime.signed()` signs the exact GET URL, method, empty-body hash, token hash, clock iat, fresh jti and latest nonce, sends the real request, and retains nonce rotation. A synthetic `OwnerRequestContext` or pre-seeded admin session is **not** a replacement for this chain.

The real route (`api/routes/owner_reads.py:126`, `api/owner_reads.py:378`) invokes the actual reader, validates its exact model and performs real post-reader request revalidation. Thus the terminal-revocation and nonce/rollback oracles concern different originals and must remain separate rather than becoming a direct reader-only test.

## Existing accepted pieces that genuinely fit

1. **Empty identity custody plus original passkey seed.** `lockout_case[guest_identity_base]` yields the sole observed installed engine/factory, clock, keys and real identity services without seeding a household or owner and before an original. `test_owner_read_runtime.py:136–163` already uses this exact route with `passkeys._seed_owner_and_passkey(engine, key, custody=case.custody)` and proves its clock equals `passkeys._NOW`. That seed helper's existing optional custody path uses `owner_sync_connection(..., commit=True)`; original UUIDs, credential bytes/public key/user handle and generation 1 are preserved. For this HTTP module, generate the same kind of EC key and retain it for the real POST assertion; do not reuse the direct-reader helper itself, because it seeds a synthetic session and discards the private key. The original two credential/label update transactions can use canonical committed SQL or an explicitly reviewed observed synchronous route; no raw engine bypass.
2. **Real authentication constructor.** `build_production_owner_auth_ports` (`services/auth/owner_passkeys.py:1534`) constructs one actual service shared across login/proof/session/step-up/credential ports. It accepts the existing factory/clock, HTTP relying party, real `case.services.authentication` and existing binding keys, without creating a factory or listener. This can preserve the actual HTTP login/nonce chain rather than borrowing the metadata fixture's synthetic session.
3. **Real overview reader.** `SqlOwnerOverviewReader` needs the actual factory/clock/owner auth service/real consent service already available above. Its original two in-UOW authorization calls, bounded selector, consent HMAC checks, rollback and post-exit clock check can remain intact. The accepted metadata fixture is useful precedent for exact authority/factory binding, but it supplies a synthetic session—not the token/proof/private-key state needed here—and should not be aliased nominally.
4. **Existing owned data helpers.** `metadata_support._accepted_profile` retains the original `_profile` SQL/defaults/IDs/timestamps/encryption and performs only `_canonical_sql`; it can run inside the case's tracked setup worker with original arguments (including inactive/foreign/label and full 16-row overflow). `consent_support._receipt` is now async, produces the real signed receipt and calls `_write`, which owns `_canonical_await`; invoke it from outside another canonical worker. Use sequential completed setup workers and request workers; no nested canonical task ownership. The foreign household insert and corruption writes use closed-data committed callbacks.
5. **Actual HTTP without network.** Retain the existing real app + `ASGITransport` + `AsyncClient`, route URLs/headers/signatures and client context cleanup. Wrap awaited setup/login/request work in canonical tracking on the same factory. The app middleware inspected is direct ASGI, with no explicit create_task/TaskGroup in the inspected owner middleware/auth routes. This is source feasibility, not proof that real request tasks/cleanup have been observed; accepted execution must establish it. The owner fixture alone finalizes the native factory/engine, after client and tracked request cleanup.

## Precise unresolved composition boundary

`build_owner_read_ports` requires exact real types for `LocalMemoryQueryService`, `ActionProposalService`, `ConsentService`, `OwnerProviderBudgetReadSources`, `OwnerReachyAccessReadSources`, `OwnerOfflineReadSources`, and `OwnerPrivacyReadSources`, plus matching auth service/factory, key object identity and shared source boundary/privacy authority. Its privacy input is not a plain constructor port: `OwnerPrivacyReadSources.__init__` rejects construction, and `from_production` validates exact `ProductionContainer`/`CoreContainer`, runtime objects, factory, clock and boundary (`bootstrap/owner_privacy_sources.py:49–110`). Existing identity_base, guest_identity_base, action_evidence and reservation views do not provide this full composition. The accepted search-capture aggregate is a capture-only lifecycle and not a ProductionContainer/read-source issuer.

Two routes require an explicit subsequent decision:

- **Narrow HTTP route composition for the first 10 cases:** retain actual auth service, real SqlOwnerOverviewReader, real app/middleware/routes and real login/DPoP; construct the exact `OwnerReadPorts` bundle with the actual overview callable and fail-closed uninvoked non-overview ports. `OwnerReadPorts` validates callability and `OwnerAppDependencies` requires the exact bundle and matching boundary, so the API technically permits this. But it removes the original `build_owner_read_ports`/production-source composition exercised by this fixture and requires deciding how to preserve the explicit consent identity assertion currently spelled through `rt.production.task1_identity`. A fabricated `production` namespace to satisfy that assertion is not acceptable. This is a candidate test-only dependency narrowing, **not an existing approved seam** or a complete proposal.
- **Preserve the full original composition for all 12:** requires a genuinely coherent accepted pre-original full runtime/read-source setup, including its lease/privacy/action/memory lifecycle and original factory authority. Existing fixture registration or existing search process custody cannot silently be repurposed; production's installed-intact path cannot be relabeled offline or bypassed. This is a larger prerequisite than the current inventory request, and is not designed or approved here.

No existing-fixture-only solution was found that preserves the full original build/read-source contract without either of these additional design decisions. None of the 12 should be presented as application-ready based on a fixture alias alone.

## Additional final-two-case requirements

`build_owner_profile_mutation_runtime` (`bootstrap/owner_mutations.py:75`) requires exact `ActionMemoryRuntime`, `ConsentService`, `LocalAuthenticationService`, all four exact production read-source types, and `require_lifecycle_external_action_provider_ready` before composing real auth/reads/mappers/mutations. An `ActionEvidenceRuntime`, the accepted recovery fixture's action surfaces, or the extracted external test environment is not an `ActionMemoryRuntime` and does not satisfy this API. No cast, fake field bundle or alternate prepared-row insert preserves the test's actual `owner.mutations.prepare` producer.

Both parameter cases require real preparation. The True case additionally requires the original bound passkey assertion with sign_count 3, real step-up grant, actual consume, actual claim authority (`provider_name="lifecycle"`, `created` asserted), and actual prepared external-pending transition in one committed original. These must not become synthetic `AuthContext`, CONFIRM, manual grant/preparation rows, or a recovery-family denial. The False case cannot be independently treated as read-only setup merely because it skips the claim.

The original mutable `metadata_support.Clock.current` assignment must translate to a positive advance of the same accepted clock to `prepared.expires_at + 1 second`; the final strict idle-expiry assertion remains. No replacement clock or extension of grant/session lifetimes is proposed. Source-only design must inspect actual full runtime scope/registration ownership before claiming preparation compatibility.

## Concrete source issues and cleanup constraints

- **Stale async receipt call, three cases:** `consent_support._receipt` is now async at its line 196 and owns canonical setup. HTTP line 243 omits `await` for both consent-health states; line 292 assigns its coroutine and line 296 reads `.id` for corrupt_consent. Therefore these current bodies do not execute their intended signed-receipt seeds. Record an explicit helper-API adaptation in any proposal (await the genuine helper outside a nested canonical worker), rather than claiming the current call semantics remain unchanged or running the prohibited legacy fixture to rediscover it. The intended original SQL/HMAC/state/error oracles must remain.
- All legacy `rt.engine.begin()` writes need owned routes; terminal auth revocation occurs specifically **after** both reader authorizations and with no active owner. Preserve those assertions, perform the actual scoped admin-session UPDATE through a new owned transaction at that point, then delegate the original authority method. Do not revoke earlier.
- Local monkeypatch contexts must enclose actual requests and their settlement and restore before the accepted owner's finalizer. Shared pytest monkeypatch teardown occurs too late for the class rollback/commit hooks. Retain delegated originals and exact commit-vs-rollback/nonce observations; no suppressing exceptions or mock authority success.
- Do not carry the old fixture's `core_process_lease.release_after_shutdown`/`factory.aclose` into a narrow accepted route: no such new production lease would be owned there, and the accepted fixture remains sole native closer. Conversely, a future full runtime route must genuinely account for those responsibilities, not delete them as irrelevant.
- An `rg` scan found no explicit Python imports/references to this module's runtime/helpers from other source modules. That does not authorize changing unrelated fixtures, globally retiring helpers, or assuming dynamic consumers absent.

## Pins for follow-up review

| File | SHA-256 |
| --- | --- |
| `tests/integration/test_owner_overview_http.py` | `fdb0b7cf6b1521c01068bb04607f51c84826131f47a7f584dc09e61a575ac622` |
| `tests/integration/privacy/test_runtime_observation_composition.py` | `54307e02acef08e86dc4a204f791e0e78eea791e724ae793f599b0dc16d52fa1` |
| `tests/owner_lockout_support.py` | `06f6850fa97450e1c852e9872b4bb430363299ef4923c2ad462d8eeb093ae5c8` |
| `tests/integration/storage/test_owner_read_runtime.py` | `d1bfe689ebaca2bdcab5138a7b636806b9bc864b2b3b2cf0dc3b8d731848507c` |
| `tests/integration/storage/test_owner_consent_views.py` | `fba3da7c94aabbf59c5cb8b2fdf468e67f9513585333c270af20b9206519b4d2` |
| `tests/integration/storage/test_owner_metadata_views.py` | `279000366f39aea141c50f7c8c97b6d3337d24fa7b2f6634ea61a24d89af5f1d` |
| `tests/integration/storage/test_production_owner_passkeys.py` | `0a6d6f3372dea539c67ca03a3fd283da043c621be6357de152f4edec7db388c3` |
| `apps/core/src/tuntun_core/bootstrap/owner_read_views.py` | `21513bc8d32101dea094a71c3ef56d9742b4339c6f3874d4ea7a986509f40cc9` |
| `apps/core/src/tuntun_core/bootstrap/owner_mutations.py` | `d6fd3a10065a8117e3f495a7cff6daa7c366cb3df41211527de3b745ed66144c` |
| `apps/core/src/tuntun_core/bootstrap/owner_privacy_sources.py` | `76a9e1dec40c740d1620fb110eaa89cea4a27f9489c8ddb17b47795c3bc92e0e` |

This inventory identifies delivery-relevant real HTTP behavior and its smallest source-supported prerequisites. It does not establish a home/listener/robot/VPN playtest, full Phase 1 completion, or acceptance of any of these unexecuted 12 cases.
