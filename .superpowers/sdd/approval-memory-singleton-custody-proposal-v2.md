# Approval-memory singleton custody proposal v2

**Status:** complete source-only successor, pending independent review and ROOT application. This supersedes `approval-memory-singleton-custody-proposal.md` SHA-256 `9b1742ef39e58991da4061a88b0c2f7b9a4e39b71bbff875e21f70b25cef909d`, resolving R1 in `approval-memory-singleton-custody-review.md` SHA-256 `c5f28f0e3b83e2806dcaa382a059c4fc5ae41dc476f4283133e033d66faae32e`. No Python source, runtime, imports or static checks were executed by this author.

## Approved correction and scope

The v1 statement that the literal seed satisfies the real profile model is false: `b"memory-test-subject-label"` has 25 bytes, whereas the actual `Profile.encrypted_display_label` requires at least 28. The accepted factory's real `profiles.get_scoped` path reconstructs that model; the old bare-factory SQL fallback did not.

ROOT explicitly approved sealing **both** original adult subjects' labels with the actual SQLCipher-adjacent `ProfileCrypto`, using `case.keys.profile`, the original household and each original subject UUID, version 1 and plaintext `"memory-test-subject-label"`. The subject-to-bytes map is computed before the SQL callback. These are genuine randomized AEAD envelopes, not literal-byte preservation, padding or a fake facade. Only their plaintext meaning and binding inputs are preserved. No model, production, fixture, shared helper or facade is changed.

Everything else remains the v1 bounded migration: existing `lockout_case[guest_identity_base]`, its sole observed factory/owner, one original committed seed, then same-original `stage_in_uow` / two original reads and assertions / explicit rollback. Keep actual fixed `_Clock()`, original memory `NOW`, `_draft()` and `_context()`; do not replace, rewind or mutate `case.clock`. No family qualification, new factory/engine, registry reopening, manual cleanup, authority injection or public `stage()` substitution.

## Exact source inputs

| Source | SHA-256 |
| --- | --- |
| Target `tests/integration/storage/test_owner_approval_evidence_producers.py` | `7af4594814f1403b309ba63096e04f4e814c8c29469fd705a0ea629f22f39c04` |
| Original helpers `tests/integration/memory/test_sql_memory.py` | `2fdecb1840843ff827a231fd1fab90737cd2250c3e51c6dee726432c014a1e03` |
| `apps/core/src/tuntun_core/adapters/sqlcipher/profile_crypto.py` | `87d5edfd9c25b131b3cdba3749342b1c9fb24eaa34dfabf2a4c6e1bf53149cf4` |
| Actual record cipher `apps/core/src/tuntun_core/adapters/sqlcipher/crypto.py` | `ff43da965efaa27d53979d0c738b8d56ddca974062f339938e90dbecfceaf048` |
| `apps/core/src/tuntun_core/domain/profile.py` | `bdb31f330737d98e1c783c30ac15e335eee35a792a05d26e5838683d0820b18d` |
| Existing `tests/owner_lockout_support.py` | `06f6850fa97450e1c852e9872b4bb430363299ef4923c2ad462d8eeb093ae5c8` |

## Complete import patch

Only the target file is to change. The old memory fixture/factory/repository imports are unused after this singleton replacement; their implementations and all other legacy fixtures/imports stay untouched. The module alias exposes existing original constants without creating another fixture instance.

```diff
*** Begin Patch
*** Update File: tests/integration/storage/test_owner_approval_evidence_producers.py
@@
 from tuntun_core.adapters.sqlcipher.approval_evidence import ApprovalEvidenceRepository
+from tuntun_core.adapters.sqlcipher.memory_repository import SqlMemoryRepository
+from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
 from tuntun_core.bootstrap.action_memory import build_sqlcipher_action_memory_runtime
@@
 from tests.integration.actions.test_external_execution import (
     head_sqlcipher_engine as head_sqlcipher_engine,
 )
+from tests.integration.memory import test_sql_memory as memory_support
 from tests.integration.memory.test_child_memory_proposal_authority import (
@@
     _context,
     _draft,
     _proposal_service,
-    _repository,
-    _uow_factory,
 )
-from tests.integration.memory.test_sql_memory import memory_database as memory_database
*** End Patch
```

## Complete decorated replacement

Replace only the final decorated `test_actual_memory_stage_persists_request_in_same_uow` definition. Keep every preceding test/helper/fixture unchanged except the exact import patch above.

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_base"], indirect=True)
async def test_actual_memory_stage_persists_request_in_same_uow(lockout_case):
    case = lockout_case
    memory_clock = _Clock()
    repository = SqlMemoryRepository(case.factory, memory_clock)
    service = _proposal_service(case.factory, repository, memory_clock)

    profile_crypto = ProfileCrypto(case.keys.profile.root_key, key_id=case.keys.profile.key_id)
    sealed_labels = {
        subject_id: profile_crypto.seal_display_label(
            memory_support.HOUSEHOLD_ID,
            subject_id,
            1,
            "memory-test-subject-label",
        )
        for subject_id in (memory_support.SUBJECT_ID, memory_support.OTHER_SUBJECT_ID)
    }

    def seed(connection):
        connection.exec_driver_sql(
            "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
            "VALUES(?,?,?,?)",
            (
                str(memory_support.HOUSEHOLD_ID),
                b"memory-test-household-label",
                "Asia/Singapore",
                utc_storage(memory_support.NOW),
            ),
        )
        for subject_id in (memory_support.SUBJECT_ID, memory_support.OTHER_SUBJECT_ID):
            connection.exec_driver_sql(
                "INSERT INTO subjects "
                "(id,household_id,guardian_id,guardian_generation,profile_class,"
                "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
                "active,authority_generation,version,next_reenrollment_reminder_at,"
                "created_at,updated_at,revoked_at) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    str(subject_id),
                    str(memory_support.HOUSEHOLD_ID),
                    None,
                    0,
                    "adult",
                    sealed_labels[subject_id],
                    None,
                    b"[]",
                    1,
                    1,
                    1,
                    None,
                    utc_storage(memory_support.NOW),
                    utc_storage(memory_support.NOW),
                    None,
                ),
            )

    async def exercise():
        await lockout_support._canonical_sql(case.factory, seed, commit=True)
        async with owner_original(case.factory) as uow:
            draft = _draft()
            await service.stage_in_uow(uow, draft, _context())
            result = await uow.run_sync(
                lambda tx: tuple(
                    tx.exec_driver_sql(
                        "SELECT approval_evidence_format FROM memory_proposals WHERE proposal_id=?",
                        (str(draft.proposal_id),),
                    ).one()
                )
            )
            assert result == (1,)
            count = await uow.run_sync(
                lambda tx: tx.exec_driver_sql(
                    "SELECT COUNT(*) FROM memory_approval_request_evidence WHERE request_id=?",
                    (str(draft.proposal_id),),
                ).scalar_one()
            )
            assert count == 1
            await uow.rollback()

    await lockout_support._canonical_await(case.factory, exercise())
```

## Preservation and custody limits

| Obligation | Exact preservation / declared difference |
| --- | --- |
| Original household/two-adult seed | Same IDs, row order, SQL, columns, placeholders, household label, timezone, fixed timestamps, guardian fields, class, nulls, empty consent bytes, active flag, generations and version. Only each subject's display-label tuple value changes to its correctly bound real sealed bytes. |
| Setup transaction | One `_canonical_sql(..., commit=True)` owns and commits the same household-plus-two-subject sequence before staging. No partial seed commits. The seed callback returns None. |
| Producer/readback | Original 790-character block from `draft = _draft()` through `await uow.rollback()` is literal: one real `stage_in_uow`, identical two queries/parameters, `result == (1,)`, `count == 1`, explicit rollback. No staging/request commit. |
| Clock and collaborators | Unchanged real service helper and `SqlMemoryRepository` share one actual fixed `_Clock()` instead of two equally valued clocks. The repository now uses the same accepted factory as the service. No `case.clock` access. |
| Profile path | Preserve the already-installed actual facade and its model reconstruction. Real envelopes resolve the identified length mismatch; the staging read itself does not decrypt them and is not a label-decryption oracle. |
| Ownership / transfer | One tracked outer canonical worker; sequential owned originals. No nested canonical worker, raw engine, escaping connection/Row/UOW or local close. The map contains UUID keys and bytes values; crypto objects are not returned by a SQL callback. Existing fixture settlement/finalizer remains the sole cleanup authority. |

The actual adapter seals under a context bound to the household, subject, profile version, table and display-label purpose; its underlying record cipher uses real randomness for encryption keys/nonces. The two label values are deliberately not deterministic or byte-identical to the old literals, each other or a prior run. No stubbed nonce or ciphertext is introduced.

The accepted empty-identity phase skips the fixture's ordinary owner seed and yields its real full identity services/factory before any original, with no household/subject rows. The test supplies only its original two adults; it does not fabricate a current owner or enroll a passkey. This singleton retains original synthetic session/source/claim inputs and checks actual memory-proposal/request persistence before rollback. It does **not** prove persisted source-receipt verification, authentication, memory approval/execution, child-consent authority or family qualification. Constructor reuse is not evidence that unused security paths ran.

## Exact reconstruction and ROOT-only verification

Read-only JavaScript text checks against the pinned sources established:

- Every literal import replacement matches once. The complete proposed target is **45,353 characters**, from the **43,082-character** baseline. The old 1,109-character final definition becomes the 3,279-character replacement including its final newline. ROOT's candidate format check requested only collapsing the ProfileCrypto constructor to one line; that formatting correction is included.
- Reversing only these import edits and the one complete final-definition replacement recovers the entire baseline. No neighboring definition, fixture or helper is part of this patch.
- The original **1,359-character** seed matches after removing only `memory_support.` qualification and normalizing the one loop-body expression `sealed_labels[subject_id]` back to the original literal. This normalization proves the declared difference; it does **not** claim identical ciphertext bytes.
- The entire original **790-character** stage/read/assert/rollback block is unchanged. The proposed definition has exactly two assertions, one committed setup call, one stage call, one rollback and one canonical worker.

ROOT should apply the complete coherent import/definition change only after independent review, compare the full candidate to these exact inputs, then perform its authorized pure label/model contract control and existing supervised focused verification. The selector is:

`tests/integration/storage/test_owner_approval_evidence_producers.py::test_actual_memory_stage_persists_request_in_same_uow`

Do not manufacture a missing-helper RED, run the prohibited legacy fixture, select the whole mixed module, or infer native success from the pure label control. Any actual collection/setup/producer/teardown failure must be recorded as observed. The expected focused expansion is one case; record actual source/static/terminal evidence before claiming it passes. Previously accepted action cases or wider historical selections are not added to that count. No new matrix or Git operation is proposed.
