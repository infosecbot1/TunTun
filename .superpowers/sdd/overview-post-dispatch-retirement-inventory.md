# Post-dispatch snapshot retirement inventory

Source-only inventory. No Python imports, collection, statics, runtime, source/proposal edits, or acceptance claim. Conditional retirement applies only after ROOT successfully migrates and verifies all four external-dispatch cases.

## Current pins and source searches

- Snapshot module: `tests/integration/storage/test_owner_overview_snapshots.py`, `8f3c5e0a592c629e6ac68f29755e69e624c7cd1d5f4a3e81fc96dea1e9000481`.
- Proposed dispatch migration: `overview-external-dispatch-custody-proposal.md`, `64183d030ceb556d793890f171f6f9a72f6cea705cfb080d5395af4da3890696`; not treated as applied.
- Latest retained full-builder inventory: `overview-lifecycle-boundaries-final-builder-inventory.json`, `c19b436374bd3249191233276a0db4d682366ba2f6b2f7d213de543f4858e3d8`, command record f9c859.
- Approval producer module inspected for the next category: `ea5aa100436cbdd0d5350f63882721158e62be98da002779de1f0b760862a1c6`.

Read-only rg searches covered exact snapshot test-module name/import paths, qualified metadata_runtime references, snapshot-support alias names, and helper identifiers across repository Python source (excluding environment/vendor/artifact trees). No explicit external importer or qualified reference to the **test** snapshot module was found. Matches to production owner_overview_snapshots in the real reader and timestamp unit tests import the production module, not this test fixture or helpers.

## The local alias becomes dead after the four-case replacement

Current exact metadata_runtime uses are only:

- line75: `metadata_runtime = support.runtime`;
- line490: the external-dispatch test's fixture parameter;
- line494: `rt = metadata_runtime` in that same definition.

The candidate replaces the latter two with persona_metadata_runtime. All other snapshot database tests already use accepted persona_metadata_runtime or lockout_case; the pure reconstruction case needs neither. No external source caller of snapshot.metadata_runtime was found.

Thus the smallest conditional retirement is **one assignment line only**, after fresh source/acceptance recheck:

```diff
-metadata_runtime = support.runtime
 persona_metadata_runtime = support.persona_metadata_runtime
```

This removes a now-unused local fixture alias, not the shared fixture definition or a full-builder expression. It must not be counted as a reduction in the38-expression inventory or as migration of additional cases.

## Immediate imports and helpers

The dispatch proposal already removes `_build_environment` from this module's imported-name list: its current only use is the replaced external-dispatch call (line500), besides the import at66. That is the only immediate imported-name retirement identified from this bounded change. Do not duplicate or broaden that deletion.

Keep:

- `support`: accepted fixture alias, six `support._accepted_profile` call expressions, foreign admin-session seeding, and original auth._NOW references still use it.
- `external_support`: candidate real environment composition, observing provider, and actual post-commit scope construction replace the old monkeypatch use.
- `_claim_authenticator`: still reseals the real mismatched provider claim in the replay branch; this is the external offset83 helper, not the unrelated repository-support authenticator.
- `AtomicMutationScope`, `AsyncIterator`, `asynccontextmanager`: existing chronology helper and new owner scope adapter.
- `owner_sync_connection`: independently retained corruption/constraint windows, regardless of provider-helper import.
- `asyncio`, `base64`, `replace`: real task/event/cancellation and replay-MAC paths remain.
- `SimpleNamespace`: foreign-runtime/current-principal setup; `snapshots` and `ProfileClass`: real projection and pure reconstruction tests.

No source-visible external caller imports snapshot helpers. Their in-module uses remain: _prepared_pair has eleven call expressions; _PauseAfterExternalDispatch one; _ChronologyMapper two; _AdvancingProposals one; _AcceptedProposalMutationScope one; _approval_closures one. None becomes dead through this four-case migration. Generic helper names such as _Ids occur in other modules as their own definitions, not imports from this snapshot module.

These are lexical source conclusions, not a claim of executing a Python unused-import analyzer or detecting arbitrary dynamically constructed reflection. ROOT should confirm against final applied bytes and run its normal statics before any deletion.

## Explicit shared-metadata non-retirement boundary

Do not retire `test_owner_metadata_views.Clock/Runtime/runtime/_profile` here. Snapshot's `support` import remains needed even if its one legacy alias disappears. Other source consumers independently include:

- `tests/integration/test_owner_overview_http.py`: metadata_support.Clock at107; legacy _profile at257,258,266,284,401.
- `tests/integration/test_owner_search_http.py`: metadata_support.Clock at102; _profile at243.
- `tests/integration/storage/test_owner_search_views.py`: legacy _profile at333,342,362,363,364,419,463.
- `tests/integration/storage/test_owner_overview_views.py`: its metadata_runtime alias now points to metadata_support.persona_metadata_runtime, not the legacy runtime.

This is enough to reject expanded shared retirement; it is not a new full shared-consumer audit or authorization to remove any shared class/fixture/helper.

## Next remaining category, not a broad patch

The current full-builder inventory still contains38 expressions, including the accepted owner_lockout_support expression and37 other expressions. The proposed dispatch extraction retains the original full-builder expression inside the legacy external-execution wrapper; moving one consumer off it does not erase that expression.

The nearest small next category is **remaining action-evidence producers still borrowing the legacy external environment**, not HTTP/search/reopen or family-positive composition. One exact singleton worth a subsequent bounded design:

`tests/integration/storage/test_owner_approval_evidence_producers.py::test_actual_action_stage_persists_request_evidence` (line990).

Its complete current body seeds an owner through _seed_owner_authority, builds _build_environment(engine), stages the actual reachy proposal through _stage_reachy_gesture_test, then checks actual proposal approval_evidence_format equals (1,) and actual request-evidence count equals1, rolls back the read original, and closes the legacy factory. The producer module already has accepted action_evidence support helpers, and the proposed reusable external composition is another possible seam. A future design must choose one explicitly, preserve genuine keyed source/proposal staging and original owner/session/generation inputs, and remove only that consumer's second lifetime. No readiness or equivalent-key-composition claim is made here.

Do not conflate that singleton with the module's still-unmigrated mixed memory/action production fixture at88. Its memory creation/replacement/deletion, signer/repository/factory identity, retries and rollback cases require their own scope. The adjacent memory singleton at1021 uses a separate memory_database and is not included. No code proposal or matrix expansion is prepared in this inventory.
