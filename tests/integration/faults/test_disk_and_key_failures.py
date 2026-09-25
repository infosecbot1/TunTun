from __future__ import annotations

import asyncio
import gc
import warnings
from collections.abc import Coroutine
from dataclasses import dataclass, field
from typing import Any

import pytest
from tuntun_core.services.resilience.faults import (
    AuditIntegrityFailure,
    ClockRegressionFailure,
    FaultCategory,
    FaultPolicy,
    KeyUnavailableFailure,
    QueueSaturatedFailure,
    StorageUnavailableFailure,
    TransientProviderFailure,
)
from tuntun_core.services.resilience.recovery import RestartRecovery, RestartRecoveryError


@pytest.mark.parametrize(
    ("error", "category"),
    (
        (StorageUnavailableFailure(), FaultCategory.STORAGE_UNAVAILABLE),
        (KeyUnavailableFailure(), FaultCategory.KEY_UNAVAILABLE),
        (AuditIntegrityFailure(), FaultCategory.AUDIT_INTEGRITY),
        (ClockRegressionFailure(), FaultCategory.CLOCK_REGRESSION),
    ),
)
def test_storage_key_and_audit_failures_require_error_safe_without_plaintext_fallback(
    error: Exception,
    category: FaultCategory,
) -> None:
    decision = FaultPolicy().decide(error)

    assert decision.category is category
    assert decision.runtime_state == "error_safe"
    assert decision.offline_essentials_allowed is True
    assert decision.cloud_allowed is False
    assert decision.memory_mutation_allowed is False
    assert decision.auth_mutation_allowed is False
    assert decision.plaintext_fallback_allowed is False


@pytest.mark.parametrize(
    ("error", "category"),
    (
        (TransientProviderFailure(), FaultCategory.TRANSIENT_PROVIDER),
        (QueueSaturatedFailure(), FaultCategory.QUEUE_SATURATED),
    ),
)
def test_transient_and_saturation_failures_degrade_to_offline_essentials(
    error: Exception,
    category: FaultCategory,
) -> None:
    decision = FaultPolicy().decide(error)
    assert decision.category is category
    assert decision.runtime_state == "offline_essential"
    assert decision.offline_essentials_allowed is True
    assert decision.cloud_allowed is False
    assert decision.plaintext_fallback_allowed is False


def test_unknown_faults_fail_safe_and_non_exceptions_are_rejected() -> None:
    assert FaultPolicy().decide(RuntimeError()).category is FaultCategory.UNKNOWN
    with pytest.raises(TypeError, match="requires an exception"):
        FaultPolicy().decide(object())  # type: ignore[arg-type]


@dataclass
class Step:
    name: str
    events: list[str]
    failure: BaseException | None = None

    async def run(self) -> None:
        self.events.append(self.name)
        if self.failure is not None:
            raise self.failure


@dataclass
class ErrorSafe:
    events: list[str]
    reasons: list[str] = field(default_factory=list)

    async def enter_error_safe(self, reason: str) -> None:
        self.events.append("error_safe")
        self.reasons.append(reason)


@pytest.mark.asyncio
async def test_restart_recovery_runs_every_cleanup_and_latches_error_safe_on_any_failure() -> None:
    events: list[str] = []
    error_safe = ErrorSafe(events)
    recovery = RestartRecovery(
        settle_ambiguous=Step("settle", events, OSError("private path")).run,
        reconcile_idempotency=Step("idempotency", events).run,
        discard_stale_media=Step("media", events).run,
        preserve_unapproved_proposals=Step("proposals", events).run,
        error_safe=error_safe,
    )

    with pytest.raises(RestartRecoveryError) as captured:
        await recovery.reconcile()

    assert events == ["settle", "idempotency", "media", "proposals", "error_safe"]
    assert captured.value.failed_steps == ("settle_ambiguous",)
    assert str(captured.value) == "restart_reconciliation_failed"
    assert error_safe.reasons == ["restart_reconciliation_failed"]


@pytest.mark.asyncio
async def test_successful_restart_recovery_reports_only_content_free_step_names() -> None:
    events: list[str] = []
    error_safe = ErrorSafe(events)
    recovery = RestartRecovery(
        settle_ambiguous=Step("settle", events).run,
        reconcile_idempotency=Step("idempotency", events).run,
        discard_stale_media=Step("media", events).run,
        preserve_unapproved_proposals=Step("proposals", events).run,
        error_safe=error_safe,
    )

    report = await recovery.reconcile()

    assert report.completed_steps == (
        "settle_ambiguous",
        "reconcile_idempotency",
        "discard_stale_media",
        "preserve_unapproved_proposals",
    )
    assert report.failed_steps == ()
    assert report.error_safe_latched is False
    assert events == ["settle", "idempotency", "media", "proposals"]


@pytest.mark.asyncio
async def test_task_factory_cancellation_remains_primary_without_invoking_recovery() -> None:
    events: list[str] = []
    operation = Step("operation", events).run
    recovery = RestartRecovery(
        settle_ambiguous=operation,
        reconcile_idempotency=operation,
        discard_stale_media=operation,
        preserve_unapproved_proposals=operation,
        error_safe=ErrorSafe(events),
    )
    cancellation = asyncio.CancelledError("synthetic_task_factory_cancellation")

    def cancelling_factory(
        loop: asyncio.AbstractEventLoop,
        coroutine: Coroutine[Any, Any, Any],
        **kwargs: Any,
    ) -> asyncio.Task[Any]:
        del loop, coroutine, kwargs
        raise cancellation

    loop = asyncio.get_running_loop()
    previous_factory = loop.get_task_factory()
    caught: BaseException | None = None
    with warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter("always")
        loop.set_task_factory(cancelling_factory)
        try:
            try:
                await recovery.reconcile()
            except BaseException as error:
                caught = error
        finally:
            loop.set_task_factory(previous_factory)
        cancellation.__traceback__ = None
        gc.collect()

    assert caught is cancellation
    assert events == []
    assert not any("was never awaited" in str(item.message) for item in captured)


@pytest.mark.asyncio
async def test_concurrent_restart_callers_share_one_successful_reconciliation() -> None:
    events: list[str] = []
    entered = asyncio.Event()
    release = asyncio.Event()

    async def settle() -> None:
        events.append("settle")
        entered.set()
        await release.wait()

    error_safe = ErrorSafe(events)
    recovery = RestartRecovery(
        settle_ambiguous=settle,
        reconcile_idempotency=Step("idempotency", events).run,
        discard_stale_media=Step("media", events).run,
        preserve_unapproved_proposals=Step("proposals", events).run,
        error_safe=error_safe,
    )

    first = asyncio.create_task(recovery.reconcile())
    await entered.wait()
    second = asyncio.create_task(recovery.reconcile())
    release.set()

    assert await first == await second
    assert events == ["settle", "idempotency", "media", "proposals"]


@pytest.mark.asyncio
async def test_concurrent_restart_callers_share_one_failed_reconciliation() -> None:
    events: list[str] = []
    entered = asyncio.Event()
    release = asyncio.Event()

    async def settle() -> None:
        events.append("settle")
        entered.set()
        await release.wait()
        raise OSError("private state path")

    error_safe = ErrorSafe(events)
    recovery = RestartRecovery(
        settle_ambiguous=settle,
        reconcile_idempotency=Step("idempotency", events).run,
        discard_stale_media=Step("media", events).run,
        preserve_unapproved_proposals=Step("proposals", events).run,
        error_safe=error_safe,
    )

    first = asyncio.create_task(recovery.reconcile())
    await entered.wait()
    second = asyncio.create_task(recovery.reconcile())
    release.set()

    errors: list[RestartRecoveryError] = []
    for task in (first, second):
        with pytest.raises(RestartRecoveryError) as captured:
            await task
        errors.append(captured.value)

    assert errors[0] is errors[1]
    assert errors[0].failed_steps == ("settle_ambiguous",)
    assert events == ["settle", "idempotency", "media", "proposals", "error_safe"]
    assert error_safe.reasons == ["restart_reconciliation_failed"]


@pytest.mark.asyncio
async def test_restart_recovery_retries_after_failed_attempt_latches_error_safe() -> None:
    events: list[str] = []
    error_safe = ErrorSafe(events)
    fail_first_settle = Step("settle-fail", events, OSError("private state path"))
    retry_settle = Step("settle-ok", events)

    async def settle() -> None:
        if "settle-fail" not in events:
            await fail_first_settle.run()
            return
        await retry_settle.run()

    recovery = RestartRecovery(
        settle_ambiguous=settle,
        reconcile_idempotency=Step("idempotency", events).run,
        discard_stale_media=Step("media", events).run,
        preserve_unapproved_proposals=Step("proposals", events).run,
        error_safe=error_safe,
    )

    with pytest.raises(RestartRecoveryError) as captured:
        await recovery.reconcile()

    assert captured.value.failed_steps == ("settle_ambiguous",)
    assert events == ["settle-fail", "idempotency", "media", "proposals", "error_safe"]
    assert error_safe.reasons == ["restart_reconciliation_failed"]

    report = await recovery.reconcile()

    assert report.completed_steps == (
        "settle_ambiguous",
        "reconcile_idempotency",
        "discard_stale_media",
        "preserve_unapproved_proposals",
    )
    assert report.failed_steps == ()
    assert events == [
        "settle-fail",
        "idempotency",
        "media",
        "proposals",
        "error_safe",
        "settle-ok",
        "idempotency",
        "media",
        "proposals",
    ]


@pytest.mark.asyncio
async def test_hung_cleanup_is_bounded_and_does_not_prevent_other_cleanup() -> None:
    events: list[str] = []
    never = asyncio.Event()

    async def hung() -> None:
        events.append("settle")
        await never.wait()

    error_safe = ErrorSafe(events)
    recovery = RestartRecovery(
        settle_ambiguous=hung,
        reconcile_idempotency=Step("idempotency", events).run,
        discard_stale_media=Step("media", events).run,
        preserve_unapproved_proposals=Step("proposals", events).run,
        error_safe=error_safe,
        step_timeout_seconds=0.01,
    )

    with pytest.raises(RestartRecoveryError) as captured:
        await recovery.reconcile()

    assert captured.value.failed_steps == ("settle_ambiguous",)
    assert events == ["settle", "idempotency", "media", "proposals", "error_safe"]


@pytest.mark.asyncio
async def test_cancellation_suppressing_cleanup_is_bounded_observed_and_continues() -> None:
    events: list[str] = []
    cancelled = asyncio.Event()
    release_suppressed_cleanup = asyncio.Event()
    late_cleanup_finished = asyncio.Event()
    loop = asyncio.get_running_loop()
    loop_errors: list[object] = []
    previous_exception_handler = loop.get_exception_handler()

    def capture_loop_error(_loop: asyncio.AbstractEventLoop, context: dict[str, object]) -> None:
        loop_errors.append(context.get("exception") or context.get("message"))

    async def suppressing_cleanup() -> None:
        events.append("settle")
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            events.append("settle-cancel-suppressed")
            cancelled.set()
            await release_suppressed_cleanup.wait()
            late_cleanup_finished.set()
            raise RuntimeError("late cleanup failure must be observed") from None

    loop.set_exception_handler(capture_loop_error)
    recovery = RestartRecovery(
        settle_ambiguous=suppressing_cleanup,
        reconcile_idempotency=Step("idempotency", events).run,
        discard_stale_media=Step("media", events).run,
        preserve_unapproved_proposals=Step("proposals", events).run,
        error_safe=ErrorSafe(events),
        step_timeout_seconds=0.01,
    )
    reconcile_task = asyncio.create_task(recovery.reconcile())

    try:
        await asyncio.wait_for(cancelled.wait(), 1.0)
        await asyncio.sleep(0.05)
        assert reconcile_task.done()
        with pytest.raises(RestartRecoveryError) as captured:
            await reconcile_task
        assert captured.value.failed_steps == ("settle_ambiguous",)
        assert events == [
            "settle",
            "settle-cancel-suppressed",
            "idempotency",
            "media",
            "proposals",
            "error_safe",
        ]
        release_suppressed_cleanup.set()
        await asyncio.wait_for(late_cleanup_finished.wait(), 1.0)
        await asyncio.sleep(0)
        assert loop_errors == []
    finally:
        loop.set_exception_handler(previous_exception_handler)
        release_suppressed_cleanup.set()
        if not reconcile_task.done():
            reconcile_task.cancel()
        await asyncio.gather(reconcile_task, return_exceptions=True)


@pytest.mark.asyncio
async def test_cancellation_still_attempts_cleanup_and_latches_error_safe() -> None:
    events: list[str] = []
    error_safe = ErrorSafe(events)
    recovery = RestartRecovery(
        settle_ambiguous=Step("settle", events, asyncio.CancelledError()).run,
        reconcile_idempotency=Step("idempotency", events).run,
        discard_stale_media=Step("media", events).run,
        preserve_unapproved_proposals=Step("proposals", events).run,
        error_safe=error_safe,
    )

    with pytest.raises(asyncio.CancelledError):
        await recovery.reconcile()

    assert events == ["settle", "idempotency", "media", "proposals", "error_safe"]


@pytest.mark.asyncio
async def test_repeated_cleanup_cancellation_preserves_the_first_cancellation() -> None:
    events: list[str] = []
    error_safe = ErrorSafe(events)
    first = asyncio.CancelledError("first")
    recovery = RestartRecovery(
        settle_ambiguous=Step("settle", events, first).run,
        reconcile_idempotency=Step("idempotency", events, asyncio.CancelledError("second")).run,
        discard_stale_media=Step("media", events).run,
        preserve_unapproved_proposals=Step("proposals", events).run,
        error_safe=error_safe,
    )

    with pytest.raises(asyncio.CancelledError) as captured:
        await recovery.reconcile()
    assert captured.value is first
    assert events == ["settle", "idempotency", "media", "proposals", "error_safe"]


@pytest.mark.asyncio
async def test_error_safe_latch_failure_is_reported_without_private_error_text() -> None:
    events: list[str] = []

    class FailingErrorSafe:
        async def enter_error_safe(self, reason: str) -> None:
            events.append(reason)
            raise RuntimeError("private failure detail")

    recovery = RestartRecovery(
        settle_ambiguous=Step("settle", events, OSError("private path")).run,
        reconcile_idempotency=Step("idempotency", events).run,
        discard_stale_media=Step("media", events).run,
        preserve_unapproved_proposals=Step("proposals", events).run,
        error_safe=FailingErrorSafe(),
    )

    with pytest.raises(RestartRecoveryError) as captured:
        await recovery.reconcile()
    assert captured.value.failed_steps == ("settle_ambiguous", "enter_error_safe")
    assert "private" not in str(captured.value)


@pytest.mark.asyncio
async def test_error_safe_latch_cancellation_propagates_after_all_cleanup() -> None:
    events: list[str] = []

    class CancelledErrorSafe:
        async def enter_error_safe(self, reason: str) -> None:
            events.append(reason)
            raise asyncio.CancelledError("latch cancelled")

    recovery = RestartRecovery(
        settle_ambiguous=Step("settle", events, OSError()).run,
        reconcile_idempotency=Step("idempotency", events).run,
        discard_stale_media=Step("media", events).run,
        preserve_unapproved_proposals=Step("proposals", events).run,
        error_safe=CancelledErrorSafe(),
    )

    with pytest.raises(asyncio.CancelledError, match="latch cancelled"):
        await recovery.reconcile()
    assert events == [
        "settle",
        "idempotency",
        "media",
        "proposals",
        "restart_reconciliation_failed",
    ]


def test_restart_recovery_rejects_invalid_ports_and_timeouts() -> None:
    events: list[str] = []
    valid = Step("valid", events).run
    error_safe = ErrorSafe(events)
    with pytest.raises(TypeError, match="operations"):
        RestartRecovery(
            settle_ambiguous=None,  # type: ignore[arg-type]
            reconcile_idempotency=valid,
            discard_stale_media=valid,
            preserve_unapproved_proposals=valid,
            error_safe=error_safe,
        )
    with pytest.raises(TypeError, match="controller"):
        RestartRecovery(
            settle_ambiguous=valid,
            reconcile_idempotency=valid,
            discard_stale_media=valid,
            preserve_unapproved_proposals=valid,
            error_safe=object(),  # type: ignore[arg-type]
        )
    for timeout in (True, 0.0, float("inf")):
        with pytest.raises((TypeError, ValueError), match="timeout"):
            RestartRecovery(
                settle_ambiguous=valid,
                reconcile_idempotency=valid,
                discard_stale_media=valid,
                preserve_unapproved_proposals=valid,
                error_safe=error_safe,
                step_timeout_seconds=timeout,
            )
