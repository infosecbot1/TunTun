# Owner budget/provider projections — next design inputs

Date: 2026-09-21. Source-only follow-through while canonical accounting is being
integrated. Not an implemented endpoint, a final approved design, or a new live
authority. Do not repeat the completed readiness audits; use these concrete
reconciliation inputs to finish the two actual owner readers and corresponding UI.

## Verified current gap

`bootstrap/owner_read_views.py:96–114` still binds eleven sources to explicit
unavailability, including provider_list_reader and budget_reader. Real review,
catalog, activation and accounting authorities exist but must be composed with
the current owner's authenticated read transaction, not replaced with fixtures.

The current owner_admin_dtos contract cannot truthfully represent all source
states: accepted-only stored reviews cannot prove rejection; malformed evidence
cannot supply complete hashes/timestamps; OpenAI defaults have no enabled toggle;
three configured price routes have distinct source digests; an aggregate budget
mutation timestamp does not exist. Historical UsageView is not a live commitment
source. Monthly accounting now provides the required production formula, pending
its final integration gate.

## Recommended direction from bounded parallel design review

1. Reconcile the read contract and shared assessment together with both actual
   readers, generated schemas/client validation and English/Hindi UI. A standalone
   assessment with no production consumer is not the final outcome.
2. Add explicit invalid and unavailable evidence states. Missing means absent,
   stale means otherwise valid but expired, drifted requires a verified mismatch.
   Rejected must not be emitted from an accepted-only record. Current requires
   structural/temporal/route validation and freshly observed runtime identity.
   Invalid evidence fields are omitted; metadata for unavailable identity may be
   exposed only after the complete stored record is structurally validated.
3. Reuse the existing real runtime identity reader, offloaded outside the SQL
   lock, with an explicit observation timestamp. It reads the fixed receipt,
   Keychain anchor and registration on each call; it has no current cache. Pass
   a validated immutable observation into same-UoW review assessment. Effect-time
   enforcement stays unchanged. Offline tests inject a synthetic reader; no live
   Keychain access is authorized for this development session.
4. Pricing metadata belongs to each exact configured route, with separate FX
   evidence. A provider-level source digest may be populated only if all included
   route records actually share it. Do not manufacture an aggregate source hash.
   Future-effective, ambiguous and missing schedules need distinct truthful
   assessment; none proves source drift without independent comparison evidence.
5. Separate configuration from activation and health. OpenAI is configured but
   has no administrative toggle; do not invent one. Qwen's actual enabled flag
   is configuration only. Assess existing activation evidence without introducing
   a new activation ceremony or asserting that pricing/review imply health.
6. Keep observation and mutation time separate. Budget generated_at already
   exists; provider observation time can be additive. Make aggregate updated_at
   nullable unless an authoritative mutation timestamp is identified. Preserve
   real review/freeze/ledger timestamps with their actual meanings.
7. Budget needs complete-vs-unknown accounting status, freeze presence and bounded
   reasons. Never convert unknown/incomplete totals to zero. Known accounting
   facts are not final provider invoices. Freeze/unknown/gate failure must not
   be represented as healthy budget even if recorded charges are zero.
8. Require exact current owner/household context, authorize and read SQL-backed
   evidence in the caller's UoW, rollback, and revalidate the owner before returning.
   Current budget enforcement is database-wide. Do not silently add household
   filtering that would make the console disagree with enforcement.

## Root constraints for the concrete spec

- Preserve the frozen route matrix and optional-route absence invariants unless
  source-backed existing composition explicitly supplies those routes. Expanding
  public search/Qwen route representation is not automatically necessary to finish
  the existing three speech/reasoning routes, and never enables execution.
- Define aggregate precedence, currentness sampling and malformed-source handling
  precisely, not merely add enum labels. Budget/provider views must share those
  decisions and allow one unavailable card without hiding an independently valid
  card.
- Verify installed-household ownership using actual configuration and canonical
  stored facts. A mere constructor household UUID does not prove all rows belong
  to it. Establish the single-household invariant or fail closed; do not invent
  support for mixed-household global accounting.
- Distinguish recorded commitments from billing completeness when an unknown
  overage freeze exists. The new internal snapshot intentionally does not parse
  or validate the freeze payload; a public projection cannot promote that payload
  into verified metadata without its own validation.
- These nullable/unknown/read-only projection and dependency changes fit the
  preapproved small-change scope. New provider enable controls, activation,
  inferred health, multi-household policy or guardian authority would not.

## Primary source map

- `api/owner_admin_dtos.py:117–129,277–506`: current states, gate validators,
  per-provider pricing fields, enabled semantics and budget timestamp requirement.
- `services/providers/defaults.py:37–68`: required OpenAI defaults with no toggle,
  optional Qwen flag and runtime-model configuration.
- `services/providers/review.py:470–519`: caller-UoW review lookup, current runtime
  identity verification, collapsed enforcement denials.
- `adapters/openai/runtime_identity.py:146–195`: fresh fixed-path receipt/Keychain
  verification and immutable identity return without retained expiry/generation.
- `services/budget/catalog.py:316–358`: route-specific current pricing/FX selection.
- `services/budget/guard.py`: canonical accounting and freeze creation/enforcement.
- `adapters/sqlcipher/owner_consent_views.py`: existing rollback-only authenticated
  read and post-await currentness pattern to follow, without changing its source.

No implementation plan or new reader source is created by this design-input memo.
Next: main completes the precise public projection spec, checks it against the
normative UI/contracts, then writes and executes the cohesive reader/client/UI plan.
