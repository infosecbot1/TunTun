# Owner audit household-lineage and version-metadata reconciliation

Date: 2026-09-22  
Mode: read-only source reconciliation. No imports, SQL execution, tests, generators, mypy, Git, network, credentials, installed runtime, or live service were used. This artifact does not modify production or test source.

## Bounded conclusion

**No: the inspected source does not prove that the audit ledger is bound to exactly one household at creation and through every database restore/recovery path.** What it does prove is narrower:

- the installed request resolver requires exactly one current owner-authority row and then scopes the active Reachy lookup to that row's household;
- normal backup restore requires a current passkey-bound command whose action binding names a household;
- fresh-Mac recovery verifies the restored database, audit chain, and one restored owner factor;
- lifecycle rollback verifies SQLCipher integrity before replacing the database.

None of those checks proves that the database contains exactly one household, that the global audit chain belongs to that household, or that a replacement database has the same household lineage as the current action/installation. The foundation schema permits multiple household rows and gives `audit_receipts` and `audit_segments` no household column.

**Version evidence is also narrower than the accepted Audit screen language.** `AuditLedger` hashes and HMACs the canonical `AuditDraft`; the draft contains a private HMAC commitment, not visible policy/prompt/model/config fields. A few append sites commit preimages that contain policy or payload-schema versions, so those values are cryptographically bound *if the exact preimage and purpose are retained*. Other append sites omit them. No inspected append constructor directly carries prompt or model version. The current operational projection instead supplies fixed policy/config constants that are not event facts from the signed draft, and the owner Audit list DTO has no version fields.

The accepted Phase 1 constraint remains content-minimized audit. Resolving lineage and version display therefore requires an explicit choice about database cardinality, identifier disclosure, chain topology, historical migration, and retention of a minimal verifiable metadata envelope. This report does not choose that policy.

## Authoritative accepted constraints

1. Phase 1 places canonical state and audit on the household Mac and calls for a modular monolith (`docs/superpowers/plans/2026-08-27-tuntun-phase1-anchor.md:5-7`).
2. Clean install is required to provision SQLCipher, audit genesis, household CA, backup recipient, and recovery ceremony before readiness (`docs/superpowers/plans/2026-08-27-tuntun-phase1-anchor.md:62`).
3. The foundation deliverable is an append-only, content-minimized audit ledger (`docs/superpowers/plans/2026-08-27-tuntun-phase1-anchor.md:770-795`). Its accepted initialization receipt is supposed to contain schema/application version without machine username or absolute path (`:794-795`).
4. The canonical architecture describes audit receipts as carrying actor/resource pseudonyms, action/outcome/reasons, versions, keyed commitments, chain links, and times (`docs/superpowers/specs/2026-08-27-tuntun-program-architecture-a-h.md:856-863`).
5. The accepted owner console requires content-minimized receipts and reason/policy/prompt/model versions, while forbidding prompt, transcript, and memory bodies (`docs/superpowers/plans/2026-08-27-tuntun-phase1-anchor.md:1775-1784`; `docs/superpowers/specs/2026-08-27-tuntun-phase1-anchor-design.md:474-487`).
6. Retained audit integrity must survive export/import, and fresh-Mac recovery must restore required audit keys and verify retained segments (`docs/superpowers/plans/2026-08-27-tuntun-phase1-anchor.md:1595-1618,1825-1830`).
7. The current accepted frontier explicitly warns that present global process state is not proof of historical household audit lineage (`.superpowers/sdd/phase1-next-critical-path.md:21-32`).

These constraints establish the target. They do not themselves decide whether Phase 1 enforces one household per database, whether a household identifier may be visible in audit, or how legacy unbound receipts are treated.

## Household lineage: what source proves and what it does not

### 1. Foundation schema and audit chain are global, not household-bound

- `households` has an ordinary UUID primary key plus label/timezone/creation fields. There is no singleton installation key or one-row constraint (`apps/core/src/tuntun_core/adapters/sqlcipher/foundation_0001.py:78-87`).
- `audit_receipts` has one globally unique ordinal, previous/public hashes, HMAC metadata, canonical draft JSON, and occurrence time. It has no `household_id` or ledger-identity field (`foundation_0001.py:188-207`).
- `audit_segments` similarly stores ordinal ranges and terminal hashes without household lineage (`foundation_0001.py:209-230`).
- `AuditDraft` itself contains event/time/actor/action/outcome/reason/correlation and one `payload_commitment`; it has no household, resource pseudonym, assurance, or version fields (`packages/contracts/src/tuntun_contracts/audit.py:12-20`).
- `AuditLedger.append` reads the last receipt across the whole table, increments the global ordinal, hashes/HMACs the draft, and inserts it without household validation (`apps/core/src/tuntun_core/services/audit/ledger.py:106-125,135-192`).

Some actor pseudonyms happen to be derived from household plus subject—for example the action mapper at `apps/core/src/tuntun_core/bootstrap/action_memory.py:150-171`—but this is not a uniform ledger-lineage contract. The generic identity mapper commits only subject ID (`apps/core/src/tuntun_core/adapters/sqlcipher/identity_repositories.py:426-438`), and system/guest actors can carry no household-derived value. An opaque actor pseudonym is therefore not a reliable household foreign key or a proof that all entries share one household.

### 2. Clean install names a genesis step but does not establish a household ledger identity

The verified install sequence invokes SQLCipher initialization, audit genesis, household-CA initialization, backup recipient initialization, and recovery ceremony (`apps/core/src/tuntun_core/deploy/lifecycle.py:596-710`). Production operations dispatch:

- `storage sqlcipher-init` (`deploy/lifecycle.py:1144-1151`), whose implementation runs the migration path only (`apps/core/src/tuntun_core/cli/commands/storage_probe.py:134-145`);
- `audit genesis` (`deploy/lifecycle.py:1153-1154`), whose implementation only ensures the audit HMAC secret exists (`apps/core/src/tuntun_core/cli/commands/audit.py:14-20`);
- `authority household-ca-init`, whose implementation only ensures the household-CA seed secret exists (`apps/core/src/tuntun_core/cli/commands/authority.py:117-123`).

The actual `audit genesis` command does not append the accepted schema/application initialization receipt and does not accept or bind a household ID. A bounded static search of `apps/core/src`, `packages`, `scripts`, and `ops` found no production `INSERT INTO households`, `insert(households...)`, or `households.insert` site. That is evidence about the inspected source scope, not a claim about external/manual provisioning.

Therefore creation-time one-household binding is **not proved** by the production install path.

### 3. Current installed request scope is a useful admission invariant, not historical lineage

`InstalledGuestLiveContextResolver` says it resolves the sole current household and Reachy (`apps/core/src/tuntun_core/bootstrap/installed_live_cloud.py:134-160`). Its query requires exactly one joined `current_owner_authority`/active owner row, then exactly one unrevoked Reachy in that selected household (`installed_live_cloud.py:684-717`).

This proves a current runtime admission rule: the resolver fails if there are zero or multiple current-owner rows, and it does not accept caller-authored household scope. It does **not** count household rows, inspect audit receipts, validate a genesis identity, or prove that restored/historical audit rows belong to the selected household. Other household rows can exist without violating this query if they lack a second current-owner row.

The cited file matched the frozen `owner-memory-readers-before` copy byte-for-byte during this reconciliation; mutable reader bootstrap work was not used as evidence.

### 4. Normal managed restore binds the acting command, not the archived database lineage

- `BackupRestoreCommand` carries `household_id` (`apps/core/src/tuntun_core/services/data_lifecycle/backup.py:135-149`), and `_require_passkey_bound` checks that household as part of the exact current action binding (`backup.py:942-978`).
- Managed-backup creation stores the command household in the catalog row (`apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py:3402-3416`).
- But `ManagedBackup` has no household field (`backup.py:152-165`), and `BackupManifest` has archive/hash/size/chunk fields only (`apps/core/src/tuntun_core/services/data_lifecycle/backup_format.py:88-104`).
- `require_backup` selects by `backup_id` without household (`adapters/sqlcipher/data_lifecycle.py:3569-3585`), and `_managed_backup_from_row` discards the catalog's household column (`:659-686`).
- `BackupService.restore` verifies the current action, backup ID, manifest hash, archive, and switch receipt, then calls the switcher (`backup.py:833-877`). It never compares the command household with a household carried by the archive or restored database.
- `SqlBackupRestoreSwitcher` stages and replaces the database, then checks connection/WAL state; it performs no household count, household identity, genesis, or audit-lineage check (`adapters/sqlcipher/data_lifecycle.py:3994-4055,4106-4119`).

Thus the source proves **who may request restore**, but not **whose database/audit lineage is restored**.

### 5. Fresh-Mac recovery authenticates restored material but does not enforce one household

- Recovery verifies SQLCipher integrity, record-root commitments, staged key material, and then the audit chain (`apps/core/src/tuntun_core/services/data_lifecycle/recovery.py:832-861`). Audit verification invokes the global `AuditVerifier`; it has no household input (`recovery.py:890-901`).
- Activation is correctly limited to an empty database target and uses no-replace publication (`recovery.py:1177-1209`). This is an installation-safety invariant, not a household-cardinality check.
- The restored-passkey challenge query selects up to 32 active `owner_admin` credentials across the restored database, with no household predicate, takes the first row's household/subject for the challenge, and includes all selected credential IDs in the allow list (`recovery.py:1621-1704`). Later verification requires the asserted credential to match the stored challenge household/subject (`recovery.py:1806-1834`). This authenticates one chosen restored owner context, not exactly one household in the database.
- The alternative PIN/recovery-code query takes the first unused recovery factor and carries no household field in the selection (`recovery.py:1707-1748`).

Fresh-Mac recovery therefore proves encrypted archive integrity, retained global-chain integrity, and a restored owner factor. It does not prove one-household ledger lineage.

### 6. Upgrade/rollback restoration has no household ownership check

Lifecycle rollback delegates to `tuntunctl storage restore` (`apps/core/src/tuntun_core/deploy/lifecycle.py:1174-1199`). The storage command verifies that the backup is a valid SQLCipher file, stages it, atomically replaces the installed database, and verifies the restored SQLCipher file (`apps/core/src/tuntun_core/cli/commands/storage_probe.py:205-230,244-285`). It does not inspect household rows or audit genesis/lineage.

The bounded database replacement/import search located the managed switcher, fresh-Mac switcher, and lifecycle storage restore paths above. No generic profile/database import path was found in the inspected production source. That does not convert absence into an invariant: every future replacement/import entry must either reuse an explicit lineage validator or establish an independently specified identity rule.

## Version metadata: what is actually authenticated

### 1. What the ledger signs

`compute_chain_values` canonicalizes the whole `AuditDraft`, computes the public hash over previous hash plus body, and HMACs the public hash plus body (`apps/core/src/tuntun_core/services/audit/ledger.py:106-125`). Therefore the chain authenticates the exact draft fields, including the three-field `Commitment` object.

`commit_private` derives a purpose-specific key and HMACs a framed purpose plus canonical preimage, returning only algorithm, key ID, and digest (`packages/contracts/src/tuntun_contracts/commitments.py:8-46`; `packages/contracts/src/tuntun_contracts/base.py:297-317`). This means:

- if an append site's exact canonical preimage and purpose are retained, the commitment can prove that preimage;
- the audit row itself does not reveal or reconstruct the preimage;
- the chain cannot display a policy/prompt/model version merely because a hidden preimage once contained it.

This is stronger than “unsigned metadata,” but weaker than a retained, queryable, independently verified historical version fact.

### 2. Append sites with version facts inside private commitment preimages

Representative current sites prove uneven coverage:

- Action-claim transitions include `household_id`, `policy_version`, and a claim-audit schema version in the committed preimage (`apps/core/src/tuntun_core/services/actions/claim_audit.py:244-282`), while the resulting draft exposes only the commitment (`:110-145`).
- Recovery audit preimages include household, policy version, and recovery-audit schema version (`apps/core/src/tuntun_core/services/auth/recovery.py:444-487`).
- Local-presence audit commits the full `ActionBinding`, whose contract includes `policy_version` (`apps/core/src/tuntun_core/services/auth/local_presence.py:571-602`; `packages/contracts/src/tuntun_contracts/actions.py:785-796`).
- Privacy post-response audit preimages include private payload schema versions `v2` or legacy `v1` (`apps/core/src/tuntun_core/services/audit/privacy_receipts.py:143-177,179-220`). These are audit-payload schema versions, not policy, prompt, or model versions.

Those facts are cryptographically committed but are not retained as clear audit metadata by `AuditDraft` or the foundation audit table.

### 3. Append sites where accepted version facts are absent or live only in another artifact

- An action proposal's committed audit payload includes action, origin, proposal/provenance IDs, resource scope, and uncertainty; it does not include the binding policy version (`apps/core/src/tuntun_core/bootstrap/action_memory.py:201-229`).
- `ActionReceiptAuditMapper` commits the `ActionReceipt` (`apps/core/src/tuntun_core/services/actions/receipt_audit.py:25-55`), but the receipt contract has no policy/prompt/model/config version (`packages/contracts/src/tuntun_contracts/actions.py:826-836`).
- The generic identity audit payload contains action, actor/event/subject, and caller-provided private values, with no required version envelope (`apps/core/src/tuntun_core/adapters/sqlcipher/identity_repositories.py:364-423`). Identity tables can separately store consent policy/disclosure versions or biometric model versions (`identity_repositories.py:244,345-353`), but the generic audit contract does not guarantee they are committed for each event.
- Provider response receipts are separately signed over provider, model, and output-schema version (`apps/core/src/tuntun_core/services/providers/response_receipts.py:461-505`). The corresponding audit commitment, however, contains only route authorization ID and response commitment; its audit draft does not expose provider/model/output-schema version or even the response-receipt ID (`response_receipts.py:621-647`).
- The local action-source receipt commits household/session/turn/subject/origin but no version metadata (`apps/core/src/tuntun_core/services/actions/source_receipts.py:62-72,321-331`).
- A bounded inspection of every production `AuditDraft(` construction found no constructor or committed payload key explicitly named `prompt_version` or `model_version`. Prompt/model versions do exist in provider/Qwen and identity-domain records, but that is not the same as retained audit-event metadata.

### 4. Current read projection synthesizes versions rather than reading signed event facts

`_audit_record_from_row` parses the signed draft, then assigns:

- `resource_pseudonym="resource:unknown"`;
- `assurance="system_verified"`;
- `policy_version="phase1-policy-v1"`;
- `config_version="phase1-config-v1"`.

See `apps/core/src/tuntun_core/adapters/sqlcipher/operational_views.py:538-560`. The retention service accepts only those fixed policy/config values (`apps/core/src/tuntun_core/services/audit/retention_view.py:13-17,94-95,335-380`). These constants may be safe projection defaults, but they are not extracted from the event's draft or verified commitment preimage and must not be represented as historical signed facts.

The current owner Audit list DTO exposes handle, time, category, outcome, reason, integrity state, and public hash only (`apps/core/src/tuntun_core/api/lifecycle_dtos.py:100-150`). It has no household lineage, policy, prompt, model, config, or payload-schema field. Thus the accepted Audit-screen version requirement is not currently representable by this endpoint even when a linked domain row contains a version.

## Reconciled invariant matrix

| Question | Provable current invariant | Missing source / not proved |
| --- | --- | --- |
| Exactly one household row per installed DB | None in foundation schema or installer | Singleton installation-household record/constraint and creation path |
| Current owner request household | Exactly one current-owner row is selected; Reachy is scoped to its household | Historical receipts and all database rows belong to that household |
| Audit chain integrity | One global ordinal/hash/HMAC chain is verifiable | Household identity or per-household chain membership |
| Clean-install genesis | Audit key secret exists before opening audit tables | Accepted initialization receipt; household/schema/application lineage binding |
| Normal restore authorization | Current passkey-bound action includes household | Backup/archive/restored DB household equals command household |
| Fresh-Mac restore authorization | Restored DB/keys/global chain and one owner factor are verified | Exactly one household; restored ledger belongs to authenticated household |
| Upgrade rollback | Encrypted backup and restored SQLCipher file are verified | Household/genesis/ledger identity before replacement |
| Audit policy/schema versions | Some private preimages commit policy/schema values | Uniform retained version envelope; owner-readable verification |
| Audit prompt/model versions | Some domain artifacts retain/sign model or prompt-related facts | Audit event binding and current Audit DTO fields |
| Projected policy/config values | Fixed allow-listed constants are produced | Proof that constants were the versions effective when the event occurred |

## Genuine privacy, schema, and retention decisions

These are product/schema choices rather than missing helper names:

1. **Database cardinality:** Is one installed Phase 1 database permanently limited to one household, or may one database contain multiple household histories?
2. **Lineage identifier:** If audit entries carry lineage, is the durable value the raw household UUID, a stable audit-only pseudonym, or a commitment whose preimage is retained elsewhere? This affects correlatability and owner queryability.
3. **Chain topology:** Is there one global chain with authenticated household tags, a separate chain per household, or one physically separate ledger/database per household?
4. **Restore mismatch behavior:** Must normal restore match the current installation household, while fresh-Mac recovery adopts the archive household; and how should multi-household or lineage-less archives be rejected/quarantined?
5. **Legacy receipts:** Existing rows have no household field. A migration must decide whether they are bound by a verifiable installation genesis, labeled lineage-unknown, quarantined from household views, or rejected. Backfilling from present owner state is not historical proof.
6. **Version vocabulary:** Which exact facts are audit-worthy per event—policy, prompt template, model/model manifest, application, config, payload schema—and which events may omit them?
7. **Disclosure:** Exact provider/model/prompt labels can reveal enabled features or vendors. The owner-visible allow-list, pseudonym/digest rules, and whether exact values remain local-only need a privacy decision.
8. **Retention and deletion:** If source domain rows expire or are deleted while the audit chain remains, must a content-minimized version envelope remain for the same lifetime as the receipt? If only commitments remain, where are canonical preimages and purpose/key metadata retained for verification and export/import?

## Minimal faithful options, without selecting policy

### Household lineage

**Option L1 — enforce one household per installed database.** Add an explicit one-row installation/ledger identity bound to the household, provision it during clean install, include it in a real signed genesis receipt, and validate it before every normal restore, fresh-Mac activation, lifecycle rollback, and future database import. This is the smallest conceptual model if Phase 1 is truly single-household, but it requires a migration rule for existing/unbound databases and a clear distinction between “normal restore must match” and “fresh install adopts archive identity.” Counting current-owner rows is not a substitute.

**Option L2 — authenticate household on every audit entry.** Extend a versioned audit draft/row with a household ID or audit-only household pseudonym and include it in the canonical chain. Keep a global chain or define per-household chains explicitly. This supports multi-household databases but requires chain/query semantics, migration/backfill handling, and a privacy decision about stable identifiers.

**Option L3 — physical per-household ledger/database boundary.** Make the storage boundary itself the lineage boundary and require restore/import identity checks at that boundary. This minimizes cross-household query ambiguity but is a larger operational choice and still needs a signed store/genesis identity.

All three require a shared validator at every database replacement boundary; merely tightening the owner Audit reader would not repair historical lineage.

### Version metadata

**Option V1 — versioned clear, content-minimized audit envelope.** Add closed optional fields to a new audit-draft schema for only the applicable policy/prompt/model/config/schema versions. They become directly hash/HMAC-authenticated and owner-queryable. The allow-list, omission rules, migration version, and privacy bounds must be explicit.

**Option V2 — retained canonical metadata envelope plus commitment.** Keep the lean draft but persist a bounded, content-minimized canonical envelope alongside the receipt, bind it by the existing purpose-separated commitment, and verify it before projection/export. This avoids arbitrary payload disclosure but adds envelope lifecycle, export/import, and retention ownership.

**Option V3 — verified links to independently signed domain receipts.** Where a provider/action/consent artifact already signs versions, store an authenticated receipt reference and project only after verifying that artifact. This avoids duplication, but it satisfies historical audit display only if linked artifacts are retained as long as the audit receipt. Events without such artifacts still need an envelope or honest omission.

**Option V4 — defer versions from Audit UI.** Keep commitments only and label any domain/current-state version display as linked/current rather than historical signed audit evidence. This is honest about current source but does not satisfy the accepted Phase 1 Audit-screen requirement until one of V1-V3 is completed.

Fixed projection constants should not be treated as a fifth evidence option: they can be defaults or compatibility labels, not proof of the version effective at event time.

## Scope qualifications

- This is not a redesign of owner search, search status, or the broader remaining-three-read inventory.
- It does not infer dynamic source availability from an owner capability flag. The existing capability flag denotes a registered route, not proof that a backing source is currently available; no capability-policy change is proposed here.
- No production insertion of a household row was found in the bounded searched source, but manual/external provisioning was not executed or inspected.
- No policy choice is made. The decisive engineering fact is only that current source does not establish durable one-household audit lineage and does not uniformly retain owner-readable signed version facts.
