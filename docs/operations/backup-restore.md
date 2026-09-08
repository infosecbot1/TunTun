# Backup, restore, and no-resurrection operations

This runbook covers the Phase-1 managed backup lifecycle. It assumes SQLCipher storage and owner-controlled recovery material.

## Managed backup rules

- Managed backups are content-indexed by active profile id before they are considered safe for deletion reconciliation.
- A profile deletion cannot complete while a containing managed backup is still creating, unindexed, or restoring.
- During deletion reconciliation, TunTun removes every managed backup catalog row and archive file that is indexed as containing the deleted profile, then checkpoints/truncates SQLCipher WAL.
- A post-deletion managed backup is created and marked verified only after its content index proves the deleted profile is absent.
- If the process stops after the deterministic post-deletion backup is registered as `creating`, startup reconciliation may resume that exact job-bound row; unrelated `creating` backups still block deletion reconciliation fail-closed.

## Startup reconciliation

At process startup, run lifecycle reconciliation before exposing restore or owner download surfaces:

1. Roll back any incomplete fresh-Mac restore journal.
2. Roll back any incomplete recovery-key staging inventory.
3. Resume all profile deletion jobs in `backup_reconciliation_pending`.
4. Cancel and scrub still-available one-time export/download results whose target profile is deleted, missing, revoked, or no longer in the result household.
5. Expire orphaned one-time export/download results.

If reconciliation cannot prove a safe state, keep the affected action closed and retry after the operator resolves the reported condition.

## Fresh-Mac restore guardrails

- Restore imports only allowed recovery key material: SQLCipher database, audit, record roots, and the local backup slot.
- Provider credentials, TLS private keys, passkey private material, OpenAI/Qwen keys, and device-signing keys must not be restored from owner backups.
- A restore from a post-deletion managed backup must not resurrect deleted profiles.
- A restore from a separately held pre-deletion owner export is outside TunTun’s revocation boundary and can reintroduce old data if the owner still has the key.

## Disk and media limitations

Deleting a managed archive removes TunTun’s catalog reference and the application-owned `.ttbk` file. Modern SSDs, APFS snapshots, filesystem journals, Time Machine, endpoint backups, and sync tools may retain lower-level remnants. For highly sensitive deletions, rotate managed backups, verify post-deletion backups, and consider media-retention policy outside the app.

## Drill evidence to capture

- Boundary tested: `after_tombstone`, `after_first_backup_delete`, `after_wal_checkpoint`, `before_post_backup`, or `after_post_backup_begin_create`.
- Deleted profile id and deletion job id.
- Managed backup ids and archive paths removed.
- WAL sidecar state: absent or size `0`, with sentinel absent.
- Post-deletion backup id, manifest hash, and content-index proof that the deleted profile is absent.
- Export/download cleanup result: consumed, target-cancelled, expired, or orphan-cleaned; token/document payload scrubbed from the SQL store. For in-flight streams, record the per-chunk revalidation boundary: chunks whose revalidation completed before the delete commit are treated like a separately held owner copy, while the first post-delete revalidation prevents yielding any later chunk.
