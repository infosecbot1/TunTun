# Installed Guest/PTT Timer Isolation Production Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans when root releases implementation. Steps use checkbox syntax. This production-plan component is source-only; no implementation is released by this document.

**Goal:** Keep the deliberately tool-free installed Guest/PTT lifetime from claiming or recovering household timers while preserving the ordinary production timer composition.

**Architecture:** Preserve ProductionContainer.build and add one narrow build_guest_ptt entry point. Both call one shared private builder; the Guest entry point supplies no timer player and therefore creates no timer runtime/lifecycle/provider. A leased rollback-only installed existence check precedes all container startup.

**Tech Stack:** Existing Python 3.12, SQLAlchemy/SQLCipher, actual AsyncUnitOfWorkFactory, asyncio, pytest, Ruff and strict mypy. No dependencies change.

## Global constraints and release status

- Adopted specification: docs/superpowers/specs/2026-09-23-installed-ptt-timer-isolation-design.md, read completely.
- Root owns implementation release and every execution. This agent writes only this document.
- No source/test edits, tests, Python, statics, Git actions, providers, network, listeners, installed state, real credentials, capture, Reachy or VPN actions were performed for this plan.
- Ordinary timer state transitions, at-most-once behavior, provider consent, Guest mutation denial and allowed_tools=() stay unchanged.
- There is no public enable_timers/profile flag. Ordinary build cannot select the Guest path by omitting or nulling its required player.
- No household timer delivery or installed acceptance claim follows from this correction.
- The complete regression code is prepared separately in .superpowers/sdd/installed-ptt-timer-isolation-regression-plan.md.
- **Implementation release remains held on the precise persistent native-release seam documented below.** The exact candidate guard handles normal, conflict, read, rollback, cancellation and a once-recoverable native exit failure; it does not adopt an unbounded recovery loop or claim that permanent native-release failure has been solved.

All paths below are relative to /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition.

## Production ownership

Only these source files change:

1. apps/core/src/tuntun_core/bootstrap/container.py: narrow Guest constructor, single shared construction body, conditional creation and registration of the timer pair.
2. apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py: remove unavailable timer sink; use Guest constructor; read actual installed pending-timer existence under the actual held lease before startup; retain and finalize the actual UoW original.

No operational_views.py change is needed: build_production_operational_views already omits its scheduler probe when timer_lifecycle is None. Existing constructor pair checks, readiness assembly and startup/shutdown branches already support both timer members being absent. The default offline stack deliberately remains unavailable when identity/action exist but timer runtime does not; do not weaken _can_build_default_offline_stack or _build_default_offline_stack.

## Task 1: Share construction and isolate the timer capability

**Interfaces:**

- Existing ProductionContainer.build signature and defaults remain byte-for-byte identical.
- New ProductionContainer.build_guest_ptt accepts the existing installed composer inputs minus timer_prompt_player, requires exact ReachyLivePttSafetyAuthority, and exposes no WSS, privacy, search, capability-stage or timer tuning knobs.
- Private _build_shared has the existing build parameters/defaults, except the required timer_prompt_player type is FixedPromptPlayerPort | None.
- Only the Guest constructor passes None. Ordinary build explicitly rejects None before delegation.
- The actual SQLCipher factory, keys, budget evidence, lease, identity/action/provider graph and every existing non-timer lifecycle remain shared.

- [ ] Apply the following complete changed hunks to container.py. Context lines are unchanged source; the existing large construction body is retained once under _build_shared.

    --- a/apps/core/src/tuntun_core/bootstrap/container.py
    +++ b/apps/core/src/tuntun_core/bootstrap/container.py
    @@
     from tuntun_core.adapters.reachy.gateway import ReachyGateway
    +from tuntun_core.adapters.reachy.production_ptt import ReachyLivePttSafetyAuthority
     from tuntun_core.adapters.reachy.sequence_store import PersistentSequenceStore
    @@
             privacy_audit_appender: object | None = None,
         ) -> ProductionContainer:
    +        if timer_prompt_player is None:
    +            raise TypeError("timer_prompt_player_required")
    +        return cls._build_shared(
    +            reachy=reachy,
    +            sqlcipher_uow_factory=sqlcipher_uow_factory,
    +            timer_prompt_player=timer_prompt_player,
    +            task1_identity_key_provider=task1_identity_key_provider,
    +            clock=clock,
    +            price_catalog=price_catalog,
    +            budget_evidence=budget_evidence,
    +            provider_defaults_path=provider_defaults_path,
    +            task1_capability_stage=task1_capability_stage,
    +            task1_search_feature_state=task1_search_feature_state,
    +            reachy_endpoint=reachy_endpoint,
    +            reachy_tls_context=reachy_tls_context,
    +            reachy_device_registry=reachy_device_registry,
    +            reachy_pairing_keys=reachy_pairing_keys,
    +            reachy_duplex_state=reachy_duplex_state,
    +            reachy_handler=reachy_handler,
    +            reachy_time_issuer=reachy_time_issuer,
    +            reachy_serve_factory=reachy_serve_factory,
    +            reachy_client_certificate_verifier=reachy_client_certificate_verifier,
    +            reachy_session_ready_timeout=reachy_session_ready_timeout,
    +            timer_tick_seconds=timer_tick_seconds,
    +            privacy_post_response_enabled=privacy_post_response_enabled,
    +            privacy_process_epoch=privacy_process_epoch,
    +            privacy_component_ports=privacy_component_ports,
    +            privacy_audit_appender=privacy_audit_appender,
    +        )
    +
    +    @classmethod
    +    def build_guest_ptt(
    +        cls,
    +        *,
    +        reachy: ReachyLivePttSafetyAuthority,
    +        sqlcipher_uow_factory: AsyncUnitOfWorkFactory,
    +        task1_identity_key_provider: Task1IdentityKeyProviderPort,
    +        clock: ClockPort,
    +        price_catalog: PriceCatalog,
    +        budget_evidence: BudgetEvidenceService,
    +        provider_defaults_path: Path,
    +    ) -> ProductionContainer:
    +        """Build the tool-free installed Guest/PTT lifetime without a timer owner."""
    +        if type(reachy) is not ReachyLivePttSafetyAuthority:
    +            raise TypeError("production_guest_ptt_safety_authority_required")
    +        return cls._build_shared(
    +            reachy=reachy,
    +            sqlcipher_uow_factory=sqlcipher_uow_factory,
    +            timer_prompt_player=None,
    +            task1_identity_key_provider=task1_identity_key_provider,
    +            clock=clock,
    +            price_catalog=price_catalog,
    +            budget_evidence=budget_evidence,
    +            provider_defaults_path=provider_defaults_path,
    +        )
    +
    +    @classmethod
    +    def _build_shared(
    +        cls,
    +        *,
    +        reachy: Any,
    +        sqlcipher_uow_factory: AsyncUnitOfWorkFactory,
    +        timer_prompt_player: FixedPromptPlayerPort | None,
    +        task1_identity_key_provider: Task1IdentityKeyProviderPort,
    +        clock: ClockPort,
    +        price_catalog: PriceCatalog,
    +        budget_evidence: BudgetEvidenceService,
    +        provider_defaults_path: Path,
    +        task1_capability_stage: CapabilityStagePort | None = None,
    +        task1_search_feature_state: Literal["absent", "present"] = "absent",
    +        reachy_endpoint: Any | None = None,
    +        reachy_tls_context: object | None = None,
    +        reachy_device_registry: Any | None = None,
    +        reachy_pairing_keys: Any | None = None,
    +        reachy_duplex_state: Any | None = None,
    +        reachy_handler: Any | None = None,
    +        reachy_time_issuer: Any | None = None,
    +        reachy_serve_factory: Any | None = None,
    +        reachy_client_certificate_verifier: Any | None = None,
    +        reachy_session_ready_timeout: float = 2.0,
    +        timer_tick_seconds: float = 1.0,
    +        privacy_post_response_enabled: bool = False,
    +        privacy_process_epoch: UUID | None = None,
    +        privacy_component_ports: Mapping[str, object] | None = None,
    +        privacy_audit_appender: object | None = None,
    +    ) -> ProductionContainer:
    +        if timer_prompt_player is None and type(reachy) is not ReachyLivePttSafetyAuthority:
    +            raise TypeError("production_guest_ptt_safety_authority_required")
             application_paths = ApplicationPaths.create()
    @@
    -            timer_runtime = build_sqlcipher_timer_runtime(
    -                sqlcipher_uow_factory,
    -                clock,
    -                task1_keys,
    -            )
    -            timer_lifecycle = TimerRuntimeSupervisor(
    -                timer_runtime,
    -                clock,
    -                timer_prompt_player,
    -                tick_seconds=timer_tick_seconds,
    -            )
    +            timer_runtime: TimerRuntime | None = None
    +            timer_lifecycle: TimerRuntimeSupervisor | None = None
    +            if timer_prompt_player is not None:
    +                timer_runtime = build_sqlcipher_timer_runtime(
    +                    sqlcipher_uow_factory,
    +                    clock,
    +                    task1_keys,
    +                )
    +                timer_lifecycle = TimerRuntimeSupervisor(
    +                    timer_runtime,
    +                    clock,
    +                    timer_prompt_player,
    +                    tick_seconds=timer_tick_seconds,
    +                )
    @@
    -            install_timer_action_provider(
    -                action_memory.action_provider_registry,
    -                timer_runtime,
    -                action_memory.action_receipts,
    -            )
    +            if timer_runtime is not None:
    +                install_timer_action_provider(
    +                    action_memory.action_provider_registry,
    +                    timer_runtime,
    +                    action_memory.action_receipts,
    +                )

**Complete changed behavior:** all remaining references pass the pair directly into the existing constructor and operational views. Household construction receives its original real pair. Guest construction receives None/None, registers no timer provider, appends no timer readiness dependency, starts/stops no timer worker, and produces no successful scheduler probe. It cannot construct the default timer-dependent offline stack. No new mutable mode field is added.

## Task 2: Guard the installed Guest/PTT lifetime before startup

**Interfaces:**

    async def _require_no_pending_timer_announcements(
        *,
        access: _InstalledAccess,
        container: ProductionContainer,
    ) -> None

The existing managed runner calls production.start before Guest admission, provider composition or the Reachy operation. Assign self._container before invoking the new guard so the unchanged managed stop path owns the actual container on guard failure. Build acquires the actual core-process lease before the guard. The guard verifies it remains held before and after its released read. The factory read uses access.uow_factory itself and verifies it is the identity container's same factory.

- [ ] Apply the following import/constant/removal hunks to installed_live_cloud_production.py.

    --- a/apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py
    +++ b/apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py
    @@
    -from tuntun_core.adapters.local_audio.player import FixedPromptPlayer, PlaybackReceipt
    @@
     from tuntun_core.bootstrap.installed_live_cloud_composer import InstalledLiveCloudComposer
    +from tuntun_core.bootstrap.lifecycle import CoreProcessLease
    @@
     from tuntun_core.services.providers.tts_activation import (
    @@
         parse_cloud_tts_activation_evidence,
     )
    +from tuntun_core.services.transactions.protocols import TransactionOutcome, UnitOfWorkProtocol
    @@
     _COMPOSITION_UNAVAILABLE = "installed_live_cloud_composition_unavailable"
    +_TIMER_CONFLICT = "installed_guest_ptt_timer_conflict"
    +_TIMER_CHECK_CLEANUP_FAILURE = "additional installed guest PTT timer check cleanup failure"
    @@
    -class _UnavailableFixedPromptSink:
    -    async def play_fixed_asset(
    -        self,
    -        turn_id: UUID,
    -        prompt_id: str,
    -        audio: bytes,
    -        sha256: str,
    -    ) -> PlaybackReceipt:
    -        del turn_id, prompt_id, audio, sha256
    -        raise RuntimeError("installed_timer_prompt_sink_unavailable")
    -
    -

- [ ] Insert these complete helper definitions immediately before _GuestOnlyIdentity. This exact candidate code is held for root's native-release adjudication below; it does not contain an unbounded cleanup policy.

    def _pending_timer_announcements(transaction: UnitOfWorkProtocol) -> bool:
        value = transaction.exec_driver_sql(
            "SELECT EXISTS(SELECT 1 FROM timers WHERE state IN (?, ?))",
            ("scheduled", "announcing"),
        ).scalar_one()
        if type(value) is not int or value not in (0, 1):
            raise PermissionError(_COMPOSITION_UNAVAILABLE)
        return value == 1


    async def _require_no_pending_timer_announcements(
        *,
        access: _InstalledAccess,
        container: ProductionContainer,
    ) -> None:
        try:
            if (
                type(access) is not _InstalledAccess
                or type(container) is not ProductionContainer
                or type(access.uow_factory) is not AsyncUnitOfWorkFactory
                or type(container.core_process_lease) is not CoreProcessLease
                or container.task1_identity is None
                or container.task1_identity.uow_factory is not access.uow_factory
                or container.timer_runtime is not None
                or container.timer_lifecycle is not None
            ):
                raise PermissionError(_COMPOSITION_UNAVAILABLE)
            container.core_process_lease.require_held()
            original = access.uow_factory()
            pending: bool | None = None
            primary: BaseException | None = None
            try:
                async with original:
                    pending = await original.run_sync(_pending_timer_announcements)
                    await original.rollback()
            except BaseException as error:
                primary = error

            # Native recovery must run in the task that owns this original.
            # Factory shutdown is not recovery for an unreleased original.
            if not original.terminal_release_complete:
                try:
                    await original.aclose()
                except BaseException as cleanup_error:
                    if primary is None:
                        primary = cleanup_error
                    else:
                        primary.add_note(_TIMER_CHECK_CLEANUP_FAILURE)
            if not original.terminal_release_complete:
                if primary is None:
                    primary = RuntimeError(_COMPOSITION_UNAVAILABLE)
                primary.add_note("installed guest PTT timer check original release incomplete")
            if primary is not None:
                raise primary

            outcome = original.transaction_outcome
            if (
                type(pending) is not bool
                or type(outcome) is not TransactionOutcome
                or outcome.state != "rolled_back"
                or outcome.exit_complete is not True
                or original.terminal_release_complete is not True
            ):
                raise PermissionError(_COMPOSITION_UNAVAILABLE)
            container.core_process_lease.require_held()
        except asyncio.CancelledError:
            raise
        except Exception as error:
            unavailable = PermissionError(_COMPOSITION_UNAVAILABLE)
            for _note in getattr(error, "__notes__", ()):
                unavailable.add_note(_TIMER_CHECK_CLEANUP_FAILURE)
            raise unavailable from None
        if pending:
            raise PermissionError(_TIMER_CONFLICT)

The scalar query contains no identifier, label, content, count or owner-dependent scope. It examines all households/subjects in this one leased database, and a future scheduled timer conflicts just as an overdue timer does. Genuine interrupted announcing rows conflict before ordinary recovery can mark them missed. Terminal history alone produces False.

The worker returns an exact bool; SQL rows and result objects remain inside the existing worker boundary. Every normal query explicitly rolls back. The normal return and conflict decision occur only after native original release and a rolled_back/exit_complete observation. Read/rollback/release failure still rejects startup even when native recovery succeeds. Cancellation remains cancellation. Storage details are normalized to the existing closed composition error; cleanup notes are fixed content-free text.

- [ ] Apply the following complete startup hunk.

    --- a/apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py
    +++ b/apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py
    @@
    -            prompt_player = FixedPromptPlayer(
    -                _UnavailableFixedPromptSink(),
    -                self._bundle.offline_prompt_manifest,
    -            )
    -            container = ProductionContainer.build(
    +            container = ProductionContainer.build_guest_ptt(
                     reachy=self._ptt_safety_authority,
                     sqlcipher_uow_factory=access.uow_factory,
    -                timer_prompt_player=prompt_player,
                     task1_identity_key_provider=_FixedTask1IdentityKeyProvider(access.task1_keys),
    @@
                 )
                 self._container = container
    +            await _require_no_pending_timer_announcements(
    +                access=access,
    +                container=container,
    +            )
                 await container.start()
                 self._phase = "started"

No stop implementation changes are proposed for normal, conflict or successfully finalized failure paths. Existing _InstalledProviderFreeRuntime.stop closes the constructed container, then installed access, preserving primary/secondary failures. Existing managed_live_cloud._cleanup_uninterrupted owns shutdown through cancellation. The budget lifecycle's pre-start stop path still releases the acquired lease; root's tests must prove this using the real container, not assume it from a fake.

## Exact native-release seam requiring root adjudication

The established read paths in SqlCloudActivationEvidenceStore.read_current/openai_speech_pair and SqlOwnerApprovalReader use async-with plus explicit rollback. InstalledGuestLiveContextResolver preserves a primary body/rollback error but also relies on the context exit. None supplies an established recovery policy for repeated native original-release failure.

AsyncUnitOfWork.__aexit__ calls _finish_exit. That method can fail native close, owner release, lock release or result-source release while preserving the original's task ownership and terminal_release_complete=False. The existing AsyncUnitOfWork.aclose method is explicitly designed to retry native close and terminal ownership release in that same owning task. The candidate guard uses that exact method once; it neither changes transaction infrastructure nor drops the original reference before the retry.

If the retry also fails before the factory transaction lock is released, the guard's rejection is truthful but the unchanged managed factory shutdown can wait on that retained lock. If failure occurs after unlock, factory shutdown may finish while the original still reports an incomplete result-source release. Neither may be described as complete original cleanup.

Therefore the exact candidate guard above is **not authorized for implementation release until root resolves that residual persistent-failure branch**. No unbounded retry loop, task-transfer workaround, forced unlock, failure suppression or detached factory-close is adopted here. Any resolution must keep original task ownership/native release proof and preserve the first error/cancellation. This is the sole unresolved control-flow contract in this production-plan component; ordinary/conflict and once-recoverable failure behavior is fully specified.

## Task 3: Verification inventory for the released combined plan

These commands are an execution inventory for root; this planning task has not run them. Use the existing .venv tools and root-owned runtime; no dependency resolution or installs.

- [ ] Run the new regression plan's behavioral RED nodes against the unchanged production before applying the production hunks. Required failures are observed mutation/startup outcomes, not missing-symbol collection failures.
- [ ] After root resolves the release seam and releases implementation, run the focused installed/container/timer inventory:

    .venv/bin/python -m pytest tests/integration/test_installed_guest_ptt_timer_isolation.py tests/integration/test_installed_guest_ptt_offline.py tests/unit/poc/test_installed_live_cloud_production.py tests/unit/poc/test_installed_live_cloud_composer_state.py tests/integration/identity/test_production_container_wiring.py tests/unit/timers/test_timer_announcement.py tests/integration/timers/test_timer_restart.py tests/unit/offline/test_prompts.py tests/unit/actions/test_timer_action_provider.py -q

Expected: all selected tests pass; the installed conflict tests reject before startup/provider/Reachy work, preserve exact timer rows/audit history and release actual resources. All ordinary timer behavior remains covered.

- [ ] Run the non-timer shared-builder regression inventory once:

    .venv/bin/python -m pytest tests/integration/providers/test_gateway_runtime_wiring.py tests/integration/reachy/test_production_composition.py tests/integration/privacy/test_runtime_observation_composition.py tests/integration/test_operational_runtime_composition.py tests/unit/poc/test_installed_live_cloud_admission.py tests/unit/poc/test_installed_live_cloud_context.py tests/integration/test_installed_live_cloud_context_sql.py -q

Expected: no shared construction, source identity, transport, privacy, provider or operational-view regressions. Hardware and paid-provider tests remain unselected.

- [ ] Run production static checks exactly over the changed production paths:

    .venv/bin/python -m ruff check apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py
    .venv/bin/python -m ruff format --check apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py
    .venv/bin/python -m mypy --strict --follow-imports=silent apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py

Expected: success. Root's combined plan adds the actual changed test paths to Ruff/check/format. Any formatting changes must remain in owned paths; no broad formatter invocation.

- [ ] Independent review checks every forwarded public build argument, exact Guest authority, timer-pair identity, absence of Guest timer registration/readiness/task, unavailable default offline stack, all-household/future/announcing existence query, query-before-start order, original release proof, failure/cancellation cleanup and same lease lifetime.
- [ ] Root records focused results and remaining household prompt/media gap. No commit/stage/push/deploy operation is part of this plan.

## Self-review against the adopted specification

Requirements 1–6 map to Task 1 and the installed startup/import removals. Requirements 7–10 and 12 map to the exact read/rollback/lease guard, absent Guest timer graph and unchanged domain code. Requirement 11 is satisfied for ordinary completion/conflict and native finalization that succeeds directly or through one recovery call; repeated retained-original failure is explicitly unresolved and holds implementation release. The separate regression document owns full behavioral test code for the specified histories, boundaries and unchanged household behavior.

There are no replacement playback claims, timer-state edits, duplicated shared construction bodies, public opt-out options or source changes performed by this planning task.

