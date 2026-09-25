# Installed Guest/PTT timer preflight cleanup containment

2026-09-23. Frozen source-only production-plan addendum, adopted by root under the existing minor internal-change authority. Root still owns implementation release and execution. This file changes no production or test source and records no executed test result.

Apply this addendum on top of `.superpowers/sdd/installed-ptt-timer-isolation-production-plan.md`. It resolves that document's persistent-native-release policy reservation. All ordinary composition, SQL, rollback, once-recoverable cleanup, cancellation and conflict behavior in the frozen base plan remains required. The companion test addendum is `.superpowers/sdd/installed-ptt-timer-cleanup-containment-tests.md`.

All production changes in this addendum are confined to `apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py`. Do not alter native transaction infrastructure, managed cleanup, timer domain behavior or ordinary container lifecycle.

## Adopted behavior

The installed runtime retains the exact original UoW in a private holder before entering it. The guard still makes at most the base plan's one additional `original.aclose()` call, in the original owning task. Native `terminal_release_complete` is the sole release evidence; a rollback state, an unlocked factory, or a thrown error is not a substitute.

If native release is still incomplete, startup fails. Managed cleanup reaches the runtime's `stop`, which checks that original before calling either `container.stop` or installed storage close. It raises the fixed cleanup-incomplete code, leaves the runtime in `cleanup_incomplete`, and keeps the exact original, container, installed access and process lease reachable. It creates no cleanup task or factory shutdown itself and does not claim resource release. The pre-existing managed cleanup task returns normally with this error for attachment to the original failure/cancellation.

This is containment, not a guarantee that permanently failing native resources can be closed. Production reports an incomplete failed lifetime requiring process restart. There is no unattended retry, task ownership transfer, forced unlock, original replacement, or successful readiness path. A caller that still runs in the original owning task can recover the same original after the native cause is removed and then call `runtime.stop` again. Tests exercise that bounded recovery before their event loop exits; production does not promise recovery after that owning task or loop has ended.

The holder is ownership retention, not a mutable availability flag. Its only field is the actual native original. The runtime's existing phase mechanism records `cleanup_incomplete`; there is no global registry or new scheduler.

## Exact production changes

### Imports and constant

Replace the existing factory-only import and add the fixed constant alongside the base plan's timer constants:

```python
from tuntun_core.adapters.sqlcipher.async_unit_of_work import (
    AsyncUnitOfWork,
    AsyncUnitOfWorkFactory,
)
```

```python
_TIMER_CHECK_CLEANUP_INCOMPLETE = "installed_guest_ptt_timer_cleanup_incomplete"
```

### Holder and complete guard definitions

Replace the base plan's two helper definitions before `_GuestOnlyIdentity` with these complete definitions:

```python
class _InstalledTimerPreflight:
    """Retain the native original until its owning runtime finishes cleanup."""

    __slots__ = ("original",)

    def __init__(self) -> None:
        self.original: AsyncUnitOfWork | None = None

    def __repr__(self) -> str:
        return "_InstalledTimerPreflight()"


def _pending_timer_announcements(transaction: UnitOfWorkProtocol) -> bool:
    value = transaction.exec_driver_sql(
        "SELECT EXISTS(SELECT 1 FROM timers WHERE state IN (?, ?))",
        ("scheduled", "announcing"),
    ).scalar_one()
    if type(value) is not int or value not in (0, 1):
        raise PermissionError(_COMPOSITION_UNAVAILABLE)
    return value == 1


async def _require_no_pending_timer_announcements(
    *,
    access: _InstalledAccess,
    container: ProductionContainer,
    preflight: _InstalledTimerPreflight,
) -> None:
    try:
        if (
            type(access) is not _InstalledAccess
            or type(container) is not ProductionContainer
            or type(access.uow_factory) is not AsyncUnitOfWorkFactory
            or type(container.core_process_lease) is not CoreProcessLease
            or container.task1_identity is None
            or container.task1_identity.uow_factory is not access.uow_factory
            or container.timer_runtime is not None
            or container.timer_lifecycle is not None
            or type(preflight) is not _InstalledTimerPreflight
            or preflight.original is not None
        ):
            raise PermissionError(_COMPOSITION_UNAVAILABLE)
        container.core_process_lease.require_held()
        original = access.uow_factory()
        if type(original) is not AsyncUnitOfWork:
            raise TypeError(_COMPOSITION_UNAVAILABLE)
        preflight.original = original
        pending: bool | None = None
        primary: BaseException | None = None
        try:
            async with original:
                pending = await original.run_sync(_pending_timer_announcements)
                await original.rollback()
        except BaseException as error:
            primary = error

        # Native recovery stays in the task that owns this exact original.
        # Factory shutdown is not recovery for an unreleased original.
        if not original.terminal_release_complete:
            try:
                await original.aclose()
            except BaseException as cleanup_error:
                if primary is None:
                    primary = cleanup_error
                else:
                    primary.add_note(_TIMER_CHECK_CLEANUP_FAILURE)
        if not original.terminal_release_complete:
            if primary is None:
                primary = RuntimeError(_COMPOSITION_UNAVAILABLE)
            primary.add_note("installed guest PTT timer check original release incomplete")
        if primary is not None:
            raise primary

        outcome = original.transaction_outcome
        if (
            type(pending) is not bool
            or type(outcome) is not TransactionOutcome
            or outcome.state != "rolled_back"
            or outcome.exit_complete is not True
            or original.terminal_release_complete is not True
        ):
            raise PermissionError(_COMPOSITION_UNAVAILABLE)
        container.core_process_lease.require_held()
    except asyncio.CancelledError:
        raise
    except Exception as error:
        unavailable = PermissionError(_COMPOSITION_UNAVAILABLE)
        for _note in getattr(error, "__notes__", ()):
            unavailable.add_note(_TIMER_CHECK_CLEANUP_FAILURE)
        raise unavailable from None
    if pending:
        raise PermissionError(_TIMER_CONFLICT)
```

The first failure remains primary within native cleanup. Non-cancellation exceptions continue to normalize to the existing content-free composition error at this boundary. Cleanup notes remain content-free. Cancellation remains the original cancellation object. A recovered native release does not erase the earlier failure and permit startup.

An ordinary entry failure may leave `transaction_outcome is None`; recovery is selected using `terminal_release_complete`, not the presence of an SQL outcome. For a pre-lock entry rejection/cancellation with no synchronous UoW, native `aclose()` runs `_release_terminal_ownership`, completes the original's native release and allows normal managed cleanup while preserving the entry failure. A failure after constructing a synchronous UoW uses native close as required and remains subject to the same incomplete-release containment if close fails. The acceptance branch still requires affirmative rolled-back/exit-complete evidence and cannot accept a no-outcome original.

The holder keeps the exact original on both successful and failed checks. It is cleared only at the runtime's existing final stopped phase below, after native release has been observed. There is at most one original per runtime and no resubmission of this guard with an occupied holder.

### Runtime ownership and startup call

Add `"_timer_preflight"` to `_InstalledProviderFreeRuntime.__slots__`, and initialize it in the existing constructor:

```diff
     __slots__ = (
         "_access",
         "_bundle",
         "_clock",
         "_container",
         "_phase",
         "_ptt_safety_authority",
+        "_timer_preflight",
         "readiness_dependencies",
     )
@@
         self._container: ProductionContainer | None = None
         self._phase = "fresh"
+        self._timer_preflight = _InstalledTimerPreflight()
         self.readiness_dependencies = (_InstalledRuntimeReadiness(self),)
```

The complete guard call added by the base plan becomes:

```python
            self._container = container
            await _require_no_pending_timer_announcements(
                access=access,
                container=container,
                preflight=self._timer_preflight,
            )
            await container.start()
            self._phase = "started"
```

The existing `except BaseException` in `start` still sets the phase to `failed` and raises. No construction, provider or lifecycle ordering changes beyond those already in the base plan are introduced.

### Complete runtime stop definition

Replace only `_InstalledProviderFreeRuntime.stop` with this definition. The added guard runs before both downstream cleanup calls, because `container.stop()` itself can reach factory shutdown through the identity lifecycle.

```python
    async def stop(self) -> None:
        if self._phase == "stopped":
            return
        original = self._timer_preflight.original
        if original is not None and original.terminal_release_complete is not True:
            self._phase = "cleanup_incomplete"
            incomplete = RuntimeError(_TIMER_CHECK_CLEANUP_INCOMPLETE)
            incomplete.add_note(_TIMER_CHECK_CLEANUP_INCOMPLETE)
            raise incomplete
        primary: BaseException | None = None
        container = self._container
        if container is not None:
            try:
                await container.stop()
            except BaseException as error:
                primary = error
        access = self._access
        if access is not None:
            try:
                await access.close()
            except BaseException as cleanup_error:
                if primary is None:
                    primary = cleanup_error
                else:
                    primary.add_note("additional installed live cloud storage cleanup failure")
        self._phase = "stopped"
        self._timer_preflight.original = None
        if primary is not None:
            raise primary
```

`managed_live_cloud._attach_cleanup_failure` copies cleanup exception notes but otherwise reports only the exception type. The explicit fixed-code note therefore carries this reason onto the preserved primary/cancellation without changing managed cleanup or exposing native error details.

Repeated `stop` while the same original is incomplete raises the same fixed code immediately, retains the same native original and resources, and never starts a native recovery attempt in the managed task. After the original owning task observes successful `original.aclose()`, a subsequent `stop` follows the existing normal cleanup path and clears the holder at the existing stopped phase. Unrelated normal-stop error handling stays unchanged.

## Adopted requirement 11 wording

Replace requirement 11 in `docs/superpowers/specs/2026-09-23-installed-ptt-timer-isolation-design.md` with:

> 11. Failure/cancellation during construction or conflict checking must finalize the owned UoW/original and release the container/process lease and installed resources through the existing managed cleanup when native finalization succeeds directly or through one bounded recovery call on the same original in its owning task. If that native release remains incomplete, fail startup, retain the exact original/container/access/process lease, and report `installed_guest_ptt_timer_cleanup_incomplete` before any downstream container/storage shutdown can wait on the retained transaction. Such a lifetime is cleanup-incomplete and requires process restart; do not report it as stopped or released. No provider call, Reachy process or PTT capture may occur before the check succeeds. Preserve the primary failure/cancellation and content-free secondary cleanup evidence. Do not force release, transfer task ownership, detach cleanup or add an unbounded retry policy.

Clarify the verification item about release on rejection/cancellation: ordinary and once-recoverable cases prove full native, lease and storage release; persistent native failure proves bounded truthful retention, no downstream shutdown attempt, no startup, and explicit recovery of the same original in its still-running owning test task before fixture shutdown. The tests must not assert that a permanently failing native close can nonetheless be released.

## Source basis and limit of the claim

- `adapters/sqlcipher/unit_of_work.py:174–207`: `_terminate` records SQL close only in the successful branch and `close` is an explicit retry entry point. A failed close retains the connection and `_closed=False`.
- `adapters/sqlcipher/async_unit_of_work.py:271–296`: native release does not clear an unclosed synchronous original; owner, lock and result-source release are distinct stages. `terminal_release_complete` is set last.
- `adapters/sqlcipher/async_unit_of_work.py:431–452`: native `aclose` enforces the original task and retries close/release. `:665–693`: factory shutdown waits on the transaction lock and rejects only when its current caller is the active owner.
- `services/search/route_authorization.py:677–703`: existing native cleanup uses one bounded same-original, same-task recovery call, opaque secondary notes and unresolved acknowledgment. This addendum reuses that bounded policy, not its search-specific authority graph.
- `bootstrap/managed_live_cloud.py:205–225`: managed cleanup uses a distinct observed task; `:292–300` preserves primary errors and copies secondary notes.
- `bootstrap/container.py:3437–3476` and `:1625–1656`: container stop reaches the identity lifecycle's observed cleanup task and factory close. A check only in installed `access.close` would happen too late.
- The installed engine uses SQLAlchemy `NullPool` (`adapters/sqlcipher/engine.py:23–28`). The installed dependency's `sqlalchemy/pool/base.py:363–384` and `:1007–1014` swallow/log ordinary DBAPI close/reset `Exception`s; therefore a monkeypatched persistent `Connection.close` failure is a test of the supported native failure seam, not evidence that ordinary DBAPI close errors reproduce it.
- The preflight returns an exact bool. The native result inspector retains no record/captured-source graph for this primitive (`repository_facade.py:115–118`, `:1540–1563`). Native `_release_transaction_owner` is only an assignment (`async_unit_of_work.py:600–601`). Persistent faults in those release stages are injected invariant-fault coverage, not a demonstrated ordinary timer-query failure. Other native resource/submission or process-level failures are not ruled out by a source inspection.

This source investigation made no runtime reproduction claim. It establishes the deadlock if a native original remains incomplete and the small composition-level branch that avoids entering it. It does not add a guarantee of eventual release when the underlying native operation refuses to complete.

## Companion regression contract

The test addendum owns complete tests against the actual installed managed entry point, with exact names above. Required coverage includes persistent before-unlock `Connection.close` failure and after-unlock native result-source-release failure, both independently and secondary to an original cancellation/read failure. Each test observes that the guard makes one native recovery call in its owner task, startup/provider/operation remain absent, managed cleanup completes with the original failure/cancellation and fixed secondary code, runtime phase is `cleanup_incomplete`, the original is unchanged/incomplete, and the actual lease/resources remain owned. Repeated stop remains bounded and does not call downstream cleanup.

Fault observers must fail immediately if container stop or factory close is reached while native release is incomplete, preventing a regression test from hanging inside the very lock wait it is checking. Finally remove the fault, recover the same original in its original still-running task, and run actual runtime stop; verify native release, holder clearing, lease release and storage closure. A different task must not be granted recovery authority. These recovery steps are test hygiene and evidence of retained authority, not an unattended production retry mechanism.

Root must also update every base-regression wrapper around `_require_no_pending_timer_announcements` to accept and forward `preflight`; tests must observe the existing original rather than replace it with another factory result.
