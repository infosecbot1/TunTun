# Ordinary action-memory 27 — independent SPEC review

**SPEC: ACCEPT** for complete `approval-action-memory-ordinary-proposal.md` SHA-256 `7001ffb8be89c2f8ac025a9d01960aa8e8149aefe32de63c4ff9d0feada37372`, coherently with accepted base `621227eb` and separately reviewed cancellation. No concrete original-oracle, authority-composition or transaction-boundary blocker found. This is source-only; the independent quality review and ROOT application/statics/runtime remain separate.

Baseline producer is `e033346f60bd761632d523a793e001430c6972bc2bafc8d617dab0d66c8668c0`. I read all nine Python blocks (helper plus eight tests), all eight originals, the original production fixture/seed and relevant actual constructors/repository/service methods. No Python/import/static/runtime/source-code/Git operation was performed.

## Full helper and seed fidelity

- The helper consumes the exact new empty input phase. It requires the already observed sole factory, no originals, open registration, absent accounting/owner-lockout/action facades and empty commit signals. It does not allocate an engine/factory or invoke the allocation-owning accounting helper.
- It builds the real same-factory BudgetGuard, installs only the real accounting facade, then calls the actual full identity builder with the existing exact `case.scope_authority` and **`action_authorities_installed=True`**. Both real commit signals remain registered.
- It calls the actual **full** action-memory builder, not the narrow evidence composition. Original budget evidence root `bytes(range(32))` and key ID `budget-evidence-v1` stay exact. Authentication, child-consent and coordinator `_scope` identity checks refer to actual fields/API. All four action facade registrations finish before the first original/await.
- Original UUID allocation order is household, subject, device, session. The complete **2,451-character five-statement seed** matches `_seed_owner_authority` after only normalizing the declared `initial_time → _NOW` timestamps and two literal generation-7 arguments back to `_OWNER_GENERATION`. Household, device, session-before-subject ordering, owner profile, current-owner pointer, exact labels/signing fields/nulls/flags/versions remain. There is exactly one setup commit.
- The unchanged original 32-byte opaque owner label is retained; no unnecessary encryption/model/facade bypass is introduced. This seed is not family qualification or a genuine installed enrollment producer. Construction of the installed scope does not assert that its positive lease/fence path ran.
- The returned harness exposes the actual full identity/runtime/factory and original field meanings; it adds keys and captured initial time. No factory/engine proxy or alternate cleanup capability is returned.

ROOT explicitly approved the clock epoch adaptation: every downstream component and seed uses the same `case.clock`, with no second clock/reset/rewind. Constructors use synchronous reads without moving the clock, so captured T remains the first stage's creation time in these cases. The retry advances exactly one second and compares retained evidence to T; expiry advances by `draft.expires_at - now` and additionally asserts exact equality. The fixed source-mismatch corruption timestamp is preserved verbatim. No old ineffective `_now` assignment remains.

## Original definition/case preservation

| Definition | Cases | Preserved meaning |
| --- | ---: | --- |
| `test_real_underlying_memory_records_exact_facts_and_full_draft` | 3 | Create/replace/delete; actual repository create for existing target; real public stage; all 11 status, redaction, namespace/action/actor/target, assurance/policy/risk/storage/sensitivity/count/version/source and full-draft commitment assertions. |
| `test_retained_memory_metadata_drift_is_rejected` | 3 | Exact sensitivity or expected-version corruption and actual evidence reload in the **same** original; original ValueError; unconditional rollback in finally. |
| `test_intended_stage_and_independent_underlying_writer_agree` | 1 | Commit action intention first; real zero-memory query before independent memory stage; actual linked key/commitment equality and all four changed-draft inequality variants. |
| `test_production_composition_shares_exact_signer_repository_and_factory` | 1 | All seven exact-type/reference/factory/parameter-commitment-key assertions on the actual full builder's services. |
| `test_retry_preserves_signed_bytes_and_original_time` | 2 | Original action/memory order, real stage twice, exact signed-byte equality, real delegated ActionRegistry risk change for action only, +1-second advance and original T. |
| `test_retry_marker_integrity_and_legacy_no_backfill` | 10 | Both namespaces × all five states; exact deletes, marker writes, dropped trigger/MAC and source-time poison. Legacy must stage successfully yet keep both no-backfill assertions; other states preserve ValueError-or-PermissionError denial. |
| `test_actual_staging_failure_rolls_back_entire_request` | 6 | Both namespaces × evidence insert, marker update, caller rollback. Actual trigger/text/operation/table selection, exact IntegrityError expectation, distinct caller-owned rollback branch, both global empty-table counts and unchanged audit count. |
| `test_expired_memory_return_inserts_neither_source_nor_evidence` | 1 | Stage at exact expiry, original expired status and both global table-zero assertions; only additional target assertion proves exact expiry. |

Total **27 = 3 + 3 + 1 + 1 + 2 + 10 + 6 + 1**. Cancellation remains separate two cases; child remains separate two fixture-expanded cases. No whole module selection or case substitution is justified.

## Transaction and custody checks

Actual public memory/action stage and memory repository create remain service-owned transactions with their actual commits. Only the original caller-rollback failure branch uses `stage_in_uow`. Action source attachment retains its own actual commit before action stage. Evidence reads retain real HMAC repository/authentication and rollback through the existing accepted helper.

Original engine transactions become sequential owned SQL originals: corruption/trigger setup commits before retry, while global readbacks roll back. The staging-failure audit-before measurement stays in the same setup transaction as trigger creation; the later two-table and audit comparison stays in one reader. Metadata drift stays uncommitted through verification and always rolls back. No corruption window is split, implicitly committed or repaired before its oracle.

Each definition has one canonical parent. Its helper performs synchronous full composition and then one canonical SQL original, not a nested canonical worker. All SQL callback results are None/scalars/rowcounts; reads do not return native rows or connections. Existing real service calls occur inside that observed parent; no local aclose/dispose, new native owner, registry reopen or cleanup flag is added. The retry's local registry patch uses the actual delegate and stays confined to this test; its detailed error-path quality assessment is part of the separate quality review.

## Independent text reconstruction

Read-only JavaScript independently applied the two import additions, inserted the helper and replaced precisely the eight decorated spans. Result: **55,365 characters** from **45,353**. All **24** other top-level named function bodies compare byte-identically, including legacy production/shared helpers, child and cancellation definitions, and already accepted tests.

Per-target original→candidate assertion counts are **11→11, 0→0, 5→5, 7→7, 2→2, 2→2, 2→2, 2→3**. Per-target SQL-call and raises-context counts also match; these counts support, rather than replace, the semantic checks above. Exact seed normalization matched. These are text results, not Python parsing/format/import/runtime claims.

Source pins reconfirmed: original seed helper file `tests/integration/actions/test_external_execution.py` = `23995b0a93da9416f1fbf1940d3c3d6282cf1a203eda529f1e93562bb1a8a73e`; `tests/identity_support.py` = `be6b4a213ec350f1eda145967cbdc8630b51a4718dcba155dd5bbbd655bc1067`; actual full action-memory builder = `a39aa75c91df1ac856701c1e26d6d056e877cd9647088464e5db9bba7fbaeb8d`; container = `820dd62834bb628d76ebec809a959cc70f97622a7a79c9ab26e0cfcf302d0752`.

No execution, child/HTTP authority, production startup, full-suite or home readiness is inferred.

