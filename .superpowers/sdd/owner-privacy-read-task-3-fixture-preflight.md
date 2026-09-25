# Task 3 fixture migration preflight

2026-09-21. Read-only inspection; no source/test edits or test execution. Formal
spec/plan now supersede the earlier drafts. Task 1 and Task 4 actively edited files
were not inspected. Line references below describe the pre-migration source.

## Required identity recipe

One fixture must create and retain one `clock`, one `factory` and one loopback
`boundary`. Pass those same objects to Core, owner auth and both owner builders.
`privacy_read_sources` comes from the actual production accessor with that same
boundary. Existing offline/Reachy bundles must use its exact authority reference,
including None when genuinely disabled. Equal clocks, a second SQL factory over
the same engine, and reconstructed boundary objects are not replacements.

Core owns clock/factory in `apps/core/src/tuntun_core/bootstrap/container.py:1182`
(slots) and :1239 (assignment). Production retains Core at :2123, task1_identity
at :2139 and action_memory at :2143. Existing production source accessors are
:2215 and :2230. Formal spec :28 requires exact production/Core issuance; its
source read-only boundary/privacy_authority properties are the consumer API.

## Unit builder fixtures

`tests/unit/api/test_owner_read_composition.py:93` creates an exact production
auth-service object with object.__new__ but currently initializes only passkeys.
Change the local helper to receive the shared factory and set service._uow_factory
to that exact object. Keep the actual require_uow_factory method; do not patch it
to succeed. Both the main service and split-authority negative-test service can
retain the same factory so split auth remains the single intended mismatch.

The positive builder tests start at :163 and :304. Each already retains clock and
factory variables; add a coherent disabled production/Core graph for structural
composition, produce its source through from_production/accessor, and explicitly
set both existing read bundles' privacy_authority=None. A structural unit fixture
may use object.__new__ exact classes only with every field that the real source
guard checks initialized coherently; do not call __new__ on OwnerPrivacyReadSources
or bypass its seal. Include exact Core operations/route-authorizer absent-authority
identity where the final Task 1 guard requires it. This is a wiring unit test,
not the connected runtime evidence. If the completed source guard requires more
than a small honest disabled graph, use a real disabled ProductionContainer rather
than reducing the guard.

The positive test at :304 mocks reader classes; add OwnerPrivacyReader capture
alongside _Offline/:386, assert exact dependencies and its privacy binding, and
remove Privacy from the universally-unavailable list at :485. Retain a separate
disabled real-reader unavailable test. The mutation builder's captured dependency
dict at :287 must include the exact passed privacy_read_sources object.

Negative dependency tests at :528/:570/:613–677/:717 should first have a valid
source graph using retained clock/factory variables, then mutate only their named
input. Current repeated inline `_Clock()` calls are unsuitable once the source is
bound to a specific clock. Preserve the intentionally incomplete-arguments test
at :613. Update signature inventory at :588. Preserve error-message/order witnesses
for split auth/source; don't let a newly missing parameter mask the intended case.

`tests/unit/api/test_owner_profile_composition.py:10–31` adds a mandatory
privacy_read_sources keyword assertion. Its bad-household/incomplete-runtime calls
at :39/:55 should pass `privacy_read_sources=SimpleNamespace()` so they continue
testing explicit incomplete composition rather than Python missing-keyword errors.

## Honest disabled fixtures versus authority-dependent tests

`tests/unit/api/test_owner_reachy_access_sources.py:42` defaults to a new
PrivacyAuthorityStore; `tests/unit/api/test_owner_offline_sources.py:38` does too.
Neither default is compatible with an explicitly disabled production Privacy
runtime. Use overrides at migrated callsites; do not globally alter these helpers
and accidentally erase their existing native-authority tests.

These existing builder consumers do not need enabled Privacy to test their main
purpose and can use an honest disabled structural/real Core graph with shared
factory/clock/boundary and None authorities in both bundles:

| File | Builder call | Existing fixture clock/factory setup |
| --- | --- | --- |
| tests/integration/storage/test_owner_profile_results.py | :151 | exported at :105; keys/Clock :115; factory :131 |
| tests/integration/storage/test_owner_memory_mutations.py | :177 | _owner_memory_runtime :105; keys/Clock :114; same existing factory |
| tests/integration/storage/test_owner_read_runtime.py | :341 | test begins :180; keys/mutation_support.Clock :220; existing factory |
| tests/integration/storage/test_owner_profile_mutations.py | :162 | lifecycle test :102; Clock defined :60; existing factory |
| tests/integration/test_owner_provider_budget_http.py | :206 | _sources accepts factory/clock :67; forward existing test pair, don't construct a second one |

Keep all existing real SQL/owner auth/mutation logic; only add the truthful graph
needed for newly mandatory source composition. Privacy remains unavailable in
disabled read-runtime inventory at :530. Do not delete that assertion merely
because the production builder now installs a reader instead of a stub.

The two direct HTTP readers need extra care:

- `tests/integration/test_owner_offline_http.py:113` _runtime accepts
  privacy_closed False/True/None, creates native authority at :167 and composes
  reads at :178. Its tests deliberately close/reopen/change epoch (:323 onwards).
  Preserve those scenarios by sourcing non-None authority from a valid enabled
  production graph and using it in both bundles; disabled graph only for None.
  Keep the separately instrumented ASR lifecycle and inspection counters. Never
  replace all variants with disabled None just to satisfy composition.
- `tests/integration/test_owner_reachy_access_http.py:36` currently creates its
  own native authority via sources(), publishes session, latches disconnect and
  closes at :68–71 before build at :72. Use production's exact authority while
  retaining those transport/session observations. A real enabled graph is simplest
  here; preserve bound_boundary/revocation assertions. No synthetic source bypass.

## Connected real production/auth/private SQL recipe

Reuse construction from
`tests/integration/privacy/test_runtime_observation_composition.py:114` _build_container
(private defaults, installed test runtime identity, actual ProductionContainer,
deterministic ACK ports) with the owner fixture's exact factory and clock. The
helper accepts caller clock/factory/catalog/budget evidence; it does not require
using the provider fixture's default clock. ACK helper :41 supplies real canonical
receipt records, audit helper :103 supplies real local ledger composition. Resource
cleanup releases the private process lease at :190/:213 for unstarted containers;
if a test starts lifecycle work, stop/await it before lease/factory cleanup using
the existing producer test's lifecycle pattern. No live provider/runtime process
is required. Existing factory cleanup remains await factory.aclose().

Private SQL fixture: `tests/integration/storage/conftest.py:24` migrated_database
creates a private SQLCipher database with migrations. Build the identity-enabled
factory through build_task1_sqlcipher_uow_factory with the exact shared clock and
keys, as offline HTTP :129 does. The provider fixture's bare AsyncUnitOfWorkFactory
at `tests/fixtures/provider_routes.py:53` is not automatically the owner identity
repository configuration. Do not add a second owner factory over its engine.

**Concrete date trap:** provider `route_clock()` at
`tests/fixtures/provider_routes.py:66` starts 2026-08-27. Real passkey seed helper
`tests/integration/storage/test_production_owner_passkeys.py:177` writes
current_owner.changed_at and credential/subject timestamps at its _NOW,
2026-09-05 (:60). Using unmodified route_clock makes the owner future-dated and
legitimately ineligible. Use owner support Clock (Sep 5), or a mutable clock at
that instant or later, before production construction; pass the same object to
Core, factory repository configuration, auth and BudgetEvidenceService. Do not
relax changed_at checks or rewrite service time to make the fixture pass. For
direct seeded sessions, keep the selected time within the seeded principal's
expiry interval; HTTP login naturally creates current session times.

Login/proof reuse from `tests/integration/test_owner_offline_http.py:121–240`:
seed actual owner/passkey, update credential RP/origin to 127.0.0.1 constants from
`test_owner_profile_mutations.py:56`, build real auth with the shared factory/clock,
perform actual options+assertion verification, then sign GET with
`tests/security/test_loopback_dpop.py` _proof and rotate returned nonce. Use
httpx.ASGITransport; this is in-process HTTP, not network. Source all three bundles
from production/shared boundary. Seed exactly one current owner initially.

`tests/integration/storage/test_production_owner_passkeys.py:415` and :439 are
direct-reader admin-session/WebAuthn-authority seed helpers; _assertion,
_user_handle (:144), _proof_public_key_b64 (:162) and _unb64url (:135) support
actual HTTP login. Do not substitute an always-success owner authority. The seed
helper uses fixed IDs, so adding a second eligible household for race tests needs
fresh household/subject IDs and explicit SQL, not calling that helper twice.

Race orchestration precedent is offline HTTP :323–394: terminal auth hook,
asyncio events, cancellation and source drift. Reuse barriers, not timing sleeps.
The new test must additionally cover final rollback/exit and same-factory contender
ordering, which that older helper does not itself provide.

## Route fixture migration and remaining gaps

`tests/integration/api/test_owner_app_composition.py:392` Reads.privacy returns a
direct PrivacyView today. Replace it with the new internal envelope, async
revalidate callback and sync finalizer; preserve _record context tracking. Bindings
at :585/:618/:2434 and wrong_privacy at :2264 require coordinated envelope-aware
updates; retain exact response-shape and read-error/401/cancellation checks. These
route stubs are acceptable for API boundary tests, but are not connected actual
production/auth proof.

No existing fixture in the inspected set already combines enabled production
Privacy plus actual owner HTTP authentication in one helper. Task 3 must assemble
those two proven pieces. No new helper file is assigned here; use local helpers in
Task 3-owned modules or obtain root file ownership before extracting shared test
support. Task 1's final disabled-source guard should be inspected only after its
handoff to select the complete structural unit graph. No guard weakening or
service mocking workaround is needed or recommended.
