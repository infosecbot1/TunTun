# owner-consent-reader incremental review final-v1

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

## apps/core/src/tuntun_core/api/profile_consent_dtos.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/core/src/tuntun_core/api/profile_consent_dtos.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/profile_consent_dtos.py
index 3c75166..113692b 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/core/src/tuntun_core/api/profile_consent_dtos.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/profile_consent_dtos.py
@@ -22,20 +22,28 @@ from tuntun_core.api.dtos import (
     ProfileDeleteRequest,
 )
 from tuntun_core.domain.profile import ConsentPurpose, ProfileClass
 
 _NO_CONTROL_CHARS_PATTERN: Final = r"^[^\x00-\x1f\x7f]+$"
 _OPAQUE_CURSOR_PATTERN: Final = r"^[A-Za-z0-9_-]+$"
 
 type ConsentDecision = Literal["granted", "revoked"]
 type ConsentHealth = Literal["ok", "needs_attention", "unavailable"]
 type ConsentState = Literal["granted", "revoked", "expired", "missing"]
+type ConsentListState = Literal[
+    "granted",
+    "revoked",
+    "expired",
+    "missing",
+    "not_yet_valid",
+    "authority_changed",
+]
 type CreatableProfileClass = Literal[ProfileClass.ADULT, ProfileClass.K2, ProfileClass.N1]
 type ProfileExportFormat = Literal["ttbk"]
 type ProfileExportScope = Literal["whole_profile"]
 type StatusEventKind = Literal[
     "overview_changed",
     "operation_state_changed",
     "profile_created",
     "profile_deleted",
     "profile_export_ready",
     "profile_updated",
@@ -214,31 +222,77 @@ class ProfileListView(OwnerApiModel):
                 strict=True,
                 context=info.context,
             )
         else:
             result["profiles"] = raw_profiles
         return result
 
 
 class ConsentView(OwnerApiModel):
     purpose: ConsentPurpose
-    state: ConsentState
+    state: ConsentListState
     display_text: DisplayText
     granted_at: AwareDatetime | None = None
     expires_at: AwareDatetime | None = None
-    updated_at: AwareDatetime
+    updated_at: AwareDatetime | None
+
+    @field_validator("display_text")
+    @classmethod
+    def display_text_is_utf8_encodable(cls, value: str) -> str:
+        try:
+            value.encode("utf-8")
+        except UnicodeEncodeError as error:
+            raise ValueError("display_text must be UTF-8 encodable") from error
+        return value
+
+    @model_validator(mode="after")
+    def dates_match_projection_state(self) -> ConsentView:
+        if self.state == "missing":
+            if any(
+                value is not None for value in (self.granted_at, self.expires_at, self.updated_at)
+            ):
+                raise ValueError("missing consent cannot have decision dates")
+            return self
+
+        if self.updated_at is None:
+            raise ValueError("recorded consent requires updated_at")
+
+        if self.state == "revoked":
+            if self.granted_at is not None or self.expires_at is not None:
+                raise ValueError("revoked consent cannot have grant dates")
+            return self
+
+        if self.state == "authority_changed" and self.granted_at is None:
+            if self.expires_at is not None:
+                raise ValueError("revoked authority change cannot have expires_at")
+            return self
+
+        if self.granted_at is None or self.granted_at != self.updated_at:
+            raise ValueError("grant-bearing consent requires matching decision dates")
+        if self.expires_at is not None and self.expires_at <= self.granted_at:
+            raise ValueError("consent expiry must be later than grant")
+        if self.state == "expired" and self.expires_at is None:
+            raise ValueError("expired consent requires expires_at")
+        return self
 
 
 class ConsentListView(OwnerApiModel):
     profile_id: UUID
     consents: Annotated[tuple[ConsentView, ...], Field(max_length=8)] = ()
 
+    @model_validator(mode="after")
+    def consent_purposes_are_unique(self) -> ConsentListView:
+        purposes = tuple(consent.purpose for consent in self.consents)
+        if len(purposes) != len(set(purposes)):
+            raise ValueError("duplicate consent purpose")
+        return self
+
 
 class ConsentReceiptView(OwnerApiModel):
     purpose: ConsentPurpose
     decision: ConsentDecision
     state: ConsentState
     display_text: DisplayText
     issued_at: AwareDatetime
     expires_at: AwareDatetime | None = None
 
     @model_validator(mode="after")
@@ -307,20 +361,21 @@ PROFILE_CONSENT_OWNER_DTO_MODELS: Final[tuple[type[OwnerApiModel], ...]] = (
     PROFILE_CONSENT_ROUTE_DTO_MODELS + PROFILE_CONSENT_SUPPORTING_DTO_MODELS
 )
 
 __all__ = (
     "AcceptedOperationView",
     "BoundMutationRequest",
     "ConsentDecision",
     "ConsentGrantFields",
     "ConsentGrantRequest",
     "ConsentHealth",
+    "ConsentListState",
     "ConsentListView",
     "ConsentPurpose",
     "ConsentReceiptView",
     "ConsentRevokeFields",
     "ConsentRevokeRequest",
     "ConsentState",
     "ConsentView",
     "CreatableProfileClass",
     "DisplayLabel",
     "DisplayText",

## tests/contract/test_owner_profile_consent_dtos.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/tests/contract/test_owner_profile_consent_dtos.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_profile_consent_dtos.py
index 6a48267..a74b90a 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/tests/contract/test_owner_profile_consent_dtos.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_profile_consent_dtos.py
@@ -1,14 +1,15 @@
 from __future__ import annotations
 
 import copy
 import importlib
+import json
 from datetime import UTC, datetime, timedelta
 from types import ModuleType
 from typing import Any
 from uuid import UUID
 
 import pytest
 from pydantic import ValidationError
 
 SERVER_OWNED_AUTHORITY_FIELDS = frozenset(
     {
@@ -175,27 +176,28 @@ def _base_profile_summary(profile_dtos: ModuleType) -> object:
         profile_id=_uuid(20),
         profile_class=profile_dtos.ProfileClass.ADULT,
         display_label="Adult profile",
         active=True,
         consent_health="ok",
         updated_at=datetime(2026, 8, 27, 12, 0, tzinfo=UTC),
     )
 
 
 def _base_consent(profile_dtos: ModuleType) -> object:
+    decision_at = datetime(2026, 8, 27, 12, 1, tzinfo=UTC)
     return profile_dtos.ConsentView(
         purpose=profile_dtos.ConsentPurpose.CLOUD_STT,
         state="granted",
         display_text="Cloud speech-to-text allowed.",
-        granted_at=datetime(2026, 8, 27, 12, 1, tzinfo=UTC),
+        granted_at=decision_at,
         expires_at=None,
-        updated_at=datetime(2026, 8, 27, 12, 2, tzinfo=UTC),
+        updated_at=decision_at,
     )
 
 
 def _valid_mutation_payloads(profile_dtos: ModuleType) -> dict[Any, dict[str, object]]:
     idempotency_key = _uuid(1)
     step_up_grant_id = _uuid(2)
     return {
         profile_dtos.ProfileCreateRequest: {
             "idempotency_key": idempotency_key,
             "step_up_grant_id": None,
@@ -634,20 +636,217 @@ def test_profile_consent_strings_collections_and_enums_are_bounded() -> None:
         )
 
     consent = _base_consent(profile_dtos)
     with pytest.raises(ValidationError, match="consents"):
         profile_dtos.ConsentListView(
             profile_id=_uuid(20),
             consents=tuple(consent for _ in range(9)),
         )
 
 
+@pytest.mark.parametrize(
+    ("state", "granted_at", "expires_at", "updated_at"),
+    [
+        ("missing", None, None, None),
+        ("revoked", None, None, datetime(2026, 8, 27, 12, 1, tzinfo=UTC)),
+        (
+            "granted",
+            datetime(2026, 8, 27, 12, 1, tzinfo=UTC),
+            None,
+            datetime(2026, 8, 27, 12, 1, tzinfo=UTC),
+        ),
+        (
+            "expired",
+            datetime(2026, 8, 27, 12, 1, tzinfo=UTC),
+            datetime(2026, 8, 27, 13, 1, tzinfo=UTC),
+            datetime(2026, 8, 27, 12, 1, tzinfo=UTC),
+        ),
+        (
+            "not_yet_valid",
+            datetime(2026, 8, 28, 12, 1, tzinfo=UTC),
+            None,
+            datetime(2026, 8, 28, 12, 1, tzinfo=UTC),
+        ),
+        (
+            "authority_changed",
+            None,
+            None,
+            datetime(2026, 8, 27, 12, 1, tzinfo=UTC),
+        ),
+        (
+            "authority_changed",
+            datetime(2026, 8, 27, 12, 1, tzinfo=UTC),
+            datetime(2026, 8, 27, 13, 1, tzinfo=UTC),
+            datetime(2026, 8, 27, 12, 1, tzinfo=UTC),
+        ),
+    ],
+)
+def test_consent_view_accepts_exact_closed_state_date_matrix(
+    state: str,
+    granted_at: datetime | None,
+    expires_at: datetime | None,
+    updated_at: datetime | None,
+) -> None:
+    profile_dtos = _profile_dtos()
+
+    view = profile_dtos.ConsentView(
+        purpose=profile_dtos.ConsentPurpose.FACE,
+        state=state,
+        display_text="Face recognition: Consent status.",
+        granted_at=granted_at,
+        expires_at=expires_at,
+        updated_at=updated_at,
+    )
+
+    assert view.state == state
+    assert view.updated_at == updated_at
+
+
+def test_consent_view_missing_requires_explicit_null_updated_at() -> None:
+    profile_dtos = _profile_dtos()
+    payload = {
+        "purpose": "face",
+        "state": "missing",
+        "display_text": "Face recognition: No consent decision is recorded.",
+        "granted_at": None,
+        "expires_at": None,
+        "updated_at": None,
+    }
+
+    view = profile_dtos.ConsentView.model_validate_json(json.dumps(payload))
+    assert view.updated_at is None
+
+    del payload["updated_at"]
+    with pytest.raises(ValidationError, match="updated_at"):
+        profile_dtos.ConsentView.model_validate_json(json.dumps(payload))
+
+
+@pytest.mark.parametrize(
+    ("state", "granted_at", "expires_at", "updated_at"),
+    [
+        ("missing", None, None, datetime(2026, 8, 27, 12, 1, tzinfo=UTC)),
+        ("missing", datetime(2026, 8, 27, 12, 1, tzinfo=UTC), None, None),
+        ("revoked", None, None, None),
+        (
+            "revoked",
+            datetime(2026, 8, 27, 12, 1, tzinfo=UTC),
+            None,
+            datetime(2026, 8, 27, 12, 1, tzinfo=UTC),
+        ),
+        ("granted", None, None, datetime(2026, 8, 27, 12, 1, tzinfo=UTC)),
+        ("granted", datetime(2026, 8, 27, 12, 1, tzinfo=UTC), None, None),
+        (
+            "granted",
+            datetime(2026, 8, 27, 12, 1, tzinfo=UTC),
+            None,
+            datetime(2026, 8, 27, 12, 2, tzinfo=UTC),
+        ),
+        (
+            "expired",
+            datetime(2026, 8, 27, 12, 1, tzinfo=UTC),
+            None,
+            datetime(2026, 8, 27, 12, 1, tzinfo=UTC),
+        ),
+        (
+            "not_yet_valid",
+            datetime(2026, 8, 27, 12, 1, tzinfo=UTC),
+            None,
+            datetime(2026, 8, 27, 12, 2, tzinfo=UTC),
+        ),
+        ("authority_changed", None, None, None),
+        (
+            "authority_changed",
+            None,
+            datetime(2026, 8, 27, 13, 1, tzinfo=UTC),
+            datetime(2026, 8, 27, 12, 1, tzinfo=UTC),
+        ),
+        (
+            "authority_changed",
+            datetime(2026, 8, 27, 12, 1, tzinfo=UTC),
+            None,
+            datetime(2026, 8, 27, 12, 2, tzinfo=UTC),
+        ),
+        (
+            "granted",
+            datetime(2026, 8, 27, 12, 1, tzinfo=UTC),
+            datetime(2026, 8, 27, 12, 1, tzinfo=UTC),
+            datetime(2026, 8, 27, 12, 1, tzinfo=UTC),
+        ),
+    ],
+)
+def test_consent_view_rejects_impossible_state_date_combinations(
+    state: str,
+    granted_at: datetime | None,
+    expires_at: datetime | None,
+    updated_at: datetime | None,
+) -> None:
+    profile_dtos = _profile_dtos()
+
+    with pytest.raises(ValidationError):
+        profile_dtos.ConsentView(
+            purpose=profile_dtos.ConsentPurpose.FACE,
+            state=state,
+            display_text="Face recognition: Consent status.",
+            granted_at=granted_at,
+            expires_at=expires_at,
+            updated_at=updated_at,
+        )
+
+
+def test_consent_list_rejects_duplicate_purposes() -> None:
+    profile_dtos = _profile_dtos()
+    consent = _base_consent(profile_dtos)
+
+    with pytest.raises(ValidationError, match="duplicate consent purpose"):
+        profile_dtos.ConsentListView(profile_id=_uuid(20), consents=(consent, consent))
+
+
+def test_consent_projection_rejects_unsafe_fields_and_private_content() -> None:
+    profile_dtos = _profile_dtos()
+    decision_at = datetime(2026, 8, 27, 12, 1, tzinfo=UTC)
+    valid = {
+        "purpose": profile_dtos.ConsentPurpose.FACE,
+        "state": "granted",
+        "display_text": "Face recognition: Consent is current.",
+        "granted_at": decision_at,
+        "expires_at": None,
+        "updated_at": decision_at,
+    }
+
+    for display_text in ("", "x" * 257, "line\nfeed", "delete\x7f", "bad\ud800"):
+        with pytest.raises(ValidationError):
+            profile_dtos.ConsentView(**{**valid, "display_text": display_text})
+    for field_name in ("granted_at", "updated_at"):
+        with pytest.raises(ValidationError):
+            profile_dtos.ConsentView(**{**valid, field_name: datetime(2026, 8, 27, 12, 1)})
+    for field_name, value in (("purpose", "unknown"), ("state", "unknown")):
+        with pytest.raises(ValidationError):
+            profile_dtos.ConsentView(**{**valid, field_name: value})
+    with pytest.raises(ValidationError, match="receipt_hmac"):
+        profile_dtos.ConsentView(**{**valid, "receipt_hmac": "private"})
+
+
+@pytest.mark.parametrize("projection_only_state", ["not_yet_valid", "authority_changed"])
+def test_mutation_receipt_rejects_projection_only_states(projection_only_state: str) -> None:
+    profile_dtos = _profile_dtos()
+
+    with pytest.raises(ValidationError, match="state"):
+        profile_dtos.ConsentReceiptView(
+            purpose=profile_dtos.ConsentPurpose.FACE,
+            decision="granted",
+            state=projection_only_state,
+            display_text="Face recognition: Consent is current.",
+            issued_at=datetime(2026, 8, 27, 12, 1, tzinfo=UTC),
+            expires_at=None,
+        )
+
+
 def test_profile_create_uses_future_expansion_safe_creatable_class_literal() -> None:
     profile_dtos = _profile_dtos()
     creatable_schema = _json_schema_field(profile_dtos.ProfileCreateFields, "profile_class")
     creatable_values = _json_schema_enum_values(creatable_schema)
     domain_values = {profile_class.value for profile_class in profile_dtos.ProfileClass}
     assert creatable_values == {"adult", "k2", "n1"}
     assert creatable_values < domain_values
     assert {"owner", "guest", "child", "teen"}.isdisjoint(creatable_values)
 
     for allowed_profile_class in ("adult", "k2", "n1"):

## tests/contract/test_owner_api_openapi.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/tests/contract/test_owner_api_openapi.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_api_openapi.py
index c3240f0..b118c92 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/tests/contract/test_owner_api_openapi.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_api_openapi.py
@@ -291,20 +291,50 @@ def test_profile_mutation_openapi_keeps_exact_schemas_header_and_step_up() -> No
                 "in": "header",
                 "required": True,
                 "schema": {"type": "string", "format": "uuid"},
             }
         ]
         assert operation["responses"]["428"]["content"]["application/json"]["schema"][
             "$ref"
         ].endswith(".StepUpRequiredView")
 
 
+def test_consent_projection_openapi_is_closed_without_widening_mutation_receipts() -> None:
+    document = _document()
+    schemas = document["components"]["schemas"]
+    consent_list = schemas["tuntun_core.api.profile_consent_dtos.ConsentListView"]
+    consent_view = schemas["tuntun_core.api.profile_consent_dtos.ConsentView"]
+    receipt = schemas["tuntun_core.api.profile_consent_dtos.ConsentReceiptView"]
+    expected_projection_states = {
+        "authority_changed",
+        "expired",
+        "granted",
+        "missing",
+        "not_yet_valid",
+        "revoked",
+    }
+    expected_receipt_states = {"expired", "granted", "missing", "revoked"}
+
+    assert set(consent_list["$defs"]["ConsentListState"]["enum"]) == expected_projection_states
+    assert set(consent_view["$defs"]["ConsentListState"]["enum"]) == expected_projection_states
+    assert set(receipt["$defs"]["ConsentState"]["enum"]) == expected_receipt_states
+    assert consent_list["$defs"]["ConsentView"]["required"] == [
+        "purpose",
+        "state",
+        "display_text",
+        "updated_at",
+    ]
+    assert consent_view["required"] == ["purpose", "state", "display_text", "updated_at"]
+    assert consent_view["properties"]["updated_at"]["anyOf"][1] == {"type": "null"}
+    assert "default" not in consent_view["properties"]["updated_at"]
+
+
 def test_every_owner_openapi_reference_resolves() -> None:
     document = _document()
     references = tuple(_walk_refs(document))
 
     assert references
     for reference in references:
         assert _resolve(document, reference) is not None
 
 
 def test_generated_admin_client_preserves_both_download_media_variants() -> None:

## packages/contracts/openapi/admin-v1.yaml

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/packages/contracts/openapi/admin-v1.yaml b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/openapi/admin-v1.yaml
index 03a801a..f7d5eda 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/packages/contracts/openapi/admin-v1.yaml
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/openapi/admin-v1.yaml
@@ -24847,67 +24847,71 @@ components:
         desired_consent:
           $ref: '#/components/schemas/tuntun_core.api.profile_consent_dtos.ConsentGrantRequest/$defs/ConsentGrantFields'
       required:
       - idempotency_key
       - step_up_grant_id
       - desired_consent
       title: ConsentGrantRequest
       type: object
     tuntun_core.api.profile_consent_dtos.ConsentListView:
       $defs:
+        ConsentListState:
+          enum:
+          - granted
+          - revoked
+          - expired
+          - missing
+          - not_yet_valid
+          - authority_changed
+          type: string
         ConsentPurpose:
           enum:
           - face
           - voice
           - personalization
           - cloud_stt
           - cloud_reasoning
           - cloud_tts
           - web_search
           - child_durable_memory_v1
           - private_beta_child_trial
           title: ConsentPurpose
           type: string
-        ConsentState:
-          enum:
-          - granted
-          - revoked
-          - expired
-          - missing
-          type: string
         ConsentView:
           additionalProperties: false
           properties:
             purpose:
               $ref: '#/components/schemas/tuntun_core.api.profile_consent_dtos.ConsentListView/$defs/ConsentPurpose'
             state:
-              $ref: '#/components/schemas/tuntun_core.api.profile_consent_dtos.ConsentListView/$defs/ConsentState'
+              $ref: '#/components/schemas/tuntun_core.api.profile_consent_dtos.ConsentListView/$defs/ConsentListState'
             display_text:
               $ref: '#/components/schemas/tuntun_core.api.profile_consent_dtos.ConsentListView/$defs/DisplayText'
             granted_at:
               anyOf:
               - format: date-time
                 type: string
               - type: 'null'
               default: null
               title: Granted At
             expires_at:
               anyOf:
               - format: date-time
                 type: string
               - type: 'null'
               default: null
               title: Expires At
             updated_at:
-              format: date-time
+              anyOf:
+              - format: date-time
+                type: string
+              - type: 'null'
               title: Updated At
-              type: string
           required:
           - purpose
           - state
           - display_text
           - updated_at
           title: ConsentView
           type: object
         DisplayText:
           maxLength: 256
           minLength: 1
@@ -25030,71 +25034,75 @@ components:
         desired_consent:
           $ref: '#/components/schemas/tuntun_core.api.profile_consent_dtos.ConsentRevokeRequest/$defs/ConsentRevokeFields'
       required:
       - idempotency_key
       - step_up_grant_id
       - desired_consent
       title: ConsentRevokeRequest
       type: object
     tuntun_core.api.profile_consent_dtos.ConsentView:
       $defs:
+        ConsentListState:
+          enum:
+          - granted
+          - revoked
+          - expired
+          - missing
+          - not_yet_valid
+          - authority_changed
+          type: string
         ConsentPurpose:
           enum:
           - face
           - voice
           - personalization
           - cloud_stt
           - cloud_reasoning
           - cloud_tts
           - web_search
           - child_durable_memory_v1
           - private_beta_child_trial
           title: ConsentPurpose
           type: string
-        ConsentState:
-          enum:
-          - granted
-          - revoked
-          - expired
-          - missing
-          type: string
         DisplayText:
           maxLength: 256
           minLength: 1
           pattern: ^[^\x00-\x1f\x7f]+$
           type: string
       additionalProperties: false
       properties:
         purpose:
           $ref: '#/components/schemas/tuntun_core.api.profile_consent_dtos.ConsentView/$defs/ConsentPurpose'
         state:
-          $ref: '#/components/schemas/tuntun_core.api.profile_consent_dtos.ConsentView/$defs/ConsentState'
+          $ref: '#/components/schemas/tuntun_core.api.profile_consent_dtos.ConsentView/$defs/ConsentListState'
         display_text:
           $ref: '#/components/schemas/tuntun_core.api.profile_consent_dtos.ConsentView/$defs/DisplayText'
         granted_at:
           anyOf:
           - format: date-time
             type: string
           - type: 'null'
           default: null
           title: Granted At
         expires_at:
           anyOf:
           - format: date-time
             type: string
           - type: 'null'
           default: null
           title: Expires At
         updated_at:
-          format: date-time
+          anyOf:
+          - format: date-time
+            type: string
+          - type: 'null'
           title: Updated At
-          type: string
       required:
       - purpose
       - state
       - display_text
       - updated_at
       title: ConsentView
       type: object
     tuntun_core.api.profile_consent_dtos.OverviewView:
       $defs:
         ConsentHealth:

## apps/admin/src/api/generated/admin-v1.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/admin/src/api/generated/admin-v1.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/generated/admin-v1.ts
index 379e227..004c7b2 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/admin/src/api/generated/admin-v1.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/generated/admin-v1.ts
@@ -13508,47 +13508,44 @@ export interface components {
              * Profile Id
              * Format: uuid
              */
             profile_id: string;
             /**
              * Consents
              * @default []
              */
             consents: components["schemas"]["tuntun_core.api.profile_consent_dtos.ConsentListView"]["$defs"]["ConsentView"][];
             $defs: {
+                /** @enum {string} */
+                ConsentListState: "granted" | "revoked" | "expired" | "missing" | "not_yet_valid" | "authority_changed";
                 /**
                  * ConsentPurpose
                  * @enum {string}
                  */
                 ConsentPurpose: "face" | "voice" | "personalization" | "cloud_stt" | "cloud_reasoning" | "cloud_tts" | "web_search" | "child_durable_memory_v1" | "private_beta_child_trial";
-                /** @enum {string} */
-                ConsentState: "granted" | "revoked" | "expired" | "missing";
                 /** ConsentView */
                 ConsentView: {
                     purpose: components["schemas"]["tuntun_core.api.profile_consent_dtos.ConsentListView"]["$defs"]["ConsentPurpose"];
-                    state: components["schemas"]["tuntun_core.api.profile_consent_dtos.ConsentListView"]["$defs"]["ConsentState"];
+                    state: components["schemas"]["tuntun_core.api.profile_consent_dtos.ConsentListView"]["$defs"]["ConsentListState"];
                     display_text: components["schemas"]["tuntun_core.api.profile_consent_dtos.ConsentListView"]["$defs"]["DisplayText"];
                     /**
                      * Granted At
                      * @default null
                      */
                     granted_at: string | null;
                     /**
                      * Expires At
                      * @default null
                      */
                     expires_at: string | null;
-                    /**
-                     * Updated At
-                     * Format: date-time
-                     */
-                    updated_at: string;
+                    /** Updated At */
+                    updated_at: string | null;
                 };
                 DisplayText: string;
             };
         };
         /** ConsentReceiptView */
         "tuntun_core.api.profile_consent_dtos.ConsentReceiptView": {
             purpose: components["schemas"]["tuntun_core.api.profile_consent_dtos.ConsentReceiptView"]["$defs"]["ConsentPurpose"];
             decision: components["schemas"]["tuntun_core.api.profile_consent_dtos.ConsentReceiptView"]["$defs"]["ConsentDecision"];
             state: components["schemas"]["tuntun_core.api.profile_consent_dtos.ConsentReceiptView"]["$defs"]["ConsentState"];
             display_text: components["schemas"]["tuntun_core.api.profile_consent_dtos.ConsentReceiptView"]["$defs"]["DisplayText"];
@@ -13600,45 +13597,42 @@ export interface components {
                      * Revoked
                      * @constant
                      */
                     revoked: true;
                 };
             };
         };
         /** ConsentView */
         "tuntun_core.api.profile_consent_dtos.ConsentView": {
             purpose: components["schemas"]["tuntun_core.api.profile_consent_dtos.ConsentView"]["$defs"]["ConsentPurpose"];
-            state: components["schemas"]["tuntun_core.api.profile_consent_dtos.ConsentView"]["$defs"]["ConsentState"];
+            state: components["schemas"]["tuntun_core.api.profile_consent_dtos.ConsentView"]["$defs"]["ConsentListState"];
             display_text: components["schemas"]["tuntun_core.api.profile_consent_dtos.ConsentView"]["$defs"]["DisplayText"];
             /**
              * Granted At
              * @default null
              */
             granted_at: string | null;
             /**
              * Expires At
              * @default null
              */
             expires_at: string | null;
-            /**
-             * Updated At
-             * Format: date-time
-             */
-            updated_at: string;
+            /** Updated At */
+            updated_at: string | null;
             $defs: {
+                /** @enum {string} */
+                ConsentListState: "granted" | "revoked" | "expired" | "missing" | "not_yet_valid" | "authority_changed";
                 /**
                  * ConsentPurpose
                  * @enum {string}
                  */
                 ConsentPurpose: "face" | "voice" | "personalization" | "cloud_stt" | "cloud_reasoning" | "cloud_tts" | "web_search" | "child_durable_memory_v1" | "private_beta_child_trial";
-                /** @enum {string} */
-                ConsentState: "granted" | "revoked" | "expired" | "missing";
                 DisplayText: string;
             };
         };
         /** OverviewView */
         "tuntun_core.api.profile_consent_dtos.OverviewView": {
             /**
              * Generated At
              * Format: date-time
              */
             generated_at: string;

## apps/admin/src/api/consent-contract.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/admin/src/api/consent-contract.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/consent-contract.ts
index e69de29..9a27ca6 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/admin/src/api/consent-contract.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/consent-contract.ts
@@ -0,0 +1,172 @@
+import {TuntunClientProtocolError} from "./client";
+import type {components} from "./generated/admin-v1";
+
+export type ConsentListView = Omit<
+  components["schemas"]["tuntun_core.api.profile_consent_dtos.ConsentListView"],
+  "$defs"
+>;
+
+const canonicalUuidPattern =
+  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/u;
+const awareRfc3339TimestampPattern =
+  /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.(\d+))?(Z|[+-]\d{2}:\d{2})$/u;
+const unpairedSurrogatePattern = /[\uD800-\uDFFF]/u;
+const consentPurposes = new Set([
+  "face",
+  "voice",
+  "personalization",
+  "cloud_stt",
+  "cloud_reasoning",
+  "cloud_tts",
+  "web_search",
+  "child_durable_memory_v1",
+  "private_beta_child_trial",
+]);
+const consentStates = new Set([
+  "granted",
+  "revoked",
+  "expired",
+  "missing",
+  "not_yet_valid",
+  "authority_changed",
+]);
+
+export function requireConsentListView(
+  value: unknown,
+  profileId: string,
+): ConsentListView {
+  if (
+    !canonicalUuidPattern.test(profileId) ||
+    !exactPlainRecord(value, ["profile_id", "consents"]) ||
+    value.profile_id !== profileId ||
+    typeof value.profile_id !== "string" ||
+    !canonicalUuidPattern.test(value.profile_id) ||
+    !Array.isArray(value.consents) ||
+    value.consents.length > 8
+  ) {
+    throw invalidConsentResponse();
+  }
+
+  const purposes = new Set<string>();
+  for (const consent of value.consents) {
+    if (!isConsentView(consent) || purposes.has(consent.purpose as string)) {
+      throw invalidConsentResponse();
+    }
+    purposes.add(consent.purpose as string);
+  }
+  return value as ConsentListView;
+}
+
+function isConsentView(value: unknown): value is Record<string, unknown> {
+  if (
+    !exactPlainRecord(value, [
+      "purpose",
+      "state",
+      "display_text",
+      "granted_at",
+      "expires_at",
+      "updated_at",
+    ]) ||
+    typeof value.purpose !== "string" ||
+    !consentPurposes.has(value.purpose) ||
+    typeof value.state !== "string" ||
+    !consentStates.has(value.state) ||
+    !isSafeDisplayText(value.display_text) ||
+    !isNullableAwareTimestamp(value.granted_at) ||
+    !isNullableAwareTimestamp(value.expires_at) ||
+    !isNullableAwareTimestamp(value.updated_at)
+  ) {
+    return false;
+  }
+
+  const {expires_at: expiresAt, granted_at: grantedAt, state, updated_at: updatedAt} = value;
+  if (state === "missing") {
+    return grantedAt === null && expiresAt === null && updatedAt === null;
+  }
+  if (updatedAt === null) return false;
+  if (state === "revoked") return grantedAt === null && expiresAt === null;
+  if (state === "authority_changed" && grantedAt === null) {
+    return expiresAt === null;
+  }
+  if (grantedAt === null || compareAwareTimestamps(grantedAt, updatedAt) !== 0) {
+    return false;
+  }
+  if (expiresAt !== null && compareAwareTimestamps(expiresAt, grantedAt) <= 0) {
+    return false;
+  }
+  return state !== "expired" || expiresAt !== null;
+}
+
+function exactPlainRecord(
+  value: unknown,
+  expectedKeys: readonly string[],
+): value is Record<string, unknown> {
+  if (
+    typeof value !== "object" ||
+    value === null ||
+    Array.isArray(value) ||
+    Object.getPrototypeOf(value) !== Object.prototype
+  ) {
+    return false;
+  }
+  const actualKeys = Object.keys(value).sort();
+  const sortedExpected = [...expectedKeys].sort();
+  return (
+    actualKeys.length === sortedExpected.length &&
+    actualKeys.every((key, index) => key === sortedExpected[index])
+  );
+}
+
+function isSafeDisplayText(value: unknown): value is string {
+  if (typeof value !== "string" || unpairedSurrogatePattern.test(value)) return false;
+  const characters = Array.from(value);
+  return (
+    characters.length >= 1 &&
+    characters.length <= 256 &&
+    characters.every(character => {
+      const point = character.codePointAt(0)!;
+      return point >= 32 && point !== 127;
+    })
+  );
+}
+
+function isNullableAwareTimestamp(value: unknown): value is string | null {
+  return value === null || isAwareTimestamp(value);
+}
+
+function isAwareTimestamp(value: unknown): value is string {
+  if (typeof value !== "string" || value.length > 64) return false;
+  const match = awareRfc3339TimestampPattern.exec(value);
+  if (match === null) return false;
+  const [, yearText, monthText, dayText, hourText, minuteText, secondText] = match;
+  const year = Number(yearText);
+  const month = Number(monthText);
+  const day = Number(dayText);
+  const hour = Number(hourText);
+  const minute = Number(minuteText);
+  const second = Number(secondText);
+  if (year < 1 || month < 1 || month > 12) return false;
+  if (day < 1 || day > new Date(Date.UTC(year, month, 0)).getUTCDate()) return false;
+  if (hour > 23 || minute > 59 || second > 59) return false;
+  return Number.isFinite(Date.parse(value));
+}
+
+function compareAwareTimestamps(left: string, right: string): number {
+  const leftMatch = awareRfc3339TimestampPattern.exec(left)!;
+  const rightMatch = awareRfc3339TimestampPattern.exec(right)!;
+  const leftSeconds = Date.parse(`${left.slice(0, 19)}${leftMatch[8]}`) / 1_000;
+  const rightSeconds = Date.parse(`${right.slice(0, 19)}${rightMatch[8]}`) / 1_000;
+  if (leftSeconds !== rightSeconds) return leftSeconds < rightSeconds ? -1 : 1;
+
+  const leftFraction = leftMatch[7] ?? "";
+  const rightFraction = rightMatch[7] ?? "";
+  const width = Math.max(leftFraction.length, rightFraction.length);
+  const normalizedLeft = leftFraction.padEnd(width, "0");
+  const normalizedRight = rightFraction.padEnd(width, "0");
+  if (normalizedLeft === normalizedRight) return 0;
+  return normalizedLeft < normalizedRight ? -1 : 1;
+}
+
+function invalidConsentResponse(): TuntunClientProtocolError {
+  return new TuntunClientProtocolError("consent response is invalid");
+}

## apps/admin/src/api/consent-contract.test.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/admin/src/api/consent-contract.test.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/consent-contract.test.ts
index e69de29..054f653 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/admin/src/api/consent-contract.test.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/consent-contract.test.ts
@@ -0,0 +1,206 @@
+import {describe, expect, it} from "vitest";
+
+import {requireConsentListView} from "./consent-contract";
+
+const profileId = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588f";
+const decisionAt = "2026-09-21T03:04:05.123456+08:00";
+const laterAt = "2026-09-22T03:04:05.123456+08:00";
+
+function consent(overrides: Record<string, unknown> = {}) {
+  return {
+    display_text: "Face recognition: Consent is current.",
+    expires_at: laterAt,
+    granted_at: decisionAt,
+    purpose: "face",
+    state: "granted",
+    updated_at: decisionAt,
+    ...overrides,
+  };
+}
+
+function list(overrides: Record<string, unknown> = {}) {
+  return {consents: [consent()], profile_id: profileId, ...overrides};
+}
+
+describe("requireConsentListView", () => {
+  it.each([
+    consent({
+      display_text: "Face recognition: No consent decision is recorded.",
+      expires_at: null,
+      granted_at: null,
+      state: "missing",
+      updated_at: null,
+    }),
+    consent({
+      display_text: "Face recognition: Consent was revoked.",
+      expires_at: null,
+      granted_at: null,
+      state: "revoked",
+    }),
+    consent(),
+    consent({
+      display_text: "Face recognition: Consent has expired.",
+      state: "expired",
+    }),
+    consent({
+      display_text: "Face recognition: Consent is not yet valid.",
+      state: "not_yet_valid",
+    }),
+    consent({
+      display_text: "Face recognition: Guardian authority has changed.",
+      expires_at: null,
+      granted_at: null,
+      state: "authority_changed",
+    }),
+    consent({
+      display_text: "Face recognition: Guardian authority has changed.",
+      state: "authority_changed",
+    }),
+  ])("accepts a valid closed state/date projection %#", entry => {
+    expect(requireConsentListView(list({consents: [entry]}), profileId)).toEqual(
+      list({consents: [entry]}),
+    );
+  });
+
+  it("accepts one through eight unique purposes including the child trial", () => {
+    const purposes = [
+      "face",
+      "voice",
+      "personalization",
+      "cloud_stt",
+      "cloud_reasoning",
+      "cloud_tts",
+      "child_durable_memory_v1",
+      "private_beta_child_trial",
+    ];
+
+    for (let count = 1; count <= purposes.length; count += 1) {
+      const entries = purposes.slice(0, count).map(purpose =>
+        consent({
+          display_text: `${purpose}: No consent decision is recorded.`,
+          expires_at: null,
+          granted_at: null,
+          purpose,
+          state: "missing",
+          updated_at: null,
+        }),
+      );
+      expect(requireConsentListView(list({consents: entries}), profileId).consents)
+        .toHaveLength(count);
+    }
+  });
+
+  it.each([
+    null,
+    [],
+    {},
+    {consents: [], profile_id: profileId, extra: true},
+    {profile_id: profileId},
+    {consents: null, profile_id: profileId},
+    {consents: [null], profile_id: profileId},
+    {consents: [consent({extra: true})], profile_id: profileId},
+    {consents: [{...consent(), display_text: undefined}], profile_id: profileId},
+  ])("rejects malformed or non-exact structures %#", value => {
+    expect(() => requireConsentListView(value, profileId)).toThrow(
+      "consent response is invalid",
+    );
+  });
+
+  it("rejects wrong or noncanonical profile bindings", () => {
+    const otherProfileId = "018f6d41-7b0d-7bb7-8c2a-64e7cbf25880";
+    expect(() => requireConsentListView(list(), otherProfileId)).toThrow();
+    expect(() =>
+      requireConsentListView(
+        list({profile_id: profileId.toUpperCase()}),
+        profileId,
+      ),
+    ).toThrow();
+    expect(() => requireConsentListView(list(), profileId.toUpperCase())).toThrow();
+  });
+
+  it.each([
+    consent({purpose: "unknown"}),
+    consent({state: "unknown"}),
+    consent({updated_at: null}),
+    consent({updated_at: "2026-09-21T03:04:06+08:00"}),
+    consent({expires_at: decisionAt}),
+    consent({expires_at: "2026-09-20T03:04:05+08:00"}),
+    consent({expires_at: null, state: "expired"}),
+    consent({granted_at: null}),
+    consent({granted_at: "2026-09-21T03:04:05"}),
+    consent({updated_at: "2026-02-30T03:04:05Z"}),
+    consent({
+      expires_at: null,
+      granted_at: null,
+      state: "missing",
+      updated_at: decisionAt,
+    }),
+    consent({
+      expires_at: null,
+      granted_at: decisionAt,
+      state: "revoked",
+    }),
+    consent({
+      expires_at: laterAt,
+      granted_at: null,
+      state: "authority_changed",
+    }),
+    consent({
+      expires_at: null,
+      granted_at: null,
+      state: "authority_changed",
+      updated_at: null,
+    }),
+  ])("rejects unknown or incoherent entry %#", entry => {
+    expect(() => requireConsentListView(list({consents: [entry]}), profileId)).toThrow();
+  });
+
+  it("rejects duplicate purposes and more than eight entries", () => {
+    const allPurposes = [
+      "face",
+      "voice",
+      "personalization",
+      "cloud_stt",
+      "cloud_reasoning",
+      "cloud_tts",
+      "web_search",
+      "child_durable_memory_v1",
+      "private_beta_child_trial",
+    ];
+    expect(() =>
+      requireConsentListView(list({consents: [consent(), consent()]}), profileId),
+    ).toThrow();
+    expect(() =>
+      requireConsentListView(
+        list({
+          consents: allPurposes.map(purpose => consent({purpose})),
+        }),
+        profileId,
+      ),
+    ).toThrow();
+  });
+
+  it.each(["", "x".repeat(257), "line\nfeed", "delete\u007f", "bad\ud800"])(
+    "rejects unsafe or oversized display copy %#",
+    displayText => {
+      expect(() =>
+        requireConsentListView(
+          list({consents: [consent({display_text: displayText})]}),
+          profileId,
+        ),
+      ).toThrow();
+    },
+  );
+
+  it("rejects non-plain outer and nested objects", () => {
+    const outer = list();
+    Object.setPrototypeOf(outer, {custom: true});
+    expect(() => requireConsentListView(outer, profileId)).toThrow();
+
+    const entry = consent();
+    Object.setPrototypeOf(entry, {custom: true});
+    expect(() =>
+      requireConsentListView(list({consents: [entry]}), profileId),
+    ).toThrow();
+  });
+});

## apps/admin/src/api/owner-console-client.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/admin/src/api/owner-console-client.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/owner-console-client.ts
index 58bf415..ce0e1a0 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/admin/src/api/owner-console-client.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/owner-console-client.ts
@@ -1,12 +1,13 @@
 import {abortableDelay, parseBoundedEventStream} from "./bounded-event-stream";
 import {parseCanonicalJson, readBoundedJson} from "./bounded-json";
+import {requireConsentListView, type ConsentListView} from "./consent-contract";
 import {
   browserLanHttpsTransport,
   browserLoopbackTransport,
   classifyOwnerBaseOrigin,
   TuntunClient,
   TuntunClientProtocolError,
   type LoopbackProofInput,
   type LoopbackTransportRequest,
   type OwnerDownloadArtifact,
   type StepUpRequired,
@@ -248,20 +249,21 @@ export type AdminApiClient = {
   activatePrivacyShield: () => Promise<PrivacyView>;
   authorityFreshMs: () => number;
   backupPage: (cursor?: string | null) => Promise<AdminReadViews["backups"]>;
   capabilities: () => Promise<OwnerConsoleCapabilitiesView>;
   clearSession: () => void;
   completeStepUp: (
     required: StepUpRequired,
     response?: {pin?: string},
   ) => Promise<string>;
   downloadOneTime: (oneTimeToken: string, options?: {signal?: AbortSignal}) => Promise<OwnerDownloadArtifact>;
+  profileConsents: (profileId: string) => Promise<ConsentListView>;
   profilePage: (cursor?: string | null) => Promise<AdminReadViews["profiles"]>;
   isAuthenticated: () => boolean;
   loginWithPasskey: () => Promise<void>;
   logout: () => Promise<void>;
   mutate: <Result>(
     request: AdminMutationRequest,
     stepUp: (required: StepUpRequired) => Promise<string>,
   ) => Promise<Result>;
   read: <Key extends AdminReadKey>(key: Key) => Promise<AdminReadViews[Key]>;
   searchOwnerConsole: (query: string, limit?: number) => Promise<OwnerSearchView>;
@@ -463,21 +465,59 @@ export function createAdminApiClient(
         publishSessionChange();
       }
       throw error;
     }
     if (client !== requestClient || !requestClient.isAuthenticated()) {
       throw new TuntunClientProtocolError("owner session changed during profile request");
     }
     return validateAdminRead("profiles", value);
   }
 
+  async function readProfileConsents(profileId: string): Promise<ConsentListView> {
+    if (!canonicalUuidPattern.test(profileId)) {
+      throw new TuntunClientProtocolError("profile id is invalid");
+    }
+    const requestClient = requireClient();
+    const requestSessionRevision = sessionRevision;
+    let value: unknown;
+    try {
+      value = await requestClient.read("/api/v1/profiles/{profile_id}/consents", {
+        path: {profile_id: profileId},
+      });
+    } catch (error) {
+      if (client !== requestClient || sessionRevision !== requestSessionRevision) {
+        throw new TuntunClientProtocolError(
+          "owner session changed during consent request",
+        );
+      }
+      if (!requestClient.isAuthenticated()) {
+        invalidateLoginOwnership();
+        client = null;
+        proofKey = null;
+        publishSessionChange();
+      }
+      throw error;
+    }
+    if (
+      client !== requestClient ||
+      sessionRevision !== requestSessionRevision ||
+      !requestClient.isAuthenticated()
+    ) {
+      throw new TuntunClientProtocolError(
+        "owner session changed during consent request",
+      );
+    }
+    return requireConsentListView(value, profileId);
+  }
+
   return {
+    profileConsents: readProfileConsents,
     profilePage: readProfilePage,
     async activatePrivacyShield() {
       const result = await requireClient().mutate(
         "POST",
         "/api/v1/privacy/activate",
         {body: {reason_code: "owner_console"}},
       );
       if (!isPrivacyView(result)) {
         throw new TuntunClientProtocolError("privacy response is invalid");
       }

## apps/admin/src/api/owner-console-client.test.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/admin/src/api/owner-console-client.test.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/owner-console-client.test.ts
index c173372..00df959 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/admin/src/api/owner-console-client.test.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/owner-console-client.test.ts
@@ -1708,20 +1708,118 @@ describe("owner console browser client", () => {
         [secondNonce, thirdNonce, fourthNonce][calls.length - 1]);},
     });
     expect(await client.profilePage()).toEqual({profiles: [], next_cursor: cursor});
     expect(await client.profilePage(cursor)).toEqual({profiles: [], next_cursor: null});
     expect(await client.read("profiles")).toEqual({profiles: [], next_cursor: null});
     expect(calls).toEqual(["http://127.0.0.1:4173/api/v1/profiles",
       `http://127.0.0.1:4173/api/v1/profiles?cursor=${cursor}`, "http://127.0.0.1:4173/api/v1/profiles"]);
     expect(proofs.map(input => input.proofNonce)).toEqual([initialNonce, secondNonce, thirdNonce]);
   });
 
+  it("loads and guards profile consents through the real nonce transport", async () => {
+    const profileId = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588f";
+    const proofs: LoopbackProofInput[] = [];
+    const fetchImpl: FetchLike = vi.fn(async () =>
+      jsonResponse(200, {
+        consents: [{
+          display_text: "Face recognition: No consent decision is recorded.",
+          expires_at: null,
+          granted_at: null,
+          purpose: "face",
+          state: "missing",
+          updated_at: null,
+        }],
+        profile_id: profileId,
+      }, secondNonce));
+    const client = createAdminApiClient({
+      baseOrigin: "http://127.0.0.1:4173",
+      fetch: fetchImpl,
+      initialSession: session(),
+      signProof: async input => {proofs.push(input); return "proof.signature";},
+    });
+
+    const response = await client.profileConsents(profileId);
+
+    expect(response.profile_id).toBe(profileId);
+    expect(response.consents[0].updated_at).toBeNull();
+    expect(fetchImpl).toHaveBeenCalledOnce();
+    expect(String(vi.mocked(fetchImpl).mock.calls[0][0])).toBe(
+      `http://127.0.0.1:4173/api/v1/profiles/${profileId}/consents`,
+    );
+    expect(proofs.map(input => input.proofNonce)).toEqual([initialNonce]);
+  });
+
+  it("rejects a noncanonical profile id before consent request I/O", async () => {
+    const fetchImpl = vi.fn<FetchLike>();
+    const client = createAdminApiClient({
+      baseOrigin: "http://127.0.0.1:4173",
+      fetch: fetchImpl,
+      initialSession: session(),
+      signProof: async () => "proof.signature",
+    });
+
+    await expect(client.profileConsents("018F6D41-7B0D-7BB7-8C2A-64E7CBF2588F"))
+      .rejects.toThrow("profile id is invalid");
+    expect(fetchImpl).not.toHaveBeenCalled();
+  });
+
+  it("rejects a malformed consent payload after the transport succeeds", async () => {
+    const profileId = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588f";
+    const client = createAdminApiClient({
+      baseOrigin: "http://127.0.0.1:4173",
+      fetch: async () => jsonResponse(200, {consents: [], profile_id: `${profileId}0`}, secondNonce),
+      initialSession: session(),
+      signProof: async () => "proof.signature",
+    });
+
+    await expect(client.profileConsents(profileId)).rejects.toThrow(
+      "consent response is invalid",
+    );
+  });
+
+  it.each(["success", "failure"] as const)(
+    "fences an old-session consent request %s",
+    async outcome => {
+      Object.defineProperty(window.navigator, "credentials", {configurable: true,
+        value: {get: vi.fn().mockResolvedValue(credential())}});
+      const profileId = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588f";
+      const pending = deferred<Response>();
+      const dispatched = deferred<void>();
+      const client = createAdminApiClient({
+        baseOrigin: "http://127.0.0.1:4173",
+        initialSession: session(),
+        signProof: async () => "proof.signature",
+        fetch: async input => {
+          const url = String(input);
+          if (url.endsWith(`/profiles/${profileId}/consents`)) {
+            dispatched.resolve();
+            return pending.promise;
+          }
+          if (url.endsWith("/options")) return jsonResponse(200, passkeyOptions());
+          if (url.endsWith("/verify")) return jsonResponse(200, session("u"));
+          throw new Error("unexpected request");
+        },
+      });
+      const request = client.profileConsents(profileId);
+      await dispatched.promise;
+      await client.loginWithPasskey();
+      if (outcome === "success") {
+        pending.resolve(jsonResponse(200, {consents: [], profile_id: profileId}, secondNonce));
+      } else {
+        pending.reject(new Error("old request failed"));
+      }
+
+      await expect(request).rejects.toThrow("owner session changed during consent request");
+      expect(client.isAuthenticated()).toBe(true);
+    },
+  );
+
   it.each([{profiles: [], next_cursor: "bad cursor"}, {profiles: [], next_cursor: "a".repeat(513)},
     {profiles: [], next_cursor: null, extra: true}, {items: [], next_cursor: null}])(
     "rejects invalid profile page %#", async page => {
       const client = createAdminApiClient({baseOrigin: "http://127.0.0.1:4173", initialSession: session(),
         signProof: async () => "proof.signature", fetch: async () => jsonResponse(200, page, secondNonce)});
       await expect(client.profilePage()).rejects.toThrow("response");
     });
 
   it.each(["profilePage", "read"] as const)("fences same-facade session replacement in %s", async method => {
     Object.defineProperty(window.navigator, "credentials", {configurable: true,

## tests/unit/admin/owner-console-client-types.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/tests/unit/admin/owner-console-client-types.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/admin/owner-console-client-types.ts
index 448b9e3..c03f375 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/tests/unit/admin/owner-console-client-types.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/admin/owner-console-client-types.ts
@@ -1,20 +1,36 @@
 import {
   type AdminMutationRequest,
   createAdminApiClient,
   type OwnerDownloadArtifact,
 } from "../../../apps/admin/src/api/owner-console-client";
+import type {ConsentListView} from "../../../apps/admin/src/api/consent-contract";
 
 declare const client: ReturnType<typeof createAdminApiClient>;
 declare const stepUp: Parameters<typeof client.mutate>[1];
 
 const profileId = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588f";
+const profileConsents: Promise<ConsentListView> = client.profileConsents(profileId);
+void profileConsents;
+declare const consentList: Awaited<typeof profileConsents>;
+const nullableDecisionTime: string | null = consentList.consents[0].updated_at;
+const closedConsentState:
+  | "authority_changed"
+  | "expired"
+  | "granted"
+  | "missing"
+  | "not_yet_valid"
+  | "revoked" = consentList.consents[0].state;
+void nullableDecisionTime;
+void closedConsentState;
+// @ts-expect-error The public facade projection omits generated schema definitions.
+void consentList.$defs;
 
 const exportRequest: AdminMutationRequest = {
   method: "POST",
   path: "/api/v1/profiles/{profile_id}/exports",
   pathParams: {profile_id: profileId},
   payload: {
     desired_export: {format: "ttbk", scope: "whole_profile"},
     exact_label: "Cafe\u0301",
   },
 };

## apps/core/src/tuntun_core/adapters/sqlcipher/owner_consent_views.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/owner_consent_views.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/owner_consent_views.py
index e69de29..6cafbd5 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/owner_consent_views.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/owner_consent_views.py
@@ -0,0 +1,270 @@
+"""Rollback-only current-owner consent status projections."""
+
+from __future__ import annotations
+
+from datetime import UTC, datetime, timedelta
+from typing import cast
+from uuid import UUID
+
+from sqlalchemy.exc import SQLAlchemyError
+from tuntun_contracts.policy import AdminSessionPrincipal
+from tuntun_contracts.ports import ClockPort
+from tuntun_core.api.owner_auth import OwnerRequestContext
+from tuntun_core.api.profile_consent_dtos import ConsentListState, ConsentListView, ConsentView
+from tuntun_core.domain.profile import ConsentPurpose, ConsentReceipt, Profile, ProfileClass
+from tuntun_core.services.identity.consent import (
+    ConsentDenied,
+    ConsentLatestAssessment,
+    ConsentService,
+    applicable_consent_purposes,
+)
+from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWork
+
+from .async_unit_of_work import AsyncUnitOfWork, AsyncUnitOfWorkFactory
+from .owner_metadata_views import OwnerMetadataAuthority
+
+_UNAVAILABLE = "owner_consent_read_unavailable"
+_MAX_INTEGER = 2**53 - 1
+
+_PURPOSE_LABELS: dict[ConsentPurpose, str] = {
+    ConsentPurpose.FACE: "Face recognition",
+    ConsentPurpose.VOICE: "Voice recognition",
+    ConsentPurpose.PERSONALIZATION: "Personalization",
+    ConsentPurpose.CLOUD_STT: "Cloud speech recognition",
+    ConsentPurpose.CLOUD_REASONING: "Cloud reasoning",
+    ConsentPurpose.CLOUD_TTS: "Cloud speech output",
+    ConsentPurpose.WEB_SEARCH: "Web search",
+    ConsentPurpose.CHILD_DURABLE_MEMORY: "Child durable memory",
+    ConsentPurpose.PRIVATE_BETA_CHILD_TRIAL: "Private-beta child trial",
+}
+_STATE_SENTENCES: dict[ConsentListState, str] = {
+    "granted": "Consent is current",
+    "revoked": "Consent was revoked",
+    "expired": "Consent has expired",
+    "missing": "No consent decision is recorded",
+    "not_yet_valid": "Consent is not yet valid",
+    "authority_changed": "Guardian authority has changed",
+}
+
+
+def _utc(value: datetime) -> datetime:
+    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() != timedelta(0):
+        raise ValueError("owner consent read requires exact UTC time")
+    return value.astimezone(UTC)
+
+
+def _earliest(values: tuple[datetime | None, ...]) -> datetime | None:
+    present = tuple(value for value in values if value is not None)
+    return min(present) if present else None
+
+
+class SqlOwnerConsentReader:
+    def __init__(
+        self,
+        *,
+        household_id: UUID,
+        async_uow_factory: AsyncUnitOfWorkFactory,
+        clock: ClockPort,
+        authority: OwnerMetadataAuthority,
+        consents: ConsentService,
+    ) -> None:
+        if (
+            type(household_id) is not UUID
+            or type(async_uow_factory) is not AsyncUnitOfWorkFactory
+            or not isinstance(clock, ClockPort)
+            or not callable(getattr(authority, "require_current_in_uow", None))
+            or type(consents) is not ConsentService
+        ):
+            raise TypeError("owner consent composition is incomplete")
+        self._household_id = household_id
+        self._factory = async_uow_factory
+        self._clock = clock
+        self._authority = authority
+        self._consents = consents
+
+    def _now(self) -> datetime:
+        return _utc(self._clock.now())
+
+    def _context(self, context: OwnerRequestContext) -> None:
+        if (
+            type(context) is not OwnerRequestContext
+            or type(context.principal) is not AdminSessionPrincipal
+        ):
+            raise TypeError("owner consent read requires exact owner context")
+        principal = context.principal
+        validated = AdminSessionPrincipal.model_validate(
+            principal.model_dump(mode="python", warnings=False),
+            strict=True,
+        )
+        if (
+            set(principal.__dict__) != set(AdminSessionPrincipal.model_fields)
+            or type(validated) is not AdminSessionPrincipal
+            or validated != principal
+        ):
+            raise ValueError("owner consent principal representation changed")
+        OwnerRequestContext(
+            principal=principal,
+            lan_origin_generation=context.lan_origin_generation,
+        )
+        for value in (
+            principal.admin_session_id,
+            principal.household_id,
+            principal.subject_id,
+        ):
+            if type(value) is not UUID:
+                raise TypeError("owner consent principal UUID must be exact")
+        for generation in (
+            principal.owner_generation,
+            principal.profile_version,
+            principal.session_version,
+        ):
+            if type(generation) is not int or not 1 <= generation <= _MAX_INTEGER:
+                raise ValueError("owner consent principal version must be exact and bounded")
+        for timestamp in (
+            principal.authenticated_at,
+            principal.idle_expires_at,
+            principal.absolute_expires_at,
+        ):
+            _utc(timestamp)
+        if principal.household_id != self._household_id:
+            raise PermissionError(_UNAVAILABLE)
+
+    def _window(self, context: OwnerRequestContext, now: datetime) -> None:
+        self._context(context)
+        principal = context.principal
+        if not (
+            principal.authenticated_at
+            <= now
+            < min(principal.idle_expires_at, principal.absolute_expires_at)
+        ):
+            raise PermissionError(_UNAVAILABLE)
+
+    async def _authorize(
+        self,
+        uow: AsyncUnitOfWork,
+        context: OwnerRequestContext,
+        now: datetime,
+    ) -> None:
+        self._window(context, now)
+        current = await self._authority.require_current_in_uow(uow, context, now)
+        self._context(current)
+        if current != context:
+            raise PermissionError(_UNAVAILABLE)
+
+    def _profile(self, profile: Profile, profile_id: UUID) -> ProfileClass:
+        if type(profile) is not Profile or profile.id != profile_id:
+            raise PermissionError(_UNAVAILABLE)
+        if profile.household_id != self._household_id:
+            raise PermissionError(_UNAVAILABLE)
+        if type(profile.profile_class) is not ProfileClass:
+            raise TypeError("owner consent profile class must be exact")
+        if not profile.active or profile.revoked_at is not None:
+            raise PermissionError(_UNAVAILABLE)
+        return profile.profile_class
+
+    def _view(
+        self,
+        purpose: ConsentPurpose,
+        assessment: ConsentLatestAssessment,
+        observed_at: datetime,
+    ) -> ConsentView:
+        if type(assessment) is not ConsentLatestAssessment:
+            raise TypeError("owner consent assessment must be exact")
+        assessment.__post_init__()
+        if assessment.observed_at != observed_at:
+            raise PermissionError(_UNAVAILABLE)
+        state: ConsentListState = assessment.state
+        receipt = assessment.latest_receipt
+        if receipt is not None and (
+            type(receipt) is not ConsentReceipt
+            or receipt.household_id != self._household_id
+            or receipt.purpose is not purpose
+        ):
+            raise PermissionError(_UNAVAILABLE)
+        granted_at = None
+        expires_at = None
+        updated_at = None
+        if receipt is not None:
+            updated_at = receipt.created_at
+            if receipt.granted:
+                granted_at = receipt.created_at
+                expires_at = receipt.expires_at
+        return ConsentView(
+            purpose=purpose,
+            state=state,
+            display_text=f"{_PURPOSE_LABELS[purpose]}: {_STATE_SENTENCES[state]}.",
+            granted_at=granted_at,
+            expires_at=expires_at,
+            updated_at=updated_at,
+        )
+
+    async def consents(
+        self,
+        context: OwnerRequestContext,
+        profile_id: UUID,
+    ) -> ConsentListView:
+        self._context(context)
+        if type(profile_id) is not UUID:
+            raise TypeError("profile ID must be exact UUID")
+        try:
+            async with self._factory() as uow:
+                identity_uow = cast(IdentityUnitOfWork, uow)
+                authorization_time = self._now()
+                await self._authorize(uow, context, authorization_time)
+                profile = await identity_uow.profiles.get_scoped(
+                    self._household_id,
+                    profile_id,
+                )
+                profile_class = self._profile(profile, profile_id)
+                observed_at = self._now()
+                if observed_at < authorization_time:
+                    raise PermissionError(_UNAVAILABLE)
+                purposes = applicable_consent_purposes(profile_class)
+                collected: list[ConsentLatestAssessment] = []
+                for purpose in purposes:
+                    collected.append(
+                        await self._consents.assess_latest_in_uow(
+                            identity_uow,
+                            profile_id,
+                            purpose,
+                            observed_at,
+                        )
+                    )
+                assessments = tuple(collected)
+                rows = tuple(
+                    self._view(purpose, assessment, observed_at)
+                    for purpose, assessment in zip(
+                        purposes,
+                        assessments,
+                        strict=True,
+                    )
+                )
+                result = ConsentListView(profile_id=profile_id, consents=rows)
+                terminal_authority_time = self._now()
+                await self._authorize(uow, context, terminal_authority_time)
+                publication_time = self._now()
+                self._window(context, publication_time)
+                if (
+                    terminal_authority_time < observed_at
+                    or publication_time < terminal_authority_time
+                ):
+                    raise PermissionError(_UNAVAILABLE)
+                boundary = _earliest(tuple(assessment.next_change_at for assessment in assessments))
+                if boundary is not None and boundary <= publication_time:
+                    raise PermissionError(_UNAVAILABLE)
+                await uow.rollback()
+            return result
+        except PermissionError:
+            raise
+        except (
+            ConsentDenied,
+            KeyError,
+            OverflowError,
+            SQLAlchemyError,
+            TypeError,
+            ValueError,
+        ) as error:
+            raise PermissionError(_UNAVAILABLE) from error
+
+
+__all__ = ("SqlOwnerConsentReader",)

## apps/core/src/tuntun_core/bootstrap/owner_read_views.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/core/src/tuntun_core/bootstrap/owner_read_views.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_read_views.py
index 7d8d0ca..9deaee7 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/core/src/tuntun_core/bootstrap/owner_read_views.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_read_views.py
@@ -1,49 +1,53 @@
 from __future__ import annotations
 
 from typing import Never
 from uuid import UUID
 
 from tuntun_contracts.ports import ClockPort
 from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
 from tuntun_core.adapters.sqlcipher.local_memory import LocalMemoryQueryService
 from tuntun_core.adapters.sqlcipher.owner_backup_views import SqlOwnerBackupReader
+from tuntun_core.adapters.sqlcipher.owner_consent_views import SqlOwnerConsentReader
 from tuntun_core.adapters.sqlcipher.owner_memory_views import SqlOwnerMemoryReader
 from tuntun_core.adapters.sqlcipher.owner_metadata_views import SqlOwnerMetadataReader
 from tuntun_core.api.auth_dtos import PasskeyListView
 from tuntun_core.api.owner_auth import OwnerAuthPorts, OwnerRequestContext
 from tuntun_core.api.owner_reads import OwnerReadPorts
 from tuntun_core.services.actions.proposals import ActionProposalService
 from tuntun_core.services.auth.owner_passkeys import ProductionOwnerPasskeyAuthService
+from tuntun_core.services.identity.consent import ConsentService
 from tuntun_core.services.identity.runtime import Task1IdentityKeyBundle
 
 
 def build_owner_read_ports(
     *,
     household_id: UUID,
     async_uow_factory: AsyncUnitOfWorkFactory,
     clock: ClockPort,
     keys: Task1IdentityKeyBundle,
     auth: OwnerAuthPorts,
     memory_queries: LocalMemoryQueryService,
     action_proposals: ActionProposalService,
+    consents: ConsentService,
 ) -> OwnerReadPorts:
     """Compose bounded owner reads over the installed auth and identity runtime."""
 
     if (
         type(household_id) is not UUID
         or type(async_uow_factory) is not AsyncUnitOfWorkFactory
         or not callable(getattr(clock, "now", None))
         or type(keys) is not Task1IdentityKeyBundle
         or type(auth) is not OwnerAuthPorts
         or type(memory_queries) is not LocalMemoryQueryService
         or type(action_proposals) is not ActionProposalService
+        or type(consents) is not ConsentService
     ):
         raise TypeError("owner read composition is incomplete")
     service = auth.sessions
     if type(service) is not ProductionOwnerPasskeyAuthService or any(
         slot is not service
         for slot in (auth.login, auth.loopback_proofs, auth.step_up, auth.credentials)
     ):
         raise TypeError("owner read composition authority is incomplete")
 
     metadata = SqlOwnerMetadataReader(
@@ -62,20 +66,27 @@ def build_owner_read_ports(
     )
     memories = SqlOwnerMemoryReader(
         household_id=household_id,
         async_uow_factory=async_uow_factory,
         clock=clock,
         keys=keys,
         authority=service,
         memory_queries=memory_queries,
         action_proposals=action_proposals,
     )
+    consent_reader = SqlOwnerConsentReader(
+        household_id=household_id,
+        async_uow_factory=async_uow_factory,
+        clock=clock,
+        authority=service,
+        consents=consents,
+    )
 
     async def passkeys(context: OwnerRequestContext) -> PasskeyListView:
         if type(context) is not OwnerRequestContext or (
             context.principal.household_id != household_id
         ):
             raise PermissionError("owner_read_household_mismatch")
         return await service.passkeys(context)
 
     async def unavailable(*args: object) -> Never:
         del args
@@ -84,21 +95,21 @@ def build_owner_read_ports(
     return OwnerReadPorts(
         overview_reader=unavailable,
         provider_list_reader=unavailable,
         budget_reader=unavailable,
         reachy_reader=unavailable,
         offline_capability_reader=unavailable,
         privacy_reader=unavailable,
         access_config_reader=unavailable,
         passkey_list_reader=passkeys,
         profile_reader=metadata.profile,
-        consent_list_reader=unavailable,
+        consent_list_reader=consent_reader.consents,
         enrollment_reader=metadata.enrollment,
         memory_reader=memories.memory,
         backup_list_reader=backups.backups,
         profile_list_reader=metadata.profiles,
         memory_list_reader=memories.memories,
         approval_list_reader=unavailable,
         owner_search_reader=unavailable,
         search_status_reader=unavailable,
         audit_list_reader=unavailable,
     )

## apps/core/src/tuntun_core/bootstrap/owner_mutations.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/core/src/tuntun_core/bootstrap/owner_mutations.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_mutations.py
index 433fb3c..821a201 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/core/src/tuntun_core/bootstrap/owner_mutations.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_mutations.py
@@ -24,20 +24,21 @@ from tuntun_core.bootstrap.action_memory import (
     require_lifecycle_external_action_provider_ready,
 )
 from tuntun_core.bootstrap.owner_read_views import build_owner_read_ports
 from tuntun_core.services.actions.executor import ActionMutationCoordinatorPort
 from tuntun_core.services.auth.local import LocalAuthenticationService
 from tuntun_core.services.auth.owner_passkeys import (
     ProductionOwnerPasskeyAuthService,
     build_production_owner_auth_ports,
 )
 from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
+from tuntun_core.services.identity.consent import ConsentService
 from tuntun_core.services.identity.runtime import Task1IdentityKeyBundle
 from tuntun_core.services.transactions.mutation_scope import AtomicMutationScope
 
 
 @dataclass(frozen=True, slots=True)
 class OwnerProfileMutationRuntime:
     auth: OwnerAuthPorts
     reads: OwnerReadPorts
     mutations: MutationCoordinator
     profile_mutations: OwnerProfileMutationPorts
@@ -78,20 +79,21 @@ def build_owner_profile_mutation_runtime(
     The caller supplies the already-installed action/lifecycle and identity runtime.
     This builder performs no provider, Keychain, listener, or hardware operations.
     Auth ports and mutation revalidation share one production WebAuthn service;
     issued grants use the same key material as the identity/action runtime.
     """
     if (
         type(household_id) is not UUID
         or type(async_uow_factory) is not AsyncUnitOfWorkFactory
         or type(keys) is not Task1IdentityKeyBundle
         or type(action_memory) is not ActionMemoryRuntime
+        or type(action_memory.child_memory_consents) is not ConsentService
         or type(authentication) is not LocalAuthenticationService
         or type(relying_party) is not WebAuthnRelyingParty
     ):
         raise TypeError("owner profile composition is incomplete")
     require_lifecycle_external_action_provider_ready(action_memory.action_provider_registry)
     ports = build_production_owner_auth_ports(
         uow_factory=async_uow_factory,
         clock=clock,
         relying_party=relying_party,
         local_authentication=authentication,
@@ -104,20 +106,21 @@ def build_owner_profile_mutation_runtime(
     ):
         raise TypeError("owner profile composition authority is incomplete")
     reads = build_owner_read_ports(
         household_id=household_id,
         async_uow_factory=async_uow_factory,
         clock=clock,
         keys=keys,
         auth=ports,
         memory_queries=action_memory.memory_queries,
         action_proposals=action_memory.action_proposals,
+        consents=action_memory.child_memory_consents,
     )
     authority = _HouseholdOwnerAuthority(household_id, ports.sessions)
     ids = UuidFactory()
     profiles_mapper = ProfileLifecycleActionMapper(
         authority=authority,
         profile_crypto=ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id),
         commitments=action_memory.action_parameter_commitments,
         provenance=action_memory.action_provenance,
         sources=action_memory.local_action_sources,
         clock=clock,

## apps/core/src/tuntun_core/api/owner_reads.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/core/src/tuntun_core/api/owner_reads.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/owner_reads.py
index dfdd8d4..6689b41 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/core/src/tuntun_core/api/owner_reads.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/owner_reads.py
@@ -36,20 +36,21 @@ from tuntun_core.api.owner_admin_dtos import (
     ApprovalFilter,
     ApprovalListView,
     BudgetView,
     OwnerSearchFilter,
     OwnerSearchView,
     ProviderListView,
 )
 from tuntun_core.api.owner_auth import OwnerRequestContext, revalidate_owner_request_context
 from tuntun_core.api.profile_consent_dtos import (
     ConsentListView,
+    ConsentView,
     OverviewView,
     ProfileFilter,
     ProfileListView,
     ProfileView,
 )
 from tuntun_core.api.search_dtos import SearchStatusV1
 
 _CANONICAL_UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
 _RFC3339_QUERY = re.compile(
     r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
@@ -315,20 +316,59 @@ async def require_exact_owner_argument_read_model[ReadArgument, OwnerReadModel:
     try:
         bound_argument = result_argument(result)
     except Exception as error:
         raise owner_read_unavailable() from error
     if type(bound_argument) is not type(argument) or bound_argument != argument:
         raise owner_read_unavailable()
     await revalidate_owner_request_context(request, context)
     return result
 
 
+async def require_exact_owner_consent_read(
+    request: Request,
+    reader: ConsentListReader,
+    context: OwnerRequestContext,
+    profile_id: UUID,
+) -> ConsentListView:
+    try:
+        result = await reader(context, profile_id)
+        if type(result) is not ConsentListView:
+            raise TypeError("exact consent list required")
+        if set(result.__dict__) != set(ConsentListView.model_fields):
+            raise ValueError("exact consent list fields required")
+        if type(result.profile_id) is not UUID or result.profile_id != profile_id:
+            raise ValueError("consent list profile mismatch")
+        if type(result.consents) is not tuple or any(
+            type(item) is not ConsentView for item in result.consents
+        ):
+            raise TypeError("exact consent tuple required")
+        if any(set(item.__dict__) != set(ConsentView.model_fields) for item in result.consents):
+            raise ValueError("exact consent item fields required")
+        rebuilt = ConsentListView.model_validate(
+            result.model_dump(mode="python", warnings="error"),
+            strict=True,
+        )
+        exact_result = type(rebuilt) is ConsentListView and rebuilt == result
+        if (
+            not exact_result
+            or type(rebuilt.profile_id) is not UUID
+            or rebuilt.profile_id != profile_id
+            or type(rebuilt.consents) is not tuple
+            or any(type(item) is not ConsentView for item in rebuilt.consents)
+        ):
+            raise ValueError("consent result reconstruction changed")
+    except Exception as error:
+        raise owner_read_unavailable() from error
+    await revalidate_owner_request_context(request, context)
+    return rebuilt
+
+
 async def require_exact_owner_memory_read(
     request: Request,
     reader: MemoryReader,
     context: OwnerRequestContext,
     memory_handle: str,
 ) -> MemoryView:
     try:
         result = await reader(context, memory_handle)
     except Exception as error:
         raise owner_read_unavailable() from error
@@ -443,15 +483,16 @@ __all__ = (
     "ProfileReader",
     "ProfileListReader",
     "ProviderListReader",
     "ReachyReader",
     "SearchStatusReader",
     "owner_read_ports_from_request",
     "owner_read_request_invalid",
     "owner_read_unavailable",
     "reject_owner_read_request_authority",
     "require_exact_owner_argument_read_model",
+    "require_exact_owner_consent_read",
     "require_exact_owner_filter_query",
     "require_exact_owner_filtered_read_model",
     "require_exact_owner_memory_read",
     "require_exact_owner_read_model",
 )

## apps/core/src/tuntun_core/api/routes/owner_reads.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/core/src/tuntun_core/api/routes/owner_reads.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/routes/owner_reads.py
index bb26f8f..a11dd99 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/core/src/tuntun_core/api/routes/owner_reads.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/routes/owner_reads.py
@@ -41,20 +41,21 @@ from tuntun_core.api.owner_auth import (
     OwnerRequestContext,
     owner_context,
     revalidate_owner_request_context,
 )
 from tuntun_core.api.owner_reads import (
     CanonicalUuidPath,
     OpaqueMemoryHandlePath,
     owner_read_ports_from_request,
     reject_owner_read_request_authority,
     require_exact_owner_argument_read_model,
+    require_exact_owner_consent_read,
     require_exact_owner_filter_query,
     require_exact_owner_filtered_read_model,
     require_exact_owner_memory_read,
     require_exact_owner_read_model,
 )
 from tuntun_core.api.profile_consent_dtos import (
     ConsentListView,
     OverviewView,
     ProfileFilter,
     ProfileListView,
@@ -233,27 +234,25 @@ def register_owner_read_routes(app: FastAPI) -> None:
             lambda result: result.profile_id,
         )
 
     async def consents(
         profile_id: CanonicalUuidPath,
         request: Request,
         context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
     ) -> ConsentListView:
         await reject_owner_read_request_authority(request)
         ports = owner_read_ports_from_request(request)
-        return await require_exact_owner_argument_read_model(
+        return await require_exact_owner_consent_read(
             request,
             ports.consents,
             context,
             profile_id,
-            ConsentListView,
-            lambda result: result.profile_id,
         )
 
     async def enrollment(
         enrollment_id: CanonicalUuidPath,
         request: Request,
         context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
     ) -> EnrollmentView:
         await reject_owner_read_request_authority(request)
         ports = owner_read_ports_from_request(request)
         return await require_exact_owner_argument_read_model(

## tests/integration/storage/test_owner_consent_views.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/tests/integration/storage/test_owner_consent_views.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_consent_views.py
index e69de29..61cb7de 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/tests/integration/storage/test_owner_consent_views.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_consent_views.py
@@ -0,0 +1,643 @@
+from __future__ import annotations
+
+import importlib
+import importlib.util
+from datetime import timedelta
+from typing import Any
+from uuid import uuid4
+
+import pytest
+from tuntun_contracts.policy import AdminSessionPrincipal
+from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
+from tuntun_core.api.owner_auth import OwnerRequestContext
+from tuntun_core.bootstrap.container import build_task1_identity_container
+from tuntun_core.domain.profile import ConsentPurpose, ConsentReceipt
+from tuntun_core.services.identity.consent import (
+    ConsentDenied,
+    ConsentService,
+    _subject_consent_receipt_fields,
+)
+from tuntun_core.services.identity.runtime import HmacReceiptSigner
+from tuntun_core.services.storage_time import utc_storage
+
+from tests.integration.storage import test_owner_metadata_views as metadata_support
+
+pytestmark = pytest.mark.asyncio
+metadata_runtime = metadata_support.runtime
+_COMMON = ("face", "voice", "personalization", "cloud_stt", "cloud_reasoning", "cloud_tts")
+
+
+def _service(rt: Any) -> Any:
+    return build_task1_identity_container(rt.factory, rt.clock, rt.keys).identity_services.consents
+
+
+def _reader(rt: Any, **overrides: Any) -> Any:
+    module = "tuntun_core.adapters.sqlcipher.owner_consent_views"
+    assert importlib.util.find_spec(module) is not None, "real owner consent reader is required"
+    consents = overrides.pop("consents", None)
+    values = {
+        "household_id": rt.household,
+        "async_uow_factory": rt.factory,
+        "clock": rt.clock,
+        "authority": rt.service,
+        "consents": _service(rt) if consents is None else consents,
+    }
+    return importlib.import_module(module).SqlOwnerConsentReader(**{**values, **overrides})
+
+
+def _receipt(rt: Any, subject: Any, *, child: bool = False, **changes: Any) -> ConsentReceipt:
+    now = rt.clock.now()
+    fields = {
+        "household_id": rt.household,
+        "subject_id": subject,
+        "actor_id": rt.owner if child else subject,
+        "guardian_id": rt.owner if child else None,
+        "guardian_generation": 1 if child else None,
+        "purpose": ConsentPurpose.FACE,
+        "granted": True,
+        "policy_version": "phase1-v1",
+        "disclosure_version": "phase1-disclosure-v1",
+        "created_at": now - timedelta(minutes=1),
+        "expires_at": now + timedelta(days=1),
+    }
+    fields.update(changes)
+    signer = HmacReceiptSigner(rt.keys.receipt.root_key, key_id=rt.keys.receipt.key_id)
+    key_id, signature = signer.sign_fields(
+        "subject_consent_receipt", _subject_consent_receipt_fields(**fields)
+    )
+    receipt = ConsentReceipt(id=uuid4(), commitment_key_id=key_id, receipt_hmac=signature, **fields)
+    with rt.engine.begin() as tx:
+        tx.exec_driver_sql(
+            "INSERT INTO consent_receipts "
+            "(id,household_id,subject_id,actor_id,guardian_id,guardian_generation,purpose,"
+            "granted,policy_version,disclosure_version,commitment_key_id,receipt_hmac,"
+            "created_at,expires_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
+            (
+                str(receipt.id),
+                str(receipt.household_id),
+                str(receipt.subject_id),
+                str(receipt.actor_id),
+                None if receipt.guardian_id is None else str(receipt.guardian_id),
+                receipt.guardian_generation,
+                receipt.purpose.value,
+                int(receipt.granted),
+                receipt.policy_version,
+                receipt.disclosure_version,
+                receipt.commitment_key_id,
+                receipt.receipt_hmac,
+                utc_storage(receipt.created_at),
+                None if receipt.expires_at is None else utc_storage(receipt.expires_at),
+            ),
+        )
+    return receipt
+
+
+async def test_real_consent_fixture_authenticates_without_current_pointer(
+    metadata_runtime: Any,
+) -> None:
+    rt = metadata_runtime
+    subject = metadata_support._profile(rt, "k2")
+    receipt = _receipt(rt, subject, child=True)
+    service = _service(rt)
+    async with rt.factory() as uow:
+        current = await service.require_current_in_uow(
+            uow, subject, ConsentPurpose.FACE, rt.clock.now()
+        )
+        assert current == receipt
+        assert (await uow.profiles.get(subject)).current_consent_receipt_ids == ()
+        await uow.rollback()
+
+
+@pytest.mark.parametrize(
+    ("case", "expected"),
+    (
+        ("missing", "missing"),
+        ("granted", "granted"),
+        ("unbounded", "granted"),
+        ("revoked", "revoked"),
+        ("expired", "expired"),
+        ("not_yet_valid", "not_yet_valid"),
+        ("authority_changed", "authority_changed"),
+    ),
+)
+async def test_real_sql_fixture_produces_each_authenticated_latest_state(
+    metadata_runtime: Any,
+    case: str,
+    expected: str,
+) -> None:
+    """Prove the private SQL/signing fixture itself before exercising the new reader."""
+
+    rt = metadata_runtime
+    subject = metadata_support._profile(rt, "k2")
+    now = rt.clock.now()
+    receipt = None
+    if case != "missing":
+        changes = {
+            "unbounded": {"expires_at": None},
+            "revoked": {"granted": False, "expires_at": now - timedelta(minutes=1)},
+            "expired": {"expires_at": now},
+            "not_yet_valid": {"created_at": now + timedelta(hours=1)},
+            "authority_changed": {"guardian_generation": 2},
+        }.get(case, {})
+        receipt = _receipt(rt, subject, child=True, **changes)
+
+    service = _service(rt)
+    async with rt.factory() as uow:
+        result = await service.assess_latest_in_uow(
+            uow,
+            subject,
+            ConsentPurpose.FACE,
+            now,
+        )
+        assert result.state == expected
+        assert result.latest_receipt == receipt
+        assert result.observed_at == now
+        await uow.rollback()
+
+
+async def test_real_sql_fixture_rejects_corrupt_latest_without_older_fallback(
+    metadata_runtime: Any,
+) -> None:
+    rt = metadata_runtime
+    subject = metadata_support._profile(rt, "k2")
+    _receipt(
+        rt,
+        subject,
+        child=True,
+        created_at=rt.clock.now() - timedelta(hours=1),
+    )
+    latest = _receipt(rt, subject, child=True)
+    with rt.engine.begin() as tx:
+        tx.exec_driver_sql(
+            "UPDATE consent_receipts SET receipt_hmac=? WHERE id=?",
+            (b"x" * 32, str(latest.id)),
+        )
+    service = _service(rt)
+    async with rt.factory() as uow:
+        with pytest.raises(ConsentDenied, match="^consent_receipt_hmac_invalid$"):
+            await service.assess_latest_in_uow(
+                uow,
+                subject,
+                ConsentPurpose.FACE,
+                rt.clock.now(),
+            )
+        await uow.rollback()
+
+
+@pytest.mark.parametrize("profile_class", ("owner", "adult", "k2", "n1"))
+async def test_all_applicable_missing_consents_are_read_only_and_have_no_invented_dates(
+    metadata_runtime: Any, profile_class: str, monkeypatch: pytest.MonkeyPatch
+) -> None:
+    rt = metadata_runtime
+    subject = rt.owner if profile_class == "owner" else metadata_support._profile(rt, profile_class)
+
+    def no_decryption(*args: Any, **kwargs: Any) -> None:
+        raise AssertionError("consent status decrypted profile content")
+
+    monkeypatch.setattr(ProfileCrypto, "open_display_label", no_decryption)
+    reader = _reader(rt)
+    rt.statements.clear()
+    result = await reader.consents(rt.context, subject)
+    expected = _COMMON + (
+        ("web_search",)
+        if profile_class in {"owner", "adult"}
+        else (
+            "child_durable_memory_v1",
+            "private_beta_child_trial",
+        )
+    )
+    assert result.profile_id == subject
+    assert tuple(row.purpose.value for row in result.consents) == expected
+    assert all(row.state == "missing" for row in result.consents)
+    assert all(
+        row.granted_at is row.expires_at is row.updated_at is None for row in result.consents
+    )
+    expected_labels = (
+        "Face recognition",
+        "Voice recognition",
+        "Personalization",
+        "Cloud speech recognition",
+        "Cloud reasoning",
+        "Cloud speech output",
+        *(
+            ("Web search",)
+            if profile_class in {"owner", "adult"}
+            else ("Child durable memory", "Private-beta child trial")
+        ),
+    )
+    assert tuple(row.display_text for row in result.consents) == tuple(
+        f"{label}: No consent decision is recorded." for label in expected_labels
+    )
+    assert not any(
+        sql.lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE", "REPLACE"))
+        for sql in rt.statements
+    )
+    assert not any("memory_records" in sql or "biometric_templates" in sql for sql in rt.statements)
+
+
+@pytest.mark.parametrize(
+    "case",
+    (
+        "granted",
+        "unbounded",
+        "revoked",
+        "expired",
+        "not_yet_valid",
+        "authority_changed",
+        "authority_changed_revoked",
+    ),
+)
+async def test_latest_authenticated_states_and_timestamps(
+    metadata_runtime: Any,
+    case: str,
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    rt = metadata_runtime
+    subject = metadata_support._profile(rt, "k2")
+    now = rt.clock.now()
+    changes = {
+        "unbounded": {"expires_at": None},
+        "revoked": {"granted": False, "expires_at": now - timedelta(minutes=1)},
+        "expired": {"expires_at": now},
+        "not_yet_valid": {"created_at": now + timedelta(hours=1)},
+        "authority_changed": {"guardian_generation": 2},
+        "authority_changed_revoked": {
+            "guardian_generation": 2,
+            "granted": False,
+            "expires_at": now - timedelta(minutes=1),
+        },
+    }.get(case, {})
+    receipt = _receipt(rt, subject, child=True, **changes)
+
+    def no_decryption(*args: Any, **kwargs: Any) -> None:
+        raise AssertionError("consent status decrypted profile content")
+
+    monkeypatch.setattr(ProfileCrypto, "open_display_label", no_decryption)
+    service = _service(rt)
+    rt.statements.clear()
+    result = await _reader(rt, consents=service).consents(rt.context, subject)
+    read_statements = tuple(rt.statements)
+    row = result.consents[0]
+    expected_state = (
+        "granted"
+        if case == "unbounded"
+        else "authority_changed"
+        if case == "authority_changed_revoked"
+        else case
+    )
+    assert row.state == expected_state
+    assert row.updated_at == receipt.created_at
+    assert row.granted_at == (receipt.created_at if receipt.granted else None)
+    assert row.expires_at == (receipt.expires_at if receipt.granted else None)
+    assert len(result.consents) == 8
+    expected_sentence = {
+        "granted": "Consent is current.",
+        "unbounded": "Consent is current.",
+        "revoked": "Consent was revoked.",
+        "expired": "Consent has expired.",
+        "not_yet_valid": "Consent is not yet valid.",
+        "authority_changed": "Guardian authority has changed.",
+        "authority_changed_revoked": "Guardian authority has changed.",
+    }[case]
+    assert row.display_text == f"Face recognition: {expected_sentence}"
+    for forbidden in (str(receipt.id), receipt.commitment_key_id, str(rt.owner)):
+        assert forbidden not in result.model_dump_json()
+    assert not any(
+        sql.lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE", "REPLACE"))
+        for sql in read_statements
+    )
+    assert not any(
+        table in sql.lower()
+        for table in ("memory_records", "biometric_templates", "encrypted_display_label")
+        for sql in read_statements
+    )
+    async with rt.factory() as uow:
+        if row.state == "granted":
+            assert (
+                await service.require_current_in_uow(uow, subject, receipt.purpose, now) == receipt
+            )
+        else:
+            with pytest.raises(ConsentDenied):
+                await service.require_current_in_uow(uow, subject, receipt.purpose, now)
+        await uow.rollback()
+
+
+async def test_complete_child_list_includes_current_trial_and_durable_memory(
+    metadata_runtime: Any,
+) -> None:
+    rt = metadata_runtime
+    subject = metadata_support._profile(rt, "n1")
+    purposes = _COMMON + ("child_durable_memory_v1", "private_beta_child_trial")
+    for purpose in purposes:
+        _receipt(rt, subject, child=True, purpose=ConsentPurpose(purpose))
+    result = await _reader(rt).consents(rt.context, subject)
+    assert tuple(row.purpose.value for row in result.consents) == purposes
+    assert all(row.state == "granted" for row in result.consents)
+
+
+@pytest.mark.parametrize("case", ("future", "revoked", "corrupt"))
+async def test_latest_decision_never_resurrects_older_grant(
+    metadata_runtime: Any, case: str
+) -> None:
+    rt = metadata_runtime
+    subject = metadata_support._profile(rt)
+    _receipt(rt, subject, created_at=rt.clock.now() - timedelta(hours=1))
+    latest = _receipt(
+        rt,
+        subject,
+        **{
+            "future": {"created_at": rt.clock.now() + timedelta(hours=1)},
+            "revoked": {"granted": False, "expires_at": rt.clock.now() - timedelta(minutes=1)},
+            "corrupt": {},
+        }[case],
+    )
+    if case == "corrupt":
+        with rt.engine.begin() as tx:
+            tx.exec_driver_sql(
+                "UPDATE consent_receipts SET receipt_hmac=? WHERE id=?", (b"x" * 32, str(latest.id))
+            )
+        with pytest.raises(PermissionError):
+            await _reader(rt).consents(rt.context, subject)
+    else:
+        result = await _reader(rt).consents(rt.context, subject)
+        assert result.consents[0].state == ("not_yet_valid" if case == "future" else "revoked")
+        assert result.consents[0].updated_at == latest.created_at
+
+
+@pytest.mark.parametrize("case", ("missing", "inactive", "revoked", "wrong_household"))
+async def test_target_scope_and_lifecycle_deny_read(metadata_runtime: Any, case: str) -> None:
+    rt = metadata_runtime
+    subject = metadata_support._profile(rt)
+    if case == "missing":
+        subject = uuid4()
+    else:
+        with rt.engine.begin() as tx:
+            if case == "inactive":
+                tx.exec_driver_sql("UPDATE subjects SET active=0 WHERE id=?", (str(subject),))
+            elif case == "revoked":
+                tx.exec_driver_sql(
+                    "UPDATE subjects SET active=0,revoked_at=? WHERE id=?",
+                    (utc_storage(rt.clock.now()), str(subject)),
+                )
+            else:
+                other = uuid4()
+                tx.exec_driver_sql(
+                    "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
+                    "VALUES(?,?,?,?)",
+                    (str(other), b"not-read", "Asia/Singapore", utc_storage(rt.clock.now())),
+                )
+                tx.exec_driver_sql(
+                    "UPDATE subjects SET household_id=? WHERE id=?", (str(other), str(subject))
+                )
+    with pytest.raises(PermissionError):
+        await _reader(rt).consents(rt.context, subject)
+
+
+@pytest.mark.parametrize(
+    "case", ("owner_epoch", "credential_revoked", "session_version", "expired")
+)
+async def test_current_owner_authority_is_required(metadata_runtime: Any, case: str) -> None:
+    rt = metadata_runtime
+    subject = metadata_support._profile(rt)
+    with rt.engine.begin() as tx:
+        if case == "owner_epoch":
+            tx.exec_driver_sql(
+                "UPDATE current_owner_authority SET owner_generation=2 WHERE household_id=?",
+                (str(rt.household),),
+            )
+        elif case == "credential_revoked":
+            tx.exec_driver_sql(
+                "UPDATE webauthn_credentials SET revoked_at=?", (utc_storage(rt.clock.now()),)
+            )
+        elif case == "session_version":
+            tx.exec_driver_sql(
+                "UPDATE admin_sessions SET session_version=2 WHERE id=?",
+                (str(rt.context.principal.admin_session_id),),
+            )
+    if case == "expired":
+        rt.clock.now = lambda: rt.context.principal.absolute_expires_at
+    with pytest.raises(PermissionError):
+        await _reader(rt).consents(rt.context, subject)
+
+
+@pytest.mark.parametrize("case", ("expiry", "future_start", "backward"))
+async def test_read_rejects_time_transition_before_publication(
+    metadata_runtime: Any, case: str
+) -> None:
+    rt = metadata_runtime
+    subject = metadata_support._profile(rt)
+    now = rt.clock.now()
+    boundary = now + timedelta(seconds=1)
+    _receipt(
+        rt,
+        subject,
+        **{
+            "expiry": {"expires_at": boundary},
+            "future_start": {"created_at": boundary},
+            "backward": {},
+        }[case],
+    )
+    service = _service(rt)
+    original = service.assess_latest_in_uow
+    observed_uows: list[Any] = []
+
+    async def advance_clock(uow: Any, target: Any, purpose: Any, observed: Any) -> Any:
+        result = await original(uow, target, purpose, observed)
+        observed_uows.append(uow)
+        assert observed == now
+        rt.clock.now = lambda: now - timedelta(seconds=1) if case == "backward" else boundary
+        return result
+
+    service.assess_latest_in_uow = advance_clock
+    with pytest.raises(PermissionError):
+        await _reader(rt, consents=service).consents(rt.context, subject)
+    assert len(observed_uows) == 7
+    assert all(uow is observed_uows[0] for uow in observed_uows)
+    assert rt.factory._active_owner is None
+
+
+async def test_read_uses_earliest_next_change_across_all_purposes(
+    metadata_runtime: Any,
+) -> None:
+    rt = metadata_runtime
+    subject = metadata_support._profile(rt)
+    now = rt.clock.now()
+    _receipt(rt, subject, purpose=ConsentPurpose.FACE, expires_at=now + timedelta(seconds=2))
+    _receipt(rt, subject, purpose=ConsentPurpose.VOICE, expires_at=now + timedelta(seconds=1))
+    service = _service(rt)
+    original = service.assess_latest_in_uow
+    observed: list[tuple[Any, ConsentPurpose, Any]] = []
+
+    async def cross_second_boundary(
+        uow: Any,
+        target: Any,
+        purpose: ConsentPurpose,
+        fixed_now: Any,
+    ) -> Any:
+        result = await original(uow, target, purpose, fixed_now)
+        observed.append((uow, purpose, fixed_now))
+        if purpose is ConsentPurpose.CLOUD_TTS:
+            rt.clock.now = lambda: now + timedelta(seconds=1)
+        return result
+
+    service.assess_latest_in_uow = cross_second_boundary
+    with pytest.raises(PermissionError):
+        await _reader(rt, consents=service).consents(rt.context, subject)
+    assert [purpose for _, purpose, _ in observed] == [
+        ConsentPurpose.FACE,
+        ConsentPurpose.VOICE,
+        ConsentPurpose.PERSONALIZATION,
+        ConsentPurpose.CLOUD_STT,
+        ConsentPurpose.CLOUD_REASONING,
+        ConsentPurpose.CLOUD_TTS,
+        ConsentPurpose.WEB_SEARCH,
+    ]
+    assert all(uow is observed[0][0] and fixed_now == now for uow, _, fixed_now in observed)
+    assert rt.factory._active_owner is None
+
+
+async def test_reader_revalidates_owner_in_same_uow_after_assessment(
+    metadata_runtime: Any,
+) -> None:
+    rt = metadata_runtime
+    subject = metadata_support._profile(rt)
+    service = rt.service
+    original = service.require_current_in_uow
+    calls: list[tuple[Any, OwnerRequestContext, Any]] = []
+
+    async def reject_terminal_revalidation(
+        uow: Any,
+        context: OwnerRequestContext,
+        now: Any,
+    ) -> OwnerRequestContext:
+        calls.append((uow, context, now))
+        if len(calls) == 2:
+            raise PermissionError("synthetic terminal owner change")
+        return await original(uow, context, now)
+
+    service.require_current_in_uow = reject_terminal_revalidation
+    with pytest.raises(PermissionError, match="synthetic terminal owner change"):
+        await _reader(rt, authority=service).consents(rt.context, subject)
+    assert len(calls) == 2
+    assert calls[0][0] is calls[1][0]
+    assert calls[0][1] is calls[1][1] is rt.context
+    assert calls[0][2] == calls[1][2] == rt.clock.now()
+    assert rt.factory._active_owner is None
+
+
+@pytest.mark.parametrize("case", ("consent_boundary", "owner_expiry"))
+async def test_publication_time_is_sampled_after_terminal_authority_await(
+    metadata_runtime: Any,
+    case: str,
+) -> None:
+    rt = metadata_runtime
+    subject = metadata_support._profile(rt)
+    now = rt.clock.now()
+    if case == "consent_boundary":
+        boundary = now + timedelta(seconds=1)
+        _receipt(rt, subject, expires_at=boundary)
+    else:
+        boundary = rt.context.principal.idle_expires_at
+    service = rt.service
+    original = service.require_current_in_uow
+    calls = 0
+
+    async def cross_during_terminal_authority(
+        uow: Any,
+        context: OwnerRequestContext,
+        checked_at: Any,
+    ) -> OwnerRequestContext:
+        nonlocal calls
+        calls += 1
+        current = await original(uow, context, checked_at)
+        if calls == 2:
+            rt.clock.now = lambda: boundary
+        return current
+
+    service.require_current_in_uow = cross_during_terminal_authority
+    with pytest.raises(PermissionError):
+        await _reader(rt, authority=service).consents(rt.context, subject)
+    assert calls == 2
+    assert rt.factory._active_owner is None
+
+
+async def test_one_corrupt_purpose_denies_other_valid_purposes(metadata_runtime: Any) -> None:
+    rt = metadata_runtime
+    subject = metadata_support._profile(rt)
+    _receipt(rt, subject)
+    latest = _receipt(rt, subject, purpose=ConsentPurpose.CLOUD_TTS)
+    with rt.engine.begin() as tx:
+        tx.exec_driver_sql(
+            "UPDATE consent_receipts SET receipt_hmac=? WHERE id=?", (b"x" * 32, str(latest.id))
+        )
+    reader = _reader(rt)
+    rt.statements.clear()
+    with pytest.raises(PermissionError):
+        await reader.consents(rt.context, subject)
+    assert rt.factory._active_owner is None
+    assert not any(
+        sql.lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE", "REPLACE"))
+        for sql in rt.statements
+    )
+
+
+async def test_exact_context_profile_id_and_epoch_are_required_before_sql(
+    metadata_runtime: Any,
+) -> None:
+    rt = metadata_runtime
+    reader = _reader(rt)
+    wrong_household = OwnerRequestContext(
+        principal=rt.context.principal.model_copy(update={"household_id": uuid4()})
+    )
+    unsafe_epoch_principal = AdminSessionPrincipal.model_construct(
+        **{
+            **rt.context.principal.model_dump(mode="python"),
+            "owner_generation": True,
+        }
+    )
+    unsafe_epoch = OwnerRequestContext(principal=unsafe_epoch_principal)
+
+    class ContextSubclass(OwnerRequestContext):
+        pass
+
+    rt.statements.clear()
+    attempts = (
+        (wrong_household, rt.owner),
+        (unsafe_epoch, rt.owner),
+        (ContextSubclass(principal=rt.context.principal), rt.owner),
+        (rt.context, str(rt.owner)),
+        (object(), rt.owner),
+    )
+    for context, profile_id in attempts:
+        with pytest.raises((PermissionError, TypeError, ValueError)):
+            await reader.consents(context, profile_id)
+    assert rt.statements == []
+
+
+async def test_reader_constructor_rejects_incomplete_composition_before_sql(
+    metadata_runtime: Any,
+) -> None:
+    rt = metadata_runtime
+    valid = {
+        "household_id": rt.household,
+        "async_uow_factory": rt.factory,
+        "clock": rt.clock,
+        "authority": rt.service,
+        "consents": _service(rt),
+    }
+    replacements = (
+        {"household_id": str(rt.household)},
+        {"async_uow_factory": object()},
+        {"clock": object()},
+        {"authority": object()},
+        {"consents": object()},
+        {"consents": ConsentService},
+    )
+    module = "tuntun_core.adapters.sqlcipher.owner_consent_views"
+    assert importlib.util.find_spec(module) is not None, "real owner consent reader is required"
+    reader_type = importlib.import_module(module).SqlOwnerConsentReader
+    rt.statements.clear()
+    for replacement in replacements:
+        with pytest.raises(TypeError):
+            reader_type(**{**valid, **replacement})
+    assert rt.statements == []

## tests/unit/api/test_owner_read_composition.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/tests/unit/api/test_owner_read_composition.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_read_composition.py
index 7245103..d9c58ed 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/tests/unit/api/test_owner_read_composition.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_read_composition.py
@@ -16,20 +16,21 @@ from tuntun_core.adapters.sqlcipher.local_memory import LocalMemoryQueryService
 from tuntun_core.api.lifecycle_dtos import BackupFilter
 from tuntun_core.api.owner_auth import OwnerAuthPorts, OwnerRequestContext
 from tuntun_core.api.owner_reads import OwnerReadPorts
 from tuntun_core.bootstrap import owner_mutations
 from tuntun_core.bootstrap.action_memory import ActionMemoryRuntime
 from tuntun_core.bootstrap.owner_mutations import OwnerProfileMutationRuntime
 from tuntun_core.services.actions.proposals import ActionProposalService
 from tuntun_core.services.auth.local import LocalAuthenticationService
 from tuntun_core.services.auth.owner_passkeys import ProductionOwnerPasskeyAuthService
 from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
+from tuntun_core.services.identity.consent import ConsentService
 from tuntun_core.services.identity.runtime import (
     Task1IdentityKeyBundle,
     Task1IdentityKeyMaterial,
 )
 
 _NOW = datetime(2026, 9, 20, 8, 0, tzinfo=UTC)
 
 
 class _Clock:
     def now(self) -> datetime:
@@ -94,40 +95,44 @@ def _service_with_passkey_spy(
 def _auth(service: ProductionOwnerPasskeyAuthService) -> OwnerAuthPorts:
     return OwnerAuthPorts(
         login=service,
         loopback_proofs=service,
         sessions=service,
         step_up=service,
         credentials=service,
     )
 
 
+def _consents() -> ConsentService:
+    return object.__new__(ConsentService)
+
+
 def test_owner_profile_runtime_requires_real_read_bundle() -> None:
     runtime_fields = {field.name: field for field in fields(OwnerProfileMutationRuntime)}
 
     assert "reads" in runtime_fields
     assert runtime_fields["reads"].default is MISSING
     assert runtime_fields["reads"].default_factory is MISSING
 
 
 def test_owner_profile_runtime_builds_reads_once_from_existing_sources(
     monkeypatch: pytest.MonkeyPatch,
 ) -> None:
     household_id = uuid4()
     factory = object.__new__(AsyncUnitOfWorkFactory)
     keys = _keys()
     clock = _Clock()
     service = _service_with_passkey_spy([])
     auth = _auth(service)
     reads = object.__new__(OwnerReadPorts)
     action_memory = object.__new__(ActionMemoryRuntime)
-    child_memory_consents = object()
+    child_memory_consents = _consents()
     memory_queries = object.__new__(LocalMemoryQueryService)
     action_proposals = object.__new__(ActionProposalService)
     for name in (
         "action_provider_registry",
         "action_results",
         "action_provenance",
         "local_action_sources",
         "action_parameter_commitments",
         "action_mutations",
     ):
@@ -175,20 +180,34 @@ def test_owner_profile_runtime_builds_reads_once_from_existing_sources(
         lambda _: None,
     )
     monkeypatch.setattr(owner_mutations, "build_production_owner_auth_ports", lambda **_: auth)
     monkeypatch.setattr(owner_mutations, "build_owner_read_ports", build_reads)
     monkeypatch.setattr(owner_mutations, "SqlMemoryApprovalLocatorService", build_locator)
     monkeypatch.setattr(owner_mutations, "ProfileLifecycleActionMapper", lambda **_: object())
     monkeypatch.setattr(owner_mutations, "AtomicMutationScope", lambda _: object())
     monkeypatch.setattr(owner_mutations, "MutationCoordinator", lambda **_: coordinator)
     monkeypatch.setattr(owner_mutations, "OwnerProfileExportResults", lambda **_: results)
 
+    object.__setattr__(action_memory, "child_memory_consents", object())
+    with pytest.raises(TypeError, match="owner profile composition is incomplete"):
+        owner_mutations.build_owner_profile_mutation_runtime(
+            household_id=household_id,
+            async_uow_factory=factory,
+            clock=clock,
+            keys=keys,
+            action_memory=action_memory,
+            authentication=authentication,
+            relying_party=relying_party,
+        )
+    assert read_calls == []
+    object.__setattr__(action_memory, "child_memory_consents", child_memory_consents)
+
     runtime = owner_mutations.build_owner_profile_mutation_runtime(
         household_id=household_id,
         async_uow_factory=factory,
         clock=clock,
         keys=keys,
         action_memory=action_memory,
         authentication=authentication,
         relying_party=relying_party,
     )
 
@@ -202,42 +221,45 @@ def test_owner_profile_runtime_builds_reads_once_from_existing_sources(
     assert runtime.memory_approvals is locator
     assert len(read_calls) == 1
     assert read_calls[0] == {
         "household_id": household_id,
         "async_uow_factory": factory,
         "clock": clock,
         "keys": keys,
         "auth": auth,
         "memory_queries": memory_queries,
         "action_proposals": action_proposals,
+        "consents": child_memory_consents,
     }
     assert len(locator_calls) == 1
     assert locator_calls[0]["consents"] is child_memory_consents
 
 
 @pytest.mark.asyncio
 async def test_owner_read_builder_reuses_exact_sources_and_fails_closed(
     monkeypatch: pytest.MonkeyPatch,
 ) -> None:
     module = _composition_module()
     household_id = uuid4()
     factory = object.__new__(AsyncUnitOfWorkFactory)
     keys = _keys()
     clock = _Clock()
     passkey_calls: list[OwnerRequestContext] = []
     service = _service_with_passkey_spy(passkey_calls)
     auth = _auth(service)
     memory_queries = object.__new__(LocalMemoryQueryService)
     action_proposals = object.__new__(ActionProposalService)
+    consents = _consents()
     metadata_captured: dict[str, object] = {}
     backup_captured: dict[str, object] = {}
     memory_captured: dict[str, object] = {}
+    consent_captured: dict[str, object] = {}
     backup_result = object()
 
     class _Metadata:
         def __init__(self, **dependencies: object) -> None:
             metadata_captured.update(dependencies)
 
         async def profile(self, context: OwnerRequestContext, profile_id: UUID) -> object:
             return (context, profile_id)
 
         async def profiles(self, context: OwnerRequestContext, filters: object) -> object:
@@ -261,75 +283,92 @@ async def test_owner_read_builder_reuses_exact_sources_and_fails_closed(
     class _Memories:
         def __init__(self, **dependencies: object) -> None:
             memory_captured.update(dependencies)
 
         async def memory(self, context: OwnerRequestContext, handle: str) -> object:
             return (context, handle)
 
         async def memories(self, context: OwnerRequestContext, filters: object) -> object:
             return (context, filters)
 
+    class _Consents:
+        def __init__(self, **dependencies: object) -> None:
+            consent_captured.update(dependencies)
+
+        async def consents(self, context: OwnerRequestContext, profile_id: UUID) -> object:
+            return (context, profile_id)
+
     monkeypatch.setattr(module, "SqlOwnerMetadataReader", _Metadata)
     monkeypatch.setattr(module, "SqlOwnerBackupReader", _Backups, raising=False)
     monkeypatch.setattr(module, "SqlOwnerMemoryReader", _Memories, raising=False)
+    monkeypatch.setattr(module, "SqlOwnerConsentReader", _Consents, raising=False)
     reads = module.build_owner_read_ports(
         household_id=household_id,
         async_uow_factory=factory,
         clock=clock,
         keys=keys,
         auth=auth,
         memory_queries=memory_queries,
         action_proposals=action_proposals,
+        consents=consents,
     )
 
     assert type(reads) is OwnerReadPorts
     expected_dependencies = {
         "household_id": household_id,
         "async_uow_factory": factory,
         "clock": clock,
         "keys": keys,
         "authority": service,
     }
     assert metadata_captured == expected_dependencies
     assert backup_captured == expected_dependencies
     assert memory_captured == {
         **expected_dependencies,
         "memory_queries": memory_queries,
         "action_proposals": action_proposals,
     }
+    assert consent_captured == {
+        "household_id": household_id,
+        "async_uow_factory": factory,
+        "clock": clock,
+        "authority": service,
+        "consents": consents,
+    }
     assert reads.memory_reader.__self__ is reads.memory_list_reader.__self__
     context = OwnerRequestContext(principal=_principal(household_id))
     await reads.passkeys(context)
     assert passkey_calls == [context]
     filters = BackupFilter()
     assert await reads.backups(context, filters) == (context, filters, backup_result)
+    profile_id = uuid4()
+    assert await reads.consents(context, profile_id) == (context, profile_id)
 
     wrong_context = OwnerRequestContext(principal=_principal(uuid4()))
     with pytest.raises(PermissionError, match="owner_read_household_mismatch"):
         await reads.passkeys(wrong_context)
     assert passkey_calls == [context]
 
     unsupported_calls = (
         (reads.overview_reader, (context,)),
         (reads.provider_list_reader, (context,)),
         (reads.budget_reader, (context,)),
         (reads.reachy_reader, (context,)),
         (reads.offline_capability_reader, (context,)),
         (reads.privacy_reader, (context,)),
         (reads.access_config_reader, (context,)),
-        (reads.consent_list_reader, (context, uuid4())),
         (reads.approval_list_reader, (context, object())),
         (reads.owner_search_reader, (context, object())),
         (reads.search_status_reader, (context,)),
         (reads.audit_list_reader, (context, object())),
     )
-    assert len(unsupported_calls) == 12
+    assert len(unsupported_calls) == 11
     for reader, arguments in unsupported_calls:
         with pytest.raises(PermissionError, match="^owner_read_source_unavailable$"):
             await reader(*arguments)
 
 
 @pytest.mark.parametrize(
     "replacement",
     [
         OwnerAuthPorts(login=None, loopback_proofs=None, sessions=None),
         OwnerAuthPorts(
@@ -348,101 +387,119 @@ def test_owner_read_builder_rejects_incomplete_authority_before_source(
     module = _composition_module()
     source_calls: list[object] = []
 
     class _Metadata:
         def __init__(self, **dependencies: object) -> None:
             source_calls.append(dependencies)
 
     monkeypatch.setattr(module, "SqlOwnerMetadataReader", _Metadata)
     memory_queries = object.__new__(LocalMemoryQueryService)
     action_proposals = object.__new__(ActionProposalService)
+    consents = _consents()
     with pytest.raises(TypeError, match="owner read composition authority is incomplete"):
         module.build_owner_read_ports(
             household_id=uuid4(),
             async_uow_factory=object.__new__(AsyncUnitOfWorkFactory),
             clock=_Clock(),
             keys=_keys(),
             auth=replacement,
             memory_queries=memory_queries,
             action_proposals=action_proposals,
+            consents=consents,
         )
     assert source_calls == []
 
 
 def test_owner_read_builder_rejects_split_authority_before_source(
     monkeypatch: pytest.MonkeyPatch,
 ) -> None:
     module = _composition_module()
     service = _service_with_passkey_spy([])
     other = _service_with_passkey_spy([])
     source_calls: list[object] = []
 
     class _Metadata:
         def __init__(self, **dependencies: object) -> None:
             source_calls.append(dependencies)
 
     monkeypatch.setattr(module, "SqlOwnerMetadataReader", _Metadata)
     memory_queries = object.__new__(LocalMemoryQueryService)
     action_proposals = object.__new__(ActionProposalService)
+    consents = _consents()
     split = OwnerAuthPorts(
         login=service,
         loopback_proofs=service,
         sessions=service,
         step_up=other,
         credentials=service,
     )
     with pytest.raises(TypeError, match="owner read composition authority is incomplete"):
         module.build_owner_read_ports(
             household_id=uuid4(),
             async_uow_factory=object.__new__(AsyncUnitOfWorkFactory),
             clock=_Clock(),
             keys=_keys(),
             auth=split,
             memory_queries=memory_queries,
             action_proposals=action_proposals,
+            consents=consents,
         )
     assert source_calls == []
 
 
-def test_owner_read_builder_requires_exact_memory_dependencies() -> None:
+def test_owner_read_builder_requires_exact_runtime_dependencies() -> None:
     module = _composition_module()
     parameters = inspect.signature(module.build_owner_read_ports).parameters
-    for name in ("memory_queries", "action_proposals"):
+    for name in ("memory_queries", "action_proposals", "consents"):
         assert name in parameters
         assert parameters[name].kind is inspect.Parameter.KEYWORD_ONLY
         assert parameters[name].default is inspect.Parameter.empty
 
     household_id = uuid4()
     factory = object.__new__(AsyncUnitOfWorkFactory)
     keys = _keys()
     service = _service_with_passkey_spy([])
     auth = _auth(service)
     memory_queries = object.__new__(LocalMemoryQueryService)
     action_proposals = object.__new__(ActionProposalService)
+    consents = _consents()
     with pytest.raises(TypeError):
         module.build_owner_read_ports(
             household_id=household_id,
             async_uow_factory=factory,
             clock=_Clock(),
             keys=keys,
             auth=auth,
         )
     with pytest.raises(TypeError, match="owner read composition is incomplete"):
         module.build_owner_read_ports(
             household_id=household_id,
             async_uow_factory=factory,
             clock=_Clock(),
             keys=keys,
             auth=auth,
             memory_queries=cast(Any, object()),
             action_proposals=action_proposals,
+            consents=consents,
         )
     with pytest.raises(TypeError, match="owner read composition is incomplete"):
         module.build_owner_read_ports(
             household_id=household_id,
             async_uow_factory=factory,
             clock=_Clock(),
             keys=keys,
             auth=auth,
             memory_queries=memory_queries,
             action_proposals=cast(Any, object()),
+            consents=consents,
+        )
+    with pytest.raises(TypeError, match="owner read composition is incomplete"):
+        module.build_owner_read_ports(
+            household_id=household_id,
+            async_uow_factory=factory,
+            clock=_Clock(),
+            keys=keys,
+            auth=auth,
+            memory_queries=memory_queries,
+            action_proposals=action_proposals,
+            consents=cast(Any, object()),
         )

## tests/integration/storage/test_owner_read_runtime.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/tests/integration/storage/test_owner_read_runtime.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_read_runtime.py
index 0341e5c..faee79b 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/tests/integration/storage/test_owner_read_runtime.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_read_runtime.py
@@ -15,21 +15,26 @@ from tuntun_core.adapters.sqlcipher.async_unit_of_work import (
     AsyncUnitOfWork,
     AsyncUnitOfWorkFactory,
 )
 from tuntun_core.adapters.sqlcipher.data_lifecycle import SqlManagedBackupCatalog
 from tuntun_core.adapters.sqlcipher.owner_auth_repositories import owner_auth_repository_facades
 from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
 from tuntun_core.api.auth_dtos import PasskeyListView
 from tuntun_core.api.identity_memory_dtos import EnrollmentView
 from tuntun_core.api.lifecycle_dtos import BackupFilter, BackupListView
 from tuntun_core.api.owner_auth import OwnerRequestContext
-from tuntun_core.api.profile_consent_dtos import ProfileFilter, ProfileListView, ProfileView
+from tuntun_core.api.profile_consent_dtos import (
+    ConsentListView,
+    ProfileFilter,
+    ProfileListView,
+    ProfileView,
+)
 from tuntun_core.services.storage_time import utc_storage
 
 from tests.integration.storage import test_production_owner_passkeys as passkey_support
 
 pytestmark = pytest.mark.asyncio
 
 
 async def test_direct_passkey_read_rejects_authority_before_credential_projection() -> None:
     principal = passkey_support._principal(
         passkey_support._uuid(9401),
@@ -175,41 +180,49 @@ async def test_owner_mutation_runtime_exposes_real_reads_and_http_routes(
     from tests.integration.storage import test_owner_profile_mutations as mutation_support
     from tests.security.test_loopback_dpop import _proof
 
     engine = migrated_database.engine
     private_key = ec.generate_private_key(ec.SECP256R1())
     household_id, owner_id = passkey_support._seed_owner_and_passkey(engine, private_key)
     principal = passkey_support._principal(household_id, owner_id)
     context = OwnerRequestContext(principal=principal)
     passkey_support._seed_admin_session(engine, principal)
     passkey_support._seed_webauthn_session_authority(engine, principal)
-    profile_id, enrollment_id, consent_id = uuid4(), uuid4(), uuid4()
+    profile_id, child_id, enrollment_id, consent_id = uuid4(), uuid4(), uuid4(), uuid4()
     profile_label = "Shalini e\u0301 🌻"
     keys, clock = _task1_test_keys(), mutation_support.Clock()
     profile_crypto = ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id)
     with engine.begin() as connection:
         connection.exec_driver_sql(
             "UPDATE webauthn_credentials SET rp_id=?,origin=?",
             (mutation_support._HTTP_RP_ID, mutation_support._HTTP_ORIGIN),
         )
         connection.exec_driver_sql(
             "UPDATE subjects SET encrypted_display_label=? WHERE id=?",
             (
                 profile_crypto.seal_display_label(household_id, owner_id, 1, "Owner"),
                 str(owner_id),
             ),
         )
         _insert_lifecycle_subject(
             connection,
             household_id=household_id,
             subject_id=profile_id,
         )
+        _insert_lifecycle_subject(
+            connection,
+            household_id=household_id,
+            subject_id=child_id,
+            profile_class="k2",
+            guardian_id=owner_id,
+            guardian_generation=1,
+        )
         connection.exec_driver_sql(
             "UPDATE subjects SET encrypted_display_label=? WHERE id=?",
             (
                 profile_crypto.seal_display_label(
                     household_id,
                     profile_id,
                     3,
                     profile_label,
                 ),
                 str(profile_id),
@@ -447,46 +460,54 @@ async def test_owner_mutation_runtime_exposes_real_reads_and_http_routes(
         with engine.begin() as connection:
             connection.exec_driver_sql(
                 "UPDATE admin_sessions SET session_version=1 WHERE id=?",
                 (str(principal.admin_session_id),),
             )
 
         passkey_result = await runtime.reads.passkeys(context)
         profile_result = await runtime.reads.profile(context, profile_id)
         enrollment_result = await runtime.reads.enrollment(context, enrollment_id)
         profile_list_result = await runtime.reads.profiles(context, ProfileFilter())
+        before_rollbacks = len(rollback_events)
+        owner_consent_result = await runtime.reads.consents(context, owner_id)
+        child_consent_result = await runtime.reads.consents(context, child_id)
         assert type(passkey_result) is PasskeyListView
         assert type(profile_result) is ProfileView
         assert type(enrollment_result) is EnrollmentView
         assert type(profile_list_result) is ProfileListView
+        assert type(owner_consent_result) is ConsentListView
+        assert type(child_consent_result) is ConsentListView
+        assert len(owner_consent_result.consents) == 7
+        assert len(child_consent_result.consents) == 8
+        assert len(rollback_events) == before_rollbacks + 2
         assert profile_result.display_label == profile_label
         assert enrollment_result.profile_id == profile_id
         assert {item.profile_id for item in profile_list_result.profiles} == {
             owner_id,
             profile_id,
+            child_id,
         }
 
         unsupported_calls = (
             (runtime.reads.overview_reader, (context,)),
             (runtime.reads.provider_list_reader, (context,)),
             (runtime.reads.budget_reader, (context,)),
             (runtime.reads.reachy_reader, (context,)),
             (runtime.reads.offline_capability_reader, (context,)),
             (runtime.reads.privacy_reader, (context,)),
             (runtime.reads.access_config_reader, (context,)),
-            (runtime.reads.consent_list_reader, (context, profile_id)),
             (runtime.reads.approval_list_reader, (context, object())),
             (runtime.reads.owner_search_reader, (context, object())),
             (runtime.reads.search_status_reader, (context,)),
             (runtime.reads.audit_list_reader, (context, object())),
         )
-        assert len(unsupported_calls) == 12
+        assert len(unsupported_calls) == 11
         for reader, arguments in unsupported_calls:
             with pytest.raises(PermissionError, match="^owner_read_source_unavailable$"):
                 await reader(*arguments)
 
         app = create_owner_app(
             OwnerAppDependencies(
                 boundary=OwnerApiBoundaryConfig(
                     access_mode="loopback",
                     allowed_host="127.0.0.1:8787",
                     allowed_origin=mutation_support._HTTP_ORIGIN,
@@ -571,20 +592,81 @@ async def test_owner_mutation_runtime_exposes_real_reads_and_http_routes(
                 if field == "profile_id":
                     assert response.json()["display_label"] == profile_label
                 if field == "profiles":
                     profile_json = next(
                         item
                         for item in response.json()["profiles"]
                         if item["profile_id"] == str(profile_id)
                     )
                     assert profile_json["display_label"] == profile_label
 
+            before_rollbacks = len(rollback_events)
+            owner_consents = await signed(f"/api/v1/profiles/{owner_id}/consents")
+            assert owner_consents.status_code == 200, owner_consents.text
+            assert owner_consents.headers["cache-control"] == "no-store"
+            consent_body = owner_consents.json()
+            assert consent_body["profile_id"] == str(owner_id)
+            assert [item["purpose"] for item in consent_body["consents"]] == [
+                "face",
+                "voice",
+                "personalization",
+                "cloud_stt",
+                "cloud_reasoning",
+                "cloud_tts",
+                "web_search",
+            ]
+            assert all(
+                item["state"] == "missing"
+                and item["updated_at"] is None
+                and item["granted_at"] is None
+                and item["expires_at"] is None
+                for item in consent_body["consents"]
+            )
+            assert len(rollback_events) == before_rollbacks + 1
+
+            before_rollbacks = len(rollback_events)
+            child_consents = await signed(f"/api/v1/profiles/{child_id}/consents")
+            assert child_consents.status_code == 200, child_consents.text
+            assert child_consents.headers["cache-control"] == "no-store"
+            child_consent_body = child_consents.json()
+            assert child_consent_body["profile_id"] == str(child_id)
+            assert [item["purpose"] for item in child_consent_body["consents"]] == [
+                "face",
+                "voice",
+                "personalization",
+                "cloud_stt",
+                "cloud_reasoning",
+                "cloud_tts",
+                "child_durable_memory_v1",
+                "private_beta_child_trial",
+            ]
+            assert all(
+                item["state"] == "missing"
+                and item["updated_at"] is None
+                and item["granted_at"] is None
+                and item["expires_at"] is None
+                for item in child_consent_body["consents"]
+            )
+            assert len(rollback_events) == before_rollbacks + 1
+
+            consent_reader = runtime.reads.consent_list_reader.__self__
+            assert consent_reader._household_id == household_id
+            assert consent_reader._factory is factory
+            assert consent_reader._clock is clock
+            assert consent_reader._authority is service
+            assert consent_reader._consents is actions.child_memory_consents
+            # This separate legacy enrollment fixture deliberately has an invalid
+            # consent signature. Enabling the reader must not turn it into a grant.
+            corrupt_consents = await signed(f"/api/v1/profiles/{profile_id}/consents")
+            assert corrupt_consents.status_code == 503
+            assert corrupt_consents.json() == {"detail": {"code": "owner_read_unavailable"}}
+
             before_rollbacks = len(rollback_events)
             backup_response_first = await signed("/api/v1/backups")
             assert backup_response_first.status_code == 200, backup_response_first.text
             assert backup_response_first.headers["cache-control"] == "no-store"
             backup_body_first = backup_response_first.json()
             assert len(backup_body_first["items"]) == 100
             assert backup_body_first["next_cursor"] is not None
             assert len(rollback_events) == before_rollbacks + 1
 
             before_rollbacks = len(rollback_events)

## tests/integration/api/test_owner_app_composition.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/tests/integration/api/test_owner_app_composition.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/api/test_owner_app_composition.py
index ab4d8e6..ddc18b7 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/tests/integration/api/test_owner_app_composition.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/api/test_owner_app_composition.py
@@ -67,28 +67,30 @@ from tuntun_core.api.owner_reads import (
     OverviewReader,
     OwnerReadPorts,
     OwnerSearchReader,
     PrivacyReader,
     ProviderListReader,
     ReachyReader,
     SearchStatusReader,
 )
 from tuntun_core.api.profile_consent_dtos import (
     ConsentListView,
+    ConsentView,
     OverviewView,
     ProfileClass,
     ProfileFilter,
     ProfileListView,
     ProfileSummaryView,
     ProfileView,
 )
 from tuntun_core.api.search_dtos import SearchModeSummaryV1, SearchStatusV1
+from tuntun_core.domain.profile import ConsentPurpose
 
 type _ReadOverride = (
     OverviewReader
     | ProviderListReader
     | BudgetReader
     | ReachyReader
     | OfflineCapabilityReader
     | PrivacyReader
     | AccessConfigReader
     | OwnerSearchReader
@@ -1505,20 +1507,40 @@ async def test_owner_entity_read_revalidates_session_before_result_publication()
     )
 
     assert "profile" in reads.contexts
     assert sessions.current_principal_calls == 2
     assert response.status_code == 401
     assert response.headers["cache-control"] == "no-store"
     assert response.headers["dpop-nonce"] == _NEXT_NONCE
     assert "Adult profile" not in response.text
 
 
+@pytest.mark.asyncio
+async def test_owner_consent_read_revalidates_session_after_nested_validation() -> None:
+    app, _login, sessions, reads = _app()
+    sessions.reject_current_principal_after = 2
+
+    response = await _request(
+        app,
+        "GET",
+        f"/api/v1/profiles/{_PROFILE_ID}/consents",
+        headers=_owner_headers(),
+    )
+
+    assert "consents" in reads.contexts
+    assert sessions.current_principal_calls == 2
+    assert response.status_code == 401
+    assert response.headers["cache-control"] == "no-store"
+    assert response.headers["dpop-nonce"] == _NEXT_NONCE
+    assert str(_PROFILE_ID) not in response.text
+
+
 @pytest.mark.asyncio
 async def test_owner_entity_read_wrong_result_fails_closed_without_leakage() -> None:
     reads = _Reads()
     sentinel = "entity-result-private-sentinel"
 
     async def wrong_profile(
         context: OwnerRequestContext,
         profile_id: UUID,
     ) -> ProfileView:
         reads._record("profile", context)
@@ -1629,20 +1651,82 @@ async def test_owner_entity_reads_reject_cross_resource_result_substitution() ->
             headers=_owner_headers(),
         )
 
         assert response.status_code == 503
         assert response.headers["cache-control"] == "no-store"
         assert response.headers["dpop-nonce"] == _NEXT_NONCE
         assert str(other_uuid) not in response.text
         assert other_memory not in response.text
 
 
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "malformation",
+    (
+        "nested_dict",
+        "nested_subclass",
+        "list",
+        "missing_time",
+        "bad_state",
+        "duplicate",
+        "extra_field",
+        "equality",
+    ),
+)
+async def test_owner_consent_read_rejects_malformed_nested_projection(malformation: str) -> None:
+    reads = _Reads()
+    sentinel = "consent-private-result-sentinel"
+
+    async def malformed_consents(context: OwnerRequestContext, profile_id: UUID) -> ConsentListView:
+        reads._record("consents", context)
+        row = ConsentView(
+            purpose=ConsentPurpose.FACE,
+            state="granted",
+            display_text=sentinel,
+            granted_at=_NOW,
+            updated_at=_NOW,
+        )
+        items: object = (row,)
+        if malformation == "nested_dict":
+            items = (row.model_dump(mode="python"),)
+        elif malformation == "nested_subclass":
+
+            class Subclass(ConsentView):
+                pass
+
+            items = (Subclass.model_validate(row.model_dump(mode="python")),)
+        elif malformation == "list":
+            items = [row]
+        elif malformation == "missing_time":
+            object.__delattr__(row, "updated_at")
+        elif malformation == "bad_state":
+            items = (row.model_copy(update={"state": "secret-unrecognized-state"}),)
+        elif malformation == "duplicate":
+            items = (row, row)
+        elif malformation == "extra_field":
+            row.__dict__["private_result"] = sentinel
+        result = ConsentListView.model_construct(profile_id=profile_id, consents=items)
+        if malformation == "equality":
+            object.__delattr__(result, "__pydantic_extra__")
+        return result
+
+    app = _app_with_read_ports(replace(_read_ports(reads), consent_list_reader=malformed_consents))
+    response = await _request(
+        app, "GET", f"/api/v1/profiles/{_PROFILE_ID}/consents", headers=_owner_headers()
+    )
+    assert response.status_code == 503
+    assert response.json() == {"detail": {"code": "owner_read_unavailable"}}
+    assert response.headers["cache-control"] == "no-store"
+    assert response.headers["dpop-nonce"] == _NEXT_NONCE
+    assert sentinel not in response.text
+
+
 def test_owner_entity_read_openapi_has_only_exact_path_authority() -> None:
     app, _login, _sessions, _reads = _app()
 
     schema = app.openapi()
 
     for _name, _path, schema_path in _ENTITY_READ_ROUTE_CASES:
         operation = schema["paths"][schema_path]["get"]
         assert "requestBody" not in operation
         parameters = operation.get("parameters", [])
         if "{" not in schema_path:

## apps/admin/src/profile-consents.tsx

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/admin/src/profile-consents.tsx b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/profile-consents.tsx
index e69de29..c5acd29 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/admin/src/profile-consents.tsx
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/profile-consents.tsx
@@ -0,0 +1,280 @@
+import {
+  useCallback,
+  useEffect,
+  useId,
+  useLayoutEffect,
+  useRef,
+  useState,
+} from "react";
+
+import type {AdminApiClient} from "./api/owner-console-client";
+import {
+  formatMessage,
+  formatTimestampForLocale,
+  type Locale,
+  type MessageKey,
+} from "./i18n";
+
+export type ProfileConsentClient = Pick<
+  AdminApiClient,
+  | "profileConsents"
+  | "isAuthenticated"
+  | "sessionRevision"
+  | "subscribeSessionChanges"
+>;
+
+export type ProfileConsentPanelProps = {
+  client: ProfileConsentClient | null;
+  profileId: string;
+  locale: Locale;
+  readAvailable: boolean;
+};
+
+type ConsentList = Awaited<ReturnType<ProfileConsentClient["profileConsents"]>>;
+type Consent = ConsentList["consents"][number];
+type Resource =
+  | {kind: "empty"}
+  | {kind: "failed"}
+  | {kind: "idle"}
+  | {kind: "loading"}
+  | {kind: "ready"; data: ConsentList};
+
+const purposeKeys = {
+  child_durable_memory_v1: "consents.purpose.childDurableMemory",
+  cloud_reasoning: "consents.purpose.cloudReasoning",
+  cloud_stt: "consents.purpose.cloudSpeechRecognition",
+  cloud_tts: "consents.purpose.cloudSpeechOutput",
+  face: "consents.purpose.face",
+  personalization: "consents.purpose.personalization",
+  private_beta_child_trial: "consents.purpose.privateBetaChildTrial",
+  voice: "consents.purpose.voice",
+  web_search: "consents.purpose.webSearch",
+} as const satisfies Record<Consent["purpose"], MessageKey>;
+
+const stateKeys = {
+  authority_changed: "consents.state.authorityChanged",
+  expired: "consents.state.expired",
+  granted: "consents.state.granted",
+  missing: "consents.state.missing",
+  not_yet_valid: "consents.state.notYetValid",
+  revoked: "consents.state.revoked",
+} as const satisfies Record<Consent["state"], MessageKey>;
+
+export function ProfileConsentPanel({
+  client,
+  locale,
+  profileId,
+  readAvailable,
+}: ProfileConsentPanelProps): React.ReactElement {
+  const generatedId = useId();
+  const regionId = `profile-consents-${generatedId}`;
+  const headingId = `${regionId}-heading`;
+  const [open, setOpen] = useState(false);
+  const [resource, setResource] = useState<Resource>({kind: "idle"});
+  const generationRef = useRef(0);
+  const mountedRef = useRef(true);
+  const currentRef = useRef({client, profileId, readAvailable});
+  const previousScopeRef = useRef({client, profileId, readAvailable});
+  currentRef.current = {client, profileId, readAvailable};
+
+  const invalidate = useCallback(() => {
+    generationRef.current += 1;
+    setOpen(false);
+    setResource({kind: "idle"});
+  }, []);
+
+  useLayoutEffect(() => {
+    const previous = previousScopeRef.current;
+    previousScopeRef.current = {client, profileId, readAvailable};
+    if (
+      previous.client !== client ||
+      previous.profileId !== profileId ||
+      previous.readAvailable !== readAvailable
+    ) {
+      invalidate();
+    }
+  }, [client, invalidate, profileId, readAvailable]);
+
+  useEffect(() => {
+    if (client === null) return;
+    let unsubscribe = () => {};
+    try {
+      unsubscribe = client.subscribeSessionChanges(() => invalidate());
+    } catch {
+      invalidate();
+    }
+    return () => {
+      generationRef.current += 1;
+      unsubscribe();
+    };
+  }, [client, invalidate]);
+
+  useEffect(() => {
+    mountedRef.current = true;
+    return () => {
+      mountedRef.current = false;
+      generationRef.current += 1;
+    };
+  }, []);
+
+  const available = client !== null && readAvailable && client.isAuthenticated();
+
+  const load = useCallback(() => {
+    const active = currentRef.current;
+    const activeClient = active.client;
+    if (
+      activeClient === null ||
+      !active.readAvailable ||
+      !activeClient.isAuthenticated()
+    ) {
+      invalidate();
+      return;
+    }
+    const generation = ++generationRef.current;
+    const revision = activeClient.sessionRevision();
+    const expectedProfile = active.profileId;
+    setResource({kind: "loading"});
+    void activeClient.profileConsents(expectedProfile).then((data) => {
+      const current = currentRef.current;
+      if (
+        !mountedRef.current ||
+        generation !== generationRef.current ||
+        current.client !== activeClient ||
+        current.profileId !== expectedProfile ||
+        !current.readAvailable ||
+        !activeClient.isAuthenticated() ||
+        activeClient.sessionRevision() !== revision
+      ) return;
+      setResource(data.consents.length === 0 ? {kind: "empty"} : {kind: "ready", data});
+    }).catch(() => {
+      const current = currentRef.current;
+      if (
+        !mountedRef.current ||
+        generation !== generationRef.current ||
+        current.client !== activeClient ||
+        current.profileId !== expectedProfile
+      ) return;
+      if (
+        !current.readAvailable ||
+        !activeClient.isAuthenticated() ||
+        activeClient.sessionRevision() !== revision
+      ) {
+        invalidate();
+        return;
+      }
+      setResource({kind: "failed"});
+    });
+  }, [invalidate]);
+
+  const toggle = () => {
+    if (open) {
+      invalidate();
+      return;
+    }
+    setOpen(true);
+    load();
+  };
+
+  if (!available) {
+    return (
+      <p className="profile-consents__unavailable" role="status">
+        {formatMessage(locale, "consents.unavailable")}
+      </p>
+    );
+  }
+
+  return (
+    <section className="profile-consents">
+      <button
+        aria-controls={regionId}
+        aria-expanded={open}
+        className="profile-consents__disclosure"
+        type="button"
+        onClick={toggle}
+      >
+        {formatMessage(locale, open ? "consents.hide" : "consents.show")}
+      </button>
+      {open && (
+        <div
+          aria-labelledby={headingId}
+          className="profile-consents__region"
+          id={regionId}
+          role="region"
+        >
+          <div className="profile-consents__heading">
+            <h4 id={headingId}>{formatMessage(locale, "consents.heading")}</h4>
+            <button type="button" onClick={load}>
+              {formatMessage(locale, "consents.refresh")}
+            </button>
+          </div>
+          {resource.kind === "loading" && (
+            <p aria-live="polite" role="status">
+              {formatMessage(locale, "consents.loading")}
+            </p>
+          )}
+          {resource.kind === "failed" && (
+            <div className="profile-consents__failure">
+              <p role="alert">{formatMessage(locale, "consents.loadFailed")}</p>
+              <button type="button" onClick={load}>
+                {formatMessage(locale, "consents.tryAgain")}
+              </button>
+            </div>
+          )}
+          {resource.kind === "empty" && (
+            <p role="status">{formatMessage(locale, "consents.empty")}</p>
+          )}
+          {resource.kind === "ready" && (
+            <ul className="profile-consents__list">
+              {resource.data.consents.map((item) => (
+                <ConsentRow
+                  consent={item}
+                  key={item.purpose}
+                  locale={locale}
+                />
+              ))}
+            </ul>
+          )}
+        </div>
+      )}
+    </section>
+  );
+}
+
+function ConsentRow({consent, locale}: {consent: Consent; locale: Locale}) {
+  const t = (key: MessageKey) => formatMessage(locale, key);
+  return (
+    <li className="profile-consents__row">
+      <div className="profile-consents__summary">
+        <strong>{t(purposeKeys[consent.purpose])}</strong>
+        <span>{t(stateKeys[consent.state])}</span>
+      </div>
+      <dl className="profile-consents__dates">
+        <div>
+          <dt>{t("consents.latestDecision")}</dt>
+          <dd>
+            {consent.updated_at === null
+              ? t("consents.state.missing")
+              : formatTimestampForLocale(locale, consent.updated_at)}
+          </dd>
+        </div>
+        {consent.granted_at !== null && (
+          <div>
+            <dt>{t("consents.grantedAt")}</dt>
+            <dd>{formatTimestampForLocale(locale, consent.granted_at)}</dd>
+          </div>
+        )}
+        {consent.granted_at !== null && (
+          <div>
+            <dt>{t("consents.expiresAt")}</dt>
+            <dd>
+              {consent.expires_at === null
+                ? t("common.doesNotExpire")
+                : formatTimestampForLocale(locale, consent.expires_at)}
+            </dd>
+          </div>
+        )}
+      </dl>
+      <p className="profile-consents__server-copy">{consent.display_text}</p>
+    </li>
+  );
+}

## apps/admin/src/profile-consents.test.tsx

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/admin/src/profile-consents.test.tsx b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/profile-consents.test.tsx
index e69de29..e0e5b9e 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/admin/src/profile-consents.test.tsx
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/profile-consents.test.tsx
@@ -0,0 +1,374 @@
+import {act, cleanup, fireEvent, render, screen, within} from "@testing-library/react";
+import {StrictMode} from "react";
+import {afterEach, describe, expect, it, vi} from "vitest";
+
+import {
+  ProfileConsentPanel,
+  type ProfileConsentClient,
+} from "./profile-consents";
+
+const PROFILE_A = "11111111-1111-4111-8111-111111111111";
+const PROFILE_B = "22222222-2222-4222-8222-222222222222";
+
+type ConsentList = Awaited<ReturnType<ProfileConsentClient["profileConsents"]>>;
+type Consent = ConsentList["consents"][number];
+
+function deferred<T>() {
+  let resolve!: (value: T | PromiseLike<T>) => void;
+  let reject!: (reason?: unknown) => void;
+  const promise = new Promise<T>((resolvePromise, rejectPromise) => {
+    resolve = resolvePromise;
+    reject = rejectPromise;
+  });
+  return {promise, reject, resolve};
+}
+
+function consent(
+  purpose: Consent["purpose"],
+  state: Consent["state"],
+  overrides: Partial<Consent> = {},
+): Consent {
+  const decidedAt = "2026-09-21T09:00:00Z";
+  const grantBearing = state === "granted" || state === "expired" ||
+    state === "not_yet_valid" || state === "authority_changed";
+  return {
+    display_text: `${purpose}: ${state}.`,
+    expires_at: grantBearing && state !== "authority_changed"
+      ? "2026-10-21T09:00:00Z"
+      : null,
+    granted_at: grantBearing ? decidedAt : null,
+    purpose,
+    state,
+    updated_at: state === "missing" ? null : decidedAt,
+    ...overrides,
+  };
+}
+
+function consentList(profileId: string, consents: Consent[]): ConsentList {
+  return {consents, profile_id: profileId};
+}
+
+type Harness = {
+  client: ProfileConsentClient;
+  profileConsents: ReturnType<typeof vi.fn>;
+  publishSession: () => void;
+  setAuthenticated: (value: boolean) => void;
+};
+
+function harness(
+  implementation: (profileId: string) => Promise<ConsentList>,
+): Harness {
+  let authenticated = true;
+  let revision = 3;
+  const listeners = new Set<(revision: number) => void>();
+  const profileConsents = vi.fn(implementation);
+  return {
+    client: {
+      isAuthenticated: () => authenticated,
+      profileConsents: profileConsents as ProfileConsentClient["profileConsents"],
+      sessionRevision: () => revision,
+      subscribeSessionChanges: (listener) => {
+        listeners.add(listener);
+        return () => listeners.delete(listener);
+      },
+    },
+    profileConsents,
+    publishSession: () => {
+      revision += 1;
+      for (const listener of listeners) listener(revision);
+    },
+    setAuthenticated: (value) => {
+      authenticated = value;
+    },
+  };
+}
+
+afterEach(() => {
+  cleanup();
+  vi.restoreAllMocks();
+});
+
+describe("ProfileConsentPanel", () => {
+  it("loads the exact profile on disclosure and renders truthful English state and date meanings", async () => {
+    const pending = deferred<ConsentList>();
+    const owner = harness(async () => pending.promise);
+    render(
+      <ProfileConsentPanel
+        client={owner.client}
+        locale="en"
+        profileId={PROFILE_A}
+        readAvailable
+      />,
+    );
+
+    const disclosure = screen.getByRole("button", {name: "Show consent status"});
+    expect(disclosure.tagName).toBe("BUTTON");
+    expect(disclosure).toHaveAttribute("type", "button");
+    expect(disclosure).toHaveAttribute("aria-expanded", "false");
+    fireEvent.click(disclosure);
+
+    expect(disclosure).toHaveAttribute("aria-expanded", "true");
+    expect(disclosure).toHaveAttribute("aria-controls");
+    expect(screen.getByRole("status")).toHaveTextContent("Loading consent status");
+    expect(owner.profileConsents).toHaveBeenCalledExactlyOnceWith(PROFILE_A);
+
+    pending.resolve(consentList(PROFILE_A, [
+      consent("face", "granted", {expires_at: null}),
+      consent("voice", "revoked"),
+      consent("personalization", "expired"),
+      consent("cloud_stt", "missing"),
+      consent("cloud_reasoning", "not_yet_valid"),
+      consent("cloud_tts", "authority_changed"),
+      consent("web_search", "granted"),
+      consent("child_durable_memory_v1", "authority_changed", {
+        expires_at: null,
+        granted_at: null,
+      }),
+    ]));
+
+    const region = await screen.findByRole("region", {name: "Consent status"});
+    expect(disclosure).toHaveAttribute("aria-controls", region.id);
+    expect(within(region).getByText("Face recognition")).toBeVisible();
+    expect(within(region).getAllByText("Consent is current")).toHaveLength(2);
+    expect(within(region).getByText("Consent was revoked")).toBeVisible();
+    expect(within(region).getByText("Consent has expired")).toBeVisible();
+    expect(within(region).getAllByText("No decision recorded")).toHaveLength(2);
+    expect(within(region).getByText("Consent is not yet valid")).toBeVisible();
+    expect(within(region).getAllByText("Guardian authority has changed")).toHaveLength(2);
+    expect(within(region).getAllByText("Does not expire")).toHaveLength(2);
+    expect(within(region).getAllByText("Latest decision").length).toBeGreaterThan(0);
+    expect(within(region).getAllByText("Granted at").length).toBeGreaterThan(0);
+    expect(within(region).getAllByText("Expires at").length).toBeGreaterThan(0);
+    expect(region.textContent).not.toContain("Unavailable");
+  });
+
+  it("renders Hindi purpose, state, action, and date labels as text", async () => {
+    const owner = harness(async () => consentList(PROFILE_A, [
+      consent("private_beta_child_trial", "missing", {
+        display_text: "<img src=x onerror=alert(1)>",
+      }),
+    ]));
+    render(
+      <ProfileConsentPanel
+        client={owner.client}
+        locale="hi"
+        profileId={PROFILE_A}
+        readAvailable
+      />,
+    );
+
+    fireEvent.click(screen.getByRole("button", {name: "सहमति स्थिति दिखाएं"}));
+    const region = await screen.findByRole("region", {name: "सहमति स्थिति"});
+    expect(within(region).getByText("निजी-बीटा बाल परीक्षण")).toBeVisible();
+    expect(within(region).getAllByText("कोई निर्णय दर्ज नहीं है")).toHaveLength(2);
+    expect(within(region).getByText("नवीनतम निर्णय")).toBeVisible();
+    expect(within(region).getByRole("button", {name: "फिर से लोड करें"})).toBeVisible();
+    expect(within(region).getByText("<img src=x onerror=alert(1)>")).toBeVisible();
+    expect(within(region).queryByRole("img")).not.toBeInTheDocument();
+  });
+
+  it("remains usable after React Strict Mode effect replay", async () => {
+    const owner = harness(async () => consentList(PROFILE_A, [consent("face", "granted")]));
+    render(
+      <StrictMode>
+        <ProfileConsentPanel
+          client={owner.client}
+          locale="en"
+          profileId={PROFILE_A}
+          readAvailable
+        />
+      </StrictMode>,
+    );
+
+    fireEvent.click(screen.getByRole("button", {name: "Show consent status"}));
+    expect(await screen.findByText("Face recognition")).toBeVisible();
+  });
+
+  it("distinguishes empty, failure, and explicit refresh while clearing stale rows", async () => {
+    const first = deferred<ConsentList>();
+    const second = deferred<ConsentList>();
+    const third = deferred<ConsentList>();
+    const owner = harness(vi.fn()
+      .mockImplementationOnce(async () => first.promise)
+      .mockImplementationOnce(async () => second.promise)
+      .mockImplementationOnce(async () => third.promise));
+    render(
+      <ProfileConsentPanel
+        client={owner.client}
+        locale="en"
+        profileId={PROFILE_A}
+        readAvailable
+      />,
+    );
+
+    fireEvent.click(screen.getByRole("button", {name: "Show consent status"}));
+    first.resolve(consentList(PROFILE_A, []));
+    expect(await screen.findByText("No consent purposes returned by Core.")).toBeVisible();
+
+    fireEvent.click(screen.getByRole("button", {name: "Refresh consent status"}));
+    expect(screen.getByText("Loading consent status…")).toBeVisible();
+    second.reject(new Error("private backend detail"));
+    expect(await screen.findByRole("alert")).toHaveTextContent(
+      "Consent status could not be loaded.",
+    );
+    expect(document.body.textContent).not.toContain("private backend detail");
+
+    fireEvent.click(screen.getByRole("button", {name: "Try again"}));
+    third.resolve(consentList(PROFILE_A, [consent("face", "granted")]));
+    expect(await screen.findByText("Face recognition")).toBeVisible();
+  });
+
+  it("fences close/reopen and out-of-order refresh results", async () => {
+    const closedRequest = deferred<ConsentList>();
+    const reopenedRequest = deferred<ConsentList>();
+    const oldRefresh = deferred<ConsentList>();
+    const newRefresh = deferred<ConsentList>();
+    const owner = harness(vi.fn()
+      .mockImplementationOnce(async () => closedRequest.promise)
+      .mockImplementationOnce(async () => reopenedRequest.promise)
+      .mockImplementationOnce(async () => oldRefresh.promise)
+      .mockImplementationOnce(async () => newRefresh.promise));
+    render(
+      <ProfileConsentPanel
+        client={owner.client}
+        locale="en"
+        profileId={PROFILE_A}
+        readAvailable
+      />,
+    );
+
+    const disclosure = screen.getByRole("button", {name: "Show consent status"});
+    fireEvent.click(disclosure);
+    fireEvent.click(disclosure);
+    expect(disclosure).toHaveAttribute("aria-expanded", "false");
+    closedRequest.resolve(consentList(PROFILE_A, [consent("face", "granted")]));
+    await act(async () => undefined);
+    expect(screen.queryByText("Face recognition")).not.toBeInTheDocument();
+
+    fireEvent.click(disclosure);
+    expect(owner.profileConsents).toHaveBeenCalledTimes(2);
+    reopenedRequest.resolve(consentList(PROFILE_A, [consent("voice", "granted")]));
+    expect(await screen.findByText("Voice recognition")).toBeVisible();
+
+    const refresh = screen.getByRole("button", {name: "Refresh consent status"});
+    fireEvent.click(refresh);
+    expect(screen.queryByText("Voice recognition")).not.toBeInTheDocument();
+    fireEvent.click(refresh);
+    newRefresh.resolve(consentList(PROFILE_A, [consent("web_search", "granted")]));
+    expect(await screen.findByText("Web search")).toBeVisible();
+    oldRefresh.resolve(consentList(PROFILE_A, [consent("personalization", "granted")]));
+    await act(async () => undefined);
+    expect(screen.queryByText("Personalization")).not.toBeInTheDocument();
+    expect(screen.getByText("Web search")).toBeVisible();
+  });
+
+  it("clears protected state across profile, client, session, logout, and unmount changes", async () => {
+    const oldProfile = deferred<ConsentList>();
+    const newProfile = deferred<ConsentList>();
+    const oldOwner = harness(async () => oldProfile.promise);
+    const newOwner = harness(async () => newProfile.promise);
+    const view = render(
+      <ProfileConsentPanel
+        client={oldOwner.client}
+        locale="en"
+        profileId={PROFILE_A}
+        readAvailable
+      />,
+    );
+    fireEvent.click(screen.getByRole("button", {name: "Show consent status"}));
+
+    view.rerender(
+      <ProfileConsentPanel
+        client={newOwner.client}
+        locale="en"
+        profileId={PROFILE_B}
+        readAvailable
+      />,
+    );
+    expect(screen.getByRole("button", {name: "Show consent status"})).toHaveAttribute(
+      "aria-expanded",
+      "false",
+    );
+    oldProfile.resolve(consentList(PROFILE_A, [consent("face", "granted")]));
+    await act(async () => undefined);
+    expect(screen.queryByText("Face recognition")).not.toBeInTheDocument();
+
+    fireEvent.click(screen.getByRole("button", {name: "Show consent status"}));
+    newProfile.resolve(consentList(PROFILE_B, [consent("voice", "granted")]));
+    expect(await screen.findByText("Voice recognition")).toBeVisible();
+
+    act(() => newOwner.publishSession());
+    expect(screen.queryByText("Voice recognition")).not.toBeInTheDocument();
+    expect(screen.getByRole("button", {name: "Show consent status"})).toHaveAttribute(
+      "aria-expanded",
+      "false",
+    );
+
+    newOwner.setAuthenticated(false);
+    act(() => newOwner.publishSession());
+    expect(screen.getByText("Consent status is unavailable for this profile.")).toBeVisible();
+    view.unmount();
+    expect(document.body.textContent).not.toContain("Voice recognition");
+  });
+
+  it("does not invoke unsupported or unauthenticated readers", async () => {
+    const owner = harness(async () => consentList(PROFILE_A, []));
+    const first = render(
+      <ProfileConsentPanel
+        client={owner.client}
+        locale="en"
+        profileId={PROFILE_A}
+        readAvailable={false}
+      />,
+    );
+    expect(screen.getByText("Consent status is unavailable for this profile.")).toBeVisible();
+    expect(owner.profileConsents).not.toHaveBeenCalled();
+    first.unmount();
+
+    const missingMethod = render(
+      <ProfileConsentPanel
+        client={null}
+        locale="en"
+        profileId={PROFILE_A}
+        readAvailable
+      />,
+    );
+    expect(screen.getByText("Consent status is unavailable for this profile.")).toBeVisible();
+    expect(owner.profileConsents).not.toHaveBeenCalled();
+    missingMethod.unmount();
+
+    owner.setAuthenticated(false);
+    render(
+      <ProfileConsentPanel
+        client={owner.client}
+        locale="en"
+        profileId={PROFILE_A}
+        readAvailable
+      />,
+    );
+    expect(screen.getByText("Consent status is unavailable for this profile.")).toBeVisible();
+    expect(owner.profileConsents).not.toHaveBeenCalled();
+  });
+
+  it("does not publish a pending result after unmount", async () => {
+    const pending = deferred<ConsentList>();
+    const owner = harness(async () => pending.promise);
+    const view = render(
+      <ProfileConsentPanel
+        client={owner.client}
+        locale="en"
+        profileId={PROFILE_A}
+        readAvailable
+      />,
+    );
+    fireEvent.click(screen.getByRole("button", {name: "Show consent status"}));
+    view.unmount();
+
+    await act(async () => {
+      pending.resolve(consentList(PROFILE_A, [consent("face", "granted")]));
+      await pending.promise;
+      await Promise.resolve();
+    });
+    expect(document.body.textContent).not.toContain("Face recognition");
+  });
+});

## apps/admin/src/app.tsx

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/admin/src/app.tsx b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/app.tsx
index 5cf86be..52ffc9d 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/admin/src/app.tsx
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/app.tsx
@@ -31,20 +31,21 @@ import {
   formatTimestampForLocale,
   type Locale,
   type MessageKey,
 } from "./i18n";
 import {LanguageControl} from "./language-control";
 import {
   BackupPagingController,
   type BackupPagingView,
 } from "./backup-paging";
 import {ProfileLifecyclePanel, type ProfileLifecycleClient} from "./profile-lifecycle";
+import {ProfileConsentPanel, type ProfileConsentClient} from "./profile-consents";
 import "./styles/global.css";
 
 export type {ManagementViews} from "./api/owner-console-client";
 
 type RouteId =
   | "home"
   | "family"
   | "approvals"
   | "people-identity"
   | "memory"
@@ -133,20 +134,21 @@ export type AdminClient = Pick<AdminApiClient, "read"> &
       AdminApiClient,
       | "activatePrivacyShield"
       | "authorityFreshMs"
       | "backupPage"
       | "capabilities"
       | "completeStepUp"
       | "downloadOneTime"
       | "isAuthenticated"
       | "mutate"
       | "profilePage"
+      | "profileConsents"
       | "searchOwnerConsole"
       | "sessionRevision"
       | "subscribeSessionChanges"
       | "subscribeStatusEvents"
     >
   >;
 
 type AppProps = {
   activatePrivacyShield?: () => Promise<OwnerConsoleSnapshot>;
   initialSnapshot?: OwnerConsoleSnapshot;
@@ -338,20 +340,26 @@ function AppSession({
   const mutationAvailable = (path: string) =>
     capabilityData !== null && hasCapabilityPath(capabilityData.mutation_paths, path);
   const statusEventsAvailable =
     capabilityData !== null &&
     hasCapabilityPath(capabilityData.event_stream_paths, "/api/v1/status/events");
   const ownerSearchAvailable =
     capabilityData !== null &&
     capabilityData.owner_search_available &&
     hasCapabilityPath(capabilityData.read_paths, "/api/v1/search") &&
     adminClient.searchOwnerConsole !== undefined;
+  const profileConsentReadAvailable =
+    capabilityData !== null &&
+    hasCapabilityPath(
+      capabilityData.read_paths,
+      "/api/v1/profiles/{profile_id}/consents",
+    );
   const apiPrivacy = management.privacy.data;
   const privacyShieldActive =
     (apiPrivacy !== null && privacyAuthorityRevoked(apiPrivacy)) ||
     (snapshot !== null && privacyEffectsConfirmed(snapshot));
   const canActivate =
     connected &&
     (activatePrivacyShield !== undefined ||
       adminClient.activatePrivacyShield !== undefined) &&
     mutationAvailable("/api/v1/privacy/activate") &&
     !privacyShieldActive &&
@@ -367,20 +375,27 @@ function AppSession({
   const attentionCount = countAttentionItems(management);
   const routeOrigin = classifyRouteOrigin();
   const lifecycleClient = useMemo(() => (
     [adminClient.profilePage, adminClient.mutate, adminClient.completeStepUp,
       adminClient.downloadOneTime, adminClient.isAuthenticated,
       adminClient.sessionRevision, adminClient.subscribeSessionChanges]
       .every((method) => typeof method === "function")
       ? adminClient as ProfileLifecycleClient
       : null
   ), [adminClient]);
+  const profileConsentClient = useMemo(() => (
+    [adminClient.profileConsents, adminClient.isAuthenticated,
+      adminClient.sessionRevision, adminClient.subscribeSessionChanges]
+      .every((method) => typeof method === "function")
+      ? adminClient as ProfileConsentClient
+      : null
+  ), [adminClient]);
   const currentLifecycleFreshness = useRef<() => boolean>(() => false);
   currentLifecycleFreshness.current = () =>
     (adminClient.isAuthenticated?.() ?? false) &&
     genericMutationRef.current === null &&
     pendingStepUpRef.current === null &&
     !activationPending &&
     authorityValidUntilMs !== null && authorityValidUntilMs > Date.now();
   const lifecycleAuthorityFresh = useCallback(() => currentLifecycleFreshness.current(), []);
   const handleProfileBusy = useCallback((busy: boolean) => {
     profileBusyRef.current = busy;
@@ -848,20 +863,22 @@ function AppSession({
             actionAuthorityFresh={actionAuthorityFresh}
             mutationAvailable={mutationAvailable}
             onRunMutation={runPreparedMutation}
             resource={management.approvals}
             t={t}
           />
         )}
         {route === "people-identity" && (
           <PeopleIdentityView
             actionAuthorityFresh={actionAuthorityFresh}
+            consentClient={profileConsentClient}
+            consentReadAvailable={profileConsentReadAvailable}
             locale={locale}
             mutationAvailable={mutationAvailable}
             onRunMutation={runPreparedMutation}
             resource={management.profiles}
             t={t}
           />
         )}
         {route === "memory" && (
           <MemoryView
             actionAuthorityFresh={actionAuthorityFresh}
@@ -1641,27 +1658,31 @@ function ApprovalsView({
             ))
           )}
         </div>
       )}
     </section>
   );
 }
 
 function PeopleIdentityView({
   actionAuthorityFresh,
+  consentClient,
+  consentReadAvailable,
   locale,
   mutationAvailable,
   onRunMutation,
   resource,
   t,
 }: {
   actionAuthorityFresh: boolean;
+  consentClient: ProfileConsentClient | null;
+  consentReadAvailable: boolean;
   locale: Locale;
   mutationAvailable: (path: AdminMutationRequest["path"]) => boolean;
   onRunMutation: RunPreparedMutation;
   resource: ManagementResource<"profiles">;
   t: Translate;
 }) {
   const firstActiveProfile =
     resource.status === "ready" && resource.data !== null
       ? resource.data.profiles.find((profile) => profile.active)
       : undefined;
@@ -1721,20 +1742,26 @@ function PeopleIdentityView({
                 <dl className="detail-grid">
                   <div>
                     <dt>{t("common.status")}</dt>
                     <dd>{profile.active ? "active" : "inactive"}</dd>
                   </div>
                   <div>
                     <dt>{t("common.updated")}</dt>
                     <dd>{formatTimestamp(locale, profile.updated_at)}</dd>
                   </div>
                 </dl>
+                <ProfileConsentPanel
+                  client={consentClient}
+                  locale={locale}
+                  profileId={profile.profile_id}
+                  readAvailable={consentReadAvailable}
+                />
               </article>
             ))
           )}
         </div>
       )}
     </section>
   );
 }
 
 function MemoryView({

## apps/admin/src/app.test.tsx

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/admin/src/app.test.tsx b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/app.test.tsx
index d9a4432..ac1faad 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/admin/src/app.test.tsx
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/app.test.tsx
@@ -328,30 +328,183 @@ function profileTransport(options: {
         })).replaceAll("+", "-").replaceAll("/", "_").replace(/=+$/u, ""),
       });
       if (path === "/api/v1/auth/step-up/passkey/verify") return json({step_up_grant_id: grantId});
       if (path === `/api/v1/downloads/${token}`) return options.download?.() ?? downloadResponse();
       return json({status: "unavailable"}, 503);
     },
   });
   return {client, calls, label, profileId, idempotency, grantId, token, getCredential, downloadResponse, assertion};
 }
 
+function consentTransport(options: {consentResponse?: Promise<unknown> | unknown} = {}) {
+  const profileId = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588f";
+  const calls: {path: string; init: RequestInit | undefined}[] = [];
+  let nonceIndex = 0;
+  const json = (value: unknown, status = 200) => new Response(canonicalJson(value), {
+    status,
+    headers: {
+      "Cache-Control": "no-store",
+      "Content-Type": "application/json",
+      "DPoP-Nonce": `nonce-${String(++nonceIndex).padStart(37, "0")}`,
+    },
+  });
+  const consentResponse = options.consentResponse ?? {
+    consents: [{
+      display_text: "Face recognition: No consent decision is recorded.",
+      expires_at: null,
+      granted_at: null,
+      purpose: "face",
+      state: "missing",
+      updated_at: null,
+    }],
+    profile_id: profileId,
+  };
+  const client = createAdminApiClient({
+    baseOrigin: "http://127.0.0.1:4173",
+    fetch: async (input, init) => {
+      const path = new URL(String(input)).pathname;
+      calls.push({path, init});
+      if (path === `/api/v1/profiles/${profileId}/consents`) {
+        return json(await consentResponse);
+      }
+      if (path === "/api/v1/overview") {
+        return json({
+          active_profile_count: 1,
+          consent_health: "ok",
+          generated_at: "2026-09-21T09:00:00Z",
+          pending_operation_count: 0,
+          profile_count: 1,
+        });
+      }
+      return json({status: "unavailable"}, 503);
+    },
+    initialSession: authenticatedSession(),
+    signProof: async () => "proof.signature",
+  });
+  return {calls, client, profileId};
+}
+
 async function prepareProfileExport(fixture: ReturnType<typeof profileTransport>) {
   const action = await screen.findByRole("button", {name: "Export encrypted copy"});
   await waitFor(() => expect(action).toBeEnabled());
   fireEvent.click(action);
   const dialog = screen.getByRole("dialog");
   fireEvent.change(within(dialog).getByLabelText("Type the exact profile label"), {target: {value: fixture.label}});
   fireEvent.click(within(dialog).getByRole("button", {name: "Prepare encrypted export"}));
 }
 
 describe("App", () => {
+  it("reads profile consent through the real facade and synthetic nonce transport without mutation or SSE capability", async () => {
+    window.history.replaceState(null, "", "/#/people-identity");
+    const fixture = consentTransport();
+    render(
+      <App
+        adminClient={fixture.client}
+        initialCapabilities={readOnlyCapabilities({
+          read_paths: [
+            "/api/v1/capabilities",
+            "/api/v1/overview",
+            "/api/v1/profiles/{profile_id}/consents",
+          ],
+        })}
+        initialManagementViews={{profiles: profileList()}}
+      />,
+    );
+
+    fireEvent.click(await screen.findByRole("button", {name: "Show consent status"}));
+    expect(await screen.findAllByText("No decision recorded")).toHaveLength(2);
+    const request = fixture.calls.find(
+      ({path}) => path === `/api/v1/profiles/${fixture.profileId}/consents`,
+    );
+    expect(request).toBeDefined();
+    expect(request?.init?.method).toBe("GET");
+    expect(new Headers(request?.init?.headers).get("DPoP")).toBeTruthy();
+    expect(window.localStorage.length).toBe(0);
+    expect(window.sessionStorage.length).toBe(0);
+  });
+
+  it("fails closed on a malformed real-facade consent response", async () => {
+    window.history.replaceState(null, "", "/#/people-identity");
+    const fixture = consentTransport({
+      consentResponse: {
+        consents: [{
+          display_text: "private malformed detail",
+          expires_at: null,
+          granted_at: null,
+          purpose: "face",
+          state: "missing",
+          updated_at: "2026-09-21T09:00:00Z",
+        }],
+        profile_id: "33333333-3333-4333-8333-333333333333",
+      },
+    });
+    render(
+      <App
+        adminClient={fixture.client}
+        initialCapabilities={readOnlyCapabilities({
+          read_paths: [
+            "/api/v1/capabilities",
+            "/api/v1/overview",
+            "/api/v1/profiles/{profile_id}/consents",
+          ],
+        })}
+        initialManagementViews={{profiles: profileList()}}
+      />,
+    );
+
+    fireEvent.click(await screen.findByRole("button", {name: "Show consent status"}));
+    expect(await screen.findByRole("alert")).toHaveTextContent(
+      "Consent status could not be loaded.",
+    );
+    expect(document.body.textContent).not.toContain("private malformed detail");
+  });
+
+  it("does not publish a pending real-facade consent response after session loss", async () => {
+    window.history.replaceState(null, "", "/#/people-identity");
+    const response = deferred<unknown>();
+    const fixture = consentTransport({consentResponse: response.promise});
+    render(
+      <App
+        adminClient={fixture.client}
+        initialCapabilities={readOnlyCapabilities({
+          read_paths: [
+            "/api/v1/capabilities",
+            "/api/v1/overview",
+            "/api/v1/profiles/{profile_id}/consents",
+          ],
+        })}
+        initialManagementViews={{profiles: profileList()}}
+      />,
+    );
+
+    fireEvent.click(await screen.findByRole("button", {name: "Show consent status"}));
+    act(() => fixture.client.clearSession());
+    await act(async () => {
+      response.resolve({
+        consents: [{
+          display_text: "late private value",
+          expires_at: null,
+          granted_at: null,
+          purpose: "face",
+          state: "missing",
+          updated_at: null,
+        }],
+        profile_id: fixture.profileId,
+      });
+      await response.promise;
+      await Promise.resolve();
+    });
+
+    expect(screen.queryByText("late private value")).not.toBeInTheDocument();
+    expect(screen.queryByText("Face recognition")).not.toBeInTheDocument();
+  });
+
   it("keeps profile operations available after App Strict Mode effect replay", async () => {
     window.history.replaceState(null, "", "/#/privacy-access");
     const client = {
       completeStepUp: vi.fn(), downloadOneTime: vi.fn(), mutate: vi.fn(),
       isAuthenticated: () => true, profilePage: vi.fn(async () => profileList()),
       read: neverRead(), sessionRevision: () => 0, subscribeSessionChanges: () => () => {},
       subscribeStatusEvents: (onEvent: (event: StatusEventView) => void) => {onEvent(freshStatus()); return () => {};},
     };
     render(<StrictMode><App adminClient={client}
       initialCapabilities={writeCapabilities(["/api/v1/profiles/{profile_id}/exports"])}

## apps/admin/src/i18n.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/admin/src/i18n.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/i18n.ts
index ab02d5d..c8b6579 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/admin/src/i18n.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/i18n.ts
@@ -83,20 +83,47 @@ const englishMessages = {
   "common.sensitivity": "Sensitivity",
   "common.size": "Size",
   "common.spent": "Spent",
   "common.state": "State",
   "common.status": "Status",
   "common.storage": "Storage",
   "common.updated": "Updated",
   "common.unavailable": "Unavailable",
   "common.valid": "Valid",
   "common.yes": "yes",
+  "consents.empty": "No consent purposes returned by Core.",
+  "consents.expiresAt": "Expires at",
+  "consents.grantedAt": "Granted at",
+  "consents.heading": "Consent status",
+  "consents.hide": "Hide consent status",
+  "consents.latestDecision": "Latest decision",
+  "consents.loadFailed": "Consent status could not be loaded.",
+  "consents.loading": "Loading consent status…",
+  "consents.purpose.childDurableMemory": "Child durable memory",
+  "consents.purpose.cloudReasoning": "Cloud reasoning",
+  "consents.purpose.cloudSpeechOutput": "Cloud speech output",
+  "consents.purpose.cloudSpeechRecognition": "Cloud speech recognition",
+  "consents.purpose.face": "Face recognition",
+  "consents.purpose.personalization": "Personalization",
+  "consents.purpose.privateBetaChildTrial": "Private-beta child trial",
+  "consents.purpose.voice": "Voice recognition",
+  "consents.purpose.webSearch": "Web search",
+  "consents.refresh": "Refresh consent status",
+  "consents.show": "Show consent status",
+  "consents.state.authorityChanged": "Guardian authority has changed",
+  "consents.state.expired": "Consent has expired",
+  "consents.state.granted": "Consent is current",
+  "consents.state.missing": "No decision recorded",
+  "consents.state.notYetValid": "Consent is not yet valid",
+  "consents.state.revoked": "Consent was revoked",
+  "consents.tryAgain": "Try again",
+  "consents.unavailable": "Consent status is unavailable for this profile.",
   "family.memoryReview": "Memory review",
   "family.noProfileData": "No profile data loaded",
   "family.noSynthetic": "Family and memory records load only from Core.",
   "family.pendingMemories": "Pending memories stay proposals until approved.",
   "form.hardLimit": "Hard limit",
   "home.conversationHeading": "Conversation loop",
   "home.conversationMissing": "Conversation state is not verified in preview mode.",
   "home.conversationReady": "Runtime state is sourced from Core.",
   "home.kicker": "Phase 1",
   "home.privacyActive": "Privacy Shield authority is active; downstream stops remain separate facts.",
@@ -447,20 +474,47 @@ const hindiMessages: Record<MessageKey, string> = {
   "common.sensitivity": "संवेदनशीलता",
   "common.size": "आकार",
   "common.spent": "खर्च",
   "common.state": "स्थिति",
   "common.status": "स्थिति",
   "common.storage": "संग्रहण",
   "common.updated": "अपडेट",
   "common.unavailable": "अनुपलब्ध",
   "common.valid": "मान्य",
   "common.yes": "हां",
+  "consents.empty": "Core ने कोई सहमति उद्देश्य नहीं लौटाया।",
+  "consents.expiresAt": "समाप्ति का समय",
+  "consents.grantedAt": "स्वीकृति का समय",
+  "consents.heading": "सहमति स्थिति",
+  "consents.hide": "सहमति स्थिति छिपाएं",
+  "consents.latestDecision": "नवीनतम निर्णय",
+  "consents.loadFailed": "सहमति स्थिति लोड नहीं हो सकी।",
+  "consents.loading": "सहमति स्थिति लोड हो रही है…",
+  "consents.purpose.childDurableMemory": "बाल टिकाऊ स्मृति",
+  "consents.purpose.cloudReasoning": "क्लाउड तर्क",
+  "consents.purpose.cloudSpeechOutput": "क्लाउड वाणी आउटपुट",
+  "consents.purpose.cloudSpeechRecognition": "क्लाउड वाणी पहचान",
+  "consents.purpose.face": "चेहरा पहचान",
+  "consents.purpose.personalization": "वैयक्तिकरण",
+  "consents.purpose.privateBetaChildTrial": "निजी-बीटा बाल परीक्षण",
+  "consents.purpose.voice": "आवाज़ पहचान",
+  "consents.purpose.webSearch": "वेब खोज",
+  "consents.refresh": "फिर से लोड करें",
+  "consents.show": "सहमति स्थिति दिखाएं",
+  "consents.state.authorityChanged": "अभिभावक का अधिकार बदल गया है",
+  "consents.state.expired": "सहमति समाप्त हो चुकी है",
+  "consents.state.granted": "सहमति वर्तमान है",
+  "consents.state.missing": "कोई निर्णय दर्ज नहीं है",
+  "consents.state.notYetValid": "सहमति अभी मान्य नहीं है",
+  "consents.state.revoked": "सहमति रद्द कर दी गई थी",
+  "consents.tryAgain": "फिर प्रयास करें",
+  "consents.unavailable": "इस प्रोफ़ाइल के लिए सहमति स्थिति उपलब्ध नहीं है।",
   "family.memoryReview": "स्मृति समीक्षा",
   "family.noProfileData": "कोई प्रोफाइल डेटा लोड नहीं हुआ",
   "family.noSynthetic": "परिवार और स्मृति रिकॉर्ड केवल Core से लोड होते हैं।",
   "family.pendingMemories": "लंबित स्मृतियां अनुमोदन तक प्रस्ताव रहती हैं।",
   "form.hardLimit": "कठोर सीमा",
   "home.conversationHeading": "बातचीत लूप",
   "home.conversationMissing": "पूर्वावलोकन मोड में बातचीत स्थिति सत्यापित नहीं है।",
   "home.conversationReady": "रनटाइम स्थिति Core से ली गई है।",
   "home.kicker": "चरण 1",
   "home.privacyActive": "Privacy Shield अधिकार सक्रिय है; डाउनस्ट्रीम रोक अलग तथ्य हैं।",

## apps/admin/src/i18n.test.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/admin/src/i18n.test.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/i18n.test.ts
index f311008..d0b6e17 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/admin/src/i18n.test.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/i18n.test.ts
@@ -133,20 +133,57 @@ describe("admin i18n catalog", () => {
       "डाउनलोड का अनुरोध किया गया — अपना ब्राउज़र देखें।",
     );
     expect(messages.en["profiles.outcomeUnconfirmed"]).toContain(
       "outcome is unconfirmed",
     );
     expect(messages.hi["profiles.cancelledBeforeExecution"]).toContain(
       "निष्पादन से पहले",
     );
   });
 
+  it("provides truthful English and Hindi consent disclosure language", () => {
+    const expected = {
+      en: {
+        "consents.heading": "Consent status",
+        "consents.state.missing": "No decision recorded",
+        "consents.state.notYetValid": "Consent is not yet valid",
+        "consents.state.authorityChanged": "Guardian authority has changed",
+        "consents.latestDecision": "Latest decision",
+        "consents.grantedAt": "Granted at",
+        "consents.expiresAt": "Expires at",
+        "consents.purpose.privateBetaChildTrial": "Private-beta child trial",
+      },
+      hi: {
+        "consents.heading": "सहमति स्थिति",
+        "consents.state.missing": "कोई निर्णय दर्ज नहीं है",
+        "consents.state.notYetValid": "सहमति अभी मान्य नहीं है",
+        "consents.state.authorityChanged": "अभिभावक का अधिकार बदल गया है",
+        "consents.latestDecision": "नवीनतम निर्णय",
+        "consents.grantedAt": "स्वीकृति का समय",
+        "consents.expiresAt": "समाप्ति का समय",
+        "consents.purpose.privateBetaChildTrial": "निजी-बीटा बाल परीक्षण",
+      },
+    } as const;
+
+    for (const locale of locales) {
+      for (const [key, value] of Object.entries(expected[locale])) {
+        expect(messages[locale][key as keyof typeof messages.en], `${locale}.${key}`).toBe(value);
+      }
+    }
+    expect(messages.en["consents.unavailable"]).not.toBe(
+      messages.en["consents.state.missing"],
+    );
+    expect(messages.hi["consents.unavailable"]).not.toBe(
+      messages.hi["consents.state.missing"],
+    );
+  });
+
   it("uses Intl for locale-aware timestamps and Singapore-dollar values", () => {
     expect(formatTimestampForLocale("en", "2026-08-27T09:00:00Z")).toContain(
       "Aug",
     );
     expect(formatTimestampForLocale("hi", "2026-08-27T09:00:00Z")).toContain(
       "2026",
     );
     expect(formatSgdMicrosForLocale("en", 150_000_000)).toBe("SGD 150.00");
     expect(formatSgdMicrosForLocale("hi", 150_000_000)).toContain("150.00");
     expect(formatSgdMicrosExactForLocale("en", 2_000)).toBe("SGD 0.002000");

## apps/admin/src/styles/global.css

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/admin/src/styles/global.css b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/styles/global.css
index 17e0c8e..3353668 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/admin/src/styles/global.css
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/styles/global.css
@@ -928,20 +928,152 @@ input:focus-visible {
 }
 
 .profile-lifecycle__preemptive-controls .privacy-control button {
   background: var(--danger-kumkum);
 }
 
 .profile-lifecycle__preemptive-controls > .logout-button {
   width: 100%;
 }
 
+.profile-consents {
+  min-width: 0;
+  padding-top: 14px;
+  margin-top: 14px;
+  border-top: 1px solid var(--line);
+}
+
+.profile-consents button {
+  min-height: 44px;
+  padding: 8px 14px;
+  font-weight: 800;
+  color: #fff;
+  overflow-wrap: anywhere;
+  cursor: pointer;
+  background: var(--privacy-teal);
+  border: 0;
+  border-radius: 8px;
+}
+
+.profile-consents button:focus-visible {
+  outline: 3px solid color-mix(in srgb, var(--privacy-teal), white 55%);
+  outline-offset: 2px;
+}
+
+.profile-consents__unavailable {
+  padding-top: 14px;
+  margin: 14px 0 0;
+  color: var(--unknown-slate);
+  overflow-wrap: anywhere;
+  border-top: 1px solid var(--line);
+}
+
+.profile-consents__region {
+  min-width: 0;
+  margin-top: 12px;
+}
+
+.profile-consents__heading {
+  display: flex;
+  flex-wrap: wrap;
+  gap: 10px;
+  align-items: center;
+  justify-content: space-between;
+}
+
+.profile-consents__heading h4 {
+  margin: 0;
+  font-size: 1rem;
+}
+
+.profile-consents__heading button,
+.profile-consents__failure button {
+  color: var(--owner-ink);
+  background: var(--owner-surface);
+  border: 1px solid var(--line);
+}
+
+.profile-consents__list {
+  padding: 0;
+  margin: 12px 0 0;
+  list-style: none;
+  border-top: 1px solid var(--line);
+}
+
+.profile-consents__row {
+  display: grid;
+  gap: 10px;
+  min-width: 0;
+  padding: 14px 0;
+  border-bottom: 1px solid var(--line);
+}
+
+.profile-consents__summary {
+  display: grid;
+  gap: 3px;
+  min-width: 0;
+}
+
+.profile-consents__summary strong,
+.profile-consents__summary span,
+.profile-consents__dates dd,
+.profile-consents__server-copy {
+  overflow-wrap: anywhere;
+}
+
+.profile-consents__summary span,
+.profile-consents__dates dt,
+.profile-consents__server-copy,
+.profile-consents__region > p {
+  color: var(--unknown-slate);
+}
+
+.profile-consents__dates {
+  display: grid;
+  grid-template-columns: repeat(auto-fit, minmax(120px, 1fr));
+  gap: 8px 14px;
+  margin: 0;
+}
+
+.profile-consents__dates div {
+  min-width: 0;
+}
+
+.profile-consents__dates dt {
+  font-size: 0.78rem;
+  font-weight: 800;
+  text-transform: uppercase;
+}
+
+.profile-consents__dates dd {
+  margin: 3px 0 0;
+}
+
+.profile-consents__server-copy {
+  margin: 0;
+  font-size: 0.82rem;
+  white-space: normal;
+}
+
+.profile-consents__failure {
+  display: flex;
+  flex-wrap: wrap;
+  gap: 10px;
+  align-items: center;
+  margin-top: 10px;
+}
+
+.profile-consents__failure p {
+  margin: 0;
+  color: var(--danger-kumkum);
+}
+
 @media (width <= 1050px) {
   .owner-console {
     grid-template-columns: 1fr;
     overflow-x: clip;
     background: var(--owner-surface);
   }
 
   .owner-rail {
     position: static;
     border-right: 0;
@@ -1010,20 +1142,30 @@ input:focus-visible {
   .profile-lifecycle__preemptive-controls,
   .profile-lifecycle__dialog-actions {
     display: grid;
     grid-template-columns: 1fr;
   }
 
   .profile-lifecycle__actions button,
   .profile-lifecycle__dialog-actions button {
     width: 100%;
   }
+
+  .profile-consents__heading,
+  .profile-consents__failure {
+    align-items: stretch;
+    flex-direction: column;
+  }
+
+  .profile-consents button {
+    width: 100%;
+  }
 }
 
 @media (prefers-reduced-motion: no-preference) {
   .route-button,
     .global-shell-context button,
     .privacy-control button,
     .privacy-panel button,
     .login-panel button,
     .logout-button,
     .toolbar-row button,
@@ -1067,21 +1209,23 @@ input:focus-visible {
   .global-shell-context,
   .login-panel,
   .management-card,
   .modal-panel,
   .plane-fact,
   .privacy-control,
   .privacy-panel,
   .profile-lifecycle,
   .profile-lifecycle__dialog,
   .profile-lifecycle__review,
-  .profile-lifecycle__row {
+  .profile-lifecycle__row,
+  .profile-consents__list,
+  .profile-consents__row {
     border: 1px solid CanvasText;
     box-shadow: none;
   }
 
   .context-grid div,
   .home-grid article,
   .family-layout article,
   .private-row,
   .system-list div,
   .unavailable-state {
@@ -1093,20 +1237,27 @@ input:focus-visible {
   .profile-lifecycle__confirmation input,
   .profile-lifecycle__paging button,
   .profile-lifecycle__review,
   .profile-lifecycle__row,
   .profile-lifecycle__unavailable,
   .profile-lifecycle__warning {
     color: CanvasText;
     background: Canvas;
   }
 
+  .profile-consents__unavailable,
+  .profile-consents__region,
+  .profile-consents__server-copy {
+    color: CanvasText;
+    background: Canvas;
+  }
+
   .route-button {
     color: LinkText;
     background: Canvas;
   }
 
   .route-button[aria-current="page"] {
     color: CanvasText;
     background: Canvas;
   }
 
@@ -1149,20 +1300,26 @@ input:focus-visible {
     background: ButtonFace;
     border: 1px solid ButtonText;
   }
 
   .profile-lifecycle button {
     color: ButtonText;
     background: ButtonFace;
     border: 1px solid ButtonText;
   }
 
+  .profile-consents button {
+    color: ButtonText;
+    background: ButtonFace;
+    border: 1px solid ButtonText;
+  }
+
   .state-pill {
     color: Canvas;
     background: CanvasText;
     border: 1px solid CanvasText;
   }
 
   .route-button[aria-current="page"] {
     outline: 2px solid CanvasText;
   }
 }

## docs/superpowers/specs/2026-09-21-owner-consent-reader-design.md

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/docs/superpowers/specs/2026-09-21-owner-consent-reader-design.md b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/specs/2026-09-21-owner-consent-reader-design.md
index e69de29..fd0b05e 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/docs/superpowers/specs/2026-09-21-owner-consent-reader-design.md
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/specs/2026-09-21-owner-consent-reader-design.md
@@ -0,0 +1,184 @@
+# Owner consent status reader and browser disclosure
+
+## Objective and authority
+
+Deliver the currently unavailable owner consent-list read through the existing
+authenticated route, real identity runtime and a read-only People & identity
+disclosure. This is one remaining Phase 1 integration, not full Phase 1 acceptance.
+The user preapproves small design changes and asks for parallel execution. These
+presentation changes confer no consent, mutation, guardian or installed authority.
+
+No Git writes, installs/downloads, listeners/browser sessions, SSH/VPN, robot,
+provider, recording, installed DB/Keychain/credentials or commissioning operations.
+Use existing offline dependencies and private synthetic SQLCipher/transport/DOM
+fixtures. Preserve all prior dirty work and accepted increments.
+
+## Alternatives and selected approach
+
+Returning only current grants hides absent/revoked decisions. Reusing four old
+states with invented dates or treating every legitimate guardian change as a source
+failure cannot produce an accurate management view. Select an authenticated latest
+decision assessment with six closed display states and a nullable never-recorded
+decision timestamp. Existing admission APIs and grant/revoke paths remain unchanged.
+
+The owner read route is implemented but its production reader has never been
+enabled. Its pre-release server/client/schema must advance together on one candidate;
+this does not assert backward compatibility for an independently deployed old
+client. README Project status confirms no Phase 1 beta has been published, and
+the actual production consent read remains unavailable. This is an explicit
+pre-availability correction, not a waiver for any released current-major consumer.
+Keep `/api/v1` and existing authority schemas; reject unknown states, fields
+and incompatible payloads. Generate all affected OpenAPI/TypeScript/schema artifacts
+and explicitly test old malformed fixtures/new state handling. No wire version
+negotiation or new service is introduced. Mixed-candidate deployment is not qualified.
+
+## Canonical latest-decision assessment
+
+Add `ConsentLatestAssessment` and
+`ConsentService.assess_latest_in_uow(uow, subject_id, purpose, now)` next to the
+existing currentness assessment. Use the same repository and receipt-authority
+verification, not copied HMAC logic. Do not change `require_current_in_uow`,
+`assess_current_in_uow`, signing fields, receipts, storage or current-pointer rules.
+
+The frozen result contains `state`, `latest_receipt`, `observed_at`, `next_change_at`.
+Exact UUID/purpose/profile/receipt types, strict reconstruction, UTC timestamps,
+safe guardian generations, active/non-revoked subject and applicable purpose are
+required. Scope/HMAC and adult self-authority failures raise. Only the existing
+authenticated `current_primary_guardian_consent_required` outcome becomes
+`authority_changed`; never catch arbitrary invalid authority as an ordinary state.
+Authenticate a latest receipt even when revoked, expired or future. Never query an
+older grant as fallback or treat pointer membership as authority. Reject malformed
+granted intervals (`expires_at <= created_at`) rather than manufacture a usable
+period. Preserve all existing current-assessment behavior, including legacy denial
+ordering, under regression tests.
+
+After validation/authentication, state precedence is:
+
+1. No receipt: `missing`.
+2. Authenticated current-guardian mismatch: `authority_changed` (even if expired).
+3. Latest `granted=False`: `revoked`.
+4. Granted receipt with `expires_at <= now`: `expired`.
+5. Granted receipt with `created_at > now`: `not_yet_valid`.
+6. Otherwise: `granted`, with half-open validity `created_at <= now < expires_at`.
+
+Only `granted` has expiry as `next_change_at`; `not_yet_valid` has creation as that
+boundary. Other states have no automatic time-based transition. Result validation
+enforces receipt/state/time coherence; it is not a substitute for service HMAC proof.
+
+Expose `applicable_consent_purposes(profile_class: ProfileClass)` in this module.
+Exact order for owner/adult: face, voice, personalization, cloud_stt,
+cloud_reasoning, cloud_tts, web_search. Exact child order: the same first six,
+child_durable_memory_v1, private_beta_child_trial. No Guest stored-profile entry,
+truncation or ninth purpose. Child-trial status is visible as existing consent
+metadata, not permission to start a trial or reveal private content.
+
+## Wire and presentation contract
+
+Add projection-only `ConsentListState` with the four existing display states plus
+`not_yet_valid` and `authority_changed`; use it only in `ConsentView`. Keep the shared
+`ConsentState` and mutation `ConsentReceiptView` wire schema unchanged.
+`ConsentView.updated_at` remains required, but nullable; it always means latest
+authenticated decision time, never observation/expiry/profile-update time.
+
+| State | granted_at | expires_at | updated_at |
+|---|---|---|---|
+| missing | null | null | null |
+| revoked | null | null | latest receipt.created_at |
+| granted / expired / not_yet_valid | latest receipt.created_at | exact latest expiry or null | latest receipt.created_at |
+| authority_changed | latest receipt.created_at if granted, else null | latest expiry if granted, else null | latest receipt.created_at |
+
+DTO validators reject impossible combinations, duplicate purposes and invalid
+intervals. `expired` requires a non-null expiry. Grant-bearing fields have identical
+granted/updated instants and expiry strictly later than grant. `authority_changed`
+may represent an authenticated grant or revocation, never a missing record.
+The existing mutation receipt view still requires decision/state agreement.
+The maximum list size stays eight; no private actor, guardian, receipt/key IDs,
+signatures, policy/disclosure bodies, labels or biometric/memory bodies are added.
+
+Server `display_text` is static bounded English copy composed from a closed purpose
+label and closed state sentence, not persisted/provider text. Canonical labels:
+Face recognition; Voice recognition; Personalization; Cloud speech recognition;
+Cloud reasoning; Cloud speech output; Web search; Child durable memory; Private-beta
+child trial. States: Consent is current; Consent was revoked; Consent has expired;
+No consent decision is recorded; Consent is not yet valid; Guardian authority has
+changed. Join with `: ` and a final period. This copy does not grant authority.
+The browser renders localized purpose/status labels for both English and Hindi,
+with truthful latest-decision/grant/expiry labels and “No decision recorded” for
+missing. It may show server copy only as plain text, never HTML.
+
+## Production reader, transaction and route
+
+Create `SqlOwnerConsentReader` in `adapters/sqlcipher/owner_consent_views.py`.
+Constructor takes household_id, async_uow_factory, clock, authority and consents.
+`consents` is the existing exact `ConsentService`, not a new signer/runtime or a
+permissive callback. Public method `consents(context, profile_id) -> ConsentListView`.
+
+Validate exact owner context/UUID/epochs/current household. In one existing async
+UoW: authorize current owner; load exact scoped active target using canonical
+profile repository; sample UTC observation time; assess every applicable purpose
+using that same UoW/time; project every entry; revalidate owner with fresh time;
+reject backward time or a crossed earliest next-change boundary; explicitly roll
+back. No writes, grants, sessions touched/refreshed, audit insert, label decryption,
+memory/body/template access, separate transaction or nested worker/UoW shim.
+One corrupt/unavailable purpose denies the whole list uniformly, not partial success.
+Current subject/guardian state is protected by the same transaction lock. Existing
+post-read route owner revalidation remains required.
+
+`build_owner_read_ports` gains required `consents: ConsentService`, validates it,
+and binds only consent_list_reader to the new reader. `owner_mutations` passes the
+canonical instance already stored as `action_memory.child_memory_consents`; require
+the actual concrete service, with no fallback. No unrelated unavailable port or
+capability/SSE/transport is enabled.
+
+Add a consent-specific route result boundary in `api/owner_reads.py`: exact outer
+type, exact requested profile UUID, tuple/exact nested item types, strict reconstruction
+and equality inside guarded conversion, then owner revalidation. Malformed trusted
+instances/subclasses/extra fields/date/state/duplicates become existing no-store 503,
+never raw serialization errors. Authentication failure retains its existing status.
+
+## Browser ownership and UX
+
+Add `AdminApiClient.profileConsents(profileId: string): Promise<ConsentListView>`
+using generated-derived types and a focused contract validator. Validate canonical
+UUID before I/O, exact returned UUID, closed fields/states/purposes/date relations,
+unique purposes/max8. Capture actual client/session generation before await and
+reject old-session publication. No tokens or private IDs in browser URLs/storage.
+
+Create a small `ProfileConsentPanel` rendered inside each existing profile card
+through PeopleIdentityView. It takes client, profileId, locale and readAvailable;
+the client is a Pick of profileConsents/isAuthenticated/sessionRevision/
+subscribeSessionChanges. Require all methods and the exact read capability;
+unavailable capability displays unavailable, without sending a request. Read-only
+view does not require mutation capability, step-up or event-stream freshness.
+
+A button with aria-expanded/aria-controls opens one profile's status list. Closing
+clears data, reopening explicitly reloads; no automatic polling or mutation.
+Loading, unavailable, empty and valid entries are distinct. Refresh clears stale
+data before requesting current state. Profile/client/session change, logout and
+unmount invalidate pending results and clear protected data. Concurrent requests
+use generation fencing; a late failure or success cannot replace a newer result.
+No raw errors/private values logged. App existing protected remount boundaries
+remain, with no profile lifecycle/navigation/auth refactor.
+
+Use existing owner-console palette/type/management cards, compact divided purpose
+rows and textual states, not color-only signals. Keep 44px controls, visible focus,
+responsive wrapping at 320px and semantic headings/status. Existing Inter/system
+font and owner ink/surface/teal/marigold/slate tokens stay; no assets, animation,
+fonts or new design system. This deliberately limits frontend-design work to a
+coherent disclosure within the established product. Real visual/VoiceOver evidence
+remains a separate gate because this scope permits only offline DOM tests.
+
+## Evidence and acceptance
+
+Canonical unit tests prove every state, precedence, boundaries, no fallback,
+corruption/scope/strict shapes and unchanged existing admission. DTO/generated/
+client tests prove closed truthful fields and malformed instance rejection.
+Real migrated private SQLCipher reader tests use genuinely signed receipts and
+current owner authority, all seven/eight purposes, absence of writes/body access,
+household/owner/profile/guardian failures and time crossing. Actual P256/ASGI runtime
+tests prove route goes from unavailable to accurate data, without fake readers.
+DOM tests cover English/Hindi, loading/error/empty, profile/session/unmount races,
+capability absence, refresh and keyboard disclosure. App tests exercise real client
+with synthetic transport, not a mocked consent panel. Finish affected backend tests,
+full admin/static/build, generated drift, independent task/final reviews and exact
+dirty-work preservation. Record only offline acceptance; keep full Phase 1 active.

## docs/superpowers/plans/2026-09-21-owner-consent-reader.md

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/docs/superpowers/plans/2026-09-21-owner-consent-reader.md b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/plans/2026-09-21-owner-consent-reader.md
index e69de29..de09bfb 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/docs/superpowers/plans/2026-09-21-owner-consent-reader.md
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/plans/2026-09-21-owner-consent-reader.md
@@ -0,0 +1,237 @@
+# Owner Consent Reader Implementation Plan
+
+> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.
+
+**Goal:** Deliver truthful authenticated latest-consent reads through the real owner runtime, strict wire/client boundaries and an English/Hindi read-only profile disclosure.
+
+**Architecture:** Extend the canonical consent service without changing admission, compose a rollback-only SQL reader, validate the exact route/client response, and consume it in the existing People & identity view. No new authority service or mutation workflow.
+
+**Tech Stack:** Existing Python3.12/Pydantic/async SQLCipher/FastAPI and React19/TypeScript/Vitest/Testing Library; offline dependencies only.
+
+**Design:** Read `docs/superpowers/specs/2026-09-21-owner-consent-reader-design.md` completely. It is normative, including its exact state precedence, timestamps, purpose order, copy and pre-release compatibility scope.
+
+## Global Constraints
+
+- No Git writes, installs/downloads, listeners/browser sessions, SSH/VPN, robot, provider, recording, installed DB/Keychain/credentials or commissioning operations.
+- Use existing offline dependencies and private synthetic SQLCipher/transport/DOM fixtures. Preserve all prior dirty work and accepted increments.
+- Existing admission APIs and grant/revoke paths remain unchanged. No unrelated unavailable port or capability/SSE/transport is enabled.
+- The maximum list size stays eight; no private actor, guardian, receipt/key IDs, signatures, policy/disclosure bodies, labels or biometric/memory bodies are added.
+- User requests maximum parallelism: Tasks1/2 and Task4 isolated test/component work may overlap; Task3 production integration waits for reviewed interfaces. Exclusive file ownership overrides sequential-only workflow guidance, not reviews.
+- Use apply_patch, genuine failing tests before production code, focused green tests and covering runs. Do not suppress warnings, invent fallback success or bypass authority.
+- Original `owner-consent-reader` baseline captures290 dirty paths at HEAD f779ee813929fdcf142d4adc681d2704c83f3a09; never overwrite it. No commits; root packages baseline-aware diffs/hashes and records task/final review verdicts.
+
+## Task 1: Canonical authenticated latest-decision assessment
+
+**Files:**
+- Modify `apps/core/src/tuntun_core/services/identity/consent.py`.
+- Create `tests/unit/identity/test_consent_latest_assessment.py`.
+- Existing covering tests: `tests/unit/identity/test_consent_current_assessment.py`, `tests/unit/identity/test_consent.py`.
+
+**Produces:**
+```python
+type ConsentLatestState = Literal["granted", "revoked", "expired", "missing", "not_yet_valid", "authority_changed"]
+@dataclass(frozen=True, slots=True)
+class ConsentLatestAssessment:
+    state: ConsentLatestState
+    latest_receipt: ConsentReceipt | None
+    observed_at: datetime
+    next_change_at: datetime | None
+
+def applicable_consent_purposes(profile_class: ProfileClass) -> tuple[ConsentPurpose, ...]: ...
+# ConsentService method, same repository/UoW/now as current assessment
+async def assess_latest_in_uow(self, uow: IdentityUnitOfWork, subject_id: UUID,
+                              purpose: ConsentPurpose, now: datetime) -> ConsentLatestAssessment: ...
+```
+
+- [x] Add a missing-assessment RED with actual identity fixtures:
+  ```python
+  async with identity_env.uow_factory() as uow:
+      result = await consent_service.assess_latest_in_uow(uow, child.id, ConsentPurpose.FACE, identity_env.clock.now())
+      assert result.state == "missing" and result.latest_receipt is None
+      assert result.next_change_at is None
+      await uow.rollback()
+  ```
+  Run `.venv/bin/pytest tests/unit/identity/test_consent_latest_assessment.py -q --tb=short`;
+  confirm intended absent method/result failure, not fixture/import setup failure.
+- [x] Implement exact validated result and method according to spec. Reuse
+  `_validate_receipt`, `_require_current_subject`, `_require_receipt_authority`;
+  do not duplicate signer logic or refactor the existing current APIs. Add the
+  exact applicability tuple function and test owner/adult/k2/n1 plus invalid types.
+- [x] Extend RED/GREEN matrix: all six states, exact start/expiry equality,
+  unbounded grant, future latest after older current, revoked latest, signed stale
+  guardian ID/generation, guardian precedence over revoked/expired/future, invalid
+  HMAC/scope/adult actor, bad UUID/enum/subclass/bypass-built receipt/profile,
+  unsafe guardian generation/UTC, inactive/revoked subject, invalid granted interval.
+  Result constructor must reject incoherent state/receipt/time/next boundary and
+  preserve exact observed time. Existing legacy currentness tests must not change.
+- [x] Run the three covering unit files once; Ruff/format and strict mypy on touched
+  production source using existing config. Report exact commands/results/hashes,
+  original RED reason, retained warning and no live sessions; freeze for review.
+
+## Task 2: Closed read projection DTO, generated types and session-fenced facade
+
+**Files:**
+- Modify `apps/core/src/tuntun_core/api/profile_consent_dtos.py`.
+- Modify `tests/contract/test_owner_profile_consent_dtos.py` and `tests/contract/test_owner_api_openapi.py`.
+- Regenerate `packages/contracts/openapi/admin-v1.yaml`, `apps/admin/src/api/generated/admin-v1.ts` only.
+- Create `apps/admin/src/api/consent-contract.ts`, `apps/admin/src/api/consent-contract.test.ts`.
+- Modify `apps/admin/src/api/owner-console-client.ts`, `apps/admin/src/api/owner-console-client.test.ts`, `tests/unit/admin/owner-console-client-types.ts`.
+
+**Produces:**
+```ts
+// consent-contract.ts, derive from generated ConsentListView, omit only $defs
+export type ConsentListView = Omit<components["schemas"]["tuntun_core.api.profile_consent_dtos.ConsentListView"], "$defs">;
+export function requireConsentListView(value: unknown, profileId: string): ConsentListView;
+// AdminApiClient and returned facade
+profileConsents(profileId: string): Promise<ConsentListView>;
+```
+Public TypeScript method name is `profileConsents`, not consentList. No new low-level
+transport API. Task1 authority types are not needed by this independently testable task.
+
+- [x] DTO RED: exact missing row with explicitly present null updated_at is valid;
+  future/changed-guardian projection states accepted; impossible missing/nonmissing
+  date combinations and duplicate purposes fail. Keep mutation receipt generated
+  state schema unchanged using new projection-only `ConsentListState`. Existing
+  tests whose old missing fixtures falsely carried timestamps must be corrected
+  transparently, not deleted or weakened.
+- [x] Implement DTO invariants from design and tests for complete six-state/date
+  matrix, strict dates/enums/max8, safe text, no extra private fields and same mutation
+  receipt schema. Required nullable updated_at has no default. No new wire fields.
+- [x] Regenerate with `.venv/bin/python scripts/generate_openapi.py --write` then
+  `node node_modules/openapi-typescript/bin/cli.js ../../packages/contracts/openapi/admin-v1.yaml -o src/api/generated/admin-v1.ts`
+  from apps/admin. Check actual installed bin path before running; use existing
+  local entry only, never install. Verify standalone and nested ConsentView shapes.
+- [x] Add client-guard RED rejecting wrong profile binding, null/arrays, missing/
+  extra fields, noncanonical UUID, unknown purpose/state, duplicate/9 purposes,
+  bad timezone/date/state relation, non-plain objects and non-text/oversized copy.
+  Validate all six valid states and one through eight entries including child trial.
+  Do not duplicate server observed-time assessment in browser using its clock.
+- [x] Implement focused guard module and facade method following profilePage's
+  captured actual client/current-session pattern. UUID rejected before request;
+  generated GET pathParams exact; payload guarded after await; old session success
+  and failure cannot publish. Test actual facade with synthetic nonce/fetch flow.
+  Positive expectations include:
+  ```ts
+  const response = await client.profileConsents(profileId);
+  expect(response.profile_id).toBe(profileId);
+  expect(response.consents[0].updated_at).toBeNull();
+  ```
+- [x] Run two contract files, guard/facade Vitest, full TypeScript and scoped ESLint,
+  Ruff/format/strict DTO typing, generator --check. Record unchanged mutation schema,
+  exact generator deltas/commands/RED/GREEN/covering/hashes. Freeze for review.
+
+## Task 3: Same-transaction real owner reader, route and runtime composition
+
+**Files (root-owned initially):**
+- Create `apps/core/src/tuntun_core/adapters/sqlcipher/owner_consent_views.py`.
+- Modify `apps/core/src/tuntun_core/bootstrap/owner_read_views.py`, `apps/core/src/tuntun_core/bootstrap/owner_mutations.py`.
+- Modify `apps/core/src/tuntun_core/api/owner_reads.py`, `apps/core/src/tuntun_core/api/routes/owner_reads.py`.
+- Create `tests/integration/storage/test_owner_consent_views.py`.
+- Modify `tests/unit/api/test_owner_read_composition.py`, `tests/integration/storage/test_owner_read_runtime.py`, `tests/integration/api/test_owner_app_composition.py`.
+
+**Consumes:** Task1 exact assessment/purpose function and Task2 DTO. Existing
+`action_memory.child_memory_consents` is the canonical ConsentService; pass the
+same object, no new runtime. Use real signed receipt fixtures, not the historical
+enrollment seed's synthetic invalid HMAC. The frontend task owns all App/i18n files.
+
+**Produces:**
+```python
+class SqlOwnerConsentReader:
+    def __init__(self, *, household_id: UUID, async_uow_factory: AsyncUnitOfWorkFactory,
+                 clock: ClockPort, authority: OwnerMetadataAuthority,
+                 consents: ConsentService) -> None: ...
+    async def consents(self, context: OwnerRequestContext, profile_id: UUID) -> ConsentListView: ...
+# build_owner_read_ports gains required consents: ConsentService
+async def require_exact_owner_consent_read(request: Request, reader: ConsentListReader,
+    context: OwnerRequestContext, profile_id: UUID) -> ConsentListView: ...
+```
+
+- [x] Prepare genuine runtime RED for no-receipt adult/child: real P256 authenticated
+  GET currently returns503, expected200 with exact7/8 missing rows and null times.
+  Add actual SQL reader test fixture/signing helpers and route malformed-instance
+  tests; run while Tasks1/2 execute, but no dependent production implementation
+  before reviewed interfaces. Record any dependency-only setup failure separately.
+- [x] Implement reader from spec, canonical scoped profile lookup and assessment,
+  exact context reconstruction/current owner in same transaction, fixed observed
+  time/fresh terminal time, min next-change rejection and explicit rollback. Safe
+  copy is static closed purpose/state mapping. No profile-label decryption or writes.
+- [x] Implement required dependency wiring and consent-specific guarded nested
+  reconstruction. Bind same exact service; preserve all other unavailable routes,
+  mutation capabilities and authority semantics. Update composition test fakes only
+  where new dependency is genuinely required; no permissive fallback.
+- [x] Cover real signed grants/revokes/expired/future/guardian changes, all8child
+  purposes/trial, old-grant nonresurrection, corrupted latest among valid others,
+  cross-household/missing/inactive targets, changed/expired/revoked owner, backward
+  time and exact boundary during read. Observe SQL to prove no mutations/body reads;
+  no partial success on any error. Verify closed error shape and owner revalidation
+  after await, including bypass-constructed DTO/equality-raising values.
+- [x] Run exact new reader, existing runtime/composition/API and child-trial/current
+  assessment compatibility selections; Ruff/format/strict source typing. Freeze
+  report with real-runtime positive/negative evidence and no source stub substitution.
+
+## Task 4: Read-only English/Hindi consent disclosure in People & identity
+
+**Files:**
+- Create `apps/admin/src/profile-consents.tsx`, `apps/admin/src/profile-consents.test.tsx`.
+- Modify `apps/admin/src/app.tsx`, `apps/admin/src/app.test.tsx`, `apps/admin/src/i18n.ts`, `apps/admin/src/i18n.test.ts`.
+- Modify only consent-disclosure rules in `apps/admin/src/styles/global.css`.
+
+**Consumes:** Task2 `AdminApiClient.profileConsents` and generated-derived
+`ConsentListView`; method is currently absent until Task2 publishes it. Do not
+edit client/DTO/generated files. Component may initially test using its explicit
+Pick contract; final full TypeScript waits for Task2. All UI state is ephemeral.
+
+**Produces:**
+```ts
+export type ProfileConsentClient = Pick<AdminApiClient,
+  "profileConsents" | "isAuthenticated" | "sessionRevision" | "subscribeSessionChanges">;
+export function ProfileConsentPanel(props: {
+  client: ProfileConsentClient | null; profileId: string; locale: Locale; readAvailable: boolean;
+}): React.ReactElement;
+```
+
+- [x] Component RED: opening supported authenticated disclosure requests exact
+  profile, aria-expanded changes and loading is visible; ready shows all purpose
+  states/date meanings in English/Hindi. Add explicit refresh and failure/empty
+  distinctions before implementation. No grants, writes or auto-retry.
+- [x] Implement compact semantic disclosure per design using existing typography/
+  tokens. Use plain text purpose/status mapping; null missing latest decision is
+  “No decision recorded”, not “Unavailable” or current date. Nonexpiring grant is
+  labeled accurately. Latest decision time must not be labeled expiry/currentness.
+- [x] RED/GREEN stale request matrix: close/reopen, refresh out-of-order, changed
+  profile/client, same-facade session revision/logout, unmount, unavailable method/
+  capability and malformed response (through real facade test in integration).
+  Clear protected state on invalidation; no stale data while refresh is pending or
+  fails. No logs/storage/URL publication and no unsupported invocation.
+- [x] Wire through App's optional client Pick and PeopleIdentityView, placing the
+  panel in existing profile cards. Use exact read capability independently of
+  unavailable mutation/SSE. Preserve profile lifecycle and other auth/navigation
+  behavior. Add actual App->facade->synthetic nonce transport test and session-loss
+  protection, not a mocked panel success.
+- [x] Verify keyboard button semantics, aria linkage, text-only labels and wrapping
+  rules; render Hindi messages in DOM tests. No browser/visual/VoiceOver claim.
+  Run component/App/i18n covering tests, whole TypeScript and scoped ESLint. Report
+  actual commands/RED/GREEN/hashes and inter-task dependency limits; freeze for review.
+
+## Root integration and acceptance
+
+- [x] Verify linked worktree/no submodule; preserve290-path baseline. Existing
+  current-assessment/DTO baseline40passed with one inherited LangGraph warning.
+- [x] Review every task for spec compliance and quality using unique baseline-aware
+  diff/hash files. Resolve all Critical/Important findings and cross-task caveats.
+- [x] Run combined affected backend selection once on frozen sources and full
+  admin Vitest/TypeScript/ESLint/private production build. Run generated OpenAPI
+  drift and verify mutation receipt schema unchanged. Do not sum overlapping runs.
+- [ ] Independent final integrated review covers same-UoW authority/time, wire/client
+  coherence, real runtime and App consumption; resolve findings with covering tests.
+- [ ] Verify exact reviewed hashes and prior dirty-file preservation, unchanged
+  HEAD/empty index. Record initial offline acceptance, retained warnings and all
+  installed/browser/physical/Phase1 gates still open. No Git writes or goal completion.
+
+## Plan self-review
+
+Canonical states/order/date rules feed DTO/guard and actual reader; UI consumes the
+same generated payload and session-fenced method. Tests cover missing and all valid
+negative states without counterfeit timestamps, all authority boundaries and actual
+runtime/browser-client integration. Ownership is disjoint; generated files belong
+only to Task2. Frontend visual limits and pre-release compatibility are explicit.
