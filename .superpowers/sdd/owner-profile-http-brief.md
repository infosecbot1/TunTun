# Executable owner profile HTTP composition

Accepted plan C12/C13/C14 and prior production mapper/coordinator now need executable
POST /api/v1/profiles/{profile_id}/exports and DELETE /api/v1/profiles/{profile_id}.
Do not broaden route registry, UI, CLI, provider/hardware scope. Preserve all dirty work;
no commits/staging, network, installs, Keychain, real databases/secrets, deployment.

Authenticate body-bound DPoP/current session before mapping. Require canonical profile
UUID path, exactly one canonical Idempotency-Key matching body, no query/duplicate JSON
fields/unknown authority fields. Strict DTO preserves raw exact-label UTF-8; export is
only ttbk/whole_profile. Null grant calls existing coordinator.prepare and returns
top-level428 StepUpRequiredView with encrypted-server-derived display/passkey assurance.
Grant retry calls existing coordinator.execute with same exact intent/idempotency.
Receipt must match household/action/target/scope/idempotency. Export result comes from
production session-bound result gate; delete returns executed receipt operation id.
Preserve next DPoP nonce/no-store; sanitize errors; distinguish409 conflicts,403 denial,
503 unavailable or managed-backup pending; never claim complete while external pending.
Preserve cancellation/scalar fatal. Revalidate current session before public success.
Absent production ports fail503 before staging. Executable OpenAPI documents required
request body/idempotency header and428 plus success schema without dangling refs.

Add narrow ports in api/profile_mutations.py; register routes in owner_app.py with
default-unavailable ports; extend existing internal bootstrap/owner_mutations.py with
profile ports and downloads using the same owner authority, action repositories,
LocalAuthenticationService and AtomicMutationScope. No caller AuthContext accepted.

Verify isolated route protocol/negative cases and real synthetic passkey+DPoP+temporary
SQLCipher HTTP login/prepare/step-up/execute/replay/download for export/delete. Include
pending backup deletion resume retaining durable grant and one final receipt. No
synthetic conversation sessions. Update existing executable OpenAPI route inventory.
