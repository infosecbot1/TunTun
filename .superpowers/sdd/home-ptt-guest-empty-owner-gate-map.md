# First offline Guest/PTT case: selected owner-to-gate map

Status: **source inventory/design prerequisite only; not implementation acceptance**.
This supplies the bounded A1 map requested by author self-review `166f1e58…` for
protocol `360889a6…` and signal addendum `46fbb8f5…`. Major approval, a distinct
reviewer and runtime qualification remain pending. All gates/captures described
as required below are proposed placements, **not hooks already implemented or
accepted**. The original protocol and signal addendum are unchanged.

Only allowlisted case `guest-empty` is considered:

```text
tests/integration/test_installed_guest_ptt_offline.py::test_installed_guest_ptt_completes_one_turn_with_real_sql_authorities[empty]
```

The shortest path keeps the real Guest/PTT graph and all its currentness,
consent, SQL/budget, SDK MockTransport, audio, safety-receipt and shutdown oracles.
It does not require owner-console work or positive enrollment. The current
fixture still uses `ApplicationPaths.create(tmp_path / "installed-tuntun")`
(`offline.py:146`), whereas production requires exact equality with
`ReleaseLayout.for_home(owner_home())` (`container.py:2786–2798`). V2's private
home/layout repair is still a prerequisite, not an observed successful startup.

## Identity and gate notation

Below, `offline.py` means the exact selected test module above. Other short
filenames resolve to the full source paths in the pin list. Line anchors refer
to those pins. `M` means W's original main thread. Actual thread identity must
be recorded/checked; source call topology alone is not qualification.

There are **three distinct real Runner roots** on the normal selected path:
`A = activate()` (`offline.py:561,606`), `P = probe()`
(`installed_live_cloud_production.py:326,367`), and `T = rehearse()`
(`offline.py:1096,1222`). Their installed accesses, engines, factories, loops,
executors and shutdown tasks must never be merged. Denote those exact identities
`A.access/A.E/A.F`, `P.access/P.E/P.F`, `T.access/T.E/T.F`; names are labels,
not manufactured runtime values. Setup and each independent readback have
their own engines. Synchronous borrowed reads may share `T.E`, never its
connection identity or disposal authority.

Required capture foundations for these selected identities:

- **Raw SQL:** retain the SQLAlchemy `Connection` receiver and exact engine
  before its real `__init__` can open native SQL. Chain the real `_native_capture`
  at `_bind_path_guard`, retaining exact native/guard/thread before later
  initialization validation. `owner_lockout_custody.py:76–146` demonstrates this
  ordering. It does not cover every earlier path-guard/DBAPI construction failure
  by itself; see gaps below. Fixture-authored raw SQL may use existing
  `owned_connection` (`native_terminal.py:194`) with its real same-thread close
  attempts, preserving migration and transaction semantics. Production/shared
  helpers are observed, not replaced with a second connection or extra retry.
- **Factory/original:** root the selected factory receiver before real
  `AsyncUnitOfWorkFactory.__init__` allocates its executor/locks; record real
  factory-returned originals before entry. Associate ownership at the actual
  selected `__aenter__` with its entered `_task_owner`, not the allocation task.
  In particular, do not copy the existing custody helper's factory-call task
  tuple unchanged as this graph's owner map.
  Record an attempted entry separately when cancellation/rejection clears
  `_task_owner`; do not manufacture successful entry/outcome. Track the genuine
  `_shutdown_task` and lazy `_loop` binding rather than predicting them.
- **Core:** retain the exact private-path acquisition receiver/registration and
  custody delta before `CoreProcessLease.acquire` can perform `os.open`.
  Production registers before open (`lifecycle.py:87–103`); observe its genuine
  cleanup, including acquisitions that never return. `state.core_leases`,
  populated only after success, is insufficient.

`R` below is an interval-local raw-release gate: actual wrapper/native/guard
release, no unresolved partial registration, and disposal only if that interval
owns the engine. `O(task)` is a **same-task** exit gate after the coroutine's
genuine cleanup: every original entered by that task has true terminal release
and complete transaction outcome, and its exclusive/publisher custody is
settled. It does not require another task's originals or the shared factory to
be closed. `F(phase)` is the enclosing final gate: all selected originals/raw
intervals, real factory shutdowns, Core registrations, genuine lifecycle/media
joins and phase task inventory are released. None of these names denotes new
production cleanup authority. An unproved gate must reach the proposed terminal
boundary on M before owner/Runner exit; merely raising fails that contract.
The full phase proof retains V2's actual closed factory/shutdown-task completion,
no active owner/locked transaction/publisher or terminal quarantine, exact
native guard release and exact Core registration outcome—not flags or task
absence alone. A terminal gate adds no cleanup retry.

## Selected lifetime table

| Interval / exact source boundary | Calling task/thread and selected identities | Before-effect/partial capture required | Genuine cleanup owner; last same-owner gate |
| --- | --- | --- | --- |
| Setup, migration, schema/cipher check, shared seed, provider review: `offline.py:524–559`; `migrations/env.py:15–72`; shared `_seed_installed_scope:24` | Synchronous pytest fixture on M, no asyncio task. Current migration creates its own engine; setup creates another. Every real wrapper/native/guard is distinct. No async factory or Core lease here. | Outer custody must start **before** identity context/migration, not only the current `try: yield` at 632. Capture migration-engine construction and raw opens. V2 may supply Alembic's supported `sqlalchemy_connection` inside `owned_connection`; do not claim current/proposed engine counts are identical. Root setup engine before any connect. | Migration `_run_on_connection` owns its actual transaction when none was supplied; shared seed owns its **internal** `engine.begin()` and commits on context exit; provider-review insert also commits. Gate each raw interval after its genuine context cleanup, before proceeding; final setup gate after actual engine disposal and before `asyncio.run(activate())`. Shared seed stays unchanged—wrap/observe its own interval, never surround it with a second SQL connection. |
| Activation: `offline.py:561–606`; installed build/close at `installed_live_cloud_production.py:205,228` | Real A on M, A.E/A.F and originals for policy/evidence reads/upsert. Native work runs on A.F's real executor thread. | Arm/register A inside its real coroutine before `_build_installed_access`; receiver-before-init factory/native capture covers access assembly and failure **before** `access` is assigned. Existing `build_access` appends after successful return only. | Real `activate` finally calls `access.close`; real failed construction calls `_close_installed_storage`. Gate failed-build cleanup in the same A invocation before propagating; after normal actual close require `O(A)` and `F(activation)` before A returns/raises. A sync fixture finalizer or a later loop cannot supply this boundary. |
| Timer seed: `offline.py:839–853` | **None for `[empty]`: returns at 853 before engine/factory/coroutine allocation.** | Record that the exact selected branch was reached; no timer-seed ownership may be invented. | No seed Runner, timer original, seed write or seed engine disposal. A2 must encode this deliberate no-op, not accept an accidentally skipped mandatory phase. Other histories and six recovery cases are outside this table. |
| Before/after timer snapshots: `offline.py:984–1005,1234,1237` | Synchronous test on M outside the three Runners. Each call owns a new engine, wrapper/native/guard and detached timers/audit tuples. | Separate per-call records before engine/connect; do not reuse setup/access records or a global “all originals released” helper. | Real connect context closes; real finally disposes that call's engine. `R` before return or re-raise, before the next phase. Preserve exact SQL/filter and equality. A future negative case's snapshot may coexist with deliberately retained parent ownership; this local gate must stay local. |
| Separate installed availability probe: `offline.py:1093`; `live_cloud_poc.py:110`; installed `probe:326–367` | Real P on M inside production's own `asyncio.run`, with P.E/P.F and activation policy/evidence originals. This finishes **before** T starts. | Delegating `_build_installed_access` observation enters before construction on P; selected `_InstalledAccess.close` observation retains the same access. Root P and arm after Runner installs its handler, before its first selected native effect. | Production probe catches read error, performs actual access close and then raises/returns. Gate in that same close/build-failure invocation before control reaches probe's return/raise. An observer around `live_cloud_talk_gate_available()` is too late: it sees only a returned false/error after Runner teardown. No suppression of its sanitized error/currentness checks. |
| Managed construction and raw startup schema: `offline.py:1100`; installed `start:638–680`; `container.py:2724,2786–2805,2894,4601,4188–4264` | T on M builds the provider-free runtime, T.access/T.E/T.F, real Guest container and exact Core lease. `Task1CapabilityStage.from_uow_factory` calls raw `T.E.connect()` synchronously on T/M, **not** in the SQL executor and not through UoW entry. | Root runtime/container receivers before initializers, factory as above, and Core acquisition registration before open. Raw capture is active before `_build_shared`; each `_sqlite_schema_names` and each actual revision-read connection gets its own interval record. | `_build_shared` genuinely releases its lease on build failure. Each raw schema helper must have `R` after its own context cleanup **before** returning/raising to the builder; a gate only after whole `build_guest_ptt` is too late to stop propagation through its lease cleanup. Borrow T.E: do not dispose it here. Three schema-name scans are source-mandatory; the two revision SELECT connections are conditional on table presence. Do not hardcode five native reads without observing branches. |
| Timer preflight and actual startup: installed `436–506,638–680`; `container.py:3643`; `lifecycle.py:528`; `ownership_reconciliation.py:80–186` | Preflight original is entered by T (still required with no timer history). Identity/prepared/revocation startup drains and budget recovery run on T unless their real source spawns children; periodic owners are separate tasks below. Same T.F, Core lease. | Record exact `preflight.original` before entry; all T.F entries, including startup inspection, are selected. Retain `_InspectionLease` before its real entry and exact original/lock context, not just SQL return. Capture raw private-lock intervals below. | Preflight's own actual exit/one same-owner rescue precedes further startup. Ownership `_inspect` uses its real up-to-three same-task `aclose` attempts and quarantine on failure. Startup/runtime owners retain their existing cleanup order; `O(T)` is only at T's eventual exit, not a new early retry. Missing-positive path must remain unavailable row/no positive files; after real inspection `_decide` returns no restore operation (`126–145`). No fake fence/enrollment or publisher to make it pass. |
| Private ownership locks during startup: `recovery.py:396–404,1132`; `fresh_mac_restore.py:83–99`; `_PositiveLease:85–114`; `ownership_store.py:204–251` | Two distinct synchronous lock contexts on T/M: restore replay **even with no journal**, then ownership inspection. Exact lock fd plus database-parent/root `OwnedDirectory` identities; inspection additionally has `_InspectionLease` and its original. These are not Core registrations or SQL natives. | Observe the exact selected context receivers/open results before later validation; include entry failure and partial directory/lock acquisition. `_PositiveLease` strongly registers before its context entry, but replay uses `OwnershipStore.locked` directly. Neither is covered by UoW/Core observations alone. | Actual `locked()` finally unlocks/closes its own fd and real directory contexts close. Required same-context exit gate before returning/raising to replay/reconciliation; never foreign-unlock or retry uncertain fd close. **Exact partial descriptor-release observation is not yet specified/qualified by the proposed primitives.** Empty SQL registry or absence from `_POSITIVE_QUARANTINE` alone is insufficient. |
| Consent-time raw readbacks: `offline.py:355–399` and transport construction | Synchronous `require_committed_consent` runs on the task that invokes credential lookup, SDK/transport creation or MockTransport response. Borrow exact T.E but own a new raw wrapper/native/guard each time. HTTP operations can be real provider child tasks; do not label every callback T. | Capture/check actual task and M-thread at each call; select by borrowed engine and exact callback interval. For a non-M or unregistered caller, resolve coverage before native open, not after it. | Real read context closes before detached tuples and events are appended. `R` inside this function before return/raise; **no** engine disposal or other task's original check. Preserve all three committed receipts and event ordering, >=6 snapshot oracle, actual three HTTP requests and all currentness rereads. |
| Managed operation and shutdown: `managed_live_cloud.py:159–244`; `production_ptt.py:356–472`; `offline.py:1106–1130` | T orchestrates; genuine SQL-owning and media children below use their own entered-task identities. Managed context/runtime cleanup runs in **`managed-live-cloud-cleanup`**, not T. Shutdown can create further real cleanup tasks and T.F._shutdown_task. | Before-effect task/native observations must stay installed through every child cleanup and final factory shutdown, including failed startup/partial admission. Record returned and failed-init client/transport/execution/boundary receivers, not only current successful-return lists. | Production first closes PTT execution/turn/media, then context and runtime; runtime stops container and closes access. Each SQL-owning child needs `O(child)` before completion; T needs `O(T)` plus `F(turn)` after authentic joins/cleanup and before `asyncio.run(rehearse())` exits. Existing success assertions are retained but cannot replace exact custody proofs. |
| Final detached SQL and fixture teardown: `offline.py:1289–1371,632–636`; identity helper `openai_runtime_identity.py:205–221` | Final readback has its own synchronous M engine/native interval; fixture teardown runs on M after all loops. No authority to re-enter a closed loop or close its retained original. Private artifacts belong to the supervised run directory, not installed state. | Observe final engine/connection before construction; scope extends through assertions, dispose, identity restoration and pytest monkeypatch teardown. Record teardown entrance even on call failure; setup failures precede current yield-finally. | `R` after genuine final connection close/dispose, before interval exit. Prove every prior phase released before identity/observer restoration. Existing teardown merely redisposes returned access engines; it is not cross-loop factory/original repair. Require actual pytest teardown completion and normal worker/reap evidence; retain artifacts per protocol, never delete DB/WAL/SHM to simulate release. |

## Real child owners: the distinctions the final turn gate cannot erase

| Selected owner family | Actual responsibility and last usable gate |
| --- | --- |
| Entered AsyncUnitOfWork vs native submission helper | `__aenter__:330–367` binds `original._task_owner` before lock/native entry. `_terminal_call:165` creates a different task executing `_call`/`run_in_executor`; its native exception/result must return to the original owner for real cleanup/recovery. Never hold that helper merely because **another task's** original is retained. Gate exact entered owner after its genuine finally, and record sync `UnitOfWork._native_terminal`/native worker identity before it is cleared. Source-release failure retains task authority even after native/lock release (`278–301`). |
| Exclusive/publisher operation | `run_exclusive_sync:693–760` has its own entered owner, future and optional `PublisherInvocation(owner, lease)`; native work is on the factory executor. Track separately from UoWs and require invocation/native completion and no retained quarantine before that owner's exit. The selected unavailable/no-positive reconciliation route returns before `run_fenced_restore`; zero publisher activity there is conditional source expectation, **not** permission to omit this pre-entry guard or fabricate a completed invocation. |
| Identity and budget workers/cleanup | `container.py:1439–1454,1511–1530` and `lifecycle.py:1317–1355` create real subject/search revocation and prepared-maintenance tasks (names are not unique identities). Budget creates `expired-budget-reconciler` (`lifecycle.py:562`), whose loop really enters SQL (`reconciler.py:128,374`). Production identity/budget stop paths cancel/join their own registered workers; separate `identity-maintenance-cleanup` and `budget-reconciliation-stop-cleanup` tasks exist (`container.py:1568`; `lifecycle.py:664`). Each task that actually enters T.F gets its own `O`; the production joining task does not become that original's owner. Preserve registry-discard callbacks but retain observation identities independently. |
| Guest session/admission/turn finalization | `live_voice.py:483–516` creates a real `capture_outcome` task for session operations, sometimes returning an exception as data. Session manager operations (`manager.py:605–641`) and coordinator barriers (`turn_coordinator.py:598–639`) create further real owners; failure admission has `installed-guest-cloud-admission-cleanup` (`installed_live_cloud.py:649`). `production_ptt.py:524` creates `reachy-ptt-turn-cleanup`; managed cleanup creates its separate task at `managed_live_cloud.py:209`. Gate based on each task's actual entries even if its error was captured in a tuple; don't infer SQL ownership from task name or a raised exception. |
| Offline ASR and media/PTT | Guest construction creates `OfflineAsrStatusLifecycle`; actual start creates **`offline-asr-status`** (`readiness.py:90–126`), even though this graph has no timer runtime/default offline voice stack. Real stop signals/drains it; retain its task before `_task` is cleared. The private boundary creates `offline-reachy-ptt:<turn>` before appending its bridge/process lists (`offline_reachy_ptt.py:263–324`); its `InMemoryPttProcess.close:236` closes the writer and awaits the exact Edge task. Core PTT has real reader/writer/heartbeat/input/provider and cleanup tasks (`session_supervisor.py:392,538,654`), with operation attachments (`operation_tasks.py:42–155`). Retain exact tasks and partial receivers; preserve their production/boundary owner joins and complete execution/safety oracles. Never infer “no children” from timer absence. |

Core profile checks deserve their own sub-intervals: before start, after start
and voice open call `_assert_installed_lease_held` (`offline.py:1009,1048`). Each
attempts the real original acquire and expects collision. The successful lease
list remains length one, but all **three failed contender registrations/fds**
still require genuine acquisition-cleanup proof before each assertion returns.
`require_held` rejection or a later successor lease is not exact descriptor proof.

## Uncovered intervals / acceptance prerequisites

1. **Current observation misses failed construction.** Returned-access lists,
   post-init runtime/container/client lists and post-success startup task census
   are not custody. Existing capture primitives need the selected phase-local
   adapters above. A factory initializer can fail after allocating its executor
   (`async_unit_of_work.py:492`) but before the caller assigns `uow_factory`.
   Preserve that exact receiver; if production cleanup cannot prove its release,
   hold rather than inventing partial-factory fields or a foreign shutdown.
2. **Pre-bind native and private-lock partial states remain unqualified.**
   `connection.py:313–343,488–556` allocates a path guard/reservation and opens
   DBAPI before `_bind_path_guard` capture. Preserve actual
   `SQLCipherCleanupError.connection/guard` and incomplete registration; absence
   of a capture callback is not proof of no native allocation. A selected
   before-effect guard/open-failure observation, and exact ownership-store
   descriptor cleanup observation for both contexts above, still require a
   concrete reviewed adapter. No generic fd sweeper, registry clearing or
   global filesystem lifecycle framework is implied by this inventory.
3. **Task creation/exit coverage is a new, unqualified mechanism.** Register
   each real task before its delegated body can enter selected SQL/raw/Core
   custody, preserving context/name/result and exact cancellation. Cover
   constructor failure, cancellation before the wrapper's first step and
   exceptional/exception-as-data completion. Do not claim an unstarted
   coroutine's finally ran. Existing `operation_tasks._gated_owner` is useful
   source precedent, not proof that the proposed loop guard composes correctly.
   Direct `asyncio.Task` fallbacks in lifecycle/session/coordinator/Reachy paths
   bypass a loop task factory. Selected UoW and exclusive pre-entry denial is
   containment, not successful fallback coverage; raw schema/consent/native
   entries also need registered-caller checks before allocation. If a genuine
   selected fallback needs such entry, stop for the already-declared review
   checkpoint rather than globally patching Task.
4. **Failure fallback currently violates the proposed ownership contract.**
   `offline.py:1212–1220` cancels/gathers `all_tasks() - preexisting_tasks` and
   can close all returned accesses on T. A census is evidence, not cancellation
   or cross-loop cleanup authority. Replace only this selected harness fallback
   with genuine already-identified owner cleanup/joins; if release remains
   unresolved, retain/hold before task/Runner exit. Do not run the old fixture
   to obtain RED or let Runner shutdown make its census assertions pass.
5. **Main-thread/signal qualification is still open.** Source routes roots,
   raw startup reads and synchronous fixture intervals through M; native SQL
   executor callbacks must only record and chain custody, leaving the terminal
   decision to the actual asyncio owner on M. Verify this and signal-handler
   compatibility on the selected graph. The addendum protects only after its
   terminal latch. A repeated SIGINT before that latch can still interrupt real
   Runner/cleanup; this map does not prove that path reaches every gate without
   unwinding. Do not silently claim universal forced-interrupt containment or
   suppress normal cancellation to close the gap.
6. **A2 and genuine release evidence remain separate gates.** Required three
   Runner roots, observed setup, two timer snapshots, raw startup/consent
   intervals, final readback and teardown cannot be replaced by a zero-phase
   successful trace. Exact nonvacuous counts/branch obligations, phase nesting,
   deadlines and all external kill/reap qualifications remain to be specified
   or proved. Add the missing-positive SQL revision-zero/unavailable and absent
   `intent.json`/`ready.json`/`closed.json` oracles from V2, while allowing the
   legitimate private lock files. This selector does not qualify the six
   retained-timer cases; their same-task recovery must remain unchanged later.

These are bounded home-worker qualification requirements within the existing
six-file ceiling, not authority to redesign production lifecycle or expand the
home milestone. No current installed/Reachy/provider or attended-play gate is
discharged by this source inventory.

## Read-only source pins

SHA-256 checked for this inventory; paths are relative to the
`live-cloud-production-composition` worktree. No Python/import/static/test/native/
Git/network/installed execution or source edit occurred; only shell reads/hashes
and this Markdown addition.

```text
360889a658b7d2ff1b3295284d8937e622efbd5217282712d6a62755d60d8d00  .superpowers/sdd/home-ptt-isolated-worker-terminal-protocol-design.md
46fbb8f563090baa8e2c8d0f364d9309c364a6e9c7c7e463dc27628321bb0fb4  .superpowers/sdd/home-ptt-terminal-signal-policy-addendum.md
166f1e58d02fdac406f08eb45874a02750813085b006ccea857d0dcd224513ea  .superpowers/sdd/home-ptt-isolated-worker-terminal-protocol-self-review.md
3cdccb5e8ab851c8a92b08af1f12390ac3d8f2994a1e73a66eefa04bc1a85ee0  tests/integration/test_installed_guest_ptt_offline.py
b85e30c2c4f58e5a65c213b6927e95a0a3035f83fc023f2f305a4cb4d1309389  tests/integration/test_installed_live_cloud_context_sql.py
3079bbc2cabf02a2e321294894f382958e3a30d77db41488d1c6a2eb7079de58  tests/fixtures/offline_reachy_ptt.py
329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97  tests/fixtures/owner_lockout_custody.py
b176be55f1b771d8af7fe10de2a8ab0362dc98125db148b47989c3f0e8c6ce1f  packages/testing/src/tuntun_testing/openai_runtime_identity.py
abeb8267c5fe509a69e66501d96e4f028a7bd1d4c2cce33b7e9855e1b18f8886  apps/core/migrations/env.py
16c3f487830e53847588dbe22369cd21335d7724f2b841ee91bfee579097eb4c  apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py
0ffd0caeb1e100a8d96f557e15087da0b4c86bbda2f8fc2cffa8c5c579a2cf24  apps/core/src/tuntun_core/bootstrap/installed_live_cloud.py
820dd62834bb628d76ebec809a959cc70f97622a7a79c9ab26e0cfcf302d0752  apps/core/src/tuntun_core/bootstrap/container.py
90d6056f0dc81b211fadad3b019da38eddfc10e9268851a3bb5dee6e8f811eb7  apps/core/src/tuntun_core/bootstrap/lifecycle.py
28a69e9104617b59b6a0dada387df1f2569bec4e95081c06a5207000633877de  apps/core/src/tuntun_core/bootstrap/managed_live_cloud.py
019cb31e7c472f2f8ec8b3c268ff99d94c7b6a66916a88eab92ec80c3788edfc  apps/core/src/tuntun_core/bootstrap/live_cloud_poc.py
7c1bd1ca6f88a2bcc0c6da87151b2e2466d6b7f6694fead56d0ed7a0e3849426  apps/core/src/tuntun_core/bootstrap/live_voice.py
6a0fb07c17dc1297c222b8e721dae92d2bb173c622d546642bab6e29bc6e8963  apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py
cbe3b60c4081544db6fa2c3095a1427b44e86948daa693109fc3bdcbc9f96687  apps/core/src/tuntun_core/adapters/sqlcipher/native_terminal.py
d53af3a2a6130804e4008e093052cd7bc25e9feda5c1a26ea49657d529380bb6  apps/core/src/tuntun_core/adapters/sqlcipher/connection.py
57b8e37817621e6234162b7bc99c49fc56a4530b08dfd1f7b2b62a50458b1f46  apps/core/src/tuntun_core/adapters/sqlcipher/engine.py
b00ee41d8c2a8ba6f8cdd7fde7a3d1e400a38e84b6ba75f1de139c940821dec0  apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py
3296d5614e1c4bad48a8f5d159aaf028075f6cba9a4ef1952c05d20eabb8779c  apps/core/src/tuntun_core/adapters/sqlcipher/ownership_reconciliation.py
901a39cd0115b66a9680a9959529a9c8efb2fcb00d3c65b966389e17ca15f849  apps/core/src/tuntun_core/adapters/sqlcipher/fresh_mac_restore.py
4c2da77602c84f99d1f03b304cc6d780628c18ddfdfe3531ab83ccfc100d3817  apps/core/src/tuntun_core/deploy/installation_ownership.py
9a3f136219bdf9b65da34448e27a8a37c2932f2f0529e303dcb6758a295ff396  apps/core/src/tuntun_core/deploy/ownership_store.py
a4161561329711d9a83e5e2c1d9751750b0343b414c40b25388470ddb6b21e76  apps/core/src/tuntun_core/offline/readiness.py
0914f8b58a49f1cbca8cea2afe0e0ebb53ff00a34671ca7058f70b78847c7c28  apps/core/src/tuntun_core/adapters/reachy/production_ptt.py
a8a83158b987e8e305898ec3f2fb633cc6e6277c2b72c4be70be59f658b50800  apps/core/src/tuntun_core/services/poc/operation_tasks.py
41a00ebd5b0f795791ddbc48c1ad62589add7076441d25ca9e3fb5935f7a7e3f  apps/core/src/tuntun_core/services/poc/session_supervisor.py
948947986f587554d976ecf250d420eefb868cf59962375586a3244fb57d088d  apps/core/src/tuntun_core/services/sessions/manager.py
977cae8403194e49e468a768d26f6350679a02a206b483216e89318be18bd04f  apps/core/src/tuntun_core/services/sessions/turn_coordinator.py
6b5af4d03205cd6bd875905e9a76f8740c39b59b1b7b14bc2b0d21b59b415cc1  apps/core/src/tuntun_core/services/budget/reconciler.py
bcb1d86f597650d426e16c3b8516261f6bf8e004be07c1f7232e42f7ab03c0a6  apps/core/src/tuntun_core/services/data_lifecycle/recovery.py
```
