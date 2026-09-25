from __future__ import annotations

import asyncio
import errno
import fcntl
import math
import os
import stat
from collections.abc import Callable, Coroutine, Mapping
from contextlib import suppress
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from threading import RLock
from typing import Any, Literal, Protocol, cast
from weakref import WeakKeyDictionary

from tuntun_contracts.reachy import SafetyReceipt
from tuntun_core.services.budget.reconciler import ExpiredBudgetReconciler
from tuntun_core.services.identity.subject_revocation_processor import POST_COMMIT_FAMILIES
from tuntun_core.services.resilience.recovery import RestartRecovery, RestartRecoveryError
from tuntun_core.services.sessions.turn_coordinator import TurnCoordinator
from tuntun_core.services.storage_time import utc_storage
from tuntun_core.workers.privacy_post_response_worker import PrivacyRecoveryDeferred


async def shutdown(coordinator: TurnCoordinator) -> None:
    """Preserve the Task-02 full owned safety barrier."""

    if type(coordinator) is not TurnCoordinator:
        raise TypeError("coordinator must be an exact TurnCoordinator")
    active = coordinator.active_turn_id()
    if active is not None:
        await coordinator.cancel(active, "shutdown")


_CoreLeaseStage = Literal["opening", "held", "invalid", "releasing", "released", "release_failed"]
_CoreFileIdentity = tuple[int, int, int, int]
_CORE_PROCESS_LEASE_LOCK = RLock()


def _core_file_identity(metadata: os.stat_result) -> _CoreFileIdentity:
    return (
        metadata.st_dev,
        metadata.st_ino,
        metadata.st_uid,
        metadata.st_mode,
    )


@dataclass(slots=True)
class _CoreLeaseRegistration:
    path: Path
    process_id: int
    parent_identity: _CoreFileIdentity
    descriptor: int | None = None
    file_identity: _CoreFileIdentity | None = None
    stage: _CoreLeaseStage = "opening"
    unlock_complete: bool = False
    failure: BaseException | None = None


class CoreProcessLease:
    """Exact acquired original; one descriptor retained through native close."""

    def __init__(self, path: Path, descriptor: int) -> None:
        # Construction alone does not register acquisition or take fd custody.
        self.path = path
        self._descriptor = descriptor
        self._held = False

    @classmethod
    def acquire(cls, path: Path) -> CoreProcessLease:
        if cls is not CoreProcessLease:
            raise TypeError("core_process_lease_exact_type_required")
        with _CORE_PROCESS_LEASE_LOCK:
            if not path.is_absolute():
                raise ValueError("core_process_lease_requires_absolute_path")
            parent = path.parent.lstat()
            if (
                not stat.S_ISDIR(parent.st_mode)
                or parent.st_uid != os.geteuid()
                or stat.S_IMODE(parent.st_mode) != 0o700
            ):
                raise PermissionError("core_process_lease_directory_not_owner_only")
            flags = os.O_RDWR | os.O_CREAT | os.O_CLOEXEC | os.O_NOFOLLOW
            # All object/record/registry/custody allocations precede os.open.
            # An unopened registration is not held authority and owns no fd.
            lease = cls(path, -1)
            registration = _CoreLeaseRegistration(
                path=path,
                process_id=os.getpid(),
                parent_identity=_core_file_identity(parent),
            )
            try:
                _CORE_PROCESS_LEASES[lease] = registration
                _CORE_PROCESS_LEASE_CUSTODY.add(lease)
                try:
                    registration.descriptor = os.open(path, flags | os.O_EXCL, 0o600)
                except FileExistsError:
                    try:
                        registration.descriptor = os.open(path, flags, 0o600)
                    except OSError as error:
                        if error.errno == errno.ELOOP:
                            raise PermissionError("core_process_lease_symlink_rejected") from error
                        raise
                except OSError as error:
                    if error.errno == errno.ELOOP:
                        raise PermissionError("core_process_lease_symlink_rejected") from error
                    raise
                descriptor = registration.descriptor
                assert descriptor is not None
                lease._descriptor = descriptor
                metadata = os.fstat(descriptor)
                if (
                    not stat.S_ISREG(metadata.st_mode)
                    or metadata.st_uid != os.geteuid()
                    or stat.S_IMODE(metadata.st_mode) != 0o600
                ):
                    raise PermissionError("core_process_lease_file_not_owner_only")
                registration.file_identity = _core_file_identity(metadata)
                try:
                    fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError as error:
                    raise RuntimeError("core_process_lease_held") from error
                registration.stage = "held"
                lease._held = True
                lease.require_held()
                return lease
            except BaseException as primary:
                if registration.descriptor is None:
                    registration.stage = "released"
                    _CORE_PROCESS_LEASE_CUSTODY.discard(lease)
                    _CORE_PROCESS_LEASES.pop(lease, None)
                    raise
                registration.stage = "releasing"
                try:
                    # This unreturned descriptor has never left acquisition's
                    # custody. Close releases any uncertain acquisition flock.
                    os.close(registration.descriptor)
                except BaseException as close_error:
                    registration.stage = "release_failed"
                    registration.failure = close_error
                    try:  # noqa: SIM105 - do not allocate on the unresolved native-close path.
                        primary.add_note("core_process_lease_acquire_close_unresolved")
                    except BaseException:
                        # Diagnostic allocation cannot replace the primary.
                        pass
                else:
                    registration.stage = "released"
                    registration.failure = None
                    lease._held = False
                    _CORE_PROCESS_LEASE_CUSTODY.discard(lease)
                raise

    def _registered_original(self) -> _CoreLeaseRegistration:
        registration = _CORE_PROCESS_LEASES.get(self) if type(self) is CoreProcessLease else None
        if registration is None or registration.process_id != os.getpid():
            raise RuntimeError("core_process_lease_not_acquired")
        return registration

    def _require_original_descriptor(
        self, registration: _CoreLeaseRegistration
    ) -> _CoreFileIdentity:
        if (
            type(self._descriptor) is not int
            or self._descriptor != registration.descriptor
            or self.path != registration.path
            or registration.descriptor is None
            or registration.file_identity is None
        ):
            raise RuntimeError("core_process_lease_native_identity_changed")
        observed = _core_file_identity(os.fstat(registration.descriptor))
        expected = registration.file_identity
        if (observed[0], observed[1], stat.S_IFMT(observed[3])) != (
            expected[0],
            expected[1],
            stat.S_IFMT(expected[3]),
        ):
            raise RuntimeError("core_process_lease_native_identity_changed")
        return observed

    def require_held(self) -> None:
        with _CORE_PROCESS_LEASE_LOCK:
            registration = self._registered_original()
            if registration.stage != "held" or self._held is not True:
                raise RuntimeError("core_process_lease_not_held")
            try:
                observed = self._require_original_descriptor(registration)
                assert registration.file_identity is not None
                if (
                    observed != registration.file_identity
                    or _core_file_identity(registration.path.parent.lstat())
                    != registration.parent_identity
                    or _core_file_identity(registration.path.lstat()) != registration.file_identity
                    or registration.file_identity[2] != os.geteuid()
                ):
                    raise RuntimeError("core_process_lease_path_identity_changed")
            except (OSError, RuntimeError) as error:
                registration.stage = "invalid"
                registration.failure = error
                raise RuntimeError("core_process_lease_not_held") from error

    def release_after_shutdown(self) -> None:
        """Release this original only; callers still own the shutdown barrier."""
        with _CORE_PROCESS_LEASE_LOCK:
            registration = self._registered_original()
            if registration.stage == "released":
                return
            if registration.stage not in {"held", "invalid"}:
                raise RuntimeError("core_process_lease_release_unresolved")
            try:
                # Path drift invalidates authority, but the genuine unchanged
                # descriptor can still be closed. Never open/touch a replacement.
                self._require_original_descriptor(registration)
            except (OSError, RuntimeError) as error:
                registration.stage = "invalid"
                registration.failure = error
                raise RuntimeError("core_process_lease_native_identity_changed") from error
            registration.stage = "releasing"
            assert registration.descriptor is not None
            try:
                fcntl.flock(registration.descriptor, fcntl.LOCK_UN)
                registration.unlock_complete = True
                os.close(registration.descriptor)
            except BaseException as error:
                registration.stage = "release_failed"
                registration.failure = error
                # Do not retry close: an OS error may leave descriptor reuse
                # uncertain. Keep original metadata and strong native custody.
                raise
            registration.stage = "released"
            registration.failure = None
            self._held = False
            _CORE_PROCESS_LEASE_CUSTODY.discard(self)


_CORE_PROCESS_LEASES: WeakKeyDictionary[CoreProcessLease, _CoreLeaseRegistration] = (
    WeakKeyDictionary()
)
_CORE_PROCESS_LEASE_CUSTODY: set[CoreProcessLease] = set()


class DataLifecycleStartupReconcilerPort(Protocol):
    async def reconcile_pending(self) -> object: ...


class StartupTurnRecovery:
    """Mandatory after authenticated Reachy connect and before any traffic/readiness."""

    def __init__(
        self,
        reachy: Any,
        reconciler: ExpiredBudgetReconciler,
        uow_factory: Any,
        clock: Any,
        process_lease: CoreProcessLease,
        retry_limit: int = 3,
        attempt_timeout: float = 0.250,
        data_lifecycle_reconciler: DataLifecycleStartupReconcilerPort | None = None,
    ) -> None:
        self._reachy = reachy
        self._reconciler = reconciler
        self._uow_factory = uow_factory
        self._clock = clock
        self._data_lifecycle_reconciler = data_lifecycle_reconciler
        self._retry_limit = retry_limit
        self._attempt_timeout = attempt_timeout
        self.process_lease = process_lease
        self._ready = False
        self._error_safe_latched = False
        self._restart_cutoff: datetime | None = None
        self._restart_global_safety_verified = False
        self._background: set[asyncio.Task[Any]] = set()
        self.restart_recovery = RestartRecovery(
            discard_stale_media=self._discard_stale_media,
            settle_ambiguous=self._settle_ambiguous_restart_attempts,
            reconcile_idempotency=self._reconcile_restart_idempotency,
            preserve_unapproved_proposals=self._preserve_unapproved_proposals,
            error_safe=self,
            operation_order=(
                "discard_stale_media",
                "settle_ambiguous",
                "reconcile_idempotency",
                "preserve_unapproved_proposals",
            ),
        )

    def _retain(self, task: asyncio.Task[Any]) -> None:
        self._background.add(task)

        def observed(completed: asyncio.Task[Any]) -> None:
            self._background.discard(completed)
            with suppress(BaseException):
                completed.result()

        task.add_done_callback(observed)

    def withdraw_readiness(self) -> None:
        self._ready = False

    async def cancel_owned_startup_activity(self) -> None:
        self._ready = False
        while self._background:
            tasks = tuple(self._background)
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            for task in tasks:
                self._background.discard(task)

    @staticmethod
    def _spawn_owned(
        factory: Callable[[], Coroutine[Any, Any, Any]],
        name: str,
    ) -> asyncio.Task[Any]:
        coroutine = factory()
        try:
            return asyncio.create_task(coroutine, name=name)
        except BaseException:
            with suppress(BaseException):
                coroutine.close()
            fallback = factory()
            try:
                return asyncio.Task(
                    fallback,
                    loop=asyncio.get_running_loop(),
                    name=name,
                )
            except BaseException:
                with suppress(BaseException):
                    fallback.close()
                raise

    async def _verify_global_safety(self) -> None:
        for _attempt in range(self._retry_limit):
            try:
                operation = self._spawn_owned(
                    lambda: self._reachy.stop_all(None),
                    "startup-reachy-stop-all",
                )
            except BaseException:
                continue
            self._retain(operation)
            try:
                done, pending = await asyncio.wait({operation}, timeout=self._attempt_timeout)
            except asyncio.CancelledError:
                operation.cancel()
                raise
            for task in pending:
                task.cancel()
            if operation not in done:
                continue
            try:
                receipt = operation.result()
            except BaseException:
                continue
            if type(receipt) is SafetyReceipt and receipt == SafetyReceipt(
                turn_id=None,
                playback_stopped=True,
                motion_stopped=True,
                buffers_cleared=True,
            ):
                return
        raise RuntimeError("startup_global_reachy_safety_unverified")

    async def enter_error_safe(self, reason: str) -> None:
        if type(reason) is not str or not reason:
            raise ValueError("startup_error_safe_reason_required")
        self._ready = False
        self._error_safe_latched = True

    def _require_restart_cutoff(self) -> datetime:
        cutoff = self._restart_cutoff
        if type(cutoff) is not datetime:
            raise RuntimeError("startup_restart_cutoff_unavailable")
        return cutoff

    def _require_restart_global_safety_verified(self) -> None:
        if not self._restart_global_safety_verified:
            raise RuntimeError("startup_global_reachy_safety_unverified")

    async def _discard_stale_media(self) -> None:
        self.process_lease.require_held()
        await self._verify_global_safety()
        self.process_lease.require_held()
        self._restart_global_safety_verified = True

    async def _settle_ambiguous_restart_attempts(self) -> None:
        cutoff = self._require_restart_cutoff()
        self._require_restart_global_safety_verified()
        self.process_lease.require_held()
        if self._data_lifecycle_reconciler is not None:
            await self._data_lifecycle_reconciler.reconcile_pending()
            self.process_lease.require_held()
        await self._reconciler.drain_restart_open_attempts(cutoff)
        self.process_lease.require_held()

    async def _reconcile_restart_idempotency(self) -> None:
        cutoff = self._require_restart_cutoff()
        self._require_restart_global_safety_verified()
        self.process_lease.require_held()
        async with self._uow_factory() as uow:

            def abandon(db: Any) -> None:
                db.exec_driver_sql(
                    "UPDATE sessions SET state='cancelled',closed_at=?,last_activity_at=? "
                    "WHERE closed_at IS NULL AND opened_at<=?",
                    (utc_storage(cutoff), utc_storage(cutoff), utc_storage(cutoff)),
                )

            await uow.run_sync(abandon)
            await uow.commit()
        self.process_lease.require_held()

    async def _preserve_unapproved_proposals(self) -> None:
        self.process_lease.require_held()

    async def recover_before_ready(self) -> None:
        self._ready = False
        try:
            self.process_lease.require_held()
            self._restart_cutoff = self._clock.now()
            self._restart_global_safety_verified = False
            await self.restart_recovery.reconcile()
            self.process_lease.require_held()
        except asyncio.CancelledError:
            self._ready = False
            raise
        except BaseException as error:
            self._ready = False
            if isinstance(error, RestartRecoveryError):
                error.add_note("restart_recovery_failed_steps=" + ",".join(error.failed_steps))
            raise RuntimeError("startup_turn_recovery_unhealthy") from error
        self._error_safe_latched = False
        self._ready = True

    def require_ready(self) -> None:
        if not self._ready or self._error_safe_latched:
            raise RuntimeError("startup_turn_recovery_unhealthy")


class BudgetReconciliationSupervisor:
    """One required worker; failure withdraws readiness until process restart."""

    def __init__(
        self,
        reconciler: ExpiredBudgetReconciler,
        startup_recovery: StartupTurnRecovery,
        *,
        before_lease_release: Callable[[], Coroutine[Any, Any, None]] | None = None,
    ) -> None:
        self.reconciler = reconciler
        self.startup_recovery = startup_recovery
        self._before_lease_release = before_lease_release
        self._stop = asyncio.Event()
        self._start_task: asyncio.Task[None] | None = None
        self._worker: asyncio.Task[None] | None = None
        self._ready = False
        self._failure_code: str | None = "not_started"
        self.worker_stopped = asyncio.Event()

    async def _cancel_and_observe_start(
        self,
        skip_task: asyncio.Task[Any] | None = None,
    ) -> BaseException | None:
        start_task = self._start_task
        if start_task is None or start_task is skip_task or start_task is asyncio.current_task():
            return None
        start_task.cancel()
        result = (await asyncio.gather(start_task, return_exceptions=True))[0]
        if isinstance(result, asyncio.CancelledError):
            return None
        if isinstance(result, BaseException):
            return result
        return None

    async def _cancel_and_observe_worker(self) -> None:
        if self._worker is None:
            return
        self._worker.cancel()
        await asyncio.gather(self._worker, return_exceptions=True)

    async def _observe_worker_stop(self) -> BaseException | None:
        if self._worker is None:
            return None
        result = (await asyncio.gather(self._worker, return_exceptions=True))[0]
        if isinstance(result, asyncio.CancelledError):
            return None
        if isinstance(result, BaseException):
            return result
        return None

    def _prepare_shutdown_cleanup(self) -> None:
        self._ready = False
        self.startup_recovery.withdraw_readiness()
        self._stop.set()

    async def _cleanup_failed_start(self) -> None:
        self._prepare_shutdown_cleanup()
        try:
            await self._cancel_and_observe_worker()
            await self.startup_recovery.cancel_owned_startup_activity()
        finally:
            await self._release_lease_after_shutdown()

    async def _release_lease_after_shutdown(self) -> None:
        if self._before_lease_release is not None:
            await self._before_lease_release()
        self.startup_recovery.process_lease.release_after_shutdown()

    async def _cleanup_failed_start_uninterrupted(self) -> None:
        self._prepare_shutdown_cleanup()
        cleanup = cast(
            asyncio.Task[None],
            self.startup_recovery._spawn_owned(
                self._cleanup_failed_start,
                "budget-reconciliation-start-cleanup",
            ),
        )
        while not cleanup.done():
            try:
                await asyncio.shield(cleanup)
            except asyncio.CancelledError:
                continue
        cleanup.result()

    async def start(self) -> None:
        if self._worker is not None:
            raise RuntimeError("budget_reconciliation_already_started")
        if self._start_task is not None and not self._start_task.done():
            raise RuntimeError("budget_reconciliation_start_in_progress")
        owner = asyncio.current_task()
        if owner is None:
            raise RuntimeError("budget_reconciliation_start_owner_missing")
        start_task = cast(asyncio.Task[None], owner)
        self._start_task = start_task
        try:
            try:
                await self.startup_recovery.recover_before_ready()
            except asyncio.CancelledError:
                self._failure_code = "startup_turn:CancelledError"
                raise
            except BaseException as error:
                self._failure_code = f"startup_turn:{type(error).__name__}"
                if isinstance(error, RuntimeError):
                    raise
                raise RuntimeError("startup_turn_recovery_unhealthy") from error
            try:
                await self.reconciler.drain_before_ready()
            except asyncio.CancelledError:
                self._failure_code = "startup:CancelledError"
                raise
            except BaseException as error:
                self._failure_code = f"startup:{type(error).__name__}"
                raise RuntimeError("budget_reconciliation_unhealthy") from error
            if self._stop.is_set():
                self._failure_code = "startup:stop_requested"
                raise RuntimeError("budget_reconciliation_unhealthy")
            self._failure_code = None
            try:
                self._worker = cast(
                    asyncio.Task[None],
                    self.startup_recovery._spawn_owned(
                        self._run_required_worker,
                        "expired-budget-reconciler",
                    ),
                )
            except BaseException as error:
                self._failure_code = f"worker_factory:{type(error).__name__}"
                raise RuntimeError("budget_reconciliation_unhealthy") from error
            self._worker.add_done_callback(self._observe_worker_done)
            await asyncio.sleep(0)
            if self._worker.done():
                try:
                    self._worker.result()
                except asyncio.CancelledError as error:
                    self._failure_code = "worker:unexpected_cancel"
                    raise RuntimeError("budget_reconciliation_unhealthy") from error
                except BaseException as error:
                    raise RuntimeError("budget_reconciliation_unhealthy") from error
                else:
                    self._failure_code = "worker:unexpected_exit"
                    raise RuntimeError("budget_reconciliation_unhealthy")
            self._ready = True
        except asyncio.CancelledError:
            await self._cleanup_failed_start_uninterrupted()
            raise
        except BaseException:
            await self._cleanup_failed_start_uninterrupted()
            raise
        finally:
            if self._start_task is start_task:
                self._start_task = None

    def _observe_worker_done(self, task: asyncio.Task[None]) -> None:
        self._ready = False
        try:
            task.result()
        except asyncio.CancelledError:
            if not self._stop.is_set():
                self._failure_code = "worker:unexpected_cancel"
        except BaseException as error:
            if self._failure_code is None:
                self._failure_code = f"worker:{type(error).__name__}"
        else:
            if not self._stop.is_set():
                self._failure_code = "worker:unexpected_exit"

    async def _run_required_worker(self) -> None:
        try:
            await self.reconciler.run_periodically(self._stop)
        except asyncio.CancelledError:
            if not self._stop.is_set():
                self._failure_code = "worker:unexpected_cancel"
                raise
        except BaseException as error:
            self._failure_code = f"worker:{type(error).__name__}"
            raise
        finally:
            self._ready = False
            self.worker_stopped.set()

    def require_ready(self) -> None:
        try:
            self.startup_recovery.require_ready()
        except BaseException as error:
            raise RuntimeError("budget_reconciliation_unhealthy") from error
        if (
            not self._ready
            or self._failure_code is not None
            or self._worker is None
            or self._worker.done()
        ):
            raise RuntimeError("budget_reconciliation_unhealthy")

    async def _stop_cleanup(
        self,
        caller_task: asyncio.Task[Any] | None,
    ) -> BaseException | None:
        primary: BaseException | None = None
        try:
            start_error = await self._cancel_and_observe_start(skip_task=caller_task)
            if start_error is not None:
                primary = start_error
            worker_error = await self._observe_worker_stop()
            if worker_error is not None and primary is None:
                primary = worker_error
        except BaseException as error:
            primary = error
        try:
            await self.startup_recovery.cancel_owned_startup_activity()
        except BaseException as error:
            if primary is None:
                primary = error
        finally:
            await self._release_lease_after_shutdown()
        return primary

    async def _stop_cleanup_uninterrupted(
        self,
        caller_task: asyncio.Task[Any] | None,
    ) -> BaseException | None:
        cleanup = cast(
            asyncio.Task[BaseException | None],
            self.startup_recovery._spawn_owned(
                lambda: self._stop_cleanup(caller_task),
                "budget-reconciliation-stop-cleanup",
            ),
        )
        cancelled = False
        while not cleanup.done():
            try:
                await asyncio.shield(cleanup)
            except asyncio.CancelledError:
                cancelled = True
        try:
            primary = cleanup.result()
        except BaseException as error:
            primary = error
        if cancelled:
            raise asyncio.CancelledError
        return primary

    async def stop(self) -> None:
        self._prepare_shutdown_cleanup()
        caller_task = asyncio.current_task()
        if self._start_task is caller_task:
            self._failure_code = "startup:stop_from_start_task"
            raise RuntimeError("budget_reconciliation_stop_from_start_task")
        primary = await self._stop_cleanup_uninterrupted(caller_task)
        if primary is not None:
            raise primary


class PrivacyPostResponseLifecycle:
    """Readiness boundary for the privacy post-response worker."""

    def __init__(
        self,
        *,
        worker: Any,
        max_safe_backlog: int = 10_000,
    ) -> None:
        self.worker = worker
        self._max_safe_backlog = max_safe_backlog
        self._stop = asyncio.Event()
        self._worker_task: asyncio.Task[None] | None = None
        self._ready = False
        self._failure_code: str | None = "not_started"

    def _backlog_size(self) -> int:
        size = self.worker.unsafe_backlog_size()
        if type(size) is not int or size < 0:
            raise RuntimeError("privacy_post_response_backlog_unsafe")
        return size

    def _require_worker_health_snapshot(self) -> None:
        require_snapshot = getattr(self.worker, "require_healthy_snapshot", None)
        if callable(require_snapshot):
            require_snapshot()

    def _on_worker_fatal(self, error: BaseException) -> None:
        self._ready = False
        self._failure_code = f"worker:{type(error).__name__}"

    async def _sleep_recovery_deferral(self) -> None:
        clock = getattr(self.worker, "clock", None)
        sleep = getattr(clock, "sleep", None)
        if callable(sleep):
            await sleep(1.0)
            return
        await asyncio.sleep(0)

    async def start(self) -> None:
        if self._worker_task is not None:
            raise RuntimeError("privacy_post_response_already_started")
        self._ready = False
        self._failure_code = "starting"
        if not getattr(self.worker, "available", False):
            self._failure_code = "worker_unavailable"
            raise RuntimeError("privacy_post_response_unhealthy")
        if self._backlog_size() > self._max_safe_backlog:
            self._failure_code = "backlog_unsafe"
            raise RuntimeError("privacy_post_response_backlog_unsafe")
        while True:
            try:
                await self.worker.recover_before_ready()
            except PrivacyRecoveryDeferred:
                self._failure_code = "recovery_deferred"
                await self._sleep_recovery_deferral()
                continue
            except BaseException as error:
                self._failure_code = f"recovery:{type(error).__name__}"
                raise RuntimeError("privacy_post_response_recovery_failed") from error
            break
        if self._backlog_size() != 0:
            self._failure_code = "backlog_outstanding"
            raise RuntimeError("privacy_post_response_backlog_unsafe")
        self._require_worker_health_snapshot()
        self._stop = asyncio.Event()
        self._worker_task = asyncio.create_task(
            self.worker.run_periodically(self._stop, self._on_worker_fatal),
            name="privacy-post-response-worker",
        )
        self._worker_task.add_done_callback(self._observe_worker_done)
        await asyncio.sleep(0)
        if self._worker_task.done():
            self._failure_code = "worker:unexpected_exit"
            raise RuntimeError("privacy_post_response_unhealthy")
        self._failure_code = None
        self._ready = True

    def _observe_worker_done(self, task: asyncio.Task[None]) -> None:
        self._ready = False
        try:
            task.result()
        except asyncio.CancelledError:
            if not self._stop.is_set():
                self._failure_code = "worker:unexpected_cancel"
        except BaseException as error:
            if self._failure_code is None:
                self._failure_code = f"worker:{type(error).__name__}"
        else:
            if not self._stop.is_set():
                self._failure_code = "worker:unexpected_exit"

    def require_ready(self) -> None:
        if (
            not self._ready
            or self._failure_code is not None
            or self._worker_task is None
            or self._worker_task.done()
            or not getattr(self.worker, "available", False)
            or self._backlog_size() != 0
        ):
            raise RuntimeError("privacy_post_response_unhealthy")
        self._require_worker_health_snapshot()

    async def stop(self) -> None:
        self._ready = False
        self._stop.set()
        primary: BaseException | None = None
        worker_task = self._worker_task
        if worker_task is not None:
            worker_task.cancel()
            result = (await asyncio.gather(worker_task, return_exceptions=True))[0]
            if isinstance(result, BaseException) and not isinstance(
                result,
                asyncio.CancelledError,
            ):
                primary = result
        try:
            await self.worker.shutdown_drain()
        except BaseException as error:
            primary = error
        self._worker_task = None
        self._failure_code = "not_started"
        if primary is not None:
            raise primary


class ProductionReachyLifecycle:
    """Own production Reachy listener/authentication before budget readiness."""

    def __init__(
        self,
        *,
        wss_server: Any,
        current_session: Any,
        disconnect_safety: Any,
        budget_lifecycle: BudgetReconciliationSupervisor,
        process_lease: CoreProcessLease,
        session_ready_timeout: float,
        stop_loop: Any | None = None,
    ) -> None:
        self._wss_server = wss_server
        self._current_session = current_session
        self._disconnect_safety = disconnect_safety
        self._budget_lifecycle = budget_lifecycle
        self._process_lease = process_lease
        self._session_ready_timeout = _bounded_session_ready_timeout(session_ready_timeout)
        self._stop_loop = stop_loop
        self._stop_loop_task: asyncio.Task[Any] | None = None
        self._stop_loop_failure: BaseException | None = None
        self._stop_loop_failure_cleanup_complete = False
        self._stop_loop_shutdown_task: asyncio.Task[Any] | None = None
        self._start_task: asyncio.Task[Any] | None = None
        self._started = False
        self._state_lock = asyncio.Lock()
        self._stop_lock = asyncio.Lock()
        self._stopping = False
        self._cleanup_pending = False

    async def start(self) -> None:
        owner = asyncio.current_task()
        if owner is None:
            raise RuntimeError("reachy_production_lifecycle_start_owner_missing")
        async with self._state_lock:
            if self._stopping:
                raise RuntimeError("reachy_production_lifecycle_stop_in_progress")
            if self._cleanup_pending:
                raise RuntimeError("reachy_production_lifecycle_cleanup_pending")
            if self._started:
                raise RuntimeError("reachy_production_lifecycle_already_started")
            if self._start_task is not None and not self._start_task.done():
                raise RuntimeError("reachy_production_lifecycle_start_in_progress")
            self._start_task = owner
        try:
            self._process_lease.require_held()
            await self._open_publication_generation()
            await self._wss_server.start()
            await self._current_session.wait_authenticated(self._session_ready_timeout)
            await self._start_stop_loop()
            await self._budget_lifecycle.start()
            async with self._state_lock:
                self._started = True
                self._cleanup_pending = False
        except BaseException as error:
            cleanup_error, cleanup_cancelled = await self._cleanup_failed_start_uninterrupted()
            if cleanup_error is not None:
                async with self._state_lock:
                    self._cleanup_pending = True
                if isinstance(error, asyncio.CancelledError):
                    _raise_start_cancelled_after_cleanup_error(error, cleanup_error)
                if cleanup_cancelled:
                    _raise_start_cancelled_after_cleanup_error(error, cleanup_error)
                _raise_start_failure_with_cleanup_error(error, cleanup_error)
            if cleanup_cancelled:
                _raise_start_cancelled_after_cleanup(error)
            raise
        finally:
            async with self._state_lock:
                if self._start_task is owner:
                    self._start_task = None

    async def stop(self) -> None:
        await self._stop(surface_stop_loop_failure=True)

    async def _stop(self, *, surface_stop_loop_failure: bool) -> None:
        async with self._state_lock:
            if self._stopping:
                raise RuntimeError("reachy_production_lifecycle_stop_in_progress")
            if (
                surface_stop_loop_failure
                and self._stop_loop_failure is not None
                and not self._started
                and (not self._cleanup_pending or self._stop_loop_failure_cleanup_complete)
            ):
                failure = self._stop_loop_failure
                self._stop_loop_failure = None
                self._stop_loop_failure_cleanup_complete = False
                self._cleanup_pending = False
                raise failure
            self._stopping = True
        async with self._stop_lock:
            try:
                caller_task = asyncio.current_task()
                if self._start_task is caller_task:
                    raise RuntimeError("reachy_production_lifecycle_stop_from_start_task")
                (
                    primary,
                    cleanup_cancelled,
                    cleanup_completed,
                ) = await self._stop_cleanup_uninterrupted(
                    caller_task,
                    surface_stop_loop_failure=surface_stop_loop_failure,
                )
                stop_loop_failure_reported = (
                    surface_stop_loop_failure
                    and primary is not None
                    and primary is self._stop_loop_failure
                )
                if cleanup_completed:
                    async with self._state_lock:
                        self._started = False
                        self._cleanup_pending = (
                            not surface_stop_loop_failure and self._stop_loop_failure is not None
                        )
                        self._stop_loop_failure_cleanup_complete = self._cleanup_pending
                        if stop_loop_failure_reported:
                            self._stop_loop_failure = None
                            self._stop_loop_failure_cleanup_complete = False
                else:
                    async with self._state_lock:
                        self._cleanup_pending = True
                if cleanup_cancelled:
                    _raise_stop_cancelled_after_cleanup(primary)
                if primary is not None:
                    raise primary
            finally:
                async with self._state_lock:
                    self._stopping = False

    async def _open_publication_generation(self) -> None:
        open_publication_generation = getattr(
            self._current_session,
            "open_publication_generation",
            None,
        )
        if callable(open_publication_generation):
            await open_publication_generation()
            return
        await self._current_session.withdraw_authority()

    async def _begin_shutdown_drain(self) -> None:
        begin_shutdown_drain = getattr(self._current_session, "begin_shutdown_drain", None)
        if callable(begin_shutdown_drain):
            await begin_shutdown_drain()
            return
        self._current_session.withdraw_readiness()

    async def _start_stop_loop(self) -> None:
        if self._stop_loop is None:
            return
        if self._stop_loop_task is not None and not self._stop_loop_task.done():
            raise RuntimeError("reachy_stop_loop_already_started")
        run = getattr(self._stop_loop, "run", None)
        if not callable(run):
            raise TypeError("reachy stop loop required")
        task = self._budget_lifecycle.startup_recovery._spawn_owned(
            run,
            "reachy-stop-input-loop",
        )
        self._stop_loop_task = task
        task.add_done_callback(self._observe_stop_loop_done)
        await asyncio.sleep(0)
        if not task.done():
            return
        try:
            task.result()
        except asyncio.CancelledError as error:
            raise RuntimeError("reachy_stop_loop_unavailable") from error
        except BaseException:
            raise
        raise RuntimeError("reachy_stop_loop_exited")

    def _observe_stop_loop_done(self, task: asyncio.Task[Any]) -> None:
        if self._stop_loop_task is not task:
            with suppress(BaseException):
                task.result()
            return
        failure: BaseException
        try:
            task.result()
        except asyncio.CancelledError as error:
            if self._stopping:
                return
            failure = _normalized_unexpected_stop_loop_cancellation(error)
        except BaseException as error:
            if self._stopping:
                return
            failure = error
        else:
            if self._stopping:
                return
            failure = RuntimeError("reachy_stop_loop_exited")
        self._remember_stop_loop_failure(failure)
        self._withdraw_readiness_after_stop_loop_failure(failure)
        self._schedule_stop_loop_failure_cleanup(failure)

    def _remember_stop_loop_failure(self, failure: BaseException) -> None:
        if self._stop_loop_failure is None:
            self._stop_loop_failure = failure
            self._stop_loop_failure_cleanup_complete = False

    def _withdraw_readiness_after_stop_loop_failure(self, failure: BaseException) -> None:
        withdraw_readiness = getattr(self._current_session, "withdraw_readiness", None)
        if not callable(withdraw_readiness):
            return
        try:
            withdraw_readiness()
        except BaseException as error:
            failure.add_note(f"reachy_stop_loop_readiness_withdrawal:{type(error).__name__}")

    def _schedule_stop_loop_failure_cleanup(self, failure: BaseException) -> None:
        shutdown_task = self._stop_loop_shutdown_task
        if shutdown_task is not None and not shutdown_task.done():
            return
        try:
            cleanup = self._budget_lifecycle.startup_recovery._spawn_owned(
                lambda: self._stop(surface_stop_loop_failure=False),
                "reachy-stop-loop-failure-cleanup",
            )
        except BaseException as error:
            failure.add_note(f"reachy_stop_loop_cleanup_spawn:{type(error).__name__}")
            return
        self._stop_loop_shutdown_task = cleanup
        cleanup.add_done_callback(self._observe_stop_loop_failure_cleanup_done)

    def _observe_stop_loop_failure_cleanup_done(self, task: asyncio.Task[Any]) -> None:
        if self._stop_loop_shutdown_task is task:
            self._stop_loop_shutdown_task = None
        try:
            task.result()
        except BaseException as error:
            failure = self._stop_loop_failure
            if failure is not None and error is not failure:
                failure.add_note(f"reachy_stop_loop_cleanup:{type(error).__name__}")

    async def _cancel_stop_loop(self) -> None:
        task = self._stop_loop_task
        if task is None:
            return
        if not task.done():
            task.cancel()
        try:
            await asyncio.shield(task)
        except asyncio.CancelledError:
            if not task.cancelled() and self._stop_loop_failure is None:
                raise
        except BaseException:
            if self._stop_loop_failure is None:
                raise
        finally:
            if self._stop_loop_task is task:
                self._stop_loop_task = None

    async def _cancel_and_observe_start(
        self,
        caller_task: asyncio.Task[Any] | None,
    ) -> BaseException | None:
        start_task = self._start_task
        if start_task is None or start_task is caller_task:
            return None
        if start_task.done():
            try:
                start_task.result()
            except asyncio.CancelledError:
                return None
            except BaseException as error:
                return error
            return None
        start_task.cancel()
        try:
            result = await asyncio.wait_for(
                asyncio.shield(start_task),
                timeout=self._session_ready_timeout,
            )
        except TimeoutError as error:
            unobserved = RuntimeError("reachy_production_start_stop_unobserved")
            unobserved.__cause__ = error
            return unobserved
        except asyncio.CancelledError:
            return None
        except BaseException as error:
            return error
        if isinstance(result, asyncio.CancelledError):
            return None
        if isinstance(result, BaseException):
            return result
        return None

    async def _cleanup_failed_start(self) -> BaseException | None:
        primary: BaseException | None = None
        primary = await _record_async_cleanup_error(primary, self._begin_shutdown_drain)
        primary = await _record_async_cleanup_error(
            primary,
            self._disconnect_safety.close_media_stop_playback_motion_and_forget_turn,
        )
        primary = await _record_async_cleanup_error(primary, self._wss_server.close)
        primary = await _record_async_cleanup_error(primary, self._cancel_stop_loop)
        if primary is not None:
            return primary
        primary = await _record_async_cleanup_error(
            primary, self._current_session.withdraw_authority
        )
        primary = await _record_async_cleanup_error(primary, self._budget_lifecycle.stop)
        return primary

    async def _cleanup_failed_start_uninterrupted(self) -> tuple[BaseException | None, bool]:
        cleanup = cast(
            asyncio.Task[BaseException | None],
            self._budget_lifecycle.startup_recovery._spawn_owned(
                self._cleanup_failed_start,
                "reachy-production-start-cleanup",
            ),
        )
        cancelled = False
        while not cleanup.done():
            try:
                await asyncio.shield(cleanup)
            except asyncio.CancelledError:
                cancelled = True
        try:
            primary = cleanup.result()
        except BaseException as error:
            primary = error
        return primary, cancelled

    async def _stop_cleanup(
        self,
        caller_task: asyncio.Task[Any] | None,
        *,
        surface_stop_loop_failure: bool,
    ) -> tuple[BaseException | None, bool]:
        stop_loop_failure = self._stop_loop_failure if surface_stop_loop_failure else None
        primary = await self._cancel_and_observe_start(caller_task)
        if primary is None and stop_loop_failure is not None:
            primary = stop_loop_failure
        pre_authority_failed = False
        for operation in (
            self._begin_shutdown_drain,
            self._disconnect_safety.close_media_stop_playback_motion_and_forget_turn,
            self._wss_server.close,
            self._cancel_stop_loop,
        ):
            cleanup_error = await _capture_async_cleanup_error(operation)
            if cleanup_error is not None:
                if primary is None:
                    primary = cleanup_error
                pre_authority_failed = True
        if pre_authority_failed or (primary is not None and primary is not stop_loop_failure):
            return primary, False
        cleanup_completed = True
        for operation in (
            self._current_session.withdraw_authority,
            self._budget_lifecycle.stop,
        ):
            cleanup_error = await _capture_async_cleanup_error(operation)
            if cleanup_error is not None:
                if primary is None:
                    primary = cleanup_error
                cleanup_completed = False
        return primary, cleanup_completed

    async def _stop_cleanup_uninterrupted(
        self,
        caller_task: asyncio.Task[Any] | None,
        *,
        surface_stop_loop_failure: bool,
    ) -> tuple[BaseException | None, bool, bool]:
        cleanup = cast(
            asyncio.Task[tuple[BaseException | None, bool]],
            self._budget_lifecycle.startup_recovery._spawn_owned(
                lambda: self._stop_cleanup(
                    caller_task,
                    surface_stop_loop_failure=surface_stop_loop_failure,
                ),
                "reachy-production-stop-cleanup",
            ),
        )
        cancelled = False
        while not cleanup.done():
            try:
                await asyncio.shield(cleanup)
            except asyncio.CancelledError:
                cancelled = True
        try:
            primary, cleanup_completed = cleanup.result()
        except BaseException as error:
            primary = error
            cleanup_completed = False
        return primary, cancelled, cleanup_completed


async def _record_async_cleanup_error(
    primary: BaseException | None,
    operation: Callable[[], Coroutine[Any, Any, Any]],
) -> BaseException | None:
    try:
        await operation()
    except asyncio.CancelledError:
        if primary is None:
            return asyncio.CancelledError()
    except BaseException as error:
        if primary is None:
            return error
    return primary


async def _capture_async_cleanup_error(
    operation: Callable[[], Coroutine[Any, Any, Any]],
) -> BaseException | None:
    try:
        await operation()
    except asyncio.CancelledError:
        return asyncio.CancelledError()
    except BaseException as error:
        return error
    return None


def _raise_start_failure_with_cleanup_error(
    start_error: BaseException,
    cleanup_error: BaseException,
) -> None:
    raise RuntimeError("reachy_production_start_failed") from BaseExceptionGroup(
        "reachy_production_start_failed",
        [start_error, cleanup_error],
    )


def _raise_start_cancelled_after_cleanup_error(
    start_error: BaseException,
    cleanup_error: BaseException,
) -> None:
    cancellation = asyncio.CancelledError()
    raise cancellation from BaseExceptionGroup(
        "reachy_production_start_failed",
        [start_error, cleanup_error],
    )


def _raise_start_cancelled_after_cleanup(start_error: BaseException) -> None:
    cancellation = asyncio.CancelledError()
    raise cancellation from start_error


def _raise_stop_cancelled_after_cleanup(cleanup_error: BaseException | None) -> None:
    cancellation = asyncio.CancelledError()
    if cleanup_error is not None:
        raise cancellation from cleanup_error
    raise cancellation


def _bounded_session_ready_timeout(value: float) -> float:
    if type(value) not in {float, int}:
        raise TypeError("reachy_session_ready_timeout_invalid")
    timeout = float(value)
    if not math.isfinite(timeout) or timeout <= 0 or timeout > 30:
        raise ValueError("reachy_session_ready_timeout_invalid")
    return timeout


def _normalized_unexpected_stop_loop_cancellation(
    error: asyncio.CancelledError,
) -> RuntimeError:
    normalized = RuntimeError("reachy_stop_loop_unavailable")
    normalized.add_note(f"reachy_stop_loop_failure:{type(error).__name__}")
    return normalized


class _IdentityStopEventPort(Protocol):
    def is_set(self) -> bool: ...


class _IdentityRevocationWorkerPort(Protocol):
    @property
    def available(self) -> bool: ...

    async def recover_and_drain_before_ready(self) -> None: ...

    async def run_periodically(
        self,
        stop: _IdentityStopEventPort,
        on_fatal: Callable[[BaseException], object],
    ) -> None: ...

    async def wait_running(self) -> None: ...


class _IdentityTaskGroupPort(Protocol):
    def create_task(self, coroutine: Coroutine[object, object, None]) -> object: ...


async def start_identity_runtime(
    handler_registry: Mapping[str, object],
    revocation_worker: _IdentityRevocationWorkerPort,
    readiness: asyncio.Event,
    task_group: _IdentityTaskGroupPort,
    stop: _IdentityStopEventPort,
    *,
    search_route_revocation_worker: _IdentityRevocationWorkerPort | None = None,
) -> None:
    if set(handler_registry) != set(POST_COMMIT_FAMILIES):
        raise RuntimeError("complete_post_commit_revocation_handlers_required")
    readiness.clear()
    if revocation_worker is None or not revocation_worker.available:
        raise RuntimeError("subject revocation worker unavailable")
    await revocation_worker.recover_and_drain_before_ready()
    if search_route_revocation_worker is not None and not search_route_revocation_worker.available:
        raise RuntimeError("search route revocation worker unavailable")
    if search_route_revocation_worker is not None:
        await search_route_revocation_worker.recover_and_drain_before_ready()
    task_group.create_task(
        revocation_worker.run_periodically(
            stop,
            lambda _error: readiness.clear(),
        )
    )
    if search_route_revocation_worker is not None:
        task_group.create_task(
            search_route_revocation_worker.run_periodically(
                stop,
                lambda _error: readiness.clear(),
            )
        )
    await revocation_worker.wait_running()
    if search_route_revocation_worker is not None:
        await search_route_revocation_worker.wait_running()
    readiness.set()
