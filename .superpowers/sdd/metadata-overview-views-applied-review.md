# Owner overview views — independent applied-source review

**Verdict: ACCEPT applied-source preservation; no new source finding.** This verdict does not claim runtime, collection, static-check or native-finalization success. ROOT's ordinary 45-case selection was reported running when this review was assigned; no result is inferred here.

## Exact reconstruction

Fresh read-only checks independently establish:

| Artifact | SHA-256 | Characters |
| --- | --- | ---: |
| Applied `tests/integration/storage/test_owner_overview_views.py` | `fce4a44192a4f5c30b7564489aabf14bac4d73263e70aa90510f30c53076d36e` | 29,271 |
| Beforeimage `/private/tmp/tuntun-overview-views.fb5zFj/before.py` | `ee31938740dfb001b233509167e828f1f55d6a203e413787cac1f9f99e8c5a68` | 24,436 |
| Corrected proposal `metadata-overview-views-proposal.md` | `c0e877ad0ca92306890e7bb9e943db654982607337700c21ba262dc152002019` | — |

The **entire applied module equals the complete corrected proposal's Python fence exactly, including its terminal newline**, and equals the candidate retained by the prior independent source review. The complete beforeimage equals the original used in that review. Thus there is no additional formatting, import, helper, comment or test-body change outside the already reviewed replacement. This is whole-module equality, not a selected-hunk or hash-prefix assumption.

## Original oracles and interfaces retained

Fresh JavaScript text comparisons against the beforeimage confirm all **18 original test names, 16 original parameter decorators and 30 original assertion statements**. Assertion normalization removes only whitespace, harmless trailing call commas and the explicit canonical-await wrapper; no expected value or predicate is replaced. Every original `pytest.raises` expression, complete SQL execution call, `asyncio.wait_for` call and thread `release.wait` call matches. All ten receipt-call argument expressions and the preparation record fields also match. `_reader` remains byte-identical.

The original parameter expansion remains **75 cases**: thirteen ordinary definitions / 45 cases, plus earliest-preparation/consent six, rollback-fault two, lock-wait one, worker-exit six and awaited-boundary fifteen. These are source counts, not observed collected/passed counts, and partial selections must not be added to a containing final selection.

Positive overview health, the exact six consent states, 5/4 totals and 30 ordered same-original assessments, all decoder/commit/SQL-column tripwires, HMAC-corruption denial, owner/session/credential epoch checks, exact constructor rejection, unchanged original-context checks, second-authorization in-transaction mutation, source/assessment shape denials and entire-empty SQL-buffer invalid-context oracle survive. The two added assertions in `_open_preparation` check its actual committed original and terminal release; they do not replace any original assertion.

The accepted metadata alias and module-local identity-base parameterization supply the existing real factory, clock, ConsentService, current owner authority and synthetic credential-bound session. All async receipt setup calls are awaited outside canonical workers; SQL-only accepted profile seeds are separately wrapped. There is no nested worker, new factory/engine, synthetic successful authority collaborator or family/WebAuthn provenance claim. Raw corruption setup moves into canonical committed callbacks without changing its SQL values or the measured read windows.

## Corrected fault lifetimes are actually applied

The initial `bd7ee685...` restoration defect from the prior review is not present in the applied source. All **twelve** patch-using tests now have their own `with monkeypatch.context() as patch:`. `_set_clock_now` at line90 receives that independent patch; no shared `monkeypatch.setattr` or shared `monkeypatch.undo` remains.

The rollback-fault test's release/cancel/gather and `_settle_worker` are inside its local context through line492; the lock-wait test settles both actual tasks through line656; the real worker-exit test settles its actual reader through line723. On the expected terminal path, these proofs precede local hook restoration and return to the accepted fixture finalizer. Fixture-owned instrumentation is not undone.

The direct actual reader/holder tasks remain the cancellation and lock-interception targets, because `_tracked_worker` roots the supplied coroutine's task without inserting a different awaited body. The original three-second async waits, five-second worker gate, exact lock/task identity, cancellation-versus-PermissionError outcomes, real cleanup call on worker-gate failure and secondary-error note are retained. Actual rollback/worker exit happens before each injected cleanup error; final release is checked through the existing custody mechanism, not merely `_active_owner is None`. Valid time advances use the same clock; invalid/backward/offset-time injection is instance-local and restored before fixture finalization. No timeout increase, cleanup no-op, repaired native flag or manual cleanup was introduced.

## Authorized preparation adaptation remains narrow

Applied lines80–87 use `owner_original(rt.factory)`, the real `action_repository_facades()["action_proposals"].bind(uow)`, the real proposal insert and the already-installed prepared-mutation writer, followed by one commit. The prior review traced those real writers' current-admin and linked-proposal checks. ROOT authorized this same-original descriptor binding as choice A; it does not reopen registration or compose another factory.

The existing synthetic proposal/provenance/display/intent inputs and exact expiry are preserved. All six earliest-boundary cases still perform the genuine positive pending-count-one read before injecting the earlier consent/preparation expiry and asserting denial. As documented, registry installation itself is no longer exercised; no test claimed registry membership, and no new production policy or trusted authority is substituted.

## Review limits

This review used only fresh source reads, SHA-256 checks and JavaScript text comparisons. No Python/import/runtime/static command, Git operation, source edit or native ownership was performed. ROOT's separately reported Ruff/format/AST results are not re-executed or treated as runtime evidence here. The source review is complete; observed execution, real failure handling and accepted fixture finalization remain ROOT's independent gates.

Only this module's applied replacement is covered. Shared legacy fixture retirement, other overview/snapshot callers, installed-home/VPN and unresolved capture/GateB work are not closed by this result. Prior defect history remains recorded in `metadata-overview-views-proposal-review.md`; applied-source acceptance refers specifically to the corrected `c0e877ad...` candidate.
