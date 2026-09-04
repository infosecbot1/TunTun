from __future__ import annotations

import os
from collections.abc import AsyncIterator, Iterator
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Literal, cast
from uuid import UUID

import pytest
import pytest_asyncio
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine
from tuntun_contracts.privacy import PrivacyActivation
from tuntun_contracts.reachy import SafetyReceipt
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.adapters.sqlcipher.privacy_post_response_job_repository import (
    PrivacyJobCollision,
    PrivacyJobCorrupt,
    PrivacyJobLeaseLost,
    PrivacyPostResponseJobRepository,
)
from tuntun_core.services.privacy import post_response_jobs as post_response_job_records
from tuntun_core.services.privacy.component_reconciliation import (
    ACK_NAMES,
    PrivacyAckName,
    PrivacyComponentAckPort,
    PrivacyComponentAckReceipt,
    PrivacyComponentAckRequest,
    PrivacyComponentAckSet,
    PrivacyComponentReconciler,
    ReachyPrivacyAckAdapter,
    privacy_component_idempotency_key,
)
from tuntun_core.services.privacy.post_response_jobs import (
    PrivacyPostResponseJobDraft,
)

NOW = datetime(2026, 8, 27, 1, 2, 3, 4, tzinfo=UTC)
LATER = NOW + timedelta(seconds=10)


@dataclass(frozen=True, slots=True)
class PrivacyDatabase:
    engine: Engine
    factory: AsyncUnitOfWorkFactory
    repository: PrivacyPostResponseJobRepository
    path: Path


class _ReachyStopAll:
    def __init__(self, receipt: object) -> None:
        self.receipt = receipt
        self.turn_ids: list[UUID | None] = []

    async def stop_all(self, turn_id: UUID | None) -> object:
        self.turn_ids.append(turn_id)
        return self.receipt


class _AckPort:
    async def acknowledge_privacy_component(
        self,
        request: PrivacyComponentAckRequest,
    ) -> PrivacyComponentAckReceipt:
        return PrivacyComponentAckReceipt(
            job_id=request.job_id,
            component_code=request.component_code,
            authority_generation=request.authority_generation,
            idempotency_key=request.idempotency_key,
            downstream_receipt_id=UUID(int=70_000 + ACK_NAMES.index(request.component_code)),
        )


class _DuplicateAckPorts:
    def __init__(self, port: PrivacyComponentAckPort) -> None:
        self._port = port

    def __iter__(self) -> Iterator[str]:
        return iter(("reachy", "reachy", *ACK_NAMES[1:]))

    def __len__(self) -> int:
        return len(ACK_NAMES) + 1

    def __getitem__(self, key: str) -> PrivacyComponentAckPort:
        return self._port


def _private_path(tmp_path: Path, name: str) -> Path:
    root = Path(os.path.realpath(tmp_path)) / "private"
    root.mkdir(mode=0o700, exist_ok=True)
    root.chmod(0o700)
    return root / name


@pytest_asyncio.fixture
async def privacy_database(tmp_path: Path) -> AsyncIterator[PrivacyDatabase]:
    path = _private_path(tmp_path, "privacy-jobs.db")
    key = bytes(range(32))
    config = Config("apps/core/alembic.ini")
    config.attributes["sqlcipher_path"] = path
    config.attributes["sqlcipher_key"] = key
    command.upgrade(config, "head")
    engine = create_sqlcipher_engine(path, key)
    factory = AsyncUnitOfWorkFactory(engine)
    try:
        yield PrivacyDatabase(
            engine=engine,
            factory=factory,
            repository=PrivacyPostResponseJobRepository(factory),
            path=path,
        )
    finally:
        await factory.aclose()
        engine.dispose()
        for candidate in (path, Path(f"{path}-wal"), Path(f"{path}-shm")):
            candidate.unlink(missing_ok=True)


def _activation(
    index: int,
    *,
    source: Literal["edge_keyword", "physical_input", "owner_console", "watchdog"] = (
        "owner_console"
    ),
) -> PrivacyActivation:
    return PrivacyActivation(
        source=source,
        turn_id=UUID(int=20_000 + index),
    )


def _draft(
    index: int,
    *,
    job_id: UUID | None = None,
    activation_receipt_id: UUID | None = None,
    activation: PrivacyActivation | None = None,
    missing_ack_codes: tuple[PrivacyAckName, ...] = ("reachy", "tts"),
    created_at: datetime | None = None,
    authority_generation: int = 7,
) -> PrivacyPostResponseJobDraft:
    return PrivacyPostResponseJobDraft(
        job_id=job_id or UUID(int=10_000 + index),
        activation_receipt_id=activation_receipt_id or UUID(int=11_000 + index),
        authority_generation=authority_generation,
        activation=activation or _activation(index),
        receipt_state="degraded_local_blocked",
        local_authority_closed=True,
        edge_acknowledged=False,
        missing_ack_codes=missing_ack_codes,
        recovery_state="queued_job",
        created_at=created_at or NOW + timedelta(microseconds=index),
    )


def _component_receipt(
    draft: PrivacyPostResponseJobDraft,
    component_code: PrivacyAckName,
    *,
    idempotency_key: str | None = None,
    downstream_receipt_id: UUID | object | None = None,
) -> PrivacyComponentAckReceipt:
    return PrivacyComponentAckReceipt(
        job_id=draft.job_id,
        component_code=component_code,
        authority_generation=draft.authority_generation,
        idempotency_key=idempotency_key
        or privacy_component_idempotency_key(draft.job_id, component_code),
        downstream_receipt_id=downstream_receipt_id or UUID(int=30_000 + len(component_code)),
    )


def _effect_receipt(effect_name: str) -> UUID:
    return {
        "transport": UUID(int=40_001),
        "budget": UUID(int=40_002),
        "audit": UUID(int=40_003),
    }[effect_name]


def _effect_completion(
    draft: PrivacyPostResponseJobDraft,
    effect_name: str,
    *,
    idempotency_key: str | None = None,
    downstream_receipt_id: UUID | None = None,
) -> object:
    receipt_type = getattr(post_response_job_records, "PrivacyPostResponseEffectReceipt", None)
    key_factory = getattr(post_response_job_records, "privacy_effect_idempotency_key", None)
    assert receipt_type is not None
    assert key_factory is not None
    return receipt_type(
        job_id=draft.job_id,
        effect_name=effect_name,
        authority_generation=draft.authority_generation,
        idempotency_key=idempotency_key or key_factory(draft.job_id, effect_name),
        downstream_receipt_id=downstream_receipt_id or _effect_receipt(effect_name),
    )


def _raw_job_values(index: int, **overrides: object) -> dict[str, object]:
    draft = _draft(index)
    values: dict[str, object] = {
        "id": str(draft.job_id),
        "activation_receipt_id": str(draft.activation_receipt_id),
        "authority_generation": draft.authority_generation,
        "source_code": draft.activation.source,
        "turn_id": str(draft.activation.turn_id),
        "receipt_state": draft.receipt_state,
        "local_authority_closed": 1,
        "edge_acknowledged": 0,
        "missing_ack_codes": '["reachy","tts"]',
        "state": "pending",
        "lease_owner": None,
        "lease_fence": 0,
        "lease_heartbeat_at": None,
        "leased_until": None,
        "attempt_count": 0,
        "transport_reconciled": 0,
        "transport_receipt_id": None,
        "budget_reconciled": 0,
        "budget_receipt_id": None,
        "audit_appended": 0,
        "audit_receipt_id": None,
        "recovery_state": "queued_job",
        "created_at": "2026-08-27T01:02:03.000004Z",
        "completed_at": None,
        "last_error": None,
    }
    values.update(overrides)
    return values


def _insert_raw_job(engine: Engine, values: dict[str, object]) -> None:
    statement = """
        INSERT INTO privacy_post_response_jobs
        (id,activation_receipt_id,authority_generation,source_code,turn_id,
         receipt_state,local_authority_closed,edge_acknowledged,missing_ack_codes,state,
         lease_owner,lease_fence,lease_heartbeat_at,leased_until,attempt_count,
         transport_reconciled,transport_receipt_id,budget_reconciled,budget_receipt_id,
         audit_appended,audit_receipt_id,recovery_state,created_at,completed_at,last_error)
        VALUES
        (:id,:activation_receipt_id,:authority_generation,:source_code,:turn_id,
         :receipt_state,:local_authority_closed,:edge_acknowledged,:missing_ack_codes,:state,
         :lease_owner,:lease_fence,:lease_heartbeat_at,:leased_until,:attempt_count,
         :transport_reconciled,:transport_receipt_id,:budget_reconciled,:budget_receipt_id,
         :audit_appended,:audit_receipt_id,:recovery_state,:created_at,:completed_at,:last_error)
        """
    with engine.begin() as connection:
        connection.exec_driver_sql(statement, values)


def _insert_raw_component(
    engine: Engine,
    *,
    job_id: UUID | str,
    component_code: PrivacyAckName,
    idempotency_key: str,
) -> None:
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO privacy_post_response_component_jobs "
            "(privacy_job_id,component_code,idempotency_key,state,downstream_receipt_id,"
            "completed_at,last_error) VALUES (?,?,?,'pending',NULL,NULL,NULL)",
            (str(job_id), component_code, idempotency_key),
        )


def _tamper_component_key(
    engine: Engine,
    job_id: UUID,
    component_code: PrivacyAckName,
    idempotency_key: str,
) -> None:
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE privacy_post_response_component_jobs "
            "SET idempotency_key=? WHERE privacy_job_id=? AND component_code=?",
            (idempotency_key, str(job_id), component_code),
        )


def _job_row(engine: Engine, job_id: UUID | str) -> dict[str, object]:
    with engine.connect() as connection:
        row = connection.exec_driver_sql(
            "SELECT * FROM privacy_post_response_jobs WHERE id=?",
            (str(job_id),),
        ).fetchone()
    assert row is not None
    return dict(row._mapping)


def _table_count(engine: Engine, table: str) -> int:
    with engine.connect() as connection:
        return int(connection.exec_driver_sql(f"SELECT count(*) FROM {table}").scalar_one())


@pytest.mark.asyncio
async def test_component_ack_authority_uses_exact_names_keys_and_reachy_receipts() -> None:
    assert ACK_NAMES == (
        "reachy",
        "stt",
        "llm",
        "tts",
        "outputs",
        "graph",
        "ephemeral",
        "identity_buffers",
        "admin_cache",
    )
    job_id = UUID(int=1)
    turn_id = UUID(int=2)
    request = PrivacyComponentAckRequest.for_job(
        job_id,
        "reachy",
        authority_generation=9,
        turn_id=turn_id,
    )

    assert request.idempotency_key == f"privacy-job:{job_id}:component:reachy"
    assert PrivacyComponentAckSet.from_missing(("tts", "reachy")).codes == ("reachy", "tts")
    with pytest.raises(ValueError, match="privacy_ack_component_unknown"):
        PrivacyComponentAckSet.from_missing(cast(tuple[PrivacyAckName, ...], ("reachy", "network")))
    with pytest.raises(ValueError, match="privacy_ack_component_duplicate"):
        PrivacyComponentAckSet.from_missing(("reachy", "reachy"))

    ports = {code: _AckPort() for code in ACK_NAMES}
    reconciler = PrivacyComponentReconciler(ports)
    assert set(reconciler.registered_ack_names) == set(ACK_NAMES)
    with pytest.raises(ValueError, match="privacy_component_ack_ports_missing"):
        PrivacyComponentReconciler({code: _AckPort() for code in ACK_NAMES[:-1]})
    with pytest.raises(ValueError, match="privacy_component_ack_ports_unknown"):
        PrivacyComponentReconciler(
            cast(dict[PrivacyAckName, PrivacyComponentAckPort], ports | {"network": _AckPort()})
        )
    with pytest.raises(ValueError, match="privacy_component_ack_ports_duplicate"):
        PrivacyComponentReconciler(
            cast(dict[PrivacyAckName, PrivacyComponentAckPort], _DuplicateAckPorts(_AckPort()))
        )

    safety = SafetyReceipt(
        turn_id=turn_id,
        playback_stopped=True,
        motion_stopped=True,
        buffers_cleared=True,
    )
    reachy = _ReachyStopAll(safety)
    receipt = await ReachyPrivacyAckAdapter(reachy).acknowledge_privacy_component(request)

    assert reachy.turn_ids == [turn_id]
    assert receipt.component_code == "reachy"
    assert receipt.job_id == job_id
    assert receipt.authority_generation == 9
    assert receipt.idempotency_key == request.idempotency_key
    assert receipt.reachy_safety_receipt is safety

    with pytest.raises(RuntimeError, match="reachy_safety_receipt_contract_mismatch"):
        await ReachyPrivacyAckAdapter(_ReachyStopAll(object())).acknowledge_privacy_component(
            request
        )
    incomplete = safety.model_copy(update={"motion_stopped": False})
    with pytest.raises(RuntimeError, match="reachy_safety_receipt_incomplete"):
        await ReachyPrivacyAckAdapter(_ReachyStopAll(incomplete)).acknowledge_privacy_component(
            request
        )


@pytest.mark.asyncio
async def test_insert_once_loads_content_minimized_parent_and_components_idempotently(
    privacy_database: PrivacyDatabase,
) -> None:
    draft = _draft(1, missing_ack_codes=ACK_NAMES)

    inserted = await privacy_database.repository.insert_once(draft)
    loaded = await privacy_database.repository.load(draft.job_id)
    loaded_by_receipt = await privacy_database.repository.load_by_receipt(
        draft.activation_receipt_id
    )
    duplicate = await privacy_database.repository.insert_once(draft)
    claim = await privacy_database.repository.claim_next(NOW)
    assert claim is not None
    pending_components = await privacy_database.repository.pending_components(claim, NOW)

    assert inserted == loaded == loaded_by_receipt == duplicate
    assert inserted.activation is draft.activation
    assert inserted.job_id == draft.job_id
    assert inserted.activation_receipt_id == draft.activation_receipt_id
    assert inserted.missing_ack_codes == ACK_NAMES
    assert inserted.state == "pending"
    assert inserted.lease_owner is None
    assert inserted.lease_fence == 0
    assert inserted.attempt_count == 0
    assert inserted.created_at == draft.created_at
    assert _table_count(privacy_database.engine, "privacy_post_response_jobs") == 1
    assert _table_count(privacy_database.engine, "privacy_post_response_component_jobs") == len(
        ACK_NAMES
    )
    assert tuple(component.component_code for component in pending_components) == ACK_NAMES
    assert tuple(component.idempotency_key for component in pending_components) == tuple(
        privacy_component_idempotency_key(draft.job_id, code) for code in ACK_NAMES
    )


@pytest.mark.asyncio
async def test_insert_once_canonicalizes_valid_missing_ack_order(
    privacy_database: PrivacyDatabase,
) -> None:
    draft = _draft(12, missing_ack_codes=("tts", "reachy"))
    assert draft.missing_ack_codes == ("reachy", "tts")

    inserted = await privacy_database.repository.insert_once(draft)
    duplicate = await privacy_database.repository.insert_once(
        _draft(
            12,
            job_id=draft.job_id,
            activation_receipt_id=draft.activation_receipt_id,
            activation=draft.activation,
            missing_ack_codes=("reachy", "tts"),
            created_at=draft.created_at,
            authority_generation=draft.authority_generation,
        )
    )
    claim = await privacy_database.repository.claim_next(NOW)
    assert claim is not None
    pending_components = await privacy_database.repository.pending_components(claim, NOW)

    assert inserted == duplicate
    assert inserted.missing_ack_codes == ("reachy", "tts")
    assert tuple(component.component_code for component in pending_components) == (
        "reachy",
        "tts",
    )
    assert _job_row(privacy_database.engine, draft.job_id)["missing_ack_codes"] == (
        '["reachy","tts"]'
    )


@pytest.mark.asyncio
async def test_insert_once_rejects_parent_and_component_identity_collisions(
    privacy_database: PrivacyDatabase,
) -> None:
    draft = _draft(2, missing_ack_codes=("reachy",))
    await privacy_database.repository.insert_once(draft)

    same_receipt_different_draft = _draft(
        3,
        activation_receipt_id=draft.activation_receipt_id,
        missing_ack_codes=("reachy",),
    )
    with pytest.raises(PrivacyJobCollision, match="privacy_job_activation_receipt_collision"):
        await privacy_database.repository.insert_once(same_receipt_different_draft)

    _insert_raw_component(
        privacy_database.engine,
        job_id=draft.job_id,
        component_code="tts",
        idempotency_key=privacy_component_idempotency_key(draft.job_id, "tts"),
    )
    with pytest.raises(PrivacyJobCollision, match="privacy_job_component_set_collision"):
        await privacy_database.repository.insert_once(draft)

    colliding_draft = _draft(4, missing_ack_codes=("graph",))
    _insert_raw_component(
        privacy_database.engine,
        job_id=draft.job_id,
        component_code="graph",
        idempotency_key=privacy_component_idempotency_key(colliding_draft.job_id, "graph"),
    )
    with pytest.raises(PrivacyJobCollision, match="privacy_job_component_key_collision"):
        await privacy_database.repository.insert_once(colliding_draft)
    assert await privacy_database.repository.load(colliding_draft.job_id) is None


@pytest.mark.asyncio
async def test_load_and_pending_components_quarantine_malformed_component_keys(
    privacy_database: PrivacyDatabase,
) -> None:
    pending_draft = _draft(13, missing_ack_codes=("reachy",))
    load_draft = _draft(14, missing_ack_codes=("tts",))
    receipt_draft = _draft(17, missing_ack_codes=("graph",))
    await privacy_database.repository.insert_once(pending_draft)
    await privacy_database.repository.insert_once(load_draft)
    await privacy_database.repository.insert_once(receipt_draft)
    pending_claim = await privacy_database.repository.claim_next(NOW)
    assert pending_claim is not None
    assert pending_claim.job.job_id == pending_draft.job_id
    _tamper_component_key(privacy_database.engine, pending_draft.job_id, "reachy", "tampered-key")
    _tamper_component_key(privacy_database.engine, load_draft.job_id, "tts", "tampered-key-2")
    _tamper_component_key(
        privacy_database.engine,
        receipt_draft.job_id,
        "graph",
        "tampered-key-3",
    )

    with pytest.raises(PrivacyJobCorrupt, match="privacy_component_idempotency_key_corrupt"):
        await privacy_database.repository.pending_components(pending_claim, NOW)
    first_quarantine = _job_row(privacy_database.engine, pending_draft.job_id)
    assert first_quarantine["state"] == "failed_corrupt"
    assert first_quarantine["last_error"] == "privacy_component_idempotency_key_corrupt"
    with pytest.raises(PrivacyJobLeaseLost, match="privacy_job_claim_lost"):
        await privacy_database.repository.pending_components(pending_claim, NOW)
    assert _job_row(privacy_database.engine, pending_draft.job_id) == first_quarantine

    with pytest.raises(PrivacyJobCorrupt, match="privacy_component_idempotency_key_corrupt"):
        await privacy_database.repository.load(load_draft.job_id)
    with pytest.raises(PrivacyJobCorrupt, match="privacy_component_idempotency_key_corrupt"):
        await privacy_database.repository.load_by_receipt(receipt_draft.activation_receipt_id)
    outstanding = await privacy_database.repository.outstanding(NOW)
    corrupt = {item.raw_job_id: item for item in outstanding if item.state == "failed_corrupt"}
    assert set(corrupt) >= {
        str(pending_draft.job_id),
        str(load_draft.job_id),
        str(receipt_draft.job_id),
    }
    assert await privacy_database.repository.has_outstanding_jobs(NOW) is True


@pytest.mark.asyncio
async def test_mutations_quarantine_malformed_component_keys(
    privacy_database: PrivacyDatabase,
) -> None:
    mark_draft = _draft(15, missing_ack_codes=("reachy",))
    complete_draft = _draft(16, missing_ack_codes=("tts",))
    await privacy_database.repository.insert_once(mark_draft)
    await privacy_database.repository.insert_once(complete_draft)
    mark_claim = await privacy_database.repository.claim_next(NOW)
    complete_claim = await privacy_database.repository.claim_next(NOW)
    assert mark_claim is not None
    assert complete_claim is not None

    _tamper_component_key(privacy_database.engine, mark_draft.job_id, "reachy", "tampered-key")
    with pytest.raises(PrivacyJobCorrupt, match="privacy_component_idempotency_key_corrupt"):
        await privacy_database.repository.mark_component_once(
            mark_claim,
            _component_receipt(mark_draft, "reachy"),
            NOW,
        )
    assert _job_row(privacy_database.engine, mark_draft.job_id)["state"] == "failed_corrupt"

    for effect_name in ("transport", "budget", "audit"):
        await privacy_database.repository.mark_effect_once(
            complete_claim,
            _effect_completion(complete_draft, effect_name),
            NOW,
        )
    with privacy_database.engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE privacy_post_response_component_jobs "
            "SET state='completed',downstream_receipt_id=?,completed_at=?,idempotency_key=? "
            "WHERE privacy_job_id=? AND component_code='tts'",
            (
                str(UUID(int=88_001)),
                "2026-08-27T01:02:03.000004Z",
                "tampered-key-2",
                str(complete_draft.job_id),
            ),
        )
    with pytest.raises(PrivacyJobCorrupt, match="privacy_component_idempotency_key_corrupt"):
        await privacy_database.repository.complete(complete_claim, NOW)
    complete_row = _job_row(privacy_database.engine, complete_draft.job_id)
    assert complete_row["state"] == "failed_corrupt"
    assert complete_row["last_error"] == "privacy_component_idempotency_key_corrupt"


@pytest.mark.asyncio
async def test_claim_recover_renew_and_retry_are_atomic_oldest_first_and_fenced(
    privacy_database: PrivacyDatabase,
) -> None:
    newer = _draft(5, created_at=NOW + timedelta(seconds=5))
    older = _draft(6, created_at=NOW)
    await privacy_database.repository.insert_once(newer)
    await privacy_database.repository.insert_once(older)

    claim = await privacy_database.repository.claim_next(NOW)
    assert claim is not None
    assert claim.job.job_id == older.job_id
    assert claim.owner == claim.job.lease_owner
    assert claim.owner != UUID(int=0)
    assert claim.fence == 1
    assert claim.job.lease_fence == 1
    assert claim.job.attempt_count == 1
    assert claim.leased_until == NOW + timedelta(seconds=30)

    second_claim = await privacy_database.repository.claim_next(NOW)
    assert second_claim is not None
    assert second_claim.job.job_id == newer.job_id
    assert second_claim.owner != claim.owner

    assert await privacy_database.repository.renew(claim, LATER) is True
    renewed = await privacy_database.repository.load(older.job_id)
    assert renewed is not None
    assert renewed.leased_until == LATER + timedelta(seconds=30)
    assert renewed.lease_heartbeat_at == LATER

    assert await privacy_database.repository.recover_stale(LATER + timedelta(seconds=31)) == 2
    recovered = await privacy_database.repository.load(older.job_id)
    assert recovered is not None
    assert recovered.state == "pending"
    assert recovered.lease_owner is None
    assert recovered.last_error == "stale_lease_recovered"
    assert await privacy_database.repository.renew(claim, LATER + timedelta(seconds=31)) is False
    with pytest.raises(PrivacyJobLeaseLost, match="privacy_job_claim_lost"):
        await privacy_database.repository.retry_pending(claim, "worker_error:late", LATER)

    reclaimed = await privacy_database.repository.claim_next(LATER + timedelta(seconds=32))
    assert reclaimed is not None
    assert reclaimed.job.job_id == older.job_id
    assert reclaimed.fence == 2
    assert reclaimed.owner != claim.owner
    assert reclaimed.job.attempt_count == 2


@pytest.mark.asyncio
async def test_markers_are_idempotent_fenced_and_completion_requires_every_effect_and_component(
    privacy_database: PrivacyDatabase,
) -> None:
    draft = _draft(7, missing_ack_codes=("reachy", "tts"))
    await privacy_database.repository.insert_once(draft)
    claim = await privacy_database.repository.claim_next(NOW)
    assert claim is not None

    with pytest.raises(RuntimeError, match="privacy_job_completion_incomplete"):
        await privacy_database.repository.complete(claim, NOW)

    bad_key = _component_receipt(draft, "reachy", idempotency_key="wrong-key")
    with pytest.raises(PermissionError, match="privacy_component_receipt_scope_mismatch"):
        await privacy_database.repository.mark_component_once(claim, bad_key, NOW)

    bad_uuid = _component_receipt(draft, "reachy", downstream_receipt_id="not-a-uuid")
    with pytest.raises(TypeError, match="privacy downstream receipt id must be exact UUID"):
        await privacy_database.repository.mark_component_once(claim, bad_uuid, NOW)

    reachy = _component_receipt(draft, "reachy")
    first_component = await privacy_database.repository.mark_component_once(claim, reachy, NOW)
    second_component = await privacy_database.repository.mark_component_once(claim, reachy, LATER)
    assert first_component == second_component
    assert first_component.completed_at == NOW

    conflicting_reachy = _component_receipt(
        draft,
        "reachy",
        downstream_receipt_id=UUID(int=99_999),
    )
    with pytest.raises(PrivacyJobCollision, match="privacy_component_receipt_collision"):
        await privacy_database.repository.mark_component_once(claim, conflicting_reachy, LATER)

    assert post_response_job_records.privacy_effect_idempotency_key(
        draft.job_id,
        "transport",
    ) == f"privacy-job:{draft.job_id}:effect:transport_reconcile"
    assert post_response_job_records.privacy_effect_idempotency_key(
        draft.job_id,
        "budget",
    ) == f"privacy-job:{draft.job_id}:effect:budget_reconcile"
    assert post_response_job_records.privacy_effect_idempotency_key(
        draft.job_id,
        "audit",
    ) == f"privacy-job:{draft.job_id}:effect:audit_append"

    for effect_name in ("transport", "budget", "audit"):
        first_job = await privacy_database.repository.mark_effect_once(
            claim,
            _effect_completion(draft, effect_name),
            NOW,
        )
        second_job = await privacy_database.repository.mark_effect_once(
            claim,
            _effect_completion(draft, effect_name),
            LATER,
        )
        assert first_job == second_job
    wrong_key_effect = _effect_completion(draft, "audit", idempotency_key="wrong-key")
    with pytest.raises(PermissionError, match="privacy_job_effect_receipt_scope_mismatch"):
        await privacy_database.repository.mark_effect_once(claim, wrong_key_effect, LATER)
    loaded_after_wrong_key = await privacy_database.repository.load(draft.job_id)
    assert loaded_after_wrong_key is not None
    assert loaded_after_wrong_key.audit_receipt_id == _effect_receipt("audit")
    with pytest.raises(PrivacyJobCollision, match="privacy_job_effect_receipt_collision"):
        await privacy_database.repository.mark_effect_once(
            claim,
            _effect_completion(draft, "audit", downstream_receipt_id=UUID(int=98_765)),
            LATER,
        )
    with pytest.raises(RuntimeError, match="privacy_job_completion_incomplete"):
        await privacy_database.repository.complete(claim, LATER)

    await privacy_database.repository.mark_component_once(
        claim,
        _component_receipt(draft, "tts"),
        LATER,
    )
    completed = await privacy_database.repository.complete(claim, LATER)

    assert completed.state == "completed"
    assert completed.completed_at == LATER
    assert completed.lease_owner is None
    assert completed.leased_until is None
    assert completed.transport_receipt_id == _effect_receipt("transport")
    assert completed.budget_receipt_id == _effect_receipt("budget")
    assert completed.audit_receipt_id == _effect_receipt("audit")
    assert await privacy_database.repository.has_outstanding_jobs(LATER) is False


@pytest.mark.asyncio
async def test_stale_claim_cannot_mutate_components_effects_completion_or_retry(
    privacy_database: PrivacyDatabase,
) -> None:
    draft = _draft(8, missing_ack_codes=("reachy", "tts"))
    await privacy_database.repository.insert_once(draft)
    claim = await privacy_database.repository.claim_next(NOW)
    assert claim is not None
    await privacy_database.repository.mark_component_once(
        claim,
        _component_receipt(draft, "reachy"),
        NOW,
    )
    await privacy_database.repository.mark_effect_once(
        claim,
        _effect_completion(draft, "transport", downstream_receipt_id=UUID(int=44_001)),
        NOW,
    )
    assert await privacy_database.repository.recover_stale(NOW + timedelta(seconds=31)) == 1

    with pytest.raises(PrivacyJobLeaseLost, match="privacy_job_claim_lost"):
        await privacy_database.repository.mark_component_once(
            claim,
            _component_receipt(draft, "reachy", downstream_receipt_id=UUID(int=99_999)),
            NOW + timedelta(seconds=31),
        )
    with pytest.raises(PrivacyJobLeaseLost, match="privacy_job_claim_lost"):
        await privacy_database.repository.mark_component_once(
            claim,
            _component_receipt(draft, "tts"),
            NOW + timedelta(seconds=31),
        )
    with pytest.raises(PrivacyJobLeaseLost, match="privacy_job_claim_lost"):
        await privacy_database.repository.mark_effect_once(
            claim,
            _effect_completion(draft, "transport", downstream_receipt_id=UUID(int=99_998)),
            NOW + timedelta(seconds=31),
        )
    with pytest.raises(PrivacyJobLeaseLost, match="privacy_job_claim_lost"):
        await privacy_database.repository.mark_effect_once(
            claim,
            _effect_completion(draft, "budget", downstream_receipt_id=UUID(int=44_002)),
            NOW + timedelta(seconds=31),
        )
    with pytest.raises(PrivacyJobLeaseLost, match="privacy_job_claim_lost"):
        await privacy_database.repository.complete(claim, NOW + timedelta(seconds=31))
    with pytest.raises(PrivacyJobLeaseLost, match="privacy_job_claim_lost"):
        await privacy_database.repository.retry_pending(
            claim,
            "worker_error:late",
            NOW + timedelta(seconds=31),
        )


@pytest.mark.asyncio
async def test_pending_components_requires_live_claim_owner_fence_and_unexpired_lease(
    privacy_database: PrivacyDatabase,
) -> None:
    draft = _draft(19, missing_ack_codes=("reachy", "tts"))
    await privacy_database.repository.insert_once(draft)
    claim = await privacy_database.repository.claim_next(NOW)
    assert claim is not None

    pending = await privacy_database.repository.pending_components(
        claim,
        claim.leased_until - timedelta(microseconds=1),
    )

    assert tuple(component.component_code for component in pending) == ("reachy", "tts")
    assert tuple(component.idempotency_key for component in pending) == (
        privacy_component_idempotency_key(draft.job_id, "reachy"),
        privacy_component_idempotency_key(draft.job_id, "tts"),
    )
    with pytest.raises(PrivacyJobLeaseLost, match="privacy_job_claim_lost"):
        await privacy_database.repository.pending_components(
            replace(claim, owner=UUID(int=91_001)),
            NOW,
        )
    with pytest.raises(PrivacyJobLeaseLost, match="privacy_job_claim_lost"):
        await privacy_database.repository.pending_components(
            replace(claim, fence=claim.fence + 1),
            NOW,
        )
    with pytest.raises(PrivacyJobLeaseLost, match="privacy_job_claim_lost"):
        await privacy_database.repository.pending_components(claim, claim.leased_until)
    with pytest.raises(PrivacyJobLeaseLost, match="privacy_job_claim_lost"):
        await privacy_database.repository.pending_components(
            claim,
            claim.leased_until + timedelta(microseconds=1),
        )


@pytest.mark.asyncio
async def test_pending_components_rejects_recovered_claim_but_allows_new_claim(
    privacy_database: PrivacyDatabase,
) -> None:
    draft = _draft(20, missing_ack_codes=("graph",))
    await privacy_database.repository.insert_once(draft)
    stale_claim = await privacy_database.repository.claim_next(NOW)
    assert stale_claim is not None
    recovery_time = stale_claim.leased_until

    assert await privacy_database.repository.recover_stale(recovery_time) == 1
    new_claim = await privacy_database.repository.claim_next(recovery_time)
    assert new_claim is not None
    assert new_claim.job.job_id == draft.job_id
    assert new_claim.owner != stale_claim.owner
    assert new_claim.fence == stale_claim.fence + 1

    with pytest.raises(PrivacyJobLeaseLost, match="privacy_job_claim_lost"):
        await privacy_database.repository.pending_components(stale_claim, recovery_time)

    pending = await privacy_database.repository.pending_components(new_claim, recovery_time)
    assert tuple(component.component_code for component in pending) == ("graph",)


@pytest.mark.asyncio
async def test_completion_requires_exact_component_rows(
    privacy_database: PrivacyDatabase,
) -> None:
    draft = _draft(9, missing_ack_codes=("reachy",))
    await privacy_database.repository.insert_once(draft)
    claim = await privacy_database.repository.claim_next(NOW)
    assert claim is not None
    for effect_name in ("transport", "budget", "audit"):
        await privacy_database.repository.mark_effect_once(
            claim,
            _effect_completion(draft, effect_name),
            NOW,
        )
    with privacy_database.engine.begin() as connection:
        connection.exec_driver_sql(
            "DELETE FROM privacy_post_response_component_jobs WHERE privacy_job_id=?",
            (str(draft.job_id),),
        )

    with pytest.raises(RuntimeError, match="privacy_job_completion_incomplete"):
        await privacy_database.repository.complete(claim, NOW)
    row = _job_row(privacy_database.engine, draft.job_id)
    assert row["state"] == "processing"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "raw_missing_ack_codes",
    (
        '{"reachy":true}',
        '["reachy",1]',
        '["reachy","reachy"]',
        '["network"]',
        '[["reachy"]]',
    ),
)
async def test_missing_ack_codes_false_shapes_are_quarantined(
    privacy_database: PrivacyDatabase,
    raw_missing_ack_codes: str,
) -> None:
    job_id = UUID(int=51_000 + len(raw_missing_ack_codes))
    _insert_raw_job(
        privacy_database.engine,
        _raw_job_values(
            len(raw_missing_ack_codes),
            id=str(job_id),
            activation_receipt_id=str(UUID(int=61_000 + len(raw_missing_ack_codes))),
            missing_ack_codes=raw_missing_ack_codes,
        ),
    )

    with pytest.raises(PrivacyJobCorrupt, match="privacy_job_missing_ack_codes_corrupt"):
        await privacy_database.repository.load(job_id)
    row = _job_row(privacy_database.engine, job_id)
    assert row["state"] == "failed_corrupt"
    assert row["last_error"] == "privacy_job_missing_ack_codes_corrupt"


@pytest.mark.asyncio
async def test_corrupt_rows_are_failed_corrupt_once_and_block_readiness(
    privacy_database: PrivacyDatabase,
) -> None:
    duplicate_missing_job_id = UUID(int=50_001)
    bad_timestamp_job_id = UUID(int=50_002)
    _insert_raw_job(
        privacy_database.engine,
        _raw_job_values(
            101,
            id=str(duplicate_missing_job_id),
            missing_ack_codes='["reachy","reachy"]',
        ),
    )
    _insert_raw_job(
        privacy_database.engine,
        _raw_job_values(
            102,
            id=str(bad_timestamp_job_id),
            activation_receipt_id=str(UUID(int=60_002)),
            created_at="not-a-timestamp",
        ),
    )

    with pytest.raises(PrivacyJobCorrupt, match="privacy_job_missing_ack_codes_corrupt"):
        await privacy_database.repository.load(duplicate_missing_job_id)
    first_quarantine = _job_row(privacy_database.engine, duplicate_missing_job_id)
    assert first_quarantine["state"] == "failed_corrupt"
    assert first_quarantine["last_error"] == "privacy_job_missing_ack_codes_corrupt"

    with pytest.raises(PrivacyJobCorrupt, match="privacy_job_missing_ack_codes_corrupt"):
        await privacy_database.repository.load(duplicate_missing_job_id)
    second_quarantine = _job_row(privacy_database.engine, duplicate_missing_job_id)
    assert second_quarantine == first_quarantine

    outstanding = await privacy_database.repository.outstanding(NOW)
    assert await privacy_database.repository.has_outstanding_jobs(NOW) is True
    corrupt = {item.raw_job_id: item for item in outstanding if item.state == "failed_corrupt"}
    assert corrupt[str(duplicate_missing_job_id)].last_error == (
        "privacy_job_missing_ack_codes_corrupt"
    )
    assert corrupt[str(bad_timestamp_job_id)].last_error == "privacy_job_timestamp_corrupt"
