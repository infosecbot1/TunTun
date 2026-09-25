# owner-memory-readers incremental review task-5-v2

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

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
