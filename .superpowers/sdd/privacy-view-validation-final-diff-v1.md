# Privacy evidence validation — whole increment frozen review v1

Read the validation design and plan, both task reports/review-v2 files, and privacy-view-validation-root-final-v1.md. No commits: exact before-relative deltas below preserve existing dirty source. The four source/test hashes in root evidence bind this review. This is the entire bounded validation increment, not a whole-Phase1 approval.

# Privacy evidence validation Task1 frozen diff v2

Base: exact captured dirty before-copy; HEAD f779ee813929fdcf142d4adc681d2704c83f3a09 unchanged. No commits. Includes DST and aware-year-boundary corrections.


diff --git a/.superpowers/sdd/privacy-view-validation-before/apps/core/src/tuntun_core/api/operational_dtos.py b/apps/core/src/tuntun_core/api/operational_dtos.py
index 6e6f150..3becf9f 100644
--- a/.superpowers/sdd/privacy-view-validation-before/apps/core/src/tuntun_core/api/operational_dtos.py
+++ b/apps/core/src/tuntun_core/api/operational_dtos.py
@@ -1,42 +1,43 @@
 from __future__ import annotations
 
+from datetime import datetime, timezone
 from typing import Annotated, Final, Literal, Self
 from unicodedata import category
 
 from pydantic import AwareDatetime, Field, field_validator, model_validator
 from tuntun_core.api.dtos import (
     AcceptedOperationView,
     BoundMutationRequest,
     OwnerApiModel,
     PreemptivePrivacyMutationRequest,
     PrivacyActivateRequest,
     PrivacyDeactivateRequest,
 )
 from tuntun_core.offline.prompts import PROMPT_CATALOG_VERSION, PromptLanguage, PromptVersion
 from tuntun_core.offline.prompts import PromptId as OfflinePromptId
 from tuntun_core.services.privacy.component_reconciliation import ACK_NAMES
 
 type AccessMode = Literal["loopback", "lan_https"]
 type DisplayText = Annotated[str, Field(min_length=1, max_length=256)]
 type OfflineCapabilityState = Literal["ready", "privacy_blocked", "unavailable"]
 type PrivacyAcknowledgementComponent = Literal[
     "reachy",
     "stt",
     "llm",
     "tts",
     "outputs",
     "graph",
     "ephemeral",
     "identity_buffers",
     "admin_cache",
 ]
 type PrivacyShieldState = Literal[
     "inactive",
     "active",
     "degraded_local_blocked",
     "failed_local_authority",
 ]
 type PrivacyEffectId = Literal[
     "p1.conversation_capture",
     "p2.tuntun_home_dispatch",
     "p3.camera_outcomes",
@@ -54,80 +55,87 @@ type PrivacyEffectState = Literal[
 ]
 type ReachyGestureId = Literal["nod"]
 type ReachyState = Literal["not_configured", "ready", "privacy_blocked", "unavailable", "degraded"]
 
 _PROMPT_CATALOG_VERSION: Final[PromptVersion] = "guest-1"
 PRIVACY_EFFECT_IDS: Final[tuple[PrivacyEffectId, ...]] = (
     "p1.conversation_capture",
     "p2.tuntun_home_dispatch",
     "p3.camera_outcomes",
     "p4.room_media_display",
     "p5.private_ai_desktop_robot",
     "p6.remote_plugin",
     "shared_display_projection",
 )
 
 if PROMPT_CATALOG_VERSION != _PROMPT_CATALOG_VERSION:
     raise RuntimeError("offline_prompt_catalog_version_mismatch")
 if ACK_NAMES != (
     "reachy",
     "stt",
     "llm",
     "tts",
     "outputs",
     "graph",
     "ephemeral",
     "identity_buffers",
     "admin_cache",
 ):
     raise RuntimeError("privacy_acknowledgement_registry_mismatch")
 
 
 def _validate_display_text(value: str) -> str:
     if value != value.strip() or any(
         category(character).startswith("C") or (character.isspace() and character != " ")
         for character in value
     ):
         raise ValueError("owner operational display text must be bounded canonical text")
     return value
 
 
+def _fixed_offset_datetime(value: datetime) -> datetime:
+    offset = value.utcoffset()
+    if offset is None:
+        raise ValueError("privacy effect timestamps must be aware")
+    return value.replace(tzinfo=timezone(offset))
+
+
 class OperationalRouteModel(OwnerApiModel):
     """Base class for Reachy/offline/privacy/access owner route DTOs."""
 
 
 class ReachyGestureOptionView(OperationalRouteModel):
     gesture: ReachyGestureId
     display_text: DisplayText
 
     @field_validator("display_text")
     @classmethod
     def display_text_is_safe(cls, value: str) -> str:
         return _validate_display_text(value)
 
 
 class ReachyView(OperationalRouteModel):
     state: ReachyState
     ready: bool
     privacy_blocked: bool
     gesture_tests: Annotated[tuple[ReachyGestureOptionView, ...], Field(min_length=1, max_length=8)]
     updated_at: AwareDatetime
 
     @model_validator(mode="after")
     def truthful_state_flags(self) -> Self:
         expected = {
             "not_configured": (False, False),
             "ready": (True, False),
             "privacy_blocked": (False, True),
             "unavailable": (False, False),
             "degraded": (False, False),
         }[self.state]
         if (self.ready, self.privacy_blocked) != expected:
             raise ValueError("Reachy state flags must be truthful")
         gestures = tuple(option.gesture for option in self.gesture_tests)
         if len(gestures) != len(set(gestures)):
             raise ValueError("Reachy gesture options must be unique")
         return self
 
 
 class GestureTestRequest(BoundMutationRequest):
     pass
@@ -161,89 +169,109 @@ class OfflineCapabilityView(OperationalRouteModel):
             "ready": True,
             "privacy_blocked": True,
             "unavailable": False,
         }[self.state]
         if self.offline_asr_available is not expected_offline_asr_available:
             raise ValueError("offline capability state flags must be truthful")
         keys = tuple((option.prompt_id, option.language) for option in self.prompt_tests)
         if len(keys) != len(set(keys)):
             raise ValueError("offline prompt options must be unique")
         if any(
             option.catalog_version != self.prompt_catalog_version for option in self.prompt_tests
         ):
             raise ValueError("offline prompt option catalog version mismatch")
         return self
 
 
 class OfflinePromptTestRequest(BoundMutationRequest):
     pass
 
 
 class PrivacyEffectStatusView(OperationalRouteModel):
     effect_id: PrivacyEffectId
     privacy_generation: Annotated[int, Field(ge=0, le=9_007_199_254_740_991)]
     state: PrivacyEffectState
     authority_revoked_at: AwareDatetime
     stop_requested_at: AwareDatetime | None = None
     acknowledged_at: AwareDatetime | None = None
     physically_verified_at: AwareDatetime | None = None
     deadline_at: AwareDatetime | None = None
     controller: DisplayText
     reason_code: DisplayText
     safe_message_id: DisplayText
 
     @field_validator("controller", "reason_code", "safe_message_id")
     @classmethod
     def effect_text_is_safe(cls, value: str) -> str:
         return _validate_display_text(value)
 
     @model_validator(mode="after")
     def truthful_effect_progress(self) -> Self:
-        if (
-            self.state in {"stop_requested", "acknowledged", "physically_verified"}
-            and self.stop_requested_at is None
-        ):
-            raise ValueError("requested privacy effects require request time")
-        if self.state in {"acknowledged", "physically_verified"} and self.acknowledged_at is None:
-            raise ValueError("acknowledged privacy effects require acknowledgement time")
-        if self.state == "physically_verified" and self.physically_verified_at is None:
-            raise ValueError("physically verified privacy effects require verification time")
+        ordered = tuple(
+            _fixed_offset_datetime(value)
+            for value in (
+                self.authority_revoked_at,
+                self.stop_requested_at,
+                self.acknowledged_at,
+                self.physically_verified_at,
+            )
+            if value is not None
+        )
+        if ordered != tuple(sorted(ordered)):
+            raise ValueError("privacy effect timestamps must be chronological")
+        required = {
+            "authority_revoked": (False, False, False),
+            "stop_requested": (True, False, False),
+            "acknowledged": (True, True, False),
+            "physically_verified": (True, True, True),
+        }.get(self.state)
+        present = (
+            self.stop_requested_at is not None,
+            self.acknowledged_at is not None,
+            self.physically_verified_at is not None,
+        )
+        if required is not None and present != required:
+            raise ValueError("privacy effect state and evidence must agree")
+        if self.deadline_at is not None and _fixed_offset_datetime(
+            self.deadline_at
+        ) < _fixed_offset_datetime(self.authority_revoked_at):
+            raise ValueError("privacy effect deadline cannot precede revocation")
         return self
 
 
 class PrivacyView(OperationalRouteModel):
     state: PrivacyShieldState
     local_authority_closed: bool
     edge_acknowledged: bool
     missing_acknowledgements: Annotated[
         tuple[PrivacyAcknowledgementComponent, ...],
         Field(max_length=9),
     ] = ()
     privacy_effects: Annotated[
         tuple[PrivacyEffectStatusView, ...],
         Field(max_length=7),
     ] = ()
     updated_at: AwareDatetime
 
     @model_validator(mode="after")
     def truthful_state_and_acknowledgements(self) -> Self:
         selected = set(self.missing_acknowledgements)
         canonical_missing = tuple(name for name in ACK_NAMES if name in selected)
         if canonical_missing != self.missing_acknowledgements:
             raise ValueError("privacy acknowledgement list must be unique and canonical")
         if self.state == "inactive":
             if (
                 self.local_authority_closed
                 or self.edge_acknowledged
                 or canonical_missing
                 or self.privacy_effects
             ):
                 raise ValueError("inactive privacy state cannot claim blocking acknowledgements")
             return self
         if self.state == "failed_local_authority":
             if (
                 self.local_authority_closed
                 or self.edge_acknowledged
                 or canonical_missing
                 or self.privacy_effects
             ):
                 raise ValueError("failed privacy authority cannot claim blocking acknowledgements")

diff --git a/tests/contract/test_privacy_effect_evidence.py b/tests/contract/test_privacy_effect_evidence.py
new file mode 100644
index 0000000..d1ab36e
--- /dev/null
+++ b/tests/contract/test_privacy_effect_evidence.py
@@ -0,0 +1,316 @@
+from __future__ import annotations
+
+from datetime import UTC, datetime, timedelta, timezone
+from itertools import product
+from zoneinfo import ZoneInfo
+
+import pytest
+from pydantic import ValidationError
+from tuntun_core.api.operational_dtos import PrivacyEffectStatusView
+
+NOW = datetime(2026, 9, 21, tzinfo=UTC)
+TRANSITION_FIELDS = (
+    "stop_requested_at",
+    "acknowledged_at",
+    "physically_verified_at",
+)
+POSITIVE_EVIDENCE = {
+    "authority_revoked": (False, False, False),
+    "stop_requested": (True, False, False),
+    "acknowledged": (True, True, False),
+    "physically_verified": (True, True, True),
+}
+
+
+def _payload(
+    *,
+    state: str = "authority_revoked",
+    presence: tuple[bool, bool, bool] = (False, False, False),
+    **overrides: object,
+) -> dict[str, object]:
+    payload: dict[str, object] = {
+        "effect_id": "p1.conversation_capture",
+        "privacy_generation": 1,
+        "state": state,
+        "authority_revoked_at": NOW,
+        "controller": "core",
+        "reason_code": "privacy_shield",
+        "safe_message_id": "privacy.effect.conversation_capture",
+    }
+    for offset, (field, present) in enumerate(zip(TRANSITION_FIELDS, presence, strict=True), 1):
+        if present:
+            payload[field] = NOW + timedelta(microseconds=offset)
+    payload.update(overrides)
+    return payload
+
+
+EVIDENCE_CASES = tuple(
+    (state, presence, state == "unverified" or POSITIVE_EVIDENCE[state] == presence)
+    for state in (*POSITIVE_EVIDENCE, "unverified")
+    for presence in product((False, True), repeat=3)
+)
+
+
+@pytest.mark.parametrize(
+    ("state", "presence", "is_valid"),
+    EVIDENCE_CASES,
+    ids=(
+        f"{state}-{'-'.join('present' if value else 'absent' for value in presence)}"
+        for state, presence, _ in EVIDENCE_CASES
+    ),
+)
+def test_state_requires_exact_evidence_presence(
+    state: str,
+    presence: tuple[bool, bool, bool],
+    is_valid: bool,
+) -> None:
+    payload = _payload(state=state, presence=presence)
+
+    if is_valid:
+        effect = PrivacyEffectStatusView(**payload)  # type: ignore[arg-type]
+        assert tuple(getattr(effect, field) is not None for field in TRANSITION_FIELDS) == presence
+    else:
+        with pytest.raises(ValidationError, match="privacy effect state and evidence must agree"):
+            PrivacyEffectStatusView(**payload)  # type: ignore[arg-type]
+
+
+def test_acknowledgement_cannot_precede_request() -> None:
+    with pytest.raises(ValidationError, match="privacy effect timestamps must be chronological"):
+        PrivacyEffectStatusView(
+            effect_id="p1.conversation_capture",
+            privacy_generation=1,
+            state="acknowledged",
+            authority_revoked_at=NOW,
+            stop_requested_at=NOW + timedelta(microseconds=1),
+            acknowledged_at=NOW,
+            controller="core",
+            reason_code="privacy_shield",
+            safe_message_id="privacy.effect.conversation_capture",
+        )
+
+
+@pytest.mark.parametrize(
+    "overrides",
+    (
+        {"stop_requested_at": NOW - timedelta(microseconds=1)},
+        {
+            "stop_requested_at": NOW + timedelta(microseconds=2),
+            "acknowledged_at": NOW + timedelta(microseconds=1),
+        },
+        {
+            "stop_requested_at": NOW + timedelta(microseconds=1),
+            "acknowledged_at": NOW + timedelta(microseconds=3),
+            "physically_verified_at": NOW + timedelta(microseconds=2),
+        },
+        {
+            "acknowledged_at": NOW + timedelta(microseconds=2),
+            "physically_verified_at": NOW + timedelta(microseconds=1),
+        },
+        {"acknowledged_at": NOW - timedelta(microseconds=1)},
+        {"physically_verified_at": NOW - timedelta(microseconds=1)},
+        {
+            "stop_requested_at": NOW + timedelta(microseconds=2),
+            "physically_verified_at": NOW + timedelta(microseconds=1),
+        },
+    ),
+    ids=(
+        "request-before-revocation",
+        "ack-before-request",
+        "proof-before-ack",
+        "sparse-proof-before-ack",
+        "sparse-ack-before-revocation",
+        "sparse-proof-before-revocation",
+        "sparse-proof-before-request",
+    ),
+)
+def test_present_transition_times_cannot_be_reversed(overrides: dict[str, object]) -> None:
+    payload = _payload(state="unverified", **overrides)
+
+    with pytest.raises(ValidationError, match="privacy effect timestamps must be chronological"):
+        PrivacyEffectStatusView(**payload)  # type: ignore[arg-type]
+
+
+def test_equal_transition_instants_with_different_aware_offsets_are_valid() -> None:
+    offset = timezone(timedelta(hours=5, minutes=30))
+    same_instant = datetime(2026, 9, 21, 5, 30, tzinfo=offset)
+
+    effect = PrivacyEffectStatusView(
+        **_payload(
+            state="physically_verified",
+            authority_revoked_at=NOW,
+            stop_requested_at=same_instant,
+            acknowledged_at=NOW,
+            physically_verified_at=same_instant,
+            deadline_at=same_instant,
+        )  # type: ignore[arg-type]
+    )
+
+    assert effect.deadline_at == effect.authority_revoked_at
+
+
+@pytest.mark.parametrize(
+    ("deadline", "is_valid"),
+    (
+        (None, True),
+        (NOW, True),
+        (NOW + timedelta(microseconds=1), True),
+        (NOW - timedelta(microseconds=1), False),
+    ),
+    ids=("absent", "equal", "after", "before"),
+)
+def test_deadline_cannot_precede_revocation(deadline: datetime | None, is_valid: bool) -> None:
+    payload = _payload(deadline_at=deadline)
+
+    if is_valid:
+        assert PrivacyEffectStatusView(**payload).deadline_at == deadline  # type: ignore[arg-type]
+    else:
+        with pytest.raises(ValidationError, match="deadline cannot precede revocation"):
+            PrivacyEffectStatusView(**payload)  # type: ignore[arg-type]
+
+
+def test_deadline_does_not_cap_a_late_acknowledgement() -> None:
+    effect = PrivacyEffectStatusView(
+        **_payload(
+            state="acknowledged",
+            stop_requested_at=NOW,
+            deadline_at=NOW + timedelta(microseconds=1),
+            acknowledged_at=NOW + timedelta(microseconds=2),
+        )  # type: ignore[arg-type]
+    )
+
+    assert effect.acknowledged_at > effect.deadline_at  # type: ignore[operator]
+
+
+def test_transition_order_uses_absolute_instants_across_dst_fold() -> None:
+    new_york = ZoneInfo("America/New_York")
+    later_revocation = datetime(2026, 11, 1, 1, 30, tzinfo=new_york, fold=1)
+    earlier_request = datetime(2026, 11, 1, 1, 45, tzinfo=new_york, fold=0)
+
+    with pytest.raises(ValidationError, match="privacy effect timestamps must be chronological"):
+        PrivacyEffectStatusView(
+            **_payload(
+                state="stop_requested",
+                authority_revoked_at=later_revocation,
+                stop_requested_at=earlier_request,
+            )  # type: ignore[arg-type]
+        )
+
+
+def test_deadline_order_uses_absolute_instants_across_dst_fold() -> None:
+    new_york = ZoneInfo("America/New_York")
+    later_revocation = datetime(2026, 11, 1, 1, 30, tzinfo=new_york, fold=1)
+    earlier_deadline = datetime(2026, 11, 1, 1, 45, tzinfo=new_york, fold=0)
+
+    with pytest.raises(ValidationError, match="deadline cannot precede revocation"):
+        PrivacyEffectStatusView(
+            **_payload(
+                authority_revoked_at=later_revocation,
+                deadline_at=earlier_deadline,
+            )  # type: ignore[arg-type]
+        )
+
+
+def test_forward_absolute_transition_allows_wall_clock_fall_back() -> None:
+    new_york = ZoneInfo("America/New_York")
+    earlier_revocation = datetime(2026, 11, 1, 1, 45, tzinfo=new_york, fold=0)
+    later_request = datetime(2026, 11, 1, 1, 30, tzinfo=new_york, fold=1)
+
+    effect = PrivacyEffectStatusView(
+        **_payload(
+            state="stop_requested",
+            authority_revoked_at=earlier_revocation,
+            stop_requested_at=later_request,
+        )  # type: ignore[arg-type]
+    )
+
+    assert effect.stop_requested_at is later_request
+
+
+@pytest.mark.parametrize(
+    ("authority_revoked_at", "stop_requested_at", "deadline_at"),
+    (
+        (
+            datetime(1, 1, 1, tzinfo=timezone(timedelta(hours=1))),
+            datetime(1, 1, 1, 0, 0, 1, tzinfo=timezone(timedelta(hours=1))),
+            datetime(1, 1, 1, 0, 0, 2, tzinfo=timezone(timedelta(hours=1))),
+        ),
+        (
+            datetime(9999, 12, 31, 23, 59, 57, tzinfo=timezone(-timedelta(hours=1))),
+            datetime(9999, 12, 31, 23, 59, 58, tzinfo=timezone(-timedelta(hours=1))),
+            datetime(9999, 12, 31, 23, 59, 59, tzinfo=timezone(-timedelta(hours=1))),
+        ),
+    ),
+    ids=("earliest-aware", "latest-aware"),
+)
+def test_aware_datetime_boundaries_remain_valid(
+    authority_revoked_at: datetime,
+    stop_requested_at: datetime,
+    deadline_at: datetime,
+) -> None:
+    effect = PrivacyEffectStatusView(
+        **_payload(
+            state="stop_requested",
+            authority_revoked_at=authority_revoked_at,
+            stop_requested_at=stop_requested_at,
+            deadline_at=deadline_at,
+        )  # type: ignore[arg-type]
+    )
+
+    assert effect.authority_revoked_at is authority_revoked_at
+    assert effect.stop_requested_at is stop_requested_at
+    assert effect.deadline_at is deadline_at
+
+
+@pytest.mark.parametrize(
+    ("authority_revoked_at", "stop_requested_at"),
+    (
+        (
+            datetime(1, 1, 1, tzinfo=UTC),
+            datetime(1, 1, 1, 0, 30, tzinfo=timezone(timedelta(hours=1))),
+        ),
+        (
+            datetime(9999, 12, 31, 23, tzinfo=timezone(-timedelta(hours=1))),
+            datetime(9999, 12, 31, 23, 30, tzinfo=UTC),
+        ),
+    ),
+    ids=("earliest-aware", "latest-aware"),
+)
+def test_transition_reversal_is_rejected_at_aware_datetime_boundaries(
+    authority_revoked_at: datetime,
+    stop_requested_at: datetime,
+) -> None:
+    with pytest.raises(ValidationError, match="privacy effect timestamps must be chronological"):
+        PrivacyEffectStatusView(
+            **_payload(
+                state="stop_requested",
+                authority_revoked_at=authority_revoked_at,
+                stop_requested_at=stop_requested_at,
+            )  # type: ignore[arg-type]
+        )
+
+
+@pytest.mark.parametrize(
+    ("authority_revoked_at", "deadline_at"),
+    (
+        (
+            datetime(1, 1, 1, tzinfo=UTC),
+            datetime(1, 1, 1, 0, 30, tzinfo=timezone(timedelta(hours=1))),
+        ),
+        (
+            datetime(9999, 12, 31, 23, tzinfo=timezone(-timedelta(hours=1))),
+            datetime(9999, 12, 31, 23, 30, tzinfo=UTC),
+        ),
+    ),
+    ids=("earliest-aware", "latest-aware"),
+)
+def test_deadline_reversal_is_rejected_at_aware_datetime_boundaries(
+    authority_revoked_at: datetime,
+    deadline_at: datetime,
+) -> None:
+    with pytest.raises(ValidationError, match="deadline cannot precede revocation"):
+        PrivacyEffectStatusView(
+            **_payload(
+                authority_revoked_at=authority_revoked_at,
+                deadline_at=deadline_at,
+            )  # type: ignore[arg-type]
+        )

# Privacy evidence validation Task2 frozen diff v2

Base: exact dirty before-copy; HEAD f779ee813929fdcf142d4adc681d2704c83f3a09 unchanged. Includes sparse own-index guard and diagnostic DST-negative witness.


diff --git a/.superpowers/sdd/privacy-view-validation-before/apps/admin/src/api/owner-console-client.ts b/apps/admin/src/api/owner-console-client.ts
index 3f846d0..fe60314 100644
--- a/.superpowers/sdd/privacy-view-validation-before/apps/admin/src/api/owner-console-client.ts
+++ b/apps/admin/src/api/owner-console-client.ts
@@ -1228,80 +1228,91 @@ function encodeAssertion(
 
 function bufferSourceToBase64Url(value: unknown): string {
   if (value instanceof ArrayBuffer) return bytesToBase64Url(new Uint8Array(value));
   if (ArrayBuffer.isView(value)) {
     return bytesToBase64Url(
       new Uint8Array(value.buffer, value.byteOffset, value.byteLength),
     );
   }
   throw new TuntunClientProtocolError("passkey binary field is invalid");
 }
 
 function stringToBase64Url(value: string): string {
   return bytesToBase64Url(new TextEncoder().encode(value));
 }
 
 function bytesToBase64Url(bytes: Uint8Array): string {
   let binary = "";
   for (const byte of bytes) binary += String.fromCharCode(byte);
   return btoa(binary).replaceAll("+", "-").replaceAll("/", "_").replace(/=+$/u, "");
 }
 
 function base64UrlToBytes(value: string): Uint8Array {
   const padded = value.replaceAll("-", "+").replaceAll("_", "/").padEnd(
     Math.ceil(value.length / 4) * 4,
     "=",
   );
   const binary = atob(padded);
   return Uint8Array.from(binary, (character) => character.charCodeAt(0));
 }
 
 const canonicalPrivacyEffectIds = [
   "p1.conversation_capture",
   "p2.tuntun_home_dispatch",
   "p3.camera_outcomes",
   "p4.room_media_display",
   "p5.private_ai_desktop_robot",
   "p6.remote_plugin",
   "shared_display_projection",
 ] as const;
 const privacyEffectIds = new Set<string>(canonicalPrivacyEffectIds);
+const canonicalPrivacyAcknowledgements = [
+  "reachy",
+  "stt",
+  "llm",
+  "tts",
+  "outputs",
+  "graph",
+  "ephemeral",
+  "identity_buffers",
+  "admin_cache",
+] as const;
 const privacyEffectStates = new Set([
   "acknowledged",
   "authority_revoked",
   "physically_verified",
   "stop_requested",
   "unverified",
 ]);
 const privacyStates = new Set([
   "active",
   "degraded_local_blocked",
   "failed_local_authority",
   "inactive",
 ]);
 const ownerCredentialCapabilities = new Set([
   "adult_self_consent",
   "owner_admin",
   "profile_persona",
 ]);
 const canonicalUuidPattern =
   /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/u;
 const consentHealthStates = new Set(["ok", "needs_attention", "unavailable"]);
 const approvalKinds = new Set([
   "budget",
   "identity_enrollment",
   "memory",
   "provider",
   "sensitive_change",
 ]);
 const approvalStates = new Set(["approved", "expired", "pending", "rejected"]);
 const approvalRisks = new Set(["critical", "high", "low", "medium"]);
 const approvalSensitivityBands = new Set([
   "high",
   "low",
   "moderate",
   "restricted",
 ]);
 const storageImpactBands = new Set(["high", "low", "moderate", "none"]);
 const countImpactBands = new Set(["few", "many", "none", "single"]);
 const memoryStorageImpactBands = new Set([
   "high",
@@ -2536,146 +2547,219 @@ function isOwnerSearchResultView(value: unknown): boolean {
   if (!isRecord(value)) return false;
   return (
     hasExactKeys(value, [
       "description",
       "kind",
       "label",
       "result_id",
       "target_route",
     ]) &&
     isString(value.result_id) &&
     value.result_id.length >= 8 &&
     value.result_id.length <= 128 &&
     /^[A-Za-z0-9_.:-]+$/u.test(value.result_id) &&
     enumHas(ownerSearchResultKinds, value.kind) &&
     isString(value.label) &&
     enumHas(ownerConsoleRouteIds, value.target_route) &&
     isNullableString(value.description)
   );
 }
 
 function isOwnerSearchQuery(value: unknown): value is string {
   return (
     typeof value === "string" &&
     value.length >= 1 &&
     value.length <= 64 &&
     !hasControlCharacter(value)
   );
 }
 
 function isOwnerApiSurfacePath(value: unknown): value is string {
   return (
     typeof value === "string" &&
     value.length >= 7 &&
     value.length <= 128 &&
     /^\/api\/v1(?:\/[A-Za-z0-9{}_-]+)+$/u.test(value)
   );
 }
 
 function isPrivacyEffectStatusView(value: unknown): boolean {
   if (!isRecord(value)) return false;
-  return (
-    hasExactKeys(value, [
+  if (
+    !hasExactKeys(value, [
       "acknowledged_at",
       "authority_revoked_at",
       "controller",
       "deadline_at",
       "effect_id",
       "physically_verified_at",
       "privacy_generation",
       "reason_code",
       "safe_message_id",
       "state",
       "stop_requested_at",
-    ]) &&
-    privacyEffectIds.has(String(value.effect_id)) &&
-    Number.isSafeInteger(value.privacy_generation) &&
-    Number(value.privacy_generation) >= 0 &&
-    privacyEffectStates.has(String(value.state)) &&
-    typeof value.authority_revoked_at === "string" &&
-    (value.stop_requested_at === null || typeof value.stop_requested_at === "string") &&
-    (value.acknowledged_at === null || typeof value.acknowledged_at === "string") &&
-    (value.physically_verified_at === null || typeof value.physically_verified_at === "string") &&
-    (value.deadline_at === null || typeof value.deadline_at === "string") &&
-    typeof value.controller === "string" &&
-    typeof value.reason_code === "string" &&
-    typeof value.safe_message_id === "string"
-  );
+    ]) ||
+    !enumHas(privacyEffectIds, value.effect_id) ||
+    !Number.isSafeInteger(value.privacy_generation) ||
+    Number(value.privacy_generation) < 0 ||
+    !enumHas(privacyEffectStates, value.state) ||
+    !isAwareRfc3339Timestamp(value.authority_revoked_at) ||
+    (value.stop_requested_at !== null && !isAwareRfc3339Timestamp(value.stop_requested_at)) ||
+    (value.acknowledged_at !== null && !isAwareRfc3339Timestamp(value.acknowledged_at)) ||
+    (value.physically_verified_at !== null &&
+      !isAwareRfc3339Timestamp(value.physically_verified_at)) ||
+    (value.deadline_at !== null && !isAwareRfc3339Timestamp(value.deadline_at)) ||
+    !isPrivacyDisplayText(value.controller) ||
+    !isPrivacyDisplayText(value.reason_code) ||
+    !isPrivacyDisplayText(value.safe_message_id)
+  ) {
+    return false;
+  }
+
+  const present = [
+    value.stop_requested_at !== null,
+    value.acknowledged_at !== null,
+    value.physically_verified_at !== null,
+  ];
+  const patterns: Record<string, readonly boolean[]> = {
+    authority_revoked: [false, false, false],
+    stop_requested: [true, false, false],
+    acknowledged: [true, true, false],
+    physically_verified: [true, true, true],
+  };
+  const required = typeof value.state === "string" ? patterns[value.state] : undefined;
+  if (required && present.some((item, index) => item !== required[index])) {
+    return false;
+  }
+
+  const ordered = [
+    value.authority_revoked_at,
+    value.stop_requested_at,
+    value.acknowledged_at,
+    value.physically_verified_at,
+  ].filter((item): item is string => typeof item === "string");
+  if (ordered.some((item, index) => index > 0 &&
+    compareAwareRfc3339Timestamps(ordered[index - 1], item) > 0)) {
+    return false;
+  }
+  return !(typeof value.deadline_at === "string" &&
+    compareAwareRfc3339Timestamps(value.deadline_at, ordered[0]) < 0);
+}
+
+function isPrivacyDisplayText(value: unknown): value is string {
+  if (typeof value !== "string" || value !== value.trim()) return false;
+  const points = Array.from(value);
+  return points.length >= 1 && points.length <= 256 && points.every(character =>
+    !/\p{C}/u.test(character) &&
+    (character === " " || !/\p{White_Space}/u.test(character)));
 }
 
 export function isCanonicalPrivacyEffectRegistry(
   value: unknown,
 ): value is PrivacyView["privacy_effects"] {
   return (
     Array.isArray(value) &&
     value.length === canonicalPrivacyEffectIds.length &&
-    value.every(
-      (effect, index) =>
-        isPrivacyEffectStatusView(effect) &&
-        isRecord(effect) &&
-        effect.effect_id === canonicalPrivacyEffectIds[index],
+    canonicalPrivacyEffectIds.every(
+      (effectId, index) => {
+        if (!Object.hasOwn(value, index)) return false;
+        const effect = value[index];
+        return (
+          isPrivacyEffectStatusView(effect) &&
+          isRecord(effect) &&
+          effect.effect_id === effectId
+        );
+      },
     )
   );
 }
 
 function isOwnerSessionView(value: unknown): value is LoopbackSessionView {
   if (!isRecord(value)) return false;
   if (
     typeof value.idle_expires_at !== "string" ||
     typeof value.absolute_expires_at !== "string"
   ) {
     return false;
   }
   if (value.access_mode === "loopback") {
     return (
       typeof value.loopback_token === "string" &&
       typeof value.proof_nonce === "string" &&
       value.csrf_token === null
     );
   }
   if (value.access_mode === "lan_https") {
     return (
       value.loopback_token === null &&
       value.proof_nonce === null &&
       typeof value.csrf_token === "string"
     );
   }
   return false;
 }
 
 function isPasskeyOptionsView(value: unknown): value is PasskeyOptionsView {
   return (
     isRecord(value) &&
     typeof value.public_key_options_json_b64 === "string" &&
     typeof value.expires_at === "string"
   );
 }
 
 function isStepUpGrantView(value: unknown): value is StepUpGrantView {
   return isRecord(value) && typeof value.step_up_grant_id === "string";
 }
 
 function isPrivacyView(value: unknown): value is PrivacyView {
-  return (
-    isRecord(value) &&
-    hasExactKeys(value, [
+  if (
+    !isRecord(value) ||
+    !hasExactKeys(value, [
       "edge_acknowledged",
       "local_authority_closed",
       "missing_acknowledgements",
       "privacy_effects",
       "state",
       "updated_at",
-    ]) &&
-    privacyStates.has(String(value.state)) &&
-    typeof value.local_authority_closed === "boolean" &&
-    typeof value.edge_acknowledged === "boolean" &&
-    Array.isArray(value.missing_acknowledgements) &&
-    (value.state === "active" || value.state === "degraded_local_blocked"
-      ? isCanonicalPrivacyEffectRegistry(value.privacy_effects)
-      : Array.isArray(value.privacy_effects) && value.privacy_effects.length === 0) &&
-    typeof value.updated_at === "string"
-  );
+    ]) ||
+    !enumHas(privacyStates, value.state) ||
+    typeof value.local_authority_closed !== "boolean" ||
+    typeof value.edge_acknowledged !== "boolean" ||
+    !isCanonicalPrivacyAcknowledgementSubset(value.missing_acknowledgements) ||
+    !isAwareRfc3339Timestamp(value.updated_at)
+  ) {
+    return false;
+  }
+
+  const missing = value.missing_acknowledgements;
+  if (value.state === "inactive" || value.state === "failed_local_authority") {
+    return !value.local_authority_closed &&
+      !value.edge_acknowledged &&
+      missing.length === 0 &&
+      Array.isArray(value.privacy_effects) &&
+      value.privacy_effects.length === 0;
+  }
+  if (!value.local_authority_closed ||
+    !isCanonicalPrivacyEffectRegistry(value.privacy_effects)) {
+    return false;
+  }
+  if (value.state === "active") {
+    return value.edge_acknowledged && missing.length === 0;
+  }
+  return missing.length > 0 &&
+    value.edge_acknowledged === !missing.includes("reachy");
+}
+
+function isCanonicalPrivacyAcknowledgementSubset(value: unknown): value is string[] {
+  if (!Array.isArray(value) ||
+    !value.every(item => typeof item === "string")) {
+    return false;
+  }
+  const selected = new Set(value);
+  const canonical = canonicalPrivacyAcknowledgements.filter(name => selected.has(name));
+  return canonical.length === value.length &&
+    canonical.every((name, index) => name === value[index]);
 }
 
 function isRecord(value: unknown): value is Record<string, unknown> {
   return typeof value === "object" && value !== null && !Array.isArray(value);
 }

diff --git a/apps/admin/src/api/privacy-evidence-validation.test.ts b/apps/admin/src/api/privacy-evidence-validation.test.ts
new file mode 100644
index 0000000..5d82346
--- /dev/null
+++ b/apps/admin/src/api/privacy-evidence-validation.test.ts
@@ -0,0 +1,439 @@
+import {describe, expect, it} from "vitest";
+
+import {
+  createAdminApiClient,
+  isCanonicalPrivacyEffectRegistry,
+  type LoopbackSessionView,
+} from "./owner-console-client";
+
+const initialNonce = "n".repeat(43);
+const responseNonce = "o".repeat(43);
+const canonicalEffectIds = [
+  "p1.conversation_capture",
+  "p2.tuntun_home_dispatch",
+  "p3.camera_outcomes",
+  "p4.room_media_display",
+  "p5.private_ai_desktop_robot",
+  "p6.remote_plugin",
+  "shared_display_projection",
+] as const;
+const canonicalAcknowledgements = [
+  "reachy",
+  "stt",
+  "llm",
+  "tts",
+  "outputs",
+  "graph",
+  "ephemeral",
+  "identity_buffers",
+  "admin_cache",
+] as const;
+
+type JsonRecord = Record<string, unknown>;
+
+function session(): LoopbackSessionView {
+  return {
+    absolute_expires_at: "2026-08-27T10:00:00Z",
+    access_mode: "loopback",
+    csrf_token: null,
+    idle_expires_at: "2026-08-27T09:30:00Z",
+    loopback_token: "t".repeat(43),
+    proof_nonce: initialNonce,
+  };
+}
+
+function canonicalJson(value: unknown): string {
+  if (value === null || typeof value === "boolean" || typeof value === "number" || typeof value === "string") {
+    return JSON.stringify(value);
+  }
+  if (Array.isArray(value)) return `[${value.map(canonicalJson).join(",")}]`;
+  if (typeof value === "object") {
+    const record = value as JsonRecord;
+    return `{${Object.keys(record).sort().map(key =>
+      `${JSON.stringify(key)}:${canonicalJson(record[key])}`).join(",")}}`;
+  }
+  throw new TypeError("test fixture must be JSON");
+}
+
+function clientReturning(value: unknown) {
+  return createAdminApiClient({
+    baseOrigin: "http://127.0.0.1:4173",
+    fetch: async () => new Response(canonicalJson(value), {
+      status: 200,
+      headers: {
+        "Cache-Control": "no-store",
+        "Content-Type": "application/json",
+        "DPoP-Nonce": responseNonce,
+      },
+    }),
+    initialSession: session(),
+    signProof: async () => "proof.signature",
+  });
+}
+
+function canonicalEffect(effect_id: string): JsonRecord {
+  return {
+    acknowledged_at: "2026-08-27T09:00:02.123456Z",
+    authority_revoked_at: "2026-08-27T09:00:00.123456Z",
+    controller: "privacy_controller",
+    deadline_at: "2026-08-27T09:00:05.123456Z",
+    effect_id,
+    physically_verified_at: "2026-08-27T09:00:03.123456Z",
+    privacy_generation: 42,
+    reason_code: "privacy_shield",
+    safe_message_id: `privacy.effect.${effect_id}`,
+    state: "physically_verified",
+    stop_requested_at: "2026-08-27T09:00:01.123456Z",
+  };
+}
+
+function canonicalEffects(): JsonRecord[] {
+  return canonicalEffectIds.map(canonicalEffect);
+}
+
+function canonicalActivePrivacy(): JsonRecord {
+  return {
+    edge_acknowledged: true,
+    local_authority_closed: true,
+    missing_acknowledgements: [],
+    privacy_effects: canonicalEffects(),
+    state: "active",
+    updated_at: "2026-08-27T09:00:04.123456Z",
+  };
+}
+
+function withFirstEffect(change: (effect: JsonRecord) => void): JsonRecord[] {
+  const effects = canonicalEffects();
+  change(effects[0]);
+  return effects;
+}
+
+async function expectReadRejected(value: unknown): Promise<void> {
+  await expect(clientReturning(value).read("privacy")).rejects.toThrow(
+    "privacy response is invalid",
+  );
+}
+
+describe("privacy effect evidence validation", () => {
+  it("rejects contradictory active evidence through read and activation", async () => {
+    const readValue = canonicalActivePrivacy();
+    readValue.edge_acknowledged = false;
+    await expectReadRejected(readValue);
+
+    const activationValue = canonicalActivePrivacy();
+    activationValue.local_authority_closed = false;
+    await expect(clientReturning(activationValue).activatePrivacyShield()).rejects.toThrow(
+      "privacy response is invalid",
+    );
+  });
+
+  it("requires exact transition presence for positive states", () => {
+    const states = [
+      ["authority_revoked", 0],
+      ["stop_requested", 1],
+      ["acknowledged", 3],
+      ["physically_verified", 7],
+    ] as const;
+    const names = ["stop_requested_at", "acknowledged_at", "physically_verified_at"] as const;
+    const times = [
+      "2026-08-27T09:00:01Z",
+      "2026-08-27T09:00:02Z",
+      "2026-08-27T09:00:03Z",
+    ];
+
+    for (const [state, requiredMask] of states) {
+      for (let mask = 0; mask < 8; mask += 1) {
+        const effects = withFirstEffect(effect => {
+          effect.state = state;
+          names.forEach((name, index) => {
+            effect[name] = (mask & (1 << index)) === 0 ? null : times[index];
+          });
+        });
+        expect(isCanonicalPrivacyEffectRegistry(effects), `${state} mask ${mask}`).toBe(
+          mask === requiredMask,
+        );
+      }
+    }
+  });
+
+  it("allows every chronological observed subset for unverified effects", () => {
+    const names = ["stop_requested_at", "acknowledged_at", "physically_verified_at"] as const;
+    const times = [
+      "2026-08-27T09:00:01Z",
+      "2026-08-27T09:00:02Z",
+      "2026-08-27T09:00:03Z",
+    ];
+    for (let mask = 0; mask < 8; mask += 1) {
+      const effects = withFirstEffect(effect => {
+        effect.state = "unverified";
+        names.forEach((name, index) => {
+          effect[name] = (mask & (1 << index)) === 0 ? null : times[index];
+        });
+      });
+      expect(isCanonicalPrivacyEffectRegistry(effects), `unverified mask ${mask}`).toBe(true);
+    }
+  });
+
+  it("accepts ordered, equal, and offset-equivalent instants", () => {
+    const ordered = canonicalEffects();
+    expect(isCanonicalPrivacyEffectRegistry(ordered)).toBe(true);
+
+    const equal = withFirstEffect(effect => {
+      effect.authority_revoked_at = "2026-08-27T09:00:00.123456+02:00";
+      effect.stop_requested_at = "2026-08-27T07:00:00.123456Z";
+      effect.acknowledged_at = "2026-08-27T07:00:00.123456+00:00";
+      effect.physically_verified_at = "2026-08-27T08:00:00.123456+01:00";
+      effect.deadline_at = "2026-08-27T07:00:00.123456Z";
+    });
+    expect(isCanonicalPrivacyEffectRegistry(equal)).toBe(true);
+
+    const fallBackOrdered = withFirstEffect(effect => {
+      effect.authority_revoked_at = "2026-11-01T01:45:00-04:00";
+      effect.stop_requested_at = "2026-11-01T01:30:00-05:00";
+      effect.acknowledged_at = "2026-11-01T06:31:00Z";
+      effect.physically_verified_at = "2026-11-01T06:32:00Z";
+      effect.deadline_at = "2026-11-01T06:00:00Z";
+    });
+    expect(isCanonicalPrivacyEffectRegistry(fallBackOrdered)).toBe(true);
+
+    const lateAcknowledgement = withFirstEffect(effect => {
+      effect.deadline_at = "2026-08-27T09:00:01.500000Z";
+    });
+    expect(isCanonicalPrivacyEffectRegistry(lateAcknowledgement)).toBe(true);
+  });
+
+  it("rejects reversed transitions, microsecond reversals, and early deadlines", () => {
+    const invalid = [
+      withFirstEffect(effect => { effect.acknowledged_at = "2026-08-27T09:00:00Z"; }),
+      withFirstEffect(effect => {
+        effect.authority_revoked_at = "2026-08-27T09:00:00.123457Z";
+        effect.stop_requested_at = "2026-08-27T09:00:00.123456Z";
+      }),
+      withFirstEffect(effect => { effect.deadline_at = "2026-08-27T08:59:59.999999Z"; }),
+      withFirstEffect(effect => {
+        effect.authority_revoked_at = "2026-11-01T01:30:00-05:00";
+        effect.stop_requested_at = "2026-11-01T01:45:00-04:00";
+        effect.acknowledged_at = "2026-11-01T06:31:00Z";
+        effect.physically_verified_at = "2026-11-01T06:32:00Z";
+        effect.deadline_at = "2026-11-01T06:33:00Z";
+      }),
+    ];
+    for (const effects of invalid) expect(isCanonicalPrivacyEffectRegistry(effects)).toBe(false);
+  });
+
+  it("rejects malformed, impossible, and naive effect timestamps", () => {
+    const invalidTimes = [
+      "2026-08-27T09:00:00",
+      "2026-02-30T09:00:00Z",
+      "2026-08-27 09:00:00Z",
+      "not-a-time",
+    ];
+    for (const timestamp of invalidTimes) {
+      for (const field of [
+        "authority_revoked_at",
+        "stop_requested_at",
+        "acknowledged_at",
+        "physically_verified_at",
+        "deadline_at",
+      ]) {
+        expect(isCanonicalPrivacyEffectRegistry(withFirstEffect(effect => {
+          effect[field] = timestamp;
+        })), `${field}: ${timestamp}`).toBe(false);
+      }
+    }
+  });
+
+  it("enforces generation, exact keys, and actual string enums", () => {
+    expect(isCanonicalPrivacyEffectRegistry(withFirstEffect(effect => {
+      effect.privacy_generation = 0;
+    }))).toBe(true);
+    expect(isCanonicalPrivacyEffectRegistry(withFirstEffect(effect => {
+      effect.privacy_generation = 9_007_199_254_740_991;
+    }))).toBe(true);
+
+    for (const generation of [-1, 9_007_199_254_740_992, 1.5, "42"]) {
+      expect(isCanonicalPrivacyEffectRegistry(withFirstEffect(effect => {
+        effect.privacy_generation = generation;
+      }))).toBe(false);
+    }
+
+    expect(isCanonicalPrivacyEffectRegistry(withFirstEffect(effect => {
+      effect.extra = true;
+    }))).toBe(false);
+    expect(isCanonicalPrivacyEffectRegistry(withFirstEffect(effect => {
+      delete effect.reason_code;
+    }))).toBe(false);
+    expect(isCanonicalPrivacyEffectRegistry(withFirstEffect(effect => {
+      effect.effect_id = {toString: () => canonicalEffectIds[0]};
+    }))).toBe(false);
+    expect(isCanonicalPrivacyEffectRegistry(withFirstEffect(effect => {
+      effect.state = {toString: () => "physically_verified"};
+    }))).toBe(false);
+  });
+
+  it("requires the exact ordered seven-effect registry", () => {
+    const reversed = canonicalEffects().reverse();
+    const duplicate = canonicalEffects();
+    duplicate[1].effect_id = canonicalEffectIds[0];
+    const unknown = canonicalEffects();
+    unknown[0].effect_id = "unknown.effect";
+    expect(isCanonicalPrivacyEffectRegistry(reversed)).toBe(false);
+    expect(isCanonicalPrivacyEffectRegistry(duplicate)).toBe(false);
+    expect(isCanonicalPrivacyEffectRegistry(unknown)).toBe(false);
+    expect(isCanonicalPrivacyEffectRegistry(canonicalEffects().slice(0, 6))).toBe(false);
+    expect(isCanonicalPrivacyEffectRegistry([...canonicalEffects(), canonicalEffect("extra")])).toBe(false);
+    expect(isCanonicalPrivacyEffectRegistry(Array(7))).toBe(false);
+
+    const missingIndex = canonicalEffects();
+    delete missingIndex[3];
+    expect(isCanonicalPrivacyEffectRegistry(missingIndex)).toBe(false);
+
+    const inheritedIndex = canonicalEffects();
+    const inheritedEffect = inheritedIndex[3];
+    delete inheritedIndex[3];
+    const inheritedPrototype = Object.create(Array.prototype) as JsonRecord;
+    inheritedPrototype[3] = inheritedEffect;
+    Object.setPrototypeOf(inheritedIndex, inheritedPrototype);
+    expect(isCanonicalPrivacyEffectRegistry(inheritedIndex)).toBe(false);
+  });
+
+  it("enforces Unicode-safe bounded display text", () => {
+    const valid = ["x", "ok internal space", "😀".repeat(256)];
+    for (const text of valid) {
+      for (const field of ["controller", "reason_code", "safe_message_id"]) {
+        expect(isCanonicalPrivacyEffectRegistry(withFirstEffect(effect => {
+          effect[field] = text;
+        })), `${field}: valid text`).toBe(true);
+      }
+    }
+
+    const invalid = [
+      "",
+      " leading",
+      "trailing ",
+      "line\nfeed",
+      "tab\ttext",
+      "non\u00a0breaking",
+      "zero\u200bwidth",
+      "x".repeat(257),
+    ];
+    for (const text of invalid) {
+      for (const field of ["controller", "reason_code", "safe_message_id"]) {
+        expect(isCanonicalPrivacyEffectRegistry(withFirstEffect(effect => {
+          effect[field] = text;
+        })), `${field}: ${JSON.stringify(text)}`).toBe(false);
+      }
+    }
+  });
+});
+
+describe("privacy view state and acknowledgement validation", () => {
+  it("accepts each truthful shield state, including both degraded Reachy cases", async () => {
+    const inactive = canonicalActivePrivacy();
+    Object.assign(inactive, {
+      edge_acknowledged: false,
+      local_authority_closed: false,
+      privacy_effects: [],
+      state: "inactive",
+    });
+    const failed = structuredClone(inactive);
+    failed.state = "failed_local_authority";
+
+    const missingReachy = canonicalActivePrivacy();
+    Object.assign(missingReachy, {
+      edge_acknowledged: false,
+      missing_acknowledgements: ["reachy"],
+      state: "degraded_local_blocked",
+    });
+    const reachyPresent = canonicalActivePrivacy();
+    Object.assign(reachyPresent, {
+      missing_acknowledgements: ["stt", "outputs"],
+      state: "degraded_local_blocked",
+    });
+
+    for (const value of [inactive, failed, canonicalActivePrivacy(), missingReachy, reachyPresent]) {
+      await expect(clientReturning(value).read("privacy")).resolves.toEqual(value);
+    }
+  });
+
+  it("requires the canonical unique ordered acknowledgement subset", async () => {
+    const valid = canonicalActivePrivacy();
+    Object.assign(valid, {
+      edge_acknowledged: false,
+      missing_acknowledgements: [...canonicalAcknowledgements],
+      state: "degraded_local_blocked",
+    });
+    await expect(clientReturning(valid).read("privacy")).resolves.toEqual(valid);
+
+    for (const missing of [
+      ["unknown"],
+      ["stt", "stt"],
+      ["llm", "stt"],
+      ["admin_cache", "reachy"],
+    ]) {
+      const value = canonicalActivePrivacy();
+      Object.assign(value, {
+        edge_acknowledged: !missing.includes("reachy"),
+        missing_acknowledgements: missing,
+        state: "degraded_local_blocked",
+      });
+      await expectReadRejected(value);
+    }
+  });
+
+  it("rejects every shield-state flag and evidence contradiction", async () => {
+    const invalid: JsonRecord[] = [];
+    for (const state of ["inactive", "failed_local_authority"]) {
+      for (const change of [
+        {local_authority_closed: true},
+        {edge_acknowledged: true},
+        {missing_acknowledgements: ["stt"]},
+        {privacy_effects: canonicalEffects()},
+      ]) {
+        invalid.push({
+          ...canonicalActivePrivacy(),
+          edge_acknowledged: false,
+          local_authority_closed: false,
+          missing_acknowledgements: [],
+          privacy_effects: [],
+          state,
+          ...change,
+        });
+      }
+    }
+    invalid.push(
+      {...canonicalActivePrivacy(), local_authority_closed: false},
+      {...canonicalActivePrivacy(), edge_acknowledged: false},
+      {...canonicalActivePrivacy(), missing_acknowledgements: ["stt"]},
+      {...canonicalActivePrivacy(), privacy_effects: []},
+      {...canonicalActivePrivacy(), state: "degraded_local_blocked"},
+      {...canonicalActivePrivacy(), state: "degraded_local_blocked", missing_acknowledgements: ["reachy"]},
+      {...canonicalActivePrivacy(), state: "degraded_local_blocked", edge_acknowledged: false,
+        missing_acknowledgements: ["stt"]},
+    );
+
+    for (const value of invalid) await expectReadRejected(value);
+  });
+
+  it("validates updated_at without imposing effect chronology", async () => {
+    const oldUpdate = canonicalActivePrivacy();
+    oldUpdate.updated_at = "2020-01-01T00:00:00.000001-05:00";
+    await expect(clientReturning(oldUpdate).read("privacy")).resolves.toEqual(oldUpdate);
+
+    for (const updated_at of [
+      "2026-08-27T09:00:04",
+      "2026-02-30T09:00:04Z",
+      "not-a-time",
+    ]) {
+      await expectReadRejected({...canonicalActivePrivacy(), updated_at});
+    }
+  });
+
+  it("preserves exact PrivacyView object keys and state strings", async () => {
+    await expectReadRejected({...canonicalActivePrivacy(), extra: true});
+    const missing = canonicalActivePrivacy();
+    delete missing.updated_at;
+    await expectReadRejected(missing);
+    await expectReadRejected({...canonicalActivePrivacy(), state: 1});
+  });
+});

