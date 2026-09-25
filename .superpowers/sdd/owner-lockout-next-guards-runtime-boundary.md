# Owner-lockout next guard unit: source/runtime boundary

2026-09-24. Source-only inventory. ROOT applies and runs. No Python/imports, tests, runtime, Git, network or installed-state operations were performed; only this report is authored. Inputs: frozen main `a7e728f0`, live-guard assembly audit `bea5968b`, accepted local-grant appendix `66d33349`, current source and staged tests.

## Smallest coherent next implementation unit

The independently bounded next unit is **local grant retirement reading and consumption**, not all Task 2 consumers at once:

1. Add main Task 1's exact `retirement_time_from_row` helper to `apps/core/src/tuntun_core/services/auth/persistence.py` (main 281–299). It distinguishes missing column, explicit NULL and canonical UTC retirement time. No absent-column bypass.
2. In `services/auth/local.py`, append `_GrantState.revoked_at=None`, select `revoked_at` in both `_load_grant` and `_require_open_challenge`'s already-verified grant SELECT, and pass the strict parsed value from `_grant_from_row`. Add the Task 2 `_load_grant` denial after integrity validation and the `_consume_current_grant` `AND revoked_at IS NULL` CAS predicate. Preserve binding HMAC, consumed time, ordinary recovery assurance and self-delete semantics.
3. Wire the **already implemented** `0026_owner_lockout_transaction.upgrade_identity_retirement_columns()` into `tests/identity_support.py::_apply_identity_migration` after 0016, and its downgrade counterpart before 0016 in `_drop_identity_migration`, as main 318–328 specifies. This is compatibility for the existing partial fixture, not full migration/head adoption. Do not rerun full 0026 on the partial schema.

These are two production files plus the approved partial-fixture wiring; no committer, closed-scope lease, repository facade, recovery challenge producer or public route is needed for this unit. The grant guard's post-integrity placement and SQL CAS stay a single implementation unit. Do not claim the broader prepared/proposal/canonical/claim/child-memory guard set is accepted from its results.

The canonical step-up grant parser/guard can follow using its already mapped exact API and tests, but its new retirement-specific connected cases are not currently staged. It is not a hidden prerequisite of the local service's five-case recipe. Likewise the remaining prepared/proposal marker dataclasses and readers need not be partially added to run the local unit; when composed later, their strict readers and guards must move together.

## Current staging truth: no local retirement-negative body yet

Current `tests/integration/identity/test_local_authentication.py` is still `4e8786b87dcf29ca1c4cd27a3206a8243fdedfff73b5bef584b62e06a4720ae9`. It does **not** yet contain `_lockout_local_grant_runtime` or `test_lockout_retired_grant_denies_real_local_context_and_preserves_history`. Their complete accepted code exists in the local-grant appendix. Staging that existing five-case recipe is the required test-first step, not a request to design new tests.

Therefore no already-staged test currently proves these new local retirement denials. Four existing compatibility selectors are present, and the new no-claim unit tests are present, but neither substitutes for the unstaged five-case guard regression. Migration/retention/pure-record success would also not establish grant liveness.

## Exact finite coverage available or ready to stage

### Already present: four local compatibility selectors

All paths here start with `tests/integration/identity/test_local_authentication.py::`:

| Selector | Existing coverage |
| --- | --- |
| `test_local_passkey_grant_is_exact_expiring_and_single_use` (line 105) | Ordinary unretired grant issuance, exact binding, expiry and single-use consumption. |
| `test_consumed_grant_context_can_be_recovered_after_grant_expiry` (252) | Genuine previously consumed context remains readable after expiry when not retired. |
| `test_local_auth_recovers_consumed_self_delete_context_after_exact_revocation` (554) | Narrow existing self-delete reconstruction after its exact subject-revocation transition. |
| `test_local_auth_self_delete_recovery_rejects_different_profile_delete` (639) | Different target/binding remains denied; retirement is not used to broaden self-delete authority. |

These four can exercise the new strict reader only after the approved additive partial-schema helper is wired. They are preserved tests, not four new cases.

### Accepted body, not yet staged: five local retirement cases

Exact selector: `tests/integration/identity/test_local_authentication.py::test_lockout_retired_grant_denies_real_local_context_and_preserves_history`, parameters `unused`, `consumed`, `consumed_expired`, `self_delete`, `self_delete_expired`.

The recipe issues real local-service synthetic grants, positively consumes where applicable, then changes only the SQL retirement marker (plus the explicit existing self-delete subject transition). It calls actual `consume_in_uow`, `require_consumed_context_in_uow` or `require_consumed_self_delete_context_after_revocation_in_uow` and requires exact `auth_grant_revoked`, preserved binding/key/MAC/consumption/issuance/expiry/generation bytes, explicit rollback, full original exit and release. Expired branches prove the clock actually crossed expiry. This is consumer coverage, not proof that the final replacement writer produced the marker.

Stage readers/schema support first with the guard absent to obtain meaningful “DID NOT RAISE” RED, then the guard/CAS for GREEN, as the existing appendix specifies. A missing `revoked_at` column, missing helper, import failure or native setup failure is not behavioral RED. These five cases do not independently exhaust malformed timestamp parser inputs or concurrent-CAS faults; do not inflate their claim.

### Already staged: no-claim composition's twelve focused unit cases

The amended bodies are present in source. ROOT is separately applying their production amendment; this report does not assume its result. They have no native/Task 3 dependency:

```text
tests/unit/actions/test_approval_history.py::test_only_storage_canonical_legacy_none_skips_without_write[replay]
tests/unit/actions/test_approval_history.py::test_replay_preserves_original_grant_and_time_without_retry_auth_api
tests/unit/actions/test_approval_history.py::test_storage_authentication_failure_is_not_legacy[replay]
tests/unit/actions/test_approval_history.py::test_replay_rejects_wrong_original_semantics
tests/unit/actions/test_approval_history_coordinator.py::test_local_receipt_replay_requires_original_before_fresh_grant_consumption
```

Coverage remains 1 + 2 + 1 + 4 + 4: exact validated original UUID, canonical legacy None, storage/semantic corruption, and original/different/legacy/corrupt coordinator branches. The positive branch reaches durable acceptance; absent/different use live consumption. These are real history semantics with scripted unit storage/auth/UoW, **not** native grant-retirement coverage. Keep them as the separate already-approved no-claim unit, not an excuse to collect all blocked integration modules.

## Native and partial-schema custody constraints

- Preserve actual `tests/fixtures/owner_lockout_custody.py` SHA `830098bf452e8a3f289b6a91e10339706199a2488c0b7496482a1e8864b26956`. Do not replace it with the older plan/staged `32856b6a` checkpoint while copying an appendix. Use its current before-open capture, real original/factory tracking, guarded `owner_sync_connection`, `owner_original` and `close_owner_custody` interfaces.
- The new local five-case private context uses qualified SQLCipher but retains only foundation + 0002/0003/0004/0014/0015/0016 + the **two-column additive helper**. It neither stamps current head nor creates the full lockout/search schema. Migration/seed/retirement/observation SQL uses guarded real synchronous connections; native original release gates precede new observations and deletion.
- `tests/identity_support.py::migrated_sqlcipher_engine` is actually `sqlite+pysqlite` plus `AsyncEngineAdapter`, not the full-head SQLCipher storage fixture. Its existing four compatibility tests retain inherited bare-factory cleanup; the new private context does not silently qualify or repair them. ROOT must preserve their existing execution/custody authority. Do not install a blanket parent-fixture deletion workaround or claim shared-native coverage for them.
- Existing runtime bounds, synthetic keys/clock and no installed DB/Keychain/provider/network/device effects remain those of the accepted appendix. A retained original or failed factory/engine shutdown remains rooted and inhibits deletion; timeout is not release evidence.

## Remaining staged import blockers, precisely separated

| Staged source | Actual absent prerequisites | Why local guards do not unblock it |
| --- | --- | --- |
| `tests/integration/storage/test_owner_lockout_terminal_readback.py` (`58b0c4c7`) | `tests.owner_lockout_support`; `tuntun_core.adapters.sqlcipher.owner_lockout_repositories` | Module-level imports require the full common fixture/repository; the child additionally imports scope and committer. Its four fault cases are not local-grant cases. |
| `tests/fixtures/owner_lockout_terminal_probe.py` | Child-local `tests.owner_lockout_support`, `deploy.owner_lockout_scope`, `services.auth.owner_lockout` | Child-local import placement avoids parent-side setup but does not manufacture these implementations. |
| `tests/integration/storage/test_owner_lockout_closed_scope.py` (`014150c5`) | `tests.owner_lockout_support`, `adapters.sqlcipher.owner_lockout_repositories.closed_owner_projection_in_tx`, `deploy.owner_lockout_scope` | Fifteen composed signed-installation/scope cases need the genuine planned Task 3 graph, not only marker columns. |

The common fixture itself must eventually consume the planned `services/auth/owner_lockout_challenge.py`, `owner_lockout_ports.py`, `owner_lockout.py`, scope and repository implementations plus coherent facade wiring. None of these modules is present at this inventory checkpoint. This is unapplied planned implementation, not an import-workaround request.

The two staged pure record modules (`tests/unit/auth/test_owner_lockout_records.py` and `test_owner_lockout_record_links.py`) now have the actual `services/auth/owner_lockout_records.py` dependency present; they are not blocked by the absent Task 3 graph. The migration module and retention-seven cases likewise do not import that graph. They remain their existing bounded units and need not be rerun merely to assemble local guards.

The main connected transaction module/support, canonical/remaining-consumer/preservation additions and record SQL-boundary module are **not yet staged**; distinguish them from the two staged-but-blocked modules above. Their complete appendices remain implementation inputs, not missing design. Nothing here adds a Task 4 gate to independently staged 0026 or local guards.

## Minimal next sequence and source checkpoints

ROOT can finish the accepted no-claim unit, then stage the already-approved local five-case body using helper `830098bf`; compose the local strict reader plus approved partial-fixture helper wiring; capture bounded five-case behavioral RED; apply the `_load_grant` guard and consume CAS; run the same five GREEN and the four preserved compatibility selectors subject to their existing custody conditions. The broader Task 1 marker and Task 2 guard composition follows the existing assembly audit. This report creates no new test matrix or approval gate.

Checkpoint hashes:

```text
services/auth/local.py              3824d724b6e515b90769018d41d580faf015903f54c5d9f88adb9f7bf10bac04
services/auth/persistence.py        c01ab3baf180e4b809c019d748216240a8f7a545a7181aa7457e0914e0569442
tests/identity_support.py           25188ec22ee00933bded5948a5e43dcdc91e073c6c75b38281b2325e86b30b97
test_local_authentication.py        4e8786b87dcf29ca1c4cd27a3206a8243fdedfff73b5bef584b62e06a4720ae9
0026_owner_lockout_transaction.py   2e3fbe71eda28ab358d631a3b81643b8d6717d5b6bc5033675b2eaddc41e5963
```

The abbreviated test/migration names above identify the exact full paths already specified in this report. Re-read current overlapping source before applying; ROOT's concurrent no-claim work is intentionally left untouched. No passing, importability-at-runtime or full connected-acceptance claim is made.
