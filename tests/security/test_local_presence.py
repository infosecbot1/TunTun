from __future__ import annotations

import asyncio
import base64
import sys
import tomllib
from collections.abc import AsyncIterator
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
import pytest_asyncio
import rfc8785
import sqlalchemy as sa
import tuntun_core.services.auth.local_presence as local_presence_module
from tuntun_contracts.actions import (
    ActionBinding,
    ActionReceipt,
    BackupActionDraft,
    ValidatedActionProposal,
)
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.policy import AssuranceLevel, AuthContext
from tuntun_core.bootstrap.container import build_task1_sqlcipher_uow_factory
from tuntun_core.services.audit.ledger import AsyncAuditLedger, AuditLedger
from tuntun_core.services.auth.local_presence import (
    LocalConsoleObservation,
    LocalPresenceKeychainAuthority,
    LocalPresenceReceipt,
    LocalPresenceService,
    MacOSGuiSession,
    MacOSLocalConsoleInspector,
    MacOSLocalUserPresenceVerifier,
    MacOSSecuritySession,
)
from tuntun_core.services.data_lifecycle.backup import (
    BackupCreateCommand,
    BackupExternalActionProvider,
    BackupLifecycleActionCommandMapper,
    BackupLocalPresenceVerifier,
    BackupRecoveryRecipientCommand,
    BackupRestoreCommand,
    BackupVerifyCommand,
    OneTimePrivateRecoveryKeyView,
    backup_recovery_key_create_parameters,
)
from tuntun_core.services.storage_time import utc_storage
from tuntun_testing.fake_clock import FakeClock  # type: ignore[import-untyped]

from tests.identity_support import task1_test_identity_keys
from tests.unit.privacy.sqlcipher_support import SqlcipherDatabase, migrated_sqlcipher_database

_NOW = datetime(2026, 9, 7, 9, 30, tzinfo=UTC)
_HOUSEHOLD_ID = UUID("00000000-0000-4000-8000-000000007001")
_OWNER_ID = UUID("00000000-0000-4000-8000-000000007002")


class _RecordingSecretProvider:
    def __init__(self, values: dict[tuple[str, str], bytes]) -> None:
        self._values = values
        self.reads: list[tuple[str, str]] = []

    def get(self, service: str, account: str) -> bytes:
        self.reads.append((service, account))
        return self._values[(service, account)]


class _RecordingPresenceVerifier:
    def __init__(self, *, accepted: bool) -> None:
        self._accepted = accepted
        self.calls = 0

    def verify(self) -> None:
        self.calls += 1
        if not self._accepted:
            raise PermissionError("local_user_presence_denied")


def _install_default_macos_adapter_stubs(
    monkeypatch: pytest.MonkeyPatch,
    *,
    security_attributes: int,
    gui_state: dict[str, bool],
    lsof_returncode: int = 1,
    lsof_stdout: str = "",
    local_auth_accepts: bool = True,
) -> list[tuple[str, object]]:
    calls: list[tuple[str, object]] = []
    security = SimpleNamespace(
        callerSecuritySession=object(),
        kSessionWasInitialized=1,
        kSessionHasGraphicAccess=2,
        kSessionIsRemote=4,
    )

    def session_get_info(caller: object) -> tuple[int, str, int]:
        calls.append(("security.SessionGetInfo", caller))
        return (0, "security-session-native", security_attributes)

    security.SessionGetInfo = session_get_info
    quartz = SimpleNamespace()

    def current_session_dictionary() -> dict[str, bool]:
        calls.append(("Quartz.CGSessionCopyCurrentDictionary", None))
        return gui_state

    quartz.CGSessionCopyCurrentDictionary = current_session_dictionary

    class _LAContext:
        @classmethod
        def alloc(cls) -> type[_LAContext]:
            calls.append(("LocalAuthentication.LAContext.alloc", None))
            return cls

        @classmethod
        def init(cls) -> _LAContext:
            calls.append(("LocalAuthentication.LAContext.init", None))
            return cls()

        def canEvaluatePolicy_error_(self, policy: int, error: object) -> bool:
            calls.append(("LocalAuthentication.canEvaluatePolicy", policy))
            return True

        def evaluatePolicy_localizedReason_reply_(
            self,
            policy: int,
            localized_reason: str,
            reply: object,
        ) -> None:
            calls.append(("LocalAuthentication.evaluatePolicy", (policy, localized_reason)))
            reply(local_auth_accepts, None)

        def invalidate(self) -> None:
            calls.append(("LocalAuthentication.invalidate", None))

    local_auth = SimpleNamespace(
        LAContext=_LAContext,
        LAPolicyDeviceOwnerAuthentication=7,
    )
    monkeypatch.setitem(sys.modules, "Security", security)
    monkeypatch.setitem(sys.modules, "Quartz", quartz)
    monkeypatch.setitem(sys.modules, "LocalAuthentication", local_auth)
    monkeypatch.setattr(local_presence_module.platform, "system", lambda: "Darwin")
    monkeypatch.setattr(local_presence_module.os, "getuid", lambda: 501)
    monkeypatch.setattr(local_presence_module.os, "getsid", lambda _pid: 4242)
    monkeypatch.setattr(
        local_presence_module.pwd,
        "getpwuid",
        lambda _uid: SimpleNamespace(pw_name="alice"),
    )

    def subprocess_run(args: tuple[str, ...], **_kwargs: object) -> object:
        calls.append(("subprocess.run", args))
        if args == ("/usr/bin/stat", "-f", "%Su", "/dev/console"):
            return local_presence_module.subprocess.CompletedProcess(
                args,
                0,
                stdout="alice\n",
            )
        if args == ("/usr/sbin/lsof", "-nP", "-iTCP:5900", "-sTCP:ESTABLISHED"):
            return local_presence_module.subprocess.CompletedProcess(
                args,
                lsof_returncode,
                stdout=lsof_stdout,
            )
        raise AssertionError(args)

    monkeypatch.setattr(local_presence_module.subprocess, "run", subprocess_run)
    for key in ("SSH_CLIENT", "SSH_CONNECTION", "SSH_TTY", "REMOTEHOST"):
        monkeypatch.delenv(key, raising=False)
    return calls


@pytest_asyncio.fixture
async def auth_database(tmp_path) -> AsyncIterator[SqlcipherDatabase]:
    async with migrated_sqlcipher_database(tmp_path, "local-presence.db") as database:
        yield database


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock(_NOW)


def _seed_owner(engine: sa.Engine, now: datetime = _NOW) -> None:
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
            "VALUES(?,?,?,?)",
            (str(_HOUSEHOLD_ID), b"presence-household", "Asia/Singapore", utc_storage(now)),
        )
        connection.exec_driver_sql(
            "INSERT INTO subjects "
            "(id,household_id,guardian_id,guardian_generation,profile_class,"
            "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
            "active,authority_generation,version,next_reenrollment_reminder_at,"
            "created_at,updated_at,revoked_at) "
            "VALUES (?,?,NULL,0,'owner',?,NULL,?,1,1,1,NULL,?,?,NULL)",
            (
                str(_OWNER_ID),
                str(_HOUSEHOLD_ID),
                b"presence-owner",
                b"[]",
                utc_storage(now),
                utc_storage(now),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO current_owner_authority"
            "(household_id,subject_id,owner_generation,changed_at) VALUES (?,?,1,?)",
            (str(_HOUSEHOLD_ID), str(_OWNER_ID), utc_storage(now)),
        )
        connection.exec_driver_sql(
            "INSERT INTO owner_admin_recovery_epochs "
            "(household_id,owner_subject_id,owner_admin_recovery_generation) VALUES (?,?,1)",
            (str(_HOUSEHOLD_ID), str(_OWNER_ID)),
        )


def _binding(*, action_name: str = "backup.restore") -> ActionBinding:
    keys = task1_test_identity_keys()
    return ActionBinding(
        household_id=_HOUSEHOLD_ID,
        proposal_id=uuid4(),
        turn_id=uuid4(),
        idempotency_key=uuid4(),
        action_name=action_name,
        resource_type="backup",
        resource_id=uuid4(),
        parameter_commitment=commit_private(
            keys.action_parameters.root_key,
            keys.action_parameters.key_id,
            "action.parameters",
            canonical_mapping_bytes({"manifest_sha256": "a" * 64}),
        ),
        policy_version="phase1-v1",
        session_id=uuid4(),
        subject_id=_OWNER_ID,
    )


def _service(database: SqlcipherDatabase, clock: FakeClock) -> LocalPresenceService:
    keys = task1_test_identity_keys()
    uow_factory = build_task1_sqlcipher_uow_factory(database.engine, clock, keys)
    audit = AsyncAuditLedger(AuditLedger(keys.audit_chain.key_id, keys.audit_chain.root_key, clock))
    return LocalPresenceService(
        uow_factory,
        clock,
        LocalPresenceKeychainAuthority(keys.receipt.root_key, key_id=keys.receipt.key_id),
        audit,
        audit_root=keys.audit_payload.root_key,
        audit_key_id=keys.audit_payload.key_id,
    )


def _recovery_key_binding(
    *,
    proposal_id: UUID,
    idempotency_key: UUID,
    recipient_key_id: str,
) -> ActionBinding:
    keys = task1_test_identity_keys()
    return ActionBinding(
        household_id=_HOUSEHOLD_ID,
        proposal_id=proposal_id,
        turn_id=uuid4(),
        idempotency_key=idempotency_key,
        action_name="backup.recovery_key.create",
        resource_type="backup",
        resource_id=None,
        parameter_commitment=commit_private(
            keys.action_parameters.root_key,
            keys.action_parameters.key_id,
            "action.parameters",
            canonical_mapping_bytes(
                backup_recovery_key_create_parameters(recipient_key_id=recipient_key_id)
            ),
        ),
        policy_version="phase1-v1",
        session_id=uuid4(),
        subject_id=_OWNER_ID,
    )


def _recovery_key_proposal(recipient_key_id: str) -> ValidatedActionProposal:
    proposal_id = uuid4()
    idempotency_key = uuid4()
    binding = _recovery_key_binding(
        proposal_id=proposal_id,
        idempotency_key=idempotency_key,
        recipient_key_id=recipient_key_id,
    )
    draft = BackupActionDraft(
        proposal_id=proposal_id,
        schema_version="1.0",
        action_name="backup.recovery_key.create",
        resource_type="backup",
        resource_id=None,
        parameters_commitment=binding.parameter_commitment,
        uncertainty_micros=0,
        expires_at=_NOW + timedelta(minutes=10),
        idempotency_key=idempotency_key,
        backup_id=None,
        recipient_key_id=recipient_key_id,
        manifest_sha256=None,
    )
    return ValidatedActionProposal(
        draft=draft,
        binding=binding,
        resource_scope="backup:singleton",
        required_assurance="passkey_verified",
    )


def _auth(binding: ActionBinding) -> AuthContext:
    assert binding.subject_id is not None
    return AuthContext(
        grant_id=uuid4(),
        subject_id=binding.subject_id,
        binding=binding,
        assurance=AssuranceLevel.PASSKEY_VERIFIED,
        assurance_source="passkey",
        consumed_at=_NOW,
    )


class _BackupPresenceConsumingOperations:
    def __init__(self, service: LocalPresenceService) -> None:
        self._verifier = BackupLocalPresenceVerifier(local_presence=service)
        self.recovery_key_calls = 0

    async def create_recovery_recipient(
        self,
        command: BackupRecoveryRecipientCommand,
        auth: AuthContext,
        presence_receipt: object,
    ) -> OneTimePrivateRecoveryKeyView:
        await self._verifier.verify_and_consume(
            presence_receipt,
            binding=command.binding,
            purpose="backup_recovery_key_create",
            physical_non_ssh=True,
            max_age_seconds=60,
        )
        self.recovery_key_calls += 1
        assert auth.binding == command.binding
        return OneTimePrivateRecoveryKeyView(
            recipient_id=command.recipient_key_id,
            public_key=b"R" * 32,
            private_key="AGE-SECRET-KEY-1SYNTHETIC",
        )

    async def create(self, command: BackupCreateCommand, auth: AuthContext) -> object:
        raise AssertionError((command, auth))

    async def verify(self, command: BackupVerifyCommand, auth: AuthContext) -> object:
        raise AssertionError((command, auth))

    async def restore(self, command: BackupRestoreCommand, auth: AuthContext) -> object:
        raise AssertionError((command, auth))


class _ReceiptFactory:
    def executed(
        self,
        proposal: ValidatedActionProposal,
        *,
        provider_name: str,
    ) -> ActionReceipt:
        return ActionReceipt(
            receipt_id=uuid4(),
            proposal_id=proposal.draft.proposal_id,
            household_id=proposal.binding.household_id,
            action_name=proposal.draft.action_name,
            resource_scope=proposal.resource_scope,
            resource_id=proposal.draft.resource_id,
            idempotency_key=proposal.draft.idempotency_key,
            outcome="executed",
            reason_code=f"{provider_name}_executed",
            occurred_at=_NOW,
        )


def _local_console() -> LocalConsoleObservation:
    return LocalConsoleObservation(
        interactive=True,
        remote=False,
        ssh_connection=False,
        os_user_confirmed=True,
        login_session_id="console-1",
    )


def test_local_presence_authority_loads_receipt_signing_key_from_keychain_slot() -> None:
    keys = task1_test_identity_keys()
    provider = _RecordingSecretProvider(
        {
            ("tuntun.identity.receipts", "root-v1"): keys.receipt.root_key,
            ("tuntun.identity.receipts", "key-id-v1"): keys.receipt.key_id.encode("ascii"),
        }
    )

    authority = LocalPresenceKeychainAuthority.from_secret_provider(provider)
    signature = authority.sign(b'{"receipt":"payload"}', purpose_id="tuntun.local-presence.v1")

    assert authority.key_id == keys.receipt.key_id
    assert provider.reads == [
        ("tuntun.identity.receipts", "root-v1"),
        ("tuntun.identity.receipts", "key-id-v1"),
    ]
    assert authority.verify(
        key_id=keys.receipt.key_id,
        purpose_id="tuntun.local-presence.v1",
        payload_json=b'{"receipt":"payload"}',
        signature=signature,
    )


def test_macos_local_console_inspector_derives_session_from_os_not_request_flags() -> None:
    verifier = _RecordingPresenceVerifier(accepted=True)
    inspector = MacOSLocalConsoleInspector(
        platform_name=lambda: "Darwin",
        environment={"SSH_CONNECTION": "127.0.0.1 1000 127.0.0.1 22"},
        current_user_loader=lambda: "alice",
        console_user_loader=lambda: "alice",
        login_session_loader=lambda: "audit-session-42",
        security_session_loader=lambda: MacOSSecuritySession(
            session_id="security-session-42",
            initialized=True,
            has_graphic_access=True,
            remote=False,
        ),
        gui_session_loader=lambda: MacOSGuiSession(
            on_console=True,
            login_done=True,
            screen_locked=False,
        ),
        screen_sharing_loader=lambda: False,
        presence_verifier=verifier,
    )

    observation = inspector.observe()

    assert verifier.calls == 0
    assert observation == LocalConsoleObservation(
        interactive=True,
        remote=True,
        ssh_connection=True,
        os_user_confirmed=False,
        login_session_id="audit-session-42:security-session-42",
    )


def test_macos_local_console_inspector_requires_fresh_os_user_presence_confirmation() -> None:
    verifier = _RecordingPresenceVerifier(accepted=False)
    inspector = MacOSLocalConsoleInspector(
        platform_name=lambda: "Darwin",
        environment={},
        current_user_loader=lambda: "alice",
        console_user_loader=lambda: "alice",
        login_session_loader=lambda: "audit-session-43",
        security_session_loader=lambda: MacOSSecuritySession(
            session_id="security-session-43",
            initialized=True,
            has_graphic_access=True,
            remote=False,
        ),
        gui_session_loader=lambda: MacOSGuiSession(
            on_console=True,
            login_done=True,
            screen_locked=False,
        ),
        screen_sharing_loader=lambda: False,
        presence_verifier=verifier,
    )

    observation = inspector.observe()

    assert verifier.calls == 1
    assert observation == LocalConsoleObservation(
        interactive=True,
        remote=False,
        ssh_connection=False,
        os_user_confirmed=False,
        login_session_id="audit-session-43:security-session-43",
    )


def test_macos_local_console_inspector_confirms_console_only_after_fresh_os_user_presence() -> None:
    verifier = _RecordingPresenceVerifier(accepted=True)
    inspector = MacOSLocalConsoleInspector(
        platform_name=lambda: "Darwin",
        environment={},
        current_user_loader=lambda: "alice",
        console_user_loader=lambda: "alice",
        login_session_loader=lambda: "audit-session-44",
        security_session_loader=lambda: MacOSSecuritySession(
            session_id="security-session-44",
            initialized=True,
            has_graphic_access=True,
            remote=False,
        ),
        gui_session_loader=lambda: MacOSGuiSession(
            on_console=True,
            login_done=True,
            screen_locked=False,
        ),
        screen_sharing_loader=lambda: False,
        presence_verifier=verifier,
    )

    observation = inspector.observe()

    assert verifier.calls == 1
    assert observation == LocalConsoleObservation(
        interactive=True,
        remote=False,
        ssh_connection=False,
        os_user_confirmed=True,
        login_session_id="audit-session-44:security-session-44",
    )


def test_macos_local_console_inspector_rejects_background_security_session() -> None:
    verifier = _RecordingPresenceVerifier(accepted=True)
    inspector = MacOSLocalConsoleInspector(
        platform_name=lambda: "Darwin",
        environment={},
        current_user_loader=lambda: "alice",
        console_user_loader=lambda: "alice",
        login_session_loader=lambda: "audit-session-45",
        security_session_loader=lambda: MacOSSecuritySession(
            session_id="security-session-45",
            initialized=True,
            has_graphic_access=False,
            remote=False,
        ),
        gui_session_loader=lambda: MacOSGuiSession(
            on_console=True,
            login_done=True,
            screen_locked=False,
        ),
        screen_sharing_loader=lambda: False,
        presence_verifier=verifier,
    )

    observation = inspector.observe()

    assert verifier.calls == 0
    assert observation == LocalConsoleObservation(
        interactive=False,
        remote=False,
        ssh_connection=False,
        os_user_confirmed=False,
        login_session_id="audit-session-45:security-session-45",
    )


def test_macos_local_console_inspector_rejects_screen_sharing_before_presence_prompt() -> None:
    verifier = _RecordingPresenceVerifier(accepted=True)
    inspector = MacOSLocalConsoleInspector(
        platform_name=lambda: "Darwin",
        environment={},
        current_user_loader=lambda: "alice",
        console_user_loader=lambda: "alice",
        login_session_loader=lambda: "audit-session-46",
        security_session_loader=lambda: MacOSSecuritySession(
            session_id="security-session-46",
            initialized=True,
            has_graphic_access=True,
            remote=False,
        ),
        gui_session_loader=lambda: MacOSGuiSession(
            on_console=True,
            login_done=True,
            screen_locked=False,
        ),
        screen_sharing_loader=lambda: True,
        presence_verifier=verifier,
    )

    observation = inspector.observe()

    assert verifier.calls == 0
    assert observation == LocalConsoleObservation(
        interactive=True,
        remote=True,
        ssh_connection=False,
        os_user_confirmed=False,
        login_session_id="audit-session-46:security-session-46",
    )


def test_macos_local_console_inspector_default_adapters_request_fresh_local_authentication(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = _install_default_macos_adapter_stubs(
        monkeypatch,
        security_attributes=1 | 2,
        gui_state={
            "CGSSessionOnConsoleKey": True,
            "CGSSessionLoginDoneKey": True,
            "CGSSessionScreenIsLocked": False,
        },
    )

    observation = MacOSLocalConsoleInspector().observe()

    assert observation == LocalConsoleObservation(
        interactive=True,
        remote=False,
        ssh_connection=False,
        os_user_confirmed=True,
        login_session_id="console:alice:4242:security-session-native",
    )
    assert any(name == "security.SessionGetInfo" for name, _value in calls)
    assert ("Quartz.CGSessionCopyCurrentDictionary", None) in calls
    assert (
        "LocalAuthentication.evaluatePolicy",
        (7, "Authorize Tuntun recovery"),
    ) in calls


@pytest.mark.parametrize(
    (
        "security_attributes",
        "gui_state",
        "lsof_returncode",
        "lsof_stdout",
        "ssh_connection",
        "expected_interactive",
        "expected_remote",
        "expected_ssh",
    ),
    [
        (
            1,
            {
                "CGSSessionOnConsoleKey": True,
                "CGSSessionLoginDoneKey": True,
                "CGSSessionScreenIsLocked": False,
            },
            1,
            "",
            False,
            False,
            False,
            False,
        ),
        (
            1 | 2,
            {
                "CGSSessionOnConsoleKey": True,
                "CGSSessionLoginDoneKey": True,
                "CGSSessionScreenIsLocked": True,
            },
            1,
            "",
            False,
            False,
            False,
            False,
        ),
        (
            1 | 2,
            {
                "CGSSessionOnConsoleKey": True,
                "CGSSessionLoginDoneKey": True,
                "CGSSessionScreenIsLocked": False,
            },
            0,
            "COMMAND PID USER\nscreensharingd 100 alice\n",
            False,
            True,
            True,
            False,
        ),
        (
            1 | 2,
            {
                "CGSSessionOnConsoleKey": True,
                "CGSSessionLoginDoneKey": True,
                "CGSSessionScreenIsLocked": False,
            },
            1,
            "",
            True,
            True,
            True,
            True,
        ),
    ],
)
def test_macos_local_console_inspector_default_adapters_fail_closed_without_local_console(
    monkeypatch: pytest.MonkeyPatch,
    security_attributes: int,
    gui_state: dict[str, bool],
    lsof_returncode: int,
    lsof_stdout: str,
    ssh_connection: bool,
    expected_interactive: bool,
    expected_remote: bool,
    expected_ssh: bool,
) -> None:
    calls = _install_default_macos_adapter_stubs(
        monkeypatch,
        security_attributes=security_attributes,
        gui_state=gui_state,
        lsof_returncode=lsof_returncode,
        lsof_stdout=lsof_stdout,
    )
    if ssh_connection:
        monkeypatch.setenv("SSH_CONNECTION", "203.0.113.1 12345 127.0.0.1 22")

    observation = MacOSLocalConsoleInspector().observe()

    assert observation == LocalConsoleObservation(
        interactive=expected_interactive,
        remote=expected_remote,
        ssh_connection=expected_ssh,
        os_user_confirmed=False,
        login_session_id="console:alice:4242:security-session-native",
    )
    assert not any(name == "LocalAuthentication.evaluatePolicy" for name, _value in calls)


def test_macos_local_user_presence_verifier_is_bounded_and_fails_closed() -> None:
    calls: list[tuple[str, float]] = []
    verifier = MacOSLocalUserPresenceVerifier(
        localized_reason="Authorize Tuntun recovery",
        timeout_seconds=5.0,
        evaluator=lambda reason, timeout: calls.append((reason, timeout)) or False,
    )

    with pytest.raises(PermissionError, match="macos_local_user_presence_denied"):
        verifier.verify()

    assert calls == [("Authorize Tuntun recovery", 5.0)]


def test_macos_native_framework_dependencies_are_declared_and_locked() -> None:
    root = Path(__file__).parents[2]
    pyproject = tomllib.loads((root / "apps/core/pyproject.toml").read_text())
    dependencies = pyproject["project"]["dependencies"]
    declared_by_name = {
        dependency.split(";", 1)[0].split(">=", 1)[0].strip().lower(): dependency
        for dependency in dependencies
    }
    lock = tomllib.loads((root / "uv.lock").read_text())
    core_lock = next(package for package in lock["package"] if package["name"] == "tuntun-core")
    locked_by_name = {
        dependency["name"].lower(): dependency for dependency in core_lock["dependencies"]
    }
    locked_metadata_by_name = {
        dependency["name"].lower(): dependency
        for dependency in core_lock["metadata"]["requires-dist"]
    }

    for package_name in (
        "pyobjc-framework-LocalAuthentication",
        "pyobjc-framework-Quartz",
        "pyobjc-framework-Security",
    ):
        normalized = package_name.lower()
        assert normalized in declared_by_name
        assert "sys_platform == 'darwin'" in declared_by_name[normalized]
        assert locked_by_name[normalized]["marker"] == "sys_platform == 'darwin'"
        assert locked_metadata_by_name[normalized]["marker"] == "sys_platform == 'darwin'"


async def _consume(service: LocalPresenceService, receipt: LocalPresenceReceipt) -> None:
    verified = await service.verify(receipt, receipt.binding)
    async with service.uow_factory() as uow:
        await service.consume_verified_in_uow(uow, verified)
        await uow.commit()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "console",
    (
        LocalConsoleObservation(
            interactive=False,
            remote=False,
            ssh_connection=False,
            os_user_confirmed=True,
            login_session_id="daemon",
        ),
        LocalConsoleObservation(
            interactive=True,
            remote=True,
            ssh_connection=False,
            os_user_confirmed=True,
            login_session_id="screen-share",
        ),
        LocalConsoleObservation(
            interactive=True,
            remote=False,
            ssh_connection=True,
            os_user_confirmed=True,
            login_session_id="ssh",
        ),
    ),
)
async def test_nonlocal_console_cannot_create_local_presence(
    auth_database: SqlcipherDatabase,
    clock: FakeClock,
    console: LocalConsoleObservation,
) -> None:
    _seed_owner(auth_database.engine)
    service = _service(auth_database, clock)

    with pytest.raises(PermissionError, match="interactive_local_console_required"):
        await service.issue(console, _binding())

    with auth_database.engine.connect() as connection:
        receipt_count = connection.exec_driver_sql(
            "SELECT count(*) FROM local_presence_receipts"
        ).scalar_one()
        assert receipt_count == 0
        audit_bodies = [
            str(row[0])
            for row in connection.exec_driver_sql(
                "SELECT canonical_body_json FROM audit_receipts ORDER BY ordinal"
            )
        ]
    assert any("auth.local_presence.issue_denied" in body for body in audit_bodies)
    assert any("interactive_local_console_required" in body for body in audit_bodies)


@pytest.mark.asyncio
async def test_local_presence_receipt_is_signed_persisted_bound_and_single_use(
    auth_database: SqlcipherDatabase,
    clock: FakeClock,
) -> None:
    _seed_owner(auth_database.engine)
    service = _service(auth_database, clock)
    binding = _binding()

    receipt = await service.issue(_local_console(), binding)
    verified = await service.verify(receipt, binding)
    async with service.uow_factory() as uow:
        await service.consume_verified_in_uow(uow, verified)
        await uow.commit()

    assert receipt.expires_at == _NOW + service.max_age
    with auth_database.engine.connect() as connection:
        stored = connection.exec_driver_sql(
            "SELECT household_id,subject_id,purpose_id,key_id,consumed_at "
            "FROM local_presence_receipts WHERE id=?",
            (str(receipt.receipt_id),),
        ).one()
        audit_bodies = [
            str(row[0])
            for row in connection.exec_driver_sql(
                "SELECT canonical_body_json FROM audit_receipts ORDER BY ordinal"
            )
        ]
    assert stored == (
        str(_HOUSEHOLD_ID),
        str(_OWNER_ID),
        "tuntun.local-presence.v1",
        task1_test_identity_keys().receipt.key_id,
        utc_storage(_NOW),
    )
    assert any("auth.local_presence.issued" in body for body in audit_bodies)
    assert any("auth.local_presence.consumed" in body for body in audit_bodies)

    async with service.uow_factory() as uow:
        with pytest.raises(PermissionError, match="local_presence_receipt_consumed"):
            await service.consume_verified_in_uow(uow, verified)
        await uow.rollback()


@pytest.mark.asyncio
async def test_backup_local_presence_verifier_consumes_production_signed_receipt_once(
    auth_database: SqlcipherDatabase,
    clock: FakeClock,
) -> None:
    _seed_owner(auth_database.engine)
    service = _service(auth_database, clock)
    binding = _binding(action_name="backup.recovery_key.create")
    receipt = await service.issue(_local_console(), binding)
    verifier = BackupLocalPresenceVerifier(local_presence=service, clock=clock.now)

    await verifier.verify_and_consume(
        receipt,
        binding=binding,
        purpose="backup_recovery_key_create",
        physical_non_ssh=True,
        max_age_seconds=60,
    )
    with pytest.raises(PermissionError, match="local_presence_receipt_consumed"):
        await verifier.verify_and_consume(
            receipt,
            binding=binding,
            purpose="backup_recovery_key_create",
            physical_non_ssh=True,
            max_age_seconds=60,
        )


@pytest.mark.asyncio
async def test_backup_provider_uses_production_local_presence_and_denies_replay_or_spoof(
    auth_database: SqlcipherDatabase,
    clock: FakeClock,
    tmp_path: Path,
) -> None:
    _seed_owner(auth_database.engine)
    service = _service(auth_database, clock)
    proposal = _recovery_key_proposal("owner-recovery-v1")
    auth = _auth(proposal.binding)
    operations = _BackupPresenceConsumingOperations(service)

    async def issue_local_presence(
        closed: ValidatedActionProposal,
        supplied_auth: AuthContext,
    ) -> LocalPresenceReceipt:
        assert closed.binding == proposal.binding
        assert supplied_auth == auth
        return await service.issue(_local_console(), supplied_auth.binding)

    provider = BackupExternalActionProvider(
        backups=operations,
        command_mapper=BackupLifecycleActionCommandMapper(
            destination_resolver=lambda backup_id: tmp_path / f"{backup_id}.ttbk"
        ),
        receipts=_ReceiptFactory(),
        presence_receipt_source=issue_local_presence,
    )

    receipt = await provider.execute(proposal, auth)

    assert receipt.reason_code == "backup_executed"
    assert operations.recovery_key_calls == 1

    replay_receipt = await service.issue(_local_console(), proposal.binding)
    replay_provider = BackupExternalActionProvider(
        backups=_BackupPresenceConsumingOperations(service),
        command_mapper=BackupLifecycleActionCommandMapper(
            destination_resolver=lambda backup_id: tmp_path / f"{backup_id}.ttbk"
        ),
        receipts=_ReceiptFactory(),
        presence_receipt_source=lambda closed, supplied_auth: replay_receipt,
    )
    await replay_provider.execute(proposal, auth)
    with pytest.raises(PermissionError, match="local_presence_receipt_consumed"):
        await replay_provider.execute(proposal, auth)

    spoof_binding = _recovery_key_binding(
        proposal_id=uuid4(),
        idempotency_key=uuid4(),
        recipient_key_id="attacker-recovery-v1",
    )
    spoof_receipt = await service.issue(_local_console(), spoof_binding)
    spoof_provider = BackupExternalActionProvider(
        backups=_BackupPresenceConsumingOperations(service),
        command_mapper=BackupLifecycleActionCommandMapper(
            destination_resolver=lambda backup_id: tmp_path / f"{backup_id}.ttbk"
        ),
        receipts=_ReceiptFactory(),
        presence_receipt_source=lambda closed, supplied_auth: spoof_receipt,
    )
    with pytest.raises(PermissionError, match="local_presence_binding_mismatch"):
        await spoof_provider.execute(proposal, auth)


@pytest.mark.asyncio
async def test_local_presence_rejects_binding_substitution_stale_and_forged_signature(
    auth_database: SqlcipherDatabase,
    clock: FakeClock,
) -> None:
    _seed_owner(auth_database.engine)
    service = _service(auth_database, clock)
    receipt = await service.issue(_local_console(), _binding())

    changed = receipt.binding.model_copy(update={"action_name": "backup.verify"})
    with pytest.raises(PermissionError, match="local_presence_binding_mismatch"):
        await service.verify(receipt, changed)

    forged = replace(receipt, signature=b"\x00" * len(receipt.signature))
    with pytest.raises(PermissionError, match="local_presence_signature_invalid"):
        await service.verify(forged, receipt.binding)

    clock.advance(61)
    with pytest.raises(PermissionError, match="local_presence_receipt_expired"):
        await service.verify(receipt, receipt.binding)

    with auth_database.engine.connect() as connection:
        audit_bodies = [
            str(row[0])
            for row in connection.exec_driver_sql(
                "SELECT canonical_body_json FROM audit_receipts ORDER BY ordinal"
            )
        ]
    assert any("auth.local_presence.verify_denied" in body for body in audit_bodies)
    assert any("local_presence_binding_mismatch" in body for body in audit_bodies)
    assert any("local_presence_signature_invalid" in body for body in audit_bodies)
    assert any("local_presence_receipt_expired" in body for body in audit_bodies)


@pytest.mark.asyncio
async def test_local_presence_rejects_durable_payload_substitution(
    auth_database: SqlcipherDatabase,
    clock: FakeClock,
) -> None:
    _seed_owner(auth_database.engine)
    service = _service(auth_database, clock)
    receipt = await service.issue(_local_console(), _binding())
    payload = {
        "binding": {"changed": True},
        "expires_at": utc_storage(receipt.expires_at),
        "issued_at": utc_storage(receipt.issued_at),
        "nonce_b64": base64.b64encode(receipt.nonce).decode("ascii"),
        "purpose_id": receipt.purpose_id,
        "receipt_id": str(receipt.receipt_id),
    }
    tampered_payload = rfc8785.dumps(payload)  # type: ignore[arg-type]

    with auth_database.engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE local_presence_receipts SET payload_json=? WHERE id=?",
            (tampered_payload, str(receipt.receipt_id)),
        )

    async with service.uow_factory() as uow:
        with pytest.raises(PermissionError, match="local_presence_receipt_binding"):
            verified = await service.verify(receipt, receipt.binding)
            await service.consume_verified_in_uow(uow, verified)
        await uow.rollback()


@pytest.mark.asyncio
async def test_local_presence_concurrent_consumption_allows_one_winner(
    auth_database: SqlcipherDatabase,
    clock: FakeClock,
) -> None:
    _seed_owner(auth_database.engine)
    service = _service(auth_database, clock)
    receipt = await service.issue(_local_console(), _binding())

    results = await asyncio.gather(
        _consume(service, receipt),
        _consume(service, receipt),
        return_exceptions=True,
    )

    assert sum(not isinstance(item, Exception) for item in results) == 1
    assert (
        sum(
            isinstance(item, PermissionError) and "local_presence_receipt_consumed" in str(item)
            for item in results
        )
        == 1
    )
