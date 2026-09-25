# Installed disclosure incremental review package

Two-line incremental repair only; beforecopy is exact turn baseline, preserving
previous dirty work. HEAD/index unchanged. Full regression is Task2 integration
being verified separately; adjacent151 passes, statics pass.

diff --git a/.superpowers/sdd/installed-ptt-disclosure-production-before.py b/apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py
index 8a87761..6b345cd 100644
--- a/.superpowers/sdd/installed-ptt-disclosure-production-before.py
+++ b/apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py
@@ -33,70 +33,71 @@ from tuntun_core.adapters.poc.local_guest_disclosure import (
 )
 from tuntun_core.adapters.reachy.production_ptt import (
     ReachyLivePttSafetyAuthority,
     ReachyLiveVoiceTurnFactory,
 )
 from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
 from tuntun_core.adapters.sqlcipher.cloud_activation_evidence import (
     SqlCloudActivationEvidenceStore,
 )
 from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
 from tuntun_core.adapters.sqlcipher.local_guest_disclosure import (
     SqlLocalGuestDisclosurePresentationWriter,
 )
 from tuntun_core.bootstrap.container import ProductionContainer
 from tuntun_core.bootstrap.installed_live_cloud import (
     InstalledGuestLiveAdmissionEvidence,
     InstalledGuestLiveAdmissionService,
     InstalledGuestLiveContext,
     InstalledGuestLiveContextResolver,
 )
 from tuntun_core.bootstrap.installed_live_cloud_composer import InstalledLiveCloudComposer
 from tuntun_core.bootstrap.live_cloud_poc import (
     LiveCloudPocDependencies,
     LiveCloudPocInstalledEvidence,
 )
 from tuntun_core.bootstrap.live_voice import SqlGuestVoiceSessions
 from tuntun_core.bootstrap.managed_live_cloud import LiveCloudAdmission
 from tuntun_core.config.secure_paths import absolute_lexical_path, open_owned_directory
 from tuntun_core.resources.live_cloud_bundle import (
     LiveCloudPocResourceBundle,
     load_packaged_live_cloud_poc_resource_bundle,
 )
 from tuntun_core.services.budget.evidence import BudgetEvidenceService
 from tuntun_core.services.context_builder import ContextBuilder
 from tuntun_core.services.identity.runtime import (
+    PrivateCommitmentService,
     SecretProviderTask1IdentityKeyProvider,
     Task1IdentityKeyBundle,
 )
 from tuntun_core.services.personalized_turn_context import (
     PersonalizedTurnContextProvider,
     SessionLanguageRegistry,
 )
 from tuntun_core.services.poc.production_live_attempts import LiveVoicePolicySnapshot
 from tuntun_core.services.providers.fallback import ProductionReasoningTemplateFactory
 from tuntun_core.services.providers.openai_speech_activation_commissioning import (
     OpenAISpeechActivationPolicySnapshot,
     SqlOpenAISpeechActivationPolicyGuard,
     openai_speech_activation_snapshot_uuid,
 )
 from tuntun_core.services.providers.redactor import Redactor
 from tuntun_core.services.providers.tts_activation import (
     CloudRequestBoundSttEvidence,
     CloudRequestBoundTtsEvidence,
     LocalCloudSttActivationEvidenceProbe,
     LocalCloudTtsActivationEvidenceProbe,
     ProductionCloudSttActivationEvidenceVerifier,
     ProductionCloudTtsActivationEvidenceVerifier,
     SttActivationGate,
     TtsActivationGate,
     parse_cloud_stt_activation_evidence,
     parse_cloud_tts_activation_evidence,
 )
 
 _EVIDENCE_UNAVAILABLE = "installed_live_cloud_evidence_unavailable"
 _COMPOSITION_UNAVAILABLE = "installed_live_cloud_composition_unavailable"
 _DATABASE_NAME = "tuntun.db"
 _STT_EVIDENCE_KEY = "provider.openai.cloud_stt.activation.current"
 _TTS_EVIDENCE_KEY = "provider.openai.cloud_tts.activation.current"
 
 
@@ -740,71 +741,71 @@ class _InstalledLiveCloudAssembly:
     async def _admit_before_provider(
         self,
         runtime: object,
     ) -> LiveCloudAdmission:
         try:
             if runtime is not self._runtime or type(runtime) is not _InstalledProviderFreeRuntime:
                 raise PermissionError(_COMPOSITION_UNAVAILABLE)
             access = runtime.access
             container = runtime.container
             session_manager = container.session_manager
             identity = container.task1_identity
             action_memory = container.action_memory
             if session_manager is None or identity is None or action_memory is None:
                 raise RuntimeError(_COMPOSITION_UNAVAILABLE)
             activation = await _read_current_openai_speech_activation(access)
             context_resolver = InstalledGuestLiveContextResolver(access.uow_factory)
 
             def session_factory(context: InstalledGuestLiveContext) -> SqlGuestVoiceSessions:
                 return SqlGuestVoiceSessions(
                     manager=session_manager,
                     uow_factory=access.uow_factory,
                     clock=access.clock,
                     household_id=context.household_id,
                     device_id=context.device_id,
                     context_session_id=context.context_session_id,
                 )
 
             disclosure = LocalGuestDisclosureCollector(
                 PosixLocalGuestDisclosurePrompt(
                     input_fd=sys.stdin.fileno(),
                     output_fd=sys.stdout.fileno(),
                 ),
                 SqlLocalGuestDisclosurePresentationWriter(
                     access.uow_factory,
                     access.clock,
-                    action_memory.action_parameter_commitments,
+                    PrivateCommitmentService(access.task1_keys.audit_payload),
                 ),
             )
             admission = await InstalledGuestLiveAdmissionService(
                 context_resolver=context_resolver,
                 session_factory=session_factory,
                 disclosure_collector=disclosure,
                 guest_cloud_consents=identity.identity_services.guest_cloud_consents,
                 clock=access.clock,
             ).admit()
             if type(admission.evidence) is not InstalledGuestLiveAdmissionEvidence:
                 raise PermissionError(_COMPOSITION_UNAVAILABLE)
             self._activation = activation
             self._admission = admission
             return admission
         except asyncio.CancelledError:
             raise
         except Exception:
             raise PermissionError(_COMPOSITION_UNAVAILABLE) from None
 
     async def _compose_after_admission(
         self,
         runtime: object,
         admission: LiveCloudAdmission,
         ptt_safety_authority: ReachyLivePttSafetyAuthority,
     ) -> ReachyLiveVoiceTurnFactory:
         try:
             if (
                 runtime is not self._runtime
                 or type(runtime) is not _InstalledProviderFreeRuntime
                 or admission is not self._admission
                 or type(admission.evidence) is not InstalledGuestLiveAdmissionEvidence
                 or type(ptt_safety_authority) is not ReachyLivePttSafetyAuthority
                 or self._activation is None
             ):
                 raise PermissionError(_COMPOSITION_UNAVAILABLE)

