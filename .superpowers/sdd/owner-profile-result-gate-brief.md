# Session-bound owner profile export result gate

Accepted C12/C13/C14 require trusted owner context, exact prepared-operation passkey,
authenticated receipt, one-time token, <=60 seconds before use, <=600-second stream,
and current owner/target authority. This extends the real production mapper/coordinator;
it must not accept caller AuthContext or create fake conversation sessions.

Preserve dirty changes. No commits/staging, external services, hardware, Keychain,
downloads/installs, real secrets, or real databases. Use TDD and temporary SQLCipher.

## Ownership and interfaces

Own new api/profile_results.py; necessary minimal store seams in
adapters/sqlcipher/data_lifecycle.py; metadata value type in services/data_lifecycle/export.py
if needed; focused tests/integration/storage/test_owner_profile_results.py and any small
new unit test. Do not edit bootstrap/owner_mutations.py, owner_app.py, routes, DTOs, or the
existing tests/integration/storage/test_owner_profile_mutations.py (root owns those).

Produce OwnerProfileExportResults with dependencies uow_factory (AtomicMutationScope
with .open()), authority (.require_current_in_uow), proposals (.reload_validated_in_uow),
authentication (LocalAuthenticationService), store (SqlOneTimeActionResultStore), clock.
Methods:

```python
async def view_for_receipt(self, context: OwnerRequestContext,
                           receipt: ActionReceipt) -> OneTimeDownloadView: ...
async def consume_once(self, token: str, context: OwnerRequestContext,
                       max_age_seconds: int) -> DownloadArtifact: ...
```

Root will compose this alongside existing MutationCoordinator, call view_for_receipt
after successful export execution, and use consume_once in OwnerDownloadPorts. The DTO
agent is making expires_in_seconds a strict integer1..60. Root owns builder/app wiring.

Add public in-UoW store seams for metadata-only lookup by token and by receipt, existing
token recovery, and one-time consume; use _token_sha256, _recover_for_receipt_in_tx and
_consume_in_tx rather than a new token format or a second implementation. Avoid parsing
or returning document/payload during metadata lookup. Expose metadata proposal/idempotency/
subject/grant/receipt IDs plus created_at/expires_at with exact validation.

## Authority flow (one locked UoW, no nested transactions)

1. Exact context and trusted current owner/WebAuthn authority before protected read.
2. Metadata lookup by token or supplied completed receipt. Resolve prepared row with
   lock_for_execution_by_scope(current admin_session_id, metadata.idempotency_key, now).
   Require executed state; exact proposal,grant,receipt IDs and principal epochs/access/
   nullable LAN generation as in MutationCoordinator._require_record_scope. Completed
   downloads may outlive preparation expiry; do not use lock_by_proposal/require_for_session.
3. Reload authenticated proposal and draft. Require origin admin, executed state and
   exact execution receipt, owner actor/household/session/idempotency, supported action
   profile.export, and exact prepared/result target/scope. Do not grant private-memory
   access beyond the existing exporter policy.
4. Read HMAC-authenticated receipt through action_receipts.get_by_proposal and validate
   with ActionReceiptValidator.require_exact. Match caller receipt exactly on recovery.
5. Require persisted consumed grant through authentication.require_consumed_context_in_uow
   with reloaded binding. Verify exact actor/grant/binding, passkey assurance, consumed
   time not in future or after receipt. Check existing grant parser's consumed-time bounds;
   if missing, report the narrow seam needed rather than trusting caller data.
6. Recover/consume in that SAME UoW, reusing target revalidation/terminalization. Revalidate
   current owner at final fence. Commit before exposing token or DownloadArtifact.

Enforce immutable token created_at <= now < min(expires_at, created_at+min(max_age,60s)),
including exact60 edge, no clock rollback, no retry renewal. Pass max_age=60 on recovery;
remaining expires_in_seconds reflects actual remaining time1..60. Do not conflate this
with the independent600-second stream deadline. Existing lifecycle10-minute storage TTL
is not HTTP authority; do not broaden global export behavior merely for this task.
Preserve all token/hash/payload clearing and bounded tombstones on consumption. Streaming
uses existing DownloadArtifact target revalidator; route also checks current session.
Use ordinary Exceptions only for intended fail-closed conversion; preserve cancellation
and scalar-fatal failures. Unknown/reused/mismatched results ultimately map to generic410.

## Verification

Use real production composition and synthetic passkeys / temporary SQLCipher, building
on the existing owner-profile mutation integration setup without editing that file.
First show RED for absent gate/seams; then successful export->receipt view->one-time
download and fresh gate instance (restart-safe resolution). Include same-owner different
admin session rejection without consume, context epoch/revocation rejection, swapped
receipt/proposal/grant/idempotency scope, authenticated receipt/grant tamper rejection,
59s success/60s rejection/retry non-renewal, concurrent consume exactly one success,
target deletion before consume, and no payload decoding before rejected authority.
Existing download security tests cover generic stream cancellation/headers; exercise the
new revalidator with target revocation during streaming if practical in focused tests.
Run focused new tests plus relevant result-store/download regressions, Ruff check/format,
strict mypy touched production files, diff check. Do not duplicate full10-minute export suite.

Write exact RED/GREEN, interfaces, tests, self-review and concerns to
.superpowers/sdd/owner-profile-result-gate-report.md. Raise missing context early.
