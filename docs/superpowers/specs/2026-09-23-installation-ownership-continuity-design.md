# Installation ownership continuity — connected source design

Status: adopted internal implementation of approved first-owner Option A boundaries
1, 5, 6 and 7. Small implementation decisions are delegated by the user. This is a
required subproject of full Phase 1, not a redefinition of completion. No installed
operations or owner/Edge listener adoption are authorized by this document.

## Current evidence and selected path

Verified install currently calls ProductionLifecycleOps.initialize_sqlcipher, the
registered storage sqlcipher-init command and upgrade_encrypted. They can establish
file freshness but produce no authenticated never-owned installation history.
The approved first-owner/recovery source designs require this missing authority.

The pending installed owner/Edge composition decision does not prohibit source-only
CLI/browser/service work. Do not use that hold as a blanket implementation blocker.
Build the called installation continuity producer and its real restore/rollback
consumers first, not a standalone unused genesis table.

Newly confirmed restore path: UpgradeCoordinator._restore_database and
RecoveryCoordinator._restore_database call ProductionLifecycleOps.restore_encrypted_backup,
which executes registered storage restore and _restore_verified_sqlcipher_backup.
Upgrade rollback switches the current link to the prior release before invoking
that command. Therefore a child-only new-version check is insufficient: the
controlling current operation must durably fence ownership before older code can
publish database pages. Do not auto-upgrade a deliberately restored old schema.

Other connected consumers: SqlBackupRestoreSwitcher, KeychainRestoreSwitcher,
DataLifecycleStartupReconciler, canonical owner-admin credential insertion,
installer rollback/removal, runtime uninstall, upgrade and deletion/restart.

## Required behavior

1. Only the verified, consumed fresh-install operation may prepare positive
   installation genesis. Bind exact approved target/account, installation epoch,
   bootstrap/preflight identity and database genesis. Generic migrations, CLI path
   arguments, missing databases, latest lifecycle records and row counts cannot
   authorize genesis. An unchecked flag/environment input cannot carry authority.
2. Couple exclusive fresh SQLCipher creation to its exact authenticated installation
   intent. Preserve the intent/fence on interrupted or ambiguous initialization;
   never create another epoch or declare eligibility after uncertain completion.
3. Keep authenticated continuity outside replaceable portable database snapshots.
   Reuse existing installed target signing authority with a distinct signing domain
   where it exists; validate the target binding, not only a self-signed payload.
   Use private no-follow, bounded, atomically published and fsynced storage.
4. Every eligibility read requires intact agreeing external provenance and SQL state.
   Missing, foreign, malformed, legacy, restored or conflicting state denies setup.
   Existing owners must not be converted into fresh-install eligibility by migration.
5. Acquisition order is installation process-shared lock before SQL writer/exclusive
   admission, consistently across CLI and async service processes. No native prompt,
   external signer operation or network I/O belongs inside the SQL writer.
6. Fence ownership closed before any controlled restoration/publication, including
   before switching the current link to an older release for rollback. A failed
   restore preserves the fence even if the old database is restored. Reconcile SQL
   closure when the active schema supports it; absent older columns never negate
   the authoritative external denial. Verify a restored database against that
   restored release's packaged head, without silently migrating it. Fence failure
   prevents dependent link/database publication and restart even though independent
   cleanup inverses may continue. Revalidate at recovery resume admission/completion
   despite already-completed journal phases; do not restore the database twice.
7. Fresh-Mac recovery has no approved installed target key before import. It must
   create a private permanent deny-only restore fence before publication, not gain
   a new prerequisite on the intact-install signer and not mint positive genesis
   from backup keys. This marker cannot authorize anything; signed positive
   provenance is still mandatory for setup. The installer must reject new genesis
   in its presence. Preserve it through failure, uninstall and rollback.
8. Canonical owner-admin credential insertion closes SQL setup within its existing
   transaction. Preserve exact ownership/evidence and all normal owner/session/
   registration checks; do not substitute an alternate credential table or return
   successful setup before durable closure/reconciliation.
9. All supported restart, restore, upgrade rollback, deletion, cleanup and runtime
   uninstall paths preserve continuity. Reconciliation precedes setup/first-pair
   admission. Unknown commits wait for original terminal release, then reconcile
   the exact original request; timeout/exception is not rollback evidence.
10. Changes to genesis/closure history cannot grant an owner session, reopen first
    pairing or qualify recovery. Complete first-owner admission, commissioning
    cancellation and genuine lockout qualification remain separate required work.

## Alternatives and scope

An unsigned positive JSON flag or database-only latch is insufficient because normal
restore can replay it. A new remote/hardware monotonic oracle is not required under
the approved trusted Mac/account premise and is not adopted. The selected design
protects Tuntun-controlled lifecycle operations; it does not claim to detect a
coordinated replay of the entire Mac, Keychain, witness, database and trusted code.
Known external restoration remains recovery, never positive setup eligibility.

The installation lock cannot be held across a child process that independently
acquires the same lock. Parent persists permanent exclusion first, releases its
lock before that child, and reconciles afterwards; no unchecked bypass flag or
environment authority is introduced. New controllers can guard invocation of old
children, but source changes cannot retrofit already-distributed old controllers.
Retain externally written closure across old paths and make no retroactive claim.

A deny-only restore marker is safe without becoming a positive signing authority:
it can deny but cannot authorize, replace an owner, prove never-owned history or
authenticate a target. Its removal is never part of a supported recovery/reset.

## Acceptance

Offline tests use temporary paths/databases, synthetic keys, fixed clocks, fake
native/Keychain/process/network adapters and the actual called workflow functions.
Prove verified fresh creation and exact provenance, no genesis from generic/legacy/
restore inputs, interruption/unknown outcome reconciliation, concurrent winner and
lock order, failure rollback retaining closure, old-release subprocess rollback,
fresh-Mac deny-only fencing, SQL/canonical credential transaction atomicity,
and preservation across uninstall/restart/deletion. Check every actual publication
path rather than only one restore class. No actual installed authority is accessed.

Plan: docs/superpowers/plans/2026-09-23-installation-ownership-continuity.md.
ROOT must fully read and review the complete-code plan before any implementation.
One runtime owner, test-first changes, independent review and fresh ROOT checks.
Preserve unrelated dirty work. No Git writes/installs/downloads/network/listeners/
browser/native execution/installed DB/Keychain/credentials/clock/settings/robot/VPN.

Source design authority: first-owner-admission-proposal.md and
.superpowers/sdd/first-owner-rollback-scope-resolution.md. The latter explicitly
states no further major decision is needed for these scoped lifecycle protections.
Owner/Edge installed composition and other existing major decisions remain held.
