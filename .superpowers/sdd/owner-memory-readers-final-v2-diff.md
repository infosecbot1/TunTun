# owner-memory-readers incremental review final-v2

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/core/src/tuntun_core/adapters/sqlcipher/memory_projection.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/memory_projection.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/memory_projection.py
index d3de196..4d01d40 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/memory_projection.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/memory_projection.py
@@ -1,51 +1,56 @@
 from __future__ import annotations
 
 import json
 from collections.abc import Callable
 from dataclasses import dataclass
-from datetime import datetime
+from datetime import datetime, timedelta
 from typing import Literal, Protocol, cast
 from uuid import UUID
 
 from tuntun_contracts.base import Sensitivity
 from tuntun_contracts.memory import (
     MemoryAudience,
     MemoryKind,
     MemoryQuery,
     MemoryReadContext,
     MemoryRecord,
 )
 from tuntun_contracts.ports import ClockPort
 from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
 from tuntun_core.adapters.sqlcipher.child_memory_decisions import child_memory_record_authority
 from tuntun_core.adapters.sqlcipher.memory_repository import (
     _memory_content_from_json,
     _sensitivity_values_up_to,
 )
 from tuntun_core.domain.profile import ConsentPurpose, ConsentReceipt
-from tuntun_core.services.identity.consent import ConsentDenied
+from tuntun_core.services.identity.consent import ConsentCurrentAssessment, ConsentDenied
 from tuntun_core.services.memory.child_authority import (
     AuthenticatedChildMemoryRecordAuthority,
     MemoryChildAuthorityCommitments,
 )
 from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
 from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWork
 from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol
 
-MemoryProjectionPurpose = Literal["recall", "profile_export", "single_export"]
-_PURPOSES = frozenset({"recall", "profile_export", "single_export"})
+MemoryProjectionPurpose = Literal["recall", "profile_export", "single_export", "owner_browser"]
+MemoryVisibility = Literal["body", "opaque", "none"]
+_PURPOSES = frozenset({"recall", "profile_export", "single_export", "owner_browser"})
 _CHILDREN = frozenset({"k2", "n1"})
 _ADULTS = frozenset({"owner", "adult"})
 
 
 class ChildMemoryConsentVerifierPort(Protocol):
+    async def assess_current_in_uow(
+        self, uow: IdentityUnitOfWork, subject_id: UUID, purpose: ConsentPurpose, now: datetime
+    ) -> ConsentCurrentAssessment: ...
+
     async def require_current_in_uow(
         self, uow: IdentityUnitOfWork, subject_id: UUID, purpose: ConsentPurpose, now: datetime
     ) -> ConsentReceipt: ...
 
 
 @dataclass(frozen=True, slots=True)
 class MemoryReadMetadata:
     memory_id: UUID
     household_id: UUID
     subject_id: UUID
@@ -66,49 +71,219 @@ class MemoryReadMetadata:
             any(
                 type(value) is not UUID
                 for value in (
                     self.memory_id,
                     self.household_id,
                     self.subject_id,
                     self.approved_proposal_id,
                 )
             )
             or type(self.version) is not int
-            or self.version < 1
+            or not 1 <= self.version <= 2**53 - 1
             or type(self.kind) is not MemoryKind
             or type(self.audience) is not MemoryAudience
             or type(self.sensitivity) is not Sensitivity
             or type(self.source_receipt_ids) is not tuple
             or any(type(value) is not UUID for value in self.source_receipt_ids)
             or type(self.historically_child_bound) is not bool
             or (
                 self.child_authority is not None
                 and type(self.child_authority) is not AuthenticatedChildMemoryRecordAuthority
             )
         ):
             raise TypeError("memory metadata requires exact immutable values")
-        utc_storage(self.created_at)
-        utc_storage(self.updated_at)
+        _require_utc(self.created_at)
+        _require_utc(self.updated_at)
         if self.valid_until is not None:
-            utc_storage(self.valid_until)
+            _require_utc(self.valid_until)
+        if self.child_authority is not None:
+            AuthenticatedChildMemoryRecordAuthority.model_validate(
+                self.child_authority.model_dump(mode="python", warnings=False), strict=True
+            )
+            for value in (
+                self.child_authority.memory_version,
+                self.child_authority.proposal_version,
+                self.child_authority.guardian_generation,
+                self.child_authority.subject_authority_generation,
+            ):
+                _require_generation(value)
+
+
+def _require_utc(value: datetime) -> None:
+    if type(value) is not datetime or value.utcoffset() != timedelta(0):
+        raise ValueError("memory projection timestamps must be exact UTC datetimes")
+
+
+def _require_generation(value: int) -> None:
+    if type(value) is not int or not 1 <= value <= 2**53 - 1:
+        raise ValueError("memory authority generation invalid")
+
+
+@dataclass(frozen=True, slots=True)
+class MemoryConsentAssessment:
+    state: Literal["current", "blocked", "unavailable"]
+    reason: Literal[
+        "verified_child_authority",
+        "missing_child_authority",
+        "stale_child_binding",
+        "current_child_consent_required",
+        "invalid_child_audience",
+        "no_applicable_summary_source",
+        "not_visible",
+    ]
+    receipt_id: UUID | None
+    receipt_expires_at: datetime | None
+
+    def __post_init__(self) -> None:
+        reasons = {
+            "current": {"verified_child_authority"},
+            "blocked": {
+                "missing_child_authority",
+                "stale_child_binding",
+                "current_child_consent_required",
+                "invalid_child_audience",
+            },
+            "unavailable": {"no_applicable_summary_source", "not_visible"},
+        }
+        if (
+            type(self.state) is not str
+            or type(self.reason) is not str
+            or (self.state not in reasons or self.reason not in reasons[self.state])
+        ):
+            raise ValueError("memory consent assessment invalid")
+        if self.state == "current":
+            if type(self.receipt_id) is not UUID:
+                raise TypeError("current child consent requires exact receipt")
+            if self.receipt_expires_at is not None:
+                _require_utc(self.receipt_expires_at)
+        elif self.receipt_id is not None or self.receipt_expires_at is not None:
+            raise ValueError("non-current consent cannot carry receipt fields")
 
 
 @dataclass(frozen=True, slots=True)
 class MemoryProjectionAuthorization:
-    may_read_body: bool
+    visibility: MemoryVisibility
     metadata: MemoryReadMetadata
     context: MemoryReadContext
     purpose: MemoryProjectionPurpose
     checked_at: datetime
-    current_child_consent_receipt_id: UUID | None
+    consent: MemoryConsentAssessment
     current_subject_authority_generation: int
     current_guardian_generation: int | None
+    current_owner_generation: int | None
+    next_change_at: datetime | None
+
+    @property
+    def may_read_body(self) -> bool:
+        return self.visibility == "body"
+
+    @property
+    def current_child_consent_receipt_id(self) -> UUID | None:
+        return self.consent.receipt_id
+
+    def __post_init__(self) -> None:
+        if (
+            type(self.metadata) is not MemoryReadMetadata
+            or type(self.context) is not MemoryReadContext
+        ):
+            raise TypeError("memory authorization requires exact metadata and context")
+        self.metadata.__post_init__()
+        MemoryReadContext.model_validate(
+            self.context.model_dump(mode="python", warnings=False), strict=True
+        )
+        if type(self.consent) is not MemoryConsentAssessment:
+            raise TypeError("memory authorization requires exact consent assessment")
+        self.consent.__post_init__()
+        _require_utc(self.checked_at)
+        if (
+            type(self.purpose) is not str
+            or self.purpose not in _PURPOSES
+            or (
+                type(self.visibility) is not str
+                or self.visibility not in {"body", "opaque", "none"}
+            )
+        ):
+            raise ValueError("memory authorization purpose or visibility invalid")
+        if self.visibility == "opaque" and self.purpose != "owner_browser":
+            raise ValueError("opaque memory requires owner browser purpose")
+        if self.current_subject_authority_generation == 0 and self.visibility == "none":
+            if (
+                type(self.current_subject_authority_generation) is not int
+                or self.consent.reason != "not_visible"
+                or self.current_guardian_generation is not None
+            ):
+                raise ValueError("memory subject generation invalid")
+        else:
+            _require_generation(self.current_subject_authority_generation)
+        for generation in (self.current_guardian_generation, self.current_owner_generation):
+            if generation is not None:
+                _require_generation(generation)
+        if (
+            self.purpose == "owner_browser"
+            and self.visibility != "none"
+            and self.current_owner_generation is None
+        ):
+            raise ValueError("visible owner memory requires current owner generation")
+        if self.next_change_at is not None:
+            _require_utc(self.next_change_at)
+            if self.next_change_at <= self.checked_at:
+                raise ValueError("memory next change must be future")
+        if self.visibility != "none" and (
+            self.context.household_id != self.metadata.household_id
+            or self.metadata.created_at > self.checked_at
+            or self.metadata.updated_at > self.checked_at
+            or (
+                self.purpose != "owner_browser"
+                and self.metadata.valid_until is not None
+                and self.metadata.valid_until <= self.checked_at
+            )
+        ):
+            raise ValueError("visible memory scope or time invalid")
+        if self.consent.state == "current":
+            authority = self.metadata.child_authority
+            if (
+                authority is None
+                or authority.child_consent_receipt_id != self.consent.receipt_id
+                or authority.guardian_generation != self.current_guardian_generation
+                or authority.subject_authority_generation
+                != self.current_subject_authority_generation
+                or authority.memory_id != self.metadata.memory_id
+                or authority.memory_version != self.metadata.version
+                or authority.household_id != self.metadata.household_id
+                or authority.subject_id != self.metadata.subject_id
+                or authority.kind != self.metadata.kind.value
+                or authority.audience != self.metadata.audience.value
+                or authority.sensitivity != self.metadata.sensitivity
+                or authority.valid_until != self.metadata.valid_until
+                or authority.proposal_id != self.metadata.approved_proposal_id
+                or authority.source_receipt_ids != self.metadata.source_receipt_ids
+                or authority.approved_at != self.metadata.updated_at
+                or authority.approved_at > self.checked_at
+                or self.next_change_at != self.consent.receipt_expires_at
+                or (
+                    self.consent.receipt_expires_at is not None
+                    and self.consent.receipt_expires_at <= self.checked_at
+                )
+            ):
+                raise ValueError("current memory consent requires complete exact binding")
+        if self.visibility == "body" and (
+            self.consent.state == "blocked"
+            or self.consent.reason == "not_visible"
+            or (
+                (
+                    self.metadata.historically_child_bound
+                    or self.metadata.child_authority is not None
+                )
+                and self.consent.state != "current"
+            )
+        ):
+            raise ValueError("body memory requires complete authority")
 
 
 def current_memory_owner_generation(
     tx: UnitOfWorkProtocol, household_id: UUID, actor_id: UUID
 ) -> int | None:
     row = (
         tx.exec_driver_sql(
             "SELECT o.owner_generation,s.authority_generation,s.active,"
             "s.revoked_at,s.profile_class "
             "FROM current_owner_authority o JOIN subjects s "
@@ -197,22 +372,41 @@ def _metadata_from_json(snapshot: str) -> MemoryReadMetadata:
 def _profile_json(tx: UnitOfWorkProtocol, household_id: UUID, subject_id: UUID) -> str | None:
     row = (
         tx.exec_driver_sql(
             "SELECT id,household_id,profile_class,guardian_id,guardian_generation,"
             "authority_generation,active,revoked_at FROM subjects WHERE household_id=? AND id=?",
             (str(household_id), str(subject_id)),
         )
         .mappings()
         .first()
     )
-    if row is None or row["active"] != 1 or row["revoked_at"] is not None:
+    if row is None:
+        return None
+    if type(row["active"]) is not int or row["active"] not in {0, 1}:
+        raise ValueError("memory profile active state corrupt")
+    if row["active"] != 1 or row["revoked_at"] is not None:
         return None
+    # These scalar fields carry the same persisted-profile shape as Profile;
+    # reading authority must not need the encrypted label/persona projection.
+    profile_class = row["profile_class"]
+    if type(profile_class) is not str or profile_class not in _ADULTS | _CHILDREN:
+        raise ValueError("memory profile class corrupt")
+    _require_generation(row["authority_generation"])
+    guardian_id, guardian_generation = row["guardian_id"], row["guardian_generation"]
+    if profile_class in _CHILDREN:
+        _require_generation(guardian_generation)
+        if type(guardian_id) is not str or str(UUID(guardian_id)) != guardian_id:
+            raise ValueError("memory child guardian corrupt")
+    elif (
+        guardian_id is not None or type(guardian_generation) is not int or guardian_generation != 0
+    ):
+        raise ValueError("memory adult guardian shape corrupt")
     return json.dumps(dict(row))
 
 
 class MemoryProjectionReader:
     """Shared metadata-first SQL boundary; authorizations are expected snapshots only."""
 
     def __init__(
         self,
         uow_factory: AsyncUnitOfWorkFactory,
         clock: ClockPort,
@@ -244,136 +438,218 @@ class MemoryProjectionReader:
         self,
         uow: IdentityUnitOfWork,
         metadata: MemoryReadMetadata,
         context: MemoryReadContext,
         *,
         purpose: MemoryProjectionPurpose,
         now: datetime,
     ) -> MemoryProjectionAuthorization:
         if type(metadata) is not MemoryReadMetadata or type(context) is not MemoryReadContext:
             raise TypeError("memory metadata authorization requires exact values")
-        MemoryReadContext.model_validate(context.model_dump(mode="python"), strict=True)
-        utc_storage(now)
-        if purpose not in _PURPOSES:
+        metadata.__post_init__()
+        MemoryReadContext.model_validate(
+            context.model_dump(mode="python", warnings=False), strict=True
+        )
+        _require_utc(now)
+        if type(purpose) is not str or purpose not in _PURPOSES:
             raise ValueError("memory projection purpose invalid")
-        receipt_id: UUID | None = None
         generation = 0
         guardian_generation: int | None = None
+        owner_generation: int | None = None
+        consent = MemoryConsentAssessment("unavailable", "not_visible", None, None)
+        visible = False
+        boundaries = [date for date in (metadata.created_at, metadata.updated_at) if date > now]
+
+        def blocked(
+            reason: Literal[
+                "missing_child_authority",
+                "stale_child_binding",
+                "current_child_consent_required",
+                "invalid_child_audience",
+            ],
+        ) -> MemoryProjectionAuthorization:
+            nonlocal consent
+            consent = MemoryConsentAssessment("blocked", reason, None, None)
+            return result(False)
 
         def result(allowed: bool) -> MemoryProjectionAuthorization:
             return MemoryProjectionAuthorization(
-                allowed,
+                "body"
+                if allowed
+                else "opaque"
+                if visible and purpose == "owner_browser"
+                else "none",
                 metadata,
                 context,
                 purpose,
                 now,
-                receipt_id,
+                consent,
                 generation,
                 guardian_generation,
+                owner_generation,
+                min(boundaries) if boundaries else None,
             )
 
         if metadata.household_id != context.household_id:
             return result(False)
         current = await self.load_metadata_in_uow(uow, metadata.memory_id)
         if current != metadata:
             return result(False)
+        if purpose == "owner_browser":
+            owner_generation = await uow.run_sync(
+                lambda tx: current_memory_owner_generation(
+                    tx, context.household_id, context.actor_subject_id
+                )
+            )
+            if owner_generation is None:
+                return result(False)
         if (
             metadata.created_at > now
             or metadata.updated_at > now
-            or (metadata.valid_until is not None and metadata.valid_until <= now)
+            or (
+                purpose != "owner_browser"
+                and metadata.valid_until is not None
+                and metadata.valid_until <= now
+            )
         ):
             return result(False)
         actor_json, target_json = await uow.run_sync(
             lambda tx: (
                 _profile_json(tx, context.household_id, context.actor_subject_id),
                 _profile_json(tx, metadata.household_id, metadata.subject_id),
             )
         )
         if actor_json is None or target_json is None:
             return result(False)
         actor, target = json.loads(actor_json), json.loads(target_json)
         generation = target["authority_generation"]
-        if type(generation) is not int or generation < 1:
-            raise ValueError("memory subject authority corrupt")
+        _require_generation(generation)
         actor_class, target_class = actor["profile_class"], target["profile_class"]
         if actor_class not in _ADULTS | _CHILDREN:
             return result(False)
         signed = metadata.child_authority
         is_child = (
             target_class in _CHILDREN or metadata.historically_child_bound or signed is not None
         )
+        if is_child and metadata.kind is MemoryKind.WORKING:
+            return result(False)
+        visible = True
+        consent = MemoryConsentAssessment("unavailable", "no_applicable_summary_source", None, None)
         if is_child:
             if signed is None:
-                return result(False)
+                return blocked(
+                    "missing_child_authority"
+                    if metadata.audience
+                    in {MemoryAudience.GUARDIAN_CHILD, MemoryAudience.HOUSEHOLD_ALL}
+                    else "invalid_child_audience"
+                )
             if self._child_authority_commitments is None:
                 raise PermissionError("child memory record verifier unavailable")
             authority = self._child_authority_commitments.require_record(signed)
             if (
                 authority.memory_id != metadata.memory_id
                 or authority.memory_version != metadata.version
                 or authority.household_id != metadata.household_id
                 or authority.subject_id != metadata.subject_id
                 or authority.kind != metadata.kind.value
                 or authority.audience != metadata.audience.value
                 or authority.sensitivity != metadata.sensitivity
                 or authority.valid_until != metadata.valid_until
                 or authority.proposal_id != metadata.approved_proposal_id
                 or authority.source_receipt_ids != metadata.source_receipt_ids
                 or authority.approved_at != metadata.updated_at
             ):
                 raise PermissionError("child memory record metadata integrity failure")
             guardian_generation = target["guardian_generation"]
+            if target_class not in _CHILDREN:
+                guardian_generation = None
+                return blocked("stale_child_binding")
+            if guardian_generation is not None:
+                _require_generation(guardian_generation)
             if (
                 target_class not in _CHILDREN
                 or authority.approved_at > now
                 or generation != authority.subject_authority_generation
                 or target["guardian_id"] != str(authority.guardian_id)
                 or guardian_generation != authority.guardian_generation
             ):
-                return result(False)
+                return blocked("stale_child_binding")
             guardian_json = await uow.run_sync(
                 lambda tx: _profile_json(tx, metadata.household_id, authority.guardian_id)
             )
             if guardian_json is None or json.loads(guardian_json)["profile_class"] not in _ADULTS:
-                return result(False)
+                return blocked("stale_child_binding")
             if self._child_memory_consents is None:
                 raise PermissionError("child memory consent verifier unavailable")
-            try:
-                receipt = await self._child_memory_consents.require_current_in_uow(
+            if purpose == "owner_browser":
+                assess = getattr(self._child_memory_consents, "assess_current_in_uow", None)
+                if not callable(assess):
+                    raise PermissionError("child memory consent assessment verifier unavailable")
+                assessment = await self._child_memory_consents.assess_current_in_uow(
                     uow, metadata.subject_id, ConsentPurpose.CHILD_DURABLE_MEMORY, now
                 )
-            except ConsentDenied as error:
-                if str(error) in {
-                    "current_consent_required",
-                    "current_primary_guardian_consent_required",
-                }:
-                    return result(False)
-                raise
+                if type(assessment) is not ConsentCurrentAssessment:
+                    raise TypeError("child memory consent verifier returned invalid assessment")
+                assessment.__post_init__()
+                if assessment.next_change_at is not None:
+                    if assessment.next_change_at <= now:
+                        raise ValueError("child consent assessment boundary invalid")
+                    boundaries.append(assessment.next_change_at)
+                if assessment.current_receipt is None:
+                    return blocked("current_child_consent_required")
+                receipt = assessment.current_receipt
+            else:
+                try:
+                    receipt = await self._child_memory_consents.require_current_in_uow(
+                        uow, metadata.subject_id, ConsentPurpose.CHILD_DURABLE_MEMORY, now
+                    )
+                except ConsentDenied as error:
+                    if str(error) in {
+                        "current_consent_required",
+                        "current_primary_guardian_consent_required",
+                    }:
+                        return blocked("current_child_consent_required")
+                    raise
             if type(receipt) is not ConsentReceipt:
                 raise TypeError("child memory consent verifier returned invalid receipt")
-            receipt_id = receipt.id
+            ConsentReceipt.model_validate(receipt.model_dump(mode="python"), strict=True)
+            _require_utc(receipt.created_at)
+            if receipt.expires_at is not None:
+                _require_utc(receipt.expires_at)
             if (
-                receipt_id != authority.child_consent_receipt_id
+                receipt.purpose is not ConsentPurpose.CHILD_DURABLE_MEMORY
+                or not receipt.granted
+                or receipt.created_at > now
+                or (receipt.expires_at is not None and receipt.expires_at <= now)
+            ):
+                raise ValueError("child memory verifier returned non-current receipt")
+            if (
+                receipt.id != authority.child_consent_receipt_id
                 or receipt.household_id != metadata.household_id
                 or receipt.subject_id != metadata.subject_id
                 or receipt.guardian_id != authority.guardian_id
                 or receipt.actor_id != authority.guardian_id
                 or receipt.guardian_generation != authority.guardian_generation
             ):
-                return result(False)
+                return blocked("stale_child_binding")
+            consent = MemoryConsentAssessment(
+                "current", "verified_child_authority", receipt.id, receipt.expires_at
+            )
+            if receipt.expires_at is not None:
+                boundaries.append(receipt.expires_at)
         if metadata.kind is MemoryKind.POLICY:
-            owner = await uow.run_sync(
+            owner_generation = await uow.run_sync(
                 lambda tx: current_memory_owner_generation(
                     tx, context.household_id, context.actor_subject_id
                 )
             )
-            return result(owner is not None)
+            return result(owner_generation is not None)
         same_subject = context.actor_subject_id == metadata.subject_id
         if actor_class in _CHILDREN and not same_subject:
             return result(False)
         if is_child:
             if metadata.audience is MemoryAudience.GUARDIAN_CHILD:
                 return result(
                     same_subject or str(context.actor_subject_id) == target["guardian_id"]
                 )
             return result(metadata.audience is MemoryAudience.HOUSEHOLD_ALL)
         if metadata.audience is MemoryAudience.SUBJECT_PRIVATE:
@@ -385,56 +661,59 @@ class MemoryProjectionReader:
 
     async def read_authorized_body_in_uow(
         self,
         uow: IdentityUnitOfWork,
         authorization: MemoryProjectionAuthorization,
         *,
         now: datetime,
     ) -> MemoryRecord | None:
         if type(authorization) is not MemoryProjectionAuthorization:
             raise TypeError("memory body requires exact authorization snapshot")
+        authorization.__post_init__()
         current = await self.authorize_metadata_in_uow(
             uow,
             authorization.metadata,
             authorization.context,
             purpose=authorization.purpose,
             now=now,
         )
         if not current.may_read_body:
             return None
         metadata = current.metadata
 
         def body_in_tx(tx: UnitOfWorkProtocol) -> str | None:
             row = (
                 tx.exec_driver_sql(
                     "SELECT content_json FROM memory_records WHERE memory_id=? AND version=? "
                     "AND household_id=? AND subject_id=? AND kind=? AND audience=? AND "
                     "sensitivity=? "
                     "AND valid_until IS ? AND updated_at=? AND created_at=? "
                     "AND approved_proposal_id=? AND json(source_receipt_ids_json)=? "
-                    "AND deleted_at IS NULL AND (valid_until IS NULL OR valid_until>?)",
+                    "AND deleted_at IS NULL "
+                    "AND (?='owner_browser' OR valid_until IS NULL OR valid_until>?)",
                     (
                         str(metadata.memory_id),
                         metadata.version,
                         str(metadata.household_id),
                         str(metadata.subject_id),
                         metadata.kind.value,
                         metadata.audience.value,
                         metadata.sensitivity.value,
                         None if metadata.valid_until is None else utc_storage(metadata.valid_until),
                         utc_storage(metadata.updated_at),
                         utc_storage(metadata.created_at),
                         str(metadata.approved_proposal_id),
                         json.dumps(
                             [str(value) for value in metadata.source_receipt_ids],
                             separators=(",", ":"),
                         ),
+                        current.purpose,
                         utc_storage(now),
                     ),
                 )
                 .mappings()
                 .first()
             )
             if row is None:
                 return None
             value = row["content_json"]
             if type(value) is not str:

## apps/core/src/tuntun_core/services/identity/consent.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/apps/core/src/tuntun_core/services/identity/consent.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/identity/consent.py
index 19a0da5..83a00f4 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/apps/core/src/tuntun_core/services/identity/consent.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/identity/consent.py
@@ -1,14 +1,15 @@
 from __future__ import annotations
 
 from collections.abc import Awaitable, Callable, Mapping
 from contextlib import AbstractAsyncContextManager
+from dataclasses import dataclass
 from datetime import datetime, timedelta
 from typing import Literal, Protocol, TypeVar, cast
 from uuid import UUID, uuid4
 
 from tuntun_contracts.audit import AuditDraft
 from tuntun_contracts.policy import AuthContext
 from tuntun_core.domain.profile import (
     ConsentPurpose,
     ConsentReceipt,
     CreateProfile,
@@ -52,20 +53,74 @@ CommandT = TypeVar(
     GrantConsent,
     RevokeConsent,
 )
 ResultT = TypeVar("ResultT", Profile, ConsentReceipt)
 
 
 class ConsentDenied(RuntimeError):
     pass
 
 
+def _require_utc(value: datetime) -> None:
+    if type(value) is not datetime or value.utcoffset() != timedelta(0):
+        raise ValueError("consent assessment timestamps must be exact UTC datetimes")
+
+
+def _validate_receipt(receipt: ConsentReceipt) -> None:
+    if type(receipt) is not ConsentReceipt:
+        raise TypeError("exact consent receipt required")
+    ConsentReceipt.model_validate(receipt.model_dump(mode="python", warnings=False), strict=True)
+    _require_utc(receipt.created_at)
+    if receipt.expires_at is not None:
+        _require_utc(receipt.expires_at)
+    if receipt.guardian_generation is not None and (
+        type(receipt.guardian_generation) is not int
+        or not 1 <= receipt.guardian_generation <= 2**53 - 1
+    ):
+        raise ValueError("consent guardian generation invalid")
+
+
+@dataclass(frozen=True, slots=True)
+class ConsentCurrentAssessment:
+    current_receipt: ConsentReceipt | None
+    denial_reason: (
+        Literal["current_consent_required", "current_primary_guardian_consent_required"] | None
+    )
+    next_change_at: datetime | None
+
+    def __post_init__(self) -> None:
+        if self.next_change_at is not None:
+            _require_utc(self.next_change_at)
+        if self.current_receipt is not None:
+            _validate_receipt(self.current_receipt)
+            if (
+                self.denial_reason is not None
+                or not self.current_receipt.granted
+                or self.next_change_at != self.current_receipt.expires_at
+                or (
+                    self.current_receipt.expires_at is not None
+                    and self.current_receipt.expires_at <= self.current_receipt.created_at
+                )
+            ):
+                raise ValueError("current consent assessment invalid")
+        elif type(self.denial_reason) is not str or self.denial_reason not in {
+            "current_consent_required",
+            "current_primary_guardian_consent_required",
+        }:
+            raise ValueError("consent assessment requires documented denial")
+        elif (
+            self.denial_reason == "current_primary_guardian_consent_required"
+            and self.next_change_at is not None
+        ):
+            raise ValueError("fixed guardian denial cannot have time boundary")
+
+
 class ClockPort(Protocol):
     def now(self) -> datetime: ...
 
 
 class MutationScopePort(Protocol):
     def require_active_uow(self) -> IdentityUnitOfWork: ...
 
     def open(self) -> AbstractAsyncContextManager[IdentityUnitOfWork]: ...
 
 
@@ -378,59 +433,115 @@ class ConsentService:
         return receipt
 
     async def require_current_in_uow(
         self,
         uow: IdentityUnitOfWork,
         subject_id: UUID,
         purpose: ConsentPurpose,
         now: datetime,
     ) -> ConsentReceipt:
         subject = await uow.profiles.get(subject_id)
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
+    @staticmethod
+    def _require_current_subject(subject: Profile, purpose: ConsentPurpose) -> None:
         if not subject.active or subject.revoked_at is not None:
             raise ConsentDenied("current_active_subject_required")
         if (
             purpose is ConsentPurpose.WEB_SEARCH
             and subject.profile_class.value not in ADULT_CONSENT_CLASSES
         ):
             raise ConsentDenied("web_search_adult_self_consent_required")
         if (
             purpose is ConsentPurpose.CHILD_DURABLE_MEMORY
             and subject.profile_class.value not in CHILD_CONSENT_CLASSES
         ):
             raise ConsentDenied("child_durable_memory_guardian_consent_required")
         if (
             purpose is ConsentPurpose.PRIVATE_BETA_CHILD_TRIAL
             and subject.profile_class.value not in CHILD_CONSENT_CLASSES
         ):
             raise ConsentDenied("private_beta_child_trial_guardian_consent_required")
-        receipt = await uow.consent_receipts.latest(subject_id, purpose)
-        if (
-            receipt is None
-            or not receipt.granted
-            or receipt.created_at > now
-            or (receipt.expires_at is not None and receipt.expires_at <= now)
-        ):
-            raise ConsentDenied("current_consent_required")
+
+    def _require_receipt_authority(
+        self, subject: Profile, purpose: ConsentPurpose, receipt: ConsentReceipt
+    ) -> None:
         fields = _subject_consent_receipt_fields(
             household_id=subject.household_id,
             subject_id=subject.id,
             purpose=purpose,
             actor_id=receipt.actor_id,
             guardian_id=receipt.guardian_id,
             guardian_generation=receipt.guardian_generation,
             granted=receipt.granted,
             policy_version=receipt.policy_version,
             disclosure_version=receipt.disclosure_version,
             created_at=receipt.created_at,
             expires_at=receipt.expires_at,
         )
-        if receipt.household_id != subject.household_id or not self._signer.verify_fields(
+        if (
+            receipt.household_id != subject.household_id
+            or receipt.subject_id != subject.id
+            or receipt.purpose is not purpose
+        ) or not self._signer.verify_fields(
             "subject_consent_receipt",
             receipt.commitment_key_id,
             fields,
             receipt.receipt_hmac,
         ):
             raise ConsentDenied("consent_receipt_hmac_invalid")
         if subject.profile_class.value in ADULT_CONSENT_CLASSES and (
             receipt.actor_id != subject.id
             or receipt.guardian_id is not None
             or receipt.guardian_generation is not None
@@ -451,21 +562,20 @@ class ConsentService:
             receipt.actor_id != subject.guardian_id
             or receipt.guardian_id != subject.guardian_id
             or receipt.guardian_generation != subject.guardian_generation
         ):
             raise ConsentDenied("current_primary_guardian_consent_required")
         if subject.profile_class.value in CHILD_CONSENT_CLASSES and (
             receipt.guardian_id != subject.guardian_id
             or receipt.guardian_generation != subject.guardian_generation
         ):
             raise ConsentDenied("current_primary_guardian_consent_required")
-        return receipt
 
     async def require_current_hmac_valid(
         self,
         household_id: UUID,
         subject_id: UUID,
         purpose: ConsentPurpose,
         now: datetime,
     ) -> ConsentReceipt:
         async with self._uow_factory() as uow:
             receipt = await self.require_current_in_uow(uow, subject_id, purpose, now)

## apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_tokens.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_tokens.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_tokens.py
index e69de29..20ec369 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_tokens.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_tokens.py
@@ -0,0 +1,466 @@
+from __future__ import annotations
+
+import base64
+import binascii
+import os
+import re
+from dataclasses import dataclass
+from datetime import datetime
+from uuid import UUID
+
+from cryptography.exceptions import InvalidTag
+from cryptography.hazmat.primitives import hashes, hmac
+from cryptography.hazmat.primitives.ciphers.aead import AESGCM
+from cryptography.hazmat.primitives.kdf.hkdf import HKDF
+from tuntun_contracts.base import canonical_mapping_bytes
+from tuntun_contracts.policy import AdminSessionPrincipal
+from tuntun_core.api.identity_memory_dtos import MemoryFilter
+from tuntun_core.api.owner_auth import OwnerRequestContext
+from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
+
+_NONCE_BYTES = 12
+_HANDLE_PAYLOAD_BYTES = 41
+_HANDLE_TOKEN_BYTES = 69
+_HANDLE_ENCODED_CHARACTERS = 111
+_HANDLE_PREFIX = "memh_v1_"
+_CURSOR_PAYLOAD_BYTES = 44
+_CURSOR_TOKEN_BYTES = 72
+_CURSOR_TOKEN_CHARACTERS = 96
+_VERSION = b"\x01"
+_MAX_VERSION = 2**53 - 1
+_SOURCE_KEY_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{7,127}$", re.ASCII)
+_HANDLE_TOKEN = re.compile(r"^[A-Z2-7]{111}$", re.ASCII)
+_CURSOR_TOKEN = re.compile(r"^[A-Za-z0-9_-]{96}$", re.ASCII)
+_HKDF_SALT = b"TunTun/owner-memory/key-split/v1"
+_HANDLE_HKDF_INFO = b"TunTun/owner-memory-handle-aead"
+_CURSOR_HKDF_INFO = b"TunTun/owner-memory-cursor-aead"
+_PROFILE_REF_HKDF_INFO = b"TunTun/owner-memory-profile-ref-hmac"
+_PARTICIPANT_REF_HKDF_INFO = b"TunTun/owner-memory-participant-ref-hmac"
+_HANDLE_PURPOSE = "owner.memory.detail.handle.v1"
+_CURSOR_PURPOSE = "owner.memory-list.cursor.v1"
+_PROFILE_REF_PURPOSE = "owner.memory.content.profile-ref.v1"
+_PARTICIPANT_REF_PURPOSE = "owner.memory.content.participant-ref.v1"
+_PROFILE_REF_PREFIX = "profh_v1_"
+_PARTICIPANT_REF_PREFIX = "parth_v1_"
+_ORDER = "created_at,memory_id:asc:v1"
+_FAILURE = "owner_memory_token_invalid"
+
+
+@dataclass(frozen=True, slots=True)
+class MemoryHandleTarget:
+    memory_id: UUID
+    subject_id: UUID
+    version: int
+
+    def __post_init__(self) -> None:
+        _validate_target(self)
+
+
+@dataclass(frozen=True, slots=True)
+class MemoryPageBoundary:
+    created_at: datetime
+    memory_id: UUID
+
+    def __post_init__(self) -> None:
+        _validate_boundary(self)
+
+
+class OwnerMemoryTokenCipher:
+    """Session-scoped opaque locators, cursors, and non-resolving references."""
+
+    __slots__ = (
+        "_cursor_aead",
+        "_handle_aead",
+        "_household_id",
+        "_participant_ref_key",
+        "_profile_ref_key",
+        "_source_key_id",
+    )
+
+    def __init__(
+        self,
+        source_root: bytes,
+        *,
+        source_key_id: str,
+        household_id: UUID,
+    ) -> None:
+        if type(source_root) is not bytes or len(source_root) != 32:
+            raise ValueError("owner memory token source root must be exact 32 bytes")
+        if type(source_key_id) is not str or _SOURCE_KEY_ID.fullmatch(source_key_id) is None:
+            raise ValueError("owner memory token source key id is invalid")
+        if type(household_id) is not UUID:
+            raise TypeError("owner memory token household id must be an exact UUID")
+        self._handle_aead = AESGCM(_derive_key(source_root, _HANDLE_HKDF_INFO))
+        self._cursor_aead = AESGCM(_derive_key(source_root, _CURSOR_HKDF_INFO))
+        self._profile_ref_key = _derive_key(source_root, _PROFILE_REF_HKDF_INFO)
+        self._participant_ref_key = _derive_key(source_root, _PARTICIPANT_REF_HKDF_INFO)
+        self._source_key_id = source_key_id
+        self._household_id = household_id
+
+    def seal_memory(
+        self,
+        context: OwnerRequestContext,
+        target: MemoryHandleTarget,
+    ) -> str:
+        principal, lan_origin_generation = self._validated_context(context)
+        _validate_target(target)
+        plaintext = (
+            _VERSION
+            + target.memory_id.bytes
+            + target.subject_id.bytes
+            + target.version.to_bytes(8, "big")
+        )
+        if len(plaintext) != _HANDLE_PAYLOAD_BYTES:
+            raise ValueError("owner memory handle payload length is invalid")
+        nonce = os.urandom(_NONCE_BYTES)
+        encrypted = self._handle_aead.encrypt(
+            nonce,
+            plaintext,
+            self._common_aad(
+                principal,
+                lan_origin_generation=lan_origin_generation,
+                purpose=_HANDLE_PURPOSE,
+            ),
+        )
+        encoded = base64.b32encode(nonce + encrypted).rstrip(b"=").decode("ascii")
+        return _HANDLE_PREFIX + encoded
+
+    def open_memory(
+        self,
+        context: OwnerRequestContext,
+        handle: str,
+    ) -> MemoryHandleTarget:
+        try:
+            principal, lan_origin_generation = self._validated_context(context)
+            raw = _decode_handle(handle)
+            plaintext = self._handle_aead.decrypt(
+                raw[:_NONCE_BYTES],
+                raw[_NONCE_BYTES:],
+                self._common_aad(
+                    principal,
+                    lan_origin_generation=lan_origin_generation,
+                    purpose=_HANDLE_PURPOSE,
+                ),
+            )
+            if len(plaintext) != _HANDLE_PAYLOAD_BYTES or plaintext[:1] != _VERSION:
+                raise ValueError("owner memory handle payload is invalid")
+            target = MemoryHandleTarget(
+                memory_id=UUID(bytes=plaintext[1:17]),
+                subject_id=UUID(bytes=plaintext[17:33]),
+                version=int.from_bytes(plaintext[33:41], "big"),
+            )
+            _validate_target(target)
+            return target
+        except (InvalidTag, TypeError, ValueError) as exc:
+            raise PermissionError(_FAILURE) from exc
+
+    def seal_cursor(
+        self,
+        context: OwnerRequestContext,
+        filters: MemoryFilter,
+        boundary: MemoryPageBoundary,
+    ) -> str:
+        principal, lan_origin_generation = self._validated_context(context)
+        validated_filters = _validate_filters(filters)
+        _validate_boundary(boundary)
+        created_at = utc_storage(boundary.created_at).encode("ascii")
+        if len(created_at) != 27:
+            raise ValueError("owner memory cursor boundary time length is invalid")
+        plaintext = _VERSION + created_at + boundary.memory_id.bytes
+        if len(plaintext) != _CURSOR_PAYLOAD_BYTES:
+            raise ValueError("owner memory cursor payload length is invalid")
+        nonce = os.urandom(_NONCE_BYTES)
+        encrypted = self._cursor_aead.encrypt(
+            nonce,
+            plaintext,
+            self._cursor_aad(
+                principal,
+                lan_origin_generation=lan_origin_generation,
+                filters=validated_filters,
+            ),
+        )
+        return base64.urlsafe_b64encode(nonce + encrypted).rstrip(b"=").decode("ascii")
+
+    def open_cursor(
+        self,
+        context: OwnerRequestContext,
+        filters: MemoryFilter,
+        cursor: str,
+    ) -> MemoryPageBoundary:
+        try:
+            principal, lan_origin_generation = self._validated_context(context)
+            validated_filters = _validate_filters(filters)
+            raw = _decode_cursor(cursor)
+            plaintext = self._cursor_aead.decrypt(
+                raw[:_NONCE_BYTES],
+                raw[_NONCE_BYTES:],
+                self._cursor_aad(
+                    principal,
+                    lan_origin_generation=lan_origin_generation,
+                    filters=validated_filters,
+                ),
+            )
+            if len(plaintext) != _CURSOR_PAYLOAD_BYTES or plaintext[:1] != _VERSION:
+                raise ValueError("owner memory cursor payload is invalid")
+            created_text = plaintext[1:28]
+            if len(created_text) != 27:
+                raise ValueError("owner memory cursor boundary time length is invalid")
+            created_at = parse_utc_storage(created_text.decode("ascii"))
+            return MemoryPageBoundary(
+                created_at=created_at,
+                memory_id=UUID(bytes=plaintext[28:44]),
+            )
+        except (InvalidTag, TypeError, UnicodeDecodeError, ValueError) as exc:
+            raise PermissionError(_FAILURE) from exc
+
+    def profile_ref(
+        self,
+        context: OwnerRequestContext,
+        parent: MemoryHandleTarget,
+        profile_id: UUID,
+    ) -> str:
+        return self._reference(
+            context,
+            parent,
+            profile_id,
+            key=self._profile_ref_key,
+            prefix=_PROFILE_REF_PREFIX,
+            purpose=_PROFILE_REF_PURPOSE,
+        )
+
+    def participant_ref(
+        self,
+        context: OwnerRequestContext,
+        parent: MemoryHandleTarget,
+        participant_id: UUID,
+    ) -> str:
+        return self._reference(
+            context,
+            parent,
+            participant_id,
+            key=self._participant_ref_key,
+            prefix=_PARTICIPANT_REF_PREFIX,
+            purpose=_PARTICIPANT_REF_PURPOSE,
+        )
+
+    def _reference(
+        self,
+        context: OwnerRequestContext,
+        parent: MemoryHandleTarget,
+        referenced_id: UUID,
+        *,
+        key: bytes,
+        prefix: str,
+        purpose: str,
+    ) -> str:
+        principal, lan_origin_generation = self._validated_context(context)
+        _validate_target(parent)
+        if type(referenced_id) is not UUID:
+            raise TypeError("owner memory reference id must be an exact UUID")
+        payload = canonical_mapping_bytes(
+            self._common_scope(
+                principal,
+                lan_origin_generation=lan_origin_generation,
+                purpose=purpose,
+            )
+            | {
+                "memory_id": str(parent.memory_id),
+                "memory_subject_id": str(parent.subject_id),
+                "memory_version": parent.version,
+                "referenced_id": str(referenced_id),
+            }
+        )
+        digest = hmac.HMAC(key, hashes.SHA256())
+        digest.update(payload)
+        return prefix + digest.finalize().hex()
+
+    def _validated_context(
+        self,
+        context: OwnerRequestContext,
+    ) -> tuple[AdminSessionPrincipal, None]:
+        if type(context) is not OwnerRequestContext:
+            raise TypeError("owner memory token context must be exact")
+        try:
+            context_principal = context.principal
+            lan_origin_generation = context.lan_origin_generation
+        except AttributeError as exc:
+            raise TypeError("owner memory token context is invalid") from exc
+        if type(context_principal) is not AdminSessionPrincipal:
+            raise TypeError("owner memory token principal must be exact")
+        principal = AdminSessionPrincipal.model_validate(
+            dict(context_principal.__dict__),
+            strict=True,
+        )
+        if principal.access_mode != "loopback" or lan_origin_generation is not None:
+            raise ValueError("owner memory token context is invalid")
+        if principal.household_id != self._household_id:
+            raise ValueError("owner memory token household is invalid")
+        return principal, lan_origin_generation
+
+    def _common_scope(
+        self,
+        principal: AdminSessionPrincipal,
+        *,
+        lan_origin_generation: None,
+        purpose: str,
+    ) -> dict[str, object]:
+        return {
+            "absolute_expires_at": _normalized_time(principal.absolute_expires_at),
+            "access_mode": principal.access_mode,
+            "admin_session_id": str(principal.admin_session_id),
+            "authenticated_at": _normalized_time(principal.authenticated_at),
+            "household_id": str(principal.household_id),
+            "lan_origin_generation": lan_origin_generation,
+            "owner_generation": principal.owner_generation,
+            "profile_version": principal.profile_version,
+            "purpose": purpose,
+            "session_version": principal.session_version,
+            "source_key_id": self._source_key_id,
+            "subject_id": str(principal.subject_id),
+        }
+
+    def _common_aad(
+        self,
+        principal: AdminSessionPrincipal,
+        *,
+        lan_origin_generation: None,
+        purpose: str,
+    ) -> bytes:
+        return canonical_mapping_bytes(
+            self._common_scope(
+                principal,
+                lan_origin_generation=lan_origin_generation,
+                purpose=purpose,
+            )
+        )
+
+    def _cursor_aad(
+        self,
+        principal: AdminSessionPrincipal,
+        *,
+        lan_origin_generation: None,
+        filters: MemoryFilter,
+    ) -> bytes:
+        return canonical_mapping_bytes(
+            self._common_scope(
+                principal,
+                lan_origin_generation=lan_origin_generation,
+                purpose=_CURSOR_PURPOSE,
+            )
+            | {
+                "consent_health": sorted(filters.consent_health),
+                "created_after": _optional_normalized_time(filters.created_after),
+                "created_before": _optional_normalized_time(filters.created_before),
+                "expires_before": _optional_normalized_time(filters.expires_before),
+                "kinds": sorted(filters.kinds),
+                "limit": filters.limit,
+                "order": _ORDER,
+                "profile_id": (None if filters.profile_id is None else str(filters.profile_id)),
+                "review_before": _optional_normalized_time(filters.review_before),
+                "sensitivity_bands": sorted(filters.sensitivity_bands),
+                "states": sorted(filters.states),
+            }
+        )
+
+
+def _derive_key(source_root: bytes, info: bytes) -> bytes:
+    return HKDF(
+        algorithm=hashes.SHA256(),
+        length=32,
+        salt=_HKDF_SALT,
+        info=info,
+    ).derive(source_root)
+
+
+def _validate_target(target: MemoryHandleTarget) -> None:
+    if type(target) is not MemoryHandleTarget:
+        raise TypeError("owner memory handle target must be exact")
+    if type(target.memory_id) is not UUID:
+        raise TypeError("owner memory handle memory id must be an exact UUID")
+    if type(target.subject_id) is not UUID:
+        raise TypeError("owner memory handle subject id must be an exact UUID")
+    if type(target.version) is not int:
+        raise TypeError("owner memory handle version must be an exact integer")
+    if not 1 <= target.version <= _MAX_VERSION:
+        raise ValueError("owner memory handle version is outside the safe domain")
+
+
+def _validate_boundary(boundary: MemoryPageBoundary) -> None:
+    if type(boundary) is not MemoryPageBoundary:
+        raise TypeError("owner memory cursor boundary must be exact")
+    if type(boundary.created_at) is not datetime:
+        raise TypeError("owner memory cursor boundary time must be exact")
+    encoded = utc_storage(boundary.created_at).encode("ascii")
+    if len(encoded) != 27 or parse_utc_storage(encoded.decode("ascii")) != boundary.created_at:
+        raise ValueError("owner memory cursor boundary time is invalid")
+    if type(boundary.memory_id) is not UUID:
+        raise TypeError("owner memory cursor boundary memory id must be an exact UUID")
+
+
+def _validate_filters(filters: MemoryFilter) -> MemoryFilter:
+    if type(filters) is not MemoryFilter:
+        raise TypeError("owner memory cursor filters must be exact")
+    validated = MemoryFilter.model_validate(dict(filters.__dict__), strict=True)
+    for value in (
+        validated.created_after,
+        validated.created_before,
+        validated.review_before,
+        validated.expires_before,
+    ):
+        if value is not None:
+            _normalized_time(value)
+    return validated
+
+
+def _normalized_time(value: datetime) -> str:
+    if type(value) is not datetime:
+        raise TypeError("owner memory token timestamp must be an exact datetime")
+    encoded = utc_storage(value)
+    if len(encoded.encode("ascii")) != 27:
+        raise ValueError("owner memory token timestamp length is invalid")
+    parse_utc_storage(encoded)
+    return encoded
+
+
+def _optional_normalized_time(value: datetime | None) -> str | None:
+    return None if value is None else _normalized_time(value)
+
+
+def _decode_handle(handle: str) -> bytes:
+    if type(handle) is not str or not handle.startswith(_HANDLE_PREFIX):
+        raise ValueError("owner memory handle text is invalid")
+    encoded = handle[len(_HANDLE_PREFIX) :]
+    if len(encoded) != _HANDLE_ENCODED_CHARACTERS or _HANDLE_TOKEN.fullmatch(encoded) is None:
+        raise ValueError("owner memory handle text is invalid")
+    try:
+        raw = base64.b32decode(encoded + "=" * (-len(encoded) % 8))
+    except (binascii.Error, ValueError) as exc:
+        raise ValueError("owner memory handle encoding is invalid") from exc
+    if len(raw) != _HANDLE_TOKEN_BYTES:
+        raise ValueError("owner memory handle length is invalid")
+    canonical = base64.b32encode(raw).rstrip(b"=").decode("ascii")
+    if canonical != encoded:
+        raise ValueError("owner memory handle encoding is noncanonical")
+    return raw
+
+
+def _decode_cursor(cursor: str) -> bytes:
+    if type(cursor) is not str or _CURSOR_TOKEN.fullmatch(cursor) is None:
+        raise ValueError("owner memory cursor text is invalid")
+    try:
+        raw = base64.b64decode(cursor, altchars=b"-_", validate=True)
+    except (binascii.Error, ValueError) as exc:
+        raise ValueError("owner memory cursor encoding is invalid") from exc
+    if len(cursor) != _CURSOR_TOKEN_CHARACTERS or len(raw) != _CURSOR_TOKEN_BYTES:
+        raise ValueError("owner memory cursor length is invalid")
+    canonical = base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")
+    if canonical != cursor:
+        raise ValueError("owner memory cursor encoding is noncanonical")
+    return raw
+
+
+__all__ = (
+    "MemoryHandleTarget",
+    "MemoryPageBoundary",
+    "OwnerMemoryTokenCipher",
+)

## apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_snapshots.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_snapshots.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_snapshots.py
index e69de29..668dfa6 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_snapshots.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_snapshots.py
@@ -0,0 +1,452 @@
+from __future__ import annotations
+
+from dataclasses import dataclass
+from datetime import datetime, timedelta
+from functools import partial
+from typing import cast
+from uuid import UUID
+
+from tuntun_contracts.actions import ActionBinding, MemoryActionDraft, ValidatedActionProposal
+from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
+from tuntun_core.adapters.sqlcipher.memory_projection import MemoryReadMetadata
+from tuntun_core.adapters.sqlcipher.owner_memory_tokens import MemoryPageBoundary
+from tuntun_core.api.identity_memory_dtos import MemoryFilter
+from tuntun_core.services.actions.proposals import (
+    ActionProposalService,
+    ActionProposalUnitOfWork,
+    StagedActionProposal,
+)
+from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
+from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol
+
+_MAX_PENDING = 64
+_DIRECT_ACTION_BATCH_SIZE = 128
+_MAX_SAFE_INTEGER = 2**53 - 1
+_SENSITIVITY_BY_BAND = {
+    "low": ("public", "household"),
+    "personal": ("personal",),
+    "high": ("sensitive", "restricted"),
+}
+
+
+@dataclass(frozen=True, slots=True)
+class MemoryPendingFacts:
+    pending_erasure: bool
+    pending_lifecycle_actions: int
+    next_change_at: datetime | None
+
+    def __post_init__(self) -> None:
+        if type(self.pending_erasure) is not bool:
+            raise TypeError("memory pending erasure must be an exact bool")
+        if (
+            type(self.pending_lifecycle_actions) is not int
+            or not 0 <= self.pending_lifecycle_actions <= _MAX_PENDING
+        ):
+            raise ValueError("memory pending lifecycle count must be an exact integer from 0 to 64")
+        if self.pending_erasure and self.pending_lifecycle_actions == 0:
+            raise ValueError("memory pending erasure requires pending lifecycle work")
+        if self.next_change_at is not None:
+            _require_utc(self.next_change_at, "memory pending next change")
+
+
+def select_memory_candidate_rows(
+    tx: UnitOfWorkProtocol,
+    household_id: UUID,
+    filters: MemoryFilter,
+    boundary: MemoryPageBoundary | None,
+    *,
+    batch_size: int = 128,
+) -> tuple[tuple[str, str], ...]:
+    """Return body-free owner-browser scan candidates in canonical keyset order."""
+
+    if not isinstance(tx, UnitOfWorkProtocol):
+        raise TypeError("memory candidate transaction is invalid")
+    if type(household_id) is not UUID:
+        raise TypeError("memory candidate household id must be an exact UUID")
+    validated_filters = _validated_filters(filters)
+    if boundary is not None:
+        if type(boundary) is not MemoryPageBoundary:
+            raise TypeError("memory candidate boundary must be exact")
+        boundary.__post_init__()
+    if type(batch_size) is not int or not 1 <= batch_size <= _DIRECT_ACTION_BATCH_SIZE:
+        raise ValueError("memory candidate batch size must be an exact integer from 1 to 128")
+
+    # No persisted authoritative review timestamp exists, and the current
+    # schema has no suspended state. These filters are valid empty projections.
+    if validated_filters.review_before is not None or (
+        validated_filters.states and set(validated_filters.states).issubset({"suspended"})
+    ):
+        return ()
+
+    predicates = [
+        "m.household_id=?",
+        "m.deleted_at IS NULL",
+        "s.active=1",
+        "s.revoked_at IS NULL",
+    ]
+    parameters: list[object] = [str(household_id)]
+    if validated_filters.profile_id is not None:
+        predicates.append("m.subject_id=?")
+        parameters.append(str(validated_filters.profile_id))
+    if validated_filters.kinds:
+        predicates.append(f"m.kind IN ({_placeholders(len(validated_filters.kinds))})")
+        parameters.extend(validated_filters.kinds)
+    if validated_filters.created_after is not None:
+        predicates.append("m.created_at>?")
+        parameters.append(utc_storage(validated_filters.created_after))
+    if validated_filters.created_before is not None:
+        predicates.append("m.created_at<?")
+        parameters.append(utc_storage(validated_filters.created_before))
+    if validated_filters.expires_before is not None:
+        predicates.extend(("m.valid_until IS NOT NULL", "m.valid_until<?"))
+        parameters.append(utc_storage(validated_filters.expires_before))
+    if validated_filters.sensitivity_bands:
+        sensitivities = tuple(
+            value
+            for band in validated_filters.sensitivity_bands
+            for value in _SENSITIVITY_BY_BAND[band]
+        )
+        predicates.append(f"m.sensitivity IN ({_placeholders(len(sensitivities))})")
+        parameters.extend(sensitivities)
+    if boundary is not None:
+        created_at = utc_storage(boundary.created_at)
+        predicates.append("(m.created_at>? OR (m.created_at=? AND m.memory_id>?))")
+        parameters.extend((created_at, created_at, str(boundary.memory_id)))
+    parameters.append(batch_size)
+    rows = tx.exec_driver_sql(
+        "SELECT m.memory_id,m.created_at "
+        "FROM memory_records AS m JOIN subjects AS s "
+        "ON s.id=m.subject_id AND s.household_id=m.household_id "
+        f"WHERE {' AND '.join(predicates)} "
+        "ORDER BY m.created_at ASC,m.memory_id ASC LIMIT ?",
+        tuple(parameters),
+    ).fetchall()
+    result: list[tuple[str, str]] = []
+    for row in rows:
+        memory_id, created_at = row
+        if type(memory_id) is not str or type(created_at) is not str:
+            raise PermissionError("owner_memory_candidate_metadata_invalid")
+        result.append((memory_id, created_at))
+    return tuple(result)
+
+
+async def load_memory_pending_facts_in_uow(
+    uow: AsyncUnitOfWork,
+    metadata: MemoryReadMetadata,
+    *,
+    now: datetime,
+    action_proposals: ActionProposalService,
+) -> MemoryPendingFacts:
+    """Load exact lifecycle work facts without reading memory or proposal bodies."""
+
+    if type(uow) is not AsyncUnitOfWork:
+        raise TypeError("memory pending facts require an exact async unit of work")
+    if type(metadata) is not MemoryReadMetadata:
+        raise TypeError("memory pending facts require exact metadata")
+    metadata.__post_init__()
+    _require_utc(now, "memory pending assessment time")
+    if type(action_proposals) is not ActionProposalService:
+        raise TypeError("memory pending facts require the exact action proposal service")
+
+    qualified: set[tuple[str, UUID]] = set()
+    pending_erasure = False
+    next_change_at: datetime | None = None
+    proposal_last_id: str | None = None
+    while True:
+        proposal_rows = await uow.run_sync(
+            partial(
+                _select_memory_proposal_rows,
+                metadata=metadata,
+                now=now,
+                after=proposal_last_id,
+            )
+        )
+        if not proposal_rows:
+            break
+        for row in proposal_rows:
+            proposal_id, operation, created_at, expires_at = _validated_memory_proposal_row(
+                row,
+                metadata,
+            )
+            proposal_last_id = str(proposal_id)
+            if created_at > now:
+                next_change_at = _earlier(next_change_at, created_at)
+                continue
+            _add_qualified(qualified, ("memory_proposal", proposal_id))
+            if operation == "delete":
+                pending_erasure = True
+            next_change_at = _earlier(next_change_at, expires_at)
+        if len(proposal_rows) < _DIRECT_ACTION_BATCH_SIZE:
+            break
+
+    last_id: str | None = None
+    while True:
+        action_ids = await uow.run_sync(
+            partial(
+                _select_direct_action_ids,
+                metadata=metadata,
+                now=now,
+                after=last_id,
+            )
+        )
+        if not action_ids:
+            break
+        for action_id_text in action_ids:
+            action_id = _canonical_uuid(action_id_text, "direct action proposal id")
+            staged = await action_proposals.reload_validated_in_uow(
+                cast(ActionProposalUnitOfWork, uow),
+                action_id,
+            )
+            draft, created_at, expires_at = _validated_direct_delete(
+                staged,
+                action_id,
+                metadata,
+                now,
+            )
+            if (
+                draft.subject_id != metadata.subject_id
+                or draft.memory_id != metadata.memory_id
+                or draft.expected_version != metadata.version
+            ):
+                continue
+            if created_at > now:
+                next_change_at = _earlier(next_change_at, created_at)
+                continue
+            _add_qualified(qualified, ("action_proposal", action_id))
+            pending_erasure = True
+            next_change_at = _earlier(next_change_at, expires_at)
+        last_id = action_ids[-1]
+        if len(action_ids) < _DIRECT_ACTION_BATCH_SIZE:
+            break
+
+    return MemoryPendingFacts(
+        pending_erasure=pending_erasure,
+        pending_lifecycle_actions=len(qualified),
+        next_change_at=next_change_at,
+    )
+
+
+def _select_memory_proposal_rows(
+    tx: UnitOfWorkProtocol,
+    metadata: MemoryReadMetadata,
+    now: datetime,
+    *,
+    after: str | None,
+) -> tuple[tuple[object, ...], ...]:
+    boundary = "" if after is None else " AND proposal_id>?"
+    parameters: list[object] = [
+        str(metadata.household_id),
+        str(metadata.subject_id),
+        str(metadata.memory_id),
+        metadata.version,
+        utc_storage(now),
+    ]
+    if after is not None:
+        parameters.append(after)
+    parameters.append(_DIRECT_ACTION_BATCH_SIZE)
+    rows = tx.exec_driver_sql(
+        "SELECT proposal_id,household_id,subject_id,target_memory_id,"
+        "expected_memory_version,status,operation,created_at,expires_at "
+        "FROM memory_proposals WHERE household_id=? AND subject_id=? "
+        "AND target_memory_id=? AND expected_memory_version=? AND status='pending' "
+        "AND operation IN ('replace','delete') AND expires_at>? "
+        f"{boundary} ORDER BY proposal_id ASC LIMIT ?",
+        tuple(parameters),
+    ).fetchall()
+    return tuple(tuple(row) for row in rows)
+
+
+def _validated_memory_proposal_row(
+    row: tuple[object, ...],
+    metadata: MemoryReadMetadata,
+) -> tuple[UUID, str, datetime, datetime]:
+    if type(row) is not tuple or len(row) != 9:
+        raise PermissionError("owner_memory_pending_proposal_invalid")
+    (
+        proposal_id_raw,
+        household_id_raw,
+        subject_id_raw,
+        memory_id_raw,
+        version,
+        status,
+        operation,
+        created_raw,
+        expires_raw,
+    ) = row
+    try:
+        proposal_id = _canonical_uuid(proposal_id_raw, "memory proposal id")
+        household_id = _canonical_uuid(household_id_raw, "memory proposal household")
+        subject_id = _canonical_uuid(subject_id_raw, "memory proposal subject")
+        memory_id = _canonical_uuid(memory_id_raw, "memory proposal target")
+        created_at = _canonical_time(created_raw, "memory proposal creation")
+        expires_at = _canonical_time(expires_raw, "memory proposal expiry")
+    except (TypeError, ValueError) as error:
+        raise PermissionError("owner_memory_pending_proposal_invalid") from error
+    if (
+        household_id != metadata.household_id
+        or subject_id != metadata.subject_id
+        or memory_id != metadata.memory_id
+        or type(version) is not int
+        or not 1 <= version <= _MAX_SAFE_INTEGER
+        or version != metadata.version
+        or type(status) is not str
+        or status != "pending"
+        or type(operation) is not str
+        or operation not in {"replace", "delete"}
+        or expires_at <= created_at
+    ):
+        raise PermissionError("owner_memory_pending_proposal_invalid")
+    return proposal_id, operation, created_at, expires_at
+
+
+def _select_direct_action_ids(
+    tx: UnitOfWorkProtocol,
+    metadata: MemoryReadMetadata,
+    now: datetime,
+    *,
+    after: str | None,
+) -> tuple[str, ...]:
+    boundary = "" if after is None else " AND id>?"
+    parameters: list[object] = [
+        str(metadata.household_id),
+        str(metadata.memory_id),
+        utc_storage(now),
+    ]
+    if after is not None:
+        parameters.append(after)
+    parameters.append(_DIRECT_ACTION_BATCH_SIZE)
+    rows = tx.exec_driver_sql(
+        "SELECT id FROM action_proposals WHERE household_id=? "
+        "AND action_name='memory.delete' AND resource_type='memory' "
+        "AND resource_id=? AND status='pending' AND expires_at>?"
+        f"{boundary} ORDER BY id ASC LIMIT ?",
+        tuple(parameters),
+    ).fetchall()
+    result: list[str] = []
+    for row in rows:
+        if len(row) != 1 or type(row[0]) is not str:
+            raise PermissionError("owner_memory_pending_action_index_invalid")
+        result.append(row[0])
+    return tuple(result)
+
+
+def _validated_direct_delete(
+    staged: StagedActionProposal,
+    action_id: UUID,
+    metadata: MemoryReadMetadata,
+    now: datetime,
+) -> tuple[MemoryActionDraft, datetime, datetime]:
+    if type(staged) is not StagedActionProposal:
+        raise PermissionError("owner_memory_pending_action_invalid")
+    validated = staged.validated
+    if type(validated) is not ValidatedActionProposal:
+        raise PermissionError("owner_memory_pending_action_invalid")
+    try:
+        exact_validated = ValidatedActionProposal.model_validate(
+            validated.model_dump(mode="python", warnings=False),
+            strict=True,
+        )
+    except (TypeError, ValueError) as error:
+        raise PermissionError("owner_memory_pending_action_invalid") from error
+    if exact_validated != validated:
+        raise PermissionError("owner_memory_pending_action_invalid")
+    draft = validated.draft
+    binding = validated.binding
+    if type(draft) is not MemoryActionDraft or type(binding) is not ActionBinding:
+        raise PermissionError("owner_memory_pending_action_invalid")
+    try:
+        created_at = _exact_utc(staged.created_at, "direct action creation")
+        expires_at = _exact_utc(staged.expires_at, "direct action expiry")
+    except (TypeError, ValueError) as error:
+        raise PermissionError("owner_memory_pending_action_invalid") from error
+    if (
+        staged.proposal_id != action_id
+        or type(staged.origin) is not str
+        or staged.origin not in {"provider", "admin", "local"}
+        or type(staged.provenance_receipt_id) is not UUID
+        or (
+            staged.subject_authority_generation is not None
+            and (
+                type(staged.subject_authority_generation) is not int
+                or not 1 <= staged.subject_authority_generation <= _MAX_SAFE_INTEGER
+            )
+        )
+        or staged.status != "pending"
+        or staged.execution_receipt_id is not None
+        or expires_at <= created_at
+        or expires_at <= now
+        or binding.household_id != metadata.household_id
+        or binding.proposal_id != action_id
+        or binding.action_name != "memory.delete"
+        or binding.resource_type != "memory"
+        or binding.resource_id != metadata.memory_id
+        or draft.action_name != "memory.delete"
+        or draft.resource_type != "memory"
+        or draft.resource_id != metadata.memory_id
+    ):
+        raise PermissionError("owner_memory_pending_action_invalid")
+    return draft, created_at, expires_at
+
+
+def _validated_filters(filters: MemoryFilter) -> MemoryFilter:
+    if type(filters) is not MemoryFilter:
+        raise TypeError("memory candidate filters must be exact")
+    validated = MemoryFilter.model_validate(dict(filters.__dict__), strict=True)
+    for value in (
+        validated.created_after,
+        validated.created_before,
+        validated.review_before,
+        validated.expires_before,
+    ):
+        if value is not None:
+            _require_utc(value, "memory filter timestamp")
+            parse_utc_storage(utc_storage(value))
+    return validated
+
+
+def _canonical_uuid(value: object, field: str) -> UUID:
+    if type(value) is not str:
+        raise TypeError(f"{field} must be canonical UUID text")
+    parsed = UUID(value)
+    if str(parsed) != value:
+        raise ValueError(f"{field} must be canonical UUID text")
+    return parsed
+
+
+def _canonical_time(value: object, field: str) -> datetime:
+    if type(value) is not str:
+        raise TypeError(f"{field} must be canonical UTC text")
+    parsed = parse_utc_storage(value)
+    if utc_storage(parsed) != value:
+        raise ValueError(f"{field} must be canonical UTC text")
+    return parsed
+
+
+def _exact_utc(value: object, field: str) -> datetime:
+    if type(value) is not datetime:
+        raise TypeError(f"{field} must be an exact datetime")
+    _require_utc(value, field)
+    parse_utc_storage(utc_storage(value))
+    return value
+
+
+def _require_utc(value: datetime, field: str) -> None:
+    if type(value) is not datetime or value.utcoffset() != timedelta(0):
+        raise ValueError(f"{field} must be an exact UTC datetime")
+
+
+def _placeholders(count: int) -> str:
+    return ",".join("?" for _ in range(count))
+
+
+def _earlier(current: datetime | None, candidate: datetime) -> datetime:
+    return candidate if current is None or candidate < current else current
+
+
+def _add_qualified(
+    qualified: set[tuple[str, UUID]],
+    key: tuple[str, UUID],
+) -> None:
+    qualified.add(key)
+    if len(qualified) > _MAX_PENDING:
+        raise ValueError("memory pending lifecycle actions exceed exact maximum 64")

## apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_views.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_views.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_views.py
index e69de29..36c338a 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_views.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_views.py
@@ -0,0 +1,623 @@
+"""Current-owner memory projections through the canonical authority, without writes."""
+
+from __future__ import annotations
+
+from dataclasses import dataclass, fields
+from datetime import UTC, datetime, timedelta
+from functools import partial
+from typing import cast
+from uuid import UUID
+
+from tuntun_contracts.memory import (
+    EpisodicContent,
+    MemoryReadContext,
+    MemoryRecord,
+    PolicyContent,
+    PreferenceContent,
+    ProceduralContent,
+    RelationalContent,
+    SemanticContent,
+    WorkingContent,
+)
+from tuntun_contracts.policy import AdminSessionPrincipal
+from tuntun_contracts.ports import ClockPort
+from tuntun_core.api.identity_memory_dtos import (
+    EpisodicMemoryContentView,
+    MemoryBodyView,
+    MemoryConsentHealthView,
+    MemoryContentView,
+    MemoryCountImpactView,
+    MemoryFilter,
+    MemoryLifecycleState,
+    MemoryListView,
+    MemorySensitivityBand,
+    MemoryStorageImpactView,
+    MemoryView,
+    OpaqueAdminMemoryView,
+    PolicyMemoryContentView,
+    PreferenceMemoryContentView,
+    ProceduralMemoryContentView,
+    RelationalMemoryContentView,
+    SemanticMemoryContentView,
+    WorkingMemoryContentView,
+)
+from tuntun_core.api.owner_auth import OwnerRequestContext
+from tuntun_core.services.actions.proposals import ActionProposalService
+from tuntun_core.services.identity.runtime import Task1IdentityKeyBundle
+from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
+from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWork
+
+from .async_unit_of_work import AsyncUnitOfWork, AsyncUnitOfWorkFactory
+from .local_memory import LocalMemoryQueryService
+from .memory_projection import MemoryProjectionAuthorization, MemoryReadMetadata
+from .owner_memory_snapshots import (
+    MemoryPendingFacts,
+    load_memory_pending_facts_in_uow,
+    select_memory_candidate_rows,
+)
+from .owner_memory_tokens import MemoryHandleTarget, MemoryPageBoundary, OwnerMemoryTokenCipher
+from .owner_metadata_views import OwnerMetadataAuthority
+
+_UNAVAILABLE = "owner_memory_read_unavailable"
+_BATCH_SIZE = 128
+_MAX_INTEGER = 2**53 - 1
+
+
+def _utc(value: datetime) -> datetime:
+    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() != timedelta(0):
+        raise ValueError("owner memory requires exact UTC time")
+    # Also reject datetime representations outside the canonical storage domain.
+    if parse_utc_storage(utc_storage(value)) != value:
+        raise ValueError("owner memory timestamp cannot round trip")
+    return value.astimezone(UTC)
+
+
+def _earliest(*values: datetime | None) -> datetime | None:
+    present = tuple(value for value in values if value is not None)
+    return min(present) if present else None
+
+
+def _guard(boundary: datetime | None, now: datetime) -> None:
+    if boundary is not None and boundary <= now:
+        raise PermissionError(_UNAVAILABLE)
+
+
+@dataclass(frozen=True, slots=True)
+class _Snapshot:
+    decision: MemoryProjectionAuthorization
+    pending: MemoryPendingFacts
+
+    @property
+    def metadata(self) -> MemoryReadMetadata:
+        return self.decision.metadata
+
+    def fingerprint(self) -> tuple[object, ...]:
+        # Every canonical decision field participates except observation time.
+        return tuple(
+            getattr(self.decision, field.name)
+            for field in fields(MemoryProjectionAuthorization)
+            if field.name != "checked_at"
+        ) + (self.pending,)
+
+    def next_change(self) -> datetime | None:
+        expiry = self.metadata.valid_until
+        return _earliest(
+            self.decision.next_change_at,
+            self.pending.next_change_at,
+            expiry if expiry is not None and expiry > self.decision.checked_at else None,
+        )
+
+
+@dataclass(frozen=True, slots=True)
+class _Selection:
+    snapshots: tuple[_Snapshot, ...]
+    next_change_at: datetime | None
+    checked_at: datetime
+
+
+def _state(snapshot: _Snapshot, now: datetime) -> MemoryLifecycleState:
+    if snapshot.pending.pending_erasure:
+        return "pending_delete"
+    expiry = snapshot.metadata.valid_until
+    return "expired" if expiry is not None and expiry <= now else "active"
+
+
+def _band(metadata: MemoryReadMetadata) -> MemorySensitivityBand:
+    if metadata.sensitivity.value in {"public", "household"}:
+        return "low"
+    return "personal" if metadata.sensitivity.value == "personal" else "high"
+
+
+def _validate_lifecycle(snapshot: _Snapshot) -> None:
+    expiry = snapshot.metadata.valid_until
+    if expiry is not None and expiry < snapshot.metadata.created_at:
+        raise ValueError("memory expiry precedes creation")
+
+
+class SqlOwnerMemoryReader:
+    def __init__(
+        self,
+        *,
+        household_id: UUID,
+        async_uow_factory: AsyncUnitOfWorkFactory,
+        clock: ClockPort,
+        keys: Task1IdentityKeyBundle,
+        authority: OwnerMetadataAuthority,
+        memory_queries: LocalMemoryQueryService,
+        action_proposals: ActionProposalService,
+    ) -> None:
+        if (
+            type(household_id) is not UUID
+            or type(async_uow_factory) is not AsyncUnitOfWorkFactory
+            or type(keys) is not Task1IdentityKeyBundle
+            or not isinstance(clock, ClockPort)
+            or not callable(getattr(authority, "require_current_in_uow", None))
+            or type(memory_queries) is not LocalMemoryQueryService
+            or type(action_proposals) is not ActionProposalService
+        ):
+            raise TypeError("owner memory composition is incomplete")
+        self._household_id = household_id
+        self._factory = async_uow_factory
+        self._clock = clock
+        self._authority = authority
+        self._queries = memory_queries
+        self._actions = action_proposals
+        self._tokens = OwnerMemoryTokenCipher(
+            keys.profile.root_key, source_key_id=keys.profile.key_id, household_id=household_id
+        )
+
+    def _now(self) -> datetime:
+        return _utc(self._clock.now())
+
+    def _context(self, context: OwnerRequestContext) -> None:
+        if (
+            type(context) is not OwnerRequestContext
+            or type(context.principal) is not AdminSessionPrincipal
+        ):
+            raise TypeError("owner memory requires exact context")
+        principal = context.principal
+        validated = AdminSessionPrincipal.model_validate(
+            principal.model_dump(mode="python", warnings=False), strict=True
+        )
+        if validated != principal:
+            raise ValueError("owner principal representation changed")
+        OwnerRequestContext(
+            principal=principal, lan_origin_generation=context.lan_origin_generation
+        )
+        for value in (principal.admin_session_id, principal.household_id, principal.subject_id):
+            if type(value) is not UUID:
+                raise TypeError("owner principal UUID must be exact")
+        for generation in (
+            principal.owner_generation,
+            principal.profile_version,
+            principal.session_version,
+        ):
+            if type(generation) is not int or not 1 <= generation <= _MAX_INTEGER:
+                raise ValueError("owner principal version must be exact and bounded")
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
+        if (
+            not principal.authenticated_at
+            <= now
+            < min(principal.idle_expires_at, principal.absolute_expires_at)
+        ):
+            raise PermissionError(_UNAVAILABLE)
+
+    async def _authorize(self, uow: AsyncUnitOfWork, context: OwnerRequestContext) -> datetime:
+        now = self._now()
+        self._window(context, now)
+        current = await self._authority.require_current_in_uow(uow, context, now)
+        self._context(context)
+        self._context(current)
+        if current != context:
+            raise PermissionError(_UNAVAILABLE)
+        final_now = self._now()
+        self._window(current, final_now)
+        return final_now
+
+    def _filters(self, filters: MemoryFilter) -> MemoryFilter:
+        if type(filters) is not MemoryFilter:
+            raise TypeError("owner memory filter must be exact")
+        validated = MemoryFilter.model_validate(
+            filters.model_dump(mode="python", warnings=False), strict=True
+        )
+        if validated != filters:
+            raise ValueError("owner memory filter representation changed")
+        values = validated.model_dump(mode="python")
+        for field in ("created_after", "created_before", "review_before", "expires_before"):
+            timestamp = values[field]
+            if timestamp is not None:
+                if type(timestamp) is not datetime or timestamp.tzinfo is None:
+                    raise ValueError("owner memory filters require aware instants")
+                values[field] = _utc(timestamp.astimezone(UTC))
+        return MemoryFilter.model_validate(values, strict=True)
+
+    async def _decision(
+        self, uow: AsyncUnitOfWork, context: OwnerRequestContext, metadata: MemoryReadMetadata
+    ) -> MemoryProjectionAuthorization:
+        metadata.__post_init__()
+        read_context = MemoryReadContext(
+            household_id=self._household_id, actor_subject_id=context.principal.subject_id
+        )
+        now = self._now()
+        decision = await self._queries.authorize_metadata_in_uow(
+            cast(IdentityUnitOfWork, uow), metadata, read_context, purpose="owner_browser", now=now
+        )
+        if type(decision) is not MemoryProjectionAuthorization:
+            raise TypeError("owner memory decision must be exact")
+        decision.__post_init__()
+        if (
+            decision.metadata != metadata
+            or decision.context != read_context
+            or decision.purpose != "owner_browser"
+            or decision.checked_at != now
+        ):
+            raise PermissionError(_UNAVAILABLE)
+        return decision
+
+    async def _pending(
+        self, uow: AsyncUnitOfWork, decision: MemoryProjectionAuthorization
+    ) -> _Snapshot:
+        if decision.visibility not in {"body", "opaque"}:
+            raise PermissionError(_UNAVAILABLE)
+        pending = await load_memory_pending_facts_in_uow(
+            uow, decision.metadata, now=self._now(), action_proposals=self._actions
+        )
+        if type(pending) is not MemoryPendingFacts:
+            raise TypeError("owner memory pending facts must be exact")
+        pending.__post_init__()
+        snapshot = _Snapshot(decision, pending)
+        _validate_lifecycle(snapshot)
+        return snapshot
+
+    async def _exact_snapshot(
+        self, uow: AsyncUnitOfWork, context: OwnerRequestContext, target: MemoryHandleTarget
+    ) -> _Snapshot:
+        metadata = await self._queries.load_metadata_in_uow(
+            cast(IdentityUnitOfWork, uow), target.memory_id
+        )
+        if type(metadata) is not MemoryReadMetadata:
+            raise PermissionError(_UNAVAILABLE)
+        metadata.__post_init__()
+        if (metadata.memory_id, metadata.subject_id, metadata.version, metadata.household_id) != (
+            target.memory_id,
+            target.subject_id,
+            target.version,
+            self._household_id,
+        ):
+            raise PermissionError(_UNAVAILABLE)
+        return await self._pending(uow, await self._decision(uow, context, metadata))
+
+    async def memory(self, context: OwnerRequestContext, memory_handle: str) -> MemoryView:
+        try:
+            self._context(context)
+            async with self._factory() as uow:
+                await self._authorize(uow, context)
+                target = self._tokens.open_memory(context, memory_handle)
+                initial = await self._exact_snapshot(uow, context, target)
+                _guard(initial.next_change(), await self._authorize(uow, context))
+                await uow.rollback()
+            content: MemoryContentView | None = None
+            if initial.decision.visibility == "body":
+                async with self._factory() as uow:
+                    now = await self._authorize(uow, context)
+                    _guard(initial.next_change(), now)
+                    record = await self._queries.read_authorized_body_in_uow(
+                        cast(IdentityUnitOfWork, uow), initial.decision, now=now
+                    )
+                    if type(record) is not MemoryRecord:
+                        raise PermissionError(_UNAVAILABLE)
+                    exact = MemoryRecord.model_validate(
+                        record.model_dump(mode="python", warnings=False), strict=True
+                    )
+                    metadata = initial.metadata
+                    if exact != record or (
+                        record.memory_id,
+                        record.household_id,
+                        record.subject_id,
+                        record.version,
+                        record.audience,
+                        record.sensitivity,
+                        record.valid_until,
+                        record.content.kind,
+                    ) != (
+                        metadata.memory_id,
+                        metadata.household_id,
+                        metadata.subject_id,
+                        metadata.version,
+                        metadata.audience,
+                        metadata.sensitivity,
+                        metadata.valid_until,
+                        metadata.kind.value,
+                    ):
+                        raise PermissionError(_UNAVAILABLE)
+                    content = self._content(context, target, record)
+                    _guard(initial.next_change(), await self._authorize(uow, context))
+                    await uow.rollback()
+            async with self._factory() as uow:
+                await self._authorize(uow, context)
+                final = await self._exact_snapshot(uow, context, target)
+                if final.fingerprint() != initial.fingerprint():
+                    raise PermissionError(_UNAVAILABLE)
+                now = await self._authorize(uow, context)
+                boundary = _earliest(initial.next_change(), final.next_change())
+                _guard(boundary, now)
+                result = (
+                    self._opaque(final, memory_handle, now)
+                    if content is None
+                    else self._body(final, memory_handle, content, now)
+                )
+                self._window(context, self._now())
+                _guard(boundary, self._now())
+                await uow.rollback()
+            return result
+        except Exception as error:
+            raise PermissionError(_UNAVAILABLE) from error
+
+    async def memories(self, context: OwnerRequestContext, filters: MemoryFilter) -> MemoryListView:
+        try:
+            self._context(context)
+            normalized = self._filters(filters)
+            # Cursor decoding occurs inside the first session-checked phase.
+            first, boundary = await self._select(context, normalized, None, None)
+            final, _ = await self._select(context, normalized, boundary, first)
+            now = self._now()
+            self._window(context, now)
+            _guard(_earliest(first.next_change_at, final.next_change_at), now)
+            returned = final.snapshots[: normalized.limit]
+            items = tuple(
+                self._opaque(
+                    snapshot, self._tokens.seal_memory(context, self._target(snapshot)), now
+                )
+                for snapshot in returned
+            )
+            cursor = None
+            if len(final.snapshots) > normalized.limit:
+                last = returned[-1].metadata
+                cursor = self._tokens.seal_cursor(
+                    context, normalized, MemoryPageBoundary(last.created_at, last.memory_id)
+                )
+            result = MemoryListView(items=items, next_cursor=cursor)
+            self._window(context, self._now())
+            _guard(_earliest(first.next_change_at, final.next_change_at), self._now())
+            return result
+        except Exception as error:
+            raise PermissionError(_UNAVAILABLE) from error
+
+    async def _select(
+        self,
+        context: OwnerRequestContext,
+        filters: MemoryFilter,
+        original_boundary: MemoryPageBoundary | None,
+        expected: _Selection | None,
+    ) -> tuple[_Selection, MemoryPageBoundary | None]:
+        async with self._factory() as uow:
+            await self._authorize(uow, context)
+            if expected is None and filters.cursor is not None:
+                original_boundary = self._tokens.open_cursor(context, filters, filters.cursor)
+            boundary = original_boundary
+            kept: list[_Snapshot] = []
+            count = 0
+            earliest: datetime | None = None
+            while count <= filters.limit:
+                batch = await uow.run_sync(
+                    partial(
+                        select_memory_candidate_rows,
+                        household_id=self._household_id,
+                        filters=filters,
+                        boundary=boundary,
+                        batch_size=_BATCH_SIZE,
+                    )
+                )
+                if type(batch) is not tuple or len(batch) > _BATCH_SIZE:
+                    raise TypeError("memory candidate batch must be bounded scalar tuples")
+                for row in batch:
+                    if (
+                        type(row) is not tuple
+                        or len(row) != 2
+                        or any(type(value) is not str for value in row)
+                    ):
+                        raise TypeError("memory candidate must be exact text pair")
+                    raw_id, raw_time = row
+                    memory_id, created_at = UUID(raw_id), parse_utc_storage(raw_time)
+                    if str(memory_id) != raw_id or utc_storage(created_at) != raw_time:
+                        raise ValueError("memory candidate encoding must be canonical")
+                    candidate = MemoryPageBoundary(created_at, memory_id)
+                    if boundary is not None and (created_at, raw_id) <= (
+                        boundary.created_at,
+                        str(boundary.memory_id),
+                    ):
+                        raise ValueError("memory candidate order did not advance")
+                    boundary = candidate
+                    metadata = await self._queries.load_metadata_in_uow(
+                        cast(IdentityUnitOfWork, uow), memory_id
+                    )
+                    if type(metadata) is not MemoryReadMetadata:
+                        raise PermissionError(_UNAVAILABLE)
+                    metadata.__post_init__()
+                    if (
+                        metadata.memory_id != memory_id
+                        or metadata.created_at != created_at
+                        or metadata.household_id != self._household_id
+                    ):
+                        raise PermissionError(_UNAVAILABLE)
+                    decision = await self._decision(uow, context, metadata)
+                    earliest = _earliest(earliest, decision.next_change_at)
+                    if decision.visibility == "none":
+                        continue
+                    snapshot = await self._pending(uow, decision)
+                    earliest = _earliest(earliest, snapshot.next_change())
+                    if not self._matches(snapshot, filters, decision.checked_at):
+                        continue
+                    if expected is None:
+                        kept.append(snapshot)
+                    elif (
+                        count >= len(expected.snapshots)
+                        or snapshot.fingerprint() != expected.snapshots[count].fingerprint()
+                    ):
+                        raise PermissionError(_UNAVAILABLE)
+                    count += 1
+                    if count > filters.limit:
+                        break
+                if len(batch) < _BATCH_SIZE:
+                    break
+            now = await self._authorize(uow, context)
+            _guard(earliest, now)
+            if expected is not None:
+                _guard(expected.next_change_at, now)
+                if count != len(expected.snapshots):
+                    raise PermissionError(_UNAVAILABLE)
+            snapshots = tuple(kept) if expected is None else expected.snapshots
+            selection = _Selection(snapshots, earliest, now)
+            await uow.rollback()
+        return selection, original_boundary
+
+    @staticmethod
+    def _target(snapshot: _Snapshot) -> MemoryHandleTarget:
+        metadata = snapshot.metadata
+        return MemoryHandleTarget(metadata.memory_id, metadata.subject_id, metadata.version)
+
+    @staticmethod
+    def _matches(snapshot: _Snapshot, filters: MemoryFilter, now: datetime) -> bool:
+        metadata = snapshot.metadata
+        return (
+            (filters.profile_id is None or metadata.subject_id == filters.profile_id)
+            and (not filters.kinds or metadata.kind.value in filters.kinds)
+            and (not filters.states or _state(snapshot, now) in filters.states)
+            and (not filters.sensitivity_bands or _band(metadata) in filters.sensitivity_bands)
+            and (
+                not filters.consent_health
+                or snapshot.decision.consent.state in filters.consent_health
+            )
+            and (filters.created_after is None or metadata.created_at > filters.created_after)
+            and (filters.created_before is None or metadata.created_at < filters.created_before)
+            and (
+                filters.expires_before is None
+                or (
+                    metadata.valid_until is not None
+                    and metadata.valid_until < filters.expires_before
+                )
+            )
+            and filters.review_before is None
+        )
+
+    @staticmethod
+    def _storage(snapshot: _Snapshot) -> MemoryStorageImpactView:
+        return MemoryStorageImpactView(
+            storage_band="unavailable", pending_erasure=snapshot.pending.pending_erasure
+        )
+
+    @staticmethod
+    def _count(snapshot: _Snapshot) -> MemoryCountImpactView:
+        return MemoryCountImpactView(
+            related_count_band="unavailable",
+            pending_lifecycle_actions=snapshot.pending.pending_lifecycle_actions,
+        )
+
+    @staticmethod
+    def _consent(snapshot: _Snapshot) -> MemoryConsentHealthView:
+        return MemoryConsentHealthView(state=snapshot.decision.consent.state, next_review_at=None)
+
+    def _opaque(self, snapshot: _Snapshot, handle: str, now: datetime) -> OpaqueAdminMemoryView:
+        metadata = snapshot.metadata
+        return OpaqueAdminMemoryView(
+            projection_kind="opaque_admin",
+            memory_handle=handle,
+            kind=metadata.kind.value,
+            state=_state(snapshot, now),
+            sensitivity_band=_band(metadata),
+            created_at=metadata.created_at,
+            review_at=None,
+            expires_at=metadata.valid_until,
+            storage_impact=self._storage(snapshot),
+            count_impact=self._count(snapshot),
+            consent_health=self._consent(snapshot),
+        )
+
+    def _body(
+        self, snapshot: _Snapshot, handle: str, content: MemoryContentView, now: datetime
+    ) -> MemoryBodyView:
+        metadata = snapshot.metadata
+        return MemoryBodyView(
+            projection_kind="authorized_body",
+            memory_handle=handle,
+            kind=metadata.kind.value,
+            state=_state(snapshot, now),
+            audience=metadata.audience.value,
+            sensitivity=metadata.sensitivity.value,
+            created_at=metadata.created_at,
+            review_at=None,
+            expires_at=metadata.valid_until,
+            storage_impact=self._storage(snapshot),
+            count_impact=self._count(snapshot),
+            consent_health=self._consent(snapshot),
+            content=content,
+        )
+
+    def _content(
+        self, context: OwnerRequestContext, target: MemoryHandleTarget, record: MemoryRecord
+    ) -> MemoryContentView:
+        content = record.content
+        if type(content) is WorkingContent:
+            return WorkingMemoryContentView(
+                kind="working",
+                state_summary=content.state_summary,
+                unresolved_intents=content.unresolved_intents,
+            )
+        if type(content) is EpisodicContent:
+            return EpisodicMemoryContentView(
+                kind="episodic",
+                event_summary=content.event_summary,
+                occurred_at=content.occurred_at,
+                participant_handles=tuple(
+                    self._tokens.participant_ref(context, target, value)
+                    for value in content.participant_ids
+                ),
+            )
+        if type(content) is SemanticContent:
+            return SemanticMemoryContentView(
+                kind="semantic",
+                subject=content.subject,
+                predicate=content.predicate,
+                object=content.object,
+            )
+        if type(content) is PreferenceContent:
+            return PreferenceMemoryContentView(
+                kind="preference",
+                category=content.category,
+                key=content.key,
+                value=content.value,
+                strength_micros=content.strength_micros,
+            )
+        if type(content) is ProceduralContent:
+            return ProceduralMemoryContentView(
+                kind="procedural",
+                name=content.name,
+                steps=content.steps,
+                tool_label=content.tool_label,
+            )
+        if type(content) is RelationalContent:
+            return RelationalMemoryContentView(
+                kind="relational",
+                subject_profile_handle=self._tokens.profile_ref(
+                    context, target, content.subject_id
+                ),
+                relation=content.relation,
+                object_profile_handle=self._tokens.profile_ref(
+                    context, target, content.object_subject_id
+                ),
+                note=content.note,
+            )
+        if type(content) is PolicyContent:
+            return PolicyMemoryContentView(kind="policy", key=content.key, value=content.value)
+        raise TypeError("owner memory content requires an exact supported variant")

## apps/core/src/tuntun_core/bootstrap/owner_read_views.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/apps/core/src/tuntun_core/bootstrap/owner_read_views.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_read_views.py
index 5d7c307..7d8d0ca 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/apps/core/src/tuntun_core/bootstrap/owner_read_views.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_read_views.py
@@ -1,42 +1,49 @@
 from __future__ import annotations
 
 from typing import Never
 from uuid import UUID
 
 from tuntun_contracts.ports import ClockPort
 from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
+from tuntun_core.adapters.sqlcipher.local_memory import LocalMemoryQueryService
 from tuntun_core.adapters.sqlcipher.owner_backup_views import SqlOwnerBackupReader
+from tuntun_core.adapters.sqlcipher.owner_memory_views import SqlOwnerMemoryReader
 from tuntun_core.adapters.sqlcipher.owner_metadata_views import SqlOwnerMetadataReader
 from tuntun_core.api.auth_dtos import PasskeyListView
 from tuntun_core.api.owner_auth import OwnerAuthPorts, OwnerRequestContext
 from tuntun_core.api.owner_reads import OwnerReadPorts
+from tuntun_core.services.actions.proposals import ActionProposalService
 from tuntun_core.services.auth.owner_passkeys import ProductionOwnerPasskeyAuthService
 from tuntun_core.services.identity.runtime import Task1IdentityKeyBundle
 
 
 def build_owner_read_ports(
     *,
     household_id: UUID,
     async_uow_factory: AsyncUnitOfWorkFactory,
     clock: ClockPort,
     keys: Task1IdentityKeyBundle,
     auth: OwnerAuthPorts,
+    memory_queries: LocalMemoryQueryService,
+    action_proposals: ActionProposalService,
 ) -> OwnerReadPorts:
     """Compose bounded owner reads over the installed auth and identity runtime."""
 
     if (
         type(household_id) is not UUID
         or type(async_uow_factory) is not AsyncUnitOfWorkFactory
         or not callable(getattr(clock, "now", None))
         or type(keys) is not Task1IdentityKeyBundle
         or type(auth) is not OwnerAuthPorts
+        or type(memory_queries) is not LocalMemoryQueryService
+        or type(action_proposals) is not ActionProposalService
     ):
         raise TypeError("owner read composition is incomplete")
     service = auth.sessions
     if type(service) is not ProductionOwnerPasskeyAuthService or any(
         slot is not service
         for slot in (auth.login, auth.loopback_proofs, auth.step_up, auth.credentials)
     ):
         raise TypeError("owner read composition authority is incomplete")
 
     metadata = SqlOwnerMetadataReader(
@@ -46,20 +53,29 @@ def build_owner_read_ports(
         keys=keys,
         authority=service,
     )
     backups = SqlOwnerBackupReader(
         household_id=household_id,
         async_uow_factory=async_uow_factory,
         clock=clock,
         keys=keys,
         authority=service,
     )
+    memories = SqlOwnerMemoryReader(
+        household_id=household_id,
+        async_uow_factory=async_uow_factory,
+        clock=clock,
+        keys=keys,
+        authority=service,
+        memory_queries=memory_queries,
+        action_proposals=action_proposals,
+    )
 
     async def passkeys(context: OwnerRequestContext) -> PasskeyListView:
         if type(context) is not OwnerRequestContext or (
             context.principal.household_id != household_id
         ):
             raise PermissionError("owner_read_household_mismatch")
         return await service.passkeys(context)
 
     async def unavailable(*args: object) -> Never:
         del args
@@ -70,22 +86,22 @@ def build_owner_read_ports(
         provider_list_reader=unavailable,
         budget_reader=unavailable,
         reachy_reader=unavailable,
         offline_capability_reader=unavailable,
         privacy_reader=unavailable,
         access_config_reader=unavailable,
         passkey_list_reader=passkeys,
         profile_reader=metadata.profile,
         consent_list_reader=unavailable,
         enrollment_reader=metadata.enrollment,
-        memory_reader=unavailable,
+        memory_reader=memories.memory,
         backup_list_reader=backups.backups,
         profile_list_reader=metadata.profiles,
-        memory_list_reader=unavailable,
+        memory_list_reader=memories.memories,
         approval_list_reader=unavailable,
         owner_search_reader=unavailable,
         search_status_reader=unavailable,
         audit_list_reader=unavailable,
     )
 
 
 __all__ = ("build_owner_read_ports",)

## apps/core/src/tuntun_core/bootstrap/owner_mutations.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/apps/core/src/tuntun_core/bootstrap/owner_mutations.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_mutations.py
index 489471d..433fb3c 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/apps/core/src/tuntun_core/bootstrap/owner_mutations.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_mutations.py
@@ -102,20 +102,22 @@ def build_owner_profile_mutation_runtime(
         type(ports) is not OwnerAuthPorts
         or type(ports.sessions) is not ProductionOwnerPasskeyAuthService
     ):
         raise TypeError("owner profile composition authority is incomplete")
     reads = build_owner_read_ports(
         household_id=household_id,
         async_uow_factory=async_uow_factory,
         clock=clock,
         keys=keys,
         auth=ports,
+        memory_queries=action_memory.memory_queries,
+        action_proposals=action_memory.action_proposals,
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

## apps/core/src/tuntun_core/adapters/sqlcipher/action_repositories.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/action_repositories.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/action_repositories.py
index e68437f..265bd7f 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/action_repositories.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/action_repositories.py
@@ -1,15 +1,16 @@
 from __future__ import annotations
 
 import base64
 import binascii
 import hmac
+import json
 from collections.abc import Callable, Mapping
 from typing import Literal, cast
 from uuid import UUID
 
 from tuntun_contracts.actions import ActionReceipt
 from tuntun_contracts.base import Commitment, canonical_bytes
 from tuntun_core.services.actions.proposals import (
     ActionIdempotencyScope,
     EncryptedActionProposal,
     PersistedActionProposal,
@@ -24,20 +25,21 @@ from tuntun_core.services.actions.receipts import (
 from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
 from tuntun_core.services.transactions.protocols import (
     AsyncUnitOfWorkProtocol,
     UnitOfWorkProtocol,
 )
 
 _HMAC_BYTES = 32
 _NONCE_ENVELOPE_BYTES = 24
 _WRAPPED_DEK_BYTES = 48
 _MAX_CIPHERTEXT_BYTES = 131_088
+_MAX_PACKED_ACTION_ROW_BYTES = 1_000_000
 
 
 class _FacadeFactory:
     def __init__(self, factory: Callable[[AsyncUnitOfWorkProtocol], object]) -> None:
         self._factory = factory
 
     def bind(self, uow: object) -> object:
         return self._factory(cast(AsyncUnitOfWorkProtocol, uow))
 
 
@@ -260,20 +262,103 @@ def _proposal_from_row(row: Mapping[str, object]) -> PersistedActionProposal:
         idempotency_key=_row_uuid(row, "idempotency_key"),
         policy_version=_row_text(row, "policy_version", maximum=128),
         required_assurance=assurance,
         status=status,
         execution_receipt_id=_optional_uuid(row, "execution_receipt_id"),
         created_at=parse_utc_storage(_row_text(row, "created_at", maximum=27)),
         expires_at=parse_utc_storage(_row_text(row, "expires_at", maximum=27)),
     )
 
 
+def _pack_action_proposal_values(row: Mapping[str, object]) -> bytes:
+    fields: list[list[object]] = []
+    for key, value in sorted(row.items()):
+        if type(key) is not str:
+            raise ValueError("action proposal row key is invalid")
+        if value is None:
+            encoded: list[object] = [key, "n"]
+        elif type(value) is str:
+            encoded = [key, "s", value]
+        elif type(value) is int:
+            encoded = [key, "i", value]
+        elif isinstance(value, (bytes, bytearray, memoryview)):
+            encoded = [key, "b", base64.b64encode(bytes(value)).decode("ascii")]
+        else:
+            raise ValueError("action proposal row scalar is invalid")
+        fields.append(encoded)
+    packed = json.dumps(fields, separators=(",", ":"), ensure_ascii=True).encode("ascii")
+    if len(packed) > _MAX_PACKED_ACTION_ROW_BYTES:
+        raise ValueError("action proposal row is too large")
+    return packed
+
+
+def _unpack_action_proposal_row(packed: bytes) -> dict[str, object]:
+    if type(packed) is not bytes or not 1 <= len(packed) <= _MAX_PACKED_ACTION_ROW_BYTES:
+        raise ValueError("packed action proposal row is invalid")
+    try:
+        fields = json.loads(packed.decode("ascii"))
+    except (UnicodeDecodeError, json.JSONDecodeError) as error:
+        raise ValueError("packed action proposal row is invalid") from error
+    if type(fields) is not list:
+        raise ValueError("packed action proposal row is invalid")
+    result: dict[str, object] = {}
+    for field in fields:
+        if (
+            type(field) is not list
+            or len(field) not in {2, 3}
+            or type(field[0]) is not str
+            or type(field[1]) is not str
+            or field[0] in result
+        ):
+            raise ValueError("packed action proposal row is invalid")
+        key, tag = field[0], field[1]
+        if tag == "n" and len(field) == 2:
+            value: object = None
+        elif len(field) == 3 and (
+            (tag == "s" and type(field[2]) is str) or (tag == "i" and type(field[2]) is int)
+        ):
+            value = field[2]
+        elif tag == "b" and len(field) == 3 and type(field[2]) is str:
+            encoded = field[2]
+            try:
+                value = base64.b64decode(encoded, validate=True)
+            except (ValueError, binascii.Error) as error:
+                raise ValueError("packed action proposal row is invalid") from error
+            if base64.b64encode(value).decode("ascii") != encoded:
+                raise ValueError("packed action proposal row is invalid")
+        else:
+            raise ValueError("packed action proposal row is invalid")
+        result[key] = value
+    return result
+
+
+def _pack_action_proposal_row(
+    tx: UnitOfWorkProtocol,
+    proposal_id: UUID,
+) -> bytes | None:
+    row = (
+        tx.exec_driver_sql(
+            "SELECT * FROM action_proposals WHERE id=?",
+            (str(proposal_id),),
+        )
+        .mappings()
+        .first()
+    )
+    if row is None:
+        return None
+    values = cast(Mapping[str, object], row)
+    for key in ("subject_authority_generation", "uncertainty_micros"):
+        if values.get(key) is not None:
+            _row_int(values, key)
+    return _pack_action_proposal_values(values)
+
+
 class SqlActionProposalRepository:
     def __init__(self, uow: AsyncUnitOfWorkProtocol) -> None:
         self._uow = uow
 
     async def find_scope_locked(
         self,
         scope: ActionIdempotencyScope,
     ) -> PersistedActionProposal | None:
         if (
             type(scope) is not tuple
@@ -291,31 +376,24 @@ class SqlActionProposalRepository:
                     "AND action_name=? AND resource_scope=? AND idempotency_key=?",
                     (str(scope[0]), scope[1], scope[2], str(scope[3])),
                 ).fetchone()
             )
         )
         return None if row is None else _proposal_from_row(row)
 
     async def lock(self, proposal_id: UUID) -> PersistedActionProposal:
         if type(proposal_id) is not UUID:
             raise TypeError("action proposal id must be an exact UUID")
-        row = await self._uow.run_sync(
-            lambda tx: _row_dict(
-                tx.exec_driver_sql(
-                    "SELECT * FROM action_proposals WHERE id=?",
-                    (str(proposal_id),),
-                ).fetchone()
-            )
-        )
-        if row is None:
+        packed = await self._uow.run_sync(lambda tx: _pack_action_proposal_row(tx, proposal_id))
+        if packed is None:
             raise KeyError(proposal_id)
-        return _proposal_from_row(row)
+        return _proposal_from_row(_unpack_action_proposal_row(packed))
 
     async def insert(self, proposal: PersistedActionProposal) -> None:
         if type(proposal) is not PersistedActionProposal:
             raise TypeError("persisted action proposal must be exact")
         changed = await self._uow.run_sync(lambda tx: _insert_proposal(tx, proposal))
         if changed != 1:
             raise RuntimeError("action_proposal_insert_lost_ownership")
 
     async def mark_executed(
         self,

## apps/core/src/tuntun_core/api/owner_reads.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/apps/core/src/tuntun_core/api/owner_reads.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/owner_reads.py
index 7ea5719..dfdd8d4 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/apps/core/src/tuntun_core/api/owner_reads.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/owner_reads.py
@@ -1,18 +1,18 @@
 from __future__ import annotations
 
 import re
 from collections.abc import Awaitable, Callable
 from dataclasses import dataclass, fields
 from datetime import datetime
 from enum import Enum
-from typing import Annotated
+from typing import Annotated, cast
 from uuid import UUID
 
 from fastapi import HTTPException, Request
 from pydantic import BeforeValidator, Field
 from tuntun_core.api.auth_dtos import PasskeyListView
 from tuntun_core.api.dtos import OwnerApiModel
 from tuntun_core.api.identity_memory_dtos import (
     EnrollmentView,
     MemoryBodyView,
     MemoryFilter,
@@ -327,24 +327,52 @@ async def require_exact_owner_memory_read(
     reader: MemoryReader,
     context: OwnerRequestContext,
     memory_handle: str,
 ) -> MemoryView:
     try:
         result = await reader(context, memory_handle)
     except Exception as error:
         raise owner_read_unavailable() from error
     if type(result) not in {OpaqueAdminMemoryView, MemoryBodyView}:
         raise owner_read_unavailable()
-    if type(result.memory_handle) is not str or result.memory_handle != memory_handle:
+    try:
+        result_handle = result.memory_handle
+    except Exception as error:
+        raise owner_read_unavailable() from error
+    if type(result_handle) is not str or result_handle != memory_handle:
+        raise owner_read_unavailable()
+    result_type = type(result)
+    if result_type is OpaqueAdminMemoryView:
+        rebuilt = _strict_reconstruct_memory_result(result, OpaqueAdminMemoryView)
+    else:
+        rebuilt = _strict_reconstruct_memory_result(result, MemoryBodyView)
+    if type(rebuilt.memory_handle) is not str or rebuilt.memory_handle != memory_handle:
         raise owner_read_unavailable()
     await revalidate_owner_request_context(request, context)
-    return result
+    return rebuilt
+
+
+def _strict_reconstruct_memory_result[
+    MemoryResult: OpaqueAdminMemoryView | MemoryBodyView | MemoryListView,
+](
+    result: MemoryResult,
+    model_type: type[MemoryResult],
+) -> MemoryResult:
+    try:
+        values = result.model_dump(mode="python", warnings="error")
+        rebuilt = model_type.model_validate(values, strict=True)
+        exact_result = type(rebuilt) is model_type and rebuilt == result
+    except Exception as error:
+        raise owner_read_unavailable() from error
+    if not exact_result:
+        raise owner_read_unavailable()
+    return cast(MemoryResult, rebuilt)
 
 
 async def require_exact_owner_filtered_read_model[
     FilterModel: OwnerApiModel,
     OwnerReadModel: OwnerApiModel,
 ](
     request: Request,
     reader: Callable[[OwnerRequestContext, FilterModel], Awaitable[OwnerReadModel]],
     context: OwnerRequestContext,
     filters: FilterModel,
@@ -357,20 +385,30 @@ async def require_exact_owner_filtered_read_model[
     except Exception as error:
         raise owner_read_unavailable() from error
     if type(result) is not model_type:
         raise owner_read_unavailable()
     try:
         items = item_sequence(result)
     except Exception as error:
         raise owner_read_unavailable() from error
     if type(items) is not tuple or any(type(item) not in item_types for item in items):
         raise owner_read_unavailable()
+    if model_type is MemoryListView:
+        memory_list = _strict_reconstruct_memory_result(
+            cast(MemoryListView, result),
+            MemoryListView,
+        )
+        if type(memory_list.items) is not tuple or any(
+            type(item) is not OpaqueAdminMemoryView for item in memory_list.items
+        ):
+            raise owner_read_unavailable()
+        result = cast(OwnerReadModel, memory_list)
     await revalidate_owner_request_context(request, context)
     return result
 
 
 def owner_read_unavailable() -> HTTPException:
     return HTTPException(
         status_code=503,
         detail={"code": "owner_read_unavailable"},
         headers={"Cache-Control": "no-store"},
     )

## tests/unit/identity/test_consent.py

(unchanged)

## tests/unit/identity/test_consent_current_assessment.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/tests/unit/identity/test_consent_current_assessment.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/identity/test_consent_current_assessment.py
index e69de29..f4033e2 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/tests/unit/identity/test_consent_current_assessment.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/identity/test_consent_current_assessment.py
@@ -0,0 +1,186 @@
+from __future__ import annotations
+
+from dataclasses import replace
+from datetime import timedelta, timezone
+from uuid import uuid4
+
+import pytest
+from tuntun_core.domain.profile import ConsentPurpose, ConsentReceipt
+from tuntun_core.services.identity.consent import (
+    ConsentCurrentAssessment,
+    ConsentDenied,
+    _subject_consent_receipt_fields,
+)
+
+
+def _receipt(env, child, **changes):
+    fields = dict(
+        household_id=child.household_id,
+        subject_id=child.id,
+        purpose=ConsentPurpose.CHILD_DURABLE_MEMORY,
+        actor_id=child.guardian_id,
+        guardian_id=child.guardian_id,
+        guardian_generation=child.guardian_generation,
+        granted=True,
+        policy_version="phase1-v1",
+        disclosure_version="phase1-disclosure-v1",
+        created_at=env.clock.now(),
+        expires_at=env.clock.now() + timedelta(days=1),
+    )
+    fields.update(changes)
+    key_id, signature = env.signer.sign_fields(
+        "subject_consent_receipt", _subject_consent_receipt_fields(**fields)
+    )
+    return ConsentReceipt(id=uuid4(), commitment_key_id=key_id, receipt_hmac=signature, **fields)
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "case", ["missing", "current", "unbounded", "future", "expired", "revoked", "guardian"]
+)
+async def test_authoritative_current_assessment(
+    identity_env, consent_service, consent_repository, child, case
+):
+    now = identity_env.clock.now()
+    changes = {
+        "unbounded": {"expires_at": None},
+        "future": {"created_at": now + timedelta(hours=1)},
+        "expired": {"expires_at": now},
+        "revoked": {"granted": False},
+        "guardian": {"guardian_generation": child.guardian_generation + 1},
+    }.get(case, {})
+    receipt = _receipt(identity_env, child, **changes)
+    if case != "missing":
+        await consent_repository.install_latest(receipt)
+    async with identity_env.uow_factory() as uow:
+        assessment = await consent_service.assess_current_in_uow(
+            uow, child.id, ConsentPurpose.CHILD_DURABLE_MEMORY, now
+        )
+        await uow.rollback()
+    current = case in {"current", "unbounded"}
+    assert assessment.current_receipt == (receipt if current else None)
+    assert assessment.denial_reason == (
+        None
+        if current
+        else "current_primary_guardian_consent_required"
+        if case == "guardian"
+        else "current_consent_required"
+    )
+    assert assessment.next_change_at == (
+        receipt.expires_at if current else receipt.created_at if case == "future" else None
+    )
+
+
+@pytest.mark.asyncio
+async def test_future_latest_never_falls_back_to_older_current(
+    identity_env, consent_service, consent_repository, child
+):
+    now = identity_env.clock.now()
+    await consent_repository.install_latest(_receipt(identity_env, child))
+    future = _receipt(identity_env, child, created_at=now + timedelta(hours=1))
+    await consent_repository.install_latest(future)
+    async with identity_env.uow_factory() as uow:
+        assessment = await consent_service.assess_current_in_uow(uow, child.id, future.purpose, now)
+        await uow.rollback()
+    assert assessment.current_receipt is None
+    assert assessment.next_change_at == future.created_at
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "change",
+    [
+        "household_id",
+        "subject_id",
+        "purpose",
+        "receipt_hmac",
+        "guardian_generation",
+        "granted",
+        "created_at",
+    ],
+)
+async def test_assessment_rejects_corrupt_or_wrong_scope_receipt(
+    identity_env, consent_service, consent_repository, child, monkeypatch, change
+):
+    changes = {
+        "household_id": uuid4(),
+        "subject_id": uuid4(),
+        "purpose": ConsentPurpose.FACE,
+        "receipt_hmac": b"x" * 32,
+        "guardian_generation": True,
+        "granted": 1,
+        "created_at": identity_env.clock.now().astimezone(timezone(timedelta(hours=1))),
+    }
+    receipt = _receipt(identity_env, child).model_copy(update={change: changes[change]})
+
+    async def wrong_latest(*_args):
+        return receipt
+
+    monkeypatch.setattr(consent_repository, "latest", wrong_latest)
+    async with identity_env.uow_factory() as uow:
+        with pytest.raises((ConsentDenied, ValueError, TypeError)):
+            await consent_service.assess_current_in_uow(
+                uow, child.id, ConsentPurpose.CHILD_DURABLE_MEMORY, identity_env.clock.now()
+            )
+        await uow.rollback()
+
+
+@pytest.mark.asyncio
+async def test_assessment_child_purpose_rejects_adult(identity_env, consent_service, adult_a):
+    async with identity_env.uow_factory() as uow:
+        with pytest.raises(ConsentDenied, match="child_durable_memory_guardian_consent_required"):
+            await consent_service.assess_current_in_uow(
+                uow, adult_a.id, ConsentPurpose.CHILD_DURABLE_MEMORY, identity_env.clock.now()
+            )
+        await uow.rollback()
+
+
+def test_assessment_requires_exclusive_exact_immutable_fields(identity_env, child):
+    receipt = _receipt(identity_env, child)
+    current = ConsentCurrentAssessment(receipt, None, receipt.expires_at)
+    maximum = replace(
+        current, current_receipt=receipt.model_copy(update={"guardian_generation": 2**53 - 1})
+    )
+    assert maximum.current_receipt.guardian_generation == 2**53 - 1
+    for changes in (
+        {"denial_reason": "current_consent_required"},
+        {"current_receipt": None},
+        {"next_change_at": None},
+        {"next_change_at": receipt.created_at.replace(tzinfo=None)},
+        {"current_receipt": receipt.model_copy(update={"granted": 1})},
+        {"current_receipt": receipt.model_copy(update={"guardian_generation": True})},
+        {"current_receipt": receipt.model_copy(update={"guardian_generation": 2**53})},
+    ):
+        with pytest.raises((TypeError, ValueError)):
+            replace(current, **changes)
+    with pytest.raises(ValueError):
+        ConsentCurrentAssessment(None, "unexpected", None)
+    with pytest.raises(ValueError):
+        ConsentCurrentAssessment(
+            None, "current_primary_guardian_consent_required", receipt.expires_at
+        )
+    with pytest.raises(ValueError):
+        ConsentCurrentAssessment(
+            receipt.model_copy(update={"expires_at": receipt.created_at}), None, receipt.created_at
+        )
+
+
+@pytest.mark.asyncio
+async def test_corrupt_future_is_authenticated_but_legacy_order_is_preserved(
+    identity_env, consent_service, consent_repository, child
+):
+    receipt = _receipt(
+        identity_env, child, created_at=identity_env.clock.now() + timedelta(hours=1)
+    )
+    receipt = receipt.model_copy(update={"receipt_hmac": b"x" * 32})
+    await consent_repository.install_latest(receipt)
+    async with identity_env.uow_factory() as uow:
+        with pytest.raises(ConsentDenied, match="^consent_receipt_hmac_invalid$"):
+            await consent_service.assess_current_in_uow(
+                uow, child.id, receipt.purpose, identity_env.clock.now()
+            )
+        with pytest.raises(ConsentDenied, match="^current_consent_required$"):
+            await consent_service.require_current_in_uow(
+                uow, child.id, receipt.purpose, identity_env.clock.now()
+            )
+        await uow.rollback()

## tests/unit/api/test_owner_memory_tokens.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/tests/unit/api/test_owner_memory_tokens.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_memory_tokens.py
index e69de29..9dd958c 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/tests/unit/api/test_owner_memory_tokens.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_memory_tokens.py
@@ -0,0 +1,728 @@
+from __future__ import annotations
+
+import base64
+import importlib
+import importlib.util
+import re
+from dataclasses import replace
+from datetime import UTC, datetime, timedelta, timezone
+from types import ModuleType
+from typing import Any, cast
+from uuid import UUID
+
+import pytest
+from cryptography.hazmat.primitives import hashes, hmac
+from cryptography.hazmat.primitives.ciphers.aead import AESGCM
+from cryptography.hazmat.primitives.kdf.hkdf import HKDF
+from pydantic import TypeAdapter
+from tuntun_contracts.base import canonical_mapping_bytes
+from tuntun_contracts.policy import AdminSessionPrincipal
+from tuntun_core.api.identity_memory_dtos import (
+    MemoryFilter,
+    OpaqueMemoryHandle,
+    OpaqueParticipantHandle,
+    OpaqueProfileHandle,
+    OwnerApiCursor,
+)
+from tuntun_core.api.owner_auth import OwnerRequestContext
+from tuntun_core.services.storage_time import utc_storage
+
+MODULE_NAME = "tuntun_core.adapters.sqlcipher.owner_memory_tokens"
+HOUSEHOLD_ID = UUID(int=1)
+ADMIN_SESSION_ID = UUID(int=2)
+OWNER_SUBJECT_ID = UUID(int=3)
+MEMORY_ID = UUID(int=4)
+MEMORY_SUBJECT_ID = UUID(int=5)
+PROFILE_ID = UUID(int=6)
+PARTICIPANT_ID = UUID(int=7)
+SOURCE_ROOT = bytes(range(32))
+SOURCE_KEY_ID = "owner-memory-source-v1"
+NOW = datetime(2026, 9, 20, 12, 0, tzinfo=UTC)
+HKDF_SALT = b"TunTun/owner-memory/key-split/v1"
+HANDLE_INFO = b"TunTun/owner-memory-handle-aead"
+CURSOR_INFO = b"TunTun/owner-memory-cursor-aead"
+PROFILE_REF_INFO = b"TunTun/owner-memory-profile-ref-hmac"
+PARTICIPANT_REF_INFO = b"TunTun/owner-memory-participant-ref-hmac"
+HANDLE_PURPOSE = "owner.memory.detail.handle.v1"
+CURSOR_PURPOSE = "owner.memory-list.cursor.v1"
+PROFILE_REF_PURPOSE = "owner.memory.content.profile-ref.v1"
+PARTICIPANT_REF_PURPOSE = "owner.memory.content.participant-ref.v1"
+ORDER = "created_at,memory_id:asc:v1"
+
+
+def _module() -> ModuleType:
+    module_spec = importlib.util.find_spec(MODULE_NAME)
+    assert module_spec is not None, "owner memory token implementation is required"
+    return importlib.import_module(MODULE_NAME)
+
+
+def _principal(**changes: object) -> AdminSessionPrincipal:
+    values: dict[str, object] = {
+        "admin_session_id": ADMIN_SESSION_ID,
+        "household_id": HOUSEHOLD_ID,
+        "subject_id": OWNER_SUBJECT_ID,
+        "owner_generation": 7,
+        "profile_version": 8,
+        "session_version": 9,
+        "access_mode": "loopback",
+        "authenticated_at": NOW - timedelta(minutes=5),
+        "idle_expires_at": NOW + timedelta(minutes=15),
+        "absolute_expires_at": NOW + timedelta(hours=1),
+    }
+    values.update(changes)
+    return AdminSessionPrincipal.model_validate(values)
+
+
+def _context(**principal_changes: object) -> OwnerRequestContext:
+    return OwnerRequestContext(principal=_principal(**principal_changes))
+
+
+def _filters(**changes: object) -> MemoryFilter:
+    values: dict[str, object] = {
+        "profile_id": PROFILE_ID,
+        "kinds": ("semantic", "episodic"),
+        "states": ("active", "expired"),
+        "sensitivity_bands": ("personal", "high"),
+        "consent_health": ("current", "blocked"),
+        "created_after": NOW - timedelta(days=30),
+        "created_before": NOW + timedelta(days=30),
+        "review_before": NOW + timedelta(days=40),
+        "expires_before": NOW + timedelta(days=50),
+        "limit": 25,
+        "cursor": None,
+    }
+    values.update(changes)
+    return MemoryFilter.model_validate(values)
+
+
+def _target(**changes: object) -> Any:
+    module = _module()
+    values: dict[str, object] = {
+        "memory_id": MEMORY_ID,
+        "subject_id": MEMORY_SUBJECT_ID,
+        "version": 11,
+    }
+    values.update(changes)
+    return module.MemoryHandleTarget(**values)
+
+
+def _boundary(**changes: object) -> Any:
+    module = _module()
+    values: dict[str, object] = {"created_at": NOW, "memory_id": MEMORY_ID}
+    values.update(changes)
+    return module.MemoryPageBoundary(**values)
+
+
+def _cipher(
+    *,
+    root: bytes = SOURCE_ROOT,
+    source_key_id: str = SOURCE_KEY_ID,
+    household_id: UUID = HOUSEHOLD_ID,
+) -> Any:
+    module = _module()
+    return module.OwnerMemoryTokenCipher(
+        root,
+        source_key_id=source_key_id,
+        household_id=household_id,
+    )
+
+
+def _derive(info: bytes, *, root: bytes = SOURCE_ROOT) -> bytes:
+    return HKDF(
+        algorithm=hashes.SHA256(),
+        length=32,
+        salt=HKDF_SALT,
+        info=info,
+    ).derive(root)
+
+
+def _common_aad(
+    context: OwnerRequestContext,
+    purpose: str,
+    *,
+    source_key_id: str = SOURCE_KEY_ID,
+) -> dict[str, object]:
+    principal = context.principal
+    return {
+        "absolute_expires_at": utc_storage(principal.absolute_expires_at),
+        "access_mode": principal.access_mode,
+        "admin_session_id": str(principal.admin_session_id),
+        "authenticated_at": utc_storage(principal.authenticated_at),
+        "household_id": str(principal.household_id),
+        "lan_origin_generation": context.lan_origin_generation,
+        "owner_generation": principal.owner_generation,
+        "profile_version": principal.profile_version,
+        "purpose": purpose,
+        "session_version": principal.session_version,
+        "source_key_id": source_key_id,
+        "subject_id": str(principal.subject_id),
+    }
+
+
+def _cursor_aad(
+    context: OwnerRequestContext,
+    filters: MemoryFilter,
+    *,
+    purpose: str = CURSOR_PURPOSE,
+) -> bytes:
+    return canonical_mapping_bytes(
+        _common_aad(context, purpose)
+        | {
+            "consent_health": sorted(filters.consent_health),
+            "created_after": (
+                None if filters.created_after is None else utc_storage(filters.created_after)
+            ),
+            "created_before": (
+                None if filters.created_before is None else utc_storage(filters.created_before)
+            ),
+            "expires_before": (
+                None if filters.expires_before is None else utc_storage(filters.expires_before)
+            ),
+            "kinds": sorted(filters.kinds),
+            "limit": filters.limit,
+            "order": ORDER,
+            "profile_id": None if filters.profile_id is None else str(filters.profile_id),
+            "review_before": (
+                None if filters.review_before is None else utc_storage(filters.review_before)
+            ),
+            "sensitivity_bands": sorted(filters.sensitivity_bands),
+            "states": sorted(filters.states),
+        }
+    )
+
+
+def _decode_handle(handle: str) -> bytes:
+    encoded = handle.removeprefix("memh_v1_")
+    return base64.b32decode(encoded + "=" * (-len(encoded) % 8))
+
+
+def _decode_cursor(cursor: str) -> bytes:
+    return base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4))
+
+
+def _controlled_handle(plaintext: bytes, *, purpose: str = HANDLE_PURPOSE) -> str:
+    nonce = bytes(range(12))
+    encrypted = AESGCM(_derive(HANDLE_INFO)).encrypt(
+        nonce,
+        plaintext,
+        canonical_mapping_bytes(_common_aad(_context(), purpose)),
+    )
+    return "memh_v1_" + base64.b32encode(nonce + encrypted).rstrip(b"=").decode("ascii")
+
+
+def _controlled_cursor(plaintext: bytes, *, purpose: str = CURSOR_PURPOSE) -> str:
+    nonce = bytes(range(12))
+    encrypted = AESGCM(_derive(CURSOR_INFO)).encrypt(
+        nonce,
+        plaintext,
+        _cursor_aad(_context(), _filters(), purpose=purpose),
+    )
+    return base64.urlsafe_b64encode(nonce + encrypted).rstrip(b"=").decode("ascii")
+
+
+def _assert_memory_invalid(
+    cipher: Any,
+    handle: object,
+    *,
+    context: Any | None = None,
+) -> None:
+    with pytest.raises(PermissionError) as caught:
+        cipher.open_memory(context or _context(), handle)
+    assert caught.value.args == ("owner_memory_token_invalid",)
+
+
+def _assert_cursor_invalid(
+    cipher: Any,
+    cursor: object,
+    *,
+    context: Any | None = None,
+    filters: Any | None = None,
+) -> None:
+    with pytest.raises(PermissionError) as caught:
+        cipher.open_cursor(context or _context(), filters or _filters(), cursor)
+    assert caught.value.args == ("owner_memory_token_invalid",)
+
+
+def test_real_aead_roundtrips_have_exact_shapes_random_nonces_and_dto_compatibility() -> None:
+    cipher = _cipher()
+    context = _context()
+    target = _target()
+    filters = _filters()
+    boundary = _boundary()
+
+    handle = cipher.seal_memory(context, target)
+    second_handle = cipher.seal_memory(context, target)
+    cursor = cipher.seal_cursor(context, filters, boundary)
+    second_cursor = cipher.seal_cursor(context, filters, boundary)
+    profile_ref = cipher.profile_ref(context, target, PROFILE_ID)
+    participant_ref = cipher.participant_ref(context, target, PARTICIPANT_ID)
+
+    assert len(handle) == 119
+    assert re.fullmatch(r"memh_v1_[A-Z2-7]{111}", handle)
+    assert len(_decode_handle(handle)) == 69
+    assert cipher.open_memory(context, handle) == target
+    assert handle != second_handle
+    assert _decode_handle(handle)[:12] != _decode_handle(second_handle)[:12]
+    assert len(cursor) == 96
+    assert re.fullmatch(r"[A-Za-z0-9_-]{96}", cursor)
+    assert len(_decode_cursor(cursor)) == 72
+    assert cipher.open_cursor(context, filters, cursor) == boundary
+    assert cursor != second_cursor
+    assert _decode_cursor(cursor)[:12] != _decode_cursor(second_cursor)[:12]
+    assert re.fullmatch(r"profh_v1_[0-9a-f]{64}", profile_ref)
+    assert re.fullmatch(r"parth_v1_[0-9a-f]{64}", participant_ref)
+    assert len(profile_ref) == len(participant_ref) == 73
+    assert TypeAdapter(OpaqueMemoryHandle).validate_python(handle, strict=True) == handle
+    assert TypeAdapter(OwnerApiCursor).validate_python(cursor, strict=True) == cursor
+    assert TypeAdapter(OpaqueProfileHandle).validate_python(profile_ref, strict=True) == profile_ref
+    assert (
+        TypeAdapter(OpaqueParticipantHandle).validate_python(participant_ref, strict=True)
+        == participant_ref
+    )
+
+
+def test_handle_and_cursor_encrypt_the_exact_canonical_plaintext_and_aad() -> None:
+    context = _context()
+    target = _target()
+    filters = _filters()
+    boundary = _boundary()
+    cipher = _cipher()
+
+    handle_raw = _decode_handle(cipher.seal_memory(context, target))
+    handle_plaintext = AESGCM(_derive(HANDLE_INFO)).decrypt(
+        handle_raw[:12],
+        handle_raw[12:],
+        canonical_mapping_bytes(_common_aad(context, HANDLE_PURPOSE)),
+    )
+    cursor_raw = _decode_cursor(cipher.seal_cursor(context, filters, boundary))
+    cursor_plaintext = AESGCM(_derive(CURSOR_INFO)).decrypt(
+        cursor_raw[:12],
+        cursor_raw[12:],
+        _cursor_aad(context, filters),
+    )
+
+    assert handle_plaintext == (
+        b"\x01" + target.memory_id.bytes + target.subject_id.bytes + (11).to_bytes(8, "big")
+    )
+    assert cursor_plaintext == b"\x01" + utc_storage(NOW).encode("ascii") + MEMORY_ID.bytes
+
+
+def test_references_are_exact_deterministic_purpose_separated_hmacs() -> None:
+    cipher = _cipher()
+    context = _context()
+    target = _target()
+    common_parent = {
+        "memory_id": str(target.memory_id),
+        "memory_subject_id": str(target.subject_id),
+        "memory_version": target.version,
+    }
+
+    profile_mac = hmac.HMAC(_derive(PROFILE_REF_INFO), hashes.SHA256())
+    profile_mac.update(
+        canonical_mapping_bytes(
+            _common_aad(context, PROFILE_REF_PURPOSE)
+            | common_parent
+            | {"referenced_id": str(PROFILE_ID)}
+        )
+    )
+    participant_mac = hmac.HMAC(_derive(PARTICIPANT_REF_INFO), hashes.SHA256())
+    participant_mac.update(
+        canonical_mapping_bytes(
+            _common_aad(context, PARTICIPANT_REF_PURPOSE)
+            | common_parent
+            | {"referenced_id": str(PARTICIPANT_ID)}
+        )
+    )
+
+    assert cipher.profile_ref(context, target, PROFILE_ID) == (
+        "profh_v1_" + profile_mac.finalize().hex()
+    )
+    assert cipher.participant_ref(context, target, PARTICIPANT_ID) == (
+        "parth_v1_" + participant_mac.finalize().hex()
+    )
+    assert cipher.profile_ref(context, target, PROFILE_ID) == cipher.profile_ref(
+        context, target, PROFILE_ID
+    )
+    assert cipher.profile_ref(context, target, PROFILE_ID) != cipher.participant_ref(
+        context, target, PROFILE_ID
+    )
+    assert cipher.profile_ref(context, target, PROFILE_ID) != cipher.profile_ref(
+        context, _target(memory_id=UUID(int=99)), PROFILE_ID
+    )
+    assert cipher.profile_ref(context, target, PROFILE_ID) != cipher.profile_ref(
+        _context(admin_session_id=UUID(int=100)), target, PROFILE_ID
+    )
+
+
+@pytest.mark.parametrize("offset", (0, 12, 68))
+def test_handle_rejects_modified_nonce_ciphertext_and_tag(offset: int) -> None:
+    cipher = _cipher()
+    raw = bytearray(_decode_handle(cipher.seal_memory(_context(), _target())))
+    raw[offset] ^= 1
+    changed = "memh_v1_" + base64.b32encode(raw).rstrip(b"=").decode("ascii")
+
+    _assert_memory_invalid(cipher, changed)
+
+
+@pytest.mark.parametrize("offset", (0, 12, 71))
+def test_cursor_rejects_modified_nonce_ciphertext_and_tag(offset: int) -> None:
+    cipher = _cipher()
+    raw = bytearray(_decode_cursor(cipher.seal_cursor(_context(), _filters(), _boundary())))
+    raw[offset] ^= 1
+    changed = base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")
+
+    _assert_cursor_invalid(cipher, changed)
+
+
+def test_handle_rejects_noncanonical_base32_tail_bits() -> None:
+    cipher = _cipher()
+    handle = cipher.seal_memory(_context(), _target())
+    encoded = handle[8:]
+    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567"
+    original_index = alphabet.index(encoded[-1])
+    changed_index = original_index ^ 1
+    changed = handle[:-1] + alphabet[changed_index]
+
+    assert _decode_handle(changed) == _decode_handle(handle)
+    _assert_memory_invalid(cipher, changed)
+
+
+@pytest.mark.parametrize(
+    "handle",
+    (
+        "memh_v1_" + "A" * 110,
+        "memh_v1_" + "A" * 112,
+        "memh_v1_" + "A" * 110 + "=",
+        "memh_v1_" + "A" * 110 + "0",
+        "memh_v1_" + "a" * 111,
+        "wrong_v1_" + "A" * 111,
+        type("DerivedHandle", (str,), {})("memh_v1_" + "A" * 111),
+        b"memh_v1_" + b"A" * 111,
+    ),
+)
+def test_handle_rejects_wrong_size_padding_alphabet_prefix_and_nonexact_text(
+    handle: object,
+) -> None:
+    _assert_memory_invalid(_cipher(), handle)
+
+
+@pytest.mark.parametrize(
+    "cursor",
+    (
+        "A" * 95,
+        "A" * 97,
+        "A" * 95 + "=",
+        "A" * 95 + "+",
+        "A" * 95 + "/",
+        "A" * 95 + "é",
+        type("DerivedCursor", (str,), {})("A" * 96),
+        b"A" * 96,
+    ),
+)
+def test_cursor_rejects_wrong_size_padding_alphabet_and_nonexact_text(cursor: object) -> None:
+    _assert_cursor_invalid(_cipher(), cursor)
+
+
+@pytest.mark.parametrize(
+    "plaintext",
+    (
+        b"\x02" + MEMORY_ID.bytes + MEMORY_SUBJECT_ID.bytes + (11).to_bytes(8, "big"),
+        b"\x01" + MEMORY_ID.bytes + MEMORY_SUBJECT_ID.bytes + (0).to_bytes(8, "big"),
+        b"\x01" + MEMORY_ID.bytes + MEMORY_SUBJECT_ID.bytes + (2**53).to_bytes(8, "big"),
+        b"x" * 40,
+        b"x" * 42,
+    ),
+)
+def test_handle_rejects_authenticated_wrong_version_domain_and_payload_size(
+    plaintext: bytes,
+) -> None:
+    _assert_memory_invalid(_cipher(), _controlled_handle(plaintext))
+
+
+@pytest.mark.parametrize(
+    "plaintext",
+    (
+        b"\x02" + utc_storage(NOW).encode("ascii") + MEMORY_ID.bytes,
+        b"\x01" + b"2026-09-20T12:00:00.00000XZ" + MEMORY_ID.bytes,
+        b"\x01" + utc_storage(NOW).encode("ascii") + MEMORY_ID.bytes[:-1],
+        b"\x01" + utc_storage(NOW).encode("ascii") + MEMORY_ID.bytes + b"x",
+    ),
+)
+def test_cursor_rejects_authenticated_wrong_version_time_and_payload_size(
+    plaintext: bytes,
+) -> None:
+    _assert_cursor_invalid(_cipher(), _controlled_cursor(plaintext))
+
+
+def test_tokens_reject_authenticated_wrong_purpose() -> None:
+    handle_plaintext = b"\x01" + MEMORY_ID.bytes + MEMORY_SUBJECT_ID.bytes + (11).to_bytes(8, "big")
+    cursor_plaintext = b"\x01" + utc_storage(NOW).encode("ascii") + MEMORY_ID.bytes
+
+    _assert_memory_invalid(
+        _cipher(),
+        _controlled_handle(handle_plaintext, purpose=CURSOR_PURPOSE),
+    )
+    _assert_cursor_invalid(
+        _cipher(),
+        _controlled_cursor(cursor_plaintext, purpose=HANDLE_PURPOSE),
+    )
+
+
+@pytest.mark.parametrize(
+    "principal_changes",
+    (
+        {"household_id": UUID(int=20)},
+        {"admin_session_id": UUID(int=21)},
+        {"subject_id": UUID(int=22)},
+        {"owner_generation": 70},
+        {"profile_version": 80},
+        {"session_version": 90},
+        {"authenticated_at": NOW - timedelta(minutes=10)},
+        {"absolute_expires_at": NOW + timedelta(hours=2)},
+    ),
+)
+def test_handle_binds_every_stable_principal_field(
+    principal_changes: dict[str, object],
+) -> None:
+    handle = _cipher().seal_memory(_context(), _target())
+
+    _assert_memory_invalid(_cipher(), handle, context=_context(**principal_changes))
+
+
+@pytest.mark.parametrize(
+    ("codec_changes", "principal_changes"),
+    (
+        ({"root": bytes(reversed(range(32)))}, {}),
+        ({"source_key_id": "owner-memory-source-v2"}, {}),
+        ({"household_id": UUID(int=30)}, {"household_id": UUID(int=30)}),
+    ),
+)
+def test_handle_binds_root_source_key_identity_and_configured_household(
+    codec_changes: dict[str, object],
+    principal_changes: dict[str, object],
+) -> None:
+    handle = _cipher().seal_memory(_context(), _target())
+
+    _assert_memory_invalid(
+        _cipher(**cast(Any, codec_changes)),
+        handle,
+        context=_context(**principal_changes),
+    )
+
+
+@pytest.mark.parametrize(
+    "filter_changes",
+    (
+        {"profile_id": UUID(int=40)},
+        {"kinds": ("working",)},
+        {"states": ("pending_delete",)},
+        {"sensitivity_bands": ("low",)},
+        {"consent_health": ("unavailable",)},
+        {"created_after": NOW - timedelta(days=31)},
+        {"created_before": NOW + timedelta(days=31)},
+        {"review_before": NOW + timedelta(days=41)},
+        {"expires_before": NOW + timedelta(days=51)},
+        {"limit": 26},
+    ),
+)
+def test_cursor_binds_each_actual_non_cursor_filter_field(
+    filter_changes: dict[str, object],
+) -> None:
+    cursor = _cipher().seal_cursor(_context(), _filters(), _boundary())
+
+    _assert_cursor_invalid(_cipher(), cursor, filters=_filters(**filter_changes))
+
+
+def test_cursor_accepts_reordered_set_like_filters_equivalent_timezones_and_new_cursor() -> None:
+    cipher = _cipher()
+    original = _filters()
+    cursor = cipher.seal_cursor(_context(), original, _boundary())
+    plus_eight = timezone(timedelta(hours=8))
+    equivalent = _filters(
+        kinds=tuple(reversed(original.kinds)),
+        states=tuple(reversed(original.states)),
+        sensitivity_bands=tuple(reversed(original.sensitivity_bands)),
+        consent_health=tuple(reversed(original.consent_health)),
+        created_after=cast(datetime, original.created_after).astimezone(plus_eight),
+        created_before=cast(datetime, original.created_before).astimezone(plus_eight),
+        review_before=cast(datetime, original.review_before).astimezone(plus_eight),
+        expires_before=cast(datetime, original.expires_before).astimezone(plus_eight),
+        cursor="previous-page-token",
+    )
+    equivalent_context = _context(
+        authenticated_at=_principal().authenticated_at.astimezone(plus_eight),
+        absolute_expires_at=_principal().absolute_expires_at.astimezone(plus_eight),
+        idle_expires_at=_principal().idle_expires_at.astimezone(plus_eight),
+    )
+
+    assert cipher.open_cursor(equivalent_context, equivalent, cursor) == _boundary()
+
+
+def test_tokens_exclude_only_moving_idle_expiry_from_context_scope() -> None:
+    cipher = _cipher()
+    context = _context()
+    handle = cipher.seal_memory(context, _target())
+    cursor = cipher.seal_cursor(context, _filters(), _boundary())
+    changed_context = _context(idle_expires_at=NOW + timedelta(minutes=30))
+
+    assert cipher.open_memory(changed_context, handle) == _target()
+    assert cipher.open_cursor(changed_context, _filters(), cursor) == _boundary()
+
+
+@pytest.mark.parametrize(
+    ("root", "source_key_id", "household_id"),
+    (
+        (b"short", SOURCE_KEY_ID, HOUSEHOLD_ID),
+        (bytearray(SOURCE_ROOT), SOURCE_KEY_ID, HOUSEHOLD_ID),
+        (SOURCE_ROOT, "short", HOUSEHOLD_ID),
+        (SOURCE_ROOT, "bad key identity", HOUSEHOLD_ID),
+        (SOURCE_ROOT, "a" * 129, HOUSEHOLD_ID),
+        (SOURCE_ROOT, type("DerivedKeyId", (str,), {})(SOURCE_KEY_ID), HOUSEHOLD_ID),
+        (SOURCE_ROOT, SOURCE_KEY_ID, "not-a-uuid"),
+    ),
+)
+def test_cipher_rejects_invalid_construction_inputs(
+    root: object,
+    source_key_id: object,
+    household_id: object,
+) -> None:
+    module = _module()
+    with pytest.raises((TypeError, ValueError)):
+        module.OwnerMemoryTokenCipher(
+            cast(Any, root),
+            source_key_id=cast(Any, source_key_id),
+            household_id=cast(Any, household_id),
+        )
+
+
+@pytest.mark.parametrize("version", (True, False, 0, -1, 2**53, "11"))
+def test_target_rejects_bool_nonpositive_overflow_and_noninteger_versions(version: object) -> None:
+    with pytest.raises((TypeError, ValueError)):
+        _target(version=version)
+
+
+@pytest.mark.parametrize(
+    ("memory_id", "subject_id"),
+    ((str(MEMORY_ID), MEMORY_SUBJECT_ID), (MEMORY_ID, str(MEMORY_SUBJECT_ID))),
+)
+def test_target_rejects_nonexact_uuid_fields(memory_id: object, subject_id: object) -> None:
+    with pytest.raises(TypeError):
+        _target(memory_id=memory_id, subject_id=subject_id)
+
+
+@pytest.mark.parametrize(
+    ("created_at", "memory_id"),
+    (
+        ("2026-09-20T12:00:00.000000Z", MEMORY_ID),
+        (NOW.replace(tzinfo=None), MEMORY_ID),
+        (NOW, str(MEMORY_ID)),
+    ),
+)
+def test_boundary_rejects_nonexact_naive_time_and_uuid_fields(
+    created_at: object,
+    memory_id: object,
+) -> None:
+    with pytest.raises((TypeError, ValueError)):
+        _boundary(created_at=created_at, memory_id=memory_id)
+
+
+def test_boundary_types_are_frozen_slotted_and_preserve_arbitrary_uuid_bytes() -> None:
+    target = _target(memory_id=UUID(bytes=b"\xff" * 16), subject_id=UUID(bytes=b"\xfe" * 16))
+    boundary = _boundary(memory_id=UUID(bytes=b"\xfd" * 16))
+    cipher = _cipher()
+
+    assert cipher.open_memory(_context(), cipher.seal_memory(_context(), target)) == target
+    assert (
+        cipher.open_cursor(
+            _context(), _filters(), cipher.seal_cursor(_context(), _filters(), boundary)
+        )
+        == boundary
+    )
+    with pytest.raises((AttributeError, TypeError)):
+        replace(target, version=cast(Any, True))
+    with pytest.raises((AttributeError, TypeError)):
+        replace(boundary, created_at=cast(Any, NOW.replace(tzinfo=None)))
+    with pytest.raises((AttributeError, TypeError)):
+        target.extra = True
+    with pytest.raises((AttributeError, TypeError)):
+        boundary.extra = True
+
+
+def test_seal_and_refs_revalidate_mutated_target_boundary_and_reference_ids() -> None:
+    cipher = _cipher()
+    target = _target()
+    boundary = _boundary()
+    object.__setattr__(target, "version", True)
+    object.__setattr__(boundary, "created_at", NOW.replace(tzinfo=None))
+
+    with pytest.raises((TypeError, ValueError)):
+        cipher.seal_memory(_context(), target)
+    with pytest.raises((TypeError, ValueError)):
+        cipher.seal_cursor(_context(), _filters(), boundary)
+    with pytest.raises((TypeError, ValueError)):
+        cipher.profile_ref(_context(), target, PROFILE_ID)
+    with pytest.raises(TypeError):
+        cipher.profile_ref(_context(), _target(), cast(Any, str(PROFILE_ID)))
+    with pytest.raises(TypeError):
+        cipher.participant_ref(_context(), _target(), cast(Any, str(PARTICIPANT_ID)))
+
+
+def test_seal_rejects_invalid_constructed_context_filter_and_naive_filter_time() -> None:
+    cipher = _cipher()
+    invalid_principal = AdminSessionPrincipal.model_construct(
+        **(_principal().model_dump(mode="python") | {"owner_generation": "7"})
+    )
+    invalid_context = object.__new__(OwnerRequestContext)
+    object.__setattr__(invalid_context, "principal", invalid_principal)
+    object.__setattr__(invalid_context, "lan_origin_generation", None)
+    duplicate_filter = MemoryFilter.model_construct(
+        **(_filters().__dict__ | {"kinds": ("semantic", "semantic")})
+    )
+    naive_filter = MemoryFilter.model_construct(
+        **(_filters().__dict__ | {"created_after": NOW.replace(tzinfo=None)})
+    )
+
+    with pytest.raises((TypeError, ValueError)):
+        cipher.seal_memory(invalid_context, _target())
+    with pytest.raises((TypeError, ValueError)):
+        cipher.seal_cursor(_context(), duplicate_filter, _boundary())
+    with pytest.raises((TypeError, ValueError)):
+        cipher.seal_cursor(_context(), naive_filter, _boundary())
+
+
+@pytest.mark.parametrize(
+    ("access_mode", "lan_origin_generation"),
+    (("lan_https", None), ("loopback", 2)),
+)
+def test_all_operations_reject_lan_context(
+    access_mode: str,
+    lan_origin_generation: int | None,
+) -> None:
+    principal = _principal(access_mode=access_mode)
+    context = object.__new__(OwnerRequestContext)
+    object.__setattr__(context, "principal", principal)
+    object.__setattr__(context, "lan_origin_generation", lan_origin_generation)
+    cipher = _cipher()
+
+    with pytest.raises((TypeError, ValueError)):
+        cipher.seal_memory(context, _target())
+    with pytest.raises((TypeError, ValueError)):
+        cipher.seal_cursor(context, _filters(), _boundary())
+    with pytest.raises((TypeError, ValueError)):
+        cipher.profile_ref(context, _target(), PROFILE_ID)
+    with pytest.raises((TypeError, ValueError)):
+        cipher.participant_ref(context, _target(), PARTICIPANT_ID)
+
+
+def test_open_collapses_invalid_context_filter_and_authenticated_payload_detail() -> None:
+    cipher = _cipher()
+    handle = cipher.seal_memory(_context(), _target())
+    cursor = cipher.seal_cursor(_context(), _filters(), _boundary())
+    invalid_filter = MemoryFilter.model_construct(**(_filters().__dict__ | {"limit": "25"}))
+    invalid_context = object.__new__(OwnerRequestContext)
+    object.__setattr__(invalid_context, "principal", _principal())
+
+    _assert_memory_invalid(cipher, handle, context=invalid_context)
+    _assert_cursor_invalid(cipher, cursor, filters=invalid_filter)
+    _assert_memory_invalid(cipher, _controlled_handle(b"x" * 41))
+    _assert_cursor_invalid(cipher, _controlled_cursor(b"x" * 44))

## tests/unit/api/test_owner_read_composition.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/tests/unit/api/test_owner_read_composition.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_read_composition.py
index 02f4b00..7245103 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/tests/unit/api/test_owner_read_composition.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_read_composition.py
@@ -1,29 +1,32 @@
 from __future__ import annotations
 
 import importlib
 import importlib.util
+import inspect
 from dataclasses import MISSING, fields
 from datetime import UTC, datetime, timedelta
 from types import SimpleNamespace
 from typing import Any, cast
 from uuid import UUID, uuid4
 
 import pytest
 from tuntun_contracts.policy import AdminSessionPrincipal
 from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
+from tuntun_core.adapters.sqlcipher.local_memory import LocalMemoryQueryService
 from tuntun_core.api.lifecycle_dtos import BackupFilter
 from tuntun_core.api.owner_auth import OwnerAuthPorts, OwnerRequestContext
 from tuntun_core.api.owner_reads import OwnerReadPorts
 from tuntun_core.bootstrap import owner_mutations
 from tuntun_core.bootstrap.action_memory import ActionMemoryRuntime
 from tuntun_core.bootstrap.owner_mutations import OwnerProfileMutationRuntime
+from tuntun_core.services.actions.proposals import ActionProposalService
 from tuntun_core.services.auth.local import LocalAuthenticationService
 from tuntun_core.services.auth.owner_passkeys import ProductionOwnerPasskeyAuthService
 from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
 from tuntun_core.services.identity.runtime import (
     Task1IdentityKeyBundle,
     Task1IdentityKeyMaterial,
 )
 
 _NOW = datetime(2026, 9, 20, 8, 0, tzinfo=UTC)
 
@@ -111,30 +114,33 @@ def test_owner_profile_runtime_builds_reads_once_from_existing_sources(
 ) -> None:
     household_id = uuid4()
     factory = object.__new__(AsyncUnitOfWorkFactory)
     keys = _keys()
     clock = _Clock()
     service = _service_with_passkey_spy([])
     auth = _auth(service)
     reads = object.__new__(OwnerReadPorts)
     action_memory = object.__new__(ActionMemoryRuntime)
     child_memory_consents = object()
+    memory_queries = object.__new__(LocalMemoryQueryService)
+    action_proposals = object.__new__(ActionProposalService)
     for name in (
         "action_provider_registry",
         "action_results",
         "action_provenance",
         "local_action_sources",
-        "action_proposals",
         "action_parameter_commitments",
         "action_mutations",
     ):
         object.__setattr__(action_memory, name, object())
+    object.__setattr__(action_memory, "action_proposals", action_proposals)
+    object.__setattr__(action_memory, "memory_queries", memory_queries)
     object.__setattr__(action_memory, "child_memory_consents", child_memory_consents)
     authentication = object.__new__(LocalAuthenticationService)
     relying_party = WebAuthnRelyingParty(
         rp_id="localhost",
         origin="http://localhost:8787",
         rp_name="Tuntun",
     )
     read_calls: list[dict[str, object]] = []
     locator_calls: list[dict[str, object]] = []
     locator = object()
@@ -180,48 +186,58 @@ def test_owner_profile_runtime_builds_reads_once_from_existing_sources(
         household_id=household_id,
         async_uow_factory=factory,
         clock=clock,
         keys=keys,
         action_memory=action_memory,
         authentication=authentication,
         relying_party=relying_party,
     )
 
     assert runtime.auth is auth
+    assert runtime.auth.login is service
+    assert runtime.auth.loopback_proofs is service
+    assert runtime.auth.sessions is service
+    assert runtime.auth.step_up is service
+    assert runtime.auth.credentials is service
     assert runtime.reads is reads
     assert runtime.memory_approvals is locator
     assert len(read_calls) == 1
     assert read_calls[0] == {
         "household_id": household_id,
         "async_uow_factory": factory,
         "clock": clock,
         "keys": keys,
         "auth": auth,
+        "memory_queries": memory_queries,
+        "action_proposals": action_proposals,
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
+    memory_queries = object.__new__(LocalMemoryQueryService)
+    action_proposals = object.__new__(ActionProposalService)
     metadata_captured: dict[str, object] = {}
     backup_captured: dict[str, object] = {}
+    memory_captured: dict[str, object] = {}
     backup_result = object()
 
     class _Metadata:
         def __init__(self, **dependencies: object) -> None:
             metadata_captured.update(dependencies)
 
         async def profile(self, context: OwnerRequestContext, profile_id: UUID) -> object:
             return (context, profile_id)
 
         async def profiles(self, context: OwnerRequestContext, filters: object) -> object:
@@ -235,68 +251,85 @@ async def test_owner_read_builder_reuses_exact_sources_and_fails_closed(
             backup_captured.update(dependencies)
 
         async def backups(
             self,
             context: OwnerRequestContext,
             filters: BackupFilter,
         ) -> object:
             assert type(filters) is BackupFilter
             return (context, filters, backup_result)
 
+    class _Memories:
+        def __init__(self, **dependencies: object) -> None:
+            memory_captured.update(dependencies)
+
+        async def memory(self, context: OwnerRequestContext, handle: str) -> object:
+            return (context, handle)
+
+        async def memories(self, context: OwnerRequestContext, filters: object) -> object:
+            return (context, filters)
+
     monkeypatch.setattr(module, "SqlOwnerMetadataReader", _Metadata)
     monkeypatch.setattr(module, "SqlOwnerBackupReader", _Backups, raising=False)
+    monkeypatch.setattr(module, "SqlOwnerMemoryReader", _Memories, raising=False)
     reads = module.build_owner_read_ports(
         household_id=household_id,
         async_uow_factory=factory,
         clock=clock,
         keys=keys,
         auth=auth,
+        memory_queries=memory_queries,
+        action_proposals=action_proposals,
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
+    assert memory_captured == {
+        **expected_dependencies,
+        "memory_queries": memory_queries,
+        "action_proposals": action_proposals,
+    }
+    assert reads.memory_reader.__self__ is reads.memory_list_reader.__self__
     context = OwnerRequestContext(principal=_principal(household_id))
     await reads.passkeys(context)
     assert passkey_calls == [context]
     filters = BackupFilter()
     assert await reads.backups(context, filters) == (context, filters, backup_result)
 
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
         (reads.consent_list_reader, (context, uuid4())),
-        (reads.memory_reader, (context, "memh_v1_abcdefghijklmnop")),
-        (reads.memory_list_reader, (context, object())),
         (reads.approval_list_reader, (context, object())),
         (reads.owner_search_reader, (context, object())),
         (reads.search_status_reader, (context,)),
         (reads.audit_list_reader, (context, object())),
     )
-    assert len(unsupported_calls) == 14
+    assert len(unsupported_calls) == 12
     for reader, arguments in unsupported_calls:
         with pytest.raises(PermissionError, match="^owner_read_source_unavailable$"):
             await reader(*arguments)
 
 
 @pytest.mark.parametrize(
     "replacement",
     [
         OwnerAuthPorts(login=None, loopback_proofs=None, sessions=None),
         OwnerAuthPorts(
@@ -313,50 +346,103 @@ def test_owner_read_builder_rejects_incomplete_authority_before_source(
     monkeypatch: pytest.MonkeyPatch,
 ) -> None:
     module = _composition_module()
     source_calls: list[object] = []
 
     class _Metadata:
         def __init__(self, **dependencies: object) -> None:
             source_calls.append(dependencies)
 
     monkeypatch.setattr(module, "SqlOwnerMetadataReader", _Metadata)
+    memory_queries = object.__new__(LocalMemoryQueryService)
+    action_proposals = object.__new__(ActionProposalService)
     with pytest.raises(TypeError, match="owner read composition authority is incomplete"):
         module.build_owner_read_ports(
             household_id=uuid4(),
             async_uow_factory=object.__new__(AsyncUnitOfWorkFactory),
             clock=_Clock(),
             keys=_keys(),
             auth=replacement,
+            memory_queries=memory_queries,
+            action_proposals=action_proposals,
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
+    memory_queries = object.__new__(LocalMemoryQueryService)
+    action_proposals = object.__new__(ActionProposalService)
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
+            memory_queries=memory_queries,
+            action_proposals=action_proposals,
         )
     assert source_calls == []
+
+
+def test_owner_read_builder_requires_exact_memory_dependencies() -> None:
+    module = _composition_module()
+    parameters = inspect.signature(module.build_owner_read_ports).parameters
+    for name in ("memory_queries", "action_proposals"):
+        assert name in parameters
+        assert parameters[name].kind is inspect.Parameter.KEYWORD_ONLY
+        assert parameters[name].default is inspect.Parameter.empty
+
+    household_id = uuid4()
+    factory = object.__new__(AsyncUnitOfWorkFactory)
+    keys = _keys()
+    service = _service_with_passkey_spy([])
+    auth = _auth(service)
+    memory_queries = object.__new__(LocalMemoryQueryService)
+    action_proposals = object.__new__(ActionProposalService)
+    with pytest.raises(TypeError):
+        module.build_owner_read_ports(
+            household_id=household_id,
+            async_uow_factory=factory,
+            clock=_Clock(),
+            keys=keys,
+            auth=auth,
+        )
+    with pytest.raises(TypeError, match="owner read composition is incomplete"):
+        module.build_owner_read_ports(
+            household_id=household_id,
+            async_uow_factory=factory,
+            clock=_Clock(),
+            keys=keys,
+            auth=auth,
+            memory_queries=cast(Any, object()),
+            action_proposals=action_proposals,
+        )
+    with pytest.raises(TypeError, match="owner read composition is incomplete"):
+        module.build_owner_read_ports(
+            household_id=household_id,
+            async_uow_factory=factory,
+            clock=_Clock(),
+            keys=keys,
+            auth=auth,
+            memory_queries=memory_queries,
+            action_proposals=cast(Any, object()),
+        )

## tests/integration/memory/test_child_memory_projection.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/tests/integration/memory/test_child_memory_projection.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/memory/test_child_memory_projection.py
index ba9f962..35465a1 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/tests/integration/memory/test_child_memory_projection.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/memory/test_child_memory_projection.py
@@ -136,21 +136,21 @@ async def test_per_record_child_audience_matrix(child_runtime, audience, actor):
     )
     allowed = actor in {"guardian", "child"} or (
         audience is MemoryAudience.HOUSEHOLD_ALL and actor in {"adult", "owner"}
     )
     with _statements(child_runtime) as statements:
         auth = await _authorization(child_runtime, memory_id, actor_id)
         # A fabricated True cannot turn an authorization snapshot into a capability.
         async with child_runtime.factory() as uow:
             record = await child_runtime.runtime.memory_queries.read_authorized_body_in_uow(
                 uow,
-                replace(auth, may_read_body=True),
+                replace(auth, visibility="body") if auth.consent.state == "current" else auth,
                 now=child_runtime.clock.now(),
             )
             await uow.rollback()
     assert auth.may_read_body is allowed
     assert (record is not None) is allowed
     assert sum("content_json" in value for value in statements) == int(allowed)
 
 
 @pytest.mark.asyncio
 @pytest.mark.parametrize(

## tests/integration/memory/test_owner_memory_projection.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/tests/integration/memory/test_owner_memory_projection.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/memory/test_owner_memory_projection.py
index e69de29..6eed85b 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/tests/integration/memory/test_owner_memory_projection.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/memory/test_owner_memory_projection.py
@@ -0,0 +1,575 @@
+from __future__ import annotations
+
+from dataclasses import replace
+from datetime import timedelta
+from uuid import uuid4
+
+import pytest
+from tuntun_contracts.memory import MemoryAudience, MemoryReadContext
+from tuntun_core.services.storage_time import utc_storage
+
+from tests.integration.memory.test_child_memory_decisions import _make_current_owner
+from tests.integration.memory.test_child_memory_projection import _add_actor, _approve, _statements
+from tests.integration.memory.test_child_memory_proposal_authority import child_runtime
+
+__all__ = ["child_runtime"]
+
+
+async def _decision(harness, memory_id, *, purpose="owner_browser", now=None, actor_id=None):
+    async with harness.factory() as uow:
+        queries = harness.runtime.memory_queries
+        metadata = await queries.load_metadata_in_uow(uow, memory_id)
+        assert metadata is not None
+        result = await queries.authorize_metadata_in_uow(
+            uow,
+            metadata,
+            MemoryReadContext(
+                household_id=harness.household_id, actor_subject_id=actor_id or harness.guardian_id
+            ),
+            purpose=purpose,
+            now=now or harness.clock.now(),
+        )
+        await uow.rollback()
+    return result
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "kind", ["episodic", "semantic", "preference", "procedural", "relational", "policy"]
+)
+@pytest.mark.parametrize("audience", [MemoryAudience.GUARDIAN_CHILD, MemoryAudience.HOUSEHOLD_ALL])
+async def test_owner_gets_real_writer_body_and_exact_current_summary(child_runtime, kind, audience):
+    _make_current_owner(child_runtime)
+    memory_id = await _approve(child_runtime, kind=kind, audience=audience)
+    decision = await _decision(child_runtime, memory_id)
+    assert decision.visibility == "body"
+    assert decision.consent.state == "current"
+    assert decision.consent.reason == "verified_child_authority"
+    assert decision.consent.receipt_id == child_runtime.current_consent_id
+    assert decision.consent.receipt_expires_at == child_runtime.clock.now() + timedelta(days=365)
+    assert decision.next_change_at == decision.consent.receipt_expires_at
+    assert decision.current_owner_generation == 1
+    async with child_runtime.factory() as uow:
+        body = await child_runtime.runtime.memory_queries.read_authorized_body_in_uow(
+            uow, decision, now=child_runtime.clock.now()
+        )
+        await uow.rollback()
+    assert body is not None and body.content.kind == kind
+
+
+@pytest.mark.asyncio
+async def test_missing_legacy_proof_is_opaque_without_body_sql(child_runtime):
+    _make_current_owner(child_runtime)
+    memory_id = await _approve(child_runtime)
+    with child_runtime.engine.begin() as db:
+        db.exec_driver_sql(
+            "DELETE FROM memory_record_child_authorities WHERE memory_id=?", (str(memory_id),)
+        )
+    with _statements(child_runtime) as statements:
+        decision = await _decision(child_runtime, memory_id)
+        assert decision.visibility == "opaque"
+        assert decision.consent.state == "blocked"
+        assert decision.consent.reason == "missing_child_authority"
+        assert decision.consent.receipt_id is None
+        async with child_runtime.factory() as uow:
+            assert (
+                await child_runtime.runtime.memory_queries.read_authorized_body_in_uow(
+                    uow, decision, now=child_runtime.clock.now()
+                )
+                is None
+            )
+            await uow.rollback()
+    assert not any("content_json" in statement for statement in statements)
+
+
+@pytest.mark.asyncio
+async def test_owner_browser_requires_actual_owner(child_runtime):
+    memory_id = await _approve(child_runtime)
+    with _statements(child_runtime) as statements:
+        decision = await _decision(child_runtime, memory_id)
+        assert decision.visibility == "none"
+        assert decision.current_owner_generation is None
+    assert not any("content_json" in statement for statement in statements)
+
+
+@pytest.mark.asyncio
+async def test_authorization_rejects_structurally_invalid_snapshots(child_runtime):
+    _make_current_owner(child_runtime)
+    memory_id = await _approve(child_runtime)
+    decision = await _decision(child_runtime, memory_id)
+    for changes in (
+        {"visibility": "invented"},
+        {"purpose": "invented"},
+        {"current_subject_authority_generation": True},
+        {"current_subject_authority_generation": 0},
+        {"current_owner_generation": None},
+        {"current_guardian_generation": True},
+        {"checked_at": decision.checked_at.replace(tzinfo=None)},
+        {"next_change_at": None},
+        {
+            "context": MemoryReadContext(
+                household_id=uuid4(), actor_subject_id=child_runtime.guardian_id
+            )
+        },
+        {
+            "consent": replace(decision.consent, receipt_expires_at=None),
+            "current_subject_authority_generation": 0,
+            "visibility": "none",
+        },
+    ):
+        with pytest.raises((TypeError, ValueError)):
+            replace(decision, **changes)
+    with pytest.raises(ValueError):
+        replace(
+            decision.metadata,
+            child_authority=decision.metadata.child_authority.model_copy(
+                update={"proposal_version": 2**53}
+            ),
+        )
+
+
+def _ordinary_record(
+    harness,
+    subject_id,
+    *,
+    audience="subject_private",
+    kind="preference",
+    future=False,
+    expired=False,
+):
+    import json
+
+    from tests.integration.memory.test_child_memory_decisions import _contents
+
+    memory_id = uuid4()
+    now = harness.clock.now()
+    created = now + timedelta(seconds=10) if future else now - timedelta(days=2)
+    content = (
+        _contents(harness)[kind].model_dump(mode="json")
+        if kind != "working"
+        else {"kind": "working", "state_summary": "state", "unresolved_intents": []}
+    )
+    with harness.engine.begin() as db:
+        db.exec_driver_sql(
+            "INSERT INTO memory_records (memory_id,household_id,subject_id,version,kind,"
+            "audience,sensitivity,content_json,approved_proposal_id,source_receipt_ids_json,"
+            "valid_until,created_at,updated_at) "
+            "VALUES(?,?,?,1,?,?,'personal',?,?,'[]',?,?,?)",
+            (
+                str(memory_id),
+                str(harness.household_id),
+                str(subject_id),
+                kind,
+                audience,
+                json.dumps(content),
+                str(uuid4()),
+                utc_storage(now) if expired else None,
+                utc_storage(created),
+                utc_storage(created),
+            ),
+        )
+    return memory_id
+
+
+@pytest.mark.asyncio
+async def test_owner_adult_matrix_and_browser_expiry_are_purpose_specific(child_runtime):
+    _make_current_owner(child_runtime)
+    adult = _add_actor(child_runtime, "adult")
+    for subject, audience, kind, expected in (
+        (child_runtime.guardian_id, "subject_private", "preference", "body"),
+        (adult, "subject_private", "preference", "opaque"),
+        (adult, "household_adults", "preference", "body"),
+        (adult, "household_all", "preference", "body"),
+        (adult, "guardian_child", "preference", "opaque"),
+        (adult, "subject_private", "policy", "body"),
+        (child_runtime.guardian_id, "subject_private", "working", "body"),
+    ):
+        memory_id = _ordinary_record(
+            child_runtime, subject, audience=audience, kind=kind, expired=True
+        )
+        decision = await _decision(child_runtime, memory_id)
+        assert decision.visibility == expected
+        assert decision.consent.state == "unavailable"
+        assert decision.consent.reason == "no_applicable_summary_source"
+        with _statements(child_runtime) as statements:
+            async with child_runtime.factory() as uow:
+                record = await child_runtime.runtime.memory_queries.read_authorized_body_in_uow(
+                    uow, decision, now=child_runtime.clock.now()
+                )
+                await uow.rollback()
+        assert (record is not None) == (expected == "body")
+        assert sum("content_json" in statement for statement in statements) == int(
+            expected == "body"
+        )
+        for purpose in ("recall", "profile_export", "single_export"):
+            denied = await _decision(child_runtime, memory_id, purpose=purpose)
+            assert denied.visibility == "none"
+            async with child_runtime.factory() as uow:
+                assert (
+                    await child_runtime.runtime.memory_queries.read_authorized_body_in_uow(
+                        uow, denied, now=child_runtime.clock.now()
+                    )
+                    is None
+                )
+                await uow.rollback()
+
+
+@pytest.mark.asyncio
+async def test_future_none_carries_exact_time_boundary_and_child_working_is_none(child_runtime):
+    _make_current_owner(child_runtime)
+    memory_id = _ordinary_record(child_runtime, child_runtime.guardian_id, future=True)
+    decision = await _decision(child_runtime, memory_id)
+    assert decision.visibility == "none"
+    assert decision.next_change_at == child_runtime.clock.now() + timedelta(seconds=10)
+    child_working = _ordinary_record(child_runtime, child_runtime.child_id, kind="working")
+    with _statements(child_runtime) as statements:
+        assert (await _decision(child_runtime, child_working)).visibility == "none"
+    assert not any("content_json" in statement for statement in statements)
+
+
+@pytest.mark.asyncio
+async def test_owner_outside_child_audience_is_opaque_current_but_child_policy_is_body(
+    child_runtime,
+):
+    _make_current_owner(child_runtime)
+    memory_id = await _approve(child_runtime)
+    policy_id = await _approve(child_runtime, kind="policy")
+    with child_runtime.engine.begin() as db:
+        db.exec_driver_sql(
+            "UPDATE subjects SET profile_class='adult' WHERE id=?",
+            (str(child_runtime.guardian_id),),
+        )
+    owner = _add_actor(child_runtime, "owner")
+    with child_runtime.engine.begin() as db:
+        db.exec_driver_sql("UPDATE current_owner_authority SET subject_id=?", (str(owner),))
+    decision = await _decision(child_runtime, memory_id, actor_id=owner)
+    assert decision.visibility == "opaque"
+    assert decision.consent.state == "current"
+    assert (await _decision(child_runtime, policy_id, actor_id=owner)).visibility == "body"
+    # A fabricated valid body snapshot still has to pass the actual audience gate.
+    with _statements(child_runtime) as statements:
+        async with child_runtime.factory() as uow:
+            assert (
+                await child_runtime.runtime.memory_queries.read_authorized_body_in_uow(
+                    uow, replace(decision, visibility="body"), now=child_runtime.clock.now()
+                )
+                is None
+            )
+            await uow.rollback()
+    assert not any("content_json" in statement for statement in statements)
+
+
+@pytest.mark.asyncio
+async def test_child_fixed_stale_authority_never_calls_consent_for_time(child_runtime, monkeypatch):
+    _make_current_owner(child_runtime)
+    memory_id = await _approve(child_runtime)
+    with child_runtime.engine.begin() as db:
+        db.exec_driver_sql(
+            "UPDATE subjects SET authority_generation=2 WHERE id=?", (str(child_runtime.child_id),)
+        )
+
+    async def forbidden(*args):
+        raise AssertionError("fixed authority failure must not call consent")
+
+    monkeypatch.setattr(child_runtime.consents, "assess_current_in_uow", forbidden)
+    decision = await _decision(child_runtime, memory_id)
+    assert decision.visibility == "opaque"
+    assert decision.consent.reason == "stale_child_binding"
+    assert decision.next_change_at is None
+
+
+def _resign_receipt(harness, *, created_at, expires_at, granted=True, corrupt=False):
+    from tuntun_core.domain.profile import ConsentPurpose
+    from tuntun_core.services.identity.consent import _subject_consent_receipt_fields
+    from tuntun_core.services.identity.runtime import HmacReceiptSigner
+
+    from tests.identity_support import task1_test_identity_keys
+
+    keys = task1_test_identity_keys()
+    signer = HmacReceiptSigner(keys.receipt.root_key, key_id=keys.receipt.key_id)
+    key_id, signature = signer.sign_fields(
+        "subject_consent_receipt",
+        _subject_consent_receipt_fields(
+            household_id=harness.household_id,
+            subject_id=harness.child_id,
+            purpose=ConsentPurpose.CHILD_DURABLE_MEMORY,
+            actor_id=harness.guardian_id,
+            guardian_id=harness.guardian_id,
+            guardian_generation=1,
+            granted=granted,
+            policy_version="phase1-v1",
+            disclosure_version="phase1-disclosure-v1",
+            created_at=created_at,
+            expires_at=expires_at,
+        ),
+    )
+    with harness.engine.begin() as db:
+        db.exec_driver_sql(
+            "UPDATE consent_receipts SET created_at=?,expires_at=?,granted=?,"
+            "commitment_key_id=?,receipt_hmac=? WHERE id=?",
+            (
+                utc_storage(created_at),
+                None if expires_at is None else utc_storage(expires_at),
+                int(granted),
+                key_id,
+                b"x" * 32 if corrupt else signature,
+                str(harness.current_consent_id),
+            ),
+        )
+
+
+@pytest.mark.asyncio
+async def test_future_consent_opaque_keeps_authenticated_boundary_and_faults_raise(child_runtime):
+    from tuntun_core.services.identity.consent import ConsentDenied
+
+    _make_current_owner(child_runtime)
+    memory_id = await _approve(child_runtime)
+    now = child_runtime.clock.now()
+    future = now + timedelta(seconds=10)
+    for corrupt in (False, True):
+        _resign_receipt(
+            child_runtime, created_at=future, expires_at=future + timedelta(days=1), corrupt=corrupt
+        )
+        with _statements(child_runtime) as statements:
+            if corrupt:
+                with pytest.raises(ConsentDenied, match="consent_receipt_hmac_invalid"):
+                    await _decision(child_runtime, memory_id)
+            else:
+                decision = await _decision(child_runtime, memory_id)
+                assert decision.visibility == "opaque"
+                assert decision.consent.reason == "current_child_consent_required"
+                assert decision.consent.receipt_id is None
+                assert decision.next_change_at == future
+                async with child_runtime.factory() as uow:
+                    assert (
+                        await child_runtime.runtime.memory_queries.read_authorized_body_in_uow(
+                            uow, decision, now=now
+                        )
+                        is None
+                    )
+                    await uow.rollback()
+        assert not any("content_json" in statement for statement in statements)
+
+
+@pytest.mark.asyncio
+async def test_retained_expired_child_record_keeps_body_only_for_browser(child_runtime):
+    _make_current_owner(child_runtime)
+    memory_id = await _approve(child_runtime, kind="episodic")
+    initial = await _decision(child_runtime, memory_id)
+    assert initial.metadata.valid_until is not None
+    now = initial.metadata.valid_until
+    assert now < initial.consent.receipt_expires_at
+    for purpose in ("owner_browser", "recall", "profile_export", "single_export"):
+        decision = await _decision(child_runtime, memory_id, purpose=purpose, now=now)
+        assert decision.visibility == ("body" if purpose == "owner_browser" else "none")
+        with _statements(child_runtime) as statements:
+            async with child_runtime.factory() as uow:
+                body = await child_runtime.runtime.memory_queries.read_authorized_body_in_uow(
+                    uow, decision, now=now
+                )
+                await uow.rollback()
+        assert (body is not None) == (purpose == "owner_browser")
+        assert sum("content_json" in statement for statement in statements) == int(
+            purpose == "owner_browser"
+        )
+
+
+@pytest.mark.asyncio
+async def test_public_boundaries_reject_constructed_invalid_values_before_sql(child_runtime):
+    from dataclasses import fields
+
+    from tuntun_core.adapters.sqlcipher.memory_projection import MemoryConsentAssessment
+
+    _make_current_owner(child_runtime)
+    memory_id = await _approve(child_runtime)
+    decision = await _decision(child_runtime, memory_id)
+
+    def constructed(value, **changes):
+        result = object.__new__(type(value))
+        for field in fields(value):
+            object.__setattr__(
+                result, field.name, changes.get(field.name, getattr(value, field.name))
+            )
+        return result
+
+    invalid_metadata = [
+        constructed(decision.metadata, version=True),
+        constructed(decision.metadata, version=2**53),
+        constructed(
+            decision.metadata,
+            child_authority=decision.metadata.child_authority.model_copy(
+                update={"guardian_generation": True}
+            ),
+        ),
+    ]
+    invalid_snapshots = [
+        constructed(decision, visibility="body", current_owner_generation=True),
+        constructed(decision, consent=constructed(decision.consent, state="blocked")),
+        constructed(decision, metadata=invalid_metadata[0]),
+    ]
+    context = MemoryReadContext.model_construct(
+        household_id=str(child_runtime.household_id), actor_subject_id=child_runtime.guardian_id
+    )
+    with _statements(child_runtime) as statements:
+        async with child_runtime.factory() as uow:
+            for invalid in invalid_metadata:
+                with pytest.raises((TypeError, ValueError)):
+                    await child_runtime.runtime.memory_queries.authorize_metadata_in_uow(
+                        uow,
+                        invalid,
+                        decision.context,
+                        purpose="owner_browser",
+                        now=child_runtime.clock.now(),
+                    )
+            with pytest.raises((TypeError, ValueError)):
+                await child_runtime.runtime.memory_queries.authorize_metadata_in_uow(
+                    uow,
+                    decision.metadata,
+                    context,
+                    purpose="owner_browser",
+                    now=child_runtime.clock.now(),
+                )
+            for invalid in invalid_snapshots:
+                with pytest.raises((TypeError, ValueError)):
+                    await child_runtime.runtime.memory_queries.read_authorized_body_in_uow(
+                        uow, invalid, now=child_runtime.clock.now()
+                    )
+            await uow.rollback()
+    assert statements == []
+    for state, reason, receipt_id, expires in (
+        ("current", "verified_child_authority", None, None),
+        ("blocked", "stale_child_binding", child_runtime.current_consent_id, None),
+        ("unavailable", "no_applicable_summary_source", None, child_runtime.clock.now()),
+        ("unavailable", "verified_child_authority", None, None),
+    ):
+        with pytest.raises((TypeError, ValueError)):
+            MemoryConsentAssessment(state, reason, receipt_id, expires)
+
+
+@pytest.mark.asyncio
+async def test_owner_child_denial_matrix_is_body_free(child_runtime):
+    _make_current_owner(child_runtime)
+    memory_id = await _approve(child_runtime, kind="policy")
+    initial = await _decision(child_runtime, memory_id)
+    child_class = initial.metadata.child_authority.child_profile_class
+    cases = (
+        ("guardian_generation=2", "opaque", "stale_child_binding"),
+        ("authority_generation=2", "opaque", "stale_child_binding"),
+        (
+            "profile_class='adult',guardian_id=NULL,guardian_generation=0",
+            "opaque",
+            "stale_child_binding",
+        ),
+        ("active=0", "none", "not_visible"),
+    )
+    for sql, visibility, reason in cases:
+        with child_runtime.engine.begin() as db:
+            db.exec_driver_sql(
+                f"UPDATE subjects SET {sql} WHERE id=?", (str(child_runtime.child_id),)
+            )
+        with _statements(child_runtime) as statements:
+            decision = await _decision(child_runtime, memory_id)
+            assert decision.visibility == visibility
+            assert decision.consent.reason == reason
+            async with child_runtime.factory() as uow:
+                assert (
+                    await child_runtime.runtime.memory_queries.read_authorized_body_in_uow(
+                        uow, decision, now=child_runtime.clock.now()
+                    )
+                    is None
+                )
+                await uow.rollback()
+        assert not any("content_json" in statement for statement in statements)
+        with child_runtime.engine.begin() as db:
+            db.exec_driver_sql(
+                "UPDATE subjects SET profile_class=?,guardian_id=?,guardian_generation=1,"
+                "authority_generation=1,active=1 WHERE id=?",
+                (child_class, str(child_runtime.guardian_id), str(child_runtime.child_id)),
+            )
+    legacy = _ordinary_record(child_runtime, child_runtime.child_id, audience="subject_private")
+    assert (await _decision(child_runtime, legacy)).consent.reason == "invalid_child_audience"
+    expiry = initial.consent.receipt_expires_at
+    with _statements(child_runtime) as statements:
+        decision = await _decision(child_runtime, memory_id, now=expiry)
+        assert decision.visibility == "opaque"
+        assert decision.consent.reason == "current_child_consent_required"
+        assert decision.next_change_at is None
+    assert not any("content_json" in statement for statement in statements)
+
+
+@pytest.mark.asyncio
+async def test_owner_requires_typed_assessment_without_denial_fallback(child_runtime, monkeypatch):
+    from tuntun_core.domain.profile import ConsentPurpose
+    from tuntun_core.services.identity.consent import ConsentCurrentAssessment, ConsentDenied
+
+    _make_current_owner(child_runtime)
+    memory_id = await _approve(child_runtime)
+    async with child_runtime.factory() as uow:
+        assessment = await child_runtime.consents.assess_current_in_uow(
+            uow,
+            child_runtime.child_id,
+            ConsentPurpose.CHILD_DURABLE_MEMORY,
+            child_runtime.clock.now(),
+        )
+        await uow.rollback()
+    overflow = object.__new__(ConsentCurrentAssessment)
+    object.__setattr__(
+        overflow,
+        "current_receipt",
+        assessment.current_receipt.model_copy(update={"guardian_generation": 2**53}),
+    )
+    object.__setattr__(overflow, "denial_reason", None)
+    object.__setattr__(overflow, "next_change_at", assessment.next_change_at)
+    broken = ConsentCurrentAssessment(None, "current_consent_required", None)
+    object.__setattr__(broken, "denial_reason", "unexpected")
+
+    async def invalid(*args):
+        return broken
+
+    async def denial(*args):
+        raise ConsentDenied("current_consent_required")
+
+    async def overflow_result(*args):
+        return overflow
+
+    for method, error in (
+        (None, PermissionError),
+        (invalid, ValueError),
+        (denial, ConsentDenied),
+        (overflow_result, ValueError),
+    ):
+        monkeypatch.setattr(child_runtime.consents, "assess_current_in_uow", method)
+        with _statements(child_runtime) as statements, pytest.raises(error):
+            await _decision(child_runtime, memory_id)
+        assert not any("content_json" in statement for statement in statements)
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("shape", ("guest", "unknown", "adult_guardian", "adult_generation"))
+async def test_owner_rejects_malformed_active_target_before_any_body(child_runtime, shape):
+    _make_current_owner(child_runtime)
+    adult = _add_actor(child_runtime, "adult")
+    memory_id = _ordinary_record(child_runtime, adult, audience="household_adults")
+    policy_id = _ordinary_record(child_runtime, adult, kind="policy")
+    sql, values = {
+        "guest": ("profile_class=?", ("guest",)),
+        "unknown": ("profile_class=?", ("unsupported",)),
+        "adult_guardian": (
+            "guardian_id=?,guardian_generation=1",
+            (str(child_runtime.guardian_id),),
+        ),
+        "adult_generation": ("guardian_generation=1", ()),
+    }[shape]
+    with child_runtime.engine.begin() as db:
+        # Persist deliberately malformed scalar metadata to exercise read admission.
+        db.exec_driver_sql("PRAGMA ignore_check_constraints=ON")
+        db.exec_driver_sql(f"UPDATE subjects SET {sql} WHERE id=?", (*values, str(adult)))
+    for target_id in (memory_id, policy_id):
+        with _statements(child_runtime) as statements, pytest.raises((TypeError, ValueError)):
+            decision = await _decision(child_runtime, target_id)
+            async with child_runtime.factory() as uow:
+                await child_runtime.runtime.memory_queries.read_authorized_body_in_uow(
+                    uow, decision, now=child_runtime.clock.now()
+                )
+                await uow.rollback()
+        assert not any("content_json" in statement for statement in statements)

## tests/integration/storage/test_owner_memory_snapshots.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/tests/integration/storage/test_owner_memory_snapshots.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_memory_snapshots.py
index e69de29..4c5d0d9 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/tests/integration/storage/test_owner_memory_snapshots.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_memory_snapshots.py
@@ -0,0 +1,1181 @@
+from __future__ import annotations
+
+import importlib
+import json
+from dataclasses import FrozenInstanceError
+from datetime import timedelta
+from typing import Any, Literal
+from uuid import UUID, uuid4
+
+import pytest
+import sqlalchemy as sa
+from cryptography.hazmat.primitives.asymmetric import ec
+from tuntun_contracts.actions import MemoryActionDraft
+from tuntun_contracts.base import canonical_mapping_bytes
+from tuntun_contracts.memory import ProposalContext
+from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
+from tuntun_core.adapters.sqlcipher.owner_memory_tokens import MemoryPageBoundary
+from tuntun_core.api.identity_memory_dtos import MemoryFilter
+from tuntun_core.services.storage_time import utc_storage
+
+from tests.integration.storage import test_production_owner_passkeys as passkeys
+from tests.integration.storage.test_owner_memory_mutations import (
+    _owner_memory_runtime,
+    _prepare,
+    _verify,
+)
+
+pytestmark = pytest.mark.asyncio
+
+_SNAPSHOT_MODULE = "tuntun_core.adapters.sqlcipher.owner_memory_snapshots"
+_PREFERENCE_CONTENT = json.dumps(
+    {
+        "category": "voice",
+        "key": "detail",
+        "kind": "preference",
+        "strength_micros": 900000,
+        "value": "brief",
+    },
+    separators=(",", ":"),
+    sort_keys=True,
+)
+
+
+def _snapshots() -> Any:
+    return importlib.import_module(_SNAPSHOT_MODULE)
+
+
+def _is_dml(statement: str) -> bool:
+    return statement.lstrip().split(maxsplit=1)[0].upper() in {
+        "DELETE",
+        "INSERT",
+        "REPLACE",
+        "UPDATE",
+    }
+
+
+def _projects_memory_or_proposal_body(statement: str) -> bool:
+    normalized = " ".join(statement.lower().split())
+    if not normalized.startswith(("select ", "with ")):
+        return False
+    projection = normalized.split(" from ", maxsplit=1)[0]
+    if "memory_records" in normalized:
+        return "content_json" in projection or "*" in projection
+    if "memory_proposals" in normalized:
+        return any(
+            field in projection
+            for field in (
+                "claim_commitment_json",
+                "content_json",
+                "reason",
+                "source_receipt_ids_json",
+                "*",
+            )
+        )
+    # Authenticated direct-action reload is intentionally allowed to open its
+    # encrypted envelope through the existing repository's wildcard projection.
+    return False
+
+
+def _clone_subject(
+    connection: Any,
+    *,
+    source_id: UUID,
+    subject_id: UUID,
+    household_id: UUID | None = None,
+    active: bool = True,
+    revoked_at: str | None = None,
+) -> None:
+    connection.exec_driver_sql(
+        "INSERT INTO subjects "
+        "(id,household_id,guardian_id,guardian_generation,profile_class,"
+        "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
+        "active,authority_generation,version,next_reenrollment_reminder_at,created_at,"
+        "updated_at,revoked_at) SELECT ?,COALESCE(?,household_id),NULL,0,'adult',"
+        "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
+        "?,authority_generation,version,next_reenrollment_reminder_at,created_at,updated_at,? "
+        "FROM subjects WHERE id=?",
+        (
+            str(subject_id),
+            None if household_id is None else str(household_id),
+            int(active),
+            revoked_at,
+            str(source_id),
+        ),
+    )
+
+
+def _insert_memory_record(
+    connection: Any,
+    *,
+    memory_id: UUID,
+    household_id: UUID,
+    subject_id: UUID,
+    created_at: Any,
+    version: int = 1,
+    kind: str = "preference",
+    sensitivity: str = "personal",
+    valid_until: Any | None = None,
+    deleted: bool = False,
+) -> None:
+    deleted_at = utc_storage(created_at + timedelta(seconds=1)) if deleted else None
+    connection.exec_driver_sql(
+        "INSERT INTO memory_records "
+        "(memory_id,household_id,subject_id,version,kind,audience,sensitivity,content_json,"
+        "approved_proposal_id,source_receipt_ids_json,valid_until,created_at,updated_at,"
+        "deleted_at,deleted_by_subject_id,deleted_proposal_id) "
+        "VALUES(?,?,?,?,?,'subject_private',?,?,?,'[]',?,?,?,?,?,?)",
+        (
+            str(memory_id),
+            str(household_id),
+            str(subject_id),
+            version,
+            kind,
+            sensitivity,
+            _PREFERENCE_CONTENT,
+            str(uuid4()),
+            None if valid_until is None else utc_storage(valid_until),
+            utc_storage(created_at),
+            utc_storage(created_at),
+            deleted_at,
+            str(subject_id) if deleted else None,
+            str(uuid4()) if deleted else None,
+        ),
+    )
+
+
+def _insert_memory_proposal(
+    connection: Any,
+    *,
+    proposal_id: UUID,
+    household_id: UUID,
+    subject_id: UUID,
+    actor_id: UUID,
+    target_memory_id: UUID | None,
+    expected_memory_version: int | None,
+    operation: str,
+    status: str,
+    created_at: Any,
+    expires_at: Any,
+) -> None:
+    decision_fields = (
+        (None, None, None)
+        if status == "pending"
+        else (utc_storage(created_at), str(actor_id), None)
+    )
+    is_delete = operation == "delete"
+    is_create = operation == "create"
+    connection.exec_driver_sql(
+        "INSERT INTO memory_proposals "
+        "(proposal_id,proposal_version,status,operation,household_id,subject_id,session_id,"
+        "turn_id,actor_subject_id,idempotency_key,target_memory_id,expected_memory_version,"
+        "kind,audience,sensitivity,content_json,confidence_micros,reason,claim_commitment_json,"
+        "source_receipt_ids_json,expires_at,created_at,decided_at,decided_by_subject_id,"
+        "decision_grant_id) VALUES(?,1,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
+        (
+            str(proposal_id),
+            status,
+            operation,
+            str(household_id),
+            str(subject_id),
+            str(uuid4()),
+            str(uuid4()),
+            str(actor_id),
+            str(uuid4()),
+            None if is_create else str(target_memory_id),
+            None if is_create else expected_memory_version,
+            None if is_delete else "preference",
+            None if is_delete else "subject_private",
+            "personal",
+            None if is_delete else _PREFERENCE_CONTENT,
+            900000,
+            "pending lifecycle",
+            "{}",
+            "[]",
+            utc_storage(expires_at),
+            utc_storage(created_at),
+            *decision_fields,
+        ),
+    )
+
+
+def _seed_subjectless_conversation_session(harness: Any) -> UUID:
+    device_id, session_id = uuid4(), uuid4()
+    with harness.database.engine.begin() as connection:
+        connection.exec_driver_sql(
+            "INSERT INTO devices "
+            "(id,household_id,kind,certificate_fingerprint,signing_public_key,"
+            "signing_key_id,last_sequence,paired_at,revoked_at) "
+            "VALUES(?,?,?,?,?,?,0,?,NULL)",
+            (
+                str(device_id),
+                str(harness.context.principal.household_id),
+                "reachy-mini",
+                f"subjectless-{device_id}",
+                b"s" * 32,
+                "subjectless-action-test-v1",
+                utc_storage(harness.clock.now()),
+            ),
+        )
+        connection.exec_driver_sql(
+            "INSERT INTO sessions "
+            "(id,household_id,device_id,state,speaker_subject_id,opened_at,"
+            "last_activity_at,closed_at) VALUES(?,?,?,'active',NULL,?,?,NULL)",
+            (
+                str(session_id),
+                str(harness.context.principal.household_id),
+                str(device_id),
+                utc_storage(harness.clock.now()),
+                utc_storage(harness.clock.now()),
+            ),
+        )
+    return session_id
+
+
+async def _stage_direct_deletes(
+    harness: Any,
+    memory_id: UUID,
+    *,
+    proposal_ids: tuple[UUID, ...],
+    target_subject_id: UUID | None = None,
+    expected_version: int = 1,
+    expires_in: timedelta = timedelta(minutes=5),
+    subjectless_actor: bool = False,
+    origin: Literal["admin", "local"] = "admin",
+    session_id: UUID | None = None,
+) -> tuple[Any, ...]:
+    principal = harness.context.principal
+    target = harness.child_id if target_subject_id is None else target_subject_id
+    actor = None if subjectless_actor else principal.subject_id
+    staged: list[Any] = []
+    async with harness.factory() as uow:
+        for proposal_id in proposal_ids:
+            proposal_context = ProposalContext(
+                household_id=principal.household_id,
+                subject_id=actor,
+                actor_subject_id=actor,
+                session_id=principal.admin_session_id if session_id is None else session_id,
+                turn_id=uuid4(),
+            )
+            parameters = {
+                "subject_id": target,
+                "memory_id": memory_id,
+                "expected_version": expected_version,
+            }
+            draft = MemoryActionDraft(
+                proposal_id=proposal_id,
+                schema_version="1.0",
+                action_name="memory.delete",
+                resource_type="memory",
+                resource_id=memory_id,
+                parameters_commitment=(
+                    harness.actions.action_parameter_commitments.commit_private(
+                        "action.parameters",
+                        canonical_mapping_bytes(parameters),
+                    )
+                ),
+                uncertainty_micros=0,
+                expires_at=harness.clock.now() + expires_in,
+                idempotency_key=uuid4(),
+                subject_id=target,
+                memory_id=memory_id,
+                expected_version=expected_version,
+            )
+            source_id = await harness.actions.local_action_sources.issue_in_uow(
+                uow,
+                proposal_context,
+                origin=origin,
+            )
+            harness.actions.action_provenance.attach_local(
+                draft,
+                proposal_context,
+                source_receipt_id=source_id,
+                origin=origin,
+            )
+            staged.append(
+                await harness.actions.action_proposals.stage_in_uow(
+                    uow,
+                    draft,
+                    proposal_context,
+                )
+            )
+        await uow.commit()
+    return tuple(staged)
+
+
+async def test_candidate_rows_are_body_free_bounded_and_strictly_keyset_ordered(
+    migrated_database: Any,
+) -> None:
+    private_key = ec.generate_private_key(ec.SECP256R1())
+    household_id, subject_id = passkeys._seed_owner_and_passkey(
+        migrated_database.engine,
+        private_key,
+    )
+    created_at = passkeys._NOW - timedelta(days=2)
+    valid_until = passkeys._NOW + timedelta(days=2)
+    inactive_id, revoked_id = UUID(int=50_001), UUID(int=50_002)
+    other_household_id, other_subject_id = UUID(int=50_003), UUID(int=50_004)
+    with migrated_database.engine.begin() as connection:
+        _clone_subject(
+            connection,
+            source_id=subject_id,
+            subject_id=inactive_id,
+            active=False,
+        )
+        _clone_subject(
+            connection,
+            source_id=subject_id,
+            subject_id=revoked_id,
+            active=False,
+            revoked_at=utc_storage(passkeys._NOW),
+        )
+        connection.exec_driver_sql(
+            "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
+            "VALUES(?,?,?,?)",
+            (
+                str(other_household_id),
+                b"other-household",
+                "Asia/Singapore",
+                utc_storage(passkeys._NOW),
+            ),
+        )
+        _clone_subject(
+            connection,
+            source_id=subject_id,
+            subject_id=other_subject_id,
+            household_id=other_household_id,
+        )
+        for offset in range(130):
+            _insert_memory_record(
+                connection,
+                memory_id=UUID(int=10_000 + offset),
+                household_id=household_id,
+                subject_id=subject_id,
+                created_at=created_at,
+                valid_until=valid_until,
+            )
+        for memory_id, row_household, row_subject, deleted in (
+            (UUID(int=20_001), household_id, subject_id, True),
+            (UUID(int=20_002), household_id, inactive_id, False),
+            (UUID(int=20_003), household_id, revoked_id, False),
+            (UUID(int=20_004), other_household_id, other_subject_id, False),
+        ):
+            _insert_memory_record(
+                connection,
+                memory_id=memory_id,
+                household_id=row_household,
+                subject_id=row_subject,
+                created_at=created_at,
+                valid_until=valid_until,
+                deleted=deleted,
+            )
+
+    snapshots = _snapshots()
+    filters = MemoryFilter(
+        profile_id=subject_id,
+        kinds=("preference",),
+        sensitivity_bands=("personal",),
+        created_after=created_at - timedelta(microseconds=1),
+        created_before=created_at + timedelta(microseconds=1),
+        expires_before=valid_until + timedelta(microseconds=1),
+    )
+    statements: list[str] = []
+
+    def observe(
+        connection: object,
+        cursor: object,
+        statement: str,
+        parameters: object,
+        context: object,
+        executemany: bool,
+    ) -> None:
+        del connection, cursor, parameters, context, executemany
+        statements.append(statement)
+
+    sa.event.listen(migrated_database.engine, "before_cursor_execute", observe)
+    try:
+        async with AsyncUnitOfWorkFactory(migrated_database.engine)() as uow:
+            first = await uow.run_sync(
+                lambda tx: snapshots.select_memory_candidate_rows(
+                    tx,
+                    household_id,
+                    filters,
+                    None,
+                )
+            )
+            boundary = MemoryPageBoundary(
+                created_at=created_at,
+                memory_id=UUID(first[-1][0]),
+            )
+            second = await uow.run_sync(
+                lambda tx: snapshots.select_memory_candidate_rows(
+                    tx,
+                    household_id,
+                    filters,
+                    boundary,
+                )
+            )
+            await uow.rollback()
+    finally:
+        sa.event.remove(migrated_database.engine, "before_cursor_execute", observe)
+
+    assert type(first) is tuple and len(first) == 128
+    assert type(second) is tuple and len(second) == 2
+    assert all(
+        type(row) is tuple and len(row) == 2 and type(row[0]) is str and type(row[1]) is str
+        for row in first + second
+    )
+    assert [UUID(row[0]) for row in first + second] == [
+        UUID(int=10_000 + offset) for offset in range(130)
+    ]
+    assert all(row[1] == utc_storage(created_at) for row in first + second)
+    selects = [
+        statement for statement in statements if statement.lstrip().upper().startswith("SELECT")
+    ]
+    assert len(selects) == 2
+    assert not any(_projects_memory_or_proposal_body(statement) for statement in statements)
+    normalized = " ".join(selects[0].lower().split())
+    assert "select m.memory_id,m.created_at" in normalized
+    assert "content_json" not in normalized
+    assert "reason" not in normalized
+    assert "claim" not in normalized
+    assert "receipt" not in normalized
+
+
+async def test_candidate_rows_honor_safe_filters_and_empty_authorityless_projections(
+    migrated_database: Any,
+) -> None:
+    private_key = ec.generate_private_key(ec.SECP256R1())
+    household_id, subject_id = passkeys._seed_owner_and_passkey(
+        migrated_database.engine,
+        private_key,
+    )
+    created_at = passkeys._NOW - timedelta(days=1)
+    with migrated_database.engine.begin() as connection:
+        for offset, (kind, sensitivity, expiry) in enumerate(
+            (
+                ("preference", "public", None),
+                ("semantic", "household", passkeys._NOW + timedelta(days=1)),
+                ("preference", "personal", passkeys._NOW + timedelta(days=2)),
+                ("preference", "sensitive", passkeys._NOW + timedelta(days=3)),
+                ("preference", "restricted", passkeys._NOW + timedelta(days=4)),
+            )
+        ):
+            _insert_memory_record(
+                connection,
+                memory_id=UUID(int=30_000 + offset),
+                household_id=household_id,
+                subject_id=subject_id,
+                created_at=created_at + timedelta(seconds=offset),
+                kind=kind,
+                sensitivity=sensitivity,
+                valid_until=expiry,
+            )
+
+    snapshots = _snapshots()
+    async with AsyncUnitOfWorkFactory(migrated_database.engine)() as uow:
+        high = await uow.run_sync(
+            lambda tx: snapshots.select_memory_candidate_rows(
+                tx,
+                household_id,
+                MemoryFilter(
+                    profile_id=subject_id,
+                    kinds=("preference",),
+                    sensitivity_bands=("high",),
+                    created_after=created_at + timedelta(seconds=2),
+                    created_before=created_at + timedelta(seconds=5),
+                    expires_before=passkeys._NOW + timedelta(days=5),
+                ),
+                None,
+            )
+        )
+        review_empty = await uow.run_sync(
+            lambda tx: snapshots.select_memory_candidate_rows(
+                tx,
+                household_id,
+                MemoryFilter(review_before=passkeys._NOW),
+                None,
+            )
+        )
+        suspended_empty = await uow.run_sync(
+            lambda tx: snapshots.select_memory_candidate_rows(
+                tx,
+                household_id,
+                MemoryFilter(states=("suspended",)),
+                None,
+            )
+        )
+        await uow.rollback()
+    assert tuple(UUID(row[0]) for row in high) == (UUID(int=30_003), UUID(int=30_004))
+    assert review_empty == ()
+    assert suspended_empty == ()
+
+
+async def test_pending_direct_delete_uses_authenticated_actor_target_envelope(
+    migrated_database: Any,
+) -> None:
+    async with _owner_memory_runtime(migrated_database) as harness:
+        intent, idempotency_key, prepared = await _prepare(harness)
+        grant = await _verify(harness, prepared, idempotency_key)
+        receipt = await harness.owner.mutations.execute(
+            harness.context,
+            intent,
+            idempotency_key,
+            grant.step_up_grant_id,
+        )
+        assert receipt.outcome == "executed"
+        evidence = prepared.proposal.draft.child_decision_evidence
+        assert evidence is not None
+        memory_id = evidence.result_memory_id
+        assert type(memory_id) is UUID
+
+        principal = harness.context.principal
+        proposal_context = ProposalContext(
+            household_id=principal.household_id,
+            subject_id=principal.subject_id,
+            actor_subject_id=principal.subject_id,
+            session_id=principal.admin_session_id,
+            turn_id=uuid4(),
+        )
+        expected_version = 1
+        parameters = {
+            "subject_id": harness.child_id,
+            "memory_id": memory_id,
+            "expected_version": expected_version,
+        }
+        draft = MemoryActionDraft(
+            proposal_id=uuid4(),
+            schema_version="1.0",
+            action_name="memory.delete",
+            resource_type="memory",
+            resource_id=memory_id,
+            parameters_commitment=harness.actions.action_parameter_commitments.commit_private(
+                "action.parameters",
+                canonical_mapping_bytes(parameters),
+            ),
+            uncertainty_micros=0,
+            expires_at=harness.clock.now() + timedelta(minutes=2),
+            idempotency_key=uuid4(),
+            subject_id=harness.child_id,
+            memory_id=memory_id,
+            expected_version=expected_version,
+        )
+        async with harness.factory() as uow:
+            source_id = await harness.actions.local_action_sources.issue_in_uow(
+                uow,
+                proposal_context,
+                origin="admin",
+            )
+            await uow.commit()
+        harness.actions.action_provenance.attach_local(
+            draft,
+            proposal_context,
+            source_receipt_id=source_id,
+            origin="admin",
+        )
+        staged = await harness.actions.action_proposals.stage(draft, proposal_context)
+
+        async with harness.factory() as uow:
+            reloaded = await harness.actions.action_proposals.reload_validated_in_uow(
+                uow,
+                staged.proposal_id,
+            )
+            metadata = await harness.actions.memory_queries.load_metadata_in_uow(
+                uow,
+                memory_id,
+            )
+            await uow.rollback()
+        assert reloaded == staged
+        assert reloaded.status == "pending"
+        assert reloaded.validated.binding.subject_id == principal.subject_id
+        assert reloaded.validated.draft.subject_id == harness.child_id
+        assert reloaded.validated.binding.subject_id != reloaded.validated.draft.subject_id
+        assert reloaded.validated.draft.memory_id == memory_id
+        assert reloaded.validated.draft.expected_version == expected_version
+        assert metadata is not None
+        assert metadata.memory_id == memory_id
+        assert metadata.subject_id == harness.child_id
+        assert metadata.version == expected_version
+
+        memory_proposal_expiry = harness.clock.now() + timedelta(minutes=1)
+        with harness.database.engine.begin() as connection:
+            _insert_memory_proposal(
+                connection,
+                proposal_id=staged.proposal_id,
+                household_id=principal.household_id,
+                subject_id=harness.child_id,
+                actor_id=principal.subject_id,
+                target_memory_id=memory_id,
+                expected_memory_version=expected_version,
+                operation="delete",
+                status="pending",
+                created_at=harness.clock.now(),
+                expires_at=memory_proposal_expiry,
+            )
+
+        snapshots = _snapshots()
+        load_pending = snapshots.load_memory_pending_facts_in_uow
+        statements: list[str] = []
+        rollbacks = 0
+
+        def observe(
+            connection: object,
+            cursor: object,
+            statement: str,
+            parameters: object,
+            context: object,
+            executemany: bool,
+        ) -> None:
+            del connection, cursor, parameters, context, executemany
+            statements.append(statement)
+
+        def record_rollback(connection: object) -> None:
+            nonlocal rollbacks
+            del connection
+            rollbacks += 1
+
+        sa.event.listen(harness.database.engine, "before_cursor_execute", observe)
+        sa.event.listen(harness.database.engine, "rollback", record_rollback)
+        try:
+            async with harness.factory() as uow:
+                pending = await load_pending(
+                    uow,
+                    metadata,
+                    now=harness.clock.now(),
+                    action_proposals=harness.actions.action_proposals,
+                )
+                await uow.rollback()
+        finally:
+            sa.event.remove(harness.database.engine, "before_cursor_execute", observe)
+            sa.event.remove(harness.database.engine, "rollback", record_rollback)
+
+        assert type(pending).__name__ == "MemoryPendingFacts"
+        assert pending.pending_erasure is True
+        assert pending.pending_lifecycle_actions == 2
+        assert pending.next_change_at == memory_proposal_expiry
+        with pytest.raises(FrozenInstanceError):
+            pending.pending_erasure = False
+        assert rollbacks == 1
+        assert statements
+        assert not any(_is_dml(statement) for statement in statements)
+        assert not any(_projects_memory_or_proposal_body(statement) for statement in statements)
+
+
+async def test_pending_direct_delete_accepts_authenticated_subjectless_actor_target(
+    migrated_database: Any,
+) -> None:
+    async with _owner_memory_runtime(migrated_database) as harness:
+        intent, idempotency_key, prepared = await _prepare(harness)
+        grant = await _verify(harness, prepared, idempotency_key)
+        receipt = await harness.owner.mutations.execute(
+            harness.context,
+            intent,
+            idempotency_key,
+            grant.step_up_grant_id,
+        )
+        assert receipt.outcome == "executed"
+        evidence = prepared.proposal.draft.child_decision_evidence
+        assert evidence is not None and type(evidence.result_memory_id) is UUID
+        memory_id = evidence.result_memory_id
+        proposal_id = uuid4()
+        session_id = _seed_subjectless_conversation_session(harness)
+
+        (staged,) = await _stage_direct_deletes(
+            harness,
+            memory_id,
+            proposal_ids=(proposal_id,),
+            subjectless_actor=True,
+            origin="local",
+            session_id=session_id,
+        )
+        assert staged.proposal_id == proposal_id
+        assert staged.validated.binding.subject_id is None
+        assert staged.subject_authority_generation is None
+        draft = staged.validated.draft
+        assert type(draft) is MemoryActionDraft
+        assert draft.subject_id == harness.child_id
+        assert draft.memory_id == memory_id
+        assert draft.expected_version == 1
+
+        snapshots = _snapshots()
+        async with harness.factory() as uow:
+            metadata = await harness.actions.memory_queries.load_metadata_in_uow(
+                uow,
+                memory_id,
+            )
+            assert metadata is not None
+            pending = await snapshots.load_memory_pending_facts_in_uow(
+                uow,
+                metadata,
+                now=harness.clock.now(),
+                action_proposals=harness.actions.action_proposals,
+            )
+            await uow.rollback()
+
+        assert pending.pending_erasure is True
+        assert pending.pending_lifecycle_actions == 1
+        assert pending.next_change_at == staged.expires_at
+
+
+async def test_memory_proposal_pending_facts_are_exact_and_capture_future_boundaries(
+    migrated_database: Any,
+) -> None:
+    async with _owner_memory_runtime(migrated_database) as harness:
+        intent, idempotency_key, prepared = await _prepare(harness)
+        grant = await _verify(harness, prepared, idempotency_key)
+        await harness.owner.mutations.execute(
+            harness.context,
+            intent,
+            idempotency_key,
+            grant.step_up_grant_id,
+        )
+        evidence = prepared.proposal.draft.child_decision_evidence
+        assert evidence is not None and type(evidence.result_memory_id) is UUID
+        memory_id = evidence.result_memory_id
+        principal = harness.context.principal
+        now = harness.clock.now()
+        other_memory_id = uuid4()
+        other_household_id, other_subject_id = uuid4(), uuid4()
+        with harness.database.engine.begin() as connection:
+            _insert_memory_record(
+                connection,
+                memory_id=other_memory_id,
+                household_id=principal.household_id,
+                subject_id=harness.child_id,
+                created_at=now - timedelta(days=1),
+            )
+            connection.exec_driver_sql(
+                "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
+                "VALUES(?,?,?,?)",
+                (
+                    str(other_household_id),
+                    b"other-household",
+                    "Asia/Singapore",
+                    utc_storage(now),
+                ),
+            )
+            _clone_subject(
+                connection,
+                source_id=principal.subject_id,
+                subject_id=other_subject_id,
+                household_id=other_household_id,
+            )
+            other_household_memory = uuid4()
+            _insert_memory_record(
+                connection,
+                memory_id=other_household_memory,
+                household_id=other_household_id,
+                subject_id=other_subject_id,
+                created_at=now - timedelta(days=1),
+            )
+            cases = (
+                # Included at creation equality; replace does not imply erasure.
+                (
+                    principal.household_id,
+                    harness.child_id,
+                    memory_id,
+                    1,
+                    "replace",
+                    "pending",
+                    now,
+                    now + timedelta(seconds=20),
+                ),
+                # Included delete supplies pending erasure.
+                (
+                    principal.household_id,
+                    harness.child_id,
+                    memory_id,
+                    1,
+                    "delete",
+                    "pending",
+                    now,
+                    now + timedelta(seconds=30),
+                ),
+                # Future creation is excluded from count but is a time boundary.
+                (
+                    principal.household_id,
+                    harness.child_id,
+                    memory_id,
+                    1,
+                    "replace",
+                    "pending",
+                    now + timedelta(seconds=10),
+                    now + timedelta(seconds=40),
+                ),
+                # Old version.
+                (
+                    principal.household_id,
+                    harness.child_id,
+                    memory_id,
+                    2,
+                    "delete",
+                    "pending",
+                    now,
+                    now + timedelta(seconds=40),
+                ),
+                # Wrong target.
+                (
+                    principal.household_id,
+                    harness.child_id,
+                    other_memory_id,
+                    1,
+                    "delete",
+                    "pending",
+                    now,
+                    now + timedelta(seconds=40),
+                ),
+                # Wrong target subject.
+                (
+                    principal.household_id,
+                    principal.subject_id,
+                    memory_id,
+                    1,
+                    "delete",
+                    "pending",
+                    now,
+                    now + timedelta(seconds=40),
+                ),
+                # Wrong household.
+                (
+                    other_household_id,
+                    other_subject_id,
+                    other_household_memory,
+                    1,
+                    "delete",
+                    "pending",
+                    now,
+                    now + timedelta(seconds=40),
+                ),
+                # Closed proposal.
+                (
+                    principal.household_id,
+                    harness.child_id,
+                    memory_id,
+                    1,
+                    "delete",
+                    "approved",
+                    now - timedelta(seconds=1),
+                    now + timedelta(seconds=40),
+                ),
+                # Expiry equality is excluded.
+                (
+                    principal.household_id,
+                    harness.child_id,
+                    memory_id,
+                    1,
+                    "delete",
+                    "pending",
+                    now - timedelta(seconds=10),
+                    now,
+                ),
+            )
+            for case in cases:
+                _insert_memory_proposal(
+                    connection,
+                    proposal_id=uuid4(),
+                    household_id=case[0],
+                    subject_id=case[1],
+                    actor_id=principal.subject_id,
+                    target_memory_id=case[2],
+                    expected_memory_version=case[3],
+                    operation=case[4],
+                    status=case[5],
+                    created_at=case[6],
+                    expires_at=case[7],
+                )
+            _insert_memory_proposal(
+                connection,
+                proposal_id=uuid4(),
+                household_id=principal.household_id,
+                subject_id=harness.child_id,
+                actor_id=principal.subject_id,
+                target_memory_id=None,
+                expected_memory_version=None,
+                operation="create",
+                status="pending",
+                created_at=now,
+                expires_at=now + timedelta(seconds=40),
+            )
+            for offset in range(129):
+                _insert_memory_proposal(
+                    connection,
+                    proposal_id=UUID(int=600_000 + offset),
+                    household_id=principal.household_id,
+                    subject_id=harness.child_id,
+                    actor_id=principal.subject_id,
+                    target_memory_id=memory_id,
+                    expected_memory_version=1,
+                    operation="replace",
+                    status="pending",
+                    created_at=now + timedelta(seconds=15),
+                    expires_at=now + timedelta(seconds=50),
+                )
+
+        statements: list[str] = []
+
+        def observe(
+            connection: object,
+            cursor: object,
+            statement: str,
+            parameters: object,
+            context: object,
+            executemany: bool,
+        ) -> None:
+            del connection, cursor, parameters, context, executemany
+            statements.append(" ".join(statement.lower().split()))
+
+        sa.event.listen(harness.database.engine, "before_cursor_execute", observe)
+        async with harness.factory() as uow:
+            try:
+                metadata = await harness.actions.memory_queries.load_metadata_in_uow(uow, memory_id)
+                assert metadata is not None
+                pending = await _snapshots().load_memory_pending_facts_in_uow(
+                    uow,
+                    metadata,
+                    now=now,
+                    action_proposals=harness.actions.action_proposals,
+                )
+                await uow.rollback()
+            finally:
+                sa.event.remove(harness.database.engine, "before_cursor_execute", observe)
+        assert pending.pending_lifecycle_actions == 2
+        assert pending.pending_erasure is True
+        assert pending.next_change_at == now + timedelta(seconds=10)
+        proposal_batches = [
+            statement
+            for statement in statements
+            if statement.startswith("select proposal_id,household_id,subject_id,target_memory_id")
+        ]
+        assert len(proposal_batches) >= 2
+
+
+async def test_direct_delete_scan_has_no_raw_cap_and_fails_on_sixty_fifth_exact_item(
+    migrated_database: Any,
+) -> None:
+    async with _owner_memory_runtime(migrated_database) as harness:
+        intent, idempotency_key, prepared = await _prepare(harness)
+        grant = await _verify(harness, prepared, idempotency_key)
+        await harness.owner.mutations.execute(
+            harness.context,
+            intent,
+            idempotency_key,
+            grant.step_up_grant_id,
+        )
+        evidence = prepared.proposal.draft.child_decision_evidence
+        assert evidence is not None and type(evidence.result_memory_id) is UUID
+        memory_id = evidence.result_memory_id
+        stale_ids = tuple(UUID(int=100_000 + offset) for offset in range(129))
+        wrong_subject_id = UUID(int=200_000)
+        closed_id = UUID(int=200_001)
+        await _stage_direct_deletes(
+            harness,
+            memory_id,
+            proposal_ids=stale_ids,
+            expected_version=2,
+        )
+        await _stage_direct_deletes(
+            harness,
+            memory_id,
+            proposal_ids=(wrong_subject_id,),
+            target_subject_id=harness.context.principal.subject_id,
+        )
+        await _stage_direct_deletes(
+            harness,
+            memory_id,
+            proposal_ids=(closed_id,),
+        )
+        with harness.database.engine.begin() as connection:
+            connection.exec_driver_sql(
+                "UPDATE action_proposals SET status='expired' WHERE id=?",
+                (str(closed_id),),
+            )
+        first_qualifying_id = UUID(int=300_000)
+        await _stage_direct_deletes(
+            harness,
+            memory_id,
+            proposal_ids=(first_qualifying_id,),
+        )
+
+        async with harness.factory() as uow:
+            metadata = await harness.actions.memory_queries.load_metadata_in_uow(uow, memory_id)
+            assert metadata is not None
+            statements: list[str] = []
+
+            def observe(
+                connection: object,
+                cursor: object,
+                statement: str,
+                parameters: object,
+                context: object,
+                executemany: bool,
+            ) -> None:
+                del connection, cursor, parameters, context, executemany
+                statements.append(" ".join(statement.lower().split()))
+
+            sa.event.listen(harness.database.engine, "before_cursor_execute", observe)
+            try:
+                pending = await _snapshots().load_memory_pending_facts_in_uow(
+                    uow,
+                    metadata,
+                    now=harness.clock.now(),
+                    action_proposals=harness.actions.action_proposals,
+                )
+            finally:
+                sa.event.remove(harness.database.engine, "before_cursor_execute", observe)
+            await uow.rollback()
+        assert pending.pending_lifecycle_actions == 1
+        assert pending.pending_erasure is True
+        assert pending.next_change_at == harness.clock.now() + timedelta(minutes=5)
+        candidate_batches = [
+            statement
+            for statement in statements
+            if statement.startswith("select id from action_proposals")
+        ]
+        assert len(candidate_batches) >= 2
+
+        with harness.database.engine.begin() as connection:
+            connection.exec_driver_sql(
+                "UPDATE action_proposals SET status='expired' WHERE id>=? AND id<=?",
+                (str(stale_ids[0]), str(stale_ids[-1])),
+            )
+        qualifying_ids = tuple(UUID(int=300_001 + offset) for offset in range(63))
+        await _stage_direct_deletes(
+            harness,
+            memory_id,
+            proposal_ids=qualifying_ids,
+        )
+        async with harness.factory() as uow:
+            pending = await _snapshots().load_memory_pending_facts_in_uow(
+                uow,
+                metadata,
+                now=harness.clock.now(),
+                action_proposals=harness.actions.action_proposals,
+            )
+            await uow.rollback()
+        assert pending.pending_lifecycle_actions == 64
+        assert pending.pending_erasure is True
+
+        await _stage_direct_deletes(
+            harness,
+            memory_id,
+            proposal_ids=(UUID(int=400_000),),
+        )
+        async with harness.factory() as uow:
+            with pytest.raises(ValueError, match="pending.*64|64.*pending"):
+                await _snapshots().load_memory_pending_facts_in_uow(
+                    uow,
+                    metadata,
+                    now=harness.clock.now(),
+                    action_proposals=harness.actions.action_proposals,
+                )
+            await uow.rollback()
+
+
+async def test_direct_delete_future_start_and_index_envelope_contradiction(
+    migrated_database: Any,
+) -> None:
+    async with _owner_memory_runtime(migrated_database) as harness:
+        intent, idempotency_key, prepared = await _prepare(harness)
+        grant = await _verify(harness, prepared, idempotency_key)
+        await harness.owner.mutations.execute(
+            harness.context,
+            intent,
+            idempotency_key,
+            grant.step_up_grant_id,
+        )
+        evidence = prepared.proposal.draft.child_decision_evidence
+        assert evidence is not None and type(evidence.result_memory_id) is UUID
+        memory_id = evidence.result_memory_id
+        future_id, contradictory_id = UUID(int=500_000), UUID(int=500_001)
+        await _stage_direct_deletes(
+            harness,
+            memory_id,
+            proposal_ids=(future_id,),
+            expires_in=timedelta(seconds=20),
+        )
+        now = harness.clock.now()
+        with harness.database.engine.begin() as connection:
+            connection.exec_driver_sql(
+                "UPDATE action_proposals SET created_at=? WHERE id=?",
+                (utc_storage(now + timedelta(seconds=10)), str(future_id)),
+            )
+        async with harness.factory() as uow:
+            metadata = await harness.actions.memory_queries.load_metadata_in_uow(uow, memory_id)
+            assert metadata is not None
+            pending = await _snapshots().load_memory_pending_facts_in_uow(
+                uow,
+                metadata,
+                now=now,
+                action_proposals=harness.actions.action_proposals,
+            )
+            await uow.rollback()
+        assert pending.pending_lifecycle_actions == 0
+        assert pending.pending_erasure is False
+        assert pending.next_change_at == now + timedelta(seconds=10)
+
+        await _stage_direct_deletes(
+            harness,
+            memory_id,
+            proposal_ids=(contradictory_id,),
+        )
+        with harness.database.engine.begin() as connection:
+            connection.exec_driver_sql(
+                "UPDATE action_proposals SET policy_version='contradictory' WHERE id=?",
+                (str(contradictory_id),),
+            )
+        async with harness.factory() as uow:
+            with pytest.raises(PermissionError, match="action_(binding|proposal)"):
+                await _snapshots().load_memory_pending_facts_in_uow(
+                    uow,
+                    metadata,
+                    now=now,
+                    action_proposals=harness.actions.action_proposals,
+                )
+            await uow.rollback()
+
+
+async def test_snapshot_boundaries_reject_constructed_invalid_values(
+    migrated_database: Any,
+) -> None:
+    snapshots = _snapshots()
+    now = passkeys._NOW
+    exact = snapshots.MemoryPendingFacts(
+        pending_erasure=False,
+        pending_lifecycle_actions=0,
+        next_change_at=None,
+    )
+    assert type(exact) is snapshots.MemoryPendingFacts
+    with pytest.raises(FrozenInstanceError):
+        exact.pending_lifecycle_actions = 1
+    for values in (
+        {"pending_erasure": 0, "pending_lifecycle_actions": 0, "next_change_at": None},
+        {"pending_erasure": False, "pending_lifecycle_actions": True, "next_change_at": None},
+        {"pending_erasure": False, "pending_lifecycle_actions": -1, "next_change_at": None},
+        {"pending_erasure": False, "pending_lifecycle_actions": 65, "next_change_at": None},
+        {
+            "pending_erasure": False,
+            "pending_lifecycle_actions": 0,
+            "next_change_at": now.replace(tzinfo=None),
+        },
+    ):
+        with pytest.raises((TypeError, ValueError)):
+            snapshots.MemoryPendingFacts(**values)
+
+    private_key = ec.generate_private_key(ec.SECP256R1())
+    household_id, _subject_id = passkeys._seed_owner_and_passkey(
+        migrated_database.engine,
+        private_key,
+    )
+    async with AsyncUnitOfWorkFactory(migrated_database.engine)() as uow:
+        for invalid in (0, 129, True):
+            with pytest.raises((TypeError, ValueError)):
+                await uow.run_sync(
+                    lambda tx, invalid=invalid: snapshots.select_memory_candidate_rows(
+                        tx,
+                        household_id,
+                        MemoryFilter(),
+                        None,
+                        batch_size=invalid,
+                    )
+                )
+        await uow.rollback()

## tests/integration/storage/test_owner_memory_views.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/tests/integration/storage/test_owner_memory_views.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_memory_views.py
index e69de29..d9e16e2 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/tests/integration/storage/test_owner_memory_views.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_memory_views.py
@@ -0,0 +1,1592 @@
+from __future__ import annotations
+
+import json
+from collections.abc import Iterator
+from contextlib import asynccontextmanager, contextmanager
+from dataclasses import dataclass
+from datetime import timedelta, timezone
+from hashlib import sha256
+from types import SimpleNamespace
+from typing import Any
+from uuid import UUID, uuid4
+
+import pytest
+import pytest_asyncio
+from cryptography.hazmat.primitives.asymmetric import ec
+from sqlalchemy import event
+from tuntun_contracts.base import Sensitivity
+from tuntun_contracts.memory import (
+    ApprovedMemory,
+    MemoryAudience,
+    MemoryReadContext,
+    WorkingContent,
+)
+from tuntun_core.adapters.sqlcipher.local_memory import (
+    _proposal_context_from_row,
+    _proposal_draft_from_row,
+)
+from tuntun_core.adapters.sqlcipher.memory_repository import SqlMemoryRepository
+from tuntun_core.adapters.sqlcipher.owner_memory_tokens import (
+    MemoryHandleTarget,
+    MemoryPageBoundary,
+    OwnerMemoryTokenCipher,
+)
+from tuntun_core.api.identity_memory_dtos import MemoryBodyView, MemoryFilter, MemoryListView
+from tuntun_core.api.owner_auth import OwnerRequestContext
+from tuntun_core.services.storage_time import utc_storage
+
+from tests.integration.data_lifecycle.test_export_delete import _insert_lifecycle_subject
+from tests.integration.memory.test_child_memory_decisions import _contents
+from tests.integration.memory.test_child_memory_proposal_authority import _alter_draft
+from tests.integration.storage.test_owner_memory_mutations import (
+    _owner_memory_runtime,
+    _prepare,
+    _stage_preference,
+    _verify,
+)
+from tests.integration.storage.test_owner_memory_snapshots import _stage_direct_deletes
+from tests.integration.storage.test_production_owner_passkeys import (
+    _cose_p256_public_key,
+    _seed_admin_session,
+    _user_handle,
+)
+
+
+async def _approve_prepared(h: Any) -> UUID:
+    intent, key, prepared = await _prepare(h)
+    grant = await _verify(h, prepared, key)
+    receipt = await h.owner.mutations.execute(h.context, intent, key, grant.step_up_grant_id)
+    assert receipt.outcome == "executed"
+    memory_id = prepared.proposal.draft.child_decision_evidence.result_memory_id
+    assert type(memory_id) is UUID
+    return memory_id
+
+
+@pytest_asyncio.fixture
+async def owner_memory_reader_runtime(migrated_database: Any):
+    async with _owner_memory_runtime(migrated_database) as h:
+        memory_id = await _approve_prepared(h)
+        yield h, memory_id
+
+
+def _reader(h: Any, **overrides):
+    # Deferred import keeps the real fixture proof runnable before Task 4 production.
+    from tuntun_core.adapters.sqlcipher.owner_memory_views import SqlOwnerMemoryReader
+
+    parameters = {
+        "household_id": h.context.principal.household_id,
+        "async_uow_factory": h.factory,
+        "clock": h.clock,
+        "keys": h.keys,
+        "authority": h.owner.auth.sessions,
+        "memory_queries": h.actions.memory_queries,
+        "action_proposals": h.actions.action_proposals,
+    }
+    return SqlOwnerMemoryReader(**{**parameters, **overrides})
+
+
+def _unsafe_context(context, **updates):
+    result = object.__new__(OwnerRequestContext)
+    object.__setattr__(result, "principal", context.principal.model_copy(update=updates))
+    object.__setattr__(result, "lan_origin_generation", None)
+    return result
+
+
+def _tokens(h: Any) -> OwnerMemoryTokenCipher:
+    return OwnerMemoryTokenCipher(
+        h.keys.profile.root_key,
+        source_key_id=h.keys.profile.key_id,
+        household_id=h.context.principal.household_id,
+    )
+
+
+def _handle(h: Any, memory_id: UUID, subject_id: UUID | None = None) -> str:
+    return _tokens(h).seal_memory(
+        h.context, MemoryHandleTarget(memory_id, subject_id or h.child_id, 1)
+    )
+
+
+def _content_cases(h: Any) -> dict[str, Any]:
+    base = _contents(
+        SimpleNamespace(
+            child_id=h.child_id, guardian_id=h.context.principal.subject_id, clock=h.clock
+        )
+    )
+    changes = {
+        "episodic": {
+            "event_summary": "e" * 2000,
+            "participant_ids": tuple(uuid4() for _ in range(16)),
+        },
+        "semantic": {"subject": "s" * 256, "predicate": "p" * 128, "object": "o" * 2000},
+        "preference": {
+            "category": "c" * 128,
+            "key": "k" * 128,
+            "value": "v" * 2000,
+            "strength_micros": 1000000,
+        },
+        "procedural": {
+            "name": "n" * 256,
+            "steps": tuple(f"{index:02d}" + "s" * 510 for index in range(32)),
+            "tool_label": "t" * 128,
+        },
+        "relational": {"relation": "r" * 128, "note": "n" * 1000},
+        "policy": {"key": "k" * 128, "value": "v" * 2000},
+    }
+    result = {
+        kind: type(content).model_validate(
+            {**content.model_dump(mode="python"), **changes[kind]}, strict=True
+        )
+        for kind, content in base.items()
+    }
+    result["policy_bool"] = type(base["policy"])(kind="policy", key="boolean", value=False)
+    result["policy_int"] = type(base["policy"])(kind="policy", key="integer", value=0)
+    return result
+
+
+async def _approve_child_content(
+    h: Any, content: Any, *, audience=MemoryAudience.GUARDIAN_CHILD
+) -> UUID:
+    if h.sign_count and h.sign_count % 4 == 0:
+        # Preserve real WebAuthn rate admission between two-request ceremonies.
+        current = h.clock.now() + timedelta(seconds=61)
+        h.clock.now = lambda: current
+    # Reuse the actual mapped/source-bound proposal as the all-kind writer tests
+    # do, then let production staging capture and sign the changed proposal.
+    with h.database.engine.connect() as db:
+        row = (
+            db.exec_driver_sql(
+                "SELECT * FROM memory_proposals WHERE proposal_id=?", (str(h.proposal_id),)
+            )
+            .mappings()
+            .one()
+        )
+        draft, context = _proposal_draft_from_row(row), _proposal_context_from_row(row)
+    changed = _alter_draft(
+        draft, proposal_id=uuid4(), idempotency_key=uuid4(), content=content, audience=audience
+    )
+    staged = await h.actions.memory_proposals.stage(changed, context)
+    assert staged.status == "pending"
+    h.proposal_id = changed.proposal_id
+    return await _approve_prepared(h)
+
+
+async def _create_adult_content(
+    h: Any,
+    content: Any,
+    *,
+    subject_id=None,
+    audience=MemoryAudience.SUBJECT_PRIVATE,
+    memory_id=None,
+    valid_until=None,
+    sensitivity=Sensitivity.PERSONAL,
+    created_at=None,
+) -> UUID:
+    with h.database.engine.connect() as db:
+        row = (
+            db.exec_driver_sql(
+                "SELECT * FROM memory_proposals WHERE proposal_id=?", (str(h.proposal_id),)
+            )
+            .mappings()
+            .one()
+        )
+        source = _proposal_draft_from_row(row)
+    clock = h.clock if created_at is None else SimpleNamespace(now=lambda: created_at)
+    record = await SqlMemoryRepository(h.factory, clock).create(
+        ApprovedMemory(
+            memory_id=memory_id or uuid4(),
+            household_id=h.context.principal.household_id,
+            subject_id=subject_id or h.context.principal.subject_id,
+            content=content,
+            audience=audience,
+            sensitivity=sensitivity,
+            approved_proposal_id=uuid4(),
+            source_receipt_ids=source.source_receipt_ids,
+            valid_until=valid_until,
+        )
+    )
+    return record.memory_id
+
+
+@asynccontextmanager
+async def _paging_runtime(database):
+    async with _owner_memory_runtime(database) as h:
+        now = h.clock.now()
+        created_at = now - timedelta(days=1)
+        content = _content_cases(h)["preference"]
+        denied, nonmatching, eligible, tail = [], [], [], []
+        groups = ((denied, 129), (nonmatching, 129), (eligible, 3), (tail, 4))
+        index = 0
+        for group, count in groups:
+            for _ in range(count):
+                index += 1
+                memory_id = await _create_adult_content(
+                    h,
+                    content,
+                    memory_id=UUID(int=700000 + index),
+                    valid_until=now if group is eligible else None,
+                    created_at=created_at,
+                )
+                group.append(memory_id)
+        with h.database.engine.begin() as db:
+            for memory_id in denied + tail:
+                db.exec_driver_sql(
+                    "UPDATE memory_records SET updated_at=? WHERE memory_id=?",
+                    (utc_storage(now + timedelta(minutes=1)), str(memory_id)),
+                )
+        yield (
+            h,
+            SimpleNamespace(
+                denied=tuple(denied),
+                nonmatching=tuple(nonmatching),
+                eligible=tuple(eligible),
+                tail=tuple(tail),
+                created_at=created_at,
+            ),
+        )
+
+
+@asynccontextmanager
+async def _pending_runtime(database, count):
+    async with _owner_memory_runtime(database) as h:
+        memory_id = await _approve_prepared(h)
+        stale = await _stage_direct_deletes(
+            h, memory_id, proposal_ids=(uuid4(),), expected_version=2
+        )
+        wrong_subject = await _stage_direct_deletes(
+            h,
+            memory_id,
+            proposal_ids=(uuid4(),),
+            target_subject_id=h.context.principal.subject_id,
+        )
+        exact_ids = tuple(uuid4() for _ in range(count))
+        exact = await _stage_direct_deletes(h, memory_id, proposal_ids=exact_ids)
+        assert len(stale) == len(wrong_subject) == 1 and len(exact) == count
+        yield h, memory_id, exact_ids
+
+
+@asynccontextmanager
+async def _content_runtime(database, profile_class="k2"):
+    async with _owner_memory_runtime(database, profile_class) as h:
+        records = []
+        for case, content in _content_cases(h).items():
+            memory_id = await _approve_child_content(h, content)
+            records.append((case, MemoryHandleTarget(memory_id, h.child_id, 1), content))
+        working = WorkingContent(
+            kind="working",
+            state_summary="w" * 2000,
+            unresolved_intents=tuple(f"{index:02d}" + "i" * 254 for index in range(8)),
+        )
+        adult_id = await _create_adult_content(h, working)
+        records.append(
+            ("working", MemoryHandleTarget(adult_id, h.context.principal.subject_id, 1), working)
+        )
+        yield h, tuple(records)
+
+
+@asynccontextmanager
+async def _incompatible_runtime(database):
+    async with _owner_memory_runtime(database) as h:
+        base = _contents(
+            SimpleNamespace(
+                child_id=h.child_id, guardian_id=h.context.principal.subject_id, clock=h.clock
+            )
+        )
+        cases = (
+            ("semantic_empty", base["semantic"], {"subject": ""}),
+            ("preference_control", base["preference"], {"value": "first\nsecond"}),
+            ("policy_long", base["policy"], {"value": "p" * 2001}),
+            ("episodic_empty", base["episodic"], {"event_summary": ""}),
+            ("relational_control", base["relational"], {"note": "tab\tnote"}),
+        )
+        records = []
+        for case, original, changes in cases:
+            content = type(original).model_validate(
+                {**original.model_dump(mode="python"), **changes}, strict=True
+            )
+            memory_id = await _approve_child_content(h, content)
+            records.append((case, MemoryHandleTarget(memory_id, h.child_id, 1), content))
+        for case, content in (
+            (
+                "working_duplicate",
+                WorkingContent(
+                    kind="working", state_summary="state", unresolved_intents=("same", "same")
+                ),
+            ),
+            (
+                "working_empty",
+                WorkingContent(kind="working", state_summary="", unresolved_intents=()),
+            ),
+        ):
+            memory_id = await _create_adult_content(h, content)
+            records.append(
+                (case, MemoryHandleTarget(memory_id, h.context.principal.subject_id, 1), content)
+            )
+        yield h, tuple(records)
+
+
+def _expected_content(h, target, content):
+    expected = content.model_dump(mode="python")
+    if content.kind == "episodic":
+        expected["participant_handles"] = tuple(
+            _tokens(h).participant_ref(h.context, target, participant)
+            for participant in expected.pop("participant_ids")
+        )
+    elif content.kind == "relational":
+        expected["subject_profile_handle"] = _tokens(h).profile_ref(
+            h.context, target, expected.pop("subject_id")
+        )
+        expected["object_profile_handle"] = _tokens(h).profile_ref(
+            h.context, target, expected.pop("object_subject_id")
+        )
+    return expected
+
+
+def _seed_successor_owner(h):
+    # This is synthetic current-session setup, like the base harness. Child
+    # authority remains entirely writer-produced under its unchanged guardian.
+    previous = h.context.principal
+    owner_id, credential_id = uuid4(), uuid4()
+    credential_bytes = uuid4().bytes + uuid4().bytes
+    private_key = ec.generate_private_key(ec.SECP256R1())
+    principal = previous.model_copy(
+        update={"admin_session_id": uuid4(), "subject_id": owner_id, "owner_generation": 2}
+    )
+    with h.database.engine.begin() as db:
+        db.exec_driver_sql(
+            "UPDATE subjects SET profile_class='adult' WHERE id=?", (str(previous.subject_id),)
+        )
+        _insert_lifecycle_subject(
+            db,
+            household_id=previous.household_id,
+            subject_id=owner_id,
+            profile_class="owner",
+            authority_generation=2,
+            version=1,
+        )
+        db.exec_driver_sql(
+            "UPDATE current_owner_authority SET subject_id=?,owner_generation=2,changed_at=? "
+            "WHERE household_id=?",
+            (str(owner_id), utc_storage(h.clock.now()), str(previous.household_id)),
+        )
+        db.exec_driver_sql(
+            "INSERT INTO webauthn_credentials "
+            "(id,household_id,subject_id,capability,credential_id_bytes,credential_id_sha256,"
+            "public_key_cose,user_handle,sign_count,transports_json,rp_id,origin,"
+            "owner_generation,profile_version,credential_version,aaguid,attestation_format,"
+            "device_type,backed_up,created_at,last_used_at,revoked_at) "
+            "SELECT ?,household_id,?,capability,?,?,?,?,0,transports_json,rp_id,origin,"
+            "2,1,1,aaguid,attestation_format,device_type,backed_up,?,NULL,NULL "
+            "FROM webauthn_credentials WHERE subject_id=?",
+            (
+                str(credential_id),
+                str(owner_id),
+                credential_bytes,
+                sha256(credential_bytes).digest(),
+                _cose_p256_public_key(private_key),
+                _user_handle(previous.household_id, owner_id),
+                utc_storage(h.clock.now()),
+                str(previous.subject_id),
+            ),
+        )
+    _seed_admin_session(h.database.engine, principal)
+    with h.database.engine.begin() as db:
+        db.exec_driver_sql(
+            "INSERT INTO webauthn_session_authorities "
+            "(admin_session_id,credential_id,credential_version,created_at) VALUES (?,?,1,?)",
+            (str(principal.admin_session_id), str(credential_id), utc_storage(h.clock.now())),
+        )
+    h.context = OwnerRequestContext(principal=principal)
+    return previous.subject_id
+
+
+def _renew_synthetic_owner_session(h, now):
+    previous = h.context.principal
+    principal = previous.model_copy(
+        update={
+            "admin_session_id": uuid4(),
+            "authenticated_at": now,
+            "idle_expires_at": now + timedelta(minutes=15),
+            "absolute_expires_at": now + timedelta(hours=8),
+        }
+    )
+    _seed_admin_session(h.database.engine, principal)
+    with h.database.engine.begin() as db:
+        db.exec_driver_sql(
+            "UPDATE admin_sessions SET authenticated_at=? WHERE id=?",
+            (utc_storage(now), str(principal.admin_session_id)),
+        )
+        db.exec_driver_sql(
+            "INSERT INTO webauthn_session_authorities "
+            "(admin_session_id,credential_id,credential_version,created_at) "
+            "SELECT ?,credential_id,credential_version,? FROM webauthn_session_authorities "
+            "WHERE admin_session_id=?",
+            (str(principal.admin_session_id), utc_storage(now), str(previous.admin_session_id)),
+        )
+    h.context = OwnerRequestContext(principal=principal)
+    h.clock.now = lambda: now
+
+
+@asynccontextmanager
+async def _retained_child_runtime(database):
+    async with _owner_memory_runtime(database) as h:
+        content = _content_cases(h)["episodic"]
+        memory_id = await _approve_child_content(h, content)
+        async with h.factory() as uow:
+            metadata = await h.actions.memory_queries.load_metadata_in_uow(uow, memory_id)
+            await uow.rollback()
+        assert metadata.valid_until is not None and metadata.valid_until < h.consent.expires_at
+        _renew_synthetic_owner_session(h, metadata.valid_until)
+        yield h, memory_id, content, metadata.valid_until
+
+
+@asynccontextmanager
+async def _audience_runtime(database, profile_class="k2"):
+    async with _owner_memory_runtime(database, profile_class) as h:
+        contents = _content_cases(h)
+        records = []
+        for case, content, audience, visibility in (
+            ("child_private", contents["preference"], MemoryAudience.GUARDIAN_CHILD, "opaque"),
+            ("child_shared", contents["semantic"], MemoryAudience.HOUSEHOLD_ALL, "body"),
+            ("child_policy", contents["policy_bool"], MemoryAudience.GUARDIAN_CHILD, "body"),
+        ):
+            memory_id = await _approve_child_content(h, content, audience=audience)
+            records.append(
+                (case, MemoryHandleTarget(memory_id, h.child_id, 1), content, visibility, "current")
+            )
+        previous_owner = _seed_successor_owner(h)
+        for case, subject, audience, visibility in (
+            (
+                "owner_private",
+                h.context.principal.subject_id,
+                MemoryAudience.SUBJECT_PRIVATE,
+                "body",
+            ),
+            ("adult_private", previous_owner, MemoryAudience.SUBJECT_PRIVATE, "opaque"),
+            ("adult_adults", previous_owner, MemoryAudience.HOUSEHOLD_ADULTS, "body"),
+            ("adult_all", previous_owner, MemoryAudience.HOUSEHOLD_ALL, "body"),
+        ):
+            content = contents["preference"]
+            memory_id = await _create_adult_content(
+                h, content, subject_id=subject, audience=audience
+            )
+            records.append(
+                (
+                    case,
+                    MemoryHandleTarget(memory_id, subject, 1),
+                    content,
+                    visibility,
+                    "unavailable",
+                )
+            )
+        yield h, tuple(records)
+
+
+@dataclass
+class _ReadEvents:
+    statements: list[str]
+    rollbacks: int = 0
+
+    @property
+    def body_selects(self) -> list[str]:
+        result = []
+        for statement in self.statements:
+            if not statement.startswith(("select ", "with ")):
+                continue
+            if not any(table in statement for table in ("memory_records", "memory_proposals")):
+                continue
+            projection = statement.split(" from ", maxsplit=1)[0]
+            if "content_json" in projection or "*" in projection:
+                result.append(statement)
+        return result
+
+    @property
+    def writes(self) -> list[str]:
+        return [
+            statement
+            for statement in self.statements
+            if statement.startswith(("insert ", "update ", "delete ", "replace "))
+        ]
+
+
+@contextmanager
+def _observe_reads(h: Any) -> Iterator[_ReadEvents]:
+    result = _ReadEvents([])
+
+    def statement(_connection, _cursor, sql, _parameters, _context, _many):
+        result.statements.append(" ".join(sql.lower().split()))
+
+    def rollback(_connection):
+        result.rollbacks += 1
+
+    event.listen(h.database.engine, "before_cursor_execute", statement)
+    event.listen(h.database.engine, "rollback", rollback)
+    try:
+        yield result
+    finally:
+        event.remove(h.database.engine, "before_cursor_execute", statement)
+        event.remove(h.database.engine, "rollback", rollback)
+
+
+def _read_state(h: Any) -> tuple:
+    with h.database.engine.connect() as db:
+        return tuple(
+            tuple(tuple(row) for row in db.exec_driver_sql(f"SELECT * FROM {table}"))
+            for table in (
+                "admin_sessions",
+                "consent_receipts",
+                "memory_records",
+                "memory_proposals",
+                "action_proposals",
+                "audit_receipts",
+            )
+        )
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("profile_class", ("k2", "n1"))
+async def test_fixture_proves_actual_owner_p256_child_writer_authority(
+    migrated_database, profile_class
+):
+    async with _owner_memory_runtime(migrated_database, profile_class) as h:
+        memory_id = await _approve_prepared(h)
+        before = _read_state(h)
+        with _observe_reads(h) as observed:
+            async with h.factory() as uow:
+                assert (
+                    await h.owner.auth.sessions.require_current_in_uow(
+                        uow, h.context, h.clock.now()
+                    )
+                    == h.context
+                )
+                metadata = await h.actions.memory_queries.load_metadata_in_uow(uow, memory_id)
+                assert metadata is not None
+                decision = await h.actions.memory_queries.authorize_metadata_in_uow(
+                    uow,
+                    metadata,
+                    MemoryReadContext(
+                        household_id=h.context.principal.household_id,
+                        actor_subject_id=h.context.principal.subject_id,
+                    ),
+                    purpose="owner_browser",
+                    now=h.clock.now(),
+                )
+                assert decision.visibility == "body"
+                assert decision.consent.receipt_id == h.consent.id
+                assert decision.current_owner_generation == h.context.principal.owner_generation
+                record = await h.actions.memory_queries.read_authorized_body_in_uow(
+                    uow, decision, now=h.clock.now()
+                )
+                await uow.rollback()
+        assert record is not None and record.content.value == "brief"
+        assert h.sign_count == 1
+        assert len(observed.body_selects) == 1
+        assert not observed.writes
+        assert observed.rollbacks == 1
+        assert _read_state(h) == before
+
+
+@pytest.mark.asyncio
+async def test_list_is_opaque_and_exact_detail_returns_real_child_body(owner_memory_reader_runtime):
+    h, memory_id = owner_memory_reader_runtime
+    reader = _reader(h)
+    before = _read_state(h)
+    with _observe_reads(h) as observed:
+        listed = await reader.memories(h.context, MemoryFilter(profile_id=h.child_id))
+    assert type(listed) is MemoryListView
+    assert len(listed.items) == 1 and listed.next_cursor is None
+    item = listed.items[0]
+    assert item.projection_kind == "opaque_admin"
+    assert item.consent_health.state == "current"
+    assert item.review_at is item.consent_health.next_review_at is None
+    assert item.storage_impact.storage_band == "unavailable"
+    assert item.count_impact.related_count_band == "unavailable"
+    assert item.count_impact.pending_lifecycle_actions == 0
+    assert not item.storage_impact.pending_erasure
+    assert observed.body_selects == observed.writes == []
+    assert observed.rollbacks == 2
+    handle = item.memory_handle
+    assert _tokens(h).open_memory(h.context, handle).memory_id == memory_id
+    assert str(memory_id) not in listed.model_dump_json()
+    with _observe_reads(h) as observed:
+        detailed = await reader.memory(h.context, handle)
+    assert type(detailed) is MemoryBodyView
+    assert detailed.memory_handle == handle
+    assert detailed.content.model_dump(mode="python") == {
+        "kind": "preference",
+        "category": "voice",
+        "key": "detail",
+        "value": "brief",
+        "strength_micros": 900000,
+    }
+    assert detailed.consent_health.state == "current"
+    assert len(observed.body_selects) == 1
+    assert not observed.writes and observed.rollbacks == 3
+    assert _read_state(h) == before
+
+
+@pytest.mark.asyncio
+async def test_legacy_child_detail_is_opaque_and_never_selects_body(owner_memory_reader_runtime):
+    h, memory_id = owner_memory_reader_runtime
+    with h.database.engine.begin() as db:
+        db.exec_driver_sql(
+            "DELETE FROM memory_record_child_authorities WHERE memory_id=?", (str(memory_id),)
+        )
+    reader, handle = _reader(h), _handle(h, memory_id)
+    before = _read_state(h)
+    with _observe_reads(h) as observed:
+        detailed = await reader.memory(h.context, handle)
+    assert detailed.projection_kind == "opaque_admin"
+    assert detailed.memory_handle == handle
+    assert detailed.consent_health.state == "blocked"
+    assert not hasattr(detailed, "content")
+    assert observed.body_selects == observed.writes == []
+    assert observed.rollbacks == 2
+    assert _read_state(h) == before
+
+
+@pytest.mark.asyncio
+async def test_filters_use_safe_current_metadata_and_strict_time_bounds(
+    owner_memory_reader_runtime,
+):
+    h, _memory_id = owner_memory_reader_runtime
+    reader, now = _reader(h), h.clock.now()
+    cases = (
+        (
+            MemoryFilter(
+                profile_id=h.child_id,
+                kinds=("semantic", "preference"),
+                states=("active",),
+                sensitivity_bands=("personal",),
+                consent_health=("current",),
+            ),
+            1,
+        ),
+        (MemoryFilter(profile_id=uuid4()), 0),
+        (MemoryFilter(kinds=("episodic",)), 0),
+        (MemoryFilter(states=("suspended",)), 0),
+        (MemoryFilter(consent_health=("unavailable",)), 0),
+        (MemoryFilter(review_before=now + timedelta(days=1)), 0),
+        (MemoryFilter(created_after=now), 0),
+        (MemoryFilter(created_before=now), 0),
+        (
+            MemoryFilter(
+                created_after=now - timedelta(microseconds=1),
+                created_before=now + timedelta(microseconds=1),
+            ),
+            1,
+        ),
+    )
+    for filters, expected in cases:
+        with _observe_reads(h) as observed:
+            result = await reader.memories(h.context, filters)
+        assert len(result.items) == expected and result.next_cursor is None
+        assert observed.body_selects == observed.writes == []
+
+
+@pytest.mark.asyncio
+async def test_equal_creation_keyset_pages_preserve_exact_last_returned_boundary(
+    owner_memory_reader_runtime,
+):
+    h, first_id = owner_memory_reader_runtime
+    h.proposal_id = await _stage_preference(h)
+    second_id = await _approve_prepared(h)
+    reader = _reader(h)
+    filters = MemoryFilter(profile_id=h.child_id, limit=1)
+    with _observe_reads(h) as observed:
+        first = await reader.memories(h.context, filters)
+        assert len(first.items) == 1 and first.next_cursor is not None
+        second = await reader.memories(
+            h.context, filters.model_copy(update={"cursor": first.next_cursor})
+        )
+    assert len(second.items) == 1 and second.next_cursor is None
+    actual = tuple(
+        _tokens(h).open_memory(h.context, page.items[0].memory_handle).memory_id
+        for page in (first, second)
+    )
+    assert actual == tuple(sorted((first_id, second_id), key=str))
+    assert observed.body_selects == observed.writes == []
+    assert observed.rollbacks == 4
+
+
+@pytest.mark.asyncio
+async def test_inactive_child_hidden_from_list_and_exact_detail(owner_memory_reader_runtime):
+    h, memory_id = owner_memory_reader_runtime
+    with h.database.engine.begin() as db:
+        db.exec_driver_sql("UPDATE subjects SET active=0 WHERE id=?", (str(h.child_id),))
+    reader = _reader(h)
+    with _observe_reads(h) as observed:
+        listed = await reader.memories(h.context, MemoryFilter(profile_id=h.child_id))
+        with pytest.raises(PermissionError):
+            await reader.memory(h.context, _handle(h, memory_id))
+    assert listed.items == () and listed.next_cursor is None
+    assert observed.body_selects == observed.writes == []
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("profile_class", ("k2", "n1"))
+async def test_fixture_proves_full_content_from_real_writers(migrated_database, profile_class):
+    async with _content_runtime(migrated_database, profile_class) as (h, records):
+        assert len(records) == 9 and h.sign_count == 8
+        context = MemoryReadContext(
+            household_id=h.context.principal.household_id,
+            actor_subject_id=h.context.principal.subject_id,
+        )
+        for case, target, content in records:
+            async with h.factory() as uow:
+                assert (
+                    await h.owner.auth.sessions.require_current_in_uow(
+                        uow, h.context, h.clock.now()
+                    )
+                    == h.context
+                )
+                metadata = await h.actions.memory_queries.load_metadata_in_uow(
+                    uow, target.memory_id
+                )
+                decision = await h.actions.memory_queries.authorize_metadata_in_uow(
+                    uow, metadata, context, purpose="owner_browser", now=h.clock.now()
+                )
+                assert decision.visibility == "body"
+                assert decision.consent.state == ("unavailable" if case == "working" else "current")
+                body = await h.actions.memory_queries.read_authorized_body_in_uow(
+                    uow, decision, now=h.clock.now()
+                )
+                await uow.rollback()
+            assert body.content == content
+            if case in {"policy_bool", "policy_int"}:
+                assert type(body.content.value) is type(content.value)
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("profile_class", ("k2", "n1"))
+async def test_all_content_is_complete_ordered_and_uses_bound_opaque_references(
+    migrated_database, profile_class
+):
+    async with _content_runtime(migrated_database, profile_class) as (h, records):
+        reader = _reader(h)
+        for case, target, content in records:
+            handle = _tokens(h).seal_memory(h.context, target)
+            with _observe_reads(h) as observed:
+                result = await reader.memory(h.context, handle)
+            assert type(result) is MemoryBodyView
+            assert result.memory_handle == handle
+            assert result.content.model_dump(mode="python") == _expected_content(h, target, content)
+            assert result.consent_health.state == (
+                "unavailable" if case == "working" else "current"
+            )
+            if case in {"policy_bool", "policy_int"}:
+                assert type(result.content.value) is type(content.value)
+            if case == "episodic":
+                assert all(
+                    str(participant) not in result.model_dump_json()
+                    for participant in content.participant_ids
+                )
+            if case == "relational":
+                assert str(content.subject_id) not in result.model_dump_json()
+                assert str(content.object_subject_id) not in result.model_dump_json()
+            assert len(observed.body_selects) == 1 and not observed.writes
+
+
+@pytest.mark.asyncio
+async def test_fixture_proves_dto_incompatible_contents_have_valid_canonical_bodies(
+    migrated_database,
+):
+    from pydantic import TypeAdapter, ValidationError
+    from tuntun_core.api.identity_memory_dtos import MemoryContentView
+
+    async with _incompatible_runtime(migrated_database) as (h, records):
+        assert len(records) == 7 and h.sign_count == 5
+        adapter = TypeAdapter(MemoryContentView)
+        context = MemoryReadContext(
+            household_id=h.context.principal.household_id,
+            actor_subject_id=h.context.principal.subject_id,
+        )
+        for _case, target, content in records:
+            async with h.factory() as uow:
+                metadata = await h.actions.memory_queries.load_metadata_in_uow(
+                    uow, target.memory_id
+                )
+                decision = await h.actions.memory_queries.authorize_metadata_in_uow(
+                    uow, metadata, context, purpose="owner_browser", now=h.clock.now()
+                )
+                assert decision.visibility == "body"
+                body = await h.actions.memory_queries.read_authorized_body_in_uow(
+                    uow, decision, now=h.clock.now()
+                )
+                await uow.rollback()
+            assert body.content == content
+            with pytest.raises(ValidationError):
+                adapter.validate_python(_expected_content(h, target, content), strict=True)
+
+
+@pytest.mark.asyncio
+async def test_incompatible_full_content_fails_detail_without_opaque_fallback(migrated_database):
+    async with _incompatible_runtime(migrated_database) as (h, records):
+        reader = _reader(h)
+        for _case, target, _content in records:
+            handle = _tokens(h).seal_memory(h.context, target)
+            with _observe_reads(h) as observed, pytest.raises(PermissionError):
+                await reader.memory(h.context, handle)
+            assert len(observed.body_selects) == 1 and not observed.writes
+        with _observe_reads(h) as observed:
+            listed = await reader.memories(h.context, MemoryFilter())
+        assert len(listed.items) == len(records)
+        assert all(item.projection_kind == "opaque_admin" for item in listed.items)
+        assert observed.body_selects == observed.writes == []
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("profile_class", ("k2", "n1"))
+async def test_fixture_proves_current_successor_owner_and_canonical_audience_matrix(
+    migrated_database, profile_class
+):
+    async with _audience_runtime(migrated_database, profile_class) as (h, records):
+        context = MemoryReadContext(
+            household_id=h.context.principal.household_id,
+            actor_subject_id=h.context.principal.subject_id,
+        )
+        assert len(records) == 7 and h.sign_count == 3
+        for _case, target, content, visibility, consent in records:
+            with _observe_reads(h) as observed:
+                async with h.factory() as uow:
+                    assert (
+                        await h.owner.auth.sessions.require_current_in_uow(
+                            uow, h.context, h.clock.now()
+                        )
+                        == h.context
+                    )
+                    metadata = await h.actions.memory_queries.load_metadata_in_uow(
+                        uow, target.memory_id
+                    )
+                    decision = await h.actions.memory_queries.authorize_metadata_in_uow(
+                        uow, metadata, context, purpose="owner_browser", now=h.clock.now()
+                    )
+                    assert decision.visibility == visibility
+                    assert decision.consent.state == consent
+                    assert decision.current_owner_generation == 2
+                    if visibility == "body":
+                        body = await h.actions.memory_queries.read_authorized_body_in_uow(
+                            uow, decision, now=h.clock.now()
+                        )
+                        assert body.content == content
+                    await uow.rollback()
+            assert len(observed.body_selects) == (1 if visibility == "body" else 0)
+            assert not observed.writes and observed.rollbacks == 1
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("profile_class", ("k2", "n1"))
+async def test_actual_non_guardian_owner_gets_exact_audience_and_consent_projections(
+    migrated_database, profile_class
+):
+    async with _audience_runtime(migrated_database, profile_class) as (h, records):
+        reader = _reader(h)
+        before = _read_state(h)
+        with _observe_reads(h) as observed:
+            listed = await reader.memories(h.context, MemoryFilter())
+        assert len(listed.items) == 7 and listed.next_cursor is None
+        assert all(item.projection_kind == "opaque_admin" for item in listed.items)
+        assert observed.body_selects == observed.writes == [] and observed.rollbacks == 2
+        for _case, target, content, visibility, consent in records:
+            handle = _tokens(h).seal_memory(h.context, target)
+            with _observe_reads(h) as observed:
+                result = await reader.memory(h.context, handle)
+            assert result.memory_handle == handle
+            assert result.consent_health.state == consent
+            assert result.projection_kind == (
+                "authorized_body" if visibility == "body" else "opaque_admin"
+            )
+            if visibility == "body":
+                assert result.content.model_dump(mode="python") == _expected_content(
+                    h, target, content
+                )
+            else:
+                assert not hasattr(result, "content")
+                assert not hasattr(result, "audience")
+                assert not hasattr(result, "sensitivity")
+            assert len(observed.body_selects) == (1 if visibility == "body" else 0)
+            assert not observed.writes
+            assert observed.rollbacks == (3 if visibility == "body" else 2)
+        assert _read_state(h) == before
+
+
+@pytest.mark.asyncio
+async def test_fixture_proves_bulk_repository_rows_cross_candidate_batches(migrated_database):
+    from tuntun_core.adapters.sqlcipher.owner_memory_snapshots import select_memory_candidate_rows
+    from tuntun_core.services.storage_time import parse_utc_storage
+
+    async with _paging_runtime(migrated_database) as (h, rows):
+        boundary, scanned, batches = None, [], []
+        context = MemoryReadContext(
+            household_id=h.context.principal.household_id,
+            actor_subject_id=h.context.principal.subject_id,
+        )
+        filters = MemoryFilter(profile_id=h.context.principal.subject_id, states=("expired",))
+        with _observe_reads(h) as observed:
+            async with h.factory() as uow:
+                while True:
+                    batch = await uow.run_sync(
+                        lambda tx, boundary=boundary: select_memory_candidate_rows(
+                            tx, context.household_id, filters, boundary
+                        )
+                    )
+                    batches.append(len(batch))
+                    for raw_id, raw_time in batch:
+                        memory_id = UUID(raw_id)
+                        metadata = await h.actions.memory_queries.load_metadata_in_uow(
+                            uow, memory_id
+                        )
+                        decision = await h.actions.memory_queries.authorize_metadata_in_uow(
+                            uow, metadata, context, purpose="owner_browser", now=h.clock.now()
+                        )
+                        assert decision.visibility == (
+                            "none" if memory_id in rows.denied + rows.tail else "body"
+                        )
+                        if memory_id in rows.eligible:
+                            assert metadata.valid_until == h.clock.now()
+                        scanned.append(memory_id)
+                        boundary = MemoryPageBoundary(parse_utc_storage(raw_time), memory_id)
+                    if len(batch) < 128:
+                        break
+                await uow.rollback()
+        assert batches == [128, 128, 9]
+        assert tuple(scanned) == rows.denied + rows.nonmatching + rows.eligible + rows.tail
+        assert observed.body_selects == observed.writes == []
+
+
+@pytest.mark.asyncio
+async def test_paging_scans_long_denied_and_nonmatching_prefix_and_denied_tail(
+    migrated_database, monkeypatch
+):
+    async with _paging_runtime(migrated_database) as (h, rows):
+        reader, tokens = _reader(h), _tokens(h)
+        filters = MemoryFilter(
+            profile_id=h.context.principal.subject_id, states=("expired",), limit=2
+        )
+        minted = []
+        original = OwnerMemoryTokenCipher.seal_memory
+
+        def observe_mint(self, context, target):
+            minted.append(target.memory_id)
+            return original(self, context, target)
+
+        monkeypatch.setattr(OwnerMemoryTokenCipher, "seal_memory", observe_mint)
+        with _observe_reads(h) as observed:
+            first = await reader.memories(h.context, filters)
+            assert len(first.items) == 2 and first.next_cursor is not None
+            assert tokens.open_cursor(h.context, filters, first.next_cursor) == MemoryPageBoundary(
+                rows.created_at, rows.eligible[1]
+            )
+            last = await reader.memories(
+                h.context, filters.model_copy(update={"cursor": first.next_cursor})
+            )
+        assert len(last.items) == 1 and last.next_cursor is None
+        actual = tuple(
+            tokens.open_memory(h.context, item.memory_handle).memory_id
+            for item in first.items + last.items
+        )
+        assert actual == rows.eligible
+        assert tuple(minted) == rows.eligible  # Not NONE, nonmatching, or eligible lookahead.
+        assert all(item.state == "expired" for item in first.items + last.items)
+        assert observed.body_selects == observed.writes == [] and observed.rollbacks == 4
+        candidate_batches = [
+            sql for sql in observed.statements if sql.startswith("select m.memory_id,m.created_at")
+        ]
+        assert len(candidate_batches) >= 8
+
+
+@pytest.mark.asyncio
+async def test_fixture_proves_authenticated_current_version_pending_count_and_overflow(
+    migrated_database,
+):
+    from tuntun_core.adapters.sqlcipher.owner_memory_snapshots import (
+        load_memory_pending_facts_in_uow,
+    )
+
+    async with _pending_runtime(migrated_database, 64) as (h, memory_id, exact_ids):
+        with _observe_reads(h) as observed:
+            async with h.factory() as uow:
+                metadata = await h.actions.memory_queries.load_metadata_in_uow(uow, memory_id)
+                facts = await load_memory_pending_facts_in_uow(
+                    uow, metadata, now=h.clock.now(), action_proposals=h.actions.action_proposals
+                )
+                await uow.rollback()
+        assert len(exact_ids) == facts.pending_lifecycle_actions == 64
+        assert facts.pending_erasure and facts.next_change_at == h.clock.now() + timedelta(
+            minutes=5
+        )
+        assert observed.body_selects == observed.writes == []
+        assert any("select * from action_proposals" in sql for sql in observed.statements)
+        await _stage_direct_deletes(h, memory_id, proposal_ids=(uuid4(),))
+        with _observe_reads(h) as observed:
+            async with h.factory() as uow:
+                with pytest.raises(ValueError, match="64"):
+                    await load_memory_pending_facts_in_uow(
+                        uow,
+                        metadata,
+                        now=h.clock.now(),
+                        action_proposals=h.actions.action_proposals,
+                    )
+                await uow.rollback()
+        assert observed.body_selects == observed.writes == []
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("count", (1, 64, 65))
+async def test_pending_delete_exact_counts_state_filters_and_overflow(migrated_database, count):
+    async with _pending_runtime(migrated_database, count) as (h, memory_id, _ids):
+        reader = _reader(h)
+        handle = _handle(h, memory_id)
+        before = _read_state(h)
+        with _observe_reads(h) as observed:
+            if count == 65:
+                with pytest.raises(PermissionError):
+                    await reader.memory(h.context, handle)
+                with pytest.raises(PermissionError):
+                    await reader.memories(
+                        h.context, MemoryFilter(profile_id=h.child_id, states=("active",))
+                    )
+                assert observed.body_selects == []
+            else:
+                listed = await reader.memories(
+                    h.context, MemoryFilter(profile_id=h.child_id, states=("pending_delete",))
+                )
+                assert len(listed.items) == 1 and listed.next_cursor is None
+                assert observed.body_selects == []
+                detailed = await reader.memory(h.context, handle)
+                for item in (listed.items[0], detailed):
+                    assert item.state == "pending_delete"
+                    assert item.storage_impact.pending_erasure
+                    assert item.count_impact.pending_lifecycle_actions == count
+                assert len(observed.body_selects) == 1
+                active = await reader.memories(
+                    h.context, MemoryFilter(profile_id=h.child_id, states=("active",))
+                )
+                assert active.items == () and active.next_cursor is None
+        assert observed.writes == [] and _read_state(h) == before
+
+
+@pytest.mark.asyncio
+async def test_filter_matrix_uses_projected_state_sensitivity_consent_and_strict_expiry(
+    migrated_database,
+):
+    async with _owner_memory_runtime(migrated_database) as h:
+        now, created = h.clock.now(), h.clock.now() - timedelta(days=1)
+        preference = _content_cases(h)["preference"]
+        working = WorkingContent(
+            kind="working", state_summary="ordinary adult", unresolved_intents=()
+        )
+        ids = []
+        for sensitivity, expiry, content in (
+            (Sensitivity.PUBLIC, now - timedelta(seconds=1), preference),
+            (Sensitivity.HOUSEHOLD, now, preference),
+            (Sensitivity.PERSONAL, now + timedelta(seconds=10), preference),
+            (Sensitivity.SENSITIVE, None, preference),
+            (Sensitivity.RESTRICTED, now + timedelta(seconds=20), working),
+        ):
+            ids.append(
+                await _create_adult_content(
+                    h, content, sensitivity=sensitivity, valid_until=expiry, created_at=created
+                )
+            )
+        reader = _reader(h)
+        all_ids = set(ids)
+        cases = (
+            ({}, all_ids),
+            ({"kinds": (), "states": (), "sensitivity_bands": (), "consent_health": ()}, all_ids),
+            ({"states": ("active", "expired")}, all_ids),
+            ({"states": ("expired",)}, set(ids[:2])),
+            ({"states": ("active",)}, set(ids[2:])),
+            ({"states": ("pending_delete", "suspended")}, set()),
+            ({"sensitivity_bands": ("low", "high")}, {ids[0], ids[1], ids[3], ids[4]}),
+            ({"sensitivity_bands": ("personal",)}, {ids[2]}),
+            (
+                {
+                    "kinds": ("working", "semantic"),
+                    "sensitivity_bands": ("high",),
+                    "states": ("active",),
+                    "consent_health": ("unavailable",),
+                },
+                {ids[4]},
+            ),
+            ({"consent_health": ("current", "blocked")}, set()),
+            ({"consent_health": ("current", "unavailable")}, all_ids),
+            ({"created_after": created}, set()),
+            ({"created_before": created}, set()),
+            (
+                {
+                    "created_after": created - timedelta(microseconds=1),
+                    "created_before": created + timedelta(microseconds=1),
+                },
+                all_ids,
+            ),
+            ({"expires_before": now}, {ids[0]}),
+            ({"expires_before": now + timedelta(microseconds=1)}, set(ids[:2])),
+            ({"expires_before": now + timedelta(days=1)}, {ids[0], ids[1], ids[2], ids[4]}),
+            ({"review_before": now + timedelta(days=1)}, set()),
+            ({"profile_id": uuid4()}, set()),
+        )
+        before = _read_state(h)
+        for values, expected in cases:
+            with _observe_reads(h) as observed:
+                result = await reader.memories(h.context, MemoryFilter(**values))
+            actual = {
+                _tokens(h).open_memory(h.context, item.memory_handle).memory_id
+                for item in result.items
+            }
+            assert actual == expected, values
+            assert result.next_cursor is None
+            assert observed.body_selects == observed.writes == [] and observed.rollbacks == 2
+        assert _read_state(h) == before
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "changed_filter", ({"limit": 1}, {"states": ("expired",)}, {"kinds": ("working",)})
+)
+async def test_cursor_rejects_any_changed_exact_filter(owner_memory_reader_runtime, changed_filter):
+    h, memory_id = owner_memory_reader_runtime
+    tokens = _tokens(h)
+    original = MemoryFilter(profile_id=h.child_id, limit=2)
+    cursor = tokens.seal_cursor(h.context, original, MemoryPageBoundary(h.clock.now(), memory_id))
+    request = original.model_copy(update={**changed_filter, "cursor": cursor})
+    reader = _reader(h)
+    with _observe_reads(h) as observed, pytest.raises(PermissionError):
+        await reader.memories(h.context, request)
+    assert observed.body_selects == observed.writes == []
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "dependency",
+    (
+        "household_id",
+        "async_uow_factory",
+        "clock",
+        "keys",
+        "authority",
+        "memory_queries",
+        "action_proposals",
+    ),
+)
+async def test_constructor_rejects_incomplete_composition(migrated_database, dependency):
+    async with _owner_memory_runtime(migrated_database) as h:
+        with _observe_reads(h) as observed, pytest.raises((TypeError, ValueError)):
+            _reader(h, **{dependency: None})
+        assert observed.statements == []
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "case",
+    (
+        "context_type",
+        "principal_type",
+        "uuid_text",
+        "owner_bool",
+        "owner_zero",
+        "owner_overflow",
+        "profile_float",
+        "session_negative",
+        "household",
+        "lan",
+        "naive_auth",
+        "offset_idle",
+        "future_auth",
+        "idle_equal",
+        "absolute_equal",
+        "lan_generation",
+    ),
+)
+async def test_exact_context_boundary_rejects_constructed_invalid_principals(
+    owner_memory_reader_runtime, case
+):
+    h, memory_id = owner_memory_reader_runtime
+    reader, handle, now = _reader(h), _handle(h, memory_id), h.clock.now()
+    updates = {
+        "uuid_text": {"subject_id": str(h.context.principal.subject_id)},
+        "owner_bool": {"owner_generation": True},
+        "owner_zero": {"owner_generation": 0},
+        "owner_overflow": {"owner_generation": 2**53},
+        "profile_float": {"profile_version": 1.0},
+        "session_negative": {"session_version": -1},
+        "household": {"household_id": uuid4()},
+        "lan": {"access_mode": "lan_https"},
+        "naive_auth": {"authenticated_at": now.replace(tzinfo=None)},
+        "offset_idle": {
+            "idle_expires_at": h.context.principal.idle_expires_at.astimezone(
+                timezone(timedelta(hours=8))
+            )
+        },
+        "future_auth": {"authenticated_at": now + timedelta(seconds=1)},
+        "idle_equal": {"idle_expires_at": now},
+        "absolute_equal": {"absolute_expires_at": now},
+    }
+    context = _unsafe_context(h.context, **updates.get(case, {}))
+    if case == "context_type":
+        context = SimpleNamespace(principal=h.context.principal, lan_origin_generation=None)
+    elif case == "principal_type":
+        object.__setattr__(
+            context, "principal", SimpleNamespace(**h.context.principal.model_dump())
+        )
+    elif case == "lan_generation":
+        object.__setattr__(context, "lan_origin_generation", 1)
+    with _observe_reads(h) as observed:
+        with pytest.raises(PermissionError):
+            await reader.memory(context, handle)
+        with pytest.raises(PermissionError):
+            await reader.memories(context, MemoryFilter())
+    assert observed.body_selects == observed.writes == []
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "case",
+    (
+        "type",
+        "profile_text",
+        "kinds_list",
+        "duplicate",
+        "kind_unknown",
+        "state_unknown",
+        "consent_unknown",
+        "limit_bool",
+        "limit_zero",
+        "limit_101",
+        "naive",
+        "inverted",
+        "cursor_type",
+    ),
+)
+async def test_filter_boundary_revalidates_constructed_values(owner_memory_reader_runtime, case):
+    h, _memory_id = owner_memory_reader_runtime
+    reader, now = _reader(h), h.clock.now()
+    updates = {
+        "profile_text": {"profile_id": str(h.child_id)},
+        "kinds_list": {"kinds": ["preference"]},
+        "duplicate": {"states": ("active", "active")},
+        "kind_unknown": {"kinds": ("secret",)},
+        "state_unknown": {"states": ("deleted",)},
+        "consent_unknown": {"consent_health": ("healthy",)},
+        "limit_bool": {"limit": True},
+        "limit_zero": {"limit": 0},
+        "limit_101": {"limit": 101},
+        "naive": {"created_after": now.replace(tzinfo=None)},
+        "inverted": {"created_after": now, "created_before": now - timedelta(seconds=1)},
+        "cursor_type": {"cursor": b"not text"},
+    }
+    filters = object() if case == "type" else MemoryFilter.model_construct(**updates[case])
+    with _observe_reads(h) as observed, pytest.raises(PermissionError):
+        await reader.memories(h.context, filters)
+    assert observed.body_selects == observed.writes == []
+
+
+@pytest.mark.asyncio
+async def test_filter_timezone_equivalent_instants_share_cursor_scope(owner_memory_reader_runtime):
+    h, memory_id = owner_memory_reader_runtime
+    h.proposal_id = await _stage_preference(h)
+    await _approve_prepared(h)
+    reader, now = _reader(h), h.clock.now()
+    filters = MemoryFilter(
+        profile_id=h.child_id,
+        limit=1,
+        created_after=now - timedelta(seconds=1),
+        created_before=now + timedelta(seconds=1),
+    )
+    first = await reader.memories(h.context, filters)
+    assert first.next_cursor is not None
+    changed = filters.model_copy(
+        update={
+            "created_after": filters.created_after.astimezone(timezone(timedelta(hours=8))),
+            "created_before": filters.created_before.astimezone(timezone(timedelta(hours=-5))),
+            "cursor": first.next_cursor,
+        }
+    )
+    with _observe_reads(h) as observed:
+        last = await reader.memories(h.context, changed)
+    assert len(last.items) == 1 and last.next_cursor is None
+    assert observed.body_selects == observed.writes == []
+    assert memory_id in {
+        _tokens(h).open_memory(h.context, item.memory_handle).memory_id
+        for item in first.items + last.items
+    }
+
+
+@pytest.mark.asyncio
+async def test_fixture_proves_retained_child_body_with_current_new_session(migrated_database):
+    async with _retained_child_runtime(migrated_database) as (h, memory_id, content, expiry):
+        with _observe_reads(h) as observed:
+            async with h.factory() as uow:
+                assert (
+                    await h.owner.auth.sessions.require_current_in_uow(
+                        uow, h.context, h.clock.now()
+                    )
+                    == h.context
+                )
+                metadata = await h.actions.memory_queries.load_metadata_in_uow(uow, memory_id)
+                context = MemoryReadContext(
+                    household_id=h.context.principal.household_id,
+                    actor_subject_id=h.context.principal.subject_id,
+                )
+                decision = await h.actions.memory_queries.authorize_metadata_in_uow(
+                    uow, metadata, context, purpose="owner_browser", now=h.clock.now()
+                )
+                assert decision.visibility == "body" and decision.consent.state == "current"
+                body = await h.actions.memory_queries.read_authorized_body_in_uow(
+                    uow, decision, now=h.clock.now()
+                )
+                assert body.content == content and metadata.valid_until == expiry == h.clock.now()
+                await uow.rollback()
+        assert len(observed.body_selects) == 1 and observed.writes == []
+
+
+@pytest.mark.asyncio
+async def test_retained_child_expiry_is_exact_and_pending_delete_takes_precedence(
+    migrated_database,
+):
+    async with _retained_child_runtime(migrated_database) as (h, memory_id, content, expiry):
+        reader = _reader(h)
+        handle = _handle(h, memory_id)
+        result = await reader.memory(h.context, handle)
+        assert result.state == "expired" and result.expires_at == expiry
+        assert result.content.model_dump(mode="python") == _expected_content(
+            h, MemoryHandleTarget(memory_id, h.child_id, 1), content
+        )
+        await _stage_direct_deletes(h, memory_id, proposal_ids=(uuid4(),))
+        with _observe_reads(h) as observed:
+            result = await reader.memory(h.context, handle)
+        assert result.state == "pending_delete" and result.expires_at == expiry
+        assert result.storage_impact.pending_erasure
+        assert result.count_impact.pending_lifecycle_actions == 1
+        assert len(observed.body_selects) == 1 and observed.writes == []
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "case", ("inactive", "revoked", "deleted", "future_created", "future_updated", "child_working")
+)
+async def test_hidden_child_cases_never_select_body(owner_memory_reader_runtime, case):
+    h, memory_id = owner_memory_reader_runtime
+    with h.database.engine.begin() as db:
+        if case == "inactive":
+            db.exec_driver_sql("UPDATE subjects SET active=0 WHERE id=?", (str(h.child_id),))
+        elif case == "revoked":
+            db.exec_driver_sql(
+                "UPDATE subjects SET active=0,revoked_at=? WHERE id=?",
+                (utc_storage(h.clock.now()), str(h.child_id)),
+            )
+        elif case == "deleted":
+            db.exec_driver_sql(
+                "UPDATE memory_records SET deleted_at=?,deleted_by_subject_id=?,"
+                "deleted_proposal_id=? WHERE memory_id=?",
+                (
+                    utc_storage(h.clock.now()),
+                    str(h.context.principal.subject_id),
+                    str(uuid4()),
+                    str(memory_id),
+                ),
+            )
+        elif case in {"future_created", "future_updated"}:
+            assignments = (
+                "created_at=?,updated_at=?" if case == "future_created" else "updated_at=?"
+            )
+            future = utc_storage(h.clock.now() + timedelta(seconds=10))
+            db.exec_driver_sql(
+                f"UPDATE memory_records SET {assignments} WHERE memory_id=?",
+                (future, future, str(memory_id))
+                if case == "future_created"
+                else (future, str(memory_id)),
+            )
+        else:
+            db.exec_driver_sql(
+                "DELETE FROM memory_record_child_authorities WHERE memory_id=?", (str(memory_id),)
+            )
+            db.exec_driver_sql(
+                "UPDATE memory_records SET kind='working' WHERE memory_id=?", (str(memory_id),)
+            )
+    reader = _reader(h)
+    with _observe_reads(h) as observed:
+        listed = await reader.memories(h.context, MemoryFilter(profile_id=h.child_id))
+        with pytest.raises(PermissionError):
+            await reader.memory(h.context, _handle(h, memory_id))
+    assert listed.items == () and listed.next_cursor is None
+    assert observed.body_selects == observed.writes == []
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("case", ("signature", "signed_metadata", "receipt_hmac"))
+async def test_corrupt_child_evidence_is_unavailable_not_opaque(owner_memory_reader_runtime, case):
+    h, memory_id = owner_memory_reader_runtime
+    with h.database.engine.begin() as db:
+        if case == "signature":
+            db.exec_driver_sql("DROP TRIGGER memory_record_child_authorities_no_update")
+            db.exec_driver_sql(
+                "UPDATE memory_record_child_authorities SET "
+                "commitment_json=json_set(commitment_json,'$.key_id','substituted-key') "
+                "WHERE memory_id=?",
+                (str(memory_id),),
+            )
+        elif case == "signed_metadata":
+            db.exec_driver_sql(
+                "UPDATE memory_records SET audience='household_all' WHERE memory_id=?",
+                (str(memory_id),),
+            )
+        else:
+            db.exec_driver_sql(
+                "UPDATE consent_receipts SET receipt_hmac=? WHERE id=?",
+                (b"x" * 32, str(h.consent.id)),
+            )
+    reader = _reader(h)
+    with _observe_reads(h) as observed:
+        with pytest.raises(PermissionError):
+            await reader.memory(h.context, _handle(h, memory_id))
+        with pytest.raises(PermissionError):
+            await reader.memories(h.context, MemoryFilter(profile_id=h.child_id))
+    assert observed.body_selects == observed.writes == []
+
+
+@pytest.mark.asyncio
+async def test_expiry_before_creation_fails_without_repair_or_silent_omission(
+    owner_memory_reader_runtime,
+):
+    h, _child_id = owner_memory_reader_runtime
+    memory_id = await _create_adult_content(
+        h, _content_cases(h)["preference"], valid_until=h.clock.now() - timedelta(seconds=1)
+    )
+    reader = _reader(h)
+    with _observe_reads(h) as observed:
+        with pytest.raises(PermissionError):
+            await reader.memory(h.context, _handle(h, memory_id, h.context.principal.subject_id))
+        with pytest.raises(PermissionError):
+            await reader.memories(
+                h.context, MemoryFilter(profile_id=h.context.principal.subject_id)
+            )
+    assert len(observed.body_selects) <= 1 and observed.writes == []
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "case", ("participant_uuid", "policy_float", "strength_bool", "content_kind")
+)
+async def test_invalid_stored_body_types_fail_detail_but_never_poison_metadata_list(
+    owner_memory_reader_runtime, case
+):
+    h, _child_id = owner_memory_reader_runtime
+    kind = {
+        "participant_uuid": "episodic",
+        "policy_float": "policy",
+        "strength_bool": "preference",
+        "content_kind": "preference",
+    }[case]
+    content = _content_cases(h)[kind]
+    memory_id = await _create_adult_content(h, content)
+    payload = content.model_dump(mode="json")
+    if case == "participant_uuid":
+        payload["participant_ids"] = ["not-a-uuid"]
+    elif case == "policy_float":
+        payload["value"] = 1.5
+    elif case == "strength_bool":
+        payload["strength_micros"] = True
+    else:
+        payload["kind"] = "unknown"
+    with h.database.engine.begin() as db:
+        db.exec_driver_sql(
+            "UPDATE memory_records SET content_json=? WHERE memory_id=?",
+            (json.dumps(payload), str(memory_id)),
+        )
+    reader = _reader(h)
+    with _observe_reads(h) as observed:
+        listed = await reader.memories(
+            h.context, MemoryFilter(profile_id=h.context.principal.subject_id)
+        )
+    assert len(listed.items) == 1 and listed.items[0].projection_kind == "opaque_admin"
+    assert observed.body_selects == observed.writes == []
+    with _observe_reads(h) as observed, pytest.raises(PermissionError):
+        await reader.memory(h.context, _handle(h, memory_id, h.context.principal.subject_id))
+    assert len(observed.body_selects) == 1 and observed.writes == []
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "field,value",
+    (
+        ("memory_id", "not-a-uuid"),
+        ("created_at", "2026-09-05 12:00:00"),
+        ("updated_at", "2026-09-05T12:00:00+00:00"),
+    ),
+)
+async def test_scalar_metadata_storage_is_strictly_reconstructed(
+    owner_memory_reader_runtime, field, value
+):
+    h, _child_id = owner_memory_reader_runtime
+    memory_id = await _create_adult_content(h, _content_cases(h)["preference"])
+    with h.database.engine.begin() as db:
+        # Exercise reader reconstruction of damaged storage beyond schema checks.
+        db.exec_driver_sql("PRAGMA ignore_check_constraints=ON")
+        try:
+            db.exec_driver_sql(
+                f"UPDATE memory_records SET {field}=? WHERE memory_id=?", (value, str(memory_id))
+            )
+        finally:
+            db.exec_driver_sql("PRAGMA ignore_check_constraints=OFF")
+    reader = _reader(h)
+    with _observe_reads(h) as observed, pytest.raises(PermissionError):
+        await reader.memories(h.context, MemoryFilter(profile_id=h.context.principal.subject_id))
+    assert observed.body_selects == observed.writes == []
+
+
+@pytest.mark.asyncio
+async def test_cross_household_profile_and_handle_never_reveal_body(owner_memory_reader_runtime):
+    h, _child_id = owner_memory_reader_runtime
+    household_id, subject_id = uuid4(), uuid4()
+    with h.database.engine.begin() as db:
+        db.exec_driver_sql(
+            "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
+            "VALUES(?,?,?,?)",
+            (
+                str(household_id),
+                b"synthetic other household",
+                "Asia/Singapore",
+                utc_storage(h.clock.now()),
+            ),
+        )
+        _insert_lifecycle_subject(db, household_id=household_id, subject_id=subject_id)
+    record = await SqlMemoryRepository(h.factory, h.clock).create(
+        ApprovedMemory(
+            memory_id=uuid4(),
+            household_id=household_id,
+            subject_id=subject_id,
+            content=_content_cases(h)["preference"],
+            audience=MemoryAudience.SUBJECT_PRIVATE,
+            sensitivity=Sensitivity.PERSONAL,
+            approved_proposal_id=uuid4(),
+            source_receipt_ids=(uuid4(),),
+            valid_until=None,
+        )
+    )
+    reader = _reader(h)
+    with _observe_reads(h) as observed:
+        result = await reader.memories(h.context, MemoryFilter(profile_id=subject_id))
+        with pytest.raises(PermissionError):
+            await reader.memory(h.context, _handle(h, record.memory_id, subject_id))
+    assert result.items == () and result.next_cursor is None
+    assert observed.body_selects == observed.writes == []
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("case", ("subject", "version", "plaintext", "tampered", "type"))
+async def test_detail_requires_authenticated_exact_handle_target(owner_memory_reader_runtime, case):
+    h, memory_id = owner_memory_reader_runtime
+    target = MemoryHandleTarget(
+        memory_id, uuid4() if case == "subject" else h.child_id, 2 if case == "version" else 1
+    )
+    handle = _tokens(h).seal_memory(h.context, target)
+    if case == "plaintext":
+        handle = str(memory_id)
+    elif case == "tampered":
+        handle = handle[:-1] + ("A" if handle[-1] != "A" else "B")
+    elif case == "type":
+        handle = handle.encode()
+    reader = _reader(h)
+    with _observe_reads(h) as observed, pytest.raises(PermissionError):
+        await reader.memory(h.context, handle)
+    assert observed.body_selects == observed.writes == []

## tests/integration/storage/test_owner_memory_read_races.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/tests/integration/storage/test_owner_memory_read_races.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_memory_read_races.py
index e69de29..6b199bb 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/tests/integration/storage/test_owner_memory_read_races.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_memory_read_races.py
@@ -0,0 +1,719 @@
+from __future__ import annotations
+
+import inspect
+import json
+from datetime import timedelta
+from types import SimpleNamespace
+from uuid import uuid4
+
+import pytest
+from tuntun_contracts.memory import MemoryReadContext
+from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
+from tuntun_core.adapters.sqlcipher.local_memory import LocalMemoryQueryService
+from tuntun_core.api.identity_memory_dtos import MemoryFilter
+from tuntun_core.domain.profile import ConsentPurpose
+from tuntun_core.services.actions.proposals import ActionProposalService
+from tuntun_core.services.storage_time import utc_storage
+
+from tests.integration.memory.test_owner_memory_projection import _resign_receipt
+from tests.integration.storage import test_child_trial_consent as consent_support
+from tests.integration.storage.test_owner_memory_mutations import _owner_memory_runtime
+from tests.integration.storage.test_owner_memory_snapshots import _stage_direct_deletes
+from tests.integration.storage.test_owner_memory_views import (
+    _approve_prepared,
+    _content_cases,
+    _create_adult_content,
+    _handle,
+    _observe_reads,
+    _pending_runtime,
+    _reader,
+    _renew_synthetic_owner_session,
+    _seed_successor_owner,
+    owner_memory_reader_runtime,
+)
+
+__all__ = ["owner_memory_reader_runtime"]
+
+
+def _after_phase(monkeypatch, phase, change):
+    """Inject a committed change after a real reader transaction fully closes."""
+    original = AsyncUnitOfWork.__aexit__
+    completed = []
+    injecting = False
+
+    async def after(self, exc_type, exc, traceback):
+        nonlocal injecting
+        result = await original(self, exc_type, exc, traceback)
+        if injecting:
+            return result
+        completed.append(self)
+        if len(completed) == phase:
+            injecting = True
+            try:
+                changed = change()
+                if inspect.isawaitable(changed):
+                    await changed
+            finally:
+                injecting = False
+        return result
+
+    monkeypatch.setattr(AsyncUnitOfWork, "__aexit__", after)
+    return completed
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("operation,phase", (("detail", 1), ("detail", 2), ("list", 1)))
+@pytest.mark.parametrize(
+    "change",
+    (
+        "session",
+        "session_version",
+        "owner",
+        "owner_handover",
+        "subject",
+        "subject_revoked",
+        "subject_generation",
+        "guardian_generation",
+        "signed_corruption",
+        "version",
+        "delete",
+    ),
+)
+async def test_detail_rechecks_committed_authority_and_exact_row_between_phases(
+    owner_memory_reader_runtime, monkeypatch, operation, phase, change
+):
+    h, memory_id = owner_memory_reader_runtime
+    reader, handle = _reader(h), _handle(h, memory_id)
+    if change == "signed_corruption":
+        # Private damaged-storage test: permit corruption of the real binding.
+        with h.database.engine.begin() as db:
+            db.exec_driver_sql("DROP TRIGGER memory_record_child_authorities_no_update")
+    changes = {
+        "session": (
+            "UPDATE admin_sessions SET revoked_at=? WHERE id=?",
+            (utc_storage(h.clock.now()), str(h.context.principal.admin_session_id)),
+        ),
+        "session_version": (
+            "UPDATE admin_sessions SET session_version=2 WHERE id=?",
+            (str(h.context.principal.admin_session_id),),
+        ),
+        "owner": (
+            "UPDATE current_owner_authority SET owner_generation=2 WHERE household_id=?",
+            (str(h.context.principal.household_id),),
+        ),
+        "subject": ("UPDATE subjects SET active=0 WHERE id=?", (str(h.child_id),)),
+        "subject_revoked": (
+            "UPDATE subjects SET active=0,revoked_at=? WHERE id=?",
+            (utc_storage(h.clock.now()), str(h.child_id)),
+        ),
+        "subject_generation": (
+            "UPDATE subjects SET authority_generation=2 WHERE id=?",
+            (str(h.child_id),),
+        ),
+        "guardian_generation": (
+            "UPDATE subjects SET guardian_generation=2 WHERE id=?",
+            (str(h.child_id),),
+        ),
+        "signed_corruption": (
+            "UPDATE memory_record_child_authorities SET "
+            "commitment_json=json_set(commitment_json,'$.key_id','substituted-key') "
+            "WHERE memory_id=?",
+            (str(memory_id),),
+        ),
+        "version": ("UPDATE memory_records SET version=2 WHERE memory_id=?", (str(memory_id),)),
+        "delete": (
+            "UPDATE memory_records SET deleted_at=?,deleted_by_subject_id=?,"
+            "deleted_proposal_id=? WHERE memory_id=?",
+            (
+                utc_storage(h.clock.now()),
+                str(h.context.principal.subject_id),
+                str(uuid4()),
+                str(memory_id),
+            ),
+        ),
+    }
+
+    def mutate():
+        if change == "owner_handover":
+            _seed_successor_owner(h)
+            return
+        with h.database.engine.begin() as db:
+            db.exec_driver_sql(*changes[change])
+
+    completed = _after_phase(monkeypatch, phase, mutate)
+    with _observe_reads(h) as observed, pytest.raises(PermissionError) as failure:
+        if operation == "detail":
+            await reader.memory(h.context, handle)
+        else:
+            await reader.memories(h.context, MemoryFilter(profile_id=h.child_id))
+    assert len(completed) >= phase + 1, repr(failure.value.__cause__)
+    assert observed.rollbacks == len(completed)
+    assert len(observed.body_selects) == (0 if phase == 1 else 1)
+    # The injection itself is the only permitted write; read phases never refresh.
+    assert len(observed.writes) > 1 if change == "owner_handover" else len(observed.writes) == 1
+
+
+@pytest.mark.asyncio
+async def test_list_final_selection_reconsiders_previously_hidden_candidate(
+    owner_memory_reader_runtime, monkeypatch
+):
+    h, _memory_id = owner_memory_reader_runtime
+    reader = _reader(h)
+    with h.database.engine.begin() as db:
+        db.exec_driver_sql("UPDATE subjects SET active=0 WHERE id=?", (str(h.child_id),))
+
+    def restore():
+        with h.database.engine.begin() as db:
+            db.exec_driver_sql("UPDATE subjects SET active=1 WHERE id=?", (str(h.child_id),))
+
+    completed = _after_phase(monkeypatch, 1, restore)
+    with _observe_reads(h) as observed, pytest.raises(PermissionError):
+        await reader.memories(h.context, MemoryFilter(profile_id=h.child_id))
+    assert len(completed) == 2
+    assert observed.body_selects == []
+    assert len(observed.writes) == 1
+
+
+def _temporal_adult_record(h, case):
+    now, memory_id = h.clock.now(), uuid4()
+    created = now + timedelta(seconds=1) if case == "future_none" else now - timedelta(days=1)
+    updated = now + timedelta(seconds=1) if case == "future_updated" else created
+    expiry = now + timedelta(seconds=1) if case == "expiry_nonmatching" else None
+    with h.database.engine.begin() as db:
+        db.exec_driver_sql(
+            "INSERT INTO memory_records (memory_id,household_id,subject_id,version,kind,audience,"
+            "sensitivity,content_json,approved_proposal_id,source_receipt_ids_json,valid_until,"
+            "created_at,updated_at) "
+            "VALUES(?,?,?,1,'preference','subject_private','personal',?,?,'[]',?,?,?)",
+            (
+                str(memory_id),
+                str(h.context.principal.household_id),
+                str(h.context.principal.subject_id),
+                json.dumps(
+                    {
+                        "kind": "preference",
+                        "category": "voice",
+                        "key": "length",
+                        "value": "complete",
+                        "strength_micros": 1000000,
+                    }
+                ),
+                str(uuid4()),
+                None if expiry is None else utc_storage(expiry),
+                utc_storage(created),
+                utc_storage(updated),
+            ),
+        )
+    return memory_id
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("case", ("future_none", "future_updated", "expiry_nonmatching"))
+async def test_final_scan_tracks_time_boundaries_of_none_and_nonmatching_rows(
+    owner_memory_reader_runtime, monkeypatch, case
+):
+    h, _child_memory_id = owner_memory_reader_runtime
+    memory_id = _temporal_adult_record(h, case)
+    reader = _reader(h)
+    original = LocalMemoryQueryService.authorize_metadata_in_uow
+    observed_target = []
+    start = h.clock.now()
+
+    async def cross_time(self, uow, metadata, context, *, purpose, now):
+        decision = await original(self, uow, metadata, context, purpose=purpose, now=now)
+        if metadata.memory_id == memory_id:
+            observed_target.append(decision)
+            if len(observed_target) == 2:
+                monkeypatch.setattr(h.clock, "now", lambda: start + timedelta(seconds=2))
+        return decision
+
+    monkeypatch.setattr(LocalMemoryQueryService, "authorize_metadata_in_uow", cross_time)
+    filters = MemoryFilter(
+        profile_id=h.context.principal.subject_id,
+        states=("expired",) if case == "expiry_nonmatching" else (),
+    )
+    with _observe_reads(h) as observed, pytest.raises(PermissionError):
+        await reader.memories(h.context, filters)
+    assert len(observed_target) == 2
+    assert observed.body_selects == observed.writes == []
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("change", ("lookahead_version", "lookahead_delete", "lookahead_pending"))
+async def test_list_final_selection_compares_eligible_lookahead(
+    owner_memory_reader_runtime, monkeypatch, change
+):
+    h, _child_memory_id = owner_memory_reader_runtime
+    ids = tuple(
+        sorted(
+            [await _create_adult_content(h, _content_cases(h)["preference"]) for _ in range(3)],
+            key=str,
+        )
+    )
+    proposal_id = uuid4()
+    if change == "lookahead_pending":
+        await _stage_direct_deletes(
+            h, ids[1], proposal_ids=(proposal_id,), target_subject_id=h.context.principal.subject_id
+        )
+        with h.database.engine.begin() as db:
+            db.exec_driver_sql(
+                "UPDATE action_proposals SET status='expired' WHERE id=?", (str(proposal_id),)
+            )
+    reader = _reader(h)
+
+    def mutate():
+        with h.database.engine.begin() as db:
+            if change == "lookahead_version":
+                db.exec_driver_sql(
+                    "UPDATE memory_records SET version=2 WHERE memory_id=?", (str(ids[1]),)
+                )
+            elif change == "lookahead_delete":
+                db.exec_driver_sql(
+                    "UPDATE memory_records SET deleted_at=?,deleted_by_subject_id=?,"
+                    "deleted_proposal_id=? WHERE memory_id=?",
+                    (
+                        utc_storage(h.clock.now()),
+                        str(h.context.principal.subject_id),
+                        str(uuid4()),
+                        str(ids[1]),
+                    ),
+                )
+            else:
+                db.exec_driver_sql(
+                    "UPDATE action_proposals SET status='pending' WHERE id=?", (str(proposal_id),)
+                )
+
+    completed = _after_phase(monkeypatch, 1, mutate)
+    with _observe_reads(h) as observed, pytest.raises(PermissionError):
+        await reader.memories(
+            h.context, MemoryFilter(profile_id=h.context.principal.subject_id, limit=1)
+        )
+    assert len(completed) == 2
+    assert observed.body_selects == [] and len(observed.writes) == 1
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("phase", (1, 2))
+@pytest.mark.parametrize("change", ("create", "count", "erasure"))
+async def test_detail_final_snapshot_compares_exact_pending_facts(
+    migrated_database, monkeypatch, phase, change
+):
+    async with _pending_runtime(migrated_database, 2 if change == "count" else 1) as (
+        h,
+        memory_id,
+        proposal_ids,
+    ):
+        if change == "create":
+            with h.database.engine.begin() as db:
+                db.exec_driver_sql(
+                    "UPDATE action_proposals SET status='expired' WHERE id=?",
+                    (str(proposal_ids[0]),),
+                )
+        reader, handle = _reader(h), _handle(h, memory_id)
+
+        def mutate():
+            with h.database.engine.begin() as db:
+                db.exec_driver_sql(
+                    "UPDATE action_proposals SET status=? WHERE id=?",
+                    ("pending" if change == "create" else "expired", str(proposal_ids[0])),
+                )
+
+        completed = _after_phase(monkeypatch, phase, mutate)
+        with _observe_reads(h) as observed, pytest.raises(PermissionError):
+            await reader.memory(h.context, handle)
+        assert len(completed) >= phase + 1
+        assert len(observed.body_selects) <= 1
+        assert len(observed.writes) == 1
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("change", ("create", "count", "erasure"))
+async def test_list_final_selection_compares_exact_pending_facts(
+    migrated_database, monkeypatch, change
+):
+    async with _pending_runtime(migrated_database, 2 if change == "count" else 1) as (
+        h,
+        _memory_id,
+        proposal_ids,
+    ):
+        if change == "create":
+            with h.database.engine.begin() as db:
+                db.exec_driver_sql(
+                    "UPDATE action_proposals SET status='expired' WHERE id=?",
+                    (str(proposal_ids[0]),),
+                )
+        reader = _reader(h)
+
+        def mutate():
+            with h.database.engine.begin() as db:
+                db.exec_driver_sql(
+                    "UPDATE action_proposals SET status=? WHERE id=?",
+                    ("pending" if change == "create" else "expired", str(proposal_ids[0])),
+                )
+
+        completed = _after_phase(monkeypatch, 1, mutate)
+        with _observe_reads(h) as observed, pytest.raises(PermissionError):
+            await reader.memories(h.context, MemoryFilter(profile_id=h.child_id))
+        assert len(completed) == 2
+        assert observed.body_selects == [] and len(observed.writes) == 1
+
+
+async def _change_opaque_child_authority(h, change):
+    if change in {"receipt", "revoke"}:
+        later = h.clock.now() + timedelta(seconds=1)
+        h.clock.now = lambda: later
+        if change == "revoke":
+            command = consent_support._runtime_revoke_command(
+                h.keys,
+                household_id=h.context.principal.household_id,
+                guardian_id=h.consent.guardian_id,
+                child_id=h.child_id,
+                current=h.consent,
+            )
+            receipt = await h.identity.identity_services.consents.revoke(
+                command, consent_support._runtime_auth(command, later)
+            )
+            assert not receipt.granted
+            return
+        command = consent_support._runtime_grant_command(
+            h.keys,
+            household_id=h.context.principal.household_id,
+            guardian_id=h.consent.guardian_id,
+            child_id=h.child_id,
+            purpose=ConsentPurpose.CHILD_DURABLE_MEMORY,
+            expected_latest_receipt_id=h.consent.id,
+        )
+        receipt = await h.identity.identity_services.consents.grant(
+            command, consent_support._runtime_auth(command, later)
+        )
+        assert receipt.id != h.consent.id
+        assert (
+            await h.identity.identity_services.consents.require_current(
+                h.child_id, ConsentPurpose.CHILD_DURABLE_MEMORY, later
+            )
+            == receipt
+        )
+        return
+    with h.database.engine.begin() as db:
+        if change == "subject_generation":
+            db.exec_driver_sql(
+                "UPDATE subjects SET authority_generation=2 WHERE id=?", (str(h.child_id),)
+            )
+        elif change == "guardian_generation":
+            db.exec_driver_sql(
+                "UPDATE subjects SET guardian_generation=2 WHERE id=?", (str(h.child_id),)
+            )
+        elif change == "guardian":
+            db.exec_driver_sql(
+                "UPDATE subjects SET guardian_id=?,guardian_generation=2 WHERE id=?",
+                (str(h.context.principal.subject_id), str(h.child_id)),
+            )
+        else:
+            assert change == "adult_class"
+            db.exec_driver_sql(
+                "UPDATE subjects SET profile_class='adult',guardian_id=NULL,"
+                "guardian_generation=0,authority_generation=2 WHERE id=?",
+                (str(h.child_id),),
+            )
+
+
+async def _canonical_decision(h, memory_id):
+    async with h.factory() as uow:
+        metadata = await h.actions.memory_queries.load_metadata_in_uow(uow, memory_id)
+        result = await h.actions.memory_queries.authorize_metadata_in_uow(
+            uow,
+            metadata,
+            MemoryReadContext(
+                household_id=h.context.principal.household_id,
+                actor_subject_id=h.context.principal.subject_id,
+            ),
+            purpose="owner_browser",
+            now=h.clock.now(),
+        )
+        await uow.rollback()
+        return result
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "change",
+    ("receipt", "revoke", "subject_generation", "guardian_generation", "guardian", "adult_class"),
+)
+async def test_fixture_proves_authority_change_preserves_opaque_visibility(
+    migrated_database, change
+):
+    async with _owner_memory_runtime(migrated_database) as h:
+        memory_id = await _approve_prepared(h)
+        _seed_successor_owner(h)
+        before = await _canonical_decision(h, memory_id)
+        assert before.visibility == "opaque" and before.consent.state == "current"
+        await _change_opaque_child_authority(h, change)
+        after = await _canonical_decision(h, memory_id)
+        assert after.visibility == "opaque" and after.consent.state == "blocked"
+        assert after != before
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("operation", ("detail", "list"))
+@pytest.mark.parametrize(
+    "change",
+    ("receipt", "revoke", "subject_generation", "guardian_generation", "guardian", "adult_class"),
+)
+async def test_final_snapshot_rejects_changed_authority_with_same_visibility(
+    migrated_database, monkeypatch, operation, change
+):
+    async with _owner_memory_runtime(migrated_database) as h:
+        memory_id = await _approve_prepared(h)
+        _seed_successor_owner(h)
+        reader, handle = _reader(h), _handle(h, memory_id)
+        before = await _canonical_decision(h, memory_id)
+        assert before.visibility == "opaque" and before.consent.state == "current"
+        completed = _after_phase(monkeypatch, 1, lambda: _change_opaque_child_authority(h, change))
+        with _observe_reads(h) as observed, pytest.raises(PermissionError):
+            if operation == "detail":
+                await reader.memory(h.context, handle)
+            else:
+                await reader.memories(h.context, MemoryFilter(profile_id=h.child_id))
+        assert len(completed) == 2 and observed.body_selects == []
+        assert observed.writes  # Only the explicit committed authority mutation.
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("phase", (1, 2))
+@pytest.mark.parametrize("expiry", ("idle_expires_at", "absolute_expires_at"))
+async def test_detail_session_expiry_between_phases_is_uniform_unavailable(
+    owner_memory_reader_runtime, monkeypatch, phase, expiry
+):
+    h, memory_id = owner_memory_reader_runtime
+    reader, handle = _reader(h), _handle(h, memory_id)
+    boundary = getattr(h.context.principal, expiry)
+    completed = _after_phase(
+        monkeypatch, phase, lambda: monkeypatch.setattr(h.clock, "now", lambda: boundary)
+    )
+    with _observe_reads(h) as observed, pytest.raises(PermissionError):
+        await reader.memory(h.context, handle)
+    assert len(completed) == phase + 1
+    assert len(observed.body_selects) == (0 if phase == 1 else 1)
+    assert observed.writes == []
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("expiry", ("idle_expires_at", "absolute_expires_at"))
+async def test_final_detail_rechecks_fresh_clock_after_last_authority_await(
+    owner_memory_reader_runtime, monkeypatch, expiry
+):
+    h, memory_id = owner_memory_reader_runtime
+    reader, handle = _reader(h), _handle(h, memory_id)
+    authority_type = type(h.owner.auth.sessions)
+    original = authority_type.require_current_in_uow
+    phases, calls, changed = [], {}, []
+
+    async def advance_after_real_authority(self, uow, context, now):
+        result = await original(self, uow, context, now)
+        if uow not in phases:
+            phases.append(uow)
+        calls[uow] = calls.get(uow, 0) + 1
+        if len(phases) == 3 and calls[uow] == 2:
+            boundary = getattr(context.principal, expiry)
+            monkeypatch.setattr(h.clock, "now", lambda: boundary)
+            changed.append(True)
+        return result
+
+    monkeypatch.setattr(authority_type, "require_current_in_uow", advance_after_real_authority)
+    with _observe_reads(h) as observed, pytest.raises(PermissionError):
+        await reader.memory(h.context, handle)
+    assert changed == [True] and len(phases) == 3
+    assert len(observed.body_selects) == 1 and observed.writes == []
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("phase", (1, 3))
+@pytest.mark.parametrize(
+    "field,value", (("owner_generation", True), ("profile_version", 0), ("session_version", 1.0))
+)
+async def test_detail_revalidates_actual_context_after_authority_await(
+    owner_memory_reader_runtime, monkeypatch, phase, field, value
+):
+    h, memory_id = owner_memory_reader_runtime
+    reader, handle = _reader(h), _handle(h, memory_id)
+    authority_type = type(h.owner.auth.sessions)
+    original = authority_type.require_current_in_uow
+    phases, changed = [], []
+
+    async def mutate_after_real_authority(self, uow, context, now):
+        result = await original(self, uow, context, now)
+        if uow not in phases:
+            phases.append(uow)
+        if len(phases) == phase and not changed:
+            object.__setattr__(result.principal, field, value)
+            changed.append(True)
+        return result
+
+    monkeypatch.setattr(authority_type, "require_current_in_uow", mutate_after_real_authority)
+    with _observe_reads(h) as observed, pytest.raises(PermissionError):
+        await reader.memory(h.context, handle)
+    assert changed == [True]
+    assert len(observed.body_selects) == (0 if phase == 1 else 1)
+    assert observed.writes == []
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("operation", ("detail", "list"))
+@pytest.mark.parametrize("case", ("expiry", "future_creation"))
+async def test_final_phase_captures_pending_temporal_boundaries_after_actual_reload(
+    owner_memory_reader_runtime, monkeypatch, operation, case
+):
+    h, memory_id = owner_memory_reader_runtime
+    proposal_id, start = uuid4(), h.clock.now()
+    await _stage_direct_deletes(
+        h,
+        memory_id,
+        proposal_ids=(proposal_id,),
+        expires_in=timedelta(seconds=1 if case == "expiry" else 30),
+    )
+    if case == "future_creation":
+        with h.database.engine.begin() as db:
+            db.exec_driver_sql(
+                "UPDATE action_proposals SET created_at=? WHERE id=?",
+                (utc_storage(start + timedelta(seconds=1)), str(proposal_id)),
+            )
+    reader, handle = _reader(h), _handle(h, memory_id)
+    original = ActionProposalService.reload_validated_in_uow
+    reloads = []
+
+    async def cross_after_authenticated_envelope(self, uow, target_id):
+        result = await original(self, uow, target_id)
+        if target_id == proposal_id:
+            reloads.append(result)
+            if len(reloads) == 2:
+                monkeypatch.setattr(h.clock, "now", lambda: start + timedelta(seconds=2))
+        return result
+
+    monkeypatch.setattr(
+        ActionProposalService, "reload_validated_in_uow", cross_after_authenticated_envelope
+    )
+    with _observe_reads(h) as observed, pytest.raises(PermissionError):
+        if operation == "detail":
+            await reader.memory(h.context, handle)
+        else:
+            # The future creation currently fails this projected state filter.
+            await reader.memories(
+                h.context, MemoryFilter(profile_id=h.child_id, states=("pending_delete",))
+            )
+    assert len(reloads) == 2
+    assert len(observed.body_selects) == (1 if operation == "detail" else 0)
+    assert observed.writes == []
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("phase", (1, 2))
+async def test_list_rechecks_session_window_after_each_selection(
+    owner_memory_reader_runtime, monkeypatch, phase
+):
+    h, _memory_id = owner_memory_reader_runtime
+    reader = _reader(h)
+    authority_type = type(h.owner.auth.sessions)
+    original = authority_type.require_current_in_uow
+    phases, calls, crossed = [], {}, []
+
+    async def expire_after_real_authority(self, uow, context, now):
+        result = await original(self, uow, context, now)
+        if uow not in phases:
+            phases.append(uow)
+        calls[uow] = calls.get(uow, 0) + 1
+        if len(phases) == phase and calls[uow] == 2:
+            monkeypatch.setattr(h.clock, "now", lambda: context.principal.idle_expires_at)
+            crossed.append(True)
+        return result
+
+    monkeypatch.setattr(authority_type, "require_current_in_uow", expire_after_real_authority)
+    with _observe_reads(h) as observed, pytest.raises(PermissionError):
+        await reader.memories(h.context, MemoryFilter(profile_id=h.child_id))
+    assert crossed == [True] and len(phases) == phase
+    assert observed.body_selects == observed.writes == []
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("operation", ("detail", "list"))
+@pytest.mark.parametrize("case", ("expiry", "future_creation"))
+async def test_final_phase_consumes_exact_consent_time_boundary(
+    owner_memory_reader_runtime, monkeypatch, operation, case
+):
+    h, memory_id = owner_memory_reader_runtime
+    if case == "expiry":
+        start = h.consent.expires_at - timedelta(seconds=1)
+        _renew_synthetic_owner_session(h, start)
+    else:
+        start = h.clock.now()
+        future = start + timedelta(seconds=1)
+        # Keep the real writer's child binding unchanged; the canonical fixture
+        # authenticates only the synthetic receipt's changed temporal fields.
+        _resign_receipt(
+            SimpleNamespace(
+                engine=h.database.engine,
+                household_id=h.context.principal.household_id,
+                child_id=h.child_id,
+                guardian_id=h.consent.guardian_id,
+                current_consent_id=h.consent.id,
+            ),
+            created_at=future,
+            expires_at=h.consent.expires_at,
+        )
+    decision = await _canonical_decision(h, memory_id)
+    assert decision.visibility == ("body" if case == "expiry" else "opaque")
+    assert decision.consent.state == ("current" if case == "expiry" else "blocked")
+    assert decision.next_change_at == start + timedelta(seconds=1)
+    reader, handle = _reader(h), _handle(h, memory_id)
+    original = LocalMemoryQueryService.authorize_metadata_in_uow
+    decisions = []
+
+    async def cross_after_real_consent(self, uow, metadata, context, *, purpose, now):
+        result = await original(self, uow, metadata, context, purpose=purpose, now=now)
+        if metadata.memory_id == memory_id:
+            decisions.append(result)
+            if len(decisions) == (3 if operation == "detail" and case == "expiry" else 2):
+                monkeypatch.setattr(h.clock, "now", lambda: start + timedelta(seconds=2))
+        return result
+
+    monkeypatch.setattr(
+        LocalMemoryQueryService, "authorize_metadata_in_uow", cross_after_real_consent
+    )
+    with _observe_reads(h) as observed, pytest.raises(PermissionError):
+        if operation == "detail":
+            await reader.memory(h.context, handle)
+        else:
+            # This row currently fails the filter, then crosses into eligibility.
+            await reader.memories(
+                h.context,
+                MemoryFilter(
+                    profile_id=h.child_id,
+                    consent_health=("blocked" if case == "expiry" else "current",),
+                ),
+            )
+    assert len(decisions) == (3 if operation == "detail" and case == "expiry" else 2)
+    assert len(observed.body_selects) == (1 if operation == "detail" and case == "expiry" else 0)
+    assert observed.writes == []
+
+
+@pytest.mark.asyncio
+async def test_interrupted_selection_never_returns_accumulated_partial_page(
+    owner_memory_reader_runtime, monkeypatch
+):
+    h, _child_id = owner_memory_reader_runtime
+    await _create_adult_content(h, _content_cases(h)["preference"])
+    reader = _reader(h)
+    original = LocalMemoryQueryService.authorize_metadata_in_uow
+    assessed = []
+
+    async def interrupted(self, uow, metadata, context, *, purpose, now):
+        decision = await original(self, uow, metadata, context, purpose=purpose, now=now)
+        assessed.append(decision)
+        if len(assessed) == 2:
+            raise RuntimeError("synthetic selection budget interrupted")
+        return decision
+
+    monkeypatch.setattr(LocalMemoryQueryService, "authorize_metadata_in_uow", interrupted)
+    with _observe_reads(h) as observed, pytest.raises(PermissionError):
+        await reader.memories(h.context, MemoryFilter())
+    assert len(assessed) == 2 and observed.rollbacks == 1
+    assert observed.body_selects == observed.writes == []

## tests/integration/storage/test_owner_memory_read_runtime.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/tests/integration/storage/test_owner_memory_read_runtime.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_memory_read_runtime.py
index e69de29..d70f821 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/tests/integration/storage/test_owner_memory_read_runtime.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_memory_read_runtime.py
@@ -0,0 +1,953 @@
+from __future__ import annotations
+
+import base64
+import hashlib
+import json
+from collections import defaultdict
+from collections.abc import Awaitable, Callable
+from contextlib import asynccontextmanager
+from dataclasses import dataclass, replace
+from typing import Any
+from uuid import UUID, uuid4
+
+import httpx
+import pytest
+import sqlalchemy as sa
+from cryptography.hazmat.primitives.asymmetric import ec
+from tuntun_core.adapters.sqlcipher.owner_memory_tokens import (
+    MemoryHandleTarget,
+    OwnerMemoryTokenCipher,
+)
+from tuntun_core.api.identity_memory_dtos import (
+    MemoryBodyView,
+    MemoryListView,
+    MemoryStorageImpactView,
+    OpaqueAdminMemoryView,
+)
+from tuntun_core.api.middleware import OwnerApiBoundaryConfig
+from tuntun_core.api.owner_app import OwnerAppDependencies, create_owner_app
+from tuntun_core.services.storage_time import utc_storage
+
+from tests.integration.storage import test_production_owner_passkeys as passkeys
+from tests.integration.storage.test_owner_memory_mutations import (
+    _owner_memory_runtime,
+    _prepare,
+    _verify,
+)
+from tests.integration.storage.test_owner_memory_snapshots import _stage_direct_deletes
+from tests.security.test_loopback_dpop import _proof
+
+pytestmark = pytest.mark.asyncio
+
+_HTTP_ORIGIN = "http://127.0.0.1:8787"
+
+
+def _admin_session_snapshot(engine: sa.Engine) -> tuple[tuple[object, ...], ...]:
+    with engine.connect() as connection:
+        return tuple(
+            tuple(row)
+            for row in connection.exec_driver_sql("SELECT * FROM admin_sessions ORDER BY id").all()
+        )
+
+
+def _is_dml(statement: str) -> bool:
+    return statement.lstrip().split(maxsplit=1)[0].upper() in {
+        "DELETE",
+        "INSERT",
+        "REPLACE",
+        "UPDATE",
+    }
+
+
+def _selects_memory_or_proposal_body(statement: str) -> bool:
+    normalized = " ".join(statement.lower().split())
+    if not normalized.startswith(("select ", "with ")):
+        return False
+    projection = normalized.split(" from ", maxsplit=1)[0]
+    if "memory_records" in normalized:
+        return "content_json" in projection or "*" in projection
+    if "memory_proposals" in normalized:
+        return any(
+            field in projection
+            for field in (
+                "claim_commitment_json",
+                "content_json",
+                "reason",
+                "source_receipt_ids_json",
+                "*",
+            )
+        )
+    # The existing action repository intentionally opens its encrypted envelope
+    # for canonical direct-delete authentication. It is not a memory body read.
+    return False
+
+
+def _is_action_envelope_reload(statement: str) -> bool:
+    normalized = " ".join(statement.lower().split())
+    return normalized.startswith("select * from action_proposals where id=")
+
+
+@dataclass
+class _SignedSession:
+    client: httpx.AsyncClient
+    proof_key: ec.EllipticCurvePrivateKey
+    token: str
+    nonce: str
+
+    async def get(self, path: str, *, require_nonce: bool = True) -> httpx.Response:
+        response = await self.client.get(
+            path,
+            headers={
+                "Authorization": f"Tuntun {self.token}",
+                "DPoP": _proof(
+                    self.proof_key,
+                    method="GET",
+                    url=_HTTP_ORIGIN + path,
+                    body=b"",
+                    token=self.token,
+                    nonce=self.nonce,
+                    jti=str(uuid4()),
+                ),
+            },
+        )
+        if require_nonce:
+            assert "dpop-nonce" in response.headers, response.text
+            self.nonce = response.headers["dpop-nonce"]
+        elif "dpop-nonce" in response.headers:
+            self.nonce = response.headers["dpop-nonce"]
+        return response
+
+
+@dataclass
+class _RouteRuntime:
+    harness: Any
+    memory_id: UUID
+    app: Any
+    session: _SignedSession
+    statements: dict[str, list[str]]
+    rollback_counts: dict[str, int]
+    contexts: dict[str, list[Any]]
+    results: dict[str, list[Any]]
+
+    def tokens(self) -> OwnerMemoryTokenCipher:
+        return OwnerMemoryTokenCipher(
+            self.harness.keys.profile.root_key,
+            source_key_id=self.harness.keys.profile.key_id,
+            household_id=self.harness.context.principal.household_id,
+        )
+
+    async def require_positive(
+        self,
+        *,
+        detail_projection: str = "authorized_body",
+    ) -> tuple[str, dict[str, Any], dict[str, Any]]:
+        listed = await self.session.get(f"/api/v1/memories?profile_id={self.harness.child_id}")
+        assert listed.status_code == 200, listed.text
+        listed_body = listed.json()
+        assert listed_body["next_cursor"] is None
+        assert len(listed_body["items"]) == 1
+        item = listed_body["items"][0]
+        assert item["projection_kind"] == "opaque_admin"
+        assert item["kind"] == "preference"
+        assert not {
+            "audience",
+            "content",
+            "profile_id",
+            "sensitivity",
+            "subject_id",
+        }.intersection(item)
+        handle = item["memory_handle"]
+        assert type(handle) is str and handle.startswith("memh_v1_")
+
+        detailed = await self.session.get(f"/api/v1/memories/{handle}")
+        assert detailed.status_code == 200, detailed.text
+        detail = detailed.json()
+        assert detail["projection_kind"] == detail_projection
+        assert detail["memory_handle"] == handle
+        assert detail["kind"] == "preference"
+        if detail_projection == "authorized_body":
+            assert detail["content"] == {
+                "category": "voice",
+                "key": "detail",
+                "kind": "preference",
+                "strength_micros": 900000,
+                "value": "brief",
+            }
+        else:
+            assert detail_projection == "opaque_admin"
+            assert "content" not in detail
+        return handle, item, detail
+
+
+async def _login(
+    client: httpx.AsyncClient,
+    harness: Any,
+    *,
+    subject_id: UUID,
+    sign_count: int,
+    private_key: ec.EllipticCurvePrivateKey | None = None,
+    credential_id_bytes: bytes | None = None,
+) -> _SignedSession:
+    options = await client.post("/api/v1/auth/login/passkey/options", json={})
+    assert options.status_code == 200, options.text
+    options_body = json.loads(base64.b64decode(options.json()["public_key_options_json_b64"]))
+    proof_key = ec.generate_private_key(ec.SECP256R1())
+    assertion = passkeys._assertion(
+        private_key=harness.private_key if private_key is None else private_key,
+        challenge=passkeys._unb64url(options_body["challenge"]),
+        user_handle=passkeys._user_handle(
+            harness.context.principal.household_id,
+            subject_id,
+        ),
+        sign_count=sign_count,
+    )
+    if credential_id_bytes is not None:
+        assertion = assertion.model_copy(
+            update={"credential_id_b64": base64.b64encode(credential_id_bytes).decode("ascii")}
+        )
+    login = await client.post(
+        "/api/v1/auth/login/passkey/verify",
+        json={
+            "assertion": assertion.model_dump(mode="json"),
+            "proof_public_key_p256_jwk_b64": passkeys._proof_public_key_b64(proof_key),
+        },
+    )
+    assert login.status_code == 200, login.text
+    return _SignedSession(
+        client=client,
+        proof_key=proof_key,
+        token=login.json()["loopback_token"],
+        nonce=login.json()["proof_nonce"],
+    )
+
+
+def _seed_successor_owner(
+    harness: Any,
+) -> tuple[UUID, ec.EllipticCurvePrivateKey, bytes]:
+    previous = harness.context.principal
+    successor_id, credential_id = uuid4(), uuid4()
+    credential_bytes = uuid4().bytes + uuid4().bytes
+    private_key = ec.generate_private_key(ec.SECP256R1())
+    now_text = utc_storage(harness.clock.now())
+    with harness.database.engine.begin() as connection:
+        connection.exec_driver_sql(
+            "UPDATE subjects SET profile_class='adult' WHERE id=?",
+            (str(previous.subject_id),),
+        )
+        connection.exec_driver_sql(
+            "INSERT INTO subjects "
+            "(id,household_id,guardian_id,guardian_generation,profile_class,"
+            "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
+            "active,authority_generation,version,next_reenrollment_reminder_at,created_at,"
+            "updated_at,revoked_at) VALUES(?,?,NULL,0,'owner',?,NULL,?,1,2,1,NULL,?,?,NULL)",
+            (
+                str(successor_id),
+                str(previous.household_id),
+                b"successor-owner",
+                b"[]",
+                now_text,
+                now_text,
+            ),
+        )
+        connection.exec_driver_sql(
+            "UPDATE current_owner_authority SET subject_id=?,owner_generation=2,changed_at=? "
+            "WHERE household_id=?",
+            (str(successor_id), now_text, str(previous.household_id)),
+        )
+        connection.exec_driver_sql(
+            "INSERT INTO webauthn_credentials "
+            "(id,household_id,subject_id,capability,credential_id_bytes,credential_id_sha256,"
+            "public_key_cose,user_handle,sign_count,transports_json,rp_id,origin,"
+            "owner_generation,profile_version,credential_version,aaguid,attestation_format,"
+            "device_type,backed_up,created_at,last_used_at,revoked_at) "
+            "SELECT ?,household_id,?,capability,?,?,?,?,0,transports_json,rp_id,origin,"
+            "2,1,1,aaguid,attestation_format,device_type,backed_up,?,NULL,NULL "
+            "FROM webauthn_credentials WHERE household_id=? AND subject_id=?",
+            (
+                str(credential_id),
+                str(successor_id),
+                credential_bytes,
+                hashlib.sha256(credential_bytes).digest(),
+                passkeys._cose_p256_public_key(private_key),
+                passkeys._user_handle(previous.household_id, successor_id),
+                now_text,
+                str(previous.household_id),
+                str(previous.subject_id),
+            ),
+        )
+    return successor_id, private_key, credential_bytes
+
+
+@asynccontextmanager
+async def _actual_route_runtime(
+    migrated_database: Any,
+    *,
+    successor_owner: bool = False,
+):
+    async with _owner_memory_runtime(migrated_database) as harness:
+        intent, idempotency_key, prepared = await _prepare(harness)
+        grant = await _verify(harness, prepared, idempotency_key)
+        receipt = await harness.owner.mutations.execute(
+            harness.context,
+            intent,
+            idempotency_key,
+            grant.step_up_grant_id,
+        )
+        assert receipt.outcome == "executed"
+        evidence = prepared.proposal.draft.child_decision_evidence
+        assert evidence is not None and type(evidence.result_memory_id) is UUID
+        memory_id = evidence.result_memory_id
+        if successor_owner:
+            subject_id, login_private_key, credential_id_bytes = _seed_successor_owner(harness)
+            login_sign_count = 1
+        else:
+            subject_id = harness.context.principal.subject_id
+            login_private_key = harness.private_key
+            credential_id_bytes = None
+            login_sign_count = harness.sign_count + 1
+
+        statements: dict[str, list[str]] = defaultdict(list)
+        rollback_counts: dict[str, int] = defaultdict(int)
+        contexts: dict[str, list[Any]] = defaultdict(list)
+        results: dict[str, list[Any]] = defaultdict(list)
+
+        async def observed_read(
+            phase: str,
+            reader: Callable[..., Awaitable[Any]],
+            context: Any,
+            argument: object,
+        ) -> Any:
+            contexts[phase].append(context)
+
+            def observe(
+                connection: object,
+                cursor: object,
+                statement: str,
+                parameters: object,
+                query_context: object,
+                executemany: bool,
+            ) -> None:
+                del connection, cursor, parameters, query_context, executemany
+                statements[phase].append(statement)
+
+            def record_rollback(connection: object) -> None:
+                del connection
+                rollback_counts[phase] += 1
+
+            sa.event.listen(harness.database.engine, "before_cursor_execute", observe)
+            sa.event.listen(harness.database.engine, "rollback", record_rollback)
+            try:
+                result = await reader(context, argument)
+                results[phase].append(result)
+                return result
+            finally:
+                sa.event.remove(harness.database.engine, "before_cursor_execute", observe)
+                sa.event.remove(harness.database.engine, "rollback", record_rollback)
+
+        original_reads = harness.owner.reads
+        reads = replace(
+            original_reads,
+            memory_list_reader=lambda context, filters: observed_read(
+                "list",
+                original_reads.memory_list_reader,
+                context,
+                filters,
+            ),
+            memory_reader=lambda context, handle: observed_read(
+                "detail",
+                original_reads.memory_reader,
+                context,
+                handle,
+            ),
+        )
+        app = create_owner_app(
+            OwnerAppDependencies(
+                boundary=OwnerApiBoundaryConfig(
+                    access_mode="loopback",
+                    allowed_host="127.0.0.1:8787",
+                    allowed_origin=_HTTP_ORIGIN,
+                ),
+                auth=harness.owner.auth,
+                reads=reads,
+                profile_mutations=harness.owner.profile_mutations,
+                downloads=harness.owner.downloads,
+            )
+        )
+        transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 47000))
+        async with httpx.AsyncClient(
+            transport=transport,
+            base_url=_HTTP_ORIGIN,
+            headers={"Origin": _HTTP_ORIGIN},
+        ) as client:
+            session = await _login(
+                client,
+                harness,
+                subject_id=subject_id,
+                sign_count=login_sign_count,
+                private_key=login_private_key,
+                credential_id_bytes=credential_id_bytes,
+            )
+            yield _RouteRuntime(
+                harness=harness,
+                memory_id=memory_id,
+                app=app,
+                session=session,
+                statements=statements,
+                rollback_counts=rollback_counts,
+                contexts=contexts,
+                results=results,
+            )
+
+
+def _assert_uniform_unavailable(response: httpx.Response, memory_id: UUID) -> None:
+    assert response.status_code == 503, response.text
+    assert response.json() == {"detail": {"code": "owner_read_unavailable"}}
+    assert "brief" not in response.text
+    assert str(memory_id) not in response.text
+
+
+def _assert_unauthorized(
+    response: httpx.Response,
+    *,
+    code: str,
+    memory_id: UUID,
+) -> None:
+    assert response.status_code == 401, response.text
+    assert response.json() == {"detail": {"code": code}}
+    assert "brief" not in response.text
+    assert str(memory_id) not in response.text
+
+
+def _apply_authority_change(route: _RouteRuntime, change: str) -> None:
+    principal = route.contexts["detail"][-1].principal
+    now_text = utc_storage(route.harness.clock.now())
+    statements = {
+        "session": (
+            "UPDATE admin_sessions SET revoked_at=? WHERE id=?",
+            (now_text, str(principal.admin_session_id)),
+        ),
+        "credential": (
+            "UPDATE webauthn_credentials SET revoked_at=?,"
+            "credential_version=credential_version+1 WHERE id=(SELECT credential_id "
+            "FROM webauthn_session_authorities WHERE admin_session_id=?)",
+            (now_text, str(principal.admin_session_id)),
+        ),
+        "owner": (
+            "UPDATE current_owner_authority SET owner_generation=owner_generation+1,"
+            "changed_at=? WHERE household_id=?",
+            (now_text, str(principal.household_id)),
+        ),
+    }
+    statement, parameters = statements[change]
+    with route.harness.database.engine.begin() as connection:
+        assert connection.exec_driver_sql(statement, parameters).rowcount == 1
+
+
+async def test_actual_owner_session_lists_opaque_child_memory_then_reads_exact_body(
+    migrated_database: Any,
+) -> None:
+    async with _owner_memory_runtime(migrated_database) as harness:
+        intent, idempotency_key, prepared = await _prepare(harness)
+        grant = await _verify(harness, prepared, idempotency_key)
+        receipt = await harness.owner.mutations.execute(
+            harness.context,
+            intent,
+            idempotency_key,
+            grant.step_up_grant_id,
+        )
+        assert receipt.outcome == "executed"
+        with harness.database.engine.connect() as connection:
+            stored = connection.exec_driver_sql(
+                "SELECT subject_id,kind,content_json FROM memory_records"
+            ).one()
+        assert stored[0] == str(harness.child_id)
+        assert stored[1] == "preference"
+        assert json.loads(stored[2]) == {
+            "category": "voice",
+            "key": "detail",
+            "kind": "preference",
+            "strength_micros": 900000,
+            "value": "brief",
+        }
+
+        statements: dict[str, list[str]] = defaultdict(list)
+        rollback_counts: dict[str, int] = defaultdict(int)
+
+        async def observed_read(
+            phase: str,
+            reader: Callable[..., Awaitable[Any]],
+            *arguments: object,
+        ) -> Any:
+            def observe(
+                connection: object,
+                cursor: object,
+                statement: str,
+                parameters: object,
+                context: object,
+                executemany: bool,
+            ) -> None:
+                del connection, cursor, parameters, context, executemany
+                statements[phase].append(statement)
+
+            def record_rollback(connection: object) -> None:
+                del connection
+                rollback_counts[phase] += 1
+
+            sa.event.listen(harness.database.engine, "before_cursor_execute", observe)
+            sa.event.listen(harness.database.engine, "rollback", record_rollback)
+            try:
+                return await reader(*arguments)
+            finally:
+                sa.event.remove(harness.database.engine, "before_cursor_execute", observe)
+                sa.event.remove(harness.database.engine, "rollback", record_rollback)
+
+        reads = replace(
+            harness.owner.reads,
+            memory_list_reader=lambda context, filters: observed_read(
+                "list",
+                harness.owner.reads.memory_list_reader,
+                context,
+                filters,
+            ),
+            memory_reader=lambda context, handle: observed_read(
+                "detail",
+                harness.owner.reads.memory_reader,
+                context,
+                handle,
+            ),
+        )
+        app = create_owner_app(
+            OwnerAppDependencies(
+                boundary=OwnerApiBoundaryConfig(
+                    access_mode="loopback",
+                    allowed_host="127.0.0.1:8787",
+                    allowed_origin=_HTTP_ORIGIN,
+                ),
+                auth=harness.owner.auth,
+                reads=reads,
+                profile_mutations=harness.owner.profile_mutations,
+                downloads=harness.owner.downloads,
+            )
+        )
+        proof_key = ec.generate_private_key(ec.SECP256R1())
+        transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 47000))
+        async with httpx.AsyncClient(
+            transport=transport,
+            base_url=_HTTP_ORIGIN,
+            headers={"Origin": _HTTP_ORIGIN},
+        ) as client:
+            options = await client.post("/api/v1/auth/login/passkey/options", json={})
+            assert options.status_code == 200, options.text
+            options_body = json.loads(
+                base64.b64decode(options.json()["public_key_options_json_b64"])
+            )
+            login = await client.post(
+                "/api/v1/auth/login/passkey/verify",
+                json={
+                    "assertion": passkeys._assertion(
+                        private_key=harness.private_key,
+                        challenge=passkeys._unb64url(options_body["challenge"]),
+                        user_handle=passkeys._user_handle(
+                            harness.context.principal.household_id,
+                            harness.context.principal.subject_id,
+                        ),
+                        sign_count=2,
+                    ).model_dump(mode="json"),
+                    "proof_public_key_p256_jwk_b64": passkeys._proof_public_key_b64(proof_key),
+                },
+            )
+            assert login.status_code == 200, login.text
+            token = login.json()["loopback_token"]
+            nonce = login.json()["proof_nonce"]
+            sessions_before_reads = _admin_session_snapshot(harness.database.engine)
+
+            async def signed(path: str) -> httpx.Response:
+                nonlocal nonce
+                response = await client.get(
+                    path,
+                    headers={
+                        "Authorization": f"Tuntun {token}",
+                        "DPoP": _proof(
+                            proof_key,
+                            method="GET",
+                            url=_HTTP_ORIGIN + path,
+                            body=b"",
+                            token=token,
+                            nonce=nonce,
+                            jti=str(uuid4()),
+                        ),
+                    },
+                )
+                assert "dpop-nonce" in response.headers, response.text
+                nonce = response.headers["dpop-nonce"]
+                return response
+
+            listed = await signed(f"/api/v1/memories?profile_id={harness.child_id}")
+            assert listed.status_code == 200, listed.text
+            listed_body = listed.json()
+            assert listed_body["next_cursor"] is None
+            assert len(listed_body["items"]) == 1
+            item = listed_body["items"][0]
+            assert item["projection_kind"] == "opaque_admin"
+            assert item["kind"] == "preference"
+            assert item["consent_health"]["state"] == "current"
+            assert not {
+                "audience",
+                "content",
+                "profile_id",
+                "sensitivity",
+                "subject_id",
+            }.intersection(item)
+            handle = item["memory_handle"]
+            assert type(handle) is str and handle.startswith("memh_v1_")
+
+            detailed = await signed(f"/api/v1/memories/{handle}")
+            assert detailed.status_code == 200, detailed.text
+            detail_body = detailed.json()
+            assert detail_body["projection_kind"] == "authorized_body"
+            assert detail_body["memory_handle"] == handle
+            assert detail_body["kind"] == "preference"
+            assert detail_body["content"] == {
+                "category": "voice",
+                "key": "detail",
+                "kind": "preference",
+                "strength_micros": 900000,
+                "value": "brief",
+            }
+            assert detail_body["consent_health"]["state"] == "current"
+
+        assert _admin_session_snapshot(harness.database.engine) == sessions_before_reads
+        assert rollback_counts == {"list": 2, "detail": 3}
+        assert not [
+            statement
+            for phase_statements in statements.values()
+            for statement in phase_statements
+            if _is_dml(statement)
+        ]
+        assert not [
+            statement
+            for statement in statements["list"]
+            if _selects_memory_or_proposal_body(statement)
+        ]
+        assert any("content_json" in statement.lower() for statement in statements["detail"])
+
+
+@pytest.mark.parametrize(
+    "case",
+    ("malformed", "tampered", "wrong_scope", "stale_version", "unknown", "deleted"),
+)
+async def test_authenticated_bad_handles_are_uniform_and_never_reach_memory_body(
+    migrated_database: Any,
+    case: str,
+) -> None:
+    async with _actual_route_runtime(migrated_database) as route:
+        handle, _item, _detail = await route.require_positive()
+        context = route.contexts["detail"][-1]
+        if case == "malformed":
+            rejected_handle = "memh_v1_AAAAAAAA"
+        elif case == "tampered":
+            rejected_handle = handle[:-1] + ("A" if handle[-1] != "A" else "B")
+        elif case == "wrong_scope":
+            rejected_handle = route.tokens().seal_memory(
+                context,
+                MemoryHandleTarget(
+                    route.memory_id,
+                    route.harness.context.principal.subject_id,
+                    1,
+                ),
+            )
+        elif case == "unknown":
+            rejected_handle = route.tokens().seal_memory(
+                context,
+                MemoryHandleTarget(uuid4(), route.harness.child_id, 1),
+            )
+        else:
+            rejected_handle = handle
+            with route.harness.database.engine.begin() as connection:
+                if case == "stale_version":
+                    changed = connection.exec_driver_sql(
+                        "UPDATE memory_records SET version=2 WHERE memory_id=?",
+                        (str(route.memory_id),),
+                    ).rowcount
+                else:
+                    changed = connection.exec_driver_sql(
+                        "UPDATE memory_records SET deleted_at=?,deleted_by_subject_id=?,"
+                        "deleted_proposal_id=? WHERE memory_id=?",
+                        (
+                            utc_storage(route.harness.clock.now()),
+                            str(route.harness.context.principal.subject_id),
+                            str(uuid4()),
+                            str(route.memory_id),
+                        ),
+                    ).rowcount
+                assert changed == 1
+
+        statement_offset = len(route.statements["detail"])
+        context_offset = len(route.contexts["detail"])
+        response = await route.session.get(f"/api/v1/memories/{rejected_handle}")
+
+        _assert_uniform_unavailable(response, route.memory_id)
+        assert len(route.contexts["detail"]) == context_offset + 1
+        assert not any(
+            _selects_memory_or_proposal_body(statement)
+            for statement in route.statements["detail"][statement_offset:]
+        )
+
+
+async def test_handle_from_another_current_session_is_uniformly_unavailable(
+    migrated_database: Any,
+) -> None:
+    async with _actual_route_runtime(migrated_database) as route:
+        await route.require_positive()
+        transport = httpx.ASGITransport(app=route.app, client=("127.0.0.1", 47001))
+        async with httpx.AsyncClient(
+            transport=transport,
+            base_url=_HTTP_ORIGIN,
+            headers={"Origin": _HTTP_ORIGIN},
+        ) as second_client:
+            second = await _login(
+                second_client,
+                route.harness,
+                subject_id=route.harness.context.principal.subject_id,
+                sign_count=route.harness.sign_count + 2,
+            )
+            listed = await second.get(f"/api/v1/memories?profile_id={route.harness.child_id}")
+            assert listed.status_code == 200, listed.text
+            second_handle = listed.json()["items"][0]["memory_handle"]
+            detailed = await second.get(f"/api/v1/memories/{second_handle}")
+            assert detailed.status_code == 200, detailed.text
+            assert detailed.json()["memory_handle"] == second_handle
+
+        statement_offset = len(route.statements["detail"])
+        rejected = await route.session.get(f"/api/v1/memories/{second_handle}")
+        _assert_uniform_unavailable(rejected, route.memory_id)
+        assert not any(
+            _selects_memory_or_proposal_body(statement)
+            for statement in route.statements["detail"][statement_offset:]
+        )
+
+
+@pytest.mark.parametrize("corruption", ("source_receipts", "consent_receipt"))
+async def test_corrupted_memory_source_or_authority_is_uniformly_unavailable(
+    migrated_database: Any,
+    corruption: str,
+) -> None:
+    async with _actual_route_runtime(migrated_database) as route:
+        handle, _item, _detail = await route.require_positive()
+        with route.harness.database.engine.begin() as connection:
+            if corruption == "source_receipts":
+                changed = connection.exec_driver_sql(
+                    "UPDATE memory_records SET source_receipt_ids_json=? WHERE memory_id=?",
+                    (json.dumps(["not-a-uuid"]), str(route.memory_id)),
+                ).rowcount
+            else:
+                changed = connection.exec_driver_sql(
+                    "UPDATE consent_receipts SET receipt_hmac=? WHERE id=?",
+                    (b"x" * 32, str(route.harness.consent.id)),
+                ).rowcount
+            assert changed == 1
+
+        statement_offset = len(route.statements["detail"])
+        rejected = await route.session.get(f"/api/v1/memories/{handle}")
+        _assert_uniform_unavailable(rejected, route.memory_id)
+        assert not any(
+            _selects_memory_or_proposal_body(statement)
+            for statement in route.statements["detail"][statement_offset:]
+        )
+
+
+@pytest.mark.parametrize("change", ("session", "credential", "owner"))
+async def test_real_authority_revocation_rejects_before_memory_reader_without_nonce(
+    migrated_database: Any,
+    change: str,
+) -> None:
+    async with _actual_route_runtime(migrated_database) as route:
+        await route.require_positive()
+        context_counts = {phase: len(values) for phase, values in route.contexts.items()}
+        statement_counts = {phase: len(values) for phase, values in route.statements.items()}
+        _apply_authority_change(route, change)
+
+        rejected = await route.session.get(
+            f"/api/v1/memories?profile_id={route.harness.child_id}",
+            require_nonce=False,
+        )
+
+        _assert_unauthorized(
+            rejected,
+            code="owner_dpop_proof_rejected",
+            memory_id=route.memory_id,
+        )
+        assert "dpop-nonce" not in rejected.headers
+        assert {phase: len(values) for phase, values in route.contexts.items()} == context_counts
+        assert {
+            phase: len(values) for phase, values in route.statements.items()
+        } == statement_counts
+
+
+@pytest.mark.parametrize("endpoint", ("list", "detail"))
+@pytest.mark.parametrize("change", ("session", "credential", "owner"))
+async def test_route_final_authority_check_rejects_after_successful_reader_phase(
+    migrated_database: Any,
+    endpoint: str,
+    change: str,
+) -> None:
+    async with _actual_route_runtime(migrated_database) as route:
+        handle, _item, _detail = await route.require_positive()
+        service = route.harness.owner.auth.sessions
+        original = service.require_current_loopback_principal
+        phase = "list" if endpoint == "list" else "detail"
+        context_offset = len(route.contexts[phase])
+        result_offset = len(route.results[phase])
+        statement_offset = len(route.statements[phase])
+        calls = 0
+
+        async def change_before_publication(current: Any) -> Any:
+            nonlocal calls
+            calls += 1
+            if calls == 2:
+                _apply_authority_change(route, change)
+            return await original(current)
+
+        service.require_current_loopback_principal = change_before_publication
+        path = (
+            f"/api/v1/memories?profile_id={route.harness.child_id}"
+            if endpoint == "list"
+            else f"/api/v1/memories/{handle}"
+        )
+        try:
+            rejected = await route.session.get(path)
+        finally:
+            service.require_current_loopback_principal = original
+
+        _assert_unauthorized(
+            rejected,
+            code="owner_session_rejected",
+            memory_id=route.memory_id,
+        )
+        assert calls == 2
+        assert len(route.contexts[phase]) == context_offset + 1
+        assert len(route.results[phase]) == result_offset + 1
+        if endpoint == "list":
+            assert not any(
+                _selects_memory_or_proposal_body(statement)
+                for statement in route.statements[phase][statement_offset:]
+            )
+        else:
+            assert any(
+                "content_json" in statement.lower()
+                for statement in route.statements[phase][statement_offset:]
+            )
+
+
+@pytest.mark.parametrize("case", ("list", "detail", "list_equality"))
+async def test_malformed_successful_memory_dto_is_uniformly_unavailable(
+    migrated_database: Any,
+    case: str,
+) -> None:
+    async with _actual_route_runtime(migrated_database) as route:
+        handle, _item, _detail = await route.require_positive()
+        current = route.app._inner.state.owner_read_ports
+        if case in {"list", "list_equality"}:
+            valid = route.results["list"][-1]
+            assert type(valid) is MemoryListView
+            if case == "list":
+                valid_item = valid.items[0]
+                malformed_item = valid_item.model_copy(
+                    update={
+                        "storage_impact": MemoryStorageImpactView.model_construct(
+                            storage_band="private-runtime-sentinel",
+                            pending_erasure=False,
+                        )
+                    }
+                )
+                assert type(malformed_item) is OpaqueAdminMemoryView
+                malformed = valid.model_copy(update={"items": (malformed_item,)})
+            else:
+                malformed = valid.model_copy(
+                    update={"next_cursor": "private-runtime-equality-sentinel"}
+                )
+                object.__delattr__(malformed, "__pydantic_extra__")
+
+            async def malformed_reader(context: object, filters: object) -> object:
+                del context, filters
+                return malformed
+
+            route.app._inner.state.owner_read_ports = replace(
+                current,
+                memory_list_reader=malformed_reader,
+            )
+            path = f"/api/v1/memories?profile_id={route.harness.child_id}"
+        else:
+            valid = route.results["detail"][-1]
+            assert type(valid) is MemoryBodyView
+            malformed = valid.model_copy(update={"kind": "semantic"})
+
+            async def malformed_reader(context: object, supplied_handle: str) -> object:
+                del context, supplied_handle
+                return malformed
+
+            route.app._inner.state.owner_read_ports = replace(
+                current,
+                memory_reader=malformed_reader,
+            )
+            path = f"/api/v1/memories/{handle}"
+
+        rejected = await route.session.get(path)
+        _assert_uniform_unavailable(rejected, route.memory_id)
+        assert "private-runtime-equality-sentinel" not in rejected.text
+
+
+async def test_actual_pending_direct_delete_uses_authenticated_envelope_on_routes(
+    migrated_database: Any,
+) -> None:
+    async with _actual_route_runtime(migrated_database) as route:
+        await _stage_direct_deletes(
+            route.harness,
+            route.memory_id,
+            proposal_ids=(uuid4(),),
+        )
+        sessions_before = _admin_session_snapshot(route.harness.database.engine)
+
+        _handle, item, detail = await route.require_positive()
+
+        for projection in (item, detail):
+            assert projection["state"] == "pending_delete"
+            assert projection["storage_impact"]["pending_erasure"] is True
+            assert projection["count_impact"]["pending_lifecycle_actions"] == 1
+        assert any(_is_action_envelope_reload(statement) for statement in route.statements["list"])
+        assert any(
+            _is_action_envelope_reload(statement) for statement in route.statements["detail"]
+        )
+        assert not any(
+            _selects_memory_or_proposal_body(statement) for statement in route.statements["list"]
+        )
+        assert not any(
+            _is_dml(statement)
+            for phase_statements in route.statements.values()
+            for statement in phase_statements
+        )
+        assert route.rollback_counts == {"list": 2, "detail": 3}
+        assert _admin_session_snapshot(route.harness.database.engine) == sessions_before
+
+
+async def test_actual_successor_owner_gets_opaque_child_detail_without_body_sql(
+    migrated_database: Any,
+) -> None:
+    async with _actual_route_runtime(migrated_database, successor_owner=True) as route:
+        sessions_before = _admin_session_snapshot(route.harness.database.engine)
+
+        _handle, item, detail = await route.require_positive(detail_projection="opaque_admin")
+
+        assert item["consent_health"]["state"] == "current"
+        assert detail["consent_health"]["state"] == "current"
+        assert not any(
+            _selects_memory_or_proposal_body(statement)
+            for statement in route.statements["list"] + route.statements["detail"]
+        )
+        assert not any(
+            _is_dml(statement)
+            for phase_statements in route.statements.values()
+            for statement in phase_statements
+        )
+        assert route.rollback_counts == {"list": 2, "detail": 2}
+        assert _admin_session_snapshot(route.harness.database.engine) == sessions_before

## tests/integration/storage/test_owner_read_runtime.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/tests/integration/storage/test_owner_read_runtime.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_read_runtime.py
index 5236dc9..0341e5c 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/tests/integration/storage/test_owner_read_runtime.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_read_runtime.py
@@ -350,20 +350,28 @@ async def test_owner_mutation_runtime_exposes_real_reads_and_http_routes(
         assert metadata._factory is factory
         assert metadata._clock is clock
         assert metadata._keys is keys
         assert metadata._authority is service
         backups = runtime.reads.backup_list_reader.__self__
         assert runtime.reads.backups.__self__ is runtime.reads
         assert backups._household_id == household_id
         assert backups._factory is factory
         assert backups._clock is clock
         assert backups._authority is service
+        memories = runtime.reads.memory_reader.__self__
+        assert runtime.reads.memory_list_reader.__self__ is memories
+        assert memories._household_id == household_id
+        assert memories._factory is factory
+        assert memories._clock is clock
+        assert memories._authority is service
+        assert memories._queries is actions.memory_queries
+        assert memories._actions is actions.action_proposals
 
         authority_uows: list[object] = []
         authority_contexts: list[OwnerRequestContext] = []
         original_require_current_in_uow = service.require_current_in_uow
 
         async def require_current_in_uow(
             uow: object,
             supplied_context: OwnerRequestContext,
             now: Any,
         ) -> OwnerRequestContext:
@@ -459,28 +467,26 @@ async def test_owner_mutation_runtime_exposes_real_reads_and_http_routes(
 
         unsupported_calls = (
             (runtime.reads.overview_reader, (context,)),
             (runtime.reads.provider_list_reader, (context,)),
             (runtime.reads.budget_reader, (context,)),
             (runtime.reads.reachy_reader, (context,)),
             (runtime.reads.offline_capability_reader, (context,)),
             (runtime.reads.privacy_reader, (context,)),
             (runtime.reads.access_config_reader, (context,)),
             (runtime.reads.consent_list_reader, (context, profile_id)),
-            (runtime.reads.memory_reader, (context, "memh_v1_abcdefghijklmnop")),
-            (runtime.reads.memory_list_reader, (context, object())),
             (runtime.reads.approval_list_reader, (context, object())),
             (runtime.reads.owner_search_reader, (context, object())),
             (runtime.reads.search_status_reader, (context,)),
             (runtime.reads.audit_list_reader, (context, object())),
         )
-        assert len(unsupported_calls) == 14
+        assert len(unsupported_calls) == 12
         for reader, arguments in unsupported_calls:
             with pytest.raises(PermissionError, match="^owner_read_source_unavailable$"):
                 await reader(*arguments)
 
         app = create_owner_app(
             OwnerAppDependencies(
                 boundary=OwnerApiBoundaryConfig(
                     access_mode="loopback",
                     allowed_host="127.0.0.1:8787",
                     allowed_origin=mutation_support._HTTP_ORIGIN,

## tests/integration/actions/test_action_repository.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/tests/integration/actions/test_action_repository.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/actions/test_action_repository.py
index 7d0b3f0..3db3edf 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/tests/integration/actions/test_action_repository.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/actions/test_action_repository.py
@@ -1,18 +1,20 @@
 from __future__ import annotations
 
+from dataclasses import replace
 from datetime import UTC, datetime, timedelta
 from types import SimpleNamespace
 from typing import cast
 from uuid import UUID, uuid4, uuid5
 
 import pytest
+import sqlalchemy as sa
 from sqlalchemy.exc import IntegrityError
 from tuntun_contracts.actions import (
     ActionBinding,
     ActionReceipt,
     TimerCreateActionDraft,
     ValidatedActionProposal,
 )
 from tuntun_contracts.audit import AuditDraft
 from tuntun_contracts.base import Commitment
 from tuntun_contracts.memory import ProposalContext
@@ -20,20 +22,23 @@ from tuntun_contracts.policy import (
     AssuranceLevel,
     AuthContext,
     AuthenticationRequest,
     AuthenticationResponse,
 )
 from tuntun_core.adapters.sqlcipher.action_claim_repositories import (
     action_claim_repository_facades,
 )
 from tuntun_core.adapters.sqlcipher.action_proposal_crypto import ActionProposalCrypto
 from tuntun_core.adapters.sqlcipher.action_repositories import (
+    SqlActionProposalRepository,
+    _pack_action_proposal_values,
+    _unpack_action_proposal_row,
     action_receipt_repository_facades,
     action_repository_facades,
 )
 from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
 from tuntun_core.adapters.sqlcipher.subject_revocation_effect_repository import (
     SubjectRevocationEffectRepository,
 )
 from tuntun_core.adapters.sqlcipher.subject_revocation_outbox_repository import (
     SubjectRevocationOutboxRepository,
 )
@@ -59,20 +64,72 @@ from tuntun_core.services.identity.subject_revocation_handlers import (
 )
 from tuntun_core.services.policy.action_registry import ActionRegistry
 from tuntun_core.services.storage_time import utc_storage
 from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWorkFactory
 
 from tests.identity_support import task1_test_identity_keys
 
 _NOW = datetime(2026, 9, 4, 20, 0, tzinfo=UTC)
 
 
+def test_action_proposal_row_scalar_codec_is_exact_and_closed() -> None:
+    packed = _pack_action_proposal_values(
+        {
+            "none": None,
+            "text": "value",
+            "integer": 7,
+            "bytes": b"bytes",
+            "bytearray": bytearray(b"bytearray"),
+            "memoryview": memoryview(b"memoryview"),
+        }
+    )
+    assert type(packed) is bytes
+    assert _unpack_action_proposal_row(packed) == {
+        "none": None,
+        "text": "value",
+        "integer": 7,
+        "bytes": b"bytes",
+        "bytearray": b"bytearray",
+        "memoryview": b"memoryview",
+    }
+
+    for row in (
+        {"bool": True},
+        {"object": object()},
+        cast(dict[str, object], {1: "non-string-key"}),
+    ):
+        with pytest.raises(ValueError, match="action proposal row"):
+            _pack_action_proposal_values(row)
+
+
+@pytest.mark.parametrize(
+    "packed",
+    (
+        b"",
+        b"{",
+        b"{}",
+        b'[["key","n"],["key","n"]]',
+        b'[["key","unknown","value"]]',
+        b'[["key","b","!"]]',
+        b'[["key","b","AB=="]]',
+        b'[["key","i",true]]',
+        b'[["key","s",7]]',
+        b'[["key","n",null]]',
+        b"[\xff]",
+        b"x" * 1_000_001,
+    ),
+)
+def test_action_proposal_row_scalar_codec_rejects_malformed_payloads(packed: bytes) -> None:
+    with pytest.raises(ValueError, match="packed action proposal row"):
+        _unpack_action_proposal_row(packed)
+
+
 class _Clock:
     def __init__(self, now: datetime = _NOW) -> None:
         self._now = now
 
     def now(self) -> datetime:
         return self._now
 
     def monotonic(self) -> float:
         return self._now.timestamp()
 
@@ -272,20 +329,96 @@ async def test_action_proposal_repository_round_trips_exact_encrypted_row(
         row = connection.exec_driver_sql(
             "SELECT draft_ciphertext,draft_nonce,wrapped_dek,"
             "parameter_commitment_hmac,draft_commitment_hmac,"
             "provenance_commitment_hmac FROM action_proposals WHERE id=?",
             (str(candidate.proposal_id),),
         ).one()
     assert b"chai" not in bytes(row[0])
     assert tuple(len(bytes(value)) for value in row[1:]) == (24, 48, 32, 32, 32)
 
 
+@pytest.mark.asyncio
+async def test_action_proposal_repository_lock_retains_missing_id_error(
+    migrated_sqlcipher_engine,
+) -> None:
+    engine = migrated_sqlcipher_engine.engine
+    missing_id = uuid4()
+    factory = AsyncUnitOfWorkFactory(engine, action_repository_facades())
+    try:
+        async with factory() as uow:
+            with pytest.raises(KeyError) as caught:
+                await uow.action_proposals.lock(missing_id)
+            assert caught.value.args == (missing_id,)
+            await uow.rollback()
+    finally:
+        await factory.aclose()
+
+
+@pytest.mark.asyncio
+async def test_action_proposal_repository_repeated_locks_use_registered_scalar_handoff(
+    migrated_sqlcipher_engine,
+) -> None:
+    engine = migrated_sqlcipher_engine.engine
+    household_id, subject_id, session_id = _seed_authority(engine)
+    candidates = tuple(_persisted(household_id, subject_id, session_id) for _index in range(130))
+    factory = AsyncUnitOfWorkFactory(engine, action_repository_facades())
+    try:
+        async with factory() as uow:
+            for candidate in candidates:
+                await uow.action_proposals.insert(candidate)
+            await uow.commit()
+
+        statements: list[str] = []
+
+        def observe(
+            connection: object,
+            cursor: object,
+            statement: str,
+            parameters: object,
+            context: object,
+            executemany: bool,
+        ) -> None:
+            del connection, cursor, parameters, context, executemany
+            statements.append(statement)
+
+        async with factory() as uow:
+            assert type(uow.action_proposals) is SqlActionProposalRepository
+            changed = await uow.run_sync(
+                lambda tx: (
+                    tx.exec_driver_sql(
+                        "UPDATE action_proposals SET policy_version=? WHERE id=?",
+                        ("phase1-v2", str(candidates[0].proposal_id)),
+                    ).rowcount
+                )
+            )
+            assert changed == 1
+            sa.event.listen(engine, "before_cursor_execute", observe)
+            try:
+                loaded_values = []
+                for candidate in candidates:
+                    loaded_values.append(await uow.action_proposals.lock(candidate.proposal_id))
+                loaded = tuple(loaded_values)
+            finally:
+                sa.event.remove(engine, "before_cursor_execute", observe)
+            await uow.rollback()
+        expected = (replace(candidates[0], policy_version="phase1-v2"), *candidates[1:])
+        assert loaded == expected
+        assert len(statements) == 130
+        assert all(statement.lstrip().upper().startswith("SELECT") for statement in statements)
+
+        async with factory() as uow:
+            assert await uow.action_proposals.lock(candidates[0].proposal_id) == candidates[0]
+            await uow.rollback()
+    finally:
+        await factory.aclose()
+
+
 @pytest.mark.asyncio
 async def test_action_proposal_repository_enforces_exact_scoped_idempotency(
     migrated_sqlcipher_engine,
 ) -> None:
     engine = migrated_sqlcipher_engine.engine
     household_id, subject_id, session_id = _seed_authority(engine)
     first = _persisted(household_id, subject_id, session_id)
     conflict = _persisted(
         household_id,
         subject_id,
@@ -359,20 +492,63 @@ async def test_action_proposal_repository_rejects_noncanonical_uuid_storage(
                 (str(candidate.turn_id).upper(), str(candidate.proposal_id)),
             )
         async with factory() as uow:
             with pytest.raises(ValueError, match="row UUID"):
                 await uow.action_proposals.lock(candidate.proposal_id)
             await uow.rollback()
     finally:
         await factory.aclose()
 
 
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    ("column", "value", "reason"),
+    (
+        ("draft_nonce", b"short", "row blob"),
+        ("policy_version", "", "row text"),
+    ),
+)
+async def test_action_proposal_repository_rejects_malformed_blob_or_text_storage(
+    migrated_sqlcipher_engine,
+    column: str,
+    value: object,
+    reason: str,
+) -> None:
+    engine = migrated_sqlcipher_engine.engine
+    household_id, subject_id, session_id = _seed_authority(engine)
+    candidate = _persisted(household_id, subject_id, session_id)
+    factory = AsyncUnitOfWorkFactory(engine, action_repository_facades())
+    try:
+        async with factory() as uow:
+            await uow.action_proposals.insert(candidate)
+            await uow.commit()
+        with engine.begin() as connection:
+            connection.exec_driver_sql("PRAGMA ignore_check_constraints=ON")
+            if column == "draft_nonce":
+                connection.exec_driver_sql(
+                    "UPDATE action_proposals SET draft_nonce=? WHERE id=?",
+                    (value, str(candidate.proposal_id)),
+                )
+            else:
+                assert column == "policy_version"
+                connection.exec_driver_sql(
+                    "UPDATE action_proposals SET policy_version=? WHERE id=?",
+                    (value, str(candidate.proposal_id)),
+                )
+        async with factory() as uow:
+            with pytest.raises(ValueError, match=reason):
+                await uow.action_proposals.lock(candidate.proposal_id)
+            await uow.rollback()
+    finally:
+        await factory.aclose()
+
+
 def _receipt(
     candidate: PersistedActionProposal,
     *,
     reason_code: str = "timer_created",
     occurred_at: datetime = _NOW,
 ):
     return ActionReceipt(
         receipt_id=uuid4(),
         proposal_id=candidate.proposal_id,
         household_id=candidate.household_id,

## tests/integration/api/test_owner_app_composition.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/tests/integration/api/test_owner_app_composition.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/api/test_owner_app_composition.py
index 0bd69d5..ab4d8e6 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/tests/integration/api/test_owner_app_composition.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/api/test_owner_app_composition.py
@@ -1198,20 +1198,169 @@ async def test_owner_memory_detail_still_returns_an_authorized_body_projection()
         "GET",
         f"/api/v1/memories/{_MEMORY_HANDLE}",
         headers=_owner_headers(),
     )
 
     assert response.status_code == 200
     assert response.json()["projection_kind"] == "authorized_body"
     assert response.json()["content"]["object"] == private_value
 
 
+@pytest.mark.asyncio
+async def test_owner_memory_detail_rejects_exact_body_with_mismatched_content_kind() -> None:
+    reads = _Reads()
+    private_value = "memory-kind-mismatch-private-sentinel"
+
+    async def invalid_body_memory(
+        context: OwnerRequestContext,
+        memory_handle: str,
+    ) -> MemoryBodyView:
+        reads._record("memory", context)
+        reads.arguments["memory"] = memory_handle
+        body = _body_memory_projection(memory_handle, private_value)
+        values = body.model_dump(mode="python")
+        values["kind"] = "preference"
+        values["content"] = body.content
+        return MemoryBodyView.model_construct(**values)
+
+    app = _app_with_read_ports(replace(_read_ports(reads), memory_reader=invalid_body_memory))
+    response = await _request(
+        app,
+        "GET",
+        f"/api/v1/memories/{_MEMORY_HANDLE}",
+        headers=_owner_headers(),
+    )
+
+    assert response.status_code == 503
+    assert response.json() == {"detail": {"code": "owner_read_unavailable"}}
+    assert response.headers["cache-control"] == "no-store"
+    assert response.headers["dpop-nonce"] == _NEXT_NONCE
+    assert private_value not in response.text
+
+
+@pytest.mark.asyncio
+async def test_owner_memory_list_rejects_exact_item_with_invalid_nested_impact() -> None:
+    reads = _Reads()
+    private_value = "memory-impact-private-sentinel"
+
+    async def invalid_memories(
+        context: OwnerRequestContext,
+        filters: MemoryFilter,
+    ) -> MemoryListView:
+        await reads.memories(context, filters)
+        item = await reads.memory(context, _MEMORY_HANDLE)
+        values = item.model_dump(mode="python")
+        values["storage_impact"] = MemoryStorageImpactView.model_construct(
+            storage_band=private_value,
+            pending_erasure=False,
+        )
+        invalid_item = OpaqueAdminMemoryView.model_construct(**values)
+        return MemoryListView.model_construct(items=(invalid_item,), next_cursor=None)
+
+    app = _app_with_read_ports(replace(_read_ports(reads), memory_list_reader=invalid_memories))
+    response = await _request(app, "GET", "/api/v1/memories", headers=_owner_headers())
+
+    assert response.status_code == 503
+    assert response.json() == {"detail": {"code": "owner_read_unavailable"}}
+    assert response.headers["cache-control"] == "no-store"
+    assert response.headers["dpop-nonce"] == _NEXT_NONCE
+    assert private_value not in response.text
+
+
+@pytest.mark.asyncio
+async def test_owner_memory_list_rejects_exact_result_when_real_equality_raises() -> None:
+    reads = _Reads()
+    private_value = "memory-equality-private-sentinel"
+
+    async def malformed_memories(
+        context: OwnerRequestContext,
+        filters: MemoryFilter,
+    ) -> MemoryListView:
+        await reads.memories(context, filters)
+        result = MemoryListView(items=(), next_cursor=private_value)
+        object.__delattr__(result, "__pydantic_extra__")
+        return result
+
+    app = _app_with_read_ports(replace(_read_ports(reads), memory_list_reader=malformed_memories))
+    response = await _request(app, "GET", "/api/v1/memories", headers=_owner_headers())
+
+    assert response.status_code == 503
+    assert response.json() == {"detail": {"code": "owner_read_unavailable"}}
+    assert response.headers["cache-control"] == "no-store"
+    assert response.headers["dpop-nonce"] == _NEXT_NONCE
+    assert private_value not in response.text
+
+
+@pytest.mark.asyncio
+async def test_owner_memory_detail_rejects_exact_body_missing_required_field() -> None:
+    reads = _Reads()
+    private_value = "memory-missing-field-private-sentinel"
+
+    async def incomplete_body_memory(
+        context: OwnerRequestContext,
+        memory_handle: str,
+    ) -> MemoryBodyView:
+        reads._record("memory", context)
+        reads.arguments["memory"] = memory_handle
+        body = _body_memory_projection(memory_handle, private_value)
+        values = body.model_dump(mode="python")
+        values["content"] = body.content
+        del values["audience"]
+        return MemoryBodyView.model_construct(**values)
+
+    app = _app_with_read_ports(replace(_read_ports(reads), memory_reader=incomplete_body_memory))
+    response = await _request(
+        app,
+        "GET",
+        f"/api/v1/memories/{_MEMORY_HANDLE}",
+        headers=_owner_headers(),
+    )
+
+    assert response.status_code == 503
+    assert response.json() == {"detail": {"code": "owner_read_unavailable"}}
+    assert response.headers["cache-control"] == "no-store"
+    assert response.headers["dpop-nonce"] == _NEXT_NONCE
+    assert private_value not in response.text
+
+
+@pytest.mark.asyncio
+async def test_owner_memory_detail_rejects_exact_body_missing_handle() -> None:
+    reads = _Reads()
+    private_value = "memory-missing-handle-private-sentinel"
+
+    async def missing_handle_memory(
+        context: OwnerRequestContext,
+        memory_handle: str,
+    ) -> MemoryBodyView:
+        reads._record("memory", context)
+        reads.arguments["memory"] = memory_handle
+        body = _body_memory_projection(memory_handle, private_value)
+        values = body.model_dump(mode="python")
+        values["content"] = body.content
+        del values["memory_handle"]
+        return MemoryBodyView.model_construct(**values)
+
+    app = _app_with_read_ports(replace(_read_ports(reads), memory_reader=missing_handle_memory))
+    response = await _request(
+        app,
+        "GET",
+        f"/api/v1/memories/{_MEMORY_HANDLE}",
+        headers=_owner_headers(),
+    )
+
+    assert response.status_code == 503
+    assert response.json() == {"detail": {"code": "owner_read_unavailable"}}
+    assert response.headers["cache-control"] == "no-store"
+    assert response.headers["dpop-nonce"] == _NEXT_NONCE
+    assert private_value not in response.text
+
+
 @pytest.mark.asyncio
 async def test_owner_filtered_read_rejects_subclassed_list_item() -> None:
     reads = _Reads()
 
     class _ProfileSummarySubclass(ProfileSummaryView):
         private_detail: str
 
     async def wrong_profiles(
         context: OwnerRequestContext,
         filters: ProfileFilter,

## docs/superpowers/plans/2026-09-20-owner-memory-readers.md

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/docs/superpowers/plans/2026-09-20-owner-memory-readers.md b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/plans/2026-09-20-owner-memory-readers.md
index edbe150..77ec394 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/docs/superpowers/plans/2026-09-20-owner-memory-readers.md
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/plans/2026-09-20-owner-memory-readers.md
@@ -25,25 +25,35 @@
 
 Root review completed against the full design and current named source seams.
 The consent-time dependency, fixed filter order, exact pending version fields,
 current-owner composition and existing async transaction test path were verified.
 The plan is ready, but implementation remains gated on child-writer acceptance.
 Before dispatch, root captures a fresh owner-memory-readers dirty baseline and
 records accepted prerequisite hashes; no earlier baseline is overwritten.
 
 Only the assigned owner edits a file. Test harnesses imported from another task are read-only; do not refactor shared fixtures to make a local task easier.
 
+Scheduling refinement under the user's parallel-work authorization: Task3 may
+prepare its independent pending-action fixture/tests while Task2 review runs.
+Production snapshot implementation and consumption of the token boundary types
+still wait for Task2 approval. This changes no interface, policy or source ownership.
+
+Task4 may likewise prepare its owned reader/race test fixtures and intended RED
+cases while Tasks1/3 review or implementation proceeds. Its production reader
+and consumption of unfinished interfaces remain gated on reviewed Tasks1–3.
+This is independent test preparation, not Task4 implementation acceptance.
+
 | Task | Exclusive source files | Exclusive test files | Starts after |
 |---|---|---|---|
 | 1: canonical authority/time | `apps/core/src/tuntun_core/adapters/sqlcipher/memory_projection.py`; `apps/core/src/tuntun_core/services/identity/consent.py` | Existing `tests/integration/memory/test_child_memory_projection.py`; existing `tests/unit/identity/test_consent.py`; new `tests/unit/identity/test_consent_current_assessment.py`; new `tests/integration/memory/test_owner_memory_projection.py` | Child-writer gate |
 | 2: tokens | New `apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_tokens.py` | New `tests/unit/api/test_owner_memory_tokens.py` | Child-writer gate; independent of Task 1 |
-| 3: scalar snapshots/pending | New `apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_snapshots.py` | New `tests/integration/storage/test_owner_memory_snapshots.py` | Task 2 boundary types available |
+| 3: scalar snapshots/pending | New `apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_snapshots.py`; narrow existing `action_repositories.py` lock row handoff | New `tests/integration/storage/test_owner_memory_snapshots.py`; existing `tests/integration/actions/test_action_repository.py` | Task 2 boundary types available |
 | 4: reader | New `apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_views.py` | New `tests/integration/storage/test_owner_memory_views.py`; new `tests/integration/storage/test_owner_memory_read_races.py` | Reviewed Tasks 1–3 |
 | 5: composition/route acceptance | Existing `apps/core/src/tuntun_core/bootstrap/owner_read_views.py`; existing `apps/core/src/tuntun_core/bootstrap/owner_mutations.py` | Existing `tests/unit/api/test_owner_read_composition.py`; existing `tests/integration/storage/test_owner_read_runtime.py`; new `tests/integration/storage/test_owner_memory_read_runtime.py` | Task 4 public interface; independent test preparation may start earlier |
 
 No task changes `local_memory.py`, DTOs, migrations, worker-facade allowlists, writer implementation, or another owner's tests. `LocalMemoryQueryService` inherits the canonical public methods, so new owner code can import the new decision types from `memory_projection.py` without re-export edits. If actual implementation requires another file, root resolves ownership explicitly before an edit.
 
 ## Task 1: Canonical owner visibility and authoritative consent time
 
 **Read:** both owned source files; `tests/integration/memory/test_child_memory_projection.py`; `tests/integration/memory/test_child_memory_decisions.py`; `tests/integration/memory/test_child_memory_proposal_authority.py`; `tests/identity_support.py`. Keep existing recall/export consumers as regression anchors.
 
 **Produces:** the following exact public interface in the existing modules. Definitions below are the interface contract, with validation added by the steps that follow.
@@ -109,35 +119,35 @@ async def authorize_metadata_in_uow(
     self, uow: IdentityUnitOfWork, metadata: MemoryReadMetadata,
     context: MemoryReadContext, *, purpose: MemoryProjectionPurpose, now: datetime,
 ) -> MemoryProjectionAuthorization: ...
 
 async def read_authorized_body_in_uow(
     self, uow: IdentityUnitOfWork, authorization: MemoryProjectionAuthorization,
     *, now: datetime,
 ) -> MemoryRecord | None: ...
 ```
 
-- [ ] Add typed assessment tests in `test_consent_current_assessment.py` using existing identity fixtures: missing, non-granted, expired/equality, current bounded/unbounded, future-created latest granted receipt, fixed guardian mismatch, wrong purpose/class, wrong household, bad HMAC, and constructed invalid receipt/result fields. Verify latest future receipt blocks without falling back to an older current receipt. Use real signed receipt construction/service fixtures for authenticity assertions.
+- [x] Add typed assessment tests in `test_consent_current_assessment.py` using existing identity fixtures: missing, non-granted, expired/equality, current bounded/unbounded, future-created latest granted receipt, fixed guardian mismatch, wrong purpose/class, wrong household, bad HMAC, and constructed invalid receipt/result fields. Verify latest future receipt blocks without falling back to an older current receipt. Use real signed receipt construction/service fixtures for authenticity assertions.
 
   Assert current: `assessment.current_receipt == receipt`, `assessment.denial_reason is None`, `assessment.next_change_at == receipt.expires_at`. Assert eligible future: no current receipt, `current_consent_required`, exact future creation boundary. Assert missing/revoked/expired/fixed mismatch: documented denial, null boundary. Corrupt future receipt must raise `ConsentDenied("consent_receipt_hmac_invalid")`; legacy `require_current_in_uow` must still raise `current_consent_required` first for that same temporal case.
 
-- [ ] Run `.venv/bin/pytest tests/unit/identity/test_consent_current_assessment.py -q`; expect failure because the typed API is absent, not because imports/fixtures are broken.
+- [x] Run `.venv/bin/pytest tests/unit/identity/test_consent_current_assessment.py -q`; expect failure because the typed API is absent, not because imports/fixtures are broken.
 
-- [ ] Implement the dataclass validation and `ConsentService.assess_current_in_uow`; share private subject/purpose and receipt-authenticity/guardian helpers with `require_current_in_uow`. Preserve require-current's existing order (absent/non-granted/future/expired before authenticity) and exact return/error behavior. The assessment authenticates every receipt whose facts it reports, including negative temporal cases. Enforce exclusive current receipt versus documented denial, exact immutable fields/UTC, matching subject/purpose/household, no writes; unexpected authority/service errors propagate. Current boundary is future expiry; otherwise-current future receipt boundary is creation; time-stable denials have null boundary. Revalidate returned objects after awaits.
+- [x] Implement the dataclass validation and `ConsentService.assess_current_in_uow`; share private subject/purpose and receipt-authenticity/guardian helpers with `require_current_in_uow`. Preserve require-current's existing order (absent/non-granted/future/expired before authenticity) and exact return/error behavior. The assessment authenticates every receipt whose facts it reports, including negative temporal cases. Enforce exclusive current receipt versus documented denial, exact immutable fields/UTC, matching subject/purpose/household, no writes; unexpected authority/service errors propagate. Current boundary is future expiry; otherwise-current future receipt boundary is creation; time-stable denials have null boundary. Revalidate returned objects after awaits.
 
-- [ ] Add `assess_current_in_uow` with the exact signature above to `ChildMemoryConsentVerifierPort` in `memory_projection.py`. Add owner-browser decision tests and exact dataclass validation tests. Reject bool generations/versions, non-UTC decision dates, invalid literals, receipt fields on blocked/unavailable, current without complete exact binding, zero subject generation outside pre-active NONE, invalid purpose/visibility combinations, and constructed invalid context/authority/result objects. Keep all strict source fields checked at public method boundaries, not only construction.
+- [x] Add `assess_current_in_uow` with the exact signature above to `ChildMemoryConsentVerifierPort` in `memory_projection.py`. Add owner-browser decision tests and exact dataclass validation tests. Reject bool generations/versions, non-UTC decision dates, invalid literals, receipt fields on blocked/unavailable, current without complete exact binding, zero subject generation outside pre-active NONE, invalid purpose/visibility combinations, and constructed invalid context/authority/result objects. Keep all strict source fields checked at public method boundaries, not only construction.
 
-- [ ] Run `.venv/bin/pytest tests/integration/memory/test_owner_memory_projection.py -q`; expect missing owner-browser decision support. Then implement tri-state evaluation and derived compatibility properties. Require current actual owner generation for owner-browser before visible output; require active same-household target; child working is NONE. Adult private-self/shared/policy is BODY, other-private/invalid ordinary audience OPAQUE; adult summary is unavailable. Child missing legacy proof/stale binding/known consent denial/unsigned invalid audience is OPAQUE blocked; complete child binding outside guardian-child audience is OPAQUE current; permitted guardian-child/explicit child-safe household-all/child policy with actual owner is BODY current. All child checks precede policy override; historical child binding never becomes an adult bypass. Contradictory signed metadata or missing required child-safe evidence is an error.
+- [x] Run `.venv/bin/pytest tests/integration/memory/test_owner_memory_projection.py -q`; expect missing owner-browser decision support. Then implement tri-state evaluation and derived compatibility properties. Require current actual owner generation for owner-browser before visible output; require active same-household target; child working is NONE. Adult private-self/shared/policy is BODY, other-private/invalid ordinary audience OPAQUE; adult summary is unavailable. Child missing legacy proof/stale binding/known consent denial/unsigned invalid audience is OPAQUE blocked; complete child binding outside guardian-child audience is OPAQUE current; permitted guardian-child/explicit child-safe household-all/child policy with actual owner is BODY current. All child checks precede policy override; historical child binding never becomes an adult bypass. Contradictory signed metadata or missing required child-safe evidence is an error.
 
-- [ ] Combine authoritative consent `next_change_at` with future metadata/binding creation/update boundaries even for currently NONE/nonmatching candidates. Do not call consent merely to speculate about time when fixed missing/stale authority independently blocks the record. For owner-browser require the typed assessment method with no denial fallback. For other purposes preserve require-current behavior and BODY/NONE outcomes.
+- [x] Combine authoritative consent `next_change_at` with future metadata/binding creation/update boundaries even for currently NONE/nonmatching candidates. Do not call consent merely to speculate about time when fixed missing/stale authority independently blocks the record. For owner-browser require the typed assessment method with no denial fallback. For other purposes preserve require-current behavior and BODY/NONE outcomes.
 
-- [ ] Make expiry purpose-specific in both metadata and exact-body SQL. Owner-browser permits retained expired rows; recall/profile/single export retain their existing `valid_until IS NULL OR valid_until > now` guards and candidate restrictions. Body reload/re-authorize/check exact row/parse full content/verify final claim remain mandatory. Revalidate supplied authorizations before consuming them; no fabricated BODY result is a bearer capability.
+- [x] Make expiry purpose-specific in both metadata and exact-body SQL. Owner-browser permits retained expired rows; recall/profile/single export retain their existing `valid_until IS NULL OR valid_until > now` guards and candidate restrictions. Body reload/re-authorize/check exact row/parse full content/verify final claim remain mandatory. Revalidate supplied authorizations before consuming them; no fabricated BODY result is a bearer capability.
 
   Pattern for the existing real writer fixture (`_approve`, `_make_current_owner`, `_statements`):
 
   ```python
   _make_current_owner(child_runtime)
   memory_id = await _approve(child_runtime)
   queries = child_runtime.runtime.memory_queries
   async with child_runtime.factory() as uow:
       metadata = await queries.load_metadata_in_uow(uow, memory_id)
       assert metadata is not None
@@ -146,23 +156,29 @@ async def read_authorized_body_in_uow(
           MemoryReadContext(household_id=child_runtime.household_id,
                             actor_subject_id=child_runtime.guardian_id),
           purpose="owner_browser", now=child_runtime.clock.now(),
       )
       assert decision.visibility == "body"
       assert decision.consent.state == "current"
       assert decision.current_owner_generation is not None
       await uow.rollback()
   ```
 
-- [ ] Update existing `replace(auth, may_read_body=True)` coverage in `test_child_memory_projection.py` for the now-derived property: fabricate `visibility="body"` only where the snapshot remains structurally valid, otherwise construct invalid objects explicitly and assert rejection. Preserve the intent: both fabricated and stale snapshots cannot trigger unauthorized body SQL. Add actual SQL observation for NONE/OPAQUE/known denial/HMAC failure; assert no selected `content_json`, not merely that a mock body function was untouched.
+- [x] Update existing `replace(auth, may_read_body=True)` coverage in `test_child_memory_projection.py` for the now-derived property: fabricate `visibility="body"` only where the snapshot remains structurally valid, otherwise construct invalid objects explicitly and assert rejection. Preserve the intent: both fabricated and stale snapshots cannot trigger unauthorized body SQL. Add actual SQL observation for NONE/OPAQUE/known denial/HMAC failure; assert no selected `content_json`, not merely that a mock body function was untouched.
+
+- [x] Run `.venv/bin/pytest tests/unit/identity/test_consent.py tests/unit/identity/test_consent_current_assessment.py tests/integration/memory/test_child_memory_projection.py tests/integration/memory/test_owner_memory_projection.py tests/integration/memory/test_child_memory_consent_revocation.py tests/integration/data_lifecycle/test_memory_export_projection.py tests/integration/data_lifecycle/test_profile_export_authority_gate.py -q`. Expect all pass, including receipt replacement, expiry equality, final claim corruption, owner/guardian/subject generation changes, actual six-kind writer-produced records, and unchanged non-browser expiry exclusions. Review Task 1 before Task 4 consumes its decisions.
 
-- [ ] Run `.venv/bin/pytest tests/unit/identity/test_consent.py tests/unit/identity/test_consent_current_assessment.py tests/integration/memory/test_child_memory_projection.py tests/integration/memory/test_owner_memory_projection.py tests/integration/memory/test_child_memory_consent_revocation.py tests/integration/data_lifecycle/test_memory_export_projection.py tests/integration/data_lifecycle/test_profile_export_authority_gate.py -q`. Expect all pass, including receipt replacement, expiry equality, final claim corruption, owner/guardian/subject generation changes, actual six-kind writer-produced records, and unchanged non-browser expiry exclusions. Review Task 1 before Task 4 consumes its decisions.
+Task1 root gate accepted on frozenv2 after independent Spec/Quality PASS and both
+Important corrections. Implementer322 covering pass; root15 correction/compatibility
+pass, prior74 complementary pass; counts overlap. Sixv2 hashes stable, statics clean.
+See owner-memory-readers-task-1-review-v2.md and root-verification.md. No full
+owner-reader/runtime/home acceptance follows; Tasks3–5 remain incomplete.
 
 ## Task 2: Authenticated memory tokens and references
 
 **Read:** `owner_profile_cursor.py`, `tests/unit/api/test_owner_profile_cursor.py`, `identity_memory_dtos.py`, `storage_time.py`. **Consumes:** existing exact `OwnerRequestContext`, `AdminSessionPrincipal`, `MemoryFilter`; no Task 1 dependency.
 
 **Produces:** `owner_memory_tokens.py` exports `MemoryHandleTarget(memory_id: UUID, subject_id: UUID, version: int)` and `MemoryPageBoundary(created_at: datetime, memory_id: UUID)` as strict frozen/slotted dataclasses, plus:
 
 ```python
 class OwnerMemoryTokenCipher:
     def __init__(self, source_root: bytes, *, source_key_id: str,
@@ -174,60 +190,70 @@ class OwnerMemoryTokenCipher:
     def seal_cursor(self, context: OwnerRequestContext, filters: MemoryFilter,
                     boundary: MemoryPageBoundary) -> str: ...
     def open_cursor(self, context: OwnerRequestContext, filters: MemoryFilter,
                     cursor: str) -> MemoryPageBoundary: ...
     def profile_ref(self, context: OwnerRequestContext, parent: MemoryHandleTarget,
                     profile_id: UUID) -> str: ...
     def participant_ref(self, context: OwnerRequestContext, parent: MemoryHandleTarget,
                         participant_id: UUID) -> str: ...
 ```
 
-- [ ] Add token tests for round-trip/exact lengths/alphabet/canonical bytes; tampering, truncation, padding, wrong version, noncanonical Base32 tail bits, wrong root/key ID/purpose/household/session/owner/profile version/session version, invalid constructed context/filter/target, bool/overflow version, LAN, and naive dates. Cursor tests change each actual filter field independently and accept reordered set-like tuples/equivalent aware timezone representations.
+- [x] Add token tests for round-trip/exact lengths/alphabet/canonical bytes; tampering, truncation, padding, wrong version, noncanonical Base32 tail bits, wrong root/key ID/purpose/household/session/owner/profile version/session version, invalid constructed context/filter/target, bool/overflow version, LAN, and naive dates. Cursor tests change each actual filter field independently and accept reordered set-like tuples/equivalent aware timezone representations.
 
   Core assertions using test-local `context`, `cipher`, `target`, `filters`, and `boundary` fixtures:
 
   ```python
   handle = cipher.seal_memory(context, target)
   assert len(handle) == 119
   assert re.fullmatch(r"memh_v1_[A-Z2-7]{111}", handle)
   assert cipher.open_memory(context, handle) == target
   assert cipher.seal_memory(context, target) != handle
   cursor = cipher.seal_cursor(context, filters, boundary)
   assert len(cursor) == 96
   assert cipher.open_cursor(context, filters, cursor) == boundary
   assert len(cipher.profile_ref(context, target, target.subject_id)) == 73
   assert cipher.profile_ref(context, target, target.subject_id) != (
       cipher.participant_ref(context, target, target.subject_id)
   )
   ```
 
-- [ ] Run `.venv/bin/pytest tests/unit/api/test_owner_memory_tokens.py -q`; expect missing token module/API.
+- [x] Run `.venv/bin/pytest tests/unit/api/test_owner_memory_tokens.py -q`; expect missing token module/API.
 
-- [ ] Implement exact 32-byte root/source-key-ID validation (`^[A-Za-z0-9][A-Za-z0-9_.:-]{7,127}$`). HKDF-SHA256 salt is `b"TunTun/owner-memory/key-split/v1"`; use four separate info values and purposes:
+- [x] Implement exact 32-byte root/source-key-ID validation (`^[A-Za-z0-9][A-Za-z0-9_.:-]{7,127}$`). HKDF-SHA256 salt is `b"TunTun/owner-memory/key-split/v1"`; use four separate info values and purposes:
 
   | Function | Info | Purpose |
   |---|---|---|
   | Handle | `b"TunTun/owner-memory-handle-aead"` | `owner.memory.detail.handle.v1` |
   | Cursor | `b"TunTun/owner-memory-cursor-aead"` | `owner.memory-list.cursor.v1` |
   | Profile ref | `b"TunTun/owner-memory-profile-ref-hmac"` | `owner.memory.content.profile-ref.v1` |
   | Participant ref | `b"TunTun/owner-memory-participant-ref-hmac"` | `owner.memory.content.participant-ref.v1` |
 
   Handle plaintext is `b"\x01" + target.memory_id.bytes + target.subject_id.bytes + target.version.to_bytes(8, "big")`; version is an exact integer in `1..2**53-1`. AES-256-GCM uses a fresh 12-byte nonce, 16-byte tag, 69-byte raw envelope and canonical unpadded uppercase Base32 with `memh_v1_`. Cursor plaintext is `b"\x01" + utc_storage(boundary.created_at).encode("ascii") + boundary.memory_id.bytes`, exactly 44 bytes; its 72-byte envelope is canonical unpadded 96-character Base64URL. Reject malformed decoded lengths/version and any re-encoding difference.
 
-- [ ] Use canonical AAD with purpose/source key ID/household/actual owner subject/admin session/owner generation/profile version/session version/UTC authenticated and absolute-expiry times/access mode/LAN generation. Do not bind moving idle expiry; the reader validates its fresh session window. Cursor AAD also binds `profile_id`, sorted `kinds`, `states`, `sensitivity_bands`, `consent_health`, normalized/null `created_after`, `created_before`, `review_before`, `expires_before`, and `limit`, plus fixed `order="created_at,memory_id:asc:v1"`. There is no request sort field. Exclude only cursor. Use exact 27-byte canonical UTC round-tripping.
+- [x] Use canonical AAD with purpose/source key ID/household/actual owner subject/admin session/owner generation/profile version/session version/UTC authenticated and absolute-expiry times/access mode/LAN generation. Do not bind moving idle expiry; the reader validates its fresh session window. Cursor AAD also binds `profile_id`, sorted `kinds`, `states`, `sensitivity_bands`, `consent_health`, normalized/null `created_after`, `created_before`, `review_before`, `expires_before`, and `limit`, plus fixed `order="created_at,memory_id:asc:v1"`. There is no request sort field. Exclude only cursor. Use exact 27-byte canonical UTC round-tripping.
 
-- [ ] Implement non-resolving full HMAC-SHA256 hex profile/participant refs over common scope plus parent memory ID/subject/version and referenced ID. Prefixes `profh_v1_`/`parth_v1_`; deterministic in the same parent/session, different across parent/session/purpose. No labels, raw IDs, route resolver, token table, mutation grant, or approval-locator reuse.
+- [x] Implement non-resolving full HMAC-SHA256 hex profile/participant refs over common scope plus parent memory ID/subject/version and referenced ID. Prefixes `profh_v1_`/`parth_v1_`; deterministic in the same parent/session, different across parent/session/purpose. No labels, raw IDs, route resolver, token table, mutation grant, or approval-locator reuse.
 
-- [ ] Run `.venv/bin/pytest tests/unit/api/test_owner_memory_tokens.py tests/unit/api/test_owner_profile_cursor.py -q`; expect pass. Validate token strings through existing DTOs as well as regex assertions. Review the two exported boundary types before Task 3 starts.
+- [x] Run `.venv/bin/pytest tests/unit/api/test_owner_memory_tokens.py tests/unit/api/test_owner_profile_cursor.py -q`; expect pass. Validate token strings through existing DTOs as well as regex assertions. Review the two exported boundary types before Task 3 starts.
+
+Task2 accepted: independent Spec Compliant/Quality Approved, no Critical/Important;
+root137 covering pass, Ruff/format2/strict1 pass, both v1 hashes match. Retain known
+third-party warning and unused mypy configuration notes. Task3 may consume types.
 
 ## Task 3: Body-free candidates and exact pending facts
 
+**Source-proven refinement:** normative design's action-row handoff correction
+authorizes this task alone to edit existing action_repositories.py and its focused
+test_action_repository.py. Read .superpowers/sdd/owner-memory-action-handoff-brief.md
+for exact added TDD steps and covering command. Do not retain the experimental
+memory-only repository/UoW shim, change retention/allowlists or modify other sources.
+
 **Read:** `local_memory.py` scalar schema columns, `services/actions/proposals.py` (`reload_validated_in_uow`), `tuntun_contracts/actions.py:MemoryActionDraft`, existing async SQL facade and transaction tests. **Consumes:** Task 2 `MemoryPageBoundary`; existing public `MemoryReadMetadata`, `ActionProposalService`. Does not consume Task 1's new decisions.
 
 **Produces:**
 
 ```python
 @dataclass(frozen=True, slots=True)
 class MemoryPendingFacts:
     pending_erasure: bool
     pending_lifecycle_actions: int
     next_change_at: datetime | None
@@ -236,172 +262,201 @@ def select_memory_candidate_rows(
     tx: UnitOfWorkProtocol, household_id: UUID, filters: MemoryFilter,
     boundary: MemoryPageBoundary | None, *, batch_size: int = 128,
 ) -> tuple[tuple[str, str], ...]: ...
 
 async def load_memory_pending_facts_in_uow(
     uow: AsyncUnitOfWork, metadata: MemoryReadMetadata, *, now: datetime,
     action_proposals: ActionProposalService,
 ) -> MemoryPendingFacts: ...
 ```
 
-- [ ] Add real SQL tests in `test_owner_memory_snapshots.py` for 128-row batching, equal creation timestamps ordered by UUID text, strict keyset boundary, household/active/unrevoked/nondeleted joins, and immutable scalar worker results. Validate `type(result) is tuple`, each row exactly two strings; reconstruct strict UUID/time outside `run_sync`. Observe SELECT projections to prove no `content_json`/reason/claim or hidden receipt fields are selected by scalar queries.
+- [x] Add real SQL tests in `test_owner_memory_snapshots.py` for 128-row batching, equal creation timestamps ordered by UUID text, strict keyset boundary, household/active/unrevoked/nondeleted joins, and immutable scalar worker results. Validate `type(result) is tuple`, each row exactly two strings; reconstruct strict UUID/time outside `run_sync`. Observe SELECT projections to prove no `content_json`/reason/claim or hidden receipt fields are selected by scalar queries.
 
-- [ ] Add pending tests: zero/64/65 exact distinct counts; replace versus delete; create excluded; old version/wrong target/wrong household/nonpending/expired excluded; equality at creation included and at expiry excluded; future creation boundary captured without counting. Two namespaces with the same UUID count twice. More than 128 stale/direct candidates before a qualifying one must not truncate the count. Use real authenticated staged direct-action envelopes, including an actor different from target, and persisted indexed/envelope contradiction failures.
+- [x] Add pending tests: zero/64/65 exact distinct counts; replace versus delete; create excluded; old version/wrong target/wrong household/nonpending/expired excluded; equality at creation included and at expiry excluded; future creation boundary captured without counting. Two namespaces with the same UUID count twice. More than 128 stale/direct candidates before a qualifying one must not truncate the count. Use real authenticated staged direct-action envelopes, including an actor different from target, and persisted indexed/envelope contradiction failures.
 
-- [ ] Run `.venv/bin/pytest tests/integration/storage/test_owner_memory_snapshots.py -q`; expect the absent snapshot module/functions.
+- [x] Run `.venv/bin/pytest tests/integration/storage/test_owner_memory_snapshots.py -q`; expect the absent snapshot module/functions.
 
-- [ ] Implement body-free candidate SQL with only `(memory_id, created_at)`, same-household target join, `m.deleted_at IS NULL`, `s.active=1`, `s.revoked_at IS NULL`, ascending canonical `m.created_at,m.memory_id`. Apply strict keyset parameters; push down only safe stable filters (profile/kind/creation/expiry/sensitivity band). Do not exclude future-created/updated records in SQL in a way that loses their future eligibility boundaries; the canonical authorization handles those candidates. Candidate SQL is not an authority evaluator.
+- [x] Implement body-free candidate SQL with only `(memory_id, created_at)`, same-household target join, `m.deleted_at IS NULL`, `s.active=1`, `s.revoked_at IS NULL`, ascending canonical `m.created_at,m.memory_id`. Apply strict keyset parameters; push down only safe stable filters (profile/kind/creation/expiry/sensitivity band). Do not exclude future-created/updated records in SQL in a way that loses their future eligibility boundaries; the canonical authorization handles those candidates. Candidate SQL is not an authority evaluator.
 
   Keyset SQL shape:
 
   ```sql
   SELECT m.memory_id,m.created_at
   FROM memory_records m JOIN subjects s
     ON s.id=m.subject_id AND s.household_id=m.household_id
   WHERE m.household_id=? AND m.deleted_at IS NULL
     AND s.active=1 AND s.revoked_at IS NULL
     AND (m.created_at>? OR (m.created_at=? AND m.memory_id>?))
   ORDER BY m.created_at ASC,m.memory_id ASC LIMIT ?
   ```
 
   Omit the final keyset predicate for a null boundary. Bind safe filter values, never interpolate request values into SQL.
 
-- [ ] Implement exact pending memory-proposal scalar queries using `proposal_id,household_id,subject_id,target_memory_id,expected_memory_version,status,operation,created_at,expires_at`; require exact record household/subject/ID/version, pending replace/delete, and non-expired. Validate selected fields strictly. Count only `created_at <= now < expires_at`; future-created otherwise matching rows contribute creation boundaries. Counted rows contribute expiry boundaries. Do not read content/reason/provenance, and do not infer pending work from the record body.
+- [x] Implement exact pending memory-proposal scalar queries using `proposal_id,household_id,subject_id,target_memory_id,expected_memory_version,status,operation,created_at,expires_at`; require exact record household/subject/ID/version, pending replace/delete, and non-expired. Validate selected fields strictly. Count only `created_at <= now < expires_at`; future-created otherwise matching rows contribute creation boundaries. Counted rows contribute expiry boundaries. Do not read content/reason/provenance, and do not infer pending work from the record body.
+
+- [x] Select IDs of pending non-expired direct `memory.delete` actions for exact household/resource type `memory`/resource ID, in bounded batches including future-created rows. Call the injected service's `reload_validated_in_uow` for each ID; revalidate exact returned typed fields after await. `StagedActionProposal.validated.draft` is the draft; its fields are `subject_id`, `memory_id`, and **`expected_version`**, whereas the memory-proposal SQL column is **`expected_memory_version`**. Require exact delete shape and authenticated/indexed scope consistency. Different valid draft target subject/version is excluded; indexed `subject_id` is the actor and must not be compared to target. Reload authenticates the encrypted deletion draft; it may read its encrypted envelope, but never memory/proposal `content_json`.
 
-- [ ] Select IDs of pending non-expired direct `memory.delete` actions for exact household/resource type `memory`/resource ID, in bounded batches including future-created rows. Call the injected service's `reload_validated_in_uow` for each ID; revalidate exact returned typed fields after await. `StagedActionProposal.validated.draft` is the draft; its fields are `subject_id`, `memory_id`, and **`expected_version`**, whereas the memory-proposal SQL column is **`expected_memory_version`**. Require exact delete shape and authenticated/indexed scope consistency. Different valid draft target subject/version is excluded; indexed `subject_id` is the actor and must not be compared to target. Reload authenticates the encrypted deletion draft; it may read its encrypted envelope, but never memory/proposal `content_json`.
+- [x] Accumulate exact distinct namespace/ID pairs, pending erasure from either deletion source, and earliest future creation/expiry. Fail on the 65th qualifying distinct item; never saturate or substitute zero. Do not count approve/edit-approve/reject ceremonies, pre-materialization `memory.propose`, exports, or current proposal-targeting `memory.expire` a second time. Keep one transaction consistent and no arbitrary raw-row cap. Return only strict immutable safe facts; caller must have obtained BODY/OPAQUE before invoking this function.
 
-- [ ] Accumulate exact distinct namespace/ID pairs, pending erasure from either deletion source, and earliest future creation/expiry. Fail on the 65th qualifying distinct item; never saturate or substitute zero. Do not count approve/edit-approve/reject ceremonies, pre-materialization `memory.propose`, exports, or current proposal-targeting `memory.expire` a second time. Keep one transaction consistent and no arbitrary raw-row cap. Return only strict immutable safe facts; caller must have obtained BODY/OPAQUE before invoking this function.
+- [x] Run `.venv/bin/pytest tests/integration/storage/test_owner_memory_snapshots.py tests/integration/storage/test_async_transactions.py -q`; expect pass. Verify rollback/no DML and existing worker allowlist behavior. Review pending authenticity/count/time evidence before Task 4 consumes it.
 
-- [ ] Run `.venv/bin/pytest tests/integration/storage/test_owner_memory_snapshots.py tests/integration/storage/test_async_transactions.py -q`; expect pass. Verify rollback/no DML and existing worker allowlist behavior. Review pending authenticity/count/time evidence before Task 4 consumes it.
+Task3 root gate accepted on frozenv2: independent Spec Compliance PASS/Quality
+Approved, no Critical/Important. Required220 covering pass; root focused subjectless
+regression1pass, prior45 complementary mutation tests on unchanged shared repository,
+Ruff/format4 and strict2 pass. All4v2 hashes match. Keep inherited warning/config
+notes. Task4 consumer scalar reconstruction, authorized-only pending and time guards
+remain its explicit acceptance requirements; no reader/runtime completion claimed.
 
 ## Task 4: Owner reader, closed conversion, complete paging, race guards
 
 **Read:** `owner_metadata_views.py` for `OwnerMetadataAuthority`, owner backup/profile reader conventions, existing owner DTO validation and `require_exact_owner_memory_read`, the three reviewed task interfaces. **Consumes:** injected canonical query service and proposal service; Task 1 decision/consent/time API; Task 2 tokens; Task 3 candidate/pending API. This module must never call query private helpers/fields or consent receipt repositories.
 
 **Produces:**
 
 ```python
 class SqlOwnerMemoryReader:
     def __init__(self, *, household_id: UUID,
                  async_uow_factory: AsyncUnitOfWorkFactory, clock: ClockPort,
                  keys: Task1IdentityKeyBundle, authority: OwnerMetadataAuthority,
                  memory_queries: LocalMemoryQueryService,
                  action_proposals: ActionProposalService) -> None: ...
     async def memory(self, context: OwnerRequestContext,
                      memory_handle: str) -> MemoryView: ...
     async def memories(self, context: OwnerRequestContext,
                        filters: MemoryFilter) -> MemoryListView: ...
 ```
 
-- [ ] In `test_owner_memory_views.py`, build a local reader fixture from read-only `_owner_memory_runtime` in `test_owner_memory_mutations.py`, injecting `h.owner.auth.sessions`, `h.actions.memory_queries`, and `h.actions.action_proposals`. Approve initial child proposals through its actual `_prepare`, `_verify`, and mutation execution path; use the all-kind real writer helpers in `test_child_memory_projection.py`/`test_child_memory_decisions.py` for durable variant cases. Do not seed signed child authorities by hand or use a mock successful query result.
+- [x] In `test_owner_memory_views.py`, build a local reader fixture from read-only `_owner_memory_runtime` in `test_owner_memory_mutations.py`, injecting `h.owner.auth.sessions`, `h.actions.memory_queries`, and `h.actions.action_proposals`. Approve initial child proposals through its actual `_prepare`, `_verify`, and mutation execution path; use the all-kind real writer helpers in `test_child_memory_projection.py`/`test_child_memory_decisions.py` for durable variant cases. Do not seed signed child authorities by hand or use a mock successful query result.
 
-- [ ] Add failing list/detail tests: opaque list even for BODY decisions; exact supplied handle on detail; actual owner self/other-adult/guardian/non-guardian; blocked legacy and current-but-outside-audience child; all six durable child bodies and adult working; retained expiry; inactive/revoked/cross-household/child-working hidden; corrupted evidence unavailable. Under SQLAlchemy `before_cursor_execute` observation, list and opaque/denied detail must select zero memory/proposal `content_json` fields. Successful BODY detail must select its exact body only after canonical authority checks.
+- [x] Add failing list/detail tests: opaque list even for BODY decisions; exact supplied handle on detail; actual owner self/other-adult/guardian/non-guardian; blocked legacy and current-but-outside-audience child; all six durable child bodies and adult working; retained expiry; inactive/revoked/cross-household/child-working hidden; corrupted evidence unavailable. Under SQLAlchemy `before_cursor_execute` observation, list and opaque/denied detail must select zero memory/proposal `content_json` fields. Successful BODY detail must select its exact body only after canonical authority checks.
 
-- [ ] Run `.venv/bin/pytest tests/integration/storage/test_owner_memory_views.py -q`; expect missing reader/API. Implement strict constructor dependency/context/filter validation, exact Pydantic revalidation (including constructed objects), configured household, loopback/LAN restriction, exact positive principal generations/versions, and UTC times. Freshly call `authority.require_current_in_uow(uow, context, now)` each phase; require exact returned context equality and `authenticated_at <= now < min(idle_expires_at, absolute_expires_at)`. Revalidate after the await and sample a fresh clock for final window checks.
+- [x] Run `.venv/bin/pytest tests/integration/storage/test_owner_memory_views.py -q`; expect missing reader/API. Implement strict constructor dependency/context/filter validation, exact Pydantic revalidation (including constructed objects), configured household, loopback/LAN restriction, exact positive principal generations/versions, and UTC times. Freshly call `authority.require_current_in_uow(uow, context, now)` each phase; require exact returned context equality and `authenticated_at <= now < min(idle_expires_at, absolute_expires_at)`. Revalidate after the await and sample a fresh clock for final window checks.
 
-- [ ] Implement detail phase 1: session-check, authenticate locator, load canonical metadata, compare exact ID/subject/version, authorize trusted `purpose="owner_browser"`, reject NONE uniformly, then load pending safe facts. Roll back. Phase 2 only for BODY: new session-checked UoW, invoke canonical exact body read with fresh time, reject missing/stale body, and convert the entire body; roll back. Phase 3 for both outcomes: fresh session-checked UoW, repeat exact metadata/full decision/pending snapshot and compare all fields except decision `checked_at`. Recheck session/time at end, ensure captured receipt/pending/metadata transition bounds remain future, construct final lifecycle fields at that time, roll back before return. A failed phase or conversion never falls back to OPAQUE.
+- [x] Implement detail phase 1: session-check, authenticate locator, load canonical metadata, compare exact ID/subject/version, authorize trusted `purpose="owner_browser"`, reject NONE uniformly, then load pending safe facts. Roll back. Phase 2 only for BODY: new session-checked UoW, invoke canonical exact body read with fresh time, reject missing/stale body, and convert the entire body; roll back. Phase 3 for both outcomes: fresh session-checked UoW, repeat exact metadata/full decision/pending snapshot and compare all fields except decision `checked_at`. Recheck session/time at end, ensure captured receipt/pending/metadata transition bounds remain future, construct final lifecycle fields at that time, roll back before return. A failed phase or conversion never falls back to OPAQUE.
 
-- [ ] Use explicit closed DTO construction. Common fields: exact input handle, stored kind/creation/expiry, `review_at=None`, storage `unavailable`, related count `unavailable`, exact pending facts, consent state from canonical assessment, `next_review_at=None`. State is pending_delete if erasure, else expired if `valid_until <= final_now`, else active. Opaque sensitivity is public/household→low, personal→personal, sensitive/restricted→high. BODY adds exact audience and sensitivity; OPAQUE never does. Expiry before creation fails DTO validation and the whole read; no date repair or silent omission.
+- [x] Use explicit closed DTO construction. Common fields: exact input handle, stored kind/creation/expiry, `review_at=None`, storage `unavailable`, related count `unavailable`, exact pending facts, consent state from canonical assessment, `next_review_at=None`. State is pending_delete if erasure, else expired if `valid_until <= final_now`, else active. Opaque sensitivity is public/household→low, personal→personal, sensitive/restricted→high. BODY adds exact audience and sensitivity; OPAQUE never does. Expiry before creation fails DTO validation and the whole read; no date repair or silent omission.
 
-- [ ] Implement exact content dispatch preserving full ordered values:
+- [x] Implement exact content dispatch preserving full ordered values:
 
   | Exact stored class | Exact existing DTO class and mapping |
   |---|---|
   | `WorkingContent` | `WorkingMemoryContentView(kind="working", state_summary=content.state_summary, unresolved_intents=content.unresolved_intents)` |
   | `EpisodicContent` | `EpisodicMemoryContentView`; event_summary/occurred_at unchanged; every ordered `participant_ids` entry through `participant_ref` into `participant_handles` |
   | `SemanticContent` | `SemanticMemoryContentView`; subject/predicate/object unchanged |
   | `PreferenceContent` | `PreferenceMemoryContentView`; category/key/value/strength_micros unchanged |
   | `ProceduralContent` | `ProceduralMemoryContentView`; name/all ordered steps/nullable tool_label unchanged |
   | `RelationalContent` | `RelationalMemoryContentView`; `subject_id`→`subject_profile_handle`, `object_subject_id`→`object_profile_handle` through profile_ref; relation/note unchanged |
   | `PolicyContent` | `PolicyMemoryContentView`; key and exact string/bool/int value unchanged |
 
   Assert full fidelity including maximum permitted text/steps/participants and bool-versus-int. Duplicate working intents, empty/control-bearing/over-limit text, invalid UUIDs/types, and DTO-incompatible policy values fail unavailable, never truncate/coerce/drop/replace. No profile-label lookup or raw model dump becomes the wire body.
 
-- [ ] Add paging/filter red cases then implement a private metadata selection returning immutable fingerprints and earliest future change, keeping at most one 128-row candidate batch plus `limit+1` safe fingerprints. Open cursor against the entire exact filter before scanning. For each scalar row advance an internal scan boundary; public-load metadata and canonical-authorize; capture canonical decision time boundary even for NONE/nonmatching candidates. For BODY/OPAQUE collect pending facts, lifecycle expiry and future pending boundaries before applying projected metadata filters. NONE never receives pending reads or tokens.
+- [x] Add paging/filter red cases then implement a private metadata selection returning immutable fingerprints and earliest future change, keeping at most one 128-row candidate batch plus `limit+1` safe fingerprints. Open cursor against the entire exact filter before scanning. For each scalar row advance an internal scan boundary; public-load metadata and canonical-authorize; capture canonical decision time boundary even for NONE/nonmatching candidates. For BODY/OPAQUE collect pending facts, lifecycle expiry and future pending boundaries before applying projected metadata filters. NONE never receives pending reads or tokens.
 
   Filter tests: empty tuples unrestricted; OR within field/AND across fields; strict created-after/before and nonnull expires-before; UTC instants; projected state/sensitivity/consent including unavailable; strict equality boundaries; review_before and suspended-only valid empty; unknown/inactive/cross-household profile empty. Scan through long denied/nonmatching runs and across equal timestamps until `limit+1` eligible matches or true exhaustion. No raw scan cap; interrupted/budget-exceeded selection raises unavailable.
 
-- [ ] End the first selection with a fresh session/time check and reject any crossed earliest boundary. Perform a new selection from the **original request cursor boundary**, then compare all safe returned fingerprints **and eligible lookahead**, metadata, full canonical decision except checked_at, and pending facts. Capture boundaries from candidates that currently fail consent/state filters as well as returned rows. Reject any changed selection or crossed time boundary at the final fresh check. Mint handles only for final returned items, never NONE or lookahead. Cursor iff extra eligible row exists; seal boundary of last returned row. Empty or final eligible page has null cursor, including when only denied/nonmatching rows remain.
+- [x] End the first selection with a fresh session/time check and reject any crossed earliest boundary. Perform a new selection from the **original request cursor boundary**, then compare all safe returned fingerprints **and eligible lookahead**, metadata, full canonical decision except checked_at, and pending facts. Capture boundaries from candidates that currently fail consent/state filters as well as returned rows. Reject any changed selection or crossed time boundary at the final fresh check. Mint handles only for final returned items, never NONE or lookahead. Cursor iff extra eligible row exists; seal boundary of last returned row. Empty or final eligible page has null cursor, including when only denied/nonmatching rows remain.
 
-- [ ] Add deterministic race tests in `test_owner_memory_read_races.py` with committed DB changes between UoWs and controllable clock advances during scans. Cover session revoke/idle/absolute expiry/version, owner handover, subject deactivate/revoke/class/generation, guardian change, consent replacement/revoke/expiry/future-created activation, record replacement/delete, signed metadata corruption, pending creation/expiry/count/erasure changes, future record creation/update becoming eligible, and lifecycle state-filter expiry crossing. Target phase 1→2, 2→3, final detail check, first→second list selection, and within final scan. Include previously filtered/denied rows becoming eligible, changes to lookahead, and unchanged visibility with changed exact receipt/generation. All must fail uniformly for retry; never partial/truncated successful pages.
+- [x] Add deterministic race tests in `test_owner_memory_read_races.py` with committed DB changes between UoWs and controllable clock advances during scans. Cover session revoke/idle/absolute expiry/version, owner handover, subject deactivate/revoke/class/generation, guardian change, consent replacement/revoke/expiry/future-created activation, record replacement/delete, signed metadata corruption, pending creation/expiry/count/erasure changes, future record creation/update becoming eligible, and lifecycle state-filter expiry crossing. Target phase 1→2, 2→3, final detail check, first→second list selection, and within final scan. Include previously filtered/denied rows becoming eligible, changes to lookahead, and unchanged visibility with changed exact receipt/generation. All must fail uniformly for retry; never partial/truncated successful pages.
 
-- [ ] Observe read-only guarantees using real engine rollback and DML events, scoped after writer fixture setup. Success has three rolled-back detail phases for BODY, two for OPAQUE, two for list; failures roll back every opened phase. Compare relevant DB tables before/after for no writes/session refresh. SQL assertions inspect SELECT projection columns (`content_json` or wildcard access to memory/proposal body tables), not just output absence.
+- [x] Observe read-only guarantees using real engine rollback and DML events, scoped after writer fixture setup. Success has three rolled-back detail phases for BODY, two for OPAQUE, two for list; failures roll back every opened phase. Compare relevant DB tables before/after for no writes/session refresh. SQL assertions inspect SELECT projection columns (`content_json` or wildcard access to memory/proposal body tables), not just output absence.
 
   Positive list/detail assertion pattern after a writer-produced child approval:
 
   ```python
   listed = await reader.memories(h.context, MemoryFilter(profile_id=h.child_id))
   assert len(listed.items) == 1
   assert listed.items[0].projection_kind == "opaque_admin"
   assert listed.next_cursor is None
   handle = listed.items[0].memory_handle
   detailed = await reader.memory(h.context, handle)
   assert detailed.projection_kind == "authorized_body"
   assert detailed.memory_handle == handle
   assert detailed.content.kind == "preference"
   assert detailed.content.value == "brief"
   assert detailed.consent_health.state == "current"
   ```
 
-- [ ] Run `.venv/bin/pytest tests/integration/storage/test_owner_memory_views.py tests/integration/storage/test_owner_memory_read_races.py tests/integration/storage/test_owner_memory_snapshots.py tests/integration/memory/test_owner_memory_projection.py -q`; expect pass. Review complete authority/race/body-SQL matrix before composition is accepted.
+- [x] Run `.venv/bin/pytest tests/integration/storage/test_owner_memory_views.py tests/integration/storage/test_owner_memory_read_races.py tests/integration/storage/test_owner_memory_snapshots.py tests/integration/memory/test_owner_memory_projection.py -q`; expect pass. Review complete authority/race/body-SQL matrix before composition is accepted.
 
 ## Task 5: Bind existing runtime and accept actual production-session routes
 
+**Source-checked refinement:** root reviewed the missing strict validation of
+exact-class memory DTO results. This task also owns existing api/owner_reads.py
+and tests/integration/api/test_owner_app_composition.py for the bounded memory-only
+result reconstruction, TDD and covering gate in
+.superpowers/sdd/owner-memory-route-boundary-fix-brief.md. Preserve all pre-existing
+dirty changes; no global model/wire/other-route/auth/request behavior changes.
+Include the added source/test in final Ruff/format and source mypy; run the full
+existing composition route test file in addition to this task's planned suites.
+
 **Consumes:** Task 4 exact reader constructor/methods; existing `ActionMemoryRuntime.memory_queries` and `.action_proposals`; production `auth.sessions`. **Produces:** actual `OwnerReadPorts.memory_reader`/`.memory_list_reader` on the existing owner runtime. Approval-list stays unavailable.
 
-- [ ] Add composition red tests in `test_owner_read_composition.py`: exact required `memory_queries: LocalMemoryQueryService` and `action_proposals: ActionProposalService` keyword arguments; constructor validation rejects missing/wrong types; both memory ports share one reader; factory receives identity-equal original runtime dependencies and existing `auth.sessions`; all five auth slots still share the real `ProductionOwnerPasskeyAuthService`. Update existing explicit composition fixture arguments and the synthetic `ActionMemoryRuntime` object's `memory_queries` field; do not construct a runtime fallback. Spies may test constructor wiring, but cannot stand in for successful read acceptance.
+- [x] Add composition red tests in `test_owner_read_composition.py`: exact required `memory_queries: LocalMemoryQueryService` and `action_proposals: ActionProposalService` keyword arguments; constructor validation rejects missing/wrong types; both memory ports share one reader; factory receives identity-equal original runtime dependencies and existing `auth.sessions`; all five auth slots still share the real `ProductionOwnerPasskeyAuthService`. Update existing explicit composition fixture arguments and the synthetic `ActionMemoryRuntime` object's `memory_queries` field; do not construct a runtime fallback. Spies may test constructor wiring, but cannot stand in for successful read acceptance.
 
-- [ ] Run `.venv/bin/pytest tests/unit/api/test_owner_read_composition.py -q`; expect missing dependency/port-binding assertions.
+- [x] Run `.venv/bin/pytest tests/unit/api/test_owner_read_composition.py -q`; expect missing dependency/port-binding assertions.
 
-- [ ] Add constructor imports/required arguments and exact type checks in `bootstrap/owner_read_views.py`; instantiate one reader and bind its methods. In `bootstrap/owner_mutations.py`, pass `memory_queries=action_memory.memory_queries` and `action_proposals=action_memory.action_proposals` into the existing `build_owner_read_ports` call. No constructor reads private fields from the query service; no new consent/commitment/auth service is constructed.
+- [x] Add constructor imports/required arguments and exact type checks in `bootstrap/owner_read_views.py`; instantiate one reader and bind its methods. In `bootstrap/owner_mutations.py`, pass `memory_queries=action_memory.memory_queries` and `action_proposals=action_memory.action_proposals` into the existing `build_owner_read_ports` call. No constructor reads private fields from the query service; no new consent/commitment/auth service is constructed.
 
   Binding content:
 
   ```python
   memories = SqlOwnerMemoryReader(
       household_id=household_id, async_uow_factory=async_uow_factory,
       clock=clock, keys=keys, authority=service,
       memory_queries=memory_queries, action_proposals=action_proposals,
   )
   # Existing OwnerReadPorts constructor fields:
   memory_reader=memories.memory,
   memory_list_reader=memories.memories,
   ```
 
-- [ ] Update existing `test_owner_read_runtime.py` unsupported-read expectations: remove the two memory entries and change count from 14 to 12, while retaining approval-list/unrelated unavailable checks. Add real shared reader/runtime dependency identity assertions by constructor observation or test inspection; private-field access is never production dependency acquisition.
+- [x] Update existing `test_owner_read_runtime.py` unsupported-read expectations: remove the two memory entries and change count from 14 to 12, while retaining approval-list/unrelated unavailable checks. Add real shared reader/runtime dependency identity assertions by constructor observation or test inspection; private-field access is never production dependency acquisition.
 
-- [ ] Add `test_owner_memory_read_runtime.py` using `_owner_memory_runtime`, `_prepare`, `_verify` from `test_owner_memory_mutations.py` and the actual ASGI/P256 login/loopback proof pattern in `test_owner_read_runtime.py`. Prepare, sign with ephemeral P256, and execute the child decision to produce the record before reads. Exercise actual production owner session authority through `create_owner_app`/`httpx.ASGITransport`; no sockets. Obtain a handle from that authenticated list response and use it unchanged for detail in the same session. Direct reader tokens minted under another session must fail.
+- [x] Add `test_owner_memory_read_runtime.py` using `_owner_memory_runtime`, `_prepare`, `_verify` from `test_owner_memory_mutations.py` and the actual ASGI/P256 login/loopback proof pattern in `test_owner_read_runtime.py`. Prepare, sign with ephemeral P256, and execute the child decision to produce the record before reads. Exercise actual production owner session authority through `create_owner_app`/`httpx.ASGITransport`; no sockets. Obtain a handle from that authenticated list response and use it unchanged for detail in the same session. Direct reader tokens minted under another session must fail.
 
-- [ ] Assert actual list returns only opaque metadata, actual exact detail returns complete writer-approved child body, and non-guardian permitted metadata is opaque where required. Cover malformed/tampered/cross-session/wrong-scope/stale-version/unknown/deleted handles, corrupted authority/source exceptions, and malformed successful DTO substitutions: all route behavior matches existing exact-result validation and `503 owner_read_unavailable` without existence/body leakage. Confirm route-level fresh owner-context check still executes after reader phases. Test real session/credential revocation and owner generation change, including changes at route's final check.
+- [x] Assert actual list returns only opaque metadata, actual exact detail returns complete writer-approved child body, and non-guardian permitted metadata is opaque where required. Cover malformed/tampered/cross-session/wrong-scope/stale-version/unknown/deleted handles, corrupted authority/source exceptions, and malformed successful DTO substitutions: all route behavior matches existing exact-result validation and `503 owner_read_unavailable` without existence/body leakage. Confirm route-level fresh owner-context check still executes after reader phases. Test real session/credential revocation and owner generation change, including changes at route's final check.
 
-- [ ] Observe zero memory/proposal body SQL for runtime list/opaque/denied paths and rollback/no session refresh for read UoWs. Login/proof and writer setup may legitimately write; keep read-phase observation separate so authentication ceremonies are not mistaken for reader mutations. Assert original query/consent/commitment/runtime object identity is preserved; prove current authority with successful writer-produced data, not a permanently unavailable adapter.
+- [x] Observe zero memory/proposal body SQL for runtime list/opaque/denied paths and rollback/no session refresh for read UoWs. Login/proof and writer setup may legitimately write; keep read-phase observation separate so authentication ceremonies are not mistaken for reader mutations. Assert original query/consent/commitment/runtime object identity is preserved; prove current authority with successful writer-produced data, not a permanently unavailable adapter.
 
-- [ ] Run `.venv/bin/pytest tests/unit/api/test_owner_read_composition.py tests/integration/storage/test_owner_read_runtime.py tests/integration/storage/test_owner_memory_read_runtime.py tests/integration/storage/test_owner_memory_mutations.py -q`; expect pass, preserving actual P256 writer/grant/replay coverage. Report this as in-process current-owner memory list/detail acceptance only.
+- [x] Run `.venv/bin/pytest tests/unit/api/test_owner_read_composition.py tests/integration/storage/test_owner_read_runtime.py tests/integration/storage/test_owner_memory_read_runtime.py tests/integration/storage/test_owner_memory_mutations.py -q`; expect pass, preserving actual P256 writer/grant/replay coverage. Report this as in-process current-owner memory list/detail acceptance only.
 
 ## Final verification and root handoff
 
-- [ ] Run the combined focused suites once after integration, avoiding repeated broad runs without a new failure:
+- [x] Include the source-proven Task3 canonical repository refinement in the final
+  review package and preservation audit. Its additional paths are
+  `apps/core/src/tuntun_core/adapters/sqlcipher/action_repositories.py` and
+  `tests/integration/actions/test_action_repository.py`. Run the following alongside
+  the original combined/static scope below; no retention/facade file changes:
+
+  ```sh
+  .venv/bin/pytest tests/integration/actions/test_action_repository.py tests/security/test_action_proposal_boundary.py -q
+  .venv/bin/ruff check apps/core/src/tuntun_core/adapters/sqlcipher/action_repositories.py tests/integration/actions/test_action_repository.py
+  .venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/sqlcipher/action_repositories.py tests/integration/actions/test_action_repository.py
+  .venv/bin/mypy --follow-imports=silent apps/core/src/tuntun_core/adapters/sqlcipher/action_repositories.py
+  ```
+
+- [x] Run the combined focused suites once after integration, avoiding repeated broad runs without a new failure:
 
   ```sh
   .venv/bin/pytest tests/unit/identity/test_consent.py tests/unit/identity/test_consent_current_assessment.py tests/unit/api/test_owner_memory_tokens.py tests/unit/api/test_owner_profile_cursor.py tests/unit/api/test_owner_read_composition.py tests/integration/memory/test_child_memory_projection.py tests/integration/memory/test_owner_memory_projection.py tests/integration/memory/test_child_memory_consent_revocation.py tests/integration/storage/test_owner_memory_snapshots.py tests/integration/storage/test_owner_memory_views.py tests/integration/storage/test_owner_memory_read_races.py tests/integration/storage/test_owner_memory_read_runtime.py tests/integration/storage/test_owner_read_runtime.py tests/integration/storage/test_owner_memory_mutations.py tests/integration/storage/test_async_transactions.py tests/integration/data_lifecycle/test_memory_export_projection.py tests/integration/data_lifecycle/test_profile_export_authority_gate.py tests/integration/data_lifecycle/test_profile_export_source_bounds.py -q
   ```
 
-- [ ] Run focused static/format checks on all owned files; every new test file must be included in Ruff. Existing repository-wide unrelated failures remain documented baseline evidence, never edited under this slice.
+- [x] Run focused static/format checks on all owned files; every new test file must be included in Ruff. Existing repository-wide unrelated failures remain documented baseline evidence, never edited under this slice.
 
   ```sh
   .venv/bin/ruff check apps/core/src/tuntun_core/adapters/sqlcipher/memory_projection.py apps/core/src/tuntun_core/services/identity/consent.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_tokens.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_views.py apps/core/src/tuntun_core/bootstrap/owner_read_views.py apps/core/src/tuntun_core/bootstrap/owner_mutations.py tests/unit/identity/test_consent.py tests/unit/identity/test_consent_current_assessment.py tests/unit/api/test_owner_memory_tokens.py tests/unit/api/test_owner_read_composition.py tests/integration/memory/test_child_memory_projection.py tests/integration/memory/test_owner_memory_projection.py tests/integration/storage/test_owner_memory_snapshots.py tests/integration/storage/test_owner_memory_views.py tests/integration/storage/test_owner_memory_read_races.py tests/integration/storage/test_owner_memory_read_runtime.py tests/integration/storage/test_owner_read_runtime.py
   .venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/sqlcipher/memory_projection.py apps/core/src/tuntun_core/services/identity/consent.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_tokens.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_views.py apps/core/src/tuntun_core/bootstrap/owner_read_views.py apps/core/src/tuntun_core/bootstrap/owner_mutations.py tests/unit/identity/test_consent.py tests/unit/identity/test_consent_current_assessment.py tests/unit/api/test_owner_memory_tokens.py tests/unit/api/test_owner_read_composition.py tests/integration/memory/test_child_memory_projection.py tests/integration/memory/test_owner_memory_projection.py tests/integration/storage/test_owner_memory_snapshots.py tests/integration/storage/test_owner_memory_views.py tests/integration/storage/test_owner_memory_read_races.py tests/integration/storage/test_owner_memory_read_runtime.py tests/integration/storage/test_owner_read_runtime.py
   .venv/bin/mypy --follow-imports=silent apps/core/src/tuntun_core/adapters/sqlcipher/memory_projection.py apps/core/src/tuntun_core/services/identity/consent.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_tokens.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_views.py apps/core/src/tuntun_core/bootstrap/owner_read_views.py apps/core/src/tuntun_core/bootstrap/owner_mutations.py
   ```
 
-- [ ] Review source with `rg` for private canonical-reader access, owner-side consent lookups, writes/commits, hidden/raw wire IDs, body conversion fallbacks, duplicate auth service construction, fixed scan caps, count saturation, and new request sort/schema fields. Inspect query projections directly; regex scans supplement, not replace, SQL execution evidence.
-- [ ] Root reviews per-task diffs and the spec coverage below, then records actual command results and any preserved baseline failures. No Git writes or release/deployment. No task is complete while its permitted BODY path always falls back to opaque/unavailable, its paging has speculative continuation, or its temporal guard omits nonmatching candidates.
+- [x] Review source with `rg` for private canonical-reader access, owner-side consent lookups, writes/commits, hidden/raw wire IDs, body conversion fallbacks, duplicate auth service construction, fixed scan caps, count saturation, and new request sort/schema fields. Inspect query projections directly; regex scans supplement, not replace, SQL execution evidence.
+- [x] Root reviews per-task diffs and the spec coverage below, then records actual command results and any preserved baseline failures. No Git writes or release/deployment. No task is complete while its permitted BODY path always falls back to opaque/unavailable, its paging has speculative continuation, or its temporal guard omits nonmatching candidates.
 
 ## Plan self-review: source and spec coverage
 
 | Required property | Implementation/test location |
 |---|---|
 | Existing consent authority; new authenticated negative assessment; legacy error ordering | Task 1 consent implementation and dedicated assessment tests |
 | Child-before-policy, historical child binding, owner relation, retained browser expiry | Task 1 real writer projection matrix and export regressions |
 | Strict immutable decisions/context validation and after-await revalidation | Tasks 1–4 boundary tests |
 | Four separated keys/purposes; exact token encodings and every actual filter field | Task 2 token tests; fixed order, no request sort |
 | Actor-versus-target pending semantics, true versions, future boundaries, 64/65 | Task 3 authenticated direct-action and SQL tests |

## docs/superpowers/specs/2026-09-20-owner-memory-readers-design.md

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/docs/superpowers/specs/2026-09-20-owner-memory-readers-design.md b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/specs/2026-09-20-owner-memory-readers-design.md
index c02da44..199f050 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/docs/superpowers/specs/2026-09-20-owner-memory-readers-design.md
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/specs/2026-09-20-owner-memory-readers-design.md
@@ -343,10 +343,71 @@ credentials. Existing local tools, in-process tests/fake transport, private synt
 SQLCipher and ephemeral test P256 authenticators only. Preserve all dirty work and
 exact existing worker-facade restrictions. Use apply_patch for source/docs/tests;
 generators/formatters are allowed. No schema or wire contract change is required.
 
 Root design self-review: source assumptions checked against current projection,
 ConsentService, MemoryFilter, opaque DTOs, profile-cursor implementation and actual
 owner composition. The completed child-writer gate is a dependency, not a reason
 to redispatch its tasks. Current-active-profile-only scope does not retire remaining
 historical administration, approval discovery, mutations, UI, identified recall,
 installed owner transport or physical acceptance requirements from the full goal.
+
+## Source-proven action row handoff correction
+
+The real Task3 regression with129 authenticated stale direct deletes before a
+qualifying row exposed captured-source retention exhaustion: the registered
+SqlActionProposalRepository.lock returned a mutable mapping through run_sync,
+which retains its keys/values until transaction unlock. The existing4096 limit
+is intentional and must not be raised, bypassed or reset. Exact bytes is already
+an atomic permitted worker value; this correction changes transport, not trust.
+
+Root compared two implementations with an independent source review. A local
+memory-only repository/UoW shim proved scalar transport solves the problem, but
+introduces an incomplete casted protocol and private row-parser coupling. The
+selected implementation instead changes the existing registered repository's
+lock handoff to bounded bytes-or-None, with strict tagged JSON packing/unpacking
+colocated with _proposal_from_row. The exact existing SELECT, missing-row KeyError,
+row validator, real AsyncUnitOfWork and canonical action reload/authentication stay
+in place. No second repository, verifier, new public API, schema or wire contract.
+
+The codec permits exact null/string/integer and bytes-like database scalar inputs;
+reject Boolean-as-integer and unsupported objects. Its ASCII JSON representation
+uses unique string keys, closed tags and validated base64, with a1,000,000-byte
+maximum. Decode rejects malformed/truncated/empty/oversized values, duplicate keys,
+unknown tags and wrong exact field types. Existing _proposal_from_row still owns
+UUID/time/blob/scope/commitment reconstruction and validation. Do not deserialize
+pickle or general objects. Only lock needs the changed handoff; unrelated repository
+operations and facade/retention rules remain untouched.
+
+Task3 ownership expands only to action_repositories.py and its existing focused
+tests/integration/actions/test_action_repository.py. Keep codec/repeated-lock tests
+there, and retain the real authenticated >128-stale pending test through the actual
+registered facade and injected ActionProposalService. Both memory-proposal and
+direct-action SQL scan in128-row keyset batches to true exhaustion or exact65th
+qualifier failure; future matching rows still contribute transition boundaries.
+No task accepts partial counts or relaxes any current authorization requirement.
+
+This is a small internal correction under the user's standing authorization.
+Root source/independent review found no new product/privacy/authority decision.
+The experimental owner-memory repository/UoW shim must be removed before review.
+
+## Source-checked memory result boundary correction
+
+The existing owner memory wrappers check exact top-level/list-item types and
+handle binding, but these checks do not guarantee nested DTO validation for an
+already-constructed Pydantic instance. ContractModel does not request instance
+revalidation; FastAPI response validation is therefore not the required complete
+malformed-successful-result boundary. The source check is recorded in
+.superpowers/sdd/owner-memory-route-validation-check.md.
+
+Task5 adds memory-only strict reconstruction after the existing structural
+allowlists and before the existing final owner-context check: dump Python values
+with serializer warnings as errors, reconstruct the exact expected memory DTO
+strictly, require equality without silent repair, recheck locator/list structure,
+and return the reconstructed object. Ordinary conversion/access/validation errors
+map to503 owner_read_unavailable without result/error leakage. Final auth rejection
+retains401; syntactically invalid request paths retain422. Other read routes and
+global model/schema settings remain unchanged. The additional two-file ownership
+and TDD/covering instructions are in owner-memory-route-boundary-fix-brief.md.
+
+This is an internal completion of the accepted result-validation requirement under
+the user's small-change authorization; it does not add a privacy or product policy.
