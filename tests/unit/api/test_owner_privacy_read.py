import asyncio
import inspect
from dataclasses import FrozenInstanceError
from datetime import UTC, datetime
from uuid import UUID

import pytest
from fastapi import HTTPException
from tuntun_core.api import owner_reads
from tuntun_core.api.operational_dtos import PrivacyEffectStatusView, PrivacyView
from tuntun_core.api.owner_privacy_projection import project_owner_privacy
from tuntun_core.api.owner_privacy_read import OwnerPrivacyReadResult
from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore


def view():
    class Clock:
        def now(self):
            return datetime(2026, 9, 21, tzinfo=UTC)

    authority = PrivacyAuthorityStore(UUID(int=1), observation_clock=Clock())
    return project_owner_privacy(authority.observations.snapshot())


@pytest.mark.asyncio
async def test_route_preserves_order_and_reconstructs_exact_fields(monkeypatch):
    calls = []
    result = view()

    async def ordinary(*args):
        calls.append("ordinary")

    async def revalidate():
        calls.append("final_auth")

    def finalize():
        calls.append("finalize")
        return result

    async def reader(context):
        calls.append("prepare")
        return OwnerPrivacyReadResult(revalidate, finalize)

    monkeypatch.setattr(owner_reads, "revalidate_owner_request_context", ordinary)
    returned = await owner_reads.require_exact_owner_privacy_read(object(), reader, object())
    assert calls == ["prepare", "ordinary", "final_auth", "finalize"]
    assert returned == result and returned is not result
    assert all(
        a is not b for a, b in zip(returned.privacy_effects, result.privacy_effects, strict=True)
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("stage", ["prepare", "ordinary", "final_auth", "finalize"])
async def test_errors_map_only_reader_errors_and_preserve_cancellation(monkeypatch, stage):
    for error in (PermissionError("denied"), asyncio.CancelledError()):
        calls = []

        async def ordinary(*args, calls=calls, error=error):
            calls.append("ordinary")
            if stage == "ordinary":
                raise error

        async def revalidate(calls=calls, error=error):
            calls.append("final_auth")
            if stage == "final_auth":
                raise error

        def finalize(calls=calls, error=error):
            calls.append("finalize")
            if stage == "finalize":
                raise error
            return view()

        async def reader(context, calls=calls, error=error):
            calls.append("prepare")
            if stage == "prepare":
                raise error
            return OwnerPrivacyReadResult(revalidate, finalize)

        monkeypatch.setattr(owner_reads, "revalidate_owner_request_context", ordinary)
        expected = (
            type(error)
            if stage == "ordinary" or isinstance(error, asyncio.CancelledError)
            else HTTPException
        )
        with pytest.raises(expected) as caught:
            await owner_reads.require_exact_owner_privacy_read(object(), reader, object())
        if isinstance(caught.value, HTTPException):
            assert caught.value.status_code == 503
            assert caught.value.detail == {"code": "owner_read_unavailable"}
        assert calls[-1] == stage


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "poison",
    [
        "subclass",
        "extra",
        "missing",
        "list",
        "row_subclass",
        "row_extra",
        "row_missing",
        "row_value",
        "outer_value",
        "async",
    ],
)
async def test_exact_reconstruction_rejects_poison(monkeypatch, poison):
    result = view()
    coroutine = None
    if poison == "subclass":

        class Alternate(PrivacyView):
            pass

        result = Alternate.model_construct(**result.__dict__)
    elif poison == "extra":
        result.__dict__["surprise"] = True
    elif poison == "missing":
        del result.__dict__["updated_at"]
    elif poison == "list":
        result.__dict__["privacy_effects"] = list(result.privacy_effects)
    elif poison == "row_subclass":

        class Alternate(PrivacyEffectStatusView):
            pass

        result.__dict__["privacy_effects"] = (
            Alternate.model_construct(**result.privacy_effects[0].__dict__),
            *result.privacy_effects[1:],
        )
    elif poison == "row_extra":
        result.privacy_effects[0].__dict__["surprise"] = True
    elif poison == "row_missing":
        del result.privacy_effects[0].__dict__["controller"]
    elif poison == "row_value":
        result.privacy_effects[0].__dict__["privacy_generation"] = True
    elif poison == "outer_value":
        result.__dict__["edge_acknowledged"] = "no"
    else:

        async def unexpected():
            return result

        coroutine = unexpected()

    async def ordinary(*args):
        pass

    async def revalidate():
        pass

    async def reader(context):
        return OwnerPrivacyReadResult(
            revalidate, lambda: coroutine if coroutine is not None else result
        )

    monkeypatch.setattr(owner_reads, "revalidate_owner_request_context", ordinary)
    with pytest.raises(HTTPException) as caught:
        await owner_reads.require_exact_owner_privacy_read(object(), reader, object())
    assert caught.value.status_code == 503
    if coroutine is not None:
        assert inspect.getcoroutinestate(coroutine) == inspect.CORO_CLOSED


@pytest.mark.asyncio
@pytest.mark.parametrize("bad", ["old_dto", "subclass", "callback"])
async def test_bad_envelope_is_rejected_before_ordinary_auth(monkeypatch, bad):
    async def revalidate():
        pass

    pending = OwnerPrivacyReadResult(revalidate, view)
    if bad == "old_dto":
        pending = view()
    elif bad == "subclass":

        class Alternate(OwnerPrivacyReadResult):
            pass

        pending = Alternate(revalidate, view)
    else:
        object.__setattr__(pending, "revalidate", None)

    async def reader(context):
        return pending

    async def forbidden(*args):
        raise AssertionError("ordinary auth should not run")

    monkeypatch.setattr(owner_reads, "revalidate_owner_request_context", forbidden)
    with pytest.raises(HTTPException):
        await owner_reads.require_exact_owner_privacy_read(object(), reader, object())


def test_envelope_is_frozen_and_redacted():
    async def revalidate():
        pass

    pending = OwnerPrivacyReadResult(revalidate, view)
    assert repr(pending) == "OwnerPrivacyReadResult()"
    with pytest.raises(FrozenInstanceError):
        pending.finalize = None
    with pytest.raises(TypeError):
        OwnerPrivacyReadResult(None, view)
