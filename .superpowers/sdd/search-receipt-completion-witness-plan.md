# Receipt Producer Equality Witness Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Preserve an exact, minimized, same-process receipt equality witness from genuine production through close, completion and the next adjacent admission.

**Architecture:** The existing receipt worker stages a domain-separated SHA-256 fingerprint after actual reconstruction, insertion and repository binding in its claimed original. The bridge promotes it only on that original's committed/full-exit acknowledgment, carries it through receipt-preserving mutations, and pins one completed predecessor into the next genuine start. The repository uses this witness in addition to its existing canonical/source/accounting/subject checks; it cannot manufacture authority from a SQL read.

**Tech Stack:** Existing Python 3.12 services, dataclasses, hashlib, native SQLCipher UoWs and pytest async integration fixtures; no dependency or schema addition.

## Global Constraints

- SOURCE/PLAN ONLY. This document is not an implementation release. ROOT owns every runtime command, including RED/GREEN, imports, collection, lint and formatting.
- Existing UNKNOWN73 is accepted historical evidence and remains immutable; do not rerun or redesign it.
- No Git writes, install/download/uv, network/listeners/browser, actual installed DB/auth/clock/robot/VPN, deletion or cleanup.
- No new persisted authentication, key/version/legacy/audit policy; no one-household assumption and no unbounded household map.
- Preserve actual original claim/commit/full-exit acknowledgment, actual finishing task identity, process/subject binding, original causes and all route-removal guards.
- Witnesses contain no raw answer, excerpt, receipt input, signing root, UoW, task, lease or whole old permit. They are equality evidence for this live process, not persisted receipt authentication.
- Empty-household start remains possible; adjacent A(X) -> B(X) has a pinned proof; A(X) -> B(Y) -> C(X), restart and historical rows fail closed when replacement proof is unavailable.
- Exact original affirmative rollback may retry its pinned proof. UNKNOWN/incomplete outcomes never refresh evidence or permit another admission.
- User-selected plan path overrides the writing-plans default. Only this Markdown artifact is owned by this planning task.

## Ownership and beforeimages

Worktree: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.

Implementation ownership requested by this plan, after ROOT releases the coherent integration:

- Modify `apps/core/src/tuntun_core/services/search/status_writes.py` only at the explicit anchors below.
- Modify `apps/core/src/tuntun_core/services/search/receipts.py` only inside `ControlledSearchReceiptStore.record.write`.
- Create `tests/integration/search/test_search_status_receipt_witness.py` with the complete test module below.
- ROOT separately owns repository writers, handoff/workflow shells, normal answer staging migration, and genuine same-graph adjacent/interleaved/restart replacement integration tests.

Observed SHA-256 beforeimages (recheck before implementing; do not silently rebase source edits):

```text
b20942e10acda979dbeb2190eeeb7285f1ad3c5696757c707366f45e87879242  apps/core/src/tuntun_core/services/search/status_writes.py
18890729624111d7fbf574ec10cd2760a098b210136d5919e3e361a04f77534c  apps/core/src/tuntun_core/services/search/receipts.py
748449499ee96562cb1491aae0f8bcf315c433c916c533f17132a6c15baf22ff  tests/integration/search/test_search_status_answer_shells.py
3e15c6d597b5acd933a7e81a808283adec45cc89496d68e50fd5d55cdc128c51  tests/integration/search/test_search_status_receipt_signing.py
1159b4728447d550401a0a9cad9d95b9ad66eadb664fa86d8406571032abe6c8  tests/integration/search/test_search_status_receipt_integrity.py
```

## Consumed and produced interfaces

ROOT accepted this interface checkpoint. The adapter's worker result remains primitive canonical receipt `bytes`; neither witness dataclass crosses `run_sync` as a return value.

Produced private interfaces in `status_writes.py`:

```python
def _receipt_fingerprint(canonical_receipt: bytes) -> bytes: ...

@dataclass(frozen=True, slots=True)
class _ReceiptWitness:
    issuer_id: UUID
    process_epoch: UUID
    owner_nonce: UUID
    key: SearchOperationKey
    turn_id: UUID
    context_session_id: UUID
    binding_revision: int
    sources: _SourceIds
    phase: Literal["answered", "rejected"]
    fingerprint: bytes

@dataclass(frozen=True, slots=True)
class _CompletedReceiptWitness:
    receipt: _ReceiptWitness
    cursor: _Cursor

# Members of the existing private _WorkerFacet:
def _record_inserted_receipt(
    self, permit: SearchStatusMutationPermit, transaction: UnitOfWorkProtocol,
    *, canonical_receipt: bytes,
) -> None: ...
def receipt_witness(
    self, permit: SearchStatusMutationPermit, transaction: UnitOfWorkProtocol,
) -> _ReceiptWitness: ...
def start_predecessor(
    self, permit: SearchStatusStartPermit, transaction: UnitOfWorkProtocol,
) -> _CompletedReceiptWitness | None: ...
```

The interfaces above use ellipses only as a signature inventory; complete executable implementations follow. Repository integration must call `receipt_witness` after genuine claim and before either mutation CAS, compare `_receipt_fingerprint(canonical_bytes(reopened_receipt))` using `hmac.compare_digest`, and enforce exact witness key/source/phase/turn/session against its existing current and subject checks. Replacement obtains `start_predecessor` after genuine start claim and independently proves its cursor against A's pointer, watermark, current/index, subject and retained sources, including the same fingerprint comparison. A `None` proof permits only the existing empty-current admission case.

Consumed integration shell, owned by ROOT:

```python
async def _OperationHandoff._complete_receipt(
    self, record: _Record, permit: SearchStatusMutationPermit,
) -> None: ...
```

It is awaited inline by the actual finishing task and calls the real repository completion writer. These tests call it only after genuine receipt production and actual successful `finish(record, "SUCCEEDED")`; no worker result, candidate, permit or transaction outcome is fabricated.

## Task 1: Genuine producer witness and bounded bridge lifecycle

- [ ] Verify the two production beforeimages using `shasum -a 256` and inspect any concurrent ROOT changes before applying this task.
- [ ] Apply the complete structural edits below in `status_writes.py`.

At imports after `import asyncio`, insert:

```python
import hashlib
```

After `_SourceIds` and before `SearchStatusSourceFence` (original lines 60–70), insert:

```python
_RECEIPT_WITNESS_DOMAIN = b"tuntun.search.receipt.live-equality.v1\x00"


def _receipt_fingerprint(canonical_receipt: bytes) -> bytes:
    if type(canonical_receipt) is not bytes or not 1 <= len(canonical_receipt) <= 32_768:
        raise ValueError("search_status_receipt_bytes")
    return hashlib.sha256(_RECEIPT_WITNESS_DOMAIN + canonical_receipt).digest()


@dataclass(frozen=True, slots=True)
class _ReceiptWitness:
    issuer_id: UUID
    process_epoch: UUID
    owner_nonce: UUID
    key: SearchOperationKey
    turn_id: UUID
    context_session_id: UUID
    binding_revision: int
    sources: _SourceIds
    phase: Literal["answered", "rejected"]
    fingerprint: bytes


@dataclass(frozen=True, slots=True)
class _CompletedReceiptWitness:
    receipt: _ReceiptWitness
    cursor: _Cursor
```

Forward annotations work under the existing future import. Add these exact fields at the ends of their existing dataclasses; do not change `_Cursor` or `_Candidate`, including their positional construction in route-removal guards:

```python
# SearchStatusStartPermit, after _subject (original line 89):
    _predecessor: _CompletedReceiptWitness | None

# _StatusSlot, after route_removal_ack (original line 164):
    receipt_witness: _ReceiptWitness | None = None
    completed_predecessor: _CompletedReceiptWitness | None = None

# _Attempt, after candidate (original line 204):
    receipt_witness: _ReceiptWitness | None = None
```

At `_WorkerFacet`, after `_record_candidate` and before `require_route_original` (original lines 996–1001), insert these complete methods:

```python
    def _record_inserted_receipt(
        self,
        permit: SearchStatusMutationPermit,
        transaction: UnitOfWorkProtocol,
        *,
        canonical_receipt: bytes,
    ) -> None:
        self.__bridge._record_inserted_receipt(
            permit, transaction, canonical_receipt=canonical_receipt
        )

    def receipt_witness(
        self, permit: SearchStatusMutationPermit, transaction: UnitOfWorkProtocol
    ) -> _ReceiptWitness:
        return self.__bridge._receipt_witness(permit, transaction)

    def start_predecessor(
        self, permit: SearchStatusStartPermit, transaction: UnitOfWorkProtocol
    ) -> _CompletedReceiptWitness | None:
        return self.__bridge._start_predecessor(permit, transaction)
```

Inside `_begin`, after the existing subject-preparation checks and before `start = _mint(...)` (original line 1243), insert:

```python
            previous = None if self._slot is None else self._slot.completed_predecessor
            predecessor = (
                previous
                if previous is not None and previous.cursor.key.household_id == household
                else None
            )
```

Add `_predecessor=predecessor,` immediately after `_subject=subject,` in that sole start mint. Immediately before the existing `self._slot = slot`, insert:

```python
            if self._slot is not None:
                self._slot.completed_predecessor = None
```

This consumes the old slot's adjacent proof at genuine begin, even if the new household differs. B's immutable start retains only its matching A proof through a real rollback; `_retry` is unchanged. No shared map or household restriction is introduced.

Immediately before `_ack` (original line 1658), insert these complete bridge methods:

```python
    def _record_inserted_receipt(
        self,
        permit: SearchStatusMutationPermit,
        transaction: UnitOfWorkProtocol,
        *,
        canonical_receipt: bytes,
    ) -> None:
        self._worker(permit, transaction, claiming=False)
        fingerprint = _receipt_fingerprint(canonical_receipt)
        with self._lock:
            slot = self._slot
            if slot is None:
                _reject()
            self._current(slot)
            attempt, start = slot.attempt, slot.start
            if (
                type(permit) is not SearchStatusMutationPermit
                or permit._event != "bind_receipt"
                or permit._owner_kind != "body"
                or permit._receipt_input is None
                or attempt is None
                or attempt.permit is not permit
                or not attempt.claimed
                or attempt.candidate is None
                or attempt.receipt_witness is not None
                or slot.receipt_witness is not None
                or start is None
            ):
                _reject()
            candidate = attempt.candidate
            _candidate(slot, permit, candidate)
            if (
                candidate.key is None
                or candidate.revision is None
                or candidate.phase not in {"answered", "rejected"}
                or candidate.terminal_source_kind != "receipt"
                or candidate.terminal_source_id != permit._sources.receipt_id
            ):
                _reject()
            attempt.receipt_witness = _ReceiptWitness(
                self._issuer,
                self.process_epoch,
                start._owner_nonce,
                candidate.key,
                start._turn_id,
                start._context_session_id,
                candidate.revision,
                candidate.sources,
                cast(Literal["answered", "rejected"], candidate.phase),
                fingerprint,
            )

    def _receipt_witness_locked(
        self, slot: _StatusSlot, permit: SearchStatusMutationPermit
    ) -> _ReceiptWitness:
        witness, cursor, start = slot.receipt_witness, slot.cursor, slot.start
        if (
            witness is None
            or cursor is None
            or start is None
            or witness.issuer_id != self._issuer
            or witness.process_epoch != self.process_epoch
            or witness.owner_nonce != start._owner_nonce
            or witness.owner_nonce != permit._owner_nonce
            or witness.key != cursor.key
            or witness.key != permit._key
            or witness.turn_id != start._turn_id
            or witness.turn_id != permit._turn_id
            or witness.context_session_id != start._context_session_id
            or witness.context_session_id != permit._context_session_id
            or witness.sources != cursor.sources
            or witness.sources != permit._sources
            or witness.phase != cursor.phase
            or cursor.revision != permit._expected_revision
            or witness.binding_revision > cursor.revision
            or cursor.terminal_source_kind != "receipt"
            or cursor.terminal_source_id != witness.sources.receipt_id
            or not cursor.validation_entered
            or cursor.cleanup_complete
            or type(witness.fingerprint) is not bytes
            or len(witness.fingerprint) != 32
        ):
            _reject()
        return witness

    def _receipt_witness(
        self, permit: SearchStatusMutationPermit, transaction: UnitOfWorkProtocol
    ) -> _ReceiptWitness:
        self._worker(permit, transaction, claiming=False)
        with self._lock:
            slot = self._slot
            if slot is None or type(permit) is not SearchStatusMutationPermit:
                _reject()
            self._current(slot)
            if slot.attempt is None or slot.attempt.permit is not permit:
                _reject()
            return self._receipt_witness_locked(slot, permit)

    def _start_predecessor(
        self, permit: SearchStatusStartPermit, transaction: UnitOfWorkProtocol
    ) -> _CompletedReceiptWitness | None:
        self._worker(permit, transaction, claiming=False)
        with self._lock:
            slot = self._slot
            if (
                slot is None
                or type(permit) is not SearchStatusStartPermit
                or slot.start is not permit
                or slot.attempt is None
                or slot.attempt.permit is not permit
            ):
                _reject()
            self._current(slot)
            previous = permit._predecessor
            if previous is None:
                return None
            receipt, cursor = previous.receipt, previous.cursor
            if (
                receipt.issuer_id != self._issuer
                or receipt.process_epoch != self.process_epoch
                or receipt.key != cursor.key
                or receipt.key.household_id != permit._household_id
                or receipt.sources != cursor.sources
                or receipt.phase != cursor.phase
                or receipt.binding_revision >= cursor.revision
                or cursor.terminal_source_kind != "receipt"
                or cursor.terminal_source_id != receipt.sources.receipt_id
                or not cursor.validation_entered
                or not cursor.cleanup_complete
                or type(receipt.fingerprint) is not bytes
                or len(receipt.fingerprint) != 32
            ):
                _reject()
            return previous
```

In `_ack`, after the two existing candidate assertions and immediately before `slot.cursor = _Cursor(...)` (original line 1704), insert:

```python
                    witness = slot.receipt_witness
                    if candidate.terminal_source_kind == "receipt":
                        if type(permit) is not SearchStatusMutationPermit:
                            _reject()
                        if permit._event == "bind_receipt":
                            witness = attempt.receipt_witness
                            if (
                                witness is None
                                or witness.key != candidate.key
                                or witness.binding_revision != candidate.revision
                                or witness.sources != candidate.sources
                                or witness.phase != candidate.phase
                            ):
                                _reject()
                        else:
                            witness = self._receipt_witness_locked(slot, permit)
                    elif witness is not None or attempt.receipt_witness is not None:
                        _reject()
```

Immediately after that `_Cursor(...)` construction and before `result = "committed"`, insert:

```python
                    slot.receipt_witness = witness
```

Inside `elif permit is slot.finish_permit:`, before `slot.finish_owner_ref = None`, insert:

```python
                            if witness is not None:
                                slot.completed_predecessor = _CompletedReceiptWitness(
                                    witness, slot.cursor
                                )
```

Inside `if result != "unresolved":`, after `attempt.candidate = None`, insert:

```python
                    attempt.receipt_witness = None
```

Inside the following `if slot.retired:` block, after `slot.cursor = None`, insert:

```python
                        slot.receipt_witness = None
```

UNKNOWN exits never reach this clearing branch. Rollback clears only the failed attempt's staged witness; committed receipt witness survives rollback of later close/completion originals. Retirement clears live witness and raw acknowledged permits while retaining only the completed predecessor. The pre-existing weak finishing owner, original references, start, cursor and permit clearing remain unchanged.

In `_prepare_finish`'s existing return expression (original lines 1873–1882), immediately after `and cursor.terminal_source_id is not None`, insert:

```python
                and (
                    cursor.terminal_source_kind != "receipt"
                    or slot.receipt_witness is not None
                )
```

This is an additional receipt-only readiness gate. It does not authorize nonreceipt completion or change real finish/weak owner semantics.

- [ ] Apply the genuine producer edit in `receipts.py`.

Inside `ControlledSearchReceiptStore.record.write` (original lines 1084–1105), replace the sole `return canonical_bytes(receipt)` after the real `repository.bind_receipt_in_uow(...)` call with:

```python
            payload = canonical_bytes(receipt)
            status._record_inserted_receipt(ownership, db, canonical_receipt=payload)
            return payload
```

The original `status.claim`, source-conflict check, `_rebuild_in_uow`, `_insert_receipt_in_uow` and repository bind remain in that order. The bridge never hashes a prepared expected receipt or later SQL value to establish authority. Its only production caller is this insertion worker after actual reconstruction and candidate creation; no caller-supplied witness is accepted by repository APIs.

### Task 1b: Narrow authentic pre-claim supersession classification

ROOT additionally requested this bounded bridge delta for its actual close shell. This rebases only sections 2/3's classification from `search-receipt-completion-handoff-plan-fragment.md` onto the current worker; the old fragment's constructor and resource-cleanup bodies are not selected. The private exception communicates a genuine newer cause to the shell; it does not authorize arbitrary native retries.

- [ ] Insert the complete exception immediately before `_reject` (original line 121):

```python
class _CleanupCloseSuperseded(PermissionError):
    """An authentic unclaimed close selection lost to a newer actual cause."""
```

- [ ] Replace `_SearchStatusBridge._worker` (original lines 1608–1656) with this complete current-source implementation. Keep this replacement before the newly inserted witness methods:

```python
    def _worker(
        self,
        permit: _Permit,
        transaction: UnitOfWorkProtocol,
        *,
        claiming: bool,
        candidate: _Candidate | None = None,
    ) -> None:
        if type(permit) is SearchStatusMutationPermit and permit._owner_kind == "lifecycle":
            _reject()
        # No worker handle is retained. Accessors are outside the slot lock.
        if candidate is not None:
            _candidate_values(candidate)
        outcome = _outcome(transaction)
        if outcome is None or outcome.state != "active" or outcome.exit_complete:
            _reject()
        with self._lock:
            slot = self._slot
            if slot is None or slot.retired or slot.route_removal is not None:
                _reject()
            assert slot is not None
            attempt = slot.attempt
            if (
                attempt is None
                or attempt.permit is not permit
                or attempt.original is None
                or attempt.transaction_id != outcome.transaction_id
            ):
                _reject()
            assert attempt is not None
            if attempt.revoked:
                cursor = slot.cursor
                if (
                    claiming
                    and candidate is None
                    and not attempt.claimed
                    and attempt.candidate is None
                    and type(permit) is SearchStatusMutationPermit
                    and permit._owner_kind == "cleanup"
                    and permit._event == "close_requested"
                    and type(permit._cause_generation) is int
                    and permit._causes is not None
                    and slot.closing
                    and not slot.finish_attempted
                    and slot.cause_generation > permit._cause_generation
                    and permit._causes <= slot.causes
                    and cursor is not None
                    and cursor.key == permit._key
                    and cursor.revision == permit._expected_revision
                    and cursor.sources == permit._sources
                    and not cursor.cleanup_complete
                ):
                    raise _CleanupCloseSuperseded("search_cleanup_close_superseded")
                _reject()
            if claiming:
                if attempt.claimed:
                    _reject()
                if type(permit) is SearchStatusMutationPermit and permit._owner_kind == "cleanup":
                    if (
                        permit._cause_generation != slot.cause_generation
                        or permit._causes != slot.causes
                    ):
                        _reject()
                    _cleanup_event(slot, permit._event, permit._sources)
                attempt.claimed = True
            elif not attempt.claimed:
                _reject()
            if candidate is not None:
                if attempt.candidate is not None:
                    _reject()
                _candidate(slot, permit, candidate)
                attempt.candidate = candidate
```

Actual bound original identity, transaction identity, slot identity and absence of route-removal/lifecycle ownership are checked before revocation classification. Require-claim, candidate recording, forged/equal tokens, unrelated originals and already-claimed work cannot emit the subtype. `_retry`, `_close` and every route-removal guard remain unchanged. ROOT's finite genuine cause-interleaving tests must separately prove before-bind, bound-before-claim and after-claim outcomes and ordinary native faults; the exception alone is not runtime acceptance.

## Task 2: Complete targeted genuine tests

- [ ] Create `tests/integration/search/test_search_status_receipt_witness.py` with this complete module under ROOT's test-only staging release, and record behavioral RED before production edits. Completion GREEN follows the reviewed coherent shell/repository implementation; no implementation-first exception is selected.

```python
"""Genuine producer equality witness and native completion tests.

Native SQL, actual producer permits and actual finish ownership are mandatory.
Adjacent household replacement is exercised in ROOT's coordinated integration
module; this module does not claim probe candidates as durable proof.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import subprocess
import sys
from dataclasses import fields, is_dataclass
from pathlib import Path

import pytest
from sqlalchemy.engine import Connection
from tuntun_contracts.base import canonical_bytes
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
from tuntun_core.services.search import receipts
from tuntun_core.services.search.operation_handoff import _OperationHandoff
from tuntun_core.services.search.status_writes import _WorkerFacet
from tuntun_testing.fake_clock import FakeClock

from tests.fixtures.search_capture_fault_probe import _database_roots
from tests.fixtures.search_status_owned import _cursor
from tests.integration.search.test_search_status_budget_writes import (
    _DATABASE_CUSTODY,
    _NOW,
    _database_at,
    _snapshot,
    database,
    route_clock,
)
from tests.integration.search.test_search_status_receipt_integrity import (
    _inject_one_persisted_fault,
)
from tests.integration.search.test_search_status_receipt_signing import (
    _DECISIONS,
    _MARKER,
    _draft,
    _prepare,
    _record,
    _stores,
    _validated,
)
from tests.integration.search.test_search_status_validation_transitions import _lifetime

pytest_plugins = ("tests.fixtures.budget",)
pytestmark = pytest.mark.asyncio
__all__ = ["database", "route_clock"]
_PENDING_ROOTS = []
_MODULE = "tests.integration.search.test_search_status_receipt_witness"


class _DeliveryLost(RuntimeError):
    pass


async def _prepared(database, owner, decision):
    route, sources = await _validated(database, owner)
    store, _, _, originals = _stores(database, owner)
    draft = _draft(route, owner.clock.now(), decision)
    permit, prepared = await _prepare(owner, store, draft, sources, originals)
    return store, originals, draft, permit, prepared


def _assert_minimized(witness):
    assert {field.name for field in fields(witness)} == {
        "issuer_id", "process_epoch", "owner_nonce", "key", "turn_id",
        "context_session_id", "binding_revision", "sources", "phase", "fingerprint",
    }
    assert type(witness.fingerprint) is bytes and len(witness.fingerprint) == 32
    assert _MARKER not in repr(witness)
    forbidden = {"_receipt_input", "answer", "excerpts", "root", "original", "task", "lease"}
    pending = [witness]
    while pending:
        value = pending.pop()
        if is_dataclass(value):
            assert not forbidden.intersection(field.name for field in fields(value))
            pending.extend(getattr(value, field.name) for field in fields(value))
        else:
            assert not isinstance(value, (AsyncUnitOfWork, asyncio.Task))
            if type(value) is bytes:
                assert len(value) == 32


@pytest.mark.parametrize("decision", _DECISIONS)
async def test_witness_origin_promotion_and_retention(
    database, route_clock, catalog, budget_evidence, monkeypatch, decision,
):
    async with _lifetime(database, route_clock, catalog, budget_evidence) as owner:
        store, originals, draft, permit, prepared = await _prepared(database, owner, decision)
        slot = owner.record.status
        assert slot.receipt_witness is None and slot.attempt.receipt_witness is None
        stage = _WorkerFacet._record_inserted_receipt
        ack = _OperationHandoff.status_acknowledge
        staged, promoted = [], []

        def observe_stage(facet, ownership, tx, *, canonical_receipt):
            assert ownership is permit and slot.receipt_witness is None
            assert slot.attempt.claimed and slot.attempt.candidate is not None
            raw = tx.exec_driver_sql(
                "SELECT value_json FROM runtime_settings WHERE key=?",
                (receipts.search_receipt_key_for_turn(draft.route.turn_id),),
            ).scalar_one()
            assert raw.encode() == canonical_receipt == canonical_bytes(prepared.expected_receipt)
            stage(facet, ownership, tx, canonical_receipt=canonical_receipt)
            staged.append(slot.attempt.receipt_witness)
            assert slot.receipt_witness is None

        def observe_ack(handoff, record, ownership):
            if ownership is permit:
                assert slot.receipt_witness is None
                assert originals[-1].transaction_outcome.state == "committed"
                assert originals[-1].transaction_outcome.exit_complete
            result = ack(handoff, record, ownership)
            if ownership is permit:
                promoted.append(slot.receipt_witness)
            return result

        with monkeypatch.context() as patch:
            patch.setattr(_WorkerFacet, "_record_inserted_receipt", observe_stage)
            patch.setattr(_OperationHandoff, "status_acknowledge", observe_ack)
            receipt = await _record(store, owner, draft, permit)
        witness = slot.receipt_witness
        assert staged == promoted == [witness]
        assert witness.fingerprint == hashlib.sha256(
            b"tuntun.search.receipt.live-equality.v1\x00" + canonical_bytes(receipt)
        ).digest()
        assert witness.binding_revision == permit._expected_revision + 1
        assert witness.sources == permit._sources and witness.key == permit._key
        _assert_minimized(witness)
        completion = owner.handoff.finish(owner.record, "SUCCEEDED")
        assert completion is not None and slot.receipt_witness is witness
        assert slot.acknowledged is None and completion._receipt_input is None
        await owner.handoff._complete_receipt(owner.record, completion)
        assert slot.retired and slot.cursor is slot.start is slot.finish_permit is None
        assert slot.receipt_witness is slot.acknowledged is slot.finish_owner_ref is None
        previous = slot.completed_predecessor
        assert previous.receipt is witness and previous.cursor.cleanup_complete
        assert previous.cursor.revision == witness.binding_revision + 1
        assert previous.cursor.sources == witness.sources
        _assert_minimized(previous.receipt)


@pytest.mark.parametrize("decision", _DECISIONS)
async def test_real_receipt_rollback_does_not_promote_and_exact_retry_can_produce(
    database, route_clock, catalog, budget_evidence, monkeypatch, decision,
):
    async with _lifetime(database, route_clock, catalog, budget_evidence) as owner:
        store, originals, draft, permit, prepared = await _prepared(database, owner, decision)
        before, cursor = await _snapshot(database), _cursor(owner)
        run = AsyncUnitOfWork.run_sync

        async def lose(original, callback):
            await run(original, callback)
            assert owner.record.status.attempt.receipt_witness is not None
            raise _DeliveryLost("after genuine worker")

        with monkeypatch.context() as patch:
            patch.setattr(AsyncUnitOfWork, "run_sync", lose)
            with pytest.raises(_DeliveryLost):
                await _record(store, owner, draft, permit)
        slot = owner.record.status
        assert originals[-1].transaction_outcome.state == "rolled_back"
        assert originals[-1].transaction_outcome.exit_complete
        assert slot.receipt_witness is None and slot.attempt is None
        assert _cursor(owner) == cursor and await _snapshot(database) == before
        assert owner.handoff._status_receipt_attempt(owner.record) == (permit, "rolled_back")
        receipt = await store._resume_receipt(handoff=owner.handoff, record=owner.record)
        assert canonical_bytes(receipt) == canonical_bytes(prepared.expected_receipt)
        assert slot.receipt_witness is not None


@pytest.mark.parametrize("scenario", ("unknown", "missing_hook"))
async def test_unresolved_receipt_witness_is_held_until_child_exit(tmp_path, scenario):
    root = tmp_path.resolve()
    with subprocess.Popen(
        [sys.executable, "-m", _MODULE, scenario, str(root)],
        cwd=Path(__file__).resolve().parents[3],
        env=os.environ.copy(),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    ) as child:
        try:
            stdout, stderr = child.communicate(timeout=60)
        except subprocess.TimeoutExpired:
            child.kill()
            stdout, stderr = child.communicate()
            pytest.fail(f"receipt witness child timeout\n{stdout}\n{stderr}")
        assert child.returncode == 0, f"{stdout}\n{stderr}"
    lines = [line for line in stdout.splitlines() if line.startswith("{")]
    assert len(lines) == 1
    assert json.loads(lines[0]) == {
        "scenario": scenario, "original_held": True,
        "witness_promoted": False, "finalizer_rejected": True,
    }


async def _pending_child(scenario, root):
    from tests.fixtures.budget import budget_evidence, catalog

    database_context = _database_at(root)
    database = await database_context.__aenter__()
    custody, = [item for item in _DATABASE_CUSTODY if item["factory"] is database.factory]
    engine, pool = database.engine, database.engine.pool
    factory, lease = database.factory, database.process_lease
    _PENDING_ROOTS.append((database_context, database, custody, engine, pool, factory, lease))
    _database_roots(database, custody, engine, pool, factory, lease)
    clock = FakeClock(_NOW)
    owner_context = _lifetime(
        database, clock, catalog.__wrapped__(), budget_evidence.__wrapped__(clock)
    )
    owner = await owner_context.__aenter__()
    _PENDING_ROOTS.append((owner_context, owner))
    store, originals, draft, permit, prepared = await _prepared(database, owner, _DECISIONS[0])
    _PENDING_ROOTS.append((store, originals, draft, permit, prepared))
    cursor, commit = _cursor(owner), Connection.commit

    def ambiguous(connection):
        commit(connection)
        raise _DeliveryLost("real driver commit delivery")

    with pytest.MonkeyPatch.context() as patch:
        if scenario == "unknown":
            patch.setattr(Connection, "commit", ambiguous)
        else:
            assert scenario == "missing_hook"
            # Remove the actual producer hook; never fabricate a proof.
            patch.setattr(_WorkerFacet, "_record_inserted_receipt", lambda *a, **kw: None)
        with pytest.raises(_DeliveryLost if scenario == "unknown" else PermissionError):
            await _record(store, owner, draft, permit)
    slot, original = owner.record.status, originals[-1]
    attempt = slot.attempt
    assert attempt.original is original and attempt.candidate is not None
    assert original.transaction_outcome.state == (
        "unknown" if scenario == "unknown" else "committed"
    )
    assert original.transaction_outcome.exit_complete and original.terminal_release_complete
    pending = attempt.receipt_witness
    assert (pending is not None) == (scenario == "unknown")
    assert slot.receipt_witness is None and slot.completed_predecessor is None
    assert _cursor(owner) == cursor
    if scenario == "unknown":
        assert owner.handoff.status_acknowledge(owner.record, permit) == "unresolved"
    else:
        with pytest.raises(PermissionError):
            owner.handoff.status_acknowledge(owner.record, permit)
    with pytest.raises(PermissionError):
        owner.handoff.status_retry(owner.record, permit)
    with pytest.raises(PermissionError):
        await store._resume_receipt(handoff=owner.handoff, record=owner.record)
    assert owner.handoff.finish(owner.record, "SUCCEEDED") is None
    assert slot.attempt is attempt and attempt.receipt_witness is pending
    with pytest.raises(RuntimeError) as held:
        await owner_context.__aexit__(None, None, None)
    assert held.value.args == ("search_capture_fixture_status_original_pending",)
    assert any(error is held.value for error in database.additional_cleanup_errors)
    with pytest.raises(RuntimeError) as finalizer:
        await database_context.__aexit__(None, None, None)
    assert finalizer.value is held.value
    _database_roots(database, custody, engine, pool, factory, lease)
    assert slot.attempt is attempt and attempt.original is original
    assert slot.receipt_witness is None and attempt.receipt_witness is pending
    assert not slot.retired and owner.record.lease is not None
    _PENDING_ROOTS.append((attempt, original, held.value, finalizer.value))
    # Retain original, bridge, lease, capture and database through normal exit.


@pytest.mark.parametrize("decision", _DECISIONS)
@pytest.mark.parametrize("fault", ("source_set_hmac", "result_hmac", "missing_receipt"))
async def test_completion_rejects_changed_receipt_without_repair(
    database, route_clock, catalog, budget_evidence, decision, fault,
):
    async with _lifetime(database, route_clock, catalog, budget_evidence) as owner:
        store, _, draft, permit, prepared = await _prepared(database, owner, decision)
        await _record(store, owner, draft, permit)
        witness = owner.record.status.receipt_witness
        await _inject_one_persisted_fault(database, owner, permit, prepared, fault)
        changed = await _snapshot(database)
        completion = owner.handoff.finish(owner.record, "SUCCEEDED")
        assert completion is not None
        with pytest.raises(PermissionError):
            await owner.handoff._complete_receipt(owner.record, completion)
        slot = owner.record.status
        assert not slot.retired and slot.completed_predecessor is None
        assert slot.receipt_witness is witness
        assert slot.acknowledgment == "rolled_back"
        assert await _snapshot(database) == changed


async def test_foreign_finisher_cannot_use_genuine_witness(
    database, route_clock, catalog, budget_evidence,
):
    async with _lifetime(database, route_clock, catalog, budget_evidence) as owner:
        store, _, draft, permit, _ = await _prepared(database, owner, _DECISIONS[0])
        await _record(store, owner, draft, permit)
        completion = owner.handoff.finish(owner.record, "SUCCEEDED")
        assert completion is not None
        witness, before = owner.record.status.receipt_witness, await _snapshot(database)
        with pytest.raises(PermissionError):
            await asyncio.create_task(owner.handoff._complete_receipt(owner.record, completion))
        assert owner.record.status.receipt_witness is witness
        assert await _snapshot(database) == before
        await owner.handoff._complete_receipt(owner.record, completion)
        assert owner.record.status.retired


@pytest.mark.parametrize("decision", _DECISIONS)
async def test_completion_rollback_keeps_exact_witness_for_same_finisher_retry(
    database, route_clock, catalog, budget_evidence, monkeypatch, decision,
):
    async with _lifetime(database, route_clock, catalog, budget_evidence) as owner:
        store, _, draft, receipt_permit, _ = await _prepared(database, owner, decision)
        await _record(store, owner, draft, receipt_permit)
        slot = owner.record.status
        witness, before, cursor = slot.receipt_witness, await _snapshot(database), _cursor(owner)
        completion = owner.handoff.finish(owner.record, "SUCCEEDED")
        assert completion is not None
        run = AsyncUnitOfWork.run_sync

        async def lose(original, callback):
            await run(original, callback)
            assert slot.attempt.candidate.cleanup_complete
            assert slot.receipt_witness is witness and slot.completed_predecessor is None
            raise _DeliveryLost("after actual completion CAS")

        with monkeypatch.context() as patch:
            patch.setattr(AsyncUnitOfWork, "run_sync", lose)
            with pytest.raises(_DeliveryLost):
                await owner.handoff._complete_receipt(owner.record, completion)
        assert slot.acknowledgment == "rolled_back" and slot.attempt is None
        assert slot.receipt_witness is witness and slot.completed_predecessor is None
        assert _cursor(owner) == cursor and await _snapshot(database) == before
        assert owner.record.lease is None and slot.finish_permit is completion
        owner.handoff.status_retry(owner.record, completion)
        await owner.handoff._complete_receipt(owner.record, completion)
        assert slot.retired and slot.completed_predecessor.receipt is witness


if __name__ == "__main__":
    selected, root_path = sys.argv[1:]
    assert selected in {"unknown", "missing_hook"}
    root = Path(root_path)
    assert root.is_absolute() and root.is_dir()
    asyncio.run(_pending_child(selected, root))
    print(json.dumps({
        "scenario": selected, "original_held": True,
        "witness_promoted": False, "finalizer_rejected": True,
    }))
```

- [ ] ROOT runs the dedicated module RED before production edits and GREEN after the coherent integration using its already accepted native test launcher. No separate runner, import, collection or invocation is authorized to this planning agent. Finite selectors are the six named test functions above; parametrization expands to 15 cases. Required RED includes absent witness fields, absent producer hook or absent completion behavior, not environmental setup failure. Required GREEN includes 13 ordinary cases with clean real native/session drainage plus two child cases proving intentional retained custody and normal child exit; no passing claim is made here. ROOT's exact direct pytest payload, wrapped in its accepted custody/terminal launcher, is:

```sh
.venv/bin/python -m pytest tests/integration/search/test_search_status_receipt_witness.py -q
```
- [ ] ROOT adds the complementary genuine SQL cases in its coordinated integration plan: receipt-preserving ordinary close for both outcomes; completion rollback and same-finisher retry; incomplete exit followed by actual same-original recovery; no raw witness retention at terminal close; genuine A(X)->B(X) replacement; same B start rollback with identical pinned A proof; UNKNOWN B start holding the pin; A(X)->B(Y)->C(X) replacement rejection; fresh bridge/restart and missing/wrong predecessor proof rejection. These are owned by ROOT because they require its writer/shell and real multi-turn fixture integration. Their absence blocks coherent integration acceptance even if this module is green.

## Task 3: Preserve and classify existing probe mechanics

- [ ] Inspect `tests/integration/search/test_search_status_bridge_transactions.py:247` and `:631` before interpreting new results. `_receipt_cursor` already creates a genuine receipt via signing `_validated`/`_prepare`/`_record`, and therefore gains the real producer witness without migration. `_receipt_apply_candidate` is explicitly later bridge-only close/completion; it neither reopens receipt bytes nor changes SQL cleanup state. Never describe its completed predecessor as proof of durable replacement.
- [ ] Retain these existing mechanics selectors and their exact source/SQL snapshot contracts; no skip, blanket relaxation or fabricated witness injection is proposed:

```text
test_real_finish_seals_one_completion_permit_and_acknowledgment_gates_replacement
test_receipt_preserved_and_late_close_generation_needs_own_ack
test_finish_without_all_scopes_or_cause_ack_keeps_pending
test_bounded_turnover_clears_retired_slot_and_never_revives_stale_permits
test_dead_weak_finish_owner_cannot_be_replaced_or_taken_over
test_real_finish_failure_never_seals_completion
```

The first four include probe progression; the last two exercise genuine origin plus owner/finish rejection. On current source their `bind_receipt` setup needs no fabricated-producer migration. If ROOT elects to migrate their close/completion bodies to genuine writers, the old “SQL unchanged after probe advancement” assertions must be replaced with exact real current/index revisions and retained-source assertions; that is a separate explicit semantic migration, not an automatic consequence of this witness plan. New genuine integration tests are required alongside retained mechanics. UNKNOWN73 historical bytes/counts remain untouched.

## Source-only self-review and release risks

- [ ] Confirm exact production caller count for `_record_inserted_receipt` is one, after reconstruction/insert/bind; no SQL read, test helper, bridge candidate or repository method can mint it as part of production flow.
- [ ] Confirm field/type consistency: source IDs and terminal phase live in `_ReceiptWitness`; advancing current revision lives in `_Cursor`; immutable binding revision never advances; predecessor holds the final completed cursor. No `_Cursor`/`_Candidate` return-boundary or route guard reshaping is proposed.
- [ ] Confirm promotion happens only inside existing committed/exit-complete branch; all unresolved outcomes retain their pending original and pending proof; every affirmative resolution clears the attempt's staged proof.
- [ ] Confirm normal close and completion compare real receipt bytes in ROOT's repository before mutation. The bridge alone cannot prove a later SQL receipt is unchanged.
- [ ] Confirm genuine `_begin` captures and consumes exactly one adjacent proof, same-start rollback preserves it, different-household begin discards it, and no restart fallback reconstructs it.
- [ ] Confirm ROOT's complementary test plan supplies every missing close/replacement/rollback/UNKNOWN/dead-owner/source field matrix; this artifact alone is not full integration acceptance.

Source review found no need for a new module, schema, persistent signing input or changes to existing native ownership/route-removal guards. The main integration risk is treating a private worker proof accessor as complete verification: the repository still must compare actual reopened complete canonical receipt bytes and validate all existing route/accounting/subject/current/index facts before either CAS. Trusted in-process code can misuse private internals; this mechanism does not claim resistance to arbitrary trusted-process mutation. Its security boundary is genuine production origin and retained equality, with tests intentionally removing behavior only to verify fail-closed handling.
