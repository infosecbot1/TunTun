# Authenticated original-kind admission correction

Read final-review-v3 and the preceding final-fix report. Root verified the source:
unsigned memory_proposals.kind gates policy access; existing captured authority has
no independently verifiable kind. Its full commitment requires the body. This one
Important finding has a privileged storage-corruption precondition; no emitted
body or unauthorized write was demonstrated. Preserve the no-body requirement.

## Small internal design under user standing authorization

Reuse the existing encrypted/authenticated frozen action and consumed grant. Add
required `original_kind` to ChildMemoryDecisionEvidence, a closed literal of the
six durable kinds: episodic, semantic, preference, procedural, relational, policy.
No nullable/default/inference fallback for present child evidence. Adult evidence
None stays unchanged. Incomplete old child drafts fail closed and need fresh
preparation; no installed DB is in scope and this source increment is unreleased.
No new crypto purpose, schema, table, signer, approval engine or actor restriction.

MemoryDecisionActionMapper sets original_kind from authenticated resolved
proposal.content.kind after its existing owner/guardian/consent checks. Canonical
child_memory_decision_parameters strictly requires equality with the exact original
proposal.content.kind before creating the mapping. The existing full evidence
mapping then binds kind plus original ID/version/commitment in action.parameters.
Prepared review regenerates that same binding. No browser/provider-supplied kind.

Writer already verifies consumed grant and exact stored authenticated action before
metadata. Use that action evidence's original_kind as expected snapshot; compare
stored metadata kind with it BEFORE content_json SELECT. Apply actual-owner access
to authenticated original policy kind on approve/edit/reject, including edits away
from policy. Preserve final-kind owner-write gates, child/guardian/original receipt,
post-body kind/full HMAC/parameter checks, target/CAS/history and one consuming UoW.
Supplied/modified evidence alone must not bypass stored-action/envelope validation.

## Expanded exact ownership

Own prior five files plus packages/contracts/src/tuntun_contracts/actions.py;
apps/core/src/tuntun_core/services/actions/parameter_binding.py;
apps/core/src/tuntun_core/api/memory_action_mapper.py;
tests/unit/actions/test_action_validator.py;
tests/unit/actions/test_parameter_binding.py if needed;
tests/unit/api/test_memory_action_mapper.py;
normal generated schema/fixtures/OpenAPI/TypeScript outputs and generation builders
only if needed for this field. Tell root before another production path. No other
source worker is active. Preserve all dirty work; no Git writes/install/download,
listeners/browser/service/network/VPN/robot/provider/recording/installed DB/real
credentials. apply_patch edits; existing generators/formatters allowed.

## TDD and acceptance

1. Add execution-observed real coordinator regression: policy stored kind changed
   after preparation. K2/N1 approve/edit/reject; ordinary guardian and stale owner
   class lacking actual owner. Observe real writer/consumption; require zero body,
   denial and complete rollback. Record behavioral RED against frozen v3.
2. Strict missing/invalid kind contract and mismatched canonical parameter cases;
   constructed/substituted evidence denies before body (envelope denial may precede
   writer/consumption). Keep actual P256 positives and assert mapper frozen kind;
   ordinary guardian non-policy and current-owner policy decisions remain valid.
3. Implement the binding; regenerate with existing generate_schemas.py,
   generate_contract_fixtures.py, generate_openapi.py under .venv/bin/python. Use
   installed openapi-typescript direct entrypoint if TS changes, never Corepack or
   install. No handwritten generated edits.
4. Focused GREEN then one covering run: tests/integration/memory plus
   tests/integration/storage/test_owner_memory_mutations.py and
   tests/integration/storage/test_owner_profile_mutations.py. Also cover action
   validator/parameter-binding, owner memory mapper and v1 contract fixtures/new
   schema. Ruff/format owned Python, scoped strict production typing. Root handles
   complementary integration and preservation. No broad graph/full-repo suite.
5. Append commands/results/RED causes/changed files/self-review/freeze hashes to
   child-memory-final-fix-report.md. Signal freeze; independent rereview follows.

Prior v3 evidence:424 covering,268 root complementary,58Python static/26strict and
76 stable hashes. None proves this newly specified correction. Full goal active.
