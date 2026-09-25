# owner-memory-readers incremental review task-1-v2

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
