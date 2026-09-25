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
