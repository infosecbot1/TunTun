# Installed timer sink: root synthetic reproduction

2026-09-23. Verified new independent defect, not a repair or physical readiness.

## Evidence and boundaries

The final gating audit found a source path not covered by the earlier
search/approval/snapshot next-action audit. Consequently the whole-goal blocked
audit does NOT pass. The prior continuation was NO PROGRESS; this turn is PROGRESS
because executed evidence establishes a new defect and changes the next action.
Do not mark the goal blocked merely because the receipt approval remains pending.

Independent source agent installed_timer_next_action traced the installed
placeholder through actual startup, scheduler and SQL transitions. Root read those
sources, the approved supervised-PTT exclusion, ordinary production composition,
the actual process lease and the existing real-SQL timer tests. It then wrote:

.superpowers/sdd/test_installed_timer_sink_diagnostic.py

SHA256 96c2370b5a99b4bc880d2a71f00e9f8917398b66f7eb207101b1fc72127d0889.

The diagnostic uses private temporary native SQLCipher, current migrations,
existing synthetic scope/authorization fixture, real TimerService, real
TimerRuntimeSupervisor, real fixed-prompt manifest/player and the exact installed
_UnavailableFixedPromptSink. Observers delegate to actual playback and actual
durable terminal writes, recording their completion before inspection.

Two negative cases cover an already-due scheduled timer and a timer becoming due
after startup. In both, startup recovery returns zero, actual playback raises
installed_timer_prompt_sink_unavailable, the stored state becomes missed with
no announcement receipt, and require_ready still succeeds. Two working synthetic
sink controls use the same real storage/scheduler and become announced with receipts.
No real audio playback is performed. This is the actual timer subgraph, not a
claim that the full installed entrypoint was invoked; source tracing supplies
its current unconditional composition, and permanent regression must drive that
entrypoint.

## Commands and outcomes

First attempt used .venv/bin/pytest directly outside tests and failed collection
with ModuleNotFoundError: evals (62989/7742ee exit2). That is not behavioral RED.
Root also corrected the diagnostic's SQL column from id to the actual timer_id
before its executable run; no production file changed.

Exact executable command, run twice:

```sh
.venv/bin/python -m pytest -q .superpowers/sdd/test_installed_timer_sink_diagnostic.py --tb=short -m 'not live_cloud and not reachy_hardware'
```

- f2d3d3 /48807 -> eb51b6 exit1: 2failed,2passed,1warning in3.01s.
- 6007cd /58649 -> 57ceec exit1: 2failed,2passed,1warning in2.89s.

Both failures are the exact scheduled-versus-missed invariant after genuine
committed state inspection. The inherited LangChainPendingDeprecationWarning
is unsuppressed. All three handles are terminal; root owns source/runtime.

Root also established the unchanged whole installed-entrypoint baseline:

```sh
.venv/bin/python -m pytest -q tests/integration/test_installed_guest_ptt_offline.py --tb=short -m 'not live_cloud and not reachy_hardware'
```

05263b /83000 -> ad8441 exit0: 6passed,1warning in8.44s. This proves the existing
rehearsal remains green before repair, not that it covers pending timers. That
missing coverage is precisely the new integration regression requirement.

## Source checkpoint before repair

Root hash command000e92:

```text
255ea4278d094422ed31f3bc003d9cd4ee394304a672f3ebf5c44359f5e539b4  apps/core/src/tuntun_core/bootstrap/timers.py
fd28e8a2bcc4a3d1fcc5813c38502776dea1607978602e3cd59e0c13168bf49e  apps/core/src/tuntun_core/adapters/local_audio/player.py
4728c122079186ab0b44ca1b29b899541206c4c123786f150d9f4ca1f79b99f4  apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py
bbbe9622684ff8b4ad9fb55d99cd553c3e0481f4eb2cfa0df412f7ae8311c454  apps/core/src/tuntun_core/bootstrap/container.py
9ccfdeba45df725afd641f02b26bc7e2c100b5c4ad7c971d6fbcbc44219de37d  apps/core/src/tuntun_core/services/timers/service.py
77d588fe420ad035830f81069459bcb59ee5169b1f6016bd7f1c1c68b0ab49e6  apps/core/src/tuntun_core/adapters/sqlcipher/timer_repository.py
```

No production edit, installed state, credential, external action or Git mutation
occurred. The earlier accepted owned-route20 hashes also matched in82c2d2.

## Next action

The adopted bounded correction is
docs/superpowers/specs/2026-09-23-installed-ptt-timer-isolation-design.md.
Prepare its complete implementation/test plan, then behavioral RED through the
real installed composition and implementation under one explicit source/runtime
owner. Ordinary household timer behavior must not be disabled to make PTT green.
All major receipt/audit/consent/identity and external/installed holds remain.
