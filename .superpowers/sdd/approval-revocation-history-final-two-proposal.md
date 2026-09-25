# Approval revocation-history final-two source proposal

Source-only exact proposal for the final two legacy-production definitions. This is not implementation or execution authorization. ROOT alone may apply Python/import changes and run verification.

## Pins and dependency

- Current migrated `tests/integration/storage/test_action_approval_revocation_history.py` SHA256: `96ddd9480bf881911c4a7e557dae7d659f6d020cdd46858fae2bc8fd3a47c5b8`.
- Applied ordinary proposal `.superpowers/sdd/approval-revocation-history-ordinary-proposal.md` SHA256: `c8cf9e13732245855017a6481fb874063aa621c9a646b4b82fbcfd5f6307ad37`.
- Accepted design `.superpowers/sdd/approval-revocation-history-design.md` SHA256: `532d507c1b13f9caf74a34b46f48289376e114b56b3111e41500421c5d6658bf`.
- Original shared foreign-owner seed source `tests/integration/actions/test_external_execution.py` SHA256: `23995b0a93da9416f1fbf1940d3c3d6282cf1a203eda529f1e93562bb1a8a73e`.
- Transaction-level subject helper source `tests/integration/data_lifecycle/test_export_delete.py` SHA256: `85aaafe34c17b651bda9cf60b801fbb741646fe4e84b0dfc46e4c40ddc2404b3`.

The current accepted imports, plugin registration, `_accepted_stage`, `_accepted_stored`, canonical wrapper, and custody observation are dependencies. No new import is required: `datetime`, `UTC`, `uuid4`, `utc_storage`, `SimpleNamespace`, `owner_original`, and `_insert_lifecycle_subject` are already imported.

After both replacements, remove only this now-unused import:

```python
from tests.integration.actions.test_external_execution import _seed_owner_authority
```

Do not modify `_seed_owner_authority` in its defining module and never pass `case.custody["engine"]` or any other engine to it. Leave all other current imports, explicit fixture re-exports, and helper definitions unchanged in this proposal.

## Exact local transaction-level foreign-owner helper

Add this helper after `_accepted_stored`:

```python
def _accepted_seed_foreign_owner_in_tx(connection):
    household_id = uuid4()
    subject_id = uuid4()
    device_id = uuid4()
    session_id = uuid4()
    original_now = datetime(2026, 9, 4, 21, 30, tzinfo=UTC)
    connection.exec_driver_sql(
        "INSERT INTO households (id,display_label_ciphertext,timezone,created_at) "
        "VALUES (?,?,?,?)",
        (
            str(household_id),
            b"encrypted-household",
            "Asia/Singapore",
            utc_storage(original_now),
        ),
    )
    connection.exec_driver_sql(
        "INSERT INTO devices "
        "(id,household_id,kind,certificate_fingerprint,signing_public_key,"
        "signing_key_id,last_sequence,paired_at,revoked_at) "
        "VALUES (?,?,?,?,?,?,0,?,NULL)",
        (
            str(device_id),
            str(household_id),
            "reachy-mini",
            f"fixture-{device_id}",
            b"p" * 32,
            "reachy-signing-test-v1",
            utc_storage(original_now),
        ),
    )
    connection.exec_driver_sql(
        "INSERT INTO sessions "
        "(id,household_id,device_id,state,speaker_subject_id,opened_at,"
        "last_activity_at,closed_at) VALUES (?,?,?,?,?,?,?,NULL)",
        (
            str(session_id),
            str(household_id),
            str(device_id),
            "active",
            str(subject_id),
            utc_storage(original_now),
            utc_storage(original_now),
        ),
    )
    connection.exec_driver_sql(
        "INSERT INTO subjects "
        "(id,household_id,guardian_id,guardian_generation,profile_class,"
        "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
        "active,authority_generation,version,next_reenrollment_reminder_at,"
        "created_at,updated_at,revoked_at) "
        "VALUES (?,?,NULL,0,'owner',?,NULL,?,1,?,1,NULL,?,?,NULL)",
        (
            str(subject_id),
            str(household_id),
            b"encrypted-owner-label-fixture-v1",
            b"[]",
            7,
            utc_storage(original_now),
            utc_storage(original_now),
        ),
    )
    connection.exec_driver_sql(
        "INSERT INTO current_owner_authority "
        "(household_id,subject_id,owner_generation,changed_at) VALUES (?,?,?,?)",
        (
            str(household_id),
            str(subject_id),
            7,
            utc_storage(original_now),
        ),
    )
    return household_id, subject_id, session_id
```

This is the original seed expressed at the transaction boundary: four fresh UUIDs, exactly five inserts in the original order, generation seven in both authority locations, and the original fixed `2026-09-04T21:30:00+00:00` time passed through `utc_storage`. It deliberately does not normalize timestamps to `h.clock.now()`. Only three detached UUID values return from the native callback; the device UUID is persisted but does not escape, matching the original helper. No connection, cursor, result, transaction, UoW, engine, factory, or authority object escapes.

## Exact replacement: scope, generation, status, and no backfill

Replace the complete original definition with:

```python
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_exact_scope_generation_and_status_selection_without_backfill(lockout_case):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        h = production
        older = await _accepted_stage(h, generation=6)
        equal = await _accepted_stage(h, generation=7)
        legacy = await _accepted_stage(h)
        expired = await _accepted_stage(h)
        executed = await _accepted_stage(h)
        newer = await _accepted_stage(h, generation=8)
        actorless = await _accepted_stage(h, actorless=True)
        other_actor = uuid4()
        async with owner_original(h.factory) as uow:
            await uow.run_sync(
                lambda tx: _insert_lifecycle_subject(
                    tx,
                    household_id=h.household,
                    subject_id=other_actor,
                    authority_generation=7,
                )
            )
            await uow.commit()
        peer = SimpleNamespace(**(vars(h) | {"actor": other_actor}))
        peer_request = await _accepted_stage(peer)
        async with owner_original(h.factory) as uow:
            household, actor, session = await uow.run_sync(
                _accepted_seed_foreign_owner_in_tx
            )
            await uow.commit()
        elsewhere = SimpleNamespace(
            **(vars(h) | {"household": household, "actor": actor, "session": session})
        )
        other_household = await _accepted_stage(elsewhere)
        excluded = (legacy, expired, executed, newer, actorless, peer_request, other_household)
        baseline = await _accepted_stored(h)
        async with owner_original(h.factory) as uow:
            try:

                def configure(tx):
                    tx.exec_driver_sql(
                        "DELETE FROM action_approval_request_evidence WHERE request_id=?",
                        (str(legacy[0].proposal_id),),
                    )
                    tx.exec_driver_sql(
                        "UPDATE action_proposals SET approval_evidence_format=0 WHERE id=?",
                        (str(legacy[0].proposal_id),),
                    )
                    tx.exec_driver_sql(
                        "UPDATE action_proposals SET status='expired' WHERE id=?",
                        (str(expired[0].proposal_id),),
                    )

                await uow.run_sync(configure)
                # Exact real receipt storage/transition; not a provider execution claim.
                receipt = h.runtime.action_receipts.executed(
                    executed[0].validated, provider_name="test"
                )
                await uow.action_receipts.add_or_get_exact(receipt)
                await uow.action_proposals.mark_executed(
                    executed[0].proposal_id, receipt.receipt_id
                )
                before = await uow.run_sync(_snapshot)
                await _close(h, uow)
                after = await uow.run_sync(_snapshot)
                assert after[:2] == before[:2]  # source/status and all request bytes unchanged
                events = _opened_events(after[2])
                assert set(events) == {
                    (item[0].proposal_id, "closure") for item in (older, equal)
                }
                for item in (older, equal):
                    closure = events[(item[0].proposal_id, "closure")]
                    assert closure.cause == "subject_revoked" and closure.actor_subject_id is None
                    assert closure.closed_at == h.clock.now() + timedelta(seconds=2)
                    assert (
                        closure.request_commitment
                        == support._signer().seal_request(item[1]).commitment
                    )
                assert all((item[0].proposal_id, "closure") not in events for item in excluded)
                assert {row[0]: row[4] for row in after[0]}[
                    str(equal[0].proposal_id)
                ] == "pending"
                # Closure is historical metadata, never a current-generation admission bypass.
                with pytest.raises(
                    PermissionError, match="current_subject_authority_required"
                ):
                    await h.runtime.action_proposals.require_pending_current_in_uow(
                        uow, equal[0].proposal_id, equal[0].validated.binding
                    )
            finally:
                await uow.rollback()
        assert await _accepted_stored(h) == baseline

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
```

The peer subject insert and foreign-owner five-row seed each run on their own exact owned original and really commit before dependent staging. The main configure/receipt/closure/admission interval remains one exact original with its original unconditional rollback. All original membership, bytes, status, closure, commitment, and current-authority oracles remain in their original semantic order.

## Exact replacement: production builder injects matching closure keys

Replace the complete original definition with:

```python
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_production_identity_builder_injects_matching_action_closure_keys(lockout_case):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        h = production
        staged, request, _ = await _accepted_stage(h)
        credential_id = uuid4()

        def insert_credential(tx):
            tx.exec_driver_sql(
                "INSERT INTO auth_credentials "
                "(id,household_id,subject_id,factor,capability,verifier_key_id,verifier_scheme,"
                "verifier_salt,verifier_hmac,active,authority_generation,version,created_at,"
                "revoked_at,failed_attempts,throttle_until,last_failed_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,1,?,1,?,NULL,0,NULL,NULL)",
                (
                    str(credential_id),
                    str(h.household),
                    str(h.actor),
                    "passkey",
                    "owner_admin",
                    "closure-builder-auth-v1",
                    "hmac-sha256",
                    b"",
                    b"v" * 32,
                    request.actor_authority_generation,
                    utc_storage(h.clock.now()),
                ),
            )

        async with owner_original(h.factory) as uow:
            await uow.run_sync(insert_credential)
            await uow.commit()
        baseline_evidence = await _accepted_stored(h)
        async with owner_original(h.factory) as uow:
            try:
                baseline_auth = await uow.run_sync(
                    lambda tx: tuple(
                        tx.exec_driver_sql(
                            "SELECT active,revoked_at FROM auth_credentials WHERE id=?",
                            (str(credential_id),),
                        ).one()
                    )
                )
            finally:
                await uow.rollback()
        handler = h.identity.transactional_subject_revocation_handlers["action_authorities"]

        async with owner_original(h.factory) as uow:
            try:
                await handler.revoke_in_uow(
                    uow,
                    household_id=h.household,
                    subject_id=h.actor,
                    through_generation=request.actor_authority_generation,
                    reason="owner_replaced",
                    now=h.clock.now(),
                )
                after_evidence = await uow.run_sync(_snapshot)
                auth_after = await uow.run_sync(
                    lambda tx: tuple(
                        tx.exec_driver_sql(
                            "SELECT active,revoked_at FROM auth_credentials WHERE id=?",
                            (str(credential_id),),
                        ).one()
                    )
                )
                closure = _opened_events(after_evidence[2])[(staged.proposal_id, "closure")]
                assert closure.key == request.key
                assert (
                    closure.request_commitment
                    == support._signer().seal_request(request).commitment
                )
                assert closure.closed_at == h.clock.now()
                assert auth_after == (0, utc_storage(h.clock.now()))
            finally:
                await uow.rollback()

        assert await _accepted_stored(h) == baseline_evidence
        async with owner_original(h.factory) as uow:
            try:
                assert (
                    await uow.run_sync(
                        lambda tx: tuple(
                            tx.exec_driver_sql(
                                "SELECT active,revoked_at FROM auth_credentials WHERE id=?",
                                (str(credential_id),),
                            ).one()
                        )
                    )
                    == baseline_auth
                )
            finally:
                await uow.rollback()

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
```

The credential insert callback returns `None`, so no SQLAlchemy result crosses the native boundary; its owned original really commits. Baseline authentication, handler mutation/readback, final evidence, and final authentication checks use separate owned intervals matching the original transaction boundaries. The public handler remains the exact `production.identity.transactional_subject_revocation_handlers["action_authorities"]`; no handler, signer, authority, factory, engine, or repository is replaced.

## Capability and application boundary

Both cases use the already accepted single full production inside one canonical exercise and allocate every direct original on that exercise's task. The local foreign-owner helper adds test data only; it does not create a factory, engine, authority, facade, lifecycle primitive, worker, retry, timeout, or cleanup rule. Returned foreign IDs are detached UUID values.

Apply only the one local helper, the two complete definition replacements, and removal of the now-unused `_seed_owner_authority` import. Do not alter shared seed code, current accepted helpers, fixture re-exports, SQL data, fixed foreign timestamps, generation values, matrix counts, public staging/revocation calls, exception scopes, commit/rollback order, or full-byte/authentication oracles. This document makes no source-edit, Python, static-analysis, native-test, runtime, or Git claim.
