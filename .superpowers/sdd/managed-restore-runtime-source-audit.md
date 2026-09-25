# Managed restore — ROOT temporary-runtime source audit

Source-only preparatory audit, 2026-09-24. No managed implementation or test gate
has been dispatched by this record; ROOT must read the final brief and explicitly
assign runtime. Standing external/installed/native-auth/credentials/clock/settings/
device/VPN/network/install/Git-write holds remain.

## Selected managed fixture

Read tests/integration/data_lifecycle/test_backup_restore.py definitions of
_PresenceVerifier, _Recipients, _Database, _Keys, command/binding/auth helpers and
SQLCipher probe helpers. Presence is a fixed synthetic assertion; recipients and
key material are in-memory constants. _Database returns a temporary snapshot.
The archive service/crypto, registered switcher, factory and SQL are real local
implementations. Probe helpers receive temporary Paths and SQLCIPHER_DB_KEY only.

The draft projection _managed_pipeline uses a real head-migrated temporary source,
temporary target with prior probe contents, synthetic archive/key/recipient/presence
ports and an in-memory catalog that rejects forbidden failure writes. It exercises
the actual BackupService and SqlBackupRestoreSwitcher. No network, installed
credential, native prompt or robot is involved. Selected final brief must preserve
that fixture and include actual post-publication projection; a stubbed projection
is only valid for existing tests explicitly scoped to file mechanics.

## Exact container-composition node

Only this node was audited for the prospective gate:
test_production_container_build_registers_timer_provider_once_on_action_registry
in tests/integration/identity/test_production_container_wiring.py.

- Local migrated_sqlcipher_engine fixture creates a private temporary database,
  applies packaged migrations and uses bytes(range(32)); no installed DB.
- ApplicationPaths is created beneath tmp_path. The test context redirects
  container ApplicationPaths.create(None) to that exact temporary application.
- installed_test_production_openai_runtime_identity in
  packages/testing/src/tuntun_testing/openai_runtime_identity.py replaces both
  container and runtime identity Keychain classes with
  TestProductionMacOSKeychainSecretProvider, a class dictionary implementation.
  Fixed test secrets and canonical receipts/anchors remain temporary/synthetic;
  the receipt reader uses a fixed injected datetime.
- The clock fixture is identity_env.clock, a FakeClock. _ReachyStartupSafety only
  records stops in a list and returns a synthetic SafetyReceipt.
- The only presence source invocation uses mismatched binding. In action_memory.py
  that precheck rejects before console.observe; no native local-presence action.
- The test releases its Core process lease and closes the temporary factory.
  No application listener or provider turn is started in this node.

This does not authorize the entire container-wiring module. Other test routes were
not selected by this audit.

## Invariant and layering checks

ROOT read the actual managed atomic_restore/publication exception/finally paths,
checkpoint helper, BackupService.restore error handling, default provider builder
and ProductionContainer builder call. Known database path must be supplied before
ownership admission, and pending-native state must suppress destructive cleanup
inside the publisher before returning to factory quarantine.

tests/contract/test_dependency_direction.py AST-walks local as well as module-level
imports. A service-local import of the adapter classifier is still prohibited.
The final brief must keep that test intact and place shared negative classification
in a dependency-neutral service module used by both layers.

ROOT also read the draft publisher/holder/quarantine/short-scope bodies, appendix
projection/legacy helper and managed/legacy tests, and reconciliation's corrections.
Those drafts are not executable verbatim: the new brief must repair prebind/rejected
retention before validation, projection registration before SQL, and classification
failure preserving the original error and blocking catalog writes.
