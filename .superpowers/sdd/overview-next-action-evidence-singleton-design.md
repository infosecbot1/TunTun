# Next action-evidence singleton: bounded source design

Status: source-feasible through the existing `action_evidence` phase, with the explicit composition/time translation below requiring ROOT adjudication. No source application, Python/import/runtime/static execution, or native acceptance is claimed. This document covers only `test_actual_action_stage_persists_request_evidence` in `tests/integration/storage/test_owner_approval_evidence_producers.py` (one singleton); the adjacent memory singleton and mixed `production` fixture are excluded.

## Source pins inspected

| Source | SHA-256 |
| --- | --- |
| `tests/integration/storage/test_owner_approval_evidence_producers.py` | `ea5aa100436cbdd0d5350f63882721158e62be98da002779de1f0b760862a1c6` |
| `tests/integration/actions/test_external_execution.py` | `23995b0a93da9416f1fbf1940d3c3d6282cf1a203eda529f1e93562bb1a8a73e` |
| `tests/owner_lockout_support.py` | `06f6850fa97450e1c852e9872b4bb430363299ef4923c2ad462d8eeb093ae5c8` |
| `apps/core/src/tuntun_core/bootstrap/action_memory.py` | `a39aa75c91df1ac856701c1e26d6d056e877cd9647088464e5db9bba7fbaeb8d` |
| `apps/core/src/tuntun_core/services/actions/proposals.py` | `6c8ac85ae4cc7dcd2ee5f1e37fa15048ccd3d78c482752387ca45019ed0023d9` |

The external helper changed during ROOT's independent four-case work: the fresh pin above already contains `_compose_environment`. Its presence is source evidence, not a claim that the ongoing four-case execution has passed. The producer target remained unchanged at its pin throughout this read.

## Exact original obligation

The definition at producer line 990 uses `_seed_owner_authority`, `_build_environment`, and `_stage_reachy_gesture_test`, then opens one separate read transaction containing both original queries and assertions:

1. `SELECT approval_evidence_format FROM action_proposals WHERE id=?`, with the actual returned `staged.proposal_id`, materialized as a tuple; `assert result == (1,)`.
2. `SELECT COUNT(*) FROM action_approval_request_evidence WHERE request_id=?`, with that same returned ID, materialized as a scalar; `assert count == 1`.

It explicitly rolls back that read transaction. The source-receipt issuance commits in a preceding transaction; actual `ActionProposalService.stage()` owns a second transaction and commits the proposal plus approval-request evidence together. Do **not** replace `stage()` with direct repository insertion or split the two readbacks into separately opened canonical SQL calls.

The original gesture helper (external helper lines 692–737) allocates resource ID, idempotency key, turn ID, then proposal ID; uses `DiagnosticActionDraft`, schema `1.0`, `reachy.gesture_test`, resource type `reachy`, `_commitment()`, uncertainty zero, five-minute expiry, and asset `fixture-wave-v1`. Its context has the same actual owner as subject and actor and the freshly seeded active session. Source origin is `local`. The existing owner seed uses generation 7 for both the subject and current-owner pointer.

`_commitment()` remains an explicitly synthetic draft input with the original test key ID/zero-value encoding. It must not be described as a newly verified user approval or a family qualification. The persisted local source and approval evidence, in contrast, are genuinely produced/verified by the real keyed services.

## Recommended existing seam

Use `lockout_case[action_evidence]`, not the external execution environment. No fixture or production changes are required for this route:

- The fixture composes `build_sqlcipher_action_evidence_authentication` and `build_sqlcipher_action_evidence_runtime` on its sole accounting factory before any original allocation, with the exact existing clock/key bundle. It checks shared authentication/factory identity and registers the real proposal/receipt/claim descriptors before registration closes. It intentionally has no owner-lockout or action-results facade.
- Existing module helper `_accepted_action_production(case)` updates the accepted owner and current-owner pointer to generation 7 and asserts both stored values; creates the original-shaped active device/session on the existing household; commits with `_canonical_sql`; and exposes the exact evidence runtime/factory/keys/clock/owner/session. It does not seed a second household or create a second owner/factory.
- Existing `_accepted_action_attach(harness, draft, context)` uses `owner_original` to issue and commit the actual keyed local source, verifies the real commit/release outcome, and attaches the real runtime provenance to that exact draft/context/source ID.
- Call the existing runtime's actual `action_proposals.stage(draft, context)`. `stage()` at service lines 384–392 opens the factory original and commits actual `stage_in_uow`; lines 400–465 validate exact provenance/source/current subject, obtain stored generation, enforce expiry, insert the actual proposal and signed request evidence, and append the audit.
- Keep both original SQL readbacks and both assertions together inside one subsequent `owner_original`, with explicit rollback. Both values are closed built-in data already; no SQLAlchemy Row escapes.
- Put setup, source issuance, staging, and readback in one `_canonical_await(case.factory, exercise())`. Existing helpers perform canonical SQL but do not create nested canonical workers. The fixture alone closes the owned factory/engine.

Imports/plugin for `lockout_support`, `owner_original`, `ProposalContext`, UUIDs, timedelta and the support plugin already exist. A replacement would only add `DiagnosticActionDraft` to the existing contracts import and remove the now-single-use `_build_environment` and `_stage_reachy_gesture_test` imports. Keep `_seed_owner_authority`, `head_sqlcipher_engine`, `_ActionClock`, `_NOW` and every other import still used by the excluded legacy fixture/tests.

## Explicit design delta—not a nominal fixture rename

| Concern | Original external helper | Existing accepted action-evidence composition |
| --- | --- | --- |
| Local source producer and source keys | Actual `AuditActionSourceReceiptService`, task-key-bundle audit chain/payload keys | Same actual service and deterministic task-key-bundle source keys |
| Approval-request signer/repository | Actual `ApprovalEvidenceCommitments`/`ApprovalEvidenceRepository`, task-key-bundle action-parameters key | Same actual types and deterministic action-parameters key |
| Draft provenance | `b"p" * 32`, `action-provenance-test-v1` | Actual task-key-bundle audit-payload root/key ID |
| Stored draft encryption | `bytes(range(32))`, `action-parameters-root-test-v1` | Actual task-key-bundle action-parameters root/key ID |
| Source-verification adapter | Test `_LocalSourceEvidence` delegates actual persisted local receipt verification | Production `ActionSourceEvidenceService` delegates the same local verification and additionally checks actor equality/type/scope |
| Stage audit | Test `_RecordingAudit` and `_ProposalAuditMapper` | Actual `AsyncAuditLedger` and production proposal audit mapper |
| IDs/authority | New random household/owner, generation 7 | Existing accepted household/owner, generation 7 asserted by the existing helper; newly seeded device/session |
| Clock/expiry | External `_NOW` = 2026-09-04 21:30 UTC; expiry 21:35 | Existing accepted clock; draft expiry must be `harness.clock.now() + timedelta(minutes=5)` |

The two original assertions do not compare these provenance/encryption/audit bytes. Nevertheless changing that composition is observable setup behavior and must not be described as byte-identical preservation. It preserves real keyed source/signing, actual service staging, current owner/session/generation and transaction oracles while choosing the already-accepted production evidence configuration.

Direct reuse of `_stage_reachy_gesture_test` is **not** valid: its fixed legacy expiry is already past relative to the accepted fixture clock. No new clock, clock rewind, monkeypatch of global `_NOW`, relaxed validator, or expired-proposal denial substituted for the positive oracle is proposed. A replacement would reproduce the small original gesture draft/context construction within the test, preserve UUID allocation order and every other draft field, and translate only the relative five-minute lifetime onto the existing clock. No helper alteration is needed.

## Why not `_compose_environment` for this singleton?

The extracted environment preserves the exact old test provenance/crypto/audit configuration, but constructs unused external execution dependencies: real policy-bearing identity services, four facade groups including results, provider registry, executor, result store and coordinator. The `action_evidence` view intentionally has no identity policy service. Passing a fabricated policy/identity object or reopening its registered factory is not acceptable.

An `identity_base` route could supply real identity services, collect descriptors and bind them to exact originals as in the independently reviewed dispatch proposal. However this would require an additional explicit generation-seven owner/session setup route (the existing `_accepted_action_production` requires `phase == action_evidence`), and service-owned staging originals must receive the real action-proposal facade. Per-original descriptor attachment only on the source/read originals does not cover `stage()`'s internal original. An appropriate scope/factory adaptation must not be silently invented, and changing to `stage_in_uow` would change this singleton's original transaction API boundary. Those are unnecessary dependencies for a stage-only producer check.

Thus choose the existing action-evidence seam **if ROOT accepts the explicit keyed-composition/time translation above**. If exact legacy provenance/encryption bytes and test audit composition are required instead, this is not a wholly existing-seam replacement under the present constraints; retain the target and design a separately reviewed test-only staging composition before proposing code. Neither route requires production changes or a new native owner.

## Finite next step / evidence boundary

No complete replacement is emitted yet because the composition choice must be explicit before application, rather than hidden inside a fixture rename. After adjudication, the candidate can be restricted to this one decorated definition plus the three import-line adjustments described above; no shared helper, legacy fixture, memory test, or additional case changes.

The only intended focused selector is `tests/integration/storage/test_owner_approval_evidence_producers.py::test_actual_action_stage_persists_request_evidence` under ROOT's accepted native supervision. Do not select the whole module: unrelated legacy and memory consumers remain. Any future focused result is one singleton, not acceptance of the mixed fixture or full module. No runtime was executed for this design.
