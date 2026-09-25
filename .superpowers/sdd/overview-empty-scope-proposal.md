# Overview empty scope — one-case accepted-custody proposal

Status: SOURCE-ONLY, not applied or executed. ROOT owns all Python/source/static/native work. Scope is exactly `test_zero_subject_scope_is_successful_empty_snapshot`; no helper/import/fixture/production change or retirement is proposed.

Current source `tests/integration/storage/test_owner_overview_snapshots.py`: `0456a9fcccfe40e9a7235861934fccb09de691fa50b8a50a735492cb38cc4ff9` (fresh read-only pin af07cc), after the separate thirteen-case lifecycle application. The target singleton is still the original raw `migrated_database` definition at line 319. Preserve all other source, including the pure strict-reconstruction singleton at line 1396 and the remaining external-dispatch matrix.

## Existing phase fit

Use the already supported `lockout_case[guest_identity_base]` directly, not the owner metadata fixture. The support code skips `_seed_lockout_owner` for this phase (owner_lockout_support.py:1975), builds its sole existing real factory/composition, verifies no original has opened, then yields the empty-identity view before credential or recovery seeding (2056–2077). Its factory and common finalizer remain the existing accepted custody. No household, subject, admin principal, credential, consent, grant or family qualification is invented for this read.

The real selector accepts an exact UUID and UTC observation without requiring a household/authority row. With the original random absent household and empty identity/operation scope, its real SQL produces the detached tuple `((), 0, None)`. This is data, not an owner view or authorization success. The proposal retains **exactly** `support.auth._NOW`, rather than substituting fixture time or modifying the clock. Both the absence being tested and the observation expression remain the original inputs.

`_canonical_sql` executes the actual selector inside one owned original, performs a real read rollback, verifies terminal outcome/release, and returns only the selector's exact built-in tuple data. `_canonical_await` provides the one tracked worker and unchanged settlement. Reconstruction occurs only after that original exits, then the exact original `OverviewSnapshot((), 0, None)` equality is asserted. No SQLAlchemy row/cursor/connection crosses the worker boundary, and no local close/engine access is added.

## Complete replacement — no import delta

The module already imports `Any`, `uuid4`, both canonical helpers, the selector/reconstructor/model, and registers the lockout plugin. Replace only this complete definition:

```python
@pytest.mark.parametrize("lockout_case", ["guest_identity_base"], indirect=True)
async def test_zero_subject_scope_is_successful_empty_snapshot(lockout_case: Any) -> None:
    household_id = uuid4()
    data = await _canonical_await(
        lockout_case.factory,
        _canonical_sql(
            lockout_case.factory,
            lambda connection: select_owner_overview(connection, household_id, support.auth._NOW),
        ),
    )
    result = overview_snapshot_from_data(data)
    assert result == OverviewSnapshot((), 0, None)
```

| Original | Proposed preservation |
| --- | --- |
| One fresh `household_id = uuid4()` | Identical, no seeding for that UUID |
| `select_owner_overview(connection, household_id, support.auth._NOW)` | Identical real selector/arguments, now on its owned synchronous transaction inside canonical worker |
| Real raw read window with implicit rollback on connection close | Explicit canonical read rollback and terminal proof under existing owner |
| `overview_snapshot_from_data(...)` | Same real reconstruction of detached selector result after read |
| `assert result == OverviewSnapshot((), 0, None)` | Byte-identical oracle |

Exact finite selector:

```text
tests/integration/storage/test_owner_overview_snapshots.py::test_zero_subject_scope_is_successful_empty_snapshot
```

This is one existing case, not a new matrix or intentionally missing-helper RED. A later accepted compatibility selection may include unchanged `test_snapshot_data_reconstruction_is_strict` (one non-native case), but do not edit that singleton or count overlap twice. No full-builder expression is deleted by this migration.

## Bounded remaining legacy/shared-caller audit

Fresh source searches 53d817 / 86e0cf / ae776a / 9cca75 establish the following; these are source references, not executed-case results:

- The snapshot module retains exactly one legacy-fixture test definition: `test_actual_external_dispatch_counts_before_owner_finalization` (line 484), with four literal values `healthy`, `finalize_damaged`, `resume_damaged`, `replay_provider_mismatch`. It still uses `metadata_runtime = support.runtime`, `rt.engine`, the separate `_build_environment`, its actual task/pause/finalization graph and local environment-factory close. Do not switch that alias to accepted composition or delete it as a side effect of the empty read. This proposal neither migrates nor runs those four cases.
- That external definition still needs `_build_environment`, `external_support`, the **external-execution** `_claim_authenticator`, `_PauseAfterExternalDispatch`, `DiagnosticActionDraft`, `asyncio`, `base64` and its existing `AtomicMutationScope` use. The offset-17 `repository_support` authenticators in the newly accepted external-pending tests are different dependencies, not replacements for the external-dispatch import.
- `_ChronologyMapper` and `_Ids` are shared by that external definition and accepted chronology. `_AdvancingProposals`, `_UnusedProviderSource`, `_RecordingAudit`, `_ProposalAuditMapper` and `_AcceptedProposalMutationScope` still serve actual accepted chronology. `_prepared_pair` and `_approval_closures` still serve accepted operation tests. None can be retired here.
- Legacy `_claim_factory` and `_confirmed_consumed_grant` references have already disappeared from this snapshot module (fresh search 25a9d2 found none). That does **not** authorize removing their definitions in `test_action_repository.py`, which remain shared legacy support outside this task.
- Shared `test_owner_metadata_views.runtime`, `Runtime`, `Clock`, their construction imports and `_profile` are not removable. The runtime alias above still needs the fixture and its dataclass/clock/composition; `_metadata_sql(rt: Runtime)` remains annotated against that class (line 266). External module references also remain: overview HTTP uses `metadata_support.Clock` (107) and five `_profile` expressions (257, 258, 266, 284, 401); search HTTP uses `Clock` (102) and `_profile` (243); owner search views uses seven `_profile` expressions (333, 342, 362, 363, 364, 419, 463). No conftest or other repository Python import of the snapshot module was found by the concrete module-name search. Shared metadata imports remain in these modules plus accepted overview views and snapshots.
- Keep `task1_test_identity_keys`: beyond legacy construction it remains used by genuine approval-related test setup in the metadata module (line 1038). This audit does not reclassify that use as dead support or remove any approval coverage.

ROOT application boundary: apply only the one replacement, prove untouched source/prefix/suffix including the external four and pure reconstruction case, then use the existing supervised accepted selection and actual terminal evidence. No alternate native owner, registry change, shared fixture cleanup, installed-state or broad migration-completion claim follows.
