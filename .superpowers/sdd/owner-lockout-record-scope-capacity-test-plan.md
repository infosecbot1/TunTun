# Owner Lockout Record, Scope and Capacity Test Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans only after ROOT dispatch. This appendix is source-only; ROOT alone applies code and runs finite gates.

**Goal:** Close the already-required strict authenticated row/linkage and SQL-linked capacity/version rejection tests, without expanding recovery policy or pretending to implement the public reservation producer.

**Architecture:** Pure tests authenticate complete synthetic row projections with the existing commitment implementation, then distinguish MAC rejection from reauthenticated cross-row rejection. Native tests use the main installation fixture's genuine factory/originals, SQL-linked snapshot selector and final writer. The shared custody appendix remains mandatory; no connection, engine, task or outcome substitute is introduced.

**Tech Stack:** Existing pytest, Pydantic, cryptography, commitment services and SQLCipher; no new dependency.

## Global constraints and source checkpoints

- Main plan: `docs/superpowers/plans/2026-09-24-owner-lockout-transaction.md`, SHA-256 `a7e728f05258bc6acd72e1dfbde9088e5c4732a5cf3aca70c87b91980f85c5da`. Its lines 2248–2430 are the existing strict model tests, not a separate artifact/hash. Preserve them.
- Binding requirements: main finite matrix at 803–807, selectors/overflow-before-updates at 634–640, strict loaders at 1915–1954 and 2530–2641, actual SQL load/snapshot/selection at 3448–3630, final writer at 4037–4074, fixture at 4935–5127.
- Mandatory reviewed custody prerequisite: `.superpowers/sdd/owner-lockout-fixture-custody-plan.md` checkpoint `4854c23dd7a330d90b5ecdb72e4d11c29053003828aa7306dbf2dd49063f0e45`, source-plan accepted by review `.superpowers/sdd/owner-lockout-fixture-custody-successor-review.md` SHA-256 `0cc934e4917258a9642a066569859062dcf4b0117b79485f088dba6d53c317e1` and ROOT. Consume its `owner_original`, `_canonical_sql`, `owner_custody_for`, `require_owner_observation` and actual-original release checks; do not duplicate cleanup. This source acceptance is not staged-code or runtime acceptance. Canonical appendix supplies `_canonical_await` and its bounded worker settlement.
- Current production contains the separately accepted finish-proof module, but **not** the proposed record/repository/committer modules. Preserve its 53 cases and source unchanged. These tests target the concrete proposed interfaces, not imaginary existing production.
- Coherent 0026 schema plus main records/repository/facade/writer and fixture are prerequisites for native cases. Missing prerequisites are not a behavioral RED. Test-only staging never releases held connected production.
- No native tests, imports, Python, Git, source edits, installs or network by this author. The only authored file is this Markdown.
- Synthetic pure rows and bulk SQL credentials are deliberately test data, not authentic attestation, factor production, session authority, qualification, or Task 4 reservation success. SQL immutable triggers stay installed; reader tampering occurs in detached mappings, not by disabling those triggers.

## Task 1: Preserve the existing model cases without copying obsolete proof cases

**Future target:** `tests/unit/auth/test_owner_lockout_records.py`, staging only the complete strict-record/capacity block from main lines 2248–2430. Do not copy the earlier obsolete six proof cases into this file: proof acceptance already lives separately.

- [ ] Add the imports below to that staged strict-model file (deduplicate its existing imports). They close its former dependency on the old `_finish_proof_case` helper without modifying the accepted proof module:

```python
import base64
from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_core.services.auth.owner_lockout_proof import OwnerLockoutProofScope
```

- [ ] Insert this complete data-only helper before `_strict_reservation`:

```python
def _record_proof_scope():
    numbers = ec.derive_private_key(73, ec.SECP256R1()).public_key().public_numbers()
    def coordinate(value):
        return base64.urlsafe_b64encode(value.to_bytes(32, "big")).rstrip(b"=").decode()
    public = canonical_mapping_bytes({
        "crv": "P-256", "kty": "EC", "x": coordinate(numbers.x), "y": coordinate(numbers.y),
    })
    return OwnerLockoutProofScope(UUID(int=37), bytes(range(32)), public)
```

- [ ] Replace only `_strict_reservation`'s `proof_scope, _, now = _finish_proof_case()` statement with:

```python
    proof_scope = _record_proof_scope()
    now = datetime(2026, 9, 24, tzinfo=UTC)
```

The rest of `_strict_scope`, `_strict_reservation`, `_strict_candidate`, `_strict_replacement`, `_capacity_snapshot` and all ten existing collected strict-model cases remain as supplied by the main plan. This is fixture-data preparation, not another proof-verifier test suite.

## Task 2: Complete pure authenticated row/linkage cases

**Create:** `tests/unit/auth/test_owner_lockout_record_links.py` with the following complete module. It imports only the main pure strict-model helpers and real neutral commitment implementation; it does not construct a UoW or import the native fixture.

```python
from __future__ import annotations

import json
from types import SimpleNamespace
from uuid import UUID

import pytest
from pydantic import ValidationError
from tuntun_contracts.actions import ActionBinding
from tuntun_contracts.base import canonical_bytes, canonical_mapping_bytes
from tuntun_core.services.auth.owner_lockout_records import (
    OwnerLockoutFactorEvidenceV1, OwnerLockoutRecordAuthenticator,
    OwnerLockoutReplacementEvidenceV1, OwnerLockoutRun, RetirementCounts,
    RetirementIntent, RetirementMember, RetirementReceipt, RetirementSnapshot,
    parse_receipt_columns, parse_run_columns, parse_snapshot_columns, run_columns,
)
from tuntun_core.services.identity.runtime import PrivateCommitmentService, Task1IdentityKeyMaterial
from tests.unit.auth.test_owner_lockout_records import _strict_candidate, _strict_reservation


def _id(value):
    return str(UUID(int=value))


def _validated(record, **changes):
    return type(record).model_validate({**record.model_dump(), **changes}, strict=True)


def _seal(auth, kind, values):
    result = {key: value for key, value in values.items()
              if key not in {"integrity_key_id", "integrity_hmac"}}
    result["integrity_key_id"], result["integrity_hmac"] = auth.seal(
        f"auth.owner-lockout.{kind}.v1", result,
    )
    return result


def _member(kind, number, *, after=False):
    version = 2 if after else 1
    states = {
        "webauthn_credentials": "retired" if after else "live",
        "webauthn_challenges": "consumed" if after else "open",
        "authentication_challenges": "verified",
        "authentication_grants": "retired" if after else "live",
        "local_presence_receipts": "consumed",
    }
    return RetirementMember(
        kind=kind, locator=_id(number),
        authority_version=version if kind == "webauthn_credentials" else None,
        projection_commitment=("d" if after else "a") * 64,
        immutable_projection_commitment="b" * 64, lifecycle=states[kind],
    )


def _case():
    auth = OwnerLockoutRecordAuthenticator(PrivateCommitmentService(
        Task1IdentityKeyMaterial(bytes(range(32)), "record-links-test-key"),
    ))
    reservation = _strict_reservation()
    # Recover the exact neutral scope through a valid reserved aggregate.
    reserved = OwnerLockoutRun(
        reservation=reservation, candidate=None, binding=None, factors=None, replacement=None,
        state="reserved", revision=1, updated_at=reservation.created_at,
        closed_at=None, close_reason=None,
    )
    snapshot = RetirementSnapshot(
        schema_version="tuntun.owner-lockout.retirement-snapshot.v1",
        run_id=reservation.run_id, scope=reserved.scope, recovery_generation=1,
        members=(_member("webauthn_credentials", 500),),
        preserved_owner_state_commitment="c" * 64,
    )
    reservation = _validated(reservation, retirement_intent=RetirementIntent(
        snapshot_run_id=snapshot.run_id,
        snapshot_commitment=auth.commitment("auth.owner-lockout.retirement-snapshot.v1", snapshot.canonical()),
        counts=RetirementCounts.from_members(snapshot.members),
    ))
    candidate = _validated(_strict_candidate(), reservation_commitment=auth.commitment(
        "auth.owner-lockout.reservation.v1", reservation.canonical(),
    ))
    from tuntun_core.services.auth.owner_lockout_records import replacement_parameters
    binding = ActionBinding(
        household_id=UUID(reservation.household_id), subject_id=UUID(reservation.owner_subject_id),
        proposal_id=UUID(int=501), turn_id=UUID(int=502), session_id=UUID(int=503),
        idempotency_key=UUID(reservation.idempotency_key), action_name="credential.owner_lockout.replace",
        resource_type="credential", resource_id=UUID(reservation.reserved_credential_id),
        parameter_commitment=auth.parameter_commitment(replacement_parameters(reservation, candidate)),
        policy_version="phase1-v1",
    )
    binding_hash = auth.commitment("auth.owner-lockout.binding.v1", canonical_bytes(binding))
    factors = OwnerLockoutFactorEvidenceV1(
        schema_version="tuntun.owner-lockout.factors.v1", run_id=reservation.run_id,
        binding_commitment=binding_hash, pin_grant_id=_id(510), pin_credential_id=_id(511),
        pin_credential_version=1, presence_receipt_id=_id(512),
        recovery_code_credential_id=_id(513), recovery_code_credential_version=1,
        recovery_challenge_id=_id(514), recovery_grant_id=_id(515),
        code_consumed_audit_event_id=_id(516), grant_issued_audit_event_id=_id(517),
        consumed_at=reservation.created_at, recovery_grant_expires_at=reservation.expires_at,
    )
    owned_numbers = (
        ("webauthn_challenges", UUID(reservation.registration_challenge_id).int),
        ("authentication_challenges", 509), ("authentication_grants", 510),
        ("local_presence_receipts", 512), ("authentication_challenges", 514),
        ("authentication_grants", 515),
    )
    owned = frozenset((kind, _id(number)) for kind, number in owned_numbers)
    all_numbers = (("webauthn_credentials", 500), *owned_numbers)
    before = tuple(sorted((_member(k, n) for k, n in all_numbers), key=lambda m: (m.kind, m.locator)))
    after = tuple(sorted((_member(k, n, after=True) for k, n in all_numbers), key=lambda m: (m.kind, m.locator)))
    receipt = RetirementReceipt(
        schema_version="tuntun.owner-lockout.retirement-receipt.v1", receipt_id=_id(520),
        run_id=reservation.run_id, snapshot_commitment=reservation.retirement_intent.snapshot_commitment,
        recovery_generation_before=1, recovery_generation_after=2, retired_at=reservation.created_at,
        before=before, after=after, consumed_recovery_grant_id=factors.recovery_grant_id,
        consumed_recovery_challenge_id=reservation.registration_challenge_id,
        preserved_owner_state_commitment=snapshot.preserved_owner_state_commitment,
    )
    replacement = OwnerLockoutReplacementEvidenceV1(
        schema_version="tuntun.owner-lockout.replacement.v1", run_id=reservation.run_id,
        binding_commitment=binding_hash, replacement_credential_id=reservation.reserved_credential_id,
        replacement_credential_id_sha256=candidate.credential_id_sha256,
        replacement_public_key_sha256=candidate.public_key_sha256, replacement_credential_version=1,
        recovery_generation_after=2, retirement_receipt_id=receipt.receipt_id,
        retirement_receipt_commitment=auth.commitment("auth.owner-lockout.retirement-receipt.v1", receipt.canonical()),
        replacement_audit_event_id=_id(521), enrollment_closure_id=reservation.enrollment_closure_id,
        committed_at=reservation.created_at,
    )
    run = OwnerLockoutRun(
        reservation=reservation, candidate=candidate, binding=binding, factors=factors,
        replacement=replacement, state="replacement_committed", revision=4,
        updated_at=reservation.created_at, closed_at=None, close_reason=None,
    )
    return SimpleNamespace(auth=auth, run=run, snapshot=snapshot, receipt=receipt, owned=owned)


def _row(case, kind):
    if kind == "run":
        values = run_columns(case.run)
    elif kind == "retirement-snapshot":
        values = {"run_id": case.snapshot.run_id, "members_json": case.snapshot.canonical(),
                  "member_count": len(case.snapshot.members)}
    else:
        assert kind == "retirement-receipt"
        values = {"id": case.receipt.receipt_id, "run_id": case.receipt.run_id,
                  "retired_at": case.receipt.retired_at, "receipt_json": case.receipt.canonical()}
    return _seal(case.auth, kind, values)


def _read(case, kind, row):
    if kind == "run":
        return parse_run_columns(row, case.auth)
    if kind == "retirement-snapshot":
        return parse_snapshot_columns(row, case.run, case.auth)
    assert kind == "retirement-receipt"
    return parse_receipt_columns(row, case.run, case.snapshot, case.auth,
                                 allowed_run_owned_locators=case.owned)


def _positive(case):
    assert _read(case, "run", _row(case, "run")) == case.run
    assert _read(case, "retirement-snapshot", _row(case, "retirement-snapshot")) == case.snapshot
    assert _read(case, "retirement-receipt", _row(case, "retirement-receipt")) == case.receipt


def test_authenticated_rows_accept_exact_linked_projection():
    _positive(_case())


@pytest.mark.parametrize("kind", ["run", "retirement-snapshot", "retirement-receipt"])
@pytest.mark.parametrize("damage", ["mac", "key", "projection"])
def test_authenticated_row_rejects_mac_key_and_resealed_projection(kind, damage):
    case = _case()
    _positive(case)
    row = _row(case, kind)
    expected = "owner_lockout_record_authentication_failed"
    if damage == "mac":
        row["integrity_hmac"] = bytes([row["integrity_hmac"][0] ^ 1]) + row["integrity_hmac"][1:]
    elif damage == "key":
        row["integrity_key_id"] = "different-test-key"
    else:
        column = {"run": "household_id", "retirement-snapshot": "member_count",
                  "retirement-receipt": "id"}[kind]
        row[column] = 2 if column == "member_count" else _id(999)
        row = _seal(case.auth, kind, row)
        case.auth.require(f"auth.owner-lockout.{kind}.v1", row)
        expected = "owner_lockout_run_projection_mismatch" if kind == "run" else "owner_lockout_evidence_projection_mismatch"
    with pytest.raises(PermissionError, match=f"^{expected}$"):
        _read(case, kind, row)


@pytest.mark.parametrize("damage", ["candidate", "binding", "revision", "expiry", "noncanonical"])
def test_resealed_run_still_requires_strict_phase_links(damage):
    case = _case()
    _positive(case)
    row = _row(case, "run")
    if damage == "candidate":
        payload = json.loads(row["candidate_json"])
        payload["run_id"] = _id(999)
        row["candidate_json"] = canonical_mapping_bytes(payload)
        expected = "owner_lockout_candidate_link_mismatch"
    elif damage == "binding":
        payload = json.loads(row["binding_json"])
        payload["resource_id"] = _id(999)
        row["binding_json"] = canonical_mapping_bytes(payload)
        expected = "owner_lockout_binding_link_mismatch"
    elif damage == "revision":
        row["revision"] = 5
        expected = "owner_lockout_state_revision_invalid"
    elif damage == "expiry":
        payload = json.loads(row["reservation_json"])
        payload["expires_at"] = "2026-09-24T00:01:00.000000Z"
        row["reservation_json"] = canonical_mapping_bytes(payload)
        row["expires_at"] = payload["expires_at"]
        candidate = json.loads(row["candidate_json"])
        candidate["reservation_commitment"] = case.auth.commitment(
            "auth.owner-lockout.reservation.v1", row["reservation_json"],
        )
        row["candidate_json"] = canonical_mapping_bytes(candidate)
        assert json.loads(row["candidate_json"])["reservation_commitment"] == case.auth.commitment(
            "auth.owner-lockout.reservation.v1", row["reservation_json"],
        )
        assert candidate["verified_at"] < row["expires_at"] < candidate["expires_at"]
        expected = "owner_lockout_candidate_link_mismatch"
    else:
        row["reservation_json"] = b" " + row["reservation_json"]
        expected = "owner_lockout_record_noncanonical"
    row = _seal(case.auth, "run", row)
    case.auth.require("auth.owner-lockout.run.v1", row)
    with pytest.raises((PermissionError, ValidationError), match=expected):
        parse_run_columns(row, case.auth)


@pytest.mark.parametrize("damage", ["scope", "generation", "run", "member", "counts", "commitment", "duplicate", "extra_column"])
def test_resealed_snapshot_still_requires_exact_scope_members_and_counts(damage):
    case = _case()
    _positive(case)
    raw = case.snapshot.model_dump(mode="json")
    expected = "owner_lockout_snapshot_link_mismatch"
    if damage == "scope":
        raw["scope"]["installation_epoch_id"] = _id(999)
    elif damage == "generation":
        raw["recovery_generation"] = 2
    elif damage == "run":
        raw["run_id"] = _id(999)
    elif damage == "member":
        raw["members"][0]["projection_commitment"] = "e" * 64
    elif damage == "counts":
        counts = _validated(case.run.reservation.retirement_intent.counts, webauthn_credentials=0)
        intent = _validated(case.run.reservation.retirement_intent, counts=counts)
        case.run = _validated(case.run, reservation=_validated(case.run.reservation, retirement_intent=intent))
    elif damage == "commitment":
        intent = _validated(case.run.reservation.retirement_intent, snapshot_commitment="e" * 64)
        case.run = _validated(case.run, reservation=_validated(case.run.reservation, retirement_intent=intent))
    elif damage == "duplicate":
        raw["members"].append(dict(raw["members"][0]))
        expected = "owner_lockout_members_invalid"
    else:
        assert damage == "extra_column"
        expected = "owner_lockout_evidence_columns_invalid"
    values = {"run_id": raw["run_id"], "members_json": canonical_mapping_bytes(raw),
              "member_count": len(raw["members"])}
    if damage == "extra_column":
        values["invented"] = 1
    row = _seal(case.auth, "retirement-snapshot", values)
    case.auth.require("auth.owner-lockout.retirement-snapshot.v1", row)
    with pytest.raises((PermissionError, ValidationError), match=expected):
        parse_snapshot_columns(row, case.run, case.auth)


@pytest.mark.parametrize("damage", ["run", "owned_set", "prior_member", "immutable", "version", "lifecycle", "order"])
def test_resealed_receipt_still_requires_exact_retirement_relation(damage):
    case = _case()
    _positive(case)
    raw = case.receipt.model_dump(mode="json")
    expected = {
        "run": "owner_lockout_receipt_link_mismatch",
        "owned_set": "owner_lockout_receipt_membership_mismatch",
        "prior_member": "owner_lockout_receipt_prior_member_changed",
        "immutable": "owner_lockout_retirement_changed_immutable_authority",
        "version": "owner_lockout_retirement_version_mismatch",
        "lifecycle": "owner_lockout_retirement_lifecycle_mismatch",
        "order": "owner_lockout_receipt_members_invalid",
    }[damage]
    index = next(i for i, member in enumerate(raw["before"]) if member["kind"] == "webauthn_credentials")
    if damage == "run":
        raw["run_id"] = _id(999)
    elif damage == "owned_set":
        case.owned = frozenset(sorted(case.owned)[1:])
    elif damage == "prior_member":
        raw["before"][index]["projection_commitment"] = "e" * 64
    elif damage == "immutable":
        raw["after"][index]["immutable_projection_commitment"] = "e" * 64
    elif damage == "version":
        raw["after"][index]["authority_version"] = 1
    elif damage == "lifecycle":
        raw["after"][index]["lifecycle"] = "live"
    else:
        raw["before"].reverse()
        raw["after"].reverse()
    encoded = canonical_mapping_bytes(raw)
    replacement = _validated(case.run.replacement, retirement_receipt_commitment=case.auth.commitment(
        "auth.owner-lockout.retirement-receipt.v1", encoded,
    ))
    case.run = _validated(case.run, replacement=replacement)
    # The enclosing run remains an authenticated, phase-valid aggregate.
    assert parse_run_columns(_row(case, "run"), case.auth) == case.run
    row = _seal(case.auth, "retirement-receipt", {
        "id": raw["receipt_id"], "run_id": raw["run_id"],
        "retired_at": raw["retired_at"], "receipt_json": encoded,
    })
    case.auth.require("auth.owner-lockout.retirement-receipt.v1", row)
    with pytest.raises((PermissionError, ValidationError), match=expected):
        parse_receipt_columns(row, case.run, case.snapshot, case.auth,
                              allowed_run_owned_locators=case.owned)
```

These 30 new collected pure cases comprise 1 positive + 9 row + 5 phase + 8 snapshot + 7 receipt cases. Valid-MAC malformed linkage is deliberate: the test possesses synthetic test keys, but no MAC is treated as permission to skip projection, scope, membership, counts, strict parsing or phase checks. Snapshot count/commitment variants intentionally supply an independently wrong typed expected run to the pure snapshot comparator; they do not claim a valid outer run MAC or a connected writer result. Terminal qualification production is outside this appendix; main's existing real SQL loader test already rejects the shape-valid `replacement_login_verified` state without qualification evidence.

## Task 3: Exact fixture extensions for SQL probes and overflow ordering

**Modify future target:** `tests/owner_lockout_support.py`, after the mandatory custody and canonical appendices. Retain all existing phases and their setup unchanged.

- [ ] Add imports:

```python
from types import SimpleNamespace
from tuntun_core.services.auth.owner_lockout_records import MAX_GENERATION
```

- [ ] Immediately after `old = replace(_credential(...), ...)` in `lockout_case`, before `second_id`, insert:

```python
        record_probe = getattr(request, "param", "pending_action")
        if record_probe == "overflow_canonical":
            old = replace(old, credential_version=MAX_GENERATION)
```

- [ ] Immediately after `legacy_principals = await _legacy_session_surfaces(original, clock)` and before its commit, insert:

```python
            if record_probe == "overflow_session":
                changed = await original.run_sync(lambda tx: tx.exec_driver_sql(
                    "UPDATE admin_sessions SET session_version=? WHERE id=?",
                    (MAX_GENERATION, str(legacy_principals[1].admin_session_id)),
                ).rowcount)
                assert changed == 1
```

The second legacy session is the intentionally old-generation session and is not used to construct later prepared/canonical contexts. This modification occurs before snapshot freeze and all final factors; it is SQL boundary data, not a synthetic authority restoration after retirement.

- [ ] Immediately after the existing `phase = getattr(request, "param", "pending_action")` (and before its assertion), insert:

```python
        if phase in {"snapshot_probe", "overflow_canonical", "overflow_session"}:
            phase = "pending_action"
```

If other appendices add their own normalization, retain those branches too.

- [ ] Immediately after `scope = scope_from_authenticated_installation(...)` completes and **before** private keys, run/challenge IDs, snapshot, candidate, run or recovery factors are created, insert:

```python
        if record_probe == "snapshot_probe":
            require_owner_observation(custody)
            yield SimpleNamespace(
                factory=factory, clock=clock, authenticator=authenticator,
                scope=scope, old_id=old.id,
            )
            return
```

This early yield remains inside the existing `try`/`except`/`finally`, so shared custody teardown executes. It exposes an authenticated installation/current-owner scope and actual prior SQL rows, not a forged finished run. It does not execute or claim the absent Task 4 reservation entrypoint.

## Task 4: Complete native test module

**Create:** `tests/integration/storage/test_owner_lockout_record_boundaries.py` with this entire module. It depends on the concrete main repository, shared custody and finite fixture amendments above.

```python
from __future__ import annotations

import hashlib
from uuid import UUID

import pytest
from tuntun_core.adapters.sqlcipher.owner_auth_repositories import SqlWebAuthnChallengeRepository
from tuntun_core.adapters.sqlcipher.owner_lockout_repositories import (
    SqlOwnerLockoutRepository, _member_from_row, _select_prior_in_tx,
)
from tuntun_core.services.auth.local import LocalAuthenticationService
from tuntun_core.services.auth.owner_lockout_records import MAX_GENERATION, RetirementSnapshot
from tests.fixtures.owner_lockout_custody import owner_custody_for, owner_original
from tests.integration.search.test_search_status_budget_writes import _snapshot_in_uow
from tests.owner_lockout_support import _canonical_await, _canonical_sql

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = pytest.mark.asyncio


async def _snapshot(case):
    return await _canonical_await(case.factory, _canonical_sql(case.factory, _snapshot_in_uow))


async def _finish(case):
    return await _canonical_await(case.factory, case.committer.finish(case.run_id, case.proof))


@pytest.mark.parametrize("damage", ["mac", "key", "projection"])
async def test_real_run_loader_rejects_tamper_before_finish_effects(lockout_case, damage):
    case = lockout_case
    async def confirm():
        async with owner_original(case.factory) as original:
            assert await original.owner_lockout.load_in_uow(case.run_id) == case.run
            await original.rollback()
    await _canonical_await(case.factory, confirm())
    def damage_row(tx):
        row = dict(tx.exec_driver_sql(
            "SELECT * FROM owner_lockout_runs WHERE id=?", (str(case.run_id),),
        ).mappings().one())
        if damage == "mac":
            column, value = "integrity_hmac", bytes([row["integrity_hmac"][0] ^ 1]) + row["integrity_hmac"][1:]
        elif damage == "key":
            column, value = "integrity_key_id", "wrong-record-key"
        else:
            row["owner_generation"] += 1
            values = {key: value for key, value in row.items()
                      if key not in {"integrity_key_id", "integrity_hmac"}}
            key, digest = case.authenticator.seal("auth.owner-lockout.run.v1", values)
            assert tx.exec_driver_sql(
                "UPDATE owner_lockout_runs SET owner_generation=?,integrity_key_id=?,integrity_hmac=? WHERE id=?",
                (row["owner_generation"], key, digest, str(case.run_id)),
            ).rowcount == 1
            return
        assert column in {"integrity_hmac", "integrity_key_id"}
        assert tx.exec_driver_sql(
            f"UPDATE owner_lockout_runs SET {column}=? WHERE id=?", (value, str(case.run_id)),
        ).rowcount == 1
    await _canonical_await(case.factory, _canonical_sql(case.factory, damage_row, commit=True))
    before = await _snapshot(case)
    expected = "owner_lockout_run_projection_mismatch" if damage == "projection" else "owner_lockout_record_authentication_failed"
    with pytest.raises(PermissionError, match=f"^{expected}$"):
        await _finish(case)
    assert await _snapshot(case) == before
    assert await _canonical_await(case.factory, case.canonical_counts()) == (0, 0, 1)
    assert case.factor_validation_calls == 0 and case.replacement_insert_calls == 0


def _seed_total_members(tx, case, total):
    packed = _select_prior_in_tx(tx, case.scope)
    assert 0 < len(packed) < total
    template = dict(tx.exec_driver_sql(
        "SELECT * FROM webauthn_credentials WHERE id=?", (str(case.old_id),),
    ).mappings().one())
    columns = tuple(sorted(template))
    statement = "INSERT INTO webauthn_credentials (" + ",".join(columns) + ") VALUES (" + ",".join("?" for _ in columns) + ")"
    for index in range(total - len(packed)):
        credential = b"capacity-only-public-id-" + str(index).encode()
        row = {**template, "id": str(UUID(int=200000 + index)),
               "credential_id_bytes": credential, "credential_id_sha256": hashlib.sha256(credential).digest()}
        assert tx.exec_driver_sql(statement, tuple(row[name] for name in columns)).rowcount == 1
    return len(packed)


async def _snapshot_probe(case, *, expected, prepare, recovery_generation=1, inspect=None):
    durable_before = await _snapshot(case)
    assert dict(durable_before)["owner_lockout_runs"] == ()
    assert dict(durable_before)["owner_lockout_retirement_snapshots"] == ()
    probe_id = UUID(int=190000)
    async def invoke():
        async with owner_original(case.factory) as original:
            positive = await original.owner_lockout.snapshot_prior_owner_authority_in_uow(
                case.scope, run_id=probe_id, recovery_generation=1,
            )
            assert positive.members
            await original.run_sync(prepare)
            if inspect is not None:
                await original.run_sync(inspect)
            staged = await original.run_sync(_snapshot_in_uow)
            with pytest.raises(PermissionError, match=f"^{expected}$"):
                await original.owner_lockout.snapshot_prior_owner_authority_in_uow(
                    case.scope, run_id=probe_id, recovery_generation=recovery_generation,
                )
            assert await original.run_sync(_snapshot_in_uow) == staged
            await original.rollback()
        outcome = original.transaction_outcome
        assert outcome is not None and outcome.state == "rolled_back"
        assert outcome.exit_complete and original.terminal_release_complete
    await _canonical_await(case.factory, invoke())
    assert await _snapshot(case) == durable_before


@pytest.mark.parametrize("lockout_case", ["snapshot_probe"], indirect=True)
@pytest.mark.parametrize("total,expected", [
    (4097, "owner_lockout_member_limit_exceeded"),
    (4091, "owner_lockout_retirement_capacity_exceeded"),
    (2048, "owner_lockout_retirement_capacity_exceeded"),
], ids=["sql-member-limit", "six-artifact-slots", "receipt-byte-capacity"])
async def test_sql_snapshot_capacity_rejects_without_run_or_factor_effects(lockout_case, total, expected):
    case = lockout_case
    def inspect(tx):
        if total == 4097:
            # The actual selector itself is the truncation oracle below.
            return
        packed = _select_prior_in_tx(tx, case.scope)
        assert len(packed) == total
        if total == 2048:
            members = tuple(sorted(
                (_member_from_row(kind, dict(row), case.authenticator) for kind, row in packed),
                key=lambda member: (member.kind, member.locator),
            ))
            probe = RetirementSnapshot(
                schema_version="tuntun.owner-lockout.retirement-snapshot.v1",
                run_id=str(UUID(int=190000)), scope=case.scope, recovery_generation=1,
                members=members, preserved_owner_state_commitment="a" * 64,
            )
            assert total + 6 <= 4096 and len(probe.canonical()) <= 1048576
    await _snapshot_probe(case, expected=expected,
                          prepare=lambda tx: _seed_total_members(tx, case, total), inspect=inspect)


@pytest.mark.parametrize("lockout_case", ["snapshot_probe"], indirect=True)
@pytest.mark.parametrize("generation", [9007199254740991, 9223372036854775807], ids=["canonical-max", "sql-int64-max"])
async def test_sql_epoch_boundary_rejects_before_snapshot_or_effects(lockout_case, generation):
    case = lockout_case
    def prepare(tx):
        assert tx.exec_driver_sql(
            "UPDATE owner_admin_recovery_epochs SET owner_admin_recovery_generation=? WHERE household_id=? AND owner_subject_id=?",
            (generation, case.scope.household_id, case.scope.owner_subject_id),
        ).rowcount == 1
    await _snapshot_probe(case, expected="owner_lockout_recovery_generation_overflow",
                          prepare=prepare, recovery_generation=generation)


@pytest.mark.parametrize("lockout_case", ["snapshot_probe"], indirect=True)
async def test_sql_selected_credential_cannot_cross_household_scope(lockout_case):
    case = lockout_case
    def prepare(tx):
        household = dict(tx.exec_driver_sql(
            "SELECT * FROM households WHERE id=?", (case.scope.household_id,),
        ).mappings().one())
        household["id"] = str(UUID(int=190001))
        columns = tuple(sorted(household))
        assert tx.exec_driver_sql(
            "INSERT INTO households (" + ",".join(columns) + ") VALUES (" + ",".join("?" for _ in columns) + ")",
            tuple(household[name] for name in columns),
        ).rowcount == 1
        assert tx.exec_driver_sql(
            "UPDATE webauthn_credentials SET household_id=? WHERE id=?", (household["id"], str(case.old_id)),
        ).rowcount == 1
        assert tx.exec_driver_sql("PRAGMA foreign_key_check").fetchall() == []
    await _snapshot_probe(case, expected="owner_lockout_authority_cross_scope", prepare=prepare)


@pytest.mark.parametrize("lockout_case", ["overflow_canonical", "overflow_session"], indirect=True)
async def test_sql_version_overflow_denies_before_any_final_replacement_effect(lockout_case, monkeypatch):
    case = lockout_case
    calls = []
    consume = LocalAuthenticationService.consume_in_uow
    challenge = SqlWebAuthnChallengeRepository.consume_by_challenge_hash_in_uow
    retire = SqlOwnerLockoutRepository.retire_prior_owner_authority_in_uow
    async def observe_consume(service, original, *args, **kwargs):
        if service is case.services.authentication:
            calls.append("grant")
        return await consume(service, original, *args, **kwargs)
    async def observe_challenge(repository, *args, **kwargs):
        if any(original is repository._uow for original, _ in owner_custody_for(case.factory)["originals"]):
            calls.append("challenge")
        return await challenge(repository, *args, **kwargs)
    async def observe_retire(repository, *args, **kwargs):
        if any(original is repository._uow for original, _ in owner_custody_for(case.factory)["originals"]):
            calls.append("retire")
        return await retire(repository, *args, **kwargs)
    monkeypatch.setattr(LocalAuthenticationService, "consume_in_uow", observe_consume)
    monkeypatch.setattr(SqlWebAuthnChallengeRepository, "consume_by_challenge_hash_in_uow", observe_challenge)
    monkeypatch.setattr(SqlOwnerLockoutRepository, "retire_prior_owner_authority_in_uow", observe_retire)
    before = await _snapshot(case)
    with pytest.raises(PermissionError, match="^owner_lockout_authority_version_overflow$"):
        await _finish(case)
    assert await _snapshot(case) == before
    assert await _canonical_await(case.factory, case.canonical_counts()) == (0, 0, 1)
    assert calls == []
    assert case.replacement_insert_calls == 0
```

The native module collects **11 cases**: 3 mutable run-loader negatives, 3 SQL capacity negatives, 2 epoch-boundary negatives, 1 SQL cross-scope negative and 2 version-ordering negatives. Snapshot probes compare the actual SQL state both before/after denial inside the same original and after rollback/release before teardown. Seeded authority is not committed. The production selector supplies member count/linkage, so synthetic record count is not substituted for real SQL capacity. The 2048 case distinguishes receipt capacity from the 4096 count ceiling and the snapshot's own one-MiB serialization boundary. No factor callback is faked: that future public reservation producer is absent; exact unchanged SQL proves only the implemented snapshot seam's non-effects.

## Task 5: Narrow existing-contract overflow preflight correction

The frozen main code currently discovers version overflow in `_retirement_updates` while iterating members, **after** consuming the final grant/challenge and possibly updating earlier members. A rolled-back database is necessary but does not satisfy main line 639's explicit validation-before-updates requirement. The two passive-observer tests intentionally reject that draft ordering.

**Proposed production reconciliation, not application authority:** in the main proposed `services/auth/owner_lockout.py`, add `MAX_GENERATION` to its records imports and insert the complete neutral-record preflight below immediately after `snapshot = await repository.require_exact_prior_authority_in_uow(run, now=now)`, before `require_no_inflight_owner_claims_in_uow` and before either consume. Keep all existing `_retirement_updates` overflow checks as defensive rechecks. This checks the exact authenticated, SQL-linked selection already produced under the original writer; it does not trust caller JSON, widen a snapshot or add a new producer.

```python
        for member in snapshot.before:
            if member.kind in {"webauthn_credentials", "admin_sessions"} and (
                type(member.authority_version) is not int
                or member.authority_version >= MAX_GENERATION
            ):
                raise PermissionError("owner_lockout_authority_version_overflow")
```

ROOT must reconcile this snippet with the complete held main plan before production release. No parser upper bound, SQL signed-int64 range, recovery generation semantics or receipt domain changes. No assertion weakening to rollback-only semantics.

## Task 6: Finite ROOT-only staging and gates

- [ ] Independently review this complete source and custody dependency. Stage tests first under ROOT authority; no native import/run until the coherent dependencies and custody corrections are accepted. Keep missing prerequisite failures distinct from the named behavioral negatives.
- [ ] Preserve and run the existing ten strict model cases when the records module is available; run the 30 new pure cases. The proof module is a separately accepted dependency, not copied or expanded.
- [ ] Once native release is explicit, run only the selectors below through ROOT's existing approved 180-second child-process wrapper. Each new coroutine is retained by `_canonical_await`; original enter/exit/rollback occurs on that worker, with shared full-release gates before any observer/deletion. A timeout retains original/factory/engine/path custody; no broad cleanup, alternate connection, or cross-task recovery.

```text
tests/unit/auth/test_owner_lockout_records.py::test_exact_credential_version_rejects_equal_but_noninteger_values
tests/unit/auth/test_owner_lockout_records.py::test_reservation_rejects_curve_invalid_key_even_with_matching_digest
tests/unit/auth/test_owner_lockout_records.py::test_canonical_generation_limit_is_explicit_without_rewriting_sql_range
tests/unit/auth/test_owner_lockout_records.py::test_frozen_counts_have_exact_keys_aggregate_and_no_nested_mutation
tests/unit/auth/test_owner_lockout_records.py::test_largest_supported_receipt_capacity_and_next_set_deny_before_factor_callback
tests/unit/auth/test_owner_lockout_record_links.py::test_authenticated_rows_accept_exact_linked_projection
tests/unit/auth/test_owner_lockout_record_links.py::test_authenticated_row_rejects_mac_key_and_resealed_projection
tests/unit/auth/test_owner_lockout_record_links.py::test_resealed_run_still_requires_strict_phase_links
tests/unit/auth/test_owner_lockout_record_links.py::test_resealed_snapshot_still_requires_exact_scope_members_and_counts
tests/unit/auth/test_owner_lockout_record_links.py::test_resealed_receipt_still_requires_exact_retirement_relation
tests/integration/storage/test_owner_lockout_record_boundaries.py::test_real_run_loader_rejects_tamper_before_finish_effects
tests/integration/storage/test_owner_lockout_record_boundaries.py::test_sql_snapshot_capacity_rejects_without_run_or_factor_effects
tests/integration/storage/test_owner_lockout_record_boundaries.py::test_sql_epoch_boundary_rejects_before_snapshot_or_effects
tests/integration/storage/test_owner_lockout_record_boundaries.py::test_sql_selected_credential_cannot_cross_household_scope
tests/integration/storage/test_owner_lockout_record_boundaries.py::test_sql_version_overflow_denies_before_any_final_replacement_effect
```

Expected finite collection: **10 existing pure model cases + 30 new pure row/linkage cases + 11 new native cases = 51**, in separate pure/native groups. No all-directory discovery. Before correction, the two version-ordering cases should reach their exact overflow exception/unchanged SQL oracles and fail the zero-call preflight oracle; no setup exception or SQL constraint failure counts as that RED. All remaining negatives must pair their exact error with their positive baseline and source-preservation controls. ROOT records actual expanded nodes, outputs, exit codes and final source hashes; this authored plan claims no executed result.

## Self-review and boundary

The new tests cover the named row MAC/key/scalar and nested phase/count/member/scope gaps, actual snapshot capacity/epoch/cross-household selection, and finalwriter increment preflight. Pure immutable-evidence tampering is deliberately detached; existing migration tests retain the SQL no-update/no-delete trigger contract. Main's shape-valid terminal-state-without-qualification case remains mandatory, not relabeled as a pure-row success. Shared custody is consumed by interface and remains an explicit release dependency. No Task 4 reservation/attestation producer, replacement login/DPoP qualification, home/target audit policy, expanded family matrix, new deadline semantics or changes to the accepted finish-proof module are inferred.
