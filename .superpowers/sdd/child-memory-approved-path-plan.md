# Real guardian-approved child memory implementation plan

> Use superpowers:subagent-driven-development with TDD and task/final review gates.

Goal: complete all3 steps of child-memory-approved-path-spec.md, including actual
prepared WebAuthn approval and shared read enforcement. Architecture reuses existing
atomic action/owner/SQL runtime; no parallel approval engine. Python3.12/Pydantic/
SQLAlchemy/SQLCipher/Alembic/pytest and existing local contract generators only.

Global constraints: no Git writes/install/live systems; preserve217dirty baseline
and current HEAD/index. Exact original receipt and guardian approval, one consuming
transaction, no body before authorization, no added permanent retention policy,
no placeholder sources or synthetic passkey success. Keep full goal active.

## Task1: Actual action-backed writer, version authority, assurance floor

Files: contracts/actions.py, policy.py, __init__.py and generated schema/fixtures;
services/memory/child_authority.py; services/actions/{parameter_binding,validator,
policy_requests,executor,assurance}.py; services/policy/engine.py; new
services/actions/providers/memory.py; new adapters/sqlcipher/child_memory_decisions.py;
adapters/sqlcipher/{local_memory,memory_repository}.py; bootstrap/action_memory.py;
new migrations/versions/0020_child_memory_record_auth.py, packaging and current-head
fixture assertions. Paths under existing apps/core/src/tuntun_core unless qualified.

Interfaces produced: typed ChildMemoryDecisionEvidence; canonical parameters;
ChildMemoryRecordAuthority/signed variant and commitment methods; real
SqlChildMemoryDecisionService.decide_in_uow and LocalMemoryProposalService delegation;
MemoryLocalActionProvider; metadata-first record authority parser. Use spec's exact
names/fields; ordinary helper details are implementation choices, not new policy.

- [x] Write focused failing core transaction/authority tests and observe RED.
- [x] Add closed contracts/assurance floor; preserve adult compatibility and generate.
- [x] Add migration/models/actual writer/provider/production wiring using existing UoW.
- [x] Prove real consumption/rollback/history/retention and all specified negatives;
  tests include tests/integration/memory/test_child_memory_decisions.py,
  tests/integration/storage/test_child_memory_record_authority_migration.py,
  tests/unit/memory/test_child_authority.py and relevant action/policy regressions.
- [x] Self-review, report exact RED/GREEN/statics; task Spec+Quality review approved.

Task1 source integration gate accepted: core-writer-v2, record-packaging-v2,
assurance-v1 and wiring-oracle-v1 reviews Approved; owner-assurance prerequisite
also Approved. Root448 distinct selected cases (447 plus separate guest rehearsal),
Ruff35 plus wiring file, strict16, generated drift/TypeScript and54 stable hashes.
Actual built/installed-wheel validation is unavailable without the absent build
backend and remains a distribution gate, not an implemented-source claim. Tasks2/3
and final integrated acceptance remain required. No commits.

## Task2: Recall/profile-export/single-export shared enforcement

Files: new adapters/sqlcipher/memory_projection.py; local_memory.py,data_lifecycle.py;
services/data_lifecycle/export.py; bootstrap/action_memory.py; tests/integration/
memory/test_child_memory_projection.py and existing memory/data_lifecycle exports.
Consume Task1 exact authority types/parser. Produce authorization/body methods and
MemoryExportProjectorPort.project_exact; all public callers use them.

- [x] Add failing real SQL no-body-before-authority and committed-race tests.
- [x] Implement common metadata/current authority/fresh body/final claim checks.
- [x] Rewire all3 paths and final serialization, preserve limits/adult behavior.
- [x] Verify matrix/races/regressions; task Spec+Quality review approved.

Task2 source gate: frozen601 covering cases, shared-projection-v1 independent
Spec/Quality Approved. Root closes unchanged profile-authority checks in its
verification report; final combined SQL and whole-increment review remain below.

## Task3: Prepared mapper/opaque locator/review and real WebAuthn

Files: new api/memory_action_mapper.py and api/memory_review.py; api/mutations.py;
bootstrap/owner_mutations.py; services/auth/owner_passkeys.py (Task1 prerequisite);
adapters/sqlcipher/memory_approval_locators.py; migration0021_child_memory_locators.py;
packaging/head assertions; new integration/storage/test_owner_memory_mutations.py;
focused owner mapper/mutation/passkey tests. Internal structured review/issuer methods
are actual production seams. No public route/UI/delivery claim in this increment.

- [x] Write failing actual full-prepared/real-passkey integration using correctedrecipe.
- [x] Implement authenticated opaque locator, exact-type mapper dispatch and frozen
  exact review/retry; wire the shared real owner/action/identity runtime.
- [x] Enforce child floor during owner factor issuance; preserve adult factor behavior.
- [x] Verify actual ceremony, grant row/consumption, atomic write/history/audits/replay
  and all required race/factor/rollback cases; task Spec+Quality review approved.

Task3 source gate: prepared-passkey-v1 independent Spec/Quality Approved with326
covering cases; locator-package-v2 Spec/Quality Approved with118 covering cases.
No unnecessary empty services/memory/approval_locators.py was created; strict review
types live in focused api/memory_review.py. The new locator filename matches its
unchanged revision and existing release graph verifier.

Integration-found0020 invalid-calendar acceptance is corrected in two files with
18 intended RED failures,27 focused GREEN and182 covering cases; independent
record-time review Approved. Past/null/future expiry semantics remain unchanged.

## Final integration

- [x] Root frozen covering tests/statics/generator drift and preservation audit.
- [x] Independent final integrated review; resolve findings and rereview.
- [x] Update ledger/checkpoint/delivery/handoff; preserve named worktree uncommitted.

Accepted internal source increment: final-v4 integrated review clears all Important
findings; final-v5 adds only independently approved composition fixture compatibility
with all prior78 hashes unchanged. Root410 unit/contracts,221 integrations/guest,
114 registry/strict and262 next-baseline cases pass (overlaps not summed); fixer442
memory covering pass. Ruff61/strict26/generation/TS/exact migration graph/ownership
pass. All79 hashes verified; original217 baseline187 unchanged/30 intended overlaps,
50 added,total267,all accounted. No commits/install/live systems. Remaining Minor
performance/test-typing and inherited warning/build limits are in final review.

No task claim substitutes for all3 acceptance. Broader Phase1 requirements remain
open as listed in the spec and existing delivery report.
