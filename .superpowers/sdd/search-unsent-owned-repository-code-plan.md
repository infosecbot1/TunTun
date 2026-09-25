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
