# Next bounded migration after capture-only Slice 2

## Selection

Recommend exactly **one existing async definition / one case**:

`tests/integration/storage/test_owner_metadata_views.py::test_clock_after_entry_exact_authority_and_exception_rollback`

Current definition begins at line 1062; module SHA-256 `83e113b74c2001df4786e2a649922015143c538a8cca9f0b4c8746ab4373721e`. It remains on the legacy `runtime` fixture. Migrate only this definition to the already imported `persona_metadata_runtime` alias of `consent_support.metadata_runtime`, with the existing `lockout_case[identity_base]` selection and one `_canonical_await` exercise.

This is an independent **async caller migration**, not removal of a named full-builder expression. Inventory remains 38 expressions/21 files, accepted1 and outstanding37/20. Do not reduce those counts or delete the shared legacy runtime for this singleton.

## Why this fits now

Preserve the complete original predicates:

1. The checked clock's `now()` observes that the actual SQLAlchemy transaction `begin` event has already happened; `monotonic()` remains exactly `0.0`.
2. `DriftingAuthority.require_current_in_uow` calls the real `rt.service.require_current_in_uow(uow, context, now)` before changing only `session_version` to `2` in the returned context.
3. The real reader raises `PermissionError` matching exactly `owner_read_authority_mismatch`.
4. Exactly one actual rollback event occurs and `_metadata_sql(rt) == []`.
5. The test's two event listeners are removed in its existing `finally` boundary.

No additional profile, enrollment, consent or grant seed is needed: denial precedes profile projection, so the legacy label is not observed.

The accepted fixture supplies factory, keys, clock, current owner context, actual production authority and SQL observer (`test_owner_consent_views.py:40–140`). Its synthetic session is linked to the actual fixture credential and validated by the real service, not presented as WebAuthn/family qualification. Its `base.custody["engine"]` supplies the existing event-observation target; the fixture remains sole cleanup owner.

The real reader constructor performs no SQL/registration (`owner_metadata_views.py:58–89`). `profile` opens its UoW before `_authorize`, which checks clock/real authority/exact returned context before profile SQL (`:125–141`, `:161–184`). This preserves the original denial cause.

## Smallest next code task and finite check

Next task: prepare only that decorated replacement using `identity_base`, the existing fixture alias and one `_canonical_await` exercise. Construct the real reader directly: the accepted fixture has no `.reader`, so unchanged `type(rt.reader)` would be wrong. Attach/remove the same listeners on the owned engine after fixture setup; preserve the entire checked-clock/delegated-authority/raises/finally/assertion sequence. No new helper, seed, raw SQL, import, factory or closer is required. `_canonical_await` opens no extra original (`owner_lockout_support.py:920–932`).

After review, ROOT's first finite check should be only the migrated accepted selector, not a manufactured legacy-native RED. Any real failure must be diagnosed without weakening the exact rollback oracle. A proportionate later regression is metadata20 plus this disjoint singleton: **11 selectors / 21 cases**. No run is launched or authorized by this selection artifact.

## Risks and exclusions

- Actual event timing and exactly one rollback remain runtime questions; no diagnostic query belongs in the measured interval. Remove listeners in `finally` before teardown.
- `_metadata_sql == []` measures the original SQL-text subset, not universal payload privacy. Keep the actual production authority delegation, not an allow stub.
- Full-builder profile/export harnesses require substantially more pre-original composition; release helpers reopen factories; controlled-search needs more than capture-only proof. They are not assumed safe alternatives.
- This target uses `identity_base`, not `search_capture_inputs`, and needs no search handoff, interruption producer, Gate B decision, home commissioning or VPN change.

## Evidence and status

Inspected current target and complete original singleton, the accepted metadata fixture, canonical-worker helper, real metadata constructor/authorization/read path, latest remaining inventory and the Task 4/audit boundary. Relevant source pins:

- accepted metadata/consent support: `fba3da7c94aabbf59c5cb8b2fdf468e67f9513585333c270af20b9206519b4d2`;
- production metadata reader: `d5b51576b3aad44e3e1873ba0b63eb3d15d6299463564ee185e6f0d0ac9af300`;
- current inventory artifact: `9e74f8c9d6b8f8a9657f1dd99c72d12a7bfad8716db6bac3c3470bfff5b6c2d3`.

ROOT reports all four capture66 checkpoints closed (`42b052`); the verification report preserves the initial failed native lifetime separately. This is not a self-review of those results. The owner-audit checkpoint (`922ecf966d4a844e29b46932207244d5b9c334749cb1df1894d689ebe6f211d3`) still records three unanswered major lineage choices; do not repeat or infer approval. None blocks this reader singleton.

Selection only: no replacement source authored/applied, no Python/import/runtime/native/Git/network activity and no cleanup. Only read-only source/artifact inspection and this Markdown write. Full goal remains active; the original controlled-search interruption/producer, Gate B and home/Phase 1 requirements remain outstanding.
