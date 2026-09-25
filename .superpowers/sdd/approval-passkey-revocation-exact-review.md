# Independent passkey-revocation exact proposal review

Verdict: **SPEC otherwise preserved; exact acceptance requires two narrow corrections.** No new authority or lifecycle capability is needed. The changes below are local composition/import proof work, not changes to the original behavioral oracles.

Read the complete exact proposal and accepted design, complete original target, seed/snapshot helpers, current sole-factory fixture, real revocation handler, composition and import dependencies. Source-only review; no imports, Python, static checks or native execution were performed.

## Required corrections

1. **[P2] Make the promised fixture/clock/registration preconditions explicit.** Before the first seed in `exercise`, assert `case.phase == "guest_identity_services_only_inputs"`, `case.custody["factory"] is case.factory`, `case.custody["factory_initialized"]`, `case.custody["originals"] == []`, `not case.factory._registration_closed`, `case.factory._commit_signals == {}`, and `case.clock.now() == _NOW`; require `case.scope_authority.require_uow_factory(case.factory)` there. Immediately before guard/facade composition, repeat the empty-original/open-registration checks, since all preceding setup is intended to be synchronous. After constructing the guard, assert `guard._uow_factory is case.factory`. The fixture currently supplies these initial properties and the real builder already checks guard binding, so this is not evidence of an existing native bug; it closes the exact proposal's missing local proof and catches accidental phase/time/early-original drift before dependent work. Retain the existing post-composition identity assertions.

2. **[P2] Localize the existing producer import as well as the new lockout import.** The proposal's local lockout import avoids a new direct cycle, but the target still imports `test_owner_approval_evidence_producers as approval_support` at module line 99. That producer imports `owner_lockout_support` at line 47; support imports `_assertion`, `_proof_public_key_b64`, `_registration_attestation` and `_user_handle` from the target at line 201. When the target is the first imported module, those helper definitions have not executed, so the indirect partial-module cycle remains. Module-level `pytest_plugins` is processed after module import and cannot repair it. All uses of this target module's `approval_support` binding are in the selected test. Remove that top-level import and put the same import inside this test beside the local lockout import. Keep the string plugin registration. This resolves the bounded dependency without editing shared producer/support modules or relying on preload order. ROOT should verify fresh-process collection/import ordering separately; no import execution is claimed here.

## Preserved behavior and ownership

The optional `custody=None` seed extension preserves its existing positional/keyword arguments and defaults, all three SQL statements, parameter order, fixed timestamps, HMAC/canonical bytes, consumed/expired branches and `None` return. Legacy callers still select `engine.begin()`; only this selected test requests existing owned sync routing. Existing unrelated helper callers and `build_test_task1_accounting_factory` import remain supported.

The test's large sync seed block retains every original UPDATE/INSERT and fixed ID, challenge/grant/proof byte value, generation and timestamp, committed before runtime composition. Sync custody allocates no async original and does not close factory registration. Authentic accounting, identity with the exact required bound authority, and action-memory composition then precede the first original. It uses the original owner/passkey/data graph and actual action-memory services, not the accepted producer's different household seed. Fixture clock `_NOW` is equal in current source; make that bridge explicit as above.

The proposal retains pure draft/context/open helpers, accepted source issuance/commit and sealed read/rollback, the real public staging call, generation-one assertion and exact `ActionAuthoritySubjectRevocationHandler(closures=_action_closure_writer())`. Production's handler still runs local authority revocation followed by action closure within one `run_sync` callback. No fake handler, post-commit substitute or authentication authority is introduced.

The failure original preserves request deletion, damaged snapshot, exact `ValueError` type/message scope around only the handler call, all seven changed-table assertions, unchanged session-authority/action/request/event states and unconditional rollback. Complete post-rollback snapshot equality remains. The second original invokes the same handler with unchanged arguments/time and commits without an invented rollback.

The final read preserves all ten SELECTs in order. Its callback materializes every `.one()` into a tuple and returns only those tuples plus scalar closure count; unchanged `_revocation_state` materializes a dictionary of row tuples. The deletion callback returns `None`. No Row, cursor, SQL result, connection, original or engine crosses the worker boundary. Baseline and post-failure snapshots are awaited, rolled back and explicitly release-proved. All ten final credential/challenge/session/proof/local-auth/grant/action/closure assertions are unchanged.

One canonical worker owns the whole selected case; every direct original is allocated/used/closed on it through existing custody. The existing fixture owns terminal factory/engine/path cleanup. The proposal removes the legacy local `factory.aclose()` rather than adding a second closer, retry or task. Only this one case changes; the singleton indirect parameter does not multiply its matrix.

## Pins and next gate

| Artifact | SHA-256 |
| --- | --- |
| Reviewed exact proposal | `7d5d30d9ba14fadc78715e098e8792c34adad70fe8326ec03bf3643b13cacd0a` |
| Accepted design | `213bab9e225186be70c8e2a4f2db67d29110d405593e7519f721bda5dae5c95d` |
| Unmodified passkey module | `0a6d6f3372dea539c67ca03a3fd283da043c621be6357de152f4edec7db388c3` |

Revise the exact proposal with the two local corrections before applying. ROOT retains applied-source comparison and fresh-process/static/native verification. This review used only shell source reads/searches/hashes and this Markdown write; no Python/import/static/test/native/Git execution or source edit.

## Revised proposal acceptance

**SPEC ACCEPT; QUALITY ACCEPT** for revised exact proposal SHA-256 `441ffbebc03b8359513853f751fabd617e465a4edb91fe1513aeb59f7bf9fb25`. Both findings above are closed; no remaining blocking source/design findings.

Re-read the changed import instructions and exact test preamble/composition. The proposal now removes the module-level producer import, keeps only the string plugin registration at module level, and imports lockout support first and approval support second inside the initialized target test. This allows the target module's helper definitions to complete before either dependency asks for them. It also includes all requested before-seed phase/factory/initialized/original/registration/signals/clock/bound-authority checks, repeats the no-original/open-registration checks before composition, and proves the constructed guard's exact factory. These are the precise narrow additions reviewed above; the accepted behavioral preservation analysis remains applicable.

The source itself remains unapplied at `0a6d6f3372dea539c67ca03a3fd283da043c621be6357de152f4edec7db388c3`. ROOT may proceed to its authorized application and fresh-process/static/native gates against this revised proposal. This acceptance is not an import, collection or runtime result.
