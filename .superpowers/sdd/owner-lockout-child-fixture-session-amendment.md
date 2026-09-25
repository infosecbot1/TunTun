# Owner-lockout child fixture: exact conversation-session transition

## Disposition and source boundary

One fixture correction is needed before the existing child lower-writer selector can produce meaningful behavioral RED. The recorded `UNIQUE constraint failed: sessions.household_id` is a setup failure, not evidence of the missing retirement guard. No new test, production behavior, session admission policy, or runtime is authorized by this amendment.

Source-only investigation used the systematic-debugging skill. Sources inspected:

- `tests/owner_lockout_support.py`, SHA256 `8b583085cbf59cbdb714d7f2e65fd1d95cfd94a599583674284356731fb3277a`; `_old_action_surface` at 614+, `_old_child_memory_consumer` at 1312+, phase ordering at 2057–2086.
- `apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py`, SHA256 `3d4cedaabd7952167068a2e7ad7ade8188f796f9a90a8c7b1aa8c9002aa3c907`; `_require_child_write_proof` and `_insert_memory_record`.
- `.superpowers/sdd/owner-lockout-guards-red-final.json`, SHA256 `badad55651f00ed23be1fdccb71b5eb68bf95192efe13207fd69f322186169b4`; the child session INSERT fails before consent/action/proof setup.

## Cause and actual API boundary

`foundation_0001.py:111–139` defines `uq_sessions_one_active_household` with predicate **`closed_at IS NULL`**. `_old_action_surface` already inserts an active owner conversation; the child helper then inserts another unclosed conversation for the same household. Changing only `state` does not release this index slot.

Do not reuse or relabel the old owner session as the child session. That would erase the owner-speaker correspondence of the original action context. Do not insert the child session as closed: the child proposal must retain its distinct, active, child-speaker fixture context.

There is no applicable generic session-close service for these already relationally seeded rows:

- `SqlSessionIdentityRepository` (`identity_repositories.py:1732–1783`) offers active lookup and identity invalidation, not closure. Invalidation clears the speaker and does not release the index.
- `SessionManager.end_context_session` (`services/sessions/manager.py:355–372`) requires a context previously admitted into that manager. The fixture did not admit either synthetic row there.
- Live voice `_close_durable` (`bootstrap/live_voice.py:359–400`) operates only on its own durable-admission state and requires a NULL speaker. Its opener also requires its live-voice device/admission conditions. Do not fabricate those internal flags, NULL out the owner speaker, or construct an unrelated session manager to call this method.

The minimal honest correction is an exact relational transition of the existing relational owner-session seed to `closed`, using the same three durable lifecycle fields as the existing close implementation, followed by the unchanged active child INSERT. This is **not** a claim of exercising live-voice admission or its lifecycle service.

## Exact amendment

Only change `_old_child_memory_consumer`'s existing `existing_child(tx)` callback. Immediately after `now = utc_storage(clock.now())` and before either INSERT, insert:

```python
        # The owner conversation is historical; keep its identity and speaker.
        # Release its unique active-household slot before the child's live row.
        owner_session_key = (str(old_action.context.session_id), str(HOUSEHOLD_ID))
        owner_session_before = dict(
            tx.exec_driver_sql(
                "SELECT * FROM sessions WHERE id=? AND household_id=?",
                owner_session_key,
            ).mappings().one()
        )
        assert owner_session_before["device_id"] == str(old_action.draft.resource_id)
        assert owner_session_before["speaker_subject_id"] == str(OWNER_ID)
        assert owner_session_before["state"] == "active"
        assert owner_session_before["closed_at"] is None
        changed = tx.exec_driver_sql(
            "UPDATE sessions SET state='closed',last_activity_at=?,closed_at=? "
            "WHERE id=? AND household_id=? AND device_id=? "
            "AND state='active' AND speaker_subject_id=? AND closed_at IS NULL "
            "AND opened_at=? AND last_activity_at=?",
            (
                now,
                now,
                *owner_session_key,
                str(old_action.draft.resource_id),
                str(OWNER_ID),
                owner_session_before["opened_at"],
                owner_session_before["last_activity_at"],
            ),
        ).rowcount
        assert changed == 1
        owner_session_after = dict(
            tx.exec_driver_sql(
                "SELECT * FROM sessions WHERE id=? AND household_id=?",
                owner_session_key,
            ).mappings().one()
        )
        assert owner_session_after == {
            **owner_session_before,
            "state": "closed",
            "last_activity_at": now,
            "closed_at": now,
        }
```

Leave both existing INSERT statements and all their parameters unchanged. After the child session INSERT, still inside this same callback, add this readback:

```python
        active_sessions = tx.exec_driver_sql(
            "SELECT * FROM sessions WHERE household_id=? AND closed_at IS NULL",
            (str(HOUSEHOLD_ID),),
        ).mappings().all()
        assert [dict(row) for row in active_sessions] == [
            {
                "id": str(child_session),
                "household_id": str(HOUSEHOLD_ID),
                "device_id": str(old_action.draft.resource_id),
                "state": "active",
                "speaker_subject_id": str(child_id),
                "opened_at": now,
                "last_activity_at": now,
                "closed_at": None,
            }
        ]
```

No imports, new helper, clock advancement, factory, context replacement, retry, cleanup, or test-body change is needed. `_canonical_sql(factory, existing_child, commit=True)` still owns one real same-factory transaction through `owner_original`; failed assertions or either INSERT roll back the closure as well as the seed writes. The existing outer `_canonical_await` custody remains unchanged.

## Authority and liveness preservation

This changes only the fixture owner's conversation lifecycle fields before reservation/snapshot/factors. It does not change its id, household, device, owner speaker, opening timestamp, any action binding, action proposal, consumed grant, pending external claim, canonical/legacy credential, admin session, or proof. `sessions` is not an owner-admin retirement family. The retirement repository's member-link checks use `admin_session_id`, not a conversation's active state (`owner_lockout_repositories.py:303–349`). Migration 0015's conversation reference remains valid because the row remains present; its immutable action/session binding is not edited.

The continued owner guardian-consent/action contexts may reference that historical owner conversation without falsely claiming it is active. This does not bypass a current liveness check:

- Normal `IdentityMutationCoordinator.grant_consent` consumes the genuine grant inside the real mutation scope (`identity/consent.py:1163–1186`), and `ConsentService.grant` retains exact action binding, passkey, current subject/guardian authority, and receipt checks (`346–413`). The `sessions.lock_active`/`require_active` calls elsewhere in this module belong to guest-session consent, not this child's durable-memory consent path.
- Audit-backed local source issuance and action staging preserve the exact owner context and authenticated evidence. They do not require a local conversation to stay open (`actions/source_receipts.py:115–214`, `actions/proposals.py:382–456`).
- The new child context remains a distinct active child-speaker row. `LocalMemoryProposalService.stage` keeps exact draft/context subject, actor, session and turn matching plus current guardian/child-consent checks (`local_memory.py:151–320`).
- The direct child-write proof still carries the real pending action, real consumed owner passkey grant, exact transaction, child evidence and parameter verifier. Its current SQL joins grants/actions/proposals, not conversation liveness (`memory_repository.py:47–194`). No guard or proof object is fabricated or bypassed.

Keep the existing positive lower-write rollback control and full-database equality check at the end of `_old_child_memory_consumer` unchanged. They must execute successfully before reservation and before the one-second fixture clock advance. Keep the existing test `tests/integration/storage/test_owner_lockout_transaction.py::test_direct_child_memory_writer_denies_retired_old_owner_proof` unchanged, including its post-finish denial and preservation assertions. A genuine behavioral RED must reach that intended assertion after successful setup/positive control; this source review makes no runtime claim. ROOT alone stages and executes the correction.
