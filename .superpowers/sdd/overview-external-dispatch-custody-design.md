# Overview external-dispatch custody design

Source-only design for one original definition / four cases. No Python edits, imports, statics, native execution, or acceptance claim. The lifecycle-composition candidates are a separate scope; their conceptual approval does not approve these additional provider/helper adaptations.

## Frozen obligation and sources

Target: `tests/integration/storage/test_owner_overview_snapshots.py::test_actual_external_dispatch_counts_before_owner_finalization`, starting at line 460 in pin `9959977bb5d341b9a65127fee5d4568e01ebb77fb5ed4831bc7e6f423feb5354`. Parameters remain, in order: `healthy`, `finalize_damaged`, `resume_damaged`, `replay_provider_mismatch`.

Relevant complete source read:

- `tests/integration/actions/test_external_execution.py`, pin `ce7bfe7bae231add44e763d20ccba5acc8bf8d96e09a019f8720cf6bc91aaf83`: actual environment (523–642), scope (193–198), observing provider (260–323), provider SQL assertion (797–855), receipt/claim authenticators (645–657).
- `apps/core/src/tuntun_core/services/actions/executor.py`, pin `08f226823c9840dd2bfcb100d557b63c0c9f604343f89d8aa59705e7e8a3a12c`: actual action coordinator and completion/acceptance/finalization.
- `apps/core/src/tuntun_core/api/mutations.py`, pin `74f24e1bc519c2d1cb3e09eca6cf8c4d0a6b68d8341f5f996380bd7834de420d`: owner prepare/execute/finalize.
- `apps/core/src/tuntun_core/bootstrap/action_memory.py`, pin `a39aa75c91df1ac856701c1e26d6d056e877cd9647088464e5db9bba7fbaeb8d`: existing action-evidence composition.
- `tests/owner_lockout_support.py`, pin `06f6850fa97450e1c852e9872b4bb430363299ef4923c2ad462d8eeb093ae5c8`: identity_base/action_evidence branches, action surfaces, canonical workers/settlement.
- `tests/fixtures/owner_lockout_custody.py`, pin `329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97`: actual original observation, owner_sync_connection and release checks.

The source-only reading also found the legacy environment's full identity-builder call no longer supplies required owner_lockout_authority (container.py:4688 signature). That is another reason not to execute/copy its allocation wrapper blindly. Fixing all legacy helper callers is not part of this proposed four-case migration.

## Exact event boundary—not a simulated successful dispatch

Keep `_PauseAfterExternalDispatch` unchanged. Its complete_post_commit first awaits the **real** ActionMutationCoordinator.complete_post_commit. Only after actual provider execution and durable action finalization return does it set completed and wait for release. The owner MutationCoordinator has already committed the preparation's external_pending transition, but has not run its own finalization.

The actual chain is:

1. Real keyed source receipt issue/commit and local provenance attachment.
2. Real owner coordinator prepare: current-owner authorization, real proposal stage/request evidence, encrypted prepared display, prepared record commit.
3. Actual CONFIRMED start/verify; the existing action coordinator consumes that grant in the owner execution original.
4. Actual policy decision, external registration selection, claim creation and accepted-action history; owner prepared state becomes external_pending and commits.
5. Action coordinator's post-commit scope reloads real authority/history, marks sent and commits. It exits this original before calling provider.execute.
6. Existing SQL-observing test provider proves durable sent claim / pending proposal / zero receipts / consumed-generation state, then creates the original bound ActionReceipt.
7. Real action coordinator writes receipt, marks claim succeeded, marks proposal executed, and commits.
8. Pause helper signals completed; parent observes pending count 1, no next-change, one provider call, durable (external_pending, executed, succeeded) and equal proposal/claim receipt IDs.
9. Only release allows owner finalization or its expected failure.

Moving completed before step 7, fabricating the three durable rows/receipt, or replacing the action coordinator with a stub would remove the original test's central oracle.

## Four complete branch obligations

| Branch | Required original behavior after the common observation |
|---|---|
| healthy | Release; await actual execution with original five-second bound; receipt proposal ID equals the prepared proposal. |
| replay_provider_mismatch | Finish normally; load actual claim; replace only provider_name with substituted; reseal with the **original external-execution** claim authenticator; commit exact provider/key/MAC UPDATE with rowcount 1; actual owner replay denies action_execution_claim_state_invalid; provider call count stays 1. |
| finalize_damaged | Commit deletion of actual accepted-action event evidence for this request, rowcount 1; release original task; actual owner finalization raises PermissionError or ValueError; prepared state remains external_pending; provider calls stays 1. |
| resume_damaged | Same committed evidence deletion; actually cancel and await the paused execution task, observing CancelledError; replay through real coordinator raises PermissionError or ValueError; prepared state remains external_pending; provider calls stays 1. |

The damage is after successful dispatch, not an initial missing-evidence failure. The authenticated mismatched provider claim is deliberately validly re-MACed; an invalid-MAC denial is not an equivalent replacement.

Preserve all draft/resource/idempotency/turn UUID creation order, original commitments, five-minute expiry, display key/text, exact SQL/parameters, and source/action/owner transaction order. Preserve the original five-second event/result waits. Nothing here authorizes a robot or network action: original provider_name is reachy_fake, and it produces a test receipt only after the real local durable SQL assertions.

## Existing accepted seams and why simple aliases do not suffice

Use existing persona_metadata_runtime over lockout_case[identity_base] for the exact current reader authority, owner/principal, clock, key bundle, sole accounting factory, and real base.services.authentication / base.services.policy. Existing owner_original, _canonical_sql, _canonical_await, _tracked_worker, and _settle_worker provide the ownership and task primitives. Keep synthetic persisted reader-session provenance explicit, not a WebAuthn issuance claim.

Do **not** switch nominally to action_evidence:

- That branch yields no metadata owner-passkey authority/session or full identity policy service.
- It installs only proposal/receipt/claim facades, not action_results or a provider/executor/coordinator.
- Its production provenance/encryption/authenticator keys differ from the original environment's test keys and replay re-MAC helper.
- Calling its composition helper after metadata setup would reopen a closed registration boundary.

Do **not** call existing _compose_action_surfaces after setup: it registers late, uses a different synthetic endpoint and keyed composition, and supplies identity/family mutation surfaces not needed by this original reachy dispatch oracle.

## Minimal candidate route: test-only, not yet adjudicated

A coherent candidate appears possible without a production API or fixture phase change, but needs a complete reviewed patch across the target and its external-execution test helper module.

### A. Separate existing environment allocation from reusable composition

Avoid duplicating the environment's approximately 120 lines of real collaborator wiring. Extract its construction body into a keyword-only test helper supplied with existing factory, clock, keys, identity services, provider, mutation scope, replay policy, and a descriptor-install callback. The legacy wrapper continues to allocate its original factory/clock/identity and uses factory.register_repository_facades as that callback, retaining original defaults/signature and registration order. The accepted caller supplies existing base objects and collects descriptor mappings for later per-original binding; it never calls registry mutation.

Keep every real collaborator: actual proposal service/validator/binding verifier, original b"p"*32 provenance with action-provenance-test-v1, original bytes(range(32)) crypto, real audit source receipts from accepted keys, original recording audit/mappers, ApprovalEvidenceRepository and commitments, AcceptedActionApprovalHistory, actual claim authority with accepted authentication, actual policy/executor/provider registry, and actual ActionMutationCoordinator.

Preserve **external-execution** receipt root offset 29 / action-receipt-integration-v1 and claim root offset 83 / action-claim-integration-v1. These intentionally differ from the simpler lifecycle candidate's repository-support offset-17 authenticators. Replay_provider_mismatch must continue using the very same claim authenticator used for storage.

Also retain actual SqlOneTimeActionResultStore with the exact original token_factory and its real descriptor on the same factory. include_result=False means it is not used by these four paths; keeping construction avoids silently changing original environment composition. Its constructor requires the exact real AsyncUnitOfWorkFactory, so a factory-shaped wrapper is not acceptable.

### B. Bind descriptors on both coordinators' internally opened originals

The owner coordinator's scope must delegate the actual AtomicMutationScope(rt.factory), binding the complete original action descriptor set on its yielded original. The prior chronology candidate binds only action_proposals; that is insufficient here because execute/finalize needs receipts/claims and the original environment also supplied results.

The action coordinator's post-commit scope must preserve the existing real _MutationScope(factory).open behavior through a narrow delegating descriptor-binding adapter. It opens multiple independent genuine originals for authority reload/mark-sent/finalization/ambiguity handling. It is not the same already-open owner transaction, and must not be replaced with one long transaction around dispatch. Bind all actual descriptors before yielding each original. No fake active-scope token, cached UOW, factory monkeypatch, or reopened registry.

Explicit source-receipt/query/mutation originals use owner_original plus the same descriptor binder where needed. Auth start/verify use the existing real service's internal originals; they do not require the action descriptors. Same rt.clock can replace the old environment clock only because this test explicitly aligns that clock to rt.clock.now before any operation and never advances either one. Unlike the simpler lifecycle test, there is no intentional sixteen-hour grant gap to reproduce here.

### C. Provider's synchronous SQL observation is a separate ownership gap

A scope adapter alone is insufficient. _SqlObservingReachyProvider.execute calls _assert_sent_claim_is_durable_before_provider_io, which directly opens engine.connect. Passing custody["engine"] without routing that connection through accepted ownership would leave an unreviewed native connection.

Small candidate preserving the literal same-physical-connection read window:

- Add optional accepted-custody and expected-owner-generation parameters to this existing test provider/read helper, with legacy defaults preserving engine.connect and dynamic _OWNER_GENERATION lookup for other callers.
- Accepted construction supplies the exact existing custody and principal generation; explicitly require the supplied engine is custody["engine"].
- In the helper's accepted branch, use existing owner_sync_connection(custody) instead of raw engine.connect. Keep the same four SQL queries, same one physical connection, all original assertions and actual receipt production. No await inside the sync context, no raw handle escapes, no fake query data.
- Existing require_owner_observation checks **all** originals are genuinely released before opening, and actual release after closing. At this precise provider boundary the real action coordinator has exited its mark-sent original; the controlling task is waiting for completed and holds no original. The accepted native check must prove this ordering rather than weaken the gate.
- Pass expected generation explicitly instead of a global monkeypatch. This retains the consumed-grant generation oracle while avoiding shared monkeypatch lifetime beyond owner finalization.

This optional observed sync route is a new test-helper design requiring ROOT review; previous owner_sync acceptance for corruption tests does not automatically authorize this provider adaptation. If rejected, the alternative is extracting the same SQL/assertions into a pure callback and an explicitly reviewed async provider-observation hook using canonical SQL. That alternative must return closed primitive data before constructing _ObservedProviderIo, not return its dataclass or Row across run_sync. Do not add an engine-shaped wrapper or silently omit the durable-before-provider proof.

### D. Explicit asynchronous task lifetime and Stop

Keep the pause helper and actual cancellation path. There is no separate robot Stop API in this original; the relevant Stop evidence is real task cancellation/await plus terminal original settlement. No fake done/cancelled flags.

Use the existing tracked-worker registration for the actual coordinator execution child, not an untracked create_task. Retain a separate reference to every created child until settlement even where original control flow sets task=None after a terminal await. Cover task creation, completed.wait, SQL observation, branch processing, and result waits in try/finally.

The finally must first release the pause event, preserve the original five-second join semantics, then call existing _settle_worker for the actual created execution task(s), retaining the primary exception. Stop/cancellation must cancel and await live tasks and verify their actual original terminal release before the accepted fixture finalizer. No local factory.aclose, engine.dispose, process cleanup, or fabricated settlement.

The parent may perform its controller work in one canonical worker while the tracked execution child runs. The child reaches completed only after its post-dispatch original has exited; parent read/tamper originals therefore do not overlap that active original. The provider's synchronous observed window happens earlier while the parent only waits. This must remain true under the real event ordering, not be asserted by a mock.

All direct SQL readbacks materialize tuple/scalar/dict values inside canonical callbacks. Both damage mutations retain their own original committed transaction; return only rowcount. Do not nest _canonical_await inside a provider callback running under the tracked execution worker; _canonical_sql alone is the SQL primitive.

## Decision boundary and finite next deliverable

No current accepted fixture directly composes all these original producers. The gaps are narrowly test-side: reusable existing-environment construction without allocation/late registration, full descriptor binding on two actual scopes, observed provider SQL access/explicit generation, and tracked child settlement. This source audit found no required new production authority or native lifecycle, but that is a feasibility assessment, not proof of a runnable candidate.

The next bounded deliverable, if ROOT chooses this route, is one complete four-case replacement plus exact test-helper extraction/provider optional-route diffs and unchanged-default source proof. Review must explicitly inspect allocation order, all four authenticator/source/history links, real receipt production, the two coordinator scopes, completed timing, and failure cleanup. Coherent application only; no artificial missing-helper RED and no legacy native execution. All four original branches remain outstanding until ROOT's actual terminal verification.

