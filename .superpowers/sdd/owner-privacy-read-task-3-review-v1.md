# Task 3 independent review v1

## Spec compliance

- **Issues found.** Production composition matches the scoped design, but several expressly required connected HTTP race/cleanup and missing-observer witnesses do not exercise their stated boundaries (I1–I3 below). Task 3 is not yet accepted.
- Reviewed the 3,061-line exact before-relative packet, SHA256 `985352dd8826b9596cc2379851719dcb45f820b076025524ad7240c233a9ccbf`, against the brief and report. No source changes or suite reruns performed.
- **Cannot verify from this diff:** Task 1 source/projection internals and Task 2 one-shot/route/authorization implementation remain separately accepted dependencies, not re-reviewed here. The installed `create_owner_app` caller assembly remains explicitly unfinished separate project work. Root's new covering gate was still running at review time; author-reported results are not an independent run by this reviewer.

## Strengths

- `apps/core/src/tuntun_core/bootstrap/container.py:2246` exposes the actual ProductionContainer accessor rather than substituting a free-standing runtime bundle.
- `apps/core/src/tuntun_core/bootstrap/owner_read_views.py:46,62–81,144` makes sources mandatory, checks exact source/boundary/authority/factory/clock identities, and binds the actual privacy reader. `owner_mutations.py:85,105–143` preserves that contract through the mutation-runtime builder without creating another mutation authority.
- `tests/owner_privacy_read_support.py:1` provides a bounded, honestly disabled structural graph for unrelated fixture compatibility; the production guards are not weakened to accommodate old spies.
- `tests/integration/test_owner_privacy_http.py:228–373` connects actual auth, SQL, production container, producer observations and serialized responses for initial closure, startup recovery, actor-neutral edge activation, partial acknowledgement, reopen and disabled runtime. The main fixture owns its production lease/factory cleanup and preserves the primary error.
- Existing enabled offline and Reachy scenarios remain exercised after fixture migration, rather than being replaced wholesale by disabled graphs (`tests/integration/test_owner_offline_http.py:104`; `tests/integration/test_owner_reachy_access_http.py:35`).

## Issues

### Critical

- None identified.

### Important

**I1 — The two connected final-owner race tests can pass without testing final-owner rejection.** `tests/integration/test_owner_privacy_http.py:422–458` commits the final reader's own UoW at line 448 and then calls the real authorization helper on that finished transaction. A generic inactive-UoW error can produce the expected 503 independently of owner-generation validation; this also stops being a rollback-only reader witness. Separately, `:508–567` patches `require_current_loopback_principal` unconditionally: the initial request authentication already calls that method, so the second owner is inserted before reader preparation, not after terminal ordinary route authentication. Both are specifically required boundary proofs in brief line 70. Inject each committed external change after successful terminal ordinary route authentication and before opening the final reader UoW, select that stage explicitly, and assert preparation/final authorization were reached and finalization was not. Preserve reader rollback-only behavior; do not commit its transaction as a shortcut.

**I2 — Final-exit and contender tests do not identify or prove the final-cleanup boundary.** `tests/integration/test_owner_privacy_http.py:464–505` changes the source inside `require_sole_current_owner_in_uow`, before rollback and `__aexit__`, despite its name and the required final-exit scenario. At `:571–646`, `capture_started` is set immediately after preparation, so `final_exit = capture_started and contender is None` selects the next ordinary route-auth exit, not the final reader exit. The contender waits for `cleanup_complete` before attempting the factory, with no positive handshake proving it queued on that factory during final cleanup; `sleep(0)` is not such proof. These assertions could remain green after regressions in the exact exit ordering this task promises to test. Select the final reader UoW explicitly, mutate native/version/graph during its real async exit, and use event-controlled instrumentation to establish a same-factory contender is waiting during that cleanup before recording cleanup → synchronous finalize → contender resumption. Assert no active transaction at finalization. Own and cancel/join the contender in `finally`, including request/assertion failure paths. Accepted Task 2 direct-reader tests do not replace the explicitly required connected Task 3 witness.

**I3 — Enabled observer-construction failure is not covered by the test bearing that name.** `tests/integration/test_owner_privacy_http.py:385–403` patches `snapshot` on an existing observer. This tests snapshot failure, not the legitimate enabled production graph in which optional observation construction failed and `observations is None`. Brief line 70 explicitly requires that graph to compose successfully and return unavailable without fabricating inactivity or constructing an observer later. Retain the useful snapshot-fault case, but add the actual construction-fault/None graph through the production builder and accessor with consistent consumer references. Verify native closure remains installed and the Privacy GET is unavailable.

### Minor

**M1 — New lease cleanup in migrated fixtures is chained behind potentially failing cleanup.** `tests/integration/test_owner_offline_http.py:248` calls lifecycle stop, lease release and factory close sequentially; a stop/release exception skips subsequent cleanup. Production construction and lifecycle binding also precede the fixture's protected body. `tests/integration/test_owner_reachy_access_http.py:167` similarly lets release failure skip factory close. The new Privacy fixture already demonstrates robust independently attempted cleanup. Apply that ownership pattern to newly introduced production resources when practical, preserving the primary failure rather than masking it.

**M2 — Validation output is qualified, not pristine.** The Task 3 report records the existing LangGraph `allowed_objects` warning and two pytest assertion-rewrite warnings caused by already imported provider fixture plugins in the covering run; its final 13-test run retains one warning. Do not describe these runs as warning-free. The report also notes the existing strict-check unused-section configuration note. No evidence here makes these production regressions.

## Bounded outside-packet checks

- Named risk: same-UoW commit makes the revocation witness fail for transaction lifecycle rather than authorization. Checked `apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py:88–105,127–136` and `async_unit_of_work.py:390`: commit marks the transaction finished and subsequent SQL requires an active transaction.
- Named risk: second-owner mutation occurs on initial authentication. Checked `apps/core/src/tuntun_core/api/owner_auth.py:370–388`: the request dependency revalidates through `require_current_loopback_principal` before returning the authenticated context.
- Used line-location searches for reviewed packet functions only; no separate changed-function reread or broad codebase crawl. No tests run.

## Assessment

**Task quality: Needs fixes.** The production changes are small, appropriately strict and consistent with the accepted graph design. Blocking findings concern false-positive or missing explicitly required connected test evidence, not a demonstrated production authorization bypass; correct the witnesses before accepting this task.
