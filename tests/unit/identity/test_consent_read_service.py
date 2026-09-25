from __future__ import annotations

from datetime import timedelta
from typing import cast
from uuid import uuid4

import pytest
from tuntun_core.domain.profile import ConsentPurpose, ConsentReceipt
from tuntun_core.services.identity import consent as consent_module
from tuntun_core.services.identity.consent import (
    ConsentDenied,
    ConsentService,
    _subject_consent_receipt_fields,
)
from tuntun_core.services.identity.runtime import HmacReceiptSigner
from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWorkFactory


def test_consent_read_component_owns_the_shared_read_implementation(identity_env):
    signer = HmacReceiptSigner(bytes(range(32)), key_id="read-component-test-v1")
    reader_type = getattr(consent_module, "ConsentReadService", None)
    assert reader_type is not None, "real read-only consent component required"
    reader = reader_type(
        cast(IdentityUnitOfWorkFactory, identity_env.uow_factory),
        signer,
    )
    assert reader._uow_factory is identity_env.uow_factory
    assert reader._signer is signer
    for name in (
        "require_current",
        "require_current_in_uow",
        "assess_current_in_uow",
        "assess_latest_in_uow",
        "_require_current_subject",
        "_require_receipt_authority",
        "require_current_hmac_valid",
        "is_current",
        "verify_receipt",
    ):
        assert getattr(ConsentService, name) is getattr(reader_type, name)
        assert name not in ConsentService.__dict__
    for name in (
        "grant",
        "grant_in_uow",
        "revoke",
        "revoke_in_uow",
        "_grant_in_active_uow",
        "_revoke_in_active_uow",
        "close",
        "aclose",
    ):
        assert not hasattr(reader, name)
    assert identity_env.consent_service._signer is identity_env.signer


@pytest.mark.asyncio
async def test_consent_read_component_authenticates_and_rereads_latest(
    identity_env, consent_repository, child
):
    signer = HmacReceiptSigner(bytes(range(32)), key_id="read-component-test-v1")
    reader_type = getattr(consent_module, "ConsentReadService", None)
    assert reader_type is not None, "real read-only consent component required"
    reader = reader_type(
        cast(IdentityUnitOfWorkFactory, identity_env.uow_factory),
        signer,
    )
    now = identity_env.clock.now()
    fields = dict(
        household_id=child.household_id,
        subject_id=child.id,
        purpose=ConsentPurpose.PRIVATE_BETA_CHILD_TRIAL,
        actor_id=child.guardian_id,
        guardian_id=child.guardian_id,
        guardian_generation=child.guardian_generation,
        granted=True,
        policy_version="phase1-v1",
        disclosure_version="phase1-disclosure-v1",
        created_at=now,
        expires_at=now + timedelta(days=1),
    )
    key_id, receipt_hmac = signer.sign_fields(
        "subject_consent_receipt", _subject_consent_receipt_fields(**fields)
    )
    receipt = ConsentReceipt(
        id=uuid4(),
        commitment_key_id=key_id,
        receipt_hmac=receipt_hmac,
        **fields,
    )
    await consent_repository.install_latest(receipt)
    assert await reader.require_current(child.id, receipt.purpose, now) == receipt
    # Rebinding the existing subclass signer must also change its read verifier.
    service = identity_env.consent_service
    original_signer = service._signer
    service._signer = signer
    try:
        assert await service.require_current(child.id, receipt.purpose, now) == receipt
    finally:
        service._signer = original_signer
    async with identity_env.uow_factory() as uow:
        current = await reader.assess_current_in_uow(uow, child.id, receipt.purpose, now)
        latest = await reader.assess_latest_in_uow(uow, child.id, receipt.purpose, now)
        assert current.current_receipt == receipt
        assert latest.state == "granted" and latest.latest_receipt == receipt
        await uow.rollback()

    corrupt_future = receipt.model_copy(
        update={
            "id": uuid4(),
            "created_at": now + timedelta(hours=1),
            "receipt_hmac": b"x" * 32,
        }
    )
    await consent_repository.install_latest(corrupt_future)
    # Current eligibility deliberately precedes authenticity in this legacy API.
    with pytest.raises(ConsentDenied, match="^current_consent_required$"):
        await reader.require_current(child.id, receipt.purpose, now)
    async with identity_env.uow_factory() as uow:
        # Assessments must authenticate even noncurrent reported receipt facts.
        with pytest.raises(ConsentDenied, match="^consent_receipt_hmac_invalid$"):
            await reader.assess_current_in_uow(uow, child.id, receipt.purpose, now)
        with pytest.raises(ConsentDenied, match="^consent_receipt_hmac_invalid$"):
            await reader.assess_latest_in_uow(uow, child.id, receipt.purpose, now)
        await uow.rollback()
