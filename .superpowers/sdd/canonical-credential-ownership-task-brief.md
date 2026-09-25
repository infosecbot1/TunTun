# Canonical credential ownership closure — Task 3 Steps 1–2 only

Prepared for ROOT review and subsequent explicit dispatch. Source-only authoring: no tests, imports, Python, native code, formatter, type checker, network or Git command was executed. Foundation Task 1 is accepted. This independent consumer uses its strict existing SQL closure helper; it does not implement or accept Task 3 restore, positive producer, startup reconciliation, installed owner setup or Phase 1.

Workdir: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.

## Exact two-path implementation scope

Modify only:

1. `apps/core/src/tuntun_core/adapters/sqlcipher/owner_auth_repositories.py`
2. `tests/integration/storage/test_production_owner_passkeys.py`

Use apply_patch; preserve unrelated existing changes and every existing assertion. No helper module, migration/table, auth-policy change, installed listener, signing, Keychain, new factory or nested UoW. Do not edit the accepted ownership adapter or any restore/native-terminal code. No Git writes or commits. ROOT alone can transfer ALL runtime ownership; until explicit dispatch this document grants none. Execution after that transfer uses only the existing `.venv`, temporary SQLCipher files, synthetic keys/attestations and existing fixtures. No `uv`, install/download/sync, external network, real credentials/native authentication, installed data/home readers, clocks/settings changes, browser, devices or VPN.

This implements existing main-plan `docs/superpowers/plans/2026-09-23-installation-ownership-continuity.md:1081–1099` and canonical tests at 2534–2585. The existing authenticated registration boundary remains intact. Direct writer tests below prove transaction atomicity and capability discrimination, not authorization or a genuine installation genesis producer.

## Source and fixture audit

- The canonical writer is `owner_auth_repositories.py:363–399`. It receives the caller's `UnitOfWorkProtocol`, performs the credential INSERT, then returns the exact record. `SqlWebAuthnCredentialRepository.insert_in_uow` delegates to it at 502. Add closure immediately after that existing INSERT so any closure failure is part of the same caller-owned transaction.
- Accepted `installation_ownership.py:149–181` rejects missing/malformed schema, transitions `unavailable` or `eligible`, and returns successfully without changing an already closed row. Do not add a missing-table fallback or overwrite the original terminal identity.
- `tests/integration/storage/conftest.py:24–42` creates `realpath(tmp_path)/private/foundation.db`, synthetic `bytes(range(32))`, migrates to head using explicitly supplied path/key, and disposes/removes only those temporary files in teardown. `apps/core/migrations/env.py:42–69` uses supplied path/key and disposes its engine. The SQLCipher engine uses the existing qualified opener and NullPool. No installed resolver is used by this fixture.
- `test_production_owner_passkeys.py:234–298` seeds one synthetic household, owner, current authority and existing passkey by direct fixture SQL. Leave this helper unchanged; it intentionally does not call the canonical insertion under test. Eligible tests must call `seed_genesis_in_tx` **before** this helper because accepted genesis rejects owner history.
- The real service test at 2154–2224 retains its action-bound grant, reserved credential/ceremony IDs, challenge generation and actual fixture attestation verification. `_registration_attestation` at 1342–1377 creates CBOR/COSE with an in-memory P-256 key and RP/origin strings; those strings do not cause browser or HTTP access. `_owner_service` at 161–177 uses the fixed synthetic `_Clock`; its factory closes in `finally`.
- The module's `pytestmark = pytest.mark.asyncio` applies to the new async tests. Its additional `owner_prepared_issuance` fixture at 3130–3167 is synthetic and closes its factory. `tests/conftest.py` loads `tests.identity_support`; no autouse fixture is declared in the inspected passkey module or identity support. The identity keys used by covering tests are fixed synthetic material (`tests/identity_support.py:154–174`). No test introduced here injects failed native cleanup or leaves an executor live.
- `fixture_intent` is an ordinary pure function in `tests/integration/storage/test_installation_ownership.py:17–34`. Import and reuse it; never present that synthetic scope as a verified installation claim.

## Step 1 — tests first

Add these imports to the existing test module, preserving its other imports; combine/sort with the current groups:

```python
from dataclasses import replace

from tuntun_core.adapters.sqlcipher.installation_ownership import (
    ownership_row_in_tx,
    seed_genesis_in_tx,
)
from tuntun_core.adapters.sqlcipher.owner_auth_repositories import (
    _insert_webauthn_credential,
    owner_auth_repository_facades,
)
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.api.auth_dtos import OwnerCredentialCapability
from tuntun_core.services.auth.persistence import WebAuthnCredentialRecord

from tests.integration.storage.test_installation_ownership import fixture_intent
```

The existing one-name `owner_auth_repositories` import becomes the combined block above. Merge `OwnerCredentialCapability` into the existing `api.auth_dtos` block. Existing `Any`, `UUID`, `hashlib`, `ec`, `pytest` and helpers already supply the remaining dependencies.

### Extend the real authenticated registration test

In `test_passkey_registration_uses_contract_reserved_credential_and_ceremony_ids`, replace only its final read/assertion section (current lines 2209–2222) with this complete block. Leave all service setup/calls before it and its `finally: await factory.aclose()` unchanged. This preserves every existing assertion:

```python
        assert view.credential_id == _REGISTRATION_CREDENTIAL_ID
        with migrated_database.engine.connect() as connection:
            challenge_row = connection.exec_driver_sql(
                "SELECT id,credential_id,binding_json FROM webauthn_challenges "
                "WHERE purpose='registration'",
            ).one()
            credential_row = connection.exec_driver_sql(
                "SELECT id,capability FROM webauthn_credentials WHERE id=?",
                (str(_REGISTRATION_CREDENTIAL_ID),),
            ).one()
            ownership_row = connection.exec_driver_sql(
                "SELECT state,closure_id,household_id,subject_id "
                "FROM installation_ownership WHERE singleton=1"
            ).one()
        assert challenge_row[0] == str(_REGISTRATION_CEREMONY_ID)
        assert challenge_row[1] == str(_REGISTRATION_CREDENTIAL_ID)
        assert challenge_row[2] == canonical_bytes(binding)
        assert tuple(credential_row) == (str(_REGISTRATION_CREDENTIAL_ID), "owner_admin")
        assert tuple(ownership_row) == (
            "closed_enrolled",
            str(_REGISTRATION_CREDENTIAL_ID),
            str(household_id),
            str(subject_id),
        )
```

### Add the complete synthetic record helper and transaction regressions

Add this test-only helper within the same test module, followed by the two async tests. No shared helper module is introduced. The first test deliberately checks both ordinary legacy/unavailable state and a synthetic eligible scope; the latter is seeded before fixture owner history. Both non-owner cases commit their credential and leave the **entire** eligible row unchanged.

```python
def _ownership_test_credential(
    *,
    private_key: ec.EllipticCurvePrivateKey,
    household_id: UUID,
    subject_id: UUID,
    capability: OwnerCredentialCapability,
    credential_id: UUID,
    raw: bytes,
) -> WebAuthnCredentialRecord:
    return WebAuthnCredentialRecord(
        id=credential_id,
        household_id=household_id,
        subject_id=subject_id,
        capability=capability,
        credential_id_bytes=raw,
        credential_id_sha256=hashlib.sha256(raw).digest(),
        public_key_cose=_cose_p256_public_key(private_key),
        user_handle=_user_handle(household_id, subject_id),
        sign_count=0,
        transports=("internal",),
        rp_id=_RP_ID,
        origin=_ORIGIN,
        owner_generation=1,
        profile_version=1,
        credential_version=1,
        aaguid="00000000-0000-0000-0000-000000000000",
        attestation_format="none",
        device_type="single_device",
        backed_up=False,
        created_at=_NOW,
        last_used_at=None,
        revoked_at=None,
    )


@pytest.mark.parametrize("initial_state", ["unavailable", "eligible"])
async def test_canonical_owner_credential_closure_rolls_back_and_keeps_first_terminal_identity(
    migrated_database: Any,
    initial_state: str,
) -> None:
    engine = migrated_database.engine
    if initial_state == "eligible":
        with UnitOfWork(engine) as tx:
            seed_genesis_in_tx(tx, fixture_intent())
            tx.commit()
    private_key = ec.generate_private_key(ec.SECP256R1())
    household_id, subject_id = _seed_owner_and_passkey(engine, private_key)
    record = _ownership_test_credential(
        private_key=private_key,
        household_id=household_id,
        subject_id=subject_id,
        capability="owner_admin",
        credential_id=_uuid(9980),
        raw=b"synthetic-atomic-new-owner-key",
    )
    with UnitOfWork(engine) as tx:
        before = ownership_row_in_tx(tx)
        assert before["state"] == initial_state
        credentials_before = tuple(
            tuple(row)
            for row in tx.exec_driver_sql(
                "SELECT * FROM webauthn_credentials ORDER BY id"
            ).fetchall()
        )
        assert _insert_webauthn_credential(tx, record) is record
        changed = ownership_row_in_tx(tx)
        assert changed["state"] == "closed_enrolled"
        assert changed["revision"] == before["revision"] + 1
        assert changed["closure_id"] == str(record.id)
        assert changed["household_id"] == str(household_id)
        assert changed["subject_id"] == str(subject_id)
        assert changed["scope_json"] == before["scope_json"]
        assert changed["scope_sha256"] == before["scope_sha256"]
        tx.rollback()

    with UnitOfWork(engine) as tx:
        assert ownership_row_in_tx(tx) == before
        assert tuple(
            tuple(row)
            for row in tx.exec_driver_sql(
                "SELECT * FROM webauthn_credentials ORDER BY id"
            ).fetchall()
        ) == credentials_before
        assert tx.exec_driver_sql(
            "SELECT 1 FROM webauthn_credentials WHERE id=?", (str(record.id),)
        ).first() is None
        assert _insert_webauthn_credential(tx, record) is record
        first_terminal = ownership_row_in_tx(tx)
        assert first_terminal == changed
        tx.commit()

    raw_second = b"synthetic-atomic-second-owner-key"
    second = replace(
        record,
        id=_uuid(9981),
        credential_id_bytes=raw_second,
        credential_id_sha256=hashlib.sha256(raw_second).digest(),
    )
    with UnitOfWork(engine) as tx:
        assert ownership_row_in_tx(tx) == first_terminal
        assert tx.exec_driver_sql(
            "SELECT credential_id_bytes FROM webauthn_credentials WHERE id=?",
            (str(record.id),),
        ).scalar_one() == record.credential_id_bytes
        assert _insert_webauthn_credential(tx, second) is second
        assert ownership_row_in_tx(tx) == first_terminal
        tx.commit()

    with UnitOfWork(engine) as tx:
        assert ownership_row_in_tx(tx) == first_terminal
        assert first_terminal["closure_id"] == str(record.id)
        assert tuple(
            tuple(row)
            for row in tx.exec_driver_sql(
                "SELECT id,capability,credential_id_bytes FROM webauthn_credentials "
                "WHERE id IN (?,?) ORDER BY id",
                (str(record.id), str(second.id)),
            ).fetchall()
        ) == (
            (str(record.id), "owner_admin", record.credential_id_bytes),
            (str(second.id), "owner_admin", second.credential_id_bytes),
        )


@pytest.mark.parametrize("capability", ["adult_self_consent", "profile_persona"])
async def test_canonical_nonowner_credential_preserves_eligible_ownership(
    migrated_database: Any,
    capability: OwnerCredentialCapability,
) -> None:
    engine = migrated_database.engine
    intent = fixture_intent()
    with UnitOfWork(engine) as tx:
        seed_genesis_in_tx(tx, intent)
        before = ownership_row_in_tx(tx)
        assert before["state"] == "eligible"
        assert before["revision"] == 1
        assert before["scope_json"] == intent.canonical().decode("utf-8")
        assert before["scope_sha256"] == intent.digest()
        tx.commit()

    # Fixture owner history is added only after the synthetic eligible scope.
    # This direct writer test makes no authentication-admission claim.
    private_key = ec.generate_private_key(ec.SECP256R1())
    household_id, subject_id = _seed_owner_and_passkey(engine, private_key)
    record = _ownership_test_credential(
        private_key=private_key,
        household_id=household_id,
        subject_id=subject_id,
        capability=capability,
        credential_id=_uuid(9982),
        raw=f"synthetic-{capability}-key".encode("ascii"),
    )
    with UnitOfWork(engine) as tx:
        assert ownership_row_in_tx(tx) == before
        assert _insert_webauthn_credential(tx, record) is record
        assert ownership_row_in_tx(tx) == before
        tx.commit()

    with UnitOfWork(engine) as tx:
        assert ownership_row_in_tx(tx) == before
        assert tuple(
            tx.exec_driver_sql(
                "SELECT capability,credential_id_bytes,household_id,subject_id "
                "FROM webauthn_credentials WHERE id=?",
                (str(record.id),),
            ).one()
        ) == (
            capability,
            record.credential_id_bytes,
            str(household_id),
            str(subject_id),
        )
```

Run this exact RED command only after runtime transfer, before the production edit:

```sh
.venv/bin/python -m pytest -p no:cacheprovider -q tests/integration/storage/test_production_owner_passkeys.py::test_passkey_registration_uses_contract_reserved_credential_and_ceremony_ids tests/integration/storage/test_production_owner_passkeys.py::test_canonical_owner_credential_closure_rolls_back_and_keeps_first_terminal_identity tests/integration/storage/test_production_owner_passkeys.py::test_canonical_nonowner_credential_preserves_eligible_ownership --tb=short
```

Expected defect evidence against the current writer: service registration leaves `unavailable`, and both owner transaction parameters fail their in-transaction `closed_enrolled` assertion. Both non-owner preservation parameters pass. Thus expected RED is 3 failed / 2 passed, not a collection/import failure. Do not change fixtures/auth verification to produce that failure. On a failing assertion, the existing UoW context rolls back and closes; no native-close fault is injected.

## Step 2 — minimal production edit

Add this import to `owner_auth_repositories.py` with its existing project imports:

```python
from tuntun_core.adapters.sqlcipher.installation_ownership import close_ownership_in_tx
```

Immediately after `_insert_webauthn_credential`'s existing `tx.exec_driver_sql(...)` INSERT (current line 398), and before its current `return record` at 399, insert this entire block:

```python
    if record.capability == "owner_admin":
        closed = close_ownership_in_tx(
            tx,
            state="closed_enrolled",
            closure_id=str(record.id),
            household_id=str(record.household_id),
            subject_id=str(record.subject_id),
        )
        if not closed:
            raise PermissionError("ownership_projection_unavailable")
```

Do not alter the INSERT, return identity, facade validation, WebAuthn verification, grants, owner limits, capability definitions, or transaction boundary. The strict existing helper decides already-closed preservation; do not reproduce that policy in the writer. Non-owner capability insertion performs no ownership read/update. No external ownership file is written by this transaction slice.

Rerun the exact RED command for focused GREEN. Then run the single covering gate:

```sh
.venv/bin/python -m pytest -p no:cacheprovider -q tests/integration/storage/test_production_owner_passkeys.py tests/integration/storage/test_installation_ownership.py tests/integration/storage/test_owner_action_sessions.py tests/integration/storage/test_transaction_outcomes.py --tb=short
```

This covers the complete existing authenticated passkey service tests and rejection assertions, accepted foundation transitions, surrounding owner sessions and transaction outcomes. No restore suite or whole-repository run belongs to this two-path slice. If an unrelated failure appears, report exact evidence rather than broadening edits.

Run the existing Ruff checks on exactly the two modified paths:

```sh
.venv/bin/python -m ruff check --no-cache apps/core/src/tuntun_core/adapters/sqlcipher/owner_auth_repositories.py tests/integration/storage/test_production_owner_passkeys.py
.venv/bin/python -m ruff format --check --no-cache apps/core/src/tuntun_core/adapters/sqlcipher/owner_auth_repositories.py tests/integration/storage/test_production_owner_passkeys.py
```

Import/format corrections are permitted within those paths. If formatting is required, use the same `ruff format --no-cache` command without `--check` on those two paths, then rerun both checks. Never run a repository-wide formatter.

Run strict source-aware no-cache mypy on the one production path:

```sh
env MYPYPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src .venv/bin/python -m mypy --strict --no-incremental --cache-dir=/dev/null apps/core/src/tuntun_core/adapters/sqlcipher/owner_auth_repositories.py
```

No new suppressions or weakened type checking. Preserve/report existing unrelated diagnostics if encountered. Once focused/covering tests and checks pass, inspect the exact two-path changes and provide ROOT the RED/GREEN outputs/exits, changed paths, preservation assessment and explicit all-runtime terminal handback. Do not claim restore, installation continuity or Phase 1 complete. Any report artifact path beyond this brief and the two implementation paths requires ROOT to assign it at dispatch; otherwise report directly in the handback message.
