# Search Status Dependency Direction Implementation Plan

> **For a separately dispatched search implementation agent:** REQUIRED SUB-SKILL: use `superpowers:executing-plans` and execute this task inline. This brief grants no implementation authority by itself. ROOT may dispatch the search task only after the managed-restore completion agent gives terminal handback; that agent retains its original restore paths and all runtime ownership and must not apply these search edits.

**Goal:** Remove the three search-service imports of the SQLCipher adapter while preserving both legacy adapter import paths as the exact same runtime objects.

**Architecture:** `services/search/status_lifecycle.py` becomes the dependency-neutral owner of the unchanged eight-value `SearchStatusTransitionEvent` alias and unchanged frozen/slotted `LegacySearchRouteKey` value. The SQLCipher repository imports and explicitly re-exports those two objects under their existing names; service annotations import only from the service module. No repository behavior, validation, event set, field set, or dependency contract changes.

**Tech Stack:** Python 3.12, frozen/slotted dataclasses, `typing.Literal`, pytest, Ruff, mypy.

## Global Constraints

- Source-only scope: exactly the five production paths and one existing unit-test path listed below.
- The current brief author owns only this Markdown file. Do not begin implementation from this planning task.
- A future search implementation must be a separate ROOT dispatch after managed-restore terminal handback; it must not be assigned to the managed-restore completion agent.
- Do not touch managed-restore runtime/composition files, disjoint restore files, the AST dependency contract, migrations, installed/native flows, auth, credentials, clocks, settings, device/VPN behavior, or Git state.
- Do not weaken, exclude, or special-case `tests/contract/test_dependency_direction.py`; its AST walk intentionally counts imports under `TYPE_CHECKING`.
- Preserve `LegacySearchRouteKey` as a dataclass with exactly `household_id` and `route_authorization_id`, `frozen=True`, `slots=True`, and no new `__post_init__` validation.
- Preserve `SearchStatusTransitionEvent` as the same ordered eight-value `Literal` shown below.
- Preserve compatibility imports from `tuntun_core.adapters.sqlcipher.search_status_repository` by re-exporting the service-owned objects themselves, not copies, subclasses, wrappers, or parallel aliases.
- All verification is synthetic and offline. Use the checked-in `.venv`; do not sync dependencies or invoke external, installed, device, credential, or production runtime paths.

## File Map

- Modify `apps/core/src/tuntun_core/services/search/status_lifecycle.py`: own the two dependency-neutral public types.
- Modify `apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py`: explicitly re-export those exact objects and retain all current repository annotations/construction.
- Modify `apps/core/src/tuntun_core/services/search/two_pass.py`: redirect its annotation-only event import to the service owner.
- Modify `apps/core/src/tuntun_core/services/search/workflow.py`: redirect its annotation-only event import to the service owner.
- Modify `apps/core/src/tuntun_core/services/search/status_writes.py`: redirect its annotation-only legacy-key import to the service owner.
- Modify `tests/unit/search/test_status_lifecycle.py`: add the one compatibility regression covering identity, fields, frozen/slotted behavior, lack of new validation, and event values.

## Source Evidence and Compatibility Concern

The recorded root contract run in `.superpowers/sdd/managed-restore-contract-root-terminal.json` is already a meaningful RED: one detector test passed and the dependency-direction test failed with six AST targets from exactly three `TYPE_CHECKING` imports. Do not spend a pre-change step replaying it.

The true compatibility concern is exact class identity. `tests/integration/search/test_search_status_persistence.py:32-37` imports `LegacySearchRouteKey` from the adapter, while `_select` asserts `type(value) is LegacySearchRouteKey` at line 539 and then verifies frozen behavior at lines 543-545. The repository also annotates `SearchStatusEvidence.legacy_route_key` with that name at line 91 and constructs it at lines 1693-1700. A second dataclass declaration would therefore be a breaking change even if its fields compared equal. A direct adapter re-export is required. The event alias is likewise retained at the old adapter path for callers, with identity and ordered values locked by the focused regression.

One unavoidable metadata change is that `LegacySearchRouteKey.__module__` becomes `tuntun_core.services.search.status_lifecycle` even when imported through the adapter. The repository-wide symbol search found only direct construction, annotations, dataclass-field inspection, equality, and the exact-type assertion above—no pickle, qualified-name, or `__module__` consumer—so there is no source-evidenced need for a compatibility shim that would duplicate the class and break identity. Keep this caveat in the handoff; do not add serialization machinery speculatively.

---

### Task 1: Move ownership without changing the public values

**Files:**

- Modify: `apps/core/src/tuntun_core/services/search/status_lifecycle.py:11-40`
- Modify: `apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py:37-87`
- Modify: `apps/core/src/tuntun_core/services/search/two_pass.py:47-49`
- Modify: `apps/core/src/tuntun_core/services/search/workflow.py:72-75`
- Modify: `apps/core/src/tuntun_core/services/search/status_writes.py:23-25`
- Test: `tests/unit/search/test_status_lifecycle.py:3-15,128`

**Interfaces:**

- Produces: `status_lifecycle.SearchStatusTransitionEvent`, exactly `Literal["decision_entered", "first_pass_entered", "validation_entered", "active_phase_refresh", "close_requested", "no_web_decided", "failure_finalized", "interruption_finalized"]`.
- Produces: `status_lifecycle.LegacySearchRouteKey(household_id: UUID, route_authorization_id: UUID)`, frozen and slotted, with no runtime validation beyond dataclass construction semantics.
- Preserves: `search_status_repository.SearchStatusTransitionEvent is status_lifecycle.SearchStatusTransitionEvent` and `search_status_repository.LegacySearchRouteKey is status_lifecycle.LegacySearchRouteKey`.
- Consumes: the existing repository bodies, `SearchStatusEvidence` annotation, legacy selection constructor, and service Protocol annotations without any signature or control-flow change.

- [ ] **Step 1: Add the focused compatibility regression before the production move**

Apply these exact import changes to `tests/unit/search/test_status_lifecycle.py`:

```diff
 from dataclasses import FrozenInstanceError, fields
 from datetime import UTC, datetime, timedelta, timezone, tzinfo
+from typing import get_args
 from uuid import UUID, uuid4
 
 import pytest
+from tuntun_core.adapters.sqlcipher.search_status_repository import (
+    LegacySearchRouteKey as RepositoryLegacySearchRouteKey,
+    SearchStatusTransitionEvent as RepositorySearchStatusTransitionEvent,
+)
 from tuntun_core.services.search.status_lifecycle import (
+    LegacySearchRouteKey,
     SearchOperationKey,
     SearchOperationObservation,
     SearchStatusLifecycle,
+    SearchStatusTransitionEvent,
     _SearchOperationPublication,
     citation_from_evidence,
     legacy_display_key,
 )
```

Add this complete test immediately before the existing `test_public_values_have_only_the_prescribed_frozen_fields` test:

```python
def test_repository_legacy_exports_preserve_service_type_identity() -> None:
    assert RepositoryLegacySearchRouteKey is LegacySearchRouteKey
    assert RepositorySearchStatusTransitionEvent is SearchStatusTransitionEvent
    assert tuple(field.name for field in fields(LegacySearchRouteKey)) == (
        "household_id",
        "route_authorization_id",
    )
    assert LegacySearchRouteKey.__dataclass_params__.frozen
    assert LegacySearchRouteKey.__slots__ == ("household_id", "route_authorization_id")
    assert "__post_init__" not in vars(LegacySearchRouteKey)

    key = LegacySearchRouteKey(uuid4(), uuid4())
    with pytest.raises(FrozenInstanceError):
        key.household_id = uuid4()  # type: ignore[misc]

    assert get_args(SearchStatusTransitionEvent) == (
        "decision_entered",
        "first_pass_entered",
        "validation_entered",
        "active_phase_refresh",
        "close_requested",
        "no_web_decided",
        "failure_finalized",
        "interruption_finalized",
    )
```

This single test is deliberately in the existing lifecycle unit file: it uses no fixtures, opens no database, and proves old-path/new-path runtime identity directly. Before the production move, collection is expected to fail because the service module does not yet export the two names. The recorded contract failure is the authoritative architectural RED, so do not run unrelated suites at this point.

- [ ] **Step 2: Make the service lifecycle module the sole owner**

In `apps/core/src/tuntun_core/services/search/status_lifecycle.py`, leave imports unchanged and insert the following complete definitions immediately after `SearchOperationPhase` and before `_PHASES`:

```python
SearchStatusTransitionEvent = Literal[
    "decision_entered",
    "first_pass_entered",
    "validation_entered",
    "active_phase_refresh",
    "close_requested",
    "no_web_decided",
    "failure_finalized",
    "interruption_finalized",
]


@dataclass(frozen=True, slots=True)
class LegacySearchRouteKey:
    household_id: UUID
    route_authorization_id: UUID
```

Do not add `__post_init__`, UUID exact-type/nil checks, a factory, or any other behavior. This is a relocation of the current adapter declarations, byte-for-byte in values and dataclass options.

- [ ] **Step 3: Replace the adapter declarations with explicit same-object re-exports**

Replace the current single-line lifecycle import in `apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py` with:

```python
from tuntun_core.services.search.status_lifecycle import (
    LegacySearchRouteKey as LegacySearchRouteKey,
    SearchOperationKey,
    SearchOperationPhase,
    SearchStatusTransitionEvent as SearchStatusTransitionEvent,
)
```

Delete only this existing declaration block from the adapter:

```python
SearchStatusTransitionEvent = Literal[
    "decision_entered",
    "first_pass_entered",
    "validation_entered",
    "active_phase_refresh",
    "close_requested",
    "no_web_decided",
    "failure_finalized",
    "interruption_finalized",
]


@dataclass(frozen=True, slots=True)
class LegacySearchRouteKey:
    household_id: UUID
    route_authorization_id: UUID
```

Keep `dataclass`, `Literal`, and `UUID` in the adapter imports: the adapter still uses them elsewhere. Leave `SearchStatusEvidence`, `transition_in_uow`, the legacy selection constructor, and all repository bodies unchanged. The same-name `as` imports document compatibility re-exports and make the identity requirement explicit.

- [ ] **Step 4: Redirect all three service annotation imports**

In `apps/core/src/tuntun_core/services/search/two_pass.py`, replace only the `TYPE_CHECKING` block with:

```python
if TYPE_CHECKING:
    from tuntun_core.services.search.operation_handoff import _OperationHandoff, _Record
    from tuntun_core.services.search.status_lifecycle import SearchStatusTransitionEvent
```

In `apps/core/src/tuntun_core/services/search/workflow.py`, replace only the `TYPE_CHECKING` block with:

```python
if TYPE_CHECKING:
    from tuntun_core.services.search.operation_handoff import _Cleanup
    from tuntun_core.services.search.status_lifecycle import SearchStatusTransitionEvent
    from tuntun_core.services.search.status_writes import _RouteRemovalToken
```

In `apps/core/src/tuntun_core/services/search/status_writes.py`, replace only the `TYPE_CHECKING` block with:

```python
if TYPE_CHECKING:
    from tuntun_core.services.search.status_lifecycle import LegacySearchRouteKey
    from tuntun_core.workflows.conversation import SearchCloseReason
```

Do not replace these types with `object`, loosen any Protocol signature, move `_WriteEvent`, or add detector exclusions. Postponed annotations and the existing `TYPE_CHECKING` structure remain intact; only ownership direction changes.

- [ ] **Step 5: Run the focused offline regression and authoritative AST contract**

Run:

```bash
env TMPDIR=/private/tmp .venv/bin/python -m pytest -q -p no:cacheprovider \
  tests/unit/search/test_status_lifecycle.py::test_repository_legacy_exports_preserve_service_type_identity \
  tests/contract/test_dependency_direction.py --tb=short
```

Expected: three tests pass. The contract must report no service/domain/workflow adapter imports; do not accept xfail, skip, filtering, or an altered detector.

- [ ] **Step 6: Run the existing legacy-key compatibility path**

This source review found that `legacy_database` creates a temporary synthetic encrypted database below pytest's `tmp_path`, migrates it locally, and deletes its database/WAL/SHM files in teardown. This brief does not authorize that runtime. ROOT must independently audit the fixture and authorize this gate before the separately dispatched search implementer runs it. After that authorization, run the smallest existing case that reaches `_select`'s exact-type and frozen assertions:

```bash
env TMPDIR=/private/tmp .venv/bin/python -m pytest -q -p no:cacheprovider \
  tests/integration/search/test_search_status_persistence.py::test_equal_issue_time_uses_route_uuid_bytes_as_legacy_tiebreaker \
  --tb=short
```

Expected: one test passes, including `type(value) is LegacySearchRouteKey` through the legacy adapter import path.

- [ ] **Step 7: Run bounded source, Ruff, and mypy gates**

First, audit the three service files directly:

```bash
! rg -n 'tuntun_core\.adapters\.sqlcipher\.search_status_repository' \
  apps/core/src/tuntun_core/services/search/two_pass.py \
  apps/core/src/tuntun_core/services/search/workflow.py \
  apps/core/src/tuntun_core/services/search/status_writes.py
```

Expected: no matches and a successful negated command.

Run Ruff only on the six touched paths:

```bash
.venv/bin/python -m ruff format --check --no-cache \
  apps/core/src/tuntun_core/services/search/status_lifecycle.py \
  apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py \
  apps/core/src/tuntun_core/services/search/two_pass.py \
  apps/core/src/tuntun_core/services/search/workflow.py \
  apps/core/src/tuntun_core/services/search/status_writes.py \
  tests/unit/search/test_status_lifecycle.py

.venv/bin/python -m ruff check --no-cache \
  apps/core/src/tuntun_core/services/search/status_lifecycle.py \
  apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py \
  apps/core/src/tuntun_core/services/search/two_pass.py \
  apps/core/src/tuntun_core/services/search/workflow.py \
  apps/core/src/tuntun_core/services/search/status_writes.py \
  tests/unit/search/test_status_lifecycle.py
```

Expected: format check reports six unchanged/formatted files and lint reports `All checks passed!`.

Run strict mypy on exactly the five production paths:

```bash
env MYPYPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src \
  .venv/bin/python -m mypy --no-incremental --cache-dir=/dev/null \
  apps/core/src/tuntun_core/services/search/status_lifecycle.py \
  apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py \
  apps/core/src/tuntun_core/services/search/two_pass.py \
  apps/core/src/tuntun_core/services/search/workflow.py \
  apps/core/src/tuntun_core/services/search/status_writes.py
```

Expected: `Success: no issues found in 5 source files` (the checked dependency graph may increase mypy's internal processed-file count; any diagnostic in these explicit paths is a failure).

- [ ] **Step 8: Audit the final diff and stop at the source boundary**

Run:

```bash
git diff --check -- \
  apps/core/src/tuntun_core/services/search/status_lifecycle.py \
  apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py \
  apps/core/src/tuntun_core/services/search/two_pass.py \
  apps/core/src/tuntun_core/services/search/workflow.py \
  apps/core/src/tuntun_core/services/search/status_writes.py \
  tests/unit/search/test_status_lifecycle.py
```

Expected: no output. Review only these six paths and confirm the diff contains two relocated definitions, two adapter re-exports, three redirected annotation imports, and one compatibility test. Do not commit, stage, edit managed-restore/runtime files, or broaden into a general search refactor as part of this task.

## Self-Review Result

- Spec coverage: all six recorded AST entries are removed by redirecting their three actual import sites; adapter compatibility remains exact-object compatible.
- Placeholder scan: no deferred implementation or unspecified error handling remains.
- Type consistency: all service and repository annotations use the single service-owned `SearchStatusTransitionEvent`; every legacy-key annotation/construction uses the single service-owned `LegacySearchRouteKey` re-exported by the adapter.
