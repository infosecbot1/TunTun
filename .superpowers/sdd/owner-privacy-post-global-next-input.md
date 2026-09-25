# Next owner privacy read — current source delta, not implementation authority

LATEST: validation accepted;18plancheckboxes reversed exactly to the reviewed
plan hash, final10-path acceptedmanifest allOK. Both new design analyses are
main-read: owner-privacy-observation-design-options.md (including startup
clarification) and root owner-privacy-reader-design-options.md. Actual native
initialization can be prospectively timestamped; attaching an observer later
cannot reconstruct it. No startup major-approval blocker has been established.
Next formal design/plan must resolve bounded concurrency, seven-effect mapping
and real producer/owner finalization together; no next production edits yet.

## Next design workflow, after global source acceptance

Global transport/accounting Tasks1–6 are now source/offline accepted; see
global-privacy-root-final-v1.md and accepted-v2.sha256. Historical availability
and home qualification remain open. The current task is still missing owner
Privacy status, not another pass over the completed reconciliation code.

- [x] Explore exact existing source and normative effect/timeline contracts
  (root read DTO/builder/native supervisor/ACK/reader/finalizer/client/UI;
  effect-contract, live-provenance and observation-test maps main-read in full).
- [x] Decide whether any visual question actually benefits from a companion
  (none currently; no browser/listener authority inferred).
- [ ] Resolve missing requirements from existing contracts; ask only if a major
  design/authority choice remains. Do not repeat unanswered earlier consent or
  attended-hardware questions while independent source work remains possible.
- [ ] Compare2–3 cohesive approaches and classify internal versus major changes.
- [ ] Present selected design within standing small-change authorization;
  request explicit approval only for major design changes.
- [ ] Write focused design document using apply_patch, without Git writes.
- [ ] Self-review requirements/provenance/timeline/household/race scope.
- [ ] Apply user review/approval boundary appropriately; then use writing-plans
  before any new implementation. No new reader source is authorized yet.

2026-09-21. Root read the existing owner-privacy-read-source-map.md and current
owner_read_views, operational PrivacyView/PrivacyEffectStatusView, supervisor,
finish registry and repository selectors while Task6 tests run. The earlier
general operational-read audit is historical: Reachy/access/offline readers are
already composed and accepted; do not redo them.

The current builder still supplies unavailable for exactly six ports: overview,
privacy, approval list, owner search, search status and audit. Global reconciliation
Tasks1–6 are accepted and do not implement this privacy reader.

The existing specific privacy source map remains substantively applicable:

- Public active/degraded DTO requires all seven effect records and truthful wall
  timestamps; a current native closed word or worker health is insufficient.
- Supervisor receipt has no wall-clock effect times/current-read lookup. Its
  last_closed_at/deadline are monotonic diagnostics, not public UTC history.
- Finish registry is receipt-keyed and evictable, not current generation history.
- Repository load/load_by_receipt can quarantine/commit; strict rollback-only GET
  needs a dedicated snapshot, not invocation of those mutation-capable helpers.
- Durable jobs retain generation but not process epoch/household lineage. New
  immutable scopes explicitly do not add missing durable provenance.
- Scope/global success is revocable current evidence, not a durable timestamped
  observation of all public privacy effects. Do not derive physical verification
  from accounting success or invent a transition time from GET clock.now().

The next cohesive design must supply actual observation/timeline ownership and
the exact seven-effect mapping, then the authenticated rollback-only reader,
post-auth terminal native revalidation, composition, client and UI. Existing
source-map questions about missing-runtime mapping, timestamp meaning, household
boundary and observation/currentness must be resolved explicitly from selected
program contracts before implementation. User permits small internal decisions,
not a silent major authority/schema/product change. This note chooses no new
policy and starts no source work; it preserves the real remaining requirement
instead of treating the completed global adapter work as a finished console.

## September21 source clarifications and current implementation

The complete seven-effect diagnostic registry is explicitly part of Phase1 U12.
Absence of later-phase callable capabilities does not remove their diagnostic
rows. The effect-contract map corrected its initial contradiction inference;
do not request major approval merely to retain the existing seven rows.
Exact absent-row labels/progress and startup/timestamp mapping remain to be
selected truthfully. No schema/authority change has been selected.

The authority can derive current generation job and receipt IDs. This resolves
the old claim that no selector exists, but only as a candidate locator: an
injected/reused epoch recreates IDs, persistence has no household lineage, and
repository load helpers still may commit quarantine. The current-process
observation alternative avoids borrowing historical rows; its complete producer
design and exact household/read binding are not yet accepted.

A separately testable required consumer correction is now accepted offline:
docs/superpowers/specs/2026-09-21-owner-privacy-evidence-validation-design.md and
its plan. Root reproduced existing acceptance of reversed/contradictory timeline
evidence. Backend and browser enforce already-selected contract invariants
without changing fields/states; root174backend/444admin and finalreview pass.
Read privacy-view-validation-checkpoint.md; do not redo it. This does not wire the still-unavailable
Privacy GET, invent runtime times, or reduce remaining full-view requirements.

Next producer inputs are owner-privacy-live-provenance-map.md and
owner-privacy-observation-test-map.md. Both were main-read completely. Include
native post-CAS faults, no-record startup, immediate and late validated ACKs,
exact global attempt scope, and terminal reader revalidation. Existing global
reconciliation tests are accepted regression protection, not timestamp evidence.

Root also rechecked bootstrap/owner_mutations.py: it composes profile/memory
mutation authority and current read bundles, but contains no privacy activation
projection. No PrivacyView construction exists under production api/bootstrap
beyond its model definition. Do not infer an installed activation/deactivation
workflow from the route's DTO registration or browser decoder alone; full Phase1
still needs real service composition and installed application acceptance.
