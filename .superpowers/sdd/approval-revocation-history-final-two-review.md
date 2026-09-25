# Independent revocation-history final-two proposal review

Verdict: **SPEC ACCEPT; QUALITY ACCEPT. No blocking findings.** The proposal implements selected design route (a) using existing ownership and composition capabilities. It changes exactly the two remaining one-case definitions, adds one transaction-level data helper and removes their obsolete direct seed import. Acceptance is source-only and does not establish collection or native execution results.

Read the complete exact proposal, both preserved original definitions, the defining foreign-owner and peer-subject helpers, accepted composition, production handler construction, relevant result-boundary UUID handling and original custody implementation. Current source and `final-two-before.py` have identical hashes. The previously accepted ordinary four definitions/nine cases and pre-SQL validation definition are outside this proposal.

## SPEC

The local foreign-owner helper matches the original four fresh UUID allocations and five INSERT statements in order: household, device, session, subject and current-owner authority. All columns, SQL strings, argument order and fixed data match. `original_now` equals the original `_NOW` (`2026-09-04 21:30 UTC`), used through unchanged `utc_storage`; literal `7` equals original `_OWNER_GENERATION` at both authority sites. The three returned UUID values preserve original return order; the persisted device UUID is not returned. The new owned original commits before dependent foreign-household staging, preserving the original `engine.begin()` boundary.

The peer subject callback calls the unchanged `_insert_lifecycle_subject` with original household, new actor and generation seven, then its own owned original commits before peer staging. It retains the helper's original defaults, encrypted profile data and timestamps. Its return is `None`; the callback does not return the INSERT result.

The scope test retains original staging order, generation changes, actorless choice, peer/elsewhere `SimpleNamespace` views, excluded tuple and baseline timing. Its configuration deletes legacy evidence before setting format zero and expired status. Real receipt creation, `add_or_get_exact`, and `mark_executed` remain in the same mutation original as snapshots and closure invocation. Original source/request equality, exact two-closure set, cause/actor/time/commitment assertions, excluded membership, pending status and `PermissionError` with `current_subject_authority_required` are preserved. The exception scope still wraps only the admission call. Unconditional rollback and complete final snapshot equality remain.

The builder test preserves every credential INSERT column/value, key ID, verifier scheme/bytes, request generation and timestamp. It commits that insert before baseline evidence and authentication reads. The selected handler remains `h.identity.transactional_subject_revocation_handlers["action_authorities"]`. Accepted composition returns the actual identity builder result; production constructs that transactional handler with a real closure writer and evidence repository using the same action-parameter commitment key. The proposal does not substitute the post-commit handler, fake a signer or manufacture a handler/authority object.

Revoke arguments, reason/time, mutation-plus-evidence/authentication reads, exact closure key/commitment/time and `(0, utc_storage(now))` assertion remain in their original order and one original followed by unconditional rollback. Separate final evidence and authentication reads preserve both complete post-rollback equality checks. Baseline/final credential reads are now owned, explicitly rolled-back intervals corresponding to the former connection contexts.

## QUALITY and reachability

Callback return paths are detached: the foreign helper returns a tuple of UUID values, the peer/credential/configure callbacks return `None`, `_snapshot` materializes tuples, and every credential `.one()` is converted to a tuple inside `run_sync`. Production's result boundary explicitly validates and snapshots exact UUID values; they are supported detached data, not a native connection or authority capability. No SQLAlchemy row/result, cursor, transaction, engine or UoW crosses the callback boundary.

Every direct original is allocated and released within the single canonical exercise task on the accepted shared factory; successful observation follows settlement. Existing owner helpers retain exit/close failures and prove release. No new worker, factory, engine, timeout, retry or shared lifecycle/cleanup policy appears. Foreign authority rows remain the original test setup for an excluded household; they do not add an execution or admission bypass. Existing receipt storage remains explicitly distinct from provider execution evidence.

The only direct `_seed_owner_authority` use in the target module is replaced. Searches of `tests`, `apps` and `packages` found no consumer importing that symbol through the revocation-history module, so removing that import has no identified downstream re-export consumer. The shared defining module remains untouched, and the accepted provider independently still imports its original seed for legacy uses. Therefore the proposal removes this target's obsolete direct entry point; it does not claim to eliminate all transitive reachability of the shared helper. Other imports, fixture re-exports, legacy helper definitions and accepted helper behavior are intentionally retained.

## Pins and next gate

| Artifact | SHA-256 |
| --- | --- |
| Final-two exact proposal | `9567d516f8e4fa550e9064f21fc3c447030a0896dff9428fb37dbeab87178b4a` |
| Current source / frozen final-two before-image | `96ddd9480bf881911c4a7e557dae7d659f6d020cdd46858fae2bc8fd3a47c5b8` |
| Accepted design | `532d507c1b13f9caf74a34b46f48289376e114b56b3111e41500421c5d6658bf` |
| Foreign seed defining module | `23995b0a93da9416f1fbf1940d3c3d6282cf1a203eda529f1e93562bb1a8a73e` |
| Peer subject defining module | `85aaafe34c17b651bda9cf60b801fbb741646fe4e84b0dfc46e4c40ddc2404b3` |
| Accepted composition provider | `7b3bc4fa730e7f0313a2bb136205eafa464b3cb6a331bef3a8337064a3617b36` |

ROOT retains application, applied-source comparison and authorized static/native verification. This review performed only shell reads/searches/hashes and this Markdown write; no Python/import/static/model/test/native/Git execution or source edit.
