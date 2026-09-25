# First-owner durable admission and closure — design input, 2026-09-23

Source-only input for approved Option A. All eight boundaries in
`docs/superpowers/specs/2026-09-23-first-owner-admission-proposal.md` remain binding.
No source/test edits, execution, installed state, credentials, network or Git operations.
`C/` means `apps/core/src/tuntun_core/`. Proposed names below are not existing APIs.

## What exists, and the important absence

- Current migration head is `0023_search_status_lifecycle`, following
  `0022_owner_approval_evidence`. Wheel migration assets are explicitly listed in
  `apps/core/pyproject.toml:55–80`; add the new revision there and update head checks.
- `C/deploy/installed_authority.py:65` verifies an existing commissioning trust pin;
  `publish_installed_authority_material` (:215) verifies the signed target, key,
  generation, approval commitment, source policy and execution closure. This proves
  approved installation identity, not historical absence of household ownership.
- `C/deploy/lifecycle.py:598` `Installer.install_verified` consumes verified install
  preflight, creates `LifecycleJournal`, initializes SQLCipher and later completes
  installation. `LifecycleRecord` (:434) has mode/target/bootstrap/digest/step data,
  but no ownership history. `latest()` selects by file mtime: never use latest alone
  as authenticated proof of never-owned history.
- `ProductionLifecycleOps.initialize_sqlcipher` (:1144) runs the candidate storage CLI.
  `C/adapters/sqlcipher/migrations.py:468` `upgrade_encrypted` distinguishes exclusive
  file creation from existing DB and rejects existing zero-byte DB. Creation is still
  not proof that the installation never had a now-deleted database.
- `C/services/identity/current_owner.py:79` `install_in_uow` joins the caller's UoW,
  validates an active same-household owner subject and enforces increasing generation.
  It has no production first-owner caller; it is not an admission capability.
- `C/adapters/sqlcipher/owner_auth_repositories.py:_insert_webauthn_credential`
  is the canonical insertion seam; it currently inserts the credential only.
- No existing first-pair bootstrap latch/request/attempt repository or migration was
  found. `.superpowers/sdd/commissioning-transaction-integration-design.md` describes
  proposed `reachy_commissioning.py`, request/attempt/effect tables and closure hook.
  Do not report these as implemented or merely needing a hook attached.

## Positive installation provenance and monotonic records

Introduce a versioned installation ownership record bound to exact approved target,
installation epoch, installed-account identity, install preflight/lifecycle identity,
approved authority commitment and database genesis identity. Do not use only paths,
mutable DB inode, active-row counts, target key existence or a `never_owned` boolean.

The trusted *new installation producer* must mint provenance at the moment it creates
the fresh database under the approved installation lifecycle. A migration must never
mint eligible provenance: new schema defaults to unavailable/denied; legacy, existing,
missing, restored, partial or conflicting history remains denied. An existing approved
install that lacks this new genesis cannot self-upgrade into eligible state.

Use two connected records:

1. SQL `installation_ownership`: singleton installation epoch/provenance digest,
   monotonic revision, state (`eligible`, `closed_enrolled`, `closed_restore`,
   `closed_legacy`), original enrollment request and credential/public-key commitments,
   closed timestamp/reason. Persist historical ownership independently of profiles,
   credentials and devices: no deletion cascade or reopen update. Missing denies.
2. An installation-local, non-restored ownership witness/journal outside SQL snapshots,
   bound to the existing installed target/account identity, with strict canonical
   schema, private no-follow storage, durable fsync and process-shared locking.
   Protect witness integrity with existing installation trust, purpose-separated
   signatures/MACs as appropriate; never treat an arbitrary local JSON file as proof.
   States include genesis, enrollment-prepared, enrollment-closed and restore-closed.
   Preserve old terminal evidence; no downgrade/recreate-if-missing operation.

The second record is essential because every SQL row is replaceable by restore.
Exclude positive eligibility/witness-signing secrets from application backup import.
Use an installation-local protected anchor/high-water value to detect witness replay;
do not claim that a signature by itself detects an older correctly signed record.
Ordinary upgrades preserve installation epoch and monotonic history while validating
the authorized target-generation lineage; a new release must not mint a new epoch.

Eligibility requires exact matching intact provenance AND authoritative history checks
covering all owner credential/current-owner/enrollment history, including revoked rows.
Rows being absent are only a consistency check against genesis, never positive proof.
Conflicting owner/device/install history denies and requires established recovery.
An activated first-pair device is not automatically disqualifying for first-owner
enrollment: approved boundary 6 explicitly preserves already activated exact pairing.

## Atomic enrollment plus external journal ordering

New first-owner request storage binds immutable request ID/nonce, intended household
and owner identity, installation epoch, browser proof key digest, console/OS-auth
observation, challenge identity, verified attestation/key commitment and expiry.
Only protected commitments/public data belong in durable evidence, never bearer
material, raw OS credentials or browser private key. Root owns credential/subject design.

Acquire one installation lifecycle lock with a fixed order before the SQL UoW; restore,
fresh genesis, first-owner finish and first-pair transitions must obey the same order.
Do not assume AsyncUnitOfWorkFactory's in-process lock coordinates separate CLIs.
Perform fresh OS/browser/WebAuthn verification outside the SQL writer transaction.
Persist/fsync an `enrollment-prepared` witness for the exact original request BEFORE
allowing its SQL commit. This is a durable exclusion fence: it blocks different setup
requests and restore until reconciliation; it is not evidence enrollment succeeded.

In one existing factory UoW (`BEGIN IMMEDIATE`): revalidate exact eligible provenance,
request/observation/challenge/browser bindings and expiry, consume challenge, invoke
root's canonical subject/current-owner/credential path, set permanent SQL closure,
cancel all unactivated bootstrap authority with cleanup intents, and record an immutable
request-keyed completion receipt. Commit once. No nested UoW inside any `_in_uow` hook.
The credential seam's synchronous closure hook must share the same transaction and
must also cover later owner-admin insertion on inconsistent legacy state fail-closed.
After affirmative committed readback, durably advance witness to enrollment-closed.
Only then report full setup completion; a crash before that leaves reconciliation,
with SQL closure already effective and external prepared fence still denying reuse.

If the transaction affirmatively rolled back, reconcile the original request. A retry
may reuse only that immutable request when its still-unconsumed evidence remains valid;
expired/ambiguous evidence cannot be refreshed into a new owner under the old receipt.
Define a bounded safe abort policy explicitly; never delete a prepared fence merely
because a process exited or request expired. Availability loss is safer than reopening.

## First-pair cancellation and transition obligations (new implementation)

Commissioning schema must distinguish `first_pair_bootstrap` authority from ordinary
current-owner authority using closed type/state constraints. Add an indexed relation
from every request to installation epoch and from every attempt/effect to request.
Activation must have one durable authoritative transition/receipt, not a file-exists
guess. Root must land the connected issuer/resume producer, not only empty tables.

Proposed `disable_bootstrap_in_tx(tx, installation_epoch, closure_receipt, now)` must:

- Advance the permanent installation bootstrap closure in the enrollment transaction.
- Cancel ALL bootstrap requests/attempts that have not durably activated: reserved,
  awaiting proof/output, preparing, issuing, issued and activation-pending, including
  expired or failed rows retaining live authorization. Do not select one active request.
- Preserve already activated exact pairing/head/key tuples and their terminal receipt;
  cancel sibling unactivated attempts even if another attempt for a request activated.
- Add durable idempotent cleanup intents for already staged files/keys/certificates;
  perform deletion/revocation outside SQL only after authority closes. Cleanup failure
  cannot resurrect authority, and must not delete material owned by activated pairing.

Reservation, issue-result acceptance, material release and activation must each recheck
installation/request/attempt revision and closure under the same SQL serialization.
Do not hold SQL writer during signing, filesystem/SSH effects or browser interaction.
After an external effect returns, recheck before accepting/publishing usable authority.
If activation commits first, preserve it; if enrollment closes first, activation fails.
An issued certificate alone must not establish accepted device authority: transport
must require the activated exact tuple. Cleanup-only resume is permitted after closure;
new issuance/activation is not. This is the race contract future issuer code must obey.

## Restore, deletion, restart and upgrade integration

`C/adapters/sqlcipher/data_lifecycle.py:4059` `SqlBackupRestoreSwitcher.atomic_restore`
uses `run_exclusive_sync`, stages verified pages, replaces target and verifies it.
Add installation closure preparation under the shared lifecycle lock BEFORE replacement.
Keep restored runtime unavailable until SQL projection is permanently restore-closed
and imported unactivated bootstrap work is cancelled. Never import eligible state.
An older snapshot cannot override the local witness, even if it predates enrollment.
Failed restore/rollback may preserve old database; the external restore fence stays
closed or reconciliation-pending. This intentionally never recreates fresh eligibility.

`C/services/data_lifecycle/recovery.py:943` `KeychainRestoreSwitcher` separately imports
fresh-Mac snapshots and secrets with a durable HMAC journal. Its prepare/publish/import
and rollback phases must establish/preserve restore-closed installation history before
publication. Restoration onto a new Mac creates closed recovery provenance, not genesis.
`MacOSEmptyInstallDetector.require_empty` (:535) checks DB/secret absence only; it is
appropriate to its recovery precondition and must not become first-owner eligibility.
`DataLifecycleStartupReconciler.reconcile_pending` (:374) currently rolls back incomplete
restore then reconciles deletions/results: integrate ownership reconciliation before
any setup/pairing producer is exposed, preserving closure through restore rollback.

`C/adapters/sqlcipher/data_lifecycle.py:1964` explicitly deletes current-owner authority
during subject deletion. New ownership history must remain untouched by that deletion,
credential/device revocation and deletion, privacy purge, restore cleanup and uninstall.
`Installer.uninstall_preserving_state` (:715) already preserves data; retain the witness
there, outside removable runtime. UpgradeCoordinator database rollback must retain it.

## Unknown commit and verification targets

`UnitOfWork.commit` (:154) sets outcome unknown BEFORE native commit; thrown commit is
not rollback proof. Async terminal calls shield native operations from cancellation.
Read `transaction_outcome`, `exit_complete` AND `terminal_release_complete`; wait for
original terminal release before a new readback UoW. Never infer rollback from close.
Reconcile by original request ID + installation epoch + all immutable commitments.
Matching completed SQL receipt/closure means committed: complete witness and return
the same result. No receipt on ambiguous/unavailable/restored DB means unresolved,
not permission to insert another owner. Changed identity/partial effects deny.

Extend `tests/integration/storage/test_migrations.py` (single head/frozen assets),
`tests/unit/identity/test_current_owner_repository.py`,
`tests/integration/storage/test_production_owner_passkeys.py`,
`tests/integration/storage/test_async_transactions.py`,
`tests/integration/data_lifecycle/test_backup_restore.py`,
`test_fresh_mac_restore.py`, `test_delete_backup_no_resurrection.py` and
`tests/integration/deploy/test_core_macos_lifecycle.py`; add dedicated first-owner and
first-pair race tests. Cover every journal crash edge, missing/legacy/cross-install/
revoked history, competing finish requests, cancellation after commit, all unactivated
states, activated sibling preservation, snapshot rollback, deletion and restart.
These are future test obligations; this source-only report ran no tests.

## Trust boundary that must not be hidden

The journal/provenance/closure work is ordinary implementation of approved boundaries
1, 5, 6 and 7, using the already approved account/installation authority. It does not
turn deployment's external owner credential into a household authorization credential.
However, neither current Keychain storage nor a signed local file proves immunity to
coordinated rollback of an entire Mac including every authority anchor. Application
restore paths can enforce closure; claiming universal OS-image rollback detection
requires demonstrated non-restorable continuity. No such hardware/external monotonic
anchor was found. Do not silently trust restored genesis. Missing/ambiguous continuity
must deny; adding a remote ledger, new hardware authority or deployment-credential
bridge would be an additional trust/operational decision, not implied by Option A.
