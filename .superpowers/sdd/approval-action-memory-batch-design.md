# Approval action-memory producer batch — bounded custody design

**Status: source-only recommendation, not an implementation or runtime claim.** Scope is the nine remaining definitions using this module's legacy `production` fixture: eight ordinary definitions / 27 cases, plus one cancellation definition / two cases. Preserve the existing twenty accepted cases separately; do not infer full-module acceptance, change the child-runtime test, or touch the pending HTTP shared-custody design.

**Supersession notice:** ROOT rejected the initial `guest_identity_base` route below because it changes the original `action_authorities_installed=True` handler configuration. The final section, “Superseding exact-composition alternative,” is the current recommendation. It also resolves the earlier optional label choice: preserve the original 32-byte label literally, without AEAD adaptation. The original 27+2 inventory, transaction oracles, clock mapping and cross-file caller audit remain applicable; the earlier permission to accept a different handler does not.

## Recommendation

Use the existing `lockout_case[guest_identity_base]` and call the **actual unchanged `build_sqlcipher_action_memory_runtime`** exactly once on its sole factory, existing clock, exact key bundle and actual `case.services`, before the first original. Then commit the original logical generation-seven owner/device/session seed through an owned original. This route is source-supported without a new phase, factory, engine, authority, facade replacement, registry reopening or copied runtime. A small local harness helper is sufficient; it must not mutate the shared legacy `production` fixture.

Do not substitute `action_evidence`. That phase already registers its three action facades and omits memory execution/query/staging and result-store composition. Rebuilding the real full runtime on it would hit duplicate registration and lose the original whole-builder identity obligation.

## Exact pre-original composition boundary

`tests/owner_lockout_support.py:1948–2076` constructs `guest_identity_base` with the accepted observed engine/accounting factory and real full identity services/closed authority. It skips the lockout owner seed, yields before any original, leaves registration open, and supplies `identity`, `services`, `keys`, `clock`, `factory`, `custody` and `layout`. It supplies no household/owner identity because those tables are empty.

The local helper should require the exact phase, `case.custody["factory"] is case.factory`, no recorded originals, registration still open, identity/services exact equality and same-factory authentication/mutation-scope binding. Capture the facade-name set before composition. The actual builder at `bootstrap/action_memory.py:737–877`:

1. Requires the exact existing `InstallationOwnedMutationScope` and its same-factory binding **before** registering anything.
2. Calls the actual action-evidence builder using `case.services.authentication`; constructs one real approval signer/repository shared downstream; registers `action_proposals`, `action_receipts`, `action_execution_claims` in that order.
3. Constructs the real action result store and registers `action_results`.
4. Constructs real action executor/coordinator, `SqlMemoryRepository`, `LocalMemoryProposalService`, real direct/child approval histories and child decision service; registers real local identity and memory providers; constructs real query service and assistant proposal stager.

These constructors do not allocate an original, enter installation custody, start provider workers, start a production lifecycle, or allocate another native owner. Constructor/factory identity validation remains real. Require the four exact new facade names and still-zero originals after the call; never alter `_registration_closed`. `AsyncUnitOfWorkFactory.__call__` closes registration permanently, so even an innocent pre-composition snapshot/original is forbidden.

Pass the original budget evidence inputs unchanged: `BudgetEvidenceService(bytes(range(32)), "budget-evidence-v1", case.clock)`. This is the original action runtime's usage-evidence collaborator, not a replacement for the already-real accounting BudgetGuard. The legacy fixture already used that independent evidence key mapping; changing it to receipt keys is unnecessary. All actual identity/auth/action/memory collaborators share `case.factory` and `case.clock`. The key values equal `task1_test_identity_keys()`; existing `_signer()` and `_open()` therefore verify the real producer bytes with the original key mapping, while the explicit object-identity assertions remain inside the full runtime.

## Seed and time adaptations requiring explicit preservation treatment

Preserve the `_seed_owner_authority` logical contents: UUID generation order household → subject → device → session; one household; original device kind/fingerprint/public-key/key-id/sequence; original active session with that subject; one active `owner` profile with no guardian, authority generation **7**, profile version 1, no traits/consents/revocation; same household/subject current-owner pointer with generation **7**. Preserve the five statement order and one setup commit, and return exactly household/actor/session identities to the harness. The original synthetic seed is test authority data, not a real passkey grant or installation closure.

The original helper accepts an engine and owns a synchronous transaction. Do not invoke it on a proxy or modify it for unrelated users. Its narrow local canonical counterpart may use the same SQL and parameters in a callback under `_canonical_sql(..., commit=True)`. Construction moves before that first seed transaction, but no builder performs a row read; all producer operations still see the same committed setup before staging. Return no SQLAlchemy Row/Result/connection/original from the callback.

Clock adaptation is explicit, not byte-identical provenance:

- Legacy `_ActionClock` starts at `2026-09-04 21:30:00Z`, with timestamp-based monotonic time. The accepted fixture's genuine `FakeClock` begins `2026-09-05 12:00:00Z` with monotonic 0. Retain that exact clock; do not rewind, replace it or add a second action/memory clock.
- Capture its initial time `T` before seeding; use T for owner/device/session timestamps and the original first-stage time oracle. `_action` already creates expiry at current time + five minutes; `_memory` already creates expiry at current time + four minutes, so keep both helpers unchanged.
- Retry's `clock._now += one second` becomes `clock.advance(one second)` and original `created_at == _NOW` becomes `created_at == T`, while signed byte equality and no-backfill remain exact.
- Expiry's assignment becomes `clock.advance(draft.expires_at - clock.now())`, followed by an exact boundary assertion; retain the expired result and both zero counts. No timeout increase or widened boundary.
- Keep source-mismatch's literal `2026-09-04T11:59:59.000000Z` unchanged. The original predicate is a canonical stored time differing from signed original evidence, not an asserted duration. Under either clock it remains a genuine mismatch; do not substitute an invalid timestamp or easier parse denial.

Label adaptation must not be confused with the prior memory-singleton defect. The legacy action seed's `b"encrypted-owner-label-fixture-v1"` is **32 bytes**, satisfies `Profile.encrypted_display_label`'s min-28 bound, and current `profiles.get_scoped` reconstructs but does not decrypt it. It is not an actually sealed label. There is no source-proven mandatory label-length repair for these 29 cases. A reviewed successor may use actual `ProfileCrypto(case.keys.profile...).seal_display_label(household, actor, 1, "encrypted-owner-label-fixture-v1")` to give the real profile a valid envelope; record that explicit test seed byte change and retain all logical fields. Do not silently call the old bytes cryptographically valid, and do not remove/fake the real profile facade. ROOT should adjudicate this small setup choice before the complete patch.

## Exact ordinary scope and preserved oracles

All names below are in `tests/integration/storage/test_owner_approval_evidence_producers.py`.

| Definition | Cases | Original contract that must remain |
| --- | ---: | --- |
| `test_real_underlying_memory_records_exact_facts_and_full_draft` | 3 (`create`, `replace`, `delete`) | Real repository target creation for replace/delete; real public memory stage; pending status; exact namespace/key/action/actor/resource/target, unavailable fields, sensitivity/count/version/source sensitivity; no content/reason/audience/draft/source-receipt leakage; exact full-draft commitment. |
| `test_retained_memory_metadata_drift_is_rejected` | 3 (same operations) | Real prior target/stage; sensitivity corruption for create or expected-version+1 for replace/delete; actual `require_existing_request_in_uow` ValueError; unconditional rollback of the corruption original. |
| `test_intended_stage_and_independent_underlying_writer_agree` | 1 | Committed local source, actual action public stage and intended link; committed durable zero-memory count before independent real memory public stage; exact commitment equality; all four reason/expiry/session/subject changes alter commitment. |
| `test_production_composition_shares_exact_signer_repository_and_factory` | 1 | Exact ApprovalEvidenceRepository type; same evidence object, same signer object, signer-to-commitment object identity; action/memory/sole-factory identity; runtime action-parameter commitment identity; exact original key-id assertion. |
| `test_retry_preserves_signed_bytes_and_original_time` | 2 (`action`, `memory`) | Real first public stage; sealed bytes retained; one-second clock advance; actual ActionRegistry changed-risk delegate only for action; real retry; exact byte equality and original creation time T. |
| `test_retry_marker_integrity_and_legacy_no_backfill` | 10 (two namespaces × five original states) | Exact legacy/zero-with-evidence/one-without-evidence/bad-MAC/source-mismatch matrix; committed DELETE/marker/trigger-drop/MAC/time SQL; legacy retry retains zero evidence and marker 0; other states retain original `(ValueError, PermissionError)` denial. |
| `test_actual_staging_failure_rolls_back_entire_request` | 6 (two namespaces × three failures) | Preserve committed action source before failure; committed baseline audit count and poison trigger setup; actual evidence INSERT or marker UPDATE poison, exact IntegrityError message; actual same-original stage then caller rollback branch; both request/evidence counts zero and audit count unchanged. |
| `test_expired_memory_return_inserts_neither_source_nor_evidence` | 1 | Real public memory stage at exact expiry, `expired`, both original tables zero. |

Total ordinary cases: **27**, not nine ordinary definitions. Public `stage()` and repository `create()` keep their real internally owned commits; do not replace them with caller `stage_in_uow` except the original explicit caller-rollback branch.

## Owned execution and cancellation split

One ordinary tracked canonical exercise can perform pure context/draft creation, the seed commit and each original sequential stage/read/corruption window. Existing `_accepted_action_attach` and `_accepted_action_sealed` are usable because they depend on the same harness runtime/factory shape and unchanged keys, not on an action-only phase. They preserve committed source and rolled-back evidence-read originals. Leave legacy `_attach` and `_sealed` untouched for external users. New local composition must occur before the exercise's first original; no worker-owning helper may be nested under another `_canonical_await`.

Replace raw engine windows with ordered `_canonical_sql` callbacks, preserving each original commit/read/rollback boundary and materializing exact ints/tuples/bytes. Do not batch separate transactions or read uncommitted state to satisfy a durable oracle. Keep the poison and no-update-trigger changes confined to the accepted scratch database; no manual database/trigger cleanup owner is added. The real fixture alone closes the factory/engine and owns unlink.

The ninth definition, `test_cancellation_after_actual_evidence_write_rolls_back_request`, has **two** namespace cases and is a separately reviewed task by `family_activation_builder`. It must retain the actual delegated `put_request_in_tx` write, thread gate, five-second waits, cancellation before commit, exact CancelledError, both zero-count rollback observations, and original public stage. Use the same full runtime for both namespaces. Parent/child task rooting and actual terminal original proof must precede hook restoration; merely gathering a task or catching `_settle_worker`'s retained error is not sufficient. No complete cancellation implementation is approved by this design; adopt that agent's exact reviewed settlement proposal before these two cases are migrated.

## Composition and authority limits

There is one real identity-composition delta beyond clocks/seed bytes: legacy `production` supplies `action_authorities_installed=True`; existing `guest_identity_base` uses the full builder default False. Thus its post-commit handler is the real `NotInstalledAuthorityRevocationHandler`, not the legacy `ActionAuthorityRevocationHandler` (`bootstrap/container.py:4735–4752`). None of these 29 cases invokes revocation, a post-commit revocation worker, action execution or the composed mutation scope; the explicit composition oracles above concern the actual full action-memory runtime's shared evidence/signer/factory and remain exact. Do **not** claim identical whole identity supervisor configuration. Preserving a positive revocation-handler obligation would need another reviewed route; do not mutate the accepted container/handler to hide the difference.

Both actual action public staging and adult/owner memory public staging use real raw-factory originals and authentic persisted evidence. Adult memory staging reads the actual `profiles.get_scoped` facade, validates active/current profile shape and records real request evidence. It does not enter the composed installation mutation scope, call family qualification, or acquire an installed enrollment lease. The seed remains eligible/unclosed; no genuine enrolled fence or recovery qualification is present. All required guards stay composed and unchanged. These tests establish producer/signature/idempotency/transaction behavior, not WebAuthn authentication, child consent, installed-intact scope, qualified family mutation, revocation, execution or external-provider coverage.

## Cross-file consumers: no shared retirement

Repository-wide Python source search finds ten external importing modules. Keep the legacy fixture, its dependencies/imports and public helper bodies unchanged:

- `tests/integration/storage/test_owner_approval_event_storage.py`, `test_owner_approval_snapshots.py`, `test_action_approval_revocation_history.py`, and `tests/integration/memory/test_direct_memory_approval_history.py` directly import both `production` and `head_sqlcipher_engine` for pytest fixture resolution. This batch cannot retire either symbol or their builders/`pytest_asyncio`/`_ActionClock`/seed imports.
- `tests/integration/actions/test_owner_approval_identity_history.py`, `test_owner_approval_action_history.py`, and `test_owner_approval_final_boundaries.py` import `_signer`.
- `tests/integration/test_owner_approval_http.py`, `tests/integration/storage/test_owner_approval_views.py`, and `test_production_owner_passkeys.py` import this module by alias and use its original context/action/memory/attach/sealed/open/commitment helpers. Passkey helpers participate in the existing import graph, so retain the established `lockout_support` module alias rather than adding eager imported canonical symbols.

The three storage fixture consumers also use the original helpers; snapshots additionally imports them directly. The separately defined `child_runtime` test/import remains outside this batch. No whole-module parameterization, fixture alias switch or cleanup simplification is appropriate. Local migration does not remove the shared full-builder expression while external consumers still depend on it.

## Finite next decision and checks

Recommend ROOT authorize the documented same-clock adaptation and determine whether to preserve the 32-byte legacy label or use the real sealed-label seed. Explicitly accept the unexercised identity-handler difference only for these producer obligations. Then request one complete local helper plus eight ordinary replacements, with the two cancellation cases separately integrated after settlement review. No new fixture phase or production change is needed by the inspected source.

For implementation verification, first inspect the exact pre-first-original composition/seed and run only accepted selections: the real composition singleton plus memory create/replace/delete are a useful small first witness. Subsequently cover every original 27 ordinary and two cancellation cases in finite ROOT-owned selections; verify parameter cardinalities, source SQL/commit boundaries, preserved neighboring twenty accepted cases, unchanged external helper/fixture bodies and terminal custody. Do not run the legacy native fixture for a manufactured RED or treat a missing helper/fixture keyword error as a product failure. No proposed timing cap increase or assumed aggregate runtime is justified by source inspection.

## Evidence

This report used read-only source/hash inspection and JavaScript arithmetic only. No Python/import/static/native/test/lease/network/Git operation, production or fixture change, or cleanup was performed.

- Producer module: `e033346f60bd761632d523a793e001430c6972bc2bafc8d617dab0d66c8668c0`.
- Real full action-memory builder: `a39aa75c91df1ac856701c1e26d6d056e877cd9647088464e5db9bba7fbaeb8d`.
- Existing accepted support: `06f6850fa97450e1c852e9872b4bb430363299ef4923c2ad462d8eeb093ae5c8`.
- Legacy action helper/seed/clock source: `23995b0a93da9416f1fbf1940d3c3d6282cf1a203eda529f1e93562bb1a8a73e`.
- Real FakeClock: `5eda0ff4cee5e8884dd3128a241abf13472f243ecdf6ca83f2c57bb3b4562b15`.
- Identity/accounting/key helpers: `be6b4a213ec350f1eda145967cbdc8630b51a4718dcba155dd5bbbd655bc1067`.

The conclusion is source feasibility with explicit semantic boundaries, not an implemented migration or passing 29-case claim.

## Superseding exact-composition alternative

ROOT's mandatory preservation decision is **full original `action_authorities_installed=True` composition**, original literal `b"encrypted-owner-label-fixture-v1"` and original `BudgetEvidenceService(bytes(range(32)), "budget-evidence-v1", clock)` inputs. The existing `guest_identity_base` route is rejected, even though the handler difference is not traversed by these producer cases. Do not patch the already-built handler, rebuild identity on its factory, or dilute the composition obligation to the eight current explicit identity assertions.

### Minimal new view, same owner and sole factory

Propose one new opt-in selector, `guest_identity_services_only_inputs`, alongside existing `identity_services_only_inputs` in `tests/owner_lockout_support.py`. This is a **test composition selection**, not a new cleanup owner, native lifetime, process/installation lease or product authority. It requires ROOT adjudication and independent exact review before code is applied.

The bounded fixture changes would be:

1. Admit the new selector in the existing phase-normalization set.
2. Skip `_seed_lockout_owner` for exactly the existing `guest_identity_base` and this new selector. Every other phase, including the old `identity_services_only_inputs`, retains its current seeded behavior.
3. Let the existing pre-accounting base branch serve those two services-only selectors, with `phase` preserving the exact requested selector. Use the existing real `build_task1_sqlcipher_uow_factory(engine, clock, keys)` once and construct the existing exact `ClosedEnrollmentAuthority(issued_install.layout, factory, execution_provenance="offline_fixture")` on it. Yield only the same six view fields: `phase`, `factory`, `clock`, `keys`, `scope_authority`, `custody`; return through the **unchanged common finally**.

The factory is not facade-empty: the real base builder already registers identity and owner-auth facades (`container.py:4355–4369`). It has no accounting `provider_calls`, richer `owner_lockout`, action-proposals/receipts/claims/results facade additions, commit signals or originals. Preserve/assert that actual boundary; do not remove or reinstall its existing facades. No owner/household/device/session rows are seeded for the new selector. Do not add a baseline SQL read before composition; zero-subject state can be proved in the later first owned setup original before INSERTs.

The owner is still rooted before genuine prepare/dispatch, observes the same single engine/factory, and uses existing constructor/native/original/error observations. The new view exposes neither an engine/engine proxy nor a local closer. Creating the bound closed authority performs same-factory/type checks but does not acquire an installation lease or validate an enrolled scope. No authority fabrication or new installation claim follows.

### Exact local producer helper order

Use a new local `async _accepted_action_memory_production(case)` in the producer module. Call it inside the test's one canonical parent worker; its composition is synchronous and completes before its first await/owned seed original:

1. Require the exact new phase, accepted custody/factory identity, zero originals, open registration, absent accounting/owner-lockout/action additions and empty commit-signal map; require the real authority's same-factory binding.
2. Call existing `build_test_budget_guard(case.factory, case.clock, case.keys)`. Register **only** `task1_revocation_accounting_repository_facades(case.clock.now, guard)` from the actual identity repository module. This is precisely the allocation-free tail of `build_test_task1_accounting_factory` (`tests/identity_support.py:204–215`), including its existing catalog, evidence keys and real BudgetGuard. Do not call the whole factory helper, `install_task1_sqlcipher_repository_facades`, or a copied/fake guard.
3. Call actual `build_task1_identity_container` once with this factory/clock/keys, `owner_lockout_authority=case.scope_authority`, `budget_guard=guard`, and **`action_authorities_installed=True`**. Real `_require_task1_identity_facades` checks that the `provider_calls` facade retains this exact guard (`container.py:4267–4281`). The real builder constructs the real `ActionAuthorityRevocationHandler`, shared services/mutation scope and actual `subject_revocation` / `search_route_revocation` signals; no lifecycle worker is started.
4. Call actual `build_sqlcipher_action_memory_runtime` once with those actual identity services and exact original budget-evidence inputs. Preserve the existing InstallationOwnedMutationScope/factory check before its registrations and its actual four additions. Assert zero originals and still-open registration after full composition. No narrower evidence-only substitution or facade rebinding.
5. Generate household/subject/device/session UUIDs in the original order and commit the same five original seed statements through `_canonical_sql(..., commit=True)`. Preserve every literal except the reviewed timestamp mapping to captured initial case time T. In particular preserve the 32-byte owner label and household label unchanged. Optionally assert original empty subject state inside this first callback before the inserts; do not allocate an earlier original. The ordinary real profile facade validates the owner row without decrypting the label; no new cryptographic-label claim is made.
6. Return `runtime`, `factory`, `identity`, `keys`, `clock`, `household`, `actor`, `session` and captured `initial_time` for retry's original-time assertion. Retain the guard through the real identity container/facade; no separate finalizer or engine field is needed. Preserve exact runtime signer/repository/factory identity assertions and add only bounded composition-boundary proofs if required by the reviewed patch.

The same real clock is passed to base/accounting/action/memory composition. The identity builder retains its normal `_Task1RuntimeClock` wrapper delegating to that clock, as the original full identity builder did; do not assert the wrapper object is the raw clock or replace it. All clocks observe the same T/+1/expiry advancement. Original literal source-mismatch corruption remains unchanged.

### Partial construction, registration and authority constraints

There is no rollback/retry of registration. If guard/identity/action construction fails, propagate that primary error from the tracked parent; do not clear facade/signal dictionaries, retry on the partly composed factory, allocate a replacement, or return a partial harness. Existing owner custody still retains the factory, registered collaborators and any allocated originals/native records, and executes its genuine finally proof. The inspected constructors allocate ordinary Python collaborators/signals but no additional engine, process lease, native authority word or running worker. If an exact future patch introduces any such acquisition, this feasibility decision no longer covers it.

The actual closed authority and required family guard remain composed. No selected operation calls family authorization, installation-scope verification, genuine passkey authentication, child approval or action execution. Direct seed rows do not create an enrolled fence or qualified family grant; never substitute a permissive guard or emit an installed-positive claim. The full original action-handler configuration is now preserved, but unexecuted revocation is still composition coverage, not a new positive revocation test.

### Finite review/verification boundary

Independent source review must verify the three selector-only fixture changes leave every existing phase/body/common finally unchanged; exact base fields/absence assertions; real accounting-tail sequence; mandatory True handler; no originals before all registration; literal SQL/UUID ordering; original budget/key mapping; and all 27 ordinary oracles. Existing `identity_services_only_inputs` is a required regression selector because its seeded default must remain unchanged. Also retain one existing empty `guest_identity_base` selector to prove the earlier view is untouched.

After ROOT adjudicates this as a bounded internal composition selection, a complete helper + eight ordinary-definition proposal may be authored. A real composition singleton and memory create/replace/delete form a finite first accepted witness; the two cancellation cases remain a distinct exact settlement review against this same helper/view. No manufactured missing-helper RED or legacy native run is required. This section proposes no code, no execution, no enlarged cleanup permission and no new product authority.
