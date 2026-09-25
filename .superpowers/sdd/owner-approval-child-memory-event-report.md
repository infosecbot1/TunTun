# Child-memory decision history implementation report

Date: 2026-09-22

Latest status: the full five-path graph and sole SQL lane were subsequently
released. The five files are now at the provisional integration freeze recorded
in the final section of this report. That section supersedes the earlier
pure-only pending-release status while preserving its TDD provenance.

Status: the initially released **pure two-file slice only** is frozen. This is not
feature completion. The three integration paths remain unchanged and unreleased
while root owns SQL gate `rootSQL22497`. No SQL, integration collection, Git,
installation, network, listener, live-system, credential, VPN, or robot operation
was performed.

## Released paths implemented

- `apps/core/src/tuntun_core/services/memory/approval_history.py`
- `tests/unit/memory/test_approval_history.py`

The service owns the frozen synchronous protocol and implementation, uses the exact
`ApprovalEvidenceCommitments`, validates all closed scalar inputs before storage,
revalidates exact returned request evidence, derives the real signed request
commitment, fixes cause/support fields, and delegates replay/closure enforcement to
the evidence port.

The pure matrix uses `tests.unit.actions.test_approval_evidence.memory()` and
`.signer()` as the exact frozen request/signer fixtures. `_Storage` is only a
scripted transaction/read/write interaction witness; it does not authenticate or
substitute authority. Its expected call key and household are independent of its
returned request, so wrong-returned-key/household cases fail in the service. The
positive witness uses guardian `UUID(int=91)` versus child `UUID(int=3)` and retains
original grant consumption separately from the later review time. No conftest or
SQL helper is imported.

## TDD evidence

1. Focused callable behavioral RED, chunk `f19891`:

   `.venv/bin/python -m pytest --noconftest 'tests/unit/memory/test_approval_history.py::test_guardian_differs_from_child_and_original_time_is_retained[approved]' -q --tb=short`

   Exit 1: `1 failed in 1.38s`; failure was the scaffold method's
   `NotImplementedError`, not import, discovery, or fixture construction.

2. Full scaffold matrix RED, chunk `98e559`:

   `.venv/bin/python -m pytest --noconftest tests/unit/memory/test_approval_history.py -q --tb=short`

   Exit 1: `34 failed, 1 passed in 1.86s`. The one passing case was the independent
   exact-constructor guard; the remaining behavioral cases reached the raising
   scaffold or demonstrated the absent propagation behavior.

3. Initial full GREEN after the frozen algorithm, chunk `b0c9d8`:

   `.venv/bin/python -m pytest --noconftest tests/unit/memory/test_approval_history.py -q --tb=short`

   Exit 0: `35 passed in 0.96s`.

4. Fresh final full GREEN after the local lint correction, chunk `cd156f`:

   `.venv/bin/python -m pytest --noconftest tests/unit/memory/test_approval_history.py -q --tb=short`

   Exit 0: `35 passed in 0.81s`; no warnings or errors reported.

Coverage includes approved/rejected, differing guardian/child, retained request
version, exact legacy no-write, identical read/write exception propagation,
pre-read scalar and frozen-key bypass denial, exact returned request revalidation,
wrong returned type/key/household denial before write, request interval boundaries,
grant/review chronology, three fixed null support fields, same-fact deterministic
retry, and strict scripted rejection of changed grant/time/decision replay.

## Static evidence

The first two-file Ruff lint attempt, chunk `4a3d0e`, exited 1 with three `B008`
findings for UUID-valued test-helper defaults. Those defaults were moved to module
constants. The simultaneous initial format check, chunk `dfe468`, exited 0 with
`2 files already formatted`.

An exploratory strict mypy invocation over both the new source and test, chunk
`78db4e`, exited 1 with 215 errors because importing the deliberately untyped
frozen `tests.unit.actions.test_approval_evidence` helper caused mypy to traverse
that entire external test module; it also surfaced local test typing diagnostics.
No frozen helper was modified. The plan's production-source mypy scope was then
used for the valid isolated gate.

Fresh final commands:

- Chunk `afdfce`, exit 0, `All checks passed!`:

  `.venv/bin/ruff check apps/core/src/tuntun_core/services/memory/approval_history.py tests/unit/memory/test_approval_history.py`

- Chunk `a5a169`, exit 0, `2 files already formatted`:

  `.venv/bin/ruff format --check apps/core/src/tuntun_core/services/memory/approval_history.py tests/unit/memory/test_approval_history.py`

- Chunk `e3ccc4`, exit 0, `Success: no issues found in 1 source file`:

  `.venv/bin/mypy --strict --cache-dir /private/tmp/tuntun-child-memory-history-pure-mypy apps/core/src/tuntun_core/services/memory/approval_history.py`

  The only output besides success was the repository configuration note:
  `unused section(s): module = ['LocalAuthentication']`.

The exact two-file read-only forbidden-import scan was:

`rg -n "sqlalchemy|sqlcipher|tests\\.integration|conftest|commit\\(|rollback\\(|AsyncUnitOfWork" apps/core/src/tuntun_core/services/memory/approval_history.py tests/unit/memory/test_approval_history.py || true`

It returned no matches.

## Freeze hashes

The two released paths were absent before implementation. Their frozen SHA-256
hashes are:

- `20b17c13e5b4af30fd3be7a75a4a02d2b48e8ea8c07257393dada9bb3ede0859` — `apps/core/src/tuntun_core/services/memory/approval_history.py`
- `3b3ee475a5491587e9c6a8bdacd5da29e26fcfa737d58fd0d336236d676c588b` — `tests/unit/memory/test_approval_history.py`

The three unreleased integration paths match their before hashes exactly:

- `29176230fadce608b64628e4e31cd059b81110318e6d3556896a9a829fc5addf` — `apps/core/src/tuntun_core/adapters/sqlcipher/child_memory_decisions.py`
- `26b46d96918d1185e6571ef876d7041b848cb70db5791a1b3cc414d3b9ddc760` — `apps/core/src/tuntun_core/bootstrap/action_memory.py`
- `a643a103f8bcabf61fff0a1683d3fa8d61f3edc814f115acfd4481766aeb5643` — `tests/integration/memory/test_child_memory_decisions.py`

The two frozen semantic dependencies also match their initial hashes:

- `7e37c810a9c2cea80465055087a5e10942af82e59dfd86cc58ff8462c902d6fa` — `apps/core/src/tuntun_core/services/actions/approval_evidence.py`
- `559b43055c89ca490847981d5d23da25688f36e5519f766f8aa3127b61f6e911` — `apps/core/src/tuntun_core/services/actions/approval_evidence_port.py`

## Pending root release

No current-authority, mutation, rollback, cancellation, replay, or actual SQL
storage claim is made from this pure phase. Integration Tasks 2 and 3, their real
fixture qualification, the full five-path gates, and independent spec/quality
review remain pending root's explicit graph/SQL-lane release.

## Provisional full five-path integration freeze

Root's updated release note authorized the three existing integration paths and
the sole SQL lane after the pure checkpoint. No other source/test path was edited.
All five source/test bytes are frozen while the consuming gates and independent
review run.

### Connected TDD and focused evidence

- Actual-coordinator RED, chunk `a76ac8`:

  `.venv/bin/python -m pytest tests/integration/memory/test_child_memory_decisions.py::test_child_review_writes_underlying_signed_memory_decision -q --tb=short`

  Exit 1: both real `k2` and `n1` executions succeeded but the underlying memory
  event query returned zero rows (`2 failed, 1 warning in 2.40s`).

- Post-wiring GREEN, chunk `7281d0`: the exact same command exited 0 with
  `2 passed, 1 warning in 2.86s`.

- Real approve/edit/reject × create/replace and differing-time gate used live
  session `72811`; initial chunk `63268d`, terminal chunk `cfa19a`: `14 passed,
  1 warning in 40.43s`. Both signed events are independently opened by the real
  signer. The action event retains the authentic consumed time, while the memory
  event/source retain the later transition review time and actual guardian.

- Legacy/damage first run `8b8587` exposed six setup errors because immutable
  evidence triggers correctly reject `UPDATE`. Investigation found migration
  `0022` and existing storage tests use delete/reinsert to construct selected
  malformed rows. The corrected test-only setup preserves the trigger and marker;
  `e2c436` then passed all ten missing/bad-MAC/crosslink/source-drift/closure cases.
  Canonical format-0 legacy also passed in the original combined run.

- Insert-failure/cancellation/replay run `63332c`: all six real failure and owning
  task-cancellation cases passed; two replay cases failed only because the test
  expected the later memory pending error while production correctly denied first
  at `action_proposal_not_pending`. The replay-only rerun `53927f` passed both
  fixtures (`2 passed, 1 warning in 4.97s`). Coordinator replay consumes a distinct
  valid grant without a second child-provider call and preserves both sealed-event
  byte tuples. Real repository same-fact replay is byte-idempotent; changed grant,
  time, or decision is denied while preserving the first bytes.

- Existing later-audit rollback was strengthened to observe consumed grant,
  inserted child record authority, and memory event in the same transaction before
  the injected audit fault. Chunk `feccdf` passed both fixtures (`2 passed,
  1 warning in 6.24s`) and proves the memory event rolls back with all prior writes.

The real fixture is credential-boundary seeded rather than a WebAuthn ceremony.
Real grant consumption, stored-context verification, current child/guardian and
consent checks, signed request/event HMACs, coordinator, SQLCipher transaction,
result/authority mutation, audit, cancellation, and rollback are exercised.

### Provisional static evidence

- Initial five-file lint `2a066a` reported only one import-order and two line-length
  findings; initial format check `4c3b25` reported only the owned integration file.
  These were corrected with `apply_patch`.
- Strict three-production-file mypy `860c3a` exited 0: `Success: no issues found in
  3 source files`; only the repository's unused `LocalAuthentication` config note
  was emitted.
- Frozen five-file Ruff lint `67d638` exited 0: `All checks passed!`.
- Frozen five-file Ruff format check `54e625` exited 0: `5 files already formatted`.

### Provisional five-file hashes

- `20b17c13e5b4af30fd3be7a75a4a02d2b48e8ea8c07257393dada9bb3ede0859` — `apps/core/src/tuntun_core/services/memory/approval_history.py`
- `8062c4abd8ae34bd0ec14ce9a1032a06e84ec8cd4be4a7ae43e7391ac1215897` — `apps/core/src/tuntun_core/adapters/sqlcipher/child_memory_decisions.py`
- `1f64af57fae115327750b89b0b119b91060e77e0b4adb5287cb74504c42da967` — `apps/core/src/tuntun_core/bootstrap/action_memory.py`
- `3b3ee475a5491587e9c6a8bdacd5da29e26fcfa737d58fd0d336236d676c588b` — `tests/unit/memory/test_approval_history.py`
- `23daab2869814a3eed30451e06253fde29bbaf563481e82a3bd83097ee9f378d` — `tests/integration/memory/test_child_memory_decisions.py`

The three existing paths' before hashes were respectively `29176230...`,
`26b46d96...`, and `a643a103...`; changes are confined to the released semantic
dependency/callback, sole production construction, and owned integration evidence.

### Current consumer and pending gates

The exact full owned integration command is live on session handle `31176`:

`.venv/bin/python -m pytest tests/integration/memory/test_child_memory_decisions.py tests/integration/memory/test_child_memory_proposal_authority.py -q --tb=short`

Initial chunk `1ea07e` emitted ten passes; same-handle progress chunk `361f6b`
emitted 24 more dots with no failure text. No terminal result is claimed yet.

Still pending after that handle: fresh pure module, the named owner-memory/action-
history/dependency regression command, final frozen statics/mypy, final hash
confirmation, and independent spec/quality plus root acceptance. Direct-memory
writer and closure slices remain outside this five-path implementation.

### First independent review disposition

Independent review `owner-approval-child-memory-event-review.md` found one
important test-coverage gap and two evidence-quality minors; it found no critical
defect and no production-code change is required.

- I1: both replay matrices varied review time but omitted a changed original
  `grant_consumed_at`. The unit strict-slot matrix now includes a model-valid
  earlier consumed time. The real repository matrix also supplies an earlier
  consumed time, observes that the exact changed event reaches
  `ApprovalEvidenceRepository.put_decision_in_tx`, requires immutable-slot
  rejection, and reasserts the original sealed byte tuple.
- M1: the stale `_prepare` comment no longer says Task 3 supplies actual WebAuthn.
  It now states that the fixture is credential-boundary seeded and not ceremony
  proof, while naming the real boundaries it exercises.
- M2: the repeated warning is
  `LangChainPendingDeprecationWarning: The default value of allowed_objects will
  change in a future version. Pass an explicit value (e.g.,
  allowed_objects='messages' or allowed_objects='core') to suppress this warning.`
  It originates at installed dependency path
  `.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17`
  during collection. None of the five owned files imports or configures LangGraph,
  and the same single warning appears across unrelated existing integration
  modules; it is pre-existing external dependency noise, not introduced by this
  slice. It is recorded rather than globally suppressed outside the five-path
  authority.

The pre-review full owned command on session `31176` is terminal: final chunk
`57a9b3`, exit 0, `250 passed, 1 warning in 687.07s (0:11:27)`. This run predates
the I1/M1 test/comment correction and is not represented as an all-postfix run.
Focused post-fix pure/replay evidence and final hashes follow after execution.

### Final post-review freeze and gates

Post-review focused correction evidence:

- Chunk `e5a6ef`, exit 0: `.venv/bin/python -m pytest --noconftest
  tests/unit/memory/test_approval_history.py -q --tb=short` — `36 passed in
  4.52s`.
- Chunk `f7499e`, exit 0: `.venv/bin/python -m pytest
  tests/integration/memory/test_child_memory_decisions.py::test_coordinator_and_storage_replay_preserve_first_memory_decision
  -q --tb=short` — `2 passed, 1 warning in 14.64s`.
- After a formatter-only two-line integration-test adjustment, the exact real
  replay node was rerun at chunk `b4986c`, exit 0: `2 passed, 1 warning in
  16.33s`.

The remaining named regression command ran on exact live session `94145`:

`.venv/bin/python -m pytest tests/integration/storage/test_owner_memory_mutations.py tests/integration/actions/test_owner_approval_action_history.py tests/contract/test_dependency_direction.py -q --tb=short`

Initial chunk `49b6d6`; same-handle terminal chunk `0a908b`, exit 0: `56 passed,
1 warning in 213.87s (0:03:33)`.

Final static evidence:

- The first post-review format check `779b3b` identified only two formatter line
  wraps in the owned integration test; lint `d2c5c2` and strict mypy `07ba52`
  already passed. The wraps were applied with `apply_patch`.
- Chunk `4734c7`, exit 0: final five-file Ruff lint — `All checks passed!`.
- Chunk `5f9071`, exit 0: final five-file Ruff format — `5 files already formatted`.
- Chunk `07ba52`, exit 0: final strict three-production-file mypy — `Success: no
  issues found in 3 source files`, with only the repository unused-config note.

Final SHA-256 hashes:

- `20b17c13e5b4af30fd3be7a75a4a02d2b48e8ea8c07257393dada9bb3ede0859` — `apps/core/src/tuntun_core/services/memory/approval_history.py`
- `8062c4abd8ae34bd0ec14ce9a1032a06e84ec8cd4be4a7ae43e7391ac1215897` — `apps/core/src/tuntun_core/adapters/sqlcipher/child_memory_decisions.py`
- `1f64af57fae115327750b89b0b119b91060e77e0b4adb5287cb74504c42da967` — `apps/core/src/tuntun_core/bootstrap/action_memory.py`
- `1d42a15743d2a4f7f974d62be2ec56ad94e4653c90d15ffea41225e5394ec683` — `tests/unit/memory/test_approval_history.py`
- `a0ec378e273be03a3e97be681693bc2f673093206f0ce6b430d7c4b661fbf734` — `tests/integration/memory/test_child_memory_decisions.py`

All five paths are frozen at these hashes. The three production hashes are
unchanged from the provisional review packet; only the two owned test files
changed for I1/M1 and formatter compliance. Root requested that the expensive
250-test two-module command not be repeated solely for these local test/comment
changes: its terminal result is recorded explicitly as pre-fix coverage, while
the changed pure module and exact real replay node have fresh post-fix results.
Root fresh changed-node/composition verification and bounded independent rereview
remain the final acceptance gates; no implementer feature-acceptance claim is made.
