# Task 5 review v1

## Spec Compliance

- ❌ Issues found: the new close-failure aggregation can itself raise before remaining cleanup, violating the unconditional-cleanup requirement. See Important 1 at `apps/core/src/tuntun_core/adapters/reachy/production_ptt.py:460` and `apps/core/src/tuntun_core/adapters/openai/poc_voice.py:563`.
- ✅ Otherwise the scoped wiring matches the brief: exact active binding and phase construction precede allocation (`adapters/openai/poc_voice.py:353`); attachments reach the pipeline (`adapters/openai/poc_voice.py:452`); both callers begin immediately after acceptance and pass the phase to the supervisor (`adapters/reachy/production_ptt.py:414`, `adapters/openai/poc_voice.py:527`); tracked finalization requires CLOSED and selects finish only from a complete, unsealed, error-free report (`adapters/openai/poc_voice.py:150`). Source references without the full prefix here are under `apps/core/src/tuntun_core/`.
- ⚠️ Cross-task obligations remain unverified by this seven-file increment: phase internals, guard retention, provider-result disposal, requester self-join preservation throughout session wrappers, actual pre-bind interruption and final-ACK/seal scheduling. The caller test substitutes supervisor `run`, so its seal case proves caller normalization rather than the actual final-ACK race (`tests/unit/poc/test_openai_poc_voice.py:1120`). Task 3/4 fixes and their reviews must supply those proofs.
- ⚠️ Root must still supply the combined original-35-suite/new-suite gate, original 914 case-ID comparison, full 405-path preservation audit, updated integrated hashes and fresh final review. The report explicitly leaves these open (`.superpowers/sdd/ptt-operation-lifetime-task-5-report.md:137`). No full Phase 1, search handoff/router, global privacy or home acceptance follows from this review.

## Strengths

- Actual tracker/coordinator/session objects establish ownership during client allocation, and an Event-gated real client close blocks session release in both native and authority-None configurations (`tests/unit/poc/test_openai_poc_voice.py:971`). This tests the intended temporal boundary rather than substituting a finalizer mock.
- Lost-owner coverage waits for the actual coverage-failure callback; repeated caller cancellation asserts the first cancellation object's identity; separate finalizer Tasks test CLOSED enforcement and retry without transport reclose (`tests/unit/poc/test_openai_poc_voice.py:1084`, `:1256`, `:1390`).
- SQL registration rejects unopened, terminal, locked and foreign active context/turn states before forwarding the opaque binding (`apps/core/src/tuntun_core/bootstrap/live_voice.py:171`). The real SQL test covers an unopened peer wrapper, a foreign tracker binding, duplicate registration and terminal rejection (`tests/integration/test_live_voice_sql_sessions.py:123`).
- Installed acceptance instrumentation checks the exact capability in both guards and requires closed execution reports before loop shutdown, while preserving existing receipt and guest outcome assertions (`tests/integration/test_installed_guest_ptt_offline.py:291`, `:701`).
- Explicit untracked legacy composition remains separate, and the production cleanup Task is not newly attached by this increment (`apps/core/src/tuntun_core/adapters/openai/poc_voice.py:143`, `apps/core/src/tuntun_core/adapters/reachy/production_ptt.py:470`).

## Issues

### Critical

- None identified in this scoped review.

### Important

1. **Exception note hooks can skip mandatory remaining cleanup.** `apps/core/src/tuntun_core/adapters/reachy/production_ptt.py:460` and `:469`; `apps/core/src/tuntun_core/adapters/openai/poc_voice.py:563` and `:572`. Both callers accept an arbitrary primary `BaseException` and then dispatch its overridable `add_note` method from the outer `finally`. If execution close also fails and the primary exception overrides `add_note` to raise, control exits before `_run_turn_cleanup_uninterrupted` or simulated finalization/bridge close. This replaces the original failure and skips cleanup the brief explicitly requires. The new tracked factory failure path has the same problem before `_cancel_open`: the inner note call can raise, its handler calls the same hook again, and that second exception escapes (`apps/core/src/tuntun_core/adapters/openai/poc_voice.py:473`, `:475`). Make secondary annotation non-throwing and ensure it cannot prevent any remaining cleanup or replace the primary exception; add a focused regression using an exception subclass whose `add_note` raises.

2. **Plan-mandated duplicated close/report aggregation.** `apps/core/src/tuntun_core/adapters/reachy/production_ptt.py:453` and `apps/core/src/tuntun_core/adapters/openai/poc_voice.py:556` introduce the same multi-branch close/error/cancellation/sealed-outcome handling. This duplicates a delicate lifecycle policy across the two real entry points, including the defect above. The review rubric explicitly classifies a duplicated logic block as Important even when mandated by the plan; this finding is therefore labeled plan-mandated. Extract a shared helper awaited directly in the existing owner Task, preserving error identity, COMPLETED-only normalization and each caller's following cleanup. Do not create or retain an outer caller/finalizer Task. No independent behavioral discrepancy between the two copies was observed.

### Minor

- Reported verification is not pristine: the gate has one `LangChainPendingDeprecationWarning` and strict mypy emits an unused macOS override-section note (`.superpowers/sdd/ptt-operation-lifetime-task-5-report.md:92`, `:95`, `:120`). These are disclosed pre-existing environment/dependency noises, not evidence of a Task 5 regression. Track their disposition rather than describing this output as warning-free.

## Concrete checks and scope

- Reviewed the supplied incremental packet against the brief and complete design, with base/HEAD `f779ee813929fdcf142d4adc681d2704c83f3a09`; did not review the whole dirty branch or run Git commands.
- SHA-256 check with `shasum -a 256`: all seven current files exactly match `.superpowers/sdd/ptt-operation-lifetime-task-5-v1-hashes.json` and the report's frozen hashes (`.superpowers/sdd/ptt-operation-lifetime-task-5-report.md:126`). No frozen-path mismatch found.
- Named cross-component risk: SQL forwarding could validate only public UUIDs. Focused inspection confirmed `SessionManager.register_ptt_cleanup` forwards to the real coordinator (`apps/core/src/tuntun_core/services/sessions/manager.py:213`), which requires the exact binding object, ACTIVE state, no operation drain and an empty slot (`apps/core/src/tuntun_core/services/sessions/turn_coordinator.py:528`). This inspection is not acceptance of the separately owned Task 3 implementation.
- Named cross-component risk: installed composition might omit the tracker. Focused inspection confirmed the installed factory receives its assembly's `operations` object (`apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py:796`, `:806`). The task's native/None factory test and installed guard-identity assertions provide additional scoped evidence; whole-assembly provenance remains part of integrated acceptance.
- Read the finalizer continuation because its diff hunk ended inside the function. Its existing error aggregation retains session-finalization retry and does not add a transport retry to the tracked path (`apps/core/src/tuntun_core/adapters/openai/poc_voice.py:158`). No suite was rerun; the reported 126-case run is treated as reported evidence for the frozen code, not independently reproduced evidence.
- Named new control-flow risk: inspected note-hook dispatch in the packet after root identified it. The early exit follows directly from ordinary Python dynamic method dispatch and the absence of an enclosing cleanup `finally`; no heavy validation or unrelated source crawl was needed.

## Assessment

**Task quality: Needs fixes.** The intended ownership and connected production wiring are present, but secondary error annotation can break the required cleanup guarantee. Resolve that failure path and the rubric's plan-mandated duplication finding, then freeze and review the changed increment; cross-task/integrated acceptance remains separate.
