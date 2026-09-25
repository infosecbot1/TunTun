# Four genuine family writer rollback boundaries

2026-09-25. Source-only proposal against the applied
`tests/fixtures/owner_lockout_family.py` and both applied writer implementations.
ROOT owns every Python edit/runtime/native check. No source edits outside this
Markdown, Git, network, installed authentication or cleanup were performed.

## Exact finite scope

Four cases, no cross-product beyond the two writers:

1. Actual profile writer: consume genuine fresh grant, delegate the real family
   guard successfully, advance the fixture clock 121 seconds, then deny at the
   writer's final existing passkey check and roll back.
2. Actual action coordinator/local enrollment provider: same 121-second boundary.
3. Actual action enrollment: after the real guard succeeds, inject a privacy
   denial only when the writer invokes its final privacy check; roll back.
4. Actual profile writer: issue the genuine fresh grant first, advance the actual
   current SQL recovery epoch, then prove the real guard denies while the ordinary
   passkey grant was genuinely consumed in the same original and rolls back.

All cases use actual phase-5 qualification and replacement-key WebAuthn grants.
No phase-4 principal/grant, fake guard allow, edited receipt or seeded AuthContext.
Full SQL snapshots are taken **after** genuine setup/grant issuance and any explicit
epoch mutation, so equality proves the failing writer has no committed effect.

The real FACE consent producer used by the existing enrollment helper returns
`expires_at=None`: `ConsentService._grant_in_active_uow` assigns an expiry only for
`CHILD_DURABLE_MEMORY` (`services/identity/consent.py:374–378`). Accordingly this
bounded set covers **final privacy** instead of inventing an expiring FACE receipt.
The privacy test is explicit negative fault injection, not a claim that a physical
or native privacy activation was exercised. It delegates the existing privacy check
and never supplies a new allow.

## Complete proposed test module

Create `tests/integration/storage/test_owner_lockout_family_writer_boundaries.py`
with this complete code. It reuses the applied positive writer helpers; no fixture
or production modification is needed for these four proposed tests.

```python
from __future__ import annotations

from datetime import timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest
from tuntun_contracts.actions import IdentityActionDraft
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_core.services.actions.parameter_binding import enrollment_request_parameters
from tuntun_core.services.auth.owner_lockout_family import OwnerLockoutFamilyQualificationGuard
from tuntun_core.services.identity.enrollment import EnrollmentDenied, EnrollmentService

from tests.fixtures.owner_lockout_custody import owner_custody_for, require_owner_observation
from tests.fixtures.owner_lockout_family import (
    fresh_passkey_grant,
    observe_family_writer,
    profile_command,
    profile_draft,
    qualified_family,
    read_grant,
)
from tests.integration.storage.test_owner_lockout_family_enrollment import (
    _grant_current_owner_face,
)
from tests.owner_lockout_support import _canonical_await, _canonical_sql

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.parametrize("lockout_case", ["reservation_inputs"], indirect=True),
]


async def _prepare_enrollment(ready, monkeypatch):
    case = ready.case
    owner, consent = await _grant_current_owner_face(case, ready, monkeypatch)
    assert consent.expires_at is None
    fields = SimpleNamespace(
        subject_id=owner.id,
        modality="face",
        expected_profile_version=owner.version,
        expected_consent_receipt_id=consent.id,
        reenrollment_days=180,
    )
    draft = IdentityActionDraft(
        proposal_id=uuid4(),
        schema_version="1.0",
        action_name="identity.enroll",
        resource_type="identity",
        resource_id=owner.id,
        subject_id=owner.id,
        modality=fields.modality,
        expected_profile_version=fields.expected_profile_version,
        expected_consent_receipt_id=fields.expected_consent_receipt_id,
        reenrollment_days=fields.reenrollment_days,
        parameters_commitment=case.actions.parameters.commit_private(
            "action.parameters", canonical_mapping_bytes(enrollment_request_parameters(fields))
        ),
        uncertainty_micros=0,
        expires_at=case.clock.now() + timedelta(seconds=120),
        idempotency_key=uuid4(),
    )
    return await fresh_passkey_grant(ready, monkeypatch, draft, sign_count=3)


async def _require_denied_writer_rollback(
    ready,
    prepared,
    monkeypatch,
    *,
    kind,
    boundary,
    error_type,
    message,
    command=None,
):
    assert kind in {"profile", "enrollment"}
    assert boundary in {"clock", "privacy", "qualification"}
    case = ready.case
    guard = case.services.profiles._lockout_family
    assert type(guard) is OwnerLockoutFamilyQualificationGuard
    assert case.services.enrollments._lockout_family is guard
    before = await _canonical_await(case.factory, case.snapshot())
    assert await read_grant(case, prepared.grant.step_up_grant_id) == prepared.row
    assert prepared.row["consumed_at"] is prepared.row["revoked_at"] is None
    assert prepared.grant.expires_at > case.clock.now()
    external_calls = list(case.actions.endpoint.calls)
    custody = owner_custody_for(case.factory)
    start = len(custody["originals"])
    guard_attempts, privacy_checks = [], []
    privacy_closed = False
    with monkeypatch.context() as patch:
        observed = observe_family_writer(ready, prepared, patch, kind=kind)
        # The applied observer delegates to the actual guard and verifies its
        # receipt. Capture that observer, never replace the guard's success.
        actual_guard = (
            OwnerLockoutFamilyQualificationGuard.require_lockout_recovery_qualified_in_uow
        )
        actual_privacy = EnrollmentService._require_privacy_open

        async def after_actual_guard(service, original, **kwargs):
            nonlocal privacy_closed
            if service is guard:
                guard_attempts.append(original)
            receipt = await actual_guard(service, original, **kwargs)
            if service is guard:
                assert receipt == ready.qualified.receipt
                assert receipt.execution_provenance == "offline_fixture"
                assert len(observed.consumed) == len(observed.qualifications) == 1
                assert observed.consumed[0][0] is original
                if boundary == "clock":
                    case.clock.advance(timedelta(seconds=121))
                    assert case.clock.now() - observed.consumed[0][1].consumed_at > timedelta(
                        seconds=120
                    )
                    observed.events.append("clock_advanced_after_actual_guard")
                elif boundary == "privacy":
                    privacy_closed = True
                    observed.events.append("privacy_closed_after_actual_guard")
            return receipt

        def require_privacy(service):
            # Preserve the existing check. Inject only a later denial, never an
            # open-state result or permission to pass the real family guard.
            actual_privacy(service)
            if service is case.services.enrollments:
                privacy_checks.append(privacy_closed)
                if privacy_closed:
                    raise PermissionError("privacy_authority_closed")

        patch.setattr(
            OwnerLockoutFamilyQualificationGuard,
            "require_lockout_recovery_qualified_in_uow",
            after_actual_guard,
        )
        if boundary == "privacy":
            assert kind == "enrollment"
            patch.setattr(EnrollmentService, "_require_privacy_open", require_privacy)
        with pytest.raises(error_type, match=message):
            if kind == "profile":
                assert command is not None
                await _canonical_await(
                    case.factory,
                    case.services.mutations.create_profile(
                        command, prepared.grant.step_up_grant_id
                    ),
                )
            else:
                await _canonical_await(
                    case.factory,
                    case.actions.coordinator.execute(
                        prepared.staged.proposal_id, prepared.grant.step_up_grant_id
                    ),
                )

        assert len(observed.originals) == len(observed.leases) == 1
        original = observed.originals[0]
        assert guard_attempts == [original]
        assert len(observed.consumed) == 1 and observed.consumed[0][0] is original
        assert observed.consumed[0][1].grant_id == prepared.grant.step_up_grant_id
        assert observed.inserts == observed.audits == []
        prefix = [
            "lease_acquired", "allocated", "bound", "native_entry", "entered",
            "grant_consumed",
        ]
        if boundary == "qualification":
            assert observed.qualifications == []
        else:
            assert len(observed.qualifications) == 1
            assert observed.qualifications[0] == (original, ready.qualified.receipt)
            prefix.append("qualified")
            prefix.append(
                "clock_advanced_after_actual_guard"
                if boundary == "clock"
                else "privacy_closed_after_actual_guard"
            )
        assert observed.events == prefix + [
            "close", "positive_close", "lease_exit", "lease_released",
        ]
        assert custody["originals"][start:] == [(original, observed.owners[0])]
        assert observed.owners[0] is not None and observed.owners[0].done()
        assert original.transaction_outcome.state == "rolled_back"
        assert original.transaction_outcome.exit_complete and original.terminal_release_complete
        if boundary == "privacy":
            assert privacy_checks == [False, True]
    require_owner_observation(custody)
    assert case.actions.endpoint.calls == external_calls
    # Includes authentication grant consumption, action history/receipts, family
    # rows, audit, consent and all qualification evidence: nothing committed.
    assert await _canonical_await(case.factory, case.snapshot()) == before
    assert await read_grant(case, prepared.grant.step_up_grant_id) == prepared.row


@pytest.mark.parametrize("kind", ["profile", "enrollment"])
async def test_genuine_family_writer_rechecks_passkey_after_actual_guard(
    lockout_case, monkeypatch, kind
):
    case = lockout_case
    ready = await qualified_family(case, monkeypatch)
    command = None
    if kind == "profile":
        fields, draft = profile_draft(ready)
        prepared = await fresh_passkey_grant(ready, monkeypatch, draft, sign_count=2)
        command = profile_command(fields, prepared)
        error_type, message = PermissionError, "^fresh_passkey_required$"
    else:
        prepared = await _prepare_enrollment(ready, monkeypatch)
        error_type, message = EnrollmentDenied, "^fresh_owner_passkey_required$"
    await _require_denied_writer_rollback(
        ready,
        prepared,
        monkeypatch,
        kind=kind,
        boundary="clock",
        error_type=error_type,
        message=message,
        command=command,
    )


async def test_genuine_enrollment_checks_final_privacy_after_actual_guard(
    lockout_case, monkeypatch
):
    ready = await qualified_family(lockout_case, monkeypatch)
    prepared = await _prepare_enrollment(ready, monkeypatch)
    await _require_denied_writer_rollback(
        ready,
        prepared,
        monkeypatch,
        kind="enrollment",
        boundary="privacy",
        error_type=PermissionError,
        message="^privacy_authority_closed$",
    )


async def test_genuine_profile_guard_denies_epoch_advanced_after_fresh_grant(
    lockout_case, monkeypatch
):
    case = lockout_case
    ready = await qualified_family(case, monkeypatch)
    fields, draft = profile_draft(ready)
    prepared = await fresh_passkey_grant(ready, monkeypatch, draft, sign_count=2)
    command = profile_command(fields, prepared)
    scope = ready.qualified.run.scope
    generation = ready.qualified.receipt.recovery_generation

    def advance_epoch(tx):
        changed = tx.exec_driver_sql(
            "UPDATE owner_admin_recovery_epochs SET owner_admin_recovery_generation=? "
            "WHERE household_id=? AND owner_subject_id=? AND owner_admin_recovery_generation=?",
            (generation + 1, scope.household_id, scope.owner_subject_id, generation),
        ).rowcount
        assert changed == 1

    # Same explicit isolated current-epoch negative as the existing reader suite.
    # It occurs after genuine step-up issuance, without editing any grant/receipt.
    await _canonical_await(case.factory, _canonical_sql(case.factory, advance_epoch, commit=True))
    await _require_denied_writer_rollback(
        ready,
        prepared,
        monkeypatch,
        kind="profile",
        boundary="qualification",
        error_type=PermissionError,
        message="^owner_lockout_current_qualification_required$",
        command=command,
    )
```

The epoch case deliberately advances no owner/profile/subject generation and does
not retire or alter its grant. The actual passkey consumption path checks current
subject generation and exact grant binding/time, and its update checks that same
subject generation (`services/auth/local.py:690–735`, `:2169–2176`, `:2244–2266`).
Those operations do not query `owner_admin_recovery_epochs`; the new family guard
must independently enforce that epoch. The observer must prove the passkey grant
was consumed before actual guard denial, so an earlier unrelated authorization
failure cannot accidentally satisfy this test.

No execution was performed; source review checked helper fields against the
applied `reservation_inputs` namespace and avoided `LockoutCase`-only counters.
These four tests should be run as ROOT's bounded native groups, preserving the
existing runtime limits and physical custody checks. They do not claim consent-
expiry, native privacy activation, production installed or onboarding coverage.
