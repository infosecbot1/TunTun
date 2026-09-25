# Child trial consent: exact accepted-base migration

ROOT proposal. Two full-builder callers/five original cases move to accepted identity_base. Original positive replacement/revocation/current pointers/count and four precise denial reasons remain. Explicit existing direct AuthContext remains a nonfamily test input, never a real passkey grant. Only helper seeds existing child+other adult under current installation owner through owner_original. No native engine/factory, qualified guard, manual cleanup or production change.

## Seed helper (add AFTER test-first missing-helper failure)
```python
async def _seed_base_trial_identity(base):
    """Seed existing subjects, not family creation or passkey authorization."""
    assert base.phase == "identity_base"
    assert base.identity.identity_services is base.services
    assert base.custody["factory"] is base.factory
    base.scope_authority.require_uow_factory(base.factory)
    household_id, guardian_id = base.household_id, base.owner_subject_id
    child_id, other_actor_id = uuid4(), uuid4()
    now = base.clock.now()

    async def seed():
        async with owner_original(base.factory) as original:
            generation = await original.profiles.require_current_owner_guardian_generation(
                household_id, guardian_id, now
            )
            assert generation == 1
            for subject_id, profile_class, guardian, guardian_generation in (
                (child_id, ProfileClass.K2, guardian_id, generation),
                (other_actor_id, ProfileClass.ADULT, None, 0),
            ):
                await original.profiles.insert(
                    Profile(
                        id=subject_id,
                        household_id=household_id,
                        guardian_id=guardian,
                        guardian_generation=guardian_generation,
                        profile_class=profile_class,
                        encrypted_display_label=(
                            base.services.profiles._profile_crypto.seal_display_label(
                                household_id, subject_id, 1, "Existing trial-consent subject"
                            )
                        ),
                        encrypted_persona_traits=None,
                        current_consent_receipt_ids=(),
                        active=True,
                        authority_generation=1,
                        version=1,
                        next_reenrollment_reminder_at=None,
                        created_at=now,
                        updated_at=now,
                    )
                )
            await original.commit()
        assert original.transaction_outcome.state == "committed"
        assert original.transaction_outcome.exit_complete and original.terminal_release_complete

    await _canonical_await(base.factory, seed())
    require_owner_observation(base.custody)
    return household_id, guardian_id, child_id, other_actor_id
```

## Positive test
```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
async def test_real_consent_service_persists_replaces_and_revokes_trial_receipt(
    lockout_case,
) -> None:
    base = lockout_case
    household_id, guardian_id, child_id, _other_actor_id = await _seed_base_trial_identity(base)
    keys, clock, service = base.keys, base.clock, base.services.consents
    first_command = _runtime_grant_command(
        keys,
        household_id=household_id,
        guardian_id=guardian_id,
        child_id=child_id,
        purpose=ConsentPurpose.PRIVATE_BETA_CHILD_TRIAL,
    )
    first = await _canonical_await(
        base.factory, service.grant(first_command, _runtime_auth(first_command, clock.now()))
    )
    reloaded = await _canonical_await(
        base.factory,
        service.require_current(child_id, ConsentPurpose.PRIVATE_BETA_CHILD_TRIAL, clock.now()),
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
    replacement = await _canonical_await(
        base.factory,
        service.grant(replacement_command, _runtime_auth(replacement_command, clock.now())),
    )
    assert replacement.id != first.id
    assert await _canonical_await(
        base.factory,
        service.require_current(
            child_id, ConsentPurpose.PRIVATE_BETA_CHILD_TRIAL, replacement.created_at
        ),
    ) == replacement

    def current_pointers(tx):
        return tx.exec_driver_sql(
            "SELECT current_consent_receipt_ids FROM subjects WHERE id=?", (str(child_id),)
        ).scalar_one()

    current_blob = await _canonical_await(
        base.factory, _canonical_sql(base.factory, current_pointers)
    )
    assert json.loads(bytes(current_blob).decode("ascii")) == [str(replacement.id)]

    revoke_command = _runtime_revoke_command(
        keys,
        household_id=household_id,
        guardian_id=guardian_id,
        child_id=child_id,
        current=replacement,
    )
    revoked = await _canonical_await(
        base.factory, service.revoke(revoke_command, _runtime_auth(revoke_command, clock.now()))
    )
    assert revoked.granted is False
    assert revoked.expires_at == revoked.created_at
    with pytest.raises(ConsentDenied, match="current_consent_required"):
        await _canonical_await(
            base.factory,
            service.require_current(
                child_id, ConsentPurpose.PRIVATE_BETA_CHILD_TRIAL, revoked.created_at
            ),
        )

    def read_final(tx):
        count = tx.exec_driver_sql(
            "SELECT count(*) FROM consent_receipts "
            "WHERE subject_id=? AND purpose='private_beta_child_trial'",
            (str(child_id),),
        ).scalar_one()
        return current_pointers(tx), count

    current_blob, receipt_count = await _canonical_await(
        base.factory, _canonical_sql(base.factory, read_final)
    )
    assert json.loads(bytes(current_blob).decode("ascii")) == []
    assert receipt_count == 3
    require_owner_observation(base.custody)
```

## Negative test
```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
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
    lockout_case,
    mutation: str,
    error: str,
) -> None:
    base = lockout_case
    household_id, guardian_id, child_id, other_actor_id = await _seed_base_trial_identity(base)
    keys, clock, service = base.keys, base.clock, base.services.consents
    command = _runtime_grant_command(
        keys,
        household_id=household_id,
        guardian_id=guardian_id,
        child_id=child_id,
        purpose=ConsentPurpose.PRIVATE_BETA_CHILD_TRIAL,
    )
    receipt = await _canonical_await(
        base.factory, service.grant(command, _runtime_auth(command, clock.now()))
    )

    def invalidate(tx):
        if mutation == "expired":
            changed = tx.exec_driver_sql(
                "UPDATE consent_receipts SET expires_at=? WHERE id=?",
                (utc_storage(clock.now() - timedelta(microseconds=1)), str(receipt.id)),
            ).rowcount
        elif mutation == "corrupt_hmac":
            changed = tx.exec_driver_sql(
                "UPDATE consent_receipts SET receipt_hmac=? WHERE id=?",
                (b"x" * 32, str(receipt.id)),
            ).rowcount
        elif mutation == "stale_generation":
            changed = tx.exec_driver_sql(
                "UPDATE subjects SET guardian_generation=2 WHERE id=?", (str(child_id),)
            ).rowcount
        else:
            assert mutation == "reassigned_guardian"
            changed = tx.exec_driver_sql(
                "UPDATE subjects SET guardian_id=? WHERE id=?",
                (str(other_actor_id), str(child_id)),
            ).rowcount
        assert changed == 1

    await _canonical_await(
        base.factory, _canonical_sql(base.factory, invalidate, commit=True)
    )
    before = await _canonical_await(base.factory, base.snapshot())
    with pytest.raises(ConsentDenied, match=error):
        await _canonical_await(
            base.factory,
            service.require_current(
                child_id, ConsentPurpose.PRIVATE_BETA_CHILD_TRIAL, clock.now()
            ),
        )
    assert await _canonical_await(base.factory, base.snapshot()) == before
    require_owner_observation(base.custody)
```

Existing eight-purpose test is retained unchanged. Remaining schema/ninth-pointer tests stay outside this runtime selection; this is not full-file native acceptance.
