# child-memory-approved-path incremental review wiring-oracle-v1

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## tests/integration/identity/test_production_container_wiring.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/identity/test_production_container_wiring.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/identity/test_production_container_wiring.py
index e0c45db..4765cd7 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/identity/test_production_container_wiring.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/identity/test_production_container_wiring.py
@@ -45,20 +45,21 @@ from tuntun_core.bootstrap.timers import (
 from tuntun_core.config.paths import ApplicationPaths
 from tuntun_core.domain.profile import RequestEnrollment
 from tuntun_core.offline.actions import (
     OfflineActionRouter,
     OfflineTurnRequestContextFactory,
     SqlLiveConsentChallengeSource,
 )
 from tuntun_core.offline.local_asr import LocalAsrRecognizer
 from tuntun_core.services.actions.evidence import ActionSourceEvidenceService
 from tuntun_core.services.actions.provider_registry import ActionProviderRegistry
+from tuntun_core.services.actions.providers.memory import MemoryLocalActionProvider
 from tuntun_core.services.actions.providers.timer import TimerLocalActionProvider
 from tuntun_core.services.auth.local import ActionAuthoritySubjectRevocationHandler
 from tuntun_core.services.auth.local_presence import LocalPresenceService
 from tuntun_core.services.budget.catalog import FxRecord, PriceCatalog, PriceRecord
 from tuntun_core.services.budget.evidence import BudgetEvidenceService
 from tuntun_core.services.data_lifecycle.backup import BackupExternalActionProvider, BackupService
 from tuntun_core.services.data_lifecycle.export import (
     ActionResult,
     LifecycleExternalActionProvider,
 )
@@ -115,27 +116,31 @@ from tests.integration.storage.test_migrations import (
     _valid_reservation,
 )
 
 PROJECT_ROOT = Path(__file__).parents[3]
 PRODUCTION_ACTION_PROVIDER_NAMES = frozenset(
     {
         "backup.create",
         "backup.recovery_key.create",
         "backup.restore",
         "backup.verify",
+        "memory.approve",
+        "memory.edit_approve",
         "memory.export",
+        "memory.reject",
         "profile.delete",
         "profile.export",
         "timer.cancel",
         "timer.create",
     }
 )
+MEMORY_ACTION_NAMES = frozenset({"memory.approve", "memory.edit_approve", "memory.reject"})
 BACKUP_ACTION_NAMES = frozenset(
     {
         "backup.create",
         "backup.recovery_key.create",
         "backup.restore",
         "backup.verify",
     }
 )
 LIFECYCLE_ACTION_NAMES = frozenset({"memory.export", "profile.delete", "profile.export"})
 
@@ -1202,20 +1207,25 @@ async def test_production_container_exposes_action_memory_runtime_and_facades(
             is production.task1_identity.identity_services.consents
         )
         assert (
             production.action_memory.memory_proposals._child_memory_consents
             is production.task1_identity.identity_services.consents
         )
         assert (
             production.action_memory.memory_proposals._child_authority_commitments._commitments.key_id
             == keys.action_parameters.key_id
         )
+        for action_name in MEMORY_ACTION_NAMES:
+            provider = production.action_memory.action_provider_registry.get(action_name).provider
+            assert type(provider) is MemoryLocalActionProvider
+            assert provider._decisions is production.action_memory.memory_proposals
+            assert provider._receipts is production.action_memory.action_receipts
         for action_name in LIFECYCLE_ACTION_NAMES:
             provider = production.action_memory.action_provider_registry.get(action_name).provider
             assert type(provider) is LifecycleExternalActionProvider
             assert not hasattr(provider._memory_exports, "_action_results")
             assert not hasattr(provider._profile_exports, "_action_results")
             assert startup_lifecycle._profile_deletions is provider.profile_deletions
         for action_name in BACKUP_ACTION_NAMES:
             provider = production.action_memory.action_provider_registry.get(action_name).provider
             assert type(provider) is BackupExternalActionProvider
         async with async_uow_factory() as uow:
