# Owner Search Task 3 — source-only fixture/integration preflight

2026-09-22. Root preparation while current approval aggregate70760 consumes frozen
source. This is not implementation, an executed test, a change to the accepted
Search design, or permission to start Task3. No Python/SQL/import/collection was
run for this preflight. Sources were read with shell tools only.

## Binding references and ownership

- Design `owner-search-design-draft.md`, SHA0d931682.
- Plan `owner-search-plan-draft.md`, SHAb2b997f4, Task3 lines315–459.
- Task1 remains an unexecuted staged connected HTTP test. Task2 test authoring is
  also staged only. Actual Search execution still waits approval acceptance and
  fresh baseline; Task3 consumes verified Task2 records/projector.
- Do not edit existing snapshot modules while the current aggregate imports them.
- This preflight adds no code, new guard, public type, schema or dependency.

## Concrete fixture facts that prevent false REDs

1. `test_production_owner_passkeys.py:232` seeds a real sole owner/passkey/current
   owner authority, but the owner label is the literal bytes
   `b"service-passkey-owner"`, not a valid ProfileCrypto envelope. A Search fixture
   enumerates the owner itself. It must reseal this label under the same synthetic
   `keys.profile`, household, subject and version before calling Search. The metadata
   fixture already demonstrates the correct update at
   `test_owner_metadata_views.py:53–74`. Otherwise the first test fails on unrelated
   fixture corruption instead of empty scaffold output.
2. The seeded owner is active and counts toward sixteen. Boundary fixtures must seed
   fifteen additional active profiles for the sixteen-row success and sixteen
   additional profiles for the seventeen-row whole-read failure. Inactive/cross-
   household records are additional but do not count toward the selected corpus.
3. Use the same function-scoped async factory and clock for the real
   `auth._owner_service(factory, None, clock)` (production
   `ProductionOwnerPasskeyAuthService`, line159), admin-session seed and WebAuthn
   authority seed. `_principal` is valid from `_NOW` with fifteen-minute idle and
   eight-hour absolute limits. Search requires the real sole-owner method, not the
   older public backup reader's weaker protocol surface.
4. Backup fixture `_insert_complete` in `test_owner_backup_views.py:153` creates a
   complete metadata row with consistent manifest JSON/hash/archive/size/chunks.
   Its synthetic archive path is deliberately not opened. Reuse its faithful row
   shape or adapt the helper to a local fixture; do not replace it with a partial
   row that fails parser validation before the intended assertion.
5. The public backup page is ordered `created_at DESC,backup_id DESC`, size100.
   The after-page test must deliberately put its sole matching backup at row101 or
   later under that exact order, not insertion order. Keep all earlier rows valid.
   Test256 valid household backups and257 sentinel overflow separately.
6. Current backup labels are ASCII confirmation identifiers. `_CONFIRMATION_LABEL`
   accepts the existing backup-/post-deletion- forms, not arbitrary Unicode labels.
   Unicode fidelity should be proved on profile labels; backup fidelity uses exact
   valid persisted confirmation labels. Do not broaden backup-label grammar to make
   a new Search fixture pass.

## Exact scalar snapshot seams

`owner_metadata_snapshots.py:112–219` already exposes `ProfileSnapshotData` as a
nine-field immutable tuple. `_profile_snapshot` validates canonical UUIDs,
household, class, active integer, version, envelope bounds and timestamps. The new
search selector should reuse the parser but has its own active-household query,
canonical-ID order and17 sentinel, not public `select_profiles` paging semantics.
An inconsistent selected active row with revoked_at is whole-read corruption;
ordinary inactive/revoked rows remain unselected and undecrypted.

`owner_backup_snapshots.py` already exposes `BackupSnapshot` as a nine-field
immutable tuple and `_snapshot` validates complete/incomplete lifecycle states,
labels and manifest coherence. Search must add household_id to selected scalars,
check it before `_snapshot`, retain existing descending created_at/id order, and
use257 sentinel. The existing public selector selects101 and must not be reused
or unioned for the complete Search corpus.

The one worker callback returns `(profile_data_tuple, backup_data_tuple)` only.
Do not return profile dataclass instances, SQL rows, cursors or repositories.
`repository_facade.py:1355–1450,1540–1570` recursively snapshots exact tuples and
safe scalars/UUID/UTC datetime values. The UoW's64 caller-record retention bound is
not a reason to reduce the256 backup requirement; existing scalar tuple designs
avoid carrying caller dataclass records across the worker boundary. This source
inspection does not substitute for Task3's maximum-corpus runtime test.

## Tokens, authority and publication

`BackupTokenCipher.seal_handle(context, backup_id)` uses keys.profile with the
same household and exact current owner context. The prefix is backh_v1_ plus72
base32 characters (81 total). Search result ID prepends owner_record:backup:
(101 total). Decode only the suffix in tests; compare actual logical UUIDs, not
randomized ciphertext across calls. Existing AAD includes session, household,
subject, generations and source key. Do not invent a new stable token lifecycle.

Source SQL observation must distinguish the one dual-enumeration callback from
the mandatory real owner-authority/session SQL. Assert the callback queries only
subjects and managed_backups; a blanket assertion banning auth tables in the whole
reader would incorrectly reject required authorization.

For ordering/cancellation tests, observe actual rollback and actual
AsyncUnitOfWork.__aexit__ completion. Current approval tests at
`test_owner_approval_views.py:208–278,1431–1523` provide corrected task cleanup and
real-exit patterns: always delegate real exit in the owning task, even when a
pre-exit gate is cancelled; annotate primary failures with secondary errors.
Do not copy the older gate-only wrapper that skipped real cleanup.

The expected Search order remains first real sole-owner auth, one dual snapshot,
second real sole-owner auth, explicit rollback, completed actual exit, handle
sealing/projection, final time/context/filter fence, return with no further await.
Initial time is sampled after lock acquisition. Task3 must still execute each
required clock/cancellation/corruption matrix and independently review the result.

## Evidence inspected

Root outputs f81621 (plan/snapshot parsers), da1fac (backup/metadata fixtures and
token codec), 0dd97d (owner seed and corrected gate helpers), d58304 (worker-result
inspection), and3a4028 (real owner-service factory, DTO limits and backup reader).
All future feature gates are NOT RUN; this preflight is preparation only.
