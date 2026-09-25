# Owner-lockout schema implementation — independent source review

## Disposition and exact scope

Accepted for the bounded schema/packaging unit. No P1/P2 finding remains in the reviewed source. This is not acceptance of connected lockout services, authority-retirement readers/writers, retained-challenge cleanup, Task 4 qualification, installed operation, or the complete owner-lockout goal.

Reviewed by the independent source-only reviewer. No Python, imports, collection, tests, lint, Git, network, native resource allocation, installed state, or production edits were performed by this reviewer. The only authored file is this report.

Current SHA-256 identities, independently read from disk:

| Source | SHA-256 |
| --- | --- |
| `apps/core/migrations/versions/0026_owner_lockout_transaction.py` | `2e3fbe71eda28ab358d631a3b81643b8d6717d5b6bc5033675b2eaddc41e5963` |
| `Makefile` | `6825bfdb856f34a8a09fce6283015a23d1046f95d8639b8a1419b48945b4e647` |
| `apps/core/pyproject.toml` | `203e94ef6223f12b0fd35b138a62b32c9424da4c86815aff2168fc9f53a4ef54` |
| `.superpowers/sdd/owner-lockout-schema-implementation-source.json` | `56d16638b0310a08f2a36efc7a22b9a3da37270d1bae27043688c9e015894eba` |
| Frozen main transaction plan | `a7e728f05258bc6acd72e1dfbde9088e5c4732a5cf3aca70c87b91980f85c5da` |
| Reviewed migration test module | `e476889a927737c6b615b104f0f4f2912368e0e593796b366d6eed019a168f28` |

## Plan and implementation correspondence

Read the complete 450-line migration and the complete preformat-to-current textual delta. The staged assembly corresponds to the adopted main-plan migration helpers, final six-table builder, immutable-trigger generator, challenge rebuild and complete upgrade/downgrade entry points. The difference is formatting, including adjacent string literal wrapping and one whitespace-only SQL capability-list wrap. There is no additional production authority path in this assembly. ROOT's separately recorded AST check is corroborating evidence, not an AST check executed by this reviewer.

The migration revision is exactly `0026_owner_lockout_transaction`, descending from the actual `0025_search_operation_subject_binding`. I read the actual 0025 migration and the prior challenge schema. Existing 0023/0024/0025 migration files are not rewritten by this unit.

## DDL, history and constraints

- Lines 13–40 add nullable retirement markers to grants/proposals; lines 405–410 add the prepared-mutation marker and the new schema. These are additive columns, not rewrites of historical grants, bindings, integrity values, consumption times or prepared/proposal rows.
- Lines 103–128 create the narrow `(household_id, owner_subject_id)` recovery epoch and seed generation 1 only for existing current owners. Invalid current-owner subject/household/profile/activity/revocation or non-positive/non-integer generation/version data rejects migration. Identity owner/profile/subject generations and setup closure are not changed. An empty current-owner set seeds no owner authority.
- All six adopted tables are present: epochs, runs, snapshots, retirement receipts, login evidence and qualifications. UUID, byte-bound text/blob, fixed digest/MAC, integer range, state/null-group, timestamp-order and scope/uniqueness checks match the plan. Candidate credential reservation deliberately has no credential FK before insertion. Registration challenge, recovery grant, actual session, login challenge and qualification credential references are present where required.
- Run uniqueness covers proof-key/idempotency, reserved credential, registration challenge and recovery grant. The unfinished-run partial unique index includes `replacement_committed` until qualification, and the current/expiry indexes preserve the planned keys. Snapshot member count and blob capacities, receipt limits and signed-integer recovery overflow exclusion are retained.
- These SQL shape/relational checks are not represented as strict JSON/calendar validation, HMAC authentication, cross-record semantic linkage, phase-specific revision enforcement or final authority selection. Those remain the adopted typed reader/writer responsibilities; this unit does not bypass or implement them.
- Lines 267–280 add UPDATE/DELETE denial for snapshots, retirement receipts and qualifications. Lines 411–415 deny login-evidence UPDATE. Deliberately not adding a login-evidence DELETE trigger preserves the adopted bounded pruning requirement; it does not authorize deletion of qualified evidence by future writers. The total addition is six tables and seven immutable-evidence triggers.

## Challenge preservation and foreign keys

Lines 283–402 explicitly copy all 27 challenge columns, preserving rows including historical binding/snapshot HMAC bytes, consumed timestamps and subject-null login challenges. The four existing purpose branches, action-binding requirements, foreign keys, unique challenge hash and unique credential reservation remain present. Both legacy challenge indexes are recreated with their original column order.

Only the adopted `owner_recovery` purpose is added. It requires the subject, reserved credential, idempotency key and action binding; restricts access to loopback and capability to non-NULL `owner_admin`; and excludes prepared mutation, authentication grant, admin session and session version. In particular, the explicit `capability IS NOT NULL` closes the SQL CHECK/NULL hole for the new branch. Credential reservation still does not require an already-inserted credential.

The reviewed historical schema through actual 0025 has no incoming challenge FK; 0025's search subject binding references the search household and subject, not challenges. Upgrade rebuilds challenges before creating the new referencing tables; downgrade drops those tables before rebuilding the old challenge schema. Neither path disables foreign keys. Both end with `PRAGMA foreign_key_check`. The existing migration environment uses the qualified connection and a transaction/`BEGIN IMMEDIATE` with transactional DDL; it supplies rollback for a later seed validation or copy failure. No plaintext/offline fallback was introduced.

The actual 0025 search table, index and two triggers are not touched. Existing installation/search coverage truth is neither promoted nor rewritten.

## Guarded downgrade and reviewed test oracles

Lines 420–450 check all five evidence/run tables, any non-baseline recovery epoch, every `owner_recovery` challenge and each of the three non-NULL retirement markers before any destructive DDL. Thus consumed/expired/historical evidence is not silently discarded to re-enable old authority. Only the empty-evidence/baseline-epoch case removes the new objects, restores the four-purpose challenge schema and drops unused markers. The helper independently guards grant/proposal marker removal as well.

The reviewed 20-case migration module is meaningful for this unit: its preservation snapshot compares old row values/columns, FKs, index shapes and trigger SQL; it seeds legacy challenge purposes, grants including consumed history and relevant owner/prepared/proposal rows; checks the new constraints, immutable evidence and recovery-purpose negative shapes; verifies safe downgrade/re-upgrade; checks every downgrade blocker without schema/data/version drift; and rejects an invalid current owner without partial migration. It does not assert that synthetic relational evidence is genuine recovery or login authorization.

## Packaging delta integrity

Read both entire saved before/current diffs and directly compared the two package `After` strings to the actual files. `pyproject.toml` adds only the 0026 force-included asset. All prior revision asset entries, including 0025, remain.

The Makefile change is exactly the three recorded replacements within the existing wheel smoke recipe: include the 0026 asset assertion; advance the expected head; and assert the six new tables, three retirement columns and initially empty run/qualification tables. Prior search coverage, empty subject-binding/current/index checks and the remainder of the recipe remain unchanged. Applying the recorded replacement inverse as a read-only string transform reproduces the saved whole-file before hash `474110a54996574ed856e5ac1f4f139bc13ec14789e8c39b70b2d7d3907244c6`. Actual Makefile `$$` shell escaping is preserved; the earlier expected-string substitution artifact is not a defect in current source. This review did not execute the wheel smoke recipe or authorize installed work.

## Separate runtime evidence and remaining boundary

Read ROOT's saved `owner-lockout-schema-green.json`: terminal `c0a25d`, exit 0, 20 passed with one known warning in 6.87 seconds, explicitly tied to migration hash `2e3fbe71…`. That is ROOT-owned execution evidence for this finite migration module. The source disposition above was reached independently; no wider regression, challenge-retention service acceptance, native fixture integration beyond that module, or end-to-end lockout completion is inferred. Connected implementation and its already-required acceptance gates remain separate work.
