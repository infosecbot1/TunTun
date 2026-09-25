# owner-consent-reader incremental review task-2-v1

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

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
index e69de29..76d035d 100644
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
+    expect(() =>
+      requireConsentListView(list({consents: [consent(), consent()]}), profileId),
+    ).toThrow();
+    expect(() =>
+      requireConsentListView(
+        list({
+          consents: Array.from({length: 9}, (_, index) =>
+            consent({purpose: index === 8 ? "face" : [
+              "face",
+              "voice",
+              "personalization",
+              "cloud_stt",
+              "cloud_reasoning",
+              "cloud_tts",
+              "web_search",
+              "child_durable_memory_v1",
+            ][index]}),
+          ),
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
