# Installed Guest/PTT Timer Isolation Implementation Report

Date: 2026-09-23

Status: DONE

## Scope and baseline

- Worktree: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`
- HEAD verified: `f779ee813929fdcf142d4adc681d2704c83f3a09`.
- The original five-file SHA-256 manifest matched byte-for-byte and the focused isolation module was absent before editing.
- Root later authorized the exact two stale-regression amendments in `installed-ptt-timer-stale-regression-amendment.md`; their preserved before-images were used for final review.
- No Git write, install, network, listener, browser, installed database, credentials, provider, Reachy hardware, VPN, or native capture action was performed.

## Implemented behavior

- `ProductionContainer.build` retains its public signature, rejects a null timer player, and delegates all 25 existing arguments to one private shared builder.
- `ProductionContainer.build_guest_ptt` has the exact seven required keyword-only arguments, requires the exact `ReachyLivePttSafetyAuthority`, and constructs no timer runtime, lifecycle, action provider, readiness dependency, scheduler probe, or timer-backed default offline stack.
- The installed Guest/PTT runtime uses the closed builder and runs an all-household `scheduled`/`announcing` existence check under the actual held process lease before container startup.
- The check uses the actual installed UoW factory, explicitly rolls back, validates its outcome and native release, retains the exact original in `_InstalledTimerPreflight`, and preserves cancellation.
- Persistent native release failure is contained as `cleanup_incomplete` before container/storage shutdown. It retains the exact original, container, access, and lease, and reports the fixed `installed_guest_ptt_timer_cleanup_incomplete` diagnostic. Same-owner recovery tests then release the real original and complete real cleanup.
- The installed offline fixture seeds every timer state through the real timer service and captures actual runtime/container/lease/UoW ownership. Pending histories across three scopes are immutable conflicts; empty and terminal histories retain the complete real SQL/provider/PTT pipeline and tool-free wire request.
- Two source-adjudicated stale tests were minimally corrected: timer migration expects checked-in head `0023_search_status_lifecycle`; the Reachy shutdown test supplies its existing exact `HOUSEHOLD_ID` to the current coordinator contract.

## TDD RED evidence

Command:

`.venv/bin/python -m pytest -q tests/integration/test_installed_guest_ptt_timer_isolation.py::test_installed_pending_timer_rejected_before_start_without_mutation --tb=short -m 'not live_cloud and not reachy_hardware'`

- Session `79485`, chunks `1bb3a2`, `626c25`, `65259d`, `b2c560`, `4fce0d`; terminal exit 1.
- Result: `9 failed, 1 warning in 26.36s`.
- Overdue and announcing histories in all three scopes mutated to missed; future histories completed with no conflict. There were no fixture or collection failures.

Additional isolated stale-regression RED evidence:

- Session `4617`: timer migration node, `1 failed, 1 warning in 0.40s`; observed head `0023` versus stale expected `0009`.
- Session `54680`: Reachy shutdown node, `1 failed, 2 warnings in 0.74s`; current coordinator required the missing exact household UUID.

## GREEN and regression evidence

- Focused isolation first run, session `78882`: `25 passed, 1 warning in 20.16s`.
- Directly changed offline/unit/wiring modules, session `62930`: `88 passed, 1 warning in 32.11s`.
- Focused isolation synchronization repeat, session `84647`: `25 passed, 1 warning in 18.95s`.
- Two amended isolated nodes, session `50172`: `2 passed, 2 warnings in 2.09s`.
- Final combined covering suite, session `40591`: `170 passed, 1 warning in 54.45s`.
- Final non-timer shared-builder suite, session `22646`: `164 passed, 2 warnings in 22.37s`.
- Final Ruff check + format check + strict two-source mypy, session `46744`: Ruff clean, all 8 files formatted, mypy `Success: no issues found in 2 source files`.
- Earlier scoped static session `61985` was also terminal and clean for the original six-file scope.

Exact final pytest commands were the two commands in the task brief, both with `-m 'not live_cloud and not reachy_hardware'`. The focused isolation module was repeated exactly once after its first pass. Exact final static commands included all eight authorized Python paths for Ruff/check and Ruff/format-check, and the two production paths for strict mypy.

## Final SHA-256

- `84e9b11cfc866b8adfeb3105e1c310e0c7d00a684a400ba44581d409a5b833f5`  `apps/core/src/tuntun_core/bootstrap/container.py`
- `16c3f487830e53847588dbe22369cd21335d7724f2b841ee91bfee579097eb4c`  `apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py`
- `3cdccb5e8ab851c8a92b08af1f12390ac3d8f2994a1e73a66eefa04bc1a85ee0`  `tests/integration/test_installed_guest_ptt_offline.py`
- `97a759a0efb31500761145254d2749c6c61dde025f018c209ab032e527845cf3`  `tests/integration/test_installed_guest_ptt_timer_isolation.py`
- `4f1729f1cd7e70382a26c24405d4b3eeb3476c9a57ed1db0925670af22a6e939`  `tests/unit/poc/test_installed_live_cloud_production.py`
- `183d30cfb0dc30e701c84fd802d29ada0be508895bc7e9c5949de3ccef5d6d5f`  `tests/integration/identity/test_production_container_wiring.py`
- `cd665fdba0baab824793439b00db0fe1f6f1c32de91b5a12fa2b8d13ac713a8b`  `tests/integration/timers/test_timer_migration.py`
- `dac12ebf270da9ab46f546dcd6f3c4c8a5b7e97207f528abe3531d47a2061895`  `tests/integration/reachy/test_production_composition.py`

## Self-review and concerns

- Reviewed the production before-relative diff: the ordinary builder forwards every prior argument; only the Guest exact authority can select the timer-free shared path; conditional timer creation/registration is paired; installed startup assigns the container before the preflight and starts only after successful released-read evidence.
- Reviewed the final containment path: stop checks the retained original before either downstream cleanup, repeated stop is bounded, the holder clears only at the final stopped phase, and no global availability/retry mechanism was added.
- Reviewed the two amended test diffs against their before-images: each contains exactly the one root-authorized replacement and preserves all substantive assertions.
- `git diff --check` over the original six paths was clean; final Ruff format/check covers all eight paths.
- Inherited warnings remain: LangChain pending deprecation; the shared suite also reports pytest assert-rewrite for an already imported fixture plugin. They do not affect outcomes.
- No unresolved implementation concern remains. This report makes no household playback, hardware/home, deployment, installed acceptance, or full Phase 1 completion claim.

## Runtime handback

Every unified execution session started by this worker reached an authoritative terminal exit. No pytest, Python, Ruff, mypy, formatter, shell, listener, provider, browser, native capture, or background task remains owned by this worker. The final live sessions were `40591`, `22646`, and `46744`; all are terminal with exit code 0.
