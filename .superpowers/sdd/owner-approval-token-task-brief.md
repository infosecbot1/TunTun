# Approval stateless token codec — Task4A

SOURCE-AUTHORIZED to owner_privacy_projection_binding. Read this entire brief.
This is the two-file pure codec partition of the adopted approval Task4, not the
actual resolver or Task4 as a whole. Task2A pure, Task2B schema and Task1 display
are accepted and frozen. Task2C is concurrently editing staging/composition.

## Ownership and environment

Create ONLY:
- apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_tokens.py
- tests/unit/api/test_owner_approval_tokens.py

Both were absent at preflight. Do not edit package init, existing token modules,
resolver, DTO, pure evidence, schema, any bootstrap or existing test/fixture.
Workdir: /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition
Use apply_patch; existing dependencies only. No Git writes, installs, network,
listeners, credentials, installed database, Keychain, VPN, robot or providers.
No source reads/imports of Task2C's changing modules are needed for this task.

## Stable inputs and exact API

Use existing exact OwnerRequestContext from api.owner_auth, ApprovalFilter from
api.owner_admin_dtos, ApprovalRequestKey from services.actions.approval_evidence.
The latter currently accepts both namespaces with immutable version exactly1;
do not weaken or bypass that accepted invariant. UUID zero is a valid real ID.
Use actual AdminSessionPrincipal and existing cryptography AESGCM/HKDF/SHA256.
Source-reference owner_memory_tokens.py and test_owner_memory_tokens.py only;
do not import their private helpers or their tests. canonical_mapping_bytes and
storage_time are stable permissible dependencies. No SQL, repository or bootstrap.

Constructor:
OwnerApprovalTokenCipher(source_root: bytes, *, source_key_id: str, household_id: UUID)
Require exact32-byte root, exact UUID, key ID ^[A-Za-z0-9][A-Za-z0-9_.:-]{7,127}$.
Frozen/slotted exact dataclasses:
- ApprovalHandleTarget(key: ApprovalRequestKey, target_id: UUID | None,
  pending_at_issuance: bool, expires_at: datetime)
- ApprovalCursorTarget(created_at: datetime, key: ApprovalRequestKey,
  expires_at: datetime)

Public methods:
- seal_request(context: OwnerRequestContext, target: ApprovalHandleTarget) -> str
- open_request(context: OwnerRequestContext, token: str, *, now: datetime)
  -> ApprovalHandleTarget
- seal_cursor(context: OwnerRequestContext, filters: ApprovalFilter,
  target: ApprovalCursorTarget) -> str
- open_cursor(context: OwnerRequestContext, filters: ApprovalFilter, token: str,
  *, now: datetime) -> ApprovalCursorTarget

Revalidate exact dataclass instances/keys at each public boundary, including
object.__setattr__-bypassed frozen values. No bool-as-int, scalar subclasses or
Pydantic model_copy/model_construct coercions may silently become trusted inputs.
Revalidate context/principal/filter exact original representations against the
actual models. Do not add unrelated public generation bounds.

## Exact cryptographic and binary contract

HKDF-SHA256 length32, salt b"TunTun/owner-approval/key-split/v1".
Handle info b"TunTun/owner-approval-request-aead";
cursor info b"TunTun/owner-approval-cursor-aead".
Handle AAD purpose "owner.approval.request.handle.v1";
cursor AAD purpose "owner.approval-list.cursor.v1".
Use fresh real os.urandom(12) nonce and AESGCM16-byte tag. No persisted nonce,
token insertion, source-root disclosure or private signer field extraction.

Handle prefix appr_r1_. Plaintext exactly51 bytes, in order:
format1 byte(1), namespace1 byte(action=0,memory=1), flags1 byte,
requestUUID16, targetUUID16, version unsigned big-endian8,
expiry epoch-microseconds unsigned big-endian8.
Flag bit0=target present; bit1=pending at issuance. Unknown bits reject.
Absent target requires16 zero bytes; real UUID zero requires bit0 set.
Encrypted nonce+ciphertext+tag79 bytes; unpadded canonical base64url106 chars;
whole handle114 chars, within existing128 limit. Reject all other lengths,
unknown formats/namespaces, invalid flags, noncanonical base64 or target shape.
History-at-issuance remains false; never infer current actionability here.

Cursor prefix aprc_r1_. Internal fixed layout (no public schema change):
format1 byte(1), namespace1 byte(action=0,memory=1), canonical UTC created time
27 ASCII bytes, requestUUID16, version unsigned big-endian8, expiry unsigned
big-endian epoch-microseconds8 =61 plaintext bytes. Nonce+ciphertext/tag89 bytes,
119 unpadded base64url characters,127 total. Reject payload/layout drift.
Pre-decrypt bound existing512 contract and exact actual format length.
Ordering AAD literal "created_at,namespace,request_id,request_version:asc:v1".
Bind exact nullable state/kind/risk and limit. Exclude filters.cursor itself,
including when a valid cursor replaces None. Namespace ordering is action,memory.
No row existence or current mutation authority claim from a cursor anchor.

Common canonical AAD binds household, owner(subject_id), admin_session_id,
owner_generation, profile_version, session_version, access_mode exact loopback,
lan_origin_generation exact None, authenticated_at, absolute_expires_at,
source_key_id and distinct purpose. Match the established normalized UTC context
pattern; do not imply LAN issuance. Wrong household/material/key ID/session/
owner/generations/purpose/context must fail. Idle expiry is checked as a current
bound, not included in AAD (ordinary idle extension must not invalidate a token).

## Time and responsibility boundary

Target and now values must be exact timezone-aware UTC datetime values
(utcoffset zero), canonical and representable. Integer arithmetic only: epoch
microseconds must not use float timestamp(). Expiry at/after1970; unsupported
uint64-to-datetime overflow rejects, never wraps/truncates. Creation time uses
canonical27-byte storage representation, not a new epoch lower bound.
Seal validates expiry after principal.authenticated_at and no later than current
idle/absolute expiry; opening additionally requires authenticated_at <= now <
token expiry and now below both current session limits. Exact expiry is expired.

The adopted seal signatures intentionally receive a precomputed expiry and no
clock/issuance time. Therefore Task6's real reader MUST compute each expiry as
min(captured now+5minutes, current idle expiry, absolute expiry, pending request
deadline when pending). Historical handles and cursors use the first3 limits,
not an elapsed historical request deadline. It must post-exit recheck as planned.
This pure component cannot claim to prove issuance TTL/request-deadline admission
without those inputs; do not add wall-clock sampling, an invented issuance field,
or alter the API to simulate that evidence. Record the Task6 obligation in report.

Opening malformed/unauthentic inputs raises one content-free PermissionError,
e.g. owner_approval_token_invalid. No token/body/root/private value in public
messages. No legacy fallback, source lookup or mutation authority in the cipher.

## Tests-first and independent gate

Write self-contained real-crypto tests before implementation. An importable
minimal seam may establish behavioral RED; do not count missing imports alone.
Positive coverage: both namespaces, absent vs real zero target, UUID zero request,
pending/history, deterministic semantic roundtrip with nondeterministic nonces,
full cursor ordering key, null/all finite filters and cursor-text exclusion.
Negative coverage: tamper all token segments; lengths/prefix/charset/padding and
noncanonical trailing base64 bits; authenticated bad format/namespace/flags/
target/version/oversized expiry; purpose swapping; all AAD context and key/root
changes; session/time boundaries; copied/constructed/modified model corruption.
Derive only SYNTHETIC test keys independently to exercise authenticated malformed
payloads. Compare actual public opaque DTO size/character contracts. No private
production material or fake-success decryption. Preserve old token sources.

The root conftest imports changing bootstrap.action_memory via identity_support.
During Task2C run ONLY:
```sh
.venv/bin/pytest --noconftest tests/unit/api/test_owner_approval_tokens.py -q --tb=short
.venv/bin/ruff check apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_tokens.py tests/unit/api/test_owner_approval_tokens.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_tokens.py tests/unit/api/test_owner_approval_tokens.py
.venv/bin/mypy --strict --cache-dir /private/tmp/tuntun-approval-token-mypy apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_tokens.py
```
Only built-in pytest/local fixtures; no test-module/bootstrap imports. Normal
Task4 full resolver/storage gate waits Task2C source freeze and Task4B resolver.
Do not claim ordinary integration/HTTP/installed acceptance from --noconftest.

Report .superpowers/sdd/owner-approval-token-task-report.md: exact RED/GREEN/final
commands/results/warnings, all terminal handles, exact two-file hashes, self-review,
remaining Task4B/6 obligations and any concrete concerns. Independent review and
root acceptance follow; no task-complete claim for full Task4.
