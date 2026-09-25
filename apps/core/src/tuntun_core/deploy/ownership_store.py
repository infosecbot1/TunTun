from __future__ import annotations

import base64
import fcntl
import os
import stat
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from uuid import UUID, uuid4

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

from tuntun_core.config.secure_paths import (
    _require_no_unsafe_acl,
    absolute_lexical_path,
    ensure_private_directory,
    open_trusted_directory,
)
from tuntun_core.deploy.host_approval import read_owner_only_fd_bounded
from tuntun_core.deploy.installed_authority import TARGET_KEY_ID, MacOSLocalPresenceSigner
from tuntun_core.services.identity.installation_ownership import (
    OwnershipFence,
    SignedOwnershipRecord,
)

INTENT_DOMAIN = b"tuntun:installation-ownership:intent:v1\0"
READY_DOMAIN = b"tuntun:installation-ownership:ready:v1\0"
_NAMES = frozenset({"intent.json", "ready.json", "closed.json"})
_MAX_BYTES = 32768


def _private(fd: int) -> None:
    row = os.fstat(fd)
    if (
        not stat.S_ISREG(row.st_mode)
        or row.st_nlink != 1
        or row.st_uid != os.geteuid()
        or stat.S_IMODE(row.st_mode) != 0o600
    ):
        raise PermissionError("ownership_storage_invalid")
    _require_no_unsafe_acl(fd, "ownership_storage_invalid")


def _finish_cleanup(
    operations: tuple[tuple[str, Callable[[], None]], ...],
    primary: BaseException | None,
) -> None:
    failures: list[tuple[str, BaseException]] = []
    for label, operation in operations:
        try:
            operation()
        except BaseException as caught:
            failures.append((label, caught))
    if not failures:
        return
    if primary is not None:
        for label, _ in failures:
            primary.add_note(f"ownership cleanup failed: {label}")
        return
    label, first_error = failures[0]
    first_error.add_note(f"ownership cleanup failed: {label}")
    for secondary, _ in failures[1:]:
        first_error.add_note(f"ownership cleanup failed: {secondary}")
    raise first_error


class LockedOwnershipStore:
    def __init__(self, parent_fd: int) -> None:
        self._parent_fd = parent_fd

    def read(self, name: str) -> bytes | None:
        if name not in _NAMES:
            raise ValueError("ownership_name_invalid")
        try:
            fd = os.open(
                name,
                os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC,
                dir_fd=self._parent_fd,
            )
        except FileNotFoundError:
            return None
        primary: BaseException | None = None
        try:
            _private(fd)
            before = os.fstat(fd)
            raw = read_owner_only_fd_bounded(fd, _MAX_BYTES)
            after = os.stat(name, dir_fd=self._parent_fd, follow_symlinks=False)
            if (
                before.st_dev,
                before.st_ino,
                before.st_size,
                before.st_mtime_ns,
                before.st_ctime_ns,
            ) != (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns):
                raise PermissionError("ownership_storage_changed")
            return raw
        except BaseException as error:
            primary = error
            raise
        finally:
            _finish_cleanup((("record descriptor", lambda: os.close(fd)),), primary)

    def publish(self, name: str, raw: bytes) -> None:
        if name not in _NAMES or type(raw) is not bytes or not 0 < len(raw) <= _MAX_BYTES:
            raise ValueError("ownership_record_invalid")
        existing = self.read(name)
        if existing is not None:
            if existing != raw:
                raise PermissionError("ownership_record_conflict")
            os.fsync(self._parent_fd)
            return
        temporary = f".{name}.{uuid4().hex}.tmp"
        fd = os.open(
            temporary,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC,
            0o600,
            dir_fd=self._parent_fd,
        )
        published = False
        identity = os.fstat(fd)
        primary: BaseException | None = None

        def unlink_owned_temporary() -> None:
            try:
                current = os.stat(temporary, dir_fd=self._parent_fd, follow_symlinks=False)
            except FileNotFoundError:
                return
            if (current.st_dev, current.st_ino) != (identity.st_dev, identity.st_ino):
                raise PermissionError("ownership_temporary_changed")
            os.unlink(temporary, dir_fd=self._parent_fd)

        try:
            _private(fd)
            offset = 0
            while offset < len(raw):
                written = os.write(fd, raw[offset:])
                if written <= 0:
                    raise OSError("ownership_write_incomplete")
                offset += written
            os.fsync(fd)
            os.link(
                temporary,
                name,
                src_dir_fd=self._parent_fd,
                dst_dir_fd=self._parent_fd,
                follow_symlinks=False,
            )
            published = True
        except BaseException as error:
            primary = error
            raise
        finally:
            _finish_cleanup(
                (
                    ("temporary descriptor", lambda: os.close(fd)),
                    ("owned temporary", unlink_owned_temporary),
                    ("directory durability", lambda: os.fsync(self._parent_fd)),
                ),
                primary,
            )
        if not published or self.read(name) != raw:
            raise PermissionError("ownership_publication_unconfirmed")

    def require_open(self) -> None:
        try:
            os.stat("closed.json", dir_fd=self._parent_fd, follow_symlinks=False)
        except FileNotFoundError:
            return
        raise PermissionError("ownership_closed")

    def require_fenced(self) -> OwnershipFence:
        raw = self.read("closed.json")
        if raw is None:
            raise PermissionError("ownership_closure_unconfirmed")
        fence = OwnershipFence.model_validate_json(raw)
        if fence.canonical() != raw:
            raise PermissionError("ownership_closure_unconfirmed")
        os.fsync(self._parent_fd)
        return fence

    def fence(self, reason: str, operation_id: UUID) -> OwnershipFence:
        existing = self.read("closed.json")
        if existing is not None:
            return self.require_fenced()
        fence = OwnershipFence.model_validate(
            {
                "schema_version": "tuntun.installation-ownership.closed.v1",
                "first_operation_id": str(operation_id),
                "reason": reason,
            }
        )
        self.publish("closed.json", fence.canonical())
        return self.require_fenced()


class OwnershipStore:
    def __init__(self, database: Path) -> None:
        self.database = absolute_lexical_path(database)
        self.root = self.database.parent / "ownership-continuity"

    @contextmanager
    def locked(self) -> Iterator[LockedOwnershipStore]:
        with open_trusted_directory(self.database.parent) as database_parent:
            database_parent.revalidate()
            ensure_private_directory(self.root)
            database_parent.revalidate()
            with open_trusted_directory(self.root) as parent:
                parent.revalidate()
                fd = os.open(
                    "lock",
                    os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_CLOEXEC,
                    0o600,
                    dir_fd=parent.fd,
                )
                acquired = False
                primary: BaseException | None = None
                try:
                    _private(fd)
                    named = os.stat("lock", dir_fd=parent.fd, follow_symlinks=False)
                    opened = os.fstat(fd)
                    if (named.st_dev, named.st_ino) != (opened.st_dev, opened.st_ino):
                        raise PermissionError("ownership_storage_changed")
                    try:
                        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    except BlockingIOError:
                        raise PermissionError("ownership_busy") from None
                    acquired = True
                    after = os.stat("lock", dir_fd=parent.fd, follow_symlinks=False)
                    _private(fd)
                    if (after.st_dev, after.st_ino) != (opened.st_dev, opened.st_ino):
                        raise PermissionError("ownership_storage_changed")
                    os.fsync(fd)
                    os.fsync(parent.fd)
                    os.fsync(database_parent.fd)
                    parent.revalidate()
                    database_parent.revalidate()
                    yield LockedOwnershipStore(parent.fd)
                    parent.revalidate()
                    database_parent.revalidate()
                except BaseException as error:
                    primary = error
                    raise
                finally:
                    release = (
                        ()
                        if not acquired
                        else (("lock release", lambda: fcntl.flock(fd, fcntl.LOCK_UN)),)
                    )
                    _finish_cleanup((*release, ("lock descriptor", lambda: os.close(fd))), primary)


def sign_record(payload: bytes, domain: bytes, signer: MacOSLocalPresenceSigner) -> bytes:
    if domain not in {INTENT_DOMAIN, READY_DOMAIN}:
        raise ValueError("ownership_domain_invalid")
    signature = signer.sign(TARGET_KEY_ID, domain + payload)
    return SignedOwnershipRecord(
        payload_b64=base64.b64encode(payload).decode("ascii"),
        signature_b64=base64.b64encode(signature).decode("ascii"),
    ).canonical()


def verify_record(raw: bytes, domain: bytes, public_der: bytes) -> bytes:
    if domain not in {INTENT_DOMAIN, READY_DOMAIN}:
        raise ValueError("ownership_domain_invalid")
    record = SignedOwnershipRecord.model_validate_json(raw)
    if record.canonical() != raw:
        raise PermissionError("ownership_signature_invalid")
    payload = base64.b64decode(record.payload_b64, validate=True)
    signature = base64.b64decode(record.signature_b64, validate=True)
    if (
        base64.b64encode(payload).decode("ascii") != record.payload_b64
        or base64.b64encode(signature).decode("ascii") != record.signature_b64
    ):
        raise PermissionError("ownership_signature_invalid")
    public = serialization.load_der_public_key(public_der)
    if not isinstance(public, ec.EllipticCurvePublicKey) or not isinstance(
        public.curve, ec.SECP256R1
    ):
        raise PermissionError("ownership_signature_invalid")
    public.verify(signature, domain + payload, ec.ECDSA(hashes.SHA256()))
    return payload


def fence_installation(database: Path, reason: str, operation_id: UUID) -> OwnershipFence:
    with OwnershipStore(database).locked() as store:
        return store.fence(reason, operation_id)


def require_installation_fenced(database: Path) -> OwnershipFence:
    with OwnershipStore(database).locked() as store:
        return store.require_fenced()
