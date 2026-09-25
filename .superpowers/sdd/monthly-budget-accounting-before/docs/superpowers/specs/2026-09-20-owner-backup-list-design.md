# Owner backup list: truthful, bounded metadata

## Authority and scope

Continue the full Phase1 goal with one complete offline slice. Small internal
representation and paging decisions are authorized. No major-policy choice is
needed here. No commits, installs/downloads, live listeners, hardware/SSH, VPN,
installed databases, credentials/Keychain, provider calls, recording, deployment,
commissioning or release. Tests use existing tools and private synthetic storage.

The existing linked worktree and every prior dirty change are preserved. This
does not activate owner HTTP transport or claim home readiness. Backup detail,
verification/restore mutations and their installed adapters remain separate.

## Selected approach and alternatives

Use a dedicated SQL projection with fixed100 keyset pages and opaque authenticated
tokens. The legacy catalog reads every row, omits creating, selects private paths
and commits; reusing it cannot meet this read contract. An unbounded response or
silent first100 truncation cannot expose all backups. No new materialized index
table or persisted handle authority is necessary.

Each page uses the existing production owner authority and the same rollback-only
SQLCipher UoW for authorization and data selection. Keep route post-await current
authority revalidation. Query only the installed household and nine columns:
backup_id, confirmation_label, state, integrity_state, created_at, completed_at,
manifest_json, manifest_sha256, archive_id. No archive file, recipient, key or
provider reads. Order created_at DESC, backup_id DESC; fetch101, return100, cursor
from the final returned row. Cursor-only BackupFilter, no public limit or filters.
A new0018 composite index (household_id,created_at DESC,backup_id DESC) supports
both pages; no rewrite of accepted0017. Verify indexed search/no temporary sort.

## Representation

Show all actual SQL lifecycle states: creating, available, verified,
restore_running, restored, failed. Preserve persisted integrity; notably a running
restore can be not_verified. Never manufacture verifying/restore_pending/expired,
completion, verification or expiry. expires_at is always explicit NULL.

Summary label, size_band and chunk_count_band are required-nullable. All three
must be present or all three NULL. NULL is allowed only for creating/failed with
no public hash and unavailable/failed integrity respectively. The SQL source
strictly requires creating metadata NULL. For backward compatibility, the public
summary DTO may still represent a complete creating summary; this preserves the
existing inherited detail contract. BackupView explicitly retains non-null label
and bands and its original verified-integrity/restore-addressability restrictions.
No verified_at fabrication or detail-source implementation belongs to this slice.

Accept exact current backup label grammar or post-deletion-[0-9a-f]{12}-[0-9a-f]{12}.
Preserve labels byte-for-byte; unknown labels make the page unavailable, never
normalize them. Restore exact_label stays required/non-null.

Validate completed manifest JSON with duplicate-key rejection and exactly five
fields: archive_id, manifest_sha256, plaintext_sha256, total_plaintext_bytes,
chunk_count. Require canonical backup UUID, lowercase32-hex archive_id and
lowercase64-hex SHA256; duplicate archive/hash
columns match. True integer size1..512MiB and chunks1..128 with ceil(size/4MiB).
Only persisted verified integrity exposes manifest_hash_hex; parsing is not
verification. Malformed same-household evidence fails the whole page; unrelated
households are not parsed. Creating/incomplete-failed have NULL manifest/hash/id.

Display convention: content size small<=16MiB, medium<=128MiB, large above;
chunk count single=1, few=2..10, many>=11. No empty/none substitute for missing
metadata. Label it content size in UI. Missing values get localized unavailable
copy, not an invented confirmation label.

## Tokens and worker boundary

owner_backup_tokens.py provides BackupPageBoundary(created_at,backup_id) and
BackupTokenCipher(source_root,source_key_id,household_id), with seal/open_cursor
and seal/open_handle. Reuse existing Task1 profile key authority. Independent
HKDF/AESGCM keys and purposes for handles/cursors, random12-byte nonce, tag16.
Canonical unpadded base32 (uppercase) fits restricted [A-Za-z0-9_] alphabet.
Handle: backh_v1_ plus72chars for version+UUID17bytes and28bytes nonce/tag.
Cursor: curh_v1_ plus116chars for version+UTC storage27bytes+UUID16bytes and28overhead.
Bind household, stable current owner/session principal fields, source key id,
purpose, fixed100 and ordering. Exclude mutable idle expiry. Reject altered,
noncanonical, cross-session, cross-household and cross-purpose tokens. Tokens do
not replace current authorization or introduce a persistent authority.

Worker snapshots are bounded primitive9-tuples (UUID,label,state,integrity,created,
completed,bytes,chunks,public persisted hash), not101 dataclasses or raw JSON.
Keep async transport limits unchanged. Dataclass page boundaries stay local.

## Client and UI

Add backupPage(cursor?:string|null), keeping read('backups') first-page compatibility.
The concrete request client/session is captured before await and checked afterward.
Only cursor is allowed by the low-level signing client. Regenerate OpenAPI/TS.

A route-mounted backup controller owns one page, request cursor, up to32 prior
cursors, pending/error state and a monotonic request generation. Next replaces,
Back replays, First clears history. No total-count or export-snapshot promise.
Newer inserts do not duplicate later pages; deletions/backdated inserts can affect
later pages. Disable navigation while pending. Failures retain the displayed page
with explicit retry copy. Ignore late results/errors after route/client/session
changes; no stale restore dialog may reappear. Exclude backups from generic loading.

Use existing styles and typography; functional copy/paging only. Keyboard buttons,
visible focus, localized English/Hindi messages. Nullable labels cannot open or
submit restore; known labels remain exact. Verify does not need a label. Legacy
clients lacking backupPage may show their first page but cannot pretend to load
Next. No new restore privilege is granted by displaying a row.

## Verification and acceptance

TDD each task, independent spec/quality review, then integrated root verification.
Synthetic SQL covers every writer-backed state, actual failed creation and running
restore, other-household malformed metadata, source validation, same-UoW authority,
rollback, >100 tied rows, usable cursor traversal and token rejection. Route tests
cover exact query/DTO shape and post-await authority. JS tests cover exact signing
URL, required-nullable validators, session replacement, navigation/races/restore
guards. Typecheck and locale completeness must pass. Migration roundtrip, packaging
inventory and indexed query plans are verified without actual install.

Retained sibling dependency lockfile and all24 admin package versions match. Only
35 reversible missing-package links were created; caches stay local, no package
manager or install scripts ran. Baseline: TypeScript passes,123JS tests pass,
38Python tests pass with one inherited LangChain warning.171 prior dirty files
have exact copies/hashes in .superpowers/sdd/backup-view-before and baseline.json.

Spec self-review: no pending decisions/placeholders; detail compatibility and
source-only NULL enforcement are deliberate and consistent. All scope is a list
representation correction; existing permissions and real-system boundaries remain.
