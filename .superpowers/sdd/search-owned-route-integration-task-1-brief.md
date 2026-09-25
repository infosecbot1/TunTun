# Owned current-route cleanup integration implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development. Execute the one coupled implementation unit below; independent source-only coverage preparation may run alongside it.

**Goal:** Implement the real current-route cleanup path, including its ownership, native transaction lifetime, atomic SQL and unowned bypass barrier; retain the full Phase 1 objective beyond this unit.

**Architecture:** The existing cleanup task owns one separate retained route-removal attempt. The existing repository captures and reopens a complete primitive proof through its own bridge facet; the same native original performs deletion, reconciliation outbox, full release and acknowledgement. The mandatory workflow port reaches that path without granting ownership to old turn-ID callers.

**Tech Stack:** Existing local Python 3.12.14 environment, pytest/asyncio, SQLAlchemy, private migrated SQLCipher, existing typed protocols. A preparatory packet's “Python 3.13” description is not an instruction to install or change the interpreter.

## Global constraints

- Work only in /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition.
- No Git writes/stage/commit/merge/push/PR/cleanup. Preserve all unrelated dirty work.
- No install/download/sync/uv run/network/listener/SSH/VPN/Reachy/provider/native capture/installed DB/Keychain/real credentials.
- Use apply_patch for edits, including before-images, reports and diff artifacts. Existing formatting commands are allowed.
- One implementation agent exclusively owns all source/test edits and all Python/test/static runtime during this task; root and other agents are source-only.
- Use actual migrated private SQLCipher, real signed start/reserve/route producers, actual _request-created cleanup task, native originals and real empty citation manager.
- No optional ownership, fake positive permits/candidates/outcomes, SQL revision refresh, bypass fallback, test-task rescue, cause acknowledgement or terminal cleanup success.
- Both native transaction exit_complete and terminal_release_complete must be true before accepting a terminal outcome. Unknown outcomes and acknowledgement failures retain the same actual owner/original.
- No schema, signing policy, consent timing, identity selection, household API, dependency or container constructor change.
- Historical, consent, receipt/terminal completion, startup, API/UI, identity/privacy and real home/elapsed acceptance remain required parts of full Phase 1.
- The appended source preparations are adopted as complete code inputs for THIS task. Their historical “source-only/not released” wording describes authoring, not a continuing implementation hold after this plan's release.
- Scope is not reduced to passing the seven initial failures. Integrate all supplied tests and code; preserve deeper assertions. Do not claim full-spec acceptance until the remaining terminal-preservation and missing-candidate proof gaps have been closed and root review is clean.

## Task 1: Integrate current owned cleanup and exercise its real native paths

### Files and interfaces

Modify production:
- apps/core/src/tuntun_core/services/search/status_writes.py — closed proof types, separate attempt, facet/owner gates, release acknowledgement and pending retention.
- apps/core/src/tuntun_core/services/search/operation_handoff.py — owned route port, wrappers, both actual cleanup sites, ordinary/route pending finish barrier and fallback retention.
- apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py — exact current capture, reobservation, checked atomic removal and preservation.
- apps/core/src/tuntun_core/services/search/route_authorization.py — same-original shell, exact marker proof and whole-set unowned guard.
- apps/core/src/tuntun_core/services/search/workflow.py — mandatory owned lifecycle and repository ports.

Modify exact test/fixture files from appendices:
- tests/fixtures/search_status_owned.py
- tests/integration/search/test_search_route_persistence.py
- tests/integration/search/test_search_owned_route_entry_faults.py
- tests/integration/search/test_search_status_workflow_shell.py
- tests/integration/search/test_search_status_mutations.py
- tests/integration/search/test_controlled_search_workflow_composition.py
- tests/integration/search/test_search_operation_handoff.py
- tests/integration/search/test_search_status_bridge_transactions.py
- tests/unit/search/test_status_writes.py
- tests/integration/api/test_guest_bootstrap.py (only the supplied existing-composition identity assertions)

Create:
- tests/integration/search/test_search_owned_route_capture_authority.py
- tests/integration/search/test_search_owned_route_delivery.py
- tests/integration/search/test_search_owned_route_empty_released.py

Consumes: already accepted native release observer and shared readonly financial proof. Neither prerequisite is to be reimplemented.
Produces: close_owned_turn(*, handoff, record, cleanup, reason), capture_route_removal_in_uow(db, *, preparation)->None and remove_route_source_in_uow(db, *, ownership)->None, with the exact bridge APIs/types in the appendices.

### Ordered steps

- [ ] Save exact before-images and SHA256 for every existing changed source/test file in .superpowers/sdd/search-owned-route-integration-before/ (preserve paths), and a manifest noting new files absent.
- [ ] Install the SQL/guard, capture, delivery and empty/released tests below, plus the four constructor-negative cases from the interface appendix. Do not migrate production or positive-only fixture interfaces yet.
- [ ] Run the five-module RED command below. Initial expected count is 66 failing behavior executions and four unchanged passes; a different count is not automatically wrong, but every failure must be classified. Fix fixture/import/observer mistakes to reach behavioral RED without weakening assertions. The already accepted seven missing-method failures need no redesign.
- [ ] Apply the complete bridge, repository, shell and interface code appendices as one coordinated integration. Shared type aliases are defined once in status_writes.py, matching literally; _RouteCanonical and _RouteTarget use the repository names. Retain current strict receipt and accounting proof.
- [ ] Apply the exact fixture/observer migrations and the persistence double's six-field marker branches, preserving its four-field receipt branch. Strict/unavailable doubles remain strict; order-only doubles cannot fabricate durable cleanup proof.
- [ ] Run the same focused command GREEN, diagnose actual failures systematically, and fix only the scoped implementation or demonstrated test-construction mistakes. Record each material deviation from code inputs and its evidence.
- [ ] Run the native, bridge and consumer regression command below. Record unchanged Gate B/D failures as incomplete project work, not a passing suite; compare against exact baseline evidence where needed. Do not disable, xfail, remove or manufacture success in those tests.
- [ ] Run Ruff lint/format and mypy on exact changed production/test paths. Formatting is allowed; no environment changes.
- [ ] Self-review the before-relative changes, preserve full before-relative diff and a report at .superpowers/sdd/search-owned-route-integration-task-1-report.md. Report terminal handles, exact commands/counts/warnings/durations and final SHA256. Hand all source/runtime ownership back explicitly.
- [ ] Root independent task review and fresh verification follow. No commit is authorized.

### Exact focused command

```sh
.venv/bin/pytest -q tests/integration/search/test_search_route_persistence.py tests/integration/search/test_search_owned_route_entry_faults.py tests/integration/search/test_search_owned_route_capture_authority.py tests/integration/search/test_search_owned_route_delivery.py tests/integration/search/test_search_owned_route_empty_released.py --tb=short -m 'not live_cloud and not reachy_hardware'
```

### Exact native and consumer regression command

```sh
.venv/bin/pytest -q tests/integration/storage/test_transaction_outcomes.py tests/integration/storage/test_async_transactions.py tests/integration/search/test_search_status_bridge_transactions.py tests/integration/search/test_search_status_route_shell.py tests/integration/search/test_search_unsent_budget_proof.py tests/integration/search/test_search_status_workflow_shell.py tests/integration/search/test_search_status_mutations.py tests/integration/search/test_controlled_search_workflow_composition.py tests/integration/search/test_search_operation_handoff.py tests/unit/search/test_status_writes.py tests/integration/search/test_search_status_graph.py tests/integration/search/test_search_status_answer_path.py tests/integration/api/test_guest_bootstrap.py --tb=short -m 'not live_cloud and not reachy_hardware'
```

Use a narrower named file/node while iterating. Every live session is polled by its exact returned handle until terminal. Never kill/restart based on silence or a timeout.

### Static commands

```sh
.venv/bin/ruff check apps/core/src/tuntun_core/services/search/status_writes.py apps/core/src/tuntun_core/services/search/operation_handoff.py apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py apps/core/src/tuntun_core/services/search/route_authorization.py apps/core/src/tuntun_core/services/search/workflow.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/services/search/status_writes.py apps/core/src/tuntun_core/services/search/operation_handoff.py apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py apps/core/src/tuntun_core/services/search/route_authorization.py apps/core/src/tuntun_core/services/search/workflow.py
MYPYPATH=apps/core/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src .venv/bin/mypy --follow-imports=silent apps/core/src/tuntun_core/services/search/status_writes.py apps/core/src/tuntun_core/services/search/operation_handoff.py apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py apps/core/src/tuntun_core/services/search/route_authorization.py apps/core/src/tuntun_core/services/search/workflow.py
```

Additionally run Ruff check and format --check with the exact changed test/fixture paths above.

## Root assembly self-review (2026-09-23)

- Read adopted spec and all complete bridge/repository/shell/interface/capture/native/SQL code packets; retained native entry fault checkpoint is already independently accepted RED.
- Alias names and primitive tuple positions reconciled. Final _route_ownership_locked compares minted source-fence identity and captured proof-derived sources. Capture/removal returns None; preservation candidate is distinct preserved_sent.
- Root corrected SQL handle_error observation to use worker thread identity (native run_sync uses ThreadPoolExecutor), not asyncio.current_task in a worker.
- Root corrected SQL post-ack assertions to expect cleared original/capture/candidate/ownership references; transaction ID and settlement observations remain retained.
- Root empty/released tests compare full-table snapshots, use real native rolled-back start, real release helper, and actual cleanup owner. Snapshot table comparisons convert the actual tuple result to dict.
- Exact terminal answered/rejected preservation, settled preservation and committed-without-candidate coverage are not yet in these appendices. Root will prepare these alongside implementation. They are acceptance gaps, not exclusions from the adopted behavior or full Phase 1 goal.
- No schema/major design change is introduced. User's small-design delegation permits this integration. Git/external holds take precedence over generic skill commit steps.

---

# Task 1 complete code appendices

Apply code by named file/class anchors, not the draft's stale line numbers. Preserve existing surrounding code. The source-only preparation notes below are historical and superseded by this task release.


## Appendix 1: search-unsent-owned-bridge-code-plan.md

# Owned ordinary route removal: bridge and handoff implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans only after root releases the assembled implementation. This is proposed source in a document, not an implementation release. Steps use checkbox syntax for tracking.

**Goal:** Preserve the actual ordinary cleanup owner's native original and exact source proof through zero-or-one current route removal, full exit and cause-neutral acknowledgement.

**Architecture:** Add one separate bounded route-removal attempt to the existing status slot. The actual handoff owns issuance and original recovery; its existing repository authenticates capture and writes through the same bridge. No independent lifecycle status dependency is introduced.

**Tech Stack:** Existing Python 3.13 services, asyncio ownership, native SQLCipher UoW, existing source/accounting proof and reconciliation outbox.

## Global constraints

- Source-document preparation only. No production/test changes or runtime, Python, test, static, Git, network, install, provider or robot command is authorized by this document.
- Adopted authority is `docs/superpowers/specs/2026-09-23-search-owned-route-removal-design.md`; this is the bridge/handoff part of root's assembled plan.
- The repository packet owns complete source/accounting proof and SQL predicates. Its closed tuple layout below is shared verbatim; there is no codec or caller-supplied source descriptor.
- Historical removal, consent authority and terminal/completion Gate B are not implemented here. Resource success never acknowledges cleanup causes or retires the slot.
- Native outcome/release observations and structural validation occur outside the slot lock. No SQL, callback, await or clock read occurs under it.
- Root remains the only runtime owner. Proposed verification steps are release prerequisites, not claims that they ran.

## File ownership and assembly

This packet changes only `apps/core/src/tuntun_core/services/search/status_writes.py` and `apps/core/src/tuntun_core/services/search/operation_handoff.py` when implementation is separately released. The repository/lifecycle packet owns `search_status_repository.py` and `route_authorization.py`; the interface packet owns `workflow.py` and fixture migration. No production container constructor change is needed.

The companion gate inventory is `.superpowers/sdd/search-unsent-bridge-implementation-map.md`. All names below are fixed interfaces, not alternative proposals.

## Task 1: Closed state and primitive proof boundary

**Files:** Modify `apps/core/src/tuntun_core/services/search/status_writes.py`.

**Interfaces:** Produces `_RouteRemovalToken`, `_RouteRemovalScope`, `_RouteRemovalCapture`, `_RouteOriginalUoW`, `_RouteRemovalAck` and the structural validator consumed by the bridge. Repository proof remains responsible for authentic source, field-specific literal and temporal relations before calling the facet.

- [ ] Add `cast` to typing imports, import `utc_storage, parse_utc_storage` from `services.storage_time`, and import `AsyncUnitOfWorkReleaseSource` from transaction protocols.
- [ ] Add the following closed aliases and state immediately after the existing permit/cursor/attempt declarations, before helper functions. Forward annotations already exist. Add the two fields shown to `_StatusSlot`.

```python
_MAX_SQL_INT = (1 << 63) - 1
type _UuidBytes = bytes
type _StoredUtc = str
type _RouteRemovalSources = tuple[
    _UuidBytes | None, _UuidBytes | None, _UuidBytes | None,
    _UuidBytes | None, _UuidBytes | None, _UuidBytes | None,
]
type _RouteRemovalCursor = tuple[
    _UuidBytes, _UuidBytes, int, int, str, bool, bool,
    _RouteRemovalSources, str | None, _UuidBytes | None,
]
type _RouteRemovalScope = tuple[
    _UuidBytes, _UuidBytes, int | None, _UuidBytes, _UuidBytes,
    _StoredUtc, _RouteRemovalCursor | None,
]
type _RouteCanonical = tuple[str, bytes, int, _StoredUtc]
type _RouteIndex12 = tuple[
    bytes, bytes, bytes, bytes, str, bytes | None, str,
    bytes | None, int | None, int, str | None, int | None,
]
type _RouteHousehold4 = tuple[bytes, int, bytes | None, int | None]
type _RouteCurrent15 = tuple[
    bytes, bytes, int, bytes, bytes | None, int, str, int, int,
    str, str, bytes | None, bytes | None, bytes | None, bytes | None,
]
type _RouteBudget13 = tuple[
    str, str, str, str, str, str, str, str, int, str,
    int | None, str | None, str | None,
]
type _RouteMarker6 = tuple[str, str, str, str, str, str]
type _RouteCall19 = tuple[
    str, str, str, str, str, str, str, str, str | None, str,
    str, str, str, int, str, str | None, str | None, str | None, str | None,
]
type _RouteAccounting12 = tuple[
    bytes, bytes | None, bytes | None, str, str, str, str | None,
    str, str | None, str | None, int, int | None,
]
type _RouteReceipt8 = tuple[bytes, bytes, bytes, bytes, bytes, bytes, str, str]
type _RouteReceiptProof = tuple[str, bytes, int, str, _RouteReceipt8]
type _RouteCost20 = tuple[
    str, str, str, int, int, str, str | None, str | None, str | None, str | None,
    str, str, int, int, int, str, str, str, str, str,
]
type _RoutePreservedProof = tuple[_RouteReceiptProof | None, _RouteCost20 | None]
type _RouteTarget = tuple[
    _RouteCanonical, _RouteIndex12, _RouteHousehold4, _RouteCurrent15, _RouteBudget13,
    tuple[_RouteMarker6, ...], tuple[_RouteCall19, ...], _RouteAccounting12,
    _RoutePreservedProof, str, bytes, bytes | None, bool,
]
type _RouteRemovalCapture = tuple[
    Literal["empty", "unsent", "preserved"], _RouteRemovalScope,
    tuple[_RouteCanonical, ...], tuple[_RouteIndex12, ...],
    _RouteHousehold4 | None, _RouteCurrent15 | None, _RouteTarget | None,
]
type _RouteRemovalAck = Literal[
    "committed", "checked_empty", "rolled_back", "not_started",
    "no_transaction", "unresolved",
]


class _RouteOriginalUoW(_AsyncOutcomeUoW, AsyncUnitOfWorkReleaseSource, Protocol):
    async def aclose(self) -> None: ...


@dataclass(frozen=True, slots=True, init=False, eq=False, repr=False)
class _RouteRemovalToken:
    _issuer_id: UUID
    _process_epoch: UUID
    _owner_nonce: UUID
    _attempt_nonce: UUID
    _scope: _RouteRemovalScope

    def __init__(self) -> None:
        raise TypeError("search_status_preparation_opaque")


@dataclass(slots=True)
class _RouteRemovalAttempt:
    token: _RouteRemovalToken
    owner_ref: weakref.ReferenceType[asyncio.Task[object]]
    settlement: asyncio.Future[None]
    start: SearchStatusStartPermit
    cursor: _Cursor | None
    scope: _RouteRemovalScope
    original: _RouteOriginalUoW | None = None
    entry_settled: bool = False
    bound: bool = False
    transaction_id: UUID | None = None
    capture_started: bool = False
    capture_stored: bool = False
    capture: _RouteRemovalCapture | None = None
    sealed: bool = False
    ownership: SearchStatusMutationPermit | None = None
    source_fence: SearchStatusSourceFence | None = None
    expected_sources: _SourceIds | None = None
    claimed: bool = False
    candidate: _Candidate | Literal["preserved_sent"] | None = None

    @property
    def owner(self) -> asyncio.Task[object] | None:
        return self.owner_ref()


# Add to _StatusSlot; the aliases/classes above may appear later in the module.
route_removal: _RouteRemovalAttempt | None = None
route_removal_ack: tuple[_RouteRemovalToken, _RouteRemovalAck] | None = None
```

`capture[0]` is the single classification source; avoid duplicating a mutable classification field. A token carries only its bounded primitive query scope, never the `_Cursor`/slot/task/original. The attempt separately retains that exact scope reference, so same-token replacement of `_scope` is rejected too. The owner is weak; the original remains strong until known full exit. The last acknowledgement retains only token/disposition, not the attempt or object cursor.

- [ ] Add the following helpers. `_rr_row` is a structural boundary, not a second accounting parser: `u` is exact nonzero UUID bytes, `i` bounded exact SQL integer, `b` exact bool, `s` bounded exact string, `t` canonical UTC storage string, `x` exact bounded source bytes. Uppercase denotes nullable. Exact financial states, canonical string UUIDs, source bindings and per-field time bounds remain mandatory in the repository's proof before store/claim. The bridge separately validates every value it uses for authority.

```python
def _rr_tuple(value: object, size: int) -> tuple[object, ...]:
    if type(value) is not tuple or len(value) != size:
        _reject()
    return cast(tuple[object, ...], value)


def _rr_leaf(value: object, kind: str) -> None:
    if kind.isupper() and value is None:
        return
    kind = kind.lower()
    if kind == "u":
        valid = type(value) is bytes and len(value) == 16 and value != bytes(16)
    elif kind == "i":
        valid = type(value) is int and 0 <= value <= _MAX_SQL_INT
    elif kind == "b":
        valid = type(value) is bool
    elif kind == "s":
        valid = type(value) is str and len(value) <= 65_536
    elif kind == "x":
        valid = type(value) is bytes and 1 <= len(value) <= 65_536
    elif kind == "t":
        valid = type(value) is str and len(value) == 27
        if valid:
            try:
                valid = utc_storage(parse_utc_storage(cast(str, value))) == value
            except (TypeError, ValueError):
                valid = False
    else:
        raise AssertionError("closed route removal schema")
    if not valid:
        _reject()


def _rr_row(value: object, schema: str) -> tuple[object, ...]:
    row = _rr_tuple(value, len(schema))
    for item, kind in zip(row, schema, strict=True):
        _rr_leaf(item, kind)
    return row


def _rr_inventory(value: object, schema: str) -> None:
    if type(value) is not tuple or len(value) > 1:
        _reject()
    for row in value:
        _rr_row(row, schema)


def _rr_scope_values(value: object) -> None:
    scope = _rr_tuple(value, 7)
    for item, kind in zip(scope[:6], "uuIuut", strict=True):
        _rr_leaf(item, kind)
    cursor = scope[6]
    if cursor is None:
        if scope[2] is not None:
            _reject()
        return
    cursor = _rr_tuple(cursor, 10)
    for item, kind in zip(cursor[:7], "uuiisbb", strict=True):
        _rr_leaf(item, kind)
    _rr_row(cursor[7], "UUUUUU")
    _rr_leaf(cursor[8], "S")
    _rr_leaf(cursor[9], "U")
    if (
        cursor[:2] != scope[:2]
        or cursor[2] != scope[2]
        or cast(int, cursor[2]) < 1
        or cursor[4] not in _ACTIVE | _TERMINAL | {"closing"}
        or cursor[8] not in {None, "receipt", "approved_audit"}
        or (cursor[8] is None) != (cursor[9] is None)
    ):
        _reject()
    sources = cast(_RouteRemovalSources, cursor[7])
    if (
        (sources[1] is not None and sources[0] is None)
        or (sources[2] is not None and sources[1] is None)
        or (cursor[8] == "receipt" and cursor[9] != sources[2])
        or (cursor[8] == "approved_audit" and cursor[9] != sources[5])
    ):
        _reject()


def _route_capture_values(value: object) -> None:
    capture = _rr_tuple(value, 7)
    _rr_leaf(capture[0], "s")
    if capture[0] not in {"empty", "unsent", "preserved"}:
        _reject()
    _rr_scope_values(capture[1])
    _rr_inventory(capture[2], "sxit")
    _rr_inventory(capture[3], "uuuutUsUIiSI")
    if capture[4] is not None:
        _rr_row(capture[4], "uiUI")
    if capture[5] is not None:
        _rr_row(capture[5], "uuiuUisiittUUUU")
    target = capture[6]
    if capture[0] == "empty":
        if capture[2] != () or capture[3] != () or target is not None:
            _reject()
        return
    target = _rr_tuple(target, 13)
    canonical = _rr_row(target[0], "sxit")
    index = _rr_row(target[1], "uuuutUsUIiSI")
    _rr_row(target[2], "uiUI")
    current = _rr_row(target[3], "uuiuUisiittUUUU")
    _rr_row(target[4], "ssssssssi sISS".replace(" ", ""))
    _rr_inventory(target[5], "ssssst")
    _rr_inventory(target[6], "ssssssssSssssi sSSSS".replace(" ", ""))
    accounting = _rr_row(target[7], "uUUsssStTTiI")
    preserved = _rr_tuple(target[8], 2)
    if preserved[0] is not None:
        receipt = _rr_tuple(preserved[0], 5)
        _rr_row(receipt[:4], "sxit")
        _rr_row(receipt[4], "uuuuuust")
        if len(cast(str, receipt[0])) > 128 or len(cast(bytes, receipt[1])) > 32_768 or receipt[2] != 1:
            _reject()
    if preserved[1] is not None:
        _rr_row(preserved[1], "sssiisSSSSssiiisssst")
    _rr_leaf(target[9], "s")
    _rr_leaf(target[10], "u")
    _rr_leaf(target[11], "U")
    _rr_leaf(target[12], "b")
    if (
        len(cast(str, canonical[0])) > 128
        or canonical[2] != 1
        or capture[2] != (target[0],)
        or capture[3] != (target[1],)
        or capture[4] != target[2]
        or capture[5] != target[3]
        or index[6] != "admission_sequence"
        or index[8] is None or cast(int, index[8]) < 1
        or index[11] not in (0, 1)
        or cast(int, current[2]) < 1
        or current[7] not in (0, 1)
        or current[8] not in (0, 1)
        or index[10] not in _ACTIVE | _TERMINAL | {"closing"}
        or current[6] not in _ACTIVE | _TERMINAL | {"closing"}
        or target[9] not in {"unconsumed", "consumed", "preserved"}
        or (capture[0] == "preserved") != (target[9] == "preserved")
        or accounting[1] != target[11]
    ):
        _reject()


def _route_scope(start: SearchStatusStartPermit, cursor: _Cursor | None) -> _RouteRemovalScope:
    primitive: _RouteRemovalCursor | None = None
    if cursor is not None:
        sources = cursor.sources
        primitive = (
            cursor.key.household_id.bytes, cursor.key.operation_id.bytes,
            cursor.key.admission_sequence, cursor.revision, cursor.phase,
            cursor.validation_entered, cursor.cleanup_complete,
            (
                None if sources.reservation_id is None else sources.reservation_id.bytes,
                None if sources.route_authorization_id is None else sources.route_authorization_id.bytes,
                None if sources.receipt_id is None else sources.receipt_id.bytes,
                None if sources.provider_call_id is None else sources.provider_call_id.bytes,
                None if sources.cost_ledger_id is None else sources.cost_ledger_id.bytes,
                None if sources.decision_audit_receipt_id is None else sources.decision_audit_receipt_id.bytes,
            ),
            cursor.terminal_source_kind,
            None if cursor.terminal_source_id is None else cursor.terminal_source_id.bytes,
        )
    scope: _RouteRemovalScope = (
        start._household_id.bytes, start._operation_id.bytes,
        None if cursor is None else cursor.key.admission_sequence,
        start._turn_id.bytes, start._context_session_id.bytes,
        utc_storage(start._admitted_at), primitive,
    )
    _rr_scope_values(scope)
    return scope


def _route_release(original: _RouteOriginalUoW) -> bool:
    if not isinstance(original, AsyncUnitOfWorkProtocol) or not isinstance(original, AsyncUnitOfWorkReleaseSource):
        _reject()
    release = original.terminal_release_complete
    if type(release) is not bool:
        _reject()
    return release


def _route_observation(original: _RouteOriginalUoW) -> tuple[TransactionOutcome | None, bool]:
    return _outcome(original), _route_release(original)


def _route_active(outcome: TransactionOutcome | None, release: bool = False) -> TransactionOutcome:
    if outcome is None or outcome.state != "active" or outcome.exit_complete or release:
        _reject()
    return outcome


def _route_sources(capture: _RouteRemovalCapture) -> _SourceIds:
    target = capture[6]
    assert target is not None
    accounting = target[7]
    return _SourceIds(
        reservation_id=UUID(bytes=accounting[0]),
        provider_call_id=None if target[11] is None else UUID(bytes=target[11]),
        cost_ledger_id=None if accounting[2] is None else UUID(bytes=accounting[2]),
    )


def _route_sources_match(value: _SourceIds | None, expected: _RouteRemovalSources) -> bool:
    if type(value) is not _SourceIds:
        return False
    actual = (
        value.reservation_id, value.route_authorization_id, value.receipt_id,
        value.provider_call_id, value.cost_ledger_id, value.decision_audit_receipt_id,
    )
    for identity, primitive in zip(actual, expected, strict=True):
        if primitive is None:
            if identity is not None:
                return False
        elif type(identity) is not UUID or identity.bytes != primitive:
            return False
    return True


def _route_cursor(candidate: _Candidate) -> _Cursor:
    assert candidate.key is not None and candidate.revision is not None
    assert candidate.phase is not None and candidate.validation_entered is not None
    assert candidate.cleanup_complete is not None
    return _Cursor(
        candidate.key, candidate.revision, candidate.phase,
        candidate.validation_entered, candidate.cleanup_complete, candidate.sources,
        candidate.terminal_source_kind, candidate.terminal_source_id,
    )
```

No proof time is compared to a new clock sample in the bridge. In particular marker expiry is future-capable and compared to the authentic route expiry by the repository; it is not an observed past event.

### Task 1 release checks

- [ ] Root verifies the shared alias field positions against the repository packet, including nullable admission sequence and original terminal session semantics.
- [ ] Root adds genuine rejection cases for nested nonexact tuple/leaf types and duplicate store; bridge primitive comparisons cannot call user equality under the lock.
- [ ] Root retains existing proof tests; this packet introduces no replacement accounting validator.

## Task 2: Actual-owner bridge and worker methods

**Files:** Modify `apps/core/src/tuntun_core/services/search/status_writes.py`.

**Interfaces:** Produces all loop methods used by the handoff wrappers in Task 3 and the six worker methods used by the repository. Ordinary `_Ack` and ordinary candidate semantics remain unchanged.

- [ ] Add this relation helper after Task 1's helpers. It compares only previously validated primitive capture and retained immutable slot values, not SQL rows. It deliberately does not require unsent accounting IDs to equal stale cursor accounting IDs.

```python
def _route_capture_relation(attempt: _RouteRemovalAttempt, capture: _RouteRemovalCapture) -> None:
    if capture[1] != attempt.scope:
        _reject()
    cursor = attempt.cursor
    primitive = attempt.scope[6]
    if cursor is None:
        if primitive is not None or capture[0] != "empty":
            _reject()
        return
    assert primitive is not None
    current = capture[5]
    if current is None:
        _reject()
    assert current is not None
    sources = primitive[7]
    if (
        current[0] != primitive[0] or current[1] != primitive[1]
        or current[2] != primitive[2] or current[3] != attempt.scope[3]
        or current[4] != (None if cursor.phase in _TERMINAL else attempt.scope[4])
        or current[5] != primitive[3] or current[6] != primitive[4]
        or current[7] != int(primitive[5]) or current[8] != int(primitive[6])
        or current[9] != attempt.scope[5]
        or current[11:15] != (sources[0], sources[1], sources[2], sources[5])
    ):
        _reject()
    if capture[0] == "empty":
        if sources[1] is not None or sources[2] is not None:
            _reject()
        return
    target = capture[6]
    assert target is not None
    index = target[1]
    if (
        sources[1] is None or sources[0] is None
        or index[:4] != (sources[1], primitive[0], attempt.scope[3], sources[0])
        or index[5] != sources[2] or index[6] != "admission_sequence"
        or index[7:12] != (primitive[1], primitive[2], primitive[3], primitive[4], int(primitive[5]))
        or target[7][0] != sources[0]
    ):
        _reject()
    if capture[0] == "unsent" and (
        sources[2] is not None or sources[5] is not None
        or primitive[8] is not None or primitive[9] is not None
        or cursor.cleanup_complete or target[8] != (None, None)
    ):
        _reject()
```

- [ ] Add these six forwarding methods to `_WorkerFacet`. The original three ordinary methods stay present.

```python
def require_route_original(
    self, token: _RouteRemovalToken, transaction: UnitOfWorkProtocol
) -> _RouteRemovalScope:
    return self.__bridge._route_worker_read(token, transaction)

def _record_route_capture(
    self, token: _RouteRemovalToken, transaction: UnitOfWorkProtocol,
    *, capture: _RouteRemovalCapture,
) -> None:
    self.__bridge._route_worker_store(token, transaction, capture=capture)

def route_removal_write_capture(
    self, ownership: SearchStatusMutationPermit, transaction: UnitOfWorkProtocol
) -> _RouteRemovalCapture:
    return self.__bridge._route_worker_capture(ownership, transaction)

def claim_route_removal(
    self, ownership: SearchStatusMutationPermit, transaction: UnitOfWorkProtocol,
    *, observed_capture: _RouteRemovalCapture,
) -> None:
    self.__bridge._route_worker_claim(ownership, transaction, observed_capture=observed_capture)

def require_route_removal_claim(
    self, ownership: SearchStatusMutationPermit, transaction: UnitOfWorkProtocol
) -> None:
    self.__bridge._route_worker_require(ownership, transaction)

def _record_route_removal_candidate(
    self, ownership: SearchStatusMutationPermit, transaction: UnitOfWorkProtocol,
    *, candidate: _Candidate | Literal["preserved_sent"],
) -> None:
    self.__bridge._route_worker_candidate(ownership, transaction, candidate=candidate)
```

- [ ] Add the following methods to `_SearchStatusBridge`. `_route_locked` is called only while holding its lock. Its worker variant does not call `asyncio.current_task()` in a native worker; native `run_sync` enforces the original's actual task and the facet matches the real transaction ID.

```python
def _route_locked(
    self, slot: _StatusSlot, token: _RouteRemovalToken,
    owner: asyncio.Task[object] | None = None, *, worker: bool = False,
) -> _RouteRemovalAttempt:
    self._current(slot)
    attempt = slot.route_removal
    if (
        type(token) is not _RouteRemovalToken or attempt is None
        or attempt.token is not token or slot.attempt is not None
        or not slot.closing or slot.finish_attempted
        or slot.start is not attempt.start or slot.cursor is not attempt.cursor
        or token._scope is not attempt.scope or attempt.owner is None
        or (not worker and (owner is None or attempt.owner is not owner))
    ):
        _reject()
    assert attempt is not None
    return attempt


def _route_ownership_locked(
    self, slot: _StatusSlot, ownership: SearchStatusMutationPermit,
) -> _RouteRemovalAttempt:
    attempt = slot.route_removal
    if attempt is None:
        _reject()
    assert attempt is not None
    attempt = self._route_locked(slot, attempt.token, worker=True)
    cursor, capture, fence = attempt.cursor, attempt.capture, attempt.source_fence
    if (
        type(ownership) is not SearchStatusMutationPermit
        or attempt.ownership is not ownership or not attempt.sealed
        or not attempt.capture_stored or capture is None or capture[0] == "empty"
        or cursor is None or type(fence) is not SearchStatusSourceFence
        or ownership._source_fence is not fence
        or ownership._sources is not attempt.expected_sources
        or ownership._issuer_id is not self._issuer
        or ownership._process_epoch is not self.process_epoch
        or ownership._owner_nonce is not attempt.start._owner_nonce
        or type(ownership._owner_kind) is not str or ownership._owner_kind != "lifecycle"
        or type(ownership._event) is not str or ownership._event != "remove_route_source"
        or ownership._key is not cursor.key
        or type(ownership._expected_revision) is not int
        or ownership._expected_revision != cursor.revision
        or ownership._turn_id is not attempt.start._turn_id
        or ownership._context_session_id is not attempt.start._context_session_id
        or ownership._cause_generation is not None or ownership._causes is not None
        or ownership._reservation_input is not None or ownership._receipt_input is not None
    ):
        _reject()
    assert cursor is not None and capture is not None and fence is not None
    target = capture[6]
    assert target is not None
    assert attempt.scope[6] is not None
    expected = (
        (target[7][0], None, None, target[11], target[7][2], None)
        if capture[0] == "unsent" else attempt.scope[6][7]
    )
    if (
        ownership._route_input is not target[0][1]
        or fence.legacy_key is not None or fence.operation_key is not cursor.key
        or type(fence.route_authorization_id) is not UUID
        or fence.route_authorization_id.bytes != target[1][0]
        or type(fence.index_revision) is not int or fence.index_revision != cursor.revision
        or type(fence.current_revision) is not int or fence.current_revision != cursor.revision
        or not _route_sources_match(attempt.expected_sources, expected)
    ):
        _reject()
    return attempt


def _route_worker_locked(
    self, outcome: TransactionOutcome,
    authority: _RouteRemovalToken | SearchStatusMutationPermit,
) -> _RouteRemovalAttempt:
    slot = self._slot
    if slot is None:
        _reject()
    assert slot is not None
    if type(authority) is _RouteRemovalToken:
        attempt = self._route_locked(slot, authority, worker=True)
    elif type(authority) is SearchStatusMutationPermit:
        attempt = self._route_ownership_locked(slot, authority)
    else:
        _reject()
    if (
        attempt.original is None or not attempt.entry_settled or not attempt.bound
        or attempt.transaction_id != outcome.transaction_id
    ):
        _reject()
    return attempt


def _prepare_route_removal(
    self, slot: _StatusSlot, owner: asyncio.Task[object] | None,
) -> _RouteRemovalToken:
    if owner is None:
        _reject()
    settlement = asyncio.get_running_loop().create_future()
    owner_ref = weakref.ref(owner)
    with self._lock:
        self._current(slot)
        if (
            not slot.closing or slot.finish_attempted or slot.attempt is not None
            or slot.route_removal is not None or slot.start is None
            or (slot.cursor is not None and slot.cursor.cleanup_complete)
        ):
            _reject()
        start, cursor = slot.start, slot.cursor
    assert start is not None
    scope = _route_scope(start, cursor)
    token = object.__new__(_RouteRemovalToken)
    for name, value in (
        ("_issuer_id", self._issuer), ("_process_epoch", self.process_epoch),
        ("_owner_nonce", start._owner_nonce), ("_attempt_nonce", uuid4()), ("_scope", scope),
    ):
        object.__setattr__(token, name, value)
    attempt = _RouteRemovalAttempt(token, owner_ref, settlement, start, cursor, scope)
    with self._lock:
        self._current(slot)
        if (
            not slot.closing or slot.finish_attempted or slot.attempt is not None
            or slot.route_removal is not None or slot.start is not start or slot.cursor is not cursor
        ):
            _reject()
        previous_ack = slot.route_removal_ack
        slot.route_removal_ack = None
        slot.route_removal = attempt
    del previous_ack
    return token


def _note_route_original(
    self, slot: _StatusSlot, token: _RouteRemovalToken,
    owner: asyncio.Task[object] | None, original: _RouteOriginalUoW,
) -> None:
    # The returned original is retained BEFORE protocol/property observation.
    with self._lock:
        attempt = self._route_locked(slot, token, owner)
        if original is None or attempt.original is not None or attempt.entry_settled or attempt.capture_started:
            _reject()
        attempt.original = original


def _bind_route_original(
    self, slot: _StatusSlot, token: _RouteRemovalToken,
    owner: asyncio.Task[object] | None, original: _RouteOriginalUoW,
) -> None:
    with self._lock:
        attempt = self._route_locked(slot, token, owner)
        if attempt.original is not original or attempt.entry_settled or attempt.bound:
            _reject()
    outcome, release = _route_observation(original)
    active = _route_active(outcome, release)
    with self._lock:
        if self._route_locked(slot, token, owner) is not attempt or attempt.original is not original:
            _reject()
        if attempt.entry_settled or attempt.bound or attempt.transaction_id is not None:
            _reject()
        attempt.transaction_id = active.transaction_id
        attempt.entry_settled = True
        attempt.bound = True


def _route_entry_failed(
    self, slot: _StatusSlot, token: _RouteRemovalToken,
    owner: asyncio.Task[object] | None, original: _RouteOriginalUoW,
) -> None:
    with self._lock:
        attempt = self._route_locked(slot, token, owner)
        if attempt.original is not original or attempt.bound or attempt.claimed or attempt.candidate is not None:
            _reject()
        attempt.entry_settled = True
    # A getter failure leaves entry settled and the exact original retained.
    outcome = _outcome(original)
    with self._lock:
        if self._route_locked(slot, token, owner) is not attempt or attempt.original is not original or attempt.bound:
            _reject()
        if outcome is not None:
            if attempt.transaction_id is not None and attempt.transaction_id != outcome.transaction_id:
                _reject()
            attempt.transaction_id = outcome.transaction_id


def _seal_route_removal(
    self, slot: _StatusSlot, token: _RouteRemovalToken,
    owner: asyncio.Task[object] | None,
) -> SearchStatusMutationPermit | None:
    with self._lock:
        attempt = self._route_locked(slot, token, owner)
        original, capture, cursor = attempt.original, attempt.capture, attempt.cursor
        if original is None or not attempt.bound or not attempt.entry_settled or not attempt.capture_stored or capture is None or attempt.sealed:
            _reject()
    assert original is not None and capture is not None
    outcome, release = _route_observation(original)
    active = _route_active(outcome, release)
    _route_capture_values(capture)
    _route_capture_relation(attempt, capture)
    ownership: SearchStatusMutationPermit | None = None
    fence: SearchStatusSourceFence | None = None
    expected_sources: _SourceIds | None = None
    if capture[0] != "empty":
        assert cursor is not None and capture[6] is not None
        target = capture[6]
        fence = SearchStatusSourceFence(None, cursor.key, UUID(bytes=target[1][0]), cursor.revision, cursor.revision)
        expected_sources = _route_sources(capture) if capture[0] == "unsent" else cursor.sources
        ownership = _mint(
            SearchStatusMutationPermit,
            _issuer_id=self._issuer, _process_epoch=self.process_epoch,
            _owner_nonce=attempt.start._owner_nonce, _owner_kind="lifecycle",
            _key=cursor.key, _expected_revision=cursor.revision, _event="remove_route_source",
            _sources=expected_sources, _source_fence=fence,
            _turn_id=attempt.start._turn_id, _context_session_id=attempt.start._context_session_id,
            _cause_generation=None, _causes=None,
            _reservation_input=None, _route_input=target[0][1], _receipt_input=None,
        )
    with self._lock:
        if (
            self._route_locked(slot, token, owner) is not attempt
            or attempt.original is not original or attempt.capture is not capture
            or attempt.sealed or not attempt.bound or not attempt.entry_settled
            or attempt.transaction_id != active.transaction_id
        ):
            _reject()
        attempt.ownership = ownership
        attempt.source_fence = fence
        attempt.expected_sources = expected_sources
        attempt.sealed = True
    return ownership


def _route_worker_read(self, token: _RouteRemovalToken, transaction: UnitOfWorkProtocol) -> _RouteRemovalScope:
    outcome = _route_active(_outcome(transaction))
    with self._lock:
        attempt = self._route_worker_locked(outcome, token)
        if attempt.capture_started or attempt.capture_stored or attempt.sealed:
            _reject()
        attempt.capture_started = True
        return attempt.scope


def _route_worker_store(
    self, token: _RouteRemovalToken, transaction: UnitOfWorkProtocol,
    *, capture: _RouteRemovalCapture,
) -> None:
    _route_capture_values(capture)
    outcome = _route_active(_outcome(transaction))
    with self._lock:
        attempt = self._route_worker_locked(outcome, token)
        if not attempt.capture_started or attempt.capture_stored or attempt.sealed or attempt.claimed:
            _reject()
        _route_capture_relation(attempt, capture)
        attempt.capture = capture
        attempt.capture_stored = True


def _route_worker_capture(
    self, ownership: SearchStatusMutationPermit, transaction: UnitOfWorkProtocol,
) -> _RouteRemovalCapture:
    outcome = _route_active(_outcome(transaction))
    with self._lock:
        attempt = self._route_worker_locked(outcome, ownership)
        if attempt.claimed or attempt.candidate is not None:
            _reject()
        assert attempt.capture is not None
        return attempt.capture


def _route_worker_claim(
    self, ownership: SearchStatusMutationPermit, transaction: UnitOfWorkProtocol,
    *, observed_capture: _RouteRemovalCapture,
) -> None:
    _route_capture_values(observed_capture)
    outcome = _route_active(_outcome(transaction))
    with self._lock:
        attempt = self._route_worker_locked(outcome, ownership)
        if attempt.claimed or attempt.candidate is not None or attempt.capture != observed_capture:
            _reject()
        attempt.claimed = True


def _route_worker_require(self, ownership: SearchStatusMutationPermit, transaction: UnitOfWorkProtocol) -> None:
    outcome = _route_active(_outcome(transaction))
    with self._lock:
        attempt = self._route_worker_locked(outcome, ownership)
        if not attempt.claimed:
            _reject()


def _route_worker_candidate(
    self, ownership: SearchStatusMutationPermit, transaction: UnitOfWorkProtocol,
    *, candidate: _Candidate | Literal["preserved_sent"],
) -> None:
    if type(candidate) is _Candidate:
        _candidate_values(candidate)
    elif type(candidate) is not str or candidate != "preserved_sent":
        _reject()
    outcome = _route_active(_outcome(transaction))
    with self._lock:
        attempt = self._route_worker_locked(outcome, ownership)
        capture, cursor = attempt.capture, attempt.cursor
        if not attempt.claimed or attempt.candidate is not None or capture is None or cursor is None:
            _reject()
        assert capture is not None and cursor is not None
        if capture[0] == "preserved":
            if type(candidate) is not str or candidate != "preserved_sent":
                _reject()
        else:
            if type(candidate) is not _Candidate:
                _reject()
            assert isinstance(candidate, _Candidate)
            if (
                capture[0] != "unsent" or candidate.key != cursor.key
                or cursor.revision >= _MAX_SQL_INT or candidate.revision != cursor.revision + 1
                or candidate.phase != "closing" or candidate.validation_entered != cursor.validation_entered
                or candidate.cleanup_complete or candidate.sources != attempt.expected_sources
                or candidate.terminal_source_kind is not None or candidate.terminal_source_id is not None
            ):
                _reject()
        attempt.candidate = candidate


def _route_effect(
    self, slot: _StatusSlot, token: _RouteRemovalToken,
    owner: asyncio.Task[object] | None,
) -> tuple[Literal["unsent", "sent"], UUID, tuple[UUID, ...]]:
    with self._lock:
        attempt = self._route_locked(slot, token, owner)
        original = attempt.original
        if original is None or attempt.ownership is None:
            _reject()
    assert original is not None
    observed, release = _route_observation(original)
    active = _route_active(observed, release)
    with self._lock:
        if self._route_locked(slot, token, owner) is not attempt or attempt.original is not original:
            _reject()
        assert attempt.ownership is not None
        self._route_ownership_locked(slot, attempt.ownership)
        if not attempt.bound or not attempt.entry_settled or attempt.transaction_id != active.transaction_id or not attempt.claimed or attempt.candidate is None:
            _reject()
        capture = attempt.capture
    assert capture is not None and capture[6] is not None
    target = capture[6]
    subject = UUID(bytes=target[10])
    if capture[0] == "unsent":
        return "unsent", subject, (UUID(bytes=target[1][0]),)
    return "sent", subject, ()


def _ack_route_original(
    self, slot: _StatusSlot, token: _RouteRemovalToken,
    owner: asyncio.Task[object] | None,
) -> _RouteRemovalAck:
    with self._lock:
        self._current(slot)
        if slot.route_removal is None:
            if slot.route_removal_ack is not None and slot.route_removal_ack[0] is token:
                return slot.route_removal_ack[1]
            _reject()
        attempt = self._route_locked(slot, token, owner)
        original = attempt.original
        if original is None:
            return "unresolved"
    assert original is not None
    outcome = _outcome(original)
    # Pin a genuine failed-entry ID before a release observer can itself raise.
    with self._lock:
        if self._route_locked(slot, token, owner) is not attempt or attempt.original is not original:
            _reject()
        if attempt.entry_settled and not attempt.bound and attempt.transaction_id is None and outcome is not None:
            attempt.transaction_id = outcome.transaction_id
    release = _route_release(original)
    result: _RouteRemovalAck = "unresolved"
    installed: _Cursor | None = None
    # Construct the immutable replacement outside the lock; identity is rechecked below.
    if type(attempt.candidate) is _Candidate:
        installed = _route_cursor(attempt.candidate)
    with self._lock:
        if self._route_locked(slot, token, owner) is not attempt or attempt.original is not original:
            _reject()
        if attempt.entry_settled and not attempt.bound and attempt.transaction_id is None and outcome is not None:
            attempt.transaction_id = outcome.transaction_id
        if release and attempt.entry_settled:
            if outcome is None:
                if not attempt.bound and attempt.transaction_id is None:
                    result = "no_transaction"
            elif outcome.transaction_id == attempt.transaction_id and outcome.exit_complete:
                if outcome.state == "not_started" and not attempt.bound:
                    result = "not_started"
                elif outcome.state == "rolled_back":
                    result = "rolled_back"
                    if attempt.bound and attempt.sealed and attempt.capture is not None and attempt.capture[0] == "empty":
                        result = "checked_empty"
                elif (
                    outcome.state == "committed" and attempt.bound and attempt.sealed
                    and attempt.claimed and attempt.ownership is not None and attempt.capture is not None
                ):
                    self._route_ownership_locked(slot, attempt.ownership)
                    if attempt.capture[0] == "unsent" and type(attempt.candidate) is _Candidate and installed is not None:
                        slot.cursor = installed
                        result = "committed"
                    elif attempt.capture[0] == "preserved" and type(attempt.candidate) is str and attempt.candidate == "preserved_sent":
                        result = "committed"
        if result != "unresolved":
            slot.route_removal_ack = (token, result)
            slot.route_removal = None
    # Keep attempt reachable through the end of the lock; release native and proof refs here.
    if result != "unresolved":
        attempt.original = None
        attempt.capture = None
        attempt.candidate = None
        attempt.ownership = None
        attempt.source_fence = None
        attempt.expected_sources = None
    if (result != "unresolved" or (outcome is not None and outcome.state != "active")) and not attempt.settlement.done():
        attempt.settlement.set_result(None)
    return result


def _abandon_route_preparation(
    self, slot: _StatusSlot, token: _RouteRemovalToken,
    owner: asyncio.Task[object] | None,
) -> None:
    with self._lock:
        attempt = self._route_locked(slot, token, owner)
        if attempt.original is not None or attempt.entry_settled or attempt.capture_started or attempt.claimed:
            _reject()
        slot.route_removal_ack = (token, "no_transaction")
        slot.route_removal = None
    if not attempt.settlement.done():
        attempt.settlement.set_result(None)


def _route_recovery_failed(
    self, slot: _StatusSlot, token: _RouteRemovalToken,
    owner: asyncio.Task[object] | None,
) -> None:
    with self._lock:
        attempt = self._route_locked(slot, token, owner)
    if not attempt.settlement.done():
        attempt.settlement.set_result(None)
```

Successful acknowledgement deliberately never assigns ordinary `slot.acknowledged`, cause generations, scopes, finish state or retirement. Failed-entry observation never sets `bound`; even a real active transaction ID on that path grants no worker permission. `unknown`, missing candidate and incomplete release remain retained. The shell must publish `_route_recovery_failed` after exhausting its same-task recovery so waiters do not hang.

### Task 2 release checks

- [ ] In `tests/unit/search/test_status_writes.py::test_worker_facet_exposes_only_the_three_repository_operations`, rename the test to describe ordinary plus route operations and use the exact expected public set below; retain its existing mechanism for excluding dunder/private storage.

```python
{
    "claim", "require_claim", "_record_candidate",
    "require_route_original", "_record_route_capture", "route_removal_write_capture",
    "claim_route_removal", "require_route_removal_claim", "_record_route_removal_candidate",
}
```

- [ ] Use the genuine fault packet to prove failed entry with a real ID but no successful bind is acknowledged as rollback/not-started only after both complete indicators, never as a worker-authorized bind.
- [ ] Assert capture read/store/claim are each one-shot, equal replacement fences reject, complete tuple reobservation precedes every write, and a real consumed call ID missing from the old r3 cursor enters only the proved r4 unsent candidate.

## Task 3: Handoff gates and owned callers

**Files:** Modify `apps/core/src/tuntun_core/services/search/status_writes.py` and `apps/core/src/tuntun_core/services/search/operation_handoff.py`.

**Interfaces:** Consumes Task 2's bridge methods. Produces the exact `_status_*` owner wrappers used by `SearchRouteTurnLifecycle.close_owned_turn`, the mandatory route lifecycle port and expanded mandatory repository port.

- [ ] Apply the following exact gate changes to the existing bridge methods. These are insertions in the named existing conditions, not replacements for their other current checks. The source map supplies every original site.

```diff
@@ _begin: existing previous-slot replacement condition
-            if self._slot is not None and not self._slot.retired:
+            if self._slot is not None and (
+                not self._slot.retired
+                or self._slot.route_removal is not None
+                or (self._slot.attempt is not None and self._slot.attempt.original is not None)
+            ):
                 _reject()
@@ _committed_start: alongside existing slot.attempt check
                 or slot.attempt is not None
+                or slot.route_removal is not None
@@ _body_mutation: alongside existing slot.attempt check
                 or slot.attempt is not None
+                or slot.route_removal is not None
@@ _route_attempt: alongside existing slot.attempt check
                 or slot.attempt is not None
+                or slot.route_removal is not None
@@ _receipt_attempt: alongside existing slot.attempt check
                 or slot.attempt is not None
+                or slot.route_removal is not None
@@ _reservation_attempt: alongside existing slot.attempt check
                 or slot.attempt is not None
+                or slot.route_removal is not None
@@ _cleanup_mutation: existing issuance guard
-            if slot.attempt is not None or slot.finish_attempted:
+            if slot.attempt is not None or slot.route_removal is not None or slot.finish_attempted:
                 _reject()
@@ _bind: before original protocol/outcome access
+        if type(permit) is SearchStatusMutationPermit and permit._owner_kind == "lifecycle":
+            _reject()
@@ _bind: immediately after self._current(slot) inside the lock
+            if slot.route_removal is not None:
+                _reject()
@@ _worker: before candidate/outcome access
+        if type(permit) is SearchStatusMutationPermit and permit._owner_kind == "lifecycle":
+            _reject()
@@ _worker: existing self._slot state guard
-            if slot is None or slot.retired:
+            if slot is None or slot.retired or slot.route_removal is not None:
                 _reject()
@@ _ack: before its initial lock
+        if type(permit) is SearchStatusMutationPermit and permit._owner_kind == "lifecycle":
+            _reject()
@@ _ack: immediately after its attempt-is-None duplicate-ack branch
             assert attempt is not None
+            if slot.route_removal is not None:
+                _reject()
@@ _ack: existing second-lock identity recheck
-            if slot.attempt is not attempt or attempt.original is not original:
+            if slot.attempt is not attempt or attempt.original is not original or slot.route_removal is not None:
                 _reject()
@@ _ack: inside the existing `if slot.retired` cleanup block
+                        slot.route_removal_ack = None
@@ _retry: before creating its Future
+        if type(permit) is SearchStatusMutationPermit and permit._owner_kind == "lifecycle":
+            _reject()
@@ _retry: alongside existing slot.attempt check
                 or slot.attempt is not None
+                or slot.route_removal is not None
@@ _before_suspend: at start of existing compound rejection
             if (
+                slot.route_removal is not None
+                or
                 slot.cursor is None
@@ _resume: existing guard
-            if owner is None or slot.body_task is not None or slot.closing:
+            if owner is None or slot.body_task is not None or slot.closing or slot.route_removal is not None:
                 _reject()
@@ _finish_owner: at start of existing compound rejection
             if (
+                slot.route_removal is not None
+                or
                 permit is not slot.finish_permit
```

Keep `_body`, `_current`, `_mutation_value` and `_suspend` otherwise unchanged: body acknowledgement still needs its exact owner after close, and producer quiescence may clear body ownership while an independent early route cleanup is active. `_suspend` must never touch `slot.route_removal`. `_close` keeps recording causes and revoking eligible ordinary attempts; it must never revoke, clear, replay or generation-bind route removal. A duplicate already-settled ordinary ack can still return its unchanged stored result while route removal exists; no active ordinary attempt may coexist with it.

- [ ] Replace `_pending`, `_prepare_finish` and `_released` with the complete methods below. The pending barrier comes before the one-shot finish flag and any owner clearing. `_pending` includes an unnoted preparation as well as noted/unbound entry.

```python
def _pending(
    self, slot: _StatusSlot, *, waiting_owner: asyncio.Task[object] | None = None,
) -> asyncio.Future[None] | None:
    with self._lock:
        self._current(slot)
        ordinary, route = slot.attempt, slot.route_removal
        if ordinary is not None and route is not None:
            _reject()
        if route is not None:
            if waiting_owner is not None and route.owner is waiting_owner:
                raise PermissionError("search_status_pending_recovery")
            return route.settlement
        return None if ordinary is None or ordinary.original is None else ordinary.settlement


def _prepare_finish(self, slot: _StatusSlot) -> bool:
    with self._lock:
        self._current(slot)
        if slot.route_removal is not None or (slot.attempt is not None and slot.attempt.original is not None):
            return False
        if slot.finish_attempted:
            return False
        slot.finish_attempted = True
        if slot.attempt is not None:
            slot.attempt.revoked = True
            slot.attempt = None
        if type(slot.acknowledged) is SearchStatusMutationPermit and slot.acknowledged._event == "bind_receipt":
            slot.acknowledged = None
            slot.acknowledgment = "unclaimed"
        cursor = slot.cursor
        return (
            cursor is not None and cursor.phase in _TERMINAL
            and not cursor.cleanup_complete
            and cursor.terminal_source_kind in {"receipt", "approved_audit"}
            and cursor.terminal_source_id is not None
            and slot.cause_generation == slot.acknowledged_cause_generation
        )


def _released(
    self, slot: _StatusSlot, owner: asyncio.Task[object] | None, *, successful: bool,
) -> SearchStatusMutationPermit | None:
    settlement = asyncio.get_running_loop().create_future()
    with self._lock:
        self._current(slot)
        if slot.route_removal is not None or (slot.attempt is not None and slot.attempt.original is not None):
            return None
        slot.body_task = None
        if not successful or owner is None:
            return None
        assert slot.cursor is not None
        permit = self._mutation_value(slot, "finish", "mark_cleanup_complete", slot.cursor.sources)
        slot.finish_permit = permit
        slot.finish_owner_ref = weakref.ref(owner)
        slot.attempt = _Attempt(permit, settlement)
        return permit
```

- [ ] In `operation_handoff.py`, import `_RouteOriginalUoW`, `_RouteRemovalToken`, `_RouteRemovalAck` from `status_writes`. Keep `_AsyncOutcomeUoW` imported for the unchanged generic bind signature. Split the two existing lifecycle annotations and extend only the handoff-local original protocol.

```python
class _CitationLifecycle(Protocol):
    async def close_turn(self, *, turn_id: UUID, reason: SearchCloseReason) -> None: ...


class _RouteLifecycle(Protocol):
    async def close_turn(self, *, turn_id: UUID, reason: SearchCloseReason) -> None: ...

    async def close_owned_turn(
        self, *, handoff: _OperationHandoff, record: _Record,
        cleanup: _Cleanup, reason: SearchCloseReason,
    ) -> None: ...


class _HandoffStatusOriginalUoW(_RouteOriginalUoW, Protocol):
    async def __aenter__(self) -> Self:
        raise NotImplementedError

    async def __aexit__(
        self, exc_type: type[BaseException] | None,
        exc: BaseException | None, traceback: TracebackType | None,
    ) -> bool:
        raise NotImplementedError

    async def aclose(self) -> None:
        raise NotImplementedError


# Add to the existing _HandoffStatusWriter, retaining transition_in_uow unchanged.
def capture_route_removal_in_uow(
    self, db: UnitOfWorkProtocol, *, preparation: _RouteRemovalToken,
) -> None:
    raise NotImplementedError

def remove_route_source_in_uow(
    self, db: UnitOfWorkProtocol, *, ownership: SearchStatusMutationPermit,
) -> None:
    raise NotImplementedError


# In _OperationHandoff.__init__, replace only the two argument annotations:
routes: _RouteLifecycle,
citations: _CitationLifecycle,
```

- [ ] Add these actual-owner handoff wrappers. Only this path can issue or acknowledge lifecycle route ownership. The repository comes from the handoff; the lifecycle uses no independently injected status dependency.

```python
def _route_status_owner(self, record: _Record, cleanup: _Cleanup) -> _StatusSlot:
    self._cleanup_owner(record, cleanup)
    if record.status is None or not record.closing:
        raise PermissionError("search_cleanup_owner")
    return record.status


def _status_prepare_route_removal(self, record: _Record, cleanup: _Cleanup) -> _RouteRemovalToken:
    slot = self._route_status_owner(record, cleanup)
    return self.status._prepare_route_removal(slot, asyncio.current_task())


def _status_note_route_original(
    self, record: _Record, cleanup: _Cleanup,
    token: _RouteRemovalToken, original: _RouteOriginalUoW,
) -> None:
    slot = self._route_status_owner(record, cleanup)
    self.status._note_route_original(slot, token, asyncio.current_task(), original)


def _status_bind_route_original(
    self, record: _Record, cleanup: _Cleanup,
    token: _RouteRemovalToken, original: _RouteOriginalUoW,
) -> None:
    slot = self._route_status_owner(record, cleanup)
    self.status._bind_route_original(slot, token, asyncio.current_task(), original)


def _status_route_entry_failed(
    self, record: _Record, cleanup: _Cleanup,
    token: _RouteRemovalToken, original: _RouteOriginalUoW,
) -> None:
    slot = self._route_status_owner(record, cleanup)
    self.status._route_entry_failed(slot, token, asyncio.current_task(), original)


def _status_seal_route_removal(
    self, record: _Record, cleanup: _Cleanup, token: _RouteRemovalToken,
) -> SearchStatusMutationPermit | None:
    slot = self._route_status_owner(record, cleanup)
    return self.status._seal_route_removal(slot, token, asyncio.current_task())


def _status_route_effect(
    self, record: _Record, cleanup: _Cleanup, token: _RouteRemovalToken,
) -> tuple[Literal["unsent", "sent"], UUID, tuple[UUID, ...]]:
    slot = self._route_status_owner(record, cleanup)
    return self.status._route_effect(slot, token, asyncio.current_task())


def _status_ack_route_original(
    self, record: _Record, cleanup: _Cleanup, token: _RouteRemovalToken,
) -> _RouteRemovalAck:
    slot = self._route_status_owner(record, cleanup)
    return self.status._ack_route_original(slot, token, asyncio.current_task())


def _status_abandon_route_preparation(
    self, record: _Record, cleanup: _Cleanup, token: _RouteRemovalToken,
) -> None:
    slot = self._route_status_owner(record, cleanup)
    self.status._abandon_route_preparation(slot, token, asyncio.current_task())


def _status_route_recovery_failed(
    self, record: _Record, cleanup: _Cleanup, token: _RouteRemovalToken,
) -> None:
    slot = self._route_status_owner(record, cleanup)
    self.status._route_recovery_failed(slot, token, asyncio.current_task())
```

- [ ] Add the following explicit rejection at the start of `_status_owner`, before its existing finish/cleanup/body branches. Generic bind/ack/retry never treat a lifecycle permit as an admitted body permit.

```python
if type(permit) is SearchStatusMutationPermit and permit._owner_kind == "lifecycle":
    raise PermissionError("search_status_write_rejected")
```

- [ ] In `_status_wait_attempt`, change its first pending lookup to the exact line below; keep the post-wait pending recheck unchanged. This prevents the actual route owner from awaiting its own unresolved signal.

```python
signal = self.status._pending(record.status, waiting_owner=asyncio.current_task())
```

- [ ] In `finish`, insert this guard immediately before `ready = self.status._prepare_finish(record.status)`, after the existing actual-owner checks. Do not set `finish_attempted`, release the lease, clear cleanup or set producer quiescence on this return.

```python
if self.status._pending(record.status) is not None:
    return None
```

- [ ] Keep `_direct` unchanged for unowned invocations. Add the separate actual-owner method below and use it only from `_clean`.

```python
async def _direct_owned(self, record: _Record, cleanup: _Cleanup, reason: SearchCloseReason) -> None:
    self._cleanup_owner(record, cleanup)
    primary: BaseException | None = None
    try:
        await self.routes.close_owned_turn(handoff=self, record=record, cleanup=cleanup, reason=reason)
    except BaseException as error:
        primary = error
    try:
        await self.citations.close_turn(turn_id=record.admission.turn_id, reason=reason)
    except BaseException as error:
        primary = _combine(primary, error)
    if primary is not None:
        raise primary
```

- [ ] Replace the fallback `finally` block in `_wait` with the following. A done cleanup Future does not grant takeover or discharge a retained native original; normal resolved fallbacks retain the existing clearing behavior.

```python
finally:
    pending = (
        self.current is record and record.cleanup is cleanup
        and record.status is not None and not record.status.retired
        and self.status._pending(record.status) is not None
    )
    if not pending:
        cleanup.fallback_driver = None
    if not cleanup.settlement.done():
        cleanup.settlement.set_result(_Result(cleanup.setup_error))
```

- [ ] Replace `_clean` with the complete method below. It cannot retry the early owned close after failure, and it stops the current scope batch after any owned resource failure. The primary exception is retained if finish itself fails.

```python
async def _clean(self, record: _Record, cleanup: _Cleanup) -> None:
    signal = record.producer_quiescent
    assert signal is not None
    primary: BaseException | None = None
    try:
        await self._status_wait_attempt(record)
    except BaseException as error:
        primary = error
    drained = primary is None
    if drained and not signal.done():
        try:
            await self.routes.close_owned_turn(
                handoff=self, record=record, cleanup=cleanup,
                reason=next(iter(cleanup.scopes.values())),
            )
        except BaseException as error:
            primary = _combine(primary, error)
            drained = False
    cancellation = await _join_terminal(signal)
    if cancellation is not None:
        primary = _combine(primary, cancellation)
    assert record.lease is not None
    try:
        record.lease.resume_body()
        record.phase = "CLEANING"
    except BaseException as error:
        primary = _combine(primary, error)
        drained = False
    try:
        while drained and (
            scopes := [
                (wide, reason) for wide, reason in cleanup.scopes.items()
                if wide not in cleanup.applied_scopes
            ]
        ):
            for wide, reason in scopes:
                try:
                    await self._direct_owned(record, cleanup, reason)
                except BaseException as error:
                    primary = _combine(primary, error)
                    drained = False
                    break
                else:
                    cleanup.applied_scopes.add(wide)
    finally:
        if primary is not None or cleanup.setup_error is not None:
            self._fault()
        completion: SearchStatusMutationPermit | None = None
        try:
            completion = self.finish(
                record,
                "CLEANUP_FAILED" if primary is not None or cleanup.setup_error is not None else "CLOSED",
            )
        except BaseException as error:
            primary = _combine(primary, error)
            self._fault()
        if completion is None and primary is None:
            primary = PermissionError("search_status_pending_recovery")
            self._fault()
    if primary is not None:
        raise primary
```

No change to `begin`/`close` replacement policy is needed beyond preserving their current nonretired-slot barrier: route acknowledgement never retires, and unresolved route or ordinary originals keep the lease and cleanup intact. Invocation-local `_direct` never constructs a fake owner.

### Task 3 release checks

- [ ] The genuine owner/fault packet covers both `_clean` sites using the exact `_request`-created task, not a patched owner or task stand-in.
- [ ] Assert a failed early close is observed exactly once; later scopes cannot retry it in the same cleanup.
- [ ] Assert pending route entry and pending ordinary drain both leave `finish_attempted=False`, the same lease, cleanup, original and fallback identity. A done settlement with retained attempt still reports pending recovery.
- [ ] Assert a later close cause remains pending after a successful route acknowledgement; ordinary generations, applied scopes and cleanup completion are unchanged at immediate owned-method return.
- [ ] Existing body/receipt/finish tests remain in root's eventual run set. The workflow/fixture packet must expose both mandatory repository methods and `close_owned_turn` without an optional fallback.

## Assembly review and runtime boundary

- [ ] Root reads this entire packet, the repository/lifecycle packet, workflow/fixture packet and genuine fault packet before any production implementation release.
- [ ] Reconcile aliases and signatures literally. In particular, worker capture returns `None`; `require_route_original` returns scope only within the worker; seal is token-only and returns no permit for empty; removal returns `None`; preservation candidate is the exact string `preserved_sent`.
- [ ] Root runs the assembled plan's declared genuine RED/GREEN/fault sequence under its exclusive runtime ownership and reports exact evidence. This document claims no executed tests, static checks or production correctness.
- [ ] Keep the admitted zero/one ordinary scope explicit in delivery: no historical/consent authority or terminal Gate B completion is implied.


## Appendix 2: search-unsent-owned-repository-code-plan.md

# Current-only owned search route repository implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> `superpowers:subagent-driven-development` or `superpowers:executing-plans` to
> implement this plan task-by-task. Steps use checkbox syntax for tracking.

**Goal:** Add the current-only SQL capture/removal implementation and a fail-closed
whole-set guard for old unowned destructive callers, without adding a legacy writer.

**Architecture:** The status bridge owns an opaque query scope and one retained
closed primitive capture. `SqlSearchStatusRepository` reads that scope through its
worker facet, reuses the existing strict source/accounting proof, and writes only
after the writer facet deep-compares a complete re-opened capture. The old generic
helper performs a whole-set read-only status-index preflight before its first
financial mutation and otherwise preserves its existing transaction rollback
semantics.

**Tech stack:** Python 3.13 typing, SQLAlchemy driver SQL, SQLite/SQLCipher,
async unit-of-work originals, pytest.

## Global constraints

- Adopt `docs/superpowers/specs/2026-09-23-search-owned-route-removal-design.md`.
- This plan changes no persistent schema, signing policy, consent timing,
  identity selection, household API, dependency, or container constructor.
- Actual-live owned cleanup accepts zero or one current
  `ordering_kind='admission_sequence'` target. Legacy, historical, retained
  non-current, malformed, missing, extra, and other-operation targets reject.
- Capture and writer use the facet's exact admitted scope, never a caller turn ID
  or SQL's latest revision.
- No JSON envelope, digest, dataclass, model, row, UoW, closure, or mutable object
  crosses the worker boundary.
- Existing strict accounting/receipt proof remains authoritative; no duplicate
  weaker financial classifier is introduced.
- Empty capture writes nothing, seals without a permit, and deliberately rolls
  back. Preserved capture changes no source/status/finance and leaves the
  acknowledged cursor unchanged.
- No task in this plan claims terminal completion, historical/consent ownership,
  receipt completion, startup recovery, or full Phase 1 release.

---

## 1. Exact shared primitive schema

The bridge plan and repository plan must use these aliases in
`apps/core/src/tuntun_core/services/search/status_writes.py`. These are plain
immutable tuples, not dataclasses or a serialization format.

```python
_MAX_SQL_INT = (1 << 63) - 1
_ZERO_UUID_BYTES = bytes(16)

_UuidBytes = bytes
_StoredUtc = str
_RouteRemovalSources = tuple[
    _UuidBytes | None,  # reservation_id
    _UuidBytes | None,  # route_authorization_id
    _UuidBytes | None,  # receipt_id
    _UuidBytes | None,  # provider_call_id
    _UuidBytes | None,  # cost_ledger_id
    _UuidBytes | None,  # decision_audit_receipt_id
]
_RouteRemovalCursor = tuple[
    _UuidBytes,  # household_id
    _UuidBytes,  # operation_id
    int,  # admission_sequence, 1.._MAX_SQL_INT
    int,  # revision, 0.._MAX_SQL_INT
    str,  # exact SearchOperationPhase literal
    bool,  # validation_entered
    bool,  # cleanup_complete
    _RouteRemovalSources,
    str | None,  # terminal_source_kind: None|receipt|approved_audit
    _UuidBytes | None,  # terminal_source_id
]
_RouteRemovalScope = tuple[
    _UuidBytes,  # admitted household_id
    _UuidBytes,  # admitted operation_id
    int | None,  # sequence; None iff acknowledged cursor is None
    _UuidBytes,  # admitted turn_id
    _UuidBytes,  # original admitted context_session_id
    _StoredUtc,  # original admitted_at, canonical 27-byte UTC text
    _RouteRemovalCursor | None,  # exact acknowledged cursor, never refreshed SQL
]

_RouteCanonical = tuple[
    str,  # full canonical key, 27+36 chars
    bytes,  # exact stored value_json.encode("utf-8"), 1..65_536 bytes
    int,  # version, exactly 1
    _StoredUtc,  # updated_at, canonical and equal to route.issued_at
]
_RouteIndex12 = tuple[
    _UuidBytes,  # route_authorization_id
    _UuidBytes,  # household_id
    _UuidBytes,  # turn_id
    _UuidBytes,  # reservation_id
    _StoredUtc,  # issued_at
    _UuidBytes | None,  # receipt_id
    str,  # ordering_kind; admission_sequence for the accepted current target
    _UuidBytes | None,  # operation_id; non-null for accepted target
    int | None,  # admission_sequence; non-null and 1..MAX for accepted target
    int,  # revision, 0..MAX
    str | None,  # phase; exact SearchOperationPhase for accepted target
    int | None,  # validation_entered; SQL integer 0|1 for accepted target
]
_RouteHousehold4 = tuple[
    _UuidBytes,  # household_id
    int,  # last_sequence, 0..MAX
    _UuidBytes | None,  # current_operation_id
    int | None,  # current_sequence, 1..MAX when operation is non-null
]
_RouteCurrent15 = tuple[
    _UuidBytes,  # household_id
    _UuidBytes,  # operation_id
    int,  # admission_sequence, 1..MAX
    _UuidBytes,  # turn_id
    _UuidBytes | None,  # context_session_id
    int,  # revision, 0..MAX
    str,  # exact SearchOperationPhase
    int,  # validation_entered, SQL integer 0|1
    int,  # cleanup_complete, SQL integer 0|1
    _StoredUtc,  # admitted_at
    _StoredUtc,  # transitioned_at
    _UuidBytes | None,  # reservation_id
    _UuidBytes | None,  # route_authorization_id
    _UuidBytes | None,  # receipt_id
    _UuidBytes | None,  # decision_audit_receipt_id
]
_RouteBudget13 = tuple[
    str,  # request_id, canonical UUID text
    str,  # attempt_id, canonical UUID text
    str,  # provider, 1..32
    str,  # model, 1..128
    str,  # category, exactly web_search
    str,  # pricing_version, 1..128
    str,  # outcome, allow|allow_soft_warning
    str,  # state, reserved|sent|settled|released
    int,  # gateway_ordering_version, exactly 1
    str,  # transport_phase, exact existing literal
    int | None,  # charged_micros_sgd, 0..MAX_CHARGE_MICROS_SGD
    _StoredUtc | None,  # settled_at
    _StoredUtc | None,  # reconciled_at
]
_RouteMarker6 = tuple[
    str,  # canonical nonzero UUID id
    str,  # exactly search.route.consume
    str,  # canonical route UUID scope
    str,  # canonical attempt UUID idempotency_key
    str,  # exactly consumed
    _StoredUtc,  # expires_at, equal to route expiry
]
_RouteCall19 = tuple[
    str,  # id, canonical UUID text
    str,  # request_id, canonical UUID text
    str,  # attempt_id, canonical UUID text
    str,  # authorization_id, canonical UUID text
    str,  # budget_reservation_id, canonical UUID text
    str,  # purpose, exactly web_search
    str,  # provider, 1..32
    str,  # model, 1..128
    str | None,  # redaction_receipt_id, required None for controlled search
    str,  # request_hmac_key_id, 1..128
    str,  # request_hmac_b64, 1..128
    str,  # category, exactly web_search
    str,  # outcome, exact existing provider-call literal
    int,  # gateway_ordering_version, exactly 1
    str,  # transport_phase, exact existing literal
    _StoredUtc | None,  # finished_at
    str | None,  # provider_usage_json, canonical and <=65_536 UTF-8 bytes
    str | None,  # provider_usage_receipt_key_id, 1..128 when present
    str | None,  # provider_usage_receipt_hmac_b64, 1..128 when present
]
_RouteAccounting12 = tuple[
    _UuidBytes,  # reservation_id
    _UuidBytes | None,  # provider_call_id
    _UuidBytes | None,  # cost_ledger_id
    str,  # reservation_state
    str,  # reservation_outcome
    str,  # transport_phase
    str | None,  # provider_call_outcome
    _StoredUtc,  # reservation_created_at
    _StoredUtc | None,  # provider_call_finished_at
    _StoredUtc | None,  # settled_at
    int,  # reserved_micros_sgd, 0..MAX_CHARGE_MICROS_SGD
    int | None,  # charged_micros_sgd, 0..MAX_CHARGE_MICROS_SGD
]
_RouteReceipt8 = tuple[
    _UuidBytes,  # receipt_id
    _UuidBytes,  # route_authorization_id
    _UuidBytes,  # turn_id
    _UuidBytes,  # reservation_id
    _UuidBytes,  # provider_call_id
    _UuidBytes,  # cost_ledger_id
    str,  # answered_with_citations|no_accepted_public_sources
    _StoredUtc,  # occurred_at
]
_RouteReceiptProof = tuple[
    str,  # canonical search.receipt.<turn UUID> key
    bytes,  # exact stored canonical receipt bytes, 1..32_768
    int,  # version, exactly 1
    _StoredUtc,  # updated_at
    _RouteReceipt8,
]
_RouteCost20 = tuple[
    str,  # id, canonical UUID text
    str,  # reservation_id, canonical UUID text
    str,  # month_key, exact YYYY-MM
    int,  # reserved_micros_sgd, 1..MAX_CHARGE_MICROS_SGD
    int,  # charged_micros_sgd, 0..MAX_CHARGE_MICROS_SGD
    str,  # usage_json, canonical and <=8_192 UTF-8 bytes
    str | None,  # provider_usage_receipt_json, canonical <=65_536 bytes
    str | None,  # provider_usage_receipt_key_id, 1..128 when present
    str | None,  # provider_usage_receipt_hmac_b64, 1..128 when present
    str | None,  # accounting_basis, existing closed literal, <=48
    str,  # reservation_primary_accounting_basis, existing literal, <=48
    str,  # reservation_missing_evidence_policy, existing literal, <=48
    int,  # conservative_estimate_used, 0|1
    int,  # estimate_overrun, 0|1
    int,  # hard_cap_exceeded, 0|1
    str,  # pricing_version, 1..128
    str,  # price_source_sha256, 64 lowercase hex
    str,  # fx_version, 1..128
    str,  # fx_source_sha256, 64 lowercase hex
    _StoredUtc,  # settled_at, <= sampled now
]
_RoutePreservedProof = tuple[_RouteReceiptProof | None, _RouteCost20 | None]
_RouteTarget = tuple[
    _RouteCanonical,
    _RouteIndex12,
    _RouteHousehold4,
    _RouteCurrent15,
    _RouteBudget13,
    tuple[_RouteMarker6, ...],  # cardinality 0|1
    tuple[_RouteCall19, ...],  # cardinality 0|1
    _RouteAccounting12,
    _RoutePreservedProof,
    str,  # unconsumed|consumed|preserved
    _UuidBytes,  # checked route subject_id
    _UuidBytes | None,  # authentic proof-derived provider call id
    bool,  # already_released
]
_RouteRemovalCapture = tuple[
    Literal["empty", "unsent", "preserved"],
    _RouteRemovalScope,
    tuple[_RouteCanonical, ...],  # exhaustive exact-turn inventory; length 0|1
    tuple[_RouteIndex12, ...],  # exhaustive exact-turn inventory; length 0|1
    _RouteHousehold4 | None,  # exact observed row, including absence for empty
    _RouteCurrent15 | None,  # exact observed row, including absence for empty
    _RouteTarget | None,
]
```

Validation is structural and semantic. Every UUID byte value is exact `bytes`,
length 16, and nonzero. UUID strings are canonical lowercase `str(UUID(value))`
of length 36. `_StoredUtc` is exact `str`, length 27, and round-trips through
`parse_utc_storage`/`utc_storage`. Integers are exact `int` (not `bool`) and use
the ranges shown above. Scope admission sequence is `None` exactly when its
acknowledged cursor is `None`; otherwise it is 1..MAX and equals the cursor's
sequence. Repository code never fills a missing sequence from SQL.
Flags in SQL snapshots are exact integers `0|1`; lifecycle flags are exact
`bool`. Phase, outcome, state, and transport strings use their existing closed
literal sets. The receipt/cost snapshots are present only after the existing
strict proof has authenticated them; the raw receipt bytes make changes to any
signed receipt fact visible to deep equality.

Temporal validation is per field: admitted, issued/updated, transitioned,
created, finished, settled, reconciled, receipt-occurred, and ledger-settled
times are at or before the sampled repository clock, with their existing ordering
relations. Marker `expires_at` is future-capable and must exactly equal the
route's expiry; it is not rejected merely for being later than the sampled clock.

The exact facet agreement is:

```python
scope = status.require_route_original(preparation, db)
# -> _RouteRemovalScope; authenticates the bound original and marks read started once

status._record_route_capture(preparation, db, capture=capture)

retained = status.route_removal_write_capture(ownership, db)
# -> _RouteRemovalCapture; requires the exact sealed permit/original

status.claim_route_removal(ownership, db, observed_capture=observed)
status.require_route_removal_claim(ownership, db)
status._record_route_removal_candidate(ownership, db, candidate=candidate)
```

The token stores the bounded scope privately; repository code never reads token
attributes. Sealing receives only the token and returns
`SearchStatusMutationPermit | None`; `None` is required for checked empty.

---

## 2. Repository imports and exact local snapshot helpers

**Files:**

- Modify: `apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py`
- Consume from bridge task:
  `apps/core/src/tuntun_core/services/search/status_writes.py`

Add these imports; do not move finance logic into this adapter:

```python
from tuntun_core.services.search.route_authorization import (
    SqlSearchRouteAuthoritativePrerequisites,
    _prove_unsent_search_route_budget_in_transaction,
    _release_proven_unsent_search_route_budget_in_transaction,
    _require_route_input,
    _search_route_consume_markers,
    _search_route_provider_calls,
    parse_persisted_search_route_authorization,
)
from tuntun_core.services.search.status_writes import (
    SearchStatusMutationPermit,
    SearchStatusStartPermit,
    _Candidate,
    _RouteAccounting12,
    _RouteBudget13,
    _RouteCall19,
    _RouteCanonical,
    _RouteCost20,
    _RouteCurrent15,
    _RouteHousehold4,
    _RouteIndex12,
    _RouteMarker6,
    _RoutePreservedProof,
    _RouteReceipt8,
    _RouteReceiptProof,
    _RouteRemovalCapture,
    _RouteRemovalCursor,
    _RouteRemovalScope,
    _RouteRemovalSources,
    _RouteRemovalToken,
    _RouteTarget,
    _SourceIds,
    _WorkerFacet,
)
```

Extend `_StatusRow` so exact cleanup/discriminator/audit facts are not dropped:

```python
@dataclass(frozen=True, slots=True)
class _StatusRow:
    household_id: UUID
    turn_id: UUID
    route_id: UUID | None
    reservation_id: UUID | None
    receipt_id: UUID | None
    key: SearchOperationKey | None
    revision: int
    phase: SearchOperationPhase | None
    validation: bool | None
    issued_at: datetime | None
    admitted_at: datetime | None = None
    transitioned_at: datetime | None = None
    session_id: UUID | None = None
    cleanup_complete: bool | None = None
    ordering_kind: Literal["legacy_issue_time", "admission_sequence"] = (
        "admission_sequence"
    )
    decision_audit_receipt_id: UUID | None = None
```

In `_status_row`, retain rather than discard the already validated fields:

```python
    cleanup_value: bool | None = None
    audit_id: UUID | None = None
    if current:
        admitted = _stored_time(row["admitted_at"], now)
        transitioned = _stored_time(row["transitioned_at"], now)
        _require(admitted <= transitioned)
        session = _blob(row["context_session_id"], optional=True)
        cleanup = _integer(row["cleanup_complete"], 0, 1)
        cleanup_value = bool(cleanup)
        _require(not cleanup or phase in _TERMINAL)
        _require((session is None) == (phase in _TERMINAL))
        audit_id = _blob(row["decision_audit_receipt_id"], optional=True)
        _require(audit_id is None)
    return _StatusRow(
        household,
        turn,
        route,
        reservation,
        receipt,
        key,
        revision,
        phase,
        validation,
        issued,
        admitted,
        transitioned,
        session,
        cleanup_value,
        cast(Literal["legacy_issue_time", "admission_sequence"], ordering),
        audit_id,
    )
```

Add exact tuple readers. They retain SQL storage primitives after the existing
validators have proved meaning and bounds:

```python
def _primitive_row(row: Sequence[object], length: int) -> tuple[object, ...]:
    values = tuple(row)
    _require(len(values) == length, "coverage_mismatch")
    return values


def _uuid_bytes(value: UUID | None) -> bytes | None:
    return None if value is None else _uuid(value).bytes


def _stored_optional(value: datetime | None) -> str | None:
    return None if value is None else utc_storage(value)


def _sources_snapshot(sources: _SourceIds) -> _RouteRemovalSources:
    return (
        _uuid_bytes(sources.reservation_id),
        _uuid_bytes(sources.route_authorization_id),
        _uuid_bytes(sources.receipt_id),
        _uuid_bytes(sources.provider_call_id),
        _uuid_bytes(sources.cost_ledger_id),
        _uuid_bytes(sources.decision_audit_receipt_id),
    )


def _accounting_snapshot(value: VerifiedSearchAccounting) -> _RouteAccounting12:
    return (
        value.reservation_id.bytes,
        _uuid_bytes(value.provider_call_id),
        _uuid_bytes(value.cost_ledger_id),
        value.reservation_state,
        value.reservation_outcome,
        value.transport_phase,
        value.provider_call_outcome,
        utc_storage(value.reservation_created_at),
        _stored_optional(value.provider_call_finished_at),
        _stored_optional(value.settled_at),
        value.reserved_micros_sgd,
        value.charged_micros_sgd,
    )


def _receipt_snapshot(value: VerifiedSearchReceipt) -> _RouteReceipt8:
    return (
        value.receipt_id.bytes,
        value.route_authorization_id.bytes,
        value.turn_id.bytes,
        value.reservation_id.bytes,
        value.provider_call_id.bytes,
        value.cost_ledger_id.bytes,
        value.outcome,
        utc_storage(value.occurred_at),
    )
```

Inside `SqlSearchStatusRepository`, add these exact raw readers:

```python
    @staticmethod
    def _route_household_snapshot(
        uow: UnitOfWorkProtocol, household_id: UUID, now: datetime
    ) -> _RouteHousehold4 | None:
        row = _read_one(
            uow,
            "SELECT household_id,last_sequence,current_operation_id,current_sequence "
            "FROM search_status_household WHERE household_id=?",
            (household_id.bytes,),
        )
        if row is None:
            return None
        household = _blob(row[0])
        operation = _blob(row[2], optional=True)
        assert household is not None
        last = _integer(row[1])
        sequence = None if row[3] is None else _integer(row[3], 1)
        _require((operation is None) == (sequence is None), "coverage_mismatch")
        _require(sequence is None or sequence <= last, "coverage_mismatch")
        return household.bytes, last, _uuid_bytes(operation), sequence

    @staticmethod
    def _route_current_snapshot(
        uow: UnitOfWorkProtocol, household_id: UUID, now: datetime
    ) -> _RouteCurrent15 | None:
        row = _read_one(
            uow,
            "SELECT household_id,operation_id,admission_sequence,turn_id,"
            "context_session_id,revision,phase,validation_entered,cleanup_complete,"
            "admitted_at,transitioned_at,reservation_id,route_authorization_id,"
            "receipt_id,decision_audit_receipt_id FROM search_status_current "
            "WHERE household_id=?",
            (household_id.bytes,),
        )
        if row is None:
            return None
        values = _primitive_row(row, 15)
        mapping = _read_mapping(
            uow,
            "SELECT * FROM search_status_current WHERE household_id=?",
            (household_id.bytes,),
        )
        _require(mapping is not None, "coverage_mismatch")
        assert mapping is not None
        parsed = _status_row(mapping, now, current=True)
        _require(parsed.household_id == household_id, "coverage_mismatch")
        return cast(_RouteCurrent15, values)

    @staticmethod
    def _route_index_inventory(
        uow: UnitOfWorkProtocol, turn_id: UUID, now: datetime
    ) -> tuple[_RouteIndex12, ...]:
        rows = _read_many(
            uow,
            "SELECT route_authorization_id,household_id,turn_id,reservation_id,"
            "issued_at,receipt_id,ordering_kind,operation_id,admission_sequence,"
            "revision,phase,validation_entered FROM search_status_route_index "
            "WHERE turn_id=? ORDER BY route_authorization_id",
            (turn_id.bytes,),
        )
        result: list[_RouteIndex12] = []
        for row in rows:
            values = _primitive_row(row, 12)
            mapping = _read_mapping(
                uow,
                "SELECT * FROM search_status_route_index WHERE route_authorization_id=?",
                (values[0],),
            )
            _require(mapping is not None, "coverage_mismatch")
            assert mapping is not None
            parsed = _status_row(mapping, now, current=False)
            _require(parsed.turn_id == turn_id, "source_binding")
            result.append(cast(_RouteIndex12, values))
        return tuple(result)

    def _route_canonical_inventory(
        self, uow: UnitOfWorkProtocol, turn_id: UUID, now: datetime
    ) -> tuple[tuple[_RouteCanonical, SearchRouteAuthorization], ...]:
        result: list[tuple[_RouteCanonical, SearchRouteAuthorization]] = []
        cursor = ""
        while True:
            rows = _read_many(
                uow,
                "SELECT key,value_json,version,updated_at FROM runtime_settings "
                "WHERE key GLOB 'search.route.authorization.*' AND key>? "
                "ORDER BY key COLLATE BINARY LIMIT 256",
                (cursor,),
            )
            if not rows:
                return tuple(result)
            for key, raw, version, updated_at in rows:
                _require(type(key) is str and key > cursor, "source_corrupt")
                _require(type(raw) is str, "source_corrupt")
                raw_bytes = raw.encode("utf-8")
                _require(0 < len(raw_bytes) <= 65_536, "source_corrupt")
                route = self._parse_route(key, raw, now)
                _require(type(version) is int and version == 1, "source_binding")
                source_time = _stored_time(updated_at, now)
                _require(source_time == route.issued_at.astimezone(UTC), "source_binding")
                if route.turn_id == turn_id:
                    _require(
                        route.purpose == "web_search",
                        "unsupported_source_contract",
                    )
                    result.append(
                        ((key, raw_bytes, version, cast(str, updated_at)), route)
                    )
                cursor = key
```

Do not optimize the canonical scan into a `value_json` substring predicate. The
full-key parser must see malformed source keys, and exact turn membership comes
from the authenticated route contract.

---

## 3. Complete current-only collector and capture entry

Add these readers to `SqlSearchStatusRepository`. Each raw tuple is retained only
after the existing strict proof has authenticated its meaning.

```python
    @staticmethod
    def _route_budget_snapshot(
        uow: UnitOfWorkProtocol, route: SearchRouteAuthorization
    ) -> _RouteBudget13:
        row = _read_one(
            uow,
            "SELECT request_id,attempt_id,provider,model,category,pricing_version,"
            "outcome,state,gateway_ordering_version,transport_phase,"
            "charged_micros_sgd,settled_at,reconciled_at FROM budget_reservations "
            "WHERE id=? AND attempt_id=?",
            (str(route.budget_reservation_id), str(route.attempt_id)),
        )
        _require(row is not None, "source_missing")
        assert row is not None
        return cast(_RouteBudget13, _primitive_row(row, 13))

    @staticmethod
    def _route_cost_snapshot(
        uow: UnitOfWorkProtocol,
        accounting: VerifiedSearchAccounting,
    ) -> _RouteCost20 | None:
        rows = _read_many(
            uow,
            "SELECT id,reservation_id,month_key,reserved_micros_sgd,"
            "charged_micros_sgd,usage_json,provider_usage_receipt_json,"
            "provider_usage_receipt_key_id,provider_usage_receipt_hmac_b64,"
            "accounting_basis,reservation_primary_accounting_basis,"
            "reservation_missing_evidence_policy,conservative_estimate_used,"
            "estimate_overrun,hard_cap_exceeded,pricing_version,price_source_sha256,"
            "fx_version,fx_source_sha256,settled_at FROM cost_ledger "
            "WHERE reservation_id=? ORDER BY id",
            (str(accounting.reservation_id),),
        )
        _require(len(rows) <= 1, "source_corrupt")
        if accounting.cost_ledger_id is None:
            _require(not rows, "source_binding")
            return None
        _require(len(rows) == 1, "source_binding")
        values = _primitive_row(rows[0], 20)
        _require(
            values[0] == str(accounting.cost_ledger_id)
            and values[1] == str(accounting.reservation_id),
            "source_binding",
        )
        return cast(_RouteCost20, values)

    def _route_receipt_proof(
        self,
        uow: UnitOfWorkProtocol,
        route: SearchRouteAuthorization,
        receipt: VerifiedSearchReceipt | None,
        now: datetime,
    ) -> _RouteReceiptProof | None:
        key = f"{_RECEIPT_PREFIX}{route.turn_id}"
        row = _read_one(
            uow,
            "SELECT key,value_json,version,updated_at FROM runtime_settings WHERE key=?",
            (key,),
        )
        if receipt is None:
            _require(row is None, "source_binding")
            return None
        _require(row is not None, "source_missing")
        assert row is not None
        stored_key, raw, version, updated_at = row
        _require(stored_key == key and type(raw) is str, "source_binding")
        raw_bytes = raw.encode("utf-8")
        _require(0 < len(raw_bytes) <= 32_768, "source_corrupt")
        _require(type(version) is int and version == 1, "source_binding")
        _require(_stored_time(updated_at, now) == receipt.occurred_at, "source_binding")
        return (
            key,
            raw_bytes,
            version,
            cast(str, updated_at),
            _receipt_snapshot(receipt),
        )

    @staticmethod
    def _scope_values(
        scope: _RouteRemovalScope,
    ) -> tuple[
        UUID,
        UUID,
        int | None,
        UUID,
        UUID,
        datetime,
        _RouteRemovalCursor | None,
    ]:
        household_raw, operation_raw, sequence, turn_raw, session_raw, admitted_raw, cursor = (
            scope
        )
        for raw in (household_raw, operation_raw, turn_raw, session_raw):
            _require(type(raw) is bytes and len(raw) == 16 and raw != bytes(16))
        if cursor is None:
            _require(sequence is None)
        else:
            _require(type(sequence) is int and 1 <= sequence <= _MAX_INT)
            _require(cursor[2] == sequence)
        admitted = _stored_time(admitted_raw, datetime.max.replace(tzinfo=UTC))
        return (
            UUID(bytes=household_raw),
            UUID(bytes=operation_raw),
            sequence,
            UUID(bytes=turn_raw),
            UUID(bytes=session_raw),
            admitted,
            cursor,
        )

    @staticmethod
    def _cursor_sources(
        current: _StatusRow,
        accounting: VerifiedSearchAccounting | None,
    ) -> _SourceIds:
        return _SourceIds(
            reservation_id=current.reservation_id,
            route_authorization_id=current.route_id,
            receipt_id=current.receipt_id,
            provider_call_id=None if accounting is None else accounting.provider_call_id,
            cost_ledger_id=None if accounting is None else accounting.cost_ledger_id,
            decision_audit_receipt_id=current.decision_audit_receipt_id,
        )

    @staticmethod
    def _require_acknowledged_current(
        current: _StatusRow,
        cursor: _RouteRemovalCursor,
        accounting: VerifiedSearchAccounting | None,
    ) -> None:
        _require(current.key is not None and current.phase is not None)
        assert current.key is not None and current.phase is not None
        sources = cursor[7]
        _require(
            (
                current.key.household_id.bytes,
                current.key.operation_id.bytes,
                current.key.admission_sequence,
                current.revision,
                current.phase,
                current.validation,
                current.cleanup_complete,
            )
            == cursor[:7],
            "source_binding",
        )
        _require(
            sources[0] == _uuid_bytes(current.reservation_id)
            and sources[1] == _uuid_bytes(current.route_id)
            and sources[2] == _uuid_bytes(current.receipt_id)
            and sources[5] == _uuid_bytes(current.decision_audit_receipt_id),
            "source_binding",
        )
        # Consume may legitimately create a call after the acknowledged cursor.
        # A non-null acknowledged accounting ID, however, cannot change.
        if sources[3] is not None:
            _require(
                accounting is not None
                and sources[3] == _uuid_bytes(accounting.provider_call_id),
                "source_binding",
            )
        if sources[4] is not None:
            _require(
                accounting is not None
                and sources[4] == _uuid_bytes(accounting.cost_ledger_id),
                "source_binding",
            )
        expected_terminal_kind = "receipt" if current.receipt_id is not None else None
        expected_terminal_id = _uuid_bytes(current.receipt_id)
        _require(
            cursor[8] == expected_terminal_kind and cursor[9] == expected_terminal_id,
            "source_binding",
        )

    def _route_removal_capture(
        self,
        uow: UnitOfWorkProtocol,
        scope: _RouteRemovalScope,
        now: datetime,
    ) -> _RouteRemovalCapture:
        household_id, operation_id, sequence, turn_id, session_id, admitted_at, cursor = (
            self._scope_values(scope)
        )
        _require(admitted_at <= now, "source_binding")
        self._coverage(uow)

        canonical_pairs = self._route_canonical_inventory(uow, turn_id, now)
        canonical = tuple(item[0] for item in canonical_pairs)
        indexes = self._route_index_inventory(uow, turn_id, now)
        household_snapshot = self._route_household_snapshot(uow, household_id, now)
        current_snapshot = self._route_current_snapshot(uow, household_id, now)

        # This ordinary specialization never selects among several targets and
        # never delegates legacy/historical evidence to the old helper.
        _require(len(canonical_pairs) <= 1 and len(indexes) <= 1, "unsupported_source_contract")
        _require(len(canonical_pairs) == len(indexes), "coverage_mismatch")

        watermark, current = self._household(uow, household_id, now)
        if not canonical_pairs:
            if cursor is None:
                _require(sequence is None, "source_binding")
                _require(
                    _read_one(
                        uow,
                        "SELECT 1 FROM search_status_current "
                        "WHERE operation_id=? OR turn_id=? LIMIT 1",
                        (operation_id.bytes, turn_id.bytes),
                    )
                    is None,
                    "coverage_mismatch",
                )
                _require(
                    _read_one(
                        uow,
                        "SELECT 1 FROM search_status_route_index "
                        "WHERE operation_id=? OR turn_id=? LIMIT 1",
                        (operation_id.bytes, turn_id.bytes),
                    )
                    is None,
                    "coverage_mismatch",
                )
            else:
                _require(sequence is not None and current is not None, "coverage_mismatch")
                assert current is not None
                proof = self._prove(uow, current, now)
                accounting = (
                    None
                    if current.reservation_id is None
                    else self._accounting(
                        uow,
                        current.reservation_id,
                        current.household_id,
                        current.turn_id,
                        None,
                        now,
                    )
                )
                self._require_acknowledged_current(current, cursor, accounting)
                _require(
                    current.key == SearchOperationKey(household_id, operation_id, sequence)
                    and current.turn_id == turn_id
                    and current.admitted_at == admitted_at
                    and current.route_id is None
                    and current.receipt_id is None
                    and cursor[7][1] is None
                    and cursor[7][2] is None
                    and proof.route_authorization_id is None
                    and proof.search_receipt_id is None,
                    "source_binding",
                )
            return (
                "empty",
                scope,
                canonical,
                indexes,
                household_snapshot,
                current_snapshot,
                None,
            )

        _require(cursor is not None and sequence is not None, "source_binding")
        _require(current is not None and watermark is not None, "coverage_mismatch")
        assert current is not None
        canonical_row, route = canonical_pairs[0]
        index_row = indexes[0]
        route_id = route.route_authorization_id
        index = self._index(uow, route_id, now)
        _require(index is not None, "coverage_mismatch")
        assert index is not None
        _require(
            index.ordering_kind == "admission_sequence"
            and index.key == SearchOperationKey(household_id, operation_id, sequence)
            and index.turn_id == turn_id
            and index_row[0] == route_id.bytes
            and current.route_id == route_id
            and current.key == index.key,
            "unsupported_source_contract",
        )
        self._same_copy(current, index)
        self._match_route(index, route)
        _require(
            current.cleanup_complete is False
            and current.admitted_at == admitted_at
            and route.session_id == session_id
            and (
                current.session_id == session_id
                or (current.phase in {"answered", "rejected"} and current.session_id is None)
            ),
            "source_binding",
        )

        evidence = self._prove(uow, current, now)
        assert current.reservation_id is not None
        accounting = self._accounting(
            uow,
            current.reservation_id,
            household_id,
            turn_id,
            route,
            now,
        )
        self._require_acknowledged_current(current, cursor, accounting)
        receipt = self._receipt(uow, route, now)
        _require(
            evidence.search_receipt_id == (None if receipt is None else receipt.receipt_id),
            "source_binding",
        )
        budget = self._route_budget_snapshot(uow, route)
        markers = cast(
            tuple[_RouteMarker6, ...], _search_route_consume_markers(uow, route)
        )
        calls = cast(tuple[_RouteCall19, ...], _search_route_provider_calls(uow, route))
        receipt_proof = self._route_receipt_proof(uow, route, receipt, now)
        cost = self._route_cost_snapshot(uow, accounting)

        disposition: Literal["unsent", "preserved"]
        classification: Literal["unconsumed", "consumed", "preserved"]
        proof_call_id: UUID | None
        already_released = False
        try:
            classification, proof_call_id, _phase, already_released = (
                _prove_unsent_search_route_budget_in_transaction(uow, route)
            )
            disposition = "unsent"
            _require(receipt is None and accounting.cost_ledger_id is None, "source_binding")
            _require(
                current.phase in {"reserved", "first_pass", "closing"}
                and current.validation is False
                and current.session_id == session_id,
                "source_binding",
            )
        except PermissionError as error:
            if str(error) != "search_route_budget_not_proven_unsent":
                raise
            _require(
                accounting.reservation_state in {"sent", "settled"},
                "accounting_unavailable",
            )
            if accounting.reservation_state == "settled":
                _require(
                    accounting.provider_call_outcome == "succeeded"
                    and accounting.provider_call_id is not None
                    and accounting.cost_ledger_id is not None
                    and cost is not None,
                    "accounting_unavailable",
                )
            disposition = "preserved"
            classification = "preserved"
            proof_call_id = accounting.provider_call_id

        _require(type(route.subject_id) is UUID and route.subject_id.int != 0)
        _require(current_snapshot is not None and household_snapshot is not None)
        target: _RouteTarget = (
            canonical_row,
            index_row,
            household_snapshot,
            current_snapshot,
            budget,
            markers,
            calls,
            _accounting_snapshot(accounting),
            (receipt_proof, cost),
            classification,
            route.subject_id.bytes,
            _uuid_bytes(proof_call_id),
            already_released,
        )
        _require(target[11] == target[7][1], "source_binding")
        return (
            disposition,
            scope,
            canonical,
            indexes,
            household_snapshot,
            current_snapshot,
            target,
        )

    def capture_route_removal_in_uow(
        self,
        uow: UnitOfWorkProtocol,
        *,
        preparation: _RouteRemovalToken,
    ) -> None:
        scope = self._status.require_route_original(preparation, uow)
        capture = self._route_removal_capture(uow, scope, self._now())
        self._status._record_route_capture(preparation, uow, capture=capture)
```

The `PermissionError` catch is intentionally narrow. Consumption-integrity,
source-binding, receipt, cost, marker, call, and accounting failures propagate;
they are never relabeled as preserved. `_prove` and `_accounting` run before the
classification, so preservation is available only for a fully authenticated
sent/settled graph.

---

## 4. Complete atomic current writer

Add these helpers and the fixed writer API to `SqlSearchStatusRepository`:

```python
    @staticmethod
    def _route_from_canonical(target: _RouteTarget) -> SearchRouteAuthorization:
        key, raw_bytes, version, _updated_at = target[0]
        _require(version == 1)
        try:
            raw = raw_bytes.decode("utf-8")
        except UnicodeError:
            raise SearchStatusSourceUnavailable("source_corrupt") from None
        return SqlSearchStatusRepository._parse_route(
            key,
            raw,
            datetime.max.replace(tzinfo=UTC),
        )

    @staticmethod
    def _uuid_from_bytes(value: bytes | None) -> UUID | None:
        if value is None:
            return None
        _require(type(value) is bytes and len(value) == 16 and value != bytes(16))
        return UUID(bytes=value)

    def remove_route_source_in_uow(
        self,
        uow: UnitOfWorkProtocol,
        *,
        ownership: SearchStatusMutationPermit,
    ) -> None:
        retained = self._status.route_removal_write_capture(ownership, uow)
        now = self._now()
        observed = self._route_removal_capture(uow, retained[1], now)
        self._status.claim_route_removal(
            ownership,
            uow,
            observed_capture=observed,
        )
        _require(observed[0] != "empty" and observed[6] is not None, "source_binding")
        target = observed[6]
        assert target is not None

        if observed[0] == "preserved":
            _require(target[9] == "preserved", "source_binding")
            self._status.require_route_removal_claim(ownership, uow)
            self._status._record_route_removal_candidate(
                ownership,
                uow,
                candidate="preserved_sent",
            )
            return

        _require(observed[0] == "unsent", "source_binding")
        _require(target[9] in {"unconsumed", "consumed"}, "source_binding")
        route = self._route_from_canonical(target)
        index = target[1]
        household = target[2]
        current = target[3]
        accounting = target[7]
        proof_call_raw = target[11]

        released_class = _release_proven_unsent_search_route_budget_in_transaction(
            uow,
            route,
            now,
        )
        _require(released_class == target[9], "source_binding")

        if target[9] == "consumed":
            _require(len(target[5]) == 1, "source_binding")
            marker = target[5][0]
            self._write_one(
                uow,
                "DELETE FROM idempotency_receipts WHERE id=? AND operation=? "
                "AND scope=? AND idempotency_key=? AND state=? AND expires_at=?",
                marker,
            )
        else:
            _require(not target[5], "source_binding")

        self._write_one(
            uow,
            "DELETE FROM search_status_route_index "
            "WHERE route_authorization_id=? AND household_id=? AND turn_id=? "
            "AND reservation_id=? AND issued_at=? AND receipt_id IS NULL "
            "AND ordering_kind='admission_sequence' AND operation_id=? "
            "AND admission_sequence=? AND revision=? AND phase=? "
            "AND validation_entered=?",
            (
                index[0],
                index[1],
                index[2],
                index[3],
                index[4],
                index[7],
                index[8],
                index[9],
                index[10],
                index[11],
            ),
        )
        self._write_one(
            uow,
            "DELETE FROM runtime_settings WHERE key=? "
            "AND CAST(value_json AS BLOB)=? AND version=? AND updated_at=?",
            target[0],
        )
        self._write_one(
            uow,
            "UPDATE search_status_current SET route_authorization_id=NULL,"
            "phase='closing',revision=revision+1,transitioned_at=? "
            "WHERE household_id=? AND operation_id=? AND admission_sequence=? "
            "AND turn_id=? AND context_session_id=? AND revision=? AND phase=? "
            "AND validation_entered=? AND cleanup_complete=0 AND admitted_at=? "
            "AND transitioned_at=? AND reservation_id=? "
            "AND route_authorization_id=? AND receipt_id IS NULL "
            "AND decision_audit_receipt_id IS NULL",
            (
                utc_storage(now),
                current[0],
                current[1],
                current[2],
                current[3],
                current[4],
                current[5],
                current[6],
                current[7],
                current[9],
                current[10],
                current[11],
                current[12],
            ),
        )

        household_id = UUID(bytes=current[0])
        watermark, reopened = self._household(uow, household_id, now)
        _require(reopened is not None and reopened.key is not None, "coverage_mismatch")
        assert reopened is not None and reopened.key is not None
        proof = self._prove(uow, reopened, now)
        reopened_accounting = self._accounting(
            uow,
            UUID(bytes=accounting[0]),
            household_id,
            UUID(bytes=current[3]),
            None,
            now,
        )
        proof_call_id = self._uuid_from_bytes(proof_call_raw)
        _require(
            self._route_household_snapshot(uow, household_id, now) == household
            and watermark == household[1]
            and reopened.key
            == SearchOperationKey(
                UUID(bytes=current[0]),
                UUID(bytes=current[1]),
                current[2],
            )
            and reopened.revision == current[5] + 1
            and reopened.phase == "closing"
            and reopened.validation == bool(current[7])
            and reopened.cleanup_complete is False
            and reopened.turn_id == UUID(bytes=current[3])
            and reopened.session_id == UUID(bytes=current[4])
            and reopened.admitted_at == parse_utc_storage(current[9])
            and reopened.reservation_id == UUID(bytes=current[11])
            and reopened.route_id is None
            and reopened.receipt_id is None
            and reopened.decision_audit_receipt_id is None
            and proof.route_authorization_id is None
            and proof.search_receipt_id is None
            and proof.decision_audit_receipt_id is None
            and reopened_accounting.reservation_state == "released"
            and reopened_accounting.transport_phase == "finished"
            and reopened_accounting.provider_call_id == proof_call_id
            and reopened_accounting.cost_ledger_id is None
            and _read_one(
                uow,
                "SELECT 1 FROM search_status_route_index "
                "WHERE route_authorization_id=? OR operation_id=? LIMIT 1",
                (index[0], current[1]),
            )
            is None
            and _read_one(
                uow,
                "SELECT 1 FROM runtime_settings WHERE key=?",
                (target[0][0],),
            )
            is None,
            "coverage_mismatch",
        )

        candidate = _Candidate(
            effect="cursor",
            key=reopened.key,
            revision=current[5] + 1,
            phase="closing",
            validation_entered=bool(current[7]),
            cleanup_complete=False,
            sources=_SourceIds(
                reservation_id=UUID(bytes=accounting[0]),
                provider_call_id=proof_call_id,
                cost_ledger_id=self._uuid_from_bytes(accounting[2]),
            ),
            terminal_source_kind=None,
            terminal_source_id=None,
            removed_source_fence=None,
            removed_operation_key=None,
            removed_operation_revision=None,
        )
        self._status.require_route_removal_claim(ownership, uow)
        self._status._record_route_removal_candidate(
            ownership,
            uow,
            candidate=candidate,
        )
```

The preserved candidate is the bridge's distinct `"preserved_sent"` completion,
not an ordinary cursor candidate. It causes commit acknowledgement to retain the
exact acknowledged cursor already stored in the attempt. The unsent candidate is
the existing `_Candidate(effect="cursor")`; its `removed_source_fence` remains
`None`, while the immutable permit retains the exact fence. Do not change
`_candidate_values`.

The lifecycle obtains the checked `(subject_id, revoked_route_ids)` only after
the writer has claimed and recorded one of these candidates. It then schedules
the outbox in the same original before commit. For unsent, `subject_id` is target
slot 10 and revoked IDs is exactly the target route ID. For preserved, the same
checked subject is returned with an empty tuple. The repository writer does not
construct a second effect or enqueue outside the original.

---

## 5. Exact six-field marker proof and whole-set unowned guard

**File:**

- Modify: `apps/core/src/tuntun_core/services/search/route_authorization.py`

Replace the marker reader and validator with the full captured identity. Existing
call proof and budget proof stay unchanged.

```python
def _search_route_consume_markers(
    db: UnitOfWorkProtocol,
    route: SearchRouteAuthorization,
) -> tuple[tuple[Any, ...], ...]:
    rows = db.exec_driver_sql(
        "SELECT id,operation,scope,idempotency_key,state,expires_at "
        "FROM idempotency_receipts WHERE operation='search.route.consume' "
        "AND scope=? ORDER BY id",
        (str(route.route_authorization_id),),
    ).fetchall()
    return tuple(tuple(cast(Any, row)) for row in rows)


def _require_exact_search_route_consume_marker(
    route: SearchRouteAuthorization,
    markers: tuple[tuple[Any, ...], ...],
) -> None:
    if len(markers) != 1 or len(markers[0]) != 6:
        raise _search_route_consumption_integrity()
    marker_id, operation, scope, idempotency_key, state, expires_at = markers[0]
    try:
        canonical_marker_id = str(UUID(str(marker_id)))
        parsed_expiry = parse_utc_storage(expires_at)
    except (TypeError, ValueError):
        raise _search_route_consumption_integrity() from None
    if (
        marker_id != canonical_marker_id
        or operation != "search.route.consume"
        or scope != str(route.route_authorization_id)
        or idempotency_key != str(route.attempt_id)
        or state != "consumed"
        or parsed_expiry != route.expires_at.astimezone(UTC)
    ):
        raise _search_route_consumption_integrity()
```

Add the complete read-only preflight immediately before the old helper. It reads
and proves the whole selected set before deciding whether to reject. It performs
no call, reservation, marker, canonical, privacy, status, or outbox mutation.

```python
def _selected_search_routes_for_unowned_preflight(
    db: UnitOfWorkProtocol,
    *,
    subject_id: UUID | None,
    purpose: str | None,
    turn_id: UUID | None,
) -> tuple[tuple[str, SearchRouteAuthorization], ...]:
    rows = db.exec_driver_sql(
        "SELECT key,value_json FROM runtime_settings "
        "WHERE key LIKE 'search.route.authorization.%' ORDER BY key COLLATE BINARY"
    ).fetchall()
    selected: list[tuple[str, SearchRouteAuthorization]] = []
    for key, raw in rows:
        if type(key) is not str:
            raise PermissionError("search_route_authorization_corrupt")
        route = _parse_persisted_search_route(raw)
        if key != SqlSearchRouteAuthorizations._key(route.route_authorization_id):
            raise PermissionError("search_route_authorization_key_mismatch")
        if subject_id is not None and route.subject_id != subject_id:
            continue
        if purpose is not None and route.purpose != purpose:
            continue
        if turn_id is not None and route.turn_id != turn_id:
            continue
        selected.append((key, route))
    return tuple(selected)


def _require_unowned_route_removal_preflight(
    db: UnitOfWorkProtocol,
    *,
    subject_id: UUID | None,
    purpose: str | None,
    turn_id: UUID | None,
) -> None:
    coverage_rows = db.exec_driver_sql(
        "SELECT singleton,projection_version,writer_protocol_version,state,"
        "admission_baseline,installed_route_count,installed_receipt_count "
        "FROM search_status_coverage LIMIT 2"
    ).fetchall()
    if len(coverage_rows) != 1 or tuple(coverage_rows[0][:5]) != (1, 1, 1, "complete", 0):
        raise _search_route_cleanup_integrity()
    installed_routes, installed_receipts = coverage_rows[0][5], coverage_rows[0][6]
    if (
        type(installed_routes) is not int
        or installed_routes < 0
        or type(installed_receipts) is not int
        or installed_receipts < 0
    ):
        raise _search_route_cleanup_integrity()

    selected = _selected_search_routes_for_unowned_preflight(
        db,
        subject_id=subject_id,
        purpose=purpose,
        turn_id=turn_id,
    )
    removable: list[SearchRouteAuthorization] = []
    for _key, route in selected:
        try:
            _prove_unsent_search_route_budget_in_transaction(db, route)
        except PermissionError as error:
            if str(error) == "search_route_budget_not_proven_unsent":
                continue
            raise
        removable.append(route)

    # Finish the relationship read for every removable target before evaluating
    # any rejection. This is the whole-set barrier used by mixed-set tests.
    relationships: list[
        tuple[SearchRouteAuthorization, tuple[Any, ...], tuple[Any, ...]]
    ] = []
    for route in removable:
        rows = db.exec_driver_sql(
            "SELECT route_authorization_id,household_id,turn_id,reservation_id,"
            "issued_at,receipt_id,ordering_kind,operation_id,admission_sequence,"
            "revision,phase,validation_entered FROM search_status_route_index "
            "WHERE route_authorization_id=? ORDER BY route_authorization_id",
            (route.route_authorization_id.bytes,),
        ).fetchall()
        current_rows = db.exec_driver_sql(
            "SELECT household_id,operation_id,admission_sequence,turn_id,"
            "context_session_id,revision,phase,validation_entered,cleanup_complete,"
            "admitted_at,transitioned_at,reservation_id,route_authorization_id,"
            "receipt_id,decision_audit_receipt_id FROM search_status_current "
            "WHERE route_authorization_id=? ORDER BY household_id",
            (route.route_authorization_id.bytes,),
        ).fetchall()
        relationships.append((route, tuple(rows), tuple(current_rows)))

    if any(
        len(index_rows) != 1 or len(current_rows) > 1
        for _route, index_rows, current_rows in relationships
    ):
        # Complete coverage plus a missing/duplicate index is corruption, never
        # permission for the former destructive fallback.
        raise _search_route_cleanup_integrity()
    if relationships:
        # Every proved removable route is indexed under complete coverage. A
        # turn/subject selector is not its write authority.
        raise PermissionError("search_route_removal_owner_required")
```

Replace the body of the public old helper with a validation-only result. There is
no legacy writer or positive unowned removal in this task:

```python
def release_and_delete_proven_unsent_search_routes_in_transaction(
    db: UnitOfWorkProtocol,
    *,
    now: datetime,
    subject_id: UUID | None = None,
    purpose: str | None = None,
    turn_id: UUID | None = None,
) -> tuple[UUID, ...]:
    _trusted_route_boundary_now(now)
    if subject_id is not None and type(subject_id) is not UUID:
        raise TypeError("search route subject_id must be an exact UUID")
    if turn_id is not None and type(turn_id) is not UUID:
        raise TypeError("search route turn_id must be an exact UUID")
    if purpose is not None and purpose != ConsentPurpose.WEB_SEARCH.value:
        raise ValueError("search route release requires web_search purpose")
    _require_unowned_route_removal_preflight(
        db,
        subject_id=subject_id,
        purpose=purpose,
        turn_id=turn_id,
    )
    return ()
```

`SqlSearchRouteAuthorizations.invalidate_subject_purpose_in_uow` and unowned
`SearchRouteTurnLifecycle.close_turn` retain their call to this helper and now
fail closed for an indexed removable target. They do not receive fake ownership.
`PrivacyRouteReceiptRepository.revoke_turn` currently deletes matching privacy
settings before calling the helper. Do not claim those earlier statements never
execute; the helper raises in the same caller transaction, and the caller's
exceptional exit rolls those earlier deletes back. Add a regression that reads
the privacy rows after rollback.

Profile evidence destruction continues to use
`destroy_profile_search_evidence_in_transaction`; it is not routed through this
guard or the ordinary owned writer.

### Exact genuine persistence-double update

**File:**

- Modify: `tests/integration/search/test_search_route_persistence.py`

The local `Db.exec_driver_sql` at the current marker branch must support the new
six-field route helper without changing the independent four-field read in
`receipts.py`. Insert this branch immediately before the existing
`SELECT id,idempotency_key,state,expires_at` branch, and retain that old branch
byte-for-byte for receipt tests:

```python
        if sql.startswith(
            "SELECT id,operation,scope,idempotency_key,state,expires_at "
            "FROM idempotency_receipts"
        ):
            scope = str(params[0])
            matches = sorted(
                marker
                for marker in self.idempotency
                if marker[0] == "search.route.consume" and marker[1] == scope
            )
            return Result(
                rows=[
                    (
                        str(UUID(int=90_000 + index)),
                        marker[0],
                        marker[1],
                        marker[2],
                        "consumed",
                        utc_storage(route().expires_at),
                    )
                    for index, marker in enumerate(matches)
                ]
            )
```

Insert this exact-delete branch before the existing broad
`if sql.startswith("DELETE FROM idempotency_receipts")` branch:

```python
        if sql.startswith(
            "DELETE FROM idempotency_receipts WHERE id=? AND operation=? "
            "AND scope=? AND idempotency_key=? AND state=? AND expires_at=?"
        ):
            marker_id, operation, scope, idempotency_key, state, expires_at = params
            marker = (str(operation), str(scope), str(idempotency_key))
            matches = sorted(
                item
                for item in self.idempotency
                if item[0] == "search.route.consume" and item[1] == str(scope)
            )
            expected_id = None
            for index, item in enumerate(matches):
                if item == marker:
                    expected_id = str(UUID(int=90_000 + index))
                    break
            if (
                marker not in self.idempotency
                or marker_id != expected_id
                or operation != "search.route.consume"
                or state != "consumed"
                or expires_at != utc_storage(route().expires_at)
            ):
                return Result(rowcount=0)
            self.idempotency.remove(marker)
            return Result()
```

Do not change `apps/core/src/tuntun_core/services/search/receipts.py` to consume
the six-field tuple. Its four-field query is an independent receipt-proof reader;
the fake adapter deliberately implements both SQL shapes.

---

## 6. TDD execution and exact verification matrix

The implementation owner must write the named tests first and observe the first
missing capture/writer/guard behavior before adding production code. Do not run
these commands while another agent owns Python/runtime.

### Task 1: Primitive capture and current-only classification

**Tests:**

- Extend `tests/integration/search/test_search_status_bridge_transactions.py`
  with exact-scope, duplicate capture, wrong token/bridge/original, empty with
  and without cursor, parse-equivalent raw-byte drift, and deep-equality claim
  cases.
- Extend `tests/integration/search/test_search_route_persistence.py` using
  `_owner` and `_real_route` for unconsumed, consumed, already-released, sent,
  settled/receipt, missing/extra source, and legacy/historical rejection.

Assertions must inspect the retained primitive capture through the existing test
observer only; production code must not expose it. Assert exact 13-slot target,
12-slot index, 15-slot current, six-slot marker, receipt raw proof, cost row, and
empty observed household/current snapshots.

Run the exact affected nodes selected by the root plan. Expected RED is the
missing `_RouteRemovalToken`/facet/repository API, never a timeout. After the
bridge schema and collector land, expected GREEN is all selected nodes passing.

### Task 2: Atomic current writer

Migrate both parameterizations of
`test_turn_lifecycle_releases_real_unsent_route_and_preserves_status_integrity`
and the genuine in-flight preserved case. Assert:

- exact `r3 -> r4`, phase `closing`, unchanged validation, reservation,
  admission/session, household pointer/watermark, and cleanup false;
- exact route/index removal and strict post-write selection;
- released call/reservation and exact six-field marker deletion;
- authentic consumed call ID in the candidate even if absent from the old
  acknowledged cursor;
- candidate `effect='cursor'`, no route/receipt/audit/cost and
  `removed_source_fence is None`;
- preserved current/source/index/finance and acknowledged cursor unchanged;
- outbox actual route ID for unsent and empty IDs for preserved;
- immediate cause generation/scopes unchanged and outer cleanup still pending.

Add trigger/rowcount faults at call close, reservation release, marker delete,
index delete, raw-byte canonical delete, current CAS, and outbox. Each failure
must prove full rollback of finance, marker, source, index, current, household,
candidate, and outbox.

### Task 3: Unowned whole-set guard

Update direct helper, turn close, subject-purpose invalidation, and privacy-turn
tests to expect `search_route_removal_owner_required` for valid indexed removable
routes. Add a mixed selected set where an early removable target precedes a later
indexed target and assert no financial/source mutation. In privacy revocation,
assert privacy deletes attempted before the helper are rolled back by the caller
transaction. Missing index and incomplete coverage must fail with cleanup
integrity; no test may restore an unowned positive deletion fixture.

### Verification commands for the implementation owner

Run focused capture/writer/guard nodes first, then the full named native gates
from the root-assembled plan. Every command must finish terminally; poll an exact
live handle and never restart from silence. Capture the exact command, exit code,
duration, pass/fail count, and warning count in the implementation report.

---

## 7. Plan self-review

- `_RouteRemovalScope` has optional sequence only when the acknowledged cursor is
  absent; repository code never derives it from SQL.
- Target has exactly 13 slots: canonical, index, household, current, budget,
  markers, calls, accounting, preserved proof, classification, subject, proof
  call, already-released.
- `_RoutePreservedProof` always exists as a pair; unsent is `(None, None)`, sent
  may have neither, settled has cost, and authenticated answered/rejected has
  receipt plus cost.
- Empty capture retains the exact scope and observed household/current absence or
  values, plus complete zero-length inventories, and receives no permit.
- Current-live collector rejects legacy/historical/non-current/multiple/missing
  targets and never selects a latest revision.
- Writer obtains sealed capture before re-read, deep-equality claims before its
  first write, and uses the same original throughout.
- Marker deletion uses all six captured fields. Canonical deletion uses retained
  raw UTF-8 bytes through `CAST(value_json AS BLOB)` plus version/time.
- Current CAS includes exact context session, admitted time, prior transition
  time, route/reservation, revision/phase/validation/cleanup, and null receipt/audit.
- Preserved completion is the distinct `"preserved_sent"` literal and does not
  reconstruct or refresh the acknowledged cursor.
- Unsent candidate keeps `removed_source_fence=None`; the permit owns the fence,
  and `_candidate_values` remains unchanged.
- The old helper performs full read-only preflight, never mutates, and may fail
  closed until authentic historical/consent ownership exists. Earlier privacy
  deletes rely on transaction rollback; the plan does not say they never ran.
- No production file, test, Python process, static checker, Git operation, or
  external system was touched while authoring this plan.


## Appendix 3: search-unsent-owned-shell-preparation.md

# Owned route shell — code-plan preparation

2026-09-23. Root source preparation, NOT an implementation release. Read with
the adopted `2026-09-23-search-owned-route-removal-design.md`. The full plan must
combine this shell with the exact bridge, repository, guard, fixture and fault
test code; this document alone is not executable project scope.

## Shell boundary

Add TYPE_CHECKING imports for `_OperationHandoff`, `_Record`, `_Cleanup` and
`SearchCloseReason` in route_authorization.py. Use the existing `suppress` import
for a content-free secondary note helper. Native original protocol/type
alignment belongs in the bridge/port code: factory return remains the same
actual original and the route note operation validates the separate release
observer without widening general transaction-write protocols.

The planned helper and method below are exact code, subject to checking the final
bridge spellings before inclusion in the complete plan. This uses manual entry
only to retain the factory original before its await; every successful entry
still receives its actual native exit, and failed entry receives same-task close.

```python
def _route_cleanup_error(
    primary: BaseException | None, secondary: BaseException
) -> BaseException:
    if primary is None:
        return secondary
    with suppress(BaseException):
        BaseException.add_note(
            primary, f"additional search route cleanup failure: {type(secondary).__name__}"
        )
    return primary


# Method on SearchRouteTurnLifecycle.
async def close_owned_turn(
    self,
    *,
    handoff: _OperationHandoff,
    record: _Record,
    cleanup: _Cleanup,
    reason: SearchCloseReason,
) -> None:
    handoff._cleanup_owner(record, cleanup)
    if handoff.routes is not self:
        raise PermissionError("search_cleanup_owner")
    if type(reason) is not str or reason not in _SEARCH_ROUTE_CLOSE_REASONS:
        raise ValueError("search route lifecycle close reason invalid")
    token = handoff._status_prepare_route_removal(record, cleanup)
    try:
        original = handoff._uow_factory()
    except BaseException as primary:
        try:
            handoff._status_abandon_route_preparation(record, cleanup, token)
        except BaseException as secondary:
            _route_cleanup_error(primary, secondary)
        raise

    primary_error: BaseException | None = None
    entered = False
    bound = False
    acknowledgment = "unresolved"
    try:
        handoff._status_note_route_original(record, cleanup, token, original)
        await original.__aenter__()
        entered = True
        handoff._status_bind_route_original(record, cleanup, token, original)
        bound = True
        await original.run_sync(
            lambda db: handoff._status_repository.capture_route_removal_in_uow(
                db, preparation=token
            )
        )
        ownership = handoff._status_seal_route_removal(record, cleanup, token)
        if ownership is None:
            await original.rollback()
        else:
            await original.run_sync(
                lambda db: handoff._status_repository.remove_route_source_in_uow(
                    db, ownership=ownership
                )
            )
            disposition, subject_id, revoked_ids = handoff._status_route_effect(
                record, cleanup, token
            )
            # The accessor validates disposition and all effect data against
            # the retained claim/candidate. The shell supplies no target IDs.
            assert disposition in {"unsent", "sent"}
            await self._revocation_effects.schedule_after_commit(
                original,
                event_id=self._event_id_factory(),
                subject_id=subject_id,
                purpose=ConsentPurpose.WEB_SEARCH.value,
                revoked_route_authorization_ids=revoked_ids,
                now=_trusted_route_boundary_now(self._clock()),
            )
            await original.commit()
    except BaseException as error:
        primary_error = error
        if not bound:
            try:
                handoff._status_route_entry_failed(record, cleanup, token, original)
            except BaseException as secondary:
                primary_error = _route_cleanup_error(primary_error, secondary)
    finally:
        try:
            if entered:
                await original.__aexit__(
                    None if primary_error is None else type(primary_error),
                    primary_error,
                    None if primary_error is None else primary_error.__traceback__,
                )
            else:
                await original.aclose()
        except BaseException as secondary:
            primary_error = _route_cleanup_error(primary_error, secondary)
            # Bounded same-task recovery of the same original, never a new
            # factory result or a shield-created replacement task.
            try:
                await original.aclose()
            except BaseException as recovery_error:
                primary_error = _route_cleanup_error(primary_error, recovery_error)
        try:
            acknowledgment = handoff._status_ack_route_original(record, cleanup, token)
        except BaseException as secondary:
            primary_error = _route_cleanup_error(primary_error, secondary)
        if acknowledgment == "unresolved":
            try:
                handoff._status_route_recovery_failed(record, cleanup, token)
            except BaseException as secondary:
                primary_error = _route_cleanup_error(primary_error, secondary)
    if primary_error is not None:
        raise primary_error
    if acknowledgment not in {"committed", "checked_empty"}:
        raise PermissionError("search_status_pending_recovery")
```

## Root review obligations before release

- The note operation must retain the exact real original without reading a native
  outcome prematurely. A malformed factory result is rejected, but a valid native
  original must not become unretained if a later observation raises. Test note
  failure separately if protocol validation can invoke a callback.
- A test delegate that raises after a successful active bind must not cause
  `_status_route_entry_failed` to clear that bound state; that method rejects
  the downgrade, the same original is closed, and its real rollback can settle.
- Ack failure is retained/pending even if native release succeeded. Do not turn
  delivery of an exception or a result into known transaction outcome.
- This shell never waits on its own settlement signal. `_clean` observes the
  preceding ordinary attempt only, and later waiters inspect unresolved state
  after the done failure signal.
- Early-close and per-scope handoff call sites, pending finish retention and
  fallback owner retention must change in the same implementation unit. They
  are not supplied by adding this method alone.
- Empty permit absence is allowed only after token-only bridge seal has proved
  checked-empty. Optional ownership in repository deletion remains forbidden.
- Shared lifecycle's historical factory is intentionally unused by this method.
  A raising trap on it plus genuine handoff factory proves the wiring in tests.


## Appendix 4: search-unsent-owned-interface-migration-preparation.md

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


## Appendix 5: search-owned-route-sql-fault-test-preparation.md

# Owned search route SQL atomicity and unowned-guard test preparation

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> `superpowers:subagent-driven-development` or `superpowers:executing-plans`.
> These tests are RED before the repository/bridge implementation and must be
> observed failing for the intended missing behavior before production changes.

**Goal:** Prove every owned current-route destructive stage is atomic through the
actual cleanup owner and prove every old unowned helper caller fails closed before
search financial mutation.

**Architecture:** Extend the genuine migrated SQLCipher fixture in
`tests/integration/search/test_search_owned_route_entry_faults.py`. The seven
writer faults use `_entry_case`, `_request_cleanup`, `_wait_event`,
`_quiesce_producer_once`, `_real_route`, and the full-table `_snapshot`. Each
fault is a real SQLite trigger; SQLAlchemy's `handle_error` event independently
proves the intended statement reached SQLite. Guard tests use the same real
signed route producer and compare full snapshots around public entry points.

**Tech stack:** pytest/pytest-asyncio, SQLAlchemy events, SQLite triggers,
SQLCipher migrations, native `AsyncUnitOfWork` outcome/release observation.

## Global constraints

- Modify no fake outcome, claim, candidate, transaction, or native release flag.
- Fault cleanup always starts through the real `_request` cleanup task and is
  joined through `_wait_event` plus `_quiesce_producer_once`.
- Never call `aclose`, acknowledge, or recover the faulted original from the
  outer test task. `_entry_case` only verifies release during teardown.
- Use a consumed genuine route for all seven stages so provider-call close,
  reservation release, and exact marker deletion are real prerequisites.
- Every stage proves the full database snapshot unchanged, native rollback and
  full release, cursor unchanged, no outbox signal, and exact cleanup-owner task.
- Error assertions derive their note from the real error type; they do not
  hardcode `_EntryFault` for SQLAlchemy failures.
- Guard tests use real migrated databases and signed producers. Missing-index and
  incomplete-coverage rows are negative corruption fixtures only, never positive
  legacy/historical authority.
- This packet adds no worker/cancellation/result-loss cases beyond SQL/guard scope.

---

## 1. Imports and generic cleanup assertion

**File:** `tests/integration/search/test_search_owned_route_entry_faults.py`

Add these imports to the installed genuine entry-fault module:

```python
from typing import Literal
from threading import get_ident
from uuid import uuid4

from sqlalchemy import event
from tuntun_contracts.base import Commitment
from tuntun_core.services.privacy.route_receipts import (
    PrivacyRouteReceiptDraft,
    PrivacyRouteReceiptRepository,
)
from tuntun_core.services.search.route_authorization import (
    SearchRouteRevocationEffects,
    SearchRouteRevocationOutbox,
    SearchRouteTurnLifecycle,
    SqlSearchRouteAuthorizations,
    release_and_delete_proven_unsent_search_routes_in_transaction,
)
```

Keep the existing route-authorization imports only once. Replace the one
hardcoded note assertion in `_assert_cleanup_error` with the actual error class:

```python
def _assert_cleanup_error(case, primary):
    cleanup = case.cleanup
    assert cleanup is not None and cleanup.owner is not None
    assert cleanup.owner.done() and not cleanup.owner.cancelled()
    assert cleanup.settlement.done()
    result = cleanup.settlement.result()
    assert result is cleanup.owner.result() and result.error is primary
    assert case.route_errors == [primary]
    assert case.route_tasks == [cleanup.owner]
    assert case.factory_tasks == [cleanup.owner]
    assert getattr(case.body_primary, "__notes__", ()) == [
        f"additional search cleanup failure: {type(primary).__name__}"
    ]
    assert case.owner.record.status is case.slot
    assert not case.slot.retired and case.slot.finish_permit is None
    assert case.slot.acknowledged_cause_generation == 0
    assert cleanup.acknowledged_cause_generation == 0
    assert cleanup.applied_scopes == set()
    assert _cursor(case.owner) == case.cursor
    assert case.network_calls == []
```

This preserves the existing entry-fault assertions for `_EntryFault` while also
accepting the genuine SQLAlchemy exception type raised by SQLite.

---

## 2. Seven real destructive-stage triggers

Add the closed stage literal and trigger installer. The trigger is installed in
its own committed setup transaction, before the actual cleanup owner begins.

```python
_OwnedSqlStage = Literal[
    "provider_call_close",
    "reservation_release",
    "marker_delete",
    "index_delete",
    "canonical_delete",
    "current_cas",
    "outbox_insert",
]


async def _install_owned_sql_fault(database, case, stage: _OwnedSqlStage):
    route = case.route
    trigger = f"owned_route_fault_{stage}"
    tag = f"injected owned route {stage}"

    def install(tx):
        marker = tx.exec_driver_sql(
            "SELECT id FROM idempotency_receipts "
            "WHERE operation='search.route.consume' AND scope=? "
            "AND idempotency_key=? AND state='consumed'",
            (str(route.route_authorization_id), str(route.attempt_id)),
        ).one()
        marker_id = str(marker[0])
        if stage == "provider_call_close":
            sql = (
                f"CREATE TRIGGER {trigger} BEFORE UPDATE OF outcome,transport_phase,finished_at "
                "ON provider_calls "
                f"WHEN OLD.authorization_id='{route.route_authorization_id}' "
                "AND NEW.outcome='cancelled' AND NEW.transport_phase='finished' "
                f"BEGIN SELECT RAISE(ABORT,'{tag}'); END"
            )
            fragment = "UPDATE provider_calls SET outcome='cancelled'"
        elif stage == "reservation_release":
            sql = (
                f"CREATE TRIGGER {trigger} BEFORE UPDATE OF state,transport_phase,reconciled_at "
                "ON budget_reservations "
                f"WHEN OLD.id='{route.budget_reservation_id}' "
                "AND NEW.state='released' AND NEW.transport_phase='finished' "
                f"BEGIN SELECT RAISE(ABORT,'{tag}'); END"
            )
            fragment = "UPDATE budget_reservations SET state='released'"
        elif stage == "marker_delete":
            sql = (
                f"CREATE TRIGGER {trigger} BEFORE DELETE ON idempotency_receipts "
                f"WHEN OLD.id='{marker_id}' "
                "AND OLD.operation='search.route.consume' "
                f"AND OLD.scope='{route.route_authorization_id}' "
                f"AND OLD.idempotency_key='{route.attempt_id}' AND OLD.state='consumed' "
                f"BEGIN SELECT RAISE(ABORT,'{tag}'); END"
            )
            fragment = "DELETE FROM idempotency_receipts WHERE id=?"
        elif stage == "index_delete":
            sql = (
                f"CREATE TRIGGER {trigger} BEFORE DELETE ON search_status_route_index "
                f"WHEN OLD.route_authorization_id=X'{route.route_authorization_id.bytes.hex()}' "
                f"BEGIN SELECT RAISE(ABORT,'{tag}'); END"
            )
            fragment = "DELETE FROM search_status_route_index"
        elif stage == "canonical_delete":
            sql = (
                f"CREATE TRIGGER {trigger} BEFORE DELETE ON runtime_settings "
                "WHEN OLD.key="
                f"'search.route.authorization.{route.route_authorization_id}' "
                f"BEGIN SELECT RAISE(ABORT,'{tag}'); END"
            )
            fragment = "DELETE FROM runtime_settings WHERE key=?"
        elif stage == "current_cas":
            sql = (
                f"CREATE TRIGGER {trigger} BEFORE UPDATE OF "
                "route_authorization_id,phase,revision,transitioned_at "
                "ON search_status_current "
                f"WHEN OLD.household_id=X'{route.household_id.bytes.hex()}' "
                "AND NEW.route_authorization_id IS NULL AND NEW.phase='closing' "
                f"BEGIN SELECT RAISE(ABORT,'{tag}'); END"
            )
            fragment = "UPDATE search_status_current SET route_authorization_id=NULL"
        else:
            assert stage == "outbox_insert"
            sql = (
                f"CREATE TRIGGER {trigger} BEFORE INSERT ON runtime_settings "
                "WHEN NEW.key LIKE 'search.route.revocation.%' "
                f"BEGIN SELECT RAISE(ABORT,'{tag}'); END"
            )
            fragment = "INSERT INTO runtime_settings"
        tx.exec_driver_sql(sql)
        return trigger, tag, fragment

    async with database.factory() as original:
        result = await original.run_sync(install)
        await original.commit()
    return result


async def _drop_owned_sql_fault(database, trigger):
    async with database.factory() as original:
        await original.run_sync(
            lambda tx: tx.exec_driver_sql(f"DROP TRIGGER IF EXISTS {trigger}")
        )
        await original.commit()
```

The dynamic values are canonical UUIDs or hex UUID bytes created by the genuine
fixture. No test-controlled arbitrary string enters the trigger SQL.

Add one parametrized test containing the complete native and persistence proof:

```python
@pytest.mark.parametrize(
    "stage",
    (
        "provider_call_close",
        "reservation_release",
        "marker_delete",
        "index_delete",
        "canonical_delete",
        "current_cas",
        "outbox_insert",
    ),
)
async def test_owned_route_sql_fault_rolls_back_every_destructive_stage(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    stage,
):
    async with _entry_case(
        database, route_clock, catalog, budget_evidence, monkeypatch
    ) as case:
        async with database.factory() as original:
            route, claim = await SqlSearchRouteAuthorizations().consume_for_adapter_in_uow(
                original,
                case.route.route_authorization_id,
                route_clock.now(),
            )
            assert route == case.route
            assert claim.route_authorization_id == case.route.route_authorization_id
            await original.commit()

        before = await _snapshot(database)
        trigger, tag, fragment = await _install_owned_sql_fault(database, case, stage)
        handled = []

        def observe_handle_error(context):
            if tag in str(context.original_exception):
                handled.append(
                    (
                        context.statement,
                        context.original_exception,
                        get_ident(),
                    )
                )

        event.listen(database.engine, "handle_error", observe_handle_error)
        try:
            cleanup = _request_cleanup(case)
            await _wait_event(case.route_finished)
            await _quiesce_producer_once(case)
        finally:
            event.remove(database.engine, "handle_error", observe_handle_error)

        assert len(case.route_errors) == 1
        primary = case.route_errors[0]
        _assert_cleanup_error(case, primary)
        assert len(handled) == 1
        statement, original_error, worker_thread = handled[0]
        assert type(statement) is str and fragment in statement
        assert tag in str(original_error)
        assert worker_thread != get_ident()
        assert case.route_tasks == [cleanup.owner]

        assert len(case.originals) == 1
        faulted = case.originals[0]
        outcome = faulted.transaction_outcome
        assert outcome is not None
        assert outcome.state == "rolled_back" and outcome.exit_complete is True
        assert faulted.terminal_release_complete is True
        assert faulted._sync is None and faulted._task_owner is None
        assert not faulted._owns_lock and not faulted._owner_claimed
        assert not database.factory._transaction_lock.locked()
        assert database.factory._active_owner is None

        attempt = case.preparations[0]
        assert attempt.original is None and attempt.capture is None
        assert attempt.candidate is None and attempt.ownership is None
        assert attempt.transaction_id == outcome.transaction_id
        assert attempt.entry_settled and attempt.bound and attempt.claimed
        assert attempt.settlement.done()
        assert case.slot.route_removal is None
        assert case.slot.route_removal_ack == (attempt.token, "rolled_back")
        assert _cursor(case.owner) == case.cursor
        assert case.signals == []
        assert await _snapshot(database) == before

        await _drop_owned_sql_fault(database, trigger)
```

The `claim` local is deliberately retained by the test setup: it proves the
provider call and marker were produced by the real consume path. The test does
not write either row itself. The trigger is dropped only after rollback/native
release/snapshot assertions, so a premature retry cannot pass silently.

**Exact RED selector:**

```text
tests/integration/search/test_search_owned_route_entry_faults.py::test_owned_route_sql_fault_rolls_back_every_destructive_stage
```

Expected pre-implementation result: seven failures at the first missing owned
repository writer behavior, with no timeout and no test-created outcome.

---

## 3. Genuine second-route producer and write observer

The mixed-set test needs two independently admitted, signed, indexed current
routes sharing one subject. Do not duplicate `_real_route`, because it registers
the module commit signal. Add this helper beside `_real_route`'s import:

```python
@asynccontextmanager
async def _another_real_route(
    database,
    route_clock,
    catalog,
    budget_evidence,
    *,
    subject_id,
):
    from tests.fixtures.search_status_owned import _owner
    from tests.integration.search.test_search_status_route_writes import (
        _adapter,
        _assert_bound,
        _changed,
        _persist,
        _reserved_route,
        _seal,
    )

    with _owner(database, route_clock, catalog, budget_evidence) as owner:
        route = _changed(await _reserved_route(database, owner), subject_id=subject_id)
        permit = _seal(owner, route)
        adapter, originals = _adapter(database, owner)
        try:
            await _persist(adapter, owner, route, permit)
            await _assert_bound(database, owner, route, permit)
            yield owner, route
        finally:
            for original in (*originals, *owner.originals):
                await original.aclose()
```

This uses the same real admission, budget reservation, sealed status permit,
canonical route persistence, and index/current assertions as `_real_route`.
Changing the subject goes through `_changed`, which performs strict model
revalidation before the permit is sealed.

Add a statement observer that records only destructive search-route statements:

```python
@asynccontextmanager
async def _route_mutation_observer(database):
    statements = []

    def observe(connection, cursor, statement, parameters, context, executemany):
        normalized = " ".join(statement.upper().split())
        destructive = (
            normalized.startswith("UPDATE PROVIDER_CALLS"),
            normalized.startswith("UPDATE BUDGET_RESERVATIONS"),
            normalized.startswith("DELETE FROM IDEMPOTENCY_RECEIPTS"),
            normalized.startswith("DELETE FROM SEARCH_STATUS_ROUTE_INDEX"),
            normalized.startswith("UPDATE SEARCH_STATUS_CURRENT"),
            normalized.startswith("DELETE FROM RUNTIME_SETTINGS")
            and "SEARCH.ROUTE.AUTHORIZATION." in repr(parameters).upper(),
            normalized.startswith("INSERT INTO RUNTIME_SETTINGS")
            and "SEARCH.ROUTE.REVOCATION." in repr(parameters).upper(),
        )
        if any(destructive):
            statements.append((normalized, parameters))

    event.listen(database.engine, "before_cursor_execute", observe)
    try:
        yield statements
    finally:
        event.remove(database.engine, "before_cursor_execute", observe)
```

The observer is evidence for the guard position; the full snapshot remains the
durable rollback proof.

---

## 4. Old unowned indexed-route callers fail closed

Add the three direct caller cases. Each starts from one genuine current indexed
route and asserts the whole-set guard rejects before a financial or route-source
write. The lifecycle owns its UoW, while the helper and subject-purpose adapter
use an explicit UoW which the test rolls back after the expected rejection.

```python
@pytest.mark.parametrize(
    "caller",
    ("direct_helper", "turn_lifecycle", "subject_purpose"),
)
async def test_unowned_indexed_route_callers_fail_closed_without_mutation(
    database,
    route_clock,
    catalog,
    budget_evidence,
    caller,
):
    async with _real_route(database, route_clock, catalog, budget_evidence) as (
        owner,
        route,
        adapter,
        signals,
    ):
        before = await _snapshot(database)
        cursor = _cursor(owner)

        async with _route_mutation_observer(database) as writes:
            if caller == "turn_lifecycle":
                lifecycle = SearchRouteTurnLifecycle(
                    uow_factory=database.factory,
                    revocation_effects=SearchRouteRevocationEffects(
                        SearchRouteRevocationOutbox()
                    ),
                    clock=route_clock.now,
                )
                with pytest.raises(
                    PermissionError,
                    match="^search_route_removal_owner_required$",
                ):
                    await lifecycle.close_turn(turn_id=route.turn_id, reason="cancel")
            else:
                async with database.factory() as original:
                    with pytest.raises(
                        PermissionError,
                        match="^search_route_removal_owner_required$",
                    ):
                        if caller == "direct_helper":
                            await original.run_sync(
                                lambda tx: (
                                    release_and_delete_proven_unsent_search_routes_in_transaction(
                                        tx,
                                        now=route_clock.now(),
                                        turn_id=route.turn_id,
                                    )
                                )
                            )
                        else:
                            assert caller == "subject_purpose"
                            await SqlSearchRouteAuthorizations().invalidate_subject_purpose_in_uow(
                                original,
                                route.subject_id,
                                "web_search",
                                route_clock.now(),
                            )
                    await original.rollback()

        assert writes == []
        assert await _snapshot(database) == before
        assert _cursor(owner) == cursor
        assert signals == []
```

**Exact RED selector:**

```text
tests/integration/search/test_search_owned_route_entry_faults.py::test_unowned_indexed_route_callers_fail_closed_without_mutation
```

Expected pre-implementation result: all three old callers still remove the
route, so the expected owner rejection is absent.

---

## 5. Whole-set mixed consumed/unconsumed barrier

This case consumes one of two genuine indexed routes sharing the selected
subject and leaves the other genuinely unconsumed. It checks both owner cursors,
the whole database, and an in-transaction SQL observer.

```python
async def test_unowned_mixed_selected_set_rejects_before_first_financial_mutation(
    database,
    route_clock,
    catalog,
    budget_evidence,
):
    async with _real_route(database, route_clock, catalog, budget_evidence) as (
        first_owner,
        first_route,
        adapter,
        signals,
    ):
        async with _another_real_route(
            database,
            route_clock,
            catalog,
            budget_evidence,
            subject_id=first_route.subject_id,
        ) as (second_owner, second_route):
            consumed = min(
                (first_route, second_route),
                key=lambda route: str(route.route_authorization_id),
            )
            async with database.factory() as original:
                route, claim = await SqlSearchRouteAuthorizations().consume_for_adapter_in_uow(
                    original,
                    consumed.route_authorization_id,
                    route_clock.now(),
                )
                assert route == consumed
                assert claim.route_authorization_id == consumed.route_authorization_id
                await original.commit()

            before = await _snapshot(database)
            cursors = (_cursor(first_owner), _cursor(second_owner))
            async with _route_mutation_observer(database) as writes:
                async with database.factory() as original:
                    with pytest.raises(
                        PermissionError,
                        match="^search_route_removal_owner_required$",
                    ):
                        await original.run_sync(
                            lambda tx: (
                                release_and_delete_proven_unsent_search_routes_in_transaction(
                                    tx,
                                    now=route_clock.now(),
                                    subject_id=first_route.subject_id,
                                    purpose="web_search",
                                )
                            )
                        )
                    await original.rollback()

            assert writes == []
            assert await _snapshot(database) == before
            assert (_cursor(first_owner), _cursor(second_owner)) == cursors
            assert signals == []
```

**Exact RED selector:**

```text
tests/integration/search/test_search_owned_route_entry_faults.py::test_unowned_mixed_selected_set_rejects_before_first_financial_mutation
```

Expected pre-implementation result: the old helper reaches at least one
reservation/provider/marker/source mutation instead of rejecting at the
whole-set read barrier. The explicit SQL observer prevents a rollback from
hiding that ordering defect.

---

## 6. Missing-index and incomplete-coverage corruption reject read-only

These are negative corruption fixtures. They never authorize deletion and are
created only after `_real_route` has produced a valid signed current route.

```python
@pytest.mark.parametrize("corruption", ("missing_index", "incomplete_coverage"))
async def test_unowned_route_guard_rejects_incomplete_status_proof_without_mutation(
    database,
    route_clock,
    catalog,
    budget_evidence,
    corruption,
):
    async with _real_route(database, route_clock, catalog, budget_evidence) as (
        owner,
        route,
        adapter,
        signals,
    ):
        async with database.factory() as original:
            if corruption == "missing_index":
                result = await original.run_sync(
                    lambda tx: tx.exec_driver_sql(
                        "DELETE FROM search_status_route_index "
                        "WHERE route_authorization_id=?",
                        (route.route_authorization_id.bytes,),
                    )
                )
                assert result.rowcount == 1
            else:
                result = await original.run_sync(
                    lambda tx: tx.exec_driver_sql(
                        "UPDATE search_status_coverage SET state='incomplete',"
                        "installed_route_count=NULL,installed_receipt_count=NULL "
                        "WHERE singleton=1 AND state='complete'"
                    )
                )
                assert result.rowcount == 1
            await original.commit()

        before = await _snapshot(database)
        cursor = _cursor(owner)
        async with _route_mutation_observer(database) as writes:
            async with database.factory() as original:
                with pytest.raises(
                    PermissionError,
                    match="^search_route_cleanup_integrity$",
                ):
                    await original.run_sync(
                        lambda tx: (
                            release_and_delete_proven_unsent_search_routes_in_transaction(
                                tx,
                                now=route_clock.now(),
                                turn_id=route.turn_id,
                            )
                        )
                    )
                await original.rollback()

        assert writes == []
        assert await _snapshot(database) == before
        assert _cursor(owner) == cursor
        assert signals == []
```

**Exact RED selector:**

```text
tests/integration/search/test_search_owned_route_entry_faults.py::test_unowned_route_guard_rejects_incomplete_status_proof_without_mutation
```

Expected pre-implementation result: missing index and incomplete coverage do not
yet form a fail-closed barrier in the generic helper.

---

## 7. Privacy revoke rolls earlier genuine deletes back

Use two independently HMAC-signed privacy receipts for the real indexed route's
turn. Two legacy privacy rows are genuinely deleted before the route helper is
called; the owner guard then aborts the UoW, and the full snapshot plus active
loads prove both deletes rolled back.

```python
def _privacy_route_draft(route, index):
    request_id = uuid4()
    return PrivacyRouteReceiptDraft(
        receipt_id=uuid4(),
        request_id=request_id,
        attempt_id=uuid4(),
        purpose="cloud_reasoning",
        budget_category="llm",
        household_id=route.household_id,
        subject_id=route.subject_id,
        session_id=route.session_id,
        turn_id=route.turn_id,
        correlation_id=request_id,
        identity_mode="verified_subject",
        identity_confidence_band="high",
        language_mode="en",
        removed_categories=(f"route_test_{index}",),
        maximum_outbound_sensitivity="household",
        provider="openai",
        model="gpt-5.6-sol",
        request_commitment=Commitment(
            algorithm="HMAC-SHA-256",
            key_id="privacy-route-request-v1",
            value_b64="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
        ),
        max_input_bytes=32_000,
        max_input_units=8_000,
        prompt_bundle_sha256="a" * 64,
        policy_version="policy-v1",
        model_manifest_sha256="b" * 64,
        store=False,
        memory_item_count=0,
        memory_item_types=(),
        consent_receipt_ids=(uuid4(),),
        redaction_receipt_id=uuid4(),
        budget_reservation_id=route.budget_reservation_id,
        outcome="authorized",
        retention_actions=("provider_store_false", "local_commitments_only"),
        expires_at=route.expires_at,
    )


async def test_privacy_revoke_rolls_back_real_earlier_deletes_on_indexed_route_guard(
    database,
    route_clock,
    catalog,
    budget_evidence,
):
    async with _real_route(database, route_clock, catalog, budget_evidence) as (
        owner,
        route,
        adapter,
        signals,
    ):
        repository = PrivacyRouteReceiptRepository(
            database.factory,
            clock=route_clock,
            receipt_hmac_root=bytes(range(32)),
            receipt_hmac_key_id="privacy-route-hmac-v1",
        )
        recorded = []
        for index in range(2):
            recorded.append(
                await repository.record_once(_privacy_route_draft(route, index))
            )
        receipts = tuple(recorded)
        legacy_keys = {
            f"privacy.receipt.{receipt.receipt_id}" for receipt in receipts
        }
        before = await _snapshot(database)
        cursor = _cursor(owner)
        observed_deletes = []

        def observe(connection, cursor, statement, parameters, context, executemany):
            normalized = " ".join(statement.upper().split())
            if normalized == "DELETE FROM RUNTIME_SETTINGS WHERE KEY=?":
                key = parameters[0]
                if key in legacy_keys:
                    observed_deletes.append(key)

        event.listen(database.engine, "before_cursor_execute", observe)
        try:
            with pytest.raises(
                PermissionError,
                match="^search_route_removal_owner_required$",
            ):
                await repository.revoke_turn(route.turn_id)
        finally:
            event.remove(database.engine, "before_cursor_execute", observe)

        assert observed_deletes == sorted(legacy_keys)
        assert await _snapshot(database) == before
        assert _cursor(owner) == cursor
        assert signals == []
        for receipt in receipts:
            assert await repository.load(receipt.receipt_id) == receipt
            async with database.factory() as original:
                assert (
                    await repository.require_active_in_uow(
                        original,
                        receipt.receipt_id,
                        route.turn_id,
                    )
                    == receipt
                )
                await original.rollback()
```

**Exact RED selector:**

```text
tests/integration/search/test_search_owned_route_entry_faults.py::test_privacy_revoke_rolls_back_real_earlier_deletes_on_indexed_route_guard
```

Expected pre-implementation result: `revoke_turn` commits the privacy deletes and
old route removal instead of raising the owner guard. The observer proves the
privacy deletes were actually reached; the post-implementation snapshot proves
transaction rollback, not a claim that those earlier statements never ran.

---

## 8. Exact focused execution order

After merging these proposals into the test module, run only these RED selectors
before production changes:

```text
tests/integration/search/test_search_owned_route_entry_faults.py::test_owned_route_sql_fault_rolls_back_every_destructive_stage
tests/integration/search/test_search_owned_route_entry_faults.py::test_unowned_indexed_route_callers_fail_closed_without_mutation
tests/integration/search/test_search_owned_route_entry_faults.py::test_unowned_mixed_selected_set_rejects_before_first_financial_mutation
tests/integration/search/test_search_owned_route_entry_faults.py::test_unowned_route_guard_rejects_incomplete_status_proof_without_mutation
tests/integration/search/test_search_owned_route_entry_faults.py::test_privacy_revoke_rolls_back_real_earlier_deletes_on_indexed_route_guard
```

Then rerun the same selectors GREEN, followed by the adopted native and consumer
gates. This source-only packet did not execute them and does not claim runtime
results.


## Appendix 6: search-owned-route-capture-test-preparation.md

# Owned route capture authority test preparation

> **For agentic workers:** Use superpowers:subagent-driven-development or superpowers:executing-plans only after root releases this test packet. This document contains proposed tests, not permission to execute them.

**Goal:** Prove exact owner/bridge/token/original authority and complete retained-capture comparison before the first route-removal write.

**Architecture:** Reuse the released genuine `_entry_case` harness, real signed route producer, actual `_request` cleanup task and native originals. Intercept only a boundary to inject a negative argument or real same-transaction SQL drift; successful first capture/claim always delegates to the genuine implementation.

**Tech Stack:** Existing pytest/asyncio, migrated SQLCipher and SQLAlchemy connection statement observation.

## Global constraints

- Source document only; no production/test source edits, Python, tests, statics, Git or external execution was performed for this preparation.
- Adopted spec: `docs/superpowers/specs/2026-09-23-search-owned-route-removal-design.md`, read in full.
- Shared schema: `.superpowers/sdd/search-unsent-owned-bridge-code-plan.md` Task 1 and `.superpowers/sdd/search-unsent-owned-repository-code-plan.md`. Target13 is canonical/index/household/current/budget/markers/calls/accounting/preserved-proof/classification/subject/proof-call/already-released. Slot 8 is always the exact preserved-proof 2-tuple. No independent codec or schema is introduced here.
- No synthetic successful cursor, candidate, claim, outcome, owner, finance row or capture is used. Malformed values and SQL corruption are negative-only inputs, inside an actual cleanup original that must roll back completely.
- SQL-trigger and generic old-helper guard tests belong to the repository writer's packet. Native callback/commit delivery, acknowledgement and close/release faults belong to the separate native fault packet.
- Root owns execution and acceptance. Terminal/completion Gate B remains outside these tests' success claims.

## Single implementation task

**Create, only after release:** `tests/integration/search/test_search_owned_route_capture_authority.py`.

**Existing genuine helpers:** Import `_entry_case`, `_request_cleanup`, `_wait_event`, `_quiesce_producer_once` from `tests/integration/search/test_search_owned_route_entry_faults.py`. `_entry_case` itself uses `_real_route`, which invokes genuine start/reserve/signed route producers, and installs a real empty citation manager. Do not copy or replace that harness.

**Fixed authority interfaces exercised:**

```python
capture_route_removal_in_uow(db, *, preparation) -> None
remove_route_source_in_uow(db, *, ownership) -> None
require_route_original(preparation, db) -> _RouteRemovalScope
_record_route_capture(preparation, db, *, capture) -> None
route_removal_write_capture(ownership, db) -> _RouteRemovalCapture
claim_route_removal(ownership, db, *, observed_capture) -> None
```

- [ ] Create the complete test module below. All observations inside synchronous repository/facet interception execute in the actual cleanup original's native worker. Connection listeners retain strings only and are removed before that callback exits.

```python
from __future__ import annotations

import asyncio
from contextlib import contextmanager
from copy import copy
from dataclasses import replace
from uuid import uuid4

import pytest
from sqlalchemy import event
from tuntun_core.adapters.sqlcipher.search_status_repository import SqlSearchStatusRepository
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.services.search import status_writes
from tuntun_core.services.search.route_authorization import SqlSearchRouteAuthorizations
from tuntun_core.services.search.status_writes import _SearchStatusBridge, _WorkerFacet

from tests.fixtures.search_status_owned import _cursor
from tests.integration.search.test_search_owned_route_entry_faults import (
    _entry_case,
    _quiesce_producer_once,
    _request_cleanup,
    _wait_event,
)
from tests.integration.search.test_search_status_budget_writes import (
    _snapshot,
    _snapshot_in_uow,
    alternate_database,
    database,
    route_clock,
)

pytest_plugins = ("tests.fixtures.budget",)
pytestmark = pytest.mark.asyncio
__all__ = ["database", "alternate_database", "route_clock"]


@contextmanager
def _trace_sql(db):
    assert type(db) is UnitOfWork and db.connection is not None
    connection = db.connection
    statements = []

    def observed(conn, cursor, statement, parameters, context, executemany):
        assert conn is connection
        statements.append(statement)

    event.listen(connection, "before_cursor_execute", observed)
    try:
        yield statements
    finally:
        event.remove(connection, "before_cursor_execute", observed)


def _writes(statements):
    verbs = {"INSERT", "UPDATE", "DELETE", "REPLACE", "CREATE", "DROP", "ALTER"}
    return [sql for sql in statements if sql.lstrip().split(None, 1)[0].upper() in verbs]


def _attempt_in_worker(case, db):
    attempt = case.slot.route_removal
    assert attempt is not None and case.cleanup is not None
    assert attempt.owner is case.cleanup.owner
    assert attempt.original is case.originals[-1]
    assert attempt.entry_settled and attempt.bound
    outcome = db.transaction_outcome
    assert outcome is not None and outcome.state == "active" and not outcome.exit_complete
    assert attempt.transaction_id == outcome.transaction_id
    assert not case.originals[-1].terminal_release_complete
    assert not case.owner.handoff.status._lock.locked()
    return attempt


async def _finish_rejection(case, database, before, cursor, signals, *, originals=1):
    await _wait_event(case.route_finished)
    await _quiesce_producer_once(case)
    cleanup = case.cleanup
    assert cleanup is not None and cleanup.owner is not None
    assert cleanup.owner.done() and not cleanup.owner.cancelled()
    assert cleanup.settlement.done()
    result = cleanup.settlement.result()
    assert result is cleanup.owner.result()
    assert len(case.route_errors) == 1 and result.error is case.route_errors[0]
    primary = case.route_errors[0]
    assert isinstance(primary, PermissionError)
    assert case.route_tasks == [cleanup.owner]
    assert len(case.originals) == len(case.factory_tasks) == originals
    assert case.factory_tasks == [cleanup.owner] * originals
    assert getattr(case.body_primary, "__notes__", ()) == [
        f"additional search cleanup failure: {type(primary).__name__}"
    ]
    for original in case.originals:
        assert original.terminal_release_complete is True
    original = case.originals[-1]
    outcome = original.transaction_outcome
    assert outcome is not None and outcome.state == "rolled_back" and outcome.exit_complete
    attempt = case.preparations[-1]
    assert attempt.settlement.done() and attempt.original is None
    assert attempt.capture is None and attempt.candidate is None
    assert case.slot.route_removal is None
    assert case.slot.route_removal_ack == (attempt.token, "rolled_back")
    assert case.slot.acknowledged_cause_generation == cleanup.acknowledged_cause_generation == 0
    assert cleanup.applied_scopes == set()
    assert case.slot.finish_permit is None and not case.slot.retired
    assert case.owner.record.lease is None and case.owner.record.cleanup is None
    assert _cursor(case.owner) == cursor
    assert case.signals == signals and case.network_calls == []
    assert await _snapshot(database) == before
    return primary


@pytest.mark.parametrize("empty", [False, True], ids=["route", "checked-empty-target"])
async def test_owned_route_wrong_repository_bridge_rejects_before_capture_sql(
    database, route_clock, catalog, budget_evidence, monkeypatch, empty
):
    async with _entry_case(database, route_clock, catalog, budget_evidence, monkeypatch) as case:
        baseline = {
            "sql": await _snapshot(database), "cursor": _cursor(case.owner),
            "signals": list(case.signals),
        }
        other = _SearchStatusBridge(process_epoch=uuid4(), clock=route_clock)
        foreign = SqlSearchStatusRepository(
            budget_evidence=budget_evidence, clock=route_clock, status=other._worker_facet()
        )
        foreign_capture = foreign.capture_route_removal_in_uow
        probes = []

        def capture(db, *, preparation):
            attempt = _attempt_in_worker(case, db)
            assert attempt.token is preparation and not attempt.capture_started
            assert (attempt.cursor.sources.route_authorization_id is None) is empty
            with _trace_sql(db) as statements:
                try:
                    foreign_capture(db, preparation=preparation)
                finally:
                    assert statements == []
                    assert not attempt.capture_started and not attempt.capture_stored
                    assert not attempt.claimed and attempt.candidate is None
                    probes.append("foreign bridge rejected before SQL")

        observed_route = case.lifecycle.close_owned_turn

        async def empty_then_foreign(*, handoff, record, cleanup, reason):
            assert asyncio.current_task() is cleanup.owner
            # This is a real complete removal, not a fabricated empty cursor.
            await case.owned_close(handoff=handoff, record=record, cleanup=cleanup, reason=reason)
            assert len(case.originals) == 1
            first = case.originals[0]
            assert first.terminal_release_complete
            assert first.transaction_outcome.state == "committed"
            assert first.transaction_outcome.exit_complete
            assert _cursor(case.owner)[1:3] == (4, "closing")
            assert _cursor(case.owner)[5].route_authorization_id is None
            assert cleanup.applied_scopes == set() and cleanup.acknowledged_cause_generation == 0

            def prove_empty(db):
                selected = case.owner.repository.select_in_uow(db, household_id=case.route.household_id)
                assert selected is not None and selected.revision == 4
                assert selected.route_authorization_id is None and selected.phase == "closing"

            async with database.factory() as read:
                await read.run_sync(prove_empty)
            baseline.update(
                sql=await _snapshot(database), cursor=_cursor(case.owner), signals=list(case.signals)
            )
            handoff._status_repository = foreign
            await observed_route(handoff=handoff, record=record, cleanup=cleanup, reason=reason)

        with monkeypatch.context() as patch:
            patch.setattr(foreign, "capture_route_removal_in_uow", capture)
            if empty:
                patch.setattr(case.lifecycle, "close_owned_turn", empty_then_foreign)
            else:
                patch.setattr(case.owner.handoff, "_status_repository", foreign)
            _request_cleanup(case)
            await _wait_event(case.route_finished)
            await _finish_rejection(
                case, database, baseline["sql"], baseline["cursor"], baseline["signals"],
                originals=2 if empty else 1,
            )
        assert probes == ["foreign bridge rejected before SQL"]


@pytest.mark.parametrize("token_kind", ["wrong", "copied"])
async def test_owned_route_wrong_or_copied_token_rejects_before_capture_sql(
    database, route_clock, catalog, budget_evidence, monkeypatch, token_kind
):
    async with _entry_case(database, route_clock, catalog, budget_evidence, monkeypatch) as case:
        before = await _snapshot(database)
        real_capture = case.owner.repository.capture_route_removal_in_uow
        probes = []

        def capture(db, *, preparation):
            attempt = _attempt_in_worker(case, db)
            assert attempt.token is preparation
            invalid = object() if token_kind == "wrong" else copy(preparation)
            assert invalid is not preparation
            with _trace_sql(db) as statements:
                try:
                    real_capture(db, preparation=invalid)
                finally:
                    assert statements == [] and not attempt.capture_started
                    assert not attempt.capture_stored and not attempt.claimed
                    probes.append(token_kind)

        with monkeypatch.context() as patch:
            patch.setattr(case.owner.repository, "capture_route_removal_in_uow", capture)
            _request_cleanup(case)
            await _finish_rejection(case, database, before, case.cursor, [])
        assert probes == [token_kind]


async def test_owned_route_binding_rejects_a_different_genuine_original(
    database, route_clock, catalog, budget_evidence, monkeypatch
):
    async with _entry_case(database, route_clock, catalog, budget_evidence, monkeypatch) as case:
        before = await _snapshot(database)
        wrong = case.owner.originals[0]
        assert wrong.terminal_release_complete and wrong.transaction_outcome.exit_complete
        bind = case.owner.handoff._status_bind_route_original
        probes = []

        def wrong_bind(record, cleanup, token, original):
            assert asyncio.current_task() is cleanup.owner
            attempt = case.slot.route_removal
            assert attempt.original is original is case.originals[-1]
            assert wrong is not original
            assert original.transaction_outcome.state == "active"
            assert original.transaction_outcome.transaction_id != wrong.transaction_outcome.transaction_id
            try:
                bind(record, cleanup, token, wrong)
            finally:
                assert attempt.original is original and not attempt.bound
                assert not attempt.capture_started and not attempt.claimed
                probes.append("wrong original")

        with monkeypatch.context() as patch:
            patch.setattr(case.owner.handoff, "_status_bind_route_original", wrong_bind)
            _request_cleanup(case)
            await _finish_rejection(case, database, before, case.cursor, [])
        assert probes == ["wrong original"]
        assert case.preparations[-1].entry_settled and not case.preparations[-1].bound


async def test_owned_route_worker_rejects_a_different_real_active_transaction(
    database, alternate_database, route_clock, catalog, budget_evidence, monkeypatch
):
    async with _entry_case(database, route_clock, catalog, budget_evidence, monkeypatch) as case:
        before, other_before = await _snapshot(database), await _snapshot(alternate_database)
        real_capture = case.owner.repository.capture_route_removal_in_uow
        probes = []

        def capture(db, *, preparation):
            attempt = _attempt_in_worker(case, db)
            foreign = UnitOfWork(alternate_database.engine)
            try:
                with foreign:
                    observed = foreign.transaction_outcome
                    assert observed is not None and observed.state == "active"
                    assert observed.transaction_id != attempt.transaction_id
                    with _trace_sql(foreign) as statements:
                        try:
                            real_capture(foreign, preparation=preparation)
                        finally:
                            assert statements == [] and not attempt.capture_started
                            probes.append("different active transaction")
            finally:
                assert foreign.transaction_outcome.state == "rolled_back"
                assert foreign.connection is None

        with monkeypatch.context() as patch:
            patch.setattr(case.owner.repository, "capture_route_removal_in_uow", capture)
            _request_cleanup(case)
            await _finish_rejection(case, database, before, case.cursor, [])
        assert probes == ["different active transaction"]
        assert await _snapshot(alternate_database) == other_before


@pytest.mark.parametrize("boundary", ["capture", "store", "claim"])
async def test_owned_route_capture_store_and_claim_are_one_shot(
    database, route_clock, catalog, budget_evidence, monkeypatch, boundary
):
    async with _entry_case(database, route_clock, catalog, budget_evidence, monkeypatch) as case:
        before = await _snapshot(database)
        real_capture = case.owner.repository.capture_route_removal_in_uow
        real_store = _WorkerFacet._record_route_capture
        real_claim = _WorkerFacet.claim_route_removal
        firsts = []

        def duplicate_capture(db, *, preparation):
            assert real_capture(db, preparation=preparation) is None
            attempt = _attempt_in_worker(case, db)
            retained = attempt.capture
            assert attempt.capture_started and attempt.capture_stored and retained is not None
            firsts.append("capture")
            with _trace_sql(db) as statements:
                try:
                    real_capture(db, preparation=preparation)
                finally:
                    assert statements == [] and attempt.capture is retained
                    assert not attempt.claimed and attempt.candidate is None

        def duplicate_store(facet, preparation, db, *, capture):
            if facet is not case.owner.status:
                return real_store(facet, preparation, db, capture=capture)
            assert real_store(facet, preparation, db, capture=capture) is None
            attempt = _attempt_in_worker(case, db)
            assert attempt.capture is capture and attempt.capture_stored
            firsts.append("store")
            with _trace_sql(db) as statements:
                try:
                    real_store(facet, preparation, db, capture=capture)
                finally:
                    assert statements == [] and attempt.capture is capture
                    assert not attempt.claimed and attempt.candidate is None

        def duplicate_claim(facet, ownership, db, *, observed_capture):
            if facet is not case.owner.status:
                return real_claim(facet, ownership, db, observed_capture=observed_capture)
            attempt = _attempt_in_worker(case, db)
            assert attempt.sealed and attempt.ownership is ownership and not attempt.claimed
            # observed_capture came from the real writer's complete reopening.
            assert observed_capture == attempt.capture
            assert real_claim(facet, ownership, db, observed_capture=observed_capture) is None
            assert attempt.claimed and attempt.candidate is None
            firsts.append("claim")
            with _trace_sql(db) as statements:
                try:
                    real_claim(facet, ownership, db, observed_capture=observed_capture)
                finally:
                    assert statements == [] and attempt.claimed and attempt.candidate is None

        with monkeypatch.context() as patch:
            if boundary == "capture":
                patch.setattr(case.owner.repository, "capture_route_removal_in_uow", duplicate_capture)
            elif boundary == "store":
                patch.setattr(_WorkerFacet, "_record_route_capture", duplicate_store)
            else:
                patch.setattr(_WorkerFacet, "claim_route_removal", duplicate_claim)
            _request_cleanup(case)
            await _finish_rejection(case, database, before, case.cursor, [])
        assert firsts == [boundary]


async def test_owned_route_equal_replacement_fence_is_not_the_minted_fence(
    database, route_clock, catalog, budget_evidence, monkeypatch
):
    async with _entry_case(database, route_clock, catalog, budget_evidence, monkeypatch) as case:
        before = await _snapshot(database)
        real_remove = case.owner.repository.remove_route_source_in_uow
        probes = []

        def remove(db, *, ownership):
            attempt = _attempt_in_worker(case, db)
            assert attempt.sealed and attempt.ownership is ownership
            minted = ownership._source_fence
            assert minted is not None and attempt.source_fence is minted
            equal_replacement = replace(minted)
            assert equal_replacement == minted and equal_replacement is not minted
            # Deliberate negative tampering, not a way to mint positive authority.
            object.__setattr__(ownership, "_source_fence", equal_replacement)
            try:
                with _trace_sql(db) as statements:
                    try:
                        real_remove(db, ownership=ownership)
                    finally:
                        assert statements == [] and not attempt.claimed
                        assert attempt.candidate is None and attempt.source_fence is minted
                        probes.append("same permit, different equal fence")
            finally:
                object.__setattr__(ownership, "_source_fence", minted)

        with monkeypatch.context() as patch:
            patch.setattr(case.owner.repository, "remove_route_source_in_uow", remove)
            _request_cleanup(case)
            await _finish_rejection(case, database, before, case.cursor, [])
        assert probes == ["same permit, different equal fence"]


def _replace_path(value, path, replacement):
    if not path:
        return replacement
    assert type(value) is tuple
    index, *rest = path
    return value[:index] + (_replace_path(value[index], rest, replacement),) + value[index + 1:]


@pytest.mark.parametrize("boundary", ["store", "claim"])
@pytest.mark.parametrize("bad_kind", ["object", "bytes-subclass", "tuple-subclass", "list", "sql-row", "bool-revision"])
async def test_owned_route_nested_nonprimitive_capture_rejects_outside_lock(
    database, route_clock, catalog, budget_evidence, monkeypatch, boundary, bad_kind
):
    async with _entry_case(database, route_clock, catalog, budget_evidence, monkeypatch) as case:
        before = await _snapshot(database)
        real_store, real_claim = _WorkerFacet._record_route_capture, _WorkerFacet.claim_route_removal
        validate = status_writes._route_capture_values
        comparisons, validation_locks, injected = [], [], []

        def explosive_eq(self, other):
            comparisons.append(case.owner.handoff.status._lock.locked())
            raise AssertionError("a foreign capture leaf must never be compared")

        class Foreign:
            __eq__ = explosive_eq

        class ForeignBytes(bytes):
            __eq__ = explosive_eq

        class ForeignTuple(tuple):
            __eq__ = explosive_eq

        def validate_outside_lock(value):
            locked = case.owner.handoff.status._lock.locked()
            validation_locks.append(locked)
            assert not locked
            return validate(value)

        def malformed(db, capture):
            assert type(capture) is tuple and capture[0] == "unsent"
            assert type(capture[6][7]) is tuple and type(capture[6][7][0]) is bytes
            path = (6, 7, 0)
            if bad_kind == "object":
                bad = Foreign()
            elif bad_kind == "bytes-subclass":
                bad = ForeignBytes(capture[6][7][0])
            elif bad_kind == "tuple-subclass":
                path, bad = (6, 7), ForeignTuple(capture[6][7])
            elif bad_kind == "list":
                bad = [capture[6][7][0]]
            elif bad_kind == "sql-row":
                bad = db.exec_driver_sql("SELECT 1").one()
            else:
                path, bad = (5, 5), True
            injected.append((boundary, bad_kind))
            return _replace_path(capture, path, bad)

        def store(facet, preparation, db, *, capture):
            if facet is not case.owner.status:
                return real_store(facet, preparation, db, capture=capture)
            attempt = _attempt_in_worker(case, db)
            assert attempt.capture_started and not attempt.capture_stored
            bad = malformed(db, capture)
            try:
                real_store(facet, preparation, db, capture=bad)
            finally:
                assert not attempt.capture_stored and attempt.capture is None
                assert not attempt.claimed and comparisons == []

        def claim(facet, ownership, db, *, observed_capture):
            if facet is not case.owner.status:
                return real_claim(facet, ownership, db, observed_capture=observed_capture)
            attempt = _attempt_in_worker(case, db)
            assert attempt.capture_stored and attempt.sealed and not attempt.claimed
            retained = attempt.capture
            bad = malformed(db, observed_capture)
            try:
                real_claim(facet, ownership, db, observed_capture=bad)
            finally:
                assert not attempt.claimed and attempt.capture is retained
                assert attempt.candidate is None and comparisons == []

        with monkeypatch.context() as patch:
            patch.setattr(status_writes, "_route_capture_values", validate_outside_lock)
            if boundary == "store":
                patch.setattr(_WorkerFacet, "_record_route_capture", store)
            else:
                patch.setattr(_WorkerFacet, "claim_route_removal", claim)
            _request_cleanup(case)
            await _finish_rejection(case, database, before, case.cursor, [])
        assert injected == [(boundary, bad_kind)]
        assert validation_locks and not any(validation_locks) and comparisons == []


def _drift(db, case, kind):
    route = case.route
    household, route_id = route.household_id.bytes, route.route_authorization_id.bytes
    key = SqlSearchRouteAuthorizations._key(route.route_authorization_id)

    def write(sql, parameters):
        assert db.exec_driver_sql(sql, parameters).rowcount == 1

    if kind == "watermark":
        # Still a valid current proof; only complete retained-capture equality rejects it.
        write("UPDATE search_status_household SET last_sequence=last_sequence+1 WHERE household_id=?", (household,))
    elif kind == "revision":
        write("UPDATE search_status_current SET revision=revision+1 WHERE household_id=?", (household,))
        write("UPDATE search_status_route_index SET revision=revision+1 WHERE route_authorization_id=?", (route_id,))
    elif kind == "missing-source":
        write("DELETE FROM runtime_settings WHERE key=?", (key,))
    elif kind == "missing-index":
        write("DELETE FROM search_status_route_index WHERE route_authorization_id=?", (route_id,))
    elif kind == "source-bytes":
        write("UPDATE runtime_settings SET value_json=value_json||' ' WHERE key=?", (key,))
    elif kind == "extra-source":
        write(
            "INSERT INTO runtime_settings(key,value_json,version,updated_at) "
            "SELECT ?,value_json,version,updated_at FROM runtime_settings WHERE key=?",
            (SqlSearchRouteAuthorizations._key(uuid4()), key),
        )
    elif kind == "extra-index":
        # Negative extra legacy target; do not pretend it is authentic finance authority.
        write(
            "INSERT INTO search_status_route_index "
            "(route_authorization_id,household_id,turn_id,reservation_id,issued_at,receipt_id,"
            "ordering_kind,operation_id,admission_sequence,revision,phase,validation_entered) "
            "SELECT ?,household_id,turn_id,?,issued_at,NULL,'legacy_issue_time',NULL,NULL,0,NULL,NULL "
            "FROM search_status_route_index WHERE route_authorization_id=?",
            (uuid4().bytes, uuid4().bytes, route_id),
        )
    elif kind == "current-operation":
        changed = uuid4().bytes
        write("UPDATE search_status_current SET operation_id=? WHERE household_id=?", (changed, household))
        write("UPDATE search_status_household SET current_operation_id=? WHERE household_id=?", (changed, household))
        write("UPDATE search_status_route_index SET operation_id=? WHERE route_authorization_id=?", (changed, route_id))
    elif kind == "historical-index":
        write(
            "UPDATE search_status_route_index SET ordering_kind='legacy_issue_time',"
            "operation_id=NULL,admission_sequence=NULL,revision=0,phase=NULL,validation_entered=NULL "
            "WHERE route_authorization_id=?",
            (route_id,),
        )
    else:
        raise AssertionError(kind)


@pytest.mark.parametrize(
    "kind",
    ["watermark", "revision", "missing-source", "missing-index", "source-bytes",
     "extra-source", "extra-index", "current-operation", "historical-index"],
)
async def test_owned_route_reopens_whole_target_set_before_first_write(
    database, route_clock, catalog, budget_evidence, monkeypatch, kind
):
    async with _entry_case(database, route_clock, catalog, budget_evidence, monkeypatch) as case:
        before = await _snapshot(database)
        real_remove, real_claim = case.owner.repository.remove_route_source_in_uow, _WorkerFacet.claim_route_removal
        probes, compared = [], []

        def claim(facet, ownership, db, *, observed_capture):
            if facet is case.owner.status:
                attempt = _attempt_in_worker(case, db)
                assert not attempt.claimed and attempt.capture is not None
                compared.append((kind, observed_capture != attempt.capture))
            return real_claim(facet, ownership, db, observed_capture=observed_capture)

        def remove(db, *, ownership):
            attempt = _attempt_in_worker(case, db)
            assert attempt.capture_stored and attempt.sealed and attempt.ownership is ownership
            assert not attempt.claimed and attempt.candidate is None
            captured = attempt.capture
            pristine = _snapshot_in_uow(db)
            _drift(db, case, kind)
            drifted = _snapshot_in_uow(db)
            assert drifted != pristine
            with _trace_sql(db) as statements:
                try:
                    real_remove(db, ownership=ownership)
                finally:
                    assert statements and not _writes(statements)
                    assert not attempt.claimed and attempt.candidate is None
                    assert attempt.capture is captured
                    probes.append(kind)
            # Normal return is forbidden: the error must escape this callback
            # and force native original rollback of the injected SQL too.
            raise AssertionError("reobserved drift was accepted")

        with monkeypatch.context() as patch:
            patch.setattr(case.owner.repository, "remove_route_source_in_uow", remove)
            patch.setattr(_WorkerFacet, "claim_route_removal", claim)
            _request_cleanup(case)
            await _finish_rejection(case, database, before, case.cursor, [])
        assert probes == [kind]
        if kind == "watermark":
            # This proof was valid enough to reach the genuine atomic deep comparison.
            assert compared == [("watermark", True)]
        else:
            assert not compared or compared == [(kind, True)]
```

## Exact selectors and evidence

- [ ] Root first runs the eight named functions below after authorizing test source creation; missing production methods should fail at `_entry_case`'s explicit mandatory-owned-method assertion, not be skipped or turned into fallback behavior.

```text
tests/integration/search/test_search_owned_route_capture_authority.py::test_owned_route_wrong_repository_bridge_rejects_before_capture_sql
tests/integration/search/test_search_owned_route_capture_authority.py::test_owned_route_wrong_or_copied_token_rejects_before_capture_sql
tests/integration/search/test_search_owned_route_capture_authority.py::test_owned_route_binding_rejects_a_different_genuine_original
tests/integration/search/test_search_owned_route_capture_authority.py::test_owned_route_worker_rejects_a_different_real_active_transaction
tests/integration/search/test_search_owned_route_capture_authority.py::test_owned_route_capture_store_and_claim_are_one_shot
tests/integration/search/test_search_owned_route_capture_authority.py::test_owned_route_equal_replacement_fence_is_not_the_minted_fence
tests/integration/search/test_search_owned_route_capture_authority.py::test_owned_route_nested_nonprimitive_capture_rejects_outside_lock
tests/integration/search/test_search_owned_route_capture_authority.py::test_owned_route_reopens_whole_target_set_before_first_write
```

The module contains eight named functions and 31 parametrized cases: 2 bridge, 2 token, 1 loop original, 1 active worker transaction, 3 one-shot, 1 fence, 12 malformed capture and 9 reobservation cases. The execution set is exactly these eight selectors, not a second hidden smoke set.

- [ ] Root runs the entire module with the project's existing test command/environment, alongside the released entry-fault cases. No standalone interpreter, replacement DB driver, fake outcome or test-task cleanup recovery is introduced.
- [ ] Every rejection requires actual native rollback/full release, unchanged acknowledged cursor, unchanged full persistent snapshot including outbox, no new commit signal, unchanged cause acknowledgement/scopes and no network calls.
- [ ] For `checked-empty-target`, compare to the genuine first removal's committed snapshot and cursor; the rejected second attempt adds no change. The first removal is not relabeled cleanup completion.

## Production alignment and no additional design change

The final source-to-capture defense already exists in the complete bridge plan: `_route_ownership_locked` verifies `ownership._source_fence is attempt.source_fence`, then `_route_sources_match(attempt.expected_sources, expected)` checks the exact captured proof-derived sources. `_route_worker_claim` validates the local reopened tuple outside the lock and compares it to `attempt.capture` inside the lock before setting `claimed`. These tests require no new production API or design beyond that plan.

This packet does not test SQL-trigger stage rollback, old-helper bypass, original delivery/ack/close faults or historical authorization. Historical/extra rows here are negative corrupt targets that the ordinary authority must reject; none is treated as an authenticated historical removal workflow.


## Appendix 7: search-owned-route-delivery-test-preparation.md

# Owned route delivery and acknowledgement tests — source-only preparation

2026-09-23. Exact proposed additional module:
`tests/integration/search/test_search_owned_route_delivery.py`.
Only this document is written. No source/test/fixture edits, Python, imports,
pytest, statics, Git or network/runtime action is authorized or performed.
The independently approved seven-case RED checkpoint remains untouched.

This packet uses the finished bridge signatures and fields from
`.superpowers/sdd/search-unsent-owned-bridge-code-plan.md`, and the actual shell
in `.superpowers/sdd/search-unsent-owned-shell-preparation.md`. It imports the
approved genuine-owner harness, not a new cleanup implementation. Concatenate
the Python blocks below in order for the proposed new module.

Nine proposed executions cover delivery loss (two), known committed cancellation
with/without a late cause (two), acknowledgement failure (one), incomplete native
exit/result-source release (two), and a retained preceding ordinary original
under normal/fallback cleanup (two). SQL-trigger/whole-set corruption and worker
token/capture authority attacks remain in the other agents' packets.

## Imports and common assertions

`_entry_case` and `_request_cleanup` create real `_request` cleanup ownership and
observe the existing factory without replacing the original. Their finalizer
does not call `failed` twice and requires native release before fixture exit.
`_quiesce_producer_once` preserves the original producer cancellation identity.
The assertions below do not use `_assert_cleanup_error`, whose unchanged-cursor
condition intentionally applies to the earlier entry-fault packet only.

```python
from __future__ import annotations

import asyncio
from dataclasses import dataclass
from threading import Event

import pytest
from sqlalchemy.engine import Connection
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.services.search.route_authorization import (
    SearchRouteRevocationEffects,
    SearchRouteRevocationOutbox,
    SearchRouteTurnLifecycle,
    SqlSearchRouteAuthorizations,
)

from tests.fixtures.search_status_owned import _cursor
from tests.integration.search.test_search_owned_route_entry_faults import (
    _EntryFault,
    _entry_case,
    _probe_pending_in_actual_owner,
    _quiesce_producer_once,
    _request_cleanup,
    _wait_event,
)
from tests.integration.search.test_search_route_persistence import (
    _cleanup_completion_state,
    _real_route,
)
from tests.integration.search.test_search_status_budget_writes import (
    _snapshot,
    database,
    route_clock,
)

pytest_plugins = ("tests.fixtures.budget",)
pytestmark = pytest.mark.asyncio
__all__ = ["database", "route_clock"]
_WAIT_SECONDS = 10


def _is_route_original(case, original):
    return bool(case.originals) and original is case.originals[0]


def _assert_native_terminal(case, state):
    assert len(case.originals) == 1
    original = case.originals[0]
    outcome = original.transaction_outcome
    assert outcome is not None and outcome.state == state and outcome.exit_complete
    assert original.terminal_release_complete is True
    assert original._task_owner is None and original._sync is None
    assert not original._owns_lock and not original._owner_claimed
    return original, outcome


def _assert_error_settlement(case, primary):
    cleanup = case.cleanup
    assert cleanup is not None and cleanup.owner is not None
    assert cleanup.owner.done() and not cleanup.owner.cancelled()
    assert cleanup.settlement.done()
    result = cleanup.settlement.result()
    assert result is cleanup.owner.result() and result.error is primary
    assert case.route_errors == [primary]
    assert case.route_tasks == case.factory_tasks == [cleanup.owner]
    assert getattr(case.body_primary, "__notes__", ()) == [
        f"additional search cleanup failure: {type(primary).__name__}"
    ]
    assert case.slot.acknowledged_cause_generation == 0
    assert cleanup.acknowledged_cause_generation == 0
    assert cleanup.applied_scopes == set()
    assert not case.slot.retired and case.slot.finish_permit is None
    assert case.network_calls == []


def _observe_committed_ack(case, patch):
    handoff = case.owner.handoff
    native_ack = handoff._status_ack_route_original
    observations = []

    def acknowledge(record, cleanup, token):
        assert record is case.owner.record and cleanup is case.cleanup
        assert asyncio.current_task() is cleanup.owner
        attempt = case.slot.route_removal
        assert attempt is case.preparations[0] and attempt.token is token
        original, outcome = _assert_native_terminal(case, "committed")
        assert attempt.original is original and attempt.transaction_id == outcome.transaction_id
        assert attempt.bound and attempt.sealed and attempt.claimed
        candidate = attempt.candidate
        assert candidate is not None and candidate.revision == 4
        assert _cursor(case.owner) == case.cursor
        before = _cleanup_completion_state(case.slot, cleanup)
        result = native_ack(record, cleanup, token)
        assert result == "committed"
        assert _cleanup_completion_state(case.slot, cleanup) == before
        after = _cursor(case.owner)
        assert after == (
            candidate.key, candidate.revision, candidate.phase,
            candidate.validation_entered, candidate.cleanup_complete, candidate.sources,
        )
        assert after[0] == case.cursor[0] and after[1:5] == (4, "closing", False, False)
        assert after[5].reservation_id == case.route.budget_reservation_id
        assert after[5].route_authorization_id is None
        assert after[5].receipt_id is None
        assert after[5].provider_call_id is None and after[5].cost_ledger_id is None
        assert case.slot.route_removal is None
        assert case.slot.route_removal_ack == (token, "committed")
        observations.append((original, asyncio.current_task(), before, after))
        return result

    patch.setattr(handoff, "_status_ack_route_original", acknowledge)
    return observations


async def _assert_committed_removal_sql(database, case):
    async with database.factory() as original:
        events = await SearchRouteRevocationOutbox().pending_in_uow(original)
        assert len(events) == 1
        assert events[0].subject_id == case.route.subject_id
        assert events[0].purpose == "web_search"
        assert events[0].revoked_route_authorization_ids == (
            case.route.route_authorization_id,
        )

        def read(tx):
            assert tx.exec_driver_sql(
                "SELECT 1 FROM runtime_settings WHERE key=?",
                (SqlSearchRouteAuthorizations._key(case.route.route_authorization_id),),
            ).fetchone() is None
            assert tx.exec_driver_sql(
                "SELECT count(*) FROM search_status_route_index WHERE route_authorization_id=?",
                (case.route.route_authorization_id.bytes,),
            ).scalar_one() == 0
            assert tx.exec_driver_sql(
                "SELECT state,transport_phase FROM budget_reservations WHERE id=?",
                (str(case.route.budget_reservation_id),),
            ).one() == ("released", "finished")
            selected = case.owner.repository.select_in_uow(
                tx, household_id=case.route.household_id
            )
            assert selected is not None
            assert selected.operation_key == case.cursor[0]
            assert selected.revision == 4 and selected.phase == "closing"
            assert selected.validation_entered is False
            assert selected.route_authorization_id is None
            assert selected.reservation_id == case.route.budget_reservation_id
            assert selected.provider_call_id is None and selected.cost_ledger_id is None
            assert selected.search_receipt_id is None

        await original.run_sync(read)
```

## Lost capture delivery: actual worker storage, no seal or mutation

The repository callback first stores its genuine capture using the real facet.
The native worker then waits while the producer either cancels the actual cleanup
task or permits the original worker error. Native `run_sync` delivers the exact
exception; the observer only records and rethrows it. No capture tuple, permit,
cursor or outcome is manufactured. Every worker gate is unblocked in `finally`.

Selectors:
`test_owned_route_lost_capture_delivery_rolls_back_without_seal[cancel]` and
`test_owned_route_lost_capture_delivery_rolls_back_without_seal[error]`.

```python
@pytest.mark.parametrize("delivery", ["cancel", "error"])
async def test_owned_route_lost_capture_delivery_rolls_back_without_seal(
    database, route_clock, catalog, budget_evidence, monkeypatch, delivery
):
    async with _entry_case(database, route_clock, catalog, budget_evidence, monkeypatch) as case:
        before = await _snapshot(database)
        loop = asyncio.get_running_loop()
        stored, release = asyncio.Event(), Event()
        primary = _EntryFault("private capture delivery failure")
        delivered, captures, seal_calls, writes = [], [], [], []
        repository_type = type(case.owner.repository)
        native_capture = repository_type.capture_route_removal_in_uow
        native_remove = repository_type.remove_route_source_in_uow
        native_run = AsyncUnitOfWork.run_sync
        native_seal = case.owner.handoff._status_seal_route_removal

        def capture(repository, tx, *, preparation):
            result = native_capture(repository, tx, preparation=preparation)
            if repository is not case.owner.repository:
                return result
            attempt = case.slot.route_removal
            assert attempt is case.preparations[0] and attempt.token is preparation
            assert result is None and attempt.capture_started and attempt.capture_stored
            assert type(attempt.capture) is tuple and attempt.capture[0] == "unsent"
            assert not attempt.sealed and not attempt.claimed and attempt.candidate is None
            captures.append(attempt.capture)
            loop.call_soon_threadsafe(stored.set)
            assert release.wait(_WAIT_SECONDS), "capture delivery gate was not released"
            if delivery == "error":
                raise primary
            return result

        async def run(original, operation):
            try:
                return await native_run(original, operation)
            except BaseException as error:
                if _is_route_original(case, original):
                    delivered.append(error)
                raise

        def seal(record, cleanup, token):
            seal_calls.append(token)
            return native_seal(record, cleanup, token)

        def remove(repository, tx, *, ownership):
            if repository is case.owner.repository:
                writes.append(ownership)
            return native_remove(repository, tx, ownership=ownership)

        with monkeypatch.context() as patch:
            patch.setattr(repository_type, "capture_route_removal_in_uow", capture)
            patch.setattr(repository_type, "remove_route_source_in_uow", remove)
            patch.setattr(AsyncUnitOfWork, "run_sync", run)
            patch.setattr(case.owner.handoff, "_status_seal_route_removal", seal)
            cleanup = _request_cleanup(case)
            try:
                await _wait_event(stored)
                assert case.slot.route_removal.capture_stored
                assert _cursor(case.owner) == case.cursor
                if delivery == "cancel":
                    cleanup.owner.cancel("lost native capture delivery")
            finally:
                release.set()
            await _wait_event(case.route_finished)
            await _quiesce_producer_once(case)
        assert len(delivered) == len(captures) == 1
        error = delivered[0]
        if delivery == "cancel":
            assert type(error) is asyncio.CancelledError
            assert error.args == ("lost native capture delivery",)
        else:
            assert error is primary
        _assert_error_settlement(case, error)
        _assert_native_terminal(case, "rolled_back")
        attempt = case.preparations[0]
        assert attempt.capture_started and attempt.capture_stored
        assert not attempt.sealed and not attempt.claimed
        assert attempt.candidate is None and attempt.ownership is None
        assert attempt.capture is None and attempt.original is None
        assert attempt.settlement.done() and case.slot.route_removal is None
        assert case.slot.route_removal_ack == (attempt.token, "rolled_back")
        assert seal_calls == writes == []
        assert case.signals == [] and _cursor(case.owner) == case.cursor
        assert case.owner.record.lease is None and case.owner.record.cleanup is None
        assert await _snapshot(database) == before
```

## Known committed cancellation and late cause before acknowledgment

The synchronous native `UnitOfWork.commit` finishes the real commit before its
worker gate. Cancellation targets the existing cleanup owner, not a replacement
coroutine. The async native commit observer records the actual cancellation that
its await delivers. Native exit is paused in the same task; the r3 cursor and
pending finish guards must hold until full release. In the late variant the
real `_request` adds `privacy_shield` while exit is paused. The delegated ack
asserts that causes, generations, scopes and finish state remain unchanged.

Selectors:
`test_owned_route_known_commit_cancellation_installs_after_release[False]` and
`test_owned_route_known_commit_cancellation_installs_after_release[True]`.

```python
@pytest.mark.parametrize("late_cause", [False, True])
async def test_owned_route_known_commit_cancellation_installs_after_release(
    database, route_clock, catalog, budget_evidence, monkeypatch, late_cause
):
    async with _entry_case(database, route_clock, catalog, budget_evidence, monkeypatch) as case:
        loop = asyncio.get_running_loop()
        committed, exiting = asyncio.Event(), asyncio.Event()
        release_commit, release_exit = Event(), asyncio.Event()
        native_commit = UnitOfWork.commit
        native_async_commit = AsyncUnitOfWork.commit
        native_exit = AsyncUnitOfWork.__aexit__
        delivered, exits, probe_errors = [], [], []

        def commit(unit):
            result = native_commit(unit)
            if case.originals and unit is case.originals[0]._sync:
                assert unit.transaction_outcome.state == "committed"
                loop.call_soon_threadsafe(committed.set)
                assert release_commit.wait(_WAIT_SECONDS), "commit gate was not released"
            return result

        async def async_commit(original):
            try:
                return await native_async_commit(original)
            except asyncio.CancelledError as error:
                if _is_route_original(case, original):
                    delivered.append(error)
                raise

        async def exit_original(original, exc_type, exc, traceback):
            if not _is_route_original(case, original):
                return await native_exit(original, exc_type, exc, traceback)
            assert asyncio.current_task() is case.cleanup.owner
            assert delivered == [exc] and exc_type is asyncio.CancelledError
            outcome = original.transaction_outcome
            assert outcome is not None and outcome.state == "committed"
            assert not outcome.exit_complete and not original.terminal_release_complete
            assert _cursor(case.owner) == case.cursor
            assert case.slot.route_removal.candidate is not None
            try:
                await _probe_pending_in_actual_owner(case, case.cleanup)
            except BaseException as error:
                probe_errors.append(error)
            exiting.set()
            await release_exit.wait()
            result = await native_exit(original, exc_type, exc, traceback)
            assert original.terminal_release_complete is True
            exits.append((original, asyncio.current_task()))
            return result

        with monkeypatch.context() as patch:
            acknowledgments = _observe_committed_ack(case, patch)
            patch.setattr(UnitOfWork, "commit", commit)
            patch.setattr(AsyncUnitOfWork, "commit", async_commit)
            patch.setattr(AsyncUnitOfWork, "__aexit__", exit_original)
            cleanup = _request_cleanup(case)
            try:
                await _wait_event(committed)
                cleanup.owner.cancel("known committed route cancellation")
                release_commit.set()
                await _wait_event(exiting)
                assert acknowledgments == [] and _cursor(case.owner) == case.cursor
                assert case.slot.route_removal.original is case.originals[0]
                assert not case.originals[0].terminal_release_complete
                assert case.slot.finish_attempted is False
                if late_cause:
                    assert case.owner.handoff._request(
                        case.owner.record, "privacy_shield"
                    ) is cleanup
                generation = 2 if late_cause else 1
                assert cleanup.cause_generation == case.slot.cause_generation == generation
                assert cleanup.acknowledged_cause_generation == 0
                assert case.slot.acknowledged_cause_generation == 0
                assert cleanup.applied_scopes == set()
            finally:
                release_commit.set()
                release_exit.set()
            await _wait_event(case.route_finished)
            await _quiesce_producer_once(case)
        assert len(delivered) == len(acknowledgments) == len(exits) == 1
        assert delivered[0].args == ("known committed route cancellation",)
        _assert_error_settlement(case, delivered[0])
        assert probe_errors == [] and len(case.pending_probes) == 1
        assert exits == [(case.originals[0], cleanup.owner)]
        assert acknowledgments[0][0:2] == exits[0]
        assert case.signals == ["search_route_revocation"]
        assert cleanup.cause_generation == case.slot.cause_generation == (2 if late_cause else 1)
        assert cleanup.causes == ({"cancel", "privacy_shield"} if late_cause else {"cancel"})
        assert set(cleanup.scopes) == ({False, True} if late_cause else {False})
        assert case.owner.record.lease is None and case.owner.record.cleanup is None
        await _assert_committed_removal_sql(database, case)
```

## Ack failure after genuine known commit and full release

The fault is before the real ack, after native resources have fully exited. It
does not replace an outcome or acknowledge on behalf of the owner. The shell
must publish its done failure signal while retaining the attempt, original,
candidate and actual cleanup owner. The harness's in-owner pending probe also
rejects replay before a second factory and checks finish's one-shot flag.

Selector: `test_owned_route_ack_failure_retains_known_committed_original`.

```python
async def test_owned_route_ack_failure_retains_known_committed_original(
    database, route_clock, catalog, budget_evidence, monkeypatch
):
    async with _entry_case(database, route_clock, catalog, budget_evidence, monkeypatch) as case:
        primary = _EntryFault("private committed route acknowledgement failure")
        case.probe_unknown = True  # Reuses the actual-owner pending probe, not a fake outcome.
        lease = case.owner.record.lease
        signal = case.owner.record.producer_quiescent
        acknowledgments = []

        def fail_ack(record, cleanup, token):
            assert record is case.owner.record and cleanup is case.cleanup
            assert asyncio.current_task() is cleanup.owner
            original, outcome = _assert_native_terminal(case, "committed")
            attempt = case.slot.route_removal
            assert attempt.original is original and attempt.token is token
            assert attempt.transaction_id == outcome.transaction_id
            assert attempt.bound and attempt.sealed and attempt.claimed
            assert attempt.candidate is not None and attempt.candidate.revision == 4
            assert _cursor(case.owner) == case.cursor
            acknowledgments.append((token, original, asyncio.current_task()))
            raise primary

        with monkeypatch.context() as patch:
            patch.setattr(case.owner.handoff, "_status_ack_route_original", fail_ack)
            cleanup = _request_cleanup(case)
            await _wait_event(case.route_finished)
            await _quiesce_producer_once(case)
        _assert_error_settlement(case, primary)
        assert len(acknowledgments) == len(case.pending_probes) == 1
        original, outcome = _assert_native_terminal(case, "committed")
        attempt = case.slot.route_removal
        assert attempt is case.preparations[0] and attempt.original is original
        assert attempt.owner is cleanup.owner and attempt.settlement.done()
        assert attempt.transaction_id == outcome.transaction_id
        assert attempt.capture is not None and attempt.candidate is not None
        assert case.slot.route_removal_ack is None
        assert case.owner.handoff.status._pending(case.slot) is attempt.settlement
        assert case.owner.record.lease is lease and case.owner.record.cleanup is cleanup
        assert case.owner.record.producer_quiescent is signal and signal.done()
        assert not case.slot.finish_attempted and case.slot.finish_permit is None
        assert _cursor(case.owner) == case.cursor
        assert case.signals == ["search_route_revocation"]
        await _assert_committed_removal_sql(database, case)
        # A strict SQL read cannot convert retained ack ambiguity into completion.
        assert case.slot.route_removal is attempt and attempt.original is original
        assert _cursor(case.owner) == case.cursor and len(case.factory_tasks) == 1
```

## Incomplete exit and result-source release: same-task recovery

The result-source case retains a real native record whose value is selected from
the genuine reservation row. `_ReservationRead` is only a native result-lifetime
probe, not a source descriptor/candidate/permit. The repository capture and write
remain the real callbacks and still return `None`. The native fault fires before
first close or before dropping native result sources; the actual shell's `aclose`
is parked in its own cleanup task. The producer only restores the hook and opens
the gate, and never calls `aclose` or ack itself.

Selectors:
`test_owned_route_incomplete_native_release_recovers_in_original_task[native_exit]`
and `test_owned_route_incomplete_native_release_recovers_in_original_task[result_sources]`.

```python
@dataclass(frozen=True, slots=True)
class _ReservationRead:
    reservation_id: str


@pytest.mark.parametrize("stage", ["native_exit", "result_sources"])
async def test_owned_route_incomplete_native_release_recovers_in_original_task(
    database, route_clock, catalog, budget_evidence, monkeypatch, stage
):
    async with _entry_case(database, route_clock, catalog, budget_evidence, monkeypatch) as case:
        primary = _EntryFault("private incomplete native route release")
        native_exit, native_release = (
            UnitOfWork.__exit__, AsyncUnitOfWork._release_result_sources_after_unlock
        )
        native_close, native_run = AsyncUnitOfWork.aclose, AsyncUnitOfWork.run_sync
        paused, resume = asyncio.Event(), asyncio.Event()
        failures, reads, recovered, probe_errors = [], [], [], []

        async def retain_real_read(original, operation):
            result = await native_run(original, operation)
            if (
                stage == "result_sources" and _is_route_original(case, original)
                and not reads and case.slot.route_removal.capture_stored
                and not case.slot.route_removal.sealed
            ):
                def read(tx):
                    return _ReservationRead(tx.exec_driver_sql(
                        "SELECT id FROM budget_reservations WHERE id=?",
                        (str(case.route.budget_reservation_id),),
                    ).scalar_one())

                selected = await native_run(original, read)
                assert selected.reservation_id == str(case.route.budget_reservation_id)
                assert original._result_sources_until_unlock
                reads.append(selected.reservation_id)
            return result

        def fail_exit(unit, exc_type, exc, traceback):
            if case.originals and unit is case.originals[0]._sync and not failures:
                failures.append(unit)
                assert unit.transaction_outcome.state == "committed"
                raise primary
            return native_exit(unit, exc_type, exc, traceback)

        def fail_sources(original):
            if _is_route_original(case, original) and not failures:
                assert original._result_sources_until_unlock
                assert original._sync is None and not original._owns_lock
                assert original._task_owner is case.cleanup.owner
                failures.append(original)
                raise primary
            return native_release(original)

        async def recover(original):
            if not _is_route_original(case, original) or original.terminal_release_complete:
                return await native_close(original)
            cleanup = case.cleanup
            assert asyncio.current_task() is cleanup.owner
            outcome = original.transaction_outcome
            assert outcome is not None and outcome.state == "committed"
            assert not outcome.exit_complete and not original.terminal_release_complete
            assert case.slot.route_removal.original is original
            assert case.slot.route_removal.candidate is not None
            assert _cursor(case.owner) == case.cursor
            if stage == "native_exit":
                assert original._sync is failures[0] and not original._sync.closed
                assert database.factory._transaction_lock.locked()
            else:
                assert original._sync is None and original._result_sources_until_unlock
                assert not database.factory._transaction_lock.locked()
            try:
                await _probe_pending_in_actual_owner(case, cleanup)
            except BaseException as error:
                probe_errors.append(error)
            paused.set()
            await resume.wait()
            await native_close(original)
            assert original.terminal_release_complete is True
            assert original._result_sources_until_unlock == []
            recovered.append((original, asyncio.current_task(), outcome.transaction_id))

        with monkeypatch.context() as patch:
            acknowledgments = _observe_committed_ack(case, patch)
            patch.setattr(AsyncUnitOfWork, "run_sync", retain_real_read)
            patch.setattr(AsyncUnitOfWork, "aclose", recover)
            if stage == "native_exit":
                patch.setattr(UnitOfWork, "__exit__", fail_exit)
            else:
                patch.setattr(AsyncUnitOfWork, "_release_result_sources_after_unlock", fail_sources)
            cleanup = _request_cleanup(case)
            try:
                await _wait_event(paused)
                assert len(failures) == 1 and acknowledgments == []
                assert not case.slot.finish_attempted
                assert case.owner.record.cleanup is cleanup
                assert _cursor(case.owner) == case.cursor
            finally:
                patch.setattr(UnitOfWork, "__exit__", native_exit)
                patch.setattr(AsyncUnitOfWork, "_release_result_sources_after_unlock", native_release)
                resume.set()
            await _wait_event(case.route_finished)
            await _quiesce_producer_once(case)
        _assert_error_settlement(case, primary)
        original, outcome = _assert_native_terminal(case, "committed")
        assert recovered == [(original, cleanup.owner, outcome.transaction_id)]
        assert len(acknowledgments) == len(case.pending_probes) == 1
        assert probe_errors == []
        assert reads == ([str(case.route.budget_reservation_id)] if stage == "result_sources" else [])
        assert case.owner.record.lease is None and case.owner.record.cleanup is None
        assert case.signals == ["search_route_revocation"]
        await _assert_committed_removal_sql(database, case)
```

## A preceding ordinary original also blocks finish and fallback clearing

This case intentionally never reaches route removal. It uses the original
producer task's real `active_phase_refresh` permit, real repository transition,
real candidate and real commit-then-raise. Normal body acknowledgment observes
the actual fully released `unknown` outcome and retains the ordinary attempt.
This is not fixture teardown recovery. Only then is cleanup requested. No
positive native outcome, candidate, cursor or settlement is manually created.

The fallback parameter faults only the actual cleanup task creation call. Its
coroutine remains owned/closed by `_request`; native worker tasks are unaffected.
`failed` drives the actual fallback in the same producer task. A delegated finish
observer asserts pending retention before and after the real finish call. The
fallback driver must remain set after `_wait` returns with unresolved state.

Selectors:
`test_pending_ordinary_original_preserves_finish_and_cleanup_ownership[False]`
and `test_pending_ordinary_original_preserves_finish_and_cleanup_ownership[True]`.

```python
@pytest.mark.parametrize("fallback", [False, True])
async def test_pending_ordinary_original_preserves_finish_and_cleanup_ownership(
    database, route_clock, catalog, budget_evidence, monkeypatch, fallback
):
    async with _real_route(database, route_clock, catalog, budget_evidence) as (
        owner, route, adapter, signals
    ):
        handoff, record = owner.handoff, owner.record
        slot = record.status
        assert slot is not None
        lifecycle = SearchRouteTurnLifecycle(
            uow_factory=database.factory,
            revocation_effects=SearchRouteRevocationEffects(SearchRouteRevocationOutbox()),
            clock=route_clock.now,
        )
        owned_close = getattr(lifecycle, "close_owned_turn", None)
        assert callable(owned_close), "mandatory owned route lifecycle is missing"
        handoff.routes = lifecycle
        prior = _cursor(owner)
        assert prior is not None and prior[1:5] == (3, "reserved", False, False)
        permit = handoff.status_mutation(
            record, event="active_phase_refresh", sources=prior[5]
        )
        original = handoff._uow_factory()
        primary = _EntryFault("private preceding ordinary commit delivery failure")
        native_commit = Connection.commit
        native_finish = handoff.finish
        commits, route_calls, finish_calls = [], [], []
        producer = asyncio.current_task()
        lease, signal = record.lease, record.producer_quiescent
        cleanup = None
        producer_handoff_started = False

        def commit_then_fail(connection):
            if original._sync is not None and connection is original._sync.connection:
                native_commit(connection)
                commits.append(connection)
                raise primary
            return native_commit(connection)

        async def observe_route(*, handoff, record, cleanup, reason):
            route_calls.append(asyncio.current_task())
            return await owned_close(
                handoff=handoff, record=record, cleanup=cleanup, reason=reason
            )

        def observe_finish(finished_record, disposition):
            assert finished_record is record and record.cleanup is cleanup
            handoff._cleanup_owner(record, cleanup)
            assert slot.attempt is attempt and attempt.original is original
            assert handoff.status._pending(slot) is attempt.settlement
            assert attempt.settlement.done()
            before = (record.lease, record.cleanup, record.producer_quiescent, record.phase)
            driver = cleanup.fallback_driver
            assert not slot.finish_attempted and slot.finish_permit is None
            result = native_finish(record, disposition)
            assert result is None
            assert (record.lease, record.cleanup, record.producer_quiescent, record.phase) == before
            assert cleanup.fallback_driver is driver
            assert not slot.finish_attempted and slot.finish_permit is None
            finish_calls.append(asyncio.current_task())
            return result

        def reject_cleanup_task(*args, **kwargs):
            raise setup_error

        with monkeypatch.context() as patch:
            patch.setattr(Connection, "commit", commit_then_fail)
            with pytest.raises(_EntryFault) as caught:
                async with original:
                    handoff.status_bind_transaction(record, permit, original)
                    revision = await original.run_sync(
                        lambda tx: owner.repository.transition_in_uow(
                            tx, key=prior[0], expected_revision=3, phase="reserved",
                            validation_entered=False, event="active_phase_refresh",
                            ownership=permit,
                        )
                    )
                    assert revision == 4
                    await original.commit()
            assert caught.value is primary
        outcome = original.transaction_outcome
        assert outcome is not None and outcome.state == "unknown" and outcome.exit_complete
        assert original.terminal_release_complete is True
        assert original._sync is None and original._task_owner is None
        assert not database.factory._transaction_lock.locked()
        assert handoff.status_acknowledge(record, permit) == "unresolved"
        attempt = slot.attempt
        assert attempt is not None and attempt.original is original
        assert attempt.claimed and attempt.candidate is not None
        assert attempt.candidate.revision == 4 and attempt.settlement.done()
        assert slot.route_removal is None and _cursor(owner) == prior
        setup_error = _EntryFault("private cleanup task creation failure")
        with monkeypatch.context() as patch:
            patch.setattr(lifecycle, "close_owned_turn", observe_route)
            patch.setattr(handoff, "finish", observe_finish)
            try:
                if fallback:
                    with monkeypatch.context() as task_patch:
                        task_patch.setattr(asyncio, "create_task", reject_cleanup_task)
                        cleanup = handoff._request(record, "error")
                    assert cleanup.owner is None and cleanup.setup_error is setup_error
                else:
                    cleanup = handoff._request(record, "error")
                    assert cleanup.owner is not None and cleanup.owner is not producer
                with pytest.raises(_EntryFault) as propagated:
                    try:
                        raise primary
                    except _EntryFault as error:
                        producer_handoff_started = True
                        await handoff.failed(record, error)
                        raise
                assert propagated.value is primary
            finally:
                # No native rescue or a second suspension; only an unhanded
                # producer may perform its first real failed() handoff here.
                if cleanup is not None and not producer_handoff_started:
                    producer_handoff_started = True
                    await handoff.failed(record, primary)
        assert len(commits) == 1 and route_calls == []
        assert cleanup is not None and cleanup.settlement.done()
        if fallback:
            assert cleanup.fallback_started and cleanup.fallback_driver is producer
            assert finish_calls == [producer]
            assert cleanup.settlement.result().error is setup_error
        else:
            assert cleanup.owner.done() and not cleanup.owner.cancelled()
            assert cleanup.fallback_driver is None
            assert finish_calls == [cleanup.owner]
            assert cleanup.settlement.result() is cleanup.owner.result()
            error = cleanup.settlement.result().error
            assert type(error) is PermissionError and str(error) == "search_status_pending_recovery"
        assert slot.attempt is attempt and attempt.original is original
        assert record.lease is lease and record.cleanup is cleanup
        assert record.producer_quiescent is signal and signal.done()
        assert not slot.finish_attempted and slot.finish_permit is None and not slot.retired
        assert slot.route_removal is None and slot.route_removal_ack is None
        assert _cursor(owner) == prior and cleanup.applied_scopes == set()
        assert slot.acknowledged_cause_generation == cleanup.acknowledged_cause_generation == 0
        assert signals == []
        async with database.factory() as read_original:
            def read(tx):
                selected = owner.repository.select_in_uow(tx, household_id=route.household_id)
                assert selected is not None and selected.operation_key == prior[0]
                assert selected.revision == 4 and selected.phase == "reserved"
                assert selected.route_authorization_id == route.route_authorization_id

            await read_original.run_sync(read)
        # SQL landed, but an unknown ordinary outcome is never upgraded by SQL.
        assert slot.attempt is attempt and original.transaction_outcome == outcome
        assert _cursor(owner) == prior and record.cleanup is cleanup
```

## Adoption checks and boundaries

- No production method returns a fabricated positive value: interception delegates
  to the original native/repository operation, observes it, or injects an explicit
  exception at the intended failure seam. The real bridge constructs all permits,
  captures and candidates; no test writes slot/attempt state or settlement Futures.
- The cancellation cases call `cancel` on the existing genuine cleanup owner and
  capture the actual exception delivered by its native await. Identity is checked
  against the route observer and cleanup settlement, not inferred from text.
- `_observe_committed_ack` asserts both real complete indicators before delegated
  acknowledgement and compares the whole cause/scope/finish snapshot across it.
  Known SQL commit alone cannot install the in-memory cursor.
- Result-source recovery retains the native task owner even after SQL close and
  lock release. Its `aclose` delegate runs only in the existing cleanup task.
- Preceding ordinary unknown ownership is retained after full native release;
  that test's regular producer acknowledgement is not fixture-task rescue.
  Normal and fallback finish paths must preserve its exact ownership references.
- All gates are released in `finally`; none of this code creates a cross-task
  recovery service, transfers an original, or calls `aclose`/ack from teardown.
  The existing `_real_route` teardown may idempotently close references already
  proved fully released; it supplies no evidence or new acknowledgment.
- These are source-only drafts. Root must reconcile the complete assembled plan,
  then explicitly release source edits/runtime and run these named selectors.
  Initial missing-method RED is not evidence for these deeper assertions. Do not
  alter the already-approved checkpoint or claim this packet passed.


## Appendix 8: search-owned-route-empty-released-test-preparation.md

# Genuine empty and already-released route test preparation

2026-09-23. Root-owned source preparation. Apply the complete Python block to
`tests/integration/search/test_search_owned_route_empty_released.py` during the
owned-route implementation task, before its production changes. No positive
authority, transaction outcome or source capture is manufactured here.

The cases complement the already installed real unsent/consumed/sent and entry
failure checkpoint. Terminal receipt preservation remains a separately tracked
integration requirement; these cases do not claim to cover it.

```python
from __future__ import annotations

import asyncio
from uuid import UUID

import pytest
from tuntun_core.services.search import route_authorization as routes
from tuntun_core.services.search.source_gate import SourceGate
from tuntun_core.services.search.status_writes import _SourceIds
from tuntun_core.services.search.workflow import InMemoryCitationRegistryManager

from tests.fixtures.search_status_owned import _cursor, _owner, start_deciding
from tests.integration.search.test_search_route_persistence import (
    _cleanup_completion_state,
    _close_through_actual_cleanup,
    _real_route,
)
from tests.integration.search.test_search_status_budget_writes import (
    _snapshot,
    database,
    route_clock,
)

pytest_plugins = ("tests.fixtures.budget",)
pytestmark = pytest.mark.asyncio
__all__ = ["database", "route_clock"]


@pytest.mark.parametrize("stage", ("never_started", "rolled_back_start", "deciding"))
async def test_owned_empty_route_is_read_only_and_fully_released(
    database, route_clock, catalog, budget_evidence, monkeypatch, stage
):
    with _owner(database, route_clock, catalog, budget_evidence) as owner:
        if stage == "deciding":
            await start_deciding(database, owner)
        else:
            async with database.factory() as original:
                await original.run_sync(owner.repository.install_legacy_index_in_uow)
                await original.commit()
            if stage == "rolled_back_start":
                start = owner.handoff.status_start(owner.record)
                original = database.factory()
                async with original:
                    owner.handoff.status_bind_transaction(owner.record, start, original)

                    def write(tx):
                        owner.repository.start_in_uow(
                            tx,
                            household_id=start._household_id,
                            operation_id=start._operation_id,
                            turn_id=start._turn_id,
                            context_session_id=start._context_session_id,
                            admitted_at=start._admitted_at,
                            ownership=start,
                        )

                    await original.run_sync(write)
                    await original.rollback()
                assert owner.handoff.status_acknowledge(owner.record, start) == "rolled_back"
                assert original.terminal_release_complete is True
                assert _cursor(owner) is None

        before = await _snapshot(database)
        before_cursor = _cursor(owner)
        handoff, record = owner.handoff, owner.record
        slot = record.status
        assert slot is not None
        lifecycle = routes.SearchRouteTurnLifecycle(
            uow_factory=database.factory,
            revocation_effects=routes.SearchRouteRevocationEffects(
                routes.SearchRouteRevocationOutbox()
            ),
            clock=route_clock.now,
        )
        owned = getattr(lifecycle, "close_owned_turn", None)
        assert callable(owned), "mandatory owned route lifecycle is missing"
        native_factory = handoff._uow_factory
        originals, returned = [], []

        class NoNetwork:
            async def resolve(self, hostname, port):
                raise AssertionError("empty route cleanup must not resolve sources")

            async def head(self, *args, **kwargs):
                raise AssertionError("empty route cleanup must not contact sources")

        network = NoNetwork()
        handoff.citations = InMemoryCitationRegistryManager(
            source_gate=SourceGate(network), head_transport=network, clock=route_clock
        )
        handoff.routes = lifecycle

        def native_original():
            assert asyncio.current_task() is cleanup.owner
            original = native_factory()
            originals.append(original)
            return original

        async def observe_owned(*, handoff, record, cleanup, reason):
            assert asyncio.current_task() is cleanup.owner
            completion = _cleanup_completion_state(slot, cleanup)
            await owned(handoff=handoff, record=record, cleanup=cleanup, reason=reason)
            assert _cleanup_completion_state(slot, cleanup) == completion
            assert _cursor(owner) == before_cursor
            assert slot.route_removal is None
            assert len(originals) == 1
            outcome = originals[0].transaction_outcome
            assert outcome is not None and type(outcome.transaction_id) is UUID
            assert outcome.transaction_id.int != 0 and outcome.state == "rolled_back"
            assert outcome.exit_complete is True
            assert originals[0].terminal_release_complete is True
            assert originals[0]._task_owner is None and originals[0]._sync is None
            returned.append(outcome.transaction_id)

        monkeypatch.setattr(handoff, "_uow_factory", native_original)
        monkeypatch.setattr(lifecycle, "close_owned_turn", observe_owned)
        cleanup = handoff._request(record, "cancel")
        assert cleanup.owner is not None
        primary = asyncio.CancelledError("genuine empty route producer cancellation")
        with pytest.raises(asyncio.CancelledError) as caught:
            try:
                raise primary
            except asyncio.CancelledError as error:
                await handoff.failed(record, error)
                raise
        assert caught.value is primary
        assert cleanup.owner.done() and not cleanup.owner.cancelled()
        assert cleanup.settlement.done() and len(returned) == 1
        assert slot.route_removal is None and _cursor(owner) == before_cursor
        assert not slot.retired and slot.finish_permit is None
        assert slot.acknowledged_cause_generation == 0
        assert cleanup.acknowledged_cause_generation == 0
        assert await _snapshot(database) == before


@pytest.mark.parametrize("consumed", (False, True))
async def test_owned_already_released_unsent_route_removes_only_owned_sources(
    database, route_clock, catalog, budget_evidence, monkeypatch, consumed
):
    async with _real_route(database, route_clock, catalog, budget_evidence) as (
        owner,
        route,
        adapter,
        signals,
    ):
        call_id = None
        async with database.factory() as original:
            if consumed:
                _, claim = await routes.SqlSearchRouteAuthorizations().consume_for_adapter_in_uow(
                    original, route.route_authorization_id, route_clock.now()
                )
                call_id = claim.provider_call_id
            await original.run_sync(
                lambda tx: routes._release_proven_unsent_search_route_budget_in_transaction(
                    tx, route, route_clock.now()
                )
            )
            await original.commit()
        before = dict(await _snapshot(database))
        removed = _SourceIds(
            reservation_id=route.budget_reservation_id, provider_call_id=call_id
        )
        await _close_through_actual_cleanup(
            database, owner, route, route_clock, monkeypatch, removed_sources=removed
        )
        after = dict(await _snapshot(database))
        assert after["budget_reservations"] == before["budget_reservations"]
        assert after["provider_calls"] == before["provider_calls"]
        assert after["cost_ledger"] == before["cost_ledger"]
        assert signals == ["search_route_revocation"]
        async with database.factory() as original:
            events = await routes.SearchRouteRevocationOutbox().pending_in_uow(original)
            assert len(events) == 1
            assert events[0].revoked_route_authorization_ids == (route.route_authorization_id,)
            selected = await original.run_sync(
                lambda tx: tuple(
                    tx.exec_driver_sql(
                        "SELECT phase,revision,cleanup_complete,route_authorization_id "
                        "FROM search_status_current WHERE household_id=?",
                        (route.household_id.bytes,),
                    ).one()
                )
            )
            assert selected == ("closing", 4, 0, None)
```

Verification: add this file to the native seven-case checkpoint selection.
Before production, all five new executions must fail with the missing owned
lifecycle assertion, not fixture/import errors. After production, all five
must exercise the actual owner and native full release checks.


## Supplemental release A: missing-candidate safety (2026-09-23)

Root read all 338 lines and checked the real UnitOfWork/AsyncUnitOfWork commit seam.
Add the complete proposed module below to Task 1's owned files and absent-before
manifest, then include it in the focused RED/GREEN commands. The two controlled
fault cases close the previously recorded missing-candidate test-code gap; runtime
proof remains pending. The early real native commit is authorized only as this
explicit negative fault seam. It is not a production design change.

# Owned route missing-candidate tests — source-only preparation

2026-09-23. Complete proposed supplemental module:
`tests/integration/search/test_search_owned_route_candidate_gap.py`.
Only this preparation document is written. No production/test source, Python,
test/static runtime, Git, install, network or external operation is performed.
The adopted design, bridge code plan and shell preparation are the contract;
the current implementation is being changed independently by its runtime owner.

## Cases and controlled fault boundary

The two parameterized executions use the existing signed-route `_entry_case`
harness, its real `_request` cleanup task, native original, and actual repository.
They replace only the selected repository facet's candidate-store call with a
fault that returns without storing its genuine repository-produced candidate.
Other facet instances delegate unchanged. They never construct a candidate,
permit or outcome, write attempt fields, or recover from the outer test task.

1. Missing candidate on an active original: the genuine effect accessor must
   reject before outbox scheduling or any native/async commit; normal native
   exit rolls back every real removal write. Compare the entire SQL snapshot.
2. Missing candidate after a genuine commit: the same fault seam invokes the
   actual `UnitOfWork.commit` on the exact worker transaction. After native exit
   and complete release, genuine acknowledgement must return `unresolved`, keep
   the original and attempt, preserve the old cursor and cleanup owner, and keep
   finish/replay fenced. Read the committed SQL independently to prove the
   real removal happened despite the absent outbox and unacknowledged cursor.

The second case requires one explicit controlled deviation: committing inside
the candidate-store worker callback bypasses normal shell commit sequencing.
This is necessary to reach the forbidden committed-without-candidate state;
normal shell execution is required to prevent it. The native operation executes
in the worker already called by the actual cleanup owner. It records its own
real committed outcome; no connection-only commit or synthetic observer is used.
The effect accessor in that variant can reject the now-terminal original before
its candidate check, so candidate-specific precommit rejection is established by
the first variant, while the second independently establishes the ack barrier.
It does not claim this state is reachable without the deliberately injected fault.

The repository packet places candidate recording last after real write/reopen
validation and claim verification. If the released implementation moves further
worker SQL after that call, reassess the seam before adopting this module.
`_assert_cleanup_error` from the existing harness is deliberately not used: it
hardcodes `_EntryFault`, whereas these cases preserve the actual gate's native
`PermissionError` object and class name.

## Exact complete proposed module

```python
from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.services.search.route_authorization import (
    SearchRouteRevocationOutbox,
    SqlSearchRouteAuthorizations,
)

from tests.fixtures.search_status_owned import _cursor
from tests.integration.search.test_search_owned_route_entry_faults import (
    _entry_case,
    _quiesce_producer_once,
    _request_cleanup,
    _wait_event,
)
from tests.integration.search.test_search_route_persistence import (
    _cleanup_completion_state,
)
from tests.integration.search.test_search_status_budget_writes import (
    _snapshot,
    database,
    route_clock,
)

pytest_plugins = ("tests.fixtures.budget",)
pytestmark = pytest.mark.asyncio
__all__ = ["database", "route_clock"]


def _install_candidate_gap(case, patch, *, commit_at_store):
    handoff = case.owner.handoff
    facet = case.owner.repository._status
    facet_type = type(facet)
    native_store = facet_type._record_route_removal_candidate
    native_effect = handoff._status_route_effect
    native_ack = handoff._status_ack_route_original
    native_commit = UnitOfWork.commit
    native_async_commit = AsyncUnitOfWork.commit
    effects = case.lifecycle._revocation_effects
    native_schedule = effects.schedule_after_commit
    seen = SimpleNamespace(
        stores=[], commits=[], async_commits=[], schedules=[],
        effect_errors=[], acknowledgements=[],
    )

    def observe_commit(transaction):
        if case.originals and transaction is case.originals[0]._sync:
            seen.commits.append(transaction.transaction_outcome.transaction_id)
        return native_commit(transaction)

    async def observe_async_commit(original):
        if case.originals and original is case.originals[0]:
            assert asyncio.current_task() is case.cleanup.owner
            seen.async_commits.append(original)
        return await native_async_commit(original)

    async def observe_schedule(original, **kwargs):
        assert original is case.originals[0]
        assert asyncio.current_task() is case.cleanup.owner
        seen.schedules.append(original)
        return await native_schedule(original, **kwargs)

    def suppress_candidate(worker, ownership, transaction, *, candidate):
        if worker is not facet:
            return native_store(worker, ownership, transaction, candidate=candidate)
        attempt = case.slot.route_removal
        assert attempt is case.preparations[0]
        original = case.originals[0]
        assert type(transaction) is UnitOfWork and transaction is original._sync
        assert original._task_owner is case.cleanup.owner
        assert attempt.owner is case.cleanup.owner and attempt.original is original
        assert attempt.entry_settled and attempt.bound and attempt.sealed
        assert attempt.capture_started and attempt.capture_stored and attempt.claimed
        assert attempt.capture is not None and attempt.capture[0] == "unsent"
        assert ownership is attempt.ownership and attempt.candidate is None
        active = transaction.transaction_outcome
        assert active.state == "active" and not active.exit_complete
        assert active.transaction_id == attempt.transaction_id
        assert original.terminal_release_complete is False
        # Observe the genuine candidate that the repository has just produced;
        # do not replace, store, or edit it or the attempt.
        assert candidate.key == case.cursor[0]
        assert candidate.revision == case.cursor[1] + 1
        assert candidate.phase == "closing"
        assert candidate.sources.route_authorization_id is None
        assert seen.stores == []
        seen.stores.append(active.transaction_id)
        if commit_at_store:
            # The sole extra fault: a real commit, in this same native worker.
            transaction.commit()
            committed = transaction.transaction_outcome
            assert committed.transaction_id == active.transaction_id
            assert committed.state == "committed" and not committed.exit_complete
            assert original.terminal_release_complete is False
        assert attempt.candidate is None
        return None

    def observe_effect(record, cleanup, token):
        assert record is case.owner.record and cleanup is case.cleanup
        assert asyncio.current_task() is cleanup.owner
        attempt = case.slot.route_removal
        assert attempt is case.preparations[0] and attempt.token is token
        assert attempt.bound and attempt.sealed and attempt.claimed
        assert attempt.candidate is None
        outcome = case.originals[0].transaction_outcome
        assert outcome is not None
        assert outcome.state == ("committed" if commit_at_store else "active")
        assert not outcome.exit_complete
        assert case.originals[0].terminal_release_complete is False
        try:
            return native_effect(record, cleanup, token)
        except BaseException as error:
            seen.effect_errors.append(error)
            raise

    def observe_ack(record, cleanup, token):
        assert record is case.owner.record and cleanup is case.cleanup
        assert asyncio.current_task() is cleanup.owner
        attempt = case.slot.route_removal
        assert attempt is case.preparations[0] and attempt.token is token
        original = case.originals[0]
        outcome = original.transaction_outcome
        assert outcome is not None and outcome.exit_complete is True
        assert outcome.state == ("committed" if commit_at_store else "rolled_back")
        assert outcome.transaction_id == attempt.transaction_id == seen.stores[0]
        assert original.terminal_release_complete is True
        assert original._sync is None and original._task_owner is None
        assert not original._owns_lock and not original._owner_claimed
        assert attempt.original is original and attempt.owner is cleanup.owner
        assert attempt.bound and attempt.sealed and attempt.claimed
        assert attempt.capture is not None and attempt.capture[0] == "unsent"
        assert attempt.candidate is None
        before = _cleanup_completion_state(case.slot, cleanup)
        result = native_ack(record, cleanup, token)
        assert result == ("unresolved" if commit_at_store else "rolled_back")
        assert _cleanup_completion_state(case.slot, cleanup) == before
        assert _cursor(case.owner) == case.cursor
        if commit_at_store:
            assert case.slot.route_removal is attempt and attempt.original is original
            assert case.slot.route_removal_ack is None
        else:
            assert case.slot.route_removal is None and attempt.original is None
            assert case.slot.route_removal_ack == (token, "rolled_back")
        seen.acknowledgements.append((result, outcome.transaction_id, asyncio.current_task()))
        return result

    patch.setattr(UnitOfWork, "commit", observe_commit)
    patch.setattr(AsyncUnitOfWork, "commit", observe_async_commit)
    patch.setattr(effects, "schedule_after_commit", observe_schedule)
    patch.setattr(facet_type, "_record_route_removal_candidate", suppress_candidate)
    patch.setattr(handoff, "_status_route_effect", observe_effect)
    patch.setattr(handoff, "_status_ack_route_original", observe_ack)
    return seen


@pytest.mark.parametrize(
    "commit_at_store",
    [False, True],
    ids=["candidate-gap-blocks-outbox-and-commit", "committed-gap-remains-unresolved"],
)
async def test_owned_route_missing_candidate_safety_gates(
    database, route_clock, catalog, budget_evidence, monkeypatch, commit_at_store
):
    async with _entry_case(database, route_clock, catalog, budget_evidence, monkeypatch) as case:
        before = await _snapshot(database)
        lease = case.owner.record.lease
        producer_signal = case.owner.record.producer_quiescent
        case.probe_unknown = commit_at_store
        with monkeypatch.context() as patch:
            seen = _install_candidate_gap(case, patch, commit_at_store=commit_at_store)
            cleanup = _request_cleanup(case)
            await _wait_event(case.route_finished)
            await _quiesce_producer_once(case)

        assert len(seen.stores) == len(case.originals) == len(case.preparations) == 1
        assert seen.commits == (seen.stores if commit_at_store else [])
        assert seen.async_commits == [] and seen.schedules == []
        assert len(seen.effect_errors) == 1
        primary = seen.effect_errors[0]
        assert isinstance(primary, PermissionError)
        assert case.route_errors == [primary]
        assert case.route_tasks == case.factory_tasks == [cleanup.owner]
        assert cleanup.owner.done() and not cleanup.owner.cancelled()
        assert cleanup.settlement.done()
        result = cleanup.settlement.result()
        assert result is cleanup.owner.result() and result.error is primary
        assert getattr(case.body_primary, "__notes__", ()) == [
            f"additional search cleanup failure: {type(primary).__name__}"
        ]
        assert case.slot.acknowledged_cause_generation == 0
        assert cleanup.acknowledged_cause_generation == 0
        assert cleanup.applied_scopes == set()
        assert case.owner.record.status is case.slot
        assert not case.slot.retired and case.slot.finish_permit is None
        assert _cursor(case.owner) == case.cursor
        assert case.signals == [] and case.network_calls == []
        original = case.originals[0]
        outcome = original.transaction_outcome
        assert outcome is not None and outcome.exit_complete is True
        expected_state = "committed" if commit_at_store else "rolled_back"
        assert outcome.state == expected_state
        assert outcome.transaction_id == seen.stores[0]
        assert original.terminal_release_complete is True
        assert original._sync is None and original._task_owner is None
        assert not original._owns_lock and not original._owner_claimed
        assert not database.factory._transaction_lock.locked()
        assert database.factory._active_owner is None
        disposition = "unresolved" if commit_at_store else "rolled_back"
        assert seen.acknowledgements == [(disposition, outcome.transaction_id, cleanup.owner)]
        attempt = case.preparations[0]
        assert attempt.settlement.done() and attempt.candidate is None

        if not commit_at_store:
            assert case.pending_probes == []
            assert case.slot.route_removal is None
            assert case.slot.route_removal_ack == (attempt.token, "rolled_back")
            assert attempt.original is None
            assert case.owner.record.lease is None and case.owner.record.cleanup is None
            assert await _snapshot(database) == before
            return

        # The harness already probed finish/replay in the actual cleanup task,
        # after native release and the real unresolved acknowledgement.
        assert len(case.pending_probes) == 1
        assert case.pending_probes[0][0] is attempt
        assert case.pending_probes[0][1] is cleanup.owner
        assert case.slot.route_removal is attempt and attempt.original is original
        assert attempt.owner is cleanup.owner and attempt.transaction_id == outcome.transaction_id
        assert attempt.bound and attempt.sealed and attempt.claimed
        assert attempt.capture is not None and attempt.ownership is not None
        assert case.slot.route_removal_ack is None
        assert case.owner.handoff.status._pending(case.slot) is attempt.settlement
        assert case.owner.record.lease is lease and case.owner.record.cleanup is cleanup
        assert case.owner.record.producer_quiescent is producer_signal
        assert producer_signal.done() and not case.slot.finish_attempted

        async with database.factory() as read_original:
            events = await SearchRouteRevocationOutbox().pending_in_uow(read_original)
            assert len(events) == 0

            def read(transaction):
                assert transaction.exec_driver_sql(
                    "SELECT 1 FROM runtime_settings WHERE key=?",
                    (SqlSearchRouteAuthorizations._key(case.route.route_authorization_id),),
                ).fetchone() is None
                assert transaction.exec_driver_sql(
                    "SELECT 1 FROM search_status_route_index WHERE route_authorization_id=?",
                    (case.route.route_authorization_id.bytes,),
                ).fetchone() is None
                assert tuple(transaction.exec_driver_sql(
                    "SELECT state,transport_phase FROM budget_reservations WHERE id=?",
                    (str(case.route.budget_reservation_id),),
                ).one()) == ("released", "finished")
                selected = case.owner.repository.select_in_uow(
                    transaction, household_id=case.route.household_id
                )
                assert selected is not None and selected.operation_key == case.cursor[0]
                assert selected.revision == case.cursor[1] + 1
                assert selected.phase == "closing"
                assert selected.route_authorization_id is None
                assert selected.reservation_id == case.route.budget_reservation_id

            await read_original.run_sync(read)

        # Independent SQL inspection grants neither recovery nor acknowledgement.
        assert original.transaction_outcome == outcome
        assert case.slot.route_removal is attempt and attempt.original is original
        assert attempt.candidate is None and case.slot.route_removal_ack is None
        assert _cursor(case.owner) == case.cursor and not case.slot.finish_attempted
        assert case.owner.record.cleanup is cleanup and case.owner.record.lease is lease
        assert len(case.factory_tasks) == 1
```

## Release limitations

This is source inspection and proposed code only; nothing was executed or
validated by Python, pytest or static tooling. Root must inspect and release the
module against the final adopted interfaces. No production change is proposed.
The existing fixture teardown is reused unchanged; the test verifies native
release and retained ownership before leaving `_entry_case`, and neither test
adds native recovery or acknowledgement from its producer task. The committed
variant intentionally leaves the logical attempt unresolved even though every
native resource is released. This packet covers the ordinary unsent candidate
gap only; it does not expand preservation, historical or terminal-completion work.


## Supplemental release B: genuine settled/terminal preservation (2026-09-23)

Root read the complete 517-line source packet and cross-checked actual producer
boundaries. Add its exact new module and four cases to Task 1's file/verification
set and record it absent-before. Production integration has now started; these
additional positive verifications do not have a separate preimplementation RED
claim. The earlier preserved-sent RED already requires the preservation path.
Do not misstate the timing or add a fake authority to make these cases pass.
The outer coarse phase is CLOSED while the real settlement remains pending;
only immediate owned-return invariants establish this operation's narrow proof.
Both initially recorded supplemental test-code gaps are now supplied; their
runtime outcomes and independent acceptance remain required.

# Genuine owned route preservation supplemental test plan

> **For agentic workers:** Apply under the already assigned implementation/runtime
> owner using `superpowers:executing-plans`. This packet is source-only preparation;
> it does not authorize a second runtime owner or additional agents.

**Goal:** Prove preservation of authentic settled, answered, and rejected current
routes through one real owned cleanup, including the terminal current row's null
session and the canonical route's original admitted session.

**Architecture:** Use `answer_fixture` and `_ReceiptFactory` for the real signed
start/reservation/route/provider settlement/validation/receipt producers. Stop at
an acknowledged producer boundary, request cleanup synchronously, then immediately
raise the exact sentinel so `ControlledSearchWorkflow.answer` itself invokes
`handoff.failed` and quiesces its producer before the scheduled cleanup runs.
Observe the actual native original, real bridge acknowledgement, and unchanged
strict source/accounting graph. Only the genuine reconciliation outbox may grow.

**Tech stack:** Existing migrated SQLCipher/native async UoW, pytest-asyncio,
existing search answer fixture and real source proof.

## Constraints and evidence

- Prepared 2026-09-23 from the adopted owned-route spec and repository, bridge,
  and shell packets `search-unsent-owned-*-code-plan.md` /
  `search-unsent-owned-shell-preparation.md`.
- This author ran no Python, tests, static checks, Git, installs, network calls,
  external runtime, or native database. Only this Markdown file is written.
- This supplements existing sent-route preservation and owned entry-fault tests.
  It does not replace those assertions or widen historical/consent/Gate B scope.
- No fabricated positive authority, receipt, candidate, native outcome, cursor,
  financial row, or cleanup task. Observers delegate real production methods.
- `TwoPassSearchOrchestrator._enter_validation` is the settled boundary: its
  actual transaction/exit/ack completes and returns r5 `validating`, with real
  successful settled accounting and no receipt. This specifically covers
  validation=true preservation without constructing finance SQL.
- `ControlledSearchReceiptStore.record` is the terminal boundary: delegate first,
  then observe r6 `answered` or `rejected`, the real receipt and null current
  session. `_ReceiptFactory` covers both no-sources and bad-citation rejection.
- Do not let `workflow.answer` return successfully and subsequently reopen it;
  that has already called one-shot finish. The wrappers below raise before that.
- Await baseline proof/snapshot *before* requesting cleanup. There is no await
  between `_request(record, "error")` and raising the sentinel. `failed()` then
  quiesces the producer synchronously before waiting for cleanup, so `_clean`
  takes its per-scope path once. The route observer rejects a second invocation.
- Immediate owned-return assertions run without an intervening await. Database
  verification follows inside that observer, before it returns to outer `_clean`.
- The lifecycle's legacy factory is a raising trap. Owned cleanup must allocate
  the exact native original from the handoff factory, as required by the design.

## Task: install the complete supplemental module

**Create:** `tests/integration/search/test_search_owned_route_preservation.py`.

**Consumes:** Existing `answer_fixture`, `_ReceiptFactory`, `_cursor`,
`_cleanup_completion_state`, `_snapshot`, genuine proof functions, and the
assembled mandatory owned-route implementation. No existing fixture edit is
needed. The `SimpleNamespace` below only packages real handoff/record references
for the existing read-only `_cursor` helper; it does not create an owner.

- [ ] Copy this complete module exactly, resolving an actual implementation API
  spelling difference only against the adopted spec and final bridge code.

```python
"""Authentic settled and receipt-bound current route preservation."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from uuid import UUID

import pytest
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
from tuntun_core.services.search.receipts import (
    ControlledSearchReceiptStore,
    verify_persisted_search_receipt_in_uow,
    verify_search_accounting_in_uow,
)
from tuntun_core.services.search.route_authorization import (
    SearchRouteRevocationEffects,
    SearchRouteRevocationOutbox,
    SearchRouteTurnLifecycle,
    SqlSearchRouteAuthorizations,
)
from tuntun_core.services.search.source_gate import SourceGate
from tuntun_core.services.search.two_pass import TwoPassSearchOrchestrator
from tuntun_core.services.search.workflow import InMemoryCitationRegistryManager
from tuntun_core.workflows.conversation import ControlledSearchPlannedBranch

from tests.fixtures.search_answer_path import _provider_context, answer_fixture
from tests.fixtures.search_status_owned import _cursor
from tests.integration.search.test_openai_search_adapter import provider_response
from tests.integration.search.test_search_route_persistence import (
    _cleanup_completion_state,
)
from tests.integration.search.test_search_status_answer_path import _ReceiptFactory
from tests.integration.search.test_search_status_budget_writes import (
    _snapshot,
    database,
    route_clock,
)

pytest_plugins = ("tests.fixtures.budget",)
pytestmark = pytest.mark.asyncio
__all__ = ["database", "route_clock"]


class _PreservationBoundary(RuntimeError):
    pass


def _assert_native_release(original):
    assert type(original) is AsyncUnitOfWork
    outcome = original.transaction_outcome
    assert outcome is not None
    assert type(outcome.transaction_id) is UUID and outcome.transaction_id.int != 0
    assert outcome.state == "committed" and outcome.exit_complete is True
    assert original.terminal_release_complete is True
    assert original._task_owner is None and original._sync is None
    assert not original._owns_lock and not original._owner_claimed
    return outcome.transaction_id


async def _assert_strict_preserved_graph(case):
    f, route = case.fixture, case.route
    cursor = case.cursor
    sources = cursor.sources
    assert route.session_id == f.admission.context_session_id
    assert route.session_id == case.record.status.start._context_session_id

    def read(db):
        accounting = verify_search_accounting_in_uow(
            db,
            reservation_id=route.budget_reservation_id,
            household_id=route.household_id,
            turn_id=route.turn_id,
            route=route,
            budget_evidence=f.evidence,
            now=f.clock.now(),
        )
        assert (
            accounting.reservation_state,
            accounting.transport_phase,
            accounting.provider_call_outcome,
        ) == ("settled", "finished", "succeeded")
        assert accounting.settled_at is not None
        assert accounting.charged_micros_sgd is not None
        assert accounting.provider_call_id is not None
        assert accounting.cost_ledger_id is not None
        assert accounting.provider_call_id == sources.provider_call_id
        assert accounting.cost_ledger_id == sources.cost_ledger_id
        receipt = verify_persisted_search_receipt_in_uow(
            db, route=route, budget_evidence=f.evidence, now=f.clock.now()
        )
        if case.phase == "validating":
            assert receipt is None and sources.receipt_id is None
            assert case.receipts == []
        else:
            assert receipt is not None and len(case.receipts) == 1
            assert receipt.receipt_id == sources.receipt_id
            assert receipt.receipt_id == case.receipts[0].receipt_id
            expected = (
                "answered_with_citations"
                if case.phase == "answered"
                else "no_accepted_public_sources"
            )
            assert receipt.outcome == case.receipts[0].decision_code == expected
            assert receipt.route_authorization_id == route.route_authorization_id
            assert receipt.provider_call_id == accounting.provider_call_id
            assert receipt.cost_ledger_id == accounting.cost_ledger_id

        selected = f.repository.select_in_uow(db, household_id=route.household_id)
        assert selected is not None
        assert selected.operation_key == cursor.key
        assert (selected.revision, selected.phase, selected.validation_entered) == (
            case.revision, case.phase, True
        )
        assert selected.turn_id == route.turn_id
        assert selected.route_authorization_id == route.route_authorization_id
        assert selected.reservation_id == route.budget_reservation_id
        assert selected.provider_call_id == sources.provider_call_id
        assert selected.cost_ledger_id == sources.cost_ledger_id
        assert selected.search_receipt_id == sources.receipt_id
        assert selected.decision_audit_receipt_id is None

        current = db.exec_driver_sql(
            "SELECT context_session_id,revision,phase,validation_entered,"
            "cleanup_complete,receipt_id FROM search_status_current "
            "WHERE household_id=?",
            (route.household_id.bytes,),
        ).one()
        expected_session = route.session_id.bytes if case.phase == "validating" else None
        expected_receipt = None if sources.receipt_id is None else sources.receipt_id.bytes
        assert tuple(current) == (
            expected_session, case.revision, case.phase, 1, 0, expected_receipt
        )
        index = db.exec_driver_sql(
            "SELECT operation_id,admission_sequence,revision,phase,"
            "validation_entered,receipt_id FROM search_status_route_index "
            "WHERE household_id=? AND route_authorization_id=?",
            (route.household_id.bytes, route.route_authorization_id.bytes),
        ).one()
        assert tuple(index) == (
            cursor.key.operation_id.bytes,
            cursor.key.admission_sequence,
            case.revision,
            case.phase,
            1,
            expected_receipt,
        )

    async with f.database.factory() as original:
        stored_route = await SqlSearchRouteAuthorizations().require_issued_in_uow(
            original, route.route_authorization_id
        )
        assert stored_route == route
        assert stored_route.session_id == f.admission.context_session_id
        await original.run_sync(read)
        await original.rollback()


async def _assert_only_reconciliation_added(case):
    async with case.fixture.database.factory() as original:
        events = await SearchRouteRevocationOutbox().pending_in_uow(original)
        await original.rollback()
    assert len(events) == 1
    event = events[0]
    assert event.subject_id == case.route.subject_id
    assert event.purpose == "web_search"
    assert event.revoked_route_authorization_ids == ()
    assert event.occurred_at == case.fixture.clock.now()
    outbox_key = SearchRouteRevocationOutbox._key(event.event_id)
    after = dict(await _snapshot(case.fixture.database))
    assert all(row[0] != outbox_key for row in case.before["runtime_settings"])
    added = tuple(row for row in after["runtime_settings"] if row[0] == outbox_key)
    assert len(added) == 1
    after["runtime_settings"] = tuple(
        row for row in after["runtime_settings"] if row[0] != outbox_key
    )
    assert after == case.before
    assert case.signals == ["search_route_revocation"]


async def _arm_and_stop(case, monkeypatch):
    f, record = case.fixture, case.record
    handoff, slot = f.workflow._handoff, record.status
    assert slot is not None and slot.cursor is not None
    assert not case.armed and not record.closing
    assert record.cleanup is None and record.lease is not None
    assert record.producer_quiescent is not None and not record.producer_quiescent.done()
    assert slot.attempt is None and slot.acknowledgment == "committed"
    assert slot.route_removal is None
    assert not slot.finish_attempted and slot.finish_permit is None and not slot.retired
    assert (slot.cursor.revision, slot.cursor.phase, slot.cursor.validation_entered) == (
        case.revision, case.phase, True
    )
    assert not slot.cursor.cleanup_complete
    case.cursor = slot.cursor
    case.cursor_value = _cursor(case.owner)
    await _assert_strict_preserved_graph(case)
    async with f.database.factory() as original:
        assert await SearchRouteRevocationOutbox().pending_in_uow(original) == ()
        await original.rollback()
    case.before = dict(await _snapshot(f.database))

    def forbidden_legacy_factory():
        raise AssertionError("owned cleanup must use its handoff native factory")

    lifecycle = SearchRouteTurnLifecycle(
        uow_factory=forbidden_legacy_factory,
        revocation_effects=SearchRouteRevocationEffects(SearchRouteRevocationOutbox()),
        clock=f.clock.now,
    )
    real_close = lifecycle.close_owned_turn
    native_factory = handoff._uow_factory
    real_ack = handoff._status_ack_route_original

    class NoNetwork:
        async def resolve(self, hostname, port):
            case.network_calls.append("resolve")
            raise AssertionError("preservation cleanup must not resolve sources")

        async def head(self, *args, **kwargs):
            case.network_calls.append("head")
            raise AssertionError("preservation cleanup must not send requests")

    network = NoNetwork()
    handoff.citations = InMemoryCitationRegistryManager(
        source_gate=SourceGate(network), head_transport=network, clock=f.clock
    )
    handoff.routes = lifecycle

    def observe_factory():
        cleanup = record.cleanup
        assert cleanup is case.cleanup and asyncio.current_task() is cleanup.owner
        attempt = slot.route_removal
        assert attempt is not None and attempt.original is None
        assert attempt.owner is cleanup.owner
        original = native_factory()
        assert type(original) is AsyncUnitOfWork
        assert original.transaction_outcome is None
        assert original.terminal_release_complete is False
        case.originals.append(original)
        case.factory_tasks.append(asyncio.current_task())
        return original

    def observe_ack(actual_record, cleanup, token):
        assert actual_record is record and cleanup is case.cleanup
        assert asyncio.current_task() is cleanup.owner
        attempt = slot.route_removal
        assert attempt is not None and attempt.token is token
        assert attempt.original is case.originals[0]
        assert attempt.owner is cleanup.owner
        assert attempt.bound and attempt.entry_settled and attempt.sealed and attempt.claimed
        assert attempt.capture_started and attempt.capture_stored
        assert attempt.capture is not None and attempt.capture[0] == "preserved"
        assert attempt.candidate == "preserved_sent"
        assert attempt.ownership is not None
        assert attempt.ownership._cause_generation is None
        assert attempt.ownership._causes is None
        assert attempt.ownership._context_session_id == f.admission.context_session_id
        assert attempt.transaction_id == _assert_native_release(attempt.original)
        result = real_ack(actual_record, cleanup, token)
        assert result == "committed"
        assert slot.route_removal_ack == (token, "committed")
        assert slot.route_removal is None and attempt.settlement.done()
        case.acknowledgments.append(result)
        return result

    async def observe_close(handoff, record, cleanup, *, reason):
        assert handoff is f.workflow._handoff and record is case.record
        assert cleanup is record.cleanup is case.cleanup
        assert asyncio.current_task() is cleanup.owner
        assert handoff.routes is lifecycle and reason == "error"
        assert not case.route_tasks, "a preserved route must not be closed twice"
        case.route_tasks.append(asyncio.current_task())
        before_completion = _cleanup_completion_state(slot, cleanup)
        await real_close(handoff=handoff, record=record, cleanup=cleanup, reason=reason)
        # These observations precede every await and outer _clean continuation.
        assert _cleanup_completion_state(slot, cleanup) == before_completion
        assert slot.cursor is case.cursor
        assert _cursor(case.owner) == case.cursor_value
        assert slot.route_removal is None and slot.attempt is None
        assert slot.acknowledged_cause_generation == cleanup.acknowledged_cause_generation == 0
        assert cleanup.applied_scopes == set()
        assert not slot.finish_attempted and slot.finish_permit is None
        assert not slot.retired and not slot.cursor.cleanup_complete
        assert len(case.originals) == 1
        _assert_native_release(case.originals[0])
        assert not f.database.factory._transaction_lock.locked()
        assert f.database.factory._active_owner is None
        case.immediate_returns.append(case.cursor_value)
        await _assert_strict_preserved_graph(case)
        await _assert_only_reconciliation_added(case)

    monkeypatch.setattr(handoff, "_uow_factory", observe_factory)
    monkeypatch.setattr(handoff, "_status_ack_route_original", observe_ack)
    monkeypatch.setattr(lifecycle, "close_owned_turn", observe_close)
    case.armed = True
    case.cleanup = handoff._request(record, "error")
    assert case.cleanup.owner is not None
    assert case.cleanup.owner is not asyncio.current_task()
    # No yield after _request: actual answer() except quiesces the producer.
    raise case.primary


@pytest.mark.parametrize(
    ("boundary", "branch", "phase", "revision"),
    (
        pytest.param("settled", "answer", "validating", 5, id="settled"),
        pytest.param("receipt", "answer", "answered", 6, id="answered"),
        pytest.param("receipt", "no_sources", "rejected", 6, id="rejected-no-sources"),
        pytest.param("receipt", "bad_citation", "rejected", 6, id="rejected-bad-citation"),
    ),
)
async def test_owned_cleanup_preserves_genuine_settled_and_terminal_routes(
    database, route_clock, catalog, budget_evidence, monkeypatch,
    boundary, branch, phase, revision,
):
    provider_calls = []

    async def invoke(payload):
        provider_calls.append("bounded_local_response")
        return provider_response()

    async with answer_fixture(
        database, route_clock, catalog, budget_evidence,
        invoke=invoke, orchestrators=lambda f: _ReceiptFactory(f, branch),
    ) as fixture:
        plan = await fixture.workflow.decide(fixture.admission.turn_id, _provider_context())
        assert type(plan) is ControlledSearchPlannedBranch
        handoff, record = fixture.workflow._handoff, fixture.workflow._handoff.current
        case = SimpleNamespace(
            fixture=fixture, record=record, route=plan.route,
            owner=SimpleNamespace(handoff=handoff, record=record),
            phase=phase, revision=revision, armed=False, cleanup=None,
            primary=_PreservationBoundary("stop at real acknowledged producer boundary"),
            receipts=[], originals=[], factory_tasks=[], route_tasks=[],
            acknowledgments=[], immediate_returns=[], signals=[], network_calls=[],
        )

        class SignalSink:
            def offer_nowait(self):
                case.signals.append("search_route_revocation")

        database.factory.register_commit_signal("search_route_revocation", SignalSink())
        real_validation = TwoPassSearchOrchestrator._enter_validation
        real_receipt = ControlledSearchReceiptStore.record

        async def after_validation(orchestrator, **kwargs):
            result = await real_validation(orchestrator, **kwargs)
            assert kwargs["handoff"] is handoff and kwargs["record"] is record
            assert result == (record.status.cursor.key, 5)
            if boundary == "settled":
                await _arm_and_stop(case, monkeypatch)
            return result

        async def after_receipt(store, draft, **kwargs):
            assert boundary == "receipt", "settled stop must precede receipt production"
            assert kwargs["handoff"] is handoff and kwargs["record"] is record
            receipt = await real_receipt(store, draft, **kwargs)
            case.receipts.append(receipt)
            await _arm_and_stop(case, monkeypatch)
            raise AssertionError("boundary sentinel must propagate")

        monkeypatch.setattr(TwoPassSearchOrchestrator, "_enter_validation", after_validation)
        monkeypatch.setattr(ControlledSearchReceiptStore, "record", after_receipt)
        async with asyncio.timeout(10):
            with pytest.raises(_PreservationBoundary) as stopped:
                await fixture.workflow.answer(fixture.admission.turn_id, plan)
        assert stopped.value is case.primary
        assert case.armed and case.cleanup is not None
        cleanup, slot = case.cleanup, record.status
        assert cleanup.owner.done() and not cleanup.owner.cancelled()
        assert cleanup.settlement.done()
        result = cleanup.settlement.result()
        assert result is cleanup.owner.result()
        assert type(result.error) is PermissionError
        assert str(result.error) == "search_status_pending_recovery"
        assert getattr(case.primary, "__notes__", ()) == [
            "additional search cleanup failure: PermissionError"
        ]
        assert case.factory_tasks == case.route_tasks == [cleanup.owner]
        assert case.acknowledgments == ["committed"]
        assert case.immediate_returns == [case.cursor_value]
        assert len(case.originals) == 1
        _assert_native_release(case.originals[0])
        assert slot.cursor is case.cursor and _cursor(case.owner) == case.cursor_value
        assert slot.route_removal is None
        assert slot.acknowledged_cause_generation == cleanup.acknowledged_cause_generation == 0
        assert not slot.retired and not slot.cursor.cleanup_complete
        assert slot.finish_permit is None
        # Outer finish records CLOSED before discovering Gate B is still pending.
        # The settlement above, not this coarse phase, is the completion result.
        assert record.phase == "CLOSED" and record.closing
        assert record.lease is None and record.cleanup is None
        assert case.network_calls == []
        assert provider_calls == ["bounded_local_response"]
        await _assert_strict_preserved_graph(case)
        await _assert_only_reconciliation_added(case)
```

## Exact execution selectors (assigned runtime owner only)

- [ ] Execute all four cases using the workspace's already established pytest
  invocation/environment; no new dependencies or alternate database runtime:

```text
tests/integration/search/test_search_owned_route_preservation.py::test_owned_cleanup_preserves_genuine_settled_and_terminal_routes[settled]
tests/integration/search/test_search_owned_route_preservation.py::test_owned_cleanup_preserves_genuine_settled_and_terminal_routes[answered]
tests/integration/search/test_search_owned_route_preservation.py::test_owned_cleanup_preserves_genuine_settled_and_terminal_routes[rejected-no-sources]
tests/integration/search/test_search_owned_route_preservation.py::test_owned_cleanup_preserves_genuine_settled_and_terminal_routes[rejected-bad-citation]
```

The ordinary command shape is:

```sh
pytest -q tests/integration/search/test_search_owned_route_preservation.py
```

Expected after assembly: four passes. An implementation that equates terminal
`current.context_session_id` with the admitted UUID must fail both answered and
rejected cases. A validation=true-as-unsent bug must fail settled preservation.
A missing mandatory method should fail directly; do not turn it into a skip or
fallback. A cleanup error is not accepted merely because the sentinel survives:
the exact pending-recovery result, successful owned return, committed native
outcome, full release, acknowledged preservation candidate and snapshot equality
are independently required.

- [ ] Keep existing sent regression in the owner's run set:

```text
tests/integration/search/test_search_route_persistence.py::test_turn_lifecycle_reconciles_real_in_flight_route_without_unsent_release
```

- [ ] Report actual command, pass/fail counts and any failure traceback. This
  source preparation claims no observed RED/GREEN or runtime correctness.

## Bounded self-review and limitations

The proposed code observes the genuine acknowledgement's retained candidate
before it clears; it never supplies a candidate. It checks strict accounting and
receipt proof before and after, and the complete database snapshot permits exactly
one genuine outbox row. Thus route bytes, receipt bytes, index/current/watermark,
consumed marker, budget/call/cost evidence and all other persistent rows must remain
unchanged. The cursor object itself must be retained by identity.

No finish/cause/scope mutation is allowed at the owned-return boundary. Outer
cleanup can later apply its scope and attempt finish (recording its coarse CLOSED
phase), but its actual settlement remains pending recovery
because Gate B is outside this design. The module makes no success claim for
terminal completion or real provider/network behavior: its provider leaf is the
existing bounded local response and its cleanup citation manager is real and empty.

This packet depends on the planned `slot.route_removal`, `route_removal_ack`,
`_status_ack_route_original` and attempt field spellings. The source tree inspected
during preparation did not yet contain the full assembled bridge/repository
implementation. Source-only preparation cannot establish collection/type-check
compatibility or run results; the assigned implementation/runtime owner must do so.

## Evidence-backed correction C: receipt absence and fault injection state

The first actual focused run exposed an unconditional success-only receipt
verifier in the new collector. Writer diagnostic59405 ended with one failure;
root independently read receipts.py:171 and repository._prove. _prove already
requires raw receipt presence iff current.receipt_id is non-null, and the retained
_route_receipt_proof checks exact absence again. Adopt this exact replacement in
_route_removal_capture, leaving all strict verifier and absence checks unchanged:

```python
receipt = None if current.receipt_id is None else self._receipt(uow, route, now)
```

The full first GREEN session72939 cannot count as a result: the native-exit fault
intercept asserted committed before delegating an earlier rollback, and its
recovery observer repeated that assertion before closing. This retained the test
transaction lock while fixture shutdown waited for it. Root corroborated the
actual code and authorized termination ONLY of that exact demonstrated-deadlocked
test process, with original-handle terminal confirmation before further edits.
This is not permission to kill or restart a process because of silence.

Restrict the native-exit and result-source fault intercepts to their intended
genuine committed state; delegate earlier rollback unchanged. Their tests must
still assert actual fault entry and recovery, so this cannot convert an earlier
production failure into a pass. Native recovery remains in the same cleanup task,
never fixture teardown. Preserve the incomplete run and subsequent exact reruns
in the implementation report.

