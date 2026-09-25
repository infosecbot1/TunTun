# Parallel Task1 component: enforce the per-proposal assurance floor

Read child-memory-passkey-assurance-seam.md first. Implement its items1-4 and focused
core tests only, using TDD. Item5 owner factor issuance and item6 routes belong to
Task3 and are NOT your scope. Read approved-path-spec Task1 assurances/global limits.

Exclusive ownership: apps/core/src/tuntun_core/services/actions/assurance.py (new),
validator.py, policy_requests.py, executor.py; packages/contracts/src/tuntun_contracts/
policy.py; apps/core/src/tuntun_core/services/policy/engine.py (resolve actual module
if existing name differs); focused existing/new tests for these components. No other
production file. Coordinate exact test-file ownership with main writer if needed.
Main writer owns contracts/actions.py, __init__.py and ALL generated schema/fixtures.
Do not run generators or format its files. Send policy contract/source freeze so it
can generate once for both components. No source overlap; no broad SQL suite.

Main writer is implementing ChildMemoryDecisionEvidence with field names from
approved-path-spec: subject_authority_generation,guardian_id,guardian_generation,
child_consent_receipt_id,proposal_authority_commitment,result_memory_id,
target_valid_until. MemoryActionDraft.child_decision_evidence optionalNone. You
consume this exact type/field only; do not add or change it. Avoid raw getattr-based
capability inference. Validator remains pure; forged evidence can only strengthen
requirements, and writer's current profile/HMAC verification denies absent/forged
child proof. AdultNone remains genericPIN. Per-proposal floor is already encrypted/
persisted/reload-safe, no migration/schemaSQL changes.

Implement real monotonic floor in policy request/engine and executor defense even
if policy incorrectly ALLOWs. Recovery/passkey stay non-substitutable. No global
policy YAML changes or risk-tier lies. DefaultNone keeps direct policy callers
compatible. Validate exact assurance strings/enum and malformed constructed values.
Do not make external lifecycle completion consume a grant twice or bypass existing
currentness/policy/receipt checks.

Tests: real unit validator child decisions stronger/adultunchanged, malformedpayload;
policy/action factory/executor floor inclPIN→passkeySTEP_UP, recoverydenied,
permissive-policyport cannotbypass, weaker-thanregistryfloor denied. Existing current
projection/reload behavior can be tested by main writer; send exact seam assertions.
If childcontractnotavailable yet, do policy/executor RED with existing valid strong
ValidatedActionProposal first, then validator test when actual contract lands.

No Gitwrites/install/download/live service/credentials/robot/VPN. Apply_patch edits,
formatters allowed on OWN files. Read relevant TDD skill yourself, record actual
RED/GREEN. Report child-memory-assurance-implementation-report.md with commands,
files, scope, concerns, produced interface and explicit freeze. Main writer and
root handle combinedTask1 review/verification. Return <=15lines and notify
/root/child_memory_core_writer when your contract/source are stable.
