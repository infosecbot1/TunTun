# Action-only preservation review — first four and shared boundaries

## Verdict and scope

**PASS: no concrete preservation or first-four oracle blocker found in final source.**

Reviewed first four definitions / 11 cases, three accepted-only helpers, import/plugin delta, and unchanged shared fixture/helper/mixed-test boundaries against `action-only-original-source.md`, the applied and final diffs, plan, and actual final Python text. Full-nine semantic review belongs to `family_composition`; this is not an independent review of this author's last-five proposal.

Final inspected module SHA-256: `ea5aa100436cbdd0d5350f63882721158e62be98da002779de1f0b760862a1c6`. Final diff package: `9e796186fe410bced2e06847f0c3c1dcd6bd946afb8917253d4e5d1e3487e674`.

Only read-only shell/text comparison and this Markdown patch were performed. No Python/import, test/static/native execution, Git, production edit or native cleanup was performed by this reviewer.

## Preservation evidence

Extracting the fenced baseline with read-only `awk` yields SHA-256 `9701aef76134ddc6027bb84e364dfcde0a35d7eae7f12126214b40b66f70054f`, matching the original module pin exactly. There is no baseline EOF/newline discrepancy in this artifact.

Read-only `awk`/`diff` comparison against final source matched **20 unchanged definition bodies exactly**, including internal whitespace/blank lines; only trailing inter-definition separators were excluded. This independently covers:

- `production`, `_signer`, `_context_for`, `_action`, `_attach`, `_sealed`, `_open`, `_memory`.
- `test_real_underlying_memory_records_exact_facts_and_full_draft`, `test_retained_memory_metadata_drift_is_rejected`, `test_intended_stage_and_independent_underlying_writer_agree`, `test_production_composition_shares_exact_signer_repository_and_factory`.
- `test_retry_preserves_signed_bytes_and_original_time`, `test_retry_marker_integrity_and_legacy_no_backfill`, `test_actual_staging_failure_rolls_back_entire_request`, `test_expired_memory_return_inserts_neither_source_nor_evidence`, `test_cancellation_after_actual_evidence_write_rolls_back_request`.
- `test_actual_child_authority_insert_rolls_back_with_failed_evidence`, `test_actual_action_stage_persists_request_evidence`, `test_actual_memory_stage_persists_request_in_same_uow`.

The incremental/final diff retains their original fixture arguments and parameter decorators; the added indirect fixture marker is local to migrated definitions, not module-wide. No shared helper was swallowed, removed, renamed, or converted to the accepted-only path. Whole-file byte reconstruction and final global pins remain ROOT's separate evidence responsibility; this review does not substitute the 20-body comparison for that stronger claim.

## Applied first-four oracles and helpers

- Five-kind test: all five original values, one delegated registry lookup, exact policy/risk/assurance, literal generation **7** or actorless `None`, actor/target/resource/time and unavailable fields remain.
- Four-reference test: same four actions, exact original memory request/version, reference link and absent draft commitment remain.
- Large-generation test: exact committed **subject-only** `2**53` update, staged/evidence equality, JSON decimal-string encoding and complete sealed-byte retry equality remain. The owner pointer stays at setup generation 7.
- Primitive-transfer test: actual source/stage precede observers; observers delegate original bound `run_sync` and real `open_request`; exact tuple/dict/primitive structure, one transfer and caller-thread verification remain. The formatter only wraps the existing `all(...)` assertion. Explicit rollback and added genuine terminal outcome assertions remain.

The actual three accepted-only helpers match the reviewed plan apart from the documented qualified-name import correction and formatting. Setup aliases the exact accepted runtime/factory/keys/clock, performs the scoped generation-7 subject/pointer update and assertions, and preserves original synthetic device/session values. It creates no factory/runtime/engine/closer or fabricated successful authority. Attach commits the actual source receipt before provenance attachment; sealed read uses the actual independent signer/repository, rolls back, and returns the safe primitive tuple. All helper originals have the existing custody owner and positive terminal checks. Each reviewed test has one outer `lockout_support._canonical_await`; SQL setup/update callbacks return `None`.

Import delta is limited to `utc_storage`, `owner_original`, module alias `from tests import owner_lockout_support as lockout_support`, and the fixture-plugin declaration. Deferred runtime attribute lookup fixes the observed circular import without changing the callable used. Legacy imported helpers remain. The final formatter's relevant changes are parentheses/layout for setup assertions, one separator before `_open`, and the transfer primitive assertion; no first-four condition is relaxed.

## Recorded failure/pass lineage — not additive

These facts are verified from ROOT's saved command and terminal JSON, not from reviewer execution:

| Record | Terminal | Observed result and meaning |
|---|---|---|
| `action-only-import-red.json` | `85207c`, exit 4 | Collection fails importing `_canonical_await` from partially initialized `owner_lockout_support`; no selected native case executes. This is **not** the generation RED. |
| `action-only-generation-red.json` | `c4a0a0`, exit 1 | After import correction, exact budget/action-evidence node reaches the original evidence assertion and fails `1 == 7`; one failed case, 1.53 s. This is genuine fixture-generation mismatch evidence, not a production defect. |
| `action-only-generation-green.json` | `a36e69`, exit 0 | Same exact budget/action-evidence selector passes; one case, 1.58 s. Final source contains the scoped 7/7 seed block, with the original literal-7 oracle unchanged. |
| `action-only-first-four.json` | `5fa6e5`, exit 0 | Exact four named selectors pass all **11 cases**, 7.08 s. This includes the one-case GREEN and is not 12 distinct cases. |

The saved outputs establish the selected node, actual failure point, terminal exits and pass counts. They do not themselves embed separate historical per-run source hashes; this review does not independently establish byte identity between the historical invocations from their terminal text alone. The applied plan/diff and final inspected source establish the intended narrow correction. ROOT's final source-pinned selection is the later acceptance gate.

The import-success runs retain two warnings: LangChain pending deprecation and pytest's already-imported fixture-module assertion-rewrite warning. Neither is hidden or recast as a clean warning-free run. No terminal hang/teardown failure appears in these saved results; physical custody conclusions still come from the actual fixture's checks, not from an invented reviewer cleanup action.

At this review, ROOT has reported all-18 success before formatting and has initiated final-source verification. Those later results are not counted or claimed verified here. No whole-module, mixed-memory, full-suite, native-script, installed/home, qualified-family, or broader-goal completion follows from this preservation audit. The shared full-builder expression remains live.
