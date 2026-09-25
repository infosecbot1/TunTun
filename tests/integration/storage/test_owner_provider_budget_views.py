from __future__ import annotations

import asyncio
import hashlib
import importlib
import importlib.util
import json
from asyncio import Event as AsyncEvent
from collections.abc import AsyncIterator
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from threading import Event
from typing import Any, Literal
from uuid import UUID, uuid4

import pytest
import pytest_asyncio
import sqlalchemy as sa
import tuntun_core.adapters.sqlcipher.owner_provider_budget_views as reader_views
from cryptography.hazmat.primitives.asymmetric import ec
from tuntun_contracts.base import canonical_bytes
from tuntun_core.adapters.sqlcipher.cloud_activation_evidence import (
    SqlCloudActivationEvidenceStore,
)
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.api.owner_auth import OwnerRequestContext
from tuntun_core.bootstrap.container import build_task1_sqlcipher_uow_factory
from tuntun_core.bootstrap.owner_provider_budget_sources import (
    OwnerProviderBudgetReadSources,
)
from tuntun_core.services.budget.catalog import FxRecord, PriceCatalog, PriceRecord
from tuntun_core.services.budget.guard import BudgetTurnBindingV1
from tuntun_core.services.providers.defaults import ProviderDefaultsDocumentV1
from tuntun_core.services.providers.openai_speech_activation_commissioning import (
    openai_speech_activation_snapshot_uuid,
    require_current_openai_speech_policy_in_transaction,
)
from tuntun_core.services.providers.review import (
    RuntimeProviderIdentity,
    commission_openai_provider_review_for_owner_attended_ceremony,
)
from tuntun_core.services.providers.tts_activation import (
    ProductionCloudSttActivationEvidenceVerifier,
    ProductionCloudTtsActivationEvidenceVerifier,
    encode_cloud_stt_activation_evidence,
    encode_cloud_tts_activation_evidence,
)
from tuntun_core.services.storage_time import utc_storage

from tests.identity_support import task1_test_identity_keys
from tests.integration.providers import test_sql_cloud_activation_evidence_store as activation
from tests.integration.storage import test_production_owner_passkeys as auth

pytestmark = pytest.mark.asyncio
MODULE = "tuntun_core.adapters.sqlcipher.owner_provider_budget_views"
PROJECT_ID = "proj_synthetic_owner_provider_budget"


class Clock(auth._MutableClock):
    def monotonic(self) -> float:
        return self.now().timestamp()


class RuntimeIdentities:
    def __init__(self) -> None:
        self.identity = RuntimeProviderIdentity(
            project_id_commitment_sha256=hashlib.sha256(PROJECT_ID.encode("ascii")).hexdigest(),
            credential_kind="project_service_account",
            admin_key_present=False,
        )
        self.calls = 0

    def require_current(self, provider: str) -> RuntimeProviderIdentity:
        assert provider == "openai"
        self.calls += 1
        return self.identity


class UnavailableRuntimeIdentities:
    def __init__(self) -> None:
        self.calls = 0

    def require_current(self, provider: str) -> RuntimeProviderIdentity:
        assert provider == "openai"
        self.calls += 1
        raise RuntimeError("synthetic credential detail must not escape")


class MalformedRuntimeIdentities:
    def require_current(self, provider: str) -> RuntimeProviderIdentity:
        assert provider == "openai"
        return object.__new__(RuntimeProviderIdentity)


class BlockingRuntimeIdentities:
    def __init__(self, identity: RuntimeProviderIdentity) -> None:
        self.identity = identity
        self.started = Event()
        self.release = Event()
        self.calls = 0

    def require_current(self, provider: str) -> RuntimeProviderIdentity:
        assert provider == "openai"
        self.calls += 1
        self.started.set()
        assert self.release.wait(timeout=5), "identity test release timed out"
        return self.identity


class ScriptedClock:
    def __init__(self, *values: datetime) -> None:
        assert values
        self.values = list(values)
        self.last = values[-1]

    def now(self) -> datetime:
        if self.values:
            return self.values.pop(0)
        return self.last


class TerminalBlockingAuthority:
    def __init__(self, delegate: Any) -> None:
        self.delegate = delegate
        self.calls = 0
        self.started = AsyncEvent()
        self.release = AsyncEvent()

    async def require_current_in_uow(
        self,
        uow: object,
        context: OwnerRequestContext,
        now: datetime,
    ) -> OwnerRequestContext:
        current = await self.delegate.require_current_in_uow(uow, context, now)
        self.calls += 1
        if self.calls == 3:
            self.started.set()
            await self.release.wait()
        return current


@dataclass
class Runtime:
    engine: Any
    factory: Any
    clock: Clock
    household: UUID
    owner: UUID
    context: OwnerRequestContext
    authority: Any
    identities: RuntimeIdentities
    sources: OwnerProviderBudgetReadSources
    statements: list[str]


def _reader(
    rt: Runtime,
    *,
    sources: OwnerProviderBudgetReadSources | None = None,
    clock: Any | None = None,
    authority: Any | None = None,
) -> Any:
    assert importlib.util.find_spec(MODULE) is not None, (
        "authenticated SQL owner provider/budget reader required"
    )
    return importlib.import_module(MODULE).SqlOwnerProviderBudgetReader(
        household_id=rt.household,
        async_uow_factory=rt.factory,
        clock=rt.clock if clock is None else clock,
        authority=rt.authority if authority is None else authority,
        sources=rt.sources if sources is None else sources,
    )


def _without_activation(rt: Runtime) -> None:
    with rt.engine.begin() as transaction:
        transaction.exec_driver_sql(
            "DELETE FROM runtime_settings WHERE key IN "
            "('provider.openai.cloud_stt.activation.current',"
            "'provider.openai.cloud_tts.activation.current')"
        )


def _retime_context(
    rt: Runtime,
    *,
    idle_expires_at: datetime,
    absolute_expires_at: datetime,
) -> OwnerRequestContext:
    context = OwnerRequestContext(
        principal=rt.context.principal.model_copy(
            update={
                "idle_expires_at": idle_expires_at,
                "absolute_expires_at": absolute_expires_at,
            }
        )
    )
    with rt.engine.begin() as transaction:
        transaction.exec_driver_sql(
            "UPDATE admin_sessions SET idle_expires_at=?,absolute_expires_at=? WHERE id=?",
            (
                utc_storage(idle_expires_at),
                utc_storage(absolute_expires_at),
                str(context.principal.admin_session_id),
            ),
        )
    return context


def _snapshot_database(engine: Any) -> tuple[tuple[str, tuple[tuple[Any, ...], ...]], ...]:
    with engine.connect() as connection:
        tables = tuple(
            str(row[0])
            for row in connection.exec_driver_sql(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' "
                "ORDER BY name"
            ).fetchall()
        )
        return tuple(
            (
                table,
                tuple(
                    tuple(row)
                    for row in connection.exec_driver_sql(
                        f'SELECT * FROM "{table}" ORDER BY rowid'
                    ).fetchall()
                ),
            )
            for table in tables
        )


def _seed_reservation(
    rt: Runtime,
    *,
    state: Literal["reserved", "settled"],
    amount: int,
    turn_id: UUID | None = None,
) -> UUID:
    reservation_id, request_id, attempt_id = uuid4(), uuid4(), uuid4()
    turn_id = uuid4() if turn_id is None else turn_id
    settled = state == "settled"
    with rt.engine.begin() as transaction:
        transaction.exec_driver_sql(
            "INSERT INTO budget_reservations "
            "(id,request_id,attempt_id,month_key,category,provider,model,outcome,"
            "usage_ceiling_json,reserved_micros_sgd,charged_micros_sgd,price_snapshot_json,"
            "primary_accounting_basis,missing_evidence_policy,pricing_version,"
            "price_source_sha256,fx_version,fx_source_sha256,pricing_commitment_key_id,"
            "pricing_commitment_hmac_b64,estimate_overrun,state,gateway_ordering_version,"
            "transport_phase,created_at,expires_at,settled_at) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,0,?,1,?,?,?,?)",
            (
                str(reservation_id),
                str(request_id),
                str(attempt_id),
                "2026-09",
                "llm",
                "openai",
                "gpt-5.6-sol",
                "allow",
                "{}",
                amount,
                amount if settled else None,
                "{}",
                "provider_reported_exact",
                "freeze_unknown_overage",
                "synthetic-llm-2026-09-05",
                "2" * 64,
                "synthetic-fx-2026-09-05",
                "4" * 64,
                "synthetic-pricing-key",
                "c3ludGhldGlj",
                state,
                "finished" if settled else "not_claimed",
                utc_storage(rt.clock.now() - timedelta(minutes=1)),
                utc_storage(rt.clock.now() + timedelta(minutes=4)),
                utc_storage(rt.clock.now()) if settled else None,
            ),
        )
        transaction.exec_driver_sql(
            "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
            (
                f"budget.turn.{reservation_id}",
                canonical_bytes(
                    BudgetTurnBindingV1(
                        household_id=rt.household,
                        turn_id=turn_id,
                        request_id=request_id,
                        attempt_id=attempt_id,
                    )
                ).decode("utf-8"),
                utc_storage(rt.clock.now()),
            ),
        )
    return reservation_id


def _seed_freeze(
    rt: Runtime,
    *,
    reason: str,
    reservation_id: UUID | None,
    malformed: bool = False,
) -> None:
    lifecycle = reason in {"privacy_shield", "deployment_lifecycle"}
    unknown = reason.endswith("_unknown_overage")
    effective = None if unknown or lifecycle else 25_000_000
    if reason == "hard_cap_actual_exceeded":
        effective = 150_000_001
    payload: object = {
        "reason_code": reason,
        "month_key": "2026-09",
        "overage_known": effective is not None,
        "effective_micros_sgd": effective,
        "hard_limit_micros_sgd": None if lifecycle else 150_000_000,
        "reservation_id": None if lifecycle else str(reservation_id),
    }
    raw = "{}" if malformed else json.dumps(payload, sort_keys=True, separators=(",", ":"))
    with rt.engine.begin() as transaction:
        transaction.exec_driver_sql(
            "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
            (
                "budget.cloud_egress_freeze.2026-09",
                raw,
                utc_storage(rt.clock.now()),
            ),
        )


def _damage_reservation_binding(
    rt: Runtime,
    reservation_id: UUID,
    damage: Literal["missing", "orphan", "request", "attempt", "household"],
) -> None:
    key = f"budget.turn.{reservation_id}"
    with rt.engine.begin() as transaction:
        if damage == "missing":
            transaction.exec_driver_sql("DELETE FROM runtime_settings WHERE key=?", (key,))
            return
        if damage == "orphan":
            orphan = uuid4()
            binding = BudgetTurnBindingV1(
                household_id=rt.household,
                turn_id=uuid4(),
                request_id=uuid4(),
                attempt_id=uuid4(),
            )
            transaction.exec_driver_sql(
                "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
                (
                    f"budget.turn.{orphan}",
                    canonical_bytes(binding).decode("utf-8"),
                    utc_storage(rt.clock.now()),
                ),
            )
            return
        row = transaction.exec_driver_sql(
            "SELECT value_json FROM runtime_settings WHERE key=?", (key,)
        ).fetchone()
        assert row is not None and type(row[0]) is str
        payload = json.loads(row[0])
        assert type(payload) is dict
        payload[damage + "_id"] = str(uuid4())
        transaction.exec_driver_sql(
            "UPDATE runtime_settings SET value_json=?,version=version+1,updated_at=? WHERE key=?",
            (
                json.dumps(payload, sort_keys=True, separators=(",", ":")),
                utc_storage(rt.clock.now()),
                key,
            ),
        )


def _provider_defaults() -> ProviderDefaultsDocumentV1:
    return ProviderDefaultsDocumentV1.model_validate(
        {
            "schema_version": "tuntun.provider-defaults.v1",
            "budget": {
                "timezone": "Asia/Singapore",
                "soft_limit_micros_sgd": 100_000_000,
                "hard_limit_micros_sgd": 150_000_000,
                "reservation_expiry_seconds": 300,
            },
            "providers": {
                "openai": {
                    "sdk_retries": 0,
                    "telemetry_enabled": False,
                    "dedicated_project_required": True,
                    "provider_hard_limit": {
                        "currency": "USD",
                        "interval": "provider_month",
                        "maximum_threshold_micros_usd": 100_000_000,
                        "enforcement_status": "enforcing",
                        "runtime_admin_key_forbidden": True,
                    },
                },
                "qwen": None,
            },
        },
        strict=True,
    )


def _reader_catalog(clock: Clock) -> PriceCatalog:
    start = clock.now() - timedelta(days=1)
    end = clock.now() + timedelta(days=1)
    rows: tuple[
        tuple[
            str, str, int, int, int, Literal["provider_reported_exact", "request_bound_exact"], str
        ],
        ...,
    ] = (
        ("gpt-transcribe", "stt", 0, 0, 4_500, "provider_reported_exact", "1" * 64),
        ("gpt-5.6-sol", "llm", 4_000_000, 20_000_000, 0, "provider_reported_exact", "2" * 64),
        ("tts-1", "tts", 15_000_000, 0, 0, "request_bound_exact", "3" * 64),
    )
    return PriceCatalog(
        prices=tuple(
            PriceRecord(
                provider="openai",
                model=model,
                category=category,
                native_currency="USD",
                input_micro_usd_per_million=input_price,
                output_micro_usd_per_million=output_price,
                audio_micro_usd_per_minute=audio_price,
                web_search_micro_usd_per_call=0,
                primary_accounting_basis=accounting_basis,
                missing_evidence_policy="freeze_unknown_overage",
                pricing_version=f"synthetic-{category}-2026-09-05",
                effective_at=start,
                expires_at=end,
                source_url=f"https://example.invalid/{category}",
                source_sha256=digest,
            )
            for (
                model,
                category,
                input_price,
                output_price,
                audio_price,
                accounting_basis,
                digest,
            ) in rows
        ),
        fx=FxRecord(
            micros_sgd_per_usd=1_500_000,
            fx_version="synthetic-fx-2026-09-05",
            effective_at=start,
            expires_at=end,
            source="owner_policy",
            source_sha256="4" * 64,
        ),
    )


@pytest_asyncio.fixture
async def runtime(migrated_database: Any) -> AsyncIterator[Runtime]:
    engine = migrated_database.engine
    household, owner = auth._seed_owner_and_passkey(
        engine,
        ec.generate_private_key(ec.SECP256R1()),
    )
    context = OwnerRequestContext(principal=auth._principal(household, owner))
    # This is the production persisted authorization path, not a stub authority.
    auth._seed_admin_session(engine, context.principal)
    auth._seed_webauthn_session_authority(engine, context.principal)
    keys, clock = task1_test_identity_keys(), Clock()
    factory = build_task1_sqlcipher_uow_factory(engine, clock, keys)
    authority = auth._owner_service(factory, None, clock)
    identities = RuntimeIdentities()
    with UnitOfWork(engine) as transaction:
        commission_openai_provider_review_for_owner_attended_ceremony(
            transaction,
            identities,
            source_capture=b"synthetic owner-reviewed OpenAI policy",
            hard_limit_response=(
                b'{"object":"project.spend_limit","threshold_amount":10000,'
                b'"currency":"USD","interval":"month",'
                b'"enforcement":{"status":"enforcing"}}'
            ),
            observed_project_id=PROJECT_ID,
            expected_provider_version=1,
            expires_at=clock.now() + timedelta(days=1),
            allow_attended_commissioning=True,
            now=clock.now(),
        )
        transaction.commit()
    identities.calls = 0
    with UnitOfWork(engine) as transaction:
        policy = require_current_openai_speech_policy_in_transaction(
            transaction,
            runtime_identity=identities.identity,
            observed_at=clock.now(),
        )
        transaction.rollback()
    review_id = openai_speech_activation_snapshot_uuid("review", policy)
    stt = activation._bind_stt(
        activation._cloud_stt_evidence(
            review_receipt_id=review_id,
            provenance_receipt_id=openai_speech_activation_snapshot_uuid(
                "stt-provenance",
                policy,
            ),
            measured_at=clock.now(),
        ),
        issued_at=clock.now(),
        expires_at=clock.now() + timedelta(minutes=5),
    )
    tts = activation._bind_tts(
        activation._cloud_tts_evidence(
            review_receipt_id=review_id,
            provenance_receipt_id=openai_speech_activation_snapshot_uuid(
                "tts-provenance",
                policy,
            ),
            measured_at=clock.now(),
        ),
        issued_at=clock.now(),
        expires_at=clock.now() + timedelta(minutes=5),
    )
    activation_store = SqlCloudActivationEvidenceStore(
        factory,
        stt_verifier=ProductionCloudSttActivationEvidenceVerifier(
            commitment_root=activation.ROOT,
            key_id=activation.KEY_ID,
        ),
        tts_verifier=ProductionCloudTtsActivationEvidenceVerifier(
            commitment_root=activation.ROOT,
            key_id=activation.KEY_ID,
        ),
        clock=clock,
    )
    await activation_store.upsert_openai_speech_pair(
        encode_cloud_stt_activation_evidence(stt),
        encode_cloud_tts_activation_evidence(tts),
    )
    sources = OwnerProviderBudgetReadSources(
        provider_defaults=_provider_defaults(),
        price_catalog=_reader_catalog(clock),
        runtime_identities=identities,
        activation_evidence=activation_store,
    )
    statements: list[str] = []

    def observe(
        connection: Any,
        cursor: Any,
        statement: str,
        parameters: Any,
        context: Any,
        executemany: Any,
    ) -> None:
        statements.append(statement)

    sa.event.listen(engine, "before_cursor_execute", observe)
    try:
        yield Runtime(
            engine=engine,
            factory=factory,
            clock=clock,
            household=household,
            owner=owner,
            context=context,
            authority=authority,
            identities=identities,
            sources=sources,
            statements=statements,
        )
    finally:
        sa.event.remove(engine, "before_cursor_execute", observe)
        await factory.aclose()


async def test_reader_interface_red_uses_real_persisted_owner_and_signed_sources(
    runtime: Runtime,
) -> None:
    with runtime.engine.connect() as connection:
        assert (
            connection.exec_driver_sql(
                "SELECT count(*) FROM admin_sessions WHERE id=? AND revoked_at IS NULL",
                (str(runtime.context.principal.admin_session_id),),
            ).scalar_one()
            == 1
        )
        assert (
            connection.exec_driver_sql(
                "SELECT count(*) FROM webauthn_session_authorities WHERE admin_session_id=?",
                (str(runtime.context.principal.admin_session_id),),
            ).scalar_one()
            == 1
        )
    assert runtime.identities.calls == 0
    assert importlib.util.find_spec(MODULE) is not None, (
        "authenticated SQL owner provider/budget reader required"
    )


async def test_real_owner_happy_provider_and_budget_projection_is_rollback_only(
    runtime: Runtime,
) -> None:
    _seed_reservation(runtime, state="settled", amount=25_000_000)
    _seed_reservation(runtime, state="reserved", amount=50_000_000)
    reader = _reader(runtime)
    before = _snapshot_database(runtime.engine)
    runtime.statements.clear()

    providers = await reader.providers(runtime.context)
    budget = await reader.budget(runtime.context)

    assert providers.generated_at == runtime.clock.now()
    assert providers.runtime_identity_observed_at == runtime.clock.now()
    assert tuple(provider.provider for provider in providers.providers) == ("openai",)
    assert providers.providers[0].availability == "ready"
    assert tuple(route.availability for route in providers.providers[0].routes) == (
        "ready",
        "ready",
        "ready",
    )
    assert budget.month_key == "2026-09"
    assert budget.spent_micros_sgd == 25_000_000
    assert budget.reserved_micros_sgd == 50_000_000
    assert budget.projected_micros_sgd == 75_000_000
    assert budget.accounting_state == "recorded"
    assert budget.freeze.state == "none"
    assert budget.state == "ok"
    assert not any(
        statement.lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE"))
        for statement in runtime.statements
    )
    assert _snapshot_database(runtime.engine) == before


async def test_wrong_household_and_owner_are_denied_before_runtime_identity(
    runtime: Runtime,
) -> None:
    reader = _reader(runtime)
    wrong_household = OwnerRequestContext(
        principal=runtime.context.principal.model_copy(update={"household_id": uuid4()})
    )
    runtime.statements.clear()

    with pytest.raises(PermissionError):
        await reader.providers(wrong_household)

    assert runtime.identities.calls == 0
    assert runtime.statements == []

    wrong_owner = OwnerRequestContext(
        principal=runtime.context.principal.model_copy(update={"subject_id": uuid4()})
    )
    with pytest.raises(PermissionError):
        await reader.budget(wrong_owner)

    assert runtime.identities.calls == 0


@pytest.mark.parametrize(
    "damage",
    ("missing", "orphan", "request", "attempt", "household"),
)
async def test_budget_denies_missing_or_orphan_or_mismatched_reservation_binding(
    runtime: Runtime,
    damage: Literal["missing", "orphan", "request", "attempt", "household"],
) -> None:
    reservation_id = _seed_reservation(runtime, state="settled", amount=25_000_000)
    _damage_reservation_binding(runtime, reservation_id, damage)

    with pytest.raises(PermissionError):
        await _reader(runtime).budget(runtime.context)


async def test_budget_denies_ambiguous_multi_household_storage(runtime: Runtime) -> None:
    with runtime.engine.begin() as transaction:
        transaction.exec_driver_sql(
            "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
            "VALUES(?,?,'Asia/Singapore',?)",
            (str(uuid4()), b"foreign-household", utc_storage(runtime.clock.now())),
        )

    with pytest.raises(PermissionError):
        await _reader(runtime).budget(runtime.context)


async def test_multiple_valid_reservations_for_one_turn_are_counted_without_writes(
    runtime: Runtime,
) -> None:
    turn_id = uuid4()
    _seed_reservation(runtime, state="settled", amount=25_000_000, turn_id=turn_id)
    _seed_reservation(runtime, state="reserved", amount=50_000_000, turn_id=turn_id)
    before = _snapshot_database(runtime.engine)
    runtime.statements.clear()

    result = await _reader(runtime).budget(runtime.context)

    assert result.spent_micros_sgd == 25_000_000
    assert result.reserved_micros_sgd == 50_000_000
    assert result.projected_micros_sgd == 75_000_000
    assert result.accounting_state == "recorded"
    assert not any(
        statement.lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE"))
        for statement in runtime.statements
    )
    assert _snapshot_database(runtime.engine) == before


@pytest.mark.parametrize(
    ("mutation", "expected_activation", "expected_availability"),
    (
        ("missing", "missing", "blocked"),
        ("malformed", "unavailable", "unavailable"),
    ),
)
async def test_provider_activation_failure_is_truthful_and_does_not_hide_budget_totals(
    runtime: Runtime,
    mutation: Literal["missing", "malformed"],
    expected_activation: str,
    expected_availability: str,
) -> None:
    _seed_reservation(runtime, state="settled", amount=25_000_000)
    with runtime.engine.begin() as transaction:
        if mutation == "missing":
            transaction.exec_driver_sql(
                "DELETE FROM runtime_settings "
                "WHERE key='provider.openai.cloud_stt.activation.current'"
            )
        else:
            transaction.exec_driver_sql(
                "UPDATE runtime_settings SET value_json='{}',version=version+1 "
                "WHERE key='provider.openai.cloud_stt.activation.current'"
            )

    reader = _reader(runtime)
    providers = await reader.providers(runtime.context)
    budget = await reader.budget(runtime.context)

    openai = providers.providers[0]
    assert openai.availability == expected_availability
    assert tuple(route.activation.state for route in openai.routes) == (
        expected_activation,
        "not_required",
        expected_activation,
    )
    assert budget.spent_micros_sgd == 25_000_000
    assert budget.reserved_micros_sgd == 0
    assert budget.projected_micros_sgd == 25_000_000
    assert budget.accounting_state == "recorded"


async def test_runtime_identity_failure_is_unavailable_without_hiding_budget_totals(
    runtime: Runtime,
) -> None:
    _seed_reservation(runtime, state="settled", amount=25_000_000)
    identities = UnavailableRuntimeIdentities()
    sources = replace(runtime.sources, runtime_identities=identities)
    reader = _reader(runtime, sources=sources)

    providers = await reader.providers(runtime.context)
    budget = await reader.budget(runtime.context)

    openai = providers.providers[0]
    assert identities.calls == 2
    assert openai.availability == "unavailable"
    assert openai.review is not None and openai.review.state == "unavailable"
    assert tuple(route.review_state for route in openai.routes) == (
        "unavailable",
        "unavailable",
        "unavailable",
    )
    assert tuple(route.activation.state for route in openai.routes) == (
        "unavailable",
        "not_required",
        "unavailable",
    )
    assert budget.spent_micros_sgd == 25_000_000
    assert budget.reserved_micros_sgd == 0
    assert budget.projected_micros_sgd == 25_000_000
    assert budget.accounting_state == "recorded"
    assert budget.provider_review_state == "unavailable"
    assert budget.state == "unavailable"


async def test_partially_initialized_exact_identity_is_explicitly_unavailable(
    runtime: Runtime,
) -> None:
    sources = replace(
        runtime.sources,
        runtime_identities=MalformedRuntimeIdentities(),
    )

    providers = await _reader(runtime, sources=sources).providers(runtime.context)

    openai = providers.providers[0]
    assert openai.review is not None and openai.review.state == "unavailable"
    assert tuple(route.review_state for route in openai.routes) == (
        "unavailable",
        "unavailable",
        "unavailable",
    )
    assert tuple(route.activation.state for route in openai.routes) == (
        "unavailable",
        "not_required",
        "unavailable",
    )
    assert openai.availability == "unavailable"


async def test_missing_review_keeps_budget_totals_and_marks_policy_dependent_activation_unavailable(
    runtime: Runtime,
) -> None:
    _seed_reservation(runtime, state="settled", amount=25_000_000)
    with runtime.engine.begin() as transaction:
        transaction.exec_driver_sql(
            "DELETE FROM runtime_settings WHERE key='provider.review.openai'"
        )
    reader = _reader(runtime)

    providers = await reader.providers(runtime.context)
    budget = await reader.budget(runtime.context)

    openai = providers.providers[0]
    assert openai.review is not None and openai.review.state == "missing"
    assert tuple(route.review_state for route in openai.routes) == (
        "missing",
        "missing",
        "missing",
    )
    assert tuple(route.activation.state for route in openai.routes) == (
        "unavailable",
        "not_required",
        "unavailable",
    )
    assert openai.availability == "unavailable"
    assert budget.projected_micros_sgd == 25_000_000
    assert budget.accounting_state == "recorded"
    assert budget.provider_review_state == "missing"
    assert budget.state == "unavailable"


async def test_missing_route_price_blocks_only_that_route_and_preserves_budget_floor(
    runtime: Runtime,
) -> None:
    _seed_reservation(runtime, state="settled", amount=25_000_000)
    catalog = runtime.sources.price_catalog
    sources = replace(
        runtime.sources,
        price_catalog=PriceCatalog(
            prices=tuple(record for record in catalog.prices if record.category != "tts"),
            fx=catalog.fx,
        ),
    )
    reader = _reader(runtime, sources=sources)

    providers = await reader.providers(runtime.context)
    budget = await reader.budget(runtime.context)

    openai = providers.providers[0]
    assert tuple(route.pricing.state for route in openai.routes) == (
        "current",
        "current",
        "missing",
    )
    assert tuple(route.availability for route in openai.routes) == (
        "ready",
        "ready",
        "blocked",
    )
    assert openai.availability == "blocked"
    assert budget.projected_micros_sgd == 25_000_000
    assert budget.accounting_state == "recorded"
    assert budget.pricing_state == "missing"
    assert budget.state == "unavailable"


@pytest.mark.parametrize("mutation", ("price_digest", "price_version", "fx_digest", "fx_version"))
async def test_nonpublic_catalog_representations_are_invalid_without_metadata(
    runtime: Runtime,
    mutation: str,
) -> None:
    catalog = runtime.sources.price_catalog
    assert catalog.fx is not None
    prices = catalog.prices
    fx = catalog.fx
    if mutation == "price_digest":
        prices = (replace(prices[0], source_sha256="0" * 64), *prices[1:])
    elif mutation == "price_version":
        prices = (replace(prices[0], pricing_version="bad\nversion"), *prices[1:])
    elif mutation == "fx_digest":
        fx = replace(fx, source_sha256="0" * 64)
    else:
        fx = replace(fx, fx_version="bad\nversion")
    sources = replace(
        runtime.sources,
        price_catalog=PriceCatalog(prices=prices, fx=fx),
    )

    providers = await _reader(runtime, sources=sources).providers(runtime.context)

    if mutation.startswith("price"):
        evidence = providers.providers[0].routes[0].pricing
        assert evidence.state == "invalid"
        assert (
            evidence.pricing_version,
            evidence.effective_at,
            evidence.expires_at,
            evidence.source_sha256,
        ) == (None, None, None, None)
    else:
        assert providers.fx.state == "invalid"
        assert (
            providers.fx.fx_version,
            providers.fx.effective_at,
            providers.fx.expires_at,
            providers.fx.source_sha256,
            providers.fx.micros_sgd_per_usd,
        ) == (None, None, None, None, None)


async def test_nonpublic_review_digest_is_invalid_without_metadata(runtime: Runtime) -> None:
    with runtime.engine.begin() as transaction:
        row = transaction.exec_driver_sql(
            "SELECT value_json FROM runtime_settings WHERE key='provider.review.openai'"
        ).fetchone()
        assert row is not None and type(row[0]) is str
        payload = json.loads(row[0])
        assert type(payload) is dict
        payload["source_sha256"] = "0" * 64
        transaction.exec_driver_sql(
            "UPDATE runtime_settings SET value_json=?,version=version+1 WHERE key=?",
            (
                json.dumps(payload, sort_keys=True, separators=(",", ":")),
                "provider.review.openai",
            ),
        )

    providers = await _reader(runtime).providers(runtime.context)

    review = providers.providers[0].review
    assert review is not None and review.state == "invalid"
    assert (
        review.reviewed_at,
        review.expires_at,
        review.source_sha256,
        review.dashboard_sha256,
        review.hard_limit_micros_usd,
    ) == (None, None, None, None, None)


@pytest.mark.parametrize(
    ("enabled", "availability"),
    ((False, "disabled"), (True, "unavailable")),
)
async def test_optional_qwen_uses_only_actual_configuration_state(
    runtime: Runtime,
    enabled: bool,
    availability: str,
) -> None:
    defaults = runtime.sources.provider_defaults.model_dump(mode="python")
    defaults["providers"]["qwen"] = {
        "enabled": enabled,
        "live_shadow": False,
        "region": "ap-southeast-1",
        "endpoint_authority_receipt_id": None,
        "sdk_retries": 0,
        "runtime_models": ("qwen3.7-plus",),
        "benchmark_only_models": ("qwen3.7-max",),
        "maximum_sensitivity": "household",
    }
    sources = replace(
        runtime.sources,
        provider_defaults=ProviderDefaultsDocumentV1.model_validate(defaults, strict=True),
    )

    providers = await _reader(runtime, sources=sources).providers(runtime.context)

    assert tuple(provider.provider for provider in providers.providers) == ("openai", "qwen")
    qwen = providers.providers[1]
    assert qwen.configuration_enabled is enabled
    assert qwen.availability == availability
    assert qwen.toggle_supported is True
    assert qwen.review is None and qwen.routes == ()


async def test_provider_storage_failure_has_constant_private_error(
    runtime: Runtime,
    monkeypatch: Any,
) -> None:
    def fail(*args: Any, **kwargs: Any) -> None:
        raise RuntimeError("synthetic stored credential secret")

    monkeypatch.setattr(reader_views, "_provider_storage_snapshot", fail)

    with pytest.raises(PermissionError) as captured:
        await _reader(runtime).providers(runtime.context)

    assert str(captured.value) == "owner_provider_budget_unavailable"
    assert captured.value.__cause__ is None
    assert "credential" not in str(captured.value)


async def test_revocation_while_identity_is_observed_is_denied_on_second_authorization(
    runtime: Runtime,
) -> None:
    identities = BlockingRuntimeIdentities(runtime.identities.identity)
    reader = _reader(
        runtime,
        sources=replace(runtime.sources, runtime_identities=identities),
    )
    pending = asyncio.create_task(reader.providers(runtime.context))
    assert await asyncio.to_thread(identities.started.wait, 5)
    # The external identity read owns no SQL transaction; this real revocation can
    # complete before the identity worker is released.
    with runtime.engine.begin() as transaction:
        transaction.exec_driver_sql(
            "UPDATE admin_sessions SET revoked_at=? WHERE id=?",
            (
                utc_storage(runtime.clock.now()),
                str(runtime.context.principal.admin_session_id),
            ),
        )
    identities.release.set()

    with pytest.raises(PermissionError):
        await pending

    assert identities.calls == 1


async def test_identity_cancellation_waits_for_worker_and_never_enters_second_uow(
    runtime: Runtime,
) -> None:
    identities = BlockingRuntimeIdentities(runtime.identities.identity)
    reader = _reader(
        runtime,
        sources=replace(runtime.sources, runtime_identities=identities),
    )
    runtime.statements.clear()
    pending = asyncio.create_task(reader.providers(runtime.context))
    assert await asyncio.to_thread(identities.started.wait, 5)
    statements_after_initial_authorization = tuple(runtime.statements)

    pending.cancel()
    await asyncio.sleep(0)
    assert not pending.done()
    assert tuple(runtime.statements) == statements_after_initial_authorization
    identities.release.set()
    with pytest.raises(asyncio.CancelledError):
        await pending

    assert tuple(runtime.statements) == statements_after_initial_authorization
    assert identities.calls == 1


async def test_backwards_clock_is_denied_before_external_identity(runtime: Runtime) -> None:
    now = runtime.clock.now()
    clock = ScriptedClock(now, now - timedelta(microseconds=1))

    with pytest.raises(PermissionError, match="owner_provider_budget_unavailable"):
        await _reader(runtime, clock=clock).providers(runtime.context)

    assert runtime.identities.calls == 0


async def test_owner_expiry_during_terminal_authority_await_denies_publication(
    runtime: Runtime,
) -> None:
    authority = TerminalBlockingAuthority(runtime.authority)
    pending = asyncio.create_task(_reader(runtime, authority=authority).budget(runtime.context))
    await asyncio.wait_for(authority.started.wait(), timeout=5)
    runtime.clock.current = runtime.context.principal.idle_expires_at
    authority.release.set()

    with pytest.raises(PermissionError, match="owner_provider_budget_unavailable"):
        await pending

    assert authority.calls == 3


@pytest.mark.parametrize("boundary", ("activation", "price", "fx", "review", "owner"))
async def test_publication_at_each_expiry_boundary_is_denied(
    runtime: Runtime,
    boundary: str,
) -> None:
    now = runtime.clock.now()
    sources = runtime.sources
    context = runtime.context
    method = "budget"
    if boundary == "activation":
        expires_at = now + timedelta(minutes=5)
        method = "providers"
    elif boundary == "price":
        _without_activation(runtime)
        expires_at = now + timedelta(minutes=5)
        catalog = sources.price_catalog
        sources = replace(
            sources,
            price_catalog=PriceCatalog(
                prices=tuple(
                    replace(record, expires_at=expires_at) if record.category == "stt" else record
                    for record in catalog.prices
                ),
                fx=catalog.fx,
            ),
        )
    elif boundary == "fx":
        _without_activation(runtime)
        expires_at = now + timedelta(minutes=5)
        catalog = sources.price_catalog
        assert catalog.fx is not None
        sources = replace(
            sources,
            price_catalog=PriceCatalog(
                prices=catalog.prices,
                fx=replace(catalog.fx, expires_at=expires_at),
            ),
        )
    elif boundary == "review":
        _without_activation(runtime)
        expires_at = now + timedelta(days=1)
        context = _retime_context(
            runtime,
            idle_expires_at=now + timedelta(days=2),
            absolute_expires_at=now + timedelta(days=2),
        )
        catalog = sources.price_catalog
        sources = replace(
            sources,
            price_catalog=PriceCatalog(
                prices=tuple(
                    replace(record, expires_at=now + timedelta(days=2)) for record in catalog.prices
                ),
                fx=None
                if catalog.fx is None
                else replace(catalog.fx, expires_at=now + timedelta(days=2)),
            ),
        )
    else:
        _without_activation(runtime)
        expires_at = context.principal.idle_expires_at
    clock = ScriptedClock(now, now, now, now, now, expires_at)
    reader = _reader(runtime, sources=sources, clock=clock)

    with pytest.raises(PermissionError, match="owner_provider_budget_unavailable"):
        await getattr(reader, method)(context)


async def test_singapore_month_rollover_is_a_publication_boundary(runtime: Runtime) -> None:
    _without_activation(runtime)
    before_rollover = datetime(2026, 9, 30, 15, 59, 59, tzinfo=UTC)
    rollover = before_rollover + timedelta(seconds=1)
    context = _retime_context(
        runtime,
        idle_expires_at=rollover + timedelta(hours=2),
        absolute_expires_at=rollover + timedelta(hours=2),
    )
    clock = ScriptedClock(
        before_rollover,
        before_rollover,
        before_rollover,
        before_rollover,
        before_rollover,
        rollover,
    )

    with pytest.raises(PermissionError, match="owner_provider_budget_unavailable"):
        await _reader(runtime, clock=clock).budget(context)


async def test_unreadable_actual_accounting_is_null_not_zero(runtime: Runtime) -> None:
    reservation_id = _seed_reservation(runtime, state="settled", amount=25_000_000)
    with runtime.engine.begin() as transaction:
        transaction.exec_driver_sql("PRAGMA ignore_check_constraints=ON")
        transaction.exec_driver_sql(
            "UPDATE budget_reservations SET charged_micros_sgd=NULL WHERE id=?",
            (str(reservation_id),),
        )
        transaction.exec_driver_sql("PRAGMA ignore_check_constraints=OFF")

    result = await _reader(runtime).budget(runtime.context)

    assert result.spent_micros_sgd is None
    assert result.reserved_micros_sgd is None
    assert result.projected_micros_sgd is None
    assert result.accounting_state == "unavailable"
    assert result.state == "unavailable"


async def test_overflowing_accounting_is_null_not_truncated(
    runtime: Runtime,
    monkeypatch: Any,
) -> None:
    def overflow(*args: Any, **kwargs: Any) -> None:
        raise OverflowError("synthetic aggregate overflow detail")

    monkeypatch.setattr(reader_views, "read_budget_accounting_snapshot", overflow)

    result = await _reader(runtime).budget(runtime.context)

    assert result.spent_micros_sgd is None
    assert result.reserved_micros_sgd is None
    assert result.projected_micros_sgd is None
    assert result.accounting_state == "unavailable"
    assert result.state == "unavailable"


async def test_unreadable_accounting_with_invalid_freeze_remains_hard_stopped(
    runtime: Runtime,
) -> None:
    reservation_id = _seed_reservation(runtime, state="settled", amount=25_000_000)
    _seed_freeze(
        runtime,
        reason="estimate_overrun",
        reservation_id=reservation_id,
        malformed=True,
    )
    with runtime.engine.begin() as transaction:
        transaction.exec_driver_sql("PRAGMA ignore_check_constraints=ON")
        transaction.exec_driver_sql(
            "UPDATE budget_reservations SET charged_micros_sgd=NULL WHERE id=?",
            (str(reservation_id),),
        )
        transaction.exec_driver_sql("PRAGMA ignore_check_constraints=OFF")

    result = await _reader(runtime).budget(runtime.context)

    assert result.spent_micros_sgd is None
    assert result.projected_micros_sgd is None
    assert result.accounting_state == "unavailable"
    assert result.freeze.state == "invalid"
    assert result.state == "hard_stopped"


async def test_freeze_reservation_month_mismatch_is_invalid_and_stopped(
    runtime: Runtime,
) -> None:
    reservation_id = _seed_reservation(runtime, state="settled", amount=25_000_000)
    with runtime.engine.begin() as transaction:
        transaction.exec_driver_sql(
            "UPDATE budget_reservations SET month_key='2026-08' WHERE id=?",
            (str(reservation_id),),
        )
    _seed_freeze(runtime, reason="estimate_overrun", reservation_id=reservation_id)

    result = await _reader(runtime).budget(runtime.context)

    assert result.spent_micros_sgd == 0
    assert result.projected_micros_sgd == 0
    assert result.accounting_state == "unknown"
    assert result.freeze.state == "invalid"
    assert result.state == "hard_stopped"


@pytest.mark.parametrize(
    ("amount", "expected"),
    (
        (100_000_000, "ok"),
        (150_000_000, "soft_warning"),
        (150_000_001, "hard_stopped"),
    ),
    ids=("soft-equality", "hard-equality", "above-hard"),
)
async def test_budget_cap_equality_preserves_guard_comparison(
    runtime: Runtime,
    amount: int,
    expected: str,
) -> None:
    _seed_reservation(runtime, state="settled", amount=amount)

    result = await _reader(runtime).budget(runtime.context)

    assert result.projected_micros_sgd == amount
    assert result.state == expected


@pytest.mark.parametrize(
    "reason",
    (
        "provider_usage_partial_unknown_overage",
        "provider_usage_missing_unknown_overage",
        "provider_usage_out_of_range_unknown_overage",
        "budget_total_missing_unknown_overage",
        "budget_total_invalid_unknown_overage",
        "hard_cap_actual_exceeded",
        "estimate_overrun",
        "privacy_shield",
        "deployment_lifecycle",
    ),
)
async def test_every_valid_freeze_reason_stops_even_below_cap(
    runtime: Runtime,
    reason: str,
) -> None:
    reservation_id = _seed_reservation(runtime, state="settled", amount=25_000_000)
    _seed_freeze(runtime, reason=reason, reservation_id=reservation_id)

    result = await _reader(runtime).budget(runtime.context)

    assert result.projected_micros_sgd == 25_000_000
    assert result.freeze.state == "present"
    assert result.freeze.reason_code == reason
    assert result.state == "hard_stopped"
    expected_accounting = "unknown" if reason.endswith("_unknown_overage") else "recorded"
    assert result.accounting_state == expected_accounting


async def test_malformed_present_freeze_stops_and_retains_recorded_floor(
    runtime: Runtime,
) -> None:
    reservation_id = _seed_reservation(runtime, state="settled", amount=25_000_000)
    _seed_freeze(
        runtime,
        reason="estimate_overrun",
        reservation_id=reservation_id,
        malformed=True,
    )

    result = await _reader(runtime).budget(runtime.context)

    assert result.spent_micros_sgd == 25_000_000
    assert result.projected_micros_sgd == 25_000_000
    assert result.freeze.state == "invalid"
    assert result.freeze.reason_code is result.freeze.recorded_at is None
    assert result.accounting_state == "unknown"
    assert result.state == "hard_stopped"
