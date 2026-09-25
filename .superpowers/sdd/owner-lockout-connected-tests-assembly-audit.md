# Connected owner-lockout test assembly audit

2026-09-24. Source-only assembly inventory, not a new test plan or runtime release. The smallest coherent assembly of the named approved blocks is **one common support module, one 53-case transaction module, and one 11-case record-boundary module**, consuming the already-staged shared custody helper. Missing production prerequisites remain implementation dependencies, not behavioral RED. This audit does not reopen completed records/local-grant/no-claim units, independently reapprove appendices authored by this reviewer, or add cases.

## Exact source inputs

Independently checked SHA256 identities:

| Input | SHA256 |
| --- | --- |
| Frozen main `docs/superpowers/plans/2026-09-24-owner-lockout-transaction.md` | `a7e728f05258bc6acd72e1dfbde9088e5c4732a5cf3aca70c87b91980f85c5da` |
| Canonical consumer appendix | `74133a85c4fabfb6b14fba9bdbacd529dd7b06703df29481f38249a52b3ec84c` |
| Remaining consumer appendix | `19dd9ea54a892769ed121ef0690759661c9000e9c79eb935beed67d33a6574a6` |
| Preservation/rollback appendix | `1e4b293f2bef37feb29e03f99ea0a8b0e790a8668a2fde005473d474a730787a` |
| Record/scope/capacity appendix | `149507aa2f013cd09cb7586816b73f3ae7dcf9388d6263332887a375fde5e9a5` |
| Accepted shared custody appendix | `4854c23dd7a330d90b5ecdb72e4d11c29053003828aa7306dbf2dd49063f0e45` |
| Actual `tests/fixtures/owner_lockout_custody.py` | `830098bf452e8a3f289b6a91e10339706199a2488c0b7496482a1e8864b26956` |

Read the main support and connected blocks, earlier reconciliation blocks they reference, the appendix assembly/helper sections and connected test bodies, and actual import/API source. This review used no Python, imports, collection, runtime, tests, Git, network, or source edits. Only this Markdown was written.

## Exact destinations and block boundaries

Complete-module/body ranges below exclude fences; appendix amendment ranges also identify the accompanying insertion instructions. Merge imports once; keep complete test bodies and all assertions.

| Destination | Approved source to assemble |
| --- | --- |
| `tests/owner_lockout_support.py` | Main 4267–5126; apply custody Task 2 replacements at 367–558. Add canonical imports 69–84 and helpers 93–314, except replace its `_canonical_sql` with the custody successor; apply canonical opt-ins 324–380. Apply remaining-consumer fields/nonce wiring 30–47, imports 121–137, helpers 145–316 and opt-in 319–331. Add preservation helpers 55–204 and opt-in 214–250. Apply record-boundary imports/opt-ins 382–433. |
| `tests/integration/storage/test_owner_lockout_transaction.py` | Main complete module 5137–5718 plus prepared block 5726–5847. **Also append main 2212–2236 lost-response test and 4193–4245 readback factory/bind test**, with the custody bind-negative amendment. These three parameterized cases are outside the requested main 4254–5910 span but explicitly required by its 34-case gate. Add canonical imports 388–393 and helpers/tests 402–549; remaining import 52, `_old_child_write` import required at 333, and tests 58–109 and 336–396; preservation imports 258–264, 272 and helpers/tests 276–453. |
| `tests/integration/storage/test_owner_lockout_record_boundaries.py` | Entire record/scope/capacity module 442–644. Keep its own `_snapshot`/`_finish` helpers and plugin/async markers; do not paste it into the transaction module. |
| `tests/fixtures/owner_lockout_custody.py` | Reuse actual `830098bf` unchanged. Do not regenerate it from the older plan block or duplicate its resource observers in support. |

The pure record modules from record Tasks 1–2 are already staged/completed separately; do not copy them again or resurrect the obsolete six proof cases. Existing terminal/readback and closed-scope files already import this support contract; retain them unchanged as separate previously staged groups, not duplicate source in the new transaction module.

## Mandatory custody successor reconciliation

The literal main fixture is not the staging target without these accepted replacements:

1. Replace `_FIXTURE_CUSTODY = []` by the alias to `OWNER_LOCKOUT_CUSTODY`. Import the exact shared interfaces. Keep `_FIXTURE_WORKERS` and `_tracked_worker`; replace `_settle_worker` so actual originals owned by the worker must release before the worker is removed. A done/cancelled task alone is not release proof. Replace `_cleanup_note` and `_close_fixture` with shared delegation; retained workers add a custody error before shutdown. Remove the old direct factory-close/engine-dispose/unlink cleanup implementation completely.
2. Register `new_owner_custody(path)` **before** `_prepare` and real `_dispatch`, strongly retain `issued_install` and returned `dispatch`, observe the genuine engine, and assert that the passively captured factory is the exact constructed factory and fully initialized. Do not manually assign custody's factory after construction. This captures migration/raw/native initialization as well as later service allocations. Preserve genuine signed installation dispatch and its supported supplied-Alembic-Connection path.
3. Replace imported `seed_owner(...)` use with the exact `_seed_lockout_owner(custody, now)` helper using `owner_sync_connection(..., commit=True)`; remove only that unused import. Keep existing SQL/values, real ownership reconciliation, fence check, current owner and factor setup. Do not substitute the partial identity schema used by the separate local-grant suite: this connected fixture requires genuine dispatched full-head schema.
4. Retain exactly one `_canonical_sql(factory, operation, *, commit=False)`: custody lines 496–507, using `owner_original(factory)`, explicit commit/rollback, actual outcome state, full exit and terminal-release assertions **before returning results**. It supersedes canonical lines 108–119. Route `LockoutCase.snapshot` and the tail of `canonical_counts` through it, preserving the latter's exact SQL. Add the pre-yield observation gate. For explicit asynchronous facade helper operations use the accepted `owner_original` interface; high-level services continue allocating their genuine originals through the observed factory. No second factory, replacement transaction owner, native-close flag, broad cleanup or new production abstraction is permitted.
5. Preserve `_canonical_await` from the canonical appendix, coupled to the corrected `_settle_worker`; do not copy a second wrapper. It registers before the bounded wait and retains unresolved workers/originals. Shared helper `830098bf` includes the accepted SQLAlchemy receiver-name correction (`sql_connection`), so plan `4854`'s older receiver spelling must not overwrite it. The strict native/guard/registry and original task-owner gates are unchanged.
6. Apply custody 514–558 to the readback bind-negative: `_canonical_await` invokes the exact finish inside `invoke_and_close_allocations`, which calls genuine `close_owner_original` for allocated originals on their actual allocating task. Retain exact commit primary/notes, first committed outcome and allocation counts. The never-entered second original has actual `terminal_release_complete` after real close and still `transaction_outcome is None`; no fake rollback outcome. Assert release before count readback. Factory failure remains one allocation; bind failure remains two.

All body oracles remain before final fixture shutdown. Shared close may retain resources and fail; it cannot repair rows or turn incomplete release into success. A pytest yielding fixture's `primary` covers setup exceptions, not arbitrary test-call exceptions; retain that qualification rather than claiming otherwise. Actual async close remains cooperative and same-task, with retained outer tasks and ROOT's bounded process as the final limit. This audit does not authorize a broad rewrite of main race tests or new fault cases.

## Coherent fixture composition

Use one early phase extraction immediately after clock/key construction (canonical opt-in moves the original later extraction). Normalize `snapshot_probe`, `overflow_canonical`, and `overflow_session` to `pending_action` before the sole phase assertion, while preserving the raw request value as `record_probe` for its specific changes. The accepted closed phase set is the original five (`pending_action`, `completed_action`, `prepared_open`, `prepared_pending`, `prepared_completed`) plus `canonical_consumers`, `child_memory_consumer`, and `preservation`.

- Preserve positional `LockoutCase` fields through `counters`; append only defaulted `canonical_consumers`, `old_child_memory`, and `preserved_rows` fields and corresponding keyword yield arguments. Extend `OldCanonicalConsumers` with its three required next-proof fields and matching constructor arguments, not defaults.
- Canonical opt-in replaces only the old localhost credential's public key/user handle with genuine test crypto before insertion. It produces actual **old** login/DPoP, pending registration and two local step-up grants before freeze. Remaining-consumer setup saves the returned next nonce and a separately signed unused proof; do not consume it before retirement or issue another options request that changes the exact admission count.
- Preservation alone maps preparation to `prepared_open`, yielding live members of all eleven retirement families, then adds relational-only adult/child controls and actual owner non-admin credential insertions. Child-memory opt-in is independent; it uses genuine consent, local source/evidence staging and consumed local grant, with rolled-back lower-write positives. Neither phase routes through canonical opt-in or changes default three-session assertions.
- All optional authority-producing setup finishes before `clock.advance(1)`, authenticated scope, snapshot and reservation. `overflow_canonical` changes the first old credential before its second-credential copy; `overflow_session` changes only the intentionally old-generation second legacy session before commit. `snapshot_probe` yields immediately after genuine scope construction, before run/challenge IDs, snapshot storage or recovery-factor production, inside the unchanged custody-finalized try/finally.
- Keep actual `RecoveryService.consume`, exact factor projection/audit evidence, canonical credential insertion and forwarding factor/replacement counters. The isolated signed candidate/attestation records represent the absent Task 4 edge; they are not a real attestation producer or new-passkey login qualification. Every added consumer test keeps qualification/login-evidence tables empty.

## Exact production and fixture import prerequisites

At inspection, the new support/transaction/record-boundary target files were not yet present. The following main-plan production modules were also absent and must be coherently assembled by ROOT, not replaced by stubs: `adapters/sqlcipher/owner_lockout_repositories.py` (`SqlOwnerLockoutRepository`, `OwnerLockoutFactorVerifier`, `_member_from_row`, `_select_prior_in_tx`, `_replace_member_in_tx`, `_insert_evidence_in_tx`); `services/auth/owner_lockout.py` (`OwnerLockoutReplacementCommitter`); its `owner_lockout_ports.py`; `services/auth/owner_lockout_challenge.py` (`OwnerLockoutChallengeVerifier`); and `deploy/owner_lockout_scope.py` (`ClosedEnrollmentAuthority`, `_ClosedEnrollmentLease`). The record/proof modules already exist and remain prerequisites without re-review here.

Specific existing-file links still required by the approved main graph:

- `owner_auth_repository_facades` must accept `owner_lockout_authenticator`, `owner_lockout_challenges`, `owner_lockout_factors` and expose the genuine `owner_lockout` facade; the inspected current function at `owner_auth_repositories.py:47` has no parameters and no such facade. Register it on the already-built accounting factory, not a second factory. Preserve existing facades/action registration and real repositories.
- Canonical owner-admin credential admission must initialize the narrow recovery epoch in the **same writer after successful ownership closure**. The dispatched migration occurs before synthetic owner insertion, so schema backfill alone cannot establish this fixture's epoch. Preserve owner/subject generations. Main repository initialization and closed-scope observation must share exact target, installation and factory identity.
- `LocalAuthenticationService.require_uow_factory` must be present for factor verifier/committer construction; the existing passkey service already has its corresponding identity assertion. Add the approved local assertion, not an auth substitute. Full schema `0026` is already present; schema existence alone does not supply these service/facade contracts.
- Preserve the approved remaining Task 1/2 marker/model/reader work: `WebAuthnChallengePurpose` includes `owner_recovery`; prepared rows carry strict `authority_retired_at`; raw historical loads remain historical while live prepared/proposal/claim consumers reject retirement; canonical independent step-up load/consume use strict grant marker checks/CAS; the direct child-memory lower SQL includes both retirement predicates. These are required consumers of the assembled tests, not new requirements or authority to revisit completed local/no-claim changes.
- Record Task 5's accepted `MAX_GENERATION` preflight belongs immediately after exact authenticated prior selection in `_mutate`, before inflight/final grant/challenge/retirement effects. Retain the defensive per-member checks and all factor/exact-selection validation. The two version-ordering tests require zero callback effects, not merely rollback equality.

Existing fixture imports resolve to actual source, not new producers: installation `issued_install`, `_prepare`, `_dispatch`, `KEY`, `NOW` (`test_installation_ownership_lifecycle.py:592,655,675`); recovery constants and binding (`test_owner_recovery_runtime.py`); canonical persistence `_credential` (`test_webauthn_persistence.py:103`); pure real-crypto `_user_handle`, `_proof_public_key_b64`, `_assertion`, `_registration_attestation` (`test_production_owner_passkeys.py:227,245,1341,1376`); full durable `_snapshot_in_uow` (`test_search_status_budget_writes.py:284`); and actual accounting factory/key helpers (`tests/identity_support.py`). Use only the listed crypto helpers, not synthetic principal/grant seed helpers as authentication evidence. These are source-resolution checks, not imports executed by this reviewer.

## Finite authored inventory and disposition

| Group | Selectors | Parameter-expanded authored cases |
| --- | ---: | ---: |
| Main transaction, including the two earlier reconciliation functions | 26 | 34 |
| Canonical subject-null login / pending registration / independent step-up | 3 | 4 |
| Remaining old loopback proof / direct child-memory writer | 2 | 2 |
| Preservation plus eleven family failures and receipt-insert failure | 2 | 13 |
| **Transaction module subtotal** | **33** | **53** |
| Separate record-boundary module: run tamper 3, SQL capacity 3, epoch 2, cross-scope 1, version ordering 2 | 5 | 11 |
| **Named connected assembly subtotal** | **38** | **64** |

These totals are finite source arithmetic, not collection or execution evidence. Do not add the already-completed 40 pure record cases, local five, no-claim controls, migration/retention groups, or obsolete proof tests to this connected count. The separately staged terminal/readback four and closed-scope fifteen remain their own existing 19-case group; no duplication or expanded acceptance is implied. ROOT should preserve exact source packets, verify coherent assembly, then release bounded finite groups under its own runtime custody. No installed/home/Phase 1 readiness or Task 4 qualification follows from this assembly audit.
