# Guest-empty A2: phase and deadline acceptance draft

Design-only; major approval and independent exact review remain pending. This
refines only `guest-empty` under protocol `360889a6`, signal addendum `46fbb8f5`
and A1 map `05df5d9d`. It implements nothing and does not resolve A1's partial
capture, private-descriptor, task-exit or pre-latch repeated-SIGINT gaps.

Use one fixed case trace plus mandatory in-worker ownership checkpoints. A
generic phase graph adds unnecessary scope; accepting merely balanced arbitrary
frames permits a vacuous PASS. Keep existing event schemas, D/G/W topology,
constants and six-file ceiling. No additional implementation file/framework is proposed.

## Normal phase trace

The exact selector remains `tests/integration/test_installed_guest_ptt_offline.py::test_installed_guest_ptt_completes_one_turn_with_real_sql_authorities[empty]`.
IDs below are the **normal trace**; allocation is strictly `last_id + 1`, starting
at 1. Only activation nests; all other parents are 0. Every enter precedes effect,
every release follows its real gate, and phase 1 cannot release before phase 2.
Raw/task sub-intervals use A1's local records/gates, not extra wire phases in this
case. This is nine total phases, eight top-level; release order is `2,1,3,4,5,6,7,8,9`.

| ID / phase / parent | Mandatory source-backed checkpoint before release | Release counts: originals, factories, Core acquisition originals |
| --- | --- | --- |
| 1 / `setup` / 0 | Private exact layout; real migration, cipher/schema check, shared seed and committed provider review; all their raw intervals released **before** entering 2. Then activation and private commissioning fixture complete before yield. | `0,0,0`; excludes child 2, never excludes required raw SQL |
| 2 / `activation` / 1 | First real Runner: actual activation access, policy/evidence originals, genuine access close, same-root/factory/native/task proof before coroutine exit and actual Runner return before phase 1 continues. | `>=1,1,0` |
| 3 / `timer_seed` / 0 | Observe exact `_seed_installed_timer(...,"empty")` branch and return before engine/factory/seed coroutine. This is the **only deliberate seed no-op**, not an optional phase. | exactly `0,0,0`; no seed Runner/native entry |
| 4 / `readback` / 0 | Before-turn timer/audit snapshot: one distinct engine/raw interval, detached values, genuine close/dispose. | `0,0,0`; exactly one locally proved raw interval |
| 5 / `probe` / 0 | Second real Runner: actual installed availability probe/access/currentness reads; same-P cleanup proof before return; real Runner completes before phase 6. | `>=1,1,0` |
| 6 / `turn` / 0 | Third real Runner: actual Guest/PTT graph, timer preflight, raw schema reads, startup ownership route/locks, all entered originals and real child owners; one completed turn, consent/provider/audio/safety oracles; genuine managed shutdown and final proof before exit. | `>=1,1,4`: one successful Core original plus three genuine failed profile-contender acquisitions |
| 7 / `readback` / 0 | After-turn snapshot: its own single engine/raw interval released; exact equality with 4. | `0,0,0`; exactly one locally proved raw interval |
| 8 / `readback` / 0 | Final detached SQL/readback and original assertions; independent engine close/dispose; unavailable ownership row and absent positive/closed records preserved. | `0,0,0`; final raw SQL interval actually observed |
| 9 / `teardown` / 0 | Fixture finalization, all prior ownership proofs before identity/observer restoration, then actual pytest fixture teardown completion. Release is emitted by the post-teardown check, not immediately after yield resumes. | `0,0,0`; repeated dispose is not new factory ownership |

Counts mean distinct exact identities **directly** owned/observed by that phase;
do not double-count child phases, retries or `_terminal_call` helper tasks.
Core counts include failed acquisition originals, not merely returned leases.
`>=1` counts are bounded by the existing 4096 cap and must equal retained records,
not declared lower bounds. Phase names/IDs alone cannot prove ownership.
Mandatory local checkpoints include setup's four logical SQL intervals, selected
startup schema scans and each conditional revision read, both ownership-store
lock contexts, all consent-time reads (existing >=6 oracle), actual shutdown and
the separate task/original/helper/publisher identities in A1. Branch evidence
must explain conditional absence; a missing observer is never an empty result.
No release frame may be emitted with an unobserved checkpoint, pending capture,
unproved partial construction or unresolved custody. The wire's zero counts for
raw-only phases are legitimate only with these source-pinned local proofs; the
wire parser alone cannot authenticate native release. A1 adapters remain open.

## Report/result acceptance

| Event or outcome | Exact acceptance rule |
| --- | --- |
| Ready/arm | G's exact fork PID, one valid ready from each sender, then one D arm relayed by G; no phase before valid arm/one-item collection/source-manifest checks. Preserve per-origin nonce/sequence/channel checks. |
| Enter/release | Enter IDs unique/contiguous; parent already open; only table-approved nesting/order; exactly one release for each entered ID; no release before entry, duplicate, unknown child or parent release with child open. No additional normal-case phases. |
| `pytest_finished` | Exactly once, after actual setup/call/teardown reports and all entered phases released. PASS requires all three stages `passed`, exit code 0, exact nine-phase trace, `phases=9`, required local checkpoints and original test oracles. Zero phases, skipped stages or counts inconsistent with observed records reject PASS. |
| Fully released test failure | May contain a legal reached prefix plus actual teardown, with new IDs still contiguous. Preserve the real failed/not-run stages and nonzero pytest/worker status; every reached ownership gate must prove release. It is `FAIL_RELEASED`, never a partial-trace PASS. Do not invent unreached phases, teardown execution or cleanup evidence. |
| Normal completion | `pytest_finished` is not success yet. W must complete the actual normal-stop watchdog protocol/join and descriptor closure, exit normally 0; G must actually wait/reap W and report matching status, then D actually waits/reaps G normally 0. Only then may D publish `PASS_RELEASED`. |
| `terminal_unresolved` | Latch nonpassing once; name an open phase, or 0 before any phase. With no phase open, allow the last released ID only for between-phase channel failure or final watchdog/descriptor shutdown failure (ID 9; `task_incomplete`/`channel_failure`), including after `pytest_finished`. This does not reopen/revoke an earlier genuine release. No subsequent worker phase/release/pytest-finished is accepted. G immediately kills its exact unreaped W and waits; only actual SIGKILL + confirmed W reap permits `FAIL_UNRESOLVED_KILLED_REAPED`. No cleanup-success interpretation. |
| Hold/report mechanism failure | Failed/short/blocked terminal report does not unwind: hold under the addendum until independent deadline. Wait/protection failure uses its reserved emergency exit; actual exit 86 is `FAIL_ABNORMAL_REAPED`, never invented SIGKILL. Actual racing wait status governs. |
| Missing/invalid reports | Truncation, EOF, wrong schema/nonce/PID, duplicate/out-of-order sequence or impossible phase transition irreversibly rejects PASS. G contains/reaps on detected protocol failure; silence uses the fixed deadline. Later valid-looking frames never repair a rejected trace. Missing final/reap evidence stays incomplete even with zero exit/stdout success. |
| Timeout or supervisor loss | Existing timeout/abnormal/supervisor-reap-unconfirmed/containment-unconfirmed distinctions remain. D cannot certify W reap after G dies; exact owned group signalling precedes releasing G's leader identity. No arbitrary PID or post-reap signal. `expected_retention`/`recovered` are invalid for this positive empty case. |

## Absolute deadline origins and reserved cleanup time

Use genuine local monotonic clocks, never fixture wall time. Each process stores
its deadlines once; no cross-process timestamp comparison or new wire field is
needed. D and G enforce their own deadlines independently; the earlier effective
cutoff wins. Progress, retries, new phases, EOF and a second failure never reset
an existing deadline. Kernel/scheduling or process-control failure is unconfirmed
containment, not proof these bounds were met.

| Owner / origin | Fixed cutoff and action |
| --- | --- |
| ROOT, `r0` immediately before invoking the command | Absolute `r0+180s` outer cutoff; not a cleanup/pass oracle or a fresh 180s after D starts. If it preempts evidence/reap, report incomplete. |
| D, `d0` on driver entry before private-directory creation/spawn | Whole invocation ends by `d0+175s`, including setup, collection, test, shutdown, waits and final evidence. By `d0+170s` at latest enter bounded containment if not terminal, reserving the final 5s; no delayed child start earns a fresh whole budget. |
| G, `g0` on guardian entry before fork | Arm cutoff `g0+15s`; guardian hard ceiling `g0+170s` (=15+150+5), with containment no later than `g0+165s`. D's earlier independent limits still apply while alive. |
| D arm / G arm | D must commit its single arm by `d0+15s`; capture `da` immediately before its bounded arm write. G accepts/relays once before its arm cutoff; capture `ga` before relay. Case deadlines are respectively `da+150s` and `ga+150s`; failed arm writes do not start a retry window. Each includes collection, setup, all three Runners, call and fixture teardown. |
| Normal watchdog/exit reservation | Require `pytest_finished` received/validated by each supervisor's case deadline minus 1s. W begins normal stop/join immediately after sending it, with a maximum 1s from that join's start; actual normal W exit/reap must be observed by each supervisor's case deadline. Late finish/exit cannot PASS; the reserved second is **inside**, not after, 150s. W's local join bound never extends external deadlines. |
| First abort/terminal/timeout, local time `k0` | Immediately request only authorized containment; G's kill+actual-W-reap deadline is `min(k0+5s,g0+170s)`. D's abort-to-W-evidence/G-reap/final-result deadline is `min(k0+5s,d0+175s)`. These are shared windows, not a fresh 5s per signal, wait, W, G or retry. Failure to finish is unconfirmed; do not signal an identity already reaped. |

Reserve space for terminal/reap/final evidence **within** the existing 128-KiB
aggregate cap (8 KiB reserved; stop ordinary evidence at 120 KiB). Reserve is not
permission for oversized frames: every frame remains <=512 bytes. If a complete
bounded final record cannot be written/fsynced, retain partial evidence and
report incomplete, never overflow to claim completion. Existing 512-MiB scratch,
2-MiB/log and 50-ms monitoring remain overshoot-prone thresholds, not hard quotas.
Keep all exact private artifacts on every outcome; no deletion/retry/new worker.

## Qualification boundary

Required future tests: exact nine-phase PASS, omitted/no-op/raw checkpoints,
duplicate/out-of-order/late/zero-phase traces, released failed prefixes, repeated
progress without deadline extension, last-second teardown/join, report failure,
actual normal/86/SIGKILL wait statuses, parent loss and kill/reap failure. None ran.
Brainstorming kept this design-only; pending major approval and A1 qualifications
still block implementation/native rehearsal. No source or original spec changed.

Source pins: protocol `360889a658b7d2ff1b3295284d8937e622efbd5217282712d6a62755d60d8d00`;
signal addendum `46fbb8f563090baa8e2c8d0f364d9309c364a6e9c7c7e463dc27628321bb0fb4`;
A1 map `05df5d9d47faddfab9f3c3849532d70560541f39ce2b4a6f64931e5012af1027`.
