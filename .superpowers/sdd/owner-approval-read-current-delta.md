# Owner approval-list: current delta and next decision

2026-09-21. Read-only source assessment; no tests or production changes.

## Decision

**Do not implement a child-only or pending-only GET and call the approval list
complete.** Existing contracts authorize a complete audience-safe approval list,
but the current sources do not yet define one unified approval lifecycle across
memory decisions, prepared actions and enrollment workflows. The next action is
a bounded approval-read design/source task resolving the three points below,
followed by the complete list adapter—not another general source inventory.

Most missing work is ordinary delegated implementation, NOT a major-policy
approval gate. A new constructor input, closed category/summary mapping, opaque
codec, keyset order, transaction helper or strict DTO reconstruction does not
require user approval. The old blanket “no handle/no risk policy” assessment is
partly obsolete. The unresolved matters are exactly what event the list calls an
approval, which workflow instances it includes/deduplicates, and how required
impact classifications are grounded. Broadening private-body visibility or
changing retention is neither necessary nor authorized for this GET.

All source paths below are relative to this authoritative worktree.

## Concrete source delta

| Source | Usable facts and limit |
| --- | --- |
| `api/owner_admin_dtos.py:110,137,203–257` | Five kinds, four states, risk/state/kind filters, bounded page. Summary requires risk, sensitivity, storage/count impact, consent health and step-up. Pending/expired require expiry and null reviewed_at; approved/rejected require reviewed_at strictly before expiry. No unknown storage/count/risk/sensitivity value. |
| `api/routes/owner_reads.py:334–349`; `api/owner_reads.py:503–548`; `bootstrap/owner_read_views.py:174` | Real authenticated route, exact top-level/item types and post-await session revalidation exist; source remains unavailable. Adding the missing adapter is ordinary integration. Strict nested reconstruction can be strengthened locally without changing the public schema. |
| `services/policy/action_registry.py:26–35,62–128,170`; `config/policies/default.yaml:15–50` | Actual closed action registry supplies risk, assurance, policy version and mutation/preemptive/read-only partition. Memory approval is medium/PIN by default; `services/actions/assurance.py:17–34` raises actual child decisions to passkey. Do not label every memory approval passkey-only or infer historical risk from a different policy version. |
| `migrations/versions/0005_memory.py:106–184`; `adapters/sqlcipher/local_memory.py:347–361,758–784` | Household/subject/version, operation, kind, sensitivity, status, creation/expiry and actual decision time exist independently of claim/reason/content. Memory statuses already match the four public states. Expired storage rows can have decided_at, but DTO correctly needs reviewed_at=None: expiry processing is not a human review. |
| `services/actions/proposals.py:139–224,360–386,408–449`; `adapters/sqlcipher/action_repositories.py:355–425` | Persisted action identity/scope, origin, required assurance, policy version, pending/executed/expired and execution receipt exist. Authenticated reload verifies encrypted draft/index/provenance consistency. It opens the draft: it is NOT a safe blanket metadata reader for other people's embedded memory claims. |
| `services/auth/persistence.py:12,27–47`; `migrations/versions/0008_prepared_mutations.py:18–113` | Prepared rows have open/external_pending/executed/expired, session, proposal, grant/receipt, creation/expiry/execution time. They are ceremony records, not an independent second approval for the same proposal. |
| `migrations/versions/0004_authentication.py:105–144` | Grants retain household/subject, authenticated exact binding, assurance and issued/consumed/expiry times. These are possible authorization evidence; execution time alone must not be relabeled as decision time. |
| `migrations/versions/0002_profiles_consent_enrollment.py:224–246`; `services/identity/enrollment.py:183–245` | Enrollment has requested/capturing/calibrating/approved/cancelled/expired, times and exact consent linkage. Workflow completion verifies template/consent; its “approved” is not automatically the same event as approval of the initiating identity.enroll action. |
| `adapters/sqlcipher/memory_approval_locators.py:68–123,206–288`; `bootstrap/owner_mutations.py:157–170,207` | A real opaque appr_ locator now exists. Issuance writes/deletes/commits and loads an exact pending child proposal only after current owner-as-guardian/consent/frozen-authority checks. It is not a general list-ID codec, not adult/historical discovery, and must not be invoked inside GET. |

## Three decisions to settle in the next design

1. **Unit of listing and terminal states.** Proposed complete inventory: underlying
   memory proposals plus approval-bearing action proposals, with prepared rows,
   grants and receipts joined as evidence, never separately counted. Enrollment
   sessions need an explicit decision: are they separate request/workflow items,
   or evidence attached to identity.enroll approval items? The accepted anchor
   promises “enrollment requests” (`2026-08-27-tuntun-phase1-anchor-design.md:479`),
   while UI approval copy promises requested action/resource/creation/expiry
   (`2026-08-27-tuntun-six-phase-ui-ux-design.md:241–252`). Neither says that
   cancelled enrollment equals rejected approval, or executed action equals
   reviewed approval. For actions, recommend actual exact-bound grant issuance
   as decision evidence, separate from execution outcome, but this is a proposed
   lifecycle interpretation to approve in the design, not an established mapper.
   A pending action may already have an issued grant, so raw action.status alone
   cannot decide the displayed state. Rejected rows require real rejection
   evidence; absence of such a writer is not permission to fabricate rejection.

2. **Required safe impact classification.** Define one closed registry of
   *intended structural consequence*, not measured disk use: no content-size
   inference, no bytes parsed from ciphertext and no hidden claims used as a
   count predicate. Single-record create/replace/delete can use safe operation
   metadata; profile/bulk/backup effects need their authenticated scope/count
   evidence. Thresholds and exact action-to-band mappings are delegated small
   design choices once this meaning is written down. They are currently absent.
   Do not copy memory-reader “unavailable” into this DTO: its enums cannot express
   that (`owner_admin_dtos.py:78–79` versus `owner_memory_views.py:517–523`).
   Missing facts need a bounded producer/read-model addition, not false “none”
   or universal “low”. A complete map must cover every included action, not just
   the convenient child preference case.

3. **General list handle versus actionable locator.** Use a purpose-separated,
   authenticated, stateless appr_ list locator bound to household, owner/session
   authority, source namespace, ID/version and expiry, within the existing
   128-character contract. This is delegated codec work. Existing child decision
   consumers resolve a persisted random-locator digest; a new list token will NOT
   automatically work there. Design an explicit compatible resolver/admission
   extension before advertising approve/edit/reject from these IDs. A list ID
   never grants body access or action authority. Owner-other-adult and
   owner-non-guardian rows must remain administrative-only even if visible in
   the list. Changing that is a genuine major disclosure decision, not needed
   for the approved metadata list.

## Complete implementation shape after that design

- Add `api/owner_approval_projection.py`: exhaustive source/action→kind, safe
  server-generated summary, risk/assurance, sensitivity-band and structural
  impact registries. Memory opaque summaries contain no title, reason, audience,
  source wording, commitment or claim. Known policy registry risk/assurance is
  evidence, not a request to invent another authorization engine. Preserve the
  child-specific passkey floor. Consent health uses verified current assessments;
  true assessment unavailability may use the existing unavailable health enum.
- Add `adapters/sqlcipher/owner_approval_snapshots.py` and
  `owner_approval_views.py`: exact current owner in the same rollback-only UoW,
  configured household predicates before any sensitive load, body-free metadata
  admission, complete source union/dedup, strict lifecycle validation. Do not use
  SELECT * or call authenticated action-draft reload before visibility admission.
  Add a minimal signed/admin-metadata source projection at existing writers only
  for required facts that cannot be safely verified from current scalar columns;
  never backfill invented historical facts.
- Add `adapters/sqlcipher/owner_approval_tokens.py`: filter/session-bound cursor,
  namespace/version-bound opaque locator. Order by `(created_at, namespace, id)`;
  scan bounded batches until limit+1 eligible matches or actual exhaustion.
  Filter by projected safe state/kind/risk, never hidden content. Do not drop a
  supported kind/state or emit a successful partial page when a required source
  fails. Recheck selected membership, owner/guardian/consent versions and earliest
  expiry after awaits before publication, following accepted owner-read patterns.
- Wire exact existing auth/factory/clock/registry/metadata sources through
  `bootstrap/owner_read_views.py` and its real callers. Keep public DTOs and route.
  Do not introduce another owner authority or mutation approval service.
- Tests: new `tests/unit/api/test_owner_approval_projection.py`,
  `tests/unit/api/test_owner_approval_tokens.py`,
  `tests/integration/storage/test_owner_approval_views.py`, and
  `tests/integration/test_owner_approval_http.py`; update existing builder/route
  composition tests. Cover all five kinds/four states with real persisted writer
  evidence where supported, pending→expiry equality, grant-vs-execution,
  enrollment dedup, memory ceremony dedup, cross-household/session/token denial,
  owner-other-adult/non-guardian zero body SELECT/decode, denied-row pagination,
  filter tampering, corrupt metadata, and owner/consent/guardian/expiry races.

## Boundaries that must not be silently changed

The approved visibility matrix already settles the core disclosure rule: owner
administration is not claim/body permission (anchor:390–391; UI design:265–279).
This list may show the full permitted administrative lifecycle metadata without
opening bodies; that is not a child-only placeholder. Conversely, no ordinary
list can reveal old guardian-generation claims as a reapproval convenience.

Approval validity is not retention. Current memory draft expiry remains the
actual validity deadline; approved child capture design explicitly forbids
reinterpreting it as 30 days (`2026-09-20-child-memory-proposal-authority-design.md:101`).
The anchor's separate 30-day pending retention/rejected-content destruction rule
(:429) remains separate work. GET must neither extend validity nor resurrect
purged data. Reporting actual retained terminal metadata does not promise a new
permanent approval-history store. A requirement for complete historical retention
would expand scope and needs an explicit retention design.

**Bottom line:** authorize the focused lifecycle/impact/locator design above.
No broad new permission policy is required for a complete safe metadata list, but
the proposed cross-workflow lifecycle interpretation must be settled before code
can truthfully bind the endpoint. Existing unavailable behavior should remain
only until that complete source-backed increment—not be perpetuated merely
because internal mappings are new. No code implementation is claimed here.
