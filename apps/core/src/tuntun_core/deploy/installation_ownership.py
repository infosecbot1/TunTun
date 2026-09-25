from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass
from datetime import UTC
from pathlib import Path
from types import TracebackType
from typing import Literal
from uuid import UUID, uuid4

from sqlalchemy import Engine
from tuntun_contracts.base import canonical_mapping_bytes, parse_bounded_json_value

from tuntun_core.adapters.sqlcipher.connection import SQLCipherCleanupError
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.adapters.sqlcipher.installation_ownership import (
    require_exact_genesis_in_tx,
    seed_genesis_in_tx,
)
from tuntun_core.adapters.sqlcipher.migrations import upgrade_encrypted
from tuntun_core.adapters.sqlcipher.native_terminal import NativeTerminal, preserve
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.config.secure_paths import open_trusted_directory
from tuntun_core.deploy.bootstrap_preflight import (
    VerifiedBootstrapPreflight,
    _is_issued_bootstrap_preflight,
)
from tuntun_core.deploy.host_approval import (
    production_installed_approval,
    read_owner_only_nofollow_bounded,
)
from tuntun_core.deploy.installed_authority import (
    TARGET_KEY_ID,
    MacOSLocalPresenceSigner,
    production_installed_authority_container,
)
from tuntun_core.deploy.lifecycle import ReleaseLayout, owner_home
from tuntun_core.deploy.native_bootstrap import BootstrapConsumptionClaim, _claim_filename
from tuntun_core.deploy.ownership_store import (
    INTENT_DOMAIN,
    READY_DOMAIN,
    LockedOwnershipStore,
    OwnershipStore,
    sign_record,
    verify_record,
)
from tuntun_core.services.identity.installation_ownership import OwnershipIntent, OwnershipReady

_POSITIVE_QUARANTINE: list[_PositiveLease] = []


class _PositiveLease:
    def __init__(self, database: Path) -> None:
        self._context = OwnershipStore(database).locked()
        self._retained: tuple[object, ...] = ()
        self._pending_originals: tuple[object, ...] | None = None
        self._pending_native: NativeTerminal | None = None
        self._pending_uow: UnitOfWork | None = None
        self._pending_engine: Engine | None = None
        self._pending_initialization: SQLCipherCleanupError | None = None
        self._denied = False

    @property
    def quarantined(self) -> bool:
        return self._denied or self._pending_native is not None

    def _merge_originals(self, originals: tuple[object, ...]) -> tuple[object, ...]:
        return self._retained + tuple(
            original
            for original in originals
            if not any(existing is original for existing in self._retained)
        )

    def retain_unreleased(self, originals: tuple[object, ...]) -> None:
        if not originals:
            raise ValueError("ownership_original_resources_required")
        # Callback failure terminates this operation: no further SQL may begin.
        # Preserve both the preceding aggregate and exact newly supplied tuple.
        self._denied = True
        self._pending_originals = originals
        self._retained = self._merge_originals(originals)
        self._pending_originals = None

    def __enter__(self) -> LockedOwnershipStore:
        # Strong registration happens before lock acquisition or native SQL.
        # A failed append therefore cannot orphan an active native operation.
        _POSITIVE_QUARANTINE.append(self)
        try:
            return self._context.__enter__()
        except BaseException:
            _POSITIVE_QUARANTINE.remove(self)
            raise

    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        traceback: TracebackType | None,
    ) -> Literal[False]:
        if self.quarantined:
            if error is not None:
                try:  # noqa: SIM105 - diagnostics cannot interrupt retained-original propagation.
                    BaseException.add_note(
                        error, "ownership original native cleanup retained until process exit"
                    )
                except BaseException:
                    pass
                return False
            raise RuntimeError("ownership_original_cleanup_incomplete")
        self._context.__exit__(kind, error, traceback)
        _POSITIVE_QUARANTINE.remove(self)
        return False


@dataclass(frozen=True, slots=True)
class InstalledOwnershipContext:
    target_id: str
    approval_sha256: str
    policy_sha256: str
    uid: int
    home_sha256: str
    home_device: int
    home_inode: int
    public_der: bytes
    signer: MacOSLocalPresenceSigner


def require_consumed_install(preflight: object, claim: object) -> BootstrapConsumptionClaim:
    if (
        type(preflight) is not VerifiedBootstrapPreflight
        or not _is_issued_bootstrap_preflight(preflight)
        or preflight.report.ok is not True
        or preflight.verification_seal._consumed is not True
        or type(claim) is not BootstrapConsumptionClaim
    ):
        raise PermissionError("ownership_verified_install_required")
    raw = read_owner_only_nofollow_bounded(claim.claim_path, 65536)
    body = parse_bounded_json_value(
        raw, max_bytes=65536, max_depth=4, max_containers=16, max_structure_tokens=256
    )
    if not isinstance(body, dict) or canonical_mapping_bytes(body) != raw:
        raise PermissionError("ownership_consumption_invalid")
    seal = preflight.verification_seal
    expected = {
        "schema_version": "tuntun.bootstrap-consumption-claim.v1",
        "installer_id": "installer:phase1-task2",
        "one_use_nonce": seal.one_use_nonce,
        "target_id": seal.target_id,
        "approval_commitment_sha256": seal.approval_commitment_sha256,
        "candidate_version": seal.candidate_version,
        "release_tag": seal.release_tag,
        "candidate_commit": seal.candidate_commit,
        "candidate_tree": seal.candidate_tree,
        "candidate_manifest_sha256": seal.candidate_manifest_sha256,
        "source_policy_sha256": seal.source_policy_sha256,
        "preflight_runtime_manifest_sha256": seal.preflight_runtime_manifest_sha256,
        "preflight_runtime_tar_sha256": seal.preflight_runtime_tar_sha256,
        "report_sha256": seal.report_sha256,
        "expires_at": seal.expires_at.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
    }
    if (
        body != expected
        or hashlib.sha256(raw).hexdigest() != claim.claim_sha256
        or claim.one_use_nonce != seal.one_use_nonce
        or claim.report_sha256 != seal.report_sha256
        or claim.candidate_manifest_sha256 != seal.candidate_manifest_sha256
        or claim.claim_path.parent != seal.claim_dir
        or claim.claim_path.name != _claim_filename(seal.one_use_nonce)
        or seal.one_use_nonce != preflight.approval.one_use_nonce
        or seal.target_id != preflight.approval.target_id
        or seal.approval_commitment_sha256 != preflight.approval.approval_commitment_sha256
        or seal.source_policy_sha256 != preflight.approval.source_policy_sha256
        or seal.candidate_commit != preflight.approval.candidate_commit
        or seal.candidate_tree != preflight.approval.candidate_tree
        or seal.candidate_manifest_sha256 != preflight.approval.candidate_manifest_sha256
    ):
        raise PermissionError("ownership_consumption_invalid")
    return claim


def installed_ownership_context(layout: ReleaseLayout) -> InstalledOwnershipContext:
    uid = os.getuid()
    if (
        uid < 1
        or uid != os.geteuid()
        or layout.home != owner_home()
        or layout.database != ReleaseLayout.for_home(owner_home()).database
    ):
        raise PermissionError("ownership_account_invalid")
    with open_trusted_directory(layout.home) as home:
        home.revalidate()
        identity = os.fstat(home.fd)
        if identity.st_uid != uid:
            raise PermissionError("ownership_account_invalid")
    authority = production_installed_authority_container(layout.home)
    approval = production_installed_approval(
        mode="verify-installed",
        home=layout.home,
        container=authority,
    )
    signer = authority.local_presence_keychain_signer
    public_der = signer.public_key_der(TARGET_KEY_ID)
    return InstalledOwnershipContext(
        approval.target_id,
        approval.approval_commitment_sha256,
        approval.source_policy_sha256,
        uid,
        hashlib.sha256(os.fsencode(layout.home)).hexdigest(),
        identity.st_dev,
        identity.st_ino,
        public_der,
        signer,
    )


def require_intent_binding(intent: OwnershipIntent, context: InstalledOwnershipContext) -> None:
    expected = (
        context.target_id,
        hashlib.sha256(context.public_der).hexdigest(),
        context.uid,
        context.home_sha256,
        context.home_device,
        context.home_inode,
    )
    observed = (
        intent.target_id,
        intent.target_public_key_sha256,
        intent.approved_uid,
        intent.home_sha256,
        intent.home_device,
        intent.home_inode,
    )
    if observed != expected:
        raise PermissionError("ownership_scope_mismatch")


def read_intent_locked(
    store: LockedOwnershipStore,
    context: InstalledOwnershipContext,
) -> OwnershipIntent:
    store.require_open()
    raw = store.read("intent.json")
    if raw is None:
        raise PermissionError("ownership_intent_missing")
    payload = verify_record(raw, INTENT_DOMAIN, context.public_der)
    intent = OwnershipIntent.model_validate_json(payload)
    if intent.canonical() != payload:
        raise PermissionError("ownership_intent_invalid")
    require_intent_binding(intent, context)
    return intent


def require_ready_locked(
    store: LockedOwnershipStore,
    context: InstalledOwnershipContext,
    intent: OwnershipIntent,
) -> None:
    store.require_open()
    raw = store.read("ready.json")
    if raw is None:
        raise PermissionError("ownership_ready_missing")
    payload = verify_record(raw, READY_DOMAIN, context.public_der)
    ready = OwnershipReady.model_validate_json(payload)
    expected = OwnershipReady(
        schema_version="tuntun.installation-ownership.ready.v1",
        intent_sha256=intent.digest(),
        installation_epoch=intent.installation_epoch,
        database_genesis_id=intent.database_genesis_id,
    )
    if ready != expected or ready.canonical() != payload:
        raise PermissionError("ownership_ready_invalid")


def _require_no_prior_history(
    layout: ReleaseLayout,
    claim: BootstrapConsumptionClaim,
    record_id: UUID,
) -> None:
    with open_trusted_directory(layout.journal) as journal:
        journal.revalidate()
        if set(os.listdir(journal.fd)) != {f"{record_id}.json"}:
            raise PermissionError("ownership_prior_installation_history")
    with open_trusted_directory(layout.bootstrap_claims) as claims:
        claims.revalidate()
        allowed = (
            {claim.claim_path.name} if claim.claim_path.parent == layout.bootstrap_claims else set()
        )
        if set(os.listdir(claims.fd)) != allowed:
            raise PermissionError("ownership_prior_installation_history")
    for path in (layout.database, Path(f"{layout.database}-wal"), Path(f"{layout.database}-shm")):
        if os.path.lexists(path):
            raise PermissionError("ownership_database_already_exists")


def prepare_installation_ownership(
    layout: ReleaseLayout,
    preflight: VerifiedBootstrapPreflight,
    claim: BootstrapConsumptionClaim,
    record_id: UUID,
) -> OwnershipIntent:
    claim = require_consumed_install(preflight, claim)
    if (
        type(record_id) is not UUID
        or record_id.int == 0
        or claim.claim_path.name != _claim_filename(preflight.approval.one_use_nonce)
    ):
        raise PermissionError("ownership_consumption_invalid")
    context = installed_ownership_context(layout)
    if (
        context.target_id != preflight.approval.target_id
        or context.approval_sha256 != preflight.approval.approval_commitment_sha256
        or context.policy_sha256 != preflight.approval.source_policy_sha256
        or context.public_der != preflight.target_public_key_der
    ):
        raise PermissionError("ownership_target_invalid")
    with OwnershipStore(layout.database).locked() as store:
        store.require_open()
        if store.read("intent.json") is not None:
            existing = read_intent_locked(store, context)
            if (
                existing.install_record_id != str(record_id)
                or existing.consumed_claim_sha256 != claim.claim_sha256
                or existing.preflight_report_sha256 != claim.report_sha256
                or existing.candidate_manifest_sha256 != claim.candidate_manifest_sha256
                or existing.approval_commitment_sha256 != context.approval_sha256
                or existing.source_policy_sha256 != context.policy_sha256
            ):
                raise PermissionError("ownership_original_operation_required")
            return existing
        if store.read("ready.json") is not None:
            raise PermissionError("ownership_history_inconsistent")
        _require_no_prior_history(layout, claim, record_id)
        intent = OwnershipIntent(
            schema_version="tuntun.installation-ownership.intent.v1",
            installation_epoch=str(uuid4()),
            database_genesis_id=str(uuid4()),
            install_record_id=str(record_id),
            target_id=context.target_id,
            target_public_key_sha256=hashlib.sha256(context.public_der).hexdigest(),
            approved_uid=context.uid,
            home_sha256=context.home_sha256,
            home_device=context.home_device,
            home_inode=context.home_inode,
            approval_commitment_sha256=context.approval_sha256,
            source_policy_sha256=context.policy_sha256,
            consumed_claim_sha256=claim.claim_sha256,
            preflight_report_sha256=claim.report_sha256,
            candidate_manifest_sha256=claim.candidate_manifest_sha256,
        )
        store.publish("intent.json", sign_record(intent.canonical(), INTENT_DOMAIN, context.signer))
        return read_intent_locked(store, context)


def _readback(engine: Engine, intent: OwnershipIntent, lease: _PositiveLease) -> None:
    original = UnitOfWork(engine)
    primary: BaseException | None = None
    try:
        with original:
            require_exact_genesis_in_tx(original, intent)
    except BaseException as error:
        primary = error
        if (
            isinstance(error, SQLCipherCleanupError)
            and original._native_terminal.native is not error.connection
        ):
            # A prebind failure can own a live native and a separate guard even
            # when the empty capture terminal reports complete. Retain the exact
            # exception before allocation; it is not authority to retry or adopt
            # that uncaptured native on this worker.
            lease._pending_initialization = error
            lease._denied = True
    for _ in range(3):
        if original.closed and original._native_terminal.complete:
            break
        try:
            original.close()
        except BaseException as error:
            primary = preserve(primary, error)
    if (
        lease._pending_initialization is not None
        or not original.closed
        or not original._native_terminal.complete
    ):
        # Assignment precedes allocation or callback execution.
        lease._pending_native = original._native_terminal
        lease._pending_uow = original
        lease._pending_engine = engine
        lease._denied = True
        try:
            initialization = lease._pending_initialization
            if initialization is not None:
                lease.retain_unreleased(
                    (
                        original,
                        original._native_terminal,
                        engine,
                        initialization,
                        initialization.connection,
                        initialization.guard,
                    )
                )
            else:
                lease.retain_unreleased((original, original._native_terminal, engine))
        except BaseException as error:
            primary = preserve(primary, error)
        primary = preserve(primary, RuntimeError("ownership_original_cleanup_incomplete"))
    if primary is not None:
        raise primary.with_traceback(primary.__traceback__)


def _read_verified_scope(
    layout: ReleaseLayout,
    key: bytes,
    intent: OwnershipIntent,
    lease: _PositiveLease,
) -> None:
    engine = create_sqlcipher_engine(layout.database, key)
    primary: BaseException | None = None
    try:
        _readback(engine, intent, lease)
    except BaseException as error:
        primary = error
    if not lease.quarantined:
        try:
            engine.dispose()
        except BaseException as error:
            primary = preserve(primary, error)
    if primary is not None:
        raise primary.with_traceback(primary.__traceback__)


def initialize_installed_ownership(layout: ReleaseLayout, key: bytes) -> OwnershipIntent:
    context = installed_ownership_context(layout)
    lease = _PositiveLease(layout.database)
    with lease as store:
        intent = read_intent_locked(store, context)
        if store.read("ready.json") is not None:
            require_ready_locked(store, context, intent)
            _read_verified_scope(layout, key, intent, lease)
            return intent
        if os.path.lexists(layout.database):
            raise PermissionError("ownership_initialization_requires_reconciliation")
        upgrade_encrypted(
            layout.database,
            key,
            backup=None,
            fresh_initializer=lambda tx: seed_genesis_in_tx(tx, intent),
            retain_unreleased=lease.retain_unreleased,
        )
        _read_verified_scope(layout, key, intent, lease)
        current = installed_ownership_context(layout)
        require_intent_binding(intent, current)
        store.require_open()
        ready = OwnershipReady(
            schema_version="tuntun.installation-ownership.ready.v1",
            intent_sha256=intent.digest(),
            installation_epoch=intent.installation_epoch,
            database_genesis_id=intent.database_genesis_id,
        )
        store.publish("ready.json", sign_record(ready.canonical(), READY_DOMAIN, current.signer))
        require_ready_locked(store, current, intent)
        return intent


def require_installed_records_locked(
    store: LockedOwnershipStore, context: InstalledOwnershipContext
) -> OwnershipIntent:
    intent = read_intent_locked(store, context)
    require_ready_locked(store, context, intent)
    return intent


def require_installed_ownership_ready(layout: ReleaseLayout, key: bytes) -> OwnershipIntent:
    context = installed_ownership_context(layout)
    lease = _PositiveLease(layout.database)
    with lease as store:
        intent = require_installed_records_locked(store, context)
        _read_verified_scope(layout, key, intent, lease)
        return intent


def reconcile_original_installation(
    layout: ReleaseLayout,
    key: bytes,
    original: OwnershipIntent,
    *,
    terminal: object,
    invocation_id: UUID,
) -> OwnershipIntent:
    if type(original) is not OwnershipIntent:
        raise TypeError("ownership_original_operation_required")
    from tuntun_core.deploy.lifecycle import _consume_initialization_terminal

    _consume_initialization_terminal(terminal, original, layout.database, invocation_id)
    context = installed_ownership_context(layout)
    lease = _PositiveLease(layout.database)
    with lease as store:
        intent = read_intent_locked(store, context)
        if intent != original:
            raise PermissionError("ownership_original_operation_required")
        _read_verified_scope(layout, key, original, lease)
        if store.read("ready.json") is not None:
            require_ready_locked(store, context, original)
            return original
        current = installed_ownership_context(layout)
        require_intent_binding(original, current)
        store.require_open()
        ready = OwnershipReady(
            schema_version="tuntun.installation-ownership.ready.v1",
            intent_sha256=original.digest(),
            installation_epoch=original.installation_epoch,
            database_genesis_id=original.database_genesis_id,
        )
        store.publish("ready.json", sign_record(ready.canonical(), READY_DOMAIN, current.signer))
        require_ready_locked(store, current, original)
        return original
