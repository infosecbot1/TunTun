# Narrow authenticated subject-consent read extraction

## Scope and choice

Source-only complete proposal for `apps/core/src/tuntun_core/services/identity/consent.py`. No release script, builder, fixture, repository, family writer, guard, authority, or native lifecycle edit is proposed here. ROOT alone applies/runs Python and all tests. No execution/import/native verification was performed by this author.

Introduce `ConsentReadService` in the existing module. Its constructor takes exactly the existing `IdentityUnitOfWorkFactory` and a verification-only `ReceiptVerifierPort`. It needs no mutation scope, audit, parameter/binding verifier, revocation cascade, clock, authentication, or fake constructor collaborator. Each read already receives its observation time explicitly.

Keep the existing factory/UOW protocols to preserve method signatures, transaction/context behavior, and structural compatibility with current callers. They are broader repository ports internally, but this component exposes no mutation or resource-ownership methods: it calls only profile `get`, consent `latest`, verification, context entry/exit, and rollback. It neither registers facades nor allocates/closes a factory/engine. It is a service boundary, not a sandbox around arbitrary injected dependencies.

`ReceiptSignerPort` extends `ReceiptVerifierPort`; its existing two-method structural contract remains unchanged. The concrete production dependency is the existing `HmacReceiptSigner(keys.receipt.root_key, key_id=keys.receipt.key_id)`, which already implements the exact `verify_fields` signature and rejects wrong key IDs before comparison. Do not replace it with an always-true verifier.

`ConsentService` inherits the read implementation directly. Its constructor signature and mutation fields remain unchanged, but it initializes the read base with the same factory and same signer. The base explicitly annotates `_signer: ReceiptVerifierPort`; the subclass explicitly annotates its existing `_signer: ReceiptSignerPort` assignment, preserving the existing sign-and-verify field for mutations. Both read and write methods keep using that one field, including after reassignment. The verification-only constructor accepts no signing dependency; the subclass constructor continues requiring the stronger signer. ROOT must confirm the annotations with its normal type checker; no runtime attribute wrapper or duplicate verifier reference is introduced.

## Why behavior remains shared

The complete contiguous block from `require_current` through `verify_receipt`, including both private read validators, moves into the read base. No read algorithm is copied and left behind. Both classes resolve the same method objects; `self.require_current_in_uow` and other dynamic self-dispatch are preserved. Existing class-level patches to `ConsentService.require_current_in_uow` or `assess_latest_in_uow` still affect that subclass, including existing release cancellation and owner-approval tests. A future direct reader integration must update those reader-specific observers explicitly; that is not part of this extraction.

The moved read-method block is byte-for-byte unchanged. Mutation helpers, including `_require_subject_authority`, `_active_uow_or_none`, grant/revoke in-UOW scope checks, passkey freshness, binding checks, signer calls, revocation cascades, and transaction commits remain on `ConsentService` unchanged. Guest consent, identity coordinator, receipt serialization, and timestamp ordering are unchanged.

Important existing distinctions are retained:

- `require_current_in_uow`: subject/current-purpose validation, latest lookup, temporal/decision eligibility, then authenticated scope/actor/guardian validation. A corrupt future receipt still yields `current_consent_required` here.
- Assessments authenticate returned receipt facts before reporting noncurrent state; current assessment and latest assessment keep their distinct exact-model/type/UTC checks and denial-vs-state representations.
- Latest assessment checks guardian authority before decision/time. Revoked, expired, future, and authority-changed latest receipts never cause an older-receipt fallback.
- The existing SQL repository's `latest` query remains unchanged. No new current-pointer gate or history scan is introduced: current reads continue authenticating the latest receipt independently of a missing current pointer, as covered by the accepted owner-consent test. Mutation pointer consistency remains the existing append/update responsibility.
- Household mismatch in `require_current_hmac_valid` remains after rollback/context exit. `is_current` still catches only `ConsentDenied`. `verify_receipt` still refuses guardian lineage without current subject state.
- “Authenticated” means receipt HMAC/scope/current-subject/guardian validation, not a newly granted owner session, family qualification, or an end-user API authorization policy. Existing caller authorization remains required and unchanged.

## Exact production patch

The patch below contains the complete new class and complete removal of the original block; there are no placeholder bodies or ellipses standing for implementation. Protocol ellipses retain their normal typing meaning.

```diff
*** Begin Patch
*** Update File: apps/core/src/tuntun_core/services/identity/consent.py
@@
-        # Authority is proved by ConsentService; construction only checks coherence.
+        # Authority is proved by ConsentReadService; construction checks coherence.
@@
-class ReceiptSignerPort(Protocol):
-    def sign_fields(self, purpose: str, fields: tuple[object, ...]) -> tuple[str, bytes]: ...
-
-    def verify_fields(
-        self,
-        purpose: str,
-        key_id: str,
-        fields: tuple[object, ...],
-        expected_hmac: bytes,
-    ) -> bool: ...
-
-
+class ReceiptVerifierPort(Protocol):
+    def verify_fields(
+        self,
+        purpose: str,
+        key_id: str,
+        fields: tuple[object, ...],
+        expected_hmac: bytes,
+    ) -> bool: ...
+
+
+class ReceiptSignerPort(ReceiptVerifierPort, Protocol):
+    def sign_fields(self, purpose: str, fields: tuple[object, ...]) -> tuple[str, bytes]: ...
+
+
 class ConsentRevocationHandlerPort(Protocol):
@@
-class ConsentService:
+class ConsentReadService:
+    """Authenticated subject-consent reads; no mutation or resource ownership."""
+
+    def __init__(
+        self,
+        uow_factory: IdentityUnitOfWorkFactory,
+        receipt_verifier: ReceiptVerifierPort,
+    ) -> None:
+        self._uow_factory = uow_factory
+        self._signer: ReceiptVerifierPort = receipt_verifier
+
+    async def require_current(
+        self,
+        subject_id: UUID,
+        purpose: ConsentPurpose,
+        now: datetime,
+    ) -> ConsentReceipt:
+        async with self._uow_factory() as uow:
+            receipt = await self.require_current_in_uow(uow, subject_id, purpose, now)
+            await uow.rollback()
+        return receipt
+
+    async def require_current_in_uow(
+        self,
+        uow: IdentityUnitOfWork,
+        subject_id: UUID,
+        purpose: ConsentPurpose,
+        now: datetime,
+    ) -> ConsentReceipt:
+        subject = await uow.profiles.get(subject_id)
+        self._require_current_subject(subject, purpose)
+        receipt = await uow.consent_receipts.latest(subject_id, purpose)
+        if (
+            receipt is None
+            or not receipt.granted
+            or receipt.created_at > now
+            or (receipt.expires_at is not None and receipt.expires_at <= now)
+        ):
+            raise ConsentDenied("current_consent_required")
+        self._require_receipt_authority(subject, purpose, receipt)
+        return receipt
+
+    async def assess_current_in_uow(
+        self,
+        uow: IdentityUnitOfWork,
+        subject_id: UUID,
+        purpose: ConsentPurpose,
+        now: datetime,
+    ) -> ConsentCurrentAssessment:
+        if type(subject_id) is not UUID or type(purpose) is not ConsentPurpose:
+            raise TypeError("consent assessment requires exact subject and purpose")
+        _require_utc(now)
+        subject = await uow.profiles.get(subject_id)
+        if type(subject) is not Profile:
+            raise TypeError("consent assessment requires exact profile")
+        Profile.model_validate(subject.model_dump(mode="python"), strict=True)
+        if subject.id != subject_id:
+            raise ConsentDenied("current_active_subject_required")
+        self._require_current_subject(subject, purpose)
+        receipt = await uow.consent_receipts.latest(subject_id, purpose)
+        if receipt is None:
+            return ConsentCurrentAssessment(None, "current_consent_required", None)
+        _validate_receipt(receipt)
+        # All reported receipt facts, including a future start, must be authentic.
+        try:
+            self._require_receipt_authority(subject, purpose, receipt)
+        except ConsentDenied as error:
+            if str(error) == "current_primary_guardian_consent_required":
+                return ConsentCurrentAssessment(
+                    None, "current_primary_guardian_consent_required", None
+                )
+            raise
+        if not receipt.granted or (receipt.expires_at is not None and receipt.expires_at <= now):
+            return ConsentCurrentAssessment(None, "current_consent_required", None)
+        if receipt.created_at > now:
+            # An expiry at/before creation leaves no eligible future interval.
+            boundary = (
+                receipt.created_at
+                if (receipt.expires_at is None or receipt.expires_at > receipt.created_at)
+                else None
+            )
+            return ConsentCurrentAssessment(None, "current_consent_required", boundary)
+        return ConsentCurrentAssessment(receipt, None, receipt.expires_at)
+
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
+    @staticmethod
+    def _require_current_subject(subject: Profile, purpose: ConsentPurpose) -> None:
+        if not subject.active or subject.revoked_at is not None:
+            raise ConsentDenied("current_active_subject_required")
+        if (
+            purpose is ConsentPurpose.WEB_SEARCH
+            and subject.profile_class.value not in ADULT_CONSENT_CLASSES
+        ):
+            raise ConsentDenied("web_search_adult_self_consent_required")
+        if (
+            purpose is ConsentPurpose.CHILD_DURABLE_MEMORY
+            and subject.profile_class.value not in CHILD_CONSENT_CLASSES
+        ):
+            raise ConsentDenied("child_durable_memory_guardian_consent_required")
+        if (
+            purpose is ConsentPurpose.PRIVATE_BETA_CHILD_TRIAL
+            and subject.profile_class.value not in CHILD_CONSENT_CLASSES
+        ):
+            raise ConsentDenied("private_beta_child_trial_guardian_consent_required")
+
+    def _require_receipt_authority(
+        self, subject: Profile, purpose: ConsentPurpose, receipt: ConsentReceipt
+    ) -> None:
+        fields = _subject_consent_receipt_fields(
+            household_id=subject.household_id,
+            subject_id=subject.id,
+            purpose=purpose,
+            actor_id=receipt.actor_id,
+            guardian_id=receipt.guardian_id,
+            guardian_generation=receipt.guardian_generation,
+            granted=receipt.granted,
+            policy_version=receipt.policy_version,
+            disclosure_version=receipt.disclosure_version,
+            created_at=receipt.created_at,
+            expires_at=receipt.expires_at,
+        )
+        if (
+            receipt.household_id != subject.household_id
+            or receipt.subject_id != subject.id
+            or receipt.purpose is not purpose
+        ) or not self._signer.verify_fields(
+            "subject_consent_receipt",
+            receipt.commitment_key_id,
+            fields,
+            receipt.receipt_hmac,
+        ):
+            raise ConsentDenied("consent_receipt_hmac_invalid")
+        if subject.profile_class.value in ADULT_CONSENT_CLASSES and (
+            receipt.actor_id != subject.id
+            or receipt.guardian_id is not None
+            or receipt.guardian_generation is not None
+        ):
+            if purpose is ConsentPurpose.WEB_SEARCH:
+                raise ConsentDenied("web_search_adult_self_receipt_required")
+            raise ConsentDenied("adult_self_consent_receipt_required")
+        if purpose is ConsentPurpose.WEB_SEARCH and (
+            receipt.actor_id != subject.id
+            or receipt.guardian_id is not None
+            or receipt.guardian_generation is not None
+        ):
+            raise ConsentDenied("web_search_adult_self_receipt_required")
+        if purpose in {
+            ConsentPurpose.CHILD_DURABLE_MEMORY,
+            ConsentPurpose.PRIVATE_BETA_CHILD_TRIAL,
+        } and (
+            receipt.actor_id != subject.guardian_id
+            or receipt.guardian_id != subject.guardian_id
+            or receipt.guardian_generation != subject.guardian_generation
+        ):
+            raise ConsentDenied("current_primary_guardian_consent_required")
+        if subject.profile_class.value in CHILD_CONSENT_CLASSES and (
+            receipt.guardian_id != subject.guardian_id
+            or receipt.guardian_generation != subject.guardian_generation
+        ):
+            raise ConsentDenied("current_primary_guardian_consent_required")
+
+    async def require_current_hmac_valid(
+        self,
+        household_id: UUID,
+        subject_id: UUID,
+        purpose: ConsentPurpose,
+        now: datetime,
+    ) -> ConsentReceipt:
+        async with self._uow_factory() as uow:
+            receipt = await self.require_current_in_uow(uow, subject_id, purpose, now)
+            await uow.rollback()
+        if receipt.household_id != household_id:
+            raise ConsentDenied("consent_household_mismatch")
+        return receipt
+
+    async def is_current(
+        self,
+        subject_id: UUID,
+        purpose: ConsentPurpose,
+        now: datetime,
+    ) -> bool:
+        try:
+            await self.require_current(subject_id, purpose, now)
+        except ConsentDenied:
+            return False
+        return True
+
+    async def verify_receipt(self, receipt: ConsentReceipt) -> ConsentReceipt:
+        fields = _subject_consent_receipt_fields(
+            household_id=receipt.household_id,
+            subject_id=receipt.subject_id,
+            purpose=receipt.purpose,
+            actor_id=receipt.actor_id,
+            guardian_id=receipt.guardian_id,
+            guardian_generation=receipt.guardian_generation,
+            granted=receipt.granted,
+            policy_version=receipt.policy_version,
+            disclosure_version=receipt.disclosure_version,
+            created_at=receipt.created_at,
+            expires_at=receipt.expires_at,
+        )
+        if not self._signer.verify_fields(
+            "subject_consent_receipt",
+            receipt.commitment_key_id,
+            fields,
+            receipt.receipt_hmac,
+        ):
+            raise ConsentDenied("consent_receipt_hmac_invalid")
+        if receipt.purpose is ConsentPurpose.WEB_SEARCH and (
+            receipt.actor_id != receipt.subject_id
+            or receipt.guardian_id is not None
+            or receipt.guardian_generation is not None
+        ):
+            raise ConsentDenied("web_search_adult_self_receipt_required")
+        if (
+            receipt.actor_id != receipt.subject_id
+            and receipt.guardian_id is None
+            and receipt.guardian_generation is None
+        ):
+            raise ConsentDenied("adult_self_consent_receipt_required")
+        if receipt.guardian_id is not None or receipt.guardian_generation is not None:
+            raise ConsentDenied("current_primary_guardian_receipt_state_required")
+        return receipt
+
+
+class ConsentService(ConsentReadService):
     def __init__(
@@
         revocation_cascade: ConsentRevocationCascade,
         clock: ClockPort,
     ) -> None:
-        self._uow_factory = uow_factory
+        super().__init__(uow_factory, receipt_signer)
         self._scope = mutation_scope
         self._audit = audit_ledger
-        self._signer = receipt_signer
+        self._signer: ReceiptSignerPort = receipt_signer
@@
-    async def require_current(
-        self,
-        subject_id: UUID,
-        purpose: ConsentPurpose,
-        now: datetime,
-    ) -> ConsentReceipt:
-        async with self._uow_factory() as uow:
-            receipt = await self.require_current_in_uow(uow, subject_id, purpose, now)
-            await uow.rollback()
-        return receipt
-
-    async def require_current_in_uow(
-        self,
-        uow: IdentityUnitOfWork,
-        subject_id: UUID,
-        purpose: ConsentPurpose,
-        now: datetime,
-    ) -> ConsentReceipt:
-        subject = await uow.profiles.get(subject_id)
-        self._require_current_subject(subject, purpose)
-        receipt = await uow.consent_receipts.latest(subject_id, purpose)
-        if (
-            receipt is None
-            or not receipt.granted
-            or receipt.created_at > now
-            or (receipt.expires_at is not None and receipt.expires_at <= now)
-        ):
-            raise ConsentDenied("current_consent_required")
-        self._require_receipt_authority(subject, purpose, receipt)
-        return receipt
-
-    async def assess_current_in_uow(
-        self,
-        uow: IdentityUnitOfWork,
-        subject_id: UUID,
-        purpose: ConsentPurpose,
-        now: datetime,
-    ) -> ConsentCurrentAssessment:
-        if type(subject_id) is not UUID or type(purpose) is not ConsentPurpose:
-            raise TypeError("consent assessment requires exact subject and purpose")
-        _require_utc(now)
-        subject = await uow.profiles.get(subject_id)
-        if type(subject) is not Profile:
-            raise TypeError("consent assessment requires exact profile")
-        Profile.model_validate(subject.model_dump(mode="python"), strict=True)
-        if subject.id != subject_id:
-            raise ConsentDenied("current_active_subject_required")
-        self._require_current_subject(subject, purpose)
-        receipt = await uow.consent_receipts.latest(subject_id, purpose)
-        if receipt is None:
-            return ConsentCurrentAssessment(None, "current_consent_required", None)
-        _validate_receipt(receipt)
-        # All reported receipt facts, including a future start, must be authentic.
-        try:
-            self._require_receipt_authority(subject, purpose, receipt)
-        except ConsentDenied as error:
-            if str(error) == "current_primary_guardian_consent_required":
-                return ConsentCurrentAssessment(
-                    None, "current_primary_guardian_consent_required", None
-                )
-            raise
-        if not receipt.granted or (receipt.expires_at is not None and receipt.expires_at <= now):
-            return ConsentCurrentAssessment(None, "current_consent_required", None)
-        if receipt.created_at > now:
-            # An expiry at/before creation leaves no eligible future interval.
-            boundary = (
-                receipt.created_at
-                if (receipt.expires_at is None or receipt.expires_at > receipt.created_at)
-                else None
-            )
-            return ConsentCurrentAssessment(None, "current_consent_required", boundary)
-        return ConsentCurrentAssessment(receipt, None, receipt.expires_at)
-
-    async def assess_latest_in_uow(
-        self,
-        uow: IdentityUnitOfWork,
-        subject_id: UUID,
-        purpose: ConsentPurpose,
-        now: datetime,
-    ) -> ConsentLatestAssessment:
-        if type(subject_id) is not UUID or type(purpose) is not ConsentPurpose:
-            raise TypeError("consent assessment requires exact subject and purpose")
-        _require_utc(now)
-        subject = await uow.profiles.get(subject_id)
-        if type(subject) is not Profile:
-            raise TypeError("consent assessment requires exact profile")
-        if set(subject.__dict__) != set(Profile.model_fields):
-            raise ValueError("exact consent profile fields required")
-        Profile.model_validate(subject.model_dump(mode="python", warnings=False), strict=True)
-        if (
-            any(type(value) is not UUID for value in (subject.id, subject.household_id))
-            or (subject.guardian_id is not None and type(subject.guardian_id) is not UUID)
-            or any(type(value) is not UUID for value in subject.current_consent_receipt_ids)
-            or type(subject.profile_class) is not ProfileClass
-        ):
-            raise TypeError("exact consent profile UUIDs and class required")
-        if (
-            type(subject.guardian_generation) is not int
-            or not 0 <= subject.guardian_generation <= 2**53 - 1
-        ):
-            raise ValueError("consent profile guardian generation invalid")
-        for timestamp in (
-            subject.created_at,
-            subject.updated_at,
-            subject.next_reenrollment_reminder_at,
-            subject.revoked_at,
-        ):
-            if timestamp is not None:
-                _require_utc(timestamp)
-        if subject.id != subject_id:
-            raise ConsentDenied("current_active_subject_required")
-        self._require_current_subject(subject, purpose)
-        if purpose not in applicable_consent_purposes(subject.profile_class):
-            raise ConsentDenied("applicable_consent_purpose_required")
-        receipt = await uow.consent_receipts.latest(subject_id, purpose)
-        if receipt is None:
-            return ConsentLatestAssessment("missing", None, now, None)
-        _validate_latest_receipt(receipt)
-        try:
-            self._require_receipt_authority(subject, purpose, receipt)
-        except ConsentDenied as error:
-            if str(error) == "current_primary_guardian_consent_required":
-                return ConsentLatestAssessment("authority_changed", receipt, now, None)
-            raise
-        if not receipt.granted:
-            return ConsentLatestAssessment("revoked", receipt, now, None)
-        if receipt.expires_at is not None and receipt.expires_at <= now:
-            return ConsentLatestAssessment("expired", receipt, now, None)
-        if receipt.created_at > now:
-            return ConsentLatestAssessment("not_yet_valid", receipt, now, receipt.created_at)
-        return ConsentLatestAssessment("granted", receipt, now, receipt.expires_at)
-
-    @staticmethod
-    def _require_current_subject(subject: Profile, purpose: ConsentPurpose) -> None:
-        if not subject.active or subject.revoked_at is not None:
-            raise ConsentDenied("current_active_subject_required")
-        if (
-            purpose is ConsentPurpose.WEB_SEARCH
-            and subject.profile_class.value not in ADULT_CONSENT_CLASSES
-        ):
-            raise ConsentDenied("web_search_adult_self_consent_required")
-        if (
-            purpose is ConsentPurpose.CHILD_DURABLE_MEMORY
-            and subject.profile_class.value not in CHILD_CONSENT_CLASSES
-        ):
-            raise ConsentDenied("child_durable_memory_guardian_consent_required")
-        if (
-            purpose is ConsentPurpose.PRIVATE_BETA_CHILD_TRIAL
-            and subject.profile_class.value not in CHILD_CONSENT_CLASSES
-        ):
-            raise ConsentDenied("private_beta_child_trial_guardian_consent_required")
-
-    def _require_receipt_authority(
-        self, subject: Profile, purpose: ConsentPurpose, receipt: ConsentReceipt
-    ) -> None:
-        fields = _subject_consent_receipt_fields(
-            household_id=subject.household_id,
-            subject_id=subject.id,
-            purpose=purpose,
-            actor_id=receipt.actor_id,
-            guardian_id=receipt.guardian_id,
-            guardian_generation=receipt.guardian_generation,
-            granted=receipt.granted,
-            policy_version=receipt.policy_version,
-            disclosure_version=receipt.disclosure_version,
-            created_at=receipt.created_at,
-            expires_at=receipt.expires_at,
-        )
-        if (
-            receipt.household_id != subject.household_id
-            or receipt.subject_id != subject.id
-            or receipt.purpose is not purpose
-        ) or not self._signer.verify_fields(
-            "subject_consent_receipt",
-            receipt.commitment_key_id,
-            fields,
-            receipt.receipt_hmac,
-        ):
-            raise ConsentDenied("consent_receipt_hmac_invalid")
-        if subject.profile_class.value in ADULT_CONSENT_CLASSES and (
-            receipt.actor_id != subject.id
-            or receipt.guardian_id is not None
-            or receipt.guardian_generation is not None
-        ):
-            if purpose is ConsentPurpose.WEB_SEARCH:
-                raise ConsentDenied("web_search_adult_self_receipt_required")
-            raise ConsentDenied("adult_self_consent_receipt_required")
-        if purpose is ConsentPurpose.WEB_SEARCH and (
-            receipt.actor_id != subject.id
-            or receipt.guardian_id is not None
-            or receipt.guardian_generation is not None
-        ):
-            raise ConsentDenied("web_search_adult_self_receipt_required")
-        if purpose in {
-            ConsentPurpose.CHILD_DURABLE_MEMORY,
-            ConsentPurpose.PRIVATE_BETA_CHILD_TRIAL,
-        } and (
-            receipt.actor_id != subject.guardian_id
-            or receipt.guardian_id != subject.guardian_id
-            or receipt.guardian_generation != subject.guardian_generation
-        ):
-            raise ConsentDenied("current_primary_guardian_consent_required")
-        if subject.profile_class.value in CHILD_CONSENT_CLASSES and (
-            receipt.guardian_id != subject.guardian_id
-            or receipt.guardian_generation != subject.guardian_generation
-        ):
-            raise ConsentDenied("current_primary_guardian_consent_required")
-
-    async def require_current_hmac_valid(
-        self,
-        household_id: UUID,
-        subject_id: UUID,
-        purpose: ConsentPurpose,
-        now: datetime,
-    ) -> ConsentReceipt:
-        async with self._uow_factory() as uow:
-            receipt = await self.require_current_in_uow(uow, subject_id, purpose, now)
-            await uow.rollback()
-        if receipt.household_id != household_id:
-            raise ConsentDenied("consent_household_mismatch")
-        return receipt
-
-    async def is_current(
-        self,
-        subject_id: UUID,
-        purpose: ConsentPurpose,
-        now: datetime,
-    ) -> bool:
-        try:
-            await self.require_current(subject_id, purpose, now)
-        except ConsentDenied:
-            return False
-        return True
-
-    async def verify_receipt(self, receipt: ConsentReceipt) -> ConsentReceipt:
-        fields = _subject_consent_receipt_fields(
-            household_id=receipt.household_id,
-            subject_id=receipt.subject_id,
-            purpose=receipt.purpose,
-            actor_id=receipt.actor_id,
-            guardian_id=receipt.guardian_id,
-            guardian_generation=receipt.guardian_generation,
-            granted=receipt.granted,
-            policy_version=receipt.policy_version,
-            disclosure_version=receipt.disclosure_version,
-            created_at=receipt.created_at,
-            expires_at=receipt.expires_at,
-        )
-        if not self._signer.verify_fields(
-            "subject_consent_receipt",
-            receipt.commitment_key_id,
-            fields,
-            receipt.receipt_hmac,
-        ):
-            raise ConsentDenied("consent_receipt_hmac_invalid")
-        if receipt.purpose is ConsentPurpose.WEB_SEARCH and (
-            receipt.actor_id != receipt.subject_id
-            or receipt.guardian_id is not None
-            or receipt.guardian_generation is not None
-        ):
-            raise ConsentDenied("web_search_adult_self_receipt_required")
-        if (
-            receipt.actor_id != receipt.subject_id
-            and receipt.guardian_id is None
-            and receipt.guardian_generation is None
-        ):
-            raise ConsentDenied("adult_self_consent_receipt_required")
-        if receipt.guardian_id is not None or receipt.guardian_generation is not None:
-            raise ConsentDenied("current_primary_guardian_receipt_state_required")
-        return receipt
-
     def _require_subject_authority(
*** End Patch
```

## Focused new non-native test proposal

Add this complete file as `tests/unit/identity/test_consent_read_service.py`. It uses existing in-memory repository fixtures and a real HMAC implementation; these are isolated unit checks, not native database/qualification evidence. The second test covers both direct-constructor behavior and the deliberately distinct temporal/authentication order without reimplementing the policy.

```python
from __future__ import annotations

from datetime import timedelta
from typing import cast
from uuid import uuid4

import pytest
from tuntun_core.domain.profile import ConsentPurpose, ConsentReceipt
from tuntun_core.services.identity.consent import (
    ConsentDenied,
    ConsentReadService,
    ConsentService,
    _subject_consent_receipt_fields,
)
from tuntun_core.services.identity.runtime import HmacReceiptSigner
from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWorkFactory


def test_consent_read_component_owns_the_shared_read_implementation(identity_env):
    signer = HmacReceiptSigner(bytes(range(32)), key_id="read-component-test-v1")
    reader = ConsentReadService(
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
        assert getattr(ConsentService, name) is getattr(ConsentReadService, name)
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
    reader = ConsentReadService(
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

## Exact existing regression coverage for ROOT

The following are source-identified existing tests, not an instruction to execute any unaccepted native fixture:

- Entire `tests/unit/identity/test_consent_current_assessment.py`, especially `test_corrupt_future_is_authenticated_but_legacy_order_is_preserved`, `test_future_latest_never_falls_back_to_older_current`, and `test_assessment_rejects_corrupt_or_wrong_scope_receipt`.
- Entire `tests/unit/identity/test_consent_latest_assessment.py`, especially `test_guardian_change_precedes_time_and_decision`, `test_latest_never_falls_back_to_older_current`, `test_noncurrent_receipts_are_authenticated`, `test_rejects_invalid_subject`, `test_rejects_invalid_receipt`, and `test_exact_request_types`.
- `tests/unit/identity/test_consent.py::test_guardian_can_grant_current_private_beta_child_trial_consent`; `test_private_beta_child_trial_is_denied_for_adults_before_receipt_lookup`; `test_private_beta_child_trial_current_receipt_requires_guardian_actor`; `test_private_beta_child_trial_requires_exact_current_guardian_before_receipt_lookup`.
- In that same unit module: `test_consent_public_current_helpers_preserve_household_and_boolean_denials`, `test_subject_receipt_hmac_cannot_cross_household_subject_or_purpose`, all three `test_public_verify_receipt_*` cases, `test_subject_consent_operations_require_current_active_profile_before_receipt_access`.
- Mutation regression anchors in that unit module: `test_consent_in_uow_methods_reject_cross_scope_uow_before_receipt_access`, `test_consent_grant_and_revoke_in_uow_use_active_transaction_scope`, `test_same_clock_same_purpose_receipts_are_strictly_ordered`, `test_subject_current_consent_pointer_tracks_first_grant`, `test_subject_current_consent_pointer_replaces_only_same_purpose_on_supersede_and_revoke`, and `test_subject_current_consent_pointer_rolls_back_with_receipt_insert`.
- Already accepted-route native consumers, only under ROOT's existing allowed harness: `tests/integration/storage/test_owner_consent_views.py::test_real_consent_fixture_authenticates_without_current_pointer`, the accepted owner-consent projection matrix, the already-migrated child-trial consent selections, and the persona coherence selections. Their current/latest and mutation consumers inherit precisely the moved methods.

The existing `test_family_consent_release_runtime.py` and `test_release_evidence_async_lifetime.py` remain lifecycle-obstructed under the previously documented constraints; listing their relevant observers here does not authorize running or migrating them. This extraction alone does not fix their production runtime, confer factory authority, change event-loop ownership, or justify a new installed/native lifetime.

ROOT should compare the relocated methods byte-for-byte with the original block, confirm all mutation bodies unchanged, then perform its own static and bounded regression verification. The new direct-reader test also rebinds the existing mutation service's signer to the real HMAC signer and restores it, proving the intended shared-field read behavior once executed. This proposal makes no passing-test claim.
