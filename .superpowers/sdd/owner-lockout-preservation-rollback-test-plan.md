# Owner-lockout preservation and family-rollback acceptance appendix

Status: source-only proposal, awaiting independent review. No Python/runtime or
main-plan edit was performed. This is one finite connected matrix addition:
one preservation case plus eleven per-family rollback cases and one receipt
insertion rollback case. It does not add product requirements or Task 4 login/
qualification behavior.

## Prerequisites and exact scope

Consume the accepted main transaction plan at
`docs/superpowers/plans/2026-09-24-owner-lockout-transaction.md`, checkpoint
`a7e728f05258bc6acd72e1dfbde9088e5c4732a5cf3aca70c87b91980f85c5da`.
Its `_MEMBER_SPEC` at line 2950 has exactly eleven families; the actual row CAS
is `_replace_member_in_tx` at line 3190, receipt insertion is
`_insert_evidence_in_tx` at line 3422, and the final retirement loop is at line
3632. Finish consumes the real recovery grant and challenge before that loop,
then inserts the replacement, advances the epoch and writes its audit only
after the retirement receipt. The tests follow that order, not an invented
transaction API.

**Mandatory shared custody dependency:**
`.superpowers/sdd/owner-lockout-fixture-custody-plan.md`, checkpoint
`89dea07e7512b0ae0c5f03952545a5be5baf514fd8a6142c8e38ae9062c035ee`.
Use its exact `owner_original`, `owner_custody_for`,
`require_owner_observation`, real-original observer, corrected `_canonical_sql`,
and corrected `_settle_worker`. Reuse `_canonical_await` from the canonical-
consumer appendix with those corrected custody helpers. Do not copy a second
custody implementation, use a replacement factory, open an observer while an
original is unresolved, or repair authority in teardown. If dependencies are
not staged, these tests are not released to runtime.

The genuine owner finish, factor evidence and eleven selected families are the
existing fixture's actual producers/guards, including genuine prepared action
creation in `prepared_open`. That preparation's admitted login *history* remains
explicitly synthetic as documented by the main fixture; this appendix makes no
ordinary-login claim. Owner non-admin legacy credentials use actual offline
bootstrap verification material and non-admin canonical credentials use the
actual canonical insertion facade. Other-subject rows are explicitly
**schema-only relational preservation controls**, not authenticated grants,
usable child administrator sessions, verified challenges or runnable actions.
Their copied cryptographic fields are not re-signed for their new identities;
no positive authority consumer is called on them. They exist only to detect
wrongly broad owner-retirement SQL. Actual CHECK/FK/trigger constraints remain on.

## 1. Necessary support additions

Target the main plan's proposed `tests/owner_lockout_support.py`. All imports
used below already exist after the shared custody and canonical-consumer
appendices (`owner_original` comes from the shared fixture-custody module).
Insert these definitions immediately before `LockoutCase`, after
`_old_prepared_surface`.

```python
_PRESERVATION_LOCATORS = {
    "subjects": "id",
    "webauthn_credentials": "id",
    "auth_credentials": "id",
    "admin_sessions": "id",
    "loopback_session_proofs": "token_sha256",
    "lan_admin_sessions": "admin_session_id",
    "webauthn_challenges": "id",
    "authentication_challenges": "id",
    "authentication_grants": "id",
    "local_presence_receipts": "id",
    "prepared_mutations": "id",
    "action_proposals": "id",
}


@dataclass(frozen=True)
class PreservedRelationalRows:
    adult_id: UUID
    child_id: UUID
    # Exact fixture-authored locators; not the production retirement selector.
    locators: tuple[tuple[str, tuple[object, ...]], ...]


def _clone_relational_preservation_row(tx, table, source, **changes):
    assert table in _PRESERVATION_LOCATORS
    key = _PRESERVATION_LOCATORS[table]
    row = dict(tx.exec_driver_sql(
        f"SELECT * FROM {table} WHERE {key}=?", (source,),
    ).mappings().one())
    assert set(changes) <= row.keys()
    row.update(changes)
    # action_proposals includes a virtual conversation_session_id: preserve its
    # computed value in observations but never attempt to INSERT that column.
    columns = tuple(r[1] for r in tx.exec_driver_sql(f"PRAGMA table_xinfo({table})") if r[6] == 0)
    assert tx.exec_driver_sql(
        f"INSERT INTO {table} (" + ",".join(columns) + ") VALUES ("
        + ",".join("?" for _ in columns) + ")", tuple(row[name] for name in columns),
    ).rowcount == 1
    return row[key]


def _seed_unrelated_relational_rows(tx, old, local, canonical, prepared, principals):
    assert prepared.record.state == "open"
    locators = {table: [] for table in _PRESERVATION_LOCATORS}
    owner = str(OWNER_ID)
    adult, child = uuid4(), uuid4()
    old_grant = str(prepared.grant.grant_id)
    verified_challenge = tx.exec_driver_sql(
        "SELECT challenge_id FROM authentication_grants WHERE id=?", (old_grant,),
    ).scalar_one()

    def copy(table, source, **changes):
        locator = _clone_relational_preservation_row(tx, table, source, **changes)
        locators[table].append(locator)
        return locator

    for subject, profile, guardian, generation in (
        (adult, "adult", None, 0), (child, "k2", owner, 1),
    ):
        subject_id = str(subject)
        copy("subjects", owner, id=subject_id, profile_class=profile,
             guardian_id=guardian, guardian_generation=generation)
        credential_bytes = b"relational-only-credential:" + subject.bytes
        copy("webauthn_credentials", str(old.id), id=str(uuid4()), subject_id=subject_id,
             credential_id_bytes=credential_bytes,
             credential_id_sha256=hashlib.sha256(credential_bytes).digest())
        local_id = copy("auth_credentials", str(local.passkey_id), id=str(uuid4()), subject_id=subject_id)
        copy("authentication_challenges", str(local.open_passkey.challenge_id),
             id=str(uuid4()), subject_id=subject_id, credential_id=local_id)
        verified_id = copy("authentication_challenges", verified_challenge,
                           id=str(uuid4()), subject_id=subject_id, credential_id=local_id)
        grant_id = copy("authentication_grants", old_grant,
                        id=str(uuid4()), subject_id=subject_id, challenge_id=verified_id)
        loopback = copy("admin_sessions", str(principals[0].admin_session_id),
                        id=str(uuid4()), subject_id=subject_id, auth_grant_id=grant_id)
        lan = copy("admin_sessions", str(principals[2].admin_session_id),
                   id=str(uuid4()), subject_id=subject_id, auth_grant_id=grant_id)
        copy("loopback_session_proofs", b"t" * 32,
             token_sha256=hashlib.sha256(b"relational-token:" + subject.bytes).digest(),
             admin_session_id=loopback)
        copy("lan_admin_sessions", str(principals[2].admin_session_id), admin_session_id=lan)
        proposal_id = copy("action_proposals", str(prepared.record.proposal_id),
                           id=str(uuid4()), subject_id=subject_id, session_id=loopback,
                           admin_session_id=loopback, idempotency_key=str(uuid4()), turn_id=str(uuid4()))
        prepared_id = copy("prepared_mutations", str(prepared.record.id),
                           id=str(uuid4()), admin_session_id=loopback,
                           proposal_id=proposal_id, idempotency_key=str(uuid4()))
        challenge_bytes = hashlib.sha256(b"relational-challenge:" + subject.bytes).digest()
        copy("webauthn_challenges", str(canonical.open_login.id),
             id=str(uuid4()), purpose="step_up", subject_id=subject_id,
             prepared_mutation_id=prepared_id, admin_session_id=loopback,
             idempotency_key=str(uuid4()), session_version=1,
             binding_json=b'{"schema_only":true}', binding_hmac_key_id="schema-only",
             binding_hmac=b"b" * 32, challenge_bytes=challenge_bytes,
             challenge_sha256=hashlib.sha256(challenge_bytes).digest(),
             public_key_options_json=canonical_mapping_bytes({
                 "challenge": base64.urlsafe_b64encode(challenge_bytes).rstrip(b"=").decode("ascii"),
             }))
        copy("local_presence_receipts", str(local.presence.receipt_id),
             id=str(uuid4()), subject_id=subject_id,
             nonce=hashlib.sha256(b"relational-presence:" + subject.bytes).digest())
    assert tx.exec_driver_sql("PRAGMA foreign_key_check").fetchall() == []
    assert all(locators[table] for table in _PRESERVATION_LOCATORS)
    return adult, child, locators


async def _preservation_surfaces(factory, bootstrap, old, local, canonical, prepared, principals, retained_factors):
    # Seed the unrelated relational controls first, through the real original.
    adult, child, locators = await _canonical_sql(
        factory, lambda tx: _seed_unrelated_relational_rows(
            tx, old, local, canonical, prepared, principals,
        ), commit=True,
    )
    locators["auth_credentials"].extend(str(value) for value in retained_factors)
    for number, capability in enumerate(("adult_self_consent", "profile_persona"), 131):
        credential_bytes = b"preserved-owner-nonadmin:" + capability.encode("ascii")
        record = replace(
            old, id=uuid4(), capability=capability, credential_id_bytes=credential_bytes,
            credential_id_sha256=hashlib.sha256(credential_bytes).digest(),
            public_key_cose=_cose_public(ec.derive_private_key(number, ec.SECP256R1())),
            user_handle=hashlib.sha256(f"{HOUSEHOLD_ID}:{OWNER_ID}:1:1".encode("ascii")).digest(),
        )
        async with owner_original(factory) as original:
            await original.webauthn_credentials.insert_in_uow(record)
            await original.commit()
        assert original.transaction_outcome.state == "committed"
        assert original.transaction_outcome.exit_complete and original.terminal_release_complete
        locators["webauthn_credentials"].append(str(record.id))
        credential_id = await bootstrap.provision_credential(
            household_id=HOUSEHOLD_ID, subject_id=OWNER_ID, factor="passkey",
            capability=capability, secret="preserved nonadmin fixture passkey " + capability,
        )
        locators["auth_credentials"].append(str(credential_id))
    return PreservedRelationalRows(
        adult, child, tuple((table, tuple(values)) for table, values in sorted(locators.items())),
    )


def _preservation_rows_in_tx(tx, controls):
    result = []
    for table, locators in controls.locators:
        key = _PRESERVATION_LOCATORS[table]
        rows = tuple(tuple(row) for row in tx.exec_driver_sql(
            f"SELECT * FROM {table} WHERE {key} IN (" + ",".join("?" for _ in locators)
            + f") ORDER BY {key}", locators,
        ).fetchall())
        assert len(rows) == len(locators)
        result.append((table, rows))
    return tuple(result)
```

The raw clones have distinct primary/unique keys and correctly rewired relational
FKs. Action proposal insertion still passes the actual admin-session binding
trigger; generated columns are excluded from insertion. Child authentication/
admin-shaped rows are deliberately only legal stored shapes, not a product
permission claim. No lifecycle column is manually retired. Do not sign these
clones or call their consumers to turn this into another authority matrix.

### Exact opt-in fixture hunks

1. Add `"preservation"` to the existing closed phase set (including any previously
   accepted `"canonical_consumers"` value). Keep all default phases unchanged.
2. At the existing `if phase.startswith("prepared_"):` block, use:

   ```python
   prepared_phase = "prepared_open" if phase == "preservation" else phase
   if prepared_phase.startswith("prepared_"):
       old_prepared = await _old_prepared_surface(
           factory, services, actions, clock, keys, legacy_principals[0], old,
           prepared_phase, monkeypatch,
       )
   ```

3. Immediately after that preparation (and any separately accepted canonical
   opt-in), before `clock.advance(1)` and before the retirement snapshot, add:

   ```python
   preserved_rows = None
   if phase == "preservation":
       assert old_prepared is not None
       preserved_rows = await _canonical_await(factory, _preservation_surfaces(
           factory, bootstrap, old, old_local, old_canonical,
           old_prepared, legacy_principals, (pin_id, code_id, unused_code_id),
       ))
   ```

4. Add `preserved_rows: PreservedRelationalRows | None = None` after existing
   defaulted fields of `LockoutCase`. Append `preserved_rows=preserved_rows` to its
   existing yield call. Do not reorder positional fields or alter the real run,
   RecoveryService factor flow, canonical insertion, audit or counter hooks.

The fixture's genuine prepared-open row makes every one of the eleven families
nonempty. All unrelated rows and retained credentials precede the frozen
snapshot; no authority is introduced after reservation. The chosen phase never
executes its action endpoint or starts a native presence operation.

## 2. Complete tests and exact forwarding fault injection

Append to the main plan's proposed
`tests/integration/storage/test_owner_lockout_transaction.py`. Add imports:

```python
from tuntun_core.adapters.sqlcipher import owner_lockout_repositories as lockout_sql
from tests.fixtures.owner_lockout_custody import (
    owner_custody_for, owner_original, require_owner_observation,
)
from tests.owner_lockout_support import (
    _canonical_await, _canonical_sql, _preservation_rows_in_tx,
)
```

The module already has `pytest`, `UUID`, `utc_storage`,
`SqlOwnerLockoutRepository`, and the `lockout_case` plugin/async marker. Import
`_snapshot_in_uow` from its existing source:

```python
from tests.integration.search.test_search_status_budget_writes import _snapshot_in_uow
```

```python
_RETIREMENT_FAMILIES = (
    "action_proposals", "admin_sessions", "auth_credentials",
    "authentication_challenges", "authentication_grants", "lan_admin_sessions",
    "local_presence_receipts", "loopback_session_proofs", "prepared_mutations",
    "webauthn_challenges", "webauthn_credentials",
)


async def _preservation_observation(case):
    assert case.preserved_rows is not None
    return await _canonical_await(case.factory, _canonical_sql(
        case.factory, lambda tx: _preservation_rows_in_tx(tx, case.preserved_rows),
    ))


def _require_one_finish_original(custody, start, state):
    require_owner_observation(custody)
    issued = custody["originals"][start:]
    assert len(issued) == 1
    original, worker = issued[0]
    assert worker is not None and worker.done()
    assert original.terminal_release_complete
    assert original.transaction_outcome is not None
    assert original.transaction_outcome.state == state
    assert original.transaction_outcome.exit_complete
    return original


async def _require_committed_preservation(case, expected_controls, before):
    async with owner_original(case.factory) as original:
        run = await original.owner_lockout.load_in_uow(case.run_id)
        view = await original.owner_lockout.require_committed_effects_in_uow(run)
        await original.rollback()
    assert original.transaction_outcome.state == "rolled_back"
    assert original.transaction_outcome.exit_complete and original.terminal_release_complete
    assert run.state == "replacement_committed" and view.state == "replacement_committed"
    assert await _preservation_observation(case) == expected_controls
    after = dict(await _canonical_await(case.factory, case.snapshot()))
    for table in ("households", "subjects", "current_owner_authority", "installation_ownership"):
        assert after[table] == before[table]
    assert after["owner_lockout_login_evidence"] == after["owner_lockout_qualifications"] == ()
    assert await _canonical_await(case.factory, case.canonical_counts()) == (1, 1, 2)
    assert case.replacement_insert_calls == 1
    assert case.actions.endpoint.calls == []


@pytest.mark.parametrize("lockout_case", ["preservation"], indirect=True)
async def test_finish_preserves_unrelated_relational_rows_and_owner_nonadmin_credentials(lockout_case):
    case = lockout_case
    assert case.preserved_rows is not None and case.old_prepared is not None
    assert set(case.run.reservation.retirement_intent.counts.model_dump()) == set(_RETIREMENT_FAMILIES)
    assert all(case.run.reservation.retirement_intent.counts.model_dump().values())
    before = dict(await _canonical_await(case.factory, case.snapshot()))
    controls = await _preservation_observation(case)
    assert set(dict(controls)) == {"subjects", *_RETIREMENT_FAMILIES}
    custody = owner_custody_for(case.factory)
    require_owner_observation(custody)
    start = len(custody["originals"])
    result = await _canonical_await(case.factory, case.committer.finish(case.run_id, case.proof))
    _require_one_finish_original(custody, start, "committed")
    assert result.replacement_credential_id == UUID(case.run.reservation.reserved_credential_id)
    await _canonical_await(case.factory, _require_committed_preservation(case, controls, before))
    assert case.factor_validation_calls == 2


@pytest.mark.parametrize("lockout_case", ["preservation"], indirect=True)
@pytest.mark.parametrize("boundary", (*_RETIREMENT_FAMILIES, "receipt_insert"))
async def test_each_retirement_family_and_receipt_failure_rolls_back_before_same_run_retry(
    lockout_case, monkeypatch, boundary,
):
    case = lockout_case
    assert case.preserved_rows is not None and case.old_prepared is not None
    before = await _canonical_await(case.factory, case.snapshot())
    controls = await _preservation_observation(case)
    assert await _canonical_await(case.factory, case.canonical_counts()) == (0, 0, 1)
    primary = RuntimeError("synthetic_after_real_retirement_" + boundary)
    expected = {}
    seen = dict.fromkeys(_RETIREMENT_FAMILIES, 0)
    writes = dict.fromkeys(_RETIREMENT_FAMILIES, 0)
    checkpoint = {}
    real_retire = SqlOwnerLockoutRepository.retire_prior_owner_authority_in_uow
    real_replace = lockout_sql._replace_member_in_tx
    real_insert = lockout_sql._insert_evidence_in_tx

    async def observe_actual_selection(repository, run, selection, **kwargs):
        assert run == case.run and expected == {}
        expected.update(dict.fromkeys(_RETIREMENT_FAMILIES, 0))
        for member in selection.before:
            assert member.kind in expected
            expected[member.kind] += 1
        assert all(expected.values())
        return await real_retire(repository, run, selection, **kwargs)

    def capture_after_actual_write(tx):
        assert checkpoint == {}
        checkpoint["snapshot"] = _snapshot_in_uow(tx)
        checkpoint["final_grant"] = tuple(tx.exec_driver_sql(
            "SELECT consumed_at,revoked_at FROM authentication_grants WHERE id=?",
            (str(case.run.recovery_grant_id),),
        ).one())
        checkpoint["epoch"] = tx.exec_driver_sql(
            "SELECT owner_admin_recovery_generation FROM owner_admin_recovery_epochs "
            "WHERE household_id=? AND owner_subject_id=?",
            (case.run.scope.household_id, case.run.scope.owner_subject_id),
        ).scalar_one()
        checkpoint["replacement_count"] = tx.exec_driver_sql(
            "SELECT count(*) FROM webauthn_credentials WHERE id=?",
            (case.run.reservation.reserved_credential_id,),
        ).scalar_one()
        checkpoint["receipt_count"] = tx.exec_driver_sql(
            "SELECT count(*) FROM owner_lockout_retirement_receipts WHERE run_id=?",
            (str(case.run_id),),
        ).scalar_one()
        checkpoint["recovery_challenge"] = tx.exec_driver_sql(
            "SELECT consumed_at FROM webauthn_challenges WHERE id=?",
            (case.run.reservation.registration_challenge_id,),
        ).scalar_one()
        raise primary

    def replace_then_fail(tx, kind, original, updates):
        # Always forward real full-row CAS and readback before any injection.
        result = real_replace(tx, kind, original, updates)
        assert dict(result) == {**original, **updates}
        seen[kind] += 1
        writes[kind] += int(bool(updates))
        assert seen[kind] <= expected[kind]
        if boundary == kind and seen[kind] == expected[kind]:
            assert writes[kind] > 0
            capture_after_actual_write(tx)
        return result

    def insert_then_fail(tx, table, values):
        result = real_insert(tx, table, values)
        assert table == "owner_lockout_retirement_receipts"
        if boundary == "receipt_insert":
            assert seen == expected and all(writes.values())
            capture_after_actual_write(tx)
        return result

    custody = owner_custody_for(case.factory)
    require_owner_observation(custody)
    start = len(custody["originals"])
    with monkeypatch.context() as injection:
        injection.setattr(SqlOwnerLockoutRepository, "retire_prior_owner_authority_in_uow", observe_actual_selection)
        injection.setattr(lockout_sql, "_replace_member_in_tx", replace_then_fail)
        injection.setattr(lockout_sql, "_insert_evidence_in_tx", insert_then_fail)
        with pytest.raises(RuntimeError) as caught:
            await _canonical_await(case.factory, case.committer.finish(case.run_id, case.proof))
        assert caught.value is primary
    failed_original = _require_one_finish_original(custody, start, "rolled_back")
    assert checkpoint and checkpoint["snapshot"] != before
    assert checkpoint["final_grant"][0] == utc_storage(case.clock.now())
    assert checkpoint["recovery_challenge"] == utc_storage(case.clock.now())
    assert checkpoint["epoch"] == 1 and checkpoint["replacement_count"] == 0
    assert checkpoint["receipt_count"] == int(boundary == "receipt_insert")
    if boundary != "receipt_insert":
        assert seen[boundary] == expected[boundary] and writes[boundary] > 0
    assert case.replacement_insert_calls == 0 and case.factor_validation_calls == 2
    # No observer opens until the failed exact original is fully released.
    assert await _canonical_await(case.factory, case.snapshot()) == before
    assert await _preservation_observation(case) == controls
    assert await _canonical_await(case.factory, case.canonical_counts()) == (0, 0, 1)
    final_grant = await _canonical_await(case.factory, _canonical_sql(
        case.factory, lambda tx: tuple(tx.exec_driver_sql(
            "SELECT consumed_at,revoked_at FROM authentication_grants WHERE id=?",
            (str(case.run.recovery_grant_id),),
        ).one()),
    ))
    assert final_grant == (None, None)
    # Same durable run/factors/candidate; no new reservation, factor verification
    # producer, recovery code, presence receipt, fake receipt or compensating SQL.
    start = len(custody["originals"])
    result = await _canonical_await(case.factory, case.committer.finish(case.run_id, case.proof))
    retried_original = _require_one_finish_original(custody, start, "committed")
    assert retried_original is not failed_original
    assert result.state == "replacement_committed" and result.revision == 4
    await _canonical_await(case.factory, _require_committed_preservation(case, controls, dict(before)))
    assert case.factor_validation_calls == 4 and case.replacement_insert_calls == 1
```

`capture_after_actual_write` observes SQL on the current worker's actual sync
transaction; it never opens a connection or a second owner. Injection occurs
after the **last** selected member of the target family, including any no-op
history members, and requires a real update in that family. Receipt injection
forwards the real authenticated insert and confirms one row inside that same
uncommitted transaction. The exact primary must cross rollback/full exit. No
successful-finalizer repair can satisfy the before/after database comparison.

## 3. Finite qualification and nonclaims

Exactly two new selector paths, source-expanding to thirteen cases:

```text
tests/integration/storage/test_owner_lockout_transaction.py::test_finish_preserves_unrelated_relational_rows_and_owner_nonadmin_credentials
tests/integration/storage/test_owner_lockout_transaction.py::test_each_retirement_family_and_receipt_failure_rolls_back_before_same_run_retry
```

ROOT must collect actual expanded node IDs after accepted staging and run only
those nodes with the already-approved bounded child runner, partitioned into
groups no larger than four (4/4/4/1), each with a 180-second parent bound. Shared
worker waits and cancellation settlement remain ten seconds each. Exact current
source hashes, expanded nodes, terminal child results and unresolved custody
must be recorded by ROOT. No collection or runtime result is claimed here.

Success means these actual rollback/preservation checks pass on the accepted
connected 0026/consumer/finalizer slice. It does not turn schema-only adult/child
rows into verified usable authority, prove public recovery or family setup,
cover Task 4 stale producers/normal-login qualification, or establish a full
recovery drill or project readiness. The broader adoption matrix remains open.
