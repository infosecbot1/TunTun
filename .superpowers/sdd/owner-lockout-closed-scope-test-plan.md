# Owner Lockout Closed-Scope Test Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans only on ROOT's explicit dispatch. This is source-only test design, not permission to run native tests or apply connected production.

**Goal:** Supply the existing Task 3 signed-source/closed-enrollment scope failure row with genuine composed-consumer tests and exact original-release evidence.

**Architecture:** Reuse the main fixture's actual signed installation, closed enrollment, authenticated pending run and real factory. Eleven hostile-source/current-owner cases call the real internal finish entrypoint; three small composition negatives and one positive control test factory identity, actual SQL target and exact-original binding. No verification result, context, terminal flag or SQL row is substituted for authority.

**Tech Stack:** Existing pytest, cryptography, temporary SQLCipher and the accepted shared custody helpers; no new dependency.

## Global constraints and finite scope

- Parent plan: `docs/superpowers/plans/2026-09-24-owner-lockout-transaction.md`, SHA-256 `a7e728f05258bc6acd72e1dfbde9088e5c4732a5cf3aca70c87b91980f85c5da`. Normative finite row: line 805. Concrete signed reader: 559–584; closed SQL projection: 2773–2795; authority/lease: 2824–2923; real writer: 4127–4174; fixture: 4935–5127.
- Inventory-author agreement: retain wrong factory/actual DB target, missing ready/malformed signed records, home/target/closure/current-owner mismatch and restore/rollback/inconsistent fences. Signed-ready epoch and signed source-policy cases make ROOT's expressly requested epoch/source mismatches concrete; they do not introduce new policy variants.
- Fifteen collected cases: eleven finish negatives, one positive scope control, wrong target, wrong factory and wrong original. The other author owns terminal withholding/readback and commit-before-effect. Do not duplicate those cases or the separately accepted 53 finish-proof cases.
- Mandatory shared plan `4854c23dd7a330d90b5ecdb72e4d11c29053003828aa7306dbf2dd49063f0e45`, accepted by review `0cc934e4917258a9642a066569859062dcf4b0117b79485f088dba6d53c317e1`; actual staged `tests/fixtures/owner_lockout_custody.py` SHA-256 `32856b6a5bceec4db59adc9c01b7f8cea1ebbfc7f67a53882b4e7dc5bf8f55f8`. Consume it without duplicating native cleanup logic.
- Compose the main `tests/owner_lockout_support.py` with that custody amendment and canonical appendix's `_canonical_await` / `_canonical_sql`. Custody registers before `_prepare`, `_dispatch`, engine or factory allocation. Every raw fixture seed/observer uses its guarded scope. These are prerequisites, not optional conventional fixture cleanup.
- No production edits are specified here. Coherent 0026, records/repository/facade, closed-scope authority and internal committer must be staged under their own acceptance. Their absence is an import/prerequisite failure, not behavioral RED. ROOT alone owns source application and runtime.
- Use only the isolated `issued_install` synthetic target/signing key already supplied by the actual installation fixture. No Keychain/native-auth prompt, installed target/settings, clock mutation, provider, network, Git, package or dependency operation. The fixture's synthetic pending candidate remains internal test evidence, not Task 4 reservation/attestation production or replacement qualification.
- The signed-file attacks below deliberately rewrite private temporary fixture records after genuine production. They neither change SQL's immutable installation record nor disable a trigger. Re-signing uses the genuine fixture signer and real `sign_record`; only the malformed-signature case intentionally makes signature/payload disagree. A canonical fence is not represented as a signed authority object: actual `OwnershipFence` has no signature, and is checked against signed intent plus closed SQL.

## Task 1: Stage one complete finite module

**Create:** `tests/integration/storage/test_owner_lockout_closed_scope.py` only. No support API addition is required; the composed shared fixture already retains `custody["install"]`.

**Interfaces consumed:** `ClosedEnrollmentAuthority(layout, factory, execution_provenance="offline_fixture")`, `acquire`, `require_uow_factory`, actual lease `bind_original` / `require_scope_in_uow`; `read_closed_enrollment_records_locked(store, context)`; actual `closed_owner_projection_in_tx`; `case.committer.finish`; existing worker/SQL and custody helpers. Produces no production interface.

- [ ] Add this complete module. Importing both fixture names is intentional pytest fixture exposure, recorded in `__all__`.

```python
from __future__ import annotations

import base64
from contextlib import asynccontextmanager
from uuid import UUID

import pytest
from cryptography.exceptions import InvalidSignature
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.adapters.sqlcipher.owner_lockout_repositories import (
    closed_owner_projection_in_tx,
)
from tuntun_core.deploy.installation_ownership import installed_ownership_context
from tuntun_core.deploy.owner_lockout_scope import (
    ClosedEnrollmentAuthority,
    _ClosedEnrollmentLease,
    read_closed_enrollment_records_locked,
)
from tuntun_core.deploy.ownership_store import (
    INTENT_DOMAIN,
    READY_DOMAIN,
    OwnershipStore,
    sign_record,
    verify_record,
)
from tuntun_core.services.identity.installation_ownership import (
    OwnershipReady,
    SignedOwnershipRecord,
)

from tests.fixtures.owner_lockout_custody import (
    close_owner_custody,
    close_owner_original,
    new_owner_custody,
    observe_owner_engine,
    owner_cleanup_note,
    owner_custody_for,
    owner_original,
    require_owner_observation,
)
from tests.integration.deploy.test_installation_ownership_lifecycle import KEY
from tests.owner_lockout_support import (
    _canonical_await,
    _canonical_sql,
    issued_install,
    lockout_case,
)

__all__ = ["issued_install", "lockout_case"]


def _different_digest(value):
    return ("0" if value[0] != "0" else "1") + value[1:]


def _different_id(value):
    candidate = str(UUID(int=901))
    return str(UUID(int=902)) if value == candidate else candidate


def _validated(record, **changes):
    return type(record).model_validate({**record.model_dump(), **changes}, strict=True)


def _installation(case):
    custody = owner_custody_for(case.factory)
    require_owner_observation(custody)
    issued = custody["install"]
    assert issued is not None
    return custody, issued


def _authority(case):
    _, issued = _installation(case)
    return ClosedEnrollmentAuthority(
        issued.layout, case.factory, execution_provenance="offline_fixture",
    )


def _released_rollback(original):
    outcome = original.transaction_outcome
    assert outcome is not None and outcome.state == "rolled_back"
    assert outcome.exit_complete and original.terminal_release_complete


@asynccontextmanager
async def _leased_original(case, lease):
    custody = owner_custody_for(case.factory)
    start = len(custody["originals"])
    try:
        async with owner_original(case.factory) as original:
            lease.bind_original(original)
            yield original
    except BaseException as primary:
        # The shared context alone performs actual same-task native cleanup.
        # If it cannot prove release (including entry failure before yield),
        # retain this *actual* ownership lease as well as its native originals.
        pending = tuple(
            original for original, _ in custody["originals"][start:]
            if not original.terminal_release_complete
        )
        if pending:
            try:
                lease.retain_unreleased(pending)
            except BaseException as cleanup:
                owner_cleanup_note(
                    primary, f"closed_scope_lease_retention_secondary:{type(cleanup).__name__}",
                )
        raise


async def _positive_scope(case):
    custody, _ = _installation(case)
    authority = _authority(case)
    authority.require_uow_factory(case.factory)
    with authority.acquire() as lease:
        # Shared context preserves any body primary and releases the actual
        # original before the outer ownership lease can release its lock.
        async with _leased_original(case, lease) as original:
            await lease.require_scope_in_uow(original, case.run.scope)
            await original.owner_lockout.require_current_scope_in_uow(
                case.run, committed=False,
            )
            await original.rollback()
        _released_rollback(original)
    require_owner_observation(custody)


def _alter_signed_fixture(case, variant):
    custody, issued = _installation(case)
    context = installed_ownership_context(issued.layout)
    ownership = OwnershipStore(issued.layout.database)
    with ownership.locked() as store:
        intent, fence = read_closed_enrollment_records_locked(store, context)
        raw_ready = store.read("ready.json")
        assert raw_ready is not None
        ready = OwnershipReady.model_validate_json(
            verify_record(raw_ready, READY_DOMAIN, context.public_der),
        )
        updates = {}
        if variant == "missing_ready":
            # Recoverable move of this isolated test file, not broad deletion.
            saved = ownership.root / "withheld-ready.fixture"
            assert not saved.exists()
            (ownership.root / "ready.json").rename(saved)
        elif variant == "malformed_signed_record":
            # A real valid DER signature over a different payload: JSON and
            # envelope remain canonical, so genuine cryptographic rejection
            # cannot be masked by an earlier shape/parser error.
            signed = SignedOwnershipRecord.model_validate_json(
                sign_record(intent.canonical() + b" ", INTENT_DOMAIN, context.signer),
            )
            updates["intent.json"] = _validated(
                signed, payload_b64=base64.b64encode(intent.canonical()).decode("ascii"),
            ).canonical()
        elif variant in {"home", "target", "source"}:
            field = {
                "home": "home_sha256",
                "target": "target_id",
                "source": "source_policy_sha256",
            }[variant]
            value = getattr(intent, field)
            replacement = (
                ("target:fixture_other" if value != "target:fixture_other"
                 else "target:fixture_another")
                if variant == "target" else _different_digest(value)
            )
            changed = _validated(intent, **{field: replacement})
            changed_ready = _validated(ready, intent_sha256=changed.digest())
            updates["intent.json"] = sign_record(
                changed.canonical(), INTENT_DOMAIN, context.signer,
            )
            updates["ready.json"] = sign_record(
                changed_ready.canonical(), READY_DOMAIN, context.signer,
            )
            assert verify_record(
                updates["intent.json"], INTENT_DOMAIN, context.public_der,
            ) == changed.canonical()
            assert verify_record(
                updates["ready.json"], READY_DOMAIN, context.public_der,
            ) == changed_ready.canonical()
        elif variant == "ready_epoch":
            changed = _validated(
                ready, installation_epoch=_different_id(ready.installation_epoch),
            )
            updates["ready.json"] = sign_record(
                changed.canonical(), READY_DOMAIN, context.signer,
            )
            assert verify_record(
                updates["ready.json"], READY_DOMAIN, context.public_der,
            ) == changed.canonical()
        elif variant == "closure":
            updates["closed.json"] = _validated(
                fence, first_operation_id=_different_id(fence.first_operation_id),
            ).canonical()
        elif variant in {"restore", "rollback", "inconsistent"}:
            updates["closed.json"] = _validated(fence, reason=variant).canonical()
        else:
            raise AssertionError(variant)
        for name, raw in updates.items():
            # Existing owner-only files; retain mode/inode and the real lock.
            path = ownership.root / name
            assert path.is_file()
            assert path.write_bytes(raw) == len(raw)
            assert store.read(name) == raw
    require_owner_observation(custody)


async def _change_current_owner_generation(case):
    scope = case.run.scope

    def change(tx):
        changed = tx.exec_driver_sql(
            "UPDATE current_owner_authority SET owner_generation=owner_generation+1 "
            "WHERE household_id=? AND subject_id=? AND owner_generation=?",
            (scope.household_id, scope.owner_subject_id, scope.owner_generation),
        ).rowcount
        assert changed == 1
        assert tx.exec_driver_sql(
            "SELECT owner_generation FROM current_owner_authority WHERE household_id=?",
            (scope.household_id,),
        ).scalar_one() == scope.owner_generation + 1

    await _canonical_sql(case.factory, change, commit=True)


_SCOPE_FAILURES = [
    ("missing_ready", PermissionError, "owner_lockout_installation_records_required"),
    ("malformed_signed_record", InvalidSignature, None),
    ("home", PermissionError, "ownership_scope_mismatch"),
    ("target", PermissionError, "ownership_scope_mismatch"),
    ("ready_epoch", PermissionError, "ownership_ready_invalid"),
    ("source", PermissionError, "owner_lockout_closed_scope_mismatch"),
    ("closure", PermissionError, "owner_lockout_closed_scope_mismatch"),
    ("current_owner", PermissionError, "owner_lockout_complete_scope_mismatch"),
    ("restore", PermissionError, "owner_lockout_intact_installation_required"),
    ("rollback", PermissionError, "owner_lockout_intact_installation_required"),
    ("inconsistent", PermissionError, "owner_lockout_intact_installation_required"),
]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("variant", "error_type", "message"), _SCOPE_FAILURES,
    ids=[item[0] for item in _SCOPE_FAILURES],
)
async def test_closed_scope_finish_denies_changed_authority(
    lockout_case, monkeypatch, variant, error_type, message,
):
    case = lockout_case
    custody, _ = _installation(case)
    # Before each attack, prove this same genuine installation/run passes the
    # complete new reader, same-original SQL target/projection and epoch check.
    await _canonical_await(case.factory, _positive_scope(case))
    if variant == "current_owner":
        await _canonical_await(case.factory, _change_current_owner_generation(case))
    else:
        _alter_signed_fixture(case, variant)
    before = await _canonical_await(case.factory, case.snapshot())
    counts = (case.factor_validation_calls, case.replacement_insert_calls)
    assert counts == (0, 0)
    start = len(custody["originals"])
    observed = []
    require_scope = _ClosedEnrollmentLease.require_scope_in_uow

    async def observe_scope(lease, original, expected):
        assert expected == case.run.scope
        try:
            return await require_scope(lease, original, expected)
        except BaseException as error:
            observed.append((lease, original, error))
            raise

    monkeypatch.setattr(_ClosedEnrollmentLease, "require_scope_in_uow", observe_scope)
    with pytest.raises(error_type) as caught:
        await _canonical_await(
            case.factory, case.committer.finish(case.run_id, case.proof),
        )
    assert type(caught.value) is error_type
    if message is not None:
        assert str(caught.value) == message
    allocated = custody["originals"][start:]
    assert len(allocated) == 1  # No readback/retry original before any effect.
    original, worker = allocated[0]
    assert worker is not None and worker.done()
    assert len(observed) == 1
    lease, checked_original, primary = observed[0]
    assert checked_original is original and primary is caught.value
    assert lease._original is original and not lease.quarantined
    _released_rollback(original)
    require_owner_observation(custody)
    assert (case.factor_validation_calls, case.replacement_insert_calls) == counts
    assert await _canonical_await(case.factory, case.snapshot()) == before


@pytest.mark.asyncio
async def test_closed_scope_accepts_real_enrolled_same_original(lockout_case):
    case = lockout_case
    before = await _canonical_await(case.factory, case.snapshot())
    await _canonical_await(case.factory, _positive_scope(case))
    assert (case.factor_validation_calls, case.replacement_insert_calls) == (0, 0)
    assert await _canonical_await(case.factory, case.snapshot()) == before


@pytest.mark.asyncio
async def test_closed_scope_projection_rejects_actual_database_mismatch(lockout_case):
    case = lockout_case
    custody, issued = _installation(case)
    before = await _canonical_await(case.factory, case.snapshot())
    context = installed_ownership_context(issued.layout)

    async def exercise():
        with _authority(case).acquire() as lease:
            async with _leased_original(case, lease) as original:
                await lease.require_scope_in_uow(original, case.run.scope)
                intent, fence = read_closed_enrollment_records_locked(lease._store, context)
                wrong = issued.layout.database.with_name("not-this-original.db")
                assert wrong != issued.layout.database and not wrong.exists()
                with pytest.raises(PermissionError) as caught:
                    await original.run_sync(lambda tx: closed_owner_projection_in_tx(
                        tx, database=wrong, intent_json=intent.canonical(),
                        intent_digest=intent.digest(), closure_id=fence.first_operation_id,
                        expected=case.run.scope,
                    ))
                assert str(caught.value) == "restore_projection_database_mismatch"
                assert not wrong.exists()
                await original.rollback()
            _released_rollback(original)
        require_owner_observation(custody)

    await _canonical_await(case.factory, exercise())
    assert await _canonical_await(case.factory, case.snapshot()) == before


@pytest.mark.asyncio
async def test_closed_scope_rejects_other_genuine_factory(lockout_case, tmp_path):
    case = lockout_case
    custody, _ = _installation(case)
    authority = _authority(case)
    authority.require_uow_factory(case.factory)
    directory = tmp_path / "unused-scope-factory"
    directory.mkdir(mode=0o700)
    path = directory.resolve() / "unused.db"
    other_custody = new_owner_custody(path)
    primary = None
    try:
        engine = create_sqlcipher_engine(path, KEY)
        observe_owner_engine(other_custody, engine)
        other = AsyncUnitOfWorkFactory(engine)
        assert other is not case.factory
        with pytest.raises(TypeError) as caught:
            authority.require_uow_factory(other)
        assert type(caught.value) is TypeError
        assert str(caught.value) == "owner_lockout_scope_factory_mismatch"
        assert other_custody["originals"] == []
        assert other_custody["native_connections"] == []
        assert not path.exists()  # Identity-only check does not open a database.
    except BaseException as error:
        primary = error
        raise
    finally:
        await close_owner_custody(other_custody, primary)
    require_owner_observation(custody)


@pytest.mark.asyncio
async def test_closed_scope_rejects_unbound_genuine_original(lockout_case):
    case = lockout_case
    custody, _ = _installation(case)
    before = await _canonical_await(case.factory, case.snapshot())

    async def exercise():
        with _authority(case).acquire() as lease:
            async with _leased_original(case, lease) as original:
                await lease.require_scope_in_uow(original, case.run.scope)
                other = case.factory()  # Real allocation; deliberately never entered.
                primary = None
                try:
                    with pytest.raises(PermissionError) as caught:
                        await lease.require_scope_in_uow(other, case.run.scope)
                    assert str(caught.value) == "owner_lockout_original_scope_required"
                    assert lease._original is original
                    assert other.transaction_outcome is None
                except BaseException as error:
                    primary = error
                    raise
                finally:
                    await close_owner_original(case.factory, other, primary)
                assert other.terminal_release_complete
                assert other.transaction_outcome is None  # Never invent a transaction.
                await original.rollback()
            _released_rollback(original)
        require_owner_observation(custody)

    await _canonical_await(case.factory, exercise())
    assert await _canonical_await(case.factory, case.snapshot()) == before
```

The eleven finish failures allow the real committer to retain and propagate its
actual scope exception. The passive forwarding observer checks that cleanup did
not replace that same primary object. The whole-database comparison begins after
the intentional current-owner generation change, so it requires no finish effect
without falsely requiring the deliberate hostile setup itself to disappear.
Files are left in their deliberately hostile state for this isolated fixture;
no restore/re-sign/reconcile occurs after rejection, and no second test shares
that installation. The fixture's shared finalizer alone owns native/DB cleanup.

The wrong-target test calls the new closed projection with a different requested
path on a proven genuine original. It is specifically a SQL adapter-composition
test, not a claim that an alternate installation was authenticated. It never
patches the target guard, changes a layout's path, opens another database or
returns fabricated SQL rows. The wrong-factory case allocates a real second
factory on its own pre-registered custody but intentionally never opens it;
no extra database migration or second installation producer is needed.

## Task 2: Finite RED/GREEN and handoff

- [ ] ROOT independently reviews the module and the composed prerequisite fixture.
- [ ] Stage the module before the corresponding implementation. Record missing
  imports/schema as prerequisite RED only. For meaningful behavior, run against
  the coherent composition at the appropriate TDD checkpoint; do not remove
  checks or mutate terminal flags to manufacture GREEN.
- [ ] ROOT runs exactly this 15-case module in its existing qualified environment:

```text
TMPDIR=/private/tmp .venv/bin/pytest -p no:cacheprovider -q tests/integration/storage/test_owner_lockout_closed_scope.py
```

Use the established outer 180-second process bound and retain process/original
custody on timeout. `_canonical_await` supplies the existing cooperative worker
bound; it is not represented as a preemptive native-operation kill switch.

- [ ] Classify the five selectors explicitly: eleven parametrized real-finish
  negatives; one genuine positive scope/epoch read; one actual-original SQL
  target negative; one no-open genuine-factory identity negative; one actual
  allocation/exact-original negative. All actual entered originals must prove
  real rollback, full exit and terminal release before postcondition SQL or
  cleanup. The never-entered second original has no transaction outcome and
  must prove actual release, not a fabricated rolled-back record.
- [ ] ROOT performs finite source quality checks and independent actual-source
  review, then records hashes and terminal results. No runtime result is claimed
  by this source-only plan, no full Tasks 1–3 acceptance follows from these 15
  tests alone, and no public recovery route or Task 4 producer is released.

## Source review notes

Actual `require_intent_binding` checks target key/account/home; its source-policy
comparison is not a current external approval refresh. Therefore the source
case supplies a genuinely signed, internally ready-consistent different policy
and requires rejection against the exact immutable closed SQL intent. It does
not claim an unimplemented release-policy rule. The ready-epoch case keeps the
same genuine intent and signs a different ready epoch, reaching the concrete
`ownership_ready_invalid` check. Home/target are re-signed and ready-consistent,
so invalid signatures cannot mask their binding checks. Restore/rollback/
inconsistent are actual canonical non-enrolled fence reasons, not fake restore
reconciliation flags. Terminal/quarantine fault coverage remains the separate
author's assigned appendix, not an omitted new expansion of this scope row.
