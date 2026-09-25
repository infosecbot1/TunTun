# Metadata enrollment states and corruption Implementation Plan

> **For agentic workers:** ROOT alone applies Python and executes the reviewed steps using the existing subagent-driven/executing-plan workflow. This is a source-only proposal; no Python/import/runtime/native/Git/network/source edit or cleanup was performed by its author. ROOT's specified artifact location and execution restrictions override skill defaults.

**Goal:** Move exactly the 24 historical-enrollment metadata cases and 12 corrupt-approved-enrollment cases onto the existing accepted identity-base owner, preserving every original seed transaction, relational input and assertion.

**Architecture:** Reuse `persona_metadata_runtime` and the auth-pagination successor's `_accepted_profile`. Add one exact async counterpart of legacy `_enrollment`, which owns only `_canonical_sql`, and invoke setup helpers in sequential outer canonical workers. A separate bounded exercise performs each real reader check. The accepted fixture remains the sole factory/native/engine/file finalizer.

**Tech Stack:** Existing pytest indirect `lockout_case[identity_base]`, actual metadata reader/current owner authority, SQLCipher owned originals and canonical SQL callbacks. No new phase, service, factory, authority, native owner or dependency.

## Global constraints and dependency

- Target only `tests/integration/storage/test_owner_metadata_views.py`. Add `_accepted_enrollment`; replace only the two complete decorated definitions below. Leave legacy `_enrollment`, `_profile`, `runtime`, every other enrollment test, and all accepted neighboring tests unchanged.
- This is a successor to `metadata-auth-pagination-proposal.md` **6a48794dbddacf534793357613eb7ffc35e02b2d2e086193d7c8881c1072f79d**, which supplies `_accepted_profile(rt, profile_class="adult", *, label=LABEL, household=None, subject=None, active=1, revoked=None)` and the module-level `_canonical_sql` import. ROOT must apply/verify that coherent predecessor before this slice; do not duplicate its helper or manufacture a failure by omitting this prerequisite.
- Original helper/two test bodies were read from metadata **eb0dd82349d06e5e0b2c5d39b94f66829600e78c175fcc6d2b242e113e897da0**. Auth-pagination changes only its disjoint block/helper/imports. ROOT must repin/reconstruct the resulting current module before applying this next slice.
- Existing imports already supply `Any`, `UUID`, `uuid4`, `timedelta`, `pytest`, `importlib`, `utc_storage`, `auth`, `_canonical_await` and `consent_support`; predecessor supplies `_canonical_sql`. No new import is required by this proposal.
- These are **synthetic historical metadata rows**, including deliberately non-authentic receipt HMAC/payload bytes. They do not prove successful consent authorization, biometric enrollment, family qualification or payload decryption. Real read authority and real SQL/structural checks remain mandatory. The separate accepted genuine child-approval/expiry test remains unchanged.

## 1. Add the complete helper after the unchanged legacy `_enrollment`

Only the function name/async ownership wrapper and `rt` annotation differ from the legacy helper. All arguments/defaults, UUID allocation expressions, SQL strings, tuple values, time expressions, linked-template condition and returned identifier order remain identical. The three related inserts still commit in **one transaction**, separate from the profile insertion and any later corruption. The SQL callback returns `None`; only the async helper returns its three already-held UUIDs after the original has committed and exited.

```python
async def _accepted_enrollment(
    rt: Any,
    subject: UUID,
    *,
    state: str = "approved",
    modality: str = "face",
    child: bool = True,
    days: int = 180,
    offset: int = 0,
    linked: bool = True,
) -> tuple[UUID, UUID, UUID]:
    enrollment, template, consent = uuid4(), uuid4(), uuid4()
    created = auth._NOW + timedelta(seconds=offset)
    expiry = created + timedelta(minutes=10)
    closed = expiry if state == "expired" else created + timedelta(minutes=1)

    def insert(tx: Any) -> None:
        tx.exec_driver_sql(
            "INSERT INTO consent_receipts (id,household_id,subject_id,actor_id,guardian_id,"
            "guardian_generation,purpose,granted,policy_version,disclosure_version,commitment_key_id,"
            "receipt_hmac,created_at,expires_at) "
            "VALUES(?,?,?,?,NULL,NULL,?,1,'p','d','k',?,?,NULL)",
            (
                str(consent),
                str(rt.household),
                str(subject),
                str(rt.owner),
                modality,
                b"c" * 32,
                utc_storage(created),
            ),
        )
        tx.exec_driver_sql(
            "INSERT INTO enrollment_sessions (id,subject_id,modality,state,auth_receipt_id,"
            "consent_receipt_id,reenrollment_days,created_at,expires_at,closed_at,"
            "synthetic_template_id) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (
                str(enrollment),
                str(subject),
                modality,
                state,
                str(uuid4()),
                str(consent),
                days,
                utc_storage(created),
                utc_storage(expiry),
                utc_storage(closed) if state in {"approved", "cancelled", "expired"} else None,
                str(template) if linked else None,
            ),
        )
        if linked:
            tx.exec_driver_sql(
                "INSERT INTO biometric_templates (id,subject_id,modality,model_version,ciphertext,"
                "nonce,wrapped_dek,root_key_id,consent_receipt_id,created_at,expires_at,revoked_at,"
                "enrollment_session_id) VALUES(?,?,?,?,?,?,?,?,?,?,?,NULL,?)",
                (
                    str(template),
                    str(subject),
                    modality,
                    str(template),
                    b"not-read",
                    b"not-read",
                    b"not-read",
                    "not-read",
                    str(consent),
                    utc_storage(created),
                    utc_storage(closed + timedelta(days=365))
                    if child and state == "approved"
                    else None,
                    str(enrollment),
                ),
            )

    await _canonical_sql(rt.factory, insert, commit=True)
    return enrollment, template, consent
```

## 2. Complete decorated replacement: states and historical schedule (24 cases)

```python
@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
@pytest.mark.parametrize(
    "state", ["requested", "capturing", "calibrating", "approved", "cancelled", "expired"]
)
@pytest.mark.parametrize("child", [False, True])
@pytest.mark.parametrize("modality", ["face", "voice"])
async def test_enrollment_states_and_historical_schedule(
    persona_metadata_runtime: Any, state: str, child: bool, modality: str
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
    subject = await _canonical_await(
        rt.factory, _accepted_profile(rt, "k2" if child else "adult")
    )
    enrollment, _, _ = await _canonical_await(
        rt.factory,
        _accepted_enrollment(
            rt, subject, state=state, child=child, modality=modality, linked=state == "approved"
        ),
    )

    def seed_cached_reminder(tx: Any) -> None:
        tx.exec_driver_sql(
            "UPDATE subjects SET next_reenrollment_reminder_at=? WHERE id=?",
            (utc_storage(auth._NOW + timedelta(days=50)), str(subject)),
        )

    await _canonical_await(
        rt.factory, _canonical_sql(rt.factory, seed_cached_reminder, commit=True)
    )

    async def exercise() -> None:
        rt.statements.clear()
        result = await reader.enrollment(rt.context, enrollment)
        assert result.enrollment_id == enrollment and result.profile_id == subject
        assert result.state == state and result.modality == modality
        assert result.created_at == auth._NOW and result.expires_at == auth._NOW + timedelta(minutes=10)
        if child and state == "approved":
            assert result.next_reenrollment_reminder_at == result.closed_at + timedelta(days=180)
            assert result.biometric_hard_expires_at == result.closed_at + timedelta(days=365)
        else:
            assert result.next_reenrollment_reminder_at is result.biometric_hard_expires_at is None
        sql = _metadata_sql(rt)
        assert len(sql) == 1
        for forbidden in (
            "ciphertext",
            "wrapped_dek",
            "nonce",
            "encrypted_",
            "next_reenrollment_reminder_at",
            "MIN(",
            "e.*",
            "s.*",
            "t.*",
        ):
            assert forbidden not in sql[0]
        assert not any(
            s.lstrip().upper().startswith(("UPDATE", "INSERT", "DELETE", "COMMIT"))
            for s in rt.statements
        )

    await _canonical_await(rt.factory, exercise())
```

The three setup workers preserve three original committed transactions: subject insertion; receipt/enrollment/optional-template insertion; misleading subject-level cached reminder update. The observation list is cleared only after all three workers are settled, immediately before the original real read/measurement window. No extra SQL or cleanup runs within that measured window.

## 3. Complete decorated replacement: corrupt approved enrollment (12 cases)

```python
@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
@pytest.mark.parametrize(
    "mutation",
    [
        "missing",
        "legacy",
        "subject",
        "modality",
        "consent",
        "enrollment",
        "expected",
        "expiry",
        "days365",
        "closed",
        "inactive",
        "revoked",
    ],
)
async def test_corrupt_approved_enrollment_unavailable(
    persona_metadata_runtime: Any, mutation: str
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
    subject = await _canonical_await(rt.factory, _accepted_profile(rt, "n1"))
    enrollment, template, _ = await _canonical_await(
        rt.factory, _accepted_enrollment(rt, subject)
    )
    other = await _canonical_await(rt.factory, _accepted_profile(rt))
    other_enrollment, _, other_consent = await _canonical_await(
        rt.factory, _accepted_enrollment(rt, other, child=False)
    )

    def corrupt(tx: Any) -> None:
        statements = {
            "missing": ("DELETE FROM biometric_templates WHERE id=?", (str(template),)),
            "legacy": (
                "UPDATE enrollment_sessions SET synthetic_template_id=NULL WHERE id=?",
                (str(enrollment),),
            ),
            "subject": (
                "UPDATE biometric_templates SET subject_id=? WHERE id=?",
                (str(other), str(template)),
            ),
            "modality": (
                "UPDATE biometric_templates SET modality='voice' WHERE id=?",
                (str(template),),
            ),
            "consent": (
                "UPDATE biometric_templates SET consent_receipt_id=? WHERE id=?",
                (str(other_consent), str(template)),
            ),
            "enrollment": (
                "UPDATE biometric_templates SET enrollment_session_id=? WHERE id=?",
                (str(other_enrollment), str(template)),
            ),
            "expected": (
                "UPDATE enrollment_sessions SET synthetic_template_id=? WHERE id=?",
                (str(uuid4()), str(enrollment)),
            ),
            "expiry": (
                "UPDATE biometric_templates SET expires_at=NULL WHERE id=?",
                (str(template),),
            ),
            "days365": (
                "UPDATE enrollment_sessions SET reenrollment_days=365 WHERE id=?",
                (str(enrollment),),
            ),
            "closed": (
                "UPDATE enrollment_sessions SET closed_at=NULL WHERE id=?",
                (str(enrollment),),
            ),
            "inactive": ("UPDATE subjects SET active=0 WHERE id=?", (str(subject),)),
            "revoked": (
                "UPDATE subjects SET active=0,revoked_at=? WHERE id=?",
                (utc_storage(auth._NOW), str(subject)),
            ),
        }
        tx.exec_driver_sql(*statements[mutation])

    await _canonical_await(rt.factory, _canonical_sql(rt.factory, corrupt, commit=True))

    async def exercise() -> None:
        reason = (
            "owner_metadata_policy_unavailable"
            if mutation in {"inactive", "revoked"}
            else "owner_metadata_unavailable"
        )
        with pytest.raises(PermissionError, match=reason):
            await reader.enrollment(rt.context, enrollment)

    await _canonical_await(rt.factory, exercise())
```

The four setup helper calls and the corruption each retain their own original committed transaction in the original order. The real reader then opens its independent rollback-only/exception-exit original. The intentional foreign subject/modality/consent/enrollment links and missing/legacy/invalid schedule inputs are not repaired or replaced with fabricated reader failures.

## Preservation table

| Original requirement | Exact preservation |
| --- | --- |
| Helper defaults and identifiers | `approved`, `face`, `child=True`, 180 days, zero offset, `linked=True`; same three initial UUIDs, independent auth-receipt UUID expression, return `(enrollment, template, consent)`. |
| Helper SQL and relational joins | All three INSERT strings/columns/value tuples retained. Same receipt ID in enrollment/template; same expected template ID and backlink enrollment ID; same subject/modality; optional insertion controlled solely by `linked`. |
| Synthetic bytes, not authorization | Same `b"c" * 32`, key/policy/disclosure literals, `b"not-read"` payload fields and root-key literal. No signer/grant, decoder success, enrollment service call or qualification is added or claimed. |
| Time derivation | Same `auth._NOW + offset`, ten-minute expiry, expired close at expiry versus other terminal close at one minute, close stored only for approved/cancelled/expired, child-approved template expiry at close +365 days. |
| Case expansion | Six original states × two child values × two modalities =24; all twelve original mutation strings unchanged =12. The one indirect phase value does not multiply either set. Total36 distinct original cases. |
| Schedule source | Same committed subject cached reminder +50 days, but approved child result derives +180/+365 from the enrollment close. Adult and nonapproved cases keep both fields `None`; no clock advance or newer-enrollment substitution. |
| Metadata projection/reads | Original ID/profile/state/modality/created/expiry assertions, exactly one metadata query, all nine forbidden column/projection substrings and no UPDATE/INSERT/DELETE/COMMIT during the measured reader window retained. No payload decoder is introduced; the separate decoder-tripwire test is untouched. |
| Corruption and denial | Every original SQL mutation/value/target retained; inactive/revoked yield `owner_metadata_policy_unavailable`, the other ten yield `owner_metadata_unavailable`, through the actual current-owner-authorized reader. |
| Worker/native ownership | Sequential settled setup workers; helpers invoke only `_canonical_sql`, never `_canonical_await`. No nested workers, raw engine transaction, native original transfer, manual close or new factory. Each SQL callback returns `None`; service/reader originals remain observed under the same custody. |
| Non-target preservation | Legacy helpers/runtime, all six other legacy enrollment-related definitions, accepted genuine approval/expiry test, auth-pagination batch and accepted transaction-order singleton remain unchanged. |

## ROOT-only application and verification sequence

- [ ] Confirm the auth-pagination predecessor is applied/verified and pin the current complete module. Extract the original legacy helper and exactly these two decorated bodies as preservation inputs.
- [ ] After independent review, apply the complete helper and both replacement test bodies coherently, preserving the legacy helper. The original test bodies are the specification for this ownership migration; no production behavior is introduced. Do not manufacture a missing-helper RED or execute the prohibited legacy runtime to obtain a failure.
- [ ] Verify source-only that the normalized helper SQL body and defaults are exact, and reconstruct the whole module with only this helper plus these two replacements. Record and diagnose any genuine failure on the accepted route, distinguishing setup, body and teardown outcomes rather than treating an omitted dependency as behavioral evidence.
- [ ] Run the two exact selectors under the existing ROOT-only/native-alone 180-second/512-MiB supervisor, in bounded serial groups if necessary:

  - `tests/integration/storage/test_owner_metadata_views.py::test_enrollment_states_and_historical_schedule` — expected source expansion24.
  - `tests/integration/storage/test_owner_metadata_views.py::test_corrupt_approved_enrollment_unavailable` — expected source expansion12.

- [ ] Record actual terminal results, current source pins and existing relevant static checks. A passing body is not enough; require fixture terminal cleanup. Preserve any uncertain native state and diagnose rather than clearing retention or rerunning that installation.
- [ ] ROOT chooses a relevant frozen-source compatibility selection after the focused outcomes. Historical counts are not additive; do not claim the remaining legacy enrollment tests, whole module/suite, installed/home state or family enrollment authority passed.

Sequential setup workers are selected here to preserve original transactions while keeping setup work out of each reader exercise's existing ten-second deadline. No timeout increase or bulk transaction is proposed. This plan is complete code but unexecuted; source/API review and ROOT's real evidence remain required.

## Source-only self-check

Pure text comparison against the actual originals confirms the complete proposed helper is exact after only the declared name/async/annotation/wrapper changes; the entire original corruption dictionary plus execution statement is byte-identical; all nine original schedule/assertion prefixes and the original corruption `pytest.raises` clause remain present. Three complete Python blocks are supplied (helper plus two tests). The exact parameter lists retain24+12 cases. Independent bounded reader inspection by `family_composition` found no identity-base seed/API blocker and confirmed all twelve original reason paths and metadata-only synthetic provenance. These checks are source evidence, not compilation, collected-case or native/runtime results.
