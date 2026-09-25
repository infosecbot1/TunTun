"""Passive original and cleanup custody around the accepted answer fixture."""

from __future__ import annotations

from contextlib import asynccontextmanager, suppress

import pytest
from tuntun_core.adapters.sqlcipher.async_unit_of_work import (
    AsyncUnitOfWork,
    AsyncUnitOfWorkFactory,
)
from tuntun_core.services.search.operation_handoff import _OperationHandoff

from tests.fixtures.search_answer_path import answer_fixture


@asynccontextmanager
async def _observed_answer_fixture(
    database, clock, catalog, evidence, *, invoke, orchestrators, subject_mode
):
    captured = None
    primary = None
    with pytest.MonkeyPatch.context() as patch:
        try:
            async with answer_fixture(
                database,
                clock,
                catalog,
                evidence,
                invoke=invoke,
                orchestrators=orchestrators,
                subject_mode=subject_mode,
            ) as f:
                if subject_mode == "captured":
                    captured = f
                    f.capture_originals = f.originals
                    f.capture_entries = []
                    f.capture_cleanups = []
                    f.capture_observation_complete = False
                    f.capture_observation_error = None
                    try:
                        _observe_answer_capture(f, patch)
                    except BaseException as error:
                        f.capture_observation_error = error
                        _retain_answer_capture_error(f, error)
                        raise
                    f.capture_observation_complete = True
                yield f
        except BaseException as error:
            primary = error
            raise
        finally:
            if captured is not None:
                try:
                    _check_answer_capture(captured)
                except BaseException as error:
                    _retain_answer_capture_error(captured, error)
                    if primary is None:
                        raise
                    with suppress(BaseException):
                        BaseException.add_note(
                            primary, f"Answer original custody retained: {type(error).__name__}"
                        )


def _retain_answer_capture_error(f, error):
    if not any(item is error for item in f.database.additional_cleanup_errors):
        f.database.additional_cleanup_errors.append(error)


def _observe_answer_capture(f, patch):
    capture = f.capture
    assert capture is not None and f.originals is capture.originals
    assert f.provider_context is capture.context and f.subject is capture.subject
    assert f.sessions is capture.sessions and f.sessions.active is f.admission
    assert f.tracker is capture.tracker and f.adult is capture.adult
    assert f.bridge._subject_source is capture.source
    assert capture.source._uow_factory is f.database.factory
    make, enter, request = (
        AsyncUnitOfWorkFactory.__call__,
        AsyncUnitOfWork.__aenter__,
        _OperationHandoff._request,
    )

    def observe_make(factory):
        original = make(factory)
        if factory is f.database.factory:
            try:
                assert not any(item is original for item in f.capture_originals)
                assert not any(item is original for item in capture.setup_originals)
                f.capture_originals.append(original)
            except BaseException as error:
                _retain_answer_capture_error(f, error)
                raise
        return original

    async def observe_enter(original):
        if original._transaction_lock is f.database.factory._transaction_lock:
            try:
                assert sum(item is original for item in f.capture_originals) == 1
                assert not any(item is original for item in f.capture_entries)
                f.capture_entries.append(original)
            except BaseException as error:
                _retain_answer_capture_error(f, error)
                raise
        return await enter(original)

    def observe_request(handoff, record, reason):
        cleanup = request(handoff, record, reason)
        if handoff is f.workflow._handoff:
            if not any(item is cleanup for item in f.capture_cleanups):
                f.capture_cleanups.append(cleanup)
            task = cleanup.owner
            if task is not None:
                retained = f.database.additional_cleanup_tasks
                if not any(item is task for item in retained):
                    retained.append(task)
                assert sum(item is task for item in retained) == 1
        return cleanup

    patch.setattr(AsyncUnitOfWorkFactory, "__call__", observe_make)
    patch.setattr(AsyncUnitOfWork, "__aenter__", observe_enter)
    patch.setattr(_OperationHandoff, "_request", observe_request)


def _check_answer_capture(f):
    if not f.capture_observation_complete:
        if f.capture_observation_error is not None:
            raise f.capture_observation_error
        raise RuntimeError("answer_capture_observation_incomplete")
    assert f.capture.originals is f.capture_originals
    for original in f.capture_originals:
        assert sum(item is original for item in f.capture_originals) == 1
        assert sum(item is original for item in f.capture_entries) == 1
        if not original.terminal_release_complete:
            raise RuntimeError("answer_capture_original_pending")
    for cleanup in f.capture_cleanups:
        if cleanup.setup_error is not None:
            raise cleanup.setup_error
        task = cleanup.owner
        if task is None or not task.done():
            raise RuntimeError("answer_capture_cleanup_pending")
        result = task.result()
        if result.error is not None:
            raise result.error
