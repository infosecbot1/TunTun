# Search status dependency-direction implementation report

Scope completed in the six assigned source/test paths only:

- `status_lifecycle.py` now owns `SearchStatusTransitionEvent` and frozen/slotted `LegacySearchRouteKey`.
- `search_status_repository.py` re-exports the same objects under the legacy names.
- `two_pass.py`, `workflow.py`, and `status_writes.py` now import annotations from the service owner.
- `test_status_lifecycle.py` contains the requested identity/metadata/frozen/event-values regression.

The adapter and test imports are split into Ruff-isort-compatible same-module import blocks; the aliases remain explicit same-object re-exports.

## Verification evidence

### Focused regression and AST contract

Command:

```bash
env TMPDIR=/private/tmp .venv/bin/python -m pytest -q -p no:cacheprovider tests/unit/search/test_status_lifecycle.py::test_repository_legacy_exports_preserve_service_type_identity tests/contract/test_dependency_direction.py --tb=short
```

Output:

```text
...                                                                      [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17: LangChainPendingDeprecationWarning: The default value of `allowed_objects` will change in a future version. Pass an explicit value (e.g., `allowed_objects='core'`) to suppress this warning.
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
3 passed, 1 warning in 0.94s
```

Exit code: `0`.

### Authorized legacy-key integration case

Command:

```bash
env TMPDIR=/private/tmp .venv/bin/python -m pytest -q -p no:cacheprovider tests/integration/search/test_search_status_persistence.py::test_equal_issue_time_uses_route_uuid_bytes_as_legacy_tiebreaker --tb=short
```

Output:

```text
.                                                                        [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17: LangChainPendingDeprecationWarning: The default value of `allowed_objects` will change in a future version. Pass an explicit value (e.g., `allowed_objects='core'`) to suppress this warning.
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
1 passed, 1 warning in 0.94s
```

Exit code: `0`.

### Service import audit

Command:

```bash
! rg -n 'tuntun_core\.adapters\.sqlcipher\.search_status_repository' apps/core/src/tuntun_core/services/search/two_pass.py apps/core/src/tuntun_core/services/search/workflow.py apps/core/src/tuntun_core/services/search/status_writes.py
```

Output:

```text
```

Exit code: `0`.

### Ruff format

Command:

```bash
.venv/bin/python -m ruff format --check --no-cache apps/core/src/tuntun_core/services/search/status_lifecycle.py apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py apps/core/src/tuntun_core/services/search/two_pass.py apps/core/src/tuntun_core/services/search/workflow.py apps/core/src/tuntun_core/services/search/status_writes.py tests/unit/search/test_status_lifecycle.py
```

Output:

```text
6 files already formatted
```

Exit code: `0`.

### Ruff lint

Command:

```bash
.venv/bin/python -m ruff check --no-cache apps/core/src/tuntun_core/services/search/status_lifecycle.py apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py apps/core/src/tuntun_core/services/search/two_pass.py apps/core/src/tuntun_core/services/search/workflow.py apps/core/src/tuntun_core/services/search/status_writes.py tests/unit/search/test_status_lifecycle.py
```

Output:

```text
All checks passed!
```

Exit code: `0`.

### Strict mypy

Command:

```bash
env MYPYPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src .venv/bin/python -m mypy --no-incremental --cache-dir=/dev/null apps/core/src/tuntun_core/services/search/status_lifecycle.py apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py apps/core/src/tuntun_core/services/search/two_pass.py apps/core/src/tuntun_core/services/search/workflow.py apps/core/src/tuntun_core/services/search/status_writes.py
```

Output:

```text
pyproject.toml: note: unused section(s): module = ['LocalAuthentication', 'Quartz', 'Security']
Success: no issues found in 5 source files
```

Exit code: `0`.

### Final whitespace check

Command:

```bash
git diff --check -- apps/core/src/tuntun_core/services/search/status_lifecycle.py apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py apps/core/src/tuntun_core/services/search/two_pass.py apps/core/src/tuntun_core/services/search/workflow.py apps/core/src/tuntun_core/services/search/status_writes.py tests/unit/search/test_status_lifecycle.py
```

Output:

```text
```

Exit code: `0`.

No commits, staging, dependency installation, runtime expansion, or edits outside the six assigned paths plus this report were performed. Runtime ownership is now terminal and handed back to ROOT.
