# Owned-route interface and fixture migration preparation

> Source-only draft, 2026-09-23. No production/test source changed and no import,
> Python, test, static check, native runtime, Git write, or network action run.
> Root owns execution and the final implementation plan. This packet does not
> release production implementation or supply durable cleanup proof.

**Goal:** Make the mandatory owned route interface reach the actual cleanup
owner without migrating citation or standalone unowned close paths.

**Architecture:** The workflow and handoff share the existing factory, repository
and bridge objects. The bridge packet owns the handoff route/citation port split,
`_direct_owned`, both `_clean` call sites, retained attempts and finish/fallback
guards. This packet owns workflow declarations/validation and narrowly affected
test doubles and observers; it does not duplicate those implementations.

**Tech stack:** Existing Python protocols, pytest fixtures, native SQLCipher
mechanics tests. All locations below are current source anchors in the worktree
`/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.

## Constraints and settled interfaces

- Adopted spec: `docs/superpowers/specs/2026-09-23-search-owned-route-removal-design.md`.
- No optional ownership fallback, new lifecycle constructor dependency, replacement
  service, fabricated permit/candidate/cursor/outcome, cause acknowledgment or
  cleanup-complete proof in these fixture changes.
- `_RouteOriginalUoW` lives in `status_writes.py` and narrowly extends unchanged
  `_AsyncOutcomeUoW` plus `AsyncUnitOfWorkReleaseSource` and `aclose`. The handoff
  original protocol also extends it. Do not widen the general body protocol.
- `_RouteRemovalToken` lives in `status_writes.py`. Capture and removal return
  `None`; no mutable/caller-supplied descriptor or returned envelope is added.
- Preserve `_cleanup_owner` semantics: a fallback driver may be the real current
  owner even when `cleanup.owner` is absent. Do not replace its check with an
  unconditional `cleanup.owner is asyncio.current_task()` assertion.
- Order-only doubles below record ordering, never call status acknowledgment,
  produce candidates, mutate scopes/generations, or call finish. Their successful
  return is not durable completion. Existing obsolete whole-cleanup-success
  assertions may still fail on missing Gate B; do not repair them with fake proof
  or weaken them as part of this interface packet.

## 1. Workflow protocols and constructor validation

File: `apps/core/src/tuntun_core/services/search/workflow.py`.

At the status-writes import near line 47, replace `_AsyncOutcomeUoW` with
`_RouteOriginalUoW`. Keep `_SearchStatusBridge`, permits and `_SourceIds` imports.
The complete resulting import is:

```python
from tuntun_core.services.search.status_writes import (
    SearchStatusMutationPermit,
    SearchStatusStartPermit,
    _RouteOriginalUoW,
    _SearchStatusBridge,
    _SourceIds,
)
```

Replace the existing TYPE_CHECKING block near line 72 with:

```python
if TYPE_CHECKING:
    from tuntun_core.adapters.sqlcipher.search_status_repository import SearchStatusTransitionEvent
    from tuntun_core.services.search.operation_handoff import _Cleanup
    from tuntun_core.services.search.status_writes import _RouteRemovalToken
```

Replace `_StatusOriginalUoW` near line 76 with the following. Runtime inheritance
needs `_RouteOriginalUoW` imported above; owner/token annotations need no reciprocal
runtime import.

```python
class _StatusOriginalUoW(_RouteOriginalUoW, Protocol):
    async def __aenter__(self) -> Self: ...

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> bool: ...

    async def aclose(self) -> None: ...
```

Append these two methods inside `_WorkflowStatusWriter`, after
`verify_started_in_uow` near line 118. Its three existing methods stay unchanged.
The names, keyword-only arguments and `None` return types match the settled
handoff writer port exactly.

```python
    def capture_route_removal_in_uow(
        self,
        db: UnitOfWorkProtocol,
        *,
        preparation: _RouteRemovalToken,
    ) -> None: ...

    def remove_route_source_in_uow(
        self,
        db: UnitOfWorkProtocol,
        *,
        ownership: SearchStatusMutationPermit,
    ) -> None: ...
```

Replace `SearchRouteTurnLifecyclePort` near line 387, leaving
`CitationRegistryManagerPort` entirely unchanged:

```python
class SearchRouteTurnLifecyclePort(Protocol):
    async def close_turn(self, *, turn_id: UUID, reason: SearchCloseReason) -> None: ...

    async def close_owned_turn(
        self,
        *,
        handoff: _OperationHandoff,
        record: _Record,
        cleanup: _Cleanup,
        reason: SearchCloseReason,
    ) -> None: ...
```

Replace only the route validation near line 885 with:

```python
        if not callable(getattr(route_lifecycle, "close_turn", None)) or not callable(
            getattr(route_lifecycle, "close_owned_turn", None)
        ):
            raise TypeError("search route turn lifecycle required")
```

Keep existing citation validation and all constructor arguments/assignments.
The repository additions are required structural ports, not a new dependency or
an invitation to infer ownership from callable identity. No production container
constructor edit is needed.

## 2. Strict/unavailable fixture ports

### Shared signed-budget owner fixture

File: `tests/fixtures/search_status_owned.py`, `_NoResources` at line 101.
Expand the existing handoff import to `_Cleanup, _OperationHandoff, _Record` and
add `from tuntun_core.workflows.conversation import SearchCloseReason`.
Replace the complete class with:

```python
class _NoResources:
    async def close_turn(self, *, turn_id: UUID, reason: str) -> None:
        raise AssertionError("these fixtures never claim resource cleanup")

    async def close_owned_turn(
        self,
        *,
        handoff: _OperationHandoff,
        record: _Record,
        cleanup: _Cleanup,
        reason: SearchCloseReason,
    ) -> None:
        handoff._cleanup_owner(record, cleanup)
        assert handoff.routes is self
        raise AssertionError("these fixtures never claim resource cleanup")
```

The same class may still be supplied to the citation position; the citation port
calls only unchanged `close_turn`. Existing lifetime-only fixture teardown stays
unchanged and is not native recovery or durable completion.

### Workflow shell's intentionally unavailable resources

File: `tests/integration/search/test_search_status_workflow_shell.py`, class at
line 68. Expand the existing handoff import to
`_Cleanup, _OperationHandoff, _Record, _SearchOperationClosed`, and add
`from tuntun_core.workflows.conversation import SearchCloseReason`.

```python
class _UnavailableResources:
    def registry_for(self, **kwargs):
        raise AssertionError("no answer or citation allocation in this increment")

    async def close_turn(self, **kwargs):
        raise PermissionError("full_lifecycle_prerequisite_missing")

    async def close_owned_turn(
        self,
        *,
        handoff: _OperationHandoff,
        record: _Record,
        cleanup: _Cleanup,
        reason: SearchCloseReason,
    ) -> None:
        handoff._cleanup_owner(record, cleanup)
        assert handoff.routes is self
        raise PermissionError("full_lifecycle_prerequisite_missing")
```

### Source-less mutation fixture

File: `tests/integration/search/test_search_status_mutations.py`, class at line
96. Expand the handoff import to `_Cleanup, _OperationHandoff, _Record`, and add
`from tuntun_core.workflows.conversation import SearchCloseReason`.

```python
class _UnusedResources:
    """No external resources are created; these tests never claim cleanup proof."""

    async def close_turn(self, *, turn_id: UUID, reason: str) -> None:
        del turn_id, reason

    async def close_owned_turn(
        self,
        *,
        handoff: _OperationHandoff,
        record: _Record,
        cleanup: _Cleanup,
        reason: SearchCloseReason,
    ) -> None:
        handoff._cleanup_owner(record, cleanup)
        assert handoff.routes is self
        raise AssertionError("direct mutation fixture does not run owned route cleanup")
```

This fixture does not drive owned resource cleanup; fail explicitly if a future
test accidentally does so. Its real repository supplies the two new ports; do not
add a fake repository or change `_forbidden_receipt_factory`.

## 3. Composition order-only route double

File: `tests/integration/search/test_controlled_search_workflow_composition.py`.
Add the handoff import `_Cleanup, _OperationHandoff, _Record`; add
`SearchCloseReason` to the existing conversation import. Replace `_RouteLifecycle`
at line 373 with:

```python
class _RouteLifecycle:
    """Call-order observer; successful return supplies no durable cleanup proof."""

    def __init__(self, events: list[str]) -> None:
        self._events = events
        self.close_calls: list[tuple[UUID, str]] = []
        self.owned_calls: list[tuple[_OperationHandoff, _Record, _Cleanup]] = []

    def _record_close(self, turn_id: UUID, reason: str) -> None:
        self._events.append(f"routes.close.{reason}")
        self.close_calls.append((turn_id, reason))

    async def close_turn(self, *, turn_id: UUID, reason: str) -> None:
        self._record_close(turn_id, reason)

    async def close_owned_turn(
        self,
        *,
        handoff: _OperationHandoff,
        record: _Record,
        cleanup: _Cleanup,
        reason: SearchCloseReason,
    ) -> None:
        handoff._cleanup_owner(record, cleanup)
        assert handoff.routes is self
        self.owned_calls.append((handoff, record, cleanup))
        self._record_close(record.admission.turn_id, reason)
```

Do not implement owned cleanup by calling public `close_turn`: that would let a
legacy observer continue intercepting live-owned calls and conceal a missed
migration. `_CitationRegistries`, `_tracking_dependencies`, and `_workflow_fixture`
are unchanged. In `test_controlled_workflow_close_owns_citation_turn_lifecycle`
near line 662, append this assertion after existing assertions:

```python
    assert route_lifecycle.owned_calls == []
```

This test has never called `decide`, so it exercises the standalone unowned path.
Its public test name does not make it an owned-record test.

## 4. Constructor and five actual-owned observers

File: `tests/integration/search/test_search_operation_handoff.py`.
Add `from types import SimpleNamespace`, add the handoff import
`_Cleanup, _OperationHandoff, _Record`, and add
`from tuntun_core.workflows.conversation import SearchCloseReason`.

Replace `test_constructor_keeps_exact_tracking_dependencies` near line 114 and
insert the following rejection test next to it:

```python
@pytest.mark.asyncio
async def test_constructor_keeps_exact_tracking_dependencies(status_graph) -> None:
    dependencies = _dependencies(status_graph)
    facade = search_workflow.ControlledSearchWorkflow(**dependencies)
    assert facade._operations is dependencies["operations"]
    assert facade._resolve_admission is dependencies["resolve_admission"]
    assert facade._route_lifecycle is dependencies["route_lifecycle"]
    assert facade._handoff.routes is dependencies["route_lifecycle"]
    assert facade._handoff.citations is dependencies["citation_registries"]
    assert facade._handoff.status is dependencies["status"]
    assert facade._uow_factory is dependencies["uow_factory"]
    assert facade._handoff._uow_factory is dependencies["uow_factory"]
    assert facade._status_repository is dependencies["status_repository"]
    assert facade._handoff._status_repository is dependencies["status_repository"]


@pytest.mark.asyncio
@pytest.mark.parametrize("method", ["close_turn", "close_owned_turn"])
@pytest.mark.parametrize("invalid", ["missing", "noncallable"])
async def test_constructor_requires_both_route_lifecycle_methods(
    status_graph, method: str, invalid: str
) -> None:
    dependencies = _dependencies(status_graph)
    routes = dependencies["route_lifecycle"]
    methods = {
        "close_turn": routes.close_turn,
        "close_owned_turn": routes.close_owned_turn,
    }
    if invalid == "missing":
        methods.pop(method)
    else:
        methods[method] = None
    dependencies["route_lifecycle"] = SimpleNamespace(**methods)
    with pytest.raises(TypeError, match="search route turn lifecycle required"):
        search_workflow.ControlledSearchWorkflow(**dependencies)
```

For each of the following five tests replace exactly its saved route method,
local observer function, and route-method assignment with the corresponding
block. Leave its producer setup, public facade calls, cancellation/gating,
citation hooks, assertions, and finally block unchanged.

### `test_close_fences_running_producer_and_joins_quiescence`, lines 234–240

```python
    original_close = dependencies["route_lifecycle"].close_owned_turn

    async def close(
        *, handoff: _OperationHandoff, record: _Record, cleanup: _Cleanup,
        reason: SearchCloseReason,
    ) -> None:
        handoff._cleanup_owner(record, cleanup)
        assert handoff is facade._handoff
        await original_close(handoff=handoff, record=record, cleanup=cleanup, reason=reason)
        closed.set()

    dependencies["route_lifecycle"].close_owned_turn = close
```

### `test_shared_owner_published_before_start_and_repeated_cancel`, lines 332–343

```python
    original = dependencies["route_lifecycle"].close_owned_turn

    async def held(
        *, handoff: _OperationHandoff, record: _Record, cleanup: _Cleanup,
        reason: SearchCloseReason,
    ) -> None:
        handoff._cleanup_owner(record, cleanup)
        assert handoff is facade._handoff and handoff.current is record
        assert record.cleanup is cleanup
        owner = asyncio.current_task()
        assert owner is not None and cleanup.owner is owner
        owners.append(owner)
        entered.set()
        await release.wait()
        await original(handoff=handoff, record=record, cleanup=cleanup, reason=reason)

    dependencies["route_lifecycle"].close_owned_turn = held
```

The exact owner assertion in this one observer is intentional: this test covers
published normal/custom/eager tasks, not the fallback-driver case.

### `test_cleanup_failures_are_terminal_and_failed_proof`, route function at 402

```python
    async def routes(
        *, handoff: _OperationHandoff, record: _Record, cleanup: _Cleanup,
        reason: SearchCloseReason,
    ) -> None:
        handoff._cleanup_owner(record, cleanup)
        assert handoff is facade._handoff
        assert handoff.routes is dependencies["route_lifecycle"]
        observed.append("route")
        if kind == "cancel":
            owner = asyncio.current_task()
            assert owner is not None
            owner.cancel("internal")
            await asyncio.sleep(0)
        elif kind == "self_join":
            await facade.close_turn(fixtures.TURN_ID, "cancel")
        else:
            raise primary
```

Replace its route assignment at line 418 with exactly:

```python
    dependencies["route_lifecycle"].close_owned_turn = routes
```

Keep the immediately following citation assignment and function unchanged.

### `test_fallback_self_join_settles_and_preserves_setup_error`, lines 440–444

```python
    async def routes(
        *, handoff: _OperationHandoff, record: _Record, cleanup: _Cleanup,
        reason: SearchCloseReason,
    ) -> None:
        handoff._cleanup_owner(record, cleanup)
        assert handoff is facade._handoff
        assert handoff.routes is dependencies["route_lifecycle"]
        observed.append("route")
        await facade.close_turn(fixtures.TURN_ID, "cancel")

    dependencies["route_lifecycle"].close_owned_turn = routes
```

### `test_failure_hands_off_before_method_exit_and_external_close_coalesces`, 684–693

```python
    original = dependencies["route_lifecycle"].close_owned_turn

    async def held(
        *, handoff: _OperationHandoff, record: _Record, cleanup: _Cleanup,
        reason: SearchCloseReason,
    ) -> None:
        handoff._cleanup_owner(record, cleanup)
        assert handoff is facade._handoff
        assert record.producer_quiescent is not None
        assert record.producer_quiescent.done()
        cleanup_entered.set()
        await cleanup_release.wait()
        await original(handoff=handoff, record=record, cleanup=cleanup, reason=reason)

    dependencies["adapter_authorizer"].authorize = failing
    dependencies["route_lifecycle"].close_owned_turn = held
```

### Explicitly unchanged observers and callers

- `test_old_direct_close_cannot_mutate_admitted_replacement_and_storage_is_bounded`
  at line 507: retain its actual lifecycle `close_turn` observer at 521–529. It
  deliberately intercepts an old standalone direct close. Do not migrate it,
  invent retirement, or alter its held Gate D assertion.
- `test_direct_terminal_close_attempts_both_and_uses_base_note` at line 854:
  retain both direct `close_turn` hooks at 865–866; no live record was begun.
- Citation-only hooks at 743 and 808 remain `close_turn`.
- Every public `facade.close_turn(...)` call stays unchanged. Only the route port
  reached inside actual owner cleanup changes.

## 5. Bridge mechanics doubles and owned dispatch

File: `tests/integration/search/test_search_status_bridge_transactions.py`.
Expand the handoff import to `_Cleanup, _OperationHandoff, _Record,
_SearchOperationClosed`; add `_RouteRemovalToken` to the existing status import
and `SearchCloseReason` to the existing conversation import.

Replace `_Resources` at line 87:

```python
class _Resources:
    """Mechanics-only hooks; no route/status mutation or durable cleanup proof."""

    async def close_turn(self, *, turn_id: UUID, reason: str) -> None:
        del turn_id, reason

    async def close_owned_turn(
        self,
        *,
        handoff: _OperationHandoff,
        record: _Record,
        cleanup: _Cleanup,
        reason: SearchCloseReason,
    ) -> None:
        handoff._cleanup_owner(record, cleanup)
        assert handoff.routes is self
```

Append these methods to `_ForbiddenReceiptWriter` near line 96; leave its existing
transition method and failure untouched:

```python
    def capture_route_removal_in_uow(
        self, db: UnitOfWorkProtocol, *, preparation: _RouteRemovalToken
    ) -> None:
        raise AssertionError("bridge-only probe cannot capture route removal")

    def remove_route_source_in_uow(
        self, db: UnitOfWorkProtocol, *, ownership: SearchStatusMutationPermit
    ) -> None:
        raise AssertionError("bridge-only probe cannot remove route source")
```

Inside `test_actual_clean_drains_original_ack_before_entering_resource_transaction`
replace `ActualResourceTransaction` at line 667 with:

```python
    class ActualResourceTransaction:
        async def _read_after_original_ack(self, turn_id: UUID) -> None:
            assert turn_id == admission.turn_id
            assert seen.get("ack") in {"committed", "rolled_back"}
            timeline.append("resource_enter")
            async with database.factory() as resource:
                assert await resource.run_sync(lambda tx: 1) == 1

        async def close_turn(self, *, turn_id: UUID, reason: str) -> None:
            await self._read_after_original_ack(turn_id)

        async def close_owned_turn(
            self,
            *,
            handoff: _OperationHandoff,
            record: _Record,
            cleanup: _Cleanup,
            reason: SearchCloseReason,
        ) -> None:
            handoff._cleanup_owner(record, cleanup)
            assert handoff.routes is self
            await self._read_after_original_ack(record.admission.turn_id)
```

Keep the two distinct instances assigned to routes and citations. This proves
real resource-transaction ordering after the preceding original acknowledgment,
not route-removal authority or status completion.

For the five owner-script sites currently calling
`await handoff._direct(admission.turn_id, reason)`, use exactly:

```python
            await handoff._direct_owned(record, cleanup, reason)
```

Preserve each site's existing indentation and following `applied_scopes.add`.
Exact site inventory:

| Test | Current line |
| --- | --- |
| `test_actual_cleanup_cause_generation_linearizes_at_worker_claim` | 1170 |
| Same test, conditional unapplied-scope branch | 1265 |
| Same test, after follow-up cause acknowledgment | 1279 |
| `test_receipt_preserved_and_late_close_generation_needs_own_ack` | 1434 |
| `test_finish_without_all_scopes_or_cause_ack_keeps_pending` | 1511 |

These tests already label synthetic candidates as bridge mechanics, not authentic
search-source evidence. Keep their explicit scope mutations in the scripted
owner (not the fixture route hook), and do not cite them as the genuine production
unsent-removal positives. The bridge agent owns `_direct_owned` itself.

Inside `test_unmodified_clean_preserves_real_resource_failure_fallback_and_scope_behavior`
replace only `Routes` at line 1590 with:

```python
    class Routes:
        async def close_turn(self, *, turn_id: UUID, reason: str) -> None:
            raise AssertionError("owned resource probe must not use unowned close")

        async def close_owned_turn(
            self,
            *,
            handoff: _OperationHandoff,
            record: _Record,
            cleanup: _Cleanup,
            reason: SearchCloseReason,
        ) -> None:
            handoff._cleanup_owner(record, cleanup)
            assert handoff.routes is self
            calls.append(("routes", reason))
            if mode == "self_join":
                with pytest.raises(RuntimeError, match="search_cleanup_self_join"):
                    await handoff.close(record.admission.turn_id, reason)
            if mode == "wide_scope" and reason == "error":
                handoff._request(record, "privacy_shield")
            if mode == "resource_failure":
                raise RuntimeError("synthetic real resource failure")
```

Leave `Citations`, the task-creation fault, failure identity/coverage assertions,
and genuine `_request`/`failed` flow untouched. This preserves fallback ownership,
self-join and widened-scope behavior without inventing durable source proof.

## 6. Isolated status-write unit fixtures

File: `tests/unit/search/test_status_writes.py`.
Expand the handoff import to `_Cleanup, _OperationHandoff, _Record`; add
`_RouteRemovalToken` to the status import, add
`from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol`, and
add `from tuntun_core.workflows.conversation import SearchCloseReason`.

Replace `_ResourceLifecycle` at line 28 with:

```python
class _ResourceLifecycle:
    async def close_turn(self, *, turn_id: UUID, reason: str) -> None:
        del turn_id, reason

    async def close_owned_turn(
        self,
        *,
        handoff: _OperationHandoff,
        record: _Record,
        cleanup: _Cleanup,
        reason: SearchCloseReason,
    ) -> None:
        handoff._cleanup_owner(record, cleanup)
        assert handoff.routes is self
        raise AssertionError("isolated ownership probe cannot perform owned route cleanup")
```

Append to `_ForbiddenReceiptWriter` at line 36:

```python
    def capture_route_removal_in_uow(
        self, db: UnitOfWorkProtocol, *, preparation: _RouteRemovalToken
    ) -> None:
        raise AssertionError("isolated ownership probe cannot capture route removal")

    def remove_route_source_in_uow(
        self, db: UnitOfWorkProtocol, *, ownership: SearchStatusMutationPermit
    ) -> None:
        raise AssertionError("isolated ownership probe cannot remove route source")
```

`test_actual_request_keeps_six_causes_and_only_two_resource_buckets` deliberately
cancels its already-created wrapper before it starts, then releases only the test
body lifetime. Preserve that teardown. No owned-route success is needed.

The bridge agent separately owns the exact facet inventory assertion currently
named `test_worker_facet_exposes_only_the_three_repository_operations` at line
263. It currently expects only `claim`, `require_claim`, `_record_candidate` and
must be migrated to the settled expanded facet surface. Do not guess that list
or remove the closed-surface assertion in this fixture packet. Likewise the
bridge agent owns exact private slot/permit field assertions affected by its data
model, not these resource doubles.

## 7. Existing container composition evidence (assertions only)

No production container change. If root includes the existing exact composition
test `tests/integration/api/test_guest_bootstrap.py` in the plan, append these
assertions immediately after its existing repository identity assertions around
line 1422:

```python
    assert workflow._handoff.routes is workflow._route_lifecycle
    assert workflow._handoff.citations is workflow._citation_registries
    assert workflow._handoff._uow_factory is workflow._uow_factory
    assert workflow._handoff._status_repository is workflow._status_repository
    assert workflow._handoff.status is core.status_graph["search_status_bridge"]
    assert callable(workflow._route_lifecycle.close_owned_turn)
```

These reuse the actual composed graph. They do not invoke provider, robot or
network leaves, and do not give the lifecycle any new injected dependency.

## Source-only handback and later verification boundaries

- Inspected the complete adopted spec and the exact classes/hooks named above.
- Confirmed `_AsyncOutcomeUoW` is used only for the workflow-local original
  protocol/import, so replacing it there does not accidentally change another
  workflow body type.
- Coordinated exact token/port signatures and narrow original protocol with the
  bridge owner. Handoff implementation and facet inventory remain in that packet.
- Identified five live-owned handoff observers, five scripted owned `_direct`
  calls, two standalone unowned route observers, and unchanged citation observers.
- Root's separate seven-case RED checkpoint modifies persistence/entry-fault test
  sources only; this packet must not be applied as part of that checkpoint.
- No runtime or passing claim is made. Root should first test mandatory method
  validation failures, then apply these migrations with the owned implementation,
  then run the explicitly affected modules and classify inherited Gate B/D
  failures without manufacturing success. This is an interface preparation
  artifact, not an authorization to run commands or commit.
