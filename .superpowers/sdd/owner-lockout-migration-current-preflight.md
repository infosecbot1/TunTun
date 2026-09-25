# Owner lockout migration: current-source preflight

Source-only review, 2026-09-24. No Python/imports, migrations, tests, lint, Git,
network or installed-state operations. Only this report was written. This is
independent migration adoption evidence, not acceptance of the full transaction
plan or a completed recovery outcome.

## Verdict

The existing migration-test appendix is source-ready to stage for ROOT-owned
schema RED against the now-present explicit 0025 predecessor. Its legacy seed
rows and preservation/shape/refusal assertions match current source. No upgrade
or downgrade DDL incompatibility with search 0025 was found.

Integrated adoption is **not ready**: one P1 live-consumer compatibility issue
and one P2 existing-fixture reconciliation omission need scoped correction.
Neither calls for changing the approved recovery authority/design.

## Findings

### P1 — Retained challenge FKs collide with ordinary-login expiry cleanup

Main plan `Concrete stored-schema builder` (lines 6000–6015) adds a persistent
`owner_lockout_runs.registration_challenge_id` FK to `webauthn_challenges(id)`.
Later login/qualification tables also retain challenge IDs. The run remains
after completion or cancellation; neither deletion nor cascading evidence
removal is an approved solution.

Current `apps/core/src/tuntun_core/services/auth/owner_passkeys.py:1429–1441`
unconditionally deletes a bounded batch of *all* expired canonical challenges
before reserving a new slot. Calls at lines 200, 501 and 799 put this on ordinary
login, registration and step-up preparation. Once a retained run challenge
expires, this DELETE selects a referenced parent and fails the enabled FK
constraint. Because cleanup is global, the failure can affect another ordinary
ceremony/household too. After the original short recovery deadline, replacement
ordinary login can therefore fail before its challenge is created.

The main plan contains no change to this existing challenge cleanup. Its future
login-evidence pruning statement at lines 6112–6125 is a different operation.

Required narrow adoption delta: the bounded candidate SELECT must exclude IDs
referenced by the run, login-evidence or qualification tables, retain normal
expiry cleanup for unreferenced challenges, and apply LIMIT after exclusion so
retained rows cannot starve cleanup. Preserve the FK and immutable evidence;
do not swallow IntegrityError, disable FKs, cascade/delete runs, or restore old
authority. ROOT needs a real SQL regression proving retained expired challenge
survival, removal of unrelated expired rows and a subsequent ordinary challenge
reservation. A synthetic schema row proves retention mechanics only, not
authenticated ordinary login/recovery qualification.

### P2 — Current-head inventory updates must preserve explicit historical tests

Task 1 lines 337–347 names existing current-head expectation updates but does
not supply the exact table/trigger inventory reconciliation. Current
`tests/integration/storage/test_migrations.py:131–148` still declares the 0024
head as 65 tables; `EXPECTED_HEAD_TRIGGERS` at lines 50–62 also lacks search
0025's two triggers. The test at lines 1783–1784 compares exact inventories.
After 0026, head must contain the existing 65 tables + search subject binding
+ six lockout tables = 72, and existing 13 triggers + two search binding
triggers + seven lockout evidence triggers = 22. The missing search component
is inherited 0025 fixture drift, not a new lockout schema defect.

Do not simply enlarge those shared sets: the explicitly-0023 atomic downgrade
test at lines 2054–2080 currently derives its expected schema from the head sets
minus installation ownership. Preserve its actual 64-table/10-trigger 0023
inventory separately, or subtract the exact later-revision inventories too.
Likewise the ownership downgrade test at lines 1788–1805 currently upgrades
`head` yet expects rollback to 0024. Preserve its declared historical scenario
by pinning setup to 0024, or explicitly test current-head transactional rollback
and expect 0026; do not claim a failed multi-revision transaction committed its
intermediate 0024 state. The approved instruction to preserve the historical
0024 scenario favors pinning that setup.

This is a finite fixture adoption correction, not permission to change explicit
historical restore/release/downgrade revisions throughout the file. Package,
timer and lifecycle current-head literals also remain inherited 0024 expectations
and are already named by Task 1 for reconciliation.

## Compatibility checks that pass source review

- Current 0025 is `0025_search_operation_subject_binding` →
  `0024_installation_ownership`; it adds one table, one index and two triggers.
  Its only parent references are search household and subjects. Search 0023 has
  no challenge FK either. Scanning all current migration references finds no
  existing incoming challenge FK or challenge-table trigger to lose during the
  proposed rebuild. New lockout referencing tables are created after rebuilding
  and dropped before the reverse rebuild.
- Proposed challenge copy preserves 0013's 27 columns, existing outgoing FKs,
  both UNIQUE keys, both indexes and all four existing purpose branches. Only
  the recovery purpose is added to the three purpose constraints. Candidate
  credential ID intentionally has no credential FK. The explicit non-NULL
  capability closes SQL three-valued-logic acceptance for the new branch.
- Additive grant/proposal/prepared markers avoid rebuilding heavily referenced
  legacy tables. 0015's generated conversation-session column, FK rewrite and
  all three immutable session-binding triggers survive. The appendix's owner,
  grant, admin session, proposal, preparation, credential and four old challenge
  seed rows satisfy the current prior constraints and linkage.
- Upgrade/downgrade use the real migration environment's BEGIN IMMEDIATE and
  transactional DDL (`apps/core/migrations/env.py:15–43`). Invalid owner upgrade
  rollback remains meaningful even though validation occurs after earlier DDL.
  The downgrade emptiness/marker/epoch gate precedes mutation; reverse FK order
  is correct and never crosses 0024/0025. The ten evidence refusal cases openly
  retain their necessary parent rows; they are not isolated OR-branch coverage.
- Appendix whole-database snapshots automatically include current search tables,
  indexes and trigger SQL, plus seeded incomplete coverage and unavailable
  installation ownership. Search operation rows themselves are empty in this
  fixture, so this is not populated-search-row preservation evidence.
- Task 1 maps actual reader seams: local grant SELECT/load/replay, credential
  step-up grant SELECT/parser, SELECT-* preparation/proposal readers, staged
  proposal projection, and the challenge purpose Literal/allowlist. Strict new
  marker reads must land with the schema/partial-fixture changes, not default
  missing columns to unretired authority.
- `tests/identity_support.py:3731–3796` applies only the partial identity chain
  through 0016. Its planned marker-only helper use is appropriate; full 0026
  would incorrectly require search/prepared/WebAuthn schema absent there.
- `apps/core/pyproject.toml:82` and `Makefile:100` already package/assert search
  0025 and its empty binding table. Preserve these and add 0026 exactly; no build
  or install is needed for the appendix's AST/TOML/source-string gate.

## Reviewed source checkpoints

SHA-256 prefixes (full files, not runtime evidence):

| File | SHA-256 prefix |
| --- | --- |
| approved implementation design | `9901806150a4e151` |
| main transaction plan | `a7e728f05258bc6a` |
| migration-test appendix | `23ffb875dafa4dc9` |
| migration 0025 | `ca7a7b66e9696022` |
| migration 0013 | `4298fe23e7d4d686` |
| owner_passkeys.py | `d0daa6a195113263` |
| test_migrations.py | `82671f8fbd2baf89` |
| test_package_smoke.py | `9ce36e64eea68718` |
| identity_support.py | `25188ec22ee00933` |
| apps/core/pyproject.toml | `b8643b0e32fc152a` |
| Makefile | `474110a54996574e` |

ROOT retains the finite selectors already in the appendix: source/package,
eight upgrade/shape/preservation selectors, safe downgrade/re-upgrade and ten
refusal cases. The missing 0026 is valid initial schema RED; current 0025 is no
longer an unmet prerequisite. No tests were run and no passing result is claimed.
