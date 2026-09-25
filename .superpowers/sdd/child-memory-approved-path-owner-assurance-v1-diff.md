# child-memory-approved-path incremental review owner-assurance-v1

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/core/src/tuntun_core/services/auth/owner_passkeys.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/src/tuntun_core/services/auth/owner_passkeys.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/auth/owner_passkeys.py
index 917b186..9ea3b47 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/src/tuntun_core/services/auth/owner_passkeys.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/auth/owner_passkeys.py
@@ -54,20 +54,21 @@ from tuntun_core.services.auth.local import LocalAuthenticationService
 from tuntun_core.services.auth.persistence import (
     WebAuthnChallengeRecord,
     WebAuthnCredentialRecord,
 )
 from tuntun_core.services.auth.webauthn import (
     StoredWebAuthnCredential,
     WebAuthnCeremonyRejected,
     WebAuthnCeremonyVerifier,
     WebAuthnRelyingParty,
 )
+from tuntun_core.services.policy.assurance import assurance_satisfies
 from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
 from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol
 
 _CEREMONY_SECONDS = 120
 _LOOPBACK_IDLE_SECONDS = 15 * 60
 _LOOPBACK_ABSOLUTE_SECONDS = 8 * 60 * 60
 _TOKEN_BYTES = 48
 _NONCE_BYTES = 48
 _USER_HANDLE_BYTES = 32
 _MAX_PASSKEYS_PER_SUBJECT = 32
@@ -93,20 +94,26 @@ class _UowFactory(Protocol):
 
 
 @dataclass(frozen=True, slots=True)
 class _CurrentOwner:
     household_id: UUID
     subject_id: UUID
     owner_generation: int
     profile_version: int
 
 
+@dataclass(frozen=True, slots=True)
+class _PreparedActionAuthority:
+    binding: ActionBinding
+    required_assurance: AssuranceLevel
+
+
 @dataclass(frozen=True, slots=True)
 class _CredentialStepUpGrant:
     grant_id: UUID
     household_id: UUID
     subject_id: UUID
     binding: ActionBinding
     binding_hmac_key_id: str
     binding_hmac: bytes
     assurance: str
     assurance_source: str
@@ -402,28 +409,30 @@ class ProductionOwnerPasskeyAuthService:
             await uow.admin_sessions.require_principal_in_uow(context.principal, now)
             try:
                 prepared = await uow.prepared_mutations.require_for_session(
                     request.prepared_mutation_id,
                     context.principal.admin_session_id,
                     request.idempotency_key,
                     now=now,
                 )
             except (KeyError, PermissionError) as error:
                 raise PermissionError("webauthn_step_up_binding_mismatch") from error
-            binding = await uow.run_sync(
-                lambda tx: _binding_for_prepared(
+            authority = await uow.run_sync(
+                lambda tx: _authority_for_prepared(
                     tx,
                     prepared.id,
                     context,
                     request.idempotency_key,
                 )
             )
+            _require_prepared_assurance(authority, AssuranceLevel.PASSKEY_VERIFIED)
+            binding = authority.binding
             credentials = await uow.webauthn_credentials.list_active_for_subject_in_uow(
                 context.principal.household_id,
                 context.principal.subject_id,
                 now=now,
             )
             await uow.rollback()
         if not credentials:
             raise PermissionError("webauthn_credential_not_active")
         credential_ids = tuple(credential.credential_id_bytes for credential in credentials)
         challenge = secrets.token_bytes(32)
@@ -593,28 +602,30 @@ class ProductionOwnerPasskeyAuthService:
                 prepared = await uow.prepared_mutations.require_for_session(
                     request.prepared_mutation_id,
                     context.principal.admin_session_id,
                     request.idempotency_key,
                     now=now,
                 )
             except KeyError as error:
                 raise PermissionError("prepared_mutation_required") from error
             if prepared.state != "open":
                 raise PermissionError("prepared_mutation_required")
-            binding = await uow.run_sync(
-                lambda tx: _binding_for_prepared(
+            authority = await uow.run_sync(
+                lambda tx: _authority_for_prepared(
                     tx,
                     request.prepared_mutation_id,
                     context,
                     request.idempotency_key,
                 )
             )
+            _require_prepared_assurance(authority, AssuranceLevel.CONFIRMED)
+            binding = authority.binding
             await uow.rollback()
         challenge = await self._local_authentication.start(
             AuthenticationRequest(
                 subject_id=context.principal.subject_id,
                 binding=binding,
                 requested_assurance=AssuranceLevel.CONFIRMED,
             )
         )
         grant = await self._local_authentication.verify_owner_prepared_action(
             AuthenticationResponse(
@@ -645,28 +656,30 @@ class ProductionOwnerPasskeyAuthService:
                 prepared = await uow.prepared_mutations.require_for_session(
                     request.prepared_mutation_id,
                     context.principal.admin_session_id,
                     request.idempotency_key,
                     now=now,
                 )
             except KeyError as error:
                 raise PermissionError("prepared_mutation_required") from error
             if prepared.state != "open":
                 raise PermissionError("prepared_mutation_required")
-            binding = await uow.run_sync(
-                lambda tx: _binding_for_prepared(
+            authority = await uow.run_sync(
+                lambda tx: _authority_for_prepared(
                     tx,
                     request.prepared_mutation_id,
                     context,
                     request.idempotency_key,
                 )
             )
+            _require_prepared_assurance(authority, AssuranceLevel.PIN_VERIFIED)
+            binding = authority.binding
             await uow.rollback()
         challenge = await self._local_authentication.start(
             AuthenticationRequest(
                 subject_id=context.principal.subject_id,
                 binding=binding,
                 requested_assurance=AssuranceLevel.PIN_VERIFIED,
             )
         )
         grant = await self._local_authentication.verify_owner_prepared_action(
             AuthenticationResponse(
@@ -1982,68 +1995,82 @@ def _require_credential_grant_binding(
         or binding.household_id != context.principal.household_id
         or binding.subject_id != context.principal.subject_id
         or binding.idempotency_key != idempotency_key
         or binding.action_name != action_name
         or binding.resource_type != "credential"
         or not resource_matches
     ):
         raise PermissionError("auth_grant_binding_mismatch")
 
 
-def _binding_for_prepared(
+def _require_prepared_assurance(
+    authority: _PreparedActionAuthority,
+    requested: AssuranceLevel,
+) -> None:
+    if not assurance_satisfies(requested, authority.required_assurance):
+        raise PermissionError(f"{authority.required_assurance.value}_assurance_required")
+
+
+def _authority_for_prepared(
     tx: UnitOfWorkProtocol,
     prepared_mutation_id: UUID | None,
     context: OwnerRequestContext,
     idempotency_key: UUID,
-) -> ActionBinding:
+) -> _PreparedActionAuthority:
     if prepared_mutation_id is None:
         raise PermissionError("prepared_mutation_required")
     row = (
         tx.exec_driver_sql(
             "SELECT proposal.id AS proposal_id,proposal.household_id,proposal.subject_id,"
             "proposal.session_id,proposal.turn_id,proposal.action_name,proposal.resource_type,"
             "proposal.resource_id,proposal.parameter_commitment_key_id,"
-            "proposal.parameter_commitment_hmac,proposal.policy_version,proposal.idempotency_key "
+            "proposal.parameter_commitment_hmac,proposal.policy_version,proposal.idempotency_key,"
+            "proposal.required_assurance "
             "FROM prepared_mutations AS prepared "
             "JOIN action_proposals AS proposal ON proposal.id=prepared.proposal_id "
             "WHERE prepared.id=? AND prepared.admin_session_id=? AND prepared.idempotency_key=? "
             "AND prepared.state='open'",
             (
                 str(prepared_mutation_id),
                 str(context.principal.admin_session_id),
                 str(idempotency_key),
             ),
         )
         .mappings()
         .one_or_none()
     )
     if row is None:
         raise PermissionError("prepared_mutation_required")
-    return ActionBinding(
+    try:
+        required_assurance = AssuranceLevel(row["required_assurance"])
+    except (TypeError, ValueError) as error:
+        raise PermissionError("prepared_action_assurance_invalid") from error
+    binding = ActionBinding(
         household_id=UUID(str(row["household_id"])),
         proposal_id=UUID(str(row["proposal_id"])),
         turn_id=UUID(str(row["turn_id"])),
         idempotency_key=UUID(str(row["idempotency_key"])),
         action_name=str(row["action_name"]),
         resource_type=str(row["resource_type"]),
         resource_id=None if row["resource_id"] is None else UUID(str(row["resource_id"])),
         parameter_commitment=Commitment(
             algorithm="HMAC-SHA-256",
             key_id=str(row["parameter_commitment_key_id"]),
             value_b64=base64.b64encode(cast(bytes, row["parameter_commitment_hmac"])).decode(
                 "ascii"
             ),
         ),
         policy_version=str(row["policy_version"]),
         session_id=UUID(str(row["session_id"])),
         subject_id=None if row["subject_id"] is None else UUID(str(row["subject_id"])),
     )
+    return _PreparedActionAuthority(binding=binding, required_assurance=required_assurance)
 
 
 def _insert_passkey_grant(
     tx: UnitOfWorkProtocol,
     *,
     challenge_id: UUID,
     grant_id: UUID,
     household_id: UUID,
     subject_id: UUID,
     binding: ActionBinding,

## tests/integration/storage/test_production_owner_passkeys.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/storage/test_production_owner_passkeys.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_production_owner_passkeys.py
index d01ff28..034d05a 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/storage/test_production_owner_passkeys.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_production_owner_passkeys.py
@@ -910,20 +910,21 @@ class _RegistrationVerificationClockAdvance:
         return getattr(self._delegate, name)
 
 
 def _seed_prepared_action(
     engine: sa.Engine,
     principal: AdminSessionPrincipal,
     binding: ActionBinding,
     *,
     prepared_mutation_id: UUID,
     admin_session_proposal: bool = False,
+    required_assurance: AssuranceLevel = AssuranceLevel.PASSKEY_VERIFIED,
 ) -> None:
     now_text = utc_storage(_NOW)
     expires_text = utc_storage(_NOW + timedelta(seconds=120))
     with engine.begin() as connection:
         connection.exec_driver_sql(
             "INSERT INTO devices "
             "(id,household_id,kind,certificate_fingerprint,signing_public_key,"
             "signing_key_id,last_sequence,paired_at,revoked_at) "
             "VALUES (?,?,?,?,?,?,0,?,NULL)",
             (
@@ -1001,21 +1002,21 @@ def _seed_prepared_action(
                 binding.parameter_commitment.key_id,
                 base64.b64decode(binding.parameter_commitment.value_b64),
                 "test-draft-commitment",
                 b"d" * 32,
                 str(_uuid(9465)),
                 "test-provenance-commitment",
                 b"v" * 32,
                 0,
                 str(binding.idempotency_key),
                 binding.policy_version,
-                AssuranceLevel.PASSKEY_VERIFIED.value,
+                required_assurance.value,
                 "pending",
                 now_text,
                 expires_text,
                 str(principal.admin_session_id) if admin_session_proposal else None,
             ),
         )
         connection.exec_driver_sql(
             "INSERT INTO prepared_mutations "
             "(id,admin_session_id,proposal_id,idempotency_key,owner_generation,"
             "profile_version,session_version,access_mode,lan_origin_generation,"
@@ -2816,20 +2817,21 @@ async def test_owner_pin_step_up_uses_current_action_binding_and_memory_hard_pin
     binding = _prepared_action_binding(
         principal,
         session_id=_uuid(9602),
         idempotency_key=_uuid(9603),
     )
     _seed_prepared_action(
         migrated_database.engine,
         principal,
         binding,
         prepared_mutation_id=prepared_mutation_id,
+        required_assurance=AssuranceLevel.PIN_VERIFIED,
     )
     factory = AsyncUnitOfWorkFactory(
         migrated_database.engine,
         owner_auth_repository_facades(),
     )
     local_auth = _local_auth(factory)
     await LocalCredentialBootstrapService(local_auth).provision_credential(
         household_id=household_id,
         subject_id=subject_id,
         factor="pin",
@@ -2881,20 +2883,21 @@ async def owner_prepared_issuance(
         principal,
         session_id=principal.admin_session_id if admin_session_proposal else _uuid(9692),
         idempotency_key=_uuid(9693),
     )
     _seed_prepared_action(
         migrated_database.engine,
         principal,
         binding,
         prepared_mutation_id=prepared_id,
         admin_session_proposal=admin_session_proposal,
+        required_assurance=AssuranceLevel.CONFIRMED,
     )
     factory = AsyncUnitOfWorkFactory(migrated_database.engine, owner_auth_repository_facades())
     clock = _MutableClock()
     local_auth = _local_auth(factory, clock)
     try:
         await LocalCredentialBootstrapService(local_auth).provision_credential(
             household_id=household_id,
             subject_id=subject_id,
             factor="pin",
             capability="owner_admin",
@@ -2934,20 +2937,66 @@ async def _issue_owner_prepared_step_up(
 def _owner_local_auth_counts(engine: sa.Engine) -> tuple[int, int]:
     with engine.connect() as connection:
         return (
             connection.exec_driver_sql("SELECT COUNT(*) FROM authentication_grants").scalar_one(),
             connection.exec_driver_sql(
                 "SELECT COUNT(*) FROM authentication_challenges"
             ).scalar_one(),
         )
 
 
+@pytest.mark.parametrize(
+    ("factor", "required"),
+    [
+        ("confirmation", AssuranceLevel.PASSKEY_VERIFIED),
+        ("pin", AssuranceLevel.PASSKEY_VERIFIED),
+        ("confirmation", AssuranceLevel.PIN_VERIFIED),
+        ("passkey", AssuranceLevel.RECOVERY_VERIFIED),
+    ],
+)
+async def test_owner_prepared_issuance_rejects_factor_below_stored_floor(
+    migrated_database: Any,
+    owner_prepared_issuance: tuple[Any, ...],
+    factor: str,
+    required: AssuranceLevel,
+) -> None:
+    factory, clock, auth, principal, prepared_id, binding = owner_prepared_issuance
+    with migrated_database.engine.begin() as connection:
+        connection.exec_driver_sql(
+            "UPDATE action_proposals SET required_assurance=? WHERE id=?",
+            (required.value, str(binding.proposal_id)),
+        )
+    before = _owner_local_auth_counts(migrated_database.engine)
+    with migrated_database.engine.connect() as connection:
+        webauthn_before = connection.exec_driver_sql(
+            "SELECT COUNT(*) FROM webauthn_challenges"
+        ).scalar_one()
+    service = _owner_service(factory, auth, clock)
+    with pytest.raises(PermissionError, match=f"^{required.value}_assurance_required$"):
+        if factor == "passkey":
+            await service.create_passkey_options(
+                BoundActionRequest(
+                    prepared_mutation_id=prepared_id,
+                    idempotency_key=binding.idempotency_key,
+                ),
+                OwnerRequestContext(principal=principal),
+            )
+        else:
+            await _issue_owner_prepared_step_up(service, factor, principal, prepared_id, binding)
+    assert _owner_local_auth_counts(migrated_database.engine) == before
+    with migrated_database.engine.connect() as connection:
+        assert (
+            connection.exec_driver_sql("SELECT COUNT(*) FROM webauthn_challenges").scalar_one()
+            == webauthn_before
+        )
+
+
 @pytest.mark.parametrize("factor", ["confirmation", "pin"])
 @pytest.mark.parametrize(
     ("created_offset", "expires_offset", "expected_error"),
     [
         (1, 120, "prepared_mutation_not_yet_active"),
         (-120, -1, "prepared_mutation_expired"),
         (-120, 0, "prepared_mutation_expired"),
     ],
     ids=["future", "expired-open", "exact-expiry"],
 )
