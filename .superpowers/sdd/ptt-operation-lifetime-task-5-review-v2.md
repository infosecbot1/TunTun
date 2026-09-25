# Task 5 review v2

## Spec Compliance

- ✅ Spec compliant for this scoped increment. The revised shared-helper design preserves same-Task execution close, follows it with existing session/bridge/safety cleanup, and keeps explicit legacy None-phase behavior (`apps/core/src/tuntun_core/adapters/reachy/production_ptt.py:453`, `:483`; `apps/core/src/tuntun_core/adapters/openai/poc_voice.py:558`). Both v1 Important findings are resolved.
- ✅ Factory ownership before allocation, exact guard attachment forwarding, SQL registration scope, CLOSED-before-finalization, seal normalization and session retry without transport reclose remain implemented in the reviewed v2 packet (`apps/core/src/tuntun_core/adapters/openai/poc_voice.py:153`, `:355`, `:454`; `apps/core/src/tuntun_core/bootstrap/live_voice.py:171`; `tests/integration/test_installed_guest_ptt_offline.py:291`).
- ⚠️ This is not whole-increment acceptance. Separately reviewed phase/guard/supervisor/session implementations must establish retained-work lifetime, disposal, requester self-join protection, actual pre-bind interruption and the actual final-ACK/seal race. The existing caller seal test still substitutes supervisor `run` and proves caller outcome normalization, not the real final-ACK schedule (`tests/unit/poc/test_openai_poc_voice.py:1120`).
- ⚠️ Root still owns the connected full gate, original 914 case-ID comparison, 405-path preservation audit, integrated frozen hashes and fresh final review. Full Phase 1, search handoff/router, global privacy and home qualification remain open (`.superpowers/sdd/ptt-operation-lifetime-task-5-report.md:137`, `:220`).

## Strengths and resolved findings

- **v1 Important 1 resolved:** `_add_cleanup_note` invokes `BaseException.add_note` directly under `suppress(BaseException)`, so overridden note hooks and failures storing annotation cannot replace the primary failure or escape before subsequent cleanup (`apps/core/src/tuntun_core/adapters/reachy/production_ptt.py:477`). The packet consistently applies this helper to the shared execution fold, actual factory failure, OpenAI finalization and both callers' remaining cleanup aggregation (`apps/core/src/tuntun_core/adapters/openai/poc_voice.py:176`, `:475`, `:558`; `apps/core/src/tuntun_core/adapters/reachy/production_ptt.py:483`, `:581`).
- **v1 Important 2 resolved:** both entry points directly await one `_close_live_voice_execution` implementation. It creates no Task, retains no outer caller or finalizer, returns unchanged values for None-phase inputs, preserves the first failure, and normalizes only COMPLETED when the close report is sealed (`apps/core/src/tuntun_core/adapters/reachy/production_ptt.py:483`; `apps/core/src/tuntun_core/adapters/openai/poc_voice.py:558`). This implements the revised brief without a duplication waiver.
- **Cancellation truthiness repaired:** the shared helper and actual finalizer both select cancellation using an explicit `is not None` test. Falsey or raising-`__bool__` exception subclasses cannot erase a cancellation or interrupt cleanup at those sites (`apps/core/src/tuntun_core/adapters/reachy/production_ptt.py:498`; `apps/core/src/tuntun_core/adapters/openai/poc_voice.py:153`).
- New regressions exercise actual callers/factory with real phase closure, assert primary exception identity and phase/session/bridge/safety ordering, and cover both returned close errors and raised phase-close errors (`tests/unit/poc/test_openai_poc_voice.py:1392`, `:1492`). The cancellation test rejects the real close Task through the loop task factory, checks no bool-hook calls, one client close, unstarted coroutine closure and full remaining cleanup (`tests/unit/poc/test_openai_poc_voice.py:1543`). These are behavioral regressions rather than assertions mirroring helper implementation.
- Existing native and authority-None tracker coverage, SQL binding rejection and installed dual-guard identity/closed-phase assertions remain present; the four associated unchanged source/test files retain their v1 hashes (`tests/unit/poc/test_openai_poc_voice.py:971`; `tests/integration/test_live_voice_sql_sessions.py:123`; `tests/integration/test_installed_guest_ptt_offline.py:291`, `:700`).

## Issues

### Critical

- None identified.

### Important

- None remaining in the scoped Task 5 packet.

### Minor

- The pre-existing LangChain warning and unused macOS mypy override note remain. The report accurately discloses them rather than claiming pristine output (`.superpowers/sdd/ptt-operation-lifetime-task-5-report.md:192`, `:202`). This is a nonblocking residual verification-noise item from v1, not a newly introduced regression.

## Concrete checks

- Read the updated task brief, appended implementation report and complete `ptt-operation-lifetime-task-5-v2-diff.md` once; assessed it against the v1 findings and previously read design. Packet base/HEAD remains `f779ee813929fdcf142d4adc681d2704c83f3a09`; no Git commands or mutations were performed.
- `shasum -a 256` matched all seven current paths exactly against `ptt-operation-lifetime-task-5-v2-hashes.json`: OpenAI source `6496e500…`, production runner `0914f8b5…`, pipeline `4e7a1bf2…`, SQL wrapper `7c1bd1ca…`, OpenAI tests `598a35f1…`, SQL tests `1080b96c…`, installed tests `2fc5fde1…`. The four non-fix files retain their v1 hashes.
- Inspected the shared helper's entire control flow in the packet: direct await, explicit None checks, cancellation precedence, COMPLETED-only seal normalization and non-throwing annotation. Inspected all changed annotation sites in both modules and the real finalizer's cancellation selection. No additional outside-source inspection or diagnostic execution was necessary.
- Did not rerun reported suites or statics on identical frozen code. The appended report supplies seven note-hook RED→GREEN cases, four cancellation-truthiness RED→GREEN cases, a fresh six-suite result of 137 passed with one disclosed warning, and passing scoped Ruff/format/strict-mypy/diff checks (`.superpowers/sdd/ptt-operation-lifetime-task-5-report.md:162`, `:172`, `:192`, `:199`). These are reported execution evidence; this review independently verifies the code and frozen hashes.
- Earlier focused SQL-coordinator binding and installed tracker-forwarding checks remain scoped evidence from v1, not renewed acceptance of separately owned Task 3/4 code. Their current integrated behavior must be covered by the root gate and final review.

## Assessment

**Task quality: Approved.** The shared same-Task helper removes the duplicated lifecycle policy, while safe annotation and explicit cancellation selection resolve the cleanup-skipping failure paths. No new blocking finding remains in Task 5; integrated acceptance and the stated cross-task obligations remain separate.
