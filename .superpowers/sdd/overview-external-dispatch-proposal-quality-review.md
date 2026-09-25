# Overview external-dispatch proposal: quality and ownership review

Verdict: **SOURCE ACCEPT** for the complete, coherent two-file proposal below. No blocking quality or custody defect found. This is not application, import, static, runtime, native-release, or test acceptance; the four original cases still require ROOT's verification.

## Reviewed identities

Full proposal and full controlling design were read, then compared with the current original test/helper and actual dependency implementations. SHA-256:

| Source | Pin |
|---|---|
| `overview-external-dispatch-custody-proposal.md` | `64183d030ceb556d793890f171f6f9a72f6cea705cfb080d5395af4da3890696` |
| `overview-external-dispatch-custody-design.md` | `d1707301f809a7239f67aaf4a70f600b8d58e583a350e208c2ae2e2200cb1d87` |
| `test_owner_overview_snapshots.py` original | `8f3c5e0a592c629e6ac68f29755e69e624c7cd1d5f4a3e81fc96dea1e9000481` |
| `test_external_execution.py` original | `ce7bfe7bae231add44e763d20ccba5acc8bf8d96e09a019f8720cf6bc91aaf83` |
| `tests/owner_lockout_support.py` | `06f6850fa97450e1c852e9872b4bb430363299ef4923c2ad462d8eeb093ae5c8` |
| `tests/fixtures/owner_lockout_custody.py` | `329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97` |
| Real action `executor.py` | `08f226823c9840dd2bfcb100d557b63c0c9f604343f89d8aa59705e7e8a3a12c` |
| Real owner `api/mutations.py` | `74f24e1bc519c2d1cb3e09eca6cf8c4d0a6b68d8341f5f996380bd7834de420d` |

## Specification preservation

The four parameters and their order remain healthy, finalize_damaged, resume_damaged, replay_provider_mismatch. The actual source receipt, signed provenance, owner preparation, real CONFIRMED start/verify/consumption, accepted-action history, claim transitions, observing provider and bound receipt are retained. This is synthetic persisted reader-session provenance plus actual local CONFIRMED authentication, not WebAuthn issuance or recovery qualification.

The unchanged pause helper still sets completed only after real action completion/finalization has committed and exited. All original pending-count/deadline/provider-count, durable three-state and matching-receipt, returned proposal, rowcount, exact mismatch denial, damaged-state and cancellation predicates remain. The mismatch is re-sealed using the external helper's actual offset-83 claim authenticator, not the distinct repository-support authenticator. Accepted evidence is deleted only after successful dispatch and committed before live finalization or cancelled-task replay. The original five-second waits remain; there is no deadline increase or easier denial substitution.

## Ownership and real transaction boundaries

1. **One accepted owner.** `persona_metadata_runtime` aliases `test_owner_consent_views.metadata_runtime`; that fixture validates the existing identity-base factory, current credential/version and real owner authority, seeds only its documented synthetic session, and owns only its SQL listener removal. The candidate uses its exact factory, keys, clock, household and owner. `_compose_environment` does not allocate a factory, engine, original, or native owner. The retained result store receives the exact real factory its constructor requires.
2. **Two genuine scopes, not one long transaction.** The owner adapter delegates actual `AtomicMutationScope(factory)`, preserving task/factory authority activation, rejection and token clearing (`services/transactions/mutation_scope.py:90–108`). The action adapter delegates the original `_MutationScope(factory)` (`test_external_execution.py:193–198`). Both bind the same four actual descriptor objects on each yielded original and yield that original unchanged. Binding failure still unwinds the delegate's real context. Source/query originals use `owner_original`; authentication retains its existing same-factory internal originals. No registry reopening, alternate factory-shaped object, cached UOW or invented active authority is introduced.
3. **Provider observation is at a released-original boundary.** Owner `_execute_locked` leaves its original before calling post-commit completion (`api/mutations.py:378–528`). Action `complete_post_commit` leaves its mark-sent original before invoking the provider (`executor.py:686–823`); its finalization uses a later distinct original (`1120–1142`). The parent is then only waiting for completed. Consequently the proposed synchronous observer is placed where `owner_sync_connection` can demand actual release of *all* recorded originals, not merely a committed flag.
4. **The native read remains observed.** The accepted helper explicitly checks exact custody engine and a positive exact-int generation, then uses existing `owner_sync_connection` (`owner_lockout_custody.py:376–412`). That helper checks actual originals/native reservations/registry/connections before opening and after real rollback/close, retaining failures. Its one lexical connection executes the same four queries without an await. Rows are used synchronously within this helper's control flow; only the existing scalar-data observation object returns to the provider. No connection/cursor/Row crosses `run_sync`. The controller's callbacks instead materialize tuple/scalar/rowcount results before crossing the actual asynchronous boundary.
5. **No new native cleanup.** The candidate removes the second factory and its local `aclose`; it does not close the accepted factory, dispose an engine, alter custody gates, or change a fixture phase. Native-release failure in a delegated original remains visible to the existing settlement/finalizer proof; the proposal does not manufacture success or introduce a repair owner.

## Child settlement and failure paths

The execution task is made by existing `_tracked_worker` and has a separate retained `execution_worker` reference. Thus the original `task = None` assignments after successful, expected-failure or cancelled terminal awaits cannot lose the task before real settlement. Child task creation occurs outside any active owner atomic scope, avoiding copied scope authority.

- Before child creation, source/preparation/auth failure propagates through the canonical parent; no child join is invented.
- While waiting for completed, a child failure or timeout still fails the test. Finally releases the pause and joins the actual child with the original five-second wait; a secondary child error is noted on the primary rather than replacing it.
- After common observation, parent SQL/assertion failure uses the same release/join/settle path; no parent original spans the release or child wait.
- Healthy and provider-mismatch branches settle the retained completed child; replay itself runs in the canonical parent through real owner/action descriptors.
- Live finalization failure retains the actual expected task exception; resume_damaged actually cancels and awaits CancelledError before the real denied replay. Both then settle the same child.
- Parent cancellation and unexpected cleanup errors pass through the nested finally to `_settle_worker`. That existing helper cancels a still-live task, awaits its terminal state, retrieves its exception, checks that task's original release, then removes the registry entry. If proof fails, it retains the error in custody rather than allowing physical cleanup (`owner_lockout_support.py:216–248`). The outer `_canonical_await` separately settles the canonical parent (`920–931`). Repeated cancellation or unresolved cleanup is not claimed to be recoverable: it remains a failing retained-custody condition, not false cleanup success.

## Extraction and default compatibility

Independent JavaScript text comparisons, without importing/parsing/executing Python, confirmed:

- The legacy wrapper's entire original signature/allocation prefix is exact.
- Normalizing only the installer name, identity-services reference and delayed provider selection restores the entire original common composition body exactly (3,955 characters).
- The original four-query block is exact (1,100 characters).
- Removing only the proposed optional kwargs/accepted-route check and reversing the explicit generation expression restores the entire original observer definition exactly.

The delayed provider constructor remains after action-result descriptor installation and before registry/executor/scope creation; original receipt UUID and mutation-scope construction order are preserved. Legacy omitted arguments still take raw `engine.connect()` and evaluate dynamic `_OWNER_GENERATION` at the original assertion. The accepted caller supplies the real current generation explicitly, eliminating the old shared global monkeypatch. The deleting-provider body, result behavior, token factory, key roots, replay default and unrelated test bodies are outside the edit. The added custody module has no source import back to the external helper or metadata/support test modules; the support alias refers to the already-used module.

## Bounded acceptance and remaining verification

Accept only this complete extraction/provider-route/two-scope/one-test change. The legacy wrapper's pre-existing missing required `owner_lockout_authority` remains explicitly out of scope; source compatibility is not a claim that its other legacy callers run. Do not execute those legacy native fixtures as acceptance for this migration. ROOT must still prove exact application boundaries and run the four accepted parameter cases; source reasoning does not prove native timing, release, or the unchanged canonical ten-second budget. No additional approval, authority seam or production change is indicated by this review.
