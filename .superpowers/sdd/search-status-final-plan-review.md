# Search Status final design and plan review

2026-09-22. Independent read-only review; only this report is written. No implementation or execution release.

## Verdicts

- **Spec Compliance: PASS as a gated design/plan draft.** No critical or important scope/authority discrepancy found in the reviewed material.
- **Quality: PASS WITH MINOR CORRECTION.** The source-connected integration and behavioral acceptance requirements are adequate for a draft; fix the inaccurate fixture reference below before execution.
- **C/I/M: 0 critical / 0 important / 1 minor.** These verdicts do not approve the separate audit-policy proposal, release the active source lane, assert tests passed, or establish live readiness.

## Finding

**M1 — nonexistent status fixture reference (plan:63).** Task 1 says to use the existing `SearchStatusV1` fixture factory in `tests/contract/search/test_search_contracts.py`. Bounded text inspection finds existing route/receipt helpers, status field/schema assertions at lines 340–365, and registry membership at 433, but no status factory. The proposed enum-schema test is independently executable using the already imported class and remains a meaningful behavioral RED. Change the instruction to create a minimal valid status fixture for the additional serialization/null-receipt/offline-pair tests, or name a verified existing fixture elsewhere. Do not let a missing fixture/setup failure count as RED. This is a small instruction correction, not a design blocker.

## Scope and contract assessment

Design:33–55 preserves retained legacy evidence through verified indexing, documents issue-time/UUID ordering as display-only, requires actual decision/interruption audit sources, and explicitly preserves the unapproved lineage dependency. Plan:33 and 140–149 gate the retained audit producer on that separate approved source contract. Neither a new sidecar lifetime nor current-owner adoption of historical global audit rows is authorized. The supporting retention report's narrower recommendation is qualified by these explicit current gates; it cannot independently approve the broader proposal.

Design:66–81 keeps citation phase independent of booked accounting, preserves committed receipts after cancellation, uses `unavailable` for genuinely unknown legacy validation, and fails on missing expected proof. Plan Tasks 3–4/9/10/12 require real source reopening, atomic writes, rollback, exact replay, cleanup and restart evidence. Public audit IDs never substitute for SearchReceipt IDs; newer failed/no-route work cannot inherit an older success receipt.

Design:89–99 and plan Tasks 5–6 require own-adult subject-bound passkeys, profile and actual-conversation no-web, and the real identified-conversation producer. They do not grant cross-adult owner powers or treat admin authentication as conversation identity. The explicitly incomplete Guest-only installation is a dependency, not a successful adult implementation.

Design:103–119 and plan Task 7 explicitly place a fixed-origin foreground DNS/TCP/TLS check after non-WAN admission and before first STT payload, retain operation-level send fences, distinguish connection traffic from application payload, and prohibit GET/background probes. This review grants no network authority.

Design:123–141 and plan Tasks 8/10 require immutable shared observations from actual mutation paths, external runtime-identity reverification, explicit rollback and actual async exit followed by the final context/process/binding/current-clock fence. The exact API-layer DTO is reconstructed after the last await. The plan also correctly retains the route's later authentication without claiming response-interval atomicity.

## Bounded source verification

The following existing source checks support the plan's principal interface claims:

- `api/routes/search.py:15–35` calls the exact owner-read helper with API-layer `SearchStatusV1`; `api/search_dtos.py:11–20` defines its API subclass and nested mode type. Task 10 preserves this distinction.
- `packages/contracts/src/tuntun_contracts/search.py:330–350` has the four current citation literals, nonnullable integer costs, positive validity and offline/no-web invariant. Task 1's enum test will target a real absent literal, not an absent import.
- `packages/contracts/src/tuntun_contracts/actions.py:584–645` presently has profile-mode/experimental shapes and exact subject resource binding, but no session-scope fields. The plan accurately labels those as extensions.
- `services/audit/ledger.py:272–289` returns an `AuditReceipt` through caller-UoW `run_sync`; it does not independently commit. The proposed writer's UUID return is its own adapter projection, not a mistaken claim about the ledger return type. `contracts/audit.py:12–20` has no household field.
- `services/search/operation_handoff.py:114–133` synchronously verifies admission and enters the lease; `workflow.py:802–820` currently finishes noncontrolled decisions without the proposed audit writer. The plan adds a real producer rather than claiming one exists.
- `services/search/receipts.py:166–199,237–260` verifies route and settlement, stores within its transaction, and derives time/charge from settlement. This supports separate citation/charge semantics and the proposed atomic receipt/projection hook.
- `services/providers/search_capability_probe.py:724–790` mutates registration on register and invalidating `get`, while the property alone is not freshness assessment. The proposed pure observation and complete writer coverage are necessary.
- `services/personalized_turn_context.py:91–92` declares async `IdentityContextPort.require_current_for_turn`; installed composition `installed_live_cloud_production.py:419–423,780` supplies `_GuestOnlyIdentity` returning None. The plan correctly treats identified adult composition as missing work.
- Existing `test_search_operation_engine_handoff.py:139,220–235` has a real harness using `build_workflow`; the controlled workflow composition file has `_workflow_fixture` at 356. They are concrete starting points, while Task 12 correctly demands extending them through actual storage/auth/reader producers rather than mistaking today's fixtures for complete acceptance.

## Test and tooling quality

Task 2 now requires callable scaffolds and semantic failures for unknown/partial/final citation and equal-value revision, expressly rejecting missing-module/setup RED. Tasks 9–12 require stage-gated real producer chains, both engines, cancellation around real writes, retained restart storage, source tampering, authority drift during rollback/exit, and final clock expiry. Fakes are restricted to external evidence/transport boundaries; a fake status reader or observation setter cannot satisfy acceptance. The small boolean truth-table example is explicitly supplemental. These are meaningful tests rather than tests merely mirroring helpers.

Read-only filesystem checks confirm `.venv/bin/python` exists as a local Python 3.12 symlink; `node_modules/vitest/vitest.mjs`, `node_modules/typescript/bin/tsc`, and `apps/admin/node_modules/openapi-typescript/bin/cli.js` exist. The latter package declares 7.9.1 and `bin/cli.js`; `command -v node` resolves `/opt/homebrew/bin/node`. No runtime was launched. Gate D properly requires revalidation and forbids installation or running the unrelated Git wrapper. File existence does not establish that future commands pass.

## Full-read coverage, hashes and limits

Read all lines of each requested document using shell text output, with bounded follow-up reads covering output truncation:

| Document | Full coverage | SHA-256 |
| --- | --- | --- |
| search-status-design-draft.md | 1–180 | `847c260f0836bc82f12563fe408b1b207fa902e5626b0e167d452c108353089b` |
| search-status-plan-draft.md | 1–270 | `da935065d661dc5955b4e0ed923cc2ebed8da91b281e080627221d471ebe8b55` |
| search-status-contract-reconciliation.md | 1–106 | `4f5e71e626480f41b4e7b9482878588181f87d42d0869352bfc87fa4eaa45fef` |
| search-status-no-route-retention-source-check.md | 1–80 | `9cb6533fcba9fa319d1c60f33e90745b1002bde2297ab0be5731011e67773061` |

Separately hashed, not re-reviewed or approved: `owner-audit-lineage-decision-proposal.md` = `8cad27afc34a65f81d30990776a6ea378e85e06ae1589be4a285b09f23c3e67a`.

This is a bounded static review of a future increment, not an exhaustive implementation audit. The six excluded active production files were not read; no frozen-copy interface question required them. No Python/import/test/SQL/network/browser/Git/install/credential/device operation ran. No source, test, schema or plan was changed. Exact future migration head, approved audit adapter contract, completed upstream identity/self-service implementation and later runtime/browser evidence remain the plan's explicit gates.

## M1 adjudication after root correction

Bounded text-only rereview of revised Task 1, lines 57–122, confirms **M1 resolved**. The draft now explicitly says the module has no status factory and supplies a complete `status_payload` helper using the already imported `Any`, `datetime`, `UTC` and `timedelta`. Its baseline includes every required field, an offline/no-web pairing, nonnegative costs and a positive validity interval. The test first validates the baseline, then changes only citation state to `unavailable` and checks serialization plus the null receipt. It explicitly excludes missing helper/invalid setup from behavioral RED. The independent enum assertion remains meaningful.

Revised plan SHA-256: `3cca7b0de7d2541240e6b4114ff40922f8c23f7646f05b2fc0e4b82f7f6b398a`. This addendum reviews only the changed Task 1, relying on the full-read coverage above for the prior plan; it does not claim another full read of the revised document.

**Final Spec Compliance: PASS as a gated design/plan draft. Final Quality: PASS as a gated draft. Remaining C/I/M: 0/0/0.** The unapproved audit-policy dependency and all execution/live-readiness gates remain unchanged. No runtime or test was executed, no source was inspected anew, and only this review report was appended.
