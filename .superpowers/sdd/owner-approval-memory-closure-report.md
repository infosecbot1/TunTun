# Memory closure history — isolated pure-stage implementation report

Date: 2026-09-22

Status: DONE_WITH_CONCERNS. The released three-path pure stage is implemented and
verified. The concern is an unrelated pre-existing mypy configuration note recorded
below; no scoped type issue was reported.

## Scope implemented

- Added the cycle-free scalar `ApprovalClosureHistoryPort`. Its runtime imports are
  limited to datetime, typing, UUID, and the transaction protocol.
- Added `ApprovalClosureHistory` with an exact real-signer constructor boundary,
  complete scalar/cause/actor/canonical-time validation before evidence access,
  authenticated request lookup delegation, exact returned-model revalidation,
  key/household identity checks, real request commitment derivation, and unchanged
  delegation to `put_closure_in_tx`.
- Added isolated pure tests using the actual frozen request/closure models, actual
  `ApprovalEvidenceCommitments`, and a narrow scripted interaction port whose returned
  request is supplied independently of the expected call arguments.
- Covered both namespaces, all causes and fixed actor mappings, a differing
  consent/profile actor, canonical legacy `None`, exact scalar failures, year-1
  platform storage-domain behavior, a valid year-9999 boundary, returned request
  exactness and identity, malformed selected request propagation, exact timestamp
  forwarding, real commitment equality, same-transaction read-before-write order,
  exception identity, and unrelated/subclass signer rejection.

Only these three released paths were changed before this report:

1. `apps/core/src/tuntun_core/services/actions/approval_closure_port.py`
2. `apps/core/src/tuntun_core/services/actions/approval_closures.py`
3. `tests/unit/actions/test_approval_closures.py`

The other nine closure paths remain unreleased and were not edited. No fixture,
bootstrap, lifecycle hook, SQL, repository, schema, auth, policy, or public API path
was changed.

## TDD evidence

The test was authored first, followed by an importable callable scaffold whose method
raised `NotImplementedError`. The RED command was:

```text
.venv/bin/python -m pytest --noconftest tests/unit/actions/test_approval_closures.py -q --tb=short
```

Actual RED result: exit 1; `35 failed, 2 passed, 1 skipped in 2.92s`. Failures reached
the real `ApprovalClosureHistory.preserve_first_closure_in_tx` callable and raised the
scaffold's `NotImplementedError`; this was not an import, collection, syntax, fixture,
or missing-dependency failure. The two already-passing cases were the constructor's
required non-exact-signer rejections. The initial year-1 case skipped because this
platform's public `utc_storage` helper represents year 1 in the accepted 27-character
domain; the test was then refined to assert accepted forwarding on such platforms and
no evidence access on platforms that reject that domain.

After the minimal full implementation, the first GREEN result was exit 0:
`37 passed, 1 skipped in 1.41s`. After the portable year-1 refinement, the module
reported `38 passed in 2.95s`.

Final fresh GREEN command and output:

```text
$ .venv/bin/python -m pytest --noconftest tests/unit/actions/test_approval_closures.py -q --tb=short
......................................                                   [100%]
38 passed in 2.29s
```

## Scoped static verification

Exact three-path Ruff lint:

```text
$ .venv/bin/python -m ruff check apps/core/src/tuntun_core/services/actions/approval_closure_port.py apps/core/src/tuntun_core/services/actions/approval_closures.py tests/unit/actions/test_approval_closures.py
```

Final result: exit 0, no diagnostics.

Exact three-path format check:

```text
$ .venv/bin/python -m ruff format --check apps/core/src/tuntun_core/services/actions/approval_closure_port.py apps/core/src/tuntun_core/services/actions/approval_closures.py tests/unit/actions/test_approval_closures.py
3 files already formatted
```

An earlier format check correctly returned exit 1 for the new test file. The reported
mechanical layout was applied with `apply_patch`; the final check above returned exit 0.

Strict two-source mypy:

```text
$ .venv/bin/python -m mypy --strict apps/core/src/tuntun_core/services/actions/approval_closure_port.py apps/core/src/tuntun_core/services/actions/approval_closures.py
pyproject.toml: note: unused section(s): module = ['LocalAuthentication']
Success: no issues found in 2 source files
```

Result: exit 0. The `LocalAuthentication` note is a pre-existing repository
configuration qualification unrelated to either scoped module. Pytest and Ruff
reported no warnings.

## Terminal handle ledger

Every command below reached a terminal state during its invoking call. None returned
a `session_id`, and there are no live command handles from this implementation lane.

| Gate | Chunk ID | Terminal state |
|---|---|---|
| Callable RED pytest | `5ada15` | completed, exit 1 |
| First GREEN pytest | `e9f8f2` | completed, exit 0 |
| Refined year-1 GREEN pytest | `d063a0` | completed, exit 0 |
| Initial Ruff lint | `027aae` | completed, exit 0 |
| Initial Ruff format check | `29616e` | completed, exit 1; formatting-only diagnostics subsequently patched |
| Final Ruff lint | `64d708` | completed, exit 0 |
| Final Ruff format check | `691d79` | completed, exit 0 |
| Strict two-source mypy | `d380a2` | completed, exit 0 |
| Final fresh GREEN pytest | `e51cb9` | completed, exit 0 |

The hash commands also completed synchronously and returned no live session handle;
their wrapper output did not expose a chunk identifier. No terminal session remains to
poll, write, or terminate.

## Frozen source hashes

SHA-256 after all source/test edits and final verification:

```text
813b4ed9528719bd4b4fd67a5007ff8f88337582ede8f1a1a87d6458b14af4ab  apps/core/src/tuntun_core/services/actions/approval_closure_port.py
a9a72bcf1b6402d8742204fd4778719b00da3a57256e42c8f1e442870b870681  apps/core/src/tuntun_core/services/actions/approval_closures.py
3eeff183da462c5eee8b795b187a7e85a2548a8b78388eea44af6361833412c2  tests/unit/actions/test_approval_closures.py
```

## Qualifications and non-claims

- These pure tests prove semantic validation, use of the real signer/model, precise
  evidence-port interactions, and error propagation. The scripted port is not proof
  of real current authority, repository authentication, SQL first-slot retention,
  chronology enforcement, caller-transaction rollback, or atomic persistence.
- First-closure preservation remains delegated unchanged to the accepted repository;
  the permissive scripted port is not presented as a persistence substitute.
- No SQL or integration fixture was imported or collected. No broad suite or source
  collection was run.
- No private evidence validator was imported; canonical time validation uses the
  public `utc_storage` helper and forwards the exact accepted datetime object.
- No Git write, install, network, listener, live-system, credential, VPN, robot,
  process-discovery, or process-kill operation was performed.
- The pure source/test paths and their hashes above are now frozen pending the root's
  shared-source release and independent acceptance.

---

# Memory closure history — draft-only consent/profile/overview test authoring

Date: 2026-09-22

Status: DONE_WITH_CONCERNS. The three authorized draft copies are authored and frozen.
The concern is intentional: this lane was prohibited from importing or executing the
draft package, so behavioral RED/GREEN remains a later root-owned gate after the
reviewed drafts are applied and the required real closure writers are injected.

## Draft-only scope authored

Only these draft copies and this report were edited:

1. `.superpowers/sdd/owner-approval-memory-closure-test-drafts/tests/integration/memory/test_child_memory_consent_revocation.py`
2. `.superpowers/sdd/owner-approval-memory-closure-test-drafts/tests/integration/data_lifecycle/test_export_delete.py`
3. `.superpowers/sdd/owner-approval-memory-closure-test-drafts/tests/integration/storage/test_owner_overview_snapshots.py`

The consent draft adds real format-1 no-action and action-backed closure assertions,
distinct authenticated commitments, exact receipt actor/time, legacy action no-backfill,
terminal approved/rejected decision retention, first-slot byte stability and earlier-time
rejection, selected bad-MAC rollback with an in-transaction source-transition witness,
audit-failure evidence rollback, and finally-owned cancellation after the actual
`expire_captured_work` callback with inside-UoW action/memory/closure witnesses.

The profile draft adds real runtime-staged profile action and memory requests using the
fixture's `_task1_test_keys`, a real accepted-action history record, no-cascade
`profile_deleted` closure coverage before/equal/after the request deadline, decision
retention, deletion-proposal exclusion, legacy no-backfill, replay-stable first bytes,
the cascade's earlier `subject_revoked` first-slot behavior for action/memory/deletion
requests, cascade retry byte stability, selected bad-MAC rollback across the profile,
job, inventory, evidence, timer, route and budget subset, and finally-owned cancellation
after the actual `destroy_in_tx` callback with inside-UoW mutation/closure witnesses.
No backup/provider physical work is introduced by the new direct-destroyer cases.

The overview draft preserves the existing external-pending projection while explicitly
proving that profile inventory expiry still reaches the externally claimed legacy action
and does not fabricate request/event evidence for its canonical format-0 row.

Current constructor and helper call shapes were deliberately retained. No unsupported
`closures=` keyword was injected. Mandatory real-writer fixture migration remains part
of the later shared-source release, as required by the draft-only release note.

## Permitted static verification only

Initial exact-three draft lint:

```text
$ .venv/bin/ruff check .superpowers/sdd/owner-approval-memory-closure-test-drafts/tests/integration/memory/test_child_memory_consent_revocation.py .superpowers/sdd/owner-approval-memory-closure-test-drafts/tests/integration/data_lifecycle/test_export_delete.py .superpowers/sdd/owner-approval-memory-closure-test-drafts/tests/integration/storage/test_owner_overview_snapshots.py
```

Result: exit 1 with two import-order diagnostics and one draft-local undefined-name
diagnostic. These were authoring/static defects, not behavioral RED, and were corrected
before the final gate.

Exact-three draft formatting:

```text
$ .venv/bin/ruff format .superpowers/sdd/owner-approval-memory-closure-test-drafts/tests/integration/memory/test_child_memory_consent_revocation.py .superpowers/sdd/owner-approval-memory-closure-test-drafts/tests/integration/data_lifecycle/test_export_delete.py .superpowers/sdd/owner-approval-memory-closure-test-drafts/tests/integration/storage/test_owner_overview_snapshots.py
2 files reformatted, 1 file left unchanged
```

After the final terminal-memory decision matrix was added, the fresh combined gate was:

```text
$ .venv/bin/ruff format <exact three draft paths> && .venv/bin/ruff check <exact three draft paths> && .venv/bin/ruff format --check <exact three draft paths>
3 files left unchanged
All checks passed!
3 files already formatted
```

Result: exit 0. No pytest, collection, module import, SQL execution, mypy, or broad
formatter/linter command was run in this authoring lane. Static success does not claim
that the future production hooks satisfy these tests.

## Draft/static handle ledger

Every command reached a terminal state during its invoking call. None returned a
`session_id`; there are no live command handles from this draft-authoring lane.

| Command | Chunk ID | Terminal state |
|---|---|---|
| Initial exact-three Ruff lint | `aeda3c` | completed, exit 1; three authoring diagnostics |
| Exact-three Ruff format | `3e5c79` | completed, exit 0 |
| Intermediate exact-three lint + format check | `890f36` | completed, exit 0 |
| Final exact-three format + lint + format check | `c8a6a3` | completed, exit 0 |
| Before-copy/live identity and line-count check | `845fd8` | completed, exit 0 |
| Final draft/live SHA-256 and before-copy identity check | `fdc28a` | completed, exit 0 |

## Frozen draft hashes and unchanged live baselines

Frozen draft SHA-256 values:

```text
506247ee3daf1fc859ab624c2c1612035e8815e5bfe95132599fb92003f69024  .superpowers/sdd/owner-approval-memory-closure-test-drafts/tests/integration/memory/test_child_memory_consent_revocation.py
d62d6dac7414addf0f0e4eac23ee6dc183e192a93c761e4705e5113d35484679  .superpowers/sdd/owner-approval-memory-closure-test-drafts/tests/integration/data_lifecycle/test_export_delete.py
ddc5d38aa1d6238b86a68a21688ddc633e7a8cfdc2567d2c03474f29682c71a7  .superpowers/sdd/owner-approval-memory-closure-test-drafts/tests/integration/storage/test_owner_overview_snapshots.py
```

The three live tests remain byte-identical to their immutable before copies:

```text
3f31dd2849bcb0133b93df7c813d6a823cd40e40e5d9d97295d1f69387a3733e  tests/integration/memory/test_child_memory_consent_revocation.py
bac5b65018491b3c436c329863dad9f9b7beac9003380ea73553b67c95103e32  tests/integration/data_lifecycle/test_export_delete.py
8c4339a6a922c9988e955019c3bc30bedd94b45b31bf4b2c4154ad8b1b4a3676  tests/integration/storage/test_owner_overview_snapshots.py
```

No live test, production source, accepted pure3 file, SQL schema, bootstrap hook,
fixture outside the drafts, constructor, auth path, Git state, dependency, network,
credential, listener process, live system, or robot was changed or operated. The draft
hashes above are frozen pending root review, application, genuine behavioral RED/GREEN,
independent review, and fresh acceptance.

## Draft-review Important fixes

Date: 2026-09-22

Status: DONE_WITH_CONCERNS. All four Important findings in
`owner-approval-memory-closure-test-draft-review.md` were corrected only in the existing
draft copies. The behavioral qualification remains unchanged: this draft-only lane did
not import or execute the tests, and later root-owned application plus real RED/GREEN is
still required.

The consent and profile cancellation proofs now initialize both the owner task and gate
waiter to `None`, create both inside the protected `try`, race them with bounded
`asyncio.wait(..., return_when=asyncio.FIRST_COMPLETED)`, immediately surface an early
owner result or exception, and release/cancel/join both owned tasks in `finally`. A
post-cleanup check also surfaces an owner failure that races with cancellation instead
of replacing it with a generic cancellation assertion.

`_profile_closure_scenario` now closes its factory after every post-construction setup
failure. A cleanup failure is attached as a note to the original exception, preserving
the primary setup error.

`_record_accepted_profile_action` no longer invents an orphan claim UUID. It consumes
the real grant, persists an `action_execution_claims` row through the existing claim
repository, asserts ownership of the insert, and binds the returned real claim ID into
the accepted-action evidence in the same transaction.

`current_owner_authority` is now part of the exact profile rollback snapshot, covering
the real owner-authority deletion performed by `_close_profile_deletion_inventories`.

No constructor/helper call received a premature `closures=` argument. No live test,
production source, before copy, review artifact, or packet was edited.

### Static verification and handles

Initial post-fix exact-three draft lint:

```text
$ .venv/bin/ruff check <exact three draft paths>
All checks passed!
```

Result: chunk `14a34c`, completed exit 0.

Intermediate exact-three format/lint/format-check:

```text
$ .venv/bin/ruff format <exact three draft paths> && .venv/bin/ruff check <exact three draft paths> && .venv/bin/ruff format --check <exact three draft paths>
3 files left unchanged
All checks passed!
3 files already formatted
```

Result: chunk `5d61ad`, completed exit 0.

Fresh final exact-three format/lint/format-check after the owner-failure race safeguard:

```text
$ .venv/bin/ruff format <exact three draft paths> && .venv/bin/ruff check <exact three draft paths> && .venv/bin/ruff format --check <exact three draft paths>
3 files left unchanged
All checks passed!
3 files already formatted
```

Result: chunk `847683`, completed exit 0. The final draft/live SHA-256 command was chunk
`1faf52`, completed exit 0. Every command was synchronous, returned no `session_id`,
and left no live handle.

No import, collection, pytest, SQL execution, mypy, Git, network, install, live-system,
credential, process-discovery, process-kill, or robot operation was performed.

### Corrected frozen draft hashes

```text
102e67a8d2c1345b0960a8ec29b7d20fd8b92f49945faafa98682b3cd95d2c0b  .superpowers/sdd/owner-approval-memory-closure-test-drafts/tests/integration/memory/test_child_memory_consent_revocation.py
e320884cb1669c90c9124ffe2dca95c9fc65835874a7581a26cdbde7bf6c76f8  .superpowers/sdd/owner-approval-memory-closure-test-drafts/tests/integration/data_lifecycle/test_export_delete.py
ddc5d38aa1d6238b86a68a21688ddc633e7a8cfdc2567d2c03474f29682c71a7  .superpowers/sdd/owner-approval-memory-closure-test-drafts/tests/integration/storage/test_owner_overview_snapshots.py
```

The three live authoring targets remain byte-identical to their immutable before copies:

```text
3f31dd2849bcb0133b93df7c813d6a823cd40e40e5d9d97295d1f69387a3733e  tests/integration/memory/test_child_memory_consent_revocation.py
bac5b65018491b3c436c329863dad9f9b7beac9003380ea73553b67c95103e32  tests/integration/data_lifecycle/test_export_delete.py
8c4339a6a922c9988e955019c3bc30bedd94b45b31bf4b2c4154ad8b1b4a3676  tests/integration/storage/test_owner_overview_snapshots.py
```

---

# Memory closure history — full twelve-path integration

Date: 2026-09-22

Status: DONE_WITH_CONCERNS. The exact twelve paths are frozen and every required
author gate is terminal and green. The remaining qualifications are the inherited
LangChain deprecation warning and the controlling release's required independent
final review/root fresh acceptance; neither is presented as an author-side pass.

## Genuine RED evidence and fixture corrections

Consent RED, against the callable pre-hook handler and real staged format-1 requests:

```text
$ .venv/bin/python -m pytest tests/integration/memory/test_child_memory_consent_revocation.py::test_real_child_consent_revoke_expires_proposal_captured_by_exact_old_receipt tests/integration/memory/test_child_memory_consent_revocation.py::test_real_child_consent_revoke_closes_pending_action_and_underlying_memory -q --tb=short
4 failed, 1 warning in 7.87s
```

Both child classes failed behaviorally: the no-action case found zero memory closure
rows, and the action-backed case found zero action closure rows after the source rows
had expired. Session `19781`, start chunk `e4f932`, progress chunks `ea2360` and
`025386`, terminal chunk `f73fca`, exit 1.

The first two profile attempts were explicitly rejected as RED evidence:

- Session `84713`, start `45e3a6`, terminal `976351`, exit 1: all three cases failed
  fixture construction because `PreferenceContent.strength_micros` was missing.
- Session `21494`, start `dca8d6`, terminal `1dca7b`, exit 1: all three cases failed
  because the draft used `memory.proposal_id` instead of the real
  `memory.draft.proposal_id` interface.

Those fixture defects were corrected before the behavioral rerun. The genuine
no-cascade profile RED was:

```text
$ .venv/bin/python -m pytest tests/integration/data_lifecycle/test_export_delete.py::test_profile_destroyer_closes_real_pending_requests_at_every_deadline_boundary -q --tb=short
3 failed, 1 warning in 5.09s
```

At T-1, T, and T+1 the source mutation completed, but each real accepted action still
had only its decision (`len(action_rows) == 1`) rather than decision plus closure.
Session `57919`, start `ca0070`, progress `de6eb7`, terminal `50ff29`, exit 1.

Root's previously accepted genuine subject RED/GREEN is preserved unchanged as
recorded in `owner-approval-memory-closure-subject-root-step.md`; it was not relabeled
or rerun as a new author RED.

## Integrated implementation

- Child-consent revocation now captures the exact independent pending-memory set
  before mutation, retains the existing action/prepared guards, captures each action
  with the exact action UPDATE predicate immediately before that UPDATE, and writes
  authenticated `consent_revoked` closures after the corresponding source mutation.
  Every captured eligible action is signed; no rowcount-based silent omission remains.
- Profile deletion captures the exact pending action and memory inventories at helper
  entry under their existing table-presence checks. It preserves the original mutation
  order and signs immediately after each action/memory UPDATE, using the supplied actor
  and the single `parse_utc_storage(now_text)` sample.
- `SqlProfileDataDestroyer` has a mandatory scalar closure port and passes it through
  all four normal/retry and cascade/noncascade helper routes.
- Container child-consent and lifecycle-provider profile composition each build a
  separate stateless writer with the actual action-parameter keys. The accepted subject
  writer composition remains unchanged.
- Every direct fixture caller uses a real same-key writer. No default/no-op constructor
  was introduced.
- Subject, consent, and profile each have selected malformed-request source-transition
  witnesses with exact rollback, plus actual task cancellation after the persistence
  callback and before commit. Cancellation cleanup owns and joins task/waiter handles,
  ignores only expected cancellation, preserves primary failures with cleanup notes,
  and closes owned factories even when setup/snapshot/assertion fails.
- The independently reported profile coverage gap was closed with a direct
  cascade-enabled destroyer call followed by a second call against canonical
  active=0/version=4/revoked state. Real action, memory, and deletion requests open as
  authenticated `subject_revoked` closures, and the retry preserves their exact bytes.

## Focused GREEN and diagnostic verification

Consent first GREEN:

```text
$ .venv/bin/python -m pytest tests/integration/memory/test_child_memory_consent_revocation.py::test_real_child_consent_revoke_expires_proposal_captured_by_exact_old_receipt tests/integration/memory/test_child_memory_consent_revocation.py::test_real_child_consent_revoke_closes_pending_action_and_underlying_memory -q --tb=short
4 passed, 1 warning in 3.33s
```

Session `3822`, terminal chunk `6d1fee`, exit 0.

Profile first GREEN:

```text
$ .venv/bin/python -m pytest tests/integration/data_lifecycle/test_export_delete.py::test_profile_destroyer_closes_real_pending_requests_at_every_deadline_boundary -q --tb=short
3 passed, 1 warning in 5.26s
```

Session `76120`, terminal chunk `2e168f`, exit 0.

The first corruption/cancellation diagnostic run (session `55215`, terminal `6627db`)
had one pass and one assertion-contract failure: the real bad-MAC verifier emits
`invalid approval evidence`, not the draft's `invalid approval request storage`. Two
subsequent source-witness assertions also exposed that the timer selected by fixture
ordering can begin as either scheduled or announcing. The final assertion compares the
witness against the captured pre-call timer state while the broad exact snapshot proves
rollback. Final corruption verification was session `35421`, exit 0, one passed.

The consent full-file diagnostic initially reported `30 passed, 2 failed` in session
`26854`, terminal `d6a581`, solely for the same bad-MAC message mismatch. The corrected
selected-damage node was session `2060`, terminal `41faaa`: 2 passed, 1 warning.

New subject malformed/cancellation nodes were session `16043`, terminal `f18798`:
2 passed, 1 warning. Corrected cancellation cleanup across subject, consent, and profile
was verified together in session `15306`, terminal `931d9a`: 4 passed, 1 warning.

The cascade-retry review fix first encountered a fixture-only duplicate-container error
(session `4649`, terminal `db09a3`, exit 1: commit-signal registration already closed).
The scenario helper was corrected to return and reuse its real identity container. The
same focused test then passed in session `65975`, terminal `16cd19`: 1 passed, 1 warning.
The complete changed profile matrix was session `97678`, terminal `b4440b`: 6 passed,
1 warning.

## Final required gates

Pure semantic gate, final frozen bytes:

```text
$ .venv/bin/python -m pytest --noconftest tests/unit/actions/test_approval_closures.py -q --tb=short
38 passed in 0.89s
```

Session `22410`, start `72ec5b`, terminal `052626`, exit 0.

Memory subject plus consent integration gate, final bytes:

```text
$ .venv/bin/python -m pytest tests/integration/memory/test_sql_memory.py tests/integration/memory/test_child_memory_consent_revocation.py -q --tb=short
93 passed, 1 warning in 59.48s
```

Session `8279`, start `e35889`, terminal `543144`, exit 0. The earlier 93-pass run in
session `4903` predates the test-only cleanup correction and is not used as final-byte
evidence.

Profile plus owner-overview integration gate after the cascade-retry addition:

```text
$ .venv/bin/python -m pytest tests/integration/data_lifecycle/test_export_delete.py tests/integration/storage/test_owner_overview_snapshots.py -q --tb=short
123 passed, 1 warning in 75.53s (0:01:15)
```

Session `25392`, start `9a84ce`, terminal `b0d8a5`, exit 0. Earlier 122-pass sessions
`27929`/`352343` and `92067`/`85a41c` predate, respectively, cleanup bytes and the
cascade-retry test; they are retained as diagnostic history, not final coverage.

Companion compatibility gate (production unchanged after this run):

```text
$ .venv/bin/python -m pytest tests/integration/identity/test_subject_revocation_handlers.py tests/integration/identity/test_profile_revocation.py tests/integration/memory/test_child_memory_decisions.py tests/integration/storage/test_action_approval_revocation_history.py tests/contract/test_dependency_direction.py -q --tb=short
258 passed, 1 warning in 194.46s (0:03:14)
```

Session `72406`, start `cd10fb`, terminal `8ed4b5`, exit 0.

Strict seven-source typing:

```text
$ .venv/bin/mypy --strict --cache-dir /private/tmp/tuntun-memory-closure-mypy apps/core/src/tuntun_core/services/actions/approval_closure_port.py apps/core/src/tuntun_core/services/actions/approval_closures.py apps/core/src/tuntun_core/services/identity/subject_revocation.py apps/core/src/tuntun_core/services/identity/revocation_handlers.py apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/bootstrap/action_memory.py
pyproject.toml: note: unused section(s): module = ['LocalAuthentication']
Success: no issues found in 7 source files
```

Session `88034`, start `547a9d`, terminal `da806d`, exit 0.

Exact-twelve lint and formatting checks after the last test edit:

```text
$ .venv/bin/ruff check apps/core/src/tuntun_core/services/actions/approval_closure_port.py apps/core/src/tuntun_core/services/actions/approval_closures.py tests/unit/actions/test_approval_closures.py apps/core/src/tuntun_core/services/identity/subject_revocation.py apps/core/src/tuntun_core/services/identity/revocation_handlers.py apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/bootstrap/action_memory.py tests/integration/memory/test_sql_memory.py tests/integration/memory/test_child_memory_consent_revocation.py tests/integration/data_lifecycle/test_export_delete.py tests/integration/storage/test_owner_overview_snapshots.py
All checks passed!
$ .venv/bin/ruff format --check apps/core/src/tuntun_core/services/actions/approval_closure_port.py apps/core/src/tuntun_core/services/actions/approval_closures.py tests/unit/actions/test_approval_closures.py apps/core/src/tuntun_core/services/identity/subject_revocation.py apps/core/src/tuntun_core/services/identity/revocation_handlers.py apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/bootstrap/action_memory.py tests/integration/memory/test_sql_memory.py tests/integration/memory/test_child_memory_consent_revocation.py tests/integration/data_lifecycle/test_export_delete.py tests/integration/storage/test_owner_overview_snapshots.py
12 files already formatted
```

Chunks `2a38bc` and `9139bc`, both synchronous and exit 0. The explicit paths were the
twelve paths listed in the controlling implementation brief; no broad repository lint
or formatter was run.

Every session named above reached a terminal exit and was polled only through its exact
returned handle. No command session is live. Synchronous hash/inventory commands also
completed with exit 0 and exposed no persistent session handle.

All integration pytest runs emitted exactly the inherited
`LangChainPendingDeprecationWarning` from `langgraph/checkpoint/base/__init__.py:17`.
The pure gate emitted no warning. No warning was hidden or reclassified as success.

## Final exact-twelve hashes

```text
813b4ed9528719bd4b4fd67a5007ff8f88337582ede8f1a1a87d6458b14af4ab  apps/core/src/tuntun_core/services/actions/approval_closure_port.py
a9a72bcf1b6402d8742204fd4778719b00da3a57256e42c8f1e442870b870681  apps/core/src/tuntun_core/services/actions/approval_closures.py
3eeff183da462c5eee8b795b187a7e85a2548a8b78388eea44af6361833412c2  tests/unit/actions/test_approval_closures.py
0808f2e0cae35c3ae6284fc32729b2f9f9e3a81e904032bd35cafbffd92dcc01  apps/core/src/tuntun_core/services/identity/subject_revocation.py
9d661750f81d99b3d3dd50f409c4cc8f0e27dc555ab5a639ff7d77b6ab000659  apps/core/src/tuntun_core/services/identity/revocation_handlers.py
05de71700414891a3013793706f3323d020f27a7fca6432c8565f6aa09ebabc7  apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py
644729b23473d9981733f2c7bba15f3578bad7807dd6137a150e3a1d5a91124d  apps/core/src/tuntun_core/bootstrap/container.py
76073ce4286c0682651050f163044a63c29465d833cb25b7c71527536b0368c1  apps/core/src/tuntun_core/bootstrap/action_memory.py
2fdecb1840843ff827a231fd1fab90737cd2250c3e51c6dee726432c014a1e03  tests/integration/memory/test_sql_memory.py
b88cca30f670bbf747bcdbd433e6a272fdbf417449d10dc524f387810c8f2dd0  tests/integration/memory/test_child_memory_consent_revocation.py
5d4121d9eeb7e6c49c8ea78144355d2ec9a206460abc51d8abb86ed03f19216f  tests/integration/data_lifecycle/test_export_delete.py
fa95bfe6f6109f4e0e3f62242767ba537e27235e219699d1903f4cc4b905a132  tests/integration/storage/test_owner_overview_snapshots.py
```

All nine existing paths differ from their immutable before-copy hashes, while the three
new pure paths match their previously accepted frozen hashes. The immutable before
copies and manifest were not edited.

## Final caller inventory

- Production: one child-consent constructor in `container.py`, one subject-memory
  constructor in `container.py`, one profile destroyer in `action_memory.py`, and all
  four internal profile helper calls in `data_lifecycle.py`.
- Direct fixtures: three subject handler constructions (positive, corruption,
  cancellation), one child-consent invalid-input construction, five profile destroyer
  constructions, and one owner-overview helper call. Each receives a real writer over
  its actual staging keys.
- No additional caller path was found by the final four-symbol inventory search.

## Qualifications and non-claims

- Consent test authentication uses the repository's documented synthetic
  credential boundary; it is not claimed to be a live WebAuthn ceremony.
- Tests use private temporary SQLCipher databases and synthetic test keys. There was no
  live database, external provider, backup execution, credential store, network, or
  native-system interaction.
- The implementation adds no authorization policy, schema, backfill, body access, or
  public API. It records authenticated closure facts inside the already-owned caller
  transaction.
- No Git write/stage/commit/merge/push/PR, dependency installation, network access,
  process discovery/kill, listener, VPN, robot, or live credential operation occurred.
- Independent source review is Approved with no findings. The test review's one
  Important cascade-retry finding is implemented and author-verified above; bounded
  independent rereview and root fresh acceptance remain required by the release.
