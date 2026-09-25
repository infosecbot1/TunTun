"""Existing-interface proof that a live descriptor is not lease acquisition."""

from __future__ import annotations

import fcntl
import gc
import os
import weakref
from copy import copy
from pathlib import Path

import pytest
from tuntun_core.bootstrap import lifecycle as lifecycle_module
from tuntun_core.bootstrap.lifecycle import CoreProcessLease


def _lock_path(tmp_path: Path) -> Path:
    state = tmp_path / "lease-identity-state"
    state.mkdir(mode=0o700)
    state.chmod(0o700)
    return state / "core-process.lock"


def test_direct_unlocked_descriptor_is_not_a_held_lease(tmp_path: Path) -> None:
    path = _lock_path(tmp_path)
    descriptor = os.open(
        path, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC | os.O_NOFOLLOW, 0o600
    )
    try:
        # The test owns this open file but never acquires flock. Reject either
        # direct construction or its claim of held authority; fstat is not proof.
        with pytest.raises((RuntimeError, TypeError, PermissionError)):
            candidate = CoreProcessLease(path, descriptor)
            candidate.require_held()
    finally:
        os.close(descriptor)


def test_copy_of_genuine_lease_cannot_claim_acquisition(tmp_path: Path) -> None:
    original = CoreProcessLease.acquire(_lock_path(tmp_path))
    try:
        original.require_held()
        with pytest.raises((RuntimeError, TypeError, PermissionError)):
            candidate = copy(original)
            candidate.require_held()
        # Denying the copy must not disturb the actual acquisition.
        original.require_held()
    finally:
        original.release_after_shutdown()


def test_copy_cannot_unlock_or_close_the_original_lease(tmp_path: Path) -> None:
    original = CoreProcessLease.acquire(_lock_path(tmp_path))
    try:
        with pytest.raises((RuntimeError, TypeError, PermissionError)):
            candidate = copy(original)
            candidate.release_after_shutdown()
        original.require_held()
    finally:
        # On the unfixed code the copy really closes the original descriptor.
        # Observe that exact original through its own API before teardown, so a
        # redundant close cannot replace the meaningful DID NOT RAISE failure.
        try:
            original.require_held()
        except RuntimeError as error:
            if str(error) != "core_process_lease_not_held":
                raise
        original.release_after_shutdown()


def test_fabricated_and_copied_release_do_not_unlock_original(tmp_path: Path) -> None:
    original = CoreProcessLease.acquire(_lock_path(tmp_path))
    try:
        for candidate in (copy(original), CoreProcessLease(original.path, original._descriptor)):
            with pytest.raises(RuntimeError, match="^core_process_lease_not_acquired$"):
                candidate.release_after_shutdown()
            original.require_held()
            with pytest.raises(RuntimeError, match="^core_process_lease_held$"):
                CoreProcessLease.acquire(original.path)
    finally:
        original.release_after_shutdown()


def test_successful_release_is_idempotent_only_for_original(tmp_path: Path) -> None:
    original = CoreProcessLease.acquire(_lock_path(tmp_path))
    original.release_after_shutdown()
    original.release_after_shutdown()
    with pytest.raises(RuntimeError, match="^core_process_lease_not_held$"):
        original.require_held()
    with pytest.raises(RuntimeError, match="^core_process_lease_not_acquired$"):
        copy(original).release_after_shutdown()
    replacement = CoreProcessLease.acquire(original.path)
    try:
        replacement.require_held()
        original.release_after_shutdown()
        replacement.require_held()
    finally:
        replacement.release_after_shutdown()


@pytest.mark.parametrize("change", ["file", "parent", "file_mode", "parent_mode"])
def test_path_drift_denies_authority_but_closes_only_original(tmp_path: Path, change: str) -> None:
    original = CoreProcessLease.acquire(_lock_path(tmp_path))
    original_path = original.path
    moved = original_path.with_name("old.lock")
    moved_parent = original_path.parent.with_name("old-state")
    try:
        if change == "file":
            original_path.rename(moved)
            replacement = os.open(original_path, os.O_CREAT | os.O_EXCL | os.O_RDWR, 0o600)
            os.close(replacement)
        elif change == "parent":
            original_path.parent.rename(moved_parent)
            original_path.parent.mkdir(mode=0o700)
            replacement = os.open(original_path, os.O_CREAT | os.O_EXCL | os.O_RDWR, 0o600)
            os.close(replacement)
        elif change == "file_mode":
            original_path.chmod(0o640)
        else:
            original_path.parent.chmod(0o750)
        with pytest.raises(RuntimeError, match="^core_process_lease_not_held$"):
            original.require_held()
        with pytest.raises(RuntimeError, match="^core_process_lease_not_held$"):
            original.require_held()
    finally:
        # Release authentic descriptor while permissions/path still differ.
        original.release_after_shutdown()
        if change == "file_mode":
            original_path.chmod(0o600)
        elif change == "parent_mode":
            original_path.parent.chmod(0o700)
    successor = CoreProcessLease.acquire(original_path)
    try:
        successor.require_held()
    finally:
        successor.release_after_shutdown()


def test_closed_descriptor_and_different_inode_reuse_cannot_release_other_file(
    tmp_path: Path,
) -> None:
    original = CoreProcessLease.acquire(_lock_path(tmp_path))
    descriptor = original._descriptor
    os.close(descriptor)
    other = os.open(tmp_path / "unrelated", os.O_CREAT | os.O_EXCL | os.O_RDWR, 0o600)
    if other != descriptor:
        os.dup2(other, descriptor)
        os.close(other)
    try:
        with pytest.raises(RuntimeError, match="^core_process_lease_not_held$"):
            original.require_held()
        with pytest.raises(RuntimeError, match="^core_process_lease_native_identity_changed$"):
            original.release_after_shutdown()
        os.fstat(descriptor)
        registration = lifecycle_module._CORE_PROCESS_LEASES[original]
        assert registration.stage == "invalid"
        assert original in lifecycle_module._CORE_PROCESS_LEASE_CUSTODY
    finally:
        # Test owns this unrelated replacement descriptor, not the stale lease.
        os.close(descriptor)
        # Quarantine metadata remains; there is intentionally no reset API.


def test_changed_process_identity_cannot_read_or_release(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = CoreProcessLease.acquire(_lock_path(tmp_path))
    actual_pid = os.getpid()
    try:
        with monkeypatch.context() as changed:
            changed.setattr(lifecycle_module.os, "getpid", lambda: actual_pid + 1)
            with pytest.raises(RuntimeError, match="^core_process_lease_not_acquired$"):
                original.require_held()
            with pytest.raises(RuntimeError, match="^core_process_lease_not_acquired$"):
                original.release_after_shutdown()
        original.require_held()
    finally:
        original.release_after_shutdown()


@pytest.mark.parametrize("invalidate", [False, True])
def test_acquired_original_remains_in_custody_until_native_close(
    tmp_path: Path, invalidate: bool
) -> None:
    original = CoreProcessLease.acquire(_lock_path(tmp_path))
    if invalidate:
        original.path.chmod(0o640)
        with pytest.raises(RuntimeError, match="^core_process_lease_not_held$"):
            original.require_held()
        original.path.chmod(0o600)
        with pytest.raises(RuntimeError, match="^core_process_lease_not_held$"):
            original.require_held()
    reference = weakref.ref(original)
    del original
    gc.collect()
    retained = reference()
    assert retained is not None
    if not invalidate:
        retained.require_held()
    retained.release_after_shutdown()
    del retained
    gc.collect()
    assert reference() is None


@pytest.mark.parametrize("stage", ["unlock", "close"])
def test_failed_release_retains_original_stage_and_never_retries_native_calls(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, stage: str
) -> None:
    original = CoreProcessLease.acquire(_lock_path(tmp_path))
    descriptor = original._descriptor
    actual_flock, actual_close = fcntl.flock, os.close
    failure = OSError(f"synthetic {stage} failure before native invocation")
    calls: list[str] = []

    def flock(fd: int, operation: int) -> None:
        if fd == descriptor and operation == fcntl.LOCK_UN:
            calls.append("unlock")
            if stage == "unlock":
                raise failure
        actual_flock(fd, operation)

    def close(fd: int) -> None:
        if fd == descriptor:
            calls.append("close")
            raise failure
        actual_close(fd)

    try:
        with monkeypatch.context() as fault:
            fault.setattr(lifecycle_module.fcntl, "flock", flock)
            fault.setattr(lifecycle_module.os, "close", close)
            with pytest.raises(OSError) as failed:
                original.release_after_shutdown()
            assert failed.value is failure
            expected = ["unlock"] if stage == "unlock" else ["unlock", "close"]
            assert calls == expected
            with pytest.raises(RuntimeError, match="^core_process_lease_release_unresolved$"):
                original.release_after_shutdown()
            assert calls == expected
            with pytest.raises(RuntimeError, match="^core_process_lease_not_held$"):
                original.require_held()
        registration = lifecycle_module._CORE_PROCESS_LEASES[original]
        assert registration.stage == "release_failed"
        assert registration.failure is failure
        assert registration.unlock_complete is (stage == "close")
        assert original in lifecycle_module._CORE_PROCESS_LEASE_CUSTODY
        os.fstat(descriptor)
    finally:
        # This test injected before the native syscall, so it knows the exact
        # original is still open. Real uncertain errors get no such retry.
        actual_flock(descriptor, fcntl.LOCK_UN)
        actual_close(descriptor)
        # Retain failed metadata until this finite pytest process exits.


def test_failed_acquisition_close_preserves_primary_and_unreturned_original(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    before = set(lifecycle_module._CORE_PROCESS_LEASE_CUSTODY)
    path = _lock_path(tmp_path)
    primary = RuntimeError("synthetic acquire failure before flock")
    close_failure = OSError("synthetic close failure before native invocation")
    actual_flock, actual_close = fcntl.flock, os.close
    opened: list[int] = []

    def flock(fd: int, operation: int) -> None:
        if operation == fcntl.LOCK_EX | fcntl.LOCK_NB:
            opened.append(fd)
            raise primary
        actual_flock(fd, operation)

    def close(fd: int) -> None:
        if opened and fd == opened[0]:
            raise close_failure
        actual_close(fd)

    try:
        with monkeypatch.context() as fault:
            fault.setattr(lifecycle_module.fcntl, "flock", flock)
            fault.setattr(lifecycle_module.os, "close", close)
            with pytest.raises(RuntimeError) as failed:
                CoreProcessLease.acquire(path)
            assert failed.value is primary
        assert len(opened) == 1
        retained = set(lifecycle_module._CORE_PROCESS_LEASE_CUSTODY) - before
        assert len(retained) == 1
        original = retained.pop()
        registration = lifecycle_module._CORE_PROCESS_LEASES[original]
        assert registration.path == path
        assert registration.descriptor == opened[0] == original._descriptor
        assert registration.stage == "release_failed"
        assert registration.failure is close_failure
        assert registration.unlock_complete is False
        assert "core_process_lease_acquire_close_unresolved" in primary.__notes__
        with pytest.raises(RuntimeError, match="^core_process_lease_not_held$"):
            original.require_held()
        with pytest.raises(RuntimeError, match="^core_process_lease_release_unresolved$"):
            original.release_after_shutdown()
        os.fstat(opened[0])
    finally:
        # This test knows close failed before its syscall. No production retry,
        # registry reset or fabricated success is used to clean the fixture fd.
        for descriptor in opened:
            actual_close(descriptor)
