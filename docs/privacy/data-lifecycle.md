# Data lifecycle and deletion guarantees

TunTun treats profile deletion as a durable lifecycle job, not a best-effort UI action.

When an owner deletes a profile, the runtime first records a deletion tombstone, revokes live access, and removes profile-owned durable, cache, index, pseudonym, credential, route, timer, and wrapped-key inventory. Startup reconciliation must finish any job left in `backup_reconciliation_pending`: every managed backup indexed as containing the deleted profile is removed, SQLCipher WAL is checkpointed/truncated, and a verified post-deletion managed backup is created only after the deleted profile is absent from its content index.

## What deletion can and cannot revoke

- Managed TunTun backups that contain the deleted profile are deleted before the deletion job is receipted complete.
- Managed post-deletion backups are verified to exclude the deleted profile and are safe to use for fresh-Mac restore.
- Still-available profile and memory export download tokens bound to the deleted profile are cancelled and scrubbed during deletion/restart reconciliation. Memory exports are durably bound to the memory subject profile, not just the owner actor who requested the export. A stream that already consumed its one-time token revalidates the target profile before each later chunk is yielded by the app; chunks whose revalidation completed before the delete may already have left the app, but the next revalidation after the deletion commit fails before yielding another chunk.
- Owner-held exports or copied archives that left the managed backup catalog cannot be remotely revoked. Anyone retaining such a copy plus the needed recovery key material may restore the old data outside TunTun’s managed deletion boundary.
- SSD wear leveling, APFS snapshots, filesystem journaling, Time Machine, and cloud/device backups may retain physical remnants outside TunTun’s process. TunTun reduces application-level resurrection risk by deleting managed archives, truncating SQLCipher WAL, and using encrypted-at-rest stores; it cannot promise physical media overwrite on modern SSDs.

## Key custody and loss

Recovery keys and local backup-slot keys are owner custody material. If they are lost, managed backups and owner exports may become unrecoverable. If they are copied, leaked, or retained with an old export, deleted historical data may remain recoverable from that copy. Store recovery keys offline, restrict sharing, and rotate/recreate managed backups after sensitive deletions.

## Export download warnings

Owner profile and memory export downloads are one-time, authenticated, session-bound, target-profile-bound, and served with `Cache-Control: no-store`. The download token is not a static URL and is scrubbed when consumed, cancelled, expired, disconnected, logged out, Privacy Shield activates, or the target profile is deleted or no longer active in the same household. After bytes reach the owner’s download location, TunTun cannot delete browser, OS, sync-provider, or user-made copies.

## C21 no-resurrection drill checklist

1. Create a profile with durable memory, credentials, runtime routes, cache/index rows, and a distinctive WAL sentinel.
2. Create at least one daily and one weekly managed backup and verify their content index includes the profile.
3. Delete the profile and inject restart boundaries after the tombstone, after the first managed backup delete, after WAL checkpoint, and before the post-deletion backup.
4. On startup, run lifecycle reconciliation before reopening owner download/restore surfaces.
5. Confirm the deletion job reaches `complete`, all pre-delete managed backup archives and rows are gone, SQLCipher WAL is absent or empty and sentinel-free, and the post-delete backup cannot restore the deleted profile.
6. Record separately held owner exports as outside revocation control.
