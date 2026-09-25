# Standalone authenticated consent-read extraction plan

> For agentic workers: REQUIRED superpowers:subagent-driven-development. ROOT-only Python/runtime and no-Git rules override normal implementer/commit steps. Parallel agents provide proposals and independent reviews.

Goal: make the existing actual consent-read implementation reusable without constructing family/mutation services; this is a prerequisite to repair release composition, not completion of that script.

Implementation/evidence status: extraction, exact preservation, RED/GREEN,204unit baseline and direct accepted native reader proof applied/verified. Final broader250unit/52accepted controls and scoped statics are in .superpowers/sdd/script-capability-root-verification.md; full imported strict mypy has one missing third-party stub diagnostic. Script lifecycle acceptance is not implied.
Architecture: ConsentReadService(factory, verification port) owns the original contiguous read methods; ConsentService inherits exactly these methods and retains its existing constructor/mutation policy.
Tech: existing Python3.12/pytest/HMAC/SQLCipher and existing venv/linked worktree.

Global constraints: ROOT alone edits Python or runs ANY Python/import/pytest/mypy/ruff/native.180s process-group bound,512MiB disk floor,max2 groups; native alone. No bytecode/pytest cache. Native only existing issued_install/lockout_case. No Git writes/install/network/listeners/installedDB/credentials/nativeauth/VPN/robot/manualcleanup/quarantineclear. Scratch:/private/tmp/tuntun-script-composition.Gz8hfx.
Design: docs/superpowers/specs/2026-09-25-script-capability-composition-design.md. Previous turn PROGRESS; current baseline111 passes52500f. Other action-evidence extraction remains a separate reviewed task.

## Task1: Shared consent-read service

Files: apps/core/src/tuntun_core/services/identity/consent.py; new tests/unit/identity/test_consent_read_service.py.
Exact complete production patch: .superpowers/sdd/consent-read-extraction-delta.md first diff block (ROOT read190c30 + gap a6c1c1). Interfaces defined there: ReceiptVerifierPort.verify_fields; ReceiptSignerPort extends it; ConsentReadService(uow_factory, receipt_verifier); original ConsentService constructor stays identical. Methods below are shared, not wrappers/copies. Full mutation signer remains one mutable field; rebind behavior must remain observable.

- [x] Add the exact test file below FIRST and run its two tests through the bounded launcher. Expected FAIL: real read-only consent component required; no native runtime.
- [x] Apply the complete production diff. Compare relocated block byte-for-byte and every mutation/guest/coordinator function against captured baseline; no behavior changes.
- [x] Run new2 plus unchanged test_consent_current_assessment.py and test_consent_latest_assessment.py; expected113pass. Run existing test_consent.py mutation/guest regression after source-checking fixtures.
- [x] Independent spec/quality review of full diff and tests; fix concrete findings.
- [x] Real accepted native direct-reader positive, re-read/tamper/rollback evidence and existing owner-consent/child-trial controls, using only existing identity_base (no new owner).
- [x] Strict production mypy, focused Ruff/format, final source pins; retain full delivery goal ACTIVE.

Exact new test body (dynamic discovery produces an explicit missing-feature assertion before implementation, rather than a collection import error):

```python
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
```

Runtime commands use stored boundedBase supervisor plus .venv/bin/python -B -m pytest -q --tb=short -p no:cacheprovider --basetemp=unique followed by exact paths. Every native run waits for the previous runtime to become terminal. No full-suite claim; all native lifecycle-obstructed legacy release tests remain unexecuted until separately migrated.

Self-review: every read/mutation preservation requirement maps to the code/predicate above; no new trust or lifecycle policy. Exact production code is the referenced fully read diff, not an unspecified future helper.
