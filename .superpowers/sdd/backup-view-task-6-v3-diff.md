# Incremental owner-backup task 6-v3

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty paths compared with captured turn baseline, clean paths with HEAD, new paths with empty.


## apps/core/src/tuntun_core/bootstrap/owner_read_views.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/core/src/tuntun_core/bootstrap/owner_read_views.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_read_views.py
index 9a29ead..5d7c307 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/core/src/tuntun_core/bootstrap/owner_read_views.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_read_views.py
@@ -1,17 +1,18 @@
 from __future__ import annotations
 
 from typing import Never
 from uuid import UUID
 
 from tuntun_contracts.ports import ClockPort
 from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
+from tuntun_core.adapters.sqlcipher.owner_backup_views import SqlOwnerBackupReader
 from tuntun_core.adapters.sqlcipher.owner_metadata_views import SqlOwnerMetadataReader
 from tuntun_core.api.auth_dtos import PasskeyListView
 from tuntun_core.api.owner_auth import OwnerAuthPorts, OwnerRequestContext
 from tuntun_core.api.owner_reads import OwnerReadPorts
 from tuntun_core.services.auth.owner_passkeys import ProductionOwnerPasskeyAuthService
 from tuntun_core.services.identity.runtime import Task1IdentityKeyBundle
 
 
 def build_owner_read_ports(
     *,
@@ -38,20 +39,27 @@ def build_owner_read_ports(
     ):
         raise TypeError("owner read composition authority is incomplete")
 
     metadata = SqlOwnerMetadataReader(
         household_id=household_id,
         async_uow_factory=async_uow_factory,
         clock=clock,
         keys=keys,
         authority=service,
     )
+    backups = SqlOwnerBackupReader(
+        household_id=household_id,
+        async_uow_factory=async_uow_factory,
+        clock=clock,
+        keys=keys,
+        authority=service,
+    )
 
     async def passkeys(context: OwnerRequestContext) -> PasskeyListView:
         if type(context) is not OwnerRequestContext or (
             context.principal.household_id != household_id
         ):
             raise PermissionError("owner_read_household_mismatch")
         return await service.passkeys(context)
 
     async def unavailable(*args: object) -> Never:
         del args
@@ -63,21 +71,21 @@ def build_owner_read_ports(
         budget_reader=unavailable,
         reachy_reader=unavailable,
         offline_capability_reader=unavailable,
         privacy_reader=unavailable,
         access_config_reader=unavailable,
         passkey_list_reader=passkeys,
         profile_reader=metadata.profile,
         consent_list_reader=unavailable,
         enrollment_reader=metadata.enrollment,
         memory_reader=unavailable,
-        backup_list_reader=unavailable,
+        backup_list_reader=backups.backups,
         profile_list_reader=metadata.profiles,
         memory_list_reader=unavailable,
         approval_list_reader=unavailable,
         owner_search_reader=unavailable,
         search_status_reader=unavailable,
         audit_list_reader=unavailable,
     )
 
 
 __all__ = ("build_owner_read_ports",)

## tests/unit/api/test_owner_read_composition.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/unit/api/test_owner_read_composition.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_read_composition.py
index 03a68d0..585e73e 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/unit/api/test_owner_read_composition.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_read_composition.py
@@ -4,20 +4,21 @@ import importlib
 import importlib.util
 from dataclasses import MISSING, fields
 from datetime import UTC, datetime, timedelta
 from types import SimpleNamespace
 from typing import Any, cast
 from uuid import UUID, uuid4
 
 import pytest
 from tuntun_contracts.policy import AdminSessionPrincipal
 from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
+from tuntun_core.api.lifecycle_dtos import BackupFilter
 from tuntun_core.api.owner_auth import OwnerAuthPorts, OwnerRequestContext
 from tuntun_core.api.owner_reads import OwnerReadPorts
 from tuntun_core.bootstrap import owner_mutations
 from tuntun_core.bootstrap.action_memory import ActionMemoryRuntime
 from tuntun_core.bootstrap.owner_mutations import OwnerProfileMutationRuntime
 from tuntun_core.services.auth.local import LocalAuthenticationService
 from tuntun_core.services.auth.owner_passkeys import ProductionOwnerPasskeyAuthService
 from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
 from tuntun_core.services.identity.runtime import (
     Task1IdentityKeyBundle,
@@ -193,79 +194,97 @@ async def test_owner_read_builder_reuses_exact_sources_and_fails_closed(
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
-    captured: dict[str, object] = {}
+    metadata_captured: dict[str, object] = {}
+    backup_captured: dict[str, object] = {}
+    backup_result = object()
 
     class _Metadata:
         def __init__(self, **dependencies: object) -> None:
-            captured.update(dependencies)
+            metadata_captured.update(dependencies)
 
         async def profile(self, context: OwnerRequestContext, profile_id: UUID) -> object:
             return (context, profile_id)
 
         async def profiles(self, context: OwnerRequestContext, filters: object) -> object:
             return (context, filters)
 
         async def enrollment(self, context: OwnerRequestContext, enrollment_id: UUID) -> object:
             return (context, enrollment_id)
 
+    class _Backups:
+        def __init__(self, **dependencies: object) -> None:
+            backup_captured.update(dependencies)
+
+        async def backups(
+            self,
+            context: OwnerRequestContext,
+            filters: BackupFilter,
+        ) -> object:
+            assert type(filters) is BackupFilter
+            return (context, filters, backup_result)
+
     monkeypatch.setattr(module, "SqlOwnerMetadataReader", _Metadata)
+    monkeypatch.setattr(module, "SqlOwnerBackupReader", _Backups, raising=False)
     reads = module.build_owner_read_ports(
         household_id=household_id,
         async_uow_factory=factory,
         clock=clock,
         keys=keys,
         auth=auth,
     )
 
     assert type(reads) is OwnerReadPorts
-    assert captured == {
+    expected_dependencies = {
         "household_id": household_id,
         "async_uow_factory": factory,
         "clock": clock,
         "keys": keys,
         "authority": service,
     }
+    assert metadata_captured == expected_dependencies
+    assert backup_captured == expected_dependencies
     context = OwnerRequestContext(principal=_principal(household_id))
     await reads.passkeys(context)
     assert passkey_calls == [context]
+    filters = BackupFilter()
+    assert await reads.backups(context, filters) == (context, filters, backup_result)
 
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
         (reads.memory_reader, (context, "memh_v1_abcdefghijklmnop")),
-        (reads.backup_list_reader, (context,)),
         (reads.memory_list_reader, (context, object())),
         (reads.approval_list_reader, (context, object())),
         (reads.owner_search_reader, (context, object())),
         (reads.search_status_reader, (context,)),
         (reads.audit_list_reader, (context, object())),
     )
-    assert len(unsupported_calls) == 15
+    assert len(unsupported_calls) == 14
     for reader, arguments in unsupported_calls:
         with pytest.raises(PermissionError, match="^owner_read_source_unavailable$"):
             await reader(*arguments)
 
 
 @pytest.mark.parametrize(
     "replacement",
     [
         OwnerAuthPorts(login=None, loopback_proofs=None, sessions=None),
         OwnerAuthPorts(

## tests/integration/storage/test_owner_read_runtime.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/integration/storage/test_owner_read_runtime.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_read_runtime.py
index d8cc0b0..1374214 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/integration/storage/test_owner_read_runtime.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_read_runtime.py
@@ -1,26 +1,33 @@
 from __future__ import annotations
 
 import base64
 import json
+from dataclasses import replace
 from datetime import timedelta
 from typing import Any
-from uuid import uuid4
+from uuid import UUID, uuid4
 
 import httpx
 import pytest
+import sqlalchemy as sa
 from cryptography.hazmat.primitives.asymmetric import ec
-from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
+from tuntun_core.adapters.sqlcipher.async_unit_of_work import (
+    AsyncUnitOfWork,
+    AsyncUnitOfWorkFactory,
+)
+from tuntun_core.adapters.sqlcipher.data_lifecycle import SqlManagedBackupCatalog
 from tuntun_core.adapters.sqlcipher.owner_auth_repositories import owner_auth_repository_facades
 from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
 from tuntun_core.api.auth_dtos import PasskeyListView
 from tuntun_core.api.identity_memory_dtos import EnrollmentView
+from tuntun_core.api.lifecycle_dtos import BackupFilter, BackupListView
 from tuntun_core.api.owner_auth import OwnerRequestContext
 from tuntun_core.api.profile_consent_dtos import ProfileFilter, ProfileListView, ProfileView
 from tuntun_core.services.storage_time import utc_storage
 
 from tests.integration.storage import test_production_owner_passkeys as passkey_support
 
 pytestmark = pytest.mark.asyncio
 
 
 async def test_direct_passkey_read_rejects_authority_before_credential_projection() -> None:
@@ -150,20 +157,21 @@ async def test_owner_mutation_runtime_exposes_real_reads_and_http_routes(
         install_lifecycle_external_action_provider,
     )
     from tuntun_core.bootstrap.container import (
         build_task1_identity_container,
         build_task1_sqlcipher_uow_factory,
     )
     from tuntun_core.bootstrap.owner_mutations import build_owner_profile_mutation_runtime
     from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
     from tuntun_core.services.budget.evidence import BudgetEvidenceService
 
+    from tests.integration.data_lifecycle import test_backup_restore as backup_support
     from tests.integration.data_lifecycle.test_export_delete import (
         _CompletingManagedBackupCatalog,
         _insert_lifecycle_subject,
         _profile_export_verifier,
         _profile_export_writer,
         _task1_test_keys,
     )
     from tests.integration.storage import test_owner_profile_mutations as mutation_support
     from tests.security.test_loopback_dpop import _proof
 
@@ -233,21 +241,41 @@ async def test_owner_mutation_runtime_exposes_real_reads_and_http_routes(
                 "face",
                 str(uuid4()),
                 str(consent_id),
                 180,
                 utc_storage(passkey_support._NOW),
                 utc_storage(passkey_support._NOW + timedelta(minutes=10)),
             ),
         )
 
     factory = build_task1_sqlcipher_uow_factory(engine, clock, keys)
+    rollback_events: list[bool] = []
+    observing_rollbacks = False
     try:
+
+        class _ArchiveTrap(_CompletingManagedBackupCatalog):
+            def __init__(self) -> None:
+                self.calls: list[tuple[str, UUID]] = []
+
+            async def delete_all_containing(self, profile_id: UUID) -> Any:
+                self.calls.append(("delete", profile_id))
+                return await super().delete_all_containing(profile_id)
+
+            async def create_verified_post_deletion_once(
+                self,
+                job_id: UUID,
+                profile_id: UUID,
+            ) -> Any:
+                self.calls.append(("create", profile_id))
+                return await super().create_verified_post_deletion_once(job_id, profile_id)
+
+        archive_trap = _ArchiveTrap()
         identity = build_task1_identity_container(
             factory,
             clock,
             keys,
             action_authorities_installed=True,
         )
         actions = build_sqlcipher_action_memory_runtime(
             factory,
             clock,
             keys,
@@ -259,57 +287,170 @@ async def test_owner_mutation_runtime_exposes_real_reads_and_http_routes(
             ),
         )
         provider = build_sqlcipher_lifecycle_external_action_provider(
             factory,
             clock,
             keys,
             receipts=actions.action_receipts,
             action_results=actions.action_results,
             memory_queries=actions.memory_queries,
             subject_revocations=identity.subject_revocation_cascade,
-            backups=_CompletingManagedBackupCatalog(),
+            backups=archive_trap,
             profile_export_verifier=_profile_export_verifier(),
             profile_export_writer=_profile_export_writer(migrated_database.path.parent),
         )
         install_lifecycle_external_action_provider(actions.action_provider_registry, provider)
         runtime = build_owner_profile_mutation_runtime(
             household_id=household_id,
             async_uow_factory=factory,
             clock=clock,
             keys=keys,
             action_memory=actions,
             authentication=identity.identity_services.authentication,
             relying_party=WebAuthnRelyingParty(
                 rp_id=mutation_support._HTTP_RP_ID,
                 origin=mutation_support._HTTP_ORIGIN,
                 rp_name="Tuntun",
             ),
         )
+        backup_store = SqlManagedBackupCatalog(factory, clock=clock.now)
+        expected_backup_states: dict[UUID, str] = {}
+        for index in range(101):
+            backup_id = UUID(int=10_000 + index)
+            command = replace(
+                backup_support._create_command(
+                    migrated_database.path.parent,
+                    backup_id,
+                    "owner-recovery-v1",
+                ),
+                household_id=household_id,
+            )
+            await backup_store.begin_create(command)
+            state = "creating"
+            if index % 2:
+                await backup_store.mark_failed(backup_id, "synthetic-runtime-failure")
+                state = "failed"
+            expected_backup_states[backup_id] = state
+        expected_backup_order = [
+            UUID(int=10_000 + index) for index in range(100, -1, -1)
+        ]
+
         service = runtime.auth.sessions
         assert service is not None
         assert all(
             slot is service
             for slot in (
                 runtime.auth.login,
                 runtime.auth.loopback_proofs,
                 runtime.auth.step_up,
                 runtime.auth.credentials,
             )
         )
         metadata = runtime.reads.profile_reader.__self__
         assert runtime.reads.profile_list_reader.__self__ is metadata
         assert runtime.reads.enrollment_reader.__self__ is metadata
         assert metadata._household_id == household_id
         assert metadata._factory is factory
         assert metadata._clock is clock
         assert metadata._keys is keys
         assert metadata._authority is service
+        backups = runtime.reads.backup_list_reader.__self__
+        assert runtime.reads.backups.__self__ is runtime.reads
+        assert backups._household_id == household_id
+        assert backups._factory is factory
+        assert backups._clock is clock
+        assert backups._authority is service
+
+        authority_uows: list[object] = []
+        authority_contexts: list[OwnerRequestContext] = []
+        original_require_current_in_uow = service.require_current_in_uow
+
+        async def require_current_in_uow(
+            uow: object,
+            supplied_context: OwnerRequestContext,
+            now: Any,
+        ) -> OwnerRequestContext:
+            authority_uows.append(uow)
+            authority_contexts.append(supplied_context)
+            return await original_require_current_in_uow(uow, supplied_context, now)
+
+        service.require_current_in_uow = require_current_in_uow
+
+        def record_rollback(connection: Any) -> None:
+            del connection
+            rollback_events.append(True)
+
+        sa.event.listen(engine, "rollback", record_rollback)
+        observing_rollbacks = True
+
+        before_rollbacks = len(rollback_events)
+        backup_first = await runtime.reads.backups(context, BackupFilter())
+        assert type(backup_first) is BackupListView
+        assert len(backup_first.items) == 100
+        assert backup_first.next_cursor is not None
+        assert len(rollback_events) == before_rollbacks + 1
+
+        before_rollbacks = len(rollback_events)
+        backup_second = await runtime.reads.backups(
+            context,
+            BackupFilter(cursor=backup_first.next_cursor),
+        )
+        assert len(backup_second.items) == 1
+        assert backup_second.next_cursor is None
+        assert len(rollback_events) == before_rollbacks + 1
+        direct_items = backup_first.items + backup_second.items
+        direct_ids = [
+            backups._tokens.open_handle(context, item.backup_handle)
+            for item in direct_items
+        ]
+        direct_id_states = {
+            backups._tokens.open_handle(context, item.backup_handle): item.state
+            for item in direct_items
+        }
+        assert direct_ids == expected_backup_order
+        assert len(direct_id_states) == len(direct_items) == 101
+        assert direct_id_states == expected_backup_states
+        assert all(item.confirmation_label is None for item in direct_items)
+        assert all(item.size_band is None for item in direct_items)
+        assert all(item.chunk_count_band is None for item in direct_items)
+        assert all(item.manifest_hash_hex is None for item in direct_items)
+        assert len(authority_uows) == 2
+        assert all(type(uow) is AsyncUnitOfWork for uow in authority_uows)
+        assert archive_trap.calls == []
+
+        with engine.begin() as connection:
+            connection.exec_driver_sql(
+                "UPDATE webauthn_credentials SET credential_version=2 WHERE id=?",
+                (str(passkey_support._uuid(9403)),),
+            )
+        before_rollbacks = len(rollback_events)
+        with pytest.raises(PermissionError):
+            await runtime.reads.backups(context, BackupFilter())
+        assert len(rollback_events) == before_rollbacks + 1
+        with engine.begin() as connection:
+            connection.exec_driver_sql(
+                "UPDATE webauthn_credentials SET credential_version=1 WHERE id=?",
+                (str(passkey_support._uuid(9403)),),
+            )
+            connection.exec_driver_sql(
+                "UPDATE admin_sessions SET session_version=2 WHERE id=?",
+                (str(principal.admin_session_id),),
+            )
+        before_rollbacks = len(rollback_events)
+        with pytest.raises(PermissionError):
+            await runtime.reads.backups(context, BackupFilter())
+        assert len(rollback_events) == before_rollbacks + 1
+        with engine.begin() as connection:
+            connection.exec_driver_sql(
+                "UPDATE admin_sessions SET session_version=1 WHERE id=?",
+                (str(principal.admin_session_id),),
+            )
 
         passkey_result = await runtime.reads.passkeys(context)
         profile_result = await runtime.reads.profile(context, profile_id)
         enrollment_result = await runtime.reads.enrollment(context, enrollment_id)
         profile_list_result = await runtime.reads.profiles(context, ProfileFilter())
         assert type(passkey_result) is PasskeyListView
         assert type(profile_result) is ProfileView
         assert type(enrollment_result) is EnrollmentView
         assert type(profile_list_result) is ProfileListView
         assert profile_result.display_label == profile_label
@@ -322,28 +463,27 @@ async def test_owner_mutation_runtime_exposes_real_reads_and_http_routes(
         unsupported_calls = (
             (runtime.reads.overview_reader, (context,)),
             (runtime.reads.provider_list_reader, (context,)),
             (runtime.reads.budget_reader, (context,)),
             (runtime.reads.reachy_reader, (context,)),
             (runtime.reads.offline_capability_reader, (context,)),
             (runtime.reads.privacy_reader, (context,)),
             (runtime.reads.access_config_reader, (context,)),
             (runtime.reads.consent_list_reader, (context, profile_id)),
             (runtime.reads.memory_reader, (context, "memh_v1_abcdefghijklmnop")),
-            (runtime.reads.backup_list_reader, (context,)),
             (runtime.reads.memory_list_reader, (context, object())),
             (runtime.reads.approval_list_reader, (context, object())),
             (runtime.reads.owner_search_reader, (context, object())),
             (runtime.reads.search_status_reader, (context,)),
             (runtime.reads.audit_list_reader, (context, object())),
         )
-        assert len(unsupported_calls) == 15
+        assert len(unsupported_calls) == 14
         for reader, arguments in unsupported_calls:
             with pytest.raises(PermissionError, match="^owner_read_source_unavailable$"):
                 await reader(*arguments)
 
         app = create_owner_app(
             OwnerAppDependencies(
                 boundary=OwnerApiBoundaryConfig(
                     access_mode="loopback",
                     allowed_host="127.0.0.1:8787",
                     allowed_origin=mutation_support._HTTP_ORIGIN,
@@ -428,20 +568,56 @@ async def test_owner_mutation_runtime_exposes_real_reads_and_http_routes(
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
+            backup_response_first = await signed("/api/v1/backups")
+            assert backup_response_first.status_code == 200, backup_response_first.text
+            assert backup_response_first.headers["cache-control"] == "no-store"
+            backup_body_first = backup_response_first.json()
+            assert len(backup_body_first["items"]) == 100
+            assert backup_body_first["next_cursor"] is not None
+            assert len(rollback_events) == before_rollbacks + 1
+
+            before_rollbacks = len(rollback_events)
+            backup_response_second = await signed(
+                f"/api/v1/backups?cursor={backup_body_first['next_cursor']}"
+            )
+            assert backup_response_second.status_code == 200, backup_response_second.text
+            assert backup_response_second.headers["cache-control"] == "no-store"
+            backup_body_second = backup_response_second.json()
+            assert len(backup_body_second["items"]) == 1
+            assert backup_body_second["next_cursor"] is None
+            assert len(rollback_events) == before_rollbacks + 1
+            http_items = backup_body_first["items"] + backup_body_second["items"]
+            http_context = authority_contexts[-1]
+            http_id_states: dict[UUID, str] = {}
+            http_ids: list[UUID] = []
+            for item in http_items:
+                handle, state = item["backup_handle"], item["state"]
+                assert type(handle) is str
+                assert type(state) is str
+                backup_id = backups._tokens.open_handle(http_context, handle)
+                assert backup_id not in http_id_states
+                http_ids.append(backup_id)
+                http_id_states[backup_id] = state
+            assert http_ids == expected_backup_order
+            assert len(http_id_states) == len(http_items) == 101
+            assert http_id_states == expected_backup_states
+            assert archive_trap.calls == []
+
             unavailable = await signed("/api/v1/overview")
             assert unavailable.status_code == 503
             assert unavailable.headers["cache-control"] == "no-store"
             assert unavailable.json() == {"detail": {"code": "owner_read_unavailable"}}
 
             original_revalidate = service.require_current_loopback_principal
             final_checks = 0
 
             async def revoke_before_publication(current: Any) -> Any:
                 nonlocal final_checks
@@ -449,19 +625,26 @@ async def test_owner_mutation_runtime_exposes_real_reads_and_http_routes(
                 if final_checks == 2:
                     with engine.begin() as connection:
                         connection.exec_driver_sql(
                             "UPDATE current_owner_authority SET owner_generation=2 "
                             "WHERE household_id=?",
                             (str(household_id),),
                         )
                 return await original_revalidate(current)
 
             service.require_current_loopback_principal = revoke_before_publication
-            rejected = await signed(f"/api/v1/profiles/{profile_id}")
+            before_rollbacks = len(rollback_events)
+            rejected = await signed("/api/v1/backups")
             assert rejected.status_code == 401
             assert rejected.headers["cache-control"] == "no-store"
             assert final_checks == 2
+            assert len(rollback_events) > before_rollbacks
 
+        before_rollbacks = len(rollback_events)
         with pytest.raises(PermissionError):
-            await runtime.reads.profile(context, profile_id)
+            await runtime.reads.backups(context, BackupFilter())
+        assert len(rollback_events) == before_rollbacks + 1
+        assert archive_trap.calls == []
     finally:
+        if observing_rollbacks:
+            sa.event.remove(engine, "rollback", record_rollback)
         await factory.aclose()
