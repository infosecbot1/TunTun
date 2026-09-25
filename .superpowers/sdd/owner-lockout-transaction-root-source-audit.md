# Owner lockout internal transaction: preparatory ROOT source audit

## 2026-09-24 additional appendix source review

ROOT read the complete local-grant appendix and current matching grant consumers,
the local test module's imports/helpers, synthetic bootstrap and accounting-factory
setup (38cfe6/f64c11/be70a7). Actual persisted key column is
binding_hmac_key_id, matching the appendix. The self-delete expiry path deliberately
uses the existing generation+1 exception, not ordinary current-subject authority.
Five new consumer cases plus four named compatibility nodes remain proposed and
unexecuted; no claim that isolated retirement-marker edits prove the full writer.
Local appendix SHA360d841dee60edcf4c33bf05fc2cd0ac3cb15013cf6a72131085d1415b3690b6.

Independent migration appendix completed; ROOT read complete code/gates across
42765e/038b45/75f72d, including the final explicit-node selectors and close-failure
retention helper. It tests schema-shaped synthetic blobs, not authenticated runs.
The author's final SHA is
5423695b1fcd4d1db371ea4afdd9aea9476cd6ee3f55b82a50ad2e8cc7832b03;
exact final hash/source must be revalidated at dispatch. Full reconciliation with
the evolving proposed migration and imported fixture/runtime dependencies remains
required before execution. No schema/main plan or runtime gate accepted here.

The main transaction author is still completing bound repository/effect code and
end-to-end tests. ROOT has not read or accepted the final expanded plan. All
runtime remains ROOT-owned and idle.

2026-09-24. SOURCE ONLY. This is not test execution authorization or plan adoption.
ROOT owns runtime, all runtime handles terminal. New plan/fixture code remains
under source-only expansion and needs full ROOT reading before any tests.

ROOT read the complete current test_owner_recovery_runtime.py module4193c0/
c4d8d8 and storage migrated_database fixturec4d8d8. The three proposed existing
compatibility nodes use fixed FakeClock, temporary migrated SQLCipher, synthetic
identity keys, synthetic PIN/code and injected local-console observations.
The construction node installs native inspector/verifier/Keychain tripwires.
The real ordinary RecoveryService consumes PIN/code/presence and persists actual
local challenge/grant/audit evidence; tests verify single use, exact binding,
non-passkey assurance and no admin session issuance. Factory closes in finally;
storage fixture disposes engine and removes only its private temporary DB/WAL/SHM.

This authentic ordinary recovery fixture is not genuine first-owner installation
or new lockout replacement provenance: it seeds an ordinary owner/current-owner
row. New lockout positive acceptance must instead combine actual issued install
production with canonical admitted owner credential closure and authenticated
synthetic run evidence under the plan's explicit test boundary. It must not call
this ordinary owner seed a genuine setup/lockout drill.

Imported container/factory/accounting helper dependencies and any changed new
test code still need exact source audit before runtime release. No tests are
authorized by merely listing these existing nodes in the draft plan.
