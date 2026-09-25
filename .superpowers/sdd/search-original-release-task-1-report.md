# Task 1: Native original full-release observation

Date: 2026-09-23

## Result

Implemented the adopted native prerequisite without changing transaction behavior:

- Added runtime-checkable `AsyncUnitOfWorkReleaseSource` with one read-only bool property, `terminal_release_complete`.
- Exposed the existing `AsyncUnitOfWork._terminal_release_complete` bit through a getter-only property.
- Did not add state, alter outcome fields/states/None behavior, extend existing write/outcome protocols, or change commit/rollback/cleanup ordering.
- Added real native regression coverage for preallocation, lock cancellation, actual failed BEGIN, partial entry, retained source/owner failures, successful terminal states, and ambiguous `unknown` outcomes.
- Search source files were not changed. Full Phase 1 and atomic search removal remain open.

## Owned files changed

1. `apps/core/src/tuntun_core/services/transactions/protocols.py`
2. `apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py`
3. `tests/integration/storage/test_transaction_outcomes.py`
4. `tests/integration/storage/test_async_transactions.py`

Evidence artifacts added:

- `.superpowers/sdd/search-original-release-task-1.diff`
- `.superpowers/sdd/search-original-release-task-1-report.md`

## TDD evidence

### RED

Exact command, before either production declaration:

```sh
.venv/bin/pytest -q tests/integration/storage/test_transaction_outcomes.py tests/integration/storage/test_async_transactions.py::test_entry_failure_retains_live_writer_when_cleanup_cannot_close --tb=short -m 'not live_cloud and not reachy_hardware'
```

Terminal result: exit 1; `16 failed, 27 passed, 1 warning in 15.50s`.

All failures were caused by the missing observer: helper assertions saw `None` instead of an exact bool, and the partial-entry test received `AttributeError`. One ambiguous-driver cancellation node waited for its gate because its worker had already stopped at the same missing-observer assertion. After root review, the test was adjusted so its initial missing-observer assertion runs directly on the test task before worker creation, with early cleanup. The two declarations had already been added, so that improved RED shape was not recreated retrospectively.

### GREEN

The same exact selected command after the two production declarations and the installed-native test seam adjustment:

```text
43 passed, 1 warning in 5.26s
```

Fresh final repetition after all four-file edits:

```text
43 passed, 1 warning in 5.31s
```

The warning in every pytest run is the inherited `LangChainPendingDeprecationWarning` from `langgraph/checkpoint/base/__init__.py:17`; it was recorded and not suppressed.

## Test-only installed-native seam adjustment

The initially proposed `engine_connect` listener did not reach `BEGIN IMMEDIATE` on this installed SQLCipher configuration: opening each SQLCipher connection performs `PRAGMA journal_mode=WAL`, which itself contended after the holder owned the writer lock. The test now:

1. Opens a real SQLAlchemy/SQLCipher contender connection before the holder.
2. Sets that real connection's DBAPI busy timeout to zero.
3. Starts a real native `UnitOfWork` holder and acquires the real writer reservation.
4. Returns the preopened real contender from the same real engine to the newly constructed native `UnitOfWork`.
5. Lets native `UnitOfWork.__enter__` execute the actual failing `BEGIN IMMEDIATE`.

Evidence asserts `OperationalError.statement == "BEGIN IMMEDIATE"`, a real non-nil `not_started` identity, native connection closure, the holder remaining active, and complete async release. No fake lock, fake connection, fabricated positive outcome, or cross-task recovery was introduced.

## Final runtime gates

Selected native gate:

```sh
.venv/bin/pytest -q tests/integration/storage/test_transaction_outcomes.py tests/integration/storage/test_async_transactions.py::test_entry_failure_retains_live_writer_when_cleanup_cannot_close --tb=short -m 'not live_cloud and not reachy_hardware'
```

Result: `43 passed, 1 warning in 5.31s`.

Full affected native pair:

```sh
.venv/bin/pytest -q tests/integration/storage/test_transaction_outcomes.py tests/integration/storage/test_async_transactions.py --tb=short -m 'not live_cloud and not reachy_hardware'
```

Result: `190 passed, 1 warning in 34.93s`.

Selected consumer regression:

```sh
.venv/bin/pytest -q tests/integration/search/test_search_status_bridge_transactions.py tests/integration/search/test_search_status_route_shell.py tests/integration/search/test_search_unsent_budget_proof.py --tb=short -m 'not live_cloud and not reachy_hardware'
```

Result: exit 0; `117 passed, 1 warning in 53.06s`.

No draft module was imported or collected. All pytest handles were polled to terminal output; none remains live.

## Final static gates

```sh
.venv/bin/ruff check apps/core/src/tuntun_core/services/transactions/protocols.py apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py tests/integration/storage/test_transaction_outcomes.py tests/integration/storage/test_async_transactions.py
```

Result: exit 0; `All checks passed!`

```sh
.venv/bin/ruff format --check apps/core/src/tuntun_core/services/transactions/protocols.py apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py tests/integration/storage/test_transaction_outcomes.py tests/integration/storage/test_async_transactions.py
```

Result: exit 0; `4 files already formatted`.

```sh
MYPYPATH=apps/core/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src .venv/bin/mypy --follow-imports=silent apps/core/src/tuntun_core/services/transactions/protocols.py apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py
```

Result: exit 0; `Success: no issues found in 2 source files`. Mypy also printed the existing pyproject note about unused `LocalAuthentication`, `Quartz`, and `Security` module sections.

## SHA-256 evidence

Before copies:

```text
58b4dec526db40eee402939b82fdaed20e0e84981872b9726fc7f70776872518  protocols.py
8952782d5d847b85bd75a5c21b906807bd10419750257cf799f8b5c0dc9cc700  async_unit_of_work.py
06be2a7114996b235daca5523601ce3c6848861ea68b669689508b7a7853bd97  test_transaction_outcomes.py
7da03a77a125234eddd12feca526133924086f26e698ba88d8e2e7d6b4edf60f  test_async_transactions.py
```

Final owned files:

```text
02bf5aaf2c7bf7c124ddfed6c69ad2e2abb41f0df0277f56d26b4bb4cd6708cd  apps/core/src/tuntun_core/services/transactions/protocols.py
b1f5416311cb6ad90e257a4e41083f33db658b43ca71ee62de95c79de461ca5b  apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py
89f66d3470b0c1b121760d6b9e991b9f570a18e8e8f797c8d37ac058b01ca35e  tests/integration/storage/test_transaction_outcomes.py
a505dd76741fdcd27672260f23fecc91850c21a060cc63eabe716947371b8a48  tests/integration/storage/test_async_transactions.py
```

Before-relative four-file delta:

```text
3f1cbed635ada9883bf9fb7742c73819d1a016691963c5d33e8bd112d656b5d5  .superpowers/sdd/search-original-release-task-1.diff
```

The report's own final hash is recorded in the terminal handback because a file cannot contain its own stable SHA-256.

## Self-review

- The separate release observer is read-only, runtime-checkable, and absent from `UnitOfWorkProtocol`, `AsyncUnitOfWorkProtocol`, and `TransactionOutcomeSource`.
- Close-before-entry remains outcome `None`, becomes fully released only after native cleanup, is idempotent, and still rejects late entry.
- Lock-wait cancellation releases only the pending original and leaves the holder's real writer lock/authority intact.
- Claim failure, constructor failure, source-release failure, entered owner/source-release failure, SQL close failure, and partial-entry failure retain original-task recovery rules and reject foreign cleanup.
- A real failed `BEGIN IMMEDIATE` retains the native `not_started` identity and complete release; a successful BEGIN followed by cleanup failure retains `active` until the original task rolls back and closes.
- Full release `True` with SQL outcome `unknown` stays `unknown`; release completion is not commit proof, rollback proof, or replacement write authority.
- Existing `_terminal_release_complete` write timing is untouched: it remains last, after SQL closure, owner/lock release, source release, outcome completion, and task-owner clearance.

## Handback

No Git write, commit, install, sync, download, network, Keychain, provider, native capture, Reachy, VPN, or real-system operation was performed. All unrelated dirty bytes were preserved. Source and runtime ownership are returned together; there are no live handles.
