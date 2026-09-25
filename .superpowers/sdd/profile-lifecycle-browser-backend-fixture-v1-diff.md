# profile-lifecycle-browser incremental review backend-fixture-v1

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## tests/security/test_export_download_cleanup.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/profile-lifecycle-browser-review-before/tests/security/test_export_download_cleanup.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/security/test_export_download_cleanup.py
index f7db8f6..1225330 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/profile-lifecycle-browser-review-before/tests/security/test_export_download_cleanup.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/security/test_export_download_cleanup.py
@@ -8,20 +8,21 @@ from datetime import timedelta
 from pathlib import Path
 from typing import Protocol
 from uuid import UUID, uuid4
 
 import httpx
 import pytest
 from alembic import command as alembic_command
 from fastapi import FastAPI
 from starlette.types import Message
 from tuntun_contracts.actions import ActionReceipt
+from tuntun_contracts.memory import MemoryAudience
 from tuntun_contracts.policy import AdminSessionPrincipal, AuthContext
 from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
 from tuntun_core.adapters.sqlcipher.data_lifecycle import (
     SqlActionResultRepository,
     SqlOneTimeActionResultStore,
 )
 from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
 from tuntun_core.api.downloads import (
     ActionResultDownloadConsumer,
     DownloadArtifact,
@@ -48,20 +49,21 @@ from tuntun_core.services.storage_time import utc_storage
 from tests.integration.data_lifecycle.test_delete_backup_no_resurrection import (
     _run_delete_crash_boundary,
 )
 from tests.integration.data_lifecycle.test_export_delete import (
     NOW,
     SQLCIPHER_KEY,
     _action_result,
     _auth_with,
     _binding,
     _Clock,
+    _insert_child_lifecycle_memory_fixture_sql,
     _lifecycle_config,
     _LifecycleDatabase,
     _MutableClock,
     _private_path,
     _profile_delete_command_for,
     _receipt_for_result,
     _result_auth,
     _seed_deleted_profile_memory,
     _seed_deletion_inventory,
     _sql_profile_deletion_service,
@@ -586,24 +588,26 @@ async def test_profile_export_token_for_deleted_target_is_terminalized_by_profil
     household_id = uuid4()
     owner_id = uuid4()
     child_id = uuid4()
     _seed_deletion_inventory(
         lifecycle_database,
         household_id=household_id,
         profile_id=child_id,
         actor_id=owner_id,
         profile_class="k2",
     )
-    await _seed_deleted_profile_memory(
+    # Historical pre-action-boundary child row; cleanup must still handle it.
+    _insert_child_lifecycle_memory_fixture_sql(
         lifecycle_database,
         household_id=household_id,
-        profile_id=child_id,
+        subject_id=child_id,
+        audience=MemoryAudience.SUBJECT_PRIVATE,
     )
     deleted_api_result, deleted_api_receipt, deleted_api_auth = _result_with_receipt(
         household_id=household_id,
         subject_id=owner_id,
         profile_id=child_id,
         document={"profile": "deleted-child-api-export"},
     )
     deleted_direct_result, deleted_direct_receipt, deleted_direct_auth = _result_with_receipt(
         household_id=household_id,
         subject_id=owner_id,
@@ -684,24 +688,26 @@ async def test_profile_export_stream_rechecks_deleted_child_target_after_consump
     household_id = uuid4()
     owner_id = uuid4()
     child_id = uuid4()
     _seed_deletion_inventory(
         lifecycle_database,
         household_id=household_id,
         profile_id=child_id,
         actor_id=owner_id,
         profile_class="k2",
     )
-    await _seed_deleted_profile_memory(
+    # Historical pre-action-boundary child row; cleanup must still handle it.
+    _insert_child_lifecycle_memory_fixture_sql(
         lifecycle_database,
         household_id=household_id,
-        profile_id=child_id,
+        subject_id=child_id,
+        audience=MemoryAudience.SUBJECT_PRIVATE,
     )
     result, receipt, auth = _result_with_receipt(
         household_id=household_id,
         subject_id=owner_id,
         profile_id=child_id,
         document={"profile": "first-chunk-and-second-chunk"},
     )
     factory = AsyncUnitOfWorkFactory(lifecycle_database.engine)
     store = SqlOneTimeActionResultStore(factory, clock=clock)
     try:
@@ -761,24 +767,26 @@ async def test_production_action_result_download_consumer_rechecks_deleted_child
     household_id = uuid4()
     owner_id = uuid4()
     child_id = uuid4()
     _seed_deletion_inventory(
         lifecycle_database,
         household_id=household_id,
         profile_id=child_id,
         actor_id=owner_id,
         profile_class="k2",
     )
-    await _seed_deleted_profile_memory(
+    # Historical pre-action-boundary child row; cleanup must still handle it.
+    _insert_child_lifecycle_memory_fixture_sql(
         lifecycle_database,
         household_id=household_id,
-        profile_id=child_id,
+        subject_id=child_id,
+        audience=MemoryAudience.SUBJECT_PRIVATE,
     )
     result, receipt, auth = _result_with_receipt(
         household_id=household_id,
         subject_id=owner_id,
         profile_id=child_id,
         document={"profile": "production-consumer-first-and-second"},
     )
     factory = AsyncUnitOfWorkFactory(lifecycle_database.engine)
     store = SqlOneTimeActionResultStore(factory, clock=clock)
     chunker = _GatedPayloadChunker(len(b'{"profile":"production'))
@@ -860,24 +868,26 @@ async def test_startup_reconciliation_terminalizes_deleted_target_export_after_t
     household_id = uuid4()
     owner_id = uuid4()
     child_id = uuid4()
     _seed_deletion_inventory(
         lifecycle_database,
         household_id=household_id,
         profile_id=child_id,
         actor_id=owner_id,
         profile_class="k2",
     )
-    await _seed_deleted_profile_memory(
+    # Historical pre-action-boundary child row; cleanup must still handle it.
+    _insert_child_lifecycle_memory_fixture_sql(
         lifecycle_database,
         household_id=household_id,
-        profile_id=child_id,
+        subject_id=child_id,
+        audience=MemoryAudience.SUBJECT_PRIVATE,
     )
     result, receipt, auth = _result_with_receipt(
         household_id=household_id,
         subject_id=owner_id,
         profile_id=child_id,
         document={"profile": "crashed-deleted-child-export"},
     )
     factory = AsyncUnitOfWorkFactory(lifecycle_database.engine)
     store = SqlOneTimeActionResultStore(factory, clock=clock)
     try:
@@ -1281,25 +1291,27 @@ async def test_memory_export_token_for_deleted_child_target_is_terminalized_by_p
     household_id = uuid4()
     owner_id = uuid4()
     child_id = uuid4()
     _seed_deletion_inventory(
         lifecycle_database,
         household_id=household_id,
         profile_id=child_id,
         actor_id=owner_id,
         profile_class="k2",
     )
-    child_memory_id = await _seed_deleted_profile_memory(
+    # Historical pre-action-boundary child row; cleanup must still handle it.
+    child_memory_id = _insert_child_lifecycle_memory_fixture_sql(
         lifecycle_database,
         household_id=household_id,
-        profile_id=child_id,
-    )
+        subject_id=child_id,
+        audience=MemoryAudience.SUBJECT_PRIVATE,
+    ).memory_id
     owner_memory_id = await _seed_deleted_profile_memory(
         lifecycle_database,
         household_id=household_id,
         profile_id=owner_id,
     )
     route_result, route_receipt, route_auth = _memory_result_with_receipt(
         household_id=household_id,
         actor_id=owner_id,
         target_profile_id=child_id,
         memory_id=child_memory_id,
@@ -1423,25 +1435,27 @@ async def test_memory_export_stream_rechecks_deleted_child_target_after_consumpt
     household_id = uuid4()
     owner_id = uuid4()
     child_id = uuid4()
     _seed_deletion_inventory(
         lifecycle_database,
         household_id=household_id,
         profile_id=child_id,
         actor_id=owner_id,
         profile_class="k2",
     )
-    child_memory_id = await _seed_deleted_profile_memory(
+    # Historical pre-action-boundary child row; cleanup must still handle it.
+    child_memory_id = _insert_child_lifecycle_memory_fixture_sql(
         lifecycle_database,
         household_id=household_id,
-        profile_id=child_id,
-    )
+        subject_id=child_id,
+        audience=MemoryAudience.SUBJECT_PRIVATE,
+    ).memory_id
     result, receipt, auth = _memory_result_with_receipt(
         household_id=household_id,
         actor_id=owner_id,
         target_profile_id=child_id,
         memory_id=child_memory_id,
         document={"memory": "first-chunk-and-second-chunk"},
     )
     factory = AsyncUnitOfWorkFactory(lifecycle_database.engine)
     store = SqlOneTimeActionResultStore(factory, clock=clock)
     chunker = _GatedPayloadChunker(len(b'{"memory":"first'))
@@ -1517,25 +1531,27 @@ async def test_startup_reconciliation_cancels_deleted_target_memory_export_after
     household_id = uuid4()
     owner_id = uuid4()
     child_id = uuid4()
     _seed_deletion_inventory(
         lifecycle_database,
         household_id=household_id,
         profile_id=child_id,
         actor_id=owner_id,
         profile_class="k2",
     )
-    child_memory_id = await _seed_deleted_profile_memory(
+    # Historical pre-action-boundary child row; cleanup must still handle it.
+    child_memory_id = _insert_child_lifecycle_memory_fixture_sql(
         lifecycle_database,
         household_id=household_id,
-        profile_id=child_id,
-    )
+        subject_id=child_id,
+        audience=MemoryAudience.SUBJECT_PRIVATE,
+    ).memory_id
     result, receipt, auth = _memory_result_with_receipt(
         household_id=household_id,
         actor_id=owner_id,
         target_profile_id=child_id,
         memory_id=child_memory_id,
         document={"memory": "crashed-deleted-child-memory-export"},
     )
     factory = AsyncUnitOfWorkFactory(lifecycle_database.engine)
     store = SqlOneTimeActionResultStore(factory, clock=clock)
     try:
@@ -1579,25 +1595,27 @@ async def test_memory_export_publish_rejects_mismatched_memory_profile_binding(
     household_id = uuid4()
     owner_id = uuid4()
     child_id = uuid4()
     _seed_deletion_inventory(
         lifecycle_database,
         household_id=household_id,
         profile_id=child_id,
         actor_id=owner_id,
         profile_class="k2",
     )
-    child_memory_id = await _seed_deleted_profile_memory(
+    # Historical pre-action-boundary child row; cleanup must still handle it.
+    child_memory_id = _insert_child_lifecycle_memory_fixture_sql(
         lifecycle_database,
         household_id=household_id,
-        profile_id=child_id,
-    )
+        subject_id=child_id,
+        audience=MemoryAudience.SUBJECT_PRIVATE,
+    ).memory_id
     result, _receipt, _auth = _memory_result_with_receipt(
         household_id=household_id,
         actor_id=owner_id,
         target_profile_id=child_id,
         memory_id=child_memory_id,
         profile_id=owner_id,
         document={"memory": "mismatched-memory-profile-binding"},
     )
     factory = AsyncUnitOfWorkFactory(lifecycle_database.engine)
     store = SqlOneTimeActionResultStore(factory, clock=clock)
