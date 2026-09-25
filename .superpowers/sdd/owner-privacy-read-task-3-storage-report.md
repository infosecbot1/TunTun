# Task 3 four-storage-module partition

Root and Task 3 author explicitly handed off four already-minimally-patched modules: test_owner_profile_results.py, test_owner_memory_mutations.py, test_owner_read_runtime.py, test_owner_profile_mutations.py. Root retains exact pre-increment beforecopies. Read complete Task 3 brief and stable tests/owner_privacy_read_support.py helper API. No production/helper/container/builder ownership. Task 3 author confirmed all dependencies stable for focused tests.

Initial inspection: all four builder callsites pass one exact disabled bundle's privacy, reachy_access and offline sources, bound to the existing exact factory/clock/boundary. Their old unused `_offline_sources` imports remain. The read-runtime inventory still lists Privacy among universally unsupported reads; required migration is to assert the installed reader's disabled-observation unavailable result separately, preserving the unavailable guarantee.

Partition-entry SHA-256 (already contains Task 3 author's minimal callsite changes):

```text
db18ba38868a1ce253b48923f89aff1ef78f122942f21ad06db9c961e0fe8748  tests/integration/storage/test_owner_profile_results.py
7078e8fe9fec6df28fffd8de3507cae8d781e11ad03d25792da96a4a0992e2b0  tests/integration/storage/test_owner_memory_mutations.py
1933109103c28cbab11f388f44d37d89c75986d8ab7c76ea10dc1826057d1608  tests/integration/storage/test_owner_read_runtime.py
f80bb71681fe905094712781938cb80c8ce6be7edf4912ac2c3ae2ae8c918b31  tests/integration/storage/test_owner_profile_mutations.py
```

## Validation and minimal repairs

All commands executed in the established worktree using its existing `.venv`.

Initial four-file command:

```text
.venv/bin/pytest tests/integration/storage/test_owner_profile_results.py tests/integration/storage/test_owner_memory_mutations.py tests/integration/storage/test_owner_read_runtime.py tests/integration/storage/test_owner_profile_mutations.py -q
```

Session 7026, terminal chunk 62cc86, exit 1: `1 failed, 86 passed, 1 warning in 143.79s (0:02:23)`. The sole behavioral mismatch was `test_owner_mutation_runtime_exposes_real_reads_and_http_routes`: the former universal unsupported inventory expected `PermissionError("owner_read_source_unavailable")`, but the now-installed real Privacy reader correctly reached the sealed disabled graph and raised `RuntimeError("owner_privacy_observation_unavailable")`. This is not an import/collection failure or a successful Privacy response.

Minimal repair in that test: retain the other five generic unsupported assertions and separately assert the Privacy reader retains the exact shared source/factory/production-auth service, then require the disabled-observation unavailable failure from `runtime.reads.privacy(context)`. The prior unavailable guarantee is preserved while recognizing that the reader is installed. No original unrelated assertion or test was removed. The other three modules' complete suites passed initially; their only partition-owned edits remove unused `_offline_sources` imports after the shared bundle callsite migration. The fourth module had the same unused import removed.

Affected-module GREEN:

```text
.venv/bin/pytest tests/integration/storage/test_owner_read_runtime.py -q
.......                                                                  [100%]
7 passed, 1 warning in 7.31s
```

Session 60937, terminal chunk bc7ea5, exit 0. All test terminal handles are complete. The only warning is existing LangChain pending deprecation about `allowed_objects`. No broad successful suites were repeated following import-only cleanup; the sole failing module was rerun in full.

Final four-file Ruff check and format --check (chunk 4ad011) both exit 0: `All checks passed!` and `4 files already formatted`.

## Handoff

Four modules frozen; dependencies can be unfrozen by Task 3 author. No edits to helper, production, container/builders or other Task 3 files. Exact shared factory/clock/boundary/source references are preserved. Connected enabled production proof remains in the Task 3 author's HTTP tests. No unresolved concern in this partition.

Final SHA-256:

```text
6fbd2f3173b60909a6646dff13c0404e6c18fda00b655fbd0ba07f5b6fc061a1  tests/integration/storage/test_owner_profile_results.py
9cb52aa185fede9f9ea991e70817e0672054df77b07c439fda75e00751b112cb  tests/integration/storage/test_owner_memory_mutations.py
3d58dbd5d9d038df1745aa8886028740998840f19e6dfc416d9ccb2007bbab03  tests/integration/storage/test_owner_read_runtime.py
0afd77ba8e3d15446c859a19be75f64a817ea5d3f25fb4d328507e8ebd7d01c9  tests/integration/storage/test_owner_profile_mutations.py
```
