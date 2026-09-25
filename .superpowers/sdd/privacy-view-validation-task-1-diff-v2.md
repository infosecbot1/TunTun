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
