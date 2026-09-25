from __future__ import annotations

from dataclasses import replace
from datetime import timedelta, timezone
from uuid import uuid4

import pytest
from tuntun_core.domain.profile import ConsentPurpose, ConsentReceipt
from tuntun_core.services.identity.consent import (
    ConsentCurrentAssessment,
    ConsentDenied,
    _subject_consent_receipt_fields,
)


def _receipt(env, child, **changes):
    fields = dict(
        household_id=child.household_id,
        subject_id=child.id,
        purpose=ConsentPurpose.CHILD_DURABLE_MEMORY,
        actor_id=child.guardian_id,
        guardian_id=child.guardian_id,
        guardian_generation=child.guardian_generation,
        granted=True,
        policy_version="phase1-v1",
        disclosure_version="phase1-disclosure-v1",
        created_at=env.clock.now(),
        expires_at=env.clock.now() + timedelta(days=1),
    )
    fields.update(changes)
    key_id, signature = env.signer.sign_fields(
        "subject_consent_receipt", _subject_consent_receipt_fields(**fields)
    )
    return ConsentReceipt(id=uuid4(), commitment_key_id=key_id, receipt_hmac=signature, **fields)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "case", ["missing", "current", "unbounded", "future", "expired", "revoked", "guardian"]
)
async def test_authoritative_current_assessment(
    identity_env, consent_service, consent_repository, child, case
):
    now = identity_env.clock.now()
    changes = {
        "unbounded": {"expires_at": None},
        "future": {"created_at": now + timedelta(hours=1)},
        "expired": {"expires_at": now},
        "revoked": {"granted": False},
        "guardian": {"guardian_generation": child.guardian_generation + 1},
    }.get(case, {})
    receipt = _receipt(identity_env, child, **changes)
    if case != "missing":
        await consent_repository.install_latest(receipt)
    async with identity_env.uow_factory() as uow:
        assessment = await consent_service.assess_current_in_uow(
            uow, child.id, ConsentPurpose.CHILD_DURABLE_MEMORY, now
        )
        await uow.rollback()
    current = case in {"current", "unbounded"}
    assert assessment.current_receipt == (receipt if current else None)
    assert assessment.denial_reason == (
        None
        if current
        else "current_primary_guardian_consent_required"
        if case == "guardian"
        else "current_consent_required"
    )
    assert assessment.next_change_at == (
        receipt.expires_at if current else receipt.created_at if case == "future" else None
    )


@pytest.mark.asyncio
async def test_future_latest_never_falls_back_to_older_current(
    identity_env, consent_service, consent_repository, child
):
    now = identity_env.clock.now()
    await consent_repository.install_latest(_receipt(identity_env, child))
    future = _receipt(identity_env, child, created_at=now + timedelta(hours=1))
    await consent_repository.install_latest(future)
    async with identity_env.uow_factory() as uow:
        assessment = await consent_service.assess_current_in_uow(uow, child.id, future.purpose, now)
        await uow.rollback()
    assert assessment.current_receipt is None
    assert assessment.next_change_at == future.created_at


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "change",
    [
        "household_id",
        "subject_id",
        "purpose",
        "receipt_hmac",
        "guardian_generation",
        "granted",
        "created_at",
    ],
)
async def test_assessment_rejects_corrupt_or_wrong_scope_receipt(
    identity_env, consent_service, consent_repository, child, monkeypatch, change
):
    changes = {
        "household_id": uuid4(),
        "subject_id": uuid4(),
        "purpose": ConsentPurpose.FACE,
        "receipt_hmac": b"x" * 32,
        "guardian_generation": True,
        "granted": 1,
        "created_at": identity_env.clock.now().astimezone(timezone(timedelta(hours=1))),
    }
    receipt = _receipt(identity_env, child).model_copy(update={change: changes[change]})

    async def wrong_latest(*_args):
        return receipt

    monkeypatch.setattr(consent_repository, "latest", wrong_latest)
    async with identity_env.uow_factory() as uow:
        with pytest.raises((ConsentDenied, ValueError, TypeError)):
            await consent_service.assess_current_in_uow(
                uow, child.id, ConsentPurpose.CHILD_DURABLE_MEMORY, identity_env.clock.now()
            )
        await uow.rollback()


@pytest.mark.asyncio
async def test_assessment_child_purpose_rejects_adult(identity_env, consent_service, adult_a):
    async with identity_env.uow_factory() as uow:
        with pytest.raises(ConsentDenied, match="child_durable_memory_guardian_consent_required"):
            await consent_service.assess_current_in_uow(
                uow, adult_a.id, ConsentPurpose.CHILD_DURABLE_MEMORY, identity_env.clock.now()
            )
        await uow.rollback()


def test_assessment_requires_exclusive_exact_immutable_fields(identity_env, child):
    receipt = _receipt(identity_env, child)
    current = ConsentCurrentAssessment(receipt, None, receipt.expires_at)
    maximum = replace(
        current, current_receipt=receipt.model_copy(update={"guardian_generation": 2**53 - 1})
    )
    assert maximum.current_receipt.guardian_generation == 2**53 - 1
    for changes in (
        {"denial_reason": "current_consent_required"},
        {"current_receipt": None},
        {"next_change_at": None},
        {"next_change_at": receipt.created_at.replace(tzinfo=None)},
        {"current_receipt": receipt.model_copy(update={"granted": 1})},
        {"current_receipt": receipt.model_copy(update={"guardian_generation": True})},
        {"current_receipt": receipt.model_copy(update={"guardian_generation": 2**53})},
    ):
        with pytest.raises((TypeError, ValueError)):
            replace(current, **changes)
    with pytest.raises(ValueError):
        ConsentCurrentAssessment(None, "unexpected", None)
    with pytest.raises(ValueError):
        ConsentCurrentAssessment(
            None, "current_primary_guardian_consent_required", receipt.expires_at
        )
    with pytest.raises(ValueError):
        ConsentCurrentAssessment(
            receipt.model_copy(update={"expires_at": receipt.created_at}), None, receipt.created_at
        )


@pytest.mark.asyncio
async def test_corrupt_future_is_authenticated_but_legacy_order_is_preserved(
    identity_env, consent_service, consent_repository, child
):
    receipt = _receipt(
        identity_env, child, created_at=identity_env.clock.now() + timedelta(hours=1)
    )
    receipt = receipt.model_copy(update={"receipt_hmac": b"x" * 32})
    await consent_repository.install_latest(receipt)
    async with identity_env.uow_factory() as uow:
        with pytest.raises(ConsentDenied, match="^consent_receipt_hmac_invalid$"):
            await consent_service.assess_current_in_uow(
                uow, child.id, receipt.purpose, identity_env.clock.now()
            )
        with pytest.raises(ConsentDenied, match="^current_consent_required$"):
            await consent_service.require_current_in_uow(
                uow, child.id, receipt.purpose, identity_env.clock.now()
            )
        await uow.rollback()
