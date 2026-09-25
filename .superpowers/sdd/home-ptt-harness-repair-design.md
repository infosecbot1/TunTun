# Minimal current-source Guest/PTT harness repair

2026-09-25. SOURCE-ONLY PROPOSAL; not implemented or execution-qualified.
Only this Markdown was written. No Python/import/static/test/native/installed/
Keychain/provider/network/hardware/Git operation occurred. Relative paths refer
to the live-cloud-production-composition worktree.

## Recommendation and scope

Repair the existing installed rehearsal locally, preserving its actual
`run_live_cloud_reachy_managed` → Guest/PTT production builder → startup → guest
disclosure/consent → SDK/provider boundaries → Core/Edge conversation → managed
shutdown graph. Do not migrate it onto `lockout_case`, borrow its factory/lease,
or make owner-console work a prerequisite.

The minimum coherent change is:

1. Construct the temporary layout through real `ReleaseLayout.for_home` and
   bind the production caller's account-home seam to that exact private home.
2. Add one PTT-local observation ledger covering all existing sequential access
   lifetimes, synchronous opens, partial allocations and real production lease.
3. Add a PTT-local proof gate immediately before the existing `asyncio.Runner`
   context exits. It permits normal loop shutdown only after observed release;
   it does not replace `asyncio.run`, execute a turn on another owner, or perform
   native recovery.
4. Move fixture-owned synchronous opens onto existing `owned_connection` where
   the caller owns the transaction; retain and observe genuine production opens
   rather than replacing their SQL or cleanup behavior.

These are test-lifetime changes, not product architecture. A generic multi-owner
runtime, new production lifetime API, new installation issuer, family enrollment
producer or HTTP fixture phase is unnecessary for the existing guest oracle.
The larger HTTP design remains separate and its pending approval is not reused.

## Exact private layout and authority distinction

Use a private `tmp_path.resolve() / "account"`, real
`ReleaseLayout.for_home(test_home)`, and real
`ApplicationPaths.create(layout.root)`. Create required directories using the
existing private-path constructors. Keep the provider identity context and its
current fixture secret values; the PTT database key already matches its database
secret (`bytes([1]) * 32`). Enter that context once, with no nesting/concurrency.

Patch only `container_module.owner_home` to return the exact test home; preserve
the real `ReleaseLayout.for_home`, `ApplicationPaths` type, revalidation and
root/data/database equality checks. Keep installed access's existing private-root
seam and provider/keychain boundary doubles. Do not change `$HOME`, account data,
`ClosedEnrollmentAuthority`, its `installed_intact` literal, or its verifier.

There is an important narrower route than the HTTP issued-install proposal:

- Real migration `0024_installation_ownership.py:76–83` inserts the canonical
  `unavailable`, revision-zero row. The original PTT seed adds household, owner
  and device rows but neither positive ownership records nor enrollment closure.
- The real startup reconciler is reached by this started production graph.
  `adapters/sqlcipher/ownership_reconciliation.py:139–146` explicitly returns
  without positive account/signing inspection for `unavailable` plus absent
  intent/ready files. Preserve and observe that branch. Do not patch reconcile
  into success, seed eligible state, or publish a synthetic enrolled fence.
- `container.py:4540` composes `GuestSessionConsentService` from the actual raw
  identity factory/audit/signer, separately from the family mutation scope.
  `installed_live_cloud.py:684` resolves the actual owner/device SQL projection.
  A constructed `installed_intact` authority is not proof that its enrolled-scope
  verifier ran or passed.

Add precise observations that the migration-created ownership row remains
unavailable and that no intent/ready/closed record is introduced by this bounded
normal turn. A normal ownership lock directory/file can be created by actual
startup; that is expected temporary fixture state. Retain the original owner
seed/guest consent oracles. This qualifies guest operation on the same synthetic
unavailable-ownership setup, not genuine installed enrollment or household
recovery. If current execution reaches a positive installed-scope requirement,
stop at that real denial; do not invent issuance or call it the expected oracle.

## Resource map: retain the existing separate lifetimes

| Existing interval | Actual owner and obligation |
| --- | --- |
| Migrate/schema check/scope/provider-review seed | Synchronous fixture caller; original native/wrapper and explicit commit/rollback complete before proceeding. |
| `activate()` | Its own real installed access/factory/executor and existing `asyncio.run` task/loop; signed SQL activation commits and actual access close finish before loop exit. |
| Timer-history seed when requested | Its own temporary factory and existing loop; actual timer service, commits and original fixed clock unchanged; engine disposal remains in the outer synchronous owner. |
| Installed evidence probe inside `live_cloud_talk_gate_available()` | Actual `_run_without_active_loop` and `asyncio.run`; distinct installed access/factory, policy/activation reads and actual close. |
| Managed turn or timer-failure exercise | Actual installed access/factory, real production-acquired Core lease, full graph, tasks, physical/provider boundary objects and original managed cleanup. |
| Consent-time reads, timer snapshots and final ledger readback | Short synchronous read owners on the same private DB; each read owns and releases only its own connection. Some timer snapshots intentionally occur while another original is retained. |

Do not merge these factories, transplant their repository registrations, reuse
closed objects or transfer one original between loops/tasks. Tag exact instances
by interval and loop, not by class-name/count alone. Keys may remain immutable
test data after their originating access closes; a closed factory may not.

## Small new helper: PTT observation ledger

Proposed file: `tests/fixtures/installed_ptt_custody.py`. Its only consumer family
is the two existing PTT integration modules. It owns observations and retention,
not database authority or production cleanup.

Reuse the proven patterns in `tests/fixtures/owner_lockout_custody.py:32–208`:
register the fixture before its first migration/open; root pending receiver,
engine, native, guard and SQLAlchemy wrapper before fallible validation; chain
the existing native-capture callback; verify actual release postconditions.
Do not alter that shared helper. Its one-main-engine/one-factory rule and final
database unlink make direct reuse unsuitable here.

The new ledger needs the following finite records/hooks:

- Engines returned by each fixture/installed engine constructor, with exact
  private database binding and real disposal observation. Root a construction
  record before calling the constructor; an exception cannot erase its inputs.
- `AsyncUnitOfWorkFactory` receiver before real `__init__`, initialization result,
  exact engine, loop, actual executor/shutdown task and each original. A partial
  constructor is retained, never promoted to initialized or closed.
- Originals before entry, their actual entering/owning task, loop, and actual
  terminal/outcome fields. Construction task is diagnostic; native ownership is
  not inferred from it if entry occurs elsewhere. Chain genuine methods unchanged.
- `Connection.__init__` receiver before native allocation, and exact
  `QualifiedSQLCipherConnection`/guard at binding, including constructor failures.
  Observe before delegating the bind so a pre-bind exception cannot hide the
  raw original. Preserve the production `NativeTerminal` capture/exception path.
- Actual runtime/container receivers before delegated initialization, returned
  access objects, complete versus partial graph, and real Core lease receivers
  before acquisition finishes. Existing production Core lease custody already
  roots partial descriptors; inspect it, never acquire or return a substitute.
- Actual startup ownership-inspection leases and their production retention
  registry. No leftover fixture lease may disappear merely because its SQL
  original closed. Keep graph/task/provider/boundary references until the phase
  proves completion.

Registration hooks must select this fixture's exact path/engines and chain the
methods captured at installation. No process-wide return substitution or
mutation of real factory/quarantine/lease/native registries is allowed. Preserve
test-local timer fault observers layered afterward.

Postconditions are evidence, not flags: original terminal release plus complete
transaction exit; native `_path_guard is None` and original guard reservation,
registry and parent release; initialized SQLAlchemy wrappers actually closed;
factory truly closed, no active owner/lock or quarantine and completed genuine
shutdown task; production Core registration actually released with no retained
custody; no outstanding startup positive lease. `engine.dispose()` or a wrapper
closed flag alone cannot supply the proof.

Two scopes of proof are required. A read/snapshot boundary checks **its own new
native/wrapper records**. At an entire phase's end, all resources belonging to
that phase must be terminal. In particular, do not apply the shared helper's
global-zero check before every timer snapshot: the six persistent-cleanup cases
deliberately snapshot while the original timer guard still owns resources and
the Core lease. Their independent read must not drain, replace or conceal it.

If an observer finds unresolved lifetime, latch a permanent fixture failure and
retain exact objects before diagnostics. Deny subsequent fixture native opens;
never clear quarantine, reopen registries or manually close a foreign original.
The fixture finalizer must fail even if the body catches the primary exception.
Retention is not a passing cleanup result.

## Existing primitives for synchronous SQL and shutdown

Use `adapters/sqlcipher/native_terminal.py:195` `owned_connection` for locally
authored fixture opens. It retains exact originals, retries through the existing
bounded native terminal and preserves primary errors. Supply the ledger's
retention callback; keep its own `_unscoped_originals` behavior untouched.

For migration, create/register the real setup engine and pass an actual owned
SQLAlchemy connection through Alembic's existing `sqlalchemy_connection`
attribute (`apps/core/migrations/env.py:47`). Do not open a transaction first:
the unchanged migration runner must own its original BEGIN/commit behavior.
Keep the head/schema/cipher checks. For other setup/readback connections,
preserve the original SQL, values, ordering, transaction grouping and
commit/rollback oracle; detach results before the context exits.

The shared `_seed_installed_scope` currently owns its `engine.begin()`. Keep its
source untouched: invoke it under the ledger's already-active wrapper/native
observer and verify the resulting interval. A swallowed native-close error must
remain nonpassing and retained. Do not add a general engine proxy merely to
change this helper's call signature. Production builder schema reads at
`container.py:4245–4265` similarly remain genuine and observed.

Normal production cleanup remains `runtime.stop()` / `access.close()` under the
existing actual owners. On an unexpected body failure, cleanup already owned by
the still-running phase may be attempted using its existing APIs and ordering.
An unresolved original prevents downstream destructive cleanup. Never run a
fallback native close or shutdown on a new task to make the gate pass. Keep the
timer test's explicit fault removal and same-original-task recovery in its
current `finally`; do not add an extra close before its failure-count assertions.

Move the outer fixture protection before setup allocations. Undo private
observers and remove the ledger only after all phases and disposal prove release.
Do not unlink the DB/WAL/SHM in this helper; ordinary temporary-directory lifetime
remains outside it. On failure, retain exact paths/objects and the first error.

## Small new helper: guard the existing Runner exit

The local `.venv/pyvenv.cfg` identifies CPython3.12. Source inspection of its
`asyncio/runners.py` confirms `asyncio.run` uses `with Runner(...)`, whose
`__exit__` calls `close`; `close` cancels remaining tasks and then closes the loop.

Use a fixture-scoped delegating observer at `Runner.__exit__`, with root-before-
initialization observation of Runners used in explicit PTT phase intervals.
Do not patch `asyncio.run`, replace `_run_without_active_loop`, subclass Runner,
or merge loops. The context-exit signature supplies the exact primary exception,
avoiding exception reconstruction.

Before calling the real exit, retain the exact Runner/loop and remaining tasks,
then require loop-bound factories/originals, actual owned runtime/boundary work,
and leases to be terminal. A synchronous engine intentionally owned outside that
loop need not yet be disposed, but it may not retain an open native connection.
Final fixture proof checks its later disposal. Detect unrecorded pending loop
tasks as failure too; merely dropping the known task list is insufficient.

If proof succeeds, delegate exactly once to the original Runner exit. If it
fails, do not invoke automatic cancellation/loop close: retain the Runner and
ledger, latch the fixture failure and propagate the same original exception
with a content-free note; if there was no primary, raise a content-free harness
failure. Return no successful cleanup acknowledgment. A later fixture finalizer
must report the latched error even if a test caught that exception. No follow-on
native selector may start in that retained process.

This is failure containment, not a recovery scheduler: a completed foreign task
does not regain native authority. ROOT's existing finite isolated process
supervisor is the final boundary for an unrecoverable retained lifetime. Such a
run is nonpassing. Native failure cases must not rely on a normal loop teardown
or process exit to count as successful release.

The old `_rehearse_installed_guest_turn` fallback's blanket final cancellation
must therefore be gated: preserve the original primary and existing owned API
cleanup, but allow final task cancellation/join only when it cannot abandon any
registered native original or production lease. Do not change normal-success
observations before cleanup or the production cancellation behavior. The same
guard must cover activation, installed probe, timer seed and all timer exercises,
not only the positive conversation.

## Preserve the actual oracles and add only harness qualification

All four complete-turn histories, both timeout/EOF regressions and all original
timer matrices retain their SQL rows, request tuples, consent-before-credential
ordering, real SDK/adapters, immutable resources, frames, safety receipt/ACK,
budgets, context closure, failure identities, close counts and timing assertions.
Keep the fixed historical test clock and separate wall-clock resource-currentness
claim. No larger deadline or expected-failure conversion.

Observe the genuine started offline-ASR status lifecycle, which has no recognizer
bound on this Guest/PTT graph. Its status task is expected and must end normally;
its model probe/future must stay absent. Do not apply the unstarted-HTTP design's
no-task rule or silently suppress this production lifecycle.

Before any migrated native selector, source review and nonnative harness controls
must establish: separate loops/factories remain separate; exact primary survives
Runner denial; apparent success with a retained original becomes nonpassing;
partial constructor/native-wrapper registration is retained; an independently
released snapshot is allowed while another original is retained; final global
release still fails; no registry mutation/manual close occurs. Use controlled
objects for these harness tests without presenting them as native proof.

Then ROOT may qualify the repaired existing `[empty]` complete-turn selector,
followed by all four positive histories, the two original cleanup regressions,
and the entire original timer-isolation matrix under its existing bounded native
process controls. Persist real source pins/results. A passing contained fault is
only its existing negative oracle; full successful turn still needs its own
positive assertions. The historical334 command remains unsuitable as a blanket
selection because other native fixtures are outside this repair.

## Proposed file scope and decision boundary

- New `tests/fixtures/installed_ptt_custody.py`: the local ledger, delegated
  observers, phase proof and Runner-exit guard described above.
- `tests/integration/test_installed_guest_ptt_offline.py`: exact private layout,
  early fixture protection, observed/owned setup/readback intervals, phase tags
  and failure-only fallback containment. All original test oracles remain.
- `tests/integration/test_installed_guest_ptt_timer_isolation.py`: explicit phase
  registration around existing sync run boundaries, preserving original bodies
  and same-task recovery.
- A small separate nonnative test module for the new harness's containment
  boundaries; no migration of shared owner fixtures or production sources.

The private-layout adapter, added observations, use of existing NativeTerminal
and a refusal-before-Runner-exit gate are bounded local test decisions. They
still require a complete exact proposal and independent source review before
ROOT authorizes runtime; this document does not grant that release. No new user
choice is identified merely to preserve this already-authorized guest rehearsal.

A genuinely larger decision is needed only if implementation instead requires
new shared fixture/factory ownership, new persistent cross-loop recovery,
production stop/lease semantics, authority/provenance changes, or a positive
enrollment/issuance claim. Stop and specify that concrete expansion if found.
Installed inspection, credentials, cloud, commissioning, attended microphone/
speaker/Stop and the user's VPN action remain separate permissions and evidence.

## Source lineage

The current PTT/container/helper pins are in `home-ptt-current-source-audit.md`.
Additional freshly read SHA-256 pins for this proposal:

```text
cbe3b60c4081544db6fa2c3095a1427b44e86948daa693109fc3bdcbc9f96687  apps/core/src/tuntun_core/adapters/sqlcipher/native_terminal.py
90d6056f0dc81b211fadad3b019da38eddfc10e9268851a3bb5dee6e8f811eb7  apps/core/src/tuntun_core/bootstrap/lifecycle.py
abeb8267c5fe509a69e66501d96e4f028a7bd1d4c2cce33b7e9855e1b18f8886  apps/core/migrations/env.py
329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97  tests/fixtures/owner_lockout_custody.py
17f33038a19355005a14e558b9919acc3f9529a259861ff662f33c0466edeabc  tests/owner_lockout_support.py
3296d5614e1c4bad48a8f5d159aaf028075f6cba9a4ef1952c05d20eabb8779c  apps/core/src/tuntun_core/adapters/sqlcipher/ownership_reconciliation.py
3a390929219fee081dd1d6b24bf74599f66bfea8646134cecf318896c97b807c  apps/core/migrations/versions/0024_installation_ownership.py
4c2da77602c84f99d1f03b304cc6d780628c18ddfdfe3531ab83ccfc100d3817  apps/core/src/tuntun_core/deploy/installation_ownership.py
9a3f136219bdf9b65da34448e27a8a37c2932f2f0529e303dcb6758a295ff396  apps/core/src/tuntun_core/deploy/ownership_store.py
```
