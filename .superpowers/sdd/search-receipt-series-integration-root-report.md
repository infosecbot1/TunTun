# Receipt-series integration — ROOT verification

Accepted bounded checkpoint, 2026-09-24. All runtime sessions are terminal.
This is test/fixture integration acceptance, not full Phase 1/home readiness or
production persisted-receipt authentication/completion acceptance.

## Fresh verification

| Gate | Terminal evidence | Result |
| --- | --- | --- |
| Required pre-entry custody RED |97e38d/session74816|1 failed,3.43s|
| Same child after sole final-read fix |9e18b8/session92072|1 passed,3.30s|
| Real first finish and authentic weak owner |685986/session87484|2 passed,3.15s|
| All six receipt callers/eight cases |d82f5b/session21301|8 passed,14.43s|
| Complete bridge transactions + receipt signing |b8cf2f/session67602|78 passed,33.85s|
| Complete prior nine modules, including extended fault parent |37135b/session72543|197 passed,134.77s|
| Complete shell/validation three + new shell parent |b56812/session62106|123 passed,107.67s|

The final three full selections are disjoint: **398 passing cases across15
complete modules**, no deselections. Focused cases are included, not added twice.
Each run has one existing dependency deprecation warning. All acceptance runs
exit0; only the deliberately required RED exits1.

The RED reaches actual committed receipt revision6 and genuine signing
_assert_bound, then fails BEFORE native entry with:
('receipt custody before entry','signed_verification',0,0).
ROOT then changes only the final-read factory expression. GREEN proves the exact
retained original enters, reads/rolls back/closes/unlocks, experiences the selected
native release sentinel, and remains held through actual DB-finalizer refusal
and exact normal child exit. No signature/setup failure substitutes for RED.

Final whole23 no-cache Ruff6dd562 and format-checkae46d6 PASS.
Source manifest5c07b0, mid-run829be1 and finalbcb2ea match all23 paths.
Independent plumbing review171519 and whole-eight review17c07c: SpecPASS and
QualityPASS, no actionable findings. ROOT read full new sources, changed helper
and caller bodies, all plumbing diffs, and complete independent reports.

## What is accepted

Eight paths integrate the qualified real series into all six receipt callers,
keeping actual manager/source/provider/tracker roots and a real weak finish owner.
The full17-stage passive entry audit confirms exact-once operation/setup custody
before native entry, real local route/store counts and both repository factories.
No nonexistent redaction write is invented. Later reads/probes have their own
explicit custody checks outside that audit.

Every receipt caller and all default-path modules above run with real SQL/native
originals. Source snapshots authenticate the twelve-field SUBJECT BINDING
sidecar in the worker and preserve complete receipt/current/index rows.
Probe-only cursor completion remains explicitly not durable SQL cleanup proof.
The intentional finish-failure/scope/generation cases all returned the actual
successful manager outcomes required by their existing mechanics assertions;
no negative containment conversion or suppression was needed.

Standalone capture/series helper is unchanged at a80e9f94...
No production source, installed state, credentials, native auth, robot, VPN,
network/dependencies, or Git state was changed. ROOT used isolated synthetic
databases, unique retained scratch roots, bytecode/cache-disabled pytest,
512MiB guard and180s process-group bounds. At most two full runs overlapped
with distinct roots. Latest disk9166f8:6330312KiB; no agent deletion.

## Artifacts and source authority

- search-receipt-current-checkpoint-source.sha256: current23-source checkpoint;
  supersedes older196/319 whole-file hashes changed by optional plumbing.
- search-receipt-series-integration-terminal.json: RED/GREEN, focused gates,
  full78 and scoped checks.
- search-receipt-prior-nine-terminal.json and search-receipt-shell-compat-terminal.json.
- search-receipt-checkpoint-checks.json: final23 lint/format.
- search-receipt-series-integration-review.patch: complete eight-path delta.
- search-receipt-series-integration-source.sha256 and red-source.sha256:
  finaleight+helper and stagedpreRED sources.
- receipt-series-integration-before/: exact seven existing beforeimages.
- search-receipt-series-plumbing-independent-review.md and
  search-receipt-series-integration-independent-review.md.

The full shared-shell repair was accepted separately before this integration;
search-shared-shell-fault-root-report.md remains historical evidence for that
increment. Its123 cases are freshly included here after prerequisite changes.

## Remaining work

Borrowed native-session support and the original five positive cleanup regressions,
other consumers not in these15 modules, answer-positive activation/real resource
cleanup, connected deletion7/8, major audit-lineage and persisted-receipt
authentication decisions, active-face protocol/native buffer choices, and broader
owner/UI/identity/recovery/installed/home/release gates remain. The current sidecar
audit is NOT proof that the production persisted search-receipt verifier has
complete cryptographic authentication or that real terminal SQL cleanup exists.

The borrowed-session implementer is source-only planning; no next Python changes
are released. A separate coverage inventory is identifying additional direct
consumers. Three explicit audit/recovery questions await answers; earlier generic
approval does not choose independent major designs. Goal remains active, no
dependable home-play ETA or full completion claim.
