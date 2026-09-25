# owner-consent-reader incremental review task-1-v1

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/core/src/tuntun_core/services/identity/consent.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/core/src/tuntun_core/services/identity/consent.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/identity/consent.py
index 83a00f4..d6e6fa0 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/core/src/tuntun_core/services/identity/consent.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/identity/consent.py
@@ -11,20 +11,21 @@ from tuntun_contracts.audit import AuditDraft
 from tuntun_contracts.policy import AuthContext
 from tuntun_core.domain.profile import (
     ConsentPurpose,
     ConsentReceipt,
     CreateProfile,
     GrantConsent,
     GuestConsentPurpose,
     GuestDisclosureChallenge,
     GuestSessionConsentReceipt,
     Profile,
+    ProfileClass,
     RevokeConsent,
     RevokeProfile,
     UpdatePersonaTraits,
 )
 from tuntun_core.services.actions.parameter_binding import (
     ActionBindingVerifier,
     ActionParameterBindingVerifier,
     consent_parameters,
 )
 from tuntun_core.services.identity.revocation_handlers import (
@@ -107,20 +108,112 @@ class ConsentCurrentAssessment:
             "current_primary_guardian_consent_required",
         }:
             raise ValueError("consent assessment requires documented denial")
         elif (
             self.denial_reason == "current_primary_guardian_consent_required"
             and self.next_change_at is not None
         ):
             raise ValueError("fixed guardian denial cannot have time boundary")
 
 
+type ConsentLatestState = Literal[
+    "granted", "revoked", "expired", "missing", "not_yet_valid", "authority_changed"
+]
+
+
+def applicable_consent_purposes(profile_class: ProfileClass) -> tuple[ConsentPurpose, ...]:
+    if type(profile_class) is not ProfileClass:
+        raise TypeError("exact consent profile class required")
+    common = (
+        ConsentPurpose.FACE,
+        ConsentPurpose.VOICE,
+        ConsentPurpose.PERSONALIZATION,
+        ConsentPurpose.CLOUD_STT,
+        ConsentPurpose.CLOUD_REASONING,
+        ConsentPurpose.CLOUD_TTS,
+    )
+    if profile_class in {ProfileClass.OWNER, ProfileClass.ADULT}:
+        return (*common, ConsentPurpose.WEB_SEARCH)
+    if profile_class in {ProfileClass.K2, ProfileClass.N1}:
+        return (
+            *common,
+            ConsentPurpose.CHILD_DURABLE_MEMORY,
+            ConsentPurpose.PRIVATE_BETA_CHILD_TRIAL,
+        )
+    raise ValueError("stored consent profile class required")
+
+
+def _validate_latest_receipt(receipt: ConsentReceipt) -> None:
+    _validate_receipt(receipt)
+    if set(receipt.__dict__) != set(ConsentReceipt.model_fields):
+        raise ValueError("exact consent receipt fields required")
+    if any(
+        type(value) is not UUID
+        for value in (receipt.id, receipt.household_id, receipt.subject_id, receipt.actor_id)
+    ) or (receipt.guardian_id is not None and type(receipt.guardian_id) is not UUID):
+        raise TypeError("exact consent receipt UUIDs required")
+    if type(receipt.purpose) is not ConsentPurpose:
+        raise TypeError("exact consent receipt purpose required")
+    if (
+        receipt.granted
+        and receipt.expires_at is not None
+        and receipt.expires_at <= receipt.created_at
+    ):
+        raise ValueError("granted consent interval invalid")
+
+
+@dataclass(frozen=True, slots=True)
+class ConsentLatestAssessment:
+    state: ConsentLatestState
+    latest_receipt: ConsentReceipt | None
+    observed_at: datetime
+    next_change_at: datetime | None
+
+    def __post_init__(self) -> None:
+        _require_utc(self.observed_at)
+        if self.next_change_at is not None:
+            _require_utc(self.next_change_at)
+        if type(self.state) is not str or self.state not in {
+            "granted",
+            "revoked",
+            "expired",
+            "missing",
+            "not_yet_valid",
+            "authority_changed",
+        }:
+            raise ValueError("latest consent state invalid")
+        receipt = self.latest_receipt
+        if receipt is None:
+            if self.state != "missing" or self.next_change_at is not None:
+                raise ValueError("missing consent assessment invalid")
+            return
+        _validate_latest_receipt(receipt)
+        # Authority is proved by ConsentService; construction only checks coherence.
+        if self.state == "authority_changed":
+            expected_state: ConsentLatestState = "authority_changed"
+            boundary = None
+        elif not receipt.granted:
+            expected_state = "revoked"
+            boundary = None
+        elif receipt.expires_at is not None and receipt.expires_at <= self.observed_at:
+            expected_state = "expired"
+            boundary = None
+        elif receipt.created_at > self.observed_at:
+            expected_state = "not_yet_valid"
+            boundary = receipt.created_at
+        else:
+            expected_state = "granted"
+            boundary = receipt.expires_at
+        if self.state != expected_state or self.next_change_at != boundary:
+            raise ValueError("latest consent assessment incoherent")
+
+
 class ClockPort(Protocol):
     def now(self) -> datetime: ...
 
 
 class MutationScopePort(Protocol):
     def require_active_uow(self) -> IdentityUnitOfWork: ...
 
     def open(self) -> AbstractAsyncContextManager[IdentityUnitOfWork]: ...
 
 
@@ -487,20 +580,79 @@ class ConsentService:
         if receipt.created_at > now:
             # An expiry at/before creation leaves no eligible future interval.
             boundary = (
                 receipt.created_at
                 if (receipt.expires_at is None or receipt.expires_at > receipt.created_at)
                 else None
             )
             return ConsentCurrentAssessment(None, "current_consent_required", boundary)
         return ConsentCurrentAssessment(receipt, None, receipt.expires_at)
 
+    async def assess_latest_in_uow(
+        self,
+        uow: IdentityUnitOfWork,
+        subject_id: UUID,
+        purpose: ConsentPurpose,
+        now: datetime,
+    ) -> ConsentLatestAssessment:
+        if type(subject_id) is not UUID or type(purpose) is not ConsentPurpose:
+            raise TypeError("consent assessment requires exact subject and purpose")
+        _require_utc(now)
+        subject = await uow.profiles.get(subject_id)
+        if type(subject) is not Profile:
+            raise TypeError("consent assessment requires exact profile")
+        if set(subject.__dict__) != set(Profile.model_fields):
+            raise ValueError("exact consent profile fields required")
+        Profile.model_validate(subject.model_dump(mode="python", warnings=False), strict=True)
+        if (
+            any(type(value) is not UUID for value in (subject.id, subject.household_id))
+            or (subject.guardian_id is not None and type(subject.guardian_id) is not UUID)
+            or any(type(value) is not UUID for value in subject.current_consent_receipt_ids)
+            or type(subject.profile_class) is not ProfileClass
+        ):
+            raise TypeError("exact consent profile UUIDs and class required")
+        if (
+            type(subject.guardian_generation) is not int
+            or not 0 <= subject.guardian_generation <= 2**53 - 1
+        ):
+            raise ValueError("consent profile guardian generation invalid")
+        for timestamp in (
+            subject.created_at,
+            subject.updated_at,
+            subject.next_reenrollment_reminder_at,
+            subject.revoked_at,
+        ):
+            if timestamp is not None:
+                _require_utc(timestamp)
+        if subject.id != subject_id:
+            raise ConsentDenied("current_active_subject_required")
+        self._require_current_subject(subject, purpose)
+        if purpose not in applicable_consent_purposes(subject.profile_class):
+            raise ConsentDenied("applicable_consent_purpose_required")
+        receipt = await uow.consent_receipts.latest(subject_id, purpose)
+        if receipt is None:
+            return ConsentLatestAssessment("missing", None, now, None)
+        _validate_latest_receipt(receipt)
+        try:
+            self._require_receipt_authority(subject, purpose, receipt)
+        except ConsentDenied as error:
+            if str(error) == "current_primary_guardian_consent_required":
+                return ConsentLatestAssessment("authority_changed", receipt, now, None)
+            raise
+        if not receipt.granted:
+            return ConsentLatestAssessment("revoked", receipt, now, None)
+        if receipt.expires_at is not None and receipt.expires_at <= now:
+            return ConsentLatestAssessment("expired", receipt, now, None)
+        if receipt.created_at > now:
+            return ConsentLatestAssessment("not_yet_valid", receipt, now, receipt.created_at)
+        return ConsentLatestAssessment("granted", receipt, now, receipt.expires_at)
+
     @staticmethod
     def _require_current_subject(subject: Profile, purpose: ConsentPurpose) -> None:
         if not subject.active or subject.revoked_at is not None:
             raise ConsentDenied("current_active_subject_required")
         if (
             purpose is ConsentPurpose.WEB_SEARCH
             and subject.profile_class.value not in ADULT_CONSENT_CLASSES
         ):
             raise ConsentDenied("web_search_adult_self_consent_required")
         if (

## tests/unit/identity/test_consent_latest_assessment.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/tests/unit/identity/test_consent_latest_assessment.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/identity/test_consent_latest_assessment.py
index e69de29..6f8a562 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/tests/unit/identity/test_consent_latest_assessment.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/identity/test_consent_latest_assessment.py
@@ -0,0 +1,463 @@
+from __future__ import annotations
+
+from dataclasses import FrozenInstanceError, replace
+from datetime import UTC, datetime, timedelta, timezone
+from uuid import UUID, uuid4
+
+import pytest
+from tuntun_core.domain.profile import ConsentPurpose, ConsentReceipt, Profile, ProfileClass
+from tuntun_core.services.identity import consent
+
+
+def _receipt(env, subject, **changes):
+    fields = dict(
+        household_id=subject.household_id,
+        subject_id=subject.id,
+        purpose=ConsentPurpose.FACE,
+        actor_id=subject.guardian_id or subject.id,
+        guardian_id=subject.guardian_id,
+        guardian_generation=subject.guardian_generation if subject.guardian_id else None,
+        granted=True,
+        policy_version="phase1-v1",
+        disclosure_version="phase1-disclosure-v1",
+        created_at=env.clock.now(),
+        expires_at=env.clock.now() + timedelta(days=1),
+    )
+    fields.update(changes)
+    key_id, signature = env.signer.sign_fields(
+        "subject_consent_receipt", consent._subject_consent_receipt_fields(**fields)
+    )
+    return ConsentReceipt(id=uuid4(), commitment_key_id=key_id, receipt_hmac=signature, **fields)
+
+
+async def _assess(env, service, subject, *, purpose=ConsentPurpose.FACE, now=None):
+    async with env.uow_factory() as uow:
+        result = await service.assess_latest_in_uow(
+            uow, subject.id, purpose, now or env.clock.now()
+        )
+        await uow.rollback()
+        return result
+
+
+@pytest.mark.asyncio
+async def test_missing_latest_assessment(identity_env, consent_service, child):
+    now = identity_env.clock.now()
+    async with identity_env.uow_factory() as uow:
+        result = await consent_service.assess_latest_in_uow(uow, child.id, ConsentPurpose.FACE, now)
+        assert result.state == "missing" and result.latest_receipt is None
+        assert result.observed_at is now
+        assert result.next_change_at is None
+        await uow.rollback()
+
+
+@pytest.mark.parametrize(
+    "profile_class", [ProfileClass.OWNER, ProfileClass.ADULT, ProfileClass.K2, ProfileClass.N1]
+)
+def test_applicable_purpose_order(profile_class):
+    common = (
+        ConsentPurpose.FACE,
+        ConsentPurpose.VOICE,
+        ConsentPurpose.PERSONALIZATION,
+        ConsentPurpose.CLOUD_STT,
+        ConsentPurpose.CLOUD_REASONING,
+        ConsentPurpose.CLOUD_TTS,
+    )
+    suffix = (
+        (ConsentPurpose.WEB_SEARCH,)
+        if profile_class in {ProfileClass.OWNER, ProfileClass.ADULT}
+        else (
+            ConsentPurpose.CHILD_DURABLE_MEMORY,
+            ConsentPurpose.PRIVATE_BETA_CHILD_TRIAL,
+        )
+    )
+    assert consent.applicable_consent_purposes(profile_class) == common + suffix
+
+
+@pytest.mark.parametrize("profile_class", ["adult", "k2", ProfileClass.GUEST, None, 1])
+def test_applicable_purposes_reject_invalid_class(profile_class):
+    with pytest.raises((TypeError, ValueError)):
+        consent.applicable_consent_purposes(profile_class)
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "case, state",
+    [
+        ("start_equal", "granted"),
+        ("unbounded", "granted"),
+        ("expires_equal", "expired"),
+        ("expired", "expired"),
+        ("future", "not_yet_valid"),
+        ("revoked", "revoked"),
+        ("guardian_id", "authority_changed"),
+        ("guardian_generation", "authority_changed"),
+    ],
+)
+async def test_latest_state_boundaries(
+    identity_env, consent_service, consent_repository, child, case, state
+):
+    now = identity_env.clock.now()
+    changes = {
+        "unbounded": {"expires_at": None},
+        "expires_equal": {"created_at": now - timedelta(days=1), "expires_at": now},
+        "expired": {"created_at": now - timedelta(days=2), "expires_at": now - timedelta(days=1)},
+        "future": {"created_at": now + timedelta(hours=1)},
+        "revoked": {"granted": False, "expires_at": now},
+        "guardian_id": {"guardian_id": uuid4()},
+        "guardian_generation": {"guardian_generation": child.guardian_generation + 1},
+    }.get(case, {})
+    receipt = _receipt(identity_env, child, **changes)
+    await consent_repository.install_latest(receipt)
+    result = await _assess(identity_env, consent_service, child, now=now)
+    assert result.state == state
+    assert result.latest_receipt == receipt
+    assert result.observed_at is now
+    assert result.next_change_at == (
+        receipt.expires_at
+        if state == "granted"
+        else receipt.created_at
+        if state == "not_yet_valid"
+        else None
+    )
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("state", ["revoked", "expired", "future"])
+async def test_guardian_change_precedes_time_and_decision(
+    identity_env, consent_service, consent_repository, child, state
+):
+    now = identity_env.clock.now()
+    changes = {
+        "revoked": {"granted": False, "expires_at": now},
+        "expired": {"created_at": now - timedelta(days=1), "expires_at": now},
+        "future": {"created_at": now + timedelta(hours=1)},
+    }[state]
+    receipt = _receipt(
+        identity_env, child, guardian_generation=child.guardian_generation + 1, **changes
+    )
+    await consent_repository.install_latest(receipt)
+    result = await _assess(identity_env, consent_service, child)
+    assert result.state == "authority_changed"
+    assert result.latest_receipt == receipt
+    assert result.next_change_at is None
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "changes, state", [({"created_at": "future"}, "not_yet_valid"), ({"granted": False}, "revoked")]
+)
+async def test_latest_never_falls_back_to_older_current(
+    identity_env, consent_service, consent_repository, child, changes, state
+):
+    await consent_repository.install_latest(_receipt(identity_env, child))
+    changes = dict(changes)
+    changes["created_at"] = identity_env.clock.now() + timedelta(hours=1)
+    latest = _receipt(identity_env, child, **changes)
+    await consent_repository.install_latest(latest)
+    result = await _assess(identity_env, consent_service, child)
+    assert result.state == state
+    assert result.latest_receipt == latest
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("case", ["revoked", "expired", "future", "guardian"])
+async def test_noncurrent_receipts_are_authenticated(
+    identity_env, consent_service, consent_repository, child, case
+):
+    now = identity_env.clock.now()
+    changes = {
+        "revoked": {"granted": False},
+        "expired": {"created_at": now - timedelta(days=1), "expires_at": now},
+        "future": {"created_at": now + timedelta(hours=1)},
+        "guardian": {"guardian_generation": child.guardian_generation + 1},
+    }[case]
+    receipt = _receipt(identity_env, child, **changes).model_copy(
+        update={"receipt_hmac": b"x" * 32}
+    )
+    await consent_repository.install_latest(receipt)
+    with pytest.raises(consent.ConsentDenied, match="^consent_receipt_hmac_invalid$"):
+        await _assess(identity_env, consent_service, child)
+
+
+class _UuidSubclass(UUID):
+    pass
+
+
+class _ReceiptSubclass(ConsentReceipt):
+    pass
+
+
+class _ProfileSubclass(Profile):
+    pass
+
+
+class _DatetimeSubclass(datetime):
+    pass
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "case",
+    [
+        "household_id",
+        "subject_id",
+        "purpose",
+        "uuid_subclass",
+        "enum_string",
+        "receipt_subclass",
+        "bypass_bool",
+        "extra",
+        "missing",
+        "guardian_bool",
+        "guardian_zero",
+        "guardian_unsafe",
+        "created_naive",
+        "created_offset",
+        "expires_offset",
+        "datetime_subclass",
+        "interval_equal",
+        "interval_reversed",
+    ],
+)
+async def test_rejects_invalid_receipt(
+    identity_env, consent_service, consent_repository, child, monkeypatch, case
+):
+    now = identity_env.clock.now()
+    receipt = _receipt(identity_env, child)
+    changes = {
+        "household_id": {"household_id": uuid4()},
+        "subject_id": {"subject_id": uuid4()},
+        "purpose": {"purpose": ConsentPurpose.VOICE},
+        "uuid_subclass": {"id": _UuidSubclass(str(receipt.id))},
+        "enum_string": {"purpose": "face"},
+        "bypass_bool": {"granted": 1},
+        "extra": {"private_extra": "unexpected"},
+        "guardian_bool": {"guardian_generation": True},
+        "guardian_zero": {"guardian_generation": 0},
+        "guardian_unsafe": {"guardian_generation": 2**53},
+        "created_naive": {"created_at": now.replace(tzinfo=None)},
+        "created_offset": {"created_at": now.astimezone(timezone(timedelta(hours=1)))},
+        "expires_offset": {
+            "expires_at": (now + timedelta(days=1)).astimezone(timezone(timedelta(hours=1)))
+        },
+        "datetime_subclass": {"created_at": _DatetimeSubclass.fromtimestamp(now.timestamp(), UTC)},
+        "interval_equal": {"expires_at": now},
+        "interval_reversed": {"expires_at": now - timedelta(seconds=1)},
+    }.get(case, {})
+    if case.startswith("interval"):
+        receipt = _receipt(identity_env, child, **changes)
+    elif case == "receipt_subclass":
+        receipt = _ReceiptSubclass.model_validate(receipt.model_dump())
+    elif case == "missing":
+        receipt = ConsentReceipt.model_construct(
+            **{k: v for k, v in receipt.model_dump().items() if k != "granted"}
+        )
+    else:
+        receipt = receipt.model_copy(update=changes)
+
+    async def latest(*_args):
+        return receipt
+
+    monkeypatch.setattr(consent_repository, "latest", latest)
+    with pytest.raises((consent.ConsentDenied, TypeError, ValueError)):
+        await _assess(identity_env, consent_service, child)
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "case",
+    [
+        "wrong_id",
+        "uuid_subclass",
+        "class_string",
+        "subclass",
+        "extra",
+        "missing",
+        "active_int",
+        "inactive",
+        "revoked",
+        "guardian_bool",
+        "guardian_unsafe",
+        "created_naive",
+        "updated_offset",
+        "reminder_offset",
+        "revoked_offset",
+    ],
+)
+async def test_rejects_invalid_subject(identity_env, consent_service, child, monkeypatch, case):
+    now = identity_env.clock.now()
+    offset = now.astimezone(timezone(timedelta(hours=1)))
+    changes = {
+        "wrong_id": {"id": uuid4()},
+        "uuid_subclass": {"household_id": _UuidSubclass(str(child.household_id))},
+        "class_string": {"profile_class": "k2"},
+        "extra": {"private_extra": "unexpected"},
+        "active_int": {"active": 1},
+        "inactive": {"active": False},
+        "revoked": {"revoked_at": now},
+        "guardian_bool": {"guardian_generation": True},
+        "guardian_unsafe": {"guardian_generation": 2**53},
+        "created_naive": {"created_at": now.replace(tzinfo=None)},
+        "updated_offset": {"updated_at": offset},
+        "reminder_offset": {"next_reenrollment_reminder_at": offset},
+        "revoked_offset": {"revoked_at": offset},
+    }.get(case, {})
+    subject = child.model_copy(update=changes)
+    if case == "subclass":
+        subject = _ProfileSubclass.model_validate(child.model_dump())
+    elif case == "missing":
+        subject = Profile.model_construct(
+            **{k: v for k, v in child.model_dump().items() if k != "active"}
+        )
+
+    async def get(*_args):
+        return subject
+
+    async with identity_env.uow_factory() as uow:
+        monkeypatch.setattr(uow.profiles, "get", get)
+        with pytest.raises((consent.ConsentDenied, TypeError, ValueError)):
+            await consent_service.assess_latest_in_uow(uow, child.id, ConsentPurpose.FACE, now)
+        await uow.rollback()
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "case",
+    [
+        "subject_string",
+        "subject_subclass",
+        "purpose_string",
+        "now_naive",
+        "now_offset",
+        "now_subclass",
+    ],
+)
+async def test_exact_request_types(identity_env, consent_service, child, case):
+    now = identity_env.clock.now()
+    subject_id = (
+        str(child.id)
+        if case == "subject_string"
+        else _UuidSubclass(str(child.id))
+        if case == "subject_subclass"
+        else child.id
+    )
+    purpose = "face" if case == "purpose_string" else ConsentPurpose.FACE
+    if case == "now_naive":
+        now = now.replace(tzinfo=None)
+    elif case == "now_offset":
+        now = now.astimezone(timezone(timedelta(hours=1)))
+    elif case == "now_subclass":
+        now = _DatetimeSubclass.fromtimestamp(now.timestamp(), UTC)
+    async with identity_env.uow_factory() as uow:
+        with pytest.raises((TypeError, ValueError)):
+            await consent_service.assess_latest_in_uow(uow, subject_id, purpose, now)
+        await uow.rollback()
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "purpose", [ConsentPurpose.CHILD_DURABLE_MEMORY, ConsentPurpose.PRIVATE_BETA_CHILD_TRIAL]
+)
+async def test_adult_rejects_child_purposes(identity_env, consent_service, adult_a, purpose):
+    with pytest.raises(consent.ConsentDenied):
+        await _assess(identity_env, consent_service, adult_a, purpose=purpose)
+
+
+@pytest.mark.asyncio
+async def test_child_rejects_web_search(identity_env, consent_service, child):
+    with pytest.raises(consent.ConsentDenied, match="web_search_adult_self_consent_required"):
+        await _assess(identity_env, consent_service, child, purpose=ConsentPurpose.WEB_SEARCH)
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("purpose", [ConsentPurpose.FACE, ConsentPurpose.WEB_SEARCH])
+async def test_authenticated_wrong_adult_actor_raises(
+    identity_env, consent_service, consent_repository, adult_a, purpose
+):
+    await consent_repository.install_latest(
+        _receipt(identity_env, adult_a, purpose=purpose, actor_id=uuid4(), granted=False)
+    )
+    with pytest.raises(consent.ConsentDenied, match="self_.*receipt_required"):
+        await _assess(identity_env, consent_service, adult_a, purpose=purpose)
+
+
+def test_result_is_frozen_and_preserves_time(identity_env, child):
+    now = identity_env.clock.now()
+    receipt = _receipt(identity_env, child)
+    result = consent.ConsentLatestAssessment("granted", receipt, now, receipt.expires_at)
+    assert result.observed_at is now
+    with pytest.raises(FrozenInstanceError):
+        result.state = "revoked"
+
+
+@pytest.mark.parametrize(
+    "case",
+    [
+        "unknown",
+        "state_type",
+        "missing_receipt",
+        "missing_with_receipt",
+        "missing_boundary",
+        "revoked_grant",
+        "expired_current",
+        "future_current",
+        "grant_revoked",
+        "grant_expired",
+        "grant_future",
+        "grant_no_boundary",
+        "guardian_boundary",
+        "future_wrong_boundary",
+        "revoked_boundary",
+        "expired_boundary",
+        "naive_observed",
+        "offset_boundary",
+        "bad_receipt",
+        "invalid_interval",
+        "unbounded_expired",
+    ],
+)
+def test_result_rejects_incoherent_fields(identity_env, child, case):
+    now = identity_env.clock.now()
+    receipt = _receipt(identity_env, child)
+    result = consent.ConsentLatestAssessment("granted", receipt, now, receipt.expires_at)
+    changes = {
+        "unknown": {"state": "unknown"},
+        "state_type": {"state": ConsentPurpose.FACE},
+        "missing_receipt": {"latest_receipt": None},
+        "missing_with_receipt": {"state": "missing", "next_change_at": None},
+        "missing_boundary": {"state": "missing", "latest_receipt": None},
+        "revoked_grant": {"state": "revoked", "next_change_at": None},
+        "expired_current": {"state": "expired", "next_change_at": None},
+        "future_current": {"state": "not_yet_valid", "next_change_at": now},
+        "grant_revoked": {"latest_receipt": receipt.model_copy(update={"granted": False})},
+        "grant_expired": {"observed_at": receipt.expires_at},
+        "grant_future": {"observed_at": now - timedelta(seconds=1)},
+        "grant_no_boundary": {"next_change_at": None},
+        "guardian_boundary": {"state": "authority_changed"},
+        "future_wrong_boundary": {
+            "state": "not_yet_valid",
+            "observed_at": now - timedelta(seconds=1),
+        },
+        "revoked_boundary": {
+            "state": "revoked",
+            "latest_receipt": receipt.model_copy(update={"granted": False}),
+        },
+        "expired_boundary": {"state": "expired", "observed_at": receipt.expires_at},
+        "naive_observed": {"observed_at": now.replace(tzinfo=None)},
+        "offset_boundary": {
+            "next_change_at": receipt.expires_at.astimezone(timezone(timedelta(hours=1)))
+        },
+        "bad_receipt": {"latest_receipt": receipt.model_copy(update={"guardian_generation": True})},
+        "invalid_interval": {
+            "state": "authority_changed",
+            "latest_receipt": receipt.model_copy(update={"expires_at": now}),
+            "next_change_at": None,
+        },
+        "unbounded_expired": {
+            "state": "expired",
+            "latest_receipt": receipt.model_copy(update={"expires_at": None}),
+            "next_change_at": None,
+        },
+    }[case]
+    with pytest.raises((TypeError, ValueError)):
+        replace(result, **changes)
