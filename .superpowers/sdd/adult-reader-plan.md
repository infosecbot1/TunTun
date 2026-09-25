# Adult enrolled-template reader implementation plan

## Superseding shared-seed amendment

Read adult-reader-shared-seed-amendment.md before applying Task2. ROOT preflight
replaced the duplicated seed body with one exact pure row helper called by both
the existing legacy transaction wrapper and the canonical owned wrapper.
Original wrapper signature/signer/deadline/engine.begin behavior is preserved,
but its delegation body is explicitly in scope; earlier byte-identical-wrapper
and duplicated-helper code below are historical, not current application text.
All other original neighbors and both test replacements stay as specified.

> **For agentic workers:** Use superpowers:subagent-driven-development for independent source review; ROOT alone applies Python and executes runtime/static checks. Steps below are the complete bounded test-only implementation.

**Goal:** Migrate the two existing adult reader singleton tests onto accepted custody without changing their signed-consent, encryption, ceremony-expiry or 64→65-limit predicates.

**Architecture:** Reuse `lockout_case[guest_identity_base]` and its exact full identity services/factory/keys/clock. Register the real reader before any original; commit original synthetic reader inputs through a narrow canonical seed helper; keep real snapshots and all assertions inside one tracked exercise per test.

**Tech stack:** Existing Python test module, real SQLCipher repositories, authenticated consent reader, AES-GCM template codec, pytest and existing accepted owner-lockout custody.

## ROOT execution record and authoritative constraints

Previous goal turn: PROGRESS (four revocation definitions plus final86 and reviewed search blocker). Fresh source pins3a156b confirm revocation bbe0c2df, support ce255d68, target168ae1b2 unchanged. Existing linked worktree revalidated dac4e9/a5a2e9; no Git writes or dependency installs. Disk7.5GiB959d00. Prior19 pins remain acceptance reference; target becomes twentieth if this slice verifies.

- ROOT alone edits Python or runs ANY Python/import/runtime/native/static command. Existing .venv only. Every runtime under180-second process-group supervisor,512MiB free floor,max2 groups; native alone. No bytecode or pytest cache. Unique scratch /private/tmp/tuntun-adult-reader.TIHTwB.
- Agents only read-only shell and apply_patch Markdown. Reuse resident slots; no agent native execution.
- Existing genuine issued_install + lockout_case custody only. No engine/factory/native lifetime/reopen/transfer/fake close/manual cleanup/quarantine clear.
- No Git write/install/network/listener/installed database/credentials/native authentication/VPN/robot action.
- Only target imports/plugin/new canonical helper/two complete decorated definitions. All other original code remains byte-identical, including raw legacy helper, child and constructor-registration tests.
- Standing user authority covers minor internal migration; no new product behavior/major design. No visual question or renewed approval is needed.
- Alternatives considered: reuse raw-engine legacy seed (reject: outside accepted custody); globally refactor shared legacy helper (reject: expands unverified consumers); narrow canonical helper plus preserved two whole cases (selected).
- Existing tests already encode original positive oracles. This is test ownership migration only, not production implementation; do not exercise unsafe legacy lifetime merely to manufacture a RED. Retain and diagnose any actual failure before minimal correction.

### ROOT checklist

- [x] Read complete original two tests and helper, actual builder/repository and snapshot path; preserve full36391-character source in adult-reader-original-source.md.
- [x] Confirm accepted2 baseline completes; no new source applied before review.
- [x] Independent spec/quality review of full code below; resolve current API/custody findings.
- [x] Apply selected helper/import/plugin/two definition changes; ROOT exact whole-file reconstruction and original seed-body equality.
- [x] Run expiry singleton then64→65 singleton, preserving actual outcomes and original assertions.
- [x] Final affected-file Ruff/format/AST and independent applied source review; final2+prior86 =88 distinct, exact old54 selection suffix; native alone, same supervisor.
- [x] Final20pins inclall19prior unchanged, fresh50→48 expression inventory/21files, independent evidence audit, four durable checkpoints; full delivery goal remains ACTIVE.
- [x] Keep controlled-search ownership design separate; no search native/runtime or fixture extension in this implementation.

## Global constraints and target correction

- Actual target is **`tests/integration/storage/test_enrolled_face_templates.py`**, not the nonexistent `tests/integration/identity/test_enrolled_face_templates.py`.
- Original source pin: `168ae1b2ab9a62f7c01a4dd09af53180b995f09977ad9f21be294f179d54333a`. Existing support pin: `ce255d68bbab394bfef1325172627efd0d00bdab41c75bc9d2e5705632676c10`.
- Exactly two existing definitions/two singleton cases. No matrix expansion, production edit, fixture edit, new SQL engine/factory/native owner, permissions, networking or manual cleanup.
- ROOT alone edits Python and runs any Python/import/runtime/native/static command. This document is source-only and does not claim tests passed.
- Keep `_seed_adult_enrolled_templates` and every unrelated helper/test byte-identical. The legacy helper still serves the separate child revalidation test's “added” branch.
- Original approved enrollment rows and random `auth_receipt_id` remain explicit synthetic **reader inputs**, not genuine enrollment issuance, authenticated grants, family qualification or live biometric capture. Their FACE consent HMAC and template ciphertext are real.
- No installed owner/guardian is fabricated. The adult self-consent path needs neither. The existing shared fixture remains sole closer.

## Current API audit — no concrete blocker found

- `bootstrap/enrolled_face_templates.py:19` still takes the exact concrete `AsyncUnitOfWorkFactory`, a current-consent reader and clock, checks the real profile/receipt facades, and registers `enrolled_face_templates` without opening an original or reading the clock. No added authority argument is required.
- `owner_lockout_support.py:2043` yields `guest_identity_base` with empty identity tables, zero originals and open registration after full real identity composition. `identity_base` would be too late because it allocates originals. The proposed per-test assertions preserve this actual ordering; do not change the fixture or wrap the factory.
- `services/identity/enrolled_face_templates.py:143` owns each read original and explicitly rolls it back. Its repository's `_select_rows` returns only closed builtin tuples; its query retains approved enrollment linkage, ignores expired ceremony deadlines, and selects `LIMIT 65` before rejecting a count above 64. No signature changes analogous to the deferred owned-search API were found.
- `ConsentService` now inherits its read methods from `ConsentReadService`; the existing object still supplies the exact `require_current_in_uow` API. Current read checks require a live profile, granted/nonexpired latest receipt, genuine HMAC and adult self-receipt fields. The original policy/disclosure strings remain authenticated receipt content, not a new global-policy mismatch.
- `SqlCipherFaceTemplateCodec.encrypt_face_template` still accepts a bytearray and the actual household/template IDs; `RecordCipher` generates real per-record DEKs/nonces, ciphertext and wrapped DEK. The original dedicated roots/key IDs below are retained. These tests do not assert decryption, so do not describe the migration as a decryption round-trip test.
- The real reader and canonical operations run on the same tracked exercise. Do not return snapshot/domain objects or SQLAlchemy rows across the worker boundary; both exercises return None. No timeout, lifecycle or ownership extension is proposed.

## Task 1 — imports and explicit fixture registration

**Modify only:** `tests/integration/storage/test_enrolled_face_templates.py`.

- [ ] Add the module alias immediately before the existing `tests.identity_support` import. Runtime-qualified helper lookup avoids eager helper imports through the existing support dependency graph:

```python
from tests import owner_lockout_support as lockout_support
```

- [ ] Add this module plugin declaration after imports, before `_MODEL_VERSION`. It registers availability only; the two replacement tests below select the fixture individually. Do not add a module-wide parametrization/fixture marker:

```python
pytest_plugins = ("tests.owner_lockout_support",)
```

No other new imports are required. Preserve the old builder/engine/key-helper imports because legacy tests still use them.

## Task 2 — narrow canonical seed helper

**Insert immediately after the complete existing `_seed_adult_enrolled_templates`, before the first decorated test.** Do not edit or route the legacy helper through this one.

**Interface:** accepts the exact existing factory, keys and codec plus the original seed arguments; asynchronously commits one canonical original and returns None. Its signer/one-day consent deadline and entire SQL/sign/encrypt worker body are copied exactly from the original helper. Only the outer resource acquisition is replaced.

- [ ] Add the complete helper:

```python
async def _seed_adult_enrolled_templates_owned(
    factory: AsyncUnitOfWorkFactory,
    keys: Task1IdentityKeyBundle,
    codec: SqlCipherFaceTemplateCodec,
    *,
    household_id: UUID,
    now,
    count: int,
    create_household: bool,
) -> None:
    signer = HmacReceiptSigner(keys.receipt.root_key, key_id=keys.receipt.key_id)
    consent_expires_at = now + timedelta(days=1)
    def seed(connection):
        if create_household:
            connection.exec_driver_sql(
                "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
                "VALUES(?,?,?,?)",
                (str(household_id), b"household-label", "Asia/Singapore", utc_storage(now)),
            )
        for _index in range(count):
            subject_id, consent_id, enrollment_id, template_id = (
                uuid4(),
                uuid4(),
                uuid4(),
                uuid4(),
            )
            key_id, receipt_hmac = signer.sign_fields(
                "subject_consent_receipt",
                _subject_consent_receipt_fields(
                    household_id=household_id,
                    subject_id=subject_id,
                    purpose=ConsentPurpose.FACE,
                    actor_id=subject_id,
                    guardian_id=None,
                    guardian_generation=None,
                    granted=True,
                    policy_version="phase1-identity-test-v1",
                    disclosure_version="phase1-biometric-disclosure-v1",
                    created_at=now,
                    expires_at=consent_expires_at,
                ),
            )
            encrypted = codec.encrypt_face_template(
                bytearray(b"small-synthetic-template"),
                household_id=household_id,
                template_id=template_id,
            )
            connection.exec_driver_sql(
                "INSERT INTO subjects "
                "(id,household_id,guardian_id,guardian_generation,profile_class,"
                "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
                "active,authority_generation,version,next_reenrollment_reminder_at,"
                "created_at,updated_at,revoked_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,NULL)",
                (
                    str(subject_id),
                    str(household_id),
                    None,
                    0,
                    "adult",
                    b"adult-label".ljust(28, b"."),
                    None,
                    _receipt_ids_blob((consent_id,)),
                    1,
                    1,
                    1,
                    None,
                    utc_storage(now),
                    utc_storage(now),
                ),
            )
            connection.exec_driver_sql(
                "INSERT INTO consent_receipts "
                "(id,household_id,subject_id,actor_id,guardian_id,guardian_generation,"
                "purpose,granted,policy_version,disclosure_version,commitment_key_id,"
                "receipt_hmac,created_at,expires_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    str(consent_id),
                    str(household_id),
                    str(subject_id),
                    str(subject_id),
                    None,
                    None,
                    "face",
                    1,
                    "phase1-identity-test-v1",
                    "phase1-biometric-disclosure-v1",
                    key_id,
                    receipt_hmac,
                    utc_storage(now),
                    utc_storage(consent_expires_at),
                ),
            )
            connection.exec_driver_sql(
                "INSERT INTO enrollment_sessions "
                "(id,subject_id,modality,state,auth_receipt_id,consent_receipt_id,"
                "reenrollment_days,created_at,expires_at,closed_at,synthetic_template_id) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (
                    str(enrollment_id),
                    str(subject_id),
                    "face",
                    "approved",
                    str(uuid4()),
                    str(consent_id),
                    180,
                    utc_storage(now),
                    utc_storage(now + timedelta(minutes=5)),
                    utc_storage(now),
                    str(template_id),
                ),
            )
            connection.exec_driver_sql(
                "INSERT INTO biometric_templates "
                "(id,enrollment_session_id,subject_id,modality,model_version,ciphertext,nonce,"
                "wrapped_dek,root_key_id,consent_receipt_id,created_at,expires_at,revoked_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,NULL)",
                (
                    str(template_id),
                    str(enrollment_id),
                    str(subject_id),
                    "face",
                    _MODEL_VERSION,
                    encrypted.ciphertext,
                    encrypted.nonce_envelope,
                    encrypted.wrapped_dek,
                    encrypted.root_key_id,
                    str(consent_id),
                    utc_storage(now),
                    None,
                ),
            )

    await lockout_support._canonical_sql(factory, seed, commit=True)
```

No nested tracked worker, native owner or engine-shaped stand-in is used. The callback allocates only the original synthetic values, performs real cryptography and SQL, and implicitly returns None.

## Task 3 — replace the complete 64→65 definition

Replace only the original decorator and complete body of `test_reader_allows_64_and_denies_instead_of_truncating_at_65`.

- [ ] Apply this exact replacement:

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_base"], indirect=True)
async def test_reader_allows_64_and_denies_instead_of_truncating_at_65(
    lockout_case,
) -> None:
    case = lockout_case

    async def exercise():
        factory, keys, clock = case.factory, case.keys, case.clock
        assert case.phase == "guest_identity_base"
        assert case.custody["factory"] is factory
        assert case.identity.identity_services is case.services
        assert case.custody["originals"] == []
        assert not factory._registration_closed
        reader = build_enrolled_face_template_reader(
            async_uow_factory=factory,
            consents=case.services.consents,
            clock=clock,
        )
        assert vars(reader)["_uow_factory"] is factory
        assert case.custody["originals"] == []
        assert not factory._registration_closed

        household_id = uuid4()
        codec = SqlCipherFaceTemplateCodec(RecordCipher(b"m" * 32, root_key_id="many-test-v1"))
        await _seed_adult_enrolled_templates_owned(
            factory,
            keys,
            codec,
            household_id=household_id,
            now=clock.now(),
            count=64,
            create_household=True,
        )
        snapshot = await reader.snapshot(
            household_id=household_id,
            model_version=_MODEL_VERSION,
        )
        assert len(snapshot.templates) == 64
        await _seed_adult_enrolled_templates_owned(
            factory,
            keys,
            codec,
            household_id=household_id,
            now=clock.now(),
            count=1,
            create_household=False,
        )
        with pytest.raises(
            EnrolledFaceTemplatesDenied,
            match="enrolled_face_templates_limit_exceeded",
        ):
            await reader.snapshot(household_id=household_id, model_version=_MODEL_VERSION)

    await lockout_support._canonical_await(case.factory, exercise())
```

The first seed still creates exactly 64 chains and one household; the second commits exactly one more chain into that same household. The original `len == 64` and exact denial type/reason remain. No fake repository result, truncated snapshot, direct row-count substitute or recovery denial is introduced.

## Task 4 — replace the complete adult expiry definition

Replace only the original decorator and complete body of `test_approved_adult_template_survives_enrollment_ceremony_expiry`.

- [ ] Apply this exact replacement:

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_base"], indirect=True)
async def test_approved_adult_template_survives_enrollment_ceremony_expiry(
    lockout_case,
) -> None:
    case = lockout_case

    async def exercise():
        factory, keys, clock = case.factory, case.keys, case.clock
        assert case.phase == "guest_identity_base"
        assert case.custody["factory"] is factory
        assert case.identity.identity_services is case.services
        assert case.custody["originals"] == []
        assert not factory._registration_closed
        reader = build_enrolled_face_template_reader(
            async_uow_factory=factory,
            consents=case.services.consents,
            clock=clock,
        )
        assert vars(reader)["_uow_factory"] is factory
        assert case.custody["originals"] == []
        assert not factory._registration_closed

        household_id = uuid4()
        codec = SqlCipherFaceTemplateCodec(RecordCipher(b"a" * 32, root_key_id="adult-test-v1"))
        await _seed_adult_enrolled_templates_owned(
            factory,
            keys,
            codec,
            household_id=household_id,
            now=clock.now(),
            count=1,
            create_household=True,
        )

        def expire_ceremony(connection):
            connection.exec_driver_sql(
                "UPDATE enrollment_sessions SET expires_at=?",
                (utc_storage(clock.now() - timedelta(seconds=1)),),
            )

        await lockout_support._canonical_sql(factory, expire_ceremony, commit=True)
        snapshot = await reader.snapshot(
            household_id=household_id,
            model_version=_MODEL_VERSION,
        )
        assert len(snapshot.templates) == 1
        assert snapshot.templates[0].template_expires_at is None

    await lockout_support._canonical_await(case.factory, exercise())
```

The original unqualified enrollment-expiry UPDATE is retained because this accepted guest base has no unrelated enrollment and this case seeds exactly one. It remains a separately committed mutation at `clock.now() - timedelta(seconds=1)`; neither the clock nor template expiry is changed. The original exact one-template/absent-template-expiry assertions remain.

## Task 5 — ROOT review and bounded verification

- [ ] Before applying, independently compare all original helper fields/values/signing arguments and both complete definitions; verify reader registration remains before the first original and only these two tests select `guest_identity_base`.
- [ ] Apply the import/plugin/helper/two-definition slice together. Preserve a full source baseline, then check that only those spans changed and no legacy helper/body was edited.
- [ ] Under ROOT's existing supervised accepted-native mechanism, run **first** `tests/integration/storage/test_enrolled_face_templates.py::test_approved_adult_template_survives_enrollment_ceremony_expiry`, then `tests/integration/storage/test_enrolled_face_templates.py::test_reader_allows_64_and_denies_instead_of_truncating_at_65`. Preserve the original positive/denial behavior and actual cleanup evidence. Any actual failure must be saved and diagnosed; do not run the legacy engine fixture merely to manufacture a RED.
- [ ] Run the same two selectors together on final source, followed by ROOT's chosen prior accepted regression set and static/preservation checks. Preliminary selectors overlap; report two distinct new cases, not a sum of all executions.
- [ ] Confirm two direct full-builder expressions were removed while the child fixture and constructor-registration test expressions remain. Do not claim the module, child writer path, decryption/capture path or full delivery goal complete.

## Self-review

The narrow helper differs from the original only in name, factory argument, async declaration, worker callback wrapper and canonical committed invocation. Signed FACE receipt fields, one-day consent expiry, subject authority/version, current-receipt blob, approved state, five-minute ceremony deadline, template linkage, real ciphertext/nonces/wrapped key and None template expiry are retained. Both reader builders receive the same accepted factory and actual consent service before any original; both tests retain the original codec roots and all original assertions. No current API blocker was identified; runtime feasibility remains ROOT's verification responsibility.
