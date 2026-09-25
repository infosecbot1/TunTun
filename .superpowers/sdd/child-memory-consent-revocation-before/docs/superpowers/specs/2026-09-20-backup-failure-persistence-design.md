# Truthful managed-backup failure persistence

## Scope and authority

Repair the demonstrated offline backup lifecycle defect. The user authorizes small design changes and parallel work. No approval pause is needed for this internal repair. No installation, real databases, keys, hardware, providers, VPN changes, commits, or deployment are authorized.

## Evidence and choice

Real synthetic SQLCipher at revision 0016 reproduces two faults: initial creation failure violates the 0012 manifest CHECK; completed and restore failures return CursorResult across the data-only worker boundary. Both transactions roll back. A real BackupService snapshot failure is consequently replaced by the database error.

Keep complete ManagedBackup unchanged and add a distinct FailedBackupCreation for a failed attempt without a manifest. Making all complete-backup metadata optional would spread unsafe assumptions into restore; fabricating a manifest or hiding failed rows is incorrect. A new 0017 migration narrowly permits the failed/incomplete state instead of editing historical migration 0012.

## Required behavior

- A failed creation persists state=failed, integrity_state=failed, original created_at, terminal completed_at, and bounded error category. Manifest, hash, archive ID, label, verification and restore metadata remain NULL. No empty or invented archive metadata.
- Complete backups retain their existing representation and behavior. list_backups returns complete backups and FailedBackupCreation entries, never fabricating complete data. Creating entries remain excluded from this legacy list; the future owner source will independently include all states.
- require_backup and all verify/restore paths reject FailedBackupCreation. begin_create and complete_create reject replay of a failed attempt. Complete failed archives keep their existing semantics.
- SQL mark_failed returns only data/None from run_sync; strict worker validation stays unchanged. Matching restore ownership updates, stale/foreign restore IDs do not mutate. Existing no-op unknown-ID behavior is preserved.
- In-memory catalog preserves an actual begun attempt and its initial timestamp, and matches failed-creation/list/replay behavior.
- BackupService create/restore preserve their original operation exception when failure recording raises an ordinary Exception, adding only a constant content-free note. Do not swallow a fresh BaseException/cancellation from recording, introduce detached cleanup tasks, or claim repeat-cancellation durability.
- Failed incomplete archives have unknown content. Preserve the privacy-deletion gate that previously blocked their creating rows: these rows cannot silently become deletable/ignored after the repair. Do not delete unknown archive files or invent content indexes.
- Migration preserves existing rows, child profile-index rows, indexes, foreign keys and transaction atomicity. Narrow exact schema replacement follows the established 0016 pattern; writable_schema is always reset and integrity/foreign_key checks run. Downgrade refuses while any failed incomplete row exists, without mutation.

## Boundaries

No owner HTTP/DTO/browser backup source, pagination, retention/expiry policy, restore verification timestamp change, recovery authority, or automatic repair of old stuck rows is included. Owner-list audit is recorded as a later task. This does not establish actual home readiness or full delivery.

## Verification

Test first on private synthetic SQLCipher: migration upgrade/downgrade and illegal partial metadata; failed-before-manifest, completed failure, owned/stale restore failure, idempotency, listing and restore rejection. Test real service error propagation and conservative deletion gating. Run existing backup, deletion, migration and worker-boundary regressions, static checks and independent task/final review. No external-process or real-system tests.
