# Owner memory readers Task 3 report

Status: `IMPLEMENTED_GREEN_AWAITING_INDEPENDENT_V2_REVIEW`

## Scope and ownership

Implemented the Task 3 scalar snapshot/pending boundary in:

- `apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_snapshots.py`
- `tests/integration/storage/test_owner_memory_snapshots.py`

After the source-proven captured-source-retention failure, root explicitly expanded
Task 3 ownership for the canonical repository correction to:

- `apps/core/src/tuntun_core/adapters/sqlcipher/action_repositories.py`
- `tests/integration/actions/test_action_repository.py`

The existing dirty `admin_session_id` insertion work in `action_repositories.py`
predated this task and was preserved. No Task 1, Task 2, Task 4, or frozen Task 5
file was edited. No Git write, dependency install, network call, listener, browser,
live service, or installed/home data was used.

Independent v1 review reopened only `owner_memory_snapshots.py`, its integration
test, and this report for one Important correction. The two action repository files
remained byte-identical to their accepted v1 hashes.

## Delivered behavior

- Body-free memory candidates select exactly `(memory_id, created_at)` in strict
  `(created_at, memory_id)` order, with 128-row keyset batches, exact household and
  active/unrevoked/nondeleted subject scope, and only stable safe SQL filters.
- Pending `memory_proposals` use bounded 128-row `proposal_id` keyset batches and
  exact nine-scalar projections. Exact target subject/record/version, pending
  replace/delete, creation/expiry equality, and future-start boundaries are
  validated without reading content, reason, commitments, or receipts.
- Direct deletes select IDs in bounded batches, then use the injected canonical
  `ActionProposalService.reload_validated_in_uow` on the original real UoW. The
  authenticated draft target is distinct from the indexed actor and is checked
  against the exact memory metadata. Indexed/envelope contradictions propagate.
- Counts are distinct across the memory-proposal and action-proposal namespaces;
  the same UUID in both namespaces counts twice. The exact 64 limit is returned,
  and the 65th qualifying item fails rather than saturating or substituting zero.
- `MemoryPendingFacts` is frozen and strictly validates exact booleans, integer
  range, erasure/count consistency, and UTC transition times.
- `SqlActionProposalRepository.lock` now keeps its existing query, registered
  facade, missing-ID behavior, `_proposal_from_row` validator, and service-level
  authentication while transporting only bounded `bytes | None` across
  `run_sync`. Its tagged ASCII JSON codec is closed to null/string/integer/bytes,
  rejects bool and unexpected objects, enforces unique string keys, validates
  canonical base64 and a 1,000,000-byte maximum, and never deserializes objects.
  `find_scope_locked`, retention limits, allowlists, transaction lifecycle, and
  authentication policy are unchanged.

## TDD evidence

Initial snapshot RED:

```text
.venv/bin/pytest tests/integration/storage/test_owner_memory_snapshots.py -q
7 failed, 1 warning in 8.23s
```

All seven failures were the intended
`ModuleNotFoundError: tuntun_core.adapters.sqlcipher.owner_memory_snapshots` after
valid fixture setup. The real P256 writer path and authentic encrypted direct-action
staging had already succeeded, including the 129 stale plus qualifying-action setup;
this was not a fixture/authentication failure.

The first implementation exposed a second meaningful RED in the authentic
no-raw-cap test and was independently reduced to the registered repository:

```text
.venv/bin/pytest tests/integration/actions/test_action_repository.py::test_action_proposal_repository_repeated_locks_use_registered_scalar_handoff -q
1 failed, 1 warning in 1.03s
```

The exact failure was
`_RejectedDeferredResult: unit-of-work operations must return a synchronous data value; captured source retention bound exceeded`
from `AsyncUnitOfWork._adopt_result_envelope` during the 130th-class repeated lock
sequence. The retained limits were not raised, reset, bypassed, or weakened.

An experimental Task3-local repository/UoW shim demonstrated the scalar transport
mechanism, but it was discarded before freeze because its cast hid an incomplete
protocol and coupled memory snapshots to the private action-row parser. The final
implementation moves only strict bounded row transport into the registered
`SqlActionProposalRepository.lock`; `owner_memory_snapshots.py` contains no shim or
private action-repository import.

Focused GREEN evidence:

```text
.venv/bin/pytest tests/integration/actions/test_action_repository.py::test_action_proposal_repository_repeated_locks_use_registered_scalar_handoff -q
1 passed, 1 warning in 1.05s

.venv/bin/pytest tests/integration/actions/test_action_repository.py -q
49 passed, 1 warning in 9.32s

.venv/bin/pytest tests/integration/storage/test_owner_memory_snapshots.py -q
7 passed, 1 warning in 15.65s
```

The repository regression asserts the registered repository's exact type, 130
complete returned `PersistedActionProposal` values, visibility of an uncommitted
same-transaction change, rollback restoration, exactly 130 read statements, and no
DML during the observed reads. Codec coverage includes exact scalar/bytes-like
round trips plus bool/object/non-string-key, duplicate key, unknown tag, invalid or
noncanonical base64, wrong exact value type, malformed/truncated/non-ASCII/empty,
and oversized rejection. Existing missing-ID, malformed integer/UUID/blob/text,
and full encrypted-row behavior remain covered.

## Final verification

Required four-suite covering gate:

```text
.venv/bin/pytest tests/integration/storage/test_owner_memory_snapshots.py tests/integration/storage/test_async_transactions.py tests/integration/actions/test_action_repository.py tests/security/test_action_proposal_boundary.py -q
219 passed, 1 warning in 70.53s (0:01:10)
```

Static gates:

```text
.venv/bin/ruff check apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/action_repositories.py tests/integration/storage/test_owner_memory_snapshots.py tests/integration/actions/test_action_repository.py
All checks passed!

.venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/action_repositories.py tests/integration/storage/test_owner_memory_snapshots.py tests/integration/actions/test_action_repository.py
4 files already formatted

.venv/bin/mypy --strict apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/action_repositories.py
pyproject.toml: note: unused section(s): module = ['LocalAuthentication']
Success: no issues found in 2 source files

git diff --check -- <the four owned source/test paths>
<no output; exit 0>
```

The one pytest warning is the inherited LangChain pending-deprecation warning from
the existing environment; it is unrelated to Task 3.

## Independent v1 Important correction

The reviewer identified one extra pending-fact authorization rule: direct-delete
validation required `binding.subject_id` to be a non-null UUID even though the
canonical `ActionBinding` contract permits `UUID | None`, canonical staging records
no subject generation for a null actor, and pending facts are not execution
authorization.

A new regression stages a real subjectless local-origin `memory.delete` through the
existing source-receipt, provenance, validator, encryption, repository, and service
reload path. It uses an actual active subjectless conversation session because the
database correctly requires admin-origin proposals to bind a non-null admin-session
subject. The authenticated draft retains the exact child target subject, memory ID,
and version while its actor binding and subject authority generation are null.

Meaningful RED:

```text
.venv/bin/pytest tests/integration/storage/test_owner_memory_snapshots.py::test_pending_direct_delete_accepts_authenticated_subjectless_actor_target -q
1 failed, 1 warning in 8.03s
```

All canonical staging, persistence, envelope reload, strict reconstructed
`ValidatedActionProposal`, and exact draft-target assertions succeeded. The failure
was only `PermissionError: owner_memory_pending_action_invalid` at the reviewed
`type(binding.subject_id) is not UUID` condition.

The production correction removes only that condition. Strict `UUID | None`
reconstruction remains owned by `ValidatedActionProposal`; household, proposal,
action/resource, resource ID, status, provenance receipt, creation/expiry, and exact
draft target subject/memory/version checks are unchanged.

Focused GREEN:

```text
.venv/bin/pytest tests/integration/storage/test_owner_memory_snapshots.py::test_pending_direct_delete_accepts_authenticated_subjectless_actor_target -q
1 passed, 1 warning in 5.62s
```

Fresh v2 required four-suite covering gate:

```text
.venv/bin/pytest tests/integration/storage/test_owner_memory_snapshots.py tests/integration/storage/test_async_transactions.py tests/integration/actions/test_action_repository.py tests/security/test_action_proposal_boundary.py -q
220 passed, 1 warning in 77.09s (0:01:17)
```

The added test accounts for the increase from 219 to 220. This gate preserves the
existing actor-different-from-target, stale/wrong-target/version, exact 64/65,
repository codec/repeated-lock, transaction, and action-boundary coverage.

Fresh v2 static gates:

```text
.venv/bin/ruff check apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/action_repositories.py tests/integration/storage/test_owner_memory_snapshots.py tests/integration/actions/test_action_repository.py
All checks passed!

.venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/action_repositories.py tests/integration/storage/test_owner_memory_snapshots.py tests/integration/actions/test_action_repository.py
4 files already formatted

.venv/bin/mypy --strict apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/action_repositories.py
pyproject.toml: note: unused section(s): module = ['LocalAuthentication']
Success: no issues found in 2 source files

git diff --check -- <the four owned source/test paths>
<no output; exit 0>
```

## Frozen hashes

```text
1ce5cba3ff401b8574e54cb900ba14a3fb67cca9e0f80fb41b119587bf160443  apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_snapshots.py
f2e048d44eb2e8d34fcfb34ea98782f34cf4e04322bf8ee0914598be04c8716c  apps/core/src/tuntun_core/adapters/sqlcipher/action_repositories.py
42f95cb4d3f6b9c91bd8e9fed80c33770ab6a92734180fe9efa2380bb5f20802  tests/integration/storage/test_owner_memory_snapshots.py
70c3bd4b438e59208a9c1bdd3a3f83d716ba6563531927b332842a429f25c128  tests/integration/actions/test_action_repository.py
```

These four source/test files are frozen for independent Task 3 v2 review. The report
itself is not part of the source freeze hash set.

## Limitations

- Evidence is private, synthetic, in-process SQLCipher with ephemeral P256 test
  credentials. It does not claim live/home, installed transport, UI, route, or
  physical-device acceptance.
- This task supplies only scalar candidate/pending facts and the narrow canonical
  repository handoff. It does not claim Task 4 reader or Task 5 composition/route
  completion.
- Direct-action reload intentionally reads the encrypted `action_proposals`
  envelope through the existing wildcard repository projection. No memory-record
  or memory-proposal body field is selected by this task's scalar queries.
