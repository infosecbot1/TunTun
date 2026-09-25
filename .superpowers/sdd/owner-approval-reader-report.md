# Owner approval reader — test-authoring report

2026-09-22 partial critical-path freeze. The accepted authoring release permits
only two new test modules and this report; it does not release production source,
imports, collection, SQL, or behavioral execution.

## Current authored state

- `tests/integration/storage/test_owner_approval_views.py` is authored and frozen.
  It defers the absent production-reader import to `_reader`, uses the real
  owner-memory runtime and actual staging/event writers, and specifies pending
  guardian presentation, real resolver use, all-five-kind filtering/pagination,
  real child decisions, historical closure/expiry, inactive-versus-corrupt current
  metadata, stale-handle resolver denial, the full-projected-set empty-filter
  deadline fence, cleanup/cancellation failures, corruption beyond page one, and
  candidate overflow.
- `tests/integration/test_owner_approval_http.py` is not yet authored. Root asked
  for this bounded handoff before that next atomic edit so an unrelated direct
  integration review can start.

## Commands and verification status

No imports, pytest collection, SQL execution, runtime type checking, Git, network,
or live action was run. The authorized exact-two-file Ruff check/format was not run
because only one of the two files exists at this partial freeze. Consequently this
report makes no syntax, formatting, collection, or behavioral-pass claim.

The required first connected RED remains pending in the absent HTTP module. It will
construct the current real production builder without the future history-key
keyword and issue an authenticated P-256/DPoP request against the healthy empty
source, expecting `200`, `Cache-Control: no-store`, and an empty envelope; the
current unavailable port must supply the genuine pre-wiring `503`.

## Remaining authoring work

Author the signed HTTP module; reconcile any static findings across exactly the two
new modules; run the explicitly permitted two-file Ruff check/format; append exact
outputs and both hashes. Runtime RED/GREEN, imports, collection, SQL, production
wiring, existing-test changes, and all acceptance gates remain subject to a later
root release.

## Final two-file authoring freeze

The second authorized module is now authored and both new test paths are frozen:

- `tests/integration/storage/test_owner_approval_views.py` — 813 lines,
  SHA-256 `20cce4e654a94a8f1337779bc0f46d9a61cca258ea9a6ec9fc58946ed1b366c6`.
- `tests/integration/test_owner_approval_http.py` — 688 lines,
  SHA-256 `5f711ee71d164ea6058d3f8be6e173bf031bb0645f84334a8feaa78aa1e3ad31`.

The HTTP module composes the current real `ProductionContainer` and current owner
mutation runtime without passing the future `approval_history_keys` keyword. Its
first connected test signs a real P-256 login plus nonce-bound DPoP request and
expects the healthy empty source to return `200`, `Cache-Control: no-store`, and
an empty envelope. Thus the absent reader/wiring remains capable of producing the
required genuine current `503` RED after runtime execution is released; this
authoring-only phase did not execute or claim that RED.

The storage module retains its delayed production-reader import inside `_reader`,
so authoring and static checks do not import the absent source. Across both modules,
the drafted matrix covers actual five-kind history, filtering and cursor paging,
real child approve/reject and resolver flows, independent memory delete/export,
historical-token clamping, current guardian hint behavior, inactive-versus-corrupt
metadata, rollback/exit/cancellation, stale consent/status denial, corruption and
candidate overflow, immutability, authentication failure, and read-only ordering.

### Exact final static evidence

1. `.venv/bin/ruff check tests/integration/storage/test_owner_approval_views.py tests/integration/test_owner_approval_http.py`
   — handle/chunk `aaff1e`, exit 0, output `All checks passed!`.
2. `.venv/bin/ruff format --check tests/integration/storage/test_owner_approval_views.py tests/integration/test_owner_approval_http.py`
   — handle/chunk `972bb4`, exit 0, output `2 files already formatted`.

Earlier permitted static iterations were `2640a6` (one E501) and `e52707`
(format needed), then `538393`/`07033d` passed; expansion produced `90e467`
(import sorting) and `ecd3ce` (format needed), followed by `7216ed` (import
ordering) and `ca31a1` (format passed). Those findings were resolved before the
final two successful commands above.

No imports, collection, pytest, SQL, mypy, Git, network, live action, production
edit, or existing-test edit was performed under this release. Static success is
not a syntax/import/runtime/behavioral claim. Runtime compatibility and every RED,
GREEN, SQL, companion, and acceptance gate remain pending the later full release.

### Remaining fixture and matrix concerns for runtime release

- No dedicated 4,097 cumulative-support overflow witness is drafted; the existing
  4,097-candidate case exercises candidate-count overflow.
- The actual producer matrix does not independently exercise every
  `direct_target_count` band (`0`, each `2..9`, and `>=10`).
- Status change and actual consent revocation cover stale-handle denial, but there
  are no separate guardian-change and proposal-version stale-handle cases.
- There is no isolated `ConsentSnapshot.next_change_at == effective_now` boundary
  case, equal-time namespace/UUID/version pagination boundary, or explicit worker
  failure injection beyond rollback/exit/cancellation coverage.
- HTTP covers actual enrollment cancellation while storage covers enrollment
  creation and cancellation; HTTP does not separately stage enrollment creation.
- Because execution was forbidden, helper signatures, schema assumptions, cleanup,
  and connected fixture behavior must be validated rather than inferred when the
  runtime/import/SQL release arrives.

## Final review-reconciled authoring freeze (v2)

The immutable v1 review packet remains
`.superpowers/sdd/owner-approval-reader-test-authoring-review.diff`, SHA-256
`38c86492b69498a108894ec1d7fb4182a12f792ec1c4344e49951ed63354aa15`.
The independent v1 review is SHA-256
`53675feb807536de7256e2da7c57dce5d4411b572bbfdc728958d2fc7869600f`.
No review packet or review file was edited.

The final v2 authored paths are frozen as:

- `tests/integration/storage/test_owner_approval_views.py` — 1,223 lines,
  SHA-256 `4fbbe8fbc386a2475fd418d1d089a3a0b1d6221632743802aee6d668bb450bd7`.
- `tests/integration/test_owner_approval_http.py` — 889 lines,
  SHA-256 `f805828dbbe27eaae641c122dff8a8e6571dfdd2d4b81296f7bdba8edace5621`.

### Six Important review findings — dispositions

1. **Installed key identity:** resolved in the HTTP fixture. One explicit
   `Task1IdentityKeyBundle` object is installed through the real
   `StaticTask1IdentityKeyProvider` used by `_build_container`, asserted by identity,
   and the same object is passed to owner runtime composition and retained for token
   verification. Equal-byte reconstruction is no longer used across that boundary.
2. **Immutable request-evidence corruption:** resolved. Both corruption witnesses
   legally delete and reinsert the same relational row with a changed MAC. They no
   longer attempt an update blocked by the migrated no-update triggers, and they do
   not disable those triggers.
3. **Randomized opaque-token pagination oracle:** resolved in storage and HTTP.
   Every returned handle is authenticated and decoded; uniqueness and complete
   traversal use logical `(created_at, namespace, request UUID.bytes, version)`
   identities. Deliberately equal-time real rows prove canonical namespace/UUID
   ordering, each decoded version is exactly 1, and every cursor boundary equals the
   last logical row returned rather than merely comparing ciphertext.
4. **Storage matrix gaps:** expanded with supported expired and closed rows having
   nullable review, temporally distinct issue/consume/retry/closure times, actual
   signed risk/sensitivity/unavailable-storage/assurance projection, exact state and
   known-risk filters, cursor session substitution, separate guardian/child-authority
   generation/version/status/consent stale-handle denials, consent equality,
   idle/absolute expiry, worker failures, stage-2 detached/tampered support, observed
   pre-support candidate overflow, and an actual-producer cumulative support overflow.
   The cumulative case fills the 4,096 evidence ceiling only through real local-source
   and proposal producers after a real human decision supplies selected support; it
   copies or forges no positive evidence.
5. **HTTP matrix gaps:** expanded with logical complete cursor traversal, state and
   known-risk filters, actual identity-enrollment creation, distinct consumption,
   retry, and revocation times, legal corrupt history, and signed route coverage.
   The empty-source HTTP witness also distinguishes route nonce/auth commit activity
   from the reader rollback and excludes approval locator/evidence/source/audit writes.
6. **Async cleanup suppression:** resolved. Owned gate tasks are initialized before
   use, released in `finally`, canceled and joined when still pending; non-cancellation
   cleanup failures are attached to the active primary exception, or raised with
   additional failures attached when there is no primary. The production HTTP fixture
   retains its equivalent lease/factory primary-secondary cleanup handling.

### Source-backed vocabulary precision

Real action producers currently emit `direct_target_count` only as `1` or `None` and
the memory producer emits `1`; both producer families emit
`storage_impact='unavailable'`. The integration matrix therefore proves only genuine
`single`/`unavailable` producer count cohorts plus their actual signed sensitivity,
risk, assurance and unavailable storage facts. It does not fabricate signed
`0`, `2..9`, or `>=10` cohorts or non-unavailable storage estimates.

Per the root-adopted source-backed test precision, the same owned storage module now
contains a separate deferred-import mapping-only matrix for the future reader's real
private `_count_impact`: `None`, `0`, `1`, every integer `2..9`, `10`, and `4096` map
to the existing public vocabulary. This mapping test is not reported as producer
integration. Likewise, current request grammar and the token codec require version
exactly 1; equal-time integration verifies version 1, while the separate privileged
version-drift case is negative-only and mints no successful version-2 history/token.

### Final exact static evidence

The last source-changing formatter/fix invocation was handle/chunk `b2572e`, exit 0
(`1 file reformatted, 1 file left unchanged`; one import-order finding fixed). Fresh
post-edit final checks are:

1. `.venv/bin/ruff check tests/integration/storage/test_owner_approval_views.py tests/integration/test_owner_approval_http.py`
   — handle/chunk `66df72`, exit 0, output `All checks passed!`.
2. `.venv/bin/ruff format --check tests/integration/storage/test_owner_approval_views.py tests/integration/test_owner_approval_http.py`
   — handle/chunk `ec24a9`, exit 0, output `2 files already formatted`.

Earlier v2 residual-matrix static work produced `5f0181` (check passed), `6a354f`
(format changes needed), `22b4dd` (two files formatted), then `3b2279`/`c78286`
(both passed). Review reconciliation subsequently exposed only import ordering and
formatting before the final clean checks above.

No imports, pytest collection, pytest, SQL execution, mypy, Git, network, live
action, production edit, existing-test edit, or v1-packet edit was performed. These
are authoring and static-parse results only. The connected `503` RED, future GREEN,
fixture compatibility, SQL behavior, cleanup execution, and all companion and
acceptance gates remain pending the separately released runtime phase.

## Root-v2-review reconciliation and final authoring freeze (v3)

This v3 authoring delta responds only to the six Important findings in
`.superpowers/sdd/owner-approval-reader-v2-root-review.md`. The frozen v2 bases remain
SHA-256 `4fbbe8fbc386a2475fd418d1d089a3a0b1d6221632743802aee6d668bb450bd7`
for storage and `f805828dbbe27eaae641c122dff8a8e6571dfdd2d4b81296f7bdba8edace5621`
for HTTP; the v1/v2 packets and review files were not edited.

The final v3 authored paths are frozen as:

- `tests/integration/storage/test_owner_approval_views.py` — 1,429 lines,
  SHA-256 `bcc6f4286ce4e6cf3a3bd550aad0694811f4a591a0bb4886c4e449269006c3b6`.
- `tests/integration/test_owner_approval_http.py` — 977 lines,
  SHA-256 `f0bdc04a7490ab2cdafcbf2b42578034354bce114e167c9e6e885265ece1b0bf`.

### Six v2 findings — final dispositions

1. **Logical traversal oracle:** every storage page item is now authenticated and
   decoded to `(created_at, namespace, request UUID bytes, version)`. The traversed
   sequence must equal the complete canonical sequence exactly, logical keys must be
   unique, and every emitted cursor is authenticated against its final logical row.
2. **Already-done cleanup failures:** `_finish_pending_tasks` now joins every owned,
   deliberately unhandled task including tasks already done. Call sites explicitly
   record consumed outcomes. A focused helper test specifies early worker failure,
   two secondary cleanup failures attached to an active primary, and a deliberately
   consumed expected cancellation without a duplicate raise.
3. **Current version grammar:** no foreign-key or CHECK constraint is disabled.
   The real schema must reject a proposal-version update to 2 and preserve the full
   version-1 proposal/authority/evidence snapshot. Separate invalid version-2 key
   and token attempts must fail, while the original version-1 handle remains valid.
4. **Isolated 365-day consent boundary:** the case retains the actual signed
   365-day receipt, installs a fresh still-current authenticated session backed by
   its real credential, and stages a fresh pending proposal one minute before the
   consent boundary. It proves the live proposal, idle, and absolute deadlines are
   all strictly later before moving the clock to exact consent expiry after the real
   reader exit.
5. **HTTP session binding:** both new and legacy child handles are issued and
   resolved with the actual HTTP login's `runtime.context`; the distinct harness
   context remains reserved for mutation/ceremony calls that it genuinely owns.
6. **Reader UoW attribution:** the original signed empty-source witness remains the
   import-safe current-builder `503` to future `200` node and does not import the
   absent reader. A separate deferred test identifies the concrete reader binding
   and the UoW entered while the reader call is active, requiring one reader call,
   one reader UoW, zero reader commits, one rollback, one completed exit, no reader
   writes, and separately observed ordinary route-auth commits.

### Updated preflight disposition

The accepted brief is SHA-256
`790931b7f6b98634b56fe56fef6e140f2181731ef07d9e31e2e5157f4ac3c33b`.
Its ROOT PREFLIGHT DISPOSITION keeps
`tests/integration/api/test_owner_app_composition.py` byte-preserved as a read/run
fake-port contract gate. Concrete binding, a distinct same-key locator cipher, and
healthy empty approval behavior belong in the actual runtime fixture and this new
signed HTTP module; unrelated corrupt FACE consent and Overview `503` behavior must
remain intact. The implementation manifest therefore has 12 audited paths but only
11 writable paths. These author-only test edits neither modify nor duplicate that
fixture and do not alter the four approved direct-caller migrations.

### Exact v3 static evidence

The first permitted post-review check was:

1. `.venv/bin/ruff check tests/integration/storage/test_owner_approval_views.py tests/integration/test_owner_approval_http.py`
   — handle/chunk `998a69`, exit 1, one `SIM117` nested-context finding.
2. `.venv/bin/ruff format --check tests/integration/storage/test_owner_approval_views.py tests/integration/test_owner_approval_http.py`
   — handle/chunk `cc59d6`, exit 1, one file required formatting.

Both were corrected with scoped `apply_patch` edits. Intermediate fresh checks
`01d4af` and `a0a3e8` then passed. The final frozen-byte checks are:

1. `.venv/bin/ruff check tests/integration/storage/test_owner_approval_views.py tests/integration/test_owner_approval_http.py`
   — handle/chunk `6eb963`, exit 0, output `All checks passed!`.
2. `.venv/bin/ruff format --check tests/integration/storage/test_owner_approval_views.py tests/integration/test_owner_approval_http.py`
   — handle/chunk `6d31b4`, exit 0, output `2 files already formatted`.

No imports, collection, pytest, SQL execution, mypy, Git, network, live action,
production edit, existing-test edit, or frozen-packet edit was performed during v3.
The static results prove only lint/format status. The initial connected `503` RED,
future GREEN, fixture compatibility, SQL behavior, cleanup execution, app-composition
preservation run, and every full Task 6 gate remain pending explicit runtime release.

## Narrow HTTP runtime-fixture repair and genuine connected RED

Root's first released empty-source node, start handle `69087` and terminal handle
`ff855d`, exited 1 before reaching reader behavior. The fixture passed the opaque
login token (`str`) to
`ProductionOwnerPasskeyAuthService.require_current_loopback_principal`, whose exact
contract requires an already-authenticated `AdminSessionPrincipal`; constructing
`OwnerRequestContext` therefore raised
`TypeError("owner request context requires exact AdminSessionPrincipal")`.
This was a fixture error, not the Task 6 behavioral RED.

The narrow repair changes only `tests/integration/test_owner_approval_http.py`.
Both login fixture sites now submit the real token-, nonce-, URL-, method-, body-,
and P-256-key-bound proof through
`verify_once(LoopbackProofRequest(...))`, retain its actual returned principal, and
carry its rotated `next_nonce` into the next signed HTTP request. The fixture does
not copy the older harness session, synthesize a principal, weaken revalidation, or
change production behavior.

### Exact runtime evidence

Before the repair, this exact command was reproduced:

`.venv/bin/pytest tests/integration/test_owner_approval_http.py::test_signed_empty_production_source_is_available -q --tb=short`

- start handle/chunk `059104`, terminal handle/chunk `088ebb`, exit 1;
- failure at `test_owner_approval_http.py:221`, with exact terminal error
  `TypeError: owner request context requires exact AdminSessionPrincipal`;
- result: `1 failed, 1 warning in 1.40s`.

After the repair, the exact same command was rerun:

- start handle/chunk `fe8861`, terminal handle/chunk `287366`, exit 1;
- the authenticated fixture completed and the test reached its intended assertion;
- response was exactly `503` with body
  `{"detail":{"code":"owner_read_unavailable"}}`, rather than expected `200`;
- result: `1 failed, 1 warning in 1.30s`.

This second result is the genuine connected pre-wiring RED. It is intentionally not
a passing test or feature-completion claim; production reader implementation and
wiring remain unreleased.

### Repaired authoring freeze and statics

- `tests/integration/storage/test_owner_approval_views.py` remains byte-identical at
  1,429 lines, SHA-256
  `bcc6f4286ce4e6cf3a3bd550aad0694811f4a591a0bb4886c4e449269006c3b6`.
- `tests/integration/test_owner_approval_http.py` is now 1,014 lines, SHA-256
  `931f77a6351826a49f869fec869d9f191f4d7a9f3a8f79b00d1d716a96984227`.

Final exact permitted statics on the frozen two-file state:

1. `.venv/bin/ruff check tests/integration/storage/test_owner_approval_views.py tests/integration/test_owner_approval_http.py`
   — handle/chunk `85447e`, exit 0, output `All checks passed!`.
2. `.venv/bin/ruff format --check tests/integration/storage/test_owner_approval_views.py tests/integration/test_owner_approval_http.py`
   — handle/chunk `e5b394`, exit 0, output `2 files already formatted`.

No storage test, existing test, production source, frozen review packet, or before
copy was edited. No collection, full suite, mypy, Git, network, external action, or
unreleased test node was run. The only SQL-bearing execution was the explicitly
released single connected empty-source node above.

## Full-release implementation checkpoint and interrupted storage run

Under the full Task 6 release, the initial constructor/composition REDs, production
reader wiring, signed empty-source GREEN, and body-free positive path were exercised
before starting the storage matrix. The exact focused outcomes were:

1. Constructor happy-path RED: handle/chunk `5b39f9`, exit 1, unexpected keyword
   argument `approval_history_keys`.
2. Equal-byte foreign history-key object RED: handle/chunk `1d4430`, exit 1, because
   the required exact-identity mismatch was not yet reached.
3. Constructor/composition GREEN: handle/chunk `02bfb4`, exit 0, `3 passed, 1 warning`.
4. Signed empty-production-source GREEN: start `1e8e7f`, terminal `96b645`, exit 0,
   `1 passed, 1 warning in 1.20s`.
5. Body-free positive iterations: `e83b40` to `0ec595` exposed the missing guardian
   summary; `320c6b` to `84ce99` exposed an invalid Pydantic object crossing the
   worker boundary; `83e785` to `e1a8e3` exposed the authored test's incorrect
   `resolved.proposal_id` access. After scoped production fixes and the owned-test
   correction to `resolved.proposal.proposal_id`, start `5fa04c`, terminal `1de86b`,
   exited 0 with `1 passed, 1 warning in 1.30s`.

The first full storage-module run used session `8163` (start chunk `c34374`). Its
last reliably consumed progress was `...............FF..F.....F....`, after which
it remained active without further output. After recovery and explicit execution-
lane transfer, both this writer's exact-handle poll and root's transferred-lane poll returned
`write_stdin failed: Unknown process id 8163`. Therefore its terminal exit, elapsed
time, complete four tracebacks, and reason for handle loss are **unknown** and are
not inferred from interruption, elapsed time, or partial progress. No newer runtime
handle was known at that checkpoint.

The preliminary production review was then accepted for correction:

- correction handoff SHA-256
  `b95d76bada1a0276bb7ff75d0c137c82f1b2b5198110e21ae6b841e9ceef87ad`;
- production-v1 review SHA-256
  `65fed9e5f4ff1a88a31915e3a55409a10bff016081c011a3055fad81c1d5f60b`.

Its five Important findings remain pending at this checkpoint: exact normalized
fact revalidation, chained clock samples, final minted-token-expiry enforcement,
immutable captured-corruption versus stale-current-authority separation, and
support for valid raw authority generations above `2**53 - 1`. The next released
step is a fresh storage run excluding the two expensive 4,097 overflow nodes to
recover complete tracebacks before any correction edit.

### Recovered storage tracebacks and diagnosed cancellation deadlock

The literal recovery command was:

`.venv/bin/pytest tests/integration/storage/test_owner_approval_views.py -q --tb=short -k 'not candidate_overflow_at_4097 and not cumulative_support_overflow_at_4097'`

- start chunk `3d6b2b`, session `21527`;
- progress reproduced exactly `...............FF..F.....F....` and then stopped in
  source-order node 31,
  `test_cleanup_failure_or_cancellation_never_publishes_a_model[cancel]`;
- source inspection showed the test wrapper awaited its release gate before calling
  the real `AsyncUnitOfWork.__aexit__`; cancellation interrupted that wait, leaving
  transaction ownership unreleased while harness shutdown awaited the same lock;
- root authorized exact-handle cancellation. The first Ctrl-C chunk `a4fa48` kept
  the session live; the second produced terminal chunk `ba8acf`, exit 2;
- result: `4 failed, 26 passed, 2 deselected, 1 warning in 377.72s`, followed by the
  expected pytest `KeyboardInterrupt` summary.

The four recovered failures are concrete fixture/test issues, before the five
production-review corrections:

1. all-five-kind staging, identity enrollment, and the expired/closed action case
   each failed with a real SQLite foreign-key error because the action fixture tried
   to persist an admin-session binding for the child-owned principal/session;
2. consent revocation built a closure whose `closed_at` was later than the frozen
   history snapshot's `observed_at`, so authenticated history correctly rejected
   the impossible chronology.

The first fixture-correction command was:

`.venv/bin/pytest tests/integration/storage/test_owner_approval_views.py::test_actual_staging_projects_all_five_kinds_and_exact_filters_and_cursor tests/integration/storage/test_owner_approval_views.py::test_identity_enrollment_create_and_cancellation_remain_distinct tests/integration/storage/test_owner_approval_views.py::test_expired_closed_and_independent_memory_actions_are_not_folded_incorrectly tests/integration/storage/test_owner_approval_views.py::test_consent_revocation_removes_hint_and_actual_resolver_authority 'tests/integration/storage/test_owner_approval_views.py::test_cleanup_failure_or_cancellation_never_publishes_a_model[cancel]' -q --tb=short`

- start `33cf75`, session `29164`, terminal `11ae7f`, exit 1;
- result: `2 failed, 3 passed, 1 warning in 5.66s`;
- the real conversation-session seed, revocation chronology, and cancellation exit
  repairs passed; remaining failures precisely exposed cross-filter cursor rejection
  raising `PermissionError` and the test closing every action before it could retain
  an independent expired cohort.

After accepting either strict rejection exception and staging the expiry cohort only
after the closure operation, the literal two-node rerun was:

`.venv/bin/pytest tests/integration/storage/test_owner_approval_views.py::test_actual_staging_projects_all_five_kinds_and_exact_filters_and_cursor tests/integration/storage/test_owner_approval_views.py::test_expired_closed_and_independent_memory_actions_are_not_folded_incorrectly -q --tb=short`

- start `9a8922`, session `64793`, terminal `a429ad`, exit 0;
- result: `2 passed, 1 warning in 5.24s`.

The action fixture now distinguishes a real local conversation `sessions` row from
the owner principal's `admin_sessions` row; the prior `_producer` incorrectly reused
`principal.admin_session_id` as a local conversation session identifier. The cancel
fixture drives the real exit in the same owning task, retains the primary
`CancelledError` while attaching any cleanup failure, and requires a bounded fresh
UoW acquisition/rollback after cancellation.

### Five-finding behavioral RED

The literal focused command was:

`.venv/bin/pytest tests/integration/storage/test_owner_approval_views.py -q --tb=short -k 'immutable_captured or large_valid or same_presentation or every_clock or final_sample'`

- start `c5b6a6`, session `78404`, terminal `81c6c8`, exit 1;
- result: `7 failed, 46 deselected, 1 warning in 7.93s`;
- all seven cases reached the intended behavior: immutable operation/target conflict
  and same-rendered fact drift did not fail closed; both immediate-predecessor clock
  reversals and both final handle/cursor expiry equalities published; and valid raw
  child authority generation `2**53 + 1` was rejected by the invented cap.

This is the genuine RED for the five adjudicated production-v1 findings. No source
correction had been applied when it ran.

## Production-v1 corrections, overflow fixtures, HTTP matrix, and final candidate freeze

The production-v1 correction wave first replaced the worker result's authored
computed properties with exact scalar fields because the strict worker boundary
rejects non-schema properties. The literal seven-node selector remained:

`.venv/bin/pytest tests/integration/storage/test_owner_approval_views.py -q --tb=short -k 'immutable_captured or large_valid or same_presentation or every_clock or final_sample'`

- start/session `17919`, terminal `4e0188`, exit 1: the initial correction still
  crossed the worker boundary with the rejected property-bearing result;
- after using exact scalar worker fields, start/session `40515`, terminal `959516`,
  exit 0: `7 passed, 46 deselected, 1 warning in 6.64s`.

The cancellation ownership witness was then rerun literally as:

`.venv/bin/pytest 'tests/integration/storage/test_owner_approval_views.py::test_cleanup_failure_or_cancellation_never_publishes_a_model[cancel]' -q --tb=short`

- start/session `38975`, terminal `eeb005`, exit 0;
- result: `1 passed, 1 warning in 1.07s`.

The broad storage checkpoint excluding both expensive overflow cases was:

`.venv/bin/pytest tests/integration/storage/test_owner_approval_views.py -q --tb=short -k 'not candidate_overflow_at_4097 and not cumulative_support_overflow_at_4097'`

- start/session `90869`, terminal `1645a0`, exit 1;
- result: `1 failed, 50 passed, 2 deselected, 1 warning in 32.58s`;
- the sole failure used `"A" * 44`, which is an invalid MAC shape and therefore
  failed schema validation before the fixture's intended later corrupted-row
  boundary. After correcting the fixture shape, the literal focused node
  `tests/integration/storage/test_owner_approval_views.py::test_corruption_beyond_first_page_and_candidate_overflow_fail_whole_read`
  ran start/session `91548`, terminal `2ee2b3`, exit 0, `1 passed in 1.32s`.

The candidate-overflow node was exercised through two diagnosed fixture failures:
start/session `80464`, terminal `dbd37c`, exit 1 because the fixture attempted to
seed an action session while the reader UoW owned the transaction lock; and
start/session `81916`, terminal `637c4b`, exit 1 because the row copier named an
obsolete `version` column. After moving all setup before the reader UoW and copying
the actual persisted columns, the literal command

`.venv/bin/pytest tests/integration/storage/test_owner_approval_views.py::test_candidate_overflow_at_4097_fails_before_support_loading -q --tb=short`

ran start/session `75580`, terminal `4d9f8b`, exit 0, with `1 passed, 1 warning in
4.62s`. The final frozen test derives its filler count from the genuine baseline,
asserts exactly 4,097 projected candidates, observes completion of the real bounded
evidence-data load, and requires failure before history support selection or support
loading. Those final assertion bytes await the full nine-module gate below.

The cumulative-support node uses the actual signed producer, evidence attachment,
and production `stage_in_uow` in bounded batches on one real UoW. Its literal command
was:

`.venv/bin/pytest tests/integration/storage/test_owner_approval_views.py::test_cumulative_support_overflow_at_4097_uses_actual_signed_producers -q --tb=short`

- start/session `16922`, terminal `be5fe9`, exit 0;
- result: `1 passed, 1 warning in 212.06s`.

The final frozen assertion also proves the stage-one snapshot contains exactly
4,096 evidence rows before the first selected support row crosses the total bound;
that final assertion byte is covered by the full gate below rather than claimed from
the earlier focused run.

The concrete runtime-binding node was run literally as:

`.venv/bin/pytest tests/integration/storage/test_owner_read_runtime.py::test_owner_mutation_runtime_exposes_real_reads_and_http_routes -q --tb=short`

- start/session `44097`, terminal `871891`, exit 0;
- result: `1 passed, 1 warning in 12.48s`.

The complete signed HTTP module used this retained literal command for the initial
and final complete-module runs:

`.venv/bin/pytest tests/integration/test_owner_approval_http.py -q --tb=short`

- start/session `79235`, terminal `37d167`, exit 1: `7 failed, 4 passed, 1 warning
  in 20.41s`. Literal tracebacks showed an invalid short owner label rejected by the
  real profile loader, a non-existent conversation-session FK in the local action
  fixture, a stale child step-up sign counter after actual HTTP login, a corrupt MAC
  string rejected by schema before the reader, and an obsolete overflow-copy column.
- an intermediate selected-node command was not retained after context compaction;
  its start/session `75732`, terminal `61cea5`, exited 1 with
  `6 failed, 1 passed, 4 deselected, 1 warning in 10.04s`. Query-bearing DPoP proofs
  had signed the path without the exact query, producing 401, and public timestamps
  used a different RFC 3339 spelling from SQL storage values.
- a second intermediate selected-node command was likewise not retained; its
  start/session `16752`, terminal `ab7585`, exited 1 with
  `2 failed, 5 passed, 4 deselected, 1 warning in 15.98s`; the only remaining errors
  parsed public RFC 3339 timestamps with the SQL-storage parser.
- the exact two-node selector command was not retained; its start/session `15343`,
  terminal `447bc9`, exited 0 with `2 passed, 1 warning in 5.64s`.
- the final complete module ran start/session `77519`, terminal `c19a7e`, exit 0,
  `11 passed, 1 warning in 13.27s`.

The missing intermediate selector strings are disclosed rather than reconstructed.
They are diagnostic history, not final acceptance evidence; the retained full-module
command at `77519` and the final nine-module command below cover their corrected
bytes.

The subsequent production-v2 finding established that a raw SQLite
`guardian_generation > 2**53 - 1` is valid stored metadata but cannot be supplied to
the consent contract. The literal focused command was:

`.venv/bin/pytest tests/integration/storage/test_owner_approval_views.py::test_large_raw_guardian_generation_is_ordinary_without_consent_hint -q --tb=short`

- RED start/session `81490`, terminal `2b9487`, exit 1: the invented numeric cap
  rejected the valid raw profile metadata during profile-fact preflight, before the
  consent boundary;
- GREEN start/session `50037`, terminal `10f9a7`, exit 0: `1 passed, 1 warning in
  2.53s`, returning ordinary authenticated history with unavailable consent before
  crossing that boundary.

### Final-candidate static gates and exact 12-path freeze

The first exact-12 static pass found only `B010` in the storage fixture and import
ordering in the composition unit test (Ruff handle/chunk `eb815d`, exit 1), while
format-check handle/chunk `510600` exited 1 for the two new integration modules.
After scoped correction and format handle/chunk `a47639` (exit 0), exact-12 Ruff
check handle/chunk `774c14` and format-check `b9eb15` both exited 0.

Strict production typing used the literal command:

`.venv/bin/mypy --strict apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_views.py apps/core/src/tuntun_core/bootstrap/owner_read_views.py apps/core/src/tuntun_core/bootstrap/owner_mutations.py`

- `cc91e4` to terminal `55358`, exit 1, found four exact typing defects;
- `b652ff` to terminal `34111`, exit 1, retained one literal narrowing defect;
- `f7f334` to terminal `79524`, exit 0: `Success: no issues found in 3 source files`
  plus exact existing note
  `pyproject.toml: note: unused section(s): module = ['LocalAuthentication']`.

The final-candidate exact-12 checks before the long gate were:

1. `.venv/bin/ruff check apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_views.py tests/integration/storage/test_owner_approval_views.py tests/integration/test_owner_approval_http.py apps/core/src/tuntun_core/bootstrap/owner_read_views.py apps/core/src/tuntun_core/bootstrap/owner_mutations.py tests/unit/api/test_owner_read_composition.py tests/integration/storage/test_owner_read_runtime.py tests/integration/test_owner_overview_http.py tests/integration/test_owner_offline_http.py tests/integration/test_owner_privacy_http.py tests/integration/test_owner_reachy_access_http.py tests/integration/api/test_owner_app_composition.py`
   — handle/chunk `a02d75`, exit 0, `All checks passed!`.
2. `.venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_views.py tests/integration/storage/test_owner_approval_views.py tests/integration/test_owner_approval_http.py apps/core/src/tuntun_core/bootstrap/owner_read_views.py apps/core/src/tuntun_core/bootstrap/owner_mutations.py tests/unit/api/test_owner_read_composition.py tests/integration/storage/test_owner_read_runtime.py tests/integration/test_owner_overview_http.py tests/integration/test_owner_offline_http.py tests/integration/test_owner_privacy_http.py tests/integration/test_owner_reachy_access_http.py tests/integration/api/test_owner_app_composition.py`
   — handle/chunk `1f2867`, exit 0, `12 files already formatted`.

Frozen SHA-256 values are:

- `63b00a84c8548df7b25f1bef03796c67987ff1f93e9269a69445a877dcc0e473`
  `apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_views.py`;
- `53410578ccb842d43fdd29a5027c85102826710b3e2b302af1feffbff399f041`
  `tests/integration/storage/test_owner_approval_views.py`;
- `04ade1f547c6a957055479aae97c1b5c3ec57e9b925340599b30e85d2a73a081`
  `tests/integration/test_owner_approval_http.py`;
- `b2edeff899ab2f7fc2d810426d90912aaefef91f58002871d6eaa55b46a68d20`
  `apps/core/src/tuntun_core/bootstrap/owner_read_views.py`;
- `d6fd3a10065a8117e3f495a7cff6daa7c366cb3df41211527de3b745ed66144c`
  `apps/core/src/tuntun_core/bootstrap/owner_mutations.py`;
- `1bb8542eab38f1bc4e360845e55e51908dc4389d3be01cd68e1b06e0fbfd49a1`
  `tests/unit/api/test_owner_read_composition.py`;
- `e444792a20aa3137e4cff46008c51f136057afc597011ae2cf3f261eb5697a04`
  `tests/integration/storage/test_owner_read_runtime.py`;
- `fdb0b7cf6b1521c01068bb04607f51c84826131f47a7f584dc09e61a575ac622`
  `tests/integration/test_owner_overview_http.py`;
- `62469d1bc25c5d0d0b749e4ac6b7b53a46adaf848120ac96238de308fe1930c6`
  `tests/integration/test_owner_offline_http.py`;
- `63f032aea1ddb662b32349d7f7c161dfbb5b9ed4d46ba3949258fd069f5ff8fe`
  `tests/integration/test_owner_privacy_http.py`;
- `95bb52c610885370985c1dedf3c9d081154e56fbbb393eafdcd9eab2c357b61f`
  `tests/integration/test_owner_reachy_access_http.py`;
- read/run-only app-composition remains
  `b72f507840c5e064680081990f83a0de0ee1b3fa86569620fe1339ea3d64a50b`
  at `tests/integration/api/test_owner_app_composition.py`.

### Literal nine-module acceptance gate

The frozen exact-12 candidate was consumed by:

`.venv/bin/pytest tests/integration/storage/test_owner_approval_views.py tests/integration/test_owner_approval_http.py tests/unit/api/test_owner_read_composition.py tests/integration/storage/test_owner_read_runtime.py tests/integration/api/test_owner_app_composition.py tests/integration/test_owner_overview_http.py tests/integration/test_owner_privacy_http.py tests/integration/test_owner_offline_http.py tests/integration/test_owner_reachy_access_http.py -q --tb=short`

- start chunk `f409ba`, exact session `45109`, terminal chunk `2df41d`, exit 0;
- result: `265 passed, 1 warning in 318.57s (0:05:18)`;
- exact warning: `.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17`
  emitted `LangChainPendingDeprecationWarning: The default value of
  allowed_objects will change in a future version. Pass an explicit value (e.g.,
  allowed_objects='messages' or allowed_objects='core') to suppress this warning.`

All 12 source/test bytes remained frozen for the entire consuming run. Post-gate
hash confirmation and final static rechecks follow; this runtime result alone is not
a whole-project or installed-artifact acceptance claim.

### Post-gate byte confirmation, final statics, and caller inventory

The post-gate `shasum -a 256` command over the exact 12 paths reproduced every
pre-gate digest above exactly, including the read/run-only app-composition digest
`b72f507840c5e064680081990f83a0de0ee1b3fa86569620fe1339ea3d64a50b`.
No source or test byte changed during or after session `45109`.

Final read-only checks, launched before root's later request not to repeat unchanged
statics, were:

1. `.venv/bin/ruff check apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_views.py tests/integration/storage/test_owner_approval_views.py tests/integration/test_owner_approval_http.py apps/core/src/tuntun_core/bootstrap/owner_read_views.py apps/core/src/tuntun_core/bootstrap/owner_mutations.py tests/unit/api/test_owner_read_composition.py tests/integration/storage/test_owner_read_runtime.py tests/integration/test_owner_overview_http.py tests/integration/test_owner_offline_http.py tests/integration/test_owner_privacy_http.py tests/integration/test_owner_reachy_access_http.py tests/integration/api/test_owner_app_composition.py`
   — handle/chunk `1e03df`, exit 0, `All checks passed!`.
2. `.venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_views.py tests/integration/storage/test_owner_approval_views.py tests/integration/test_owner_approval_http.py apps/core/src/tuntun_core/bootstrap/owner_read_views.py apps/core/src/tuntun_core/bootstrap/owner_mutations.py tests/unit/api/test_owner_read_composition.py tests/integration/storage/test_owner_read_runtime.py tests/integration/test_owner_overview_http.py tests/integration/test_owner_offline_http.py tests/integration/test_owner_privacy_http.py tests/integration/test_owner_reachy_access_http.py tests/integration/api/test_owner_app_composition.py`
   — handle/chunk `81dbc1`, exit 0, `12 files already formatted`.
3. `.venv/bin/mypy --strict apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_views.py apps/core/src/tuntun_core/bootstrap/owner_read_views.py apps/core/src/tuntun_core/bootstrap/owner_mutations.py`
   — start/session `edabe1`/`15463`, terminal `c723b7`, exit 0; exact output
   `pyproject.toml: note: unused section(s): module = ['LocalAuthentication']` and
   `Success: no issues found in 3 source files`.

The strict-mypy-only source delta from reader SHA `59f96d69...` to final
`63b00a84...` imports and uses the existing `ConsentHealth` literal type, removes
two redundant casts, and captures the already-validated non-optional guardian ID
before the async callback. This statement describes the typing/narrowing delta; it
does not infer additional behavior beyond the covering test evidence.

Complete caller/composition inventory for the mandatory
`approval_history_keys: ApprovalHistoryVerificationKeys` argument:

- production `build_owner_profile_mutation_runtime` constructs it from the installed
  `keys.action_parameters` object and passes it to `build_owner_read_ports`;
- the composition unit test supplies the exact installed object and proves copied or
  foreign material fails before source construction;
- the actual owner-read runtime fixture supplies the installed object, asserts the
  approval reader and locator ciphers use that slot but remain separate objects, and
  exercises a healthy empty approval read;
- direct caller `tests/integration/test_owner_overview_http.py` supplies
  `ApprovalHistoryVerificationKeys(keys.action_parameters)`;
- direct caller `tests/integration/test_owner_offline_http.py` supplies the same
  mandatory exact-key construction;
- direct caller `tests/integration/test_owner_privacy_http.py` supplies the same
  mandatory exact-key construction;
- direct caller `tests/integration/test_owner_reachy_access_http.py` supplies the
  same mandatory exact-key construction;
- read/run-only `tests/integration/api/test_owner_app_composition.py` does not
  construct the production reader and remains byte-identical.

The sole Python/SQL execution lane was explicitly released to root after terminal
session `15463`; this author has no live runtime or static handles. Exact-12
source/test bytes remain frozen. Root's independent review and broader covering
gates remain outside this author's completion authority.
