# Next two snapshots — same-factory source design

**Feasible as one ordinary custody batch: 2 definitions / 2 original cases.** No new factory, engine, native custody capability, registry phase, production change or engine proxy is needed. This is source-only design, not implementation or execution approval.

## 1. Other-household isolation

Selected original: `test_other_household_candidates_are_not_included`.

Read the complete original `_seed_owner_authority` at external_execution L455. It allocates **four UUIDs**, in order household, subject, device, session; commits **five INSERTs**, in order household, device, session, subject, current-owner-authority; returns household/subject/session. This is materially more than adding a foreign action row.

A narrow accepted-only seed helper, or test-local seed callback, can copy this **exact fixture SQL body** into one `_canonical_sql(production.factory, seed, commit=True)` operation. Allocate the four UUIDs on the canonical async worker and capture them in the synchronous callback; return None from that callback and return the three IDs from the async helper. Preserve:

- Household opaque label, Asia/Singapore timezone.
- Reachy device kind, exact fixture fingerprint construction, signing bytes/id and last_sequence.
- Active session and exact speaker-subject relation.
- Original owner profile class, opaque profile label, empty consent list, active/version flags and generation **7**.
- Genuine per-household current-owner row at generation **7**; do not omit this fifth INSERT or synthesize an authenticated grant.
- Original statement order, including session before subject, in the same committed transaction. The existing accepted primary seed already uses this identical order under the current schema; no FK relaxation or reordering is needed.

Use the accepted composed graph's `production.initial_time` consistently for all seed timestamps, the same explicit fixed-epoch adaptation already applied to its primary seed. Original helper uses external `_NOW` because its original graph used that clock. Do not introduce the old Sep4 epoch into the accepted Sep5 graph, change/rewind the clock, or copy constructors from the legacy helper. This timestamp choice should be explicit in the exact proposal.

After staging the own action, commit/release the second seed, then preserve the exact original `SimpleNamespace(**vars(production))` copy and overwrite only household/actor/session IDs. Both namespaces must retain the same actual factory, runtime, identity, clock and keys. Stage the foreign action through unchanged accepted real attachment/public stage; read only the own household through unchanged accepted snapshot reader. Preserve both original assertions: own action ID is the exact sole source action set, and foreign action ID is absent from verified requests. The foreign action must actually be staged successfully; a scope/provenance denial cannot stand in for isolation.

The inspected real local source receipt issuer binds the supplied exact ProposalContext into genuine audit evidence. Installation mutation scope's factory check is object identity, not a newly invented per-household factory. This test only stages pending timer requests; it does not invoke a family/enrollment lease or prove two installed household owners are administratively authorized.

**Do not call `_seed_owner_authority` through a fake engine adapter**, rerun `_accepted_action_memory_production` after registrations close, allocate a second graph, or change the shared original seed helper.

## 2. Outer-version schema rejection and byte restoration

Selected original: `test_outer_version_two_is_rejected_by_real_schema_not_simulated`.

Use existing accepted composition, stage and successful initial full read. Obtain the original complete `_source_request_bytes` using a normal owned read callback via default `_canonical_sql` (commit=False). The existing helper already fully materializes nested tuples; reuse it unchanged, preserving both original SELECT * queries and row order. This returns detached source/evidence scalar tuples, not Row/Result objects.

Keep the failed-write interval explicitly inside `owner_original(production.factory)`, with the original `try/finally: await uow.rollback()`. Inside it keep the complete original synchronous `violate(tx)` body:

1. Read original payload/key/mac into a local Row.
2. DELETE exactly that request evidence.
3. INSERT exactly the same payload/key/mac with original literal request_version **2**.
4. Preserve `pytest.raises(IntegrityError)` around the actual `await uow.run_sync(violate)`.

The local Row stays wholly within that callback. Do not replace the failed interval with `_canonical_sql(commit=True)`, precheck the version, catch a different error or rollback only the INSERT; the real DELETE must be undone with the failed write. After finally rollback and actual owned exit, prove the original's rolled-back outcome/terminal release. Then obtain a second detached full-byte snapshot through another default owned read callback and preserve exact equality to the first. Retain the final successful real full read.

This is a real CHECK/schema rejection, not a FK-disable window. Keep FK/check enforcement and immutability rules untouched; no observer or supporting enrollment/provider rows are involved.

## Shared execution and limits

One tracked canonical exercise per original test, one accepted full-True graph, sequential owned seed/read/write windows, worker settlement then explicit end observation. Existing wrappers remain unchanged. No native lifetime held across unrelated tasks, no new callback capability, no fixture finalizer changes. Both tests are originally unparameterized.

Exact proposal should expose the complete copied foreign seed and failed-write body for comparison. ROOT's later static checks and genuine two-case run remain necessary; source feasibility does not prove runtime success.

Pins at inspection:
- Snapshot (opening cases applied): `c6bd6da06cd46ba55f0b34bf0be2ceabb3224419bf1b742e28400fb0c022a493`; concurrent ordinary-nine edits may advance this pin while these two bodies remain unchanged.
- Original external seed/clock: `23995b0a93da9416f1fbf1940d3c3d6282cf1a203eda529f1e93562bb1a8a73e`.
- Accepted producer: `7b3bc4fa730e7f0313a2bb136205eafa464b3cb6a331bef3a8337064a3617b36`.
- Existing support/custody: `17f33038a19355005a14e558b9919acc3f9529a259861ff662f33c0466edeabc` / `329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97`.

