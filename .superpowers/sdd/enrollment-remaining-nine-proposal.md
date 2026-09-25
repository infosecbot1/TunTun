# Remaining same-factory enrollment tests implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans for application. ROOT alone applies Python and executes any Python/import/static/pytest/native work. This agent authored source-only Markdown.

**Goal:** Migrate exactly the remaining nine original same-factory enrollment definitions / ten parameter cases to the verified accepted qualification-and-seed path while preserving all original test oracles.

**Architecture:** Reuse existing `lockout_case[reservation_inputs]`, `qualified_family` once before each later canonical exercise, and the already-applied `_seed_qualified_child_face_consent`. Keep direct synthetic AuthContext service entry, existing service mutation scopes, and direct repository originals where the original uses them. Replace raw engine SQL with closed-data callbacks on the same owned factory; retain the sole existing fixture closer.

**Tech Stack:** Existing pytest async/indirect fixtures, genuine offline recovery qualification, actual enrollment services/repositories and installation mutation scope, owner/canonical original helpers.

## Global constraints

- Source baseline: `tests/integration/identity/test_enrollment_sql.py` SHA-256 `88471b45b94d38ace58c882754cb206a5e8fef8b28841ce22d226015acd57fbf`.
- Workdir: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.
- Modify only the nine complete decorated definitions shown below. **No helper, import, plugin, first-roundtrip, production, fixture, native-lifetime or ownership change.**
- Entirely exclude `test_sql_enrollment_expected_template_id_survives_reopened_factory_and_transitions`. Its two factories and original helper/import needs remain unchanged. Do not delete builder imports or the legacy seed helper.
- Preserve every original assertion, state/ID mutation, exception type/match (including the broad missing-template RuntimeError), explicit commit-after-denial or rollback, timing offset and durable query.
- Existing AuthContext/child/template metadata remain explicitly synthetic direct-service test inputs. Genuine current recovery qualification comes from the existing actual qualification prefix, never from that context or a fake allow path.
- Existing qualification helper owns multiple tracked workers; call it once outside the later single tracked exercise. SQL callbacks within that exercise use `_canonical_sql` directly, not a nested `_canonical_await`.
- No Python/import/runtime/native/Git/network/install/cleanup operation by this agent. ROOT runs any approved verification. No new engine/factory, local close, lease, scope, native owner, current-owner rewrite, qualification row or fake verifier.
- Do not assume a combined 100-case selection fits one 180-second supervisor cap. Use separate bounded partitions and retain the same timeout/cleanup controls; do not extend them to obtain success.

## Preserved oracle map

| Original definition (short suffix) | Cases | Original tested transaction outcome and oracle |
| --- | ---: | --- |
| `approve_requires_calibrating_state` | 2 | requested/capturing; exact ownership RuntimeError; rollback |
| `rejects_non_staged_expired_template` | 1 | clock−1 minute creation, clock−1 second expiry; exact scope EnrollmentDenied; rollback |
| `null_expected_template_id_cannot_begin_capture` | 1 | committed NULL expected ID; exact required-ID RuntimeError; rollback; durable requested |
| `null_expected_template_id_cannot_mark_calibrating` | 1 | committed capturing+NULL ID; exact required-ID RuntimeError; rollback; durable capturing |
| `same_session_substituted_template_uuid_cannot_approve` | 1 | wrong UUID; exact scope EnrollmentDenied; **commit**; calibrating + expiry None |
| `approve_rejects_same_session_wrong_template_uuid` | 1 | direct repository wrong UUID; exact ownership RuntimeError; **commit**; calibrating + expiry None |
| `approval_missing_template_is_atomic` | 1 | no template INSERT; **broad RuntimeError**, then **commit**; durable calibrating |
| `legacy_null_expected_template_id_fails_closed` | 1 | committed calibrating+NULL ID, original returned template ID; exact scope EnrollmentDenied; rollback |
| `template_from_prior_session_cannot_approve_reopened_enrollment` | 1 | two requests, one factory/qualification; first scope commit, second scope exact scope EnrollmentDenied + rollback |

Source self-check: all 18 original explicit assertion lines across these nine definitions are retained; each original raises clause and each ordered `await uow.commit()/rollback()` sequence matches exactly. Each proposed definition invokes `qualified_family` once; the last invokes direct enrollment request twice and all others once. These are source facts, not runtime results.

## Application and verification steps

- [ ] ROOT preserves baseline `88471b45…` and independently reviews the nine exact replacements, especially raw-repository versus service-scope boundaries.
- [ ] Replace only each matching complete decorated definition with its block below. Existing imports/plugin and verified helpers already supply every referenced name. Keep the excluded factory-reopen definition and every helper/first-singleton span byte-identical.
- [ ] ROOT runs existing static checks and exact whole-file reconstruction/preservation checks. Top-level count remains 19 definitions: no global helper is added or removed. Only nine of them change.
- [ ] ROOT runs the bounded partitions below under the existing approved supervision. These existing test migrations reuse an already test-first-verified helper; do not run unsafe legacy owners solely to invent an additional RED. Preserve any actual failure at its true stage.
- [ ] ROOT records each partition's terminal result and source pin, then separately chooses its final regression partitions. Do not sum overlapping first-singleton/baseline/final runs, call source checks runtime passes, or claim all enrollment tests migrated.

## Complete decorated replacements

No shared-helper body is repeated here. Each block replaces only the matching original definition, including its decorators and signature.

### 1. Repository approval requires calibrating state — two cases

Keep both original `state` values. Only the capturing case commits the original raw state UPDATE. The direct repository approval remains in a raw owned original, expects the exact original ownership error and explicitly rolls back.

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["reservation_inputs"], indirect=True)
@pytest.mark.parametrize("state", ("requested", "capturing"))
async def test_sql_enrollment_repository_approve_requires_calibrating_state(
    lockout_case,
    monkeypatch,
    state: str,
) -> None:
    from tests.fixtures import owner_lockout_family as family_support

    case = lockout_case
    ready = await family_support.qualified_family(case, monkeypatch)

    async def exercise():
        keys = task1_test_identity_keys()
        clock = case.clock
        services = case.services
        custody = custody_support.owner_custody_for(case.factory)
        assert custody["factory"] is case.factory
        services.authentication.require_uow_factory(case.factory)
        services.enrollment_mutations.mutation_scope.require_uow_factory(case.factory)
        household_id, owner_id, child_id, consent = await _seed_qualified_child_face_consent(
            case, ready, keys
        )
        command = _enrollment_request(keys, household_id, owner_id, child_id, consent.id)
        session = await services.enrollments.request(
            command,
            _owner_passkey_auth(owner_id, command.action_binding, clock.now()),
        )
        if state == "capturing":

            def set_enrollment_state(connection):
                connection.exec_driver_sql(
                    "UPDATE enrollment_sessions SET state='capturing' WHERE id=?",
                    (str(session.id),),
                )

            await lockout_support._canonical_sql(case.factory, set_enrollment_state, commit=True)

        template_id = session.synthetic_template_id
        assert template_id is not None

        async with custody_support.owner_original(case.factory) as uow:
            await _insert_staged_template(
                uow,
                template_id=template_id,
                enrollment_session_id=session.id,
                subject_id=child_id,
                consent_id=consent.id,
                created_at=clock.now(),
            )
            with pytest.raises(RuntimeError, match="enrollment_approval_lost_ownership"):
                await uow.enrollments.approve(
                    session.id,
                    (template_id,),
                    None,
                    None,
                    clock.now(),
                )
            await uow.rollback()

    await lockout_support._canonical_await(case.factory, exercise())
```

### 2. Expired staged template is rejected

Keep real service capture/calibrate, expected template ID, creation at clock minus one minute and expiry at clock minus one second. Preserve exact EnrollmentDenied match and rollback.

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["reservation_inputs"], indirect=True)
async def test_sql_enrollment_rejects_non_staged_expired_template(
    lockout_case,
    monkeypatch,
) -> None:
    from tests.fixtures import owner_lockout_family as family_support

    case = lockout_case
    ready = await family_support.qualified_family(case, monkeypatch)

    async def exercise():
        keys = task1_test_identity_keys()
        clock = case.clock
        services = case.services
        custody = custody_support.owner_custody_for(case.factory)
        assert custody["factory"] is case.factory
        services.authentication.require_uow_factory(case.factory)
        services.enrollment_mutations.mutation_scope.require_uow_factory(case.factory)
        household_id, owner_id, child_id, consent = await _seed_qualified_child_face_consent(
            case, ready, keys
        )
        command = _enrollment_request(keys, household_id, owner_id, child_id, consent.id)
        session = await services.enrollments.request(
            command,
            _owner_passkey_auth(owner_id, command.action_binding, clock.now()),
        )
        template_id = session.synthetic_template_id
        assert template_id is not None

        async with services.enrollment_mutations.mutation_scope.open() as uow:
            await services.enrollments.begin_capture_in_uow(uow, session.id)
            await services.enrollments.mark_calibrating_in_uow(uow, session.id)
            await _insert_staged_template(
                uow,
                template_id=template_id,
                enrollment_session_id=session.id,
                subject_id=child_id,
                consent_id=consent.id,
                created_at=clock.now() - timedelta(minutes=1),
                expires_at=clock.now() - timedelta(seconds=1),
            )
            with pytest.raises(EnrollmentDenied, match="enrollment_template_scope_mismatch"):
                await services.enrollments.complete_in_uow(
                    uow,
                    session.id,
                    (template_id,),
                    consent,
                    clock.now(),
                )
            await uow.rollback()

    await lockout_support._canonical_await(case.factory, exercise())
```

### 3. Null expected template cannot begin capture

Commit the exact original synthetic_template_id=NULL update before entering the service scope. Preserve exact RuntimeError match, rollback, and durable requested state.

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["reservation_inputs"], indirect=True)
async def test_sql_null_expected_template_id_cannot_begin_capture(
    lockout_case,
    monkeypatch,
) -> None:
    from tests.fixtures import owner_lockout_family as family_support

    case = lockout_case
    ready = await family_support.qualified_family(case, monkeypatch)

    async def exercise():
        keys = task1_test_identity_keys()
        clock = case.clock
        services = case.services
        custody = custody_support.owner_custody_for(case.factory)
        assert custody["factory"] is case.factory
        services.authentication.require_uow_factory(case.factory)
        services.enrollment_mutations.mutation_scope.require_uow_factory(case.factory)
        household_id, owner_id, child_id, consent = await _seed_qualified_child_face_consent(
            case, ready, keys
        )
        command = _enrollment_request(keys, household_id, owner_id, child_id, consent.id)
        session = await services.enrollments.request(
            command,
            _owner_passkey_auth(owner_id, command.action_binding, clock.now()),
        )
        assert session.synthetic_template_id is not None

        def set_enrollment_state(connection):
            connection.exec_driver_sql(
                "UPDATE enrollment_sessions SET synthetic_template_id=NULL WHERE id=?",
                (str(session.id),),
            )

        await lockout_support._canonical_sql(case.factory, set_enrollment_state, commit=True)

        async with services.enrollment_mutations.mutation_scope.open() as uow:
            with pytest.raises(RuntimeError, match="enrollment_expected_template_required"):
                await services.enrollments.begin_capture_in_uow(
                    uow,
                    session.id,
                )
            await uow.rollback()

        def read_persisted(connection):
            persisted = connection.exec_driver_sql(
                "SELECT state FROM enrollment_sessions WHERE id=?",
                (str(session.id),),
            ).scalar_one()
            return persisted

        persisted = await lockout_support._canonical_sql(case.factory, read_persisted)

        assert persisted == "requested"

    await lockout_support._canonical_await(case.factory, exercise())
```

### 4. Null expected template cannot mark calibrating

Commit the exact original capturing+NULL update. Preserve exact RuntimeError match, rollback, and durable capturing state.

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["reservation_inputs"], indirect=True)
async def test_sql_null_expected_template_id_cannot_mark_calibrating(
    lockout_case,
    monkeypatch,
) -> None:
    from tests.fixtures import owner_lockout_family as family_support

    case = lockout_case
    ready = await family_support.qualified_family(case, monkeypatch)

    async def exercise():
        keys = task1_test_identity_keys()
        clock = case.clock
        services = case.services
        custody = custody_support.owner_custody_for(case.factory)
        assert custody["factory"] is case.factory
        services.authentication.require_uow_factory(case.factory)
        services.enrollment_mutations.mutation_scope.require_uow_factory(case.factory)
        household_id, owner_id, child_id, consent = await _seed_qualified_child_face_consent(
            case, ready, keys
        )
        command = _enrollment_request(keys, household_id, owner_id, child_id, consent.id)
        session = await services.enrollments.request(
            command,
            _owner_passkey_auth(owner_id, command.action_binding, clock.now()),
        )
        assert session.synthetic_template_id is not None

        def set_enrollment_state(connection):
            connection.exec_driver_sql(
                "UPDATE enrollment_sessions SET state='capturing', synthetic_template_id=NULL "
                "WHERE id=?",
                (str(session.id),),
            )

        await lockout_support._canonical_sql(case.factory, set_enrollment_state, commit=True)

        async with services.enrollment_mutations.mutation_scope.open() as uow:
            with pytest.raises(RuntimeError, match="enrollment_expected_template_required"):
                await services.enrollments.mark_calibrating_in_uow(
                    uow,
                    session.id,
                )
            await uow.rollback()

        def read_persisted(connection):
            persisted = connection.exec_driver_sql(
                "SELECT state FROM enrollment_sessions WHERE id=?",
                (str(session.id),),
            ).scalar_one()
            return persisted

        persisted = await lockout_support._canonical_sql(case.factory, read_persisted)

        assert persisted == "capturing"

    await lockout_support._canonical_await(case.factory, exercise())
```

### 5. Service rejects same-session substituted template UUID

Keep distinct wrong UUID and same-session staged metadata. Catch the same EnrollmentDenied, then deliberately commit. Both durable calibrating state and wrong-template expiry None remain.

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["reservation_inputs"], indirect=True)
async def test_sql_same_session_substituted_template_uuid_cannot_approve(
    lockout_case,
    monkeypatch,
) -> None:
    from tests.fixtures import owner_lockout_family as family_support

    case = lockout_case
    ready = await family_support.qualified_family(case, monkeypatch)

    async def exercise():
        keys = task1_test_identity_keys()
        clock = case.clock
        services = case.services
        custody = custody_support.owner_custody_for(case.factory)
        assert custody["factory"] is case.factory
        services.authentication.require_uow_factory(case.factory)
        services.enrollment_mutations.mutation_scope.require_uow_factory(case.factory)
        household_id, owner_id, child_id, consent = await _seed_qualified_child_face_consent(
            case, ready, keys
        )
        command = _enrollment_request(keys, household_id, owner_id, child_id, consent.id)
        session = await services.enrollments.request(
            command,
            _owner_passkey_auth(owner_id, command.action_binding, clock.now()),
        )
        expected_template_id = session.synthetic_template_id
        assert expected_template_id is not None
        wrong_template_id = uuid4()
        assert wrong_template_id != expected_template_id

        async with services.enrollment_mutations.mutation_scope.open() as uow:
            await services.enrollments.begin_capture_in_uow(uow, session.id)
            await services.enrollments.mark_calibrating_in_uow(uow, session.id)
            await _insert_staged_template(
                uow,
                template_id=wrong_template_id,
                enrollment_session_id=session.id,
                subject_id=child_id,
                consent_id=consent.id,
                created_at=clock.now(),
            )
            with pytest.raises(EnrollmentDenied, match="enrollment_template_scope_mismatch"):
                await services.enrollments.complete_in_uow(
                    uow,
                    session.id,
                    (wrong_template_id,),
                    consent,
                    clock.now(),
                )
            await uow.commit()

        def read_persisted(connection):
            persisted = connection.exec_driver_sql(
                "SELECT state FROM enrollment_sessions WHERE id=?",
                (str(session.id),),
            ).scalar_one()
            wrong_template_expiry = connection.exec_driver_sql(
                "SELECT expires_at FROM biometric_templates WHERE id=?",
                (str(wrong_template_id),),
            ).scalar_one()
            return persisted, wrong_template_expiry

        persisted, wrong_template_expiry = await lockout_support._canonical_sql(
            case.factory, read_persisted
        )

        assert persisted == "calibrating"
        assert wrong_template_expiry is None

    await lockout_support._canonical_await(case.factory, exercise())
```

### 6. Repository rejects same-session wrong template UUID

Keep direct repository transitions/approve, distinct wrong UUID and same-session staged metadata. Catch exact ownership RuntimeError, then deliberately commit. Both durable assertions remain.

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["reservation_inputs"], indirect=True)
async def test_sql_enrollment_repository_approve_rejects_same_session_wrong_template_uuid(
    lockout_case,
    monkeypatch,
) -> None:
    from tests.fixtures import owner_lockout_family as family_support

    case = lockout_case
    ready = await family_support.qualified_family(case, monkeypatch)

    async def exercise():
        keys = task1_test_identity_keys()
        clock = case.clock
        services = case.services
        custody = custody_support.owner_custody_for(case.factory)
        assert custody["factory"] is case.factory
        services.authentication.require_uow_factory(case.factory)
        services.enrollment_mutations.mutation_scope.require_uow_factory(case.factory)
        household_id, owner_id, child_id, consent = await _seed_qualified_child_face_consent(
            case, ready, keys
        )
        command = _enrollment_request(keys, household_id, owner_id, child_id, consent.id)
        session = await services.enrollments.request(
            command,
            _owner_passkey_auth(owner_id, command.action_binding, clock.now()),
        )
        expected_template_id = session.synthetic_template_id
        assert expected_template_id is not None
        wrong_template_id = uuid4()
        assert wrong_template_id != expected_template_id

        async with custody_support.owner_original(case.factory) as uow:
            await uow.enrollments.begin_capture(session.id, clock.now())
            await uow.enrollments.mark_calibrating(session.id, clock.now())
            await _insert_staged_template(
                uow,
                template_id=wrong_template_id,
                enrollment_session_id=session.id,
                subject_id=child_id,
                consent_id=consent.id,
                created_at=clock.now(),
            )
            with pytest.raises(RuntimeError, match="enrollment_approval_lost_ownership"):
                await uow.enrollments.approve(
                    session.id,
                    (wrong_template_id,),
                    None,
                    None,
                    clock.now(),
                )
            await uow.commit()

        def read_persisted(connection):
            persisted = connection.exec_driver_sql(
                "SELECT state FROM enrollment_sessions WHERE id=?",
                (str(session.id),),
            ).scalar_one()
            wrong_template_expiry = connection.exec_driver_sql(
                "SELECT expires_at FROM biometric_templates WHERE id=?",
                (str(wrong_template_id),),
            ).scalar_one()
            return persisted, wrong_template_expiry

        persisted, wrong_template_expiry = await lockout_support._canonical_sql(
            case.factory, read_persisted
        )

        assert persisted == "calibrating"
        assert wrong_template_expiry is None

    await lockout_support._canonical_await(case.factory, exercise())
```

### 7. Repository missing-template approval stays atomic

Do not insert a template. Keep the original **broad** `pytest.raises(RuntimeError)` without adding a match. Deliberately commit after the denial and assert durable calibrating state.

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["reservation_inputs"], indirect=True)
async def test_sql_enrollment_repository_approval_missing_template_is_atomic(
    lockout_case,
    monkeypatch,
) -> None:
    from tests.fixtures import owner_lockout_family as family_support

    case = lockout_case
    ready = await family_support.qualified_family(case, monkeypatch)

    async def exercise():
        keys = task1_test_identity_keys()
        clock = case.clock
        services = case.services
        custody = custody_support.owner_custody_for(case.factory)
        assert custody["factory"] is case.factory
        services.authentication.require_uow_factory(case.factory)
        services.enrollment_mutations.mutation_scope.require_uow_factory(case.factory)
        household_id, owner_id, child_id, consent = await _seed_qualified_child_face_consent(
            case, ready, keys
        )
        command = _enrollment_request(keys, household_id, owner_id, child_id, consent.id)
        session = await services.enrollments.request(
            command,
            _owner_passkey_auth(owner_id, command.action_binding, clock.now()),
        )
        expected_template_id = session.synthetic_template_id
        assert expected_template_id is not None

        async with custody_support.owner_original(case.factory) as uow:
            await uow.enrollments.begin_capture(session.id, clock.now())
            await uow.enrollments.mark_calibrating(session.id, clock.now())
            with pytest.raises(RuntimeError):
                await uow.enrollments.approve(
                    session.id,
                    (expected_template_id,),
                    None,
                    None,
                    clock.now(),
                )
            await uow.commit()

        def read_persisted(connection):
            persisted = connection.exec_driver_sql(
                "SELECT state FROM enrollment_sessions WHERE id=?",
                (str(session.id),),
            ).scalar_one()
            return persisted

        persisted = await lockout_support._canonical_sql(case.factory, read_persisted)

        assert persisted == "calibrating"

    await lockout_support._canonical_await(case.factory, exercise())
```

### 8. Legacy null expected template fails closed

Commit the original calibrating+NULL database state while retaining the originally returned session/template object. Insert that original ID in the service scope; preserve exact EnrollmentDenied and rollback.

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["reservation_inputs"], indirect=True)
async def test_sql_legacy_null_expected_template_id_fails_closed(
    lockout_case,
    monkeypatch,
) -> None:
    from tests.fixtures import owner_lockout_family as family_support

    case = lockout_case
    ready = await family_support.qualified_family(case, monkeypatch)

    async def exercise():
        keys = task1_test_identity_keys()
        clock = case.clock
        services = case.services
        custody = custody_support.owner_custody_for(case.factory)
        assert custody["factory"] is case.factory
        services.authentication.require_uow_factory(case.factory)
        services.enrollment_mutations.mutation_scope.require_uow_factory(case.factory)
        household_id, owner_id, child_id, consent = await _seed_qualified_child_face_consent(
            case, ready, keys
        )
        command = _enrollment_request(keys, household_id, owner_id, child_id, consent.id)
        session = await services.enrollments.request(
            command,
            _owner_passkey_auth(owner_id, command.action_binding, clock.now()),
        )
        assert session.synthetic_template_id is not None

        def set_enrollment_state(connection):
            connection.exec_driver_sql(
                "UPDATE enrollment_sessions SET state='calibrating', synthetic_template_id=NULL "
                "WHERE id=?",
                (str(session.id),),
            )

        await lockout_support._canonical_sql(case.factory, set_enrollment_state, commit=True)

        async with services.enrollment_mutations.mutation_scope.open() as uow:
            await _insert_staged_template(
                uow,
                template_id=session.synthetic_template_id,
                enrollment_session_id=session.id,
                subject_id=child_id,
                consent_id=consent.id,
                created_at=clock.now(),
            )
            with pytest.raises(EnrollmentDenied, match="enrollment_template_scope_mismatch"):
                await services.enrollments.complete_in_uow(
                    uow,
                    session.id,
                    (session.synthetic_template_id,),
                    consent,
                    clock.now(),
                )
            await uow.rollback()

    await lockout_support._canonical_await(case.factory, exercise())
```

### 9. Prior-session template cannot approve a second enrollment

This is the original two-request **same-factory** case, not the excluded factory-reopen test. Qualify/seed only once; commit the first session/template preparation, issue the second original command and fresh synthetic auth, pass the first template ID to second completion, preserve exact EnrollmentDenied and roll back the second transition scope.

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["reservation_inputs"], indirect=True)
async def test_sql_template_from_prior_session_cannot_approve_reopened_enrollment(
    lockout_case,
    monkeypatch,
) -> None:
    from tests.fixtures import owner_lockout_family as family_support

    case = lockout_case
    ready = await family_support.qualified_family(case, monkeypatch)

    async def exercise():
        keys = task1_test_identity_keys()
        clock = case.clock
        services = case.services
        custody = custody_support.owner_custody_for(case.factory)
        assert custody["factory"] is case.factory
        services.authentication.require_uow_factory(case.factory)
        services.enrollment_mutations.mutation_scope.require_uow_factory(case.factory)
        household_id, owner_id, child_id, consent = await _seed_qualified_child_face_consent(
            case, ready, keys
        )
        first_command = _enrollment_request(
            keys,
            household_id,
            owner_id,
            child_id,
            consent.id,
        )
        first_session = await services.enrollments.request(
            first_command,
            _owner_passkey_auth(owner_id, first_command.action_binding, clock.now()),
        )
        first_template_id = first_session.synthetic_template_id
        assert first_template_id is not None

        async with services.enrollment_mutations.mutation_scope.open() as uow:
            await services.enrollments.begin_capture_in_uow(
                uow,
                first_session.id,
            )
            await services.enrollments.mark_calibrating_in_uow(
                uow,
                first_session.id,
            )
            await _insert_staged_template(
                uow,
                template_id=first_template_id,
                enrollment_session_id=first_session.id,
                subject_id=child_id,
                consent_id=consent.id,
                created_at=clock.now(),
            )
            await uow.commit()

        second_command = _enrollment_request(
            keys,
            household_id,
            owner_id,
            child_id,
            consent.id,
        )
        second_session = await services.enrollments.request(
            second_command,
            _owner_passkey_auth(owner_id, second_command.action_binding, clock.now()),
        )

        async with services.enrollment_mutations.mutation_scope.open() as uow:
            await services.enrollments.begin_capture_in_uow(
                uow,
                second_session.id,
            )
            await services.enrollments.mark_calibrating_in_uow(
                uow,
                second_session.id,
            )
            with pytest.raises(EnrollmentDenied, match="enrollment_template_scope_mismatch"):
                await services.enrollments.complete_in_uow(
                    uow,
                    second_session.id,
                    (first_template_id,),
                    consent,
                    clock.now(),
                )
            await uow.rollback()

    await lockout_support._canonical_await(case.factory, exercise())
```

## ROOT-only bounded runtime selection

Each of the following blocks is **selector arguments for the existing approved 180-second supervisor**, not authorization to run unsupervised native pytest. Run partitions separately and serially with their own already-approved scratch path/terminal record; reduce a partition if ROOT's measured duration requires it. No assumption of an upper bound follows from the earlier single-case duration. Do not run the full module, since the actual factory-reopen case is deliberately excluded.

**Partition A: four definitions / five cases** (state matrix, expired template, both null-transition paths):

```text
tests/integration/identity/test_enrollment_sql.py::test_sql_enrollment_repository_approve_requires_calibrating_state
tests/integration/identity/test_enrollment_sql.py::test_sql_enrollment_rejects_non_staged_expired_template
tests/integration/identity/test_enrollment_sql.py::test_sql_null_expected_template_id_cannot_begin_capture
tests/integration/identity/test_enrollment_sql.py::test_sql_null_expected_template_id_cannot_mark_calibrating
```

**Partition B: three definitions / three cases** (commit-after-denial paths):

```text
tests/integration/identity/test_enrollment_sql.py::test_sql_same_session_substituted_template_uuid_cannot_approve
tests/integration/identity/test_enrollment_sql.py::test_sql_enrollment_repository_approve_rejects_same_session_wrong_template_uuid
tests/integration/identity/test_enrollment_sql.py::test_sql_enrollment_repository_approval_missing_template_is_atomic
```

**Partition C: two definitions / two cases** (legacy-null completion and two-request same-factory path):

```text
tests/integration/identity/test_enrollment_sql.py::test_sql_legacy_null_expected_template_id_fails_closed
tests/integration/identity/test_enrollment_sql.py::test_sql_template_from_prior_session_cannot_approve_reopened_enrollment
```

## Current API, data boundary and limitation check

The proposal uses only the already verified APIs from the first singleton. `services.enrollments.request(command, auth)` opens its own genuine installation mutation scope and current family-qualification guard; no raw original is open around it. Services' capture/calibrate/complete calls remain inside their original mutation scope. Direct repository approval tests instead retain raw-original semantics via `custody_support.owner_original(case.factory)`; they do not accidentally acquire a different service mutation authority merely to exercise repository failures.

Each former engine UPDATE is now the exact same statement/parameters in a None-returning synchronous callback, committed before the tested scope just as the original engine transaction was. Each former raw durable read executes its exact SELECT(s), materializes the scalar(s), and returns only a builtin scalar or tuple. No database result, model, iterator or deferred object crosses that callback boundary. The existing request/seed helpers handle the deliberate qualified household/owner remapping and current real HMAC consent; their bodies are untouched.

The original service/repository distinction, first-request effects, template IDs, consent, fake-clock offsets and terminal transaction operations remain. In particular, a failed approval followed by commit is not changed to rollback, and the two-request case is not confused with a second factory. No extra state/durability assertion is invented to broaden the original matrix.

No fresh grant consumption, coordinator path, live biometrics, authorized child creation, actual factory reopen, search custody or full delivery result is claimed. The proposed nine migrations remove their nine full-builder expressions, leaving the excluded reopen definition's one full-builder call (and its distinct reopened base-factory call) intact. Runtime remains entirely unverified for this proposed batch; full goal stays active.

