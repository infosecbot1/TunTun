# Installation ownership Task 1 report

## ROOT fresh verification after compatibility correction

ROOT owns ALL runtime; implementer is terminal. On the corrected 15-path source,
ROOT repeated the exact finite gate with `.venv/bin/python -m pytest -p
no:cacheprovider` and the eight test targets listed below, no TMPDIR override:
48cc5b exit0, **451 passed, 1 inherited LangChain warning, 30.76s**. Session73696
is terminal. ROOT earlier new-test-only gate848be5 exit0:29passed1warning3.17s,
session52024 terminal. Ruff check68640b and format-checkea7eff pass13Pythonpaths.
Seven accepted async/browser repair hashes remain unchanged (f01a2f). No installed,
native-authentication, device/VPN or Git operation. Independent review follows;
these passing gates are not connected continuity or Phase1 completion.

Status: DONE_WITH_CONCERNS

This report covers only the frozen Task 1 durable witness store, SQL projection,
migration, shared contracts, and Appendix E packaging/head regressions. It does
not claim connected installation continuity or Phase 1 completion.

## Implementation

- Added strict immutable ownership contracts and canonical serialization.
- Added the process-shared nonblocking `flock` witness store, immutable records,
  durable first-fence publication, cleanup failure preservation, and independent
  signing-domain helpers.
- Added SQL ownership projection reader and same-transaction genesis, closure,
  exact-genesis, and missing-schema refusal helpers.
- Added migration `0024_installation_ownership` with an unavailable-only default,
  immutable transition triggers, and forbidden downgrade.
- Added SQLAlchemy metadata and explicit wheel migration packaging.
- Updated current-head, migration graph, timer, package smoke, and targeted
  historical fixture assertions. The owner-action historical fixture adjustment
  was the bounded source-audit supplement authorized by ROOT. The search-status
  file was accidentally edited while adapting the finite gate; ROOT later
  authorized a bounded compatibility correction restoring its historical head
  contract and retaining only the current-head assertion needed by the gate.
  No connected continuity claim is made.

## Exact changed paths

Production/new:

- `apps/core/src/tuntun_core/services/identity/installation_ownership.py`
- `apps/core/src/tuntun_core/deploy/ownership_store.py`
- `apps/core/src/tuntun_core/adapters/sqlcipher/installation_ownership.py`
- `apps/core/migrations/versions/0024_installation_ownership.py`

Production/metadata:

- `apps/core/src/tuntun_core/adapters/sqlcipher/models.py`
- `apps/core/pyproject.toml`
- `Makefile`

Tests:

- `tests/unit/deploy/test_ownership_store.py`
- `tests/integration/storage/test_installation_ownership.py`
- `tests/integration/storage/test_migrations.py`
- `tests/integration/timers/test_timer_migration.py`
- `tests/integration/deploy/test_core_macos_lifecycle.py`
- `tests/unit/test_package_smoke.py`
- `tests/integration/search/test_search_status_schema.py` (ROOT-authorized bounded compatibility correction)
- `tests/integration/storage/test_owner_action_sessions.py` (authorized current-head/historical fixture alignment)

## TDD evidence

RED:

` .venv/bin/python -m pytest -q tests/unit/deploy/test_ownership_store.py tests/integration/storage/test_installation_ownership.py --tb=short`

Exited 2 during collection with the expected absent `ownership_store` import and
absent SQL ownership adapter module.

GREEN slices:

- `.venv/bin/python -m pytest -q tests/unit/deploy/test_ownership_store.py --tb=short` — exit 0, 17 passed, 1 warning.
- `TMPDIR=/private/tmp/tuntun-task1-pytest .venv/bin/python -m pytest -p no:cacheprovider -q tests/integration/storage/test_installation_ownership.py --tb=short` — exit 0, 12 passed, 1 warning.

Finite Task 1 gate:

`TMPDIR=/private/tmp/tuntun-task1-pytest .venv/bin/python -m pytest -p no:cacheprovider -q tests/unit/deploy/test_ownership_store.py tests/integration/storage/test_installation_ownership.py tests/integration/storage/test_migrations.py tests/integration/timers/test_timer_migration.py tests/integration/search/test_search_status_schema.py tests/unit/test_package_smoke.py tests/integration/deploy/test_core_macos_lifecycle.py::test_storage_migration_graph_accepts_packaged_current_authoritative_head tests/integration/storage/test_owner_action_sessions.py --tb=short`

Exited 0: 451 passed, 1 warning, 25.73s.

The cache provider was disabled because the host filesystem reported 458 MiB
free and the initial run hit `OSError: [Errno 28] No space left on device` while
pytest wrote its cache. The tests themselves use only temporary offline
synthetic databases and in-memory cryptographic keys.

## Static checks

- Ruff check on all changed Python paths — exit 0, all checks passed.
- Ruff format check on all changed Python paths — exit 0, 13 files already formatted.
- Strict mypy command from the brief on the three production modules — exit 0,
  no issues found; mypy emitted only the existing unused macOS module note.

## Self-review

- Fixed names are closed to `intent.json`, `ready.json`, and `closed.json`; lock
  and temporary cleanup cannot remove permanent records.
- Publication requires private regular single-link files, descriptor identity
  revalidation, fsync, and readback confirmation. Existing fences win forever;
  malformed/unsafe named closure records deny open state but cannot acknowledge a
  valid fence.
- Signature helpers never open SQL and bind both domain and target public key.
- SQL helpers admit no positive genesis from generic migration state, reject a
  missing ownership table (including closure calls), use one caller transaction,
  and preserve the first terminal closure.
- Generic migration inserts only `(unavailable, revision=0, no scope)`.
- No native authentication, Keychain, network, listener, clock/settings,
  install/download, robot/VPN, package-smoke target, Git write, or commit was
  used. No command was left live.

## Concerns and handback

Concern: host disk pressure caused one initial pytest cache-write failure; the
finite gate was rerun successfully with pytest cache disabled. The existing
single LangGraph deprecation warning remains. The search-status and owner-action
changes are limited to the ROOT-authorized compatibility correction.

ALL runtime is terminal and explicitly handed back to ROOT. No shell session,
server, listener, browser, or background process remains from this task. ROOT may
perform any final independent review and repository-level gate. This foundation
does not authorize or claim Tasks 2–6, connected continuity, or Phase 1.

## Review correction: ownership-store durability barriers (2026-09-24)

Status: `DONE_WITH_CONCERNS`; this is only the finite Task 1 review correction.
ROOT fresh gates and independent re-review remain required. It does not mark the
foundation accepted and does not claim connected continuity or Phase 1.

### Source custody and implementation

Relative to `installation-ownership-task-1-fix-before`, this correction changed
exactly the three authorized source/test paths:

- `apps/core/src/tuntun_core/deploy/ownership_store.py`
- `tests/unit/deploy/test_ownership_store.py`
- `tests/integration/storage/test_migrations.py`

This report was appended as separately authorized. No other path was edited.

The store now opens and positively revalidates the already-existing database
directory before creating `ownership-continuity`, holds its trusted descriptor
through lock admission, fsyncs that actual containing directory, and revalidates
both directory paths before yielding. A missing database parent is rejected and
is not created. Every acquisition repeats the containing-directory barrier, so a
failed first publication can be healed by a later acquisition before any receipt.

Matching immutable records now fsync the witness directory before `publish`
returns, and `require_fenced` fsyncs it after validating canonical fence bytes and
before returning the fence. A post-link fsync failure therefore leaves the
permanent single-link record in place but cannot be acknowledged by `fence`,
`require_fenced`, or identical `publish` while the barrier still fails. Recovery
acknowledges the original record without replacement. Cleanup order and primary
exception identity remain unchanged. The migration graph test again asserts
`0023_search_status_lifecycle -> 0022_owner_approval_evidence` alongside 0024.

### TDD and verification evidence

All commands used the existing `.venv`; pytest always used
`-p no:cacheprovider`. Every command was synchronous, returned terminally, and
allocated no persistent session ID. The recorded execution chunk IDs are included
below.

Worktree/isolation check (read-only Git), chunk `6f405a`, exit 0:

```text
git rev-parse --git-dir
git rev-parse --git-common-dir
git branch --show-current
git rev-parse --show-superproject-working-tree

/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.git/worktrees/live-cloud-production-composition
/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.git
feat/live-cloud-production-composition
```

Pre-edit focused baseline, chunk `ee4463`, exit 0:

```text
.venv/bin/python -m pytest -p no:cacheprovider -q \
  tests/unit/deploy/test_ownership_store.py \
  tests/integration/storage/test_migrations.py::test_release_migration_graph_has_single_search_status_lifecycle_head \
  --tb=short

18 passed, 1 warning in 0.38s
```

Focused RED after adding the five real-filesystem regressions, chunk `5e76d5`,
exit 1:

```text
.venv/bin/python -m pytest -p no:cacheprovider -q \
  tests/unit/deploy/test_ownership_store.py::test_store_requires_existing_database_directory \
  tests/unit/deploy/test_ownership_store.py::test_first_fence_syncs_containing_database_directory \
  tests/unit/deploy/test_ownership_store.py::test_containing_directory_fsync_failure_prevents_admission_and_publication \
  tests/unit/deploy/test_ownership_store.py::test_post_link_fsync_failure_requires_same_context_fence_retry \
  tests/unit/deploy/test_ownership_store.py::test_identical_record_retries_directory_barrier_after_post_link_failure \
  --tb=short

FFFFF [100%]
FAILED ...test_store_requires_existing_database_directory - missing database directory was admitted
FAILED ...test_first_fence_syncs_containing_database_directory - containing identity absent from fsync calls
FAILED ...test_containing_directory_fsync_failure_prevents_admission_and_publication - DID NOT RAISE OSError
FAILED ...test_post_link_fsync_failure_requires_same_context_fence_retry - DID NOT RAISE OSError
FAILED ...test_identical_record_retries_directory_barrier_after_post_link_failure - DID NOT RAISE OSError
5 failed, 1 warning in 0.28s
```

Focused GREEN using the identical command, chunk `9580cf`, exit 0:

```text
..... [100%]
5 passed, 1 warning in 0.17s
```

The first complete covering gate, chunk `179438`, exited 0 with `133 passed, 1
warning in 15.44s`. Ruff then correctly rejected two `SIM117` nested test
contexts and one store line-wrap mismatch, chunk `c1ab59`, exit 1. Those three
mechanical issues were corrected with no behavior change.

Fresh final covering gate, chunk `8a4cc6`, exit 0:

```text
.venv/bin/python -m pytest -p no:cacheprovider -q \
  tests/unit/deploy/test_ownership_store.py \
  tests/integration/storage/test_installation_ownership.py \
  tests/integration/storage/test_migrations.py \
  --tb=short

133 passed, 1 warning in 15.31s
```

Fresh static gates:

```text
.venv/bin/python -m ruff check \
  apps/core/src/tuntun_core/deploy/ownership_store.py \
  tests/unit/deploy/test_ownership_store.py \
  tests/integration/storage/test_migrations.py
# chunk efb03c, exit 0: All checks passed!

.venv/bin/python -m ruff format --check \
  apps/core/src/tuntun_core/deploy/ownership_store.py \
  tests/unit/deploy/test_ownership_store.py \
  tests/integration/storage/test_migrations.py
# chunk 994592, exit 0: 3 files already formatted

env MYPYPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src \
  .venv/bin/python -m mypy --strict --no-incremental --cache-dir=/dev/null \
  apps/core/src/tuntun_core/deploy/ownership_store.py
# chunk eaf071, exit 0: Success: no issues found in 1 source file
```

The one pytest warning remains the inherited LangGraph
`LangChainPendingDeprecationWarning` already recorded by the original task; no
scope expansion was made for it. Mypy emitted only its existing unused macOS
module-section note.

### Self-review, concerns, and handback

The new tests use only temporary real paths and descriptors. Their fsync wrappers
preserve and call the original `os.fsync` except at the exact injected descriptor
identity. They prove containing-directory identity, no admission/publication on
its failed barrier, repeated same-context refusal after post-link failure,
permanent marker preservation, exact primary exception identity, and immutable
first-operation/record recovery. No success receipt, sleep, production reset
helper, native authorization, Keychain, installed database, clock/settings,
network/listener, provider, browser, robot/VPN, install/download/sync, Git write,
commit, merge, push, or destructive action was used.

Concern: only the inherited LangGraph warning remains. ROOT fresh verification
and independent re-review are still pending.

ALL runtime for this correction is terminal and explicitly handed back to ROOT.
No command session, shell, server, listener, browser, or background process
remains live from this task.
