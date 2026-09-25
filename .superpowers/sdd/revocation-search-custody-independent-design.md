# Optional accepted search custody — independent design review

## Recommendation and approval boundary

Recommend one explicit **`search_identity_inputs`** phase in the existing `lockout_case`, backed by one optional search record in the existing owner custody. The name deliberately promises process/session ownership inputs, not a completed search operation or family qualification. Reuse the existing identity-base setup and exactly one accepted main engine/factory; do not wrap it in a second database fixture.

This is a proposed internal fixture lifecycle extension, not an approved implementation or runtime action. It needs ROOT's coherent source/test review before application because cleanup ownership is material. Under the stated standing permission for small internal work, it introduces no new product decision: it owns an additional real lock descriptor for the same isolated scratch database. A production lease-policy change, installed/home operation, weaker process/subject proof, synthetic cleanup-success claim, new native owner/factory or expanded provider/robot claim would be a materially different change requiring separate authority. None is needed or recommended here.

The input correctly identifies the missing custody capability. The smallest sound design is **not** an outer `async with lease` or a test-local process lease. Those would release after a closer which may already have removed custody or returned with retained errors. Reusing the separate search `_database_at` fixture is also unsuitable: it creates/migrates another store and owner, exposes additional factories, and acquires its lease later than required here.

## Source findings

Read the full current owner-custody helper, `CoreProcessLease` implementation and `_SearchProcessBinding`; relevant accepted support setup/worker/finally paths; existing/new-subject capture and close routines; borrowed-capture terminal checks; and actual session/turn finish paths. No Python, import, runtime, Git or lease acquisition occurred.

- `owner_lockout_custody.py:28–64` roots custody before observations/native dispatch; `:162–207` positively proves originals/native/connection release; `:323–368` is the **only** current terminal factory/engine/unlink/custody-removal chain.
- `owner_lockout_support.py:214–252` roots canonical work, joins/cancels only that actual worker, checks owner-task originals, and rejects retained workers before the common closer. `:1925–1936` has the needed post-dispatch/pre-main-engine insertion point; `:2655–2659` sends all normal/partial setup exits to the same finalizer.
- `CoreProcessLease.acquire` (`bootstrap/lifecycle.py:73–154`) pre-registers the real original before opening an fd. A raised acquire can retain an **unreturned** descriptor/object in production's strong custody after close failure. Its return value alone is not a native-release observation.
- `release_after_shutdown` (`:204–233`) releases only the registered original, not a reconstructed object; it does not prove SQL/session shutdown and does not unlink the lock. Unlock/close failure is retained and is not safely retryable.
- `_SearchProcessBinding` (`bootstrap/search_process_binding.py:17–62`) binds a real held lease at `database.parent / "core-process.lock"`, exact factory and nonzero epoch. On start it proves the genuine original/sync transaction, engine, executor, transaction lock and database path. It issues no installation-recovery/family authority.
- `search_subject_capture.py:145–299` roots the capture before setup awaits and propagates setup errors to `database.additional_cleanup_errors`. The existing-subject variant (`:399–515`) does not replace the fixed subject with a random new adult.
- `close_search_subject_capture` (`:304–379`) rejects pending/quarantined SQL and pending status ownership, runs the actual turn-end/body release, roots the exact finish task, and waits for real `SessionManager.finish` plus explicit-context completion. The manager (`manager.py:238–296`) and coordinator (`turn_coordinator.py:498–512`) shield their own retained operations/barrier: cancelling an outer waiter does not establish that those children stopped.
- The borrowed capture closer (`search_subject_capture.py:1387`) explicitly rejects a non-null operation record or live bridge slot. It is **not** a shortcut for the deferred test's owned operation.
- `tests/integration/search/test_search_status_budget_writes.py:86–164` is useful source precedent for additional-task/error gates and lease-through-unlink, but its separate engine/factory acquisition order and `lease is not None` branch must not be copied as the accepted owner's acquisition-failure policy.

All five pins from the input were rechecked unchanged: custody `830098bf…`, support `ce255d68…`, lifecycle `90d6056f…`, process binding `9c77b3c0…`, capture `ec8a488e…`.

## Exact optional record and view

Keep one nullable `search` entry in the already-rooted custody dictionary. For every existing phase it remains absent/None; no new lease, task, registration or altered view is created. The new phase installs a preallocated record **before acquisition** with:

- exact scratch database path and `core-process.lock` path;
- acquisition stage and exact acquisition exception, plus a preallocated slot for the **returned original** lease;
- one nonzero process epoch used consistently by the later real bridge, privacy source and process binding;
- a retained narrow database view exposing only the same factory/path/process lease/process epoch and the shared cleanup lists required by existing capture helpers—no engine, second factory, factory wrapper or closer;
- capture/body/session/handoff roots and real task lists, retained until final proof; terminal progress fields are diagnostic state, never substitutes for observable postconditions.

Make `view.additional_cleanup_errors` alias the existing `custody["errors"]` list, not an unobserved convenience list. Make `view.additional_cleanup_tasks` alias a task list rooted in this optional record. Retain every task entry after it finishes until final owner removal, so terminal exceptions remain inspectable. Parked producer/body tasks need a separate role/list: expected body cancellation is not equivalent to successful completion of a session-finish task.

Expose the new view alongside the genuine identity/services/keys/clock/guard/factory/custody fields in the **new phase only**. Do not attach search fields to `identity_base`, `guest_identity_base` or other existing views. Sharing the established identity-base branch's implementation is reasonable, provided their returned phase/fields and setup ordering remain unchanged. The new phase still acquires no recovery qualification.

## Acquisition sequence and failure with no returned object

The exact sequence is:

1. Register ordinary custody/observation and optional search record inside the existing outer fixture try.
2. Run the unchanged `_prepare` and real installer `_dispatch`; require successful dispatch and explicitly call existing `require_owner_observation(custody)` while no main engine exists. This proves dispatch-owned native state released; it does not retroactively put installation under the new process lease.
3. Record acquisition-in-progress, synchronously call **the actual** `CoreProcessLease.acquire` for the existing absolute data-root lock path, store the returned original immediately in the preallocated slot, and call its real `require_held`.
4. Only then construct/observe the main engine, existing sole factory and identity services. Thus process acquisition precedes all main-engine SQL and cannot introduce a late lock-after-SQL inversion.
5. Reuse the existing identity-base setup and yield the explicit new view. Later search composition passes that same lease/factory/database/epoch to the real process binding.

No permission repair is part of this phase: `issued_install` already calls `layout.ensure_owner_only_roots`, but the real lease must still validate exact UID/mode/path identity. If it rejects those facts, retain the failure; do not chmod/recreate the lock or switch roots.

**Smallest safe no-return failure rule:** if acquire raises at any point, record that exact error/stage in the already-rooted search record and existing custody error gate, then propagate. Do not create the main engine, attempt another acquire, synthesize a lease from a path/fd, or let common teardown unlink/remove custody because the returned-lease slot is None. Production already retains an uncertain unreturned descriptor in `_CORE_PROCESS_LEASE_CUSTODY`; the fixture retains its attempt/path/error and ordinary custody. Do not read-and-clear that registry or retry raw fd close.

This conservatively retains even a failure which production internally closed successfully. That is an intentional narrow safety trade-off: cleanup cannot distinguish it from an uncertain unreturned native without a further reviewed observation seam. Supporting eager cleanup after conclusively no-fd acquisition failure is **not necessary** for the first opt-in phase and must not be guessed from exception type or a missing object.

If a later setup step fails after a real lease was stored, successful ordinary native cleanup may still finish under that original lease, followed by the ordered unlink/release path below. If setup also records an unresolved capture/native error, the error gate retains the lease and store instead.

## Task rooting and the two terminal gates

All body/status work remains inside one accepted canonical exercise. An existing capture context opens in that task; its existing global custody roots sessions/provider/tracker/status before the first await. The optional record retains the exact narrow view and, once returned, the concrete capture. Failure before return remains visible through the existing capture registry plus the shared error list; absence of a returned capture is not success.

For the original fixed subject, prefer the genuine **existing-subject** capture helper once the separately reviewed active subject/consent/profile prerequisites exist. Do not substitute the new-subject helper's random ID or manually admit a tracker. Both helpers already have real preparation and finish behavior; copying that behavior into another fixture implementation is unnecessary.

The exercise's existing same-task finally must quiesce/join its registered producer tasks, exit all its originals, and execute the real capture/session close before the exercise finishes. Preserve the real handoff/body lease and close path. Do not assign its cursor/slot/lease/cleanup fields, directly retire the tracker, or substitute a no-op safety/cleanup result.

Any session-finish coroutine must become a retained task before its first await; construction failure closes only the unstarted coroutine and records the error. The capture retains the sessions/coordinator, which in turn retain their shielded manager/barrier operations. Existing original allocation observation continues to record each child's actual allocating task. A finish child must close its own originals; the fixture never takes over them.

**Gate A: before common SQL shutdown.** Add an optional, proof-only search gate at entry to `close_owner_custody`, after `_close_fixture`'s canonical-worker check and before its current `require_owner_observation`. Require:

- acquisition completed with the same real held original; no acquisition/setup/cleanup errors;
- every retained producer/body task terminal and joined, with expected cancellation handled only for its explicit body role;
- every cleanup/finish task terminal, non-cancelled and its actual result retrieved successfully;
- actual capture/session completion, no capture registry entry still live for this view, no active/inflight session or retained context-end operation;
- no status attempt holding an original, no pending route-removal owner, and no unresolved real handoff cleanup owner;
- all owner-task originals released and existing factory quarantine/active-owner/transaction-lock checks satisfied.

This is a finalizer gate, **not** an addition that demands “all sessions finished” in ordinary `require_owner_observation`: that function is called before legitimate body originals and must allow an active session while the test runs. Do not create another finish task, retry failed cleanup, or clear errors to make Gate A pass. If existing cleanup has not completed, keep all roots; a timeout or outer cancellation is not terminal success.

**Gate B: after proved native shutdown, before custody removal.** Keep the existing sequence of actual factory shutdown task/result/quarantine checks, observation, all observed-engine disposal, observation and patch undo. Then:

- re-prove the same original lease held;
- unlink only the existing exact database/WAL/SHM paths while it stays held (checking held state at the boundary and again before release);
- call that original's actual `release_after_shutdown` once;
- require normal return plus the original's released registration/held-state postcondition;
- only then remove the owner custody from `OWNER_LOCKOUT_CUSTODY`.

A failed SQL-release/session-completion/shutdown/observation proof forbids engine disposal/unlink/release beyond the failing gate. A test-body primary exception alone does not forbid otherwise fully proved cleanup; preserve and re-raise it after successful cleanup as today. An unlink failure forbids lease release and final removal. A release failure retains the exact lease/registration, optional record, task roots and ordinary custody even if data files were already removed. Do not rerun raw close, clear production quarantine, delete the lock file, or “repair” the strong roots. Retain the primary exception and attach cleanup diagnostics through existing semantics. Patch undo remains before unlink as today; once terminal processing reaches that stage, no new native allocation or retry is authorized.

## Claim boundary and deferred search work

The existing capture helpers label identity/persona/Reachy/budget teardown inputs as synthetic. Their real session mechanics and observed SQL drainage are useful evidence, but do not claim real authentication, provider egress, robot stop or full production safety. In particular, existing `_NoResources`/equivalent search cleanup ports deliberately deny operation-cleanup success: never turn them into successful doubles to pass Gate A.

The new phase is therefore an owned resource/input seam, **not** sufficient proof that the old search singleton is ready. A subsequent bounded proposal must still preserve its fixed target/other IDs and original positive oracles while producing a genuine active subject capture, real status start/decision/reservation/route permits and acknowledgments, actual `SearchBudgetService` use over the same guard, and a sound operation cleanup path. Its later revoked-row insertion needs a reviewed active→revoked update. Neither a raw route INSERT nor the unrelated unbound legacy-index installer supplies those capabilities.

## Finite verification obligations before native adoption

Use source/no-native fault tests for the custody control flow before any approved accepted-native positive. The finite obligations are:

1. Every existing phase still follows its old path with no process acquisition/search task action; existing accepted pins/tests remain unaffected.
2. Opt-in successful ordering proves dispatch release → lease acquire → main engine/factory → real child completion → SQL shutdown/disposal → unlink while held → lease release → final custody removal.
3. Acquisition raises with no returned object: no main engine, unlink, second acquire or final removal; original primary and acquisition record retained. Include a simulated uncertain-acquisition-close state without claiming native release.
4. Post-acquisition main-engine/factory setup failure: cleanup either proves all real resources closed under the held original and finishes the terminal order, or retains everything on the exact first failed proof.
5. Capture setup/task-construction failure, finish timeout/cancellation or a live shielded child blocks Gate A; no outer-task original takeover and no SQL shutdown/lease release follows.
6. Existing original/native/publisher quarantine still blocks later stages; no new search flag bypasses it.
7. Unlink or original-lease release failure preserves the correct tail-stage roots and suppresses final removal; release is never retried after uncertainty.

These are acceptance requirements, not permission to run fault injection against installed state or acquire a lease now. No implementation, new phase, lease, task, engine or factory was created for this review.
