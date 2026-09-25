# Task 3 implementation report — source and test freeze

2026-09-20. The internal prepared guardian decision path is implemented and frozen
for independent review. The supplementary 251-path baseline was not overwritten.
No Git writes, installs, downloads, listeners, browser, provider calls, installed
databases, installed credentials, Keychain, hardware, SSH, VPN, or services were used.
All tests use private synthetic SQLCipher and ephemeral P-256 authenticators.

## Delivered

- `SqlMemoryApprovalLocatorService.issue(context, proposal_id, proposal_version=1)`
  is the authenticated internal issuer. It returns a random 32-byte opaque handle.
  Storage contains a purpose-separated keyed token digest and a separate keyed
  complete scope commitment; no token or claim body is stored in the mapping.
  Expiry is bounded by proposal, owner session, and five minutes. Expired mappings
  are pruned on issuance; the locator migration retains ephemeral deletion semantics.
- Issuance and resolution require the real current owner, exact household/current
  child/current guardian, generations, original current consent, and proposal
  version. Metadata and current authority are checked before selecting a pending
  claim body. The full persisted proposal HMAC is checked before review or staging.
- Exact closed approve/edit-approve/reject intents contain only the opaque handle
  and decision fields. Confirmation requires actual `True`, including against
  constructed-model integer substitution. The public-style edit remains 512
  characters and preference-only.
- The mapper generates a distinct guardian action ID, child target, prepared result
  ID, exact replacement deadline, real admin source receipt/provenance, and the
  complete canonical decision via Task 1 `child_memory_decision_parameters`.
- `PreparedMemoryReview` carries the complete typed final content for all six durable
  kinds, the handle, child target, operation, proposal/target versions, audience,
  sensitivity, prepared expiry, and target deadline. Reject review displays the
  original rejected content. Authority IDs are excluded. The 256-character heading
  remains short; no plaintext claim column or second confirmation source was added.
- Preparation retry regenerates review from the reloaded frozen action and freshly
  authorized proposal. The exact-type dispatcher preserves profile export/delete
  behavior and their `None` review.
- The owner runtime exposes `memory_approvals` and uses the existing mutation and
  action coordinators, provider registry, writer, consent verifier, authentication,
  keys, and UoW. Task 2 supplied the agreed `ActionMemoryRuntime.child_memory_consents`
  field, containing the exact existing identity consent service. The required real
  lifecycle provider readiness check remains intact.
- The full success fixture uses the real provider receipt signer and proposal stager,
  real issuer, prepare/review/passkey floor, real options/challenge/assertion verifier,
  persisted grant, and coordinator/provider/writer. Only owner credential/session
  setup and the explicitly isolated prerequisite consent credential boundary are
  synthetic. `ConsentService` signs, persists, and checks the real consent. No memory
  approval grant, prepared action, success result, or record authority is seeded.

## Files and coordination

This agent owns and freezes these five production files:

1. `apps/core/src/tuntun_core/adapters/sqlcipher/memory_approval_locators.py` (new)
2. `apps/core/src/tuntun_core/api/memory_action_mapper.py` (new)
3. `apps/core/src/tuntun_core/api/memory_review.py` (new)
4. `apps/core/src/tuntun_core/api/mutations.py` (review seam)
5. `apps/core/src/tuntun_core/bootstrap/owner_mutations.py` (shared composition)

And these four test files:

1. `tests/integration/storage/test_owner_memory_mutations.py` (new; 37 cases)
2. `tests/unit/api/test_memory_action_mapper.py` (new; 6 cases)
3. `tests/unit/api/test_owner_mutation_coordinator.py` (existing mapper fixture seam)
4. `tests/integration/storage/test_owner_profile_mutations.py` (explicit None-review assertion)

Root delegated the locator migration, focused migration tests, packaging and current
head assertions to the separate locator-packaging worker. Its final migration path
is `apps/core/migrations/versions/0021_child_memory_locators.py`, revision
`0021_child_memory_locators`; filename matches the existing packaged graph verifier.
That worker owns its separate file inventory, verification and freeze. This report
does not claim its tests as this agent's results.

No contract registry, public route, wire DTO, generated schema or TypeScript client
was changed. The exact structured review is deliberately internal. Root owns the
separate ceremony-to-query integration test; Task 2 owns query/export implementation.

## Behavioral RED evidence

The initial test fixture was corrected before accepting feature RED: action runtime
composition must precede the first consent UoW because facade registration then
closes, and the passkey owner's fixture label needs real `ProfileCrypto` encryption
for strict profile loading. Neither fixture correction was counted as feature RED.

1. `.venv/bin/python -m pytest -q tests/integration/storage/test_owner_memory_mutations.py --tb=short`
   — feature RED: 1 failed in 1.19s, real `MutationCoordinator.prepare` rejected the
   closed memory intent with `profile_mutation_intent_invalid` at the existing
   profile-only dispatch. The temporary preimplementation intent was replaced by
   the production intent and actual issued handle in all retained success tests.
2. `.venv/bin/python -m pytest -q tests/integration/storage/test_owner_memory_mutations.py -k 'denied_scope_never' --tb=short`
   — 2 failed, 35 deselected in 1.69s: wrong guardian and wrong household were denied
   but each had selected `content_json`. After metadata-first ordering: 2 passed,
   35 deselected in 1.06s; both assert zero pending-body SELECTs.
3. `.venv/bin/python -m pytest -q tests/unit/api/test_memory_action_mapper.py --tb=short`
   — 1 failed, 5 passed in 0.32s: a constructed `confirmed=1` intent did not raise.
   Exact-True validation fixes the behavior; all six are included in the final
   covering GREEN run below.

## Final verification

Focused integration command:

```text
.venv/bin/python -m pytest -q tests/integration/storage/test_owner_memory_mutations.py --tb=short
```

37 passed in 36.57s. Coverage includes real K2/N1 approve/edit/reject and exact
replay, regenerated reviews, genuine prepared passkey floors, weak-factor refusal,
changed child/guardian generations and guardian, exact original consent changes,
body integrity and expiry, locator scope/MAC/version/household/guardian faults,
session/intent/grant substitutions, all six complete typed content kinds, bounded
preference editing, and replacement null/past/future deadline/history preservation.

Three separate real-ceremony rollback cases observe the actual grant-consumption
UPDATE and inject failure at the subsequent proposal read, after the record-authority
INSERT, and after the decision-audit INSERT. All new effects and grant consumption
roll back. The earlier independently committed WebAuthn challenge remains consumed.

Final covering command:

```text
.venv/bin/python -m pytest -q tests/unit/api/test_owner_mutation_coordinator.py tests/unit/api/test_profile_action_mapper.py tests/unit/api/test_memory_action_mapper.py tests/integration/storage/test_owner_profile_mutations.py tests/integration/storage/test_owner_memory_mutations.py tests/integration/storage/test_production_owner_passkeys.py tests/integration/memory/test_child_memory_decisions.py tests/integration/memory/test_child_memory_proposal_authority.py --tb=short
```

326 passed in 235.23s (3:55), exit 0. This includes the preserved 69 owner-passkey
tests, existing profile mutations and Task 1 decision/proposal authority coverage.

Static commands, each exit 0:

```text
.venv/bin/ruff check apps/core/src/tuntun_core/api/memory_action_mapper.py apps/core/src/tuntun_core/api/memory_review.py apps/core/src/tuntun_core/api/mutations.py apps/core/src/tuntun_core/adapters/sqlcipher/memory_approval_locators.py apps/core/src/tuntun_core/bootstrap/owner_mutations.py tests/integration/storage/test_owner_memory_mutations.py tests/integration/storage/test_owner_profile_mutations.py tests/unit/api/test_memory_action_mapper.py tests/unit/api/test_owner_mutation_coordinator.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/api/memory_action_mapper.py apps/core/src/tuntun_core/api/memory_review.py apps/core/src/tuntun_core/api/mutations.py apps/core/src/tuntun_core/adapters/sqlcipher/memory_approval_locators.py apps/core/src/tuntun_core/bootstrap/owner_mutations.py tests/integration/storage/test_owner_memory_mutations.py tests/integration/storage/test_owner_profile_mutations.py tests/unit/api/test_memory_action_mapper.py tests/unit/api/test_owner_mutation_coordinator.py
.venv/bin/mypy apps/core/src/tuntun_core/api/memory_action_mapper.py apps/core/src/tuntun_core/api/memory_review.py apps/core/src/tuntun_core/api/mutations.py apps/core/src/tuntun_core/adapters/sqlcipher/memory_approval_locators.py apps/core/src/tuntun_core/bootstrap/owner_mutations.py
git diff --check -- apps/core/src/tuntun_core/api/memory_action_mapper.py apps/core/src/tuntun_core/api/memory_review.py apps/core/src/tuntun_core/api/mutations.py apps/core/src/tuntun_core/adapters/sqlcipher/memory_approval_locators.py apps/core/src/tuntun_core/bootstrap/owner_mutations.py tests/integration/storage/test_owner_memory_mutations.py tests/integration/storage/test_owner_profile_mutations.py tests/unit/api/test_memory_action_mapper.py tests/unit/api/test_owner_mutation_coordinator.py
.venv/bin/python scripts/generate_schemas.py --check
.venv/bin/python scripts/generate_contract_fixtures.py --check
.venv/bin/python scripts/generate_openapi.py --check
```

Ruff: all checks passed. Format: 9 files already formatted. Mypy: no issues in 5
production files under the repository's strict configuration. The three generator
checks are read-only drift verification; all returned exit 0 with no drift.

Inherited noise remains unchanged: one LangChainPendingDeprecationWarning about
future `allowed_objects` defaults; mypy notes an unused LocalAuthentication override.
No dependency or warning-suppression change was made.

## Self-review and boundaries

Self-review checked the issuer-to-resolver storage use, digest purpose/key separation,
scope MAC, metadata-before-body order, real original receipt/generation checks,
action/actor/child identifier separation, final canonical commitment reuse, frozen
review regeneration, shared runtime identity, single consumption engine, minimized
audit, rollback and replay. The metadata-first issue identified by root was reproduced
and fixed with SQL-observed tests before freeze.

The full provider-output success remains preference create. Supplemental six-kind
and replacement tests call the existing internal production memory proposal staging
service with strict typed variants, obtaining real authority capture; they do not
widen the assistant/provider mapper or claim a new public proposal-creation surface.

No browser/list/notification delivery, non-owner guardian login, new-claim reapproval
UI, separate delete ceremony, owner memory readers, home readiness, physical device
acceptance, or full-project completion is claimed. Those accepted full-goal items
remain open. This internal composition requires independent root review and final
cross-task integration before increment acceptance.

## Source/test SHA-256 freeze

```text
f19bb280bb6ea24d04c9ceb3165d18dc277b1bb2af4acf7940ad52a758bb670d  apps/core/src/tuntun_core/api/memory_action_mapper.py
46e767f491da6d06c31bd73ab9654389be7e914b1db75611b03c4b9901da269e  apps/core/src/tuntun_core/api/memory_review.py
56271f7acc1180238e3fed22647066a3da8d50c4bcf538ec862df56b58f03813  apps/core/src/tuntun_core/api/mutations.py
3338714442fe305d75b3b09deca3468904964f83e13f3fc1cb2ecd43f5d4f0eb  apps/core/src/tuntun_core/adapters/sqlcipher/memory_approval_locators.py
2bbd89440f55870ca7390dd9f42493843fe8fbdc33596978dac0aa6d4f8426df  apps/core/src/tuntun_core/bootstrap/owner_mutations.py
80ee1181baccb67f101ff24eb10bd5448acbe23d4dfdd8043bfa2af19c58fdff  tests/integration/storage/test_owner_memory_mutations.py
cf6b6dda220e842379719b3453922802d4ec75a598609308347b5ec82c89f000  tests/integration/storage/test_owner_profile_mutations.py
129745c17980e11a3d766559f6401735abf083792fb0078e748c2be07d9857e6  tests/unit/api/test_memory_action_mapper.py
3c8699285ef6a109a6708e45e2c62f1c07afd14238703d99078b5a25b7607944  tests/unit/api/test_owner_mutation_coordinator.py
```

All owned command sessions have exited. No Task 3 source/test changes are planned
after this freeze unless independent review finds a concrete issue.
