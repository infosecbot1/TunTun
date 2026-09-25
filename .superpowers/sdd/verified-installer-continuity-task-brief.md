# Verified Installer Continuity Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans for assigned implementation. ROOT owns all runtime and review; this author performs source-only planning.

**Goal:** Connect the genuine consumed verified Installer to signed intent, registered storage initialization, exact fresh writer genesis, guarded native-terminal readback, signed readiness and the parent's exact one-shot child receipt, with permanent failed-install denial before dependent cleanup.

**Architecture:** Reuse the accepted immutable witness store, SQL projection and NativeTerminal/UnitOfWork. The producer holds installation admission before SQL and retains exact unresolved resources through process lifetime. Install recovery writes/revalidates a permanent deny-only marker independently of journal skip state.

**Tech Stack:** Existing Python 3.12, SQLCipher/SQLAlchemy/Alembic, Pydantic, synthetic P-256 signatures, pytest, Ruff and mypy; no new packages.

## ROOT execution addendum

Additional ROOT-approved small correction: read
`install-fence-retry-history-review.md` as part of this task. Its exact regression
and two-line completed-dependent-step acknowledgement supersede only the install
gate's historical-completion skip below. Reproduce its RED after the original
gate exists, then fix/verify. It prevents permanent failed recovery status after
a transient fence failure without repeating any completed destructive inverse.
No shared helper or upgrade/repair-loop change. ROOT read the whole supplement,
verified the actual helpers/journal, and sent it to the runtime-owning implementer.

ROOT read all 1,609 original lines and accepted this bounded source plan. Migration
prerequisite is now accepted: ROOT184pass1ef17a, Ruff3/format3/mypy2 pass, independent
v2 PASS. Preserve its final uncaptured-prebind branch (`initialization_released =
False`, no outer native close); the callback additions below do not replace it.
Five existing-path beforeimages are saved/hash-verified in
`verified-installer-continuity-task-before/` with repository-relative paths.
No producer implementation exists yet. All four headings below form one connected
increment and one review gate, not individually shippable empty seams.

TDD starts with a meaningful CLI regression against existing code, not merely a
missing-module collection error. First create only the new test module containing
the following baseline test and run it. It must fail because old registered init
creates a database without signed producer intent. Then replace/extend that file
with the complete planned test body below before production implementation; its
initial missing-module collection error is supplementary, not the sole RED proof.

```python
from pathlib import Path

import pytest
from typer.testing import CliRunner
from tuntun_core.cli.commands import storage_probe as storage_commands
from tuntun_core.cli.main import app
from tuntun_core.deploy.lifecycle import ReleaseLayout


def test_registered_init_requires_signed_producer_before_database_creation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    current_layout = ReleaseLayout.for_home(tmp_path.resolve())
    current_layout.ensure_owner_only_roots()
    monkeypatch.setattr(storage_commands, "layout", lambda: current_layout)
    monkeypatch.setattr(storage_commands, "_read_lifecycle_database_key", lambda: bytes(range(32)))
    result = CliRunner().invoke(app, [
        "storage", "sqlcipher-init", "--path", str(current_layout.database), "--json",
    ])
    assert result.exit_code != 0, "unsigned initialization was accepted"
    assert not current_layout.database.exists()
```

The complete planned fixture supersedes this minimal baseline and patches all
external installed-authority readers before calling new producer code. Do not run
the minimal baseline unchanged after introducing actual installed context readers.
ROOT audited `_kit`, `_external_authority_for_kit`, the test-only candidate context,
its fixed-result command runner and genuine preflight issuer: these remain
temporary/synthetic and do not execute native authentication, network or installed
commands. Preserve all fixture patches. Commands must use existing `.venv`,
`env TMPDIR=/private/tmp`, pytest `-p no:cacheprovider`, Ruff `--no-cache`, and mypy
`--strict --no-incremental --cache-dir=/dev/null` with the existing workspace MYPYPATH.
Do not use `uv run` even offline/no-sync. ROOT may explicitly transfer ALL runtime
to the implementer; no other worker has runtime authority during that transfer.

## Global Constraints

- Governing specification: `docs/superpowers/specs/2026-09-23-installation-ownership-continuity-design.md`.
- Accepted foundation Task 1, standalone native Task 1 and canonical-credential Task 3 Steps 1–2 are inputs. Do not replay their historical draft implementations.
- Only the verified, consumed fresh-install operation may prepare positive installation genesis.
- Generic migrations, CLI path arguments, missing databases, latest lifecycle records and row counts cannot authorize genesis.
- Acquisition order is installation process-shared lock before SQL writer/exclusive admission. No native prompt, signer operation or network I/O belongs inside the SQL writer.
- Unknown commit is not rollback evidence. In-process failure never becomes positive readback; only the exact reaped original child can enable parent reconciliation.
- Existing `.venv` only, ROOT-owned synthetic temporary runtime. No Git writes, installs, downloads, network, listeners, browser, native authentication, installed DB, Keychain, credentials, clock/settings, robot or VPN access.
- Only this Markdown file is changed by the author. Implementation follows in ROOT's separately assigned execution.
- Preserve unrelated dirty work. No commits or additional approval rounds for delegated local corrections.
- This increment is not installed acceptance, restore-continuity completion, first-owner/first-pair/lockout completion or Phase 1 completion.

## Boundary and file map

Create `apps/core/src/tuntun_core/deploy/installation_ownership.py` and `tests/integration/deploy/test_installation_ownership_lifecycle.py`. Modify `apps/core/src/tuntun_core/deploy/lifecycle.py`, `apps/core/src/tuntun_core/deploy/ownership_store.py`, `apps/core/src/tuntun_core/cli/commands/storage_probe.py`, and the callback seam in `apps/core/src/tuntun_core/adapters/sqlcipher/migrations.py`. Extend `tests/integration/deploy/test_core_macos_lifecycle.py` only for exact protocol/fixture compatibility.

The migration's exact native-terminal repair is ROOT's concurrent bounded prerequisite in `migrations.py` and `tests/integration/storage/test_migration_native_terminal.py`; consume its accepted final interface before inserting the callback seam below. Do not replace its explicit migration transaction with UnitOfWork or restore the old wrapper-return release inference.

Deferred: previous-release upgrade/repair rollback, direct/managed restore publication, fresh-Mac recovery, startup projection, factory/publisher quarantine and full uninstall/deletion reconciliation. Do not create/import `adapters/sqlcipher/restore_ownership.py` in this increment. Existing upgrade/repair recovery behavior remains unchanged and separately unaccepted for continuity. The install-specific gate cannot silently skip or relax it.

Sources consolidated: main plan Task 2 and producer portions of Appendices A/B/C, `.superpowers/sdd/native-restore-integration-reconciliation.md`, accepted native/UnitOfWork source, and `.superpowers/sdd/installer-failure-boundary-inventory.md`. Data exists before install recovery; actual database cleanup unlinks only `data/tuntun.db`, preserving its sibling continuity directory.

### Task 1: Genuine producer and native-terminal readback

**Consumes:** accepted `OwnershipStore.locked()`, signature functions/domains, strict ownership models, `seed_genesis_in_tx(tx, intent)`, `require_exact_genesis_in_tx(tx, intent)`, and accepted `UnitOfWork._native_terminal`.
**Produces:** `prepare_installation_ownership(layout, preflight, claim, record_id) -> OwnershipIntent`, `initialize_installed_ownership(layout, key) -> OwnershipIntent`, `require_installed_ownership_ready(layout, key) -> OwnershipIntent`, and receipt-gated `reconcile_original_installation(layout, key, original, *, terminal, invocation_id) -> OwnershipIntent`.

- [ ] Add the tests in Task 4 first, then have ROOT run its stated RED command.
- [ ] Create `apps/core/src/tuntun_core/deploy/installation_ownership.py` with this complete body. It replaces Appendix A's superseded cleanup implementation. The exact pending originals are assigned before fallible tuple merge; denial stays sticky even when physical test cleanup later succeeds. A failed retention callback terminates the caller and never proceeds to a second callback/SQL operation.

```python
from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass
from datetime import UTC
from types import TracebackType
from typing import Literal
from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy import Engine
from tuntun_contracts.base import canonical_mapping_bytes, parse_bounded_json_value
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.adapters.sqlcipher.native_terminal import NativeTerminal, preserve
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.adapters.sqlcipher.installation_ownership import (
    require_exact_genesis_in_tx, seed_genesis_in_tx,
)
from tuntun_core.adapters.sqlcipher.migrations import upgrade_encrypted
from tuntun_core.config.secure_paths import open_trusted_directory
from tuntun_core.deploy.bootstrap_preflight import (
    VerifiedBootstrapPreflight, _is_issued_bootstrap_preflight,
)
from tuntun_core.deploy.host_approval import (
    production_installed_approval, read_owner_only_nofollow_bounded,
)
from tuntun_core.deploy.installed_authority import (
    TARGET_KEY_ID, MacOSLocalPresenceSigner, production_installed_authority_container,
)
from tuntun_core.deploy.lifecycle import ReleaseLayout, owner_home
from tuntun_core.deploy.native_bootstrap import BootstrapConsumptionClaim, _claim_filename
from tuntun_core.deploy.ownership_store import (
    INTENT_DOMAIN, READY_DOMAIN, LockedOwnershipStore, OwnershipStore, sign_record, verify_record,
)
from tuntun_core.services.identity.installation_ownership import OwnershipIntent, OwnershipReady


_POSITIVE_QUARANTINE: list["_PositiveLease"] = []


class _PositiveLease:
    def __init__(self, database: Path) -> None:
        self._context = OwnershipStore(database).locked()
        self._retained: tuple[object, ...] = ()
        self._pending_originals: tuple[object, ...] | None = None
        self._pending_native: NativeTerminal | None = None
        self._pending_uow: UnitOfWork | None = None
        self._pending_engine: Engine | None = None
        self._denied = False

    @property
    def quarantined(self) -> bool:
        return self._denied or self._pending_native is not None

    def _merge_originals(self, originals: tuple[object, ...]) -> tuple[object, ...]:
        return self._retained + tuple(
            original for original in originals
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
        self, kind: type[BaseException] | None, error: BaseException | None,
        traceback: TracebackType | None,
    ) -> Literal[False]:
        if self.quarantined:
            if error is not None:
                BaseException.add_note(error, "ownership original native cleanup retained until process exit")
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
    if (type(preflight) is not VerifiedBootstrapPreflight
            or not _is_issued_bootstrap_preflight(preflight)
            or preflight.report.ok is not True
            or preflight.verification_seal._consumed is not True
            or type(claim) is not BootstrapConsumptionClaim):
        raise PermissionError("ownership_verified_install_required")
    raw = read_owner_only_nofollow_bounded(claim.claim_path, 65536)
    body = parse_bounded_json_value(raw, max_bytes=65536, max_depth=4,
                                   max_containers=16, max_structure_tokens=256)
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
    if (body != expected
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
            or seal.candidate_manifest_sha256 != preflight.approval.candidate_manifest_sha256):
        raise PermissionError("ownership_consumption_invalid")
    return claim


def installed_ownership_context(layout: ReleaseLayout) -> InstalledOwnershipContext:
    uid = os.getuid()
    if (uid < 1 or uid != os.geteuid() or layout.home != owner_home()
            or layout.database != ReleaseLayout.for_home(owner_home()).database):
        raise PermissionError("ownership_account_invalid")
    with open_trusted_directory(layout.home) as home:
        home.revalidate()
        identity = os.fstat(home.fd)
        if identity.st_uid != uid:
            raise PermissionError("ownership_account_invalid")
    authority = production_installed_authority_container(layout.home)
    approval = production_installed_approval(
        mode="verify-installed", home=layout.home, container=authority,
    )
    signer = authority.local_presence_keychain_signer
    public_der = signer.public_key_der(TARGET_KEY_ID)
    return InstalledOwnershipContext(
        approval.target_id, approval.approval_commitment_sha256, approval.source_policy_sha256,
        uid, hashlib.sha256(os.fsencode(layout.home)).hexdigest(), identity.st_dev,
        identity.st_ino, public_der, signer,
    )


def require_intent_binding(intent: OwnershipIntent, context: InstalledOwnershipContext) -> None:
    expected = (
        context.target_id, hashlib.sha256(context.public_der).hexdigest(), context.uid,
        context.home_sha256, context.home_device, context.home_inode,
    )
    observed = (
        intent.target_id, intent.target_public_key_sha256, intent.approved_uid,
        intent.home_sha256, intent.home_device, intent.home_inode,
    )
    if observed != expected:
        raise PermissionError("ownership_scope_mismatch")


def read_intent_locked(
    store: LockedOwnershipStore, context: InstalledOwnershipContext,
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
    store: LockedOwnershipStore, context: InstalledOwnershipContext, intent: OwnershipIntent,
) -> None:
    store.require_open()
    raw = store.read("ready.json")
    if raw is None:
        raise PermissionError("ownership_ready_missing")
    payload = verify_record(raw, READY_DOMAIN, context.public_der)
    ready = OwnershipReady.model_validate_json(payload)
    expected = OwnershipReady(
        schema_version="tuntun.installation-ownership.ready.v1",
        intent_sha256=intent.digest(), installation_epoch=intent.installation_epoch,
        database_genesis_id=intent.database_genesis_id,
    )
    if ready != expected or ready.canonical() != payload:
        raise PermissionError("ownership_ready_invalid")


def _require_no_prior_history(
    layout: ReleaseLayout, claim: BootstrapConsumptionClaim, record_id: UUID,
) -> None:
    with open_trusted_directory(layout.journal) as journal:
        journal.revalidate()
        if set(os.listdir(journal.fd)) != {f"{record_id}.json"}:
            raise PermissionError("ownership_prior_installation_history")
    with open_trusted_directory(layout.bootstrap_claims) as claims:
        claims.revalidate()
        allowed = {claim.claim_path.name} if claim.claim_path.parent == layout.bootstrap_claims else set()
        if set(os.listdir(claims.fd)) != allowed:
            raise PermissionError("ownership_prior_installation_history")
    for path in (layout.database, Path(f"{layout.database}-wal"), Path(f"{layout.database}-shm")):
        if os.path.lexists(path):
            raise PermissionError("ownership_database_already_exists")


def prepare_installation_ownership(
    layout: ReleaseLayout, preflight: VerifiedBootstrapPreflight,
    claim: BootstrapConsumptionClaim, record_id: UUID,
) -> OwnershipIntent:
    claim = require_consumed_install(preflight, claim)
    if (type(record_id) is not UUID or record_id.int == 0
            or claim.claim_path.name != _claim_filename(preflight.approval.one_use_nonce)):
        raise PermissionError("ownership_consumption_invalid")
    context = installed_ownership_context(layout)
    if (context.target_id != preflight.approval.target_id
            or context.approval_sha256 != preflight.approval.approval_commitment_sha256
            or context.policy_sha256 != preflight.approval.source_policy_sha256
            or context.public_der != preflight.target_public_key_der):
        raise PermissionError("ownership_target_invalid")
    with OwnershipStore(layout.database).locked() as store:
        store.require_open()
        if store.read("intent.json") is not None:
            existing = read_intent_locked(store, context)
            if (existing.install_record_id != str(record_id)
                    or existing.consumed_claim_sha256 != claim.claim_sha256
                    or existing.preflight_report_sha256 != claim.report_sha256
                    or existing.candidate_manifest_sha256 != claim.candidate_manifest_sha256
                    or existing.approval_commitment_sha256 != context.approval_sha256
                    or existing.source_policy_sha256 != context.policy_sha256):
                raise PermissionError("ownership_original_operation_required")
            return existing
        if store.read("ready.json") is not None:
            raise PermissionError("ownership_history_inconsistent")
        _require_no_prior_history(layout, claim, record_id)
        intent = OwnershipIntent(
            schema_version="tuntun.installation-ownership.intent.v1",
            installation_epoch=str(uuid4()), database_genesis_id=str(uuid4()),
            install_record_id=str(record_id), target_id=context.target_id,
            target_public_key_sha256=hashlib.sha256(context.public_der).hexdigest(),
            approved_uid=context.uid, home_sha256=context.home_sha256,
            home_device=context.home_device, home_inode=context.home_inode,
            approval_commitment_sha256=context.approval_sha256,
            source_policy_sha256=context.policy_sha256,
            consumed_claim_sha256=claim.claim_sha256, preflight_report_sha256=claim.report_sha256,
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
    for _ in range(3):
        if original.closed and original._native_terminal.complete:
            break
        try:
            original.close()
        except BaseException as error:
            primary = preserve(primary, error)
    if not original.closed or not original._native_terminal.complete:
        # Assignment precedes allocation or callback execution.
        lease._pending_native = original._native_terminal
        lease._pending_uow = original
        lease._pending_engine = engine
        lease._denied = True
        try:
            lease.retain_unreleased((original, original._native_terminal, engine))
        except BaseException as error:
            primary = preserve(primary, error)
        primary = preserve(primary, RuntimeError("ownership_original_cleanup_incomplete"))
    if primary is not None:
        raise primary.with_traceback(primary.__traceback__)


def _read_verified_scope(
    layout: ReleaseLayout, key: bytes, intent: OwnershipIntent, lease: _PositiveLease,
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
            layout.database, key, backup=None,
            fresh_initializer=lambda tx: seed_genesis_in_tx(tx, intent),
            retain_unreleased=lease.retain_unreleased,
        )
        _read_verified_scope(layout, key, intent, lease)
        current = installed_ownership_context(layout)
        require_intent_binding(intent, current)
        store.require_open()
        ready = OwnershipReady(
            schema_version="tuntun.installation-ownership.ready.v1",
            intent_sha256=intent.digest(), installation_epoch=intent.installation_epoch,
            database_genesis_id=intent.database_genesis_id,
        )
        store.publish("ready.json", sign_record(ready.canonical(), READY_DOMAIN, current.signer))
        require_ready_locked(store, current, intent)
        return intent


def require_installed_ownership_ready(layout: ReleaseLayout, key: bytes) -> OwnershipIntent:
    context = installed_ownership_context(layout)
    lease = _PositiveLease(layout.database)
    with lease as store:
        intent = read_intent_locked(store, context)
        require_ready_locked(store, context, intent)
        _read_verified_scope(layout, key, intent, lease)
        return intent


def reconcile_original_installation(
    layout: ReleaseLayout, key: bytes, original: OwnershipIntent, *,
    terminal: object, invocation_id: UUID,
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
            intent_sha256=original.digest(), installation_epoch=original.installation_epoch,
            database_genesis_id=original.database_genesis_id,
        )
        store.publish("ready.json", sign_record(ready.canonical(), READY_DOMAIN, current.signer))
        require_ready_locked(store, current, original)
        return original
```


### Task 2: Wire the actual Installer, registered command and parent receipt

**Files:** `apps/core/src/tuntun_core/deploy/lifecycle.py`, `apps/core/src/tuntun_core/cli/commands/storage_probe.py`.
**Consumes:** the Task 1 functions and ROOT's accepted migration terminal primitive.
**Produces:** mandatory preparation in the actual verified installer, exact one-shot initialization terminal receipts, and registered CLI initialization.

- [ ] In `lifecycle.py` import `OwnershipIntent` from `tuntun_core.services.identity.installation_ownership`. Its existing `native_bootstrap` and `weakref` imports avoid a new type-only dependency.
- [ ] Add this mandatory protocol method to `DeploymentOps`; add the recording method to `tests/integration/deploy/test_core_macos_lifecycle.py::FakeOps`.

```python
# DeploymentOps
def prepare_installation_ownership(
    self, preflight: object, claim: object, record_id: UUID,
) -> None: ...

# FakeOps
def prepare_installation_ownership(
    self, preflight: object, claim: object, record_id: UUID,
) -> None:
    self.events.append("ownership:prepare")
```


- [ ] Replace the complete `_claim_bootstrap_and_consume` function with:

```python
def _claim_bootstrap_and_consume(
    *, layout: ReleaseLayout, bundle: Path, version: str, preflight: object,
) -> native_bootstrap.BootstrapConsumptionClaim | None:
    if type(preflight) is VerifiedBootstrapPreflight:
        _write_local_bootstrap_consumption_claim(layout, bundle, version, preflight)
        preflight._seal.consume(
            bundle=bundle, version=version, nonce=preflight.approval.nonce,
        )
        return None
    try:
        from tuntun_core.deploy.bootstrap_preflight import (
            VerifiedBootstrapPreflight as NativePreflight,
            consume_verified_bootstrap_preflight,
        )
        if type(preflight) is not NativePreflight:
            raise RuntimeError("trusted bootstrap unavailable")
        return consume_verified_bootstrap_preflight(
            preflight, installer_id="installer:phase1-task2",
        )
    except Exception as error:
        raise InstallationError("trusted bootstrap unavailable") from error
```


- [ ] In `Installer.install_verified`, replace the existing standalone claim call with the assignment below. After the complete `keychain:init` step and immediately before `sqlcipher:init`, insert the mandatory preparation step. All other candidate, seal, ordering and journal checks remain intact.

```python
consumed_claim = _claim_bootstrap_and_consume(
    layout=self.layout, bundle=bundle, version=version, preflight=preflight,
)
```


```python
self._step(
    record,
    "ownership:prepare",
    lambda: self.ops.prepare_installation_ownership(preflight, consumed_claim, record.record_id),
    inverse="ownership:close",
)
```


- [ ] In `ProductionLifecycleOps.__init__`, add `self._ownership_intent: OwnershipIntent | None = None`. Add its complete preparation method:

```python
def prepare_installation_ownership(
    self, preflight: object, claim: object, record_id: UUID,
) -> None:
    from tuntun_core.deploy.installation_ownership import prepare_installation_ownership
    from tuntun_core.deploy.bootstrap_preflight import VerifiedBootstrapPreflight as NativePreflight
    from tuntun_core.deploy.native_bootstrap import BootstrapConsumptionClaim
    if type(preflight) is not NativePreflight or type(claim) is not BootstrapConsumptionClaim:
        raise InstallationError("ownership_verified_install_required")
    self._ownership_intent = prepare_installation_ownership(self.layout, preflight, claim, record_id)
```


- [ ] Add the exact terminal type/functions below near runtime-command execution. Keep the registry private and issued-only. Receipt scope mismatch consumes the receipt and cannot be retried.

```python
@dataclass(frozen=True, slots=True, eq=False, weakref_slot=True)
class _InitializationTerminal:
    invocation_id: UUID
    intent_sha256: str
    database: Path


_INITIALIZATION_TERMINALS: weakref.WeakSet[_InitializationTerminal] = weakref.WeakSet()


def _acknowledge_initialization_terminal(
    argv: Sequence[str], intent: OwnershipIntent, database: Path, invocation_id: UUID,
) -> _InitializationTerminal:
    expected = ("storage", "sqlcipher-init", "--path", str(database), "--json")
    if tuple(argv) != expected or type(invocation_id) is not UUID or invocation_id.int == 0:
        raise InstallationError("ownership_initialization_invocation_invalid")
    receipt = _InitializationTerminal(invocation_id, intent.digest(), database)
    _INITIALIZATION_TERMINALS.add(receipt)
    return receipt


def _consume_initialization_terminal(
    receipt: object, intent: OwnershipIntent, database: Path, invocation_id: UUID,
) -> None:
    if type(receipt) is not _InitializationTerminal or receipt not in _INITIALIZATION_TERMINALS:
        raise PermissionError("ownership_original_terminal_required")
    _INITIALIZATION_TERMINALS.remove(receipt)
    if (receipt.invocation_id != invocation_id or receipt.intent_sha256 != intent.digest()
            or receipt.database != database):
        raise PermissionError("ownership_original_terminal_mismatch")
```


- [ ] Replace `_run_verified_runtime_command` with the following whole body. Only completed subprocess return and subprocess.run's reaped TimeoutExpired acknowledge; setup errors and KeyboardInterrupt do not. The synthetic runner in Task 4 returns only after its actual registered handler has finished.

```python
def _run_verified_runtime_command(
    executable_fd: int, argv: Sequence[str], *, extra_fds: Sequence[int] = (),
    initialization: tuple[OwnershipIntent, Path, UUID] | None = None,
    terminal_observer: Callable[[_InitializationTerminal], None] | None = None,
) -> subprocess.CompletedProcess[str]:
    pass_fds = tuple(dict.fromkeys((executable_fd, *extra_fds)))

    def acknowledge() -> None:
        if initialization is not None:
            if terminal_observer is None:
                raise InstallationError("ownership_terminal_observer_required")
            intent, database, invocation_id = initialization
            terminal_observer(_acknowledge_initialization_terminal(
                argv, intent, database, invocation_id,
            ))

    try:
        for fd in pass_fds:
            os.set_inheritable(fd, True)
        descriptor_path = f"/dev/fd/{executable_fd}"
        command = _descriptor_execution_argv(executable_fd, descriptor_path, argv)
        try:
            result = subprocess.run(
                command, check=False, capture_output=True, text=True, timeout=30,
                pass_fds=pass_fds, env=_runtime_environment(),
            )
        except subprocess.TimeoutExpired:
            acknowledge()
            raise
        acknowledge()
        return result
    finally:
        for fd in pass_fds:
            with suppress(OSError):
                os.close(fd)
```


- [ ] Replace `ProductionLifecycleOps._run_candidate_tuntunctl` with this complete body, retaining its exact existing candidate descriptor checks:

```python
def _run_candidate_tuntunctl(
    self, *argv: str,
    initialization: tuple[OwnershipIntent, Path, UUID] | None = None,
    terminal_observer: Callable[[_InitializationTerminal], None] | None = None,
) -> None:
    if self._candidate_release is None:
        raise InstallationError("candidate lifecycle command unavailable")
    executable_fd = _open_verified_relative_regular_file(
        self._candidate_release, PurePosixPath("bin/tuntunctl"),
        executable=True, owner_only=True,
    )
    extra_fds: tuple[int, ...] = ()
    command_argv = argv
    handed_off = False
    try:
        if _candidate_authority_bootstrap_required(argv):
            candidate_root_fd = _open_verified_directory(self._candidate_release)
            extra_fds = (candidate_root_fd,)
            command_argv = _candidate_authority_bootstrap_argv(
                self._candidate_release, candidate_root_fd=candidate_root_fd, argv=argv,
            )
        handed_off = True
        result = _run_verified_runtime_command(
            executable_fd, command_argv, extra_fds=extra_fds,
            initialization=initialization, terminal_observer=terminal_observer,
        )
    finally:
        if not handed_off:
            with suppress(OSError):
                os.close(executable_fd)
            for fd in extra_fds:
                with suppress(OSError):
                    os.close(fd)
    if result.returncode != 0:
        raise InstallationError("candidate lifecycle command failed")
```


- [ ] Replace `ProductionLifecycleOps.initialize_sqlcipher` with:

```python
def initialize_sqlcipher(self) -> None:
    from tuntun_core.adapters.keychain.macos import MacOSKeychainSecretProvider
    from tuntun_core.deploy.installation_ownership import (
        reconcile_original_installation, require_installed_ownership_ready,
    )
    original = self._ownership_intent
    if original is None:
        raise InstallationError("ownership_original_operation_required")
    invocation_id = uuid4()
    terminal: list[_InitializationTerminal] = []
    primary: BaseException | None = None
    try:
        self._run_candidate_tuntunctl(
            "storage", "sqlcipher-init", "--path", str(self.layout.database), "--json",
            initialization=(original, self.layout.database, invocation_id),
            terminal_observer=terminal.append,
        )
    except BaseException as error:
        primary = error
    if primary is not None and not isinstance(primary, Exception):
        raise primary.with_traceback(primary.__traceback__)
    if len(terminal) != 1:
        if primary is not None:
            raise primary.with_traceback(primary.__traceback__)
        raise InstallationError("ownership_original_terminal_required")
    try:
        key = MacOSKeychainSecretProvider().get("tuntun.database", "root-v1")
    except BaseException as key_error:
        if primary is not None:
            BaseException.add_note(primary, "ownership database key unavailable")
            raise primary.with_traceback(primary.__traceback__)
        raise key_error.with_traceback(key_error.__traceback__)
    if type(key) is not bytes or len(key) != 32:
        if primary is not None:
            BaseException.add_note(primary, "ownership database key unavailable")
            raise primary.with_traceback(primary.__traceback__)
        raise InstallationError("ownership_database_key_unavailable")
    if primary is not None:
        try:
            reconcile_original_installation(
                self.layout, key, original, terminal=terminal[0], invocation_id=invocation_id,
            )
        except BaseException:
            BaseException.add_note(primary, "ownership original initialization remains unresolved")
            raise primary.with_traceback(primary.__traceback__)
        return
    _consume_initialization_terminal(terminal[0], original, self.layout.database, invocation_id)
    if require_installed_ownership_ready(self.layout, key) != original:
        raise InstallationError("ownership_initialization_scope_changed")
```


- [ ] In `storage_probe.py`, add imports of `absolute_lexical_path` from `config.secure_paths` and `initialize_installed_ownership` from `deploy.installation_ownership`. Retain the existing `sqlcipher_init` decorator/signature and replace only its body with:

```python
key = _read_lifecycle_database_key()
try:
    current_layout = layout()
    if absolute_lexical_path(path) != current_layout.database:
        raise PermissionError("ownership_database_mismatch")
    initialize_installed_ownership(current_layout, key)
except (RuntimeError, PermissionError, OSError) as error:
    fail_closed(f"storage initialization failed: {error}")
emit_json({"ok": True}, enabled=json_output)
```


### Task 3: Permanent install-failure denial before dependent inverses

**Files:** `apps/core/src/tuntun_core/deploy/ownership_store.py`, `apps/core/src/tuntun_core/deploy/lifecycle.py`.
**Consumes:** the accepted store's repeated durable fence acknowledgements.
**Produces:** no signer/SQL-dependent negative-only helpers and an install-only recovery gate used by both immediate failure and journal resume.

- [ ] Append these complete functions to `ownership_store.py` (its existing imports already define their types), and import both into `lifecycle.py`:

```python
def fence_installation(database: Path, reason: str, operation_id: UUID) -> OwnershipFence:
    with OwnershipStore(database).locked() as store:
        return store.fence(reason, operation_id)


def require_installation_fenced(database: Path) -> OwnershipFence:
    with OwnershipStore(database).locked() as store:
        return store.require_fenced()
```


- [ ] Insert `("ownership:close", "ownership:prepare"),` as the first entry of `_INSTALL_RECOVERY_INTENTS`. Do not add it to the upgrade intent list in this bounded increment.
- [ ] Replace `_attempt_recovery_steps` and add the install helper with the following complete bodies. Both existing callers already reach this function; no alternate unused helper or journal-only enforcement is sufficient.

```python
def _attempt_install_recovery_steps(
    journal: LifecycleJournal,
    record: LifecycleRecord,
    steps: Sequence[tuple[str, Callable[[], None]]],
) -> None:
    if record.mode != "install":
        raise InstallationError("ownership_install_recovery_required")
    fence_error: BaseException | None = None
    try:
        fence_installation(journal.layout.database, "failed_install", record.record_id)
    except BaseException as error:
        fence_error = error
        journal.mark_recovery(record, "ownership:close", ok=False, error=_public_error(error))
    else:
        journal.mark_recovery(record, "ownership:close", ok=True, error=None)
    dependent = {
        "database:remove", "keychain:rollback", "roots:rollback",
        "installed_authority:remove", "backup_recipient:remove",
        "household_ca:remove", "audit_genesis:remove",
        "link:restore", "database:restore", "service:start", "protocol:verify",
    }
    for name, operation in steps:
        if name in dependent:
            try:
                if fence_error is not None:
                    raise InstallationError("ownership recovery closure unavailable")
                require_installation_fenced(journal.layout.database)
            except BaseException as error:
                journal.mark_recovery(record, name, ok=False, error=_public_error(error))
                continue
        if _recovery_completed(record, name):
            continue
        try:
            operation()
        except BaseException as error:
            journal.mark_recovery(record, name, ok=False, error=_public_error(error))
        else:
            journal.mark_recovery(record, name, ok=True, error=None)
    try:
        if fence_error is not None:
            raise InstallationError("ownership recovery closure unavailable")
        require_installation_fenced(journal.layout.database)
    except BaseException as error:
        journal.mark_recovery(record, "ownership:close", ok=False, error=_public_error(error))


def _attempt_recovery_steps(
    journal: LifecycleJournal,
    record: LifecycleRecord,
    steps: Sequence[tuple[str, Callable[[], None]]],
) -> None:
    if record.mode == "install":
        _attempt_install_recovery_steps(journal, record, steps)
        return
    # Upgrade/repair remains unchanged and separately unaccepted for continuity.
    for name, operation in steps:
        if _recovery_completed(record, name):
            continue
        try:
            operation()
        except BaseException as error:
            journal.mark_recovery(record, name, ok=False, error=_public_error(error))
        else:
            journal.mark_recovery(record, name, ok=True, error=None)
```


The admission fence runs before any inverse. If durable denial cannot be acknowledged, database deletion and identity/root cleanup are suppressed; independent service stop, candidate/staging removal, current-link removal and launch-agent removal may continue. Every dependent step revalidates before its completed-step skip. Final revalidation prevents a fully journalled resume from reporting recovered with an unsafe/missing fence. The marker and original intent are never removed. Event-only inverse names are gated too, so adding their actual cleanup later cannot silently bypass denial.

### Task 4: Fresh-writer callback and executable connected tests

**Files:** `apps/core/src/tuntun_core/adapters/sqlcipher/migrations.py`, new `tests/integration/deploy/test_installation_ownership_lifecycle.py`, existing `tests/integration/deploy/test_core_macos_lifecycle.py`.
**Prerequisite:** ROOT's migration terminal repair must be accepted before this task runs. The inspected current repair uses `original = NativeTerminal()`, exact capture/returned-native rejection, `original.close_once()`, `connection_released = original.complete`, plus prebind guard retention. These are requirements, not a claim that ROOT has finished acceptance.

- [ ] Add `from collections.abc import Callable` to `migrations.py`. Replace only `upgrade_encrypted`'s signature with:

```python
def upgrade_encrypted(
    path: Path, key: bytes, backup: Path | None, *,
    fresh_initializer: Callable[[Connection], None] | None = None,
    retain_unreleased: Callable[[tuple[object, ...]], None] | None = None,
) -> None:
```


- [ ] After the existing missing/zero-byte/existing-database backup checks, before engine construction, add:

```python
if fresh_initializer is not None and fresh is None:
    raise PermissionError("ownership_fresh_database_required")
```


- [ ] Immediately after the existing `command.upgrade(_config(existing_path, key, connection), "head")` and before `transaction.commit()`, insert:

```python
if fresh_initializer is not None:
    fresh_initializer(connection)
```


- [ ] After exact original/native initialization cleanup and immediately before the existing engine-disposal block, insert the following. Include the original terminal itself; wrapper, guard and error alone do not retain its rejected-native evidence.

```python
if retain_unreleased is not None and (not connection_released or initialization_guard_retained):
    originals = (
        original, engine, connection, guard, initialization_connection, fresh, error,
    )
    try:
        retain_unreleased(originals)
    except BaseException as retention_error:
        if error is None:
            error = retention_error
        else:
            BaseException.add_note(error, "ownership original-resource retention callback failed")
```


No ordinary migration caller supplies either keyword. The fresh callback executes within the existing explicit writer on its exact connection after Alembic and before commit. Retention cannot indicate success or release admission; the producer callback assigns its input before any fallible merge. Existing native cleanup, identity-bound fresh-file cleanup, backup behavior and error/cause identity remain intact.

- [ ] Create the full test module below. Tests replace only external authority readers/process execution and named failure seams. The new connected Installer test calls genuine native preflight issuance/consumption, ProductionLifecycleOps preparation and initialization, registered CLI, same-writer SQL genesis, native guarded readback, signed receipt and exact parent receipt consumption.

```python
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, replace
from datetime import datetime
from contextlib import AbstractContextManager
from typing import cast
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy import text
from typer.testing import CliRunner
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.adapters.sqlcipher.migrations import upgrade_encrypted
from tuntun_core.adapters.sqlcipher.connection import QualifiedSQLCipherConnection
from tuntun_core.cli.commands import storage_probe as storage_commands
from tuntun_core.cli.main import app
from tuntun_core.deploy import installation_ownership as ownership_module
from tuntun_core.deploy import lifecycle as lifecycle_module
from tuntun_core.deploy.bootstrap_preflight import (
    VerifiedBootstrapPreflight, consume_verified_bootstrap_preflight,
    production_clean_bootstrap_preflight,
)
from tuntun_core.deploy.installed_authority import TARGET_KEY_ID
from tuntun_core.deploy.lifecycle import Installer, LifecycleJournal, ReleaseLayout
from tuntun_core.deploy.native_bootstrap import test_only_verified_candidate_context
from tuntun_core.deploy.ownership_store import (
    OwnershipStore, LockedOwnershipStore, fence_installation, require_installation_fenced,
)
from tests.integration.deploy.test_clean_bootstrap_preflight import (
    NOW, RELEASE_MANIFEST_TEST_PUBLIC_KEY_SHA256, _external_authority_for_kit, _kit,
)
from tests.integration.deploy.test_core_macos_lifecycle import FakeOps

KEY = bytes(range(32))


@dataclass(frozen=True)
class IssuedInstall:
    layout: ReleaseLayout
    preflight: VerifiedBootstrapPreflight
    candidate: Path


@pytest.fixture
def issued_install(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> IssuedInstall:
    class FrozenSealClock:
        @staticmethod
        def now(tz: object = None) -> datetime:
            return NOW if tz is not None else NOW.replace(tzinfo=None)

    monkeypatch.setattr(
        "tuntun_core.deploy.native_bootstrap.RELEASE_MANIFEST_SIGNER_PUBLIC_KEY_SHA256",
        RELEASE_MANIFEST_TEST_PUBLIC_KEY_SHA256,
    )
    monkeypatch.setattr("tuntun_core.deploy.bootstrap_preflight.secure_utc_now", lambda: NOW)
    monkeypatch.setattr("tuntun_core.deploy.native_bootstrap.datetime", FrozenSealClock)
    monkeypatch.setattr(
        "tests.integration.deploy.test_clean_bootstrap_preflight.datetime", FrozenSealClock,
    )
    kit = _kit(tmp_path)
    home = tmp_path.resolve() / "account"
    home.mkdir(mode=0o700)
    with (
        cast(AbstractContextManager[object], _external_authority_for_kit(kit)) as authority,
        test_only_verified_candidate_context(kit["candidate"], external_owner_authority=authority),
    ):
        preflight = production_clean_bootstrap_preflight(
            candidate_dir=kit["candidate"], authorization_path=kit["authorization"],
            owner_trust_path=kit["owner_trust"], owner_presence_receipt_path=kit["presence"],
            home=home,
        )
    layout = ReleaseLayout.for_home(home)
    layout.ensure_owner_only_roots()

    class ExistingSyntheticSigner:
        def public_key_der(self, key_id: str) -> bytes:
            assert key_id == TARGET_KEY_ID
            return kit["target_signer"].public_key_der()

        def sign(self, key_id: str, payload: bytes) -> bytes:
            assert key_id == TARGET_KEY_ID
            return kit["target_signer"].sign(payload)

    container = SimpleNamespace(local_presence_keychain_signer=ExistingSyntheticSigner())
    monkeypatch.setattr(ownership_module, "owner_home", lambda: home)
    monkeypatch.setattr(lifecycle_module, "owner_home", lambda: home)
    monkeypatch.setattr(ownership_module, "production_installed_authority_container", lambda h: container)
    monkeypatch.setattr(
        ownership_module, "production_installed_approval",
        lambda *, mode, home, container: preflight.approval,
    )
    monkeypatch.setattr(storage_commands, "layout", lambda: layout)
    monkeypatch.setattr(storage_commands, "_read_lifecycle_database_key", lambda: KEY)
    monkeypatch.setattr(
        "tuntun_core.adapters.keychain.macos.MacOSKeychainSecretProvider.get",
        lambda self, service, account: KEY,
    )
    return IssuedInstall(layout, preflight, kit["candidate"])


def _prepare(issued: IssuedInstall):
    claim = consume_verified_bootstrap_preflight(
        issued.preflight, installer_id="installer:phase1-task2",
    )
    record = LifecycleJournal(issued.layout).begin(
        mode="install", bundle=issued.candidate,
        version=issued.preflight.verification_seal.candidate_version,
        preflight=issued.preflight,
    )
    intent = ownership_module.prepare_installation_ownership(
        issued.layout, issued.preflight, claim, record.record_id,
    )
    return claim, record, intent


def _dispatch(issued: IssuedInstall):
    return CliRunner().invoke(app, [
        "storage", "sqlcipher-init", "--path", str(issued.layout.database), "--json",
    ])


def test_actual_dispatch_requires_signed_producer(issued_install):
    result = _dispatch(issued_install)
    assert result.exit_code != 0
    assert not issued_install.layout.database.exists()


def test_consumed_producer_actual_dispatch_exact_scope_and_ready(issued_install):
    claim, record, intent = _prepare(issued_install)
    result = _dispatch(issued_install)
    assert result.exit_code == 0, result.output
    assert ownership_module.require_installed_ownership_ready(issued_install.layout, KEY) == intent
    assert ownership_module.prepare_installation_ownership(
        issued_install.layout, issued_install.preflight, claim, record.record_id,
    ) == intent
    engine = create_sqlcipher_engine(issued_install.layout.database, KEY)
    try:
        with engine.connect() as connection:
            rows = connection.execute(text(
                "SELECT state,scope_json,scope_sha256 FROM installation_ownership"
            )).all()
        assert rows == [("eligible", intent.canonical().decode(), intent.digest())]
    finally:
        engine.dispose()
    assert _dispatch(issued_install).exit_code == 0


@pytest.mark.parametrize("field", (
    "schema_version", "installer_id", "one_use_nonce", "target_id",
    "approval_commitment_sha256", "candidate_version", "release_tag", "candidate_commit",
    "candidate_tree", "candidate_manifest_sha256", "source_policy_sha256",
    "preflight_runtime_manifest_sha256", "preflight_runtime_tar_sha256", "report_sha256", "expires_at",
))
def test_constructible_claim_cannot_rebind_consumed_seal(issued_install, field):
    claim = consume_verified_bootstrap_preflight(
        issued_install.preflight, installer_id="installer:phase1-task2",
    )
    body = json.loads(claim.claim_path.read_bytes())
    body[field] = "mutated:synthetic"
    raw = canonical_mapping_bytes(body)
    claim.claim_path.write_bytes(raw)
    constructed = replace(claim, claim_sha256=hashlib.sha256(raw).hexdigest())
    with pytest.raises(PermissionError, match="ownership_consumption_invalid"):
        ownership_module.require_consumed_install(issued_install.preflight, constructed)


def test_fixed_positive_path_is_enforced_outside_cli(issued_install):
    _prepare(issued_install)
    forged = replace(issued_install.layout, database=issued_install.layout.data / "other.db")
    with pytest.raises(PermissionError, match="ownership_account_invalid"):
        ownership_module.initialize_installed_ownership(forged, KEY)
    assert not forged.database.exists()


def test_ready_failure_only_exact_original_can_reconcile(issued_install, monkeypatch):
    _, _, intent = _prepare(issued_install)
    original_publish = LockedOwnershipStore.publish

    def fail_ready(self, name, raw):
        if name == "ready.json":
            raise OSError("synthetic ready publication failed")
        return original_publish(self, name, raw)

    def reaped_synthetic_child(command, **kwargs):
        with monkeypatch.context() as injection:
            injection.setattr(LockedOwnershipStore, "publish", fail_ready)
            result = _dispatch(issued_install)
        assert result.exit_code != 0
        # This test runner returns only after the real handler and every owned
        # SQL operation terminated; it replaces subprocess.run, not its receipt.
        return lifecycle_module.subprocess.CompletedProcess(command, 1, result.output, "")

    monkeypatch.setattr(lifecycle_module.subprocess, "run", reaped_synthetic_child)
    monkeypatch.setattr(
        "tuntun_core.adapters.keychain.macos.MacOSKeychainSecretProvider.get",
        lambda self, service, account: KEY,
    )
    ops = lifecycle_module.ProductionLifecycleOps(issued_install.layout)
    ops._candidate_release = issued_install.candidate
    ops._ownership_intent = intent
    ops.initialize_sqlcipher()
    assert ownership_module.require_installed_ownership_ready(issued_install.layout, KEY) == intent


class ConnectedOps(FakeOps):
    def __init__(self, issued: IssuedInstall) -> None:
        super().__init__()
        self.production = lifecycle_module.ProductionLifecycleOps(issued.layout)

    def verify_candidate_bundle(self, bundle, version, release):
        super().verify_candidate_bundle(bundle, version, release)
        self.production._candidate_release = release

    def prepare_installation_ownership(self, preflight, claim, record_id):
        self.events.append("ownership:prepare")
        self.production.prepare_installation_ownership(preflight, claim, record_id)

    def initialize_sqlcipher(self):
        self.events.append("sqlcipher:init")
        self.production.initialize_sqlcipher()


def _connect_installer(issued: IssuedInstall, monkeypatch: pytest.MonkeyPatch):
    def synthetic_child(command, **kwargs):
        assert tuple(command[-5:]) == (
            "storage", "sqlcipher-init", "--path", str(issued.layout.database), "--json"
        )
        result = _dispatch(issued)
        return lifecycle_module.subprocess.CompletedProcess(
            command, result.exit_code, result.output, "",
        )

    monkeypatch.setattr(lifecycle_module.subprocess, "run", synthetic_child)
    monkeypatch.setattr(
        lifecycle_module, "_publish_task1_installed_authority_material", lambda *args: None,
    )
    ops = ConnectedOps(issued)
    return Installer(issued.layout, ops), ops


def test_installer_calls_real_preparation_before_actual_dispatch(issued_install, monkeypatch):
    installer, ops = _connect_installer(issued_install, monkeypatch)
    installer.install_verified(
        issued_install.candidate,
        issued_install.preflight.verification_seal.candidate_version,
        issued_install.preflight,
    )
    assert ops.events.index("ownership:prepare") < ops.events.index("sqlcipher:init")
    intent = ops.production._ownership_intent
    assert intent is not None
    assert ownership_module.require_installed_ownership_ready(issued_install.layout, KEY) == intent
    intent_path = issued_install.layout.data / "ownership-continuity/intent.json"
    intent_bytes = intent_path.read_bytes()
    installer.uninstall_preserving_state()
    assert intent_path.read_bytes() == intent_bytes

@pytest.mark.parametrize("kind", ("database", "empty", "journal", "claim", "fence"))
def test_prior_local_state_cannot_mint_positive_genesis(issued_install, kind):
    issued = issued_install
    claim = consume_verified_bootstrap_preflight(
        issued.preflight, installer_id="installer:phase1-task2",
    )
    journal = LifecycleJournal(issued.layout)
    record = journal.begin(
        mode="install", bundle=issued.candidate,
        version=issued.preflight.verification_seal.candidate_version,
        preflight=issued.preflight,
    )
    if kind == "database":
        upgrade_encrypted(issued.layout.database, KEY, backup=None)
    elif kind == "empty":
        issued.layout.database.touch(mode=0o600)
    elif kind == "journal":
        (issued.layout.journal / "unknown.json").write_bytes(b"{}")
    elif kind == "claim":
        (issued.layout.bootstrap_claims / "unknown.json").write_bytes(b"{}")
    else:
        fence_installation(issued.layout.database, "restore", uuid4())
    with pytest.raises(PermissionError):
        ownership_module.prepare_installation_ownership(
            issued.layout, issued.preflight, claim, record.record_id,
        )
    assert not (issued.layout.data / "ownership-continuity/intent.json").exists()


def test_legacy_test_preflight_never_qualifies_production_preparation(issued_install):
    from tests.integration.deploy.test_core_macos_lifecycle import _verified_preflight
    legacy = _verified_preflight(issued_install.candidate)
    ops = lifecycle_module.ProductionLifecycleOps(issued_install.layout)
    with pytest.raises(lifecycle_module.InstallationError, match="ownership_verified_install"):
        ops.prepare_installation_ownership(legacy, None, uuid4())
    assert ops._ownership_intent is None


def test_registered_init_rejects_another_path(issued_install):
    _prepare(issued_install)
    other = issued_install.layout.data / "other.db"
    result = CliRunner().invoke(app, [
        "storage", "sqlcipher-init", "--path", str(other), "--json",
    ])
    assert result.exit_code != 0
    assert not other.exists()
    assert not issued_install.layout.database.exists()


@pytest.mark.parametrize("filename", ("intent.json", "ready.json"))
def test_signed_records_cannot_be_replaced_with_unsigned_json(issued_install, filename):
    _prepare(issued_install)
    assert _dispatch(issued_install).exit_code == 0
    path = issued_install.layout.data / "ownership-continuity" / filename
    path.write_bytes(b"{}")
    with pytest.raises(Exception):
        ownership_module.require_installed_ownership_ready(issued_install.layout, KEY)
    assert _dispatch(issued_install).exit_code != 0


def test_prepare_retry_cannot_replace_original_record(issued_install):
    claim, record, intent = _prepare(issued_install)
    intent_path = issued_install.layout.data / "ownership-continuity/intent.json"
    before = intent_path.read_bytes()
    with pytest.raises(PermissionError, match="ownership_original_operation_required"):
        ownership_module.prepare_installation_ownership(
            issued_install.layout, issued_install.preflight, claim, uuid4(),
        )
    assert intent_path.read_bytes() == before
    assert ownership_module.prepare_installation_ownership(
        issued_install.layout, issued_install.preflight, claim, record.record_id,
    ) == intent


def test_genesis_callback_is_the_fresh_migration_writer(issued_install):
    _, _, intent = _prepare(issued_install)
    seen = []
    primary = RuntimeError("synthetic callback primary")

    def seed_then_fail(connection):
        seen.append(connection)
        assert connection.in_transaction()
        ownership_module.seed_genesis_in_tx(connection, intent)
        row = connection.exec_driver_sql(
            "SELECT state, scope_sha256 FROM installation_ownership"
        ).one()
        assert tuple(row) == ("eligible", intent.digest())
        raise primary

    with pytest.raises(RuntimeError) as caught:
        upgrade_encrypted(
            issued_install.layout.database, KEY, backup=None,
            fresh_initializer=seed_then_fail,
        )
    assert caught.value is primary
    assert len(seen) == 1
    assert not (issued_install.layout.data / "ownership-continuity/ready.json").exists()
    assert (issued_install.layout.data / "ownership-continuity/intent.json").exists()


def test_installer_failure_after_ready_fences_before_database_removal(issued_install, monkeypatch):
    installer, ops = _connect_installer(issued_install, monkeypatch)
    primary = RuntimeError("synthetic later install failure")
    original_unlink = lifecycle_module._unlink_if_exists
    observed = []

    def fail_later():
        assert ownership_module.require_installed_ownership_ready(issued_install.layout, KEY)
        raise primary

    def guarded_unlink(path):
        if path == issued_install.layout.database:
            observed.append(require_installation_fenced(path))
        return original_unlink(path)

    monkeypatch.setattr(ops, "initialize_audit_genesis", fail_later, raising=False)
    monkeypatch.setattr(lifecycle_module, "_unlink_if_exists", guarded_unlink)
    with pytest.raises(RuntimeError) as caught:
        installer.install_verified(
            issued_install.candidate,
            issued_install.preflight.verification_seal.candidate_version,
            issued_install.preflight,
        )
    assert caught.value is primary
    assert len(observed) == 1
    assert observed[0].reason == "failed_install"
    assert not issued_install.layout.database.exists()
    assert (issued_install.layout.data / "ownership-continuity/intent.json").exists()
    assert (issued_install.layout.data / "ownership-continuity/ready.json").exists()
    assert _dispatch(issued_install).exit_code != 0


def test_installer_fence_failure_preserves_database_and_original_error(issued_install, monkeypatch):
    installer, ops = _connect_installer(issued_install, monkeypatch)
    primary = RuntimeError("synthetic later install failure")
    cause = ValueError("synthetic underlying failure")
    primary.__cause__ = cause

    def fail_later():
        raise primary

    def fail_fence(*args):
        raise OSError("synthetic private fence failure")

    monkeypatch.setattr(ops, "initialize_audit_genesis", fail_later, raising=False)
    monkeypatch.setattr(lifecycle_module, "fence_installation", fail_fence)
    with pytest.raises(RuntimeError) as caught:
        installer.install_verified(
            issued_install.candidate,
            issued_install.preflight.verification_seal.candidate_version,
            issued_install.preflight,
        )
    assert caught.value is primary
    assert caught.value.__cause__ is cause
    assert issued_install.layout.database.exists()
    assert "service:stop" in ops.events
    assert not issued_install.layout.release_path(
        issued_install.preflight.verification_seal.candidate_version
    ).exists()
    assert "keychain:rollback" not in ops.events
    assert "roots:rollback" not in ops.events
    record = installer.journal.latest()
    assert record is not None
    assert record.state == "needs_owner_recovery"
    assert lifecycle_module._recovery_failed(record)


def test_install_resume_revalidates_even_when_database_removal_already_complete(
    issued_install, monkeypatch,
):
    _, record, _ = _prepare(issued_install)
    journal = LifecycleJournal(issued_install.layout)
    journal.mark_recovery(record, "database:remove", ok=True, error=None)
    calls = []

    def fail_fence(*args):
        raise OSError("synthetic fence unavailable")

    monkeypatch.setattr(lifecycle_module, "fence_installation", fail_fence)
    lifecycle_module._attempt_recovery_steps(
        journal, record,
        (("database:remove", lambda: calls.append("remove")),
         ("service:stop", lambda: calls.append("stop"))),
    )
    assert calls == ["stop"]
    assert lifecycle_module._recovery_failed(record)
    assert any(item["name"] == "database:remove" and item.get("ok") is False
               for item in record.recovery)


def test_real_install_recovery_resume_preserves_fence_and_skips_removed_database(
    issued_install, monkeypatch,
):
    _, record, _ = _prepare(issued_install)
    journal = LifecycleJournal(issued_install.layout)
    journal.mark_recovery(record, "database:remove", ok=True, error=None)
    seen = []
    real_unlink = lifecycle_module._unlink_if_exists

    def observe(path):
        assert path != issued_install.layout.database
        seen.append(path)
        return real_unlink(path)

    monkeypatch.setattr(lifecycle_module, "_unlink_if_exists", observe)
    ops = FakeOps()
    lifecycle_module.RecoveryCoordinator(issued_install.layout, ops).resume(record.record_id)
    assert journal.load(record.record_id).state == "recovered"
    first = require_installation_fenced(issued_install.layout.database)
    lifecycle_module.RecoveryCoordinator(issued_install.layout, ops).resume(record.record_id)
    assert require_installation_fenced(issued_install.layout.database) == first
    assert first.reason == "failed_install"


def test_positive_lease_retains_exact_tuple_when_merge_raises(issued_install, monkeypatch):
    lease = ownership_module._PositiveLease(issued_install.layout.database)
    original = (object(), object())
    primary = KeyboardInterrupt()
    cause = ValueError("synthetic cause")
    primary.__cause__ = cause
    with pytest.raises(KeyboardInterrupt) as caught:
        try:
            with lease:
                def fail_merge(self, originals):
                    assert originals is original
                    raise primary
                monkeypatch.setattr(ownership_module._PositiveLease, "_merge_originals", fail_merge)
                lease.retain_unreleased(original)
        finally:
            assert lease._pending_originals is original
            assert lease.quarantined
            lease._context.__exit__(None, None, None)
    assert caught.value is primary
    assert caught.value.__cause__ is cause
    assert lease.quarantined
    assert lease in ownership_module._POSITIVE_QUARANTINE


def test_migration_callback_failure_retains_original_and_installation_lock(
    issued_install, monkeypatch,
):
    _prepare(issued_install)
    primary = RuntimeError("synthetic migration body failure")
    cause = ValueError("synthetic original cause")
    primary.__cause__ = cause
    original_seed = ownership_module.seed_genesis_in_tx
    real_close = QualifiedSQLCipherConnection._close_sqlcipher_base
    before = len(ownership_module._POSITIVE_QUARANTINE)
    state = {"native": None, "originals": None}

    def seed_then_fail(connection, intent):
        with pytest.raises(PermissionError, match="ownership_busy"):
            with OwnershipStore(issued_install.layout.database).locked():
                raise AssertionError("SQL writer preceded installation admission")
        original_seed(connection, intent)
        raise primary

    def fail_close(self):
        state["native"] = self
        raise OSError("private synthetic native cleanup")

    def fail_merge(self, originals):
        state["originals"] = originals
        raise MemoryError("private synthetic retention allocation")

    monkeypatch.setattr(ownership_module, "seed_genesis_in_tx", seed_then_fail)
    monkeypatch.setattr(QualifiedSQLCipherConnection, "_close_sqlcipher_base", fail_close)
    monkeypatch.setattr(ownership_module._PositiveLease, "_merge_originals", fail_merge)
    try:
        with pytest.raises(RuntimeError) as caught:
            ownership_module.initialize_installed_ownership(issued_install.layout, KEY)
        assert caught.value is primary
        assert caught.value.__cause__ is cause
        retained = ownership_module._POSITIVE_QUARANTINE[before:]
        assert len(retained) == 1
        lease = retained[0]
        assert lease._pending_originals is state["originals"]
        terminal = lease._pending_originals[0]
        assert terminal.native is state["native"]
        assert not terminal.complete
        assert lease.quarantined
        assert issued_install.layout.database.exists()
        assert not (issued_install.layout.data / "ownership-continuity/ready.json").exists()
        assert "private synthetic" not in " ".join(getattr(primary, "__notes__", ()))
        with pytest.raises(PermissionError, match="ownership_busy"):
            fence_installation(issued_install.layout.database, "failed_install", uuid4())
    finally:
        monkeypatch.setattr(QualifiedSQLCipherConnection, "_close_sqlcipher_base", real_close)
        for lease in ownership_module._POSITIVE_QUARANTINE[before:]:
            originals = lease._pending_originals or lease._retained
            if originals:
                terminal = originals[0]
                terminal.close_once()
                assert terminal.complete
                engine = originals[1]
                if engine is not None:
                    engine.dispose()
            lease._context.__exit__(None, None, None)
            assert lease.quarantined
        if not ownership_module._POSITIVE_QUARANTINE[before:] and state["native"] is not None:
            state["native"].close()


def test_readback_retains_exact_native_with_base_primary_and_opaque_notes(
    issued_install, monkeypatch,
):
    _prepare(issued_install)
    assert _dispatch(issued_install).exit_code == 0
    primary = KeyboardInterrupt()
    cause = ValueError("synthetic original cause")
    primary.__cause__ = cause
    real_close = QualifiedSQLCipherConnection._close_sqlcipher_base
    before = len(ownership_module._POSITIVE_QUARANTINE)
    state = {"native": None}

    def fail_close(self):
        state["native"] = self
        raise OSError("private synthetic native close detail")

    def fail_body(*args):
        raise primary

    monkeypatch.setattr(QualifiedSQLCipherConnection, "_close_sqlcipher_base", fail_close)
    monkeypatch.setattr(ownership_module, "require_exact_genesis_in_tx", fail_body)
    try:
        with pytest.raises(KeyboardInterrupt) as caught:
            ownership_module.require_installed_ownership_ready(issued_install.layout, KEY)
        assert caught.value is primary
        assert caught.value.__cause__ is cause
        retained = ownership_module._POSITIVE_QUARANTINE[before:]
        assert len(retained) == 1
        lease = retained[0]
        assert lease._pending_native.native is state["native"]
        assert not lease._pending_native.complete
        assert lease.quarantined
        assert "private synthetic" not in " ".join(getattr(primary, "__notes__", ()))
        with pytest.raises(PermissionError, match="ownership_busy"):
            with OwnershipStore(issued_install.layout.database).locked():
                raise AssertionError("retained installation lease released")
    finally:
        monkeypatch.setattr(QualifiedSQLCipherConnection, "_close_sqlcipher_base", real_close)
        # Recover state independently of preceding assertions, on the owning thread.
        for lease in ownership_module._POSITIVE_QUARANTINE[before:]:
            terminal = lease._pending_native
            if terminal is not None:
                terminal.close_once()
                assert terminal.complete
            if lease._pending_engine is not None:
                lease._pending_engine.dispose()
            lease._context.__exit__(None, None, None)
            assert lease.quarantined
        if not ownership_module._POSITIVE_QUARANTINE[before:] and state["native"] is not None:
            state["native"].close()
@pytest.mark.parametrize("failure", [RuntimeError("prelaunch"), KeyboardInterrupt()])
def test_parent_without_reaped_ack_never_positive_reconciles(issued_install, monkeypatch, failure):
    _, _, intent = _prepare(issued_install)
    ops = lifecycle_module.ProductionLifecycleOps(issued_install.layout)
    ops._ownership_intent = intent

    def fail(*args, **kwargs):
        raise failure

    def forbidden(*args, **kwargs):
        raise AssertionError("unreaped child allowed positive reconciliation")

    monkeypatch.setattr(ops, "_run_candidate_tuntunctl", fail)
    monkeypatch.setattr(ownership_module, "reconcile_original_installation", forbidden)
    with pytest.raises(type(failure)) as caught:
        ops.initialize_sqlcipher()
    assert caught.value is failure
def test_parent_preserves_interruption_even_after_exact_reaped_ack(issued_install, monkeypatch):
    _, _, intent = _prepare(issued_install)
    ops = lifecycle_module.ProductionLifecycleOps(issued_install.layout)
    ops._ownership_intent = intent
    failure = KeyboardInterrupt()

    def reaped_then_interrupted(*argv, initialization, terminal_observer):
        original, database, invocation = initialization
        terminal_observer(lifecycle_module._acknowledge_initialization_terminal(
            argv, original, database, invocation,
        ))
        raise failure

    def forbidden(*args, **kwargs):
        raise AssertionError("interruption was swallowed by positive reconciliation")

    monkeypatch.setattr(ops, "_run_candidate_tuntunctl", reaped_then_interrupted)
    monkeypatch.setattr(ownership_module, "reconcile_original_installation", forbidden)
    with pytest.raises(KeyboardInterrupt) as caught:
        ops.initialize_sqlcipher()
    assert caught.value is failure

def test_terminal_scope_mismatch_consumes_exact_receipt(issued_install):
    _, _, intent = _prepare(issued_install)
    invocation = uuid4()
    argv = ("storage", "sqlcipher-init", "--path", str(issued_install.layout.database), "--json")
    terminal = lifecycle_module._acknowledge_initialization_terminal(
        argv, intent, issued_install.layout.database, invocation,
    )
    with pytest.raises(PermissionError, match="ownership_original_terminal_mismatch"):
        lifecycle_module._consume_initialization_terminal(
            terminal, intent, issued_install.layout.database, uuid4(),
        )
    with pytest.raises(PermissionError, match="ownership_original_terminal_required"):
        lifecycle_module._consume_initialization_terminal(
            terminal, intent, issued_install.layout.database, invocation,
        )


def test_unissued_terminal_never_allows_reconciliation(issued_install):
    _, _, intent = _prepare(issued_install)
    with pytest.raises(PermissionError, match="ownership_original_terminal_required"):
        ownership_module.reconcile_original_installation(
            issued_install.layout, KEY, intent, terminal=object(), invocation_id=uuid4(),
        )
    assert not issued_install.layout.database.exists()
```


- [ ] Add this helper class to `tests/integration/deploy/test_core_macos_lifecycle.py` after `FakeOps`. In exactly `test_clean_install_publishes_and_reopens_installed_authority_before_side_effects` and `test_clean_install_authority_bootstrap_uses_candidate_runtime_before_current_exists`, replace `ops = ProductionLifecycleOps(layout)` with `ops = _AuthorityOrderingOps(layout)`. Those existing tests exercise authority subprocess ordering with a legacy test-only preflight; they cannot become positive ownership evidence. Their descriptor/candidate/authority commands and assertions remain real. Do not replace ProductionLifecycleOps in the new connected suite or its failure-path tests.

```python
class _AuthorityOrderingOps(ProductionLifecycleOps):
    def prepare_installation_ownership(
        self, preflight: object, claim: object, record_id: UUID,
    ) -> None:
        assert type(preflight) is VerifiedBootstrapPreflight
        assert claim is None
        assert record_id.int != 0

    def initialize_sqlcipher(self) -> None:
        self._run_candidate_tuntunctl(
            "storage", "sqlcipher-init", "--path", str(self.layout.database), "--json",
        )
```


- [ ] In the first existing ordering test's `side_effect` tuple, insert `"ownership:prepare",` between `"keychain:init",` and `"sqlcipher:init",`. Add the exact additional assertion:

```python
assert completed.index("keychain:init") < completed.index("ownership:prepare")
assert completed.index("ownership:prepare") < completed.index("sqlcipher:init")
```


- [ ] ROOT runs the RED command after adding tests and before producer implementation; expected failure is missing producer module/function or absent callback keywords, not an installed-resource call. Once implemented, run the same command expecting all tests to pass:

```bash
.venv/bin/python -m pytest -q tests/integration/deploy/test_installation_ownership_lifecycle.py --tb=short
```

- [ ] ROOT runs the bounded compatibility gate after the focused suite passes:

```bash
.venv/bin/python -m pytest -q tests/integration/deploy/test_installation_ownership_lifecycle.py tests/integration/deploy/test_core_macos_lifecycle.py tests/integration/storage/test_installation_ownership.py tests/integration/storage/test_migrations.py tests/integration/storage/test_migration_native_terminal.py tests/unit/deploy/test_ownership_store.py --tb=short
```

- [ ] ROOT sorts imports and formats only the changed files using existing Ruff, then runs source lint/type checks using the existing environment and no installer:

```bash
.venv/bin/python -m ruff check --fix --select I apps/core/src/tuntun_core/deploy/installation_ownership.py apps/core/src/tuntun_core/deploy/ownership_store.py apps/core/src/tuntun_core/deploy/lifecycle.py apps/core/src/tuntun_core/cli/commands/storage_probe.py apps/core/src/tuntun_core/adapters/sqlcipher/migrations.py tests/integration/deploy/test_installation_ownership_lifecycle.py tests/integration/deploy/test_core_macos_lifecycle.py
.venv/bin/python -m ruff format apps/core/src/tuntun_core/deploy/installation_ownership.py apps/core/src/tuntun_core/deploy/ownership_store.py apps/core/src/tuntun_core/deploy/lifecycle.py apps/core/src/tuntun_core/cli/commands/storage_probe.py apps/core/src/tuntun_core/adapters/sqlcipher/migrations.py tests/integration/deploy/test_installation_ownership_lifecycle.py tests/integration/deploy/test_core_macos_lifecycle.py
.venv/bin/python -m ruff check apps/core/src/tuntun_core/deploy/installation_ownership.py apps/core/src/tuntun_core/deploy/ownership_store.py apps/core/src/tuntun_core/deploy/lifecycle.py apps/core/src/tuntun_core/cli/commands/storage_probe.py apps/core/src/tuntun_core/adapters/sqlcipher/migrations.py tests/integration/deploy/test_installation_ownership_lifecycle.py tests/integration/deploy/test_core_macos_lifecycle.py
.venv/bin/python -m mypy apps/core/src/tuntun_core/deploy/installation_ownership.py apps/core/src/tuntun_core/deploy/ownership_store.py apps/core/src/tuntun_core/deploy/lifecycle.py apps/core/src/tuntun_core/cli/commands/storage_probe.py apps/core/src/tuntun_core/adapters/sqlcipher/migrations.py
```

Expected: lint/type pass for these files. Format only changed files if required by existing Ruff; do not normalize unrelated code. Preserve the accepted native/canonical-credential source and their existing tests.

## Review and handoff checklist

- [ ] Main source path is actual Installer → exact consumed claim → mandatory prepare → production candidate command → registered storage init → fresh writer callback → terminal readback → signed ready → original parent receipt.
- [ ] An unsigned/missing/corrupt record, foreign database path, old local history, unissued/legacy preflight, new record reuse and deny-only fence cannot mint positive state.
- [ ] A pending migration/readback native cannot publish readiness, release the installation lease or allow failed-install database removal.
- [ ] Readback and migration retention preserve exact original objects, primary BaseException identity and cause, with opaque cleanup notes.
- [ ] Immediate install cleanup and actual install recovery resume revalidate permanent denial independently of journal-completed steps.
- [ ] Independent safe inverses continue when fencing fails; dependent inverses stay failed and the journal cannot report recovered.
- [ ] Upgrade/repair/restore/fresh-Mac/startup work remains explicit deferred scope; no absent restore helper import, owner authority expansion, installed acceptance or Phase 1 claim.
- [ ] Report the finite commands/root-owned evidence and changed paths; no commit or new permission round is required for this delegated source increment.

Source-only author self-review: selected producer and failed-install requirements are represented by complete bodies and actual-call-path tests. No genuine major policy choice was found. ROOT must review the complete brief and separately establish prerequisite acceptance before runtime execution.
