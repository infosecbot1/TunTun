# Independent views custody design v2 review

Verdict: **ACCEPT the small existing-primitives composition route; one narrow factual correction is required in the consent/fence proof before treating the document as an exact implementation basis.** No new database lifetime, authority, cleanup primitive or major approval is justified. This is a capability/design verdict, not applied-source or runtime acceptance.

Reviewed full v2 (`0ef1cf6f754d82c3a2a10ab20cbaa40b862ea37a70ae297f7186b84d315d8185`) against current fixture/custody, accepted composition/receipt helper, legacy owner-memory graph, selected views bodies, consent service, installation mutation scope and authority/positive-lease implementation. Worker/custody/provider/scope hashes remain those pinned in v2.

## Required correction: dispatch does not establish enrolled fencing

**[P2] Correct the opening and concluding claims in “Consent mutation and installation fence.”** `_prepare` plus successful `_dispatch` creates the issued installation intent/ready and migrated database; its existing positive dispatch test explicitly reads `installation_ownership.state == "eligible"`. It does not establish an enrolled fence before owner/passkey data is seeded. The regular `identity_base` branch separately calls `InstallationOwnershipReconciler` after its credential insert to establish/verify that fence; the selected services-only branch does not do so.

This false premise is not a missing capability for the proposed consent call. `ConsentService.grant` validates binding/passkey-assurance, enters `InstallationOwnedMutationScope.open`, and performs the real consent append/audit/commit. That scope acquires the actual bound lease, registers/binds/enters the exact original, activates its tokens and closes/releases it. `_PositiveLease.__enter__` acquires and retains the ownership-store lock; it does not call `read_closed_enrollment_records_locked`. Enrolled-fence/current-owner checks live in `require_current_scope_in_uow` / `require_scope_in_uow`, which this consent path does not call. Preserve this authentic existing contract and the unchanged synthetic `_runtime_auth` meaning. Do not add a fabricated fence, additional authority row, unneeded reconciliation, family qualification or bypass to make the inaccurate prose true.

After that documentary correction, no remaining source-level capability blocker was found. An exact proposal must still demonstrate every mapping below; this review does not pre-approve unseen code.

## V1 gaps resolved

- Existing `guest_identity_services_only_inputs` installs `new_owner_custody` before prepare/dispatch and all their migration/native allocations, observes the main engine, then creates the one base factory and real factory-bound `case.scope_authority`. V2 preserves this route and `_close_fixture`'s tracked-worker gate instead of adding a post-migration observer or parallel finalizer.
- The local full owner-memory composition consumes that factory/clock/keys/authority before original allocation or registration closure. The passkey/session/child seeds use existing observed sync seams. Authentic accounting registration precedes identity/action composition, and the mandatory authority argument is explicit. It preserves the richer owner/child/lifecycle/read graph instead of using the producer helper's different seeded household.
- The initial-memory receipt route now names the actual generic `_accepted_child_store_receipt`. Its current implementation installs `finally` before attempting FK-OFF, commits around PRAGMA transitions, verifies OFF before `BEGIN IMMEDIATE`, performs the same sixteen-column receipt INSERT/commit, restores/verifies ON, closes through sync custody, retains cleanup diagnostics/errors and proves release before returning. Reusing it preserves commit-before-public-stage and avoids moving FK-OFF inside an already-started UoW transaction. The complete old route, turn, commitments, verified receipt, output context and public stager remain required.
- Setup, consent, initial staging and the selected body share one tracked canonical worker. The local harness does not close the factory or release engine/path resources; existing original/service/sync helpers and the fixture retain their actual ownership and failure responsibilities. No production/shared runtime rewrite is required.

## Consumer preservation and exact-proposal gate

The existing `_stage_action_in_uow` can remain byte-for-byte while its local wrapper changes to `owner_original`: source issue, provenance attachment, `stage_in_uow` and commit remain on one original with the original rollback/re-raise path. Conversely, identity-create retains its committed attach followed by separate public stage. Lazy producer device/session IDs, SQL, timestamp values and one-time caching must remain unchanged.

The selected two bodies retain the initial child-memory item plus four actual action stages, real reader/session authority, authenticated handles and request data, exact ordering/count/step-up/filter/cursor assertions, and the exact create/cancel draft fields and summaries. The current committed receipt remains an intentional signed historical fixture with omitted provider-call parents; no provider execution or fresh passkey-grant authority should be inferred. All native results must remain detached and all producer/harness views must point to the exact owned factory/runtime.

The exact proposal should explicitly show the harness custody field/view, complete reproduced composition and initial preference helper, accepted producer/stage wrappers, and both full test definitions. Shared legacy callers, HTTP, passkey revocation and other views tests remain excluded. Source application, static/native validation and actual timing remain ROOT's later gates.

Only shell source reads/searches/hashes and this Markdown write were performed. No Python/import/static/test/native/Git execution, installed/network access or source edit occurred.
