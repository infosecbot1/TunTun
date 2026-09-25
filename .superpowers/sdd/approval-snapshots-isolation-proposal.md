# Exact snapshot isolation and schema rollback proposal

Complete Markdown-only proposal for **2 definitions / 2 original cases**. ROOT approved the minor same-factory foreign-seed route and explicit accepted `initial_time` adaptation. No implementation, Python/imports, statics, collection, native execution or Git operations performed.

## Pins and scope

- Current snapshots: `e590568ebc3b1728655e0bde7af8fc6cb9ac68cd8d5e71cc4092774edc54433d`.
- Original external seed/clock: `23995b0a93da9416f1fbf1940d3c3d6282cf1a203eda529f1e93562bb1a8a73e`.
- Accepted producer: `7b3bc4fa730e7f0313a2bb136205eafa464b3cb6a331bef3a8337064a3617b36`.
- Support/custody: `17f33038a19355005a14e558b9919acc3f9529a259861ff662f33c0466edeabc` / `329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97`.
- Approved source design: `approval-snapshots-next-two-design.md`, `0ed456be82dd0de926c9e90768de1ef14f14de2ae9242bcc01546576c6066f6b`.

No imports or plugin changes. Keep every existing accepted/shared helper unchanged, including `_source_request_bytes`, `_seed_owner_authority` and its import. Only add the following accepted-local foreign seed, and replace the original selected two definitions.

## Complete accepted-local foreign seed

Insert after `_accepted_snapshot_read`. Four original UUID allocations, five original INSERTs and parameter values are preserved. The original `_OWNER_GENERATION` constant is spelled as its exact value 7. The sole data adaptation is all original `_NOW` timestamp references becoming the existing accepted `production.initial_time`. No already-composed clock is changed.

```python
async def _accepted_snapshot_seed_other_household(production) -> tuple[UUID, UUID, UUID]:
    household_id = uuid4()
    subject_id = uuid4()
    device_id = uuid4()
    session_id = uuid4()
    initial_time = production.initial_time

    def seed(connection):
        connection.exec_driver_sql(
            "INSERT INTO households (id,display_label_ciphertext,timezone,created_at) "
            "VALUES (?,?,?,?)",
            (
                str(household_id),
                b"encrypted-household",
                "Asia/Singapore",
                utc_storage(initial_time),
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
                utc_storage(initial_time),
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
                utc_storage(initial_time),
                utc_storage(initial_time),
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
                utc_storage(initial_time),
                utc_storage(initial_time),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO current_owner_authority "
            "(household_id,subject_id,owner_generation,changed_at) VALUES (?,?,?,?)",
            (
                str(household_id),
                str(subject_id),
                7,
                utc_storage(initial_time),
            ),
        )

    await lockout_support._canonical_sql(production.factory, seed, commit=True)
    return household_id, subject_id, session_id
```

## Complete selected replacements

Replace `test_other_household_candidates_are_not_included` at original L594 and `test_outer_version_two_is_rejected_by_real_schema_not_simulated` at original L719.

```python
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_other_household_candidates_are_not_included(lockout_case):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        own = await _accepted_snapshot_stage_action(production)
        household, actor, session = await _accepted_snapshot_seed_other_household(production)
        other = SimpleNamespace(**vars(production))
        other.household, other.actor, other.session = household, actor, session
        foreign = await _accepted_snapshot_stage_action(other)
        first, _, _, verified = await _accepted_snapshot_read(production)
        assert {row["request_id"] for row in _rows(first, "action")} == {own.proposal_id}
        assert foreign.proposal_id not in {request.key.request_id for request in verified.requests}

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_outer_version_two_is_rejected_by_real_schema_not_simulated(lockout_case):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        action = await _accepted_snapshot_stage_action(production)
        await _accepted_snapshot_read(production)
        before = await lockout_support._canonical_sql(
            production.factory,
            lambda tx: _source_request_bytes(tx, action.proposal_id),
        )
        async with owner_original(production.factory) as uow:
            try:

                def violate(tx):
                    row = tx.exec_driver_sql(
                        "SELECT payload,key_id,mac FROM action_approval_request_evidence "
                        "WHERE request_id=?",
                        (str(action.proposal_id),),
                    ).one()
                    tx.exec_driver_sql(
                        "DELETE FROM action_approval_request_evidence WHERE request_id=?",
                        (str(action.proposal_id),),
                    )
                    tx.exec_driver_sql(
                        "INSERT INTO action_approval_request_evidence "
                        "(request_id,request_version,payload,key_id,mac) VALUES (?,2,?,?,?)",
                        (str(action.proposal_id), row[0], row[1], row[2]),
                    )

                with pytest.raises(IntegrityError):
                    await uow.run_sync(violate)
            finally:
                await uow.rollback()
        outcome = uow.transaction_outcome
        assert outcome is not None and outcome.state == "rolled_back"
        assert outcome.exit_complete and uow.terminal_release_complete
        after = await lockout_support._canonical_sql(
            production.factory,
            lambda tx: _source_request_bytes(tx, action.proposal_id),
        )
        assert after == before
        await _accepted_snapshot_read(production)

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)

```

## Preservation report

**Foreign household.** Four UUIDs stay household, subject, device, session. SQL remains household, device, session, subject, current_owner_authority in that order and one committed transaction. Labels, timezone, reachy device fields/signing bytes, session state/speaker, owner profile/generation/version, empty consent list, current-owner generation7 and all NULL/zero/one literals remain exact. The synchronous seed callback returns None; the async helper returns only the three original IDs after committed original release. This is an additional household seed on the existing graph, not another graph or authority constructor.

Own action stages before foreign seed. Foreign seed commits before foreign action stages. The original namespace copy and only household/actor/session overrides remain. Actual accepted provenance/public stage succeeds for both, followed by actual own-household snapshot verification. Both original assertions are textually retained, including the foreign verified-ID exclusion. No fabricated action, grant, context verifier or denied foreign staging substitutes for this witness.

**Schema rollback.** Original staging and positive full read remain. Both complete byte snapshots call unchanged `_source_request_bytes`, including its two original SELECT * queries, through owned default rollback readers. Full nested tuples are materialized within the native callback. No projection, row filtering, normalization or alternate equality oracle is introduced.

The exact original failed callback retains SELECT payload/key/mac, DELETE, then literal version2 INSERT with its original row bindings. The local Row does not escape the callback. `pytest.raises(IntegrityError)` surrounds only the real `uow.run_sync(violate)`, inside the same explicit owned original. Original finally rollback remains unconditional. Added terminal-state assertions run after actual owned exit; the DELETE is rolled back with the failed INSERT. Final complete-byte equality retains the original oracle through named detached `after`; the final successful real snapshot read is preserved. No commit=True substitution, expected-error broadening or fake schema denial occurs.

**Ownership and limits.** Both replacements retain one case each, select the existing guest-services base, and compose full True identity/action-memory once inside one canonical exercise. All subsequent seed/read/write callbacks use the same factory. Existing accepted stage/read wrappers and ownership APIs are unchanged. Each worker settles before end observation. No engine proxy, second factory, registry phase, production policy, FK disabling, observer, provider/enrollment execution, new native cleanup authority or manual close/unlink is proposed.

Other accepted cases and deferred snapshot consumers remain untouched. ROOT alone retains application, exact independent review, static checks and genuine two-case execution. This artifact makes no new runtime-success claim.

