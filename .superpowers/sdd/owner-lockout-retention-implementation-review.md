# Owner-lockout challenge retention — independent implementation review

## Current disposition

The staged seven-case test changes and the narrow shared-custody constructor correction are accepted at source level; no additional P1/P2 finding was found. The initial shared-helper keyword collision is corrected as described below. This initial report does not yet accept an applied production retention predicate or claim the full seven-case behavioral gate has passed.

Read ROOT's `owner-lockout-retention-root-release.md`, the complete accepted retention plan `46b0d6388d51e65590c6df4200b5e9888cb79506e2284e8939b51792d67d8deb`, all changed test source, the complete before/current and planned/current diffs, current genuine options/service paths, shared custody and actual SQLAlchemy constructor/caller source. This is a source-only review: no Python, imports, test execution, runtime, Git, network or production/test edits were performed by this reviewer. ROOT separately authorized the narrow closed-scope review closure; otherwise only this report was written.

## Exact reviewed identities

| Artifact | SHA-256 |
| --- | --- |
| `tests/integration/storage/test_production_owner_passkeys.py` | `ae4ec1cf8d0e1e93c8b6ccd333f051cf2f9196642f943bc8b01e2281cd0ffddd` |
| Test staging package | `2a2a0842a3e6545fd95b11a5963676a173870b956eda6c93eddf68dcd45c2829` |
| Test whole-file beforeimage | `edb00fbd067fb2583de665fd4ba4c6025ca0590f9e2686fe83757c2828d8f1bd` |
| Corrected `tests/fixtures/owner_lockout_custody.py` | `830098bf452e8a3f289b6a91e10339706199a2488c0b7496482a1e8864b26956` |
| Prior shared-helper beforeimage | `32856b6a5bceec4db59adc9c01b7f8cea1ebbfc7f67a53882b4e7dc5bf8f55f8` |
| Unchanged production during reviewed fixture/RED preparation | `d0daa6a195113263e0821f3d091086d9f769c3eedc7646d32be42ea52cd18563` |

Direct `cmp` confirms the staging package's `testStaged` equals the actual test file. Read-only reversal of its ten recorded edits against `testPlanned` reproduces the exact test beforeimage hash above. The full planned/current delta is formatting only, including adjacent SQL string joining without a value change.

## Test staging and genuine service path

The only existing behavioral case migrated is `test_webauthn_open_challenge_quota_cleans_expired_rows` (current lines 1795–1826). Its request sequence remains ten requests, 60 seconds, six requests, exact quota denial, another 60 seconds and a successful request; both final open and total challenge counts remain exactly seven. `_owner_service` supplies the same real class, relying party, clock, no-local-auth setting and binding material as the removed inline constructor. It does not replace the quota consumer.

The two shared seed helpers add only optional keyword-only `custody=None` and a conditional context-manager selection. Their SQL/values and all other callers remain unchanged. With the default, they still use the original `engine.begin()` path. Every one of the seven selected retention cases supplies actual custody; no selected case retains the unconditional-deleting `migrated_database` parent fixture. All other existing test bodies are unchanged.

The appended tests call `ProductionOwnerPasskeyAuthService.create_passkey_options(PasskeyOptionsRequest())` directly, with the genuine registered factory and verifier. The actual path admits rate use, loads the current owner, generates/seals real options, invokes `_reserve_webauthn_challenge_slot`, inserts the challenge and commits its original transaction. No return value, authority/context, repository result, terminal flag or cleanup boolean is fabricated. These tests prove ordinary options issuance and relational retention, not assertion verification, authenticated recovery, normal-login qualification or Task 4 completion.

The three family cases first issue genuine options, then seed explicitly schema-only run/login/qualification evidence with real enforced foreign keys. The existing canonical credential/session fixtures satisfy the qualification links. The three tables' row bytes and retained challenge rows are compared before teardown; fake JSON/HMAC content is never passed off as authenticated lockout evidence. Each case creates exactly 65 removable expired rows, with the retained rows expiring earlier. The two subsequent real options calls require exactly one and then zero removable rows left, unchanged retained evidence/challenges, real fresh login rows with exact timestamps/options challenge digest and an empty FK check. Thus skipping cleanup, removing the batch bound, excluding references only after the limit, deleting evidence or refreshing retained deadlines cannot satisfy the oracles.

The three missing-table cases retain the 0026 head declaration, remove exactly one empty reference family, and call the actual options writer. They require a missing-table `OperationalError` and unchanged challenge rows/head. They deliberately do not assert whole-database zero effect: rate admission is a separately committed transaction. No missing-table fallback or historical-schema capability detection is authorized by these tests.

## Custody, setup and the corrected constructor collision

`_retention_database_at` registers custody before engine/migration/factory allocation. Alembic receives the actual connection from `owner_sync_connection`, then removes that supplied-connection attribute; there is no hidden migration engine or fabricated async owner for synchronous setup. Seeds and observations use the same guarded synchronous scope. The in-body async context retains the actual body exception, while `close_owner_custody` proves real original/native/saved-guard/registry release before disposal and the exact DB/WAL/SHM cleanup. Failed proof retains resources rather than deleting a path. The service's internally allocated originals remain observed on their actual task.

ROOT's first seven-case run exposed a genuine helper setup defect, not behavioral RED: `observe_sql_initialize(connection, engine, *args, **kwargs)` used `connection` for its receiver. Actual SQLAlchemy `Connection.__init__` (`engine/base.py:130–137`) has a distinct `connection=` argument, and its `first_connect` (`engine/create.py:753–770`) calls `Connection(engine, connection=_AdhocProxiedConnection(...), ...)`. Python rejected the observer before entry with multiple values for `connection`.

Independently compared `owner-lockout-retention-custody-correction.json` before/after to actual source. Its beforeimage hashes to the accepted `32856b6a…`; after equals actual `830098bf…`. The complete correction is the receiver rename to `sql_connection` at three uses and one explanatory comment. The original `*args, **kwargs`, including SQLAlchemy's `connection=`, still reach the genuine constructor unchanged. The lexical construction record is rooted before the original constructor; nested first-connect construction restores the outer context through the unchanged `finally`. No native capture chain, exact original/task ownership, primary retention, release/registry check, shutdown hold or deletion guard changed. This is an implementation compatibility correction, not a weakening of custody or a new case.

Read ROOT's saved fixture evidence: `owner-lockout-retention-fixture-red.json` classifies all seven failures as setup failures, preserving scratch/roots until process exit. `owner-lockout-retention-fixture-verification.json` records the corrected quota control's terminal `7aa056`, exit 0, one passed with one known warning in 2.58 seconds. These are ROOT-owned results. They establish neither the three-family behavioral RED nor the eventual seven-case GREEN, and the earlier failed scratch is not represented as cleaned up.

## Pending narrow production review

The accepted production design is limited to the three `NOT EXISTS` reference exclusions inside the expired-candidate selection, before the existing 64-row limit. Quota constants/query/parser/denial, real options orchestration, schema constraints and evidence history must remain unchanged. Review the applied exact successor against the saved production beforeimage and record ROOT's finite behavioral RED/GREEN separately. No wider passkey regression, installed operation or connected owner-lockout acceptance is inferred from this unit.

## Applied production source closure

Accepted the bounded production retention change at actual `owner_passkeys.py` SHA-256 `7223c6ce3235a876d74259bd0ab9b91211e161d9c7893fbff51a4a3efcf6dd1f`. No P1/P2 finding was found. The authoritative current package is `owner-lockout-retention-production-current.json`, SHA-256 `b9c4691667e51b2f9a1bcb25a0ea1634159041a4cb4a65e4627383dbef23bf66`; its historical preformat predecessor is not used for current byte association.

Independently compared the package's complete `after` string to the actual file and inspected the complete whole-file before/current diff. The `before` string hashes to `d0daa6a195113263e0821f3d091086d9f769c3eedc7646d32be42ea52cd18563`; replacing only the package's `newSQL` with `oldSQL` in `after` reproduces that same whole-file hash. Every byte outside this candidate-selection SQL is unchanged, including the restored existing interfunction blank line, helper signature, bind parameters, quota constants, quota SELECT, expiry parser/validation/denials and all options/credential/session orchestration.

Current lines 1438–1446 exclude exactly the three durable incoming challenge-reference families: run registration challenge, login-evidence login challenge and qualification login challenge. All `NOT EXISTS` predicates are inside the candidate SELECT and precede `ORDER BY challenge.expires_at LIMIT ?`; the unchanged parameter is `_CHALLENGE_CLEANUP_BATCH` (64). Each referenced column has its existing unique lookup key in 0026. Expired referenced challenges remain untouched regardless of the state/expiry of their referencing evidence; removable expired challenges still make bounded progress. No evidence DELETE, FK suppression, deadline rewrite, schema detection, missing-table fallback or successful recovery/qualification authority is introduced. The change matches the accepted complete helper in plan `46b0d638…`.

Read ROOT's saved `owner-lockout-retention-behavioral-red.json`, associated with production `d0daa6a1…`, tests `ae4ec1cf…` and corrected custody `830098bf…`: terminal `f57d70`, exit 1, six failed/one passed/one known warning in 12.75 seconds. Unlike the earlier fixture failures, all three family failures reach the real options helper's old DELETE and raise SQL foreign-key errors; all three missing-table cases fail because the old helper does not raise; the existing quota control passes. This is the intended finite behavioral RED. Source acceptance does not anticipate a GREEN result; ROOT's current-source seven-case execution and any wider regression evidence remain separately owned and must be recorded independently.
