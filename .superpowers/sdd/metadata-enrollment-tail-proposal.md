# Remaining enrollment metadata tests — source-only proposal

## Scope and prerequisites

Replace exactly the six complete decorated definitions below in `tests/integration/storage/test_owner_metadata_views.py`: **six definitions / thirteen original cases**. The frozen source read for these originals is **d5abcf60bf0ee06c8a5ede8efef91b2d31fa5d98c9a2bbd5fd2420215929daf7**. ROOT alone applies Python and runs checks; this proposal performs no Python/import/runtime/native/Git/network/source edit or cleanup.

This slice requires the existing `_accepted_profile` and the exact `_accepted_enrollment` from `metadata-enrollment-first-proposal.md` to be applied coherently first. Do not duplicate either helper or intentionally omit a prerequisite to manufacture a RED. Both helpers own `_canonical_sql` only, so their calls below are wrapped by sequential outer `_canonical_await` setup workers. The reader/revocation/corruption exercises each run in one separate tracked worker. There are no nested workers, new timeouts, bulk commits, native owners or factories.

No import, production, shared fixture, neighboring test or legacy helper changes are proposed. Existing imports already provide `owner_original`, `_canonical_await`, `_canonical_sql`, `Any`, `UUID`, `uuid4`, `timedelta`, `pytest`, `importlib`, `ProfileClass`, `ProfileFilter`, `ProfileCrypto`, `utc_storage` and `auth`. Keep legacy `Runtime`, `runtime`, `_profile`, `_enrollment` and their imports for a separate complete caller/retirement audit; this proposal does not remove them.

The setup retains the original synthetic historical receipt/enrollment/template rows, including intentionally unreadable payload and non-authentic receipt bytes. It proves actual authenticated metadata reads, stored relationship validation, real repository revocation and read-only preservation—not successful family enrollment, consent authorization or WebAuthn ceremony. The accepted fixture's real current owner/session authority and sole lifetime remain unchanged. All original absolute times remain anchored at `auth._NOW`, which matches this accepted fixture's start; no clock replacement, backwards movement or guessed clock API is used.

## 1. Real template revocation — one case

```python
@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
async def test_revoked_template_suppresses_both_schedule_fields(
    persona_metadata_runtime: Any,
) -> None:
    rt = persona_metadata_runtime
    assert importlib.util.find_spec(MODULE) is not None, "owner metadata reader is required"
    reader = importlib.import_module(MODULE).SqlOwnerMetadataReader(
        household_id=rt.household,
        async_uow_factory=rt.factory,
        clock=rt.clock,
        keys=rt.keys,
        authority=rt.service,
    )
    subject = await _canonical_await(rt.factory, _accepted_profile(rt, "k2"))
    enrollment, _, _ = await _canonical_await(rt.factory, _accepted_enrollment(rt, subject))

    async def exercise() -> None:
        before = await reader.enrollment(rt.context, enrollment)
        async with owner_original(rt.factory) as uow:
            revoked = await uow.biometric_templates.revoke_subject_modality(
                subject, "face", auth._NOW + timedelta(minutes=2)
            )
            assert len(revoked) == 1
            await uow.commit()
        after = await reader.enrollment(rt.context, enrollment)
        assert after.state == before.state == "approved"
        assert after.closed_at == before.closed_at
        assert after.next_reenrollment_reminder_at is after.biometric_hard_expires_at is None

    await _canonical_await(rt.factory, exercise())
```

The actual repository signature is `revoke_subject_modality(subject_id, modality, now)` and returns a tuple of real `BiometricTemplate` records. This uses that existing method, not a direct SQL substitute. The original exactly-one result, explicit commit and successful read-before/read-after predicates remain intact; the owned original exits before the second reader call.

## 2. Foreign household scope — one case

```python
@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
async def test_scoped_cross_household_rows_are_unavailable(
    persona_metadata_runtime: Any,
) -> None:
    rt = persona_metadata_runtime
    assert importlib.util.find_spec(MODULE) is not None, "owner metadata reader is required"
    reader = importlib.import_module(MODULE).SqlOwnerMetadataReader(
        household_id=rt.household,
        async_uow_factory=rt.factory,
        clock=rt.clock,
        keys=rt.keys,
        authority=rt.service,
    )
    foreign = uuid4()

    def insert_household(tx: Any) -> None:
        tx.exec_driver_sql(
            "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
            "VALUES(?,?,'Asia/Singapore',?)",
            (str(foreign), b"synthetic", utc_storage(auth._NOW)),
        )

    await _canonical_await(
        rt.factory, _canonical_sql(rt.factory, insert_household, commit=True)
    )
    subject = await _canonical_await(rt.factory, _accepted_profile(rt, household=foreign))
    enrollment, _, _ = await _canonical_await(
        rt.factory,
        _accepted_enrollment(rt, subject, state="requested", child=False, linked=False),
    )

    async def exercise() -> None:
        for run in (
            lambda: reader.profile(rt.context, subject),
            lambda: reader.enrollment(rt.context, enrollment),
            lambda: reader.enrollment(rt.context, uuid4()),
        ):
            with pytest.raises(PermissionError, match="owner_metadata_unavailable"):
                await run()
        page = await reader.profiles(rt.context, ProfileFilter(profile_class=ProfileClass.ADULT))
        assert page.profiles == ()

    await _canonical_await(rt.factory, exercise())
```

Preserve all three original setup commits: household, foreign adult profile, requested unlinked enrollment. In particular, `_accepted_enrollment` retains the original receipt household/actor from `rt`; do not repair this intentionally foreign-subject relational seed or add a foreign authority. All three denials and the empty in-scope adult page survive.

## 3. Malformed stored times and UUID — eight cases

```python
@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
@pytest.mark.parametrize(
    "state,field,value",
    [
        ("requested", "closed_at", "2026-09-05T12:01:00.000000Z"),
        ("cancelled", "closed_at", None),
        ("approved", "closed_at", "2026-09-05T12:11:00.000000Z"),
        ("cancelled", "closed_at", "2026-09-05T12:11:00.000000Z"),
        ("expired", "closed_at", "2026-09-05T12:09:00.000000Z"),
        ("requested", "expires_at", "2026-09-05T11:59:00.000000Z"),
        ("requested", "created_at", "2026-02-31T12:00:00.000000Z"),
        ("requested", "synthetic_template_id", "zzzzzzzz-zzzz-zzzz-zzzz-zzzzzzzzzzzz"),
    ],
)
async def test_enrollment_invalid_stored_times_and_uuid(
    persona_metadata_runtime: Any, state: str, field: str, value: str | None
) -> None:
    rt = persona_metadata_runtime
    assert importlib.util.find_spec(MODULE) is not None, "owner metadata reader is required"
    reader = importlib.import_module(MODULE).SqlOwnerMetadataReader(
        household_id=rt.household,
        async_uow_factory=rt.factory,
        clock=rt.clock,
        keys=rt.keys,
        authority=rt.service,
    )
    subject = await _canonical_await(rt.factory, _accepted_profile(rt))
    enrollment, _, _ = await _canonical_await(
        rt.factory,
        _accepted_enrollment(rt, subject, state=state, child=False, linked=state == "approved"),
    )

    async def exercise() -> None:
        def mutate(tx: Any) -> None:
            tx.exec_driver_sql(
                f"UPDATE enrollment_sessions SET {field}=? WHERE id=?", (value, str(enrollment))
            )

        await _canonical_sql(rt.factory, mutate, commit=True)
        with pytest.raises(PermissionError, match="owner_metadata_unavailable"):
            await reader.enrollment(rt.context, enrollment)

    await _canonical_await(rt.factory, exercise())
```

The parameter decorator is copied exactly, including null, invalid-calendar, boundary-time and malformed-UUID inputs. The dynamic field name still comes solely from the same finite literal parameter matrix. Profile and enrollment remain separate commits, followed by a committed corruption before the actual reader denial.

## 4. Extra backlink, then bad revocation — one case

```python
@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
async def test_enrollment_extra_backlink_and_bad_revocation_fail(
    persona_metadata_runtime: Any,
) -> None:
    rt = persona_metadata_runtime
    assert importlib.util.find_spec(MODULE) is not None, "owner metadata reader is required"
    reader = importlib.import_module(MODULE).SqlOwnerMetadataReader(
        household_id=rt.household,
        async_uow_factory=rt.factory,
        clock=rt.clock,
        keys=rt.keys,
        authority=rt.service,
    )
    subject = await _canonical_await(rt.factory, _accepted_profile(rt, "k2"))
    enrollment, template, _ = await _canonical_await(
        rt.factory, _accepted_enrollment(rt, subject)
    )
    _, extra, _ = await _canonical_await(rt.factory, _accepted_enrollment(rt, subject, offset=1))

    async def exercise() -> None:
        def add_backlink(tx: Any) -> None:
            tx.exec_driver_sql(
                "UPDATE biometric_templates SET enrollment_session_id=? WHERE id=?",
                (str(enrollment), str(extra)),
            )

        await _canonical_sql(rt.factory, add_backlink, commit=True)
        with pytest.raises(PermissionError, match="owner_metadata_unavailable"):
            await reader.enrollment(rt.context, enrollment)

        def revoke_too_early(tx: Any) -> None:
            tx.exec_driver_sql("DELETE FROM biometric_templates WHERE id=?", (str(extra),))
            tx.exec_driver_sql(
                "UPDATE biometric_templates SET revoked_at=? WHERE id=?",
                (utc_storage(auth._NOW), str(template)),
            )

        await _canonical_sql(rt.factory, revoke_too_early, commit=True)
        with pytest.raises(PermissionError, match="owner_metadata_unavailable"):
            await reader.enrollment(rt.context, enrollment)

    await _canonical_await(rt.factory, exercise())
```

The second enrollment retains its one-second offset and distinct IDs. The duplicate-backlink commit/read occurs first. Only afterward does a separate transaction delete precisely the extra template and set the original template's too-early revocation time, followed by the second denial. The original two statements in the latter transaction remain atomic; neither denial is replaced by an authority failure or collapsed into the other's final state.

## 5. Decoder tripwires and complete eight-table preservation — one case

```python
@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
async def test_enrollment_never_calls_payload_decoders_and_preserves_all_rows(
    persona_metadata_runtime: Any, monkeypatch: Any
) -> None:
    from tuntun_core.adapters.identity.face_template_crypto import SqlCipherFaceTemplateCodec

    rt = persona_metadata_runtime
    assert importlib.util.find_spec(MODULE) is not None, "owner metadata reader is required"
    reader = importlib.import_module(MODULE).SqlOwnerMetadataReader(
        household_id=rt.household,
        async_uow_factory=rt.factory,
        clock=rt.clock,
        keys=rt.keys,
        authority=rt.service,
    )
    subject = await _canonical_await(rt.factory, _accepted_profile(rt, "n1"))
    enrollment, _, _ = await _canonical_await(rt.factory, _accepted_enrollment(rt, subject))
    tables = (
        "subjects",
        "enrollment_sessions",
        "biometric_templates",
        "consent_receipts",
        "admin_sessions",
        "webauthn_credentials",
        "webauthn_session_authorities",
        "audit_receipts",
    )

    def snapshot(tx: Any) -> tuple[tuple[tuple[Any, ...], ...], ...]:
        return tuple(
            tuple(
                tuple(row)
                for row in tx.exec_driver_sql(f"SELECT * FROM {table} ORDER BY 1").fetchall()
            )
            for table in tables
        )

    async def exercise() -> None:
        def forbidden(*args: Any, **kwargs: Any) -> None:
            pytest.fail("metadata read invoked a payload decoder")

        monkeypatch.setattr(ProfileCrypto, "open_traits", forbidden)
        monkeypatch.setattr(ProfileCrypto, "open_display_label", forbidden)
        monkeypatch.setattr(SqlCipherFaceTemplateCodec, "decrypted_face_template", forbidden)
        before = await _canonical_sql(rt.factory, snapshot)
        await reader.enrollment(rt.context, enrollment)
        assert await _canonical_sql(rt.factory, snapshot) == before

    await _canonical_await(rt.factory, exercise())
```

Both snapshots still select **every column of every row**, in the exact original eight-table order and `ORDER BY 1` row order. The only representation change is SQLAlchemy Row/list containers to nested builtin tuples, fully materialized inside the owned SQL callback; no cursor, Row, transaction or native handle crosses it. There is no new projection, row filter or omitted table. Each snapshot rolls back and exits before the next operation. All three original payload-decoder tripwires surround both snapshots and the successful real enrollment read. Existing accepted installation/session rows are included in both snapshots rather than filtered out.

## 6. Adult expiry, then template created after approval — one case

```python
@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
async def test_unexpected_adult_expiry_and_template_creation_after_approval_fail(
    persona_metadata_runtime: Any,
) -> None:
    rt = persona_metadata_runtime
    assert importlib.util.find_spec(MODULE) is not None, "owner metadata reader is required"
    reader = importlib.import_module(MODULE).SqlOwnerMetadataReader(
        household_id=rt.household,
        async_uow_factory=rt.factory,
        clock=rt.clock,
        keys=rt.keys,
        authority=rt.service,
    )
    subject = await _canonical_await(rt.factory, _accepted_profile(rt))
    enrollment, template, _ = await _canonical_await(
        rt.factory, _accepted_enrollment(rt, subject, child=True)
    )

    async def exercise() -> None:
        with pytest.raises(PermissionError, match="owner_metadata_unavailable"):
            await reader.enrollment(rt.context, enrollment)

        def mutate(tx: Any) -> None:
            tx.exec_driver_sql(
                "UPDATE biometric_templates SET expires_at=NULL,created_at=? WHERE id=?",
                (utc_storage(auth._NOW + timedelta(minutes=2)), str(template)),
            )

        await _canonical_sql(rt.factory, mutate, commit=True)
        with pytest.raises(PermissionError, match="owner_metadata_unavailable"):
            await reader.enrollment(rt.context, enrollment)

    await _canonical_await(rt.factory, exercise())
```

The subject remains an adult while `child=True` intentionally seeds the unexpected expiry; do not change its class. The first denial precedes any corruption. The original committed update then removes expiry but changes template creation to two minutes after `auth._NOW`, later than the original one-minute approval, yielding the second exact denial.

## Preservation map and finite ROOT verification

| Definition | Original cases | Preserved semantic boundary |
| --- | ---: | --- |
| `test_revoked_template_suppresses_both_schedule_fields` | 1 | Child seed; actual repository result count 1; explicit revocation commit at +2 minutes; approved state/closed time retained; both schedules null. |
| `test_scoped_cross_household_rows_are_unavailable` | 1 | Exact foreign-household SQL; separate foreign profile and requested/unlinked enrollment commits; three unavailable requests; empty adult page. |
| `test_enrollment_invalid_stored_times_and_uuid` | 8 | Unchanged complete parameter list and dynamic update; conditional approved-template link; exact unavailable error. |
| `test_enrollment_extra_backlink_and_bad_revocation_fail` | 1 | Separate offset enrollment; committed backlink denial; then exact delete plus early-revocation commit and denial. |
| `test_enrollment_never_calls_payload_decoders_and_preserves_all_rows` | 1 | All three decoder traps; one successful reader call; eight complete ordered table snapshots with unchanged scalar data. |
| `test_unexpected_adult_expiry_and_template_creation_after_approval_fail` | 1 | Adult/unexpected child expiry denial; later committed null-expiry/+2-minute creation update; second denial. |

ROOT's finite focused selection is the six exact definition selectors below, which expand to **13 cases**, not 13 new scenarios. Keep this result distinct from overlapping first-36 or cumulative regression runs:

```text
tests/integration/storage/test_owner_metadata_views.py::test_revoked_template_suppresses_both_schedule_fields
tests/integration/storage/test_owner_metadata_views.py::test_scoped_cross_household_rows_are_unavailable
tests/integration/storage/test_owner_metadata_views.py::test_enrollment_invalid_stored_times_and_uuid
tests/integration/storage/test_owner_metadata_views.py::test_enrollment_extra_backlink_and_bad_revocation_fail
tests/integration/storage/test_owner_metadata_views.py::test_enrollment_never_calls_payload_decoders_and_preserves_all_rows
tests/integration/storage/test_owner_metadata_views.py::test_unexpected_adult_expiry_and_template_creation_after_approval_fail
```

After coherent prerequisites and these replacements, ROOT should compare exact untouched source regions, verify formatting/static checks, collect the expected 13 cases and run only accepted selectors using the existing root-only native supervision. Any genuine runtime failure must be retained and diagnosed; this proposal claims no observed RED/GREEN and does not require a deliberately missing-helper failure. Recompute remaining legacy callers separately, without retiring the helper/fixture within this slice.

Source checks: current `_canonical_await` starts/settles the tracked worker with its existing ten-second wait; `_canonical_sql` enters `owner_original`, explicitly commits or rolls back, checks terminal transaction outcome and returns only callback data. Real `revoke_subject_modality` remains in `identity_repositories.py`; the actual owner metadata reader and current authority are composed exactly as existing accepted tests. No capture/session/native-drainage capability, process binding, family guard bypass or extra cleanup seam is introduced.
