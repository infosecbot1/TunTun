from contextlib import asynccontextmanager
from types import SimpleNamespace
from uuid import uuid4

import pytest
from tuntun_contracts.budget import LlmUsageUnits
from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
from tuntun_core.services.providers.gateway import (
    ProviderGateway,
    ProviderNotSentError,
    ProviderUsageObservation,
)
from tuntun_core.services.providers.privacy_admission import (
    RoutePrivacyBindingV1,
    RoutePrivacyPermit,
    capture_privacy_permit,
    require_privacy_binding,
)
from tuntun_privacy_atomic import GENERATION_MAX

pytest_plugins = ("tests.fixtures.provider_egress",)


@pytest.mark.asyncio
@pytest.mark.parametrize("stream", (False, True))
@pytest.mark.parametrize("stage", ("accounting", "network_start", "open", "unbound", "invalid"))
@pytest.mark.parametrize("reopen", (False, True))
async def test_gateway_fences_native_permit_and_terminalizes(
    route, consumption, redaction_receipt_id, route_clock, stream, stage, reopen
):
    authority = PrivacyAuthorityStore(uuid4())
    authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
    permit = None if stage == "unbound" else capture_privacy_permit(authority)
    if stage == "invalid":
        permit = SimpleNamespace(require_current=lambda: None)
    events = []

    def mutate(where):
        if stage == where:
            authority.close_and_capture()
            if reopen:
                authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())

    class Authorizer:
        async def consume(self, *_args):
            return permit

    class Budget:
        async def mark_sent(self, *_args):
            events.append("mark_sent")

        async def require_accounting_context(self, *_args):
            mutate("accounting")
            return SimpleNamespace(
                category="llm",
                primary_accounting_basis="provider_reported_exact",
                usage_ceiling=LlmUsageUnits(category="llm", input_tokens=2, output_tokens=2),
                missing_evidence_policy="freeze_unknown_overage",
            )

    class Calls:
        async def begin(self, *_args):
            events.append("claim")
            return uuid4()

        async def mark_network_invocation_starting(self, *_args):
            events.append("network_start")
            mutate("network_start")

        async def finish(self, _id, outcome, _route, receipt):
            events.append((outcome, receipt is not None))

    class Evidence:
        def attest_provider_usage(self, **_kwargs):
            return SimpleNamespace(receipt_id=uuid4())

    async def invoke():
        events.append("network")
        return "ok"

    @asynccontextmanager
    async def open_response():
        events.append("network")
        yield "ok"

    async def observe(_response):
        return ProviderUsageObservation(
            LlmUsageUnits(category="llm", input_tokens=1, output_tokens=1), "response_1"
        )

    gateway = ProviderGateway(Authorizer(), Budget(), Calls(), Evidence(), route_clock)

    async def dispatch():
        if stream:
            async with gateway.open_stream(
                route, consumption, redaction_receipt_id, open_response, observe
            ) as lease:
                await lease.finalize()
        else:
            await gateway.send(route, consumption, redaction_receipt_id, invoke, observe)

    if stage == "invalid":
        with pytest.raises(ProviderNotSentError) as caught:
            await dispatch()
        assert type(caught.value.cause) is TypeError
        assert events == []
    elif stage in {"accounting", "network_start"}:
        with pytest.raises(PermissionError, match="route_invalidated:privacy"):
            await dispatch()
        assert "network" not in events
        assert events[-1] == ("ambiguous", False)
        assert ("network_start" in events) == (stage == "network_start")
    else:
        await dispatch()
        assert events.count("network") == 1
        assert events[-1] == ("succeeded", True)


@pytest.mark.parametrize(
    "field,value",
    (
        ("generation", True),
        ("generation", 0),
        ("generation", "0"),
        ("generation", str(GENERATION_MAX + 1)),
        ("raw_word", True),
        ("raw_word", -1),
        ("raw_word", 1 << 64),
        ("process_epoch", "not-a-uuid"),
    ),
)
def test_binding_rejects_invalid_types_and_ranges(field, value):
    data = dict(process_epoch=uuid4(), generation="1", raw_word="4")
    data[field] = value
    with pytest.raises((TypeError, ValueError)):
        RoutePrivacyBindingV1(**data)


def test_permit_capture_exact_types_and_freshness():
    authority = PrivacyAuthorityStore(uuid4())
    with pytest.raises(PermissionError, match="route_invalidated:privacy"):
        capture_privacy_permit(authority)
    with pytest.raises(TypeError):
        capture_privacy_permit(SimpleNamespace(state_snapshot=authority.state_snapshot))
    authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
    permit = capture_privacy_permit(authority)
    assert permit is not None
    permit.require_current()
    require_privacy_binding(permit, permit.binding)
    require_privacy_binding(None, None)
    for left, right in ((None, permit.binding), (permit, None)):
        with pytest.raises(PermissionError, match="route_invalidated:privacy"):
            require_privacy_binding(left, right)
    with pytest.raises(TypeError):
        RoutePrivacyPermit(object(), permit.binding)
    with pytest.raises(TypeError):
        RoutePrivacyPermit(authority, object())
    with pytest.raises(PermissionError, match="route_invalidated:privacy"):
        RoutePrivacyPermit(authority, permit.binding.model_copy(update={"raw_word": "0"}))
    authority.close_and_capture()
    authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
    with pytest.raises(PermissionError, match="route_invalidated:privacy"):
        permit.require_current()
    assert authority.database_calls == 0 and authority.filesystem_calls == 0


@pytest.mark.parametrize("generation", ((1 << 53) + 1, GENERATION_MAX - 1))
def test_full_range_native_capture(generation):
    authority = PrivacyAuthorityStore(uuid4(), initial_generation=generation)
    authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
    permit = capture_privacy_permit(authority)
    assert permit.binding.generation == str(generation)
    assert permit.binding.raw_word == str(authority.state_snapshot().raw_word)
    permit.require_current()
    authority.close_and_capture()
    with pytest.raises(PermissionError, match="route_invalidated:privacy"):
        permit.require_current()


@pytest.mark.parametrize("field", ("generation", "raw_word"))
@pytest.mark.parametrize(
    "value",
    (
        1,
        True,
        None,
        1.0,
        "",
        "+1",
        "-1",
        " 1",
        "1 ",
        "01",
        "00",
        "1\n",
        "١",
        "１",
        "1e2",
        "1.0",
        "9" * 21,
    ),
)
def test_binding_requires_canonical_ascii_decimal_strings(field, value):
    values = dict(process_epoch=uuid4(), generation="1", raw_word="0")
    values[field] = value
    with pytest.raises((TypeError, ValueError)):
        RoutePrivacyBindingV1(**values)


@pytest.mark.parametrize(
    "generation,raw_word",
    (
        ("1", "0"),
        (str(GENERATION_MAX), str((1 << 64) - 1)),
    ),
)
def test_binding_accepts_full_canonical_decimal_ranges(generation, raw_word):
    binding = RoutePrivacyBindingV1(process_epoch=uuid4(), generation=generation, raw_word=raw_word)
    assert binding.generation == generation and binding.raw_word == raw_word


def test_binding_rejects_raw_word_string_overflow():
    with pytest.raises(ValueError):
        RoutePrivacyBindingV1(process_epoch=uuid4(), generation="1", raw_word=str(1 << 64))
