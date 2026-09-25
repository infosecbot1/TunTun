"""Existing-interface proof that a live descriptor is not lease acquisition."""

from __future__ import annotations

import os
from copy import copy
from pathlib import Path

import pytest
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
