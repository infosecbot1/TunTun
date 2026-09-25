# Core Process Lease Acquisition Identity Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the existing held-lease interface accept only its exact acquired original, preserve native custody until successful close, and reject copied, fabricated or stale authority.

**Architecture:** Keep one owned descriptor and the current public method signatures. A private identity registry records acquisition stage and original file/parent/PID metadata; an explicit strong custody set retains every open or uncertain original. Serialize acquisition, checking and release with one reentrant lock; completed registrations are weakly retained only for idempotent release.

**Tech Stack:** Python `==3.12.*`, existing POSIX `fcntl`/`os`, pytest and existing `.venv`; no new dependencies.

## Global Constraints

- SOURCE-ONLY plan. ROOT owns runtime and must audit test source before dispatch.
- Every command cwd: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.
- Only production change: `apps/core/src/tuntun_core/bootstrap/lifecycle.py`, the lease implementation and its necessary imports/private records. No accepted search-binding16 edits.
- Only test change: append supplementary tests/imports to `tests/integration/budget/test_core_process_lease_identity.py`; preserve ROOT's three existing-interface baseline bodies verbatim.
- Existing lifecycle beforeimage SHA256 `60876c1737c1edf352ef1069a46f30af935277467aa0bb0954e55426892e8dfb`; baseline SHA256 `29676dd4f1194ec1780caeabd08b24e82f78c5a417076b0a6d64c7d943a3e5e6`.
- ROOT observed genuine baseline RED2 (`a45384`, session69688 terminal): both claims incorrectly pass. This is not a setup/import failure. Do not recreate or relax the assertions.
- ROOT observed the third genuine RED (`527899`, session31532 terminal): the copy actually unlocks/closes the original. Its exact existing teardown prevents a redundant-close error from masking that failure.
- No migration, SQLCipher writer, factory/database binding, process epoch, restart takeover, quiesce or deletion-completion changes. Those remain independent follow-on requirements.
- No Git writes, installs, dependency sync, network/provider, installed data, credentials, listeners, native UI/authentication, robot or VPN. Tests use only private temporary lock files.
- One lifetime-held descriptor, no persistent duplicate handle. Never reacquire a lock during validation or failed release.
- Exact supported-API custody is the contract. A copied object, a live fstat result, a new UUID or a public path is not acquisition proof.
- This does not prove immunity to arbitrary same-process access to private descriptors: close/reopen of the same inode onto the same integer descriptor (ABA), or an out-of-band flock unlock, is not portably detectable by these metadata checks. A contender can disprove an abandoned lock but cannot identify its owner; this plan does not add or overclaim one.
- Shutdown callers must still stop/join the actual workers and native owners before calling release. This class cannot prove that barrier itself.

---

## Task 1: Enforce exact acquisition identity and truthful native custody

**Files:** Modify the two exact paths above. Do not refactor unrelated lifecycle classes.

**Consumes:** `CoreProcessLease.acquire(path: Path)`, `require_held() -> None`, `release_after_shutdown() -> None`, existing startup/shutdown call sites unchanged.

**Produces:** The same interfaces with stricter original-identity validation. `_held` remains a compatibility custody hint; authoritative held state is the registered `held` stage, never that mutable boolean alone. No public reset/registration/force-close method.

- [ ] **Step 1: Preserve ROOT's existing RED and exact beforeimages.**

The existing baseline test file already contains these exact bodies. Do not replace it:

```python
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
```

- [ ] **Step 2: Add imports and replace only the existing CoreProcessLease block.**

Add these imports, allowing only mechanical sorting of the existing import block:

```python
from dataclasses import dataclass
from threading import RLock
from typing import Literal
from weakref import WeakKeyDictionary
```

Replace from `class CoreProcessLease:` through its last method, stopping before
`class DataLifecycleStartupReconcilerPort`, with this complete block:

```python
_CoreLeaseStage = Literal[
    "opening", "held", "invalid", "releasing", "released", "release_failed"
]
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
                    try:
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
        registration = (
            _CORE_PROCESS_LEASES.get(self) if type(self) is CoreProcessLease else None
        )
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
            expected[0], expected[1], stat.S_IFMT(expected[3])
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
                    or _core_file_identity(registration.path.lstat())
                    != registration.file_identity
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
```

`_registered_original` and `_require_original_descriptor` are private helpers
called only inside the serialized public operations; they mint no authority.
The custody set deliberately retains failed originals: this is native quarantine,
not an evictable historical registry. Successful close removes the strong anchor;
the weak registration then lasts only as long as the genuine caller retains it.

- [ ] **Step 3: Append the complete focused regression cases below.**

Add these test imports:

```python
import fcntl
import gc
import weakref

from tuntun_core.bootstrap import lifecycle as lifecycle_module
```

Append without changing the original three tests:

```python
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
```

No fault test forges successful shutdown, changes production registry state or
resets quarantine. The local subprocess exits with no test-owned open descriptor;
failed metadata is deliberately retained until that process exit.

- [ ] **Step 4: Run the exact finite GREEN gates and statics.**

Use ROOT's existing `.venv` only. Wrapper (shell declaration is command text, not
a repository file change):

```sh
bounded() {
  .venv/bin/python -c '
import os, signal, subprocess, sys
def interrupted(signum, frame):
    raise KeyboardInterrupt
signal.signal(signal.SIGTERM, interrupted)
child_env = dict(os.environ, TMPDIR="/private/tmp", PYTHONDONTWRITEBYTECODE="1")
child = subprocess.Popen(sys.argv[1:], start_new_session=True, env=child_env)
try:
    result = child.wait(timeout=180)
except BaseException:
    try:
        os.killpg(child.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    child.wait(timeout=10)
    raise
raise SystemExit(result)
' "$@"
}
```

```sh
bounded .venv/bin/pytest -p no:cacheprovider -q tests/integration/budget/test_core_process_lease_identity.py
bounded .venv/bin/pytest -p no:cacheprovider -q \
  tests/integration/budget/test_expiry_reconciliation.py::test_competing_core_process_lease_blocks_before_recovery \
  tests/integration/budget/test_expiry_reconciliation.py::test_core_process_lease_rejects_unsafe_parent_mode \
  tests/integration/budget/test_expiry_reconciliation.py::test_core_process_lease_rejects_unsafe_existing_lock_file_mode \
  tests/integration/budget/test_expiry_reconciliation.py::test_core_process_lease_rejects_symlink_lock_file \
  tests/integration/budget/test_expiry_reconciliation.py::test_failed_start_cleanup_uses_task_fallback_and_releases_process_lease \
  tests/integration/budget/test_expiry_reconciliation.py::test_cancelled_start_cleanup_uses_task_fallback_and_observes_startup_work \
  tests/integration/budget/test_expiry_reconciliation.py::test_stop_cleanup_uses_task_fallback_to_join_live_start_before_lease_release \
  tests/integration/budget/test_expiry_reconciliation.py::test_stop_cleanup_uses_task_fallback_to_join_live_worker_before_lease_release \
  tests/integration/budget/test_expiry_reconciliation.py::test_cleanup_task_construction_failure_fails_closed_without_coroutine_warning
bounded .venv/bin/ruff check apps/core/src/tuntun_core/bootstrap/lifecycle.py tests/integration/budget/test_core_process_lease_identity.py
bounded .venv/bin/ruff format --check apps/core/src/tuntun_core/bootstrap/lifecycle.py tests/integration/budget/test_core_process_lease_identity.py
bounded .venv/bin/mypy --strict --no-incremental --cache-dir=/dev/null apps/core/src/tuntun_core/bootstrap/lifecycle.py
```

Expected: focused module16 parameterized cases pass (the preserved third baseline
raises the original count to14, acquisition-close failure adds one, and invalidated
successful-close garbage collection adds one); exact old lease/startup9 pass; Ruff,
format and strict mypy pass. These are expectations, not executed plan results.
Stop for ROOT on unexpected failures. Only mechanical typing/import/format
corrections inside the owned delta are routine; do not format the whole dirty
lifecycle file blindly. ROOT source-audited these exact nine standalone cases:
the five startup/cancellation cases use synthetic `_NoopUnitOfWorkFactory` and
actual temporary leases, with no SQL/provider fixture. ROOT observed their
before-change GREEN9 (`d85245`, session41357 terminal); raw evidence lives in
`.superpowers/sdd/core-process-lease-compatibility-before-terminal.json`.
Other lifecycle-supervisor cases are not implicitly authorized.

- [ ] **Step 5: Source self-review and all-terminal handback, no commit.**

Retain exact beforeimages, task-only diff and hashes, raw RED/GREEN/static command
and result objects. Verify unrelated lifecycle/source bytes unchanged outside
the lease block/import additions. Independently review spec compliance and native
failure handling. Return runtime ownership explicitly with every retained handle
terminal. Do not claim durable search linkage or restart safety from this gate.

## Self-review and exclusions

The baseline calls only existing methods and demonstrates the actual unsupported
authority acceptance. Supplementary tests exercise release non-interference,
sticky path invalidation, descriptor reuse to a different inode, PID mismatch,
strong lifetime retention and both native release stages. The same-inode ABA and
out-of-band unlock limit is explicit, not hidden by a fstat-only assertion.
Path/permission drift denies further authority even after restoration. Held checks
compare full original metadata, while release compares original dev/inode/type:
permission/owner drift does not prevent safely closing that exact native file.
The path/mode cases release before restoring permissions. Release must
not open, unlock or unlink the replacement path. Acquisition close failure retains
its unreturned original and original exception; no cleanup exception grants held
authority. Factory/database qualification and authenticated persisted epoch remain
mandatory separate work before any restart removal claim.

## ROOT source-review correction checkpoint

This revision moves constructor, record, registry and strong custody allocation
ahead of the first `os.open`; the record uses a `None` descriptor sentinel until
the successful native return is recorded immediately. Failed unopened records are
removed; any successfully opened descriptor is owned through close or retained
uncertainty. This is not a claim of immunity to arbitrary asynchronous process
termination between native return and the immediate Python assignment.

Known successful close clears the registration's saved failure traceback before
dropping strong custody. Otherwise a weak-registry value could retain its own key
through traceback frames. The garbage-collection test runs both a normal original
and an invalidated mode-drift original released before permissions are restored.
Uncertain native release still retains its original error and custody.

The original three ROOT tests are reproduced verbatim above. No production/test
file was edited during this planning revision, and no runtime gate was executed.
