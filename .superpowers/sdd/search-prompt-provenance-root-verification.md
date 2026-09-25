# Search prompt provenance — root verification

2026-09-23. Task 1 ACCEPTED SOURCE/OFFLINE, uncommitted and undeployed.
This completes the shipped second-pass control provenance prerequisite only.
Per-attempt privacy receipt integration and the full Phase 1 goal remain open.

## Authority and evidence

The prior user ETA response was NO PROGRESS (status only). This turn made
PROGRESS: reproduced the provenance gap, adopted a small internal design under
the user's delegation, implemented it, obtained independent review and ran fresh
root verification. HEAD remains f779ee813929fdcf142d4adc681d2704c83f3a09 in the
existing non-submodule linked worktree; no Git writes or new setup.

Spec: `docs/superpowers/specs/2026-09-23-search-reasoning-prompt-provenance-design.md`.
Plan: `docs/superpowers/plans/2026-09-23-search-reasoning-prompt-provenance.md`.
Root complete self-review6aa7f8; task brief extractiond88ce4. The plan/brief are
preserved execution inputs; this report and ledger resolve their execution state.

Initial scratch diagnostic failed import collection25ee89, then corrected
PYTHONPATH=. run26065d passed1 and confirmed missing search-control provenance.
This was gap evidence, not repair GREEN. That pre-repair probe still references
the old constant location and is archival, not an ongoing regression selector.
Root baselineed9bdf passed2 existing tests with the inherited warning.

Writer report: `.superpowers/sdd/search-prompt-provenance-task-1-report.md`,
SHA25630f8a4eba45b40ac9a393077d89fefccc44f65a023042fca2be4c4eae87fb18b.
Full five-file before-relative delta including new files:
`.superpowers/sdd/search-prompt-provenance-task-1.diff`,
SHA2564a6d9908608ee22ec835d5f0b6f9941db72837a9e7d33c90d83edb29844f06a5.
Before images and exact synthetic wire:
`.superpowers/sdd/search-prompt-provenance-before-task1-20260923/`.

Root read the entire430-line delta46d016/56c90a and complete report56c90a.
The writer recorded actual missing-field assertion RED, focused GREEN,60 focused
tests plus14 synthetic integration tests and final statics. It explicitly returned
all source/artifact/runtime ownership with no live handles. No owned source
changed after the review freeze.

Independent `/root/search_prompt_task_review`: spec PASS, quality PASS,
no actionable findings. Source review confirmed actual adapter and bundle consumers,
shared validated static controls, no private input in manifest, unchanged prior
digest semantics and the regression scope. Review was source-only, not runtime.

## Fresh root verification

```sh
.venv/bin/pytest -q tests/security/search/test_reasoning_prompt_provenance.py tests/security/search/test_answer_schema_absence.py tests/unit/poc/test_live_cloud_resource_bundle.py tests/unit/providers/test_reasoning_wire.py tests/integration/search/test_search_reasoning_execution.py --tb=short
```

Launch65e1c3/session61340, terminal89bab0 exit0: **74 passed,1 warning,1.86s**.
This includes exact private-body commitment, no-send-on-mismatch, cancellation,
budget handling and schema restrictions with synthetic external boundaries.
It is not a live provider or installed robot test.

Root combined static commandc819a9/session37690, terminal026c32 exit0:
Ruff check passed for all5 changed source/tests, format check5 already formatted,
source-aware mypy passed all3 production files. Exact commands match the writer
report's final commands; no root formatting writes occurred.

Fresh root byte/digest check80b971/session45696, terminal80bd9d exit0:
decoded the captured synthetic before-body and asserted exact bytes equal current
real builder output; independently asserted unchanged old resource/conversation/
model hashes. Results:

- Wire1371 bytes, SHA256d58c98fea2a926e51ea229a83fa08a173a5aae6fb8f9032416c56c076257e451.
- Search prompt digest16f4632458a433e366a77073b161ada70740a7e89600b3dcb9d2d4ef42e0dfbe.
- File-resource digest5ac2c131a9f607ad61f70cf189124b5021486fdc34e42b95420d184436731d0d.
- Conversation digest762901c04519ca84f92e08e5bb51dbec02aa1d073618b4b2f8cba18e51bb3829.
- Model digest3dfca72a144c5df6ee4d083b595e8e878fc73aa0da8963053caf0acb710ced5b.

Fresh root hashesbcc8ae/ddcd9a exactly match the writer report for all5 paths,
report and delta. Scoped tracked-file diff checkddcd9a exit0. No live runtime
handles remain; ROOT is sole runtime owner.

Inherited noise retained: LangChainPendingDeprecationWarning in pytest and mypy's
unused LocalAuthentication configuration-section note. No warning suppression,
skip/xfail, assertion weakening or full-suite success claim.

## Remaining scope and next action

Actual reservation-bound privacy metadata/preparer/effective-ID integration,
identified admission, probes, receipt-backed completion, nonreceipt/GateB,
current/historical source removal, consent/profile/restart/publication/API/UI,
installed/home and elapsed release acceptance remain required. The earlier wider
30+2 lifecycle/index failures were not rerun or resolved by this task.

Separate source review prepared ordinary live-owner removal:
`.superpowers/sdd/search-unsent-live-removal-source-preparation.md`. It is not an
adopted complete design or implementation release. Full legacy/GateB obligations
are not replaced by its bounded candidate. Root also corrected stale owner-only
adapter triage: the real generic subject repair was already accepted; do not redo it.

Major saved-receipt storage approval remains unanswered. A concise async approval
question was sent this turn; automatic continuation is not approval. Other major
identity/consent decisions and Git/install/external/credential/native-capture/
Reachy/VPN holds remain. Goal stays ACTIVE, no completion or blocked audit passes.
