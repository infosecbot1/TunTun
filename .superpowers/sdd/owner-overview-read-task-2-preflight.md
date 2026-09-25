# Overview Task 2 bounded preflight

2026-09-21. Read-only source inspection; no tests run, no implementation changed.
Read the complete formal design and only Task 2 of the formal plan. Task 1's changing source was not inspected.

## 1. Consent types and applicability

- `services/identity/consent.py:123` `applicable_consent_purposes` requires exact `ProfileClass`: OWNER/ADULT have seven purposes; K2/N1 have eight; Guest is rejected. Six common purposes are face, voice, personalization, cloud STT/reasoning/TTS. Adults add web search; children add durable memory and private-beta child trial. The 16×8 ceiling is correct.
- `ConsentLatestAssessment` at `consent.py:165` has exactly `state`, `latest_receipt`, `observed_at`, `next_change_at`. Calling its `__post_init__` validates the six-state closed set, UTC observation/boundary, missing shape and receipt/state/boundary coherence. `authority_changed` explicitly depends on authority already proved by the service; construction alone is not proof.
- Receipt validation in `consent.py:145` checks exact receipt field inventory, UUIDs, purpose and granted interval through `_validate_latest_receipt`/`_validate_receipt`. Do not import these private validators or replace `assess_latest_in_uow` with local grant inference.
- `domain/profile.py:95` `ConsentReceipt` contains id, household_id, subject_id, actor_id, guardian_id/generation, purpose, granted, policy/disclosure versions, commitment_key_id, receipt_hmac, created_at and optional expires_at. Reader must additionally require exact receipt type and equality of household, requested subject and purpose. The existing consent reader's display projection checks household/purpose, not requested subject: do not copy that omission.
- Plan's assessment reduction is valid when combined with its following exact UTC/observed-at and scope checks. Collect every applicable assessment even after attention is found, so later corruption cannot be hidden.

## 2. Real fixture and deterministic boundaries

- `tests/integration/storage/test_owner_metadata_views.py:57` `runtime` uses the head-migrated engine, actual owner/passkey/admin-session/WebAuthn authority seeds, `build_task1_sqlcipher_uow_factory`, actual `auth._owner_service`, synthetic identity keys and SQL observation. It closes its exact factory in `finally`; alias it as `metadata_runtime` as existing consent tests do.
- `Clock` at metadata test line 30 inherits `_MutableClock`; `.current` is the correct writable deterministic time source. `Runtime.household`/`.owner` are properties of the actual context. `_profile` at line 103 seeds additional adult or child rows with coherent child guardian metadata.
- `test_owner_consent_views.py:30` `_service(rt)` builds the actual identity container's ConsentService against the SAME factory/clock/keys. `_receipt` at line 48 signs canonical receipt fields with `HmacReceiptSigner` and persists synthetic receipts. Its default purpose is FACE and created_at is now−one minute: explicitly pass purpose/times for matrix and chronological-latest cases. Do not mutate immutable history to rearrange decisions.
- Terminal auth hook precedent: `test_owner_consent_views.py:500–562` wraps the actual service instance's `require_current_in_uow`, calls the original, and changes time only on call two. This preserves exact service type and real authorization. Use monkeypatch for restoration. A fake authority facade would violate Overview's stronger constructor contract.
- Real lock wait can use a holder task entering `rt.factory()` and a reader task queued behind it; release the holder after changing `.current`. Keep entry/release events and all child-task cancellation/join in `try/finally`. Do not use nested UoWs in one task; the actual factory owns tasks and transactions.
- `async_unit_of_work.py:405` `rollback` awaits `_terminal_call(sync.rollback)`; line 433 `__aexit__` awaits `_finish_exit`. Separate tests must cross the clock boundary after actual rollback completion and during actual worker exit, not merely while terminal authorization is awaiting.
- Actual worker-exit hook precedent is `test_owner_privacy_views.py:630–666`: monkeypatch synchronous `UnitOfWork.__exit__`, select the fixture engine, signal the loop via `loop.call_soon_threadsafe`, hold with bounded `threading.Event`, and always release/cancel/join. Reuse the technique, not Privacy's fixture or one-shot semantics. A loop-side `__aexit__` wrapper tests a different boundary and cannot substitute for this witness.
- Do not weaken the worker result allowlist or shared facade. Task 1 transfer is `OverviewSnapshotData`; invoke `overview_snapshot_from_data` only after awaited `run_sync` returns. No domain ProfileClass or snapshot dataclass should be returned from the worker.

## 3. Constructor/context patterns and corrections to copying

- `owner_consent_views.py:70–96` accepts a structural `OwnerMetadataAuthority`; Overview intentionally requires exact `ProductionOwnerPasskeyAuthService` instead. Preserve exact factory/ConsentService/UUID checks and callable clock validation from the formal design rather than copying this weaker constructor verbatim.
- Actual production identity guard is `services/auth/owner_passkeys.py:363` `require_uow_factory(factory)`, comparing `is self._uow_factory`. Its current error string is Privacy-named; no shared-service rename is needed for this task. Do not introduce sole-current-owner authorization for this household SQL read.
- `owner_consent_views.py:101–169` provides exact context/principal type, strict model reconstruction/field inventory, exact UUID/generation/time, installed household, session-window and unchanged auth-return checks. Overview must preserve immutable original context identity/content through all awaits, not merely revalidate an in-place-mutated object against itself.
- Crucial difference: existing consent reader returns after exit without another clock check. Overview explicitly needs post-cleanup synchronous nondecreasing time/session/boundary/context checks and strict model reconstruction before return. Do not inherit that older return sequence.
- Do not promise cross-route-auth atomicity: the ordinary route still awaits auth after the reader. Formal design correctly describes generated-at transaction snapshot checked through reader cleanup.

## Outcome

The named fixture/type choices support Task 2 without shared-facade changes. No formal product/design correction identified. Implementation must apply the stronger Overview constructor, requested-subject receipt check, primitive worker transfer and post-exit validation rather than blindly cloning the consent reader. Boundary tests must name and witness their actual stage. No source implementation or test result is claimed here.
