# Installed Guest/PTT Timer Isolation Implementation Plan

2026-09-23 execution amendment: two independently reproduced stale regression
tests are added to ownership, making eight Python paths. Exact complete changes,
preserved before-images and mandatory reruns are in
.superpowers/sdd/installed-ptt-timer-stale-regression-amendment.md.
This supersedes only the six-file scope limit and adds those two paths to
Ruff/format/report/diff. All production and safety requirements below remain.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development. Steps use checkbox syntax. This is one tightly coupled composition repair, reviewed as one deliverable.

**Goal:** Prevent the actual installed tool-free Guest/PTT process from consuming household timers, while preserving ordinary production timers and truthful native cleanup.

**Architecture:** Keep the ordinary builder signature and share construction through one private implementation. Use a closed Guest/PTT profile without timer machinery and a leased rollback-only pending-timer guard. Retain the exact native original and contain persistent release failure before downstream shutdown.

**Tech Stack:** Existing Python 3.12 venv, SQLCipher/SQLAlchemy, asyncio, pytest, Ruff and strict mypy; no dependency changes.

## Global Constraints

- Working directory: /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition.
- Binding design: docs/superpowers/specs/2026-09-23-installed-ptt-timer-isolation-design.md, including root's adopted requirement 11 containment clarification.
- No Git writes/stage/commit/merge/push/PR/cleanup; no install/download/network/listeners/browser/SSH/VPN/Reachy/provider/native capture/installed database/Keychain/real credentials.
- Preserve all existing dirty work. Five original files have byte-exact before-images under .superpowers/sdd/installed-ptt-timer-before and manifest installed-ptt-timer-before.sha256. The new timer-isolation module was absent.
- One source/runtime owner. Other agents stay source-only. Track every runtime handle until authoritative terminal state; observation timeout is not permission to restart.
- Only the six Python paths named below may change. Reports/checkpoints may be written with apply_patch. No transaction infrastructure, managed cleanup, timer domain, schemas or policy changes.
- No timer state/audit mutation or timer worker in Guest/PTT. Same actual core lease is held for the whole accepted lifetime; pending scheduled/announcing rows in any household/subject deny startup.
- Ordinary timer requirement, interrupted-claim/no-replay semantics, Guest mutation denial and allowed_tools=() remain unchanged.
- Persistent native release failure must not claim stopped/released or enter downstream shutdown. Keep the actual original/resources/lease and fixed cleanup-incomplete diagnostics; no unbounded retry, forced unlock, task transfer or new global availability flag.
- No full household timer, hardware/home, deployment or full Phase 1 completion claim.

## Task 1: Repair and verify the installed composition

**Files:**
- Modify: apps/core/src/tuntun_core/bootstrap/container.py
- Modify: apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py
- Modify: tests/integration/test_installed_guest_ptt_offline.py
- Create: tests/integration/test_installed_guest_ptt_timer_isolation.py
- Modify: tests/unit/poc/test_installed_live_cloud_production.py
- Modify: tests/integration/identity/test_production_container_wiring.py

**Interfaces:** Ordinary ProductionContainer.build is unchanged externally. The new build_guest_ptt has the exact seven required arguments in Part A. Final guard is the three-keyword access/container/preflight signature in Part C. Runtime owns _InstalledTimerPreflight.original; Part D forwards and observes that exact holder.

### Execution order and precedence

- [ ] Verify the five before hashes and new-file absence. Record HEAD f779ee813929fdcf142d4adc681d2704c83f3a09 and preserve all unrelated dirty paths.
- [ ] Implement only Part B stages 1–2 (fixture observations/real timer history and nine existing-entrypoint behavioral regressions). Apply the already corrected canonical_body_json audit snapshot, not a physical action_code column.
- [ ] Run Part B's exact focused RED command. Require actual pending-state mutation or missing conflict through existing installed entrypoint; fix fixture/collection mistakes before claiming RED. Send root the exact terminal result.
- [ ] Write the remaining test changes from Part B and Part D before production implementation. Part D replaces the inner guard observer and adds actual runtime capture plus persistent-failure tests.
- [ ] Apply Part A production hunks, with Part C as the final replacement for its guard and runtime stop, plus holder/import/constant/slot/init/start-call edits. Never release or test Part A's uncontained candidate as the finished implementation.
- [ ] Run focused tests while iterating. Correct mechanical fixture/API/typing mistakes against actual source without weakening assertions; report any semantic discrepancy to root.
- [ ] Run one combined covering suite, one non-timer shared-builder regression suite and scoped statics as below. Repeat only the focused isolation module once for its cancellation synchronization. No full-repo mypy is required: the authoritative baseline is strict two-source mypy, which passed at root16f0c2 with an existing unused-section note.
- [ ] Self-review exact six-file before-relative delta. Write .superpowers/sdd/installed-ptt-timer-isolation-implementation-report.md with commands, terminal IDs/counts, RED and GREEN evidence, changed-file hashes, concerns, and explicit all-terminal runtime handback.
- [ ] Independent source review and fresh root verification must pass before this repair is accepted. No commits or deployment.

Part A and B are fully specified base edits; their historical preparation/hold language is superseded by this release plan. Part C resolves the persistent native-release reservation and replaces the candidate guard/stop, not an optional alternative. Part D is mandatory final regression code, not a future suggestion.

### Final verification commands

Use -m 'not live_cloud and not reachy_hardware' on both pytest commands.

```sh
.venv/bin/python -m pytest -q tests/integration/test_installed_guest_ptt_timer_isolation.py tests/integration/test_installed_guest_ptt_offline.py tests/unit/poc/test_installed_live_cloud_production.py tests/unit/poc/test_installed_live_cloud_composer_state.py tests/integration/identity/test_production_container_wiring.py tests/integration/timers tests/unit/timers tests/unit/offline/test_prompts.py tests/unit/actions/test_timer_action_provider.py --tb=short -m 'not live_cloud and not reachy_hardware'
.venv/bin/python -m pytest -q tests/integration/providers/test_gateway_runtime_wiring.py tests/integration/reachy/test_production_composition.py tests/integration/privacy/test_runtime_observation_composition.py tests/integration/test_operational_runtime_composition.py tests/unit/poc/test_installed_live_cloud_admission.py tests/unit/poc/test_installed_live_cloud_context.py tests/integration/test_installed_live_cloud_context_sql.py --tb=short -m 'not live_cloud and not reachy_hardware'
.venv/bin/python -m pytest -q tests/integration/test_installed_guest_ptt_timer_isolation.py --tb=short -m 'not live_cloud and not reachy_hardware'
.venv/bin/python -m ruff check apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py tests/integration/test_installed_guest_ptt_offline.py tests/integration/test_installed_guest_ptt_timer_isolation.py tests/unit/poc/test_installed_live_cloud_production.py tests/integration/identity/test_production_container_wiring.py
.venv/bin/python -m ruff format --check apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py tests/integration/test_installed_guest_ptt_offline.py tests/integration/test_installed_guest_ptt_timer_isolation.py tests/unit/poc/test_installed_live_cloud_production.py tests/integration/identity/test_production_container_wiring.py
.venv/bin/python -m mypy --strict --follow-imports=silent apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py
```

Expected: all selected tests pass, no new static errors; preserve/report inherited warnings. Format only these six owned files if necessary. Do not weaken safety timeouts or replace successful authorities with stubs.

### Root self-review before release

Root fully read all four components and the adopted spec. Requirements 1–6 map to Part A builder/profile and Part B signature/profile/ordinary controls; 7–10 and 12 map to the exact leased all-row existence check, nine RED cases, four legitimate positive histories and unchanged ordinary timer regressions; 11 maps to Part C retained original and Part D before-/after-unlock six-case containment matrix. All external actions stay denied in the fixture. Constructor forwarding independently source-reviewed: all 25 existing arguments preserved; optional runtime/readiness/health/offline handling fits current source. Root corrected the audit snapshot against actual ledger serialization. Final helper signature includes preflight everywhere through Part D replacement. No unresolved design gap or implementation placeholder remains; section precedence explicitly resolves superseded candidate code. All five before-image hashes verified. No root runtime is live.

---

## Part A — Complete production base edits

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



## Part B — Complete regression base edits

# Installed Guest/PTT Timer Isolation Regression Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans when root releases implementation. Steps use checkbox syntax. This artifact is source-only preparation, not authorization to execute tests or modify production.

**Goal:** Prove that the actual installed Guest/PTT entrypoint rejects every pending timer before startup without changing timer history, and that its accepted tool-free profile has no timer machinery while ordinary production retains its timer contract.

**Architecture:** Extend the existing real-SQL offline rehearsal rather than replacing its successful inner pipeline. Seed valid timers through the production timer service, observe actual constructed containers/leases/UoWs, and inject failures only at the actual storage or construction boundary. Keep the first behavioral RED independent of all new production symbols.

**Tech Stack:** Python 3.12, pytest/pytest-asyncio, native SQLCipher, SQLAlchemy, existing synthetic Keychain/provider/Reachy boundary fixtures.

## Global Constraints

- Approved design: `docs/superpowers/specs/2026-09-23-installed-ptt-timer-isolation-design.md`.
- Diagnostic evidence: `.superpowers/sdd/installed-timer-playback-reproduction.md`; its lower-level 2F/2P result does not replace installed-entrypoint RED.
- Working directory for every command below: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.
- Only the existing `.venv` and synthetic temporary stores are used. No dependency install, network/listener/browser, installed database, real keys/Keychain, real provider, native capture, Reachy, VPN, or Git write is included.
- Root owns all production and test edits/execution. This preparation writes only this Markdown artifact.
- Do not run the private diagnostic after removing `_UnavailableFixedPromptSink`; its captured result is historical evidence and its obsolete import is not a regression target.
- Preserve the existing successful offline fixture's real SQL authorities, provider activation validation, consent, authorization, budgets, receipts, playback/safety exchange and managed teardown.
- Persistent unrecoverable native release failure is not waived by a test. The planned one-shot fault verifies the agreed bounded same-original recovery. Root resolves any persistent-failure policy before releasing implementation; no infinite retry is introduced by this plan.

## File map and interfaces

1. Modify `tests/integration/test_installed_guest_ptt_offline.py`: retain the original fixture/rehearsal; add actual construction/lease observations, valid timer seed/snapshot helpers, and parameterize the complete successful rehearsal over empty/announced/cancelled/missed history.
2. Create `tests/integration/test_installed_guest_ptt_timer_isolation.py`: installed-entrypoint RED plus SQL-boundary failure/cancellation/order tests. Import the fixture and helpers explicitly from the first file.
3. Modify `tests/unit/poc/test_installed_live_cloud_production.py`: source/composition contract that the unavailable player is gone. Do not reuse its older `_source_access` or `_pair_access` fake objects for the SQL guard.
4. Modify `tests/integration/identity/test_production_container_wiring.py`: closed Guest/PTT signature and exact authority, ordinary null-player rejection, and preserve ordinary timer assertions/regressions.

Production interfaces consumed only by GREEN-stage tests:

```python
ProductionContainer.build_guest_ptt(
    *, reachy, sqlcipher_uow_factory, task1_identity_key_provider,
    clock, price_catalog, budget_evidence, provider_defaults_path,
) -> ProductionContainer

async def _require_no_pending_timer_announcements(
    *, access: _InstalledAccess, container: ProductionContainer,
) -> None: ...
```

The production preparer owns exact production annotations and private implementation. The Guest entrypoint requires exact `ReachyLivePttSafetyAuthority`; no timer player, tick interval, WSS/daemon knobs or caller capability flag is accepted. Guard conflicts raise exact `PermissionError("installed_guest_ptt_timer_conflict")`; storage failures raise exact `PermissionError("installed_live_cloud_composition_unavailable")`, and cancellation stays `asyncio.CancelledError`.

## Task 1: Add observations and real timer history to the existing rehearsal

**Files:** Modify `tests/integration/test_installed_guest_ptt_offline.py`.

**Interfaces:** Produces `_seed_installed_timer(state, timer_state, *, other_household=False, other_subject=False)`, `_installed_timer_snapshot(state)`, `_assert_installed_lease_held(state, container)`, `_assert_installed_resources_released(state, preexisting_tasks)`. The exported `installed_offline_ptt` fixture stays synchronous, and all of its existing offline boundary behavior remains intact.

- [ ] Add these imports; merge into existing import groups rather than duplicate imports.

```python
from tuntun_contracts.actions import ActionBinding
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.policy import AssuranceLevel, AuthContext
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.bootstrap.lifecycle import CoreProcessLease
from tuntun_core.bootstrap.timers import build_sqlcipher_timer_runtime
from tuntun_core.domain.timer import TimerCancel, TimerCreate
from tuntun_core.services.actions.parameter_binding import (
    timer_create_parameters,
    timer_target_parameters,
)
from tuntun_testing.fake_clock import FakeClock

# Extend the existing import from this module with OWNER_ID.
from tests.integration.test_installed_live_cloud_context_sql import OWNER_ID
```

- [ ] In the existing fixture's `SimpleNamespace`, add exactly these fields alongside `containers=[]`. Keep `containers` as the list of attempted starts.

```python
        built_containers=[],
        core_leases=[],
```

- [ ] After the fixture creates `state`, before it saves `original_start`, install these observers. They call the real constructors and capture the actual objects even when the new guard rejects before start. The saved bound acquisition method is deliberately used for contender checks so they do not pollute the owned-lease list.

```python
    original_container_init = container_module.ProductionContainer.__init__

    def container_init(container: Any, *args: Any, **kwargs: Any) -> None:
        original_container_init(container, *args, **kwargs)
        state.built_containers.append(container)

    monkeypatch.setattr(container_module.ProductionContainer, "__init__", container_init)
    state.acquire_core_lease = CoreProcessLease.acquire

    def acquire_core_lease(cls: Any, path: Path) -> CoreProcessLease:
        assert cls is CoreProcessLease
        lease = state.acquire_core_lease(path)
        state.core_leases.append(lease)
        return lease

    monkeypatch.setattr(CoreProcessLease, "acquire", classmethod(acquire_core_lease))
```

- [ ] Add these complete helpers before `_rehearse_installed_guest_turn`. They use the installed fixture's actual synthetic task keys, including the audit-chain key, avoiding a second incompatible audit authority. Every nonempty state is produced by actual `TimerService` transitions. The announcing case has a real claim and claim audit, not a SQL state rewrite. The historical owner session is explicitly closed only after creation/cancellation is complete.

```python
def _installed_timer_auth(state: Any, request: TimerCreate | TimerCancel) -> AuthContext:
    creating = isinstance(request, TimerCreate)
    action_name = "timer.create" if creating else "timer.cancel"
    parameters = (
        timer_create_parameters(request)
        if creating
        else timer_target_parameters(request.timer_id, request.idempotency_key)
    )
    key = state.accesses[0].task1_keys.action_parameters
    binding = ActionBinding(
        household_id=request.household_id,
        proposal_id=uuid4(),
        turn_id=uuid4(),
        idempotency_key=request.idempotency_key,
        action_name=action_name,
        resource_type="timer",
        resource_id=request.timer_id,
        parameter_commitment=commit_private(
            key.root_key,
            key.key_id,
            "action.parameters",
            canonical_mapping_bytes(parameters),
        ),
        policy_version="phase1-test-v1",
        session_id=request.session_id,
        subject_id=request.subject_id,
    )
    return AuthContext(
        grant_id=uuid4(),
        subject_id=request.subject_id,
        binding=binding,
        assurance=AssuranceLevel.CONFIRMED,
        assurance_source="explicit_confirmation",
        consumed_at=NOW - timedelta(seconds=60),
    )


def _seed_installed_timer(
    state: Any,
    timer_state: str,
    *,
    other_household: bool = False,
    other_subject: bool = False,
) -> None:
    assert timer_state in {"empty", "overdue", "future", "announcing", "announced", "cancelled", "missed"}
    if timer_state == "empty":
        return
    household_id = uuid4() if other_household else HOUSEHOLD_ID
    subject_id = uuid4() if other_household or other_subject else OWNER_ID
    device_id = uuid4() if other_household else DEVICE_ID
    session_id = uuid4()
    created_at = NOW - timedelta(seconds=60)
    timestamp = utc_storage(created_at)
    engine = create_sqlcipher_engine(state.database, DATABASE_KEY)
    try:
        with engine.begin() as connection:
            if other_household:
                connection.exec_driver_sql(
                    "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
                    "VALUES(?,?,'Asia/Singapore',?)",
                    (str(household_id), b"other-household", timestamp),
                )
            if other_household or other_subject:
                connection.exec_driver_sql(
                    "INSERT INTO subjects(id,household_id,guardian_id,guardian_generation,"
                    "profile_class,encrypted_display_label,encrypted_persona_traits,"
                    "current_consent_receipt_ids,active,authority_generation,version,"
                    "next_reenrollment_reminder_at,created_at,updated_at,revoked_at) "
                    "VALUES(?,?,NULL,0,'adult',?,NULL,?,1,1,1,NULL,?,?,NULL)",
                    (str(subject_id), str(household_id), b"other-subject", b"[]", timestamp, timestamp),
                )
            if other_household:
                connection.exec_driver_sql(
                    "INSERT INTO devices(id,household_id,kind,certificate_fingerprint,"
                    "signing_public_key,signing_key_id,last_sequence,paired_at,revoked_at) "
                    "VALUES(?,?,?,?,?,?,0,?,NULL)",
                    (
                        str(device_id), str(household_id), "camera", f"fixture-{device_id}",
                        b"public-key", "timer-history-device-v1", timestamp,
                    ),
                )
            connection.exec_driver_sql(
                "INSERT INTO sessions(id,household_id,device_id,state,speaker_subject_id,"
                "opened_at,last_activity_at,closed_at) VALUES(?,?,?,'active',?,?,?,NULL)",
                (
                    str(session_id), str(household_id), str(device_id), str(subject_id),
                    timestamp, timestamp,
                ),
            )

        async def seed() -> None:
            factory = AsyncUnitOfWorkFactory(engine)
            clock = FakeClock(created_at)
            service = build_sqlcipher_timer_runtime(
                factory, clock, state.accesses[0].task1_keys
            ).service
            request = TimerCreate(
                timer_id=uuid4(), household_id=household_id, session_id=session_id,
                subject_id=subject_id,
                duration_seconds=3_600 if timer_state == "future" else 5,
                label="private synthetic timer label", idempotency_key=uuid4(),
            )
            try:
                async with factory() as uow:
                    timer = await service.create_in_uow(
                        uow, request, _installed_timer_auth(state, request)
                    )
                    await uow.commit()
                if timer_state == "cancelled":
                    cancellation = TimerCancel(
                        timer_id=timer.timer_id, household_id=household_id,
                        session_id=session_id, subject_id=subject_id, idempotency_key=uuid4(),
                    )
                    async with factory() as uow:
                        timer = await service.cancel_in_uow(
                            uow, cancellation, _installed_timer_auth(state, cancellation)
                        )
                        await uow.commit()
                    assert timer.state == "cancelled"
                elif timer_state in {"announcing", "announced", "missed"}:
                    clock.advance(10)
                    claimed = await service.claim_due(clock.now())
                    assert len(claimed) == 1 and claimed[0].timer_id == timer.timer_id
                    claim = claimed[0]
                    assert claim.state == "announcing" and claim.claim_id is not None
                    if timer_state == "announced":
                        timer = await service.mark_announced(timer.timer_id, claim.claim_id, uuid4())
                        assert timer.state == "announced" and timer.announcement_receipt_id is not None
                    elif timer_state == "missed":
                        timer = await service.mark_missed(timer.timer_id, claim.claim_id)
                        assert timer.state == "missed"
            finally:
                await factory.aclose()

        asyncio.run(seed())
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE sessions SET state='closed',closed_at=?,last_activity_at=? WHERE id=?",
                (utc_storage(NOW - timedelta(seconds=1)), utc_storage(NOW - timedelta(seconds=1)),
                 str(session_id)),
            )
    finally:
        engine.dispose()
    assert _registry_snapshot(state.database) is None


def _installed_timer_snapshot(state: Any) -> tuple[tuple[Any, ...], tuple[Any, ...]]:
    engine = create_sqlcipher_engine(state.database, DATABASE_KEY)
    try:
        with engine.connect() as connection:
            timers = tuple(tuple(row) for row in connection.exec_driver_sql(
                "SELECT * FROM timers ORDER BY timer_id"
            ).all())
            rows = connection.exec_driver_sql(
                "SELECT * FROM audit_receipts ORDER BY ordinal"
            ).mappings().all()
            audits = tuple(
                tuple(row.values()) for row in rows
                if json.loads(row["canonical_body_json"])["action_code"].startswith("timer.")
            )
        return timers, audits
    finally:
        engine.dispose()


def _assert_installed_lease_held(state: Any, container: Any) -> None:
    assert len(state.core_leases) == 1
    lease = state.core_leases[0]
    assert container.core_process_lease is lease
    assert container.startup_turn_recovery.process_lease is lease
    assert lease.path == state.paths.data / "core-process.lock"
    lease.require_held()
    with pytest.raises(RuntimeError, match="^core_process_lease_held$"):
        state.acquire_core_lease(lease.path)


def _assert_installed_resources_released(state: Any, preexisting_tasks: set[Any]) -> None:
    assert all(access.uow_factory._closed for access in state.accesses)
    assert all(access.uow_factory._active_owner is None for access in state.accesses)
    assert all(not access.uow_factory._transaction_lock.locked() for access in state.accesses)
    for lease in state.core_leases:
        with pytest.raises(RuntimeError, match="^core_process_lease_not_held$"):
            lease.require_held()
        successor = state.acquire_core_lease(lease.path)
        successor.release_after_shutdown()
    assert all(task.done() for task in state.background_tasks)
    assert all(task.done() for task in state.boundary.edge_tasks)
    assert all(process.closed for process in state.boundary.processes)
    assert all(source.closed for source in state.boundary.inputs)
    assert all(transport.closed for transport in state.transports)
    assert all(client.is_closed() for client in state.clients)
    assert _registry_snapshot(state.database) is None
    assert not (asyncio.all_tasks() - preexisting_tasks)
```

No table rows are rewritten to manufacture a terminal/announcing timer. The final session update is historical session closure, not a timer transition. `other_household=True` deliberately supplies no current-owner authority and no live Reachy device for that household; the timer must still block this database-wide profile.

## Task 2: Behavioral RED through the existing installed entrypoint

**Files:** Create `tests/integration/test_installed_guest_ptt_timer_isolation.py`.

**Interfaces:** Imports only existing production symbols in this first version. Imports `installed_offline_ptt` as the fixture, `_seed_installed_timer`, `_installed_timer_snapshot`, `_assert_installed_resources_released` from Task 1. This stage must run before production edits and before any tests that import the new guard.

- [ ] Create the file with this complete initial content.

```python
from __future__ import annotations

import asyncio
from typing import Any

import pytest
from tuntun_core.adapters.reachy.production_ptt import ReachyA05TalkRuntime
from tuntun_core.bootstrap import installed_live_cloud_production as installed
from tuntun_core.bootstrap.live_cloud_poc import (
    production_live_cloud_dependencies,
    run_live_cloud_reachy_managed,
)

from tests.integration.test_installed_guest_ptt_offline import (
    _assert_installed_resources_released,
    _installed_timer_snapshot,
    _seed_installed_timer,
)
from tests.integration.test_installed_guest_ptt_offline import (
    installed_offline_ptt as installed_offline_ptt,
)


def _installed_attempt(state: Any) -> BaseException | None:
    dependencies = production_live_cloud_dependencies()

    async def attempt() -> BaseException | None:
        preexisting = asyncio.all_tasks()
        caught: BaseException | None = None
        try:
            await run_live_cloud_reachy_managed(
                dependencies, runtime=ReachyA05TalkRuntime(state.repository), turns=1
            )
        except BaseException as error:
            caught = error
        _assert_installed_resources_released(state, preexisting)
        return caught

    return asyncio.run(attempt())


@pytest.mark.parametrize("timer_state", ("overdue", "future", "announcing"))
@pytest.mark.parametrize("scope", ("installed-owner", "other-subject", "other-household"))
def test_installed_pending_timer_rejected_before_start_without_mutation(
    installed_offline_ptt: Any, timer_state: str, scope: str,
) -> None:
    state = installed_offline_ptt
    _seed_installed_timer(
        state, timer_state,
        other_household=scope == "other-household",
        other_subject=scope == "other-subject",
    )
    before = _installed_timer_snapshot(state)
    assert before[0] and before[1]

    error = _installed_attempt(state)

    # Durable comparison first: an overdue claim or announcing recovery cannot
    # hide behind a later startup failure with an apparently suitable code.
    assert _installed_timer_snapshot(state) == before
    assert type(error) is PermissionError
    assert str(error) == "installed_guest_ptt_timer_conflict"
    assert error.__cause__ is None
    assert state.containers == []
    assert len(state.built_containers) == len(state.core_leases) == 1
    assert state.built_containers[0].core_process_lease is state.core_leases[0]
    assert state.background_tasks == []
    assert state.factories == state.clients == state.transports == state.requests == []
    assert state.presentations == state.decisions == []
    assert state.boundary.processes == state.boundary.inputs == state.boundary.edge_tasks == []
```

Run only the following command for this stage; missing method/import/collection errors are not acceptable RED:

```sh
.venv/bin/python -m pytest -q tests/integration/test_installed_guest_ptt_timer_isolation.py::test_installed_pending_timer_rejected_before_start_without_mutation --tb=short -m 'not live_cloud and not reachy_hardware'
```

Expected on unchanged production: behavioral failures because startup consumes/recoveries change pending timer rows and/or the installed turn starts instead of returning the closed conflict. The future case must fail on the absence of conflict even when no timer becomes due during the short rehearsal. Record exact failures, not an assumed count. The already verified current ordinary offline rehearsal remains a useful control, but does not waive this RED.

## Task 3: Accepted empty/terminal histories still complete the full rehearsal

**Files:** Modify `tests/integration/test_installed_guest_ptt_offline.py` after production implementation is released.

**Interfaces:** Uses the unchanged `_rehearse_installed_guest_turn`, the Task 1 helpers, real `ProductionContainer` and timer/profile observations. No successful inner runtime or voice turn is mocked.

- [ ] Add this helper after the Task 1 helpers. It observes the existing fixture wrappers by saving their current values. It never substitutes a successful start, provider response, admission or voice operation.

```python
def _observe_guest_timer_profile(state: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    original_start = container_module.ProductionContainer.start
    original_open = installed.OpenAILiveVoiceTurnFactory.open
    original_build_timer = container_module.build_sqlcipher_timer_runtime
    timer_builds: list[Any] = []
    state.timer_profile_checks = []

    def build_timer(*args: Any, **kwargs: Any) -> Any:
        timer_builds.append(args)
        return original_build_timer(*args, **kwargs)

    def require_profile(container: Any, stage: str) -> None:
        _assert_installed_lease_held(state, container)
        assert container.timer_runtime is None and container.timer_lifecycle is None
        assert container.readiness_dependencies == (
            container.identity_lifecycle, container.budget_lifecycle,
        )
        registry = container.action_memory.action_provider_registry
        assert not ({"timer.create", "timer.cancel"} & registry.action_names())
        for action in ("timer.create", "timer.cancel"):
            with pytest.raises(PermissionError, match="^action_provider_not_registered$"):
                registry.get(action)
        probes = container.require_operational_views().health._probes
        assert not any(getattr(probe, "component", None) == "scheduler" for probe in probes)
        with pytest.raises(RuntimeError, match="^offline_stack_runtime_unavailable$"):
            container._build_default_offline_stack(
                identity=installed._GuestOnlyIdentity(), model_registry=None, asr_decoder=None,
                confirmation_prompt_player=None, confirmation_responses=None,
            )
        assert timer_builds == []
        assert not any(
            task.get_name() == "timer-announcement-coordinator"
            for task in asyncio.all_tasks()
        )
        state.timer_profile_checks.append(stage)

    async def start(container: Any) -> None:
        require_profile(container, "before_start")
        await original_start(container)
        require_profile(container, "after_start")

    async def open_voice(factory: Any, **kwargs: Any) -> Any:
        require_profile(state.built_containers[0], "voice_open")
        return await original_open(factory, **kwargs)

    monkeypatch.setattr(container_module, "build_sqlcipher_timer_runtime", build_timer)
    monkeypatch.setattr(container_module.ProductionContainer, "start", start)
    monkeypatch.setattr(installed.OpenAILiveVoiceTurnFactory, "open", open_voice)
```

- [ ] Replace only the decorator/signature and opening lines of `test_installed_guest_ptt_completes_one_turn_with_real_sql_authorities` with the following. Retain its full existing success, SQL ledger/receipt, frame/safety, provider-request and cleanup assertions.

```python
@pytest.mark.parametrize("timer_history", ("empty", "announced", "cancelled", "missed"))
def test_installed_guest_ptt_completes_one_turn_with_real_sql_authorities(
    installed_offline_ptt: Any,
    monkeypatch: pytest.MonkeyPatch,
    timer_history: str,
) -> None:
    state = installed_offline_ptt
    _seed_installed_timer(state, timer_history)
    timer_before = _installed_timer_snapshot(state)
    _observe_guest_timer_profile(state, monkeypatch)
    outcomes = _rehearse_installed_guest_turn(state)
    assert _installed_timer_snapshot(state) == timer_before
    assert state.timer_profile_checks == ["before_start", "after_start", "voice_open"]
    assert len(state.built_containers) == len(state.core_leases) == 1
```

- [ ] Within that same existing success test, replace its `sessions` query with this one. It identifies the one actual Guest session while preserving the deliberately seeded closed owner session as timer history.

```python
            sessions = connection.exec_driver_sql(
                "SELECT * FROM sessions WHERE speaker_subject_id IS NULL"
            ).mappings().all()
```

- [ ] Inside the existing HTTP response branch for `/v1/responses`, directly after the model/store assertion, add the actual outgoing tool-free assertion:

```python
            assert body.get("tools", []) == []
            assert body.get("tool_choice", "none") == "none"
```

These assertions concern the sent request, not the synthetic response's `tools` field. If the SDK intentionally omits either optional field, the default still checks the wire-level absence of tools.

## Task 4: Actual SQL guard ordering, faults and cancellation

**Files:** Extend `tests/integration/test_installed_guest_ptt_timer_isolation.py`.

**Interfaces:** Uses Task 2 `_installed_attempt`, real `AsyncUnitOfWorkFactory`/`AsyncUnitOfWork`/`UnitOfWork`, the agreed installed guard, and the actual lease. This code is added after the behavioral RED is captured; the RED command remains valid.

- [ ] Add these imports to the focused module.

```python
import threading

from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork, AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.bootstrap import container as container_module

from tests.integration.test_installed_guest_ptt_offline import (
    _assert_installed_lease_held,
)
```

- [ ] Append this complete observer and original-release assertion. It records the one actual UoW only while the production guard runs, and proves the original is natively released before `container.start`, in the original owning task. After a fault, the assertion in `finally` observes release before managed container/storage shutdown.

```python
def _observe_timer_guard(state: Any, monkeypatch: pytest.MonkeyPatch) -> Any:
    from types import SimpleNamespace

    observation = SimpleNamespace(active=False, originals=[], events=[], owner=None)
    original_guard = installed._require_no_pending_timer_announcements
    original_factory_call = AsyncUnitOfWorkFactory.__call__
    original_start = container_module.ProductionContainer.start

    def factory_call(factory: AsyncUnitOfWorkFactory) -> AsyncUnitOfWork:
        original = original_factory_call(factory)
        if observation.active and factory is state.accesses[-1].uow_factory:
            observation.originals.append(original)
        return original

    async def guard(*, access: Any, container: Any) -> None:
        assert access is state.accesses[-1]
        assert access.uow_factory is container.task1_identity.uow_factory
        assert container is state.built_containers[-1]
        assert state.containers == []
        assert state.requests == state.factories == []
        _assert_installed_lease_held(state, container)
        observation.owner = asyncio.current_task()
        observation.events.append("guard_enter")
        observation.active = True
        try:
            await original_guard(access=access, container=container)
        finally:
            observation.active = False
            assert asyncio.current_task() is observation.owner
            assert len(observation.originals) == 1
            _assert_guard_original_released(observation.originals[0])
            _assert_installed_lease_held(state, container)
            observation.events.append("guard_released")

    async def start(container: Any) -> None:
        assert observation.events == ["guard_enter", "guard_released"]
        _assert_guard_original_released(observation.originals[0])
        _assert_installed_lease_held(state, container)
        observation.events.append("container_start")
        await original_start(container)

    monkeypatch.setattr(AsyncUnitOfWorkFactory, "__call__", factory_call)
    monkeypatch.setattr(installed, "_require_no_pending_timer_announcements", guard)
    monkeypatch.setattr(container_module.ProductionContainer, "start", start)
    return observation


def _assert_guard_original_released(original: AsyncUnitOfWork) -> None:
    outcome = original.transaction_outcome
    assert outcome is not None
    assert outcome.state == "rolled_back" and outcome.exit_complete
    assert original.terminal_release_complete
    assert original._sync is None
    assert original._task_owner is None
    assert not original._owns_lock and not original._owner_claimed
    assert not original._transaction_lock.locked()


def test_installed_timer_absence_checked_under_exact_lease_before_start(
    installed_offline_ptt: Any, monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = installed_offline_ptt
    before = _installed_timer_snapshot(state)
    observation = _observe_timer_guard(state, monkeypatch)
    assert _installed_attempt(state) is None
    assert observation.events == ["guard_enter", "guard_released", "container_start"]
    assert _installed_timer_snapshot(state) == before
    assert len(state.requests) == 3


def test_installed_pending_timer_releases_guard_original_before_managed_cleanup(
    installed_offline_ptt: Any, monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = installed_offline_ptt
    _seed_installed_timer(state, "announcing")
    before = _installed_timer_snapshot(state)
    observation = _observe_timer_guard(state, monkeypatch)

    error = _installed_attempt(state)

    assert type(error) is PermissionError
    assert str(error) == "installed_guest_ptt_timer_conflict"
    assert observation.events == ["guard_enter", "guard_released"]
    assert state.containers == state.background_tasks == []
    assert state.requests == state.factories == []
    assert _installed_timer_snapshot(state) == before
```

- [ ] Append the failure matrix below. The read and cancellation faults run inside the actual SQL worker. Rollback faults occur after the real rollback, so their only effect is the observable exception; the guard still must deny. Release faults interrupt the native final release stage once and require the production helper to close the same original before returning. `cancel_release` and `read_release` additionally verify that a secondary fault does not replace the primary.

```python
class _PrivateTimerFault(Exception):
    pass


@pytest.mark.parametrize(
    "fault", ("read", "rollback", "release", "cancel", "cancel_release", "read_release")
)
def test_installed_timer_guard_fault_denies_and_releases_original(
    installed_offline_ptt: Any, monkeypatch: pytest.MonkeyPatch, fault: str,
) -> None:
    state = installed_offline_ptt
    before = _installed_timer_snapshot(state)
    observation = _observe_timer_guard(state, monkeypatch)
    original_sql = UnitOfWork.exec_driver_sql
    original_rollback = AsyncUnitOfWork.rollback
    original_release = AsyncUnitOfWork._release_result_sources_after_unlock
    original_run_sync = AsyncUnitOfWork.run_sync
    read_entered = threading.Event()
    release_read = threading.Event()
    cancellations: list[asyncio.Task[Any]] = []
    counters = {"read": 0, "rollback": 0, "release_fault": 0, "cancel": 0}

    def target(original: AsyncUnitOfWork) -> bool:
        return observation.active and original in observation.originals

    def sql(db: UnitOfWork, statement: str, parameters: Any = ()) -> Any:
        result = original_sql(db, statement, parameters)
        normalized = " ".join(statement.lower().split())
        if observation.active and "from timers" in normalized:
            assert normalized.startswith("select exists(")
            assert tuple(parameters) == ("scheduled", "announcing")
            counters["read"] += 1
            if fault.startswith("read"):
                raise _PrivateTimerFault("private SQL fault detail")
            if fault.startswith("cancel"):
                read_entered.set()
                assert release_read.wait(2), "synthetic timer read was not released"
        return result

    async def cancel_when_read_started(owner: asyncio.Task[Any]) -> None:
        try:
            async with asyncio.timeout(2):
                while not read_entered.is_set():
                    await asyncio.sleep(0)
            counters["cancel"] += 1
            owner.cancel()
        finally:
            release_read.set()

    async def run_sync(original: AsyncUnitOfWork, operation: Any) -> Any:
        if target(original) and fault.startswith("cancel") and not cancellations:
            owner = asyncio.current_task()
            assert owner is observation.owner and owner is not None
            cancellations.append(asyncio.create_task(cancel_when_read_started(owner)))
        return await original_run_sync(original, operation)

    async def rollback(original: AsyncUnitOfWork) -> None:
        await original_rollback(original)
        if target(original):
            counters["rollback"] += 1
            if fault == "rollback" and counters["rollback"] == 1:
                raise _PrivateTimerFault("private rollback fault detail")

    def release(original: AsyncUnitOfWork) -> None:
        if target(original) and "release" in fault and counters["release_fault"] == 0:
            counters["release_fault"] += 1
            raise _PrivateTimerFault("private release fault detail")
        original_release(original)

    monkeypatch.setattr(UnitOfWork, "exec_driver_sql", sql)
    monkeypatch.setattr(AsyncUnitOfWork, "run_sync", run_sync)
    monkeypatch.setattr(AsyncUnitOfWork, "rollback", rollback)
    monkeypatch.setattr(AsyncUnitOfWork, "_release_result_sources_after_unlock", release)

    error = _installed_attempt(state)

    assert counters["read"] == 1
    if fault.startswith("cancel"):
        assert isinstance(error, asyncio.CancelledError)
        assert counters["cancel"] == 1
        assert all(task.done() and task.exception() is None for task in cancellations)
    else:
        assert type(error) is PermissionError
        assert str(error) == "installed_live_cloud_composition_unavailable"
        assert error.__cause__ is None
    assert error is not None
    if "release" in fault:
        assert counters["release_fault"] == 1
    if fault in {"cancel_release", "read_release"}:
        assert getattr(error, "__notes__", ())
    public_diagnostics = str(error) + repr(getattr(error, "__notes__", ()))
    assert "private" not in public_diagnostics and str(state.database) not in public_diagnostics
    assert observation.events == ["guard_enter", "guard_released"]
    assert state.containers == state.background_tasks == []
    assert state.factories == state.requests == state.clients == state.transports == []
    assert state.boundary.processes == state.boundary.inputs == state.boundary.edge_tasks == []
    assert _installed_timer_snapshot(state) == before
```

The cancellation helper is an owned test task and must already be done when `_installed_attempt` performs its live-loop task-leak assertion. The guard observer's release assertion intentionally precedes access closure, so closing the whole factory cannot make an unreleased original appear acceptable. A test that hangs/fails because the original remains owned must be fixed in the ownership path, not by deleting these checks.

- [ ] Append construction failure/cancellation coverage. The selected construction seam follows the actual `ProductionContainer.__init__`, after the lease is acquired. It is a failure injection, never a successful composition stub.

```python
@pytest.mark.parametrize("cancel", (False, True), ids=("exception", "cancellation"))
def test_installed_container_construction_failure_releases_exact_lease(
    installed_offline_ptt: Any, monkeypatch: pytest.MonkeyPatch, cancel: bool,
) -> None:
    state = installed_offline_ptt
    before = _installed_timer_snapshot(state)
    failure: BaseException = (
        asyncio.CancelledError() if cancel else _PrivateTimerFault("synthetic construction failure")
    )

    def fail_operational_views(*args: Any, **kwargs: Any) -> Any:
        assert len(state.built_containers) == len(state.core_leases) == 1
        _assert_installed_lease_held(state, state.built_containers[0])
        raise failure

    monkeypatch.setattr(container_module, "build_production_operational_views", fail_operational_views)
    error = _installed_attempt(state)

    assert error is failure
    assert len(state.core_leases) == len(state.built_containers) == 1
    assert state.containers == state.background_tasks == []
    assert state.factories == state.clients == state.transports == state.requests == []
    assert state.boundary.processes == state.boundary.inputs == state.boundary.edge_tasks == []
    assert _installed_timer_snapshot(state) == before
```

## Task 5: Closed profile and ordinary production contract

**Files:** `tests/unit/poc/test_installed_live_cloud_production.py`; `tests/integration/identity/test_production_container_wiring.py`.

- [ ] In the unit composer file, add `import inspect` and append this small source-contract check. This supplements behavioral tests; it is not their substitute.

```python
def test_installed_ptt_composer_uses_closed_profile_without_placeholder_player() -> None:
    source = inspect.getsource(installed_production._InstalledProviderFreeRuntime.start)
    assert "ProductionContainer.build_guest_ptt(" in source
    assert "ProductionContainer.build(" not in source
    assert "timer_prompt_player" not in source
    assert "FixedPromptPlayer(" not in source
    assert not hasattr(installed_production, "_UnavailableFixedPromptSink")
```

- [ ] In the production wiring file, add the following import and test. This test's helper contracts were read fully: `_application_paths`, `_price_catalog`, `_budget_evidence`, `_provider_defaults_path`, `migrated_sqlcipher_engine`, `_ReachyStartupSafety`, `StaticTask1IdentityKeyProvider`, and the installed synthetic runtime-identity context. No fixture with a fabricated successful identity/voice pipeline is introduced.

```python
from tuntun_core.adapters.reachy.production_ptt import ReachyLivePttSafetyAuthority


def test_guest_ptt_builder_has_closed_signature() -> None:
    parameters = inspect.signature(ProductionContainer.build_guest_ptt).parameters
    assert set(parameters) == {
        "reachy", "sqlcipher_uow_factory", "task1_identity_key_provider", "clock",
        "price_catalog", "budget_evidence", "provider_defaults_path",
    }
    assert all(parameter.kind is inspect.Parameter.KEYWORD_ONLY for parameter in parameters.values())
    assert all(parameter.default is inspect.Parameter.empty for parameter in parameters.values())
    ordinary = inspect.signature(ProductionContainer.build).parameters
    assert ordinary["timer_prompt_player"].default is inspect.Parameter.empty


@pytest.mark.asyncio
@pytest.mark.parametrize("authority_kind", ("exact", "duck", "subclass"))
async def test_guest_ptt_builder_requires_exact_authority(
    migrated_sqlcipher_engine, clock, tmp_path: Path, authority_kind: str,
) -> None:
    class DerivedAuthority(ReachyLivePttSafetyAuthority):
        pass

    authority = {
        "exact": ReachyLivePttSafetyAuthority,
        "duck": _ReachyStartupSafety,
        "subclass": DerivedAuthority,
    }[authority_kind]()
    factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
    application_paths = _application_paths(tmp_path)
    production = None
    try:
        with installed_test_production_openai_runtime_identity(container_module, application_paths):
            kwargs = dict(
                reachy=authority,
                sqlcipher_uow_factory=factory,
                task1_identity_key_provider=StaticTask1IdentityKeyProvider(),
                clock=clock,
                price_catalog=_price_catalog(),
                budget_evidence=_budget_evidence(clock),
                provider_defaults_path=_provider_defaults_path(tmp_path),
            )
            if authority_kind != "exact":
                with pytest.raises(TypeError):
                    ProductionContainer.build_guest_ptt(**kwargs)
                return
            production = ProductionContainer.build_guest_ptt(**kwargs)
        assert production.timer_runtime is None and production.timer_lifecycle is None
        assert production.task1_identity.uow_factory is factory
        assert production.startup_turn_recovery.process_lease is production.core_process_lease
        assert production.readiness_dependencies == (
            production.identity_lifecycle, production.budget_lifecycle,
        )
        assert production.action_memory.action_provider_registry.action_names() == (
            PRODUCTION_ACTION_PROVIDER_NAMES - {"timer.create", "timer.cancel"}
        )
        assert not any(
            getattr(probe, "component", None) == "scheduler"
            for probe in production.require_operational_views().health._probes
        )
    finally:
        if production is not None:
            await production.stop()
        await factory.aclose()
```

- [ ] Strengthen the existing ordinary invalid-player test by adding a `player` parameter, without altering its real construction or cleanup. Its exact changes are:

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("player", (None, object()), ids=("null", "wrong-object"))
async def test_production_build_fails_closed_before_timer_provider_without_prompt_player(
    migrated_sqlcipher_engine,
    clock,
    tmp_path: Path,
    player,
) -> None:
```

And replace its `timer_prompt_player=object(),` argument with:

```python
                timer_prompt_player=player,
```

- [ ] In existing `test_production_container_exposes_timer_runtime_and_startup_readiness`, directly after the exact lifecycle type assertion add:

```python
        assert production.timer_lifecycle.runtime is production.timer_runtime
        scheduler_probes = [
            probe for probe in production.require_operational_views().health._probes
            if getattr(probe, "component", None) == "scheduler"
        ]
        assert len(scheduler_probes) == 1
        assert scheduler_probes[0].dependencies == (production.timer_lifecycle,)
```

And directly after the existing post-start `production.timer_lifecycle.require_ready()` add:

```python
        assert (await scheduler_probes[0].snapshot()).status == "healthy"
```

Keep every existing timer registration, default offline stack, lifecycle order, parameter binding, and provider operation assertion. The ordinary due-playback, interrupted recovery, receipt binding and ambiguity/no-replay tests below remain mandatory controls.

## Task 6: Execute bounded verification after implementation release

- [ ] Run the focused behavioral RED command in Task 2 first against unchanged production and retain the exact failure evidence.
- [ ] After production changes and all GREEN-stage test edits, format only touched Python files and run checks in the existing venv. These commands are a future execution handoff, not actions taken by this source-only preparation.

```sh
.venv/bin/python -m ruff format apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py tests/integration/test_installed_guest_ptt_offline.py tests/integration/test_installed_guest_ptt_timer_isolation.py tests/unit/poc/test_installed_live_cloud_production.py tests/integration/identity/test_production_container_wiring.py
.venv/bin/python -m ruff check apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py tests/integration/test_installed_guest_ptt_offline.py tests/integration/test_installed_guest_ptt_timer_isolation.py tests/unit/poc/test_installed_live_cloud_production.py tests/integration/identity/test_production_container_wiring.py
.venv/bin/python -m ruff format --check apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py tests/integration/test_installed_guest_ptt_offline.py tests/integration/test_installed_guest_ptt_timer_isolation.py tests/unit/poc/test_installed_live_cloud_production.py tests/integration/identity/test_production_container_wiring.py
.venv/bin/python -m mypy apps/core/src apps/edge/src packages/contracts/src packages/testing/src
.venv/bin/python -m pytest -q tests/integration/test_installed_guest_ptt_timer_isolation.py tests/integration/test_installed_guest_ptt_offline.py tests/unit/poc/test_installed_live_cloud_production.py tests/integration/identity/test_production_container_wiring.py --tb=short -m 'not live_cloud and not reachy_hardware'
.venv/bin/python -m pytest -q tests/integration/timers tests/unit/timers tests/unit/actions/test_timer_action_provider.py --tb=short -m 'not live_cloud and not reachy_hardware'
```

Expected: no new formatter/lint/type failures; all selected regressions pass, including exact timer+audit preservation and live-loop cleanup observations. Capture existing warnings rather than suppressing them. If a baseline static error exists, report its exact pre-existing identity and compare the touched-file result; do not silently waive new errors.

- [ ] Repeat only the focused isolation module once if the first run passes, because its cancellation/worker synchronization needs a second observation after first execution. Do not repeat the whole suite without a new failure/change.

```sh
.venv/bin/python -m pytest -q tests/integration/test_installed_guest_ptt_timer_isolation.py --tb=short -m 'not live_cloud and not reachy_hardware'
```

- [ ] Independent review checks the changed production signatures, exact authority, single private shared builder, pre-start guard, rollback/native release and original-error preservation against this artifact and the design. It must inspect actual final source, not merely successful test output.

## Coverage and interpretation

- Overdue/future/genuinely claimed announcing, current owner/other subject in the same household/other household: Task 2; byte-for-byte SQL value snapshots include all timer columns and every timer audit row.
- Empty and all legitimate terminal states: Task 3 retains the complete existing one-turn rehearsal and adds timer/profile/lease evidence. In this schema the completed timer state is spelled `announced`.
- No runtime, lifecycle, provider, readiness dependency, scheduler probe, timer task or default timer offline stack: Tasks 3 and 5. The task collection is inspected while the loop is alive; `asyncio.run` cleanup is not accepted as proof.
- Exactly one actual lease held before guard and during accepted PTT, successor can acquire only after managed stop: Tasks 1, 3 and 4.
- Real same original/UoW release on read fault, rollback fault, one-shot release fault, owning-task cancellation and combined primary/secondary fault: Task 4.
- Construction exception and cancellation release both lease and access without external work: Task 4.
- Ordinary required non-null player, exact runtime/lifecycle identity, timer provider, scheduler readiness, offline stack, due playback, interrupted recovery, receipt binding and no replay: Task 5 plus unchanged timer integration/unit controls in Task 6.
- Guest mutation denial remains covered by the existing actual action-authority/guest tests; the new outgoing request assertion verifies this installed path stays tool-free. No test adds a timer action or changes policy authorization.

This artifact has not executed tests, Python, statics, production edits, test edits, or external actions. Root must inspect its complete code before releasing one source/runtime owner.


## Part C — Mandatory final cleanup containment implementation

# Installed Guest/PTT timer preflight cleanup containment

2026-09-23. Frozen source-only production-plan addendum, adopted by root under the existing minor internal-change authority. Root still owns implementation release and execution. This file changes no production or test source and records no executed test result.

Apply this addendum on top of `.superpowers/sdd/installed-ptt-timer-isolation-production-plan.md`. It resolves that document's persistent-native-release policy reservation. All ordinary composition, SQL, rollback, once-recoverable cleanup, cancellation and conflict behavior in the frozen base plan remains required. The companion test addendum is `.superpowers/sdd/installed-ptt-timer-cleanup-containment-tests.md`.

All production changes in this addendum are confined to `apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py`. Do not alter native transaction infrastructure, managed cleanup, timer domain behavior or ordinary container lifecycle.

## Adopted behavior

The installed runtime retains the exact original UoW in a private holder before entering it. The guard still makes at most the base plan's one additional `original.aclose()` call, in the original owning task. Native `terminal_release_complete` is the sole release evidence; a rollback state, an unlocked factory, or a thrown error is not a substitute.

If native release is still incomplete, startup fails. Managed cleanup reaches the runtime's `stop`, which checks that original before calling either `container.stop` or installed storage close. It raises the fixed cleanup-incomplete code, leaves the runtime in `cleanup_incomplete`, and keeps the exact original, container, installed access and process lease reachable. It creates no cleanup task or factory shutdown itself and does not claim resource release. The pre-existing managed cleanup task returns normally with this error for attachment to the original failure/cancellation.

This is containment, not a guarantee that permanently failing native resources can be closed. Production reports an incomplete failed lifetime requiring process restart. There is no unattended retry, task ownership transfer, forced unlock, original replacement, or successful readiness path. A caller that still runs in the original owning task can recover the same original after the native cause is removed and then call `runtime.stop` again. Tests exercise that bounded recovery before their event loop exits; production does not promise recovery after that owning task or loop has ended.

The holder is ownership retention, not a mutable availability flag. Its only field is the actual native original. The runtime's existing phase mechanism records `cleanup_incomplete`; there is no global registry or new scheduler.

## Exact production changes

### Imports and constant

Replace the existing factory-only import and add the fixed constant alongside the base plan's timer constants:

```python
from tuntun_core.adapters.sqlcipher.async_unit_of_work import (
    AsyncUnitOfWork,
    AsyncUnitOfWorkFactory,
)
```

```python
_TIMER_CHECK_CLEANUP_INCOMPLETE = "installed_guest_ptt_timer_cleanup_incomplete"
```

### Holder and complete guard definitions

Replace the base plan's two helper definitions before `_GuestOnlyIdentity` with these complete definitions:

```python
class _InstalledTimerPreflight:
    """Retain the native original until its owning runtime finishes cleanup."""

    __slots__ = ("original",)

    def __init__(self) -> None:
        self.original: AsyncUnitOfWork | None = None

    def __repr__(self) -> str:
        return "_InstalledTimerPreflight()"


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
    preflight: _InstalledTimerPreflight,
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
            or type(preflight) is not _InstalledTimerPreflight
            or preflight.original is not None
        ):
            raise PermissionError(_COMPOSITION_UNAVAILABLE)
        container.core_process_lease.require_held()
        original = access.uow_factory()
        if type(original) is not AsyncUnitOfWork:
            raise TypeError(_COMPOSITION_UNAVAILABLE)
        preflight.original = original
        pending: bool | None = None
        primary: BaseException | None = None
        try:
            async with original:
                pending = await original.run_sync(_pending_timer_announcements)
                await original.rollback()
        except BaseException as error:
            primary = error

        # Native recovery stays in the task that owns this exact original.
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
```

The first failure remains primary within native cleanup. Non-cancellation exceptions continue to normalize to the existing content-free composition error at this boundary. Cleanup notes remain content-free. Cancellation remains the original cancellation object. A recovered native release does not erase the earlier failure and permit startup.

An ordinary entry failure may leave `transaction_outcome is None`; recovery is selected using `terminal_release_complete`, not the presence of an SQL outcome. For a pre-lock entry rejection/cancellation with no synchronous UoW, native `aclose()` runs `_release_terminal_ownership`, completes the original's native release and allows normal managed cleanup while preserving the entry failure. A failure after constructing a synchronous UoW uses native close as required and remains subject to the same incomplete-release containment if close fails. The acceptance branch still requires affirmative rolled-back/exit-complete evidence and cannot accept a no-outcome original.

The holder keeps the exact original on both successful and failed checks. It is cleared only at the runtime's existing final stopped phase below, after native release has been observed. There is at most one original per runtime and no resubmission of this guard with an occupied holder.

### Runtime ownership and startup call

Add `"_timer_preflight"` to `_InstalledProviderFreeRuntime.__slots__`, and initialize it in the existing constructor:

```diff
     __slots__ = (
         "_access",
         "_bundle",
         "_clock",
         "_container",
         "_phase",
         "_ptt_safety_authority",
+        "_timer_preflight",
         "readiness_dependencies",
     )
@@
         self._container: ProductionContainer | None = None
         self._phase = "fresh"
+        self._timer_preflight = _InstalledTimerPreflight()
         self.readiness_dependencies = (_InstalledRuntimeReadiness(self),)
```

The complete guard call added by the base plan becomes:

```python
            self._container = container
            await _require_no_pending_timer_announcements(
                access=access,
                container=container,
                preflight=self._timer_preflight,
            )
            await container.start()
            self._phase = "started"
```

The existing `except BaseException` in `start` still sets the phase to `failed` and raises. No construction, provider or lifecycle ordering changes beyond those already in the base plan are introduced.

### Complete runtime stop definition

Replace only `_InstalledProviderFreeRuntime.stop` with this definition. The added guard runs before both downstream cleanup calls, because `container.stop()` itself can reach factory shutdown through the identity lifecycle.

```python
    async def stop(self) -> None:
        if self._phase == "stopped":
            return
        original = self._timer_preflight.original
        if original is not None and original.terminal_release_complete is not True:
            self._phase = "cleanup_incomplete"
            incomplete = RuntimeError(_TIMER_CHECK_CLEANUP_INCOMPLETE)
            incomplete.add_note(_TIMER_CHECK_CLEANUP_INCOMPLETE)
            raise incomplete
        primary: BaseException | None = None
        container = self._container
        if container is not None:
            try:
                await container.stop()
            except BaseException as error:
                primary = error
        access = self._access
        if access is not None:
            try:
                await access.close()
            except BaseException as cleanup_error:
                if primary is None:
                    primary = cleanup_error
                else:
                    primary.add_note("additional installed live cloud storage cleanup failure")
        self._phase = "stopped"
        self._timer_preflight.original = None
        if primary is not None:
            raise primary
```

`managed_live_cloud._attach_cleanup_failure` copies cleanup exception notes but otherwise reports only the exception type. The explicit fixed-code note therefore carries this reason onto the preserved primary/cancellation without changing managed cleanup or exposing native error details.

Repeated `stop` while the same original is incomplete raises the same fixed code immediately, retains the same native original and resources, and never starts a native recovery attempt in the managed task. After the original owning task observes successful `original.aclose()`, a subsequent `stop` follows the existing normal cleanup path and clears the holder at the existing stopped phase. Unrelated normal-stop error handling stays unchanged.

## Adopted requirement 11 wording

Replace requirement 11 in `docs/superpowers/specs/2026-09-23-installed-ptt-timer-isolation-design.md` with:

> 11. Failure/cancellation during construction or conflict checking must finalize the owned UoW/original and release the container/process lease and installed resources through the existing managed cleanup when native finalization succeeds directly or through one bounded recovery call on the same original in its owning task. If that native release remains incomplete, fail startup, retain the exact original/container/access/process lease, and report `installed_guest_ptt_timer_cleanup_incomplete` before any downstream container/storage shutdown can wait on the retained transaction. Such a lifetime is cleanup-incomplete and requires process restart; do not report it as stopped or released. No provider call, Reachy process or PTT capture may occur before the check succeeds. Preserve the primary failure/cancellation and content-free secondary cleanup evidence. Do not force release, transfer task ownership, detach cleanup or add an unbounded retry policy.

Clarify the verification item about release on rejection/cancellation: ordinary and once-recoverable cases prove full native, lease and storage release; persistent native failure proves bounded truthful retention, no downstream shutdown attempt, no startup, and explicit recovery of the same original in its still-running owning test task before fixture shutdown. The tests must not assert that a permanently failing native close can nonetheless be released.

## Source basis and limit of the claim

- `adapters/sqlcipher/unit_of_work.py:174–207`: `_terminate` records SQL close only in the successful branch and `close` is an explicit retry entry point. A failed close retains the connection and `_closed=False`.
- `adapters/sqlcipher/async_unit_of_work.py:271–296`: native release does not clear an unclosed synchronous original; owner, lock and result-source release are distinct stages. `terminal_release_complete` is set last.
- `adapters/sqlcipher/async_unit_of_work.py:431–452`: native `aclose` enforces the original task and retries close/release. `:665–693`: factory shutdown waits on the transaction lock and rejects only when its current caller is the active owner.
- `services/search/route_authorization.py:677–703`: existing native cleanup uses one bounded same-original, same-task recovery call, opaque secondary notes and unresolved acknowledgment. This addendum reuses that bounded policy, not its search-specific authority graph.
- `bootstrap/managed_live_cloud.py:205–225`: managed cleanup uses a distinct observed task; `:292–300` preserves primary errors and copies secondary notes.
- `bootstrap/container.py:3437–3476` and `:1625–1656`: container stop reaches the identity lifecycle's observed cleanup task and factory close. A check only in installed `access.close` would happen too late.
- The installed engine uses SQLAlchemy `NullPool` (`adapters/sqlcipher/engine.py:23–28`). The installed dependency's `sqlalchemy/pool/base.py:363–384` and `:1007–1014` swallow/log ordinary DBAPI close/reset `Exception`s; therefore a monkeypatched persistent `Connection.close` failure is a test of the supported native failure seam, not evidence that ordinary DBAPI close errors reproduce it.
- The preflight returns an exact bool. The native result inspector retains no record/captured-source graph for this primitive (`repository_facade.py:115–118`, `:1540–1563`). Native `_release_transaction_owner` is only an assignment (`async_unit_of_work.py:600–601`). Persistent faults in those release stages are injected invariant-fault coverage, not a demonstrated ordinary timer-query failure. Other native resource/submission or process-level failures are not ruled out by a source inspection.

This source investigation made no runtime reproduction claim. It establishes the deadlock if a native original remains incomplete and the small composition-level branch that avoids entering it. It does not add a guarantee of eventual release when the underlying native operation refuses to complete.

## Companion regression contract

The test addendum owns complete tests against the actual installed managed entry point, with exact names above. Required coverage includes persistent before-unlock `Connection.close` failure and after-unlock native result-source-release failure, both independently and secondary to an original cancellation/read failure. Each test observes that the guard makes one native recovery call in its owner task, startup/provider/operation remain absent, managed cleanup completes with the original failure/cancellation and fixed secondary code, runtime phase is `cleanup_incomplete`, the original is unchanged/incomplete, and the actual lease/resources remain owned. Repeated stop remains bounded and does not call downstream cleanup.

Fault observers must fail immediately if container stop or factory close is reached while native release is incomplete, preventing a regression test from hanging inside the very lock wait it is checking. Finally remove the fault, recover the same original in its original still-running task, and run actual runtime stop; verify native release, holder clearing, lease release and storage closure. A different task must not be granted recovery authority. These recovery steps are test hygiene and evidence of retained authority, not an unattended production retry mechanism.

Root must also update every base-regression wrapper around `_require_no_pending_timer_announcements` to accept and forward `preflight`; tests must observe the existing original rather than replace it with another factory result.


## Part D — Mandatory final cleanup containment tests

# Installed Guest/PTT Persistent Cleanup Containment Tests

Source-only addon, 2026-09-23. Root owns the frozen regression plan and all later production/test integration. This artifact changes no production or test source and executes no Python, statics, tests or external actions.

## Exact production contract

Coordinated with `timer_guard_release_policy`:

```python
class _InstalledTimerPreflight:
    __slots__ = ("original",)
    original: AsyncUnitOfWork | None

async def _require_no_pending_timer_announcements(
    *,
    access: _InstalledAccess,
    container: ProductionContainer,
    preflight: _InstalledTimerPreflight,
) -> None: ...
```

The exact private holder starts with `original=None`. The runtime owns one holder as `_timer_preflight`. The guard stores the actual `access.uow_factory()` result before entry, retains it on every exit, and permits only the already agreed one same-task `original.aclose()` retry. The holder is never cleared by the guard.

At the very beginning of runtime `stop`, an original whose `terminal_release_complete` is not true makes the runtime set `_phase="cleanup_incomplete"` and raise `RuntimeError("installed_guest_ptt_timer_cleanup_incomplete")`, with the same closed code as a note. It does not call container stop, access close, factory close or engine disposal. It retains the exact holder/original/container/access/lease. Repeated stop remains incomplete and does not retry or detach cleanup. After the original owning task completes actual `original.aclose()`, normal runtime stop may finish and clear `holder.original` at the existing final `_phase="stopped"` point.

These tests cover both native boundaries, with ordinary cleanup failure, read-primary failure and cancellation-primary failure. They do not manufacture successful cleanup, alter transaction infrastructure, or introduce a release/retry policy in test code.

## 1. Capture the actual runtime in the existing real SQL fixture

Target: `tests/integration/test_installed_guest_ptt_offline.py`.

Add `installed_runtimes=[]` to the existing `state = SimpleNamespace(...)`, alongside `built_containers` and `core_leases` from the base plan.

After that state is initialized, add this delegated constructor observer. Keep all current real fixture construction and offline boundaries unchanged.

```python
    original_runtime_init = installed._InstalledProviderFreeRuntime.__init__

    def runtime_init(runtime: Any, *args: Any, **kwargs: Any) -> None:
        original_runtime_init(runtime, *args, **kwargs)
        state.installed_runtimes.append(runtime)

    monkeypatch.setattr(installed._InstalledProviderFreeRuntime, "__init__", runtime_init)
```

The runtime is captured before its `start()` call; rejection before container startup still has an exact owner to inspect and recover.

## 2. Adapt the existing one-shot/success guard observer

Target: `tests/integration/test_installed_guest_ptt_timer_isolation.py`, `_observe_timer_guard` from the base plan.

Replace only its inner `guard` function with this complete version. The remainder of that helper stays unchanged. Persistent-failure tests below deliberately use a separate observer because this existing helper correctly requires completed release.

```python
    async def guard(*, access: Any, container: Any, preflight: Any) -> None:
        assert access is state.accesses[-1]
        assert access.uow_factory is container.task1_identity.uow_factory
        assert container is state.built_containers[-1]
        assert type(preflight) is installed._InstalledTimerPreflight
        assert preflight is state.installed_runtimes[-1]._timer_preflight
        assert preflight.original is None
        assert state.containers == []
        assert state.requests == state.factories == []
        _assert_installed_lease_held(state, container)
        observation.owner = asyncio.current_task()
        observation.events.append("guard_enter")
        observation.active = True
        try:
            await original_guard(access=access, container=container, preflight=preflight)
        finally:
            observation.active = False
            assert asyncio.current_task() is observation.owner
            assert len(observation.originals) == 1
            assert preflight.original is observation.originals[0]
            _assert_guard_original_released(observation.originals[0])
            _assert_installed_lease_held(state, container)
            observation.events.append("guard_released")
```

## 3. Add the persistent native failure matrix

Target: append to `tests/integration/test_installed_guest_ptt_timer_isolation.py`.

This module already owns the base-plan imports `asyncio`, `threading`, `Any`, `pytest`, `installed`, `container_module`, `AsyncUnitOfWork`, `AsyncUnitOfWorkFactory`, `UnitOfWork`, `ReachyA05TalkRuntime`, `production_live_cloud_dependencies`, `run_live_cloud_reachy_managed`, `installed_offline_ptt`, `_PrivateTimerFault`, `_assert_guard_original_released`, `_assert_installed_lease_held`, `_assert_installed_resources_released`, `_seed_installed_timer` and `_installed_timer_snapshot`. Add only:

```python
from types import SimpleNamespace

from sqlalchemy.engine import Connection, Engine
```

Prerequisite correction from the frozen base plan: `_installed_timer_snapshot` must obtain audit rows by `SELECT * FROM audit_receipts ORDER BY ordinal`, then filter mappings with `json.loads(row["canonical_body_json"])["action_code"].startswith("timer.")`; there is no physical `action_code` column. Root already owns this correction.

Add the complete test below. The container/factory/access observers are fail-only tripwires: an unsafe downstream cleanup attempt is recorded and raises immediately. They never return successful fake cleanup. When the retained original is released, they delegate to actual cleanup. This prevents an incorrect factory shutdown from hanging on the still-owned lock while making that attempted shutdown a failing assertion.

```python
@pytest.mark.parametrize("failure_stage", ("native_close", "source_release"))
@pytest.mark.parametrize("primary_kind", ("cleanup_failure", "read_failure", "cancellation"))
def test_installed_timer_persistent_cleanup_is_contained_until_owner_recovery(
    installed_offline_ptt: Any,
    monkeypatch: pytest.MonkeyPatch,
    failure_stage: str,
    primary_kind: str,
) -> None:
    state = installed_offline_ptt
    _seed_installed_timer(state, "announcing")
    before = _installed_timer_snapshot(state)
    dependencies = production_live_cloud_dependencies()
    observed = SimpleNamespace(
        fault_active=True,
        in_guard=False,
        owner=None,
        runtime=None,
        access=None,
        container=None,
        preflight=None,
        original=None,
        factory_calls=0,
        read_calls=0,
        native_failure_calls=0,
        container_stop_calls=0,
        access_close_calls=0,
        factory_close_calls=0,
        engine_dispose_calls=0,
        original_close_owners=[],
        cancellation_errors=[],
        cancel_tasks=[],
    )
    read_entered = threading.Event()
    release_read = threading.Event()
    original_guard = installed._require_no_pending_timer_announcements
    original_factory_call = AsyncUnitOfWorkFactory.__call__
    original_run_sync = AsyncUnitOfWork.run_sync
    original_uow_close = AsyncUnitOfWork.aclose
    original_sql = UnitOfWork.exec_driver_sql
    original_connection_close = Connection.close
    original_source_release = AsyncUnitOfWork._release_result_sources_after_unlock
    original_container_stop = container_module.ProductionContainer.stop
    original_access_close = installed._InstalledAccess.close
    original_factory_close = AsyncUnitOfWorkFactory.aclose
    original_engine_dispose = Engine.dispose

    def retained_original() -> AsyncUnitOfWork | None:
        if observed.preflight is None:
            return None
        return observed.preflight.original

    def factory_call(factory: AsyncUnitOfWorkFactory) -> AsyncUnitOfWork:
        original = original_factory_call(factory)
        if observed.in_guard and factory is observed.access.uow_factory:
            observed.factory_calls += 1
            assert observed.original is None
            observed.original = original
        return original

    async def guard(*, access: Any, container: Any, preflight: Any) -> None:
        assert len(state.installed_runtimes) == 1
        runtime = state.installed_runtimes[0]
        assert type(preflight) is installed._InstalledTimerPreflight
        assert runtime._timer_preflight is preflight and preflight.original is None
        assert runtime._access is access and runtime._container is container
        assert access is state.accesses[-1]
        assert container is state.built_containers[-1]
        assert access.uow_factory is container.task1_identity.uow_factory
        _assert_installed_lease_held(state, container)
        observed.owner = asyncio.current_task()
        observed.runtime = runtime
        observed.access = access
        observed.container = container
        observed.preflight = preflight
        observed.in_guard = True
        try:
            await original_guard(access=access, container=container, preflight=preflight)
        finally:
            observed.in_guard = False

    def sql(db: UnitOfWork, statement: str, parameters: Any = ()) -> Any:
        result = original_sql(db, statement, parameters)
        normalized = " ".join(statement.lower().split())
        if observed.in_guard and "from timers" in normalized:
            assert normalized.startswith("select exists(")
            assert tuple(parameters) == ("scheduled", "announcing")
            observed.read_calls += 1
            if primary_kind == "read_failure":
                raise _PrivateTimerFault("private timer read sentinel")
            if primary_kind == "cancellation":
                read_entered.set()
                assert release_read.wait(2), "synthetic timer read was not released"
        return result

    async def cancel_during_read(owner: asyncio.Task[Any]) -> None:
        try:
            async with asyncio.timeout(2):
                while not read_entered.is_set():
                    await asyncio.sleep(0)
            owner.cancel()
        finally:
            release_read.set()

    async def run_sync(original: AsyncUnitOfWork, operation: Any) -> Any:
        watched = original is observed.original and observed.in_guard
        if watched and primary_kind == "cancellation" and not observed.cancel_tasks:
            owner = asyncio.current_task()
            assert owner is observed.owner and owner is not None
            observed.cancel_tasks.append(asyncio.create_task(cancel_during_read(owner)))
        try:
            return await original_run_sync(original, operation)
        except asyncio.CancelledError as error:
            if watched:
                observed.cancellation_errors.append(error)
            raise

    async def close_original(original: AsyncUnitOfWork) -> None:
        if original is observed.original:
            observed.original_close_owners.append(asyncio.current_task())
        await original_uow_close(original)

    def connection_close(connection: Connection) -> None:
        original = retained_original()
        sync = None if original is None else original._sync
        if (
            observed.fault_active
            and failure_stage == "native_close"
            and sync is not None
            and connection is sync.connection
        ):
            observed.native_failure_calls += 1
            raise _PrivateTimerFault("private native close sentinel")
        original_connection_close(connection)

    def source_release(original: AsyncUnitOfWork) -> None:
        if (
            observed.fault_active
            and failure_stage == "source_release"
            and original is retained_original()
        ):
            observed.native_failure_calls += 1
            raise _PrivateTimerFault("private result source release sentinel")
        original_source_release(original)

    def require_original_released_before_downstream_cleanup() -> None:
        original = retained_original()
        assert original is None or original.terminal_release_complete, (
            "downstream cleanup attempted before original native release"
        )

    async def container_stop(container: Any) -> None:
        if container is observed.container:
            observed.container_stop_calls += 1
            require_original_released_before_downstream_cleanup()
        await original_container_stop(container)

    async def access_close(access: Any) -> None:
        if access is observed.access:
            observed.access_close_calls += 1
            require_original_released_before_downstream_cleanup()
        await original_access_close(access)

    async def factory_close(factory: AsyncUnitOfWorkFactory) -> None:
        if observed.access is not None and factory is observed.access.uow_factory:
            observed.factory_close_calls += 1
            require_original_released_before_downstream_cleanup()
        await original_factory_close(factory)

    def engine_dispose(engine: Engine, *args: Any, **kwargs: Any) -> None:
        if observed.access is not None and engine is observed.access.engine:
            observed.engine_dispose_calls += 1
            require_original_released_before_downstream_cleanup()
        original_engine_dispose(engine, *args, **kwargs)

    monkeypatch.setattr(AsyncUnitOfWorkFactory, "__call__", factory_call)
    monkeypatch.setattr(installed, "_require_no_pending_timer_announcements", guard)
    monkeypatch.setattr(AsyncUnitOfWork, "run_sync", run_sync)
    monkeypatch.setattr(AsyncUnitOfWork, "aclose", close_original)
    monkeypatch.setattr(UnitOfWork, "exec_driver_sql", sql)
    monkeypatch.setattr(Connection, "close", connection_close)
    monkeypatch.setattr(AsyncUnitOfWork, "_release_result_sources_after_unlock", source_release)
    monkeypatch.setattr(container_module.ProductionContainer, "stop", container_stop)
    monkeypatch.setattr(installed._InstalledAccess, "close", access_close)
    monkeypatch.setattr(AsyncUnitOfWorkFactory, "aclose", factory_close)
    monkeypatch.setattr(Engine, "dispose", engine_dispose)

    async def exercise_and_recover_in_original_task() -> None:
        preexisting = asyncio.all_tasks()
        assertion_failure: BaseException | None = None
        try:
            caught: BaseException | None = None
            try:
                # No create_task/wait_for around the operation: this task must
                # retain the original's actual recovery authority after failure.
                async with asyncio.timeout(3):
                    await run_live_cloud_reachy_managed(
                        dependencies,
                        runtime=ReachyA05TalkRuntime(state.repository),
                        turns=1,
                    )
            except BaseException as error:
                caught = error

            assert caught is not None
            if primary_kind == "cancellation":
                assert len(observed.cancellation_errors) == 1
                assert caught is observed.cancellation_errors[0]
                assert isinstance(caught, asyncio.CancelledError)
                assert all(task.done() for task in observed.cancel_tasks)
                assert all(task.exception() is None for task in observed.cancel_tasks)
            else:
                assert type(caught) is PermissionError
                assert str(caught) == "installed_live_cloud_composition_unavailable"
                assert caught.__cause__ is None
            notes = getattr(caught, "__notes__", ())
            assert "installed_guest_ptt_timer_cleanup_incomplete" in notes
            assert "private" not in str(caught) + repr(notes)
            assert str(state.database) not in str(caught) + repr(notes)

            runtime = observed.runtime
            access = observed.access
            container = observed.container
            original = observed.original
            assert runtime is state.installed_runtimes[0]
            assert runtime._timer_preflight is observed.preflight
            assert runtime._timer_preflight.original is original
            assert runtime._access is access and runtime._container is container
            assert asyncio.current_task() is observed.owner is original._task_owner
            assert observed.factory_calls == observed.read_calls == 1
            assert observed.native_failure_calls == 2
            assert observed.original_close_owners == [observed.owner]
            assert not original.terminal_release_complete
            outcome = original.transaction_outcome
            assert outcome is not None and outcome.state == "rolled_back"
            assert not outcome.exit_complete
            factory = access.uow_factory
            if failure_stage == "native_close":
                assert original._sync is not None and not original._sync.closed
                assert original._owns_lock and original._owner_claimed
                assert factory._active_owner is observed.owner
                assert factory._transaction_lock.locked()
            else:
                assert original._sync is None
                assert not original._owns_lock and not original._owner_claimed
                assert factory._active_owner is None
                assert not factory._transaction_lock.locked()

            def assert_contained() -> None:
                assert runtime._phase == "cleanup_incomplete"
                assert runtime._timer_preflight.original is original
                assert runtime._access is access and runtime._container is container
                assert observed.container_stop_calls == observed.access_close_calls == 0
                assert observed.factory_close_calls == observed.engine_dispose_calls == 0
                assert not factory._closing and not factory._closed
                assert factory._shutdown_task is None
                assert not original.terminal_release_complete
                _assert_installed_lease_held(state, container)
                assert state.containers == state.background_tasks == []
                assert state.factories == state.clients == state.transports == state.requests == []
                assert state.presentations == state.decisions == []
                assert state.boundary.processes == state.boundary.inputs == []
                assert state.boundary.edge_tasks == []
                assert not (asyncio.all_tasks() - preexisting)

            assert_contained()
            assert _installed_timer_snapshot(state) == before
            for _ in range(2):
                with pytest.raises(RuntimeError) as stopped:
                    await runtime.stop()
                assert str(stopped.value) == "installed_guest_ptt_timer_cleanup_incomplete"
                assert stopped.value.__notes__ == ["installed_guest_ptt_timer_cleanup_incomplete"]
                assert_contained()
                assert observed.native_failure_calls == 2
                assert observed.original_close_owners == [observed.owner]
        except BaseException as error:
            assertion_failure = error
            raise
        finally:
            # Disable only the fault injection. Recovery below invokes the
            # actual original and actual runtime on this same owning task.
            observed.fault_active = False
            release_read.set()
            for task in observed.cancel_tasks:
                if not task.done():
                    task.cancel()
            if observed.cancel_tasks:
                await asyncio.gather(*observed.cancel_tasks, return_exceptions=True)
            try:
                original = observed.original
                if original is not None:
                    await original.aclose()
                    _assert_guard_original_released(original)
                for runtime in state.installed_runtimes:
                    await runtime.stop()
                _assert_installed_resources_released(state, preexisting)
                assert _installed_timer_snapshot(state) == before
            except BaseException as cleanup_error:
                if assertion_failure is None:
                    raise
                assertion_failure.add_note(
                    "containment-test recovery also failed: " + type(cleanup_error).__name__
                )

        runtime = observed.runtime
        assert runtime._phase == "stopped"
        assert runtime._timer_preflight.original is None
        assert observed.original_close_owners == [observed.owner, observed.owner]
        assert observed.container_stop_calls == observed.access_close_calls == 1
        assert observed.factory_close_calls >= 1 and observed.engine_dispose_calls == 1
        assert observed.access.uow_factory._closed
        shutdown = observed.access.uow_factory._shutdown_task
        assert shutdown is not None and shutdown.done() and shutdown.exception() is None
        calls = (
            observed.container_stop_calls, observed.access_close_calls,
            observed.factory_close_calls, observed.engine_dispose_calls,
        )
        await runtime.stop()
        assert calls == (
            observed.container_stop_calls, observed.access_close_calls,
            observed.factory_close_calls, observed.engine_dispose_calls,
        )
        assert not (asyncio.all_tasks() - preexisting)

    asyncio.run(exercise_and_recover_in_original_task())
```

The `asyncio.timeout` context preserves task identity; wrapping the managed operation in `asyncio.wait_for` or a separately created task would invalidate the recovery test. The only child task coordinates cancellation of that actual owner during its actual SQL read. It must finish before containment assertions; the finally block drains it on assertion failure.

The `native_close` injection targets `Connection.close` because `UnitOfWork.__exit__` calls `_terminate` directly. Patching only `UnitOfWork.close` would miss the first context exit and would not reproduce persistent native-close failure. The `source_release` injection occurs after SQL close and unlock, so a test that checks only the factory's lock or active owner would be insufficient.

## 4. Execution handoff after root releases implementation

No command in this document has been executed. After the base regression edits and production containment policy are integrated, use the existing venv and synthetic fixtures:

```sh
.venv/bin/python -m pytest -q tests/integration/test_installed_guest_ptt_timer_isolation.py::test_installed_timer_persistent_cleanup_is_contained_until_owner_recovery --tb=short -m 'not live_cloud and not reachy_hardware'
.venv/bin/python -m pytest -q tests/integration/test_installed_guest_ptt_timer_isolation.py tests/integration/test_installed_guest_ptt_offline.py --tb=short -m 'not live_cloud and not reachy_hardware'
.venv/bin/python -m ruff check tests/integration/test_installed_guest_ptt_timer_isolation.py tests/integration/test_installed_guest_ptt_offline.py
.venv/bin/python -m ruff format --check tests/integration/test_installed_guest_ptt_timer_isolation.py tests/integration/test_installed_guest_ptt_offline.py
```

Expected matrix: six passing cases. The before-unlock cases retain the original lock/task owner and the after-unlock cases retain the original task authority despite an unlocked factory. All retain actual installed runtime resources and the exact process lease. Repeated stop reports incomplete without scheduling factory shutdown. Actual same-owner recovery then permits real managed resource closure, with timer/audit snapshots unchanged and no surviving task before `asyncio.run` exits.

Do not weaken a no-call assertion to accommodate attempted downstream cleanup. An attempted container/access/factory shutdown before native release is the defect these tests must reject, even if the fail-only observer prevented a hang.
