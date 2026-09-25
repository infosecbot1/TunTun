# Optional accepted search-owned view — custody design input

Source-only requirements/risk map requested by ROOT. This is **not implementation code, an approved lifecycle design, or runtime authorization**. The implemented four-case revocation slice and its final selection are unchanged.

## Feasibility boundary

The **same accepted fixture owner** can, in principle, retain one actual process lease and search-session finish tasks alongside its existing exact engine/factory. The factory itself does not acquire or own the process lease. `_SearchProcessBinding` explicitly accepts an existing exact `AsyncUnitOfWorkFactory`; it proves its original, executor, transaction lock, engine and database path, so no new engine, factory, reopen or ownership transfer is needed.

That is source compatibility, not an already supported fixture capability. Current `lockout_case[identity_base]` has no process lease/epoch/session-capture fields, and `close_owner_custody` has no extension hook before final native cleanup or custody removal. Genuine task/lease ownership and failure retention must be integrated into that one owner before exposing a search-owned view.

## Existing order that must remain effective

| Existing location | Current responsibility and invariant |
| --- | --- |
| `tests/fixtures/owner_lockout_custody.py:28`, `:67` | `new_owner_custody` registers strong custody and installs allocation observation **before dispatch/migration/raw opens**. The main factory is rooted before executor/lock initialization; originals are recorded with the allocating task; partial engine/native/connection registrations remain rooted. A second main-engine factory is rejected. |
| `tests/owner_lockout_support.py:1925` | One outer fixture `try/except BaseException/finally` covers preparation, dispatch, engine/factory construction, setup and yield. Every selected early return still reaches `_close_fixture(custody, primary)`. |
| `tests/fixtures/owner_lockout_custody.py:248`, `:274` | `owner_original` exits the actual original, then permits a bounded close attempt only on its recorded allocating task. It requires real terminal release/complete exit, retains unresolved errors and preserves the primary exception. A fixture teardown task cannot take over another task's original. |
| `tests/owner_lockout_support.py:214`, `:220`, `:918` | Canonical work is rooted in `_FIXTURE_WORKERS`. Settlement signals release, cancels if needed, waits up to ten seconds, retrieves terminal failure, proves that worker's originals released, and only then removes its entry. Timeout/error retains the worker and marks custody. |
| `tests/owner_lockout_support.py:246` | `_close_fixture` treats any retained canonical worker for this exact factory as a custody error; it does not discard it or proceed optimistically. |
| `tests/fixtures/owner_lockout_custody.py:162`, `:174` | Before shutdown, prove all originals released/exited; no partial native/engine/connection record; each actual native path guard/registry reservation released; SQLAlchemy connections closed; path registry empty; no retained custody error. These are observed postconditions, not test-owned booleans. |
| `tests/fixtures/owner_lockout_custody.py:323` | `close_owner_custody` checks the preceding proof, rejects a partial factory, retains one actual shutdown task, waits ten seconds and obtains its result. It then checks closed factory, no terminal/publisher quarantine, no active owner and unlocked transaction lock. |
| Same function | Recheck observations; dispose every observed engine and prove disposal; recheck observations; undo allocation patches; unlink only exact database/WAL/SHM paths; finally remove custody. On any cleanup failure append the error, preserve an existing primary and **do not remove custody**. It never clears a quarantine to advance cleanup. |

New search roots must participate **before** the first native shutdown proof. Adding an `async with` wrapper that releases the lease after `close_owner_custody` returns is insufficient: that function can return after retaining a cleanup error, or can already have removed the only fixture custody before lease release itself fails.

## Exact process-lease contract

`apps/core/src/tuntun_core/bootstrap/lifecycle.py:65` defines a registered, original-only `CoreProcessLease`:

- Acquisition requires an absolute path, owner-only directory mode 0700/current effective UID, no-follow/close-on-exec file open, regular file mode 0600 and nonblocking exclusive `flock`. The object, registry record and strong global custody are allocated before the descriptor is opened. Merely constructing the class is not acquired authority.
- `require_held` checks registered original/current PID, stage and held state, descriptor identity, parent identity and exact path identity. `_SearchProcessBinding` additionally requires the lease path to equal `database.parent / "core-process.lock"`, a nonzero exact UUID epoch, and the exact existing factory.
- A failed acquisition tries to close its own unreturned descriptor. If that close is uncertain, it retains the exact global native custody and records `release_failed`; a missing returned lease is **not proof that no descriptor remains**.
- `release_after_shutdown` does not establish shutdown. The caller must already prove it. It accepts its registered original only; a released original is idempotent, but a release-failed original is not retryable. It verifies the actual descriptor, unlocks it, then closes it. An unlock/close error retains the original metadata and strong custody because descriptor reuse is uncertain. Do not retry raw close, create a replacement lock, or clear the registry.
- The method does not unlink the lock file. Do not add lock-file deletion/recreation as a cleanup substitute.

An optional phase could acquire this exact lease **after successful installation dispatch and its existing native-release proof, before constructing/opening the main test engine**, then retain it through the common teardown. This scopes the lease to subsequent search/runtime storage without changing completed installer dispatch semantics. Acquiring before dispatch, after search admission, or in the test body is a different lifecycle choice requiring justification. The existing closed-enrollment filesystem lease is a different capability, not a substitute.

## Search-session/task integration requirements

The existing reference is `tests/fixtures/search_subject_capture.py:119` / `:304`, not its separate database fixture:

- It roots capture before setup awaits and retains setup originals, operation originals, provider/context/session/admission, the exact handoff record, a finish task, and setup/cleanup errors. The new accepted owner must retain equivalent roots before side effects and keep failed setup visible to its own final proof gate.
- Before body release it rejects a quarantined/busy factory, unreleased originals, a pending status route-removal owner, or a status attempt still holding an original. It calls the actual provider's turn-end hook and real body-lease `finish_body`; it does not overwrite a record's lease/status/cursor/cleanup or directly retire the tracker.
- It starts and retains an actual finish task, which awaits `sessions.finish`, ends the explicit context session when required, and checks no active session/inflight operation. Construction failure closes only the unstarted coroutine. Waiting is bounded; timeout retains the real task. `SessionManager.finish` itself shields its manager/coordinator operations, so cancelling an outer waiter is not proof those operations stopped.
- Current reference helpers add errors/tasks to `database.additional_cleanup_errors/tasks`. The accepted fixture has no such fields. These cannot be an isolated convenience list: their pending/error state must block `close_owner_custody` through the same custody/error gate. Ordinary `_FIXTURE_WORKERS` only tracks canonical wrappers, not these additional children.
- A finish task may open originals through the **same** factory; generic allocation observation already records its actual task identity. It must finish/close those originals on that task. No outer fixture/worker may take over a pending body/finish original. Source roots and task ownership must remain available until proof, including cancellation before a setup context yields.
- Existing `_NoResources` deliberately denies resource-cleanup success; existing synthetic upstream identity/persona/Reachy teardown ports are not real authentication or safety proof. Choose explicitly whether this future view proves only bounded capture/native drainage or a full real cleanup barrier. Do not silently convert any of those ports into a successful cleanup double.

## Required successful extension order

Search producers/parked tasks quiesced and gathered → owner-task originals released → real body/session/context finish completed and all child operations settled → existing canonical-worker/original/native proof gates → actual factory shutdown → all observed engine disposal/native proof → exact scratch database/WAL/SHM unlink **while the original process lease remains held** → release that original lease successfully → final custody removal.

The existing patch-undo step and exact unlink/error-preservation semantics must remain accounted for; a reviewed implementation may add gates but cannot replace them with a “search cleanup complete” flag. In particular, preserve the held lease and strong fixture roots if SQL/session shutdown is unproved. Keep roots on unlink or lease-release failure even if earlier native stages completed. Do not release first and then delete scratch database paths through a competing process's newly acquired authority.

## Genuine design decisions still required

1. **One aggregate teardown owner:** choose an explicit optional custody record integrated into `_close_fixture`/`close_owner_custody`, including a terminal lease stage before registry removal. Specify setup-failure handling when lease acquisition returns no object but may have retained an uncertain descriptor. This cannot be decided by `lease is None` alone.
2. **Task identity and cancellation:** keep status/body work inside one accepted tracked exercise; define how the exact session-finish task is rooted and joined before that exercise/custody can be released. Cross-task original cleanup and timeout-as-success remain prohibited.
3. **Cleanup claim boundary:** use actual session/body operations and explicitly scope any synthetic unrelated ports. A native-drainage fixture is not evidence of production search-resource, provider, robot or authentication cleanup.
4. **Preservation beyond custody:** the current search test also needs real owned budget/route permits, coverage installation and an active fixed subject before capture; the later revoked-row insertion must become a reviewed update. Those are separately identified semantic setup changes, not solved by owning a process lease.

No engine/reopen/transfer is intrinsically required, but these ownership decisions are material. They require a coherent source proposal and independent review before ROOT can authorize a narrowly bounded runtime. No new production policy is proposed here.

## Source pins

- Custody helper: `830098bf452e8a3f289b6a91e10339706199a2488c0b7496482a1e8864b26956`.
- Accepted support: `ce255d68bbab394bfef1325172627efd0d00bdab41c75bc9d2e5705632676c10`.
- Core process lease: `90d6056f0dc81b211fadad3b019da38eddfc10e9268851a3bb5dee6e8f811eb7`.
- Search process binding: `9c77b3c0fe14b215938b961cb697c24abfe4382f90470a9b42373439b33717e4`.
- Search capture reference: `ec8a488ebf0e058d3433c3bee4d7d2595cadd67b68063a42c203f3173fa33759`.
