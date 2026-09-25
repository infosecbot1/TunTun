# Independent observer/FK exact-proposal review

SPEC: CHANGES REQUIRED for one explicit error-path requirement. QUALITY: otherwise acceptable; no success-path oracle or native-ownership defect found. No source was applied and no runtime was executed by this reviewer.

Reviewed complete proposal `a09f5a41df9edf1f397293637f3e987505f076e2666e939dbf8d73c3e4cc7d31`, complete final-eight design `54be82e2cd845409b15d8bfd17e175af6aecf952b166608224b514421c3e4dc6`, all three actual original definitions, source-byte helper, actual owner_original/observation, worker settlement and custody diagnostics/finalizer behavior. Historical application may advance the snapshot file independently; this review concerns only the three explicit replacements and their original bodies.

## Important finding: listener error identities do not meet the approved design

Location: both proposed observer tests' plain `finally: event.remove(...)` blocks and the proposal's Listener cleanup semantics and design caveat section.

The design explicitly requires: “retain a preexisting body failure and removal failure as primary/secondary diagnostic identities under existing custody diagnostics if both occur.” The exact proposal instead deliberately makes the removal exception primary through ordinary Python finally semantics, with the body error only as its chained context. Neither exact object is entered into custody diagnostics by the proposed test.

Actual existing custody does not fill this gap. `owner_original` receives the exception that has already escaped the test's finally and preserves that as its primary; it records its own original-exit/close failures, not arbitrary observer-removal errors. `_settle_worker` retrieves the completed worker exception, proves original release and removes the worker record; it does not root body/removal identities in custody diagnostics or restore body-primary precedence. In the body-free observer test, removal is also outside the controls original, making dependence on that original's exception handling particularly inapplicable.

The effect is specifically failure precedence and diagnostic retention, not an unnoticed passing test: an actual removal error propagates, and successful return still requires removal completion. The body remains available through ordinary exception context, so the proposal does not discard it entirely. No evidence establishes an escaped native connection or a need for a new engine-lifetime capability. Nevertheless, this is an explicit design departure and cannot be described as satisfying its primary/secondary custody requirement.

Resolve before application in one of two bounded ways: preserve the original listener interval and removal attempt while locally retaining body-primary and the exact removal exception as a secondary in the existing diagnostics list; or have ROOT explicitly amend the design to accept original removal-primary/context chaining. The former needs only test-local exception bookkeeping and existing custody diagnostics, not a new cleanup manager, authority, retry or finalizer. Generic exclusion of new cleanup capabilities does not itself waive this existing explicit requirement. Any exact amendment should be source-reviewed before this finding is closed.

No mandatory sticky native-error gate or new listener registry is inferred here; the reviewed design asks for diagnostic identities and failure propagation. Whether to add sticky retention beyond that is a separate policy choice and not necessary to resolve this finding.

## Preserved observer semantics

The 129-stage replacement retains 129 actual accepted public stages and distinct IDs, actual evidence loading and authenticated selection, exact selected-ID equality, immediate listener installation before support loading and immediate removal before statement interpretation. Actual recorded engine is used only for listen/remove, with original callback data retention and no native handle escape. Empty supports, 2 <= SELECT count < 129, no interpolated identifiers, and maximum 128 matching identifier bind values per SELECT remain. Original reader finally rollback and added post-exit outcome proof are coherent. No clone or logical-count substitute is introduced.

The body-free replacement retains complete before/after source-and-evidence byte tuples through unchanged `_source_request_bytes`. Its observer interval still covers real ciphertext SELECT, status UPDATE and expired scalar assertion, actual rollback, both positive controls, byte equality, clear, and final actual verified snapshot read. No inserted bookkeeping statement is hidden. Original assertions remain: reads exist, no mutation SQL, no literal action UUID, no SELECT *, and all six forbidden body columns absent. Listener removal remains in the original outer finally.

On each success path the synchronous removal has completed before the test can return. Registration remains before the protected body, as in the original. The design permits an extra event.contains absence check but does not require one; its absence is not a finding. Original callbacks discard connection/cursor/context/executemany and retain SQL plus scalar parameters only.

## Enabled-FK replacement and shared scope

The FK case retains the genuine pending identity-enrollment action and exact committed consent/grant/enrollment helper sequence, including original action.resource_id. Only the enrollment UUID returns. Initial and final actual full snapshot reads remain. The invalid UPDATE retains exact SQL, fresh UUID and enrollment binding under enabled FK enforcement. IntegrityError encloses owned entry/body/finally rollback/exit, matching the original raises-plus-engine.begin ordering. Added outcome assertions require rolled_back and completed terminal release before the last positive read. No FK toggle, fabricated dependency, broader exception match or precheck appears.

All three replacements stay on the existing sole full True graph and one canonical worker per case. No timeout, stage count or assertion is reduced. The ten-second feasibility of 129 public stages remains ROOT-only execution evidence. Existing module imports/plugins suffice as written; the bulk/historical definitions and shared helpers are outside these replacements. No source API incompatibility was found in the success paths.

## Assessment and limits

The three bodies are close to the reviewed design and preserve the original behavioral witnesses. Apply after resolving the single explicit listener-diagnostic requirement above. Source review alone cannot claim native duration, listener failure-control success or enabled-FK execution.

Reviewer actions were shell source/artifact reads and this Markdown edit. No Python/import/static/pytest/native execution, Git operation or source change occurred. No full-suite, provider execution, enrollment authorization, installed household authority, HTTP/home deployment or hardware proof follows.

## ROOT amendment and revised verdict

After receiving the finding above, ROOT explicitly resolved the minor test-design choice in the review conversation: preserve original Python exception-chain semantics for these passive listeners; a removal error must propagate, with a simultaneous body error retained as its context. ROOT withdrew the earlier stronger body-primary/custody-recording requirement as an internal design restriction, not a user requirement. No retry, second cleanup, new manager or production capability change is allowed. ROOT will record that resolution in the design artifact.

Under that explicit amended requirement, SPEC: ACCEPT. QUALITY: ACCEPT for exact proposal `a09f5a41df9edf1f397293637f3e987505f076e2666e939dbf8d73c3e4cc7d31`. The original finding remains above as accurate history against the earlier requirement; it is resolved by the explicit design decision, not by pretending custody already records these errors.

The proposal's exact plain finally blocks implement the amended precedence: removal failure propagates and a simultaneous body failure remains in Python exception context. No error is swallowed and neither selected observer test can successfully return through a failed removal. Normal native original/worker settlement remains unchanged. This is adequate for the stated passive-observer success/failure contract; it does not claim sticky listener-state proof in custody or a new native release policy. Success-path oracles and the FK case retain the acceptance analysis above.

Applied source and genuine runtime remain future gates. This addendum accepts ROOT's explicit resolution; it does not assert that a revised design artifact has already been written or hashed.

## Applied-source review

**SPEC: ACCEPT. QUALITY: ACCEPT. No applied-source findings.** The amended design is now pinned at `approval-snapshots-final-eight-design.md` SHA-256 `f374a2bf23ed95558170373c21b41b392683e1d9d1c264e3c5826e23464db937`; it explicitly adopts the reviewed plain-finally listener semantics. The applied snapshot source is SHA-256 `4321e8255f9972d683a14a68c31e8ac7d816cbd75de068f9fbb459f916524a6b`; the exact observer/FK before-image `/private/tmp/tuntun-snapshot-isolation.NUh9or/observer-before.txt` is `1ada4e4df7a1c19e77d06bc99d10124f22bb971dc6a398efd02b188dbee6044e`.

Independent formatter-normalized comparison found all three applied definitions and decorators exact to proposal `a09f5a41df9edf1f397293637f3e987505f076e2666e939dbf8d73c3e4cc7d31`. Raw-text exclusion of only those three definition regions made the complete remaining source match the before-image byte for byte. No import, helper or neighboring definition changed; ROOT's temporary bulk diagnostics had been removed before this application.

The applied definitions preserve the original assertion counts `5,9,0`, the single original IntegrityError scope and direct SQL counts `0,3,1`, then add exactly two terminal rollback/release assertions to each explicit owned-reader path. Both observer definitions retain one listener registration and one removal on the recorded custody engine, with listener scope and statement interpretation order exact. The FK definition retains the original committed consent/grant/enrollment seed, initial positive read, exact invalid-subject UPDATE under IntegrityError, rollback proof and final positive read. Each definition has one canonical exercise and one final custody observation.

The amended error rule is implemented exactly: listener removal remains in ordinary `finally`, so a removal failure propagates and a simultaneous body failure remains its Python `__context__`. No retry, swallowed error, custody-manager extension, engine proxy or native handle escape was added.

The saved static artifact `approval-snapshots-observer-fk-static.json` (SHA-256 `7d9087f91e5a560aee8ca844baeda917334f573022e2c8f9f403e67e173cbb62`) contains two exit-zero records. Chunk `de1068` pins target `4321e825…` and records exact reviewed-proposal AST, exact positive-control SQL, exact FK seed/invalid SQL, exactly four listener-engine uses and 62 unchanged top-level nodes. Chunk `98e07f` reports `All checks passed!` and `1 file already formatted`. This audit did not rerun static commands.

## Selected execution and manifest audit

**Selected runtime: ACCEPT within its explicit scope.** Saved artifact `approval-snapshots-observer-fk-final31.json` (SHA-256 `51887b33cc3cd24d2cf7781ff8856135f3782387aad45452405ee9abe3cd5917`) contains 22 unique named selectors: 19 snapshot definitions plus the direct-memory composition control and two existing composition regressions. Source parameterization expands the 19 snapshot definitions to 28 cases; with the three non-snapshot controls this is exactly 31 cases.

Terminal chunk `f8051f`, session `28443`, exited 0: **31 passed, 2 warnings in 29.62s**. The warnings are the existing dependency/plugin warnings (`LangChainPendingDeprecationWarning` and `PytestAssertRewriteWarning` for `tests.owner_lockout_support`). This proves the three observer/FK cases, the two-case stage-one bulk witness and the prior historical selection passed together under genuine native execution.

The artifact explicitly excludes two selectors—`test_cumulative_support_capacity_counts_unique_rows_and_probes_unseen_overflow` and `test_duplicate_enrollment_page_cannot_hide_unseen_support_at_capacity`—which expand to the three previously timed-out large bulk cases. Therefore this is **not** a full 34-case snapshot result and does not supersede the bulk review's runtime rejection for those three cases.

The fresh manifest artifact `approval-snapshots-observer-fk-final88.json` (SHA-256 `dcffdf2dfc30910a2202030c58bd5f1baea0cb42f4c9fc8e55859dec0ee8acb0`) contains 88 paths, with snapshot baseline `205f234e…` and final snapshot `4321e825…`. Independent JavaScript hashing of every current path matched every recorded post-state. Recomputing the delta found exactly `tests/integration/storage/test_owner_approval_snapshots.py` changed and 87 paths unchanged, matching the artifact declarations.

This applied/execution audit used only ordinary source and saved-artifact reads, SHA-256 reads and JavaScript comparison. It performed no Python/import, static command, collection, runtime/native execution, Git operation or production-source write.
