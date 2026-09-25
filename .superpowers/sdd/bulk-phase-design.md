# Conditional finite bulk phases — design only

**Not approved for application.** ROOT reports measured diagnostic2: terminal `9b59b4` / session29186, exit1, two failures in29.15s; both cases emitted seed_start → seed_callback_complete → seed_committed, then cumulative timed out before verified_read_complete and duplicate inside selection after committed seed. No cleanup notes/teardown errors were reported. ROOT's timestamp/sub-read measurement remains pending.

This supports a completed-setup/read boundary but does **not** yet prove an independent complete read fits10 seconds. No cap increase, source change, Python/import/static/native/Git action is made here.

**Subsequent measured evidence, still no repair approval:** ROOT reports terminal `e450a7` / session50082, exit1, one failure in15.97s. Seed starts260015.099556; callback ends260020.815090; committed/released marker260020.872240; read enters260020.872293; first data260022.075585; authenticated selection260028.202039; support completion marker absent. The measured seed interval is about5.77s. Reader entry through first data and authentication already takes about7.33s, before support loading and cumulative final reauthentication. Therefore splitting at seed completion alone cannot be presumed sufficient for a complete reader under10s. The absent support marker does not prove the support SQL itself is slow: cancellation may first be delivered at its await after synchronous authentication. Full-read admission below remains unproved. ROOT is restoring diagnostic prints/imports and has approved no bulk deadline/count/phase change.

## Admission gate

Only consider this design if timestamps establish: (1) the entire existing setup phase commits/releases within its unchanged10-second worker allowance, and (2) each complete required original read, including authenticated selection/support/final verification where originally present and rollback/exit, fits its own unchanged allowance with a credible margin. Aggregate elapsed exhaustion is the candidate, not established root cause.

If one complete original read itself exceeds the bound, this phase design cannot fix it without another decision. Do not split that read, preauthenticate/cache results, move its synchronous work outside the tracked worker, or weaken signature/limit assertions.

## Existing accepted transfer evidence

The already accepted producer `test_actual_child_authority_insert_rolls_back_with_failed_evidence` at L1520–1559 does exactly this outer coordination shape:

1. `prepare()` returns the real composed child runtime namespace through `_canonical_await`.
2. The caller runs `require_owner_observation`.
3. A later separately tracked `exercise()` uses the same namespace/factory/runtime.
4. Both workers settle, with no UoW/native handle transferred.

Actual `_canonical_await` returns `worker.result()` only through a finally that awaits `_settle_worker`; settlement requires worker-owned original release. It does not apply the primitive `run_sync` data-result boundary to the ordinary async worker result. Explicit `require_owner_observation(case.custody)` after every phase additionally proves all recorded native/path/SQLAlchemy release and rejects sticky errors.

The factory is event-loop-affine, not permanently bound to the first canonical task. `_claim_transaction_owner` requires no active owner; release clears it; each later `factory()` constructs a **new original** for the current task. No original is moved between tasks. The phases stay on the same event loop and existing one factory/executor/engine.

## Precisely permitted carry values

| Value | Why it can cross a settled async phase boundary | Constraint |
|---|---|---|
| Existing accepted `production` namespace | Ordinary composed factory/identity/runtime/keys/clock collaborators; accepted child prepare-return is a direct source example | No engine proxy, new graph, registrations, active UoW, coroutine or task inserted into namespace; reuse identity/factory objects unchanged |
| Original `ApprovalRequestEvidence` | Actual frozen/slotted data class with UUIDs, dates, enums, scalar/nested evidence values; no connection or task owner | Already authenticated original, not reconstructed/fabricated to reduce work; used for exact later receipt/update bindings |
| consent/grant UUID | Exact detached UUID data; already allowed out of native callbacks | No grant authority claim; still original historical-support identifier |
| results tuple | Immutable tuple of original deterministic UUID1..128 | Keep exact order and contents |
| request envelope, if genuinely needed | Detached payload/key/MAC scalars from accepted sealed-read helper | Do not transfer a Row/Result or use this as a reason to skip real verification |

Native callbacks remain restricted independently: cumulative setup returns None; duplicate setup returns its grant UUID only. The later **async setup phase** assembles the namespace/data carry tuple after native original exit. This does not authorize returning the namespace/model from a native callback.

## Fixed cumulative schedule — False2 phases, True4 phases

**Phase1 setup:** Compose once, stage actual external and memory requests, run the entire original bulk seed in its one committed transaction. After commit/release, return `(production, original)` from the async phase. All requests/clones/source dicts remain local to its callback. No signatures/preparation are repeated in later phases.

Caller receives tuple only after settlement, then observes custody.

**Phase2 complete initial reader:** Call unchanged `_accepted_snapshot_read(production)`, retain all six exact2050/2046/4096/1027/1023 and uniqueness assertions within this phase, and return None. Observe custody after settlement. For False this completes the test.

For True only, **Phase3 original second mutation:** Execute the entire existing add-receipt transaction, using carried immutable `original` for exact IDs/timestamps, commit and release; return None. Observe custody.

**Phase4 complete overflow reader:** Retain original ValueError scope around unchanged full reader; return None only after expected denial and original rollback/exit. Observe custody.

There is no interphase open read, partial seed or altered transactional snapshot. This schedule places workers only at preexisting finished original boundaries. The extra declared total phases are explicit; it is not a deadline reset concealed inside a loop.

## Fixed duplicate-page schedule — four phases

**Phase1 setup:** Compose once; real accepted enrollment stage (including original separate consent commit); exact deterministic results; full original atomic bulk seed. After native callback returns grant UUID and commits/releases, async setup returns `(production, consent, grant, results)`.

Observe custody after settlement.

**Phase2 complete initial selector:** Run the original selector-only reader on one owned original, retain selection3839/3711/exact results+grant checks, finally rollback/exit, then original support257/exact enrollment-set assertions. Return None. Do not add final full-history verification. Observe custody.

**Phase3 original second mutation:** Insert exact unseen enrollment UUID129 with carried consent/grant and existing production graph in the original separate committed transaction. Return None and observe custody.

**Phase4 complete overflow selector:** Run that same real selection/support reader with unchanged exact `owner_approval_snapshot_support_overflow` ValueError scope, on one new owned original with finally rollback. Return None and observe custody.

The async `select_support` function may close over the carried detached values and runtime, but allocates its own owned original on each current phase task. It cannot retain an original between calls.

## Invariants and failure behavior

- Passing stage-one2 cases need no change.
- Every phase uses existing `_canonical_await` unchanged; no nested canonical tasks, executor relocation, new timeout or retry.
- Same factory/engine/installation/keys/clock and exact row history persist across phases; no additional seed or reconstruction. The fixed clock is not advanced.
- Each successful phase finishes its original transactions before return; all reads retain their original one-UoW sequence and exact failure/assertion semantics.
- Failure or timeout stops the schedule. Never resume with partial data, retry uncertain commit, or start a successor while cleanup is unresolved.
- No phase uses `create_task` except the existing canonical wrapper. No connection/UoW/Result/Row crosses phases. No fixture cleanup or production API changes.
- Longer total wall time from several bounded workers is an explicit test execution design change requiring ROOT approval after measurements, not automatically authorized by prior one-worker approval.

## Source basis

Read accepted child multi-phase example, actual `_canonical_await`/`_settle_worker`, `require_owner_observation`, factory event-loop/current-owner rules, frozen `ApprovalRequestEvidence`, and current bulk transaction boundaries.

Pins: producer `7b3bc4fa730e7f0313a2bb136205eafa464b3cb6a331bef3a8337064a3617b36`; async UoW `6a0fb07c17dc1297c222b8e721dae92d2bb173c622d546642bab6e29bc6e8963`; approval evidence model `7e37c810a9c2cea80465055087a5e10942af82e59dfd86cc58ff8462c902d6fa`. Snapshot source is under ROOT-only temporary diagnostic instrumentation; no diagnostic prints are proposed for final source.

Next gate is ROOT's timestamp evidence, then explicit design decision and complete exact reviewed proposal if the admission condition is satisfied.
