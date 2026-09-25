# External-dispatch custody proposal: independent SPEC review

Verdict: **SOURCE ACCEPT for the proposed four-case migration.** No blocking specification mismatch found. This is review of the complete candidate, not applied-source or native/runtime acceptance; all four cases still require ROOT's actual verification.

## Reviewed pins

Fresh read-only SHA-256 check `dd9b7c` matched:

- Proposal: `64183d030ceb556d793890f171f6f9a72f6cea705cfb080d5395af4da3890696`.
- Controlling design: `d1707301f809a7239f67aaf4a70f600b8d58e583a350e208c2ae2e2200cb1d87`.
- Original snapshot module: `8f3c5e0a592c629e6ac68f29755e69e624c7cd1d5f4a3e81fc96dea1e9000481`.
- Original external helper: `ce7bfe7bae231add44e763d20ccba5acc8bf8d96e09a019f8720cf6bc91aaf83`.
- Owner support: `06f6850fa97450e1c852e9872b4bb430363299ef4923c2ad462d8eeb093ae5c8`.
- Custody: `329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97`.
- Real action coordinator: `08f226823c9840dd2bfcb100d557b63c0c9f604343f89d8aa59705e7e8a3a12c`.
- Real owner coordinator: `74f24e1bc519c2d1cb3e09eca6cf8c4d0a6b68d8341f5f996380bd7834de420d`.

Read the entire design and 683-line proposal, complete original target definition, complete changed helper definitions, actual coordinator boundaries, accepted metadata fixture, scopes and task/SQL custody helpers. Checks used shell reads and pure JavaScript text comparison only; no Python/import/statics/runtime/native operation was performed.

## Original obligations preserved

The parameter tuple remains exactly `healthy`, `finalize_damaged`, `resume_damaged`, `replay_provider_mismatch`. The original twelve assertions and four `pytest.raises` contexts remain semantically intact; the thirteenth assertion only checks the four collected real repository descriptors. Original SQL string fragments, query parameters, rowcount checks, draft/commitment/display constants and five-second waits are retained.

| Scenario | Preserved decisive behavior |
| --- | --- |
| All four | Real dispatch completes before the pause; actual overview reads pending count 1/no next change; provider called once; durable state is `(external_pending, executed, succeeded)` with equal proposal/claim receipt IDs. |
| `healthy` | Release and await actual execution; returned receipt identifies the prepared proposal. |
| `finalize_damaged` | Delete the actual accepted event evidence and commit, rowcount 1, before releasing the live execution; actual owner finalization raises the original exception tuple; prepared state remains external pending and provider count remains 1. |
| `resume_damaged` | Same committed damage, then cancel and await the actual paused child with `CancelledError`; real resumed execution denies with the original exception tuple; state/count assertions remain. |
| `replay_provider_mismatch` | Complete normally, load the actual claim, change only provider name, reseal with the same external claim authenticator, commit the exact provider/key/MAC update with rowcount 1; replay denies the original `action_execution_claim_state_invalid` reason without dispatching twice. |

This is not replacement of the dispatch oracle with prepared rows or a successful stub. The existing synthetic Reachy provider remains the boundary input, produces its original receipt, and does not represent actual robot/network execution.

## Composition and legacy preservation

Independent text normalization restored the entire original common composition body exactly (3,690 characters): only injected identity-services naming, descriptor installer naming and delayed provider construction differ. The original wrapper signature/defaults and allocation prefix are exact apart from the separating blank line. Its provider-kind selection, four registration batches/order, replay policy, original mutation-scope callback invocation point and returned environment fields are preserved.

The delayed provider factory is invoked after the original result-store registration and before registry/executor/scope construction. Consequently its receipt UUID is still allocated at the original construction point, before target resource/idempotency/turn/draft UUIDs. `include_result=False`, deleting-provider selection and `include_result=True` receipt/result construction remain unchanged for legacy defaults; these additional routes are not newly claimed tested.

Removing only the added optional parameters, stored values and forwarded arguments restores the complete original provider class exactly (2,315 characters). Removing the optional custody routing and explicit-generation branch restores the complete original durable observer exactly (2,253 characters). Legacy omitted arguments still use raw `engine.connect()` and evaluate the dynamic `_OWNER_GENERATION` at the original assertion point.

Receipt offset **29** / `action-receipt-integration-v1` and claim offset **83** / `action-claim-integration-v1` remain unchanged; the validly re-MACed mismatch uses that same claim helper, not the separate lifecycle authenticator. Source receipt keys, approval commitments/history, original provenance/crypto, real claim authority, policy/executor, audit mappers and real one-time result store/token factory are retained. The accepted branch passes the exact fixture factory, keys, clock and identity services; it neither allocates another container/factory nor reopens facade registration.

The old allocation wrapper's missing required owner-lockout authority is explicitly pre-existing and intentionally retained, not repaired or represented as working. No legacy-native execution is authorized by this review.

## Real ordering, observations and settlement

Actual `MutationCoordinator._execute_locked` commits `external_pending` and exits its owner original before calling post-commit execution. Actual `ActionMutationCoordinator.complete_post_commit` marks the claim sent, commits and exits its original before calling the provider. Its subsequent real finalization writes receipt/claim/proposal and commits before returning. Unchanged `_PauseAfterExternalDispatch` signals only after that return and waits before owner finalization. Thus the candidate retains the exact decisive observation window.

The accepted provider requires exact engine identity and an explicit valid generation. Its existing `owner_sync_connection` gate must prove all observed originals released before and after the original four-query synchronous window. No await occurs in that window, and no raw connection escapes it. This is a source-supported route whose native success remains to be demonstrated, not a bypass of that gate.

Both descriptor adapters bind actual descriptors to originals opened by their actual delegate. Owner scope remains `AtomicMutationScope` with real activation/reset and active-UOW checks; action post-commit scope preserves the original `_MutationScope` behavior. Explicit controller originals and canonical SQL use the same observed factory. Durable readbacks materialize tuple/scalar values within the worker callback, while mutations return rowcount and preserve their independent commits. No nested canonical worker is introduced.

The canonical controller and real execution child are tracked separately. The retained `execution_worker` reference survives each original `task = None` assignment. The finalizer releases the pause, retains original five-second join behavior, distinguishes primary/secondary `BaseException`, and always invokes actual `_settle_worker` for the created child. The fixture remains responsible for final factory/native cleanup; unresolved tasks or original release remain retained failures. There is no local factory close, disposal, reopened owner, cleared quarantine or manufactured terminal state.

## Scope of acceptance

Apply coherently and compare both complete resulting files with their beforeimages; preserve all unrelated definitions and existing shared helpers. ROOT must then check the four original cases and real accepted teardown, retaining any failure evidence. This verdict makes no native-release, legacy-suite, full-goal, installed-home or physical-device readiness claim.
