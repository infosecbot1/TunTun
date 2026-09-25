# Metadata transaction-order singleton: applied review

**Spec: ACCEPT. Quality: ACCEPT. Source preservation: exact.** No actionable applied-source defect found. This review covers the singleton migration, not completion of the running regression selection.

## Independent complete-file comparison

Read the full final diff, ROOT plan, complete proposal, saved beforeimage and current module. Baseline `/private/tmp/tuntun-metadata-order.AxWiNe/test_owner_metadata_views.before.py` is `83e113b74c2001df4786e2a649922015143c538a8cca9f0b4c8746ab4373721e`, 49,847 characters. Proposal is `2ab4b5d27ecd6fe985ca08ccf2fe02f0ef0c1cfdb91161ccfb96a4f957bb6c48`.

Using plain JavaScript strings, independently replaced only the original 1,453-character function span with the complete 1,851-character decorated proposal block while retaining the baseline prefix and inter-definition suffix. The resulting **entire file exactly equals** current source, 50,245 characters, SHA-256 `eb0dd82349d06e5e0b2c5d39b94f66829600e78c175fcc6d2b242e113e897da0`. Prefix and suffix also compare exactly. The formatter's one additional blank line restores the original separator; it introduces no code or neighboring change. No import, shared helper/fixture, production source or other test body differs.

Read ROOT's preservation checker as text. It compares every non-target top-level AST node, verifies the exact new decorator/fixture/engine/reader/canonical-worker transformations, then restores and compares the entire original behavioral function. Saved initial AST terminal `c8501f` reports 53 neighbors unchanged and full original-body restoration. ROOT additionally reports final AST `5083ad`; this reviewer does not independently execute that checker or treat the report as an agent-run test. Independent complete-file string equality above establishes the source boundary separately.

## Applied behavioral and ownership checks

All nested event callbacks, checked-clock methods and drifting-authority body remain original. The real authority is awaited with the original UoW/context/time before only the returned session version is changed to 2. Actual reader authorization still enters its UoW before checking the clock and rejects the unequal authority context before profile selection.

The sole exercise registers listeners on the already-owned engine, clears SQL statements immediately before the read, requires exact `owner_read_authority_mismatch`, removes both listeners in the original `finally`, and retains exactly one rollback/no metadata SQL. It inserts no measured setup query or compensating transaction. The canonical wrapper tracks this one exercise after accepted fixture setup, returns no native/Row object, and leaves native shutdown exclusively to existing custody.

The existing accepted fixture supplies the actual production owner authority and explicit synthetic persisted reader session; no stubbed authority, WebAuthn issuance or family qualification is claimed. Loading the same real metadata reader through the existing module import compensates only for the accepted view lacking `.reader`. No new clock, engine, factory, seed helper or fallback is introduced.

## Execution evidence boundary

Read saved focus command and actual terminal `10010e`, exit 0: **one passed, two known warnings, 2.19 seconds**. Its command selects only the original singleton under the existing supervisor and distinct `/focus` basetemp. This is preliminary real accepted-fixture evidence for the preserved oracle, not an extra disjoint case to add to a later batch.

The saved initial statics include Ruff `79d640` exit 0, format `d42337` exit 1 for only the missing separator blank line, and AST `c8501f` exit 0. That format diagnostic is retained, not relabeled as an original behavioral failure. Final static/regression artifacts must be audited separately when saved.

At the requested review boundary, ROOT's eleven-selector / 21-case regression run is still pending terminal evidence; no final result is inferred. No full-builder expression is removed by this fixture-consumer migration. Search, Gate B, home and full Phase 1 remain outside scope.

Reviewer performed only read-only shell/source/artifact inspection, plain JavaScript source comparisons, hashing and this Markdown write. No Python/import/test/static/native execution, source edit, Git/network activity or cleanup was performed.
