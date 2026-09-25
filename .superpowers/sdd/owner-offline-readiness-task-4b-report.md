# Owner offline readiness Task 4B — reader/storage test report

2026-09-21. Root owns new owner_offline_views.py and its storage tests. Task 4A
worker owns source bundle/container/builders/all existing builder fixtures and
source tests. Task 4C worker owns the new real authenticated HTTP test.

Initial test preparation: added 38 storage cases reusing the real SQLCipher and
passkey authority fixture, not replacing authorization. Real lifecycle transitions
use only a synthetic inspection boundary, with bounded worker release in finally.
Matrix covers all seven initialization states and three privacy facts, rollback
only, exact metadata/timestamps, single-use finalizers including failed attempts,
owner denial before observations, source/privacy/time changes across awaits,
unknown/malformed privacy and cancellation, and no GET initialization scheduling.

RED root handle 27776 is TERMINAL exit 1: 38 failed, one inherited LangGraph
warning, 11.38s. All failed on the expected missing real owner_offline_sources
prerequisite; no production reader existed. Source-level RED handle 53296 also
terminal: nine expected failures (seven missing bundle, two missing container
slot), one inherited warning. That source test is now Task 4A worker-owned.

Commands:
```text
.venv/bin/pytest tests/integration/storage/test_owner_offline_views.py -q --tb=short
.venv/bin/pytest tests/unit/api/test_owner_offline_sources.py -q --tb=short
```

Ruff initially found two long test parameter lines, fixed mechanically with Ruff
format. Self-review narrowed the no-worker tripwire to the ASR lifecycle rather
than all event-loop executors, since legitimate SQLCipher work uses its own
executor. Production implementation remains gated on Task 2 v2 review.

## Implemented candidate and final scoped checks

Root added OwnerOfflineReader with exact composition/context admission, clock
sampled after serialized UoW acquisition, real current passkey authority before
and after capture, rollback-only SQL, pinned exact source bundle references,
strict privacy epoch/raw-word validation and a synchronous single-use finalizer.
The consumed claim precedes all validation so failed attempts cannot be retried.
No retained token map, native work or worker scheduling exists in this reader.

Initial GREEN handle32465: 38 passed, one inherited LangGraph warning in13.67s.
Strict mypy handle61829: success for reader, existing unused-config note only.
Self-review added13 behavior cases: malformed privacy fields (not unknown),
same-typed source replacement, naive/non-UTC/backwards clock, expiry during
terminal rollback, and no SQL scope/profile decryption during observations.
These are additional coverage, not claimed missing-behavior RED.

Final root32938 TERMINAL exit0: **51 passed**, one inherited warning,15.57s:

```text
.venv/bin/ruff check apps/core/src/tuntun_core/adapters/sqlcipher/owner_offline_views.py tests/integration/storage/test_owner_offline_views.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/sqlcipher/owner_offline_views.py tests/integration/storage/test_owner_offline_views.py
.venv/bin/pytest tests/integration/storage/test_owner_offline_views.py -q --tb=short
.venv/bin/mypy --strict apps/core/src/tuntun_core/adapters/sqlcipher/owner_offline_views.py
```

Ruff: all checks passed, two files formatted. Mypy reader source is unchanged
since its successful check. Source/test frozen for independent Task4B review;
the task-4b-v1 packet records exact hashes. Task4A/4C/final gates remain separate.
No Git writes, dependencies, live systems or installed data accessed.
