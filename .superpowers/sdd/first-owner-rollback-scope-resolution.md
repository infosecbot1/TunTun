# First-owner rollback scope resolution — 2026-09-23

Source-only followup. No source edits, tests, statics, runtime, credentials, network,
installed-state inspection or Git operations. This resolves the final section of
`first-owner-durable-closure-design-input.md`; it does not weaken the eight approved
Option A boundaries or claim implementation verification.

## Conclusion

Implement Option A now against all Tuntun-controlled restore, recovery, migration,
upgrade/rollback, deletion and restart paths under the approved trusted Mac account/OS
premise. A new remote ledger or hardware monotonic counter is **not an unavoidable
prerequisite** for that scoped implementation. Preserve installation-local closure
outside replaceable database snapshots, and deny absent or inconsistent provenance.

Do not claim universal detection of coordinated replay of an entire Mac, its Keychain,
installation witness, database, journals and trusted program state. A signature
authenticates an old record but does not prove it is the latest record. Neither the
current source nor the accepted specifications supply an independent monotonic oracle.

Host/account compromise is explicitly outside this ceremony's protection. A trusted
operator performing an ordinary whole-system restore is not automatically an attacker,
however, and the documents do not explicitly declare every whole-system restore out
of scope. Known OS-image/APFS/Time Machine restoration must be treated as recovery and
must not invoke fresh-owner admission. Transparent replay of *all* local continuity
evidence remains a limit of the trusted-platform premise, not something local source
can detect merely by checking the restored records agree.

## Exact normative evidence and interpretation

1. `docs/superpowers/specs/2026-09-23-first-owner-admission-proposal.md:48–51`
   requires proven never-owned installation and denies missing, legacy, restored,
   ambiguous or inconsistent history. At :71–74, restoration cannot reopen setup and
   restore/recovery must use its own established authority. These are positive runtime
   obligations; do not weaken them to an active-credential-count or empty-path test.
2. The SAME approved proposal :79–83 expressly trusts fresh OS-authenticated control
   of the approved account and says: “Installed account/root compromise remains outside
   this ceremony's protection.” Its :3–6 records approval of Option A, not Option B.
   This expressly bounds the first-owner ceremony, even though other product controls
   still mitigate particular local attacks. It does not authorize a hardware bridge.
3. `docs/superpowers/specs/2026-08-27-tuntun-program-assurance-delivery-i-s.md:51–53`
   identifies Phase 6 section 10 as the authoritative threat/residual-risk description.
   `2026-08-27-tuntun-phase6-remote-access-product-hardening-design.md:424` (T18)
   retains root access to runtime secrets as a residual with reimage/rotate response;
   :425–426 covers corruption/ransomware and backup resurrection using verified backups,
   restore quarantine and managed-copy reconciliation. It does not require a remote
   or hardware rollback witness for the Phase 1 first-owner ceremony.
4. `docs/privacy/threat-model.md:29–34` includes same-user malware and local admins;
   :46 mitigates specific filesystem/process attacks while retaining plaintext-memory
   exposure; :48 includes rollback in the storage boundary. Its :70–78 out-of-scope
   section does NOT list whole-host rollback. Its :66–68 exclusion is only concurrent
   noncooperative same-EUID mutation at a narrow fixture-writer boundary; it cannot
   be expanded into a general product rollback exemption.
5. `docs/superpowers/specs/2026-08-27-tuntun-program-assurance-delivery-i-s.md:482–488`
   specifies excluded live credentials, quarantine, identity/deletion verification,
   owner review and new generations for restore, plus controlled package/data rollback.
   `2026-08-27-tuntun-phase6-remote-access-product-hardening-design.md:386–391` binds
   update rollback to one post-drain restore set and a durable reconciler; :459 limits
   offline bootstrap to quarantine and restores canonical identity before creating a
   new passkey generation. None is a fresh-first-owner exception after restoration.
6. `docs/superpowers/specs/2026-08-27-tuntun-phase1-anchor-design.md:437` and :576
   expressly allow recovery onto a fresh Mac with empty Keychain using existing
   recovery authority. `docs/operations/backup-restore.md:15–23` keeps uncertain startup
   reconciliation closed. The owner-export exception (:30) concerns reintroduction of
   old data, NOT permission to reestablish initial ownership. APFS/Time Machine remnants
   (:34) limit physical deletion claims; they do not establish automatic replay detection
   and must not be cited as an express exemption for first-owner admission.

## Strongest narrow implementation without new authority

- Mint a positive, exact installation genesis only in the approved new-install producer,
  with target/account/installation epoch and database genesis bindings. Migration,
  missing file/Keychain item, reset database, repair and restore never mint eligibility.
- Keep an authenticated installation-local journal/closure witness outside portable
  database snapshots and their imported key bundle. Preserve it through deletion,
  runtime removal, restart, upgrade and database rollback. Missing, invalid, foreign,
  partially initialized or conflicting witnesses deny setup. Local protected storage
  supplies continuity across supported operations; do not label it hardware monotonic.
- Before initial enrollment can commit, durably fence the exact request; consume its
  challenge, create owner authority/credential and close setup plus pending first-pair
  authority in one SQL transaction. Reconcile unknown outcomes to that original request.
  Close the external witness on committed readback; never reopen a terminal witness.
- `C/adapters/sqlcipher/data_lifecycle.py:SqlBackupRestoreSwitcher.atomic_restore`
  must close/fence installation admission before publishing restored database pages,
  project permanent closure into restored SQL state and reconcile before runtime return.
  `C/services/data_lifecycle/recovery.py:KeychainRestoreSwitcher` must similarly create
  or preserve recovery-closed provenance before fresh-Mac publication. Even an archive
  with apparently pristine enrollment state is restore input and cannot become genesis.
- Restore failure, rollback of partial import and startup cleanup preserve closure;
  `DataLifecycleStartupReconciler` must complete ownership reconciliation before any
  setup or first-pair producer. Coordinated locks and positive transition receipts
  enforce these supported paths, including code/data upgrade rollback.
- Known external system restoration goes through established owner recovery/quarantine.
  Do not add an “I have not restored” checkbox/environment flag as positive proof, or
  assume failure to observe an OS restore proves uninterrupted installation continuity.

Here `C/` is `apps/core/src/tuntun_core/`. These are implementation obligations, not
claims that current restore source already enforces first-owner closure.

## Decision consequence

No additional major authority decision is needed to implement the scoped protections
above: they implement approved boundaries 1, 5, 6 and 7 using the approved local trust.
My earlier report's unavailable whole-host monotonic anchor must not become a blanket
blocker for that work. Preserve the explicit residual in design/operational claims.

Only a stronger requirement—automatic prevention of setup reopening after complete,
undetectable replay of every locally trusted authority store, even with compromised
account/OS or outside controlled restore—is a new major decision: approve an independent
non-rollbackable authority and its recovery/availability policy, or explicitly retain
the trusted-platform limit. Option A does not authorize inventing that service/hardware,
nor does Option B's ordinary hardware signature alone prove chronological freshness.
