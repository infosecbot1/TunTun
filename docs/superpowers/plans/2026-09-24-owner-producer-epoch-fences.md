# Owner producer epoch fences Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans. ROOT alone edits Python and executes runtime; source-only subagents review independently.

**Goal:** Stop ordinary login-options and owner local-presence producers started before retirement from persisting afterward, while allowing genuine fresh work and unchanged adult presence.

**Architecture:** Capture the exact stored recovery epoch with owner scope before out-of-writer cryptography and compare inside the final writer before writes or quota cleanup. A neutral service helper reads existing exact composite-key metadata, joined to current owner, and never creates it. Presence uses None only for verified active adult scope.

**Tech Stack:** Existing Python3.12 venv, SQLCipher/SQLAlchemy, pytest, Ruff, strict mypy.

## Global Constraints
- Existing isolated feat/live-cloud-production-composition worktree; ROOT-only Python/runtime. No Git writes, installs, network, installed DB/credentials/native auth/listeners/VPN/robot.
- User preapproved minor design decisions and requested fastest parallel progress. This implements already-adopted retirement-design268–280/task-seams245–253; no new major policy or repeated approval gate.
- Runtime process group180s, minimum512MiB scratch, max2 ROOT groups, unique private tmp, no bytecode/cache. Native fixtures retain accepted custody, explicit task settlement and full release; no manual cleanup.
- Prefer generation capture over holding writers through signing; row tombstones alone cannot deny a producer creating a new row after the sweep.
- Ordinary login remains subject-null/sessionless. No new normal-login qualification claim.
- Presence fence starts before signing, not before its caller's native observation. Recovery recorder still must validate its frozen run generation and binding later.

## Task1: Real producer races and strict metadata reader

Review amendment: presence positive controls must consume the genuine persisted
receipt inside a fully released, rolled-back original and assert the whole durable
snapshot is unchanged. Signature verification alone does not prove persistence.
Missing-epoch login must permit exactly one existing rate-limit admission, not
exclude that entire table from snapshot comparison.

Runtime amendment: compare all four captured owner fields explicitly. The async
worker transfers frozen records into a sealed owned class, so dataclass equality
against a new _CurrentOwner rejects valid same-field records. Native attempt
e83a33 exposed this in setup; actual boundary unit regression a725b9 reproduces
the positive-path and epoch-error masking failures. Worker transfer stays intact.
The three additional existing-consumer final-writer races are specified in
.superpowers/sdd/owner-producer-consumer-races-source-plan.md (source-only).

Behavioral RED obtained before production edits: both real recovery races failed
with missing denial (0e8fd9); both missing-epoch cases likewise failed (a4616e).

- [ ] Create tests/integration/storage/test_owner_producer_epoch_fences.py with complete module below; run its login/presence race pair before production edits. Expected2 missing-denial failures after genuine finish. Adult baseline remains a compatibility control. Two missing-epoch cases must deny before signing/options generation, permitting only pre-existing login rate admission.
```python
from __future__ import annotations

import asyncio
import hashlib
from contextlib import asynccontextmanager
from uuid import uuid4

import pytest
from tuntun_core.api.auth_dtos import PasskeyOptionsRequest
from tuntun_core.services.auth import owner_passkeys
from tuntun_core.services.auth.local_presence import LocalConsoleObservation

from tests.fixtures.owner_lockout_custody import owner_original
from tests.owner_lockout_support import (
    _canonical_await,
    _canonical_options_challenge,
    _canonical_sql,
    _settle_worker,
    _tracked_worker,
)

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = pytest.mark.asyncio


def _producer(case, producer):
    if producer == "login":
        service = case.old_canonical.service
        return service, lambda: service.create_passkey_options(PasskeyOptionsRequest())
    service = case.services.local_presence
    binding = case.old_local.presence.binding
    if producer == "adult":
        assert case.preserved_rows is not None
        binding = binding.model_copy(update={
            "subject_id": case.preserved_rows.adult_id,
            "proposal_id": uuid4(),
            "idempotency_key": uuid4(),
        })
    console = LocalConsoleObservation(True, False, False, True, "synthetic-epoch-fence")
    return service, lambda: service.issue(console, binding)


def _observe_crypto(patch, service, producer, generated):
    target = service._verifier if producer == "login" else service._authority
    method = "authentication_options" if producer == "login" else "sign"
    real = getattr(target, method)

    def observe(*args, **kwargs):
        result = real(*args, **kwargs)
        generated.append(result)
        return result

    patch.setattr(target, method, observe)


async def _assert_product(case, producer, result):
    if producer != "login":
        assert await _canonical_await(
            case.factory, case.services.local_presence.verify(result, result.binding)
        ) == result
        return
    digest = hashlib.sha256(_canonical_options_challenge(result)).digest()

    async def inspect():
        async with owner_original(case.factory) as original:
            record = await original.webauthn_challenges.find_open_by_challenge_hash_in_uow(
                "login", digest, now=case.clock.now()
            )
            assert record.subject_id is None and record.admin_session_id is None
            assert record.session_version is None and record.consumed_at is None
            assert record.capability == "owner_admin"
            case.old_canonical.service._require_challenge_integrity(record)
            await original.rollback()
        assert original.transaction_outcome.state == "rolled_back"
        assert original.transaction_outcome.exit_complete and original.terminal_release_complete

    await _canonical_await(case.factory, inspect())


@pytest.mark.parametrize(
    ("producer", "lockout_case"),
    [("login", "pending_action"), ("presence", "pending_action"), ("adult", "preservation")],
    indirect=["lockout_case"],
)
async def test_producer_cannot_recreate_old_owner_authority_after_retirement(
    lockout_case, monkeypatch, producer
):
    case = lockout_case
    service, produce = _producer(case, producer)
    generated, originals, reserve_calls = [], [], []
    entered, release = asyncio.Event(), asyncio.Event()
    real_make = type(case.factory).__call__
    real_reserve = owner_passkeys._reserve_webauthn_challenge_slot
    worker = None

    @asynccontextmanager
    async def delayed_writer():
        entered.set()
        await asyncio.wait_for(release.wait(), 10)
        async with real_make(case.factory) as original:
            originals.append(original)
            yield original

    def make_after_crypto(factory):
        if factory is case.factory and asyncio.current_task() is worker and generated:
            return delayed_writer()
        return real_make(factory)

    def reserve(*args, **kwargs):
        reserve_calls.append(kwargs)
        return real_reserve(*args, **kwargs)

    with monkeypatch.context() as patch:
        _observe_crypto(patch, service, producer, generated)
        patch.setattr(type(case.factory), "__call__", make_after_crypto)
        patch.setattr(owner_passkeys, "_reserve_webauthn_challenge_slot", reserve)
        worker = _tracked_worker(case.factory, produce())
        primary = None
        try:
            await asyncio.wait_for(entered.wait(), 10)
            assert len(generated) == 1 and originals == []
            replacement = await _canonical_await(
                case.factory, case.committer.finish(case.run_id, case.proof)
            )
            assert replacement.state == "replacement_committed"
            assert await case.canonical_counts() == (1, 1, 2)
            before = await case.snapshot()
            release.set()
            if producer == "adult":
                result = await asyncio.wait_for(asyncio.shield(worker), 10)
                assert result.subject_id == case.preserved_rows.adult_id
            else:
                with pytest.raises(
                    PermissionError, match="^owner_lockout_recovery_generation_changed$"
                ):
                    await asyncio.wait_for(asyncio.shield(worker), 10)
                assert await case.snapshot() == before
                assert reserve_calls == []
            assert len(originals) == 1 and originals[0].terminal_release_complete
            assert originals[0].transaction_outcome.exit_complete
            assert originals[0].transaction_outcome.state == (
                "committed" if producer == "adult" else "rolled_back"
            )
        except BaseException as error:
            primary = error
            raise
        finally:
            await _settle_worker(case.factory, worker, release, primary)

    # Genuine new work after recovery must remain usable; no old authority is restored.
    current = result if producer == "adult" else await _canonical_await(case.factory, produce())
    await _assert_product(case, producer, current)
    assert await case.canonical_counts() == (1, 1, 2)


@pytest.mark.parametrize("producer", ["login", "presence"])
async def test_owner_producer_requires_existing_epoch_before_crypto(
    lockout_case, monkeypatch, producer
):
    case = lockout_case
    service, produce = _producer(case, producer)
    binding = case.old_local.presence.binding
    assert await _canonical_await(
        case.factory,
        _canonical_sql(
            case.factory,
            lambda tx: tx.exec_driver_sql(
                "DELETE FROM owner_admin_recovery_epochs WHERE household_id=? AND owner_subject_id=?",
                (str(binding.household_id), str(binding.subject_id)),
            ).rowcount,
            commit=True,
        ),
    ) == 1
    before = dict(await case.snapshot())
    generated = []
    with monkeypatch.context() as patch:
        _observe_crypto(patch, service, producer, generated)
        with pytest.raises(PermissionError, match="^owner_lockout_epoch_invalid$"):
            await _canonical_await(case.factory, produce())
    assert generated == []
    after = dict(await case.snapshot())
    # Login's pre-existing, separately committed admission remains legitimate.
    if producer == "login":
        before.pop("webauthn_rate_limits")
        after.pop("webauthn_rate_limits")
    assert after == before

```
- [ ] Create tests/unit/auth/test_owner_recovery_epoch.py:
```python
from __future__ import annotations

from uuid import UUID

import pytest
from tuntun_core.services.auth.owner_recovery_epoch import read_current_owner_recovery_epoch_in_tx


class _EpochTx:
    def __init__(self, row):
        self.row = row
        self.calls = []

    def exec_driver_sql(self, statement, parameters):
        assert statement.startswith("SELECT ")
        self.calls.append((statement, parameters))
        return self

    def fetchone(self):
        return self.row


@pytest.mark.parametrize("epoch", [1, 9223372036854775807])
def test_epoch_reader_preserves_exact_sql_integer_and_composite_scope(epoch):
    tx = _EpochTx((epoch,))
    household, owner = UUID(int=1), UUID(int=2)
    assert read_current_owner_recovery_epoch_in_tx(
        tx, household_id=household, subject_id=owner
    ) == epoch
    assert len(tx.calls) == 1
    statement, parameters = tx.calls[0]
    assert parameters == (str(household), str(owner))
    assert "owner.subject_id=epoch.owner_subject_id" in statement
    assert "epoch.household_id=? AND epoch.owner_subject_id=?" in statement


@pytest.mark.parametrize("row", [None, (), (1, 2), (True,), (False,), (0,), (-1,),
                                  (1.0,), ("1",), (9223372036854775808,)])
def test_epoch_reader_rejects_missing_or_nonexact_metadata(row):
    with pytest.raises(PermissionError, match="^owner_lockout_epoch_invalid$"):
        read_current_owner_recovery_epoch_in_tx(
            _EpochTx(row), household_id=UUID(int=1), subject_id=UUID(int=2)
        )


@pytest.mark.parametrize("field", ["household_id", "subject_id"])
def test_epoch_reader_rejects_nonexact_identity_without_query(field):
    tx = _EpochTx((1,))
    identity = {"household_id": UUID(int=1), "subject_id": UUID(int=2)}
    identity[field] = str(identity[field])
    with pytest.raises(TypeError, match="^owner_lockout_exact_identity_required$"):
        read_current_owner_recovery_epoch_in_tx(tx, **identity)
    assert tx.calls == []

```
- [ ] After native behavioral RED, create apps/core/src/tuntun_core/services/auth/owner_recovery_epoch.py:
```python
from __future__ import annotations

from uuid import UUID

from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol


def read_current_owner_recovery_epoch_in_tx(
    tx: UnitOfWorkProtocol, *, household_id: UUID, subject_id: UUID
) -> int:
    """Read existing owner metadata; never initialize a missing recovery epoch."""
    if type(household_id) is not UUID or type(subject_id) is not UUID:
        raise TypeError("owner_lockout_exact_identity_required")
    row = tx.exec_driver_sql(
        "SELECT epoch.owner_admin_recovery_generation "
        "FROM owner_admin_recovery_epochs AS epoch "
        "JOIN current_owner_authority AS owner "
        "ON owner.household_id=epoch.household_id AND owner.subject_id=epoch.owner_subject_id "
        "WHERE epoch.household_id=? AND epoch.owner_subject_id=?",
        (str(household_id), str(subject_id)),
    ).fetchone()
    if (
        row is None
        or len(row) != 1
        or type(row[0]) is not int
        or not 1 <= row[0] <= 9223372036854775807
    ):
        raise PermissionError("owner_lockout_epoch_invalid")
    return row[0]

```
- [ ] In owner_passkeys.py import read_current_owner_recovery_epoch_in_tx. Change initial line to `owner, recovery_generation = await self._load_single_current_owner(now)`. Replace that sole-caller method:
```python
    async def _load_single_current_owner(
        self, now: datetime
    ) -> tuple[_CurrentOwner, int]:
        def read(tx: UnitOfWorkProtocol) -> tuple[_CurrentOwner, int]:
            owner = _single_current_owner(tx, now)
            generation = read_current_owner_recovery_epoch_in_tx(
                tx, household_id=owner.household_id, subject_id=owner.subject_id
            )
            return owner, generation

        async with self._uow_factory() as uow:
            captured = cast(tuple[_CurrentOwner, int], await uow.run_sync(read))
            await uow.commit()
            return captured

```
Add this synchronous validator before _single_current_owner:
```python
def _require_login_options_authority(
    tx: UnitOfWorkProtocol,
    *,
    owner: _CurrentOwner,
    recovery_generation: int,
    now: datetime,
) -> None:
    current_owner = _single_current_owner(tx, now)
    if (
        current_owner.household_id != owner.household_id
        or current_owner.subject_id != owner.subject_id
        or current_owner.owner_generation != owner.owner_generation
        or current_owner.profile_version != owner.profile_version
    ):
        raise PermissionError("current_owner_authority_required")
    current = read_current_owner_recovery_epoch_in_tx(
        tx, household_id=owner.household_id, subject_id=owner.subject_id
    )
    if current != recovery_generation:
        raise PermissionError("owner_lockout_recovery_generation_changed")

```
At login-options' final async-with, BEFORE existing reserve call, insert:
```python
            writer_now = _aware_now(self._clock)
            await uow.run_sync(
                lambda tx: _require_login_options_authority(
                    tx, owner=owner, recovery_generation=recovery_generation, now=writer_now
                )
            )
```
Pass writer_now to its existing quota reservation (all other quota callers unchanged).

- [ ] In local_presence.py import same neutral helper. Immediately after validated issue clock and BEFORE nonce/sign:
```python
        async with self._uow_factory() as uow:
            recovery_generation = await uow.run_sync(
                lambda tx: _local_presence_recovery_generation(
                    tx,
                    household_id=binding.household_id,
                    subject_id=cast(UUID, binding.subject_id),
                )
            )
            await uow.rollback()

```
Forward required keyword `expected_recovery_generation=recovery_generation` to the existing _insert_presence_receipt call. Add required `expected_recovery_generation: int | None` to its signature. Replace initial subject-only check with:
```python
    current_generation = _local_presence_recovery_generation(
        tx, household_id=receipt.household_id, subject_id=receipt.subject_id
    )
    if current_generation != expected_recovery_generation:
        raise PermissionError("owner_lockout_recovery_generation_changed")
```
Add this helper:
```python
def _local_presence_recovery_generation(
    tx: UnitOfWorkProtocol, *, household_id: UUID, subject_id: UUID
) -> int | None:
    profile_class = _require_current_local_presence_subject(
        tx, household_id=household_id, subject_id=subject_id
    )
    if profile_class == "adult":
        return None
    return read_current_owner_recovery_epoch_in_tx(
        tx, household_id=household_id, subject_id=subject_id
    )

```
Existing _require_current_local_presence_subject returns str now, preserving active/revoked validation. Replace its last condition with:
```python
    profile_class = str(row["profile_class"])
    if profile_class not in {"owner", "adult"}:
        raise PermissionError("adult_local_presence_required")
    return profile_class
```

## Task2: Fixture compatibility, GREEN and review

- [ ] Explicitly seed metadata after current_owner_authority insertion (same transaction) in four raw fixtures:
tests/integration/storage/test_production_owner_passkeys.py:_seed_owner_and_passkey IDs household_id/subject_id;
tests/security/test_local_presence.py:_seed_owner and tests/security/test_recovery.py:_seed_owner IDs _HOUSEHOLD_ID/_OWNER_ID;
tests/integration/storage/test_owner_recovery_runtime.py:seed_owner IDs HOUSEHOLD_ID/OWNER_ID.
For each substitute those identifiers in:
```python
        connection.exec_driver_sql(
            "INSERT INTO owner_admin_recovery_epochs "
            "(household_id,owner_subject_id,owner_admin_recovery_generation) VALUES (?,?,1)",
            (str(household_id), str(subject_id)),
        )
```
No production default. Do NOT add to lockout_case: its real credential insertion already initializes exact metadata.

- [ ] Execute native5 cases in groups at most3 using existing process guard and fresh mktemp basetemp. Execute unit reader14 and affected pure local-console/presence units, plus existing canonical assertion/registration/KDF denial tests through qualified custody. Do not run unqualified broad historical native fixtures.
Commands use `.venv/bin/python -B -m pytest -q --tb=short -p no:cacheprovider --basetemp=<fresh>/pytest <exact test paths>` under existing boundedBase180s/512MiB launcher.
- [ ] Run `.venv/bin/python -B -m mypy --strict --cache-dir=<fresh>/mypy` on three production files; Ruff check/format and read-only diff check. Have independent source reviewer inspect final implementation, native seam/custody, adult/missing-epoch/strict-boundary controls.
- [ ] Record precise RED/GREEN, current hashes, remaining Task4 boundaries and no installed/home claims in ROOT report/handoff. No commit step under standing constraint.

Self-review: both actual writer paths and normal/adult controls are represented; private captured epoch argument has no default; no public record, wire format, credential generation or subject generation changes. Exact SQL64 integer range is intentionally not canonical JSON's smaller MAX_GENERATION. Missing metadata cannot become a default owner or adult generation. Worktree isolation exists and current-runtime baseline is authoritative from preceding verified increment; no setup/install or broad stale-native run.

## Execution result

Tasks1–2 completed with the runtime/review amendments above. Current native8
passed across bounded2/3/3 groups; existing post-retirement controls3 passed.
Final affected units117 passed; strict mypy3 production files and scoped Ruff/
format passed. The first all5 native attempt failed in fixture setup on
cross-worker dataclass equality, then the explicit-field fix passed both its
actual-boundary regression6 and all native cases. No production/worker boundary
weakening or failed-scratch cleanup. Detailed evidence and remaining scope are in
.superpowers/sdd/producer-epoch-root-verification.md.
