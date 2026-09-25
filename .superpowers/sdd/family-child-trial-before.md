# Child trial consent source baseline

Captured from current worktree before this turn's migration (familyChildTrialBefore functions store, 49,085 characters). Below are the two exact original test bodies including decorators; these are reference text, not executable files.

## Original positive
```python
@pytest.mark.asyncio
async def test_real_consent_service_persists_replaces_and_revokes_trial_receipt(
    migrated_database: MigratedDatabase,
    clock,
) -> None:
    keys = task1_test_identity_keys()
    household_id, guardian_id, child_id, _other_actor_id = _seed_runtime_identity(
        migrated_database,
        clock.now(),
    )
    factory, factory_budget_guard = build_test_task1_accounting_factory(
        migrated_database.engine, clock, keys
    )
    container = build_task1_identity_container(
        factory, clock, keys, budget_guard=factory_budget_guard
    )
    service = container.identity_services.consents
    try:
        first_command = _runtime_grant_command(
            keys,
            household_id=household_id,
            guardian_id=guardian_id,
            child_id=child_id,
            purpose=ConsentPurpose.PRIVATE_BETA_CHILD_TRIAL,
        )
        first = await service.grant(first_command, _runtime_auth(first_command, clock.now()))
        reloaded = await service.require_current(
            child_id,
            ConsentPurpose.PRIVATE_BETA_CHILD_TRIAL,
            clock.now(),
        )
        assert reloaded == first
        assert first.expires_at is None

        replacement_command = _runtime_grant_command(
            keys,
            household_id=household_id,
            guardian_id=guardian_id,
            child_id=child_id,
            purpose=ConsentPurpose.PRIVATE_BETA_CHILD_TRIAL,
            expected_latest_receipt_id=first.id,
        )
        replacement = await service.grant(
            replacement_command,
            _runtime_auth(replacement_command, clock.now()),
        )
        assert replacement.id != first.id
        assert (
            await service.require_current(
                child_id,
                ConsentPurpose.PRIVATE_BETA_CHILD_TRIAL,
                replacement.created_at,
            )
            == replacement
        )
        with migrated_database.engine.connect() as connection:
            current_blob = connection.exec_driver_sql(
                "SELECT current_consent_receipt_ids FROM subjects WHERE id=?",
                (str(child_id),),
            ).scalar_one()
            assert json.loads(bytes(current_blob).decode("ascii")) == [str(replacement.id)]

        revoke_command = _runtime_revoke_command(
            keys,
            household_id=household_id,
            guardian_id=guardian_id,
            child_id=child_id,
            current=replacement,
        )
        revoked = await service.revoke(
            revoke_command,
            _runtime_auth(revoke_command, clock.now()),
        )
        assert revoked.granted is False
        assert revoked.expires_at == revoked.created_at
        with pytest.raises(ConsentDenied, match="current_consent_required"):
            await service.require_current(
                child_id,
                ConsentPurpose.PRIVATE_BETA_CHILD_TRIAL,
                revoked.created_at,
            )
        with migrated_database.engine.connect() as connection:
            current_blob = connection.exec_driver_sql(
                "SELECT current_consent_receipt_ids FROM subjects WHERE id=?",
                (str(child_id),),
            ).scalar_one()
            assert json.loads(bytes(current_blob).decode("ascii")) == []
            assert (
                connection.exec_driver_sql(
                    "SELECT count(*) FROM consent_receipts "
                    "WHERE subject_id=? AND purpose='private_beta_child_trial'",
                    (str(child_id),),
                ).scalar_one()
                == 3
            )
    finally:
        await factory.aclose()

```

## Original four-negative
```python
@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("mutation", "error"),
    [
        ("expired", "current_consent_required"),
        ("corrupt_hmac", "consent_receipt_hmac_invalid"),
        ("stale_generation", "current_primary_guardian_consent_required"),
        ("reassigned_guardian", "current_primary_guardian_consent_required"),
    ],
)
async def test_real_consent_service_rejects_noncurrent_trial_authority(
    migrated_database: MigratedDatabase,
    clock,
    mutation: str,
    error: str,
) -> None:
    keys = task1_test_identity_keys()
    household_id, guardian_id, child_id, other_actor_id = _seed_runtime_identity(
        migrated_database,
        clock.now(),
    )
    factory, factory_budget_guard = build_test_task1_accounting_factory(
        migrated_database.engine, clock, keys
    )
    service = build_task1_identity_container(
        factory, clock, keys, budget_guard=factory_budget_guard
    ).identity_services.consents
    try:
        command = _runtime_grant_command(
            keys,
            household_id=household_id,
            guardian_id=guardian_id,
            child_id=child_id,
            purpose=ConsentPurpose.PRIVATE_BETA_CHILD_TRIAL,
        )
        receipt = await service.grant(command, _runtime_auth(command, clock.now()))
        with migrated_database.engine.begin() as connection:
            if mutation == "expired":
                connection.exec_driver_sql(
                    "UPDATE consent_receipts SET expires_at=? WHERE id=?",
                    (
                        utc_storage(clock.now() - timedelta(microseconds=1)),
                        str(receipt.id),
                    ),
                )
            elif mutation == "corrupt_hmac":
                connection.exec_driver_sql(
                    "UPDATE consent_receipts SET receipt_hmac=? WHERE id=?",
                    (b"x" * 32, str(receipt.id)),
                )
            elif mutation == "stale_generation":
                connection.exec_driver_sql(
                    "UPDATE subjects SET guardian_generation=2 WHERE id=?",
                    (str(child_id),),
                )
            else:
                connection.exec_driver_sql(
                    "UPDATE subjects SET guardian_id=? WHERE id=?",
                    (str(other_actor_id), str(child_id)),
                )

        with pytest.raises(ConsentDenied, match=error):
            await service.require_current(
                child_id,
                ConsentPurpose.PRIVATE_BETA_CHILD_TRIAL,
                clock.now(),
            )
    finally:
        await factory.aclose()

```
