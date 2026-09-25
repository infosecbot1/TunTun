import json
from uuid import uuid4

import pytest
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
from tuntun_core.services.providers.privacy_admission import RoutePrivacyPermit
from tuntun_core.services.providers.route_authorization import RouteAuthorizationService
from tuntun_privacy_atomic import GENERATION_MAX

from tests.integration.providers.test_route_authorization_once import (
    _authorization_artifact_counts,
    _seed_sql_route_prerequisites,
    _sql_route_service,
    _stored_envelope,
)

pytest_plugins = ("tests.fixtures.provider_routes",)


def _open_authority(initial_generation=1):
    authority = PrivacyAuthorityStore(uuid4(), initial_generation=initial_generation)
    authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
    return authority


def _service(factory, request, clock, authority):
    prerequisites = _sql_route_service(factory, request, clock)._prerequisites
    return RouteAuthorizationService(factory, prerequisites, clock, privacy_authority=authority)


@pytest.mark.asyncio
@pytest.mark.parametrize("closed", (False, True))
async def test_native_state_overrides_valid_sql_receipt(
    route_uow_factory, provider_route_request, route_clock, closed
):
    await _seed_sql_route_prerequisites(route_uow_factory, provider_route_request, route_clock)
    authority = PrivacyAuthorityStore(uuid4())
    if not closed:
        authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
    service = _service(route_uow_factory, provider_route_request, route_clock, authority)
    if closed:
        with pytest.raises(PermissionError, match="route_invalidated:privacy"):
            await service.authorize(provider_route_request)
    else:
        route = await service.authorize(provider_route_request)
        assert route.privacy_receipt_id == provider_route_request.privacy_receipt_id


@pytest.mark.asyncio
async def test_binding_persisted_and_consumed_once(
    route_uow_factory, provider_route_request, provider_route_consumption, route_clock, monkeypatch
):
    await _seed_sql_route_prerequisites(route_uow_factory, provider_route_request, route_clock)
    authority = _open_authority()
    service = _service(route_uow_factory, provider_route_request, route_clock, authority)
    route = await service.authorize(provider_route_request)
    _, envelope = await _stored_envelope(route_uow_factory, route.authorization_id)
    snapshot = authority.state_snapshot()
    assert envelope.privacy_binding.process_epoch == snapshot.process_epoch
    assert envelope.privacy_binding.generation == str(snapshot.generation)
    assert envelope.privacy_binding.raw_word == str(snapshot.raw_word)
    from tuntun_core.services.providers import route_authorization

    original = route_authorization.capture_privacy_permit
    retained = []

    def capture(store):
        permit = original(store)
        retained.append(permit)
        return permit

    monkeypatch.setattr(route_authorization, "capture_privacy_permit", capture)
    permit = await service.consume(route.authorization_id, provider_route_consumption)
    assert type(permit) is RoutePrivacyPermit
    assert retained == [permit] and retained[0] is permit
    assert permit.authority is authority and permit.binding == envelope.privacy_binding
    with pytest.raises(PermissionError, match="route_authorization_consumed"):
        await service.consume(route.authorization_id, provider_route_consumption)
    assert await service.count_consumptions(route.authorization_id) == 1


class _HookUow:
    def __init__(self, inner, hook, stage):
        self.inner, self.hook, self.stage = inner, hook, stage

    def __getattr__(self, name):
        return getattr(self.inner, name)

    async def __aenter__(self):
        await self.inner.__aenter__()
        return self

    async def __aexit__(self, *args):
        result = await self.inner.__aexit__(*args)
        if self.stage == "exit":
            self.hook()
        return result

    async def commit(self):
        await self.inner.commit()
        if self.stage == "commit":
            self.hook()


class _HookPrerequisites:
    def __init__(self, inner, hook, stage):
        self.inner, self.hook, self.stage = inner, hook, stage

    def __getattr__(self, name):
        return getattr(self.inner, name)

    async def require_current_subject_authority(self, *args):
        result = await self.inner.require_current_subject_authority(*args)
        if self.stage == "subject":
            self.hook()
        return result

    async def require_current_consent(self, *args):
        await self.inner.require_current_consent(*args)
        if self.stage == "consent":
            self.hook()


@pytest.mark.asyncio
@pytest.mark.parametrize("operation", ("authorize", "consume"))
@pytest.mark.parametrize("stage", ("subject", "consent", "commit", "exit"))
@pytest.mark.parametrize("reopen", (False, True))
async def test_closure_across_awaits_fences_retained_binding(
    route_uow_factory,
    provider_route_request,
    provider_route_consumption,
    route_clock,
    operation,
    stage,
    reopen,
):
    await _seed_sql_route_prerequisites(route_uow_factory, provider_route_request, route_clock)
    authority = _open_authority()
    service = _service(route_uow_factory, provider_route_request, route_clock, authority)
    route = None
    if operation == "consume":
        route = await service.authorize(provider_route_request)

    def close():
        authority.close_and_capture()
        if reopen:
            authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())

    service._uow_factory = lambda: _HookUow(route_uow_factory(), close, stage)
    service._prerequisites = _HookPrerequisites(service._prerequisites, close, stage)
    with pytest.raises(PermissionError, match="route_invalidated:privacy"):
        if operation == "authorize":
            await service.authorize(provider_route_request)
        else:
            await service.consume(route.authorization_id, provider_route_consumption)
    durable = int(stage in {"commit", "exit"})
    if operation == "authorize":
        assert await _authorization_artifact_counts(route_uow_factory) == (durable, durable)
    else:
        service._uow_factory = route_uow_factory
        assert await service.count_consumptions(route.authorization_id) == durable


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", ("epoch", "generation", "bound_to_unbound", "unbound_to_bound"))
async def test_mismatched_persisted_binding_cannot_be_consumed(
    route_uow_factory, provider_route_request, provider_route_consumption, route_clock, mode
):
    await _seed_sql_route_prerequisites(route_uow_factory, provider_route_request, route_clock)
    authority = _open_authority()
    issuer = _service(
        route_uow_factory,
        provider_route_request,
        route_clock,
        None if mode == "unbound_to_bound" else authority,
    )
    route = await issuer.authorize(provider_route_request)
    if mode == "generation":
        authority.close_and_capture()
        authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
    consumer_authority = _open_authority() if mode == "epoch" else authority
    consumer = _service(
        route_uow_factory,
        provider_route_request,
        route_clock,
        None if mode == "bound_to_unbound" else consumer_authority,
    )
    with pytest.raises(PermissionError, match="route_invalidated:privacy"):
        await consumer.consume(route.authorization_id, provider_route_consumption)
    assert await consumer.count_consumptions(route.authorization_id) == 0


@pytest.mark.asyncio
async def test_explicit_unbound_mode_returns_none(
    route_uow_factory, provider_route_request, provider_route_consumption, route_clock
):
    await _seed_sql_route_prerequisites(route_uow_factory, provider_route_request, route_clock)
    service = _service(route_uow_factory, provider_route_request, route_clock, None)
    route = await service.authorize(provider_route_request)
    assert await service.consume(route.authorization_id, provider_route_consumption) is None


@pytest.mark.asyncio
@pytest.mark.parametrize("bound", (False, True))
async def test_legacy_envelope_without_binding_preserves_explicit_unbound_mode(
    route_uow_factory, provider_route_request, provider_route_consumption, route_clock, bound
):
    await _seed_sql_route_prerequisites(route_uow_factory, provider_route_request, route_clock)
    service = _service(route_uow_factory, provider_route_request, route_clock, None)
    route = await service.authorize(provider_route_request)
    raw, _ = await _stored_envelope(route_uow_factory, route.authorization_id)
    legacy = json.loads(raw)
    del legacy["privacy_binding"]
    async with route_uow_factory() as uow:
        await uow.run_sync(
            lambda tx: (
                tx.exec_driver_sql(
                    "UPDATE runtime_settings SET value_json = ? WHERE key = ?",
                    (
                        canonical_mapping_bytes(legacy).decode(),
                        f"route.authorization.{route.authorization_id}",
                    ),
                ).rowcount
            )
        )
        await uow.commit()
    if bound:
        service = _service(
            route_uow_factory, provider_route_request, route_clock, _open_authority()
        )
        with pytest.raises(PermissionError, match="route_invalidated:privacy"):
            await service.consume(route.authorization_id, provider_route_consumption)
    else:
        assert await service.consume(route.authorization_id, provider_route_consumption) is None


@pytest.mark.asyncio
@pytest.mark.parametrize("generation", ((1 << 53) + 1, GENERATION_MAX - 1))
async def test_full_range_native_sql_roundtrip(
    route_uow_factory, provider_route_request, provider_route_consumption, route_clock, generation
):
    await _seed_sql_route_prerequisites(route_uow_factory, provider_route_request, route_clock)
    authority = _open_authority(generation)
    service = _service(route_uow_factory, provider_route_request, route_clock, authority)
    route = await service.authorize(provider_route_request)
    _, envelope = await _stored_envelope(route_uow_factory, route.authorization_id)
    permit = await service.consume(route.authorization_id, provider_route_consumption)
    assert permit.binding == envelope.privacy_binding
    assert permit.binding.generation == str(authority.state_snapshot().generation)
    assert permit.binding.raw_word == str(authority.state_snapshot().raw_word)
    assert await service.count_consumptions(route.authorization_id) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "field,value",
    (
        ("generation", "01"),
        ("generation", str(GENERATION_MAX + 1)),
        ("raw_word", str(1 << 64)),
        ("raw_word", "١"),
        ("raw_word", 4),
    ),
)
async def test_malformed_persisted_decimal_binding_rejects(
    route_uow_factory, provider_route_request, provider_route_consumption, route_clock, field, value
):
    await _seed_sql_route_prerequisites(route_uow_factory, provider_route_request, route_clock)
    service = _service(route_uow_factory, provider_route_request, route_clock, _open_authority())
    route = await service.authorize(provider_route_request)
    raw, _ = await _stored_envelope(route_uow_factory, route.authorization_id)
    invalid = json.loads(raw)
    invalid["privacy_binding"][field] = value
    async with route_uow_factory() as uow:
        await uow.run_sync(
            lambda tx: (
                tx.exec_driver_sql(
                    "UPDATE runtime_settings SET value_json = ? WHERE key = ?",
                    (
                        canonical_mapping_bytes(invalid).decode(),
                        f"route.authorization.{route.authorization_id}",
                    ),
                ).rowcount
            )
        )
        await uow.commit()
    with pytest.raises(PermissionError, match="route_authorization_corrupt"):
        await service.consume(route.authorization_id, provider_route_consumption)
    assert await service.count_consumptions(route.authorization_id) == 0
