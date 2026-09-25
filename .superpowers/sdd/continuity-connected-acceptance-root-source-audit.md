# Connected acceptance — preparatory ROOT source audit

Source preparation only; no Task 6 implementation or runtime authority. Startup
worker owns all runtime. The planner's future new code still needs ROOT reading.

ROOT read full inventory107526 and main Task6/global task boundary. Accepted
producer, canonical existing-owner closure, restore and packaging matrices are
inputs, not instructions to repeat every old test. Proposed scope is new real
producer-to-consumer tests and narrow byte-preservation assertions in two existing
successful deletion tests; no first-owner ceremony or installed acceptance.

Existing fixture/test source read in full for relevant bodies:
- test_completed_profile_delete_unlinks_every_managed_backup_archive and its
  lifecycle_database fixture: temporary private migrated database, real managed
  archive creation/verification, actual ProfileDeletionService, local factory
  finally-close. _seed_deletion_inventory uses only fixture SQL and fixed NOW;
  _seed_deleted_profile_memory calls local SqlMemoryRepository with finally-close.
  _sql_profile_deletion_service uses fixed test keys/in-memory secret provider,
  real SQL catalog/maintenance and post-deletion archive creation, no provider I/O.
  _create_real_managed_backup, _backup_create_command and _active_profiles_in_archive
  use local backup files, cryptography and SQL, not external/network services.
- test_passkey_revoke_consumes_action_bound_step_up_grant_once: fixed _NOW, synthetic
  P-256 material, seeded ordinary existing-owner/session/grant rows, real bound
  ProductionOwnerPasskeyAuthService revoke and factory finally-close. Relevant
  _seed_owner_and_passkey, _insert_extra_passkeys, _seed_admin_session_and_grant
  bodies are local fixture SQL. Storage migrated_database uses owned temporary
  private path, fixed key and fixture engine disposal/file cleanup. This is not
  a first-owner/genesis producer and must not be represented as one.
- _verified_sqlcipher_backup uses actual file bytes/hash/stat to construct its
  finite existing VerifiedBackup interface. Real encrypted_backup must produce
  the snapshot; no fabricated SQL success is acceptable.
- ConnectedOps/_connect_installer and the existing real install/uninstall test:
  only production preparation/initialization are delegated. Registered storage CLI
  runs in-process via patched subprocess.run; FakeOps.stop_service records an
  event, not a system command. uninstall_preserving_state removes only its passed
  temporary runtime tree/current link/launch-agent fixture, preserves data/models/
  backups. Future test must keep exact temporary issued layout and FakeOps seam.
- Fresh continuity _pipeline and real recovery composition; _bundle,
  _write_sqlcipher_fixture, and associated commitment helpers inspected. Existing
  helper DB_KEY is bytes1..32 while issued KEY is bytes0..31: future plan must
  explicitly bind recovery rows/bundle to issued KEY. Prefer real snapshot after
  checkpoint so encrypted WAL contents are not silently omitted. Recovery rows are
  test factor/root evidence only; they cannot stand in for genuine positive genesis.

Already audited issued_install source from startup preparatory audit remains the
same synthetic temporary authority boundary. Fresh target public-readiness denial
may use inert test context only; forbid actual installed context/native/signing and
verify denial happens before positive record access. Neither construction nor
readiness fixture may start a provider/device/listener/native executable.

No execution permission follows from this source note. All new test code, scoped
existing-test diffs and finally cleanup must be read before bounded commands are
authorized. Outer180s and inner10s bounds, existing .venv, no-cacheprovider and all
standing Git/network/installed/credential/native/robot/VPN holds remain.

## Full plan review
ROOT read complete913line connected acceptance taskplan (b3d9c1,2ffbb2,cbe36f,
86e77d). Required two small source-only corrections: explicit issued_install
fixture re-export and fresh-case original producer SQL still eligible/snapshot
assertion. Planner applied both; final planSHA f7ce1431d85e2281c034fe0d18e1e56fc793edcfd9309a49fe9ec4156fabf7c5.
Independent source-only plan preflight requested, no dispatch yet.

ROOT also read actual StagedRestore.activate/abort cleanup, full two unchanged
package/head nodes and direct fixture layout/key patching. Source assertion gates
read Makefile/pyproject and Alembic graph only; they do not build/install or open
an installed database. Future exact final acceptance is six behavior nodes plus
two separately named package/head assertions, not accepted historical matrices.

## Final plan refinement checkpoint
Independent plan preflight read7bd6e1: no blockers. Optional exact original genesis
scope/hash assertions and evidence-timing attribution adopted; ROOT read final
refinements7376b2. Final planSHA
bd2e120bbf2db05773bb49c6ef1809aeaefab006926242b2e438722af0cf3d39.
New connected post-return assertions do not replace inherited upstream marker-
before-publication/native-retirement evidence. Plan remains undispatched until
startup acceptance; all future new bodies still require source audit.

## Implemented source audit and runtime authorization
ROOT read complete437line new test53d75e/eb375f and exact existing deltas2a8761/
6fe94f. Actual issued producer/publicreader precedes all snapshots; real encrypted
backup, registered direct CLI, managed switcher, fresh archive/stage/activate and
temporary FakeOps uninstall remain within audited seams. Source/target probe,
scope/hash, witness bytes, immutable closure identity and actual native/factory/
recovery cleanup are asserted. Fresh uses issued KEY with matching test recovery
keys and fixed clocks, injected presence observations, in-memory secrets, explicit
installed-context/signing sentinels and marker-first public denial. Existing
deletion/revoke changes only add negative marker bytes and identity assertions.
ROOT requested explicit restore reason assertions in direct/managed tests.

Startup81 and targetbinding42 formally accepted. Bounded finite plan gates and
exact3 statics authorized after those two simple assertions; worker owns all
runtime, ROOT no jobs. Independent connected review now source-only. No production
repair is authorized by a failed test; report/scope separately.
