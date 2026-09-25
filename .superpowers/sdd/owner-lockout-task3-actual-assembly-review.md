# Owner-lockout Task 3 actual assembly review

2026-09-24. Source-only review of ROOT's five staged production modules and their existing-source integration points against frozen main `a7e728f05258bc6acd72e1dfbde9088e5c4732a5cf3aca70c87b91980f85c5da` and accepted overflow appendix `149507aa2f013cd09cb7586816b73f3ae7dcf9388d6263332887a375fde5e9a5`. I did not author these production changes. No Python execution/imports, tests, lint/typecheck, Git, network or production edits were performed here.

## Findings

No concrete P1/P2 runtime/API/semantic defect found in the inspected assembly. This is a bounded source-review disposition, not runtime qualification or approval of later uninspected edits. ROOT is independently running formatting/type checks and composing prerequisite marker/lower-guard changes; those intentionally incomplete adjacent guards are not reported as defects in this assembly slice.

## Verified against actual source

- All final neutral protocols, challenge verification, signed reader/lease, four repository blocks and complete committer are present. The record/linkage definitions were not duplicated. Import consolidation keeps SQL/deploy ownership out of the neutral committer; the new repository does not import `owner_auth_repositories` back into the registration dependency.
- `LocalAuthenticationService.require_uow_factory` at `services/auth/local.py:294` is the exact object-identity assertion, and both purpose inventories now contain `owner_recovery`. Existing canonical challenge HMAC input serialization remains the producer's helper. Actual local and canonical binding helpers both use `auth.binding\0` plus canonical binding bytes; the recovery wrapper uses its separate existing domain.
- `owner_auth_repository_facades` at `adapters/sqlcipher/owner_auth_repositories.py:55` preserves all five ordinary entries, rejects partial collaborators, checks exact collaborator classes and adds only the optional lockout entry. `_FacadeFactory` still binds per-original async repositories. Canonical epoch initialization at 442 is inside the owner-admin branch after successful ownership closure. Existing closure helper retains a previously closed projection; epoch initialization checks actual current owner rather than rewriting closure.
- Actual record APIs and constructors match their consumers: reservation (not the narrower scope) goes to `canonical_record`; UUID conversion follows strict stored identifiers; complete snapshot/receipt/qualification parsers retain exact membership/linkage; record/view objects are created on the caller side after scalar worker results. No SQL rows/cursors or new public record defaults are returned through the strict worker validator.
- The real factor verifier uses the exact normal `(key_id, digest)` and recovery `(key_id, payload, digest)` material order. Presence receipt constructor and verifier keyword arguments match the existing producer. Recovery audit event reconstruction matches both actual producer payloads, and chain authentication uses current `AuditLedger` key/key-ID fields. Replacement audit consumer and committer use matching payload/domain fields; composition still must supply the configured audit-payload commitment service, as required by the main plan.
- The eleven selectors/CAS families are present, including cross-scope linked rows, bounded 4097 observation, six exact run-owned locators, frozen-versus-current comparison and preserved-state normalization only after real factor verification. Each member replacement compares the original scalar row, verifies rowcount and reads the resulting row. Final grant/challenge consumption normalization is limited to their exact run-owned identities.
- Accepted `149507...` ordering is correct at `services/auth/owner_lockout.py:119–127`: the complete authenticated selection is obtained first; version overflow is denied before the claim check and both final consumes. Defensive `_retirement_updates` checks and record receipt-version checks remain. No capacity or generation limit was widened.
- Original cleanup stays lexical and same-task: `finish` at 223 binds before entry, captures authenticated proof scope before commit, and requires terminal release plus actual `TransactionOutcome.exit_complete`. `_readback` at 166 is reachable only after the original releases; it verifies unchanged proof scope, current closed scope/epoch and authenticated committed effects, without repeating expired ceremony freshness. A tentative view alone is never successful completion.
- `_ClosedEnrollmentLease.close_original` at `deploy/owner_lockout_scope.py:105` retains three bounded real `aclose` attempts, preserves the primary and roots the genuine original before quarantine diagnostics. Exhausted release keeps the registered positive lease denied, so its existing `__exit__` retains the filesystem lock. No clear/reset of native ownership, substitute original, or fabricated terminal result was added.
- Signed records and the exact database check remain separate checks: the deploy adapter resolves the installed context while holding the real lease; the SQL helper uses the genuine active original and `_require_restore_database_in_tx`, then exact ownership projection/current owner. Replay uses the committed-effect reader rather than a new mutation or qualification writer. Immediate checks require no old live authority; replay does not incorrectly reject later normal login sessions absent from the retired membership.

The earlier accepted test-fixture custody amendments remain required when ROOT stages/runs the main fixture, including genuine never-entered originals in bind-failure tests. This review neither substitutes the frozen main's older fixture teardown nor independently certifies that shared helper. No new tests, policy choice, Task 4 exposure or matrix is proposed.

## Inspected afterimage pins

All paths relative to `apps/core/src/tuntun_core/`. Source was read before and after ROOT's concurrent formatting; final anchors above use the following captured pins. Subsequent changes need a delta review rather than inheriting this disposition automatically.

| Source | SHA-256 |
| --- | --- |
| `services/auth/owner_lockout.py` | `ec60517ee2e47806670ecf6fba30a563762eabf7bcc6a0321584d077323813ff` |
| `services/auth/owner_lockout_ports.py` | `3c2c00c585ae9d9272a3b4ab4e4321c6a9637fe1bdd274e45040d09ec4abb617` |
| `services/auth/owner_lockout_challenge.py` | `65eba7d9fd9f49479bbee19c8648b77b2446d89892196bfe2845d6899b2575ec` |
| `deploy/owner_lockout_scope.py` | `0bae7f19d3c514077b97830d9a7b0aef8b20b753ef678e7c668fb1516477b938` |
| `adapters/sqlcipher/owner_lockout_repositories.py` | `c0696403ea74fc5487c7daf754f36425387a6b728b86d7ca7b968b3b7cd08133` |
| `adapters/sqlcipher/owner_auth_repositories.py` | `787ac44f4001f1c569ec3dcf8d26680877c0e66d834d28c779f6b1407a354c7b` |
| `services/auth/local.py` | `3f7b3e1f7c4faccb2d8e3a1a80abd728bfced5136fa1afc8582c90afe49996d3` |
| `services/auth/persistence.py` | `6d7b2c6e390ed4be80b949bf79a9677d393493e2a84c59e222128316c95ae961` |
