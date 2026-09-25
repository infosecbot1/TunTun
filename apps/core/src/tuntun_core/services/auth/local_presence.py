from __future__ import annotations

import asyncio
import hmac
import logging
import os
import platform
import pwd
import secrets
import subprocess
import threading
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Protocol, cast
from uuid import UUID, uuid4

from tuntun_contracts.actions import ActionBinding
from tuntun_contracts.audit import AuditDraft
from tuntun_contracts.base import canonical_bytes, canonical_mapping_bytes
from tuntun_contracts.commitments import commit_private
from tuntun_core.services.actions.parameter_binding import ActionBindingVerifier
from tuntun_core.services.auth.owner_recovery_epoch import read_current_owner_recovery_epoch_in_tx
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
from tuntun_core.services.transactions.identity_uow import (
    IdentityUnitOfWork,
    IdentityUnitOfWorkFactory,
)
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol

_LOGGER = logging.getLogger(__name__)

LOCAL_PRESENCE_PURPOSE_ID = "tuntun.local-presence.v1"
_LOCAL_PRESENCE_SECONDS = 60
_NONCE_BYTES = 32
_SIGNING_DOMAIN = b"tuntun.local-presence.signature.v1\0"
_KEYCHAIN_SERVICE = "tuntun.identity.receipts"
_KEYCHAIN_ROOT_ACCOUNT = "root-v1"
_KEYCHAIN_KEY_ID_ACCOUNT = "key-id-v1"
_REMOTE_ENVIRONMENT_KEYS = frozenset(
    {
        "SSH_CLIENT",
        "SSH_CONNECTION",
        "SSH_TTY",
        "REMOTEHOST",
    }
)


class ClockPort(Protocol):
    def now(self) -> datetime: ...


class AuditPort(Protocol):
    async def append(
        self,
        uow: IdentityUnitOfWork,
        draft: AuditDraft,
        *,
        receipt_id: UUID | None = None,
    ) -> object: ...


class LocalPresenceSecretProvider(Protocol):
    def get(self, service: str, account: str) -> bytes: ...


class LocalUserPresenceVerifierPort(Protocol):
    def verify(self) -> None: ...


class LocalConsoleInspectorPort(Protocol):
    def observe(self) -> LocalConsoleObservation: ...


@dataclass(frozen=True, slots=True)
class LocalConsoleObservation:
    interactive: bool
    remote: bool
    ssh_connection: bool
    os_user_confirmed: bool
    login_session_id: str


@dataclass(frozen=True, slots=True)
class MacOSSecuritySession:
    session_id: str
    initialized: bool
    has_graphic_access: bool
    remote: bool


@dataclass(frozen=True, slots=True)
class MacOSGuiSession:
    on_console: bool
    login_done: bool
    screen_locked: bool


@dataclass(frozen=True, slots=True)
class _LocalConsoleSnapshot:
    current_user: str
    console_user: str
    login_session_id: str
    security_session: MacOSSecuritySession
    gui_session: MacOSGuiSession
    screen_sharing: bool
    ssh_connection: bool

    def observation(self, *, confirmed: bool = False) -> LocalConsoleObservation:
        return LocalConsoleObservation(
            interactive=(
                self.current_user == self.console_user
                and self.security_session.initialized
                and self.security_session.has_graphic_access
                and self.gui_session.on_console
                and self.gui_session.login_done
                and not self.gui_session.screen_locked
            ),
            remote=(self.ssh_connection or self.security_session.remote or self.screen_sharing),
            ssh_connection=self.ssh_connection,
            os_user_confirmed=confirmed,
            login_session_id=f"{self.login_session_id}:{self.security_session.session_id}",
        )


class _PresenceAttempt:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.wake = threading.Event()
        self.cancelled = False
        self.closed = False
        self.success = False

    def cancel(self) -> None:
        with self.lock:
            self.cancelled = True
            self.closed = True
            self.success = False
            self.wake.set()

    def check(self) -> None:
        with self.lock:
            if self.cancelled:
                raise RuntimeError("macos_local_authentication_cancelled")

    def deny(self) -> None:
        with self.lock:
            self.closed = True
            self.success = False
            self.wake.set()

    def reply(self, success: object, error: object) -> None:
        del error
        with self.lock:
            if not self.closed:
                self.success = success is True
                self.closed = True
                self.wake.set()

    def result(self) -> bool:
        with self.lock:
            return self.closed and not self.cancelled and self.success


class AsyncMacOSLocalConsoleInspector:
    def __init__(
        self,
        inspector: MacOSLocalConsoleInspector | None = None,
        *,
        cleanup_seconds: float = 0.25,
    ) -> None:
        if type(cleanup_seconds) not in {int, float} or not 0 <= cleanup_seconds <= 1:
            raise ValueError("local presence cleanup must be bounded")
        self._inspector = inspector or MacOSLocalConsoleInspector()
        self._cleanup_seconds = float(cleanup_seconds)
        self._worker: asyncio.Task[LocalConsoleObservation] | None = None
        self._worker_terminal: threading.Event | None = None
        self._loop: asyncio.AbstractEventLoop | None = None

    def _finished(self, worker: asyncio.Task[LocalConsoleObservation]) -> None:
        if not worker.cancelled():
            worker.exception()
        if (
            self._worker is worker
            and self._worker_terminal is not None
            and self._worker_terminal.is_set()
        ):
            self._worker = None
            self._worker_terminal = None

    async def observe(self) -> LocalConsoleObservation:
        loop = asyncio.get_running_loop()
        if self._loop is not None and self._loop is not loop:
            raise RuntimeError("macos_local_presence_loop_changed")
        self._loop = loop
        if self._worker is not None:
            if self._worker_terminal is None or not self._worker_terminal.is_set():
                raise RuntimeError("macos_local_presence_busy")
            if self._worker.done():
                self._finished(self._worker)
            else:
                raise RuntimeError("macos_local_presence_busy")
        attempt = _PresenceAttempt()
        terminal = threading.Event()

        def run() -> LocalConsoleObservation:
            try:
                attempt.check()
                return self._inspector._observe(attempt)
            except BaseException as worker_error:
                # The asyncio wrapper can be cancelled while this thread keeps
                # running. Observe failures here, independently of that wrapper.
                with attempt.lock:
                    acknowledged_cancellation = (
                        attempt.cancelled
                        and type(worker_error) is RuntimeError
                        and worker_error.args == ("macos_local_authentication_cancelled",)
                    )
                if acknowledged_cancellation:
                    _LOGGER.debug("local presence worker acknowledged cancellation")
                else:
                    _LOGGER.error("local presence worker failed")
                raise
            finally:
                terminal.set()

        worker = asyncio.create_task(asyncio.to_thread(run))
        self._worker = worker
        self._worker_terminal = terminal
        worker.add_done_callback(self._finished)
        try:
            observation = await asyncio.shield(worker)
            attempt.check()
            return observation
        except asyncio.CancelledError as cancelled:
            attempt.cancel()
            try:
                await asyncio.wait_for(asyncio.shield(worker), self._cleanup_seconds)
            except TimeoutError:
                cancelled.add_note("local presence worker drain deadline reached")
            except asyncio.CancelledError:
                cancelled.add_note("local presence worker drain interrupted")
            except RuntimeError as cleanup_error:
                if str(cleanup_error) == "macos_local_authentication_cancelled":
                    cancelled.add_note("local presence worker acknowledged cancellation")
                else:
                    cancelled.add_note("local presence worker ended with a cleanup failure")
            except Exception:
                cancelled.add_note("local presence worker ended with a cleanup failure")
            raise


class MacOSLocalUserPresenceVerifier:
    """Bounded adapter for fresh macOS user-presence confirmation."""

    def __init__(
        self,
        *,
        localized_reason: str = "Authorize Tuntun recovery",
        timeout_seconds: float = 30.0,
        evaluator: Callable[[str, float], bool] | None = None,
    ) -> None:
        if type(localized_reason) is not str or not 1 <= len(localized_reason) <= 128:
            raise ValueError("local authentication reason required")
        if type(timeout_seconds) not in {float, int} or not 0 < float(timeout_seconds) <= 55:
            raise ValueError("local authentication timeout must be bounded")
        if evaluator is not None and not callable(evaluator):
            raise TypeError("local authentication evaluator must be callable")
        self._localized_reason = localized_reason
        self._timeout_seconds = float(timeout_seconds)
        self._evaluator = evaluator

    def verify(self) -> None:
        self._verify(None)

    def _verify(self, attempt: _PresenceAttempt | None) -> None:
        if attempt is not None:
            attempt.check()
        if self._evaluator is None:
            accepted = _evaluate_macos_local_authentication(
                self._localized_reason, self._timeout_seconds, attempt=attempt
            )
        else:
            accepted = self._evaluator(self._localized_reason, self._timeout_seconds)
        if attempt is not None:
            attempt.check()
        if not accepted:
            raise PermissionError("macos_local_user_presence_denied")


class MacOSLocalConsoleInspector:
    """Derive local-console evidence from macOS process and console state."""

    def __init__(
        self,
        *,
        platform_name: Callable[[], str] = platform.system,
        environment: Mapping[str, str] | None = None,
        current_user_loader: Callable[[], str] | None = None,
        console_user_loader: Callable[[], str] | None = None,
        login_session_loader: Callable[[], str] | None = None,
        security_session_loader: Callable[[], MacOSSecuritySession] | None = None,
        gui_session_loader: Callable[[], MacOSGuiSession] | None = None,
        screen_sharing_loader: Callable[[], bool] | None = None,
        presence_verifier: LocalUserPresenceVerifierPort | None = None,
    ) -> None:
        if not callable(platform_name):
            raise TypeError("platform name loader must be callable")
        if current_user_loader is not None and not callable(current_user_loader):
            raise TypeError("current user loader must be callable")
        if console_user_loader is not None and not callable(console_user_loader):
            raise TypeError("console user loader must be callable")
        if login_session_loader is not None and not callable(login_session_loader):
            raise TypeError("login session loader must be callable")
        if security_session_loader is not None and not callable(security_session_loader):
            raise TypeError("security session loader must be callable")
        if gui_session_loader is not None and not callable(gui_session_loader):
            raise TypeError("GUI session loader must be callable")
        if screen_sharing_loader is not None and not callable(screen_sharing_loader):
            raise TypeError("screen sharing loader must be callable")
        if presence_verifier is not None and not callable(
            getattr(presence_verifier, "verify", None)
        ):
            raise TypeError("local user presence verifier must provide verify")
        self._platform_name = platform_name
        self._environment = os.environ if environment is None else environment
        self._current_user_loader = current_user_loader or self._current_user
        self._console_user_loader = console_user_loader or self._console_user
        self._login_session_loader = login_session_loader or self._login_session_id
        self._security_session_loader = security_session_loader or self._security_session
        self._gui_session_loader = gui_session_loader or self._gui_session
        self._screen_sharing_loader = screen_sharing_loader or self._screen_sharing_active
        self._presence_verifier = presence_verifier or MacOSLocalUserPresenceVerifier()

    def observe(self) -> LocalConsoleObservation:
        return self._observe(None)

    def _observe(self, attempt: _PresenceAttempt | None) -> LocalConsoleObservation:
        if attempt is not None:
            attempt.check()
        before = self._sample()
        if attempt is not None:
            attempt.check()
        observation = before.observation()
        if not observation.interactive or observation.remote:
            return observation
        try:
            if (
                attempt is not None
                and type(self._presence_verifier) is MacOSLocalUserPresenceVerifier
            ):
                self._presence_verifier._verify(attempt)
            else:
                self._presence_verifier.verify()
        except (PermissionError, RuntimeError):
            if attempt is not None:
                attempt.check()
            return observation
        if attempt is not None:
            attempt.check()
        after = self._sample()
        if attempt is not None:
            attempt.check()
        return after.observation(confirmed=after == before)

    def _sample(self) -> _LocalConsoleSnapshot:
        system_name = self._platform_name()
        if type(system_name) is not str or system_name != "Darwin":
            raise RuntimeError("macos_local_console_required")
        current_user = _bounded_observation_text(
            self._current_user_loader(),
            "current local user",
        )
        console_user = _bounded_observation_text(
            self._console_user_loader(),
            "macos console user",
        )
        login_session_id = _bounded_observation_text(
            self._login_session_loader(),
            "macos login session id",
        )
        security_session = _require_macos_security_session(self._security_session_loader())
        gui_session = _require_macos_gui_session(self._gui_session_loader())
        screen_sharing = _require_bool(
            self._screen_sharing_loader(),
            "macos screen sharing state",
        )
        ssh_connection = any(bool(self._environment.get(key)) for key in _REMOTE_ENVIRONMENT_KEYS)
        return _LocalConsoleSnapshot(
            current_user=current_user,
            console_user=console_user,
            login_session_id=login_session_id,
            security_session=security_session,
            gui_session=gui_session,
            screen_sharing=screen_sharing,
            ssh_connection=ssh_connection,
        )

    @staticmethod
    def _current_user() -> str:
        try:
            return pwd.getpwuid(os.getuid()).pw_name
        except Exception:
            raise RuntimeError("macos_current_user_unavailable") from None

    @staticmethod
    def _console_user() -> str:
        try:
            completed = subprocess.run(
                ("/usr/bin/stat", "-f", "%Su", "/dev/console"),
                check=True,
                capture_output=True,
                text=True,
                timeout=2,
            )
        except Exception:
            raise RuntimeError("macos_console_user_unavailable") from None
        return completed.stdout.strip()

    @staticmethod
    def _login_session_id() -> str:
        try:
            return f"console:{pwd.getpwuid(os.getuid()).pw_name}:{os.getsid(0)}"
        except Exception:
            raise RuntimeError("macos_login_session_unavailable") from None

    @staticmethod
    def _security_session() -> MacOSSecuritySession:
        try:
            import Security
        except Exception:
            raise RuntimeError("macos_security_session_unavailable") from None
        try:
            raw = Security.SessionGetInfo(Security.callerSecuritySession)
            if type(raw) is tuple and len(raw) == 3:
                status, session_id, attributes = raw
                if int(status) != 0:
                    raise RuntimeError("macos_security_session_unavailable")
            elif type(raw) is tuple and len(raw) == 2:
                session_id, attributes = raw
            else:
                raise RuntimeError("macos_security_session_unavailable")
            bits = int(attributes)
            initialized = _macos_security_flag(Security, "kSessionWasInitialized", bits)
            has_graphic_access = _macos_security_flag(
                Security,
                "kSessionHasGraphicAccess",
                bits,
            )
            remote = _macos_security_flag(Security, "kSessionIsRemote", bits)
        except RuntimeError:
            raise
        except Exception:
            raise RuntimeError("macos_security_session_unavailable") from None
        return MacOSSecuritySession(
            session_id=_bounded_observation_text(str(session_id), "macos security session id"),
            initialized=initialized,
            has_graphic_access=has_graphic_access,
            remote=remote,
        )

    @staticmethod
    def _gui_session() -> MacOSGuiSession:
        try:
            import Quartz
        except Exception:
            raise RuntimeError("macos_gui_session_unavailable") from None
        try:
            raw = Quartz.CGSessionCopyCurrentDictionary()
        except Exception:
            raise RuntimeError("macos_gui_session_unavailable") from None
        if not isinstance(raw, Mapping):
            raise RuntimeError("macos_gui_session_unavailable")
        return MacOSGuiSession(
            on_console=raw.get("CGSSessionOnConsoleKey") is True,
            login_done=raw.get("CGSSessionLoginDoneKey") is True,
            screen_locked=raw.get("CGSSessionScreenIsLocked") is True,
        )

    @staticmethod
    def _screen_sharing_active() -> bool:
        try:
            completed = subprocess.run(
                ("/usr/sbin/lsof", "-nP", "-iTCP:5900", "-sTCP:ESTABLISHED"),
                check=False,
                capture_output=True,
                text=True,
                timeout=2,
            )
        except FileNotFoundError:
            raise RuntimeError("macos_screen_sharing_state_unavailable") from None
        except Exception:
            raise RuntimeError("macos_screen_sharing_state_unavailable") from None
        if completed.returncode == 1:
            return False
        if completed.returncode != 0:
            raise RuntimeError("macos_screen_sharing_state_unavailable")
        return len([line for line in completed.stdout.splitlines() if line.strip()]) > 1


@dataclass(frozen=True, slots=True)
class LocalPresenceReceipt:
    receipt_id: UUID
    household_id: UUID
    subject_id: UUID
    binding: ActionBinding
    purpose_id: str
    key_id: str
    nonce: bytes
    signature: bytes
    issued_at: datetime
    expires_at: datetime


class LocalPresenceKeychainAuthority:
    """Keychain-fed local authority for signed local-presence receipts."""

    def __init__(self, root_key: bytes, *, key_id: str) -> None:
        if type(root_key) is not bytes or len(root_key) != 32:
            raise ValueError("local presence signing root must be 32 bytes")
        if type(key_id) is not str or not key_id.isascii() or not 1 <= len(key_id) <= 128:
            raise ValueError("local presence signing key id required")
        self._root_key = root_key
        self.key_id = key_id

    @classmethod
    def from_secret_provider(
        cls,
        provider: LocalPresenceSecretProvider,
    ) -> LocalPresenceKeychainAuthority:
        if not callable(getattr(provider, "get", None)):
            raise TypeError("local presence secret provider required")
        root_key = provider.get(_KEYCHAIN_SERVICE, _KEYCHAIN_ROOT_ACCOUNT)
        key_id_bytes = provider.get(_KEYCHAIN_SERVICE, _KEYCHAIN_KEY_ID_ACCOUNT)
        if type(key_id_bytes) is not bytes:
            raise ValueError("local presence signing key id secret must be bytes")
        try:
            key_id = key_id_bytes.decode("ascii")
        except UnicodeDecodeError:
            raise ValueError("local presence signing key id secret must be ASCII") from None
        return cls(root_key, key_id=key_id)

    def sign(self, payload_json: bytes, *, purpose_id: str) -> bytes:
        if type(payload_json) is not bytes or not payload_json:
            raise ValueError("local presence payload required")
        purpose = _require_purpose_id(purpose_id)
        return hmac.new(
            self._root_key,
            _SIGNING_DOMAIN + purpose.encode("ascii") + b"\0" + payload_json,
            "sha256",
        ).digest()

    def verify(
        self,
        *,
        key_id: str,
        purpose_id: str,
        payload_json: bytes,
        signature: bytes,
    ) -> bool:
        if key_id != self.key_id:
            return False
        if type(signature) is not bytes or len(signature) != 32:
            return False
        return hmac.compare_digest(
            self.sign(payload_json, purpose_id=purpose_id),
            signature,
        )


class LocalPresenceService:
    """Issue and atomically consume signed local-console presence receipts."""

    def __init__(
        self,
        uow_factory: IdentityUnitOfWorkFactory,
        clock: ClockPort,
        authority: LocalPresenceKeychainAuthority,
        audit: AuditPort,
        *,
        audit_root: bytes,
        audit_key_id: str,
        nonce_factory: Callable[[int], bytes] = secrets.token_bytes,
    ) -> None:
        if not callable(uow_factory):
            raise TypeError("local presence unit-of-work factory required")
        if type(authority) is not LocalPresenceKeychainAuthority:
            raise TypeError("local presence signing authority required")
        if type(audit_root) is not bytes or len(audit_root) != 32:
            raise ValueError("local presence audit root must be 32 bytes")
        if type(audit_key_id) is not str or not 1 <= len(audit_key_id) <= 128:
            raise ValueError("local presence audit key id required")
        if not callable(nonce_factory):
            raise TypeError("local presence nonce factory must be callable")
        self._uow_factory = uow_factory
        self._clock = clock
        self._authority = authority
        self._audit = audit
        self._audit_root = audit_root
        self._audit_key_id = audit_key_id
        self._nonce_factory = nonce_factory
        self._bindings = ActionBindingVerifier()

    @property
    def max_age(self) -> timedelta:
        return timedelta(seconds=_LOCAL_PRESENCE_SECONDS)

    def uow_factory(self) -> IdentityUnitOfWork:
        return self._uow_factory()

    def require_uow_factory(self, factory: object) -> None:
        if factory is not self._uow_factory:
            raise TypeError("owner_lockout_presence_factory_mismatch")

    async def issue(
        self,
        console: LocalConsoleObservation,
        binding: ActionBinding,
    ) -> LocalPresenceReceipt:
        binding = _require_presence_binding(binding)
        try:
            _require_local_console(console)
        except PermissionError as error:
            await self._record_denial(
                "auth.local_presence.issue_denied",
                str(error),
                binding,
                correlation_id=uuid4(),
                payload=_console_denial_payload(console),
            )
            raise
        now = _require_aware_time(self._clock.now(), "local presence issue clock")
        async with self._uow_factory() as uow:
            recovery_generation = await uow.run_sync(
                lambda tx: _local_presence_recovery_generation(
                    tx,
                    household_id=binding.household_id,
                    subject_id=cast(UUID, binding.subject_id),
                )
            )
            await uow.rollback()
        nonce = self._nonce_factory(_NONCE_BYTES)
        if type(nonce) is not bytes or len(nonce) != _NONCE_BYTES:
            raise RuntimeError("local_presence_nonce_invalid")
        expires_at = now + self.max_age
        receipt_id = uuid4()
        payload_json = _receipt_payload_json(
            receipt_id=receipt_id,
            binding=binding,
            key_id=self._authority.key_id,
            nonce=nonce,
            purpose_id=LOCAL_PRESENCE_PURPOSE_ID,
            issued_at=now,
            expires_at=expires_at,
        )
        signature = self._authority.sign(
            payload_json,
            purpose_id=LOCAL_PRESENCE_PURPOSE_ID,
        )
        receipt = LocalPresenceReceipt(
            receipt_id=receipt_id,
            household_id=binding.household_id,
            subject_id=cast(UUID, binding.subject_id),
            binding=binding,
            purpose_id=LOCAL_PRESENCE_PURPOSE_ID,
            key_id=self._authority.key_id,
            nonce=nonce,
            signature=signature,
            issued_at=now,
            expires_at=expires_at,
        )
        async with self._uow_factory() as uow:
            await uow.run_sync(
                lambda tx: _insert_presence_receipt(
                    tx,
                    receipt=receipt,
                    payload_json=payload_json,
                    binding_json=canonical_bytes(binding),
                    expected_recovery_generation=recovery_generation,
                )
            )
            await self._audit.append(
                uow,
                self._audit_draft(
                    "auth.local_presence.issued",
                    "allow",
                    "local_presence_issued",
                    binding,
                    correlation_id=receipt_id,
                    payload={
                        "login_session_id": console.login_session_id,
                        "receipt_id": str(receipt_id),
                    },
                ),
            )
            await uow.commit()
        return receipt

    def _verify_receipt_without_denial_audit(
        self,
        receipt: LocalPresenceReceipt,
        binding: ActionBinding,
    ) -> LocalPresenceReceipt:
        receipt = _require_presence_receipt(receipt)
        binding = _require_presence_binding(binding)
        try:
            self._bindings.require_exact(receipt.binding, binding)
        except PermissionError as error:
            raise PermissionError("local_presence_binding_mismatch") from error
        if (
            receipt.household_id != binding.household_id
            or receipt.subject_id != binding.subject_id
            or receipt.purpose_id != LOCAL_PRESENCE_PURPOSE_ID
            or receipt.issued_at >= receipt.expires_at
        ):
            raise PermissionError("local_presence_binding_mismatch")
        now = _require_aware_time(self._clock.now(), "local presence verify clock")
        if receipt.expires_at <= now:
            raise PermissionError("local_presence_receipt_expired")
        payload_json = _payload_for_receipt(receipt)
        if not self._authority.verify(
            key_id=receipt.key_id,
            purpose_id=receipt.purpose_id,
            payload_json=payload_json,
            signature=receipt.signature,
        ):
            raise PermissionError("local_presence_signature_invalid")
        return receipt

    async def verify(
        self,
        receipt: LocalPresenceReceipt,
        binding: ActionBinding,
    ) -> LocalPresenceReceipt:
        # Keep malformed input validation outside the audited-denial try, as today.
        receipt = _require_presence_receipt(receipt)
        binding = _require_presence_binding(binding)
        try:
            return self._verify_receipt_without_denial_audit(receipt, binding)
        except PermissionError as error:
            await self._record_denial(
                "auth.local_presence.verify_denied",
                str(error),
                receipt.binding,
                correlation_id=receipt.receipt_id,
                payload={
                    "receipt_id": str(receipt.receipt_id),
                    "supplied_action_name": binding.action_name,
                },
            )
            raise

    async def _append_verification_denial_in_uow(
        self,
        uow: IdentityUnitOfWork,
        receipt: LocalPresenceReceipt,
        binding: ActionBinding,
        reason_code: str,
    ) -> None:
        await self._audit.append(
            uow,
            self._audit_draft(
                "auth.local_presence.verify_denied",
                "deny",
                reason_code,
                receipt.binding,
                correlation_id=receipt.receipt_id,
                payload={
                    "receipt_id": str(receipt.receipt_id),
                    "supplied_action_name": binding.action_name,
                },
            ),
        )

    async def consume_verified_in_uow(
        self,
        uow: IdentityUnitOfWork,
        receipt: LocalPresenceReceipt,
    ) -> None:
        await self._consume_verified_in_uow_at(uow, receipt, now=self._clock.now())

    async def _consume_verified_in_uow_at(
        self,
        uow: IdentityUnitOfWork,
        receipt: LocalPresenceReceipt,
        *,
        now: datetime,
    ) -> None:
        receipt = _require_presence_receipt(receipt)
        now = _require_aware_time(now, "local presence consume clock")
        if now < receipt.issued_at:
            raise PermissionError("local_presence_receipt_not_yet_valid")
        if receipt.expires_at <= now:
            raise PermissionError("local_presence_receipt_expired")
        await uow.run_sync(
            lambda tx: _consume_presence_receipt(
                tx,
                receipt=receipt,
                payload_json=_payload_for_receipt(receipt),
                binding_json=canonical_bytes(receipt.binding),
                now=now,
            )
        )
        await self._audit.append(
            uow,
            self._audit_draft(
                "auth.local_presence.consumed",
                "allow",
                "local_presence_consumed",
                receipt.binding,
                correlation_id=receipt.receipt_id,
                payload={"receipt_id": str(receipt.receipt_id)},
            ),
        )

    def _audit_draft(
        self,
        action_code: str,
        outcome: str,
        reason_code: str,
        binding: ActionBinding,
        *,
        correlation_id: UUID,
        payload: Mapping[str, object],
    ) -> AuditDraft:
        payload_body = canonical_mapping_bytes(
            {
                "action_binding": binding.model_dump(mode="python"),
                "event": action_code,
                "payload": dict(payload),
            }
        )
        return AuditDraft(
            event_id=uuid4(),
            occurred_at=_require_aware_time(self._clock.now(), "local presence audit clock"),
            actor_pseudonym=f"subject:{binding.subject_id}",
            action_code=action_code,
            outcome=outcome,
            reason_code=reason_code,
            correlation_id=correlation_id,
            payload_commitment=commit_private(
                self._audit_root,
                self._audit_key_id,
                "auth.audit.payload",
                payload_body,
            ),
        )

    async def _record_denial(
        self,
        action_code: str,
        reason_code: str,
        binding: ActionBinding,
        *,
        correlation_id: UUID,
        payload: Mapping[str, object],
    ) -> None:
        try:
            async with self._uow_factory() as uow:
                await self._audit.append(
                    uow,
                    self._audit_draft(
                        action_code,
                        "deny",
                        reason_code,
                        binding,
                        correlation_id=correlation_id,
                        payload=payload,
                    ),
                )
                await uow.commit()
        except BaseException as audit_error:
            denial_error = PermissionError(reason_code)
            denial_error.add_note(
                f"local presence denial audit failed: {type(audit_error).__name__}: {audit_error}"
            )
            raise denial_error from audit_error


def _require_local_console(console: LocalConsoleObservation) -> None:
    if type(console) is not LocalConsoleObservation:
        raise TypeError("local console observation required")
    if (
        type(console.interactive) is not bool
        or type(console.remote) is not bool
        or type(console.ssh_connection) is not bool
        or type(console.os_user_confirmed) is not bool
        or type(console.login_session_id) is not str
        or not 1 <= len(console.login_session_id.encode("utf-8")) <= 128
    ):
        raise ValueError("local console observation invalid")
    if (
        not console.interactive
        or console.remote
        or console.ssh_connection
        or not console.os_user_confirmed
    ):
        raise PermissionError("interactive_local_console_required")


def _bounded_observation_text(value: object, label: str) -> str:
    if type(value) is not str:
        raise RuntimeError(f"{label} unavailable")
    encoded = value.encode("utf-8")
    if not 1 <= len(encoded) <= 128:
        raise RuntimeError(f"{label} unavailable")
    return value


def _require_macos_security_session(value: object) -> MacOSSecuritySession:
    if type(value) is not MacOSSecuritySession:
        raise RuntimeError("macos security session unavailable")
    _bounded_observation_text(value.session_id, "macos security session id")
    if (
        type(value.initialized) is not bool
        or type(value.has_graphic_access) is not bool
        or type(value.remote) is not bool
    ):
        raise RuntimeError("macos security session unavailable")
    return value


def _require_macos_gui_session(value: object) -> MacOSGuiSession:
    if type(value) is not MacOSGuiSession:
        raise RuntimeError("macos GUI session unavailable")
    if (
        type(value.on_console) is not bool
        or type(value.login_done) is not bool
        or type(value.screen_locked) is not bool
    ):
        raise RuntimeError("macos GUI session unavailable")
    return value


def _require_bool(value: object, label: str) -> bool:
    if type(value) is not bool:
        raise RuntimeError(f"{label} unavailable")
    return value


def _macos_security_flag(security_module: object, name: str, bits: int) -> bool:
    value = getattr(security_module, name, None)
    if type(value) is not int:
        raise RuntimeError("macos security session unavailable")
    return bool(bits & value)


def _evaluate_macos_local_authentication(
    localized_reason: str,
    timeout_seconds: float,
    *,
    attempt: _PresenceAttempt | None = None,
) -> bool:
    state = attempt or _PresenceAttempt()
    state.check()
    try:
        import LocalAuthentication
    except Exception:
        raise RuntimeError("macos_local_authentication_unavailable") from None
    context = None
    try:
        state.check()
        context = LocalAuthentication.LAContext.alloc().init()
        policy = LocalAuthentication.LAPolicyDeviceOwnerAuthentication
        can_evaluate = context.canEvaluatePolicy_error_(policy, None)
        if isinstance(can_evaluate, tuple):
            can_evaluate = can_evaluate[0]
        if can_evaluate is not True:
            raise RuntimeError("macos_local_authentication_unavailable")
        state.check()
        context.evaluatePolicy_localizedReason_reply_(policy, localized_reason, state.reply)
        if not state.wake.wait(timeout_seconds):
            state.deny()
            raise RuntimeError("macos_local_authentication_timeout")
        state.check()
        return state.result()
    except RuntimeError:
        raise
    except Exception:
        raise RuntimeError("macos_local_authentication_unavailable") from None
    finally:
        # Preserve a successful result, but seal exceptional/no-reply paths.
        with state.lock:
            state.closed = True
        if context is not None:
            try:
                context.invalidate()
            except Exception:
                state.deny()
                raise RuntimeError("macos_local_authentication_unavailable") from None


def _console_denial_payload(console: object) -> Mapping[str, object]:
    if type(console) is not LocalConsoleObservation:
        return {"console_observation": "invalid"}
    return {
        "interactive": console.interactive,
        "login_session_id": console.login_session_id,
        "os_user_confirmed": console.os_user_confirmed,
        "remote": console.remote,
        "ssh_connection": console.ssh_connection,
    }


def _require_presence_binding(binding: ActionBinding) -> ActionBinding:
    if type(binding) is not ActionBinding:
        raise TypeError("action binding required")
    if binding.subject_id is None:
        raise PermissionError("local_presence_subject_binding_required")
    return binding


def _require_presence_receipt(receipt: LocalPresenceReceipt) -> LocalPresenceReceipt:
    if type(receipt) is not LocalPresenceReceipt:
        raise TypeError("local presence receipt required")
    if (
        type(receipt.receipt_id) is not UUID
        or type(receipt.household_id) is not UUID
        or type(receipt.subject_id) is not UUID
        or type(receipt.binding) is not ActionBinding
        or type(receipt.purpose_id) is not str
        or type(receipt.key_id) is not str
        or type(receipt.nonce) is not bytes
        or type(receipt.signature) is not bytes
        or type(receipt.issued_at) is not datetime
        or type(receipt.expires_at) is not datetime
        or len(receipt.nonce) != _NONCE_BYTES
        or len(receipt.signature) != 32
    ):
        raise ValueError("local presence receipt invalid")
    _require_aware_time(receipt.issued_at, "local presence receipt issued")
    _require_aware_time(receipt.expires_at, "local presence receipt expiry")
    return receipt


def _require_purpose_id(value: object) -> str:
    if type(value) is not str:
        raise TypeError("local presence purpose must be text")
    try:
        encoded = value.encode("ascii")
    except UnicodeEncodeError as error:
        raise ValueError("local presence purpose must be ASCII") from error
    if not 1 <= len(encoded) <= 128:
        raise ValueError("local presence purpose required")
    return value


def _require_aware_time(value: object, label: str) -> datetime:
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() is None:
        raise TypeError(f"{label} must be timezone-aware")
    return value


def _receipt_payload_json(
    *,
    receipt_id: UUID,
    binding: ActionBinding,
    key_id: str,
    nonce: bytes,
    purpose_id: str,
    issued_at: datetime,
    expires_at: datetime,
) -> bytes:
    return canonical_mapping_bytes(
        {
            "binding": binding.model_dump(mode="python"),
            "expires_at": expires_at,
            "issued_at": issued_at,
            "key_id": key_id,
            "nonce": nonce,
            "purpose_id": purpose_id,
            "receipt_id": receipt_id,
        }
    )


def _payload_for_receipt(receipt: LocalPresenceReceipt) -> bytes:
    return _receipt_payload_json(
        receipt_id=receipt.receipt_id,
        binding=receipt.binding,
        key_id=receipt.key_id,
        nonce=receipt.nonce,
        purpose_id=receipt.purpose_id,
        issued_at=receipt.issued_at,
        expires_at=receipt.expires_at,
    )


def _insert_presence_receipt(
    tx: UnitOfWorkProtocol,
    *,
    receipt: LocalPresenceReceipt,
    payload_json: bytes,
    binding_json: bytes,
    expected_recovery_generation: int | None,
) -> None:
    current_generation = _local_presence_recovery_generation(
        tx,
        household_id=receipt.household_id,
        subject_id=receipt.subject_id,
    )
    if current_generation != expected_recovery_generation:
        raise PermissionError("owner_lockout_recovery_generation_changed")
    tx.exec_driver_sql(
        "INSERT INTO local_presence_receipts "
        "(id,household_id,subject_id,binding_json,payload_json,purpose_id,key_id,"
        "signature,nonce,issued_at,expires_at,consumed_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,NULL)",
        (
            str(receipt.receipt_id),
            str(receipt.household_id),
            str(receipt.subject_id),
            binding_json,
            payload_json,
            receipt.purpose_id,
            receipt.key_id,
            receipt.signature,
            receipt.nonce,
            utc_storage(receipt.issued_at),
            utc_storage(receipt.expires_at),
        ),
    )


def _consume_presence_receipt(
    tx: UnitOfWorkProtocol,
    *,
    receipt: LocalPresenceReceipt,
    payload_json: bytes,
    binding_json: bytes,
    now: datetime,
) -> None:
    row = (
        tx.exec_driver_sql(
            "SELECT id,household_id,subject_id,binding_json,payload_json,purpose_id,key_id,"
            "signature,nonce,issued_at,expires_at,consumed_at "
            "FROM local_presence_receipts WHERE id=?",
            (str(receipt.receipt_id),),
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        raise PermissionError("local_presence_receipt_required")
    if row["consumed_at"] is not None:
        raise PermissionError("local_presence_receipt_consumed")
    try:
        stored_issued = parse_utc_storage(str(row["issued_at"]))
        stored_expires = parse_utc_storage(str(row["expires_at"]))
        stored_signature = _blob(row["signature"])
        stored_nonce = _blob(row["nonce"])
        stored_binding_json = _blob(row["binding_json"])
        stored_payload_json = _blob(row["payload_json"])
    except (TypeError, ValueError) as error:
        raise PermissionError("local_presence_receipt_binding") from error
    exact_stored = (
        row["id"] == str(receipt.receipt_id)
        and row["household_id"] == str(receipt.household_id)
        and row["subject_id"] == str(receipt.subject_id)
        and row["purpose_id"] == receipt.purpose_id
        and row["key_id"] == receipt.key_id
        and stored_issued == receipt.issued_at
        and stored_expires == receipt.expires_at
        and hmac.compare_digest(stored_signature, receipt.signature)
        and hmac.compare_digest(stored_nonce, receipt.nonce)
        and hmac.compare_digest(stored_binding_json, binding_json)
        and hmac.compare_digest(stored_payload_json, payload_json)
    )
    if not exact_stored:
        raise PermissionError("local_presence_receipt_binding")
    if receipt.expires_at <= now or stored_expires <= now:
        raise PermissionError("local_presence_receipt_expired")
    _require_current_local_presence_subject(
        tx,
        household_id=receipt.household_id,
        subject_id=receipt.subject_id,
    )
    changed = tx.exec_driver_sql(
        "UPDATE local_presence_receipts SET consumed_at=? "
        "WHERE id=? AND consumed_at IS NULL AND expires_at>?",
        (
            utc_storage(now),
            str(receipt.receipt_id),
            utc_storage(now),
        ),
    ).rowcount
    if changed != 1:
        raise PermissionError("local_presence_receipt_consumed")


def _local_presence_recovery_generation(
    tx: UnitOfWorkProtocol, *, household_id: UUID, subject_id: UUID
) -> int | None:
    profile_class = _require_current_local_presence_subject(
        tx, household_id=household_id, subject_id=subject_id
    )
    if profile_class == "adult":
        return None
    return read_current_owner_recovery_epoch_in_tx(
        tx, household_id=household_id, subject_id=subject_id
    )


def _require_current_local_presence_subject(
    tx: UnitOfWorkProtocol,
    *,
    household_id: UUID,
    subject_id: UUID,
) -> str:
    row = (
        tx.exec_driver_sql(
            "SELECT profile_class,active,revoked_at FROM subjects WHERE household_id=? AND id=?",
            (str(household_id), str(subject_id)),
        )
        .mappings()
        .one_or_none()
    )
    if row is None or int(str(row["active"])) != 1 or row["revoked_at"] is not None:
        raise PermissionError("current_subject_authority_required")
    profile_class = str(row["profile_class"])
    if profile_class not in {"owner", "adult"}:
        raise PermissionError("adult_local_presence_required")
    return profile_class


def _blob(value: object) -> bytes:
    if isinstance(value, memoryview):
        return value.tobytes()
    if type(value) is bytes:
        return value
    raise ValueError("local presence receipt blob corrupt")


__all__ = (
    "LOCAL_PRESENCE_PURPOSE_ID",
    "LocalConsoleInspectorPort",
    "LocalConsoleObservation",
    "LocalUserPresenceVerifierPort",
    "MacOSGuiSession",
    "MacOSSecuritySession",
    "LocalPresenceKeychainAuthority",
    "LocalPresenceReceipt",
    "LocalPresenceSecretProvider",
    "LocalPresenceService",
    "MacOSLocalConsoleInspector",
    "MacOSLocalUserPresenceVerifier",
)
