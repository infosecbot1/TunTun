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

## Whole-profile export contents and limits

The `profile.export` backend produces a `tuntun.profile-export.v1` document inside an
encrypted TTBK1 archive. Its four sections are `profile`, `persona`, `consents`, and
`memories`. They include the display label and persona traits, consent receipt history,
enrollment and account metadata, and authorized memory content. The archive is decrypted
and checked against the local installation identity before it becomes an action result.
This implementation uses the local key slot; external export recipients and the
`tuntunctl profile export|delete` operator flow remain separate work.

Owner authority does not by itself grant access to another person's private memory.
Memory bodies use the current subject/audience/guardian-consent policy. Unavailable
bodies are omitted and counted as redacted; unrelated private record identifiers are
not included. Categories that cannot be linked safely are represented by explicit
availability/count summaries. Provider secrets, authentication material, biometric
templates, embedding vectors, raw media, transcripts, and audit bodies are excluded.

The document is bounded to 1 MiB of canonical plaintext and the action result to 2 MiB
of encrypted archive bytes. Each detailed list also has a fixed cap:

| Records | Maximum per export |
| --- | ---: |
| Enrollment sessions; biometric metadata | 16 each |
| Consent receipts; credentials; authentication challenges; admin sessions; timers | 32 each |
| Live memory records; memory proposals | 64 each |

Source row-count overflow is rejected before private fields are decrypted or an archive is
published. The exporter does not silently discard excess rows and call the result a
whole-profile export. Larger exports require a future explicitly specified transfer
format. Current consent counts consider the latest receipt for each purpose, so a
renewal is counted once and a superseded or revoked grant is not counted as active.

## Owner profile action preparation

The internal production composition prepares profile export and deletion from a
current owner WebAuthn session. It loads the selected profile in the same transaction,
requires the exact UTF-8 display label, and binds the target's current version. The
owner actor and selected profile remain separate; selecting a profile does not grant
the owner additional access to that person's private memory.

Preparation stores an encrypted confirmation display and independently encrypted
action draft. The intent commitment binds the complete current owner authority,
idempotency key, and exact label bytes. A fresh passkey assertion is bound to that
prepared operation before the existing action coordinator can execute it. Admin
actions reference real admin sessions; they do not create conversation sessions.

The owner API composition exposes profile export and deletion through
`POST /api/v1/profiles/{profile_id}/exports` and `DELETE /api/v1/profiles/{profile_id}`.
Both authenticate a body-bound DPoP request and require the exact label, a matching
idempotency header/body key, and an explicitly nullable grant. Preparation returns
HTTP 428 with the server's confirmation text; retry after the bound passkey ceremony
executes the same durable operation. Pending external reconciliation returns a
content-free 503, not a completed deletion receipt. An exact retry resumes that claim.

Export token recovery and download resolve the executed preparation, authenticated
proposal and receipt, and consumed passkey grant for the same current owner session
inside one transaction. Another session belonging to the same owner cannot use the
token. HTTP use is limited to 60 seconds from its original creation; retries report
remaining time without extending it. This is separate from the store's ten-minute
retention ceiling and the download route's 600-second streaming deadline. Consuming
the token clears its stored payload/token material; target deletion terminalizes
unconsumed results. The existing stream checks current session and target authority.

This composition is verified with synthetic passkeys, DPoP proofs, and temporary
SQLCipher databases, including interrupted backup reconciliation. Listener/container
activation, the complete browser ceremony and CLI workflow, external export recipients,
and terminal prepared-display/draft retention policy remain outstanding.

### Abandoned preparation cleanup

The production identity lifecycle drains expired, unexecuted owner preparations
before readiness, then reconciles bounded batches periodically. An abandoned
preparation and its proposal are expired atomically, and both wrapped encryption
keys are replaced by non-decryptable tombstones. Expiration includes the exact
expiry timestamp. Read-time expiry checks remain independent of the cleanup sweep;
the periodic worker does not promise instantaneous physical removal at that time.

Cleanup preserves identifiers, commitments, encrypted bytes, issued grants and audit
metadata. A linked execution claim or receipt on an otherwise eligible preparation
is a reconciliation error, not permission to erase execution evidence. Completed
and externally pending preparations are untouched: receipt replay, active export
authorization and external-operation recovery still require their encrypted drafts.
Their retention and display cleanup require separate implementation.

This is cryptographic erasure of keys in the live database rows. It does not establish
forensic removal of previous SQLCipher/WAL pages, snapshots or backup copies. Those
remain subject to their own retention and managed-deletion policies.

## C21 no-resurrection drill checklist

1. Create a profile with durable memory, credentials, runtime routes, cache/index rows, and a distinctive WAL sentinel.
2. Create at least one daily and one weekly managed backup and verify their content index includes the profile.
3. Delete the profile and inject restart boundaries after the tombstone, after the first managed backup delete, after WAL checkpoint, and before the post-deletion backup.
4. On startup, run lifecycle reconciliation before reopening owner download/restore surfaces.
5. Confirm the deletion job reaches `complete`, all pre-delete managed backup archives and rows are gone, SQLCipher WAL is absent or empty and sentinel-free, and the post-delete backup cannot restore the deleted profile.
6. Record separately held owner exports as outside revocation control.
