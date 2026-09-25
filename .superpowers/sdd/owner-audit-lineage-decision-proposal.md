# Owner audit lineage decision proposal

**Status:** unapproved decision proposal; not an implementation plan or authority to change schema/source.  
**Basis:** accepted Phase 1 household-Mac architecture plus `.superpowers/sdd/owner-audit-lineage-reconciliation.md`.

## Decision sought

Choose a durable household-lineage model and a signed, content-minimal version-metadata model for the Phase 1 audit ledger. The choice must cover clean install, every whole-database replacement path, retained/exported audit evidence, and existing unbound ledgers without claiming that present owner state proves historical ownership.

## Faithful approaches

### A. One-household store identity plus direct AuditDraft V2 metadata — recommended

Treat one Phase 1 installed database as belonging to exactly one household. Give the store a random immutable `ledger_id`, bind it to the sole household through an encrypted singleton store-identity record, and place an audit-only household pseudonym plus `ledger_id` directly in every new canonical audit draft. A brand-new store starts with a real ordinal-1 genesis. An upgraded store with a preserved V1 prefix instead starts its first authenticated household epoch with a later transition anchor; that anchor is not relabeled as genesis. A closed, minimal `version_facts` envelope is also part of each V2 event draft, so the existing public hash and HMAC directly authenticate it.

This is the smallest complete fit for the accepted “household Mac” architecture. It preserves one global chain and avoids per-household query/segment machinery. It is more than a current-owner guard: the identity is provisioned, carried by archives, and verified before every database replacement.

Trade-off: it deliberately makes “one household per installed database” a schema/product rule and introduces stable local audit identifiers. Existing receipts cannot be retroactively assigned to that household.

### B. One-household store identity plus a retained committed metadata sidecar

Use the same singleton store/genesis/replacement rules as A, but keep `AuditDraft` narrow and store a bounded canonical version envelope beside each receipt. The draft carries a purpose-separated commitment to that envelope; readers and exporters must retrieve and verify the sidecar before showing versions.

This can be complete and limits changes to the draft shape, but it creates a second retention and integrity object. A missing sidecar makes the versions unverifiable even when the audit chain remains healthy, so backup, export, deletion, segment verification, and migration must preserve two coupled artifacts. It is smaller syntactically but larger operationally than A.

### C. Multi-household tagged global ledger plus direct V2 metadata

Permit multiple households in one database. Every receipt carries an authenticated household pseudonym, household-scoped genesis/epoch information, and direct version facts while participating in the global chain. Restore/import validates an authenticated set of household lineages, and reads scope by household.

This supports future multi-household storage but expands Phase 1 chain, query, restore, export, and legacy semantics. It also increases cross-household correlation risk. No accepted Phase 1 requirement currently justifies that complexity.

Physically separate per-household databases/ledgers would be stronger isolation still, but it is a larger deployment and lifecycle redesign, not the smallest Phase 1 completion.

## Recommendation

Approve **Approach A** as one coherent target, subject to the three independent owner decisions called out below.

### 1. Store and genesis identity

- One installed Phase 1 database has exactly one household and one immutable random `ledger_id`.
- The encrypted store-identity record binds `ledger_id` to the raw household UUID. Audit receipts and exports use a stable audit-only household pseudonym derived for this purpose, not the raw UUID.
- Clean install creates the household and singleton store identity together, then appends a real ordinal-1 genesis receipt before readiness. Genesis contains no username, path, label, prompt, transcript, memory body, or credential. It binds `ledger_id`, household pseudonym, application version, database schema version, audit-draft schema version, and audit-key ID.
- An existing byte-preserved V1 chain keeps its original ordinal-1 receipt. After separately approved owner adoption, its first household-authenticated V2 epoch anchor binds the same genesis facts plus the terminal V1 public hash and starts V2 lineage at its actual later ordinal. It is called an **epoch-transition anchor**, never a genesis receipt.
- Every new V2 receipt contains the same `ledger_id` and household pseudonym in its canonical signed body. Append fails closed if draft identity and store identity differ.
- Exactly one global chain remains. The genesis plus per-receipt identity makes chain membership explicit without adding per-household ordinals or segments.
- Archive validation accepts exactly two bound shapes: (a) a new-store chain whose ordinal-1 genesis binds the archive identity, or (b) a byte-valid V1 prefix followed by a valid epoch-transition anchor and V2 suffix. Shape (b) authenticates only the V2 epoch to the household; its V1 prefix remains visibly unbound.

### 2. Replacement-boundary semantics

One shared lineage check must run before publication at every whole-database boundary, not only in the owner reader:

- **Normal managed restore:** the authenticated encrypted manifest carries `ledger_id`, household pseudonym, the accepted genesis or epoch-anchor hash, the archive's own terminal audit hash, and audit schema/version inventory. Stable store identity and anchor must exactly match the installed identity. The archive's terminal hash is verified against the archive's own complete chain; it is **not** required to equal a newer live tip, because a valid older backup necessarily ends earlier. A different, missing, or unbound lineage is rejected before database replacement even when the current passkey action is valid.
- **Upgrade migration and rollback/storage restore:** the pre-upgrade backup must match the current stable store identity and accepted genesis/epoch anchor; migration preserves them. Rollback verifies the backup's internally consistent historical tip and the same stable identity before replacement, not equality with the post-migration live tip.
- **Fresh-Mac recovery:** the target must be empty. It first verifies archive integrity, one of the two accepted bound chain shapes, the archive's own complete chain/segments and terminal hash, and restored owner factor. Only then does it atomically adopt the archive's store identity with the restored database and required keys. There is no pre-existing household identity or live tip to match.
- **Future whole-database import/replacement:** it uses the same rule as normal restore when an identity exists and the same rule as fresh-Mac adoption only in an explicitly empty installation ceremony. No generic importer may bypass the shared check.

Authorization and lineage remain separate: a valid current passkey says who may request a normal restore; it does not make a foreign archive local. A verified restored factor authorizes fresh-Mac adoption only after the archive proves its own lineage.

### 3. Signed content-minimal version facts

The canonical V2 event draft contains one closed envelope with only the accepted owner-facing version categories and explicit applicability. It does not store arbitrary maps or free text.

- `policy_version`: required when a policy, consent, authorization, step-up, approval, or governed mutation determined the outcome; explicitly `not_applicable` for mechanical/integrity events.
- `prompt_version`: required only when a versioned prompt influenced generation, evaluation, or routing recorded by the event; explicitly `not_applicable` otherwise.
- `model_version`: required when model inference, evaluation, biometric matching/template production, or model-governed routing influenced the event; explicitly `not_applicable` otherwise.

For new V2 events, each of these three slots is either a bounded authoritative value or the signed state `not_applicable`. An applicable fact may not be silently null, synthesized from current state, or replaced by `unknown`: append fails closed until the authoritative producer supplies it. Legacy absence is represented only by the separate legacy status below.

Application version, database schema version, and audit-draft schema version are mandatory on new-store genesis and legacy epoch-transition anchors because the accepted Phase 1 foundation explicitly requires schema/application version in initialization evidence. They are not repeated as new mandatory producer inputs on every ordinary event. Config version and event-payload schema version are outside the smallest accepted policy/prompt/model requirement and are therefore not added as mandatory fields by this proposal; a future request to sign/expose them would be a separate scope decision.

Values are bounded canonical registry identifiers or digests, never prompt text, model output, transcript, memory content, credentials, paths, or user labels. Exact provider/model identifiers are visible only where the accepted owner Audit view requires them; they remain inside encrypted local storage and authenticated encrypted owner audit exports. Health, metrics, logs, public lifecycle receipts, and unauthenticated surfaces receive no such labels.

The owner view must distinguish “signed event fact” from “current/linked state.” Fixed projection constants are not historical evidence and must not be shown as if signed by the event.

### 4. Lifetime, export, and verification

- Lineage and version facts are part of the canonical V2 receipt body and live exactly as long as that receipt/segment. Deleting or expiring the source domain row does not erase them.
- Ordinary owner audit export carries the bounded canonical receipts/version facts, lineage/epoch markers, public hashes, HMAC key IDs/MACs, segment metadata, and a content-minimized verification result. It carries **no audit HMAC key, database key, record-encryption root, recovery key, archive data key, or other secret**. Reopening it on the owning installation may use that installation's Keychain keys; the export itself does not transfer key custody.
- Only the separately authorized encrypted `TTBK1` portable backup/recovery container carries still-required audit HMAC key versions, inside its encrypted recovery-key bundle together with the database/record/archive material already accepted for fresh-Mac recovery. That authority does not extend to ordinary audit JSON export.
- Exported metadata is the same bounded signed envelope; export does not enrich it from current state or resurrect deleted source bodies. Verification/import distinguishes a key-free audit artifact from an encrypted managed recovery archive rather than treating them as interchangeable.
- Key retirement remains constrained by the last retained segment/archive that needs the key.

### 5. Backward verification and legacy/unbound behavior

- Existing V1 receipt bytes are never rewritten, re-signed, or backfilled from the current owner/household. Their original chain remains verifiable under the V1 rules and is labeled `lineage_status=unbound_legacy`.
- On an existing live installation, adoption requires an explicit local, action-bound owner ceremony selecting the exact household. It creates the singleton store identity and appends the V2 epoch-transition anchor described above. Only receipts from that anchor onward are household-bound. Zero or multiple eligible households fail closed.
- A V1 prefix remains visibly unbound forever; the transition proves continuity to the V2 epoch, not historical household ownership.
- **Normal restore:** an unbound legacy archive is rejected; it cannot replace an already bound installation.
- **Fresh Mac:** an unbound legacy archive may be decrypted and verified only in quarantine. Production activation requires the same explicit legacy-adoption ceremony after restored-owner verification and after proving exactly one eligible household. If that ceremony is unavailable or fails, no database/key publication occurs.
- Legacy exports retain the original V1 bytes and mark the unbound range. They must not synthesize household or version facts.

This supplies a migration path without treating current household state as historical proof. If the owner rejects the attended legacy-adoption ceremony, the faithful alternative is stricter: unbound archives remain verification/export-only and cannot activate.

## Independent approvals required

The recommendation contains **three genuinely independent major decisions** and should not be disguised as one small implementation choice:

1. **Cardinality and identifier approval:** one household per Phase 1 database; immutable ledger identity; audit-only stable household pseudonym rather than raw household UUID in receipts.
2. **Legacy recovery approval:** a new attended adoption ceremony for existing/unbound stores and fresh-Mac legacy archives, with the V1 prefix permanently labeled unbound; normal restore rejects unbound archives. This is a separate user-facing recovery workflow decision, not implied by approval of the new-store schema.
3. **Metadata privacy/retention approval:** exact applicable policy/prompt/model identifiers are stored in the signed encrypted audit body and retained/exported for the receipt lifetime, subject to the closed disclosure rules above. Ordinary audit export remains key-free; only the already-authorized encrypted recovery archive carries audit keys.

They may be approved together as a coherent package, but rejection or modification of any one changes the design boundary. Until those approvals exist, this proposal grants no authority to migrate schema, change restore behavior, expose version labels, or adopt legacy archives.

## Acceptance-level completeness test

The recommendation is complete only if evidence demonstrates all of the following together: clean install creates exactly one store identity and real ordinal-1 genesis; an upgraded V1 store uses a later epoch-transition anchor without relabeling its prefix; every new receipt carries matching lineage and applicable signed policy/prompt/model states; V1 verification remains byte-for-byte valid and visibly unbound; normal restore compares stable identity/anchor while verifying the archive's own tip and rejects foreign/unbound lineage; fresh-Mac recovery adopts only a verified bound archive or completes the separately approved legacy ceremony; upgrade rollback and every future replacement path use the same validator; key-free audit export and encrypted recovery archives preserve their distinct custody rules; and no raw content or synthesized current-state version is presented as historical audit evidence.
