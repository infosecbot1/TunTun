# Child approved-memory final fix: pending body admission

## Scope and implementation

One final-review Important finding corrected: the consuming writer selected the
pending claim body before checking current child/guardian/original-receipt authority.
Read the complete final review, Task1 brief, approved-path spec and plan. Applied
systematic-debugging/TDD and the SDD implementer contract. No Git writes, installs,
network, listeners, providers, installed databases, or credentials were used.

The writer now loads only proposal admission metadata, checks exact action-bound
household/child/proposal/version, pending status and expiry, then loads current
child/guardian/consent and captured proposal authority. It checks the exact original
receipt and captured/evidence generations, identities and commitment against the
real consumed actor before selecting the body. The body is read in the same UoW,
all admitted fields are compared, and the existing full proposal HMAC, canonical
decision parameters, current owner/target checks and atomic writes remain intact.
The existing consumed-grant and stored-action revalidation still precede admission.

A narrow shared metadata loader is in local_memory.py and reused by the locator.
Root explicitly authorized those two additional paths. The locator's session-based
authority and the writer's consumed-action authority remain distinct. No schema,
contract, generation, crypto-purpose, retention, projection or worker-facade changes.

Changed source/test files (all paths relative to the linked worktree):

- apps/core/src/tuntun_core/adapters/sqlcipher/child_memory_decisions.py
- apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py
- apps/core/src/tuntun_core/adapters/sqlcipher/memory_approval_locators.py
- tests/integration/memory/test_child_memory_decisions.py
- tests/integration/storage/test_owner_memory_mutations.py

## Behavioral RED before production edits

Command:

```text
.venv/bin/pytest -q tests/integration/memory/test_child_memory_decisions.py::test_changed_authority_denies_and_rolls_back_consumption tests/integration/storage/test_owner_memory_mutations.py::test_fresh_review_and_real_execution_reject_changed_authority --tb=short
```

Result: exit 1; **12 failed, 16 passed, 1 warning in 15.88s**.
Every failing case reached the new assertion:

```text
assert pending_body_selects == []
E AssertionError: assert ['select prop...roposal_id=?'] == []
E Left contains one more item: 'select proposal_id,proposal_version,status,operation,household_id,subject_id,session_id,turn_id,actor_subject_id,idem...son,expires_at,created_at,decided_at,decided_by_subject_id,decision_grant_id from memory_proposals where proposal_id=?'
```

Failed core cases: k2/n1 × generation, guardian_generation, receipt, current_adult
(8). Failed actual prepared/P256 cases: child_generation, guardian_generation,
guardian relation, consent replacement (4).

SQL observation is attached only around execution, after the fresh-review denial,
so preparation reads cannot account for the failures. Pass-through instrumentation
calls the original SqlChildMemoryDecisionService.decide_in_uow unchanged and asserts
that actual writer invocation and actual consumed-grant UPDATE occurred for core
generation/guardian_generation/current_adult and prepared child_generation/
guardian_generation/guardian cases. These assertions passed before the RED body
assertions. The actual prepared tests retain real P256 challenge/assertion
verification and grant issuance; no memory approval grant is seeded there.

Consent replacement cases also failed on observed pending-body reads in this
fixture. The test does not require all consent replacement paths to reach the
writer: an earlier coordinator denial is permissible. The other explicit writer
entry assertions independently prove this regression exercises the affected layer.
Core credential-boundary seeding remains labeled and is not passkey ceremony proof.

Existing rollback assertions run before the new body-read assertion: no consumed
grant remains, actions/proposals remain pending, and no memory record is written.
Core tests additionally assert zero record authorities and action receipts. Actual
prepared cases retain unchanged memory/action/authority/receipt/audit counts and
unconsumed grant assertions.

## Focused GREEN

Ran the exact RED command after the production correction and formatting.
Result: exit 0; **28 passed, 1 warning in 17.62s**.

## Static verification

```text
.venv/bin/ruff check apps/core/src/tuntun_core/adapters/sqlcipher/child_memory_decisions.py apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py apps/core/src/tuntun_core/adapters/sqlcipher/memory_approval_locators.py tests/integration/memory/test_child_memory_decisions.py tests/integration/storage/test_owner_memory_mutations.py
All checks passed!

.venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/sqlcipher/child_memory_decisions.py apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py apps/core/src/tuntun_core/adapters/sqlcipher/memory_approval_locators.py tests/integration/memory/test_child_memory_decisions.py tests/integration/storage/test_owner_memory_mutations.py
5 files already formatted

git diff --check -- apps/core/src/tuntun_core/adapters/sqlcipher/child_memory_decisions.py apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py apps/core/src/tuntun_core/adapters/sqlcipher/memory_approval_locators.py tests/integration/memory/test_child_memory_decisions.py tests/integration/storage/test_owner_memory_mutations.py
```

All above exit 0; diff check has no output. The prior root final-v1 result of 1183
selected cases is not evidence for this fix. Fresh covering and typing results
will be appended below when their running commands finish.

## Self-review and source/test freeze

Verified that both pre-body authority and post-body full commitment checks remain
required: a supplied evidence DTO alone cannot authorize access. The full admitted
metadata projection is compared field by field against the body-bearing row.
All checks and writes stay in the existing coordinator UoW, with one grant consume.
No owner, replacement deadline, history, record proof or provider registration logic
was relaxed. Positive six-kind/create/replace/edit/reject/deadline/history and
locator/prepared paths are in the fresh covering selection. Existing edits were
preserved; no unrelated refactoring. No open implementation concern found.

Code/tests frozen after focused GREEN and Ruff/format. Root was notified immediately
so independent rereview and integrated verification can proceed. Exact SHA-256:

```text
b91303b28ec45b6ea082fd78f7fe96d7886f5f8fe1faa3f71deaf897b5bca0ac  apps/core/src/tuntun_core/adapters/sqlcipher/child_memory_decisions.py
a1f8d5581a90a6577f777a06bd0b29ef808a1435884fc9eab57e2e3a0fb13578  apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py
6e9ae61551b2e217dd55b56e18f56560d03c79727cf249b1f6b319d9d6412a3b  apps/core/src/tuntun_core/adapters/sqlcipher/memory_approval_locators.py
a79737b1d441f04d7725a2027503510ddda63385922863897a49da7431a09358  tests/integration/memory/test_child_memory_decisions.py
f89987e041a649b11bfe6b39d619a357c1397eac946d3432d13a73e3a11c493b  tests/integration/storage/test_owner_memory_mutations.py
```

Computed with `shasum -a 256` over those five files. This report is verification
metadata and is intentionally outside the source/test hash list.

## Scoped strict production typing result

```text
.venv/bin/mypy --follow-imports=silent apps/core/src/tuntun_core/adapters/sqlcipher/child_memory_decisions.py apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py apps/core/src/tuntun_core/adapters/sqlcipher/memory_approval_locators.py
pyproject.toml: note: unused section(s): module = ['LocalAuthentication']
Success: no issues found in 3 source files
```

Exit 0, with strict=true inherited from pyproject.toml. This is scoped production
typing, not a claim of whole-test-suite strict typing. The existing unused override
note and inherited LangChain pending-deprecation warning remain unchanged.

## Fresh covering result

```text
.venv/bin/pytest -q tests/integration/memory tests/integration/storage/test_owner_memory_mutations.py tests/integration/storage/test_owner_profile_mutations.py --tb=short
........................................................................ [ 18%]
........................................................................ [ 36%]
........................................................................ [ 54%]
........................................................................ [ 72%]
........................................................................ [ 91%]
...................................                                      [100%]
395 passed, 1 warning in 211.63s (0:03:31)
```

Exit 0. The sole warning is the inherited LangChainPendingDeprecationWarning about
the future `allowed_objects` default. This selection includes all memory integration
tests, real owner prepared/P256 locator and decision positives/negatives, and owner
profile mutation regressions. No full repository suite or broad graph scanner ran.
Source/tests remained unchanged during the covering run.

After the covering run, reran `git diff --check --` with all five files plus this
report: exit 0, no output. Reran `shasum -a 256` on all five source/test paths: every
hash exactly matches the freeze list above.

Status: **DONE**. No open issue from this correction. Prior review's retained Minor
scan-cost and test-helper-typing notes remain outside this narrowly authorized fix;
full increment acceptance belongs to root's fresh integrated verification/rereview.
No commits created.

## Residual policy-body admission correction after rereview v2

Read the full appended residual brief and final-review-v2. This section supersedes
the previous no-open-issue assessment for the complete admission boundary, while
preserving that wave's exact evidence. The first wave fixed child/guardian/receipt
ordering; rereview identified that actual owner admission still followed pending
policy body access and was skipped for rejection. Root confirmed that the existing
owner-only body policy applies to pending policy rejection as well.

Implementation remains inside the same five-file ownership. Four source/test files
changed in this residual wave; memory_approval_locators.py remains byte-identical to
the first wave and consumes the shared loader's additional metadata automatically.
The shared metadata now includes kind. After current child/guardian/original-receipt
admission and before any pending content_json SELECT, the writer requires actual
current owner authority whenever the original metadata kind is policy (including
reject), or an approval's final kind is procedural/relational/policy. Edited final
kinds are known from the already validated command. The admitted kind is compared
with the full row and then with the decoded proposal content kind. The existing
full proposal HMAC, exact parameters, post-body final-content current-owner check,
target validation, single consumption and atomic persistence remain in place.

No policy, route, schema, contract, generation, crypto-purpose, lifetime, worker
facade or live-system changes were introduced. Root owns final integrated review.

### Residual behavioral RED

Before production changes:

```text
.venv/bin/pytest -q tests/integration/memory/test_child_memory_decisions.py::test_owner_only_content_requires_actual_current_owner tests/integration/memory/test_child_memory_decisions.py::test_edit_and_reject_exact_results tests/integration/storage/test_owner_memory_mutations.py::test_full_typed_review_all_durable_kinds_and_preference_only_edit --tb=short
28 failed, 15 passed, 1 warning in 28.19s
```

Exit 1. All 28 failures were at `assert pending_body_selects == []`: K2/N1 ×
ordinary adult/stale owner profile × procedural approve/edit, relational
approve/edit, policy approve/edit/reject. Every case first asserted both actual
writer entry (pass-through call of the original implementation) and an observed
completed grant-consumption UPDATE. Approval/edit cases observed one pending-body
SELECT; policy rejection cases observed two and incorrectly completed. These are
real coordinator/provider/private-SQL boundary failures, not preparation-only
denials. This core fixture retains its explicitly labeled credential-boundary
seeded grant; the separate prepared tests use real P256 grant issuance.

Relevant rejection RED output:

```text
test_owner_only_content_requires_actual_current_owner[k2-adult-policy-reject]
    assert pending_body_selects == []
E AssertionError: assert ['select prop...roposal_id=?'] == []
E Left contains 2 more items, first extra item: 'select proposal_id,proposal_version,status,operation,household_id,subject_id,session_id,turn_id,actor_subject_id,idem...son,expires_at,created_at,decided_at,decided_by_subject_id,decision_grant_id from memory_proposals where proposal_id=?'
```

The negative test additionally requires the exact current-owner denial, unconsumed
grant after rollback, pending action/proposal, zero record/authority/action-receipt
writes and byte-identical audit receipt rows. On RED these assertions follow the
failed SQL-admission assertion; on GREEN they all run and pass.

Added current-owner policy edit/reject positives to the direct consuming suite,
preserving ordinary guardian preference edit/reject. Existing six-kind approval/
replacement positives still include policy. Added actual prepared/P256 policy
rejection alongside the existing real policy approval. Those 15 focused positive
cases already passed on RED, demonstrating their setup is valid.

Additional post-body stored-kind consistency RED, still before production edits:

```text
.venv/bin/pytest -q tests/integration/memory/test_child_memory_decisions.py::test_changed_authority_denies_and_rolls_back_consumption -k proposal_kind --tb=short
2 failed, 22 deselected, 1 warning in 1.45s
```

Both K2/N1 failures: `Failed: DID NOT RAISE any of (<class 'PermissionError'>,
<class 'ValueError'>)`. A changed stored kind previously reached persistence despite
the unchanged authenticated content. The new decoded-kind comparison rejects it.

### Residual focused GREEN

```text
.venv/bin/pytest -q tests/integration/memory/test_child_memory_decisions.py::test_owner_only_content_requires_actual_current_owner tests/integration/memory/test_child_memory_decisions.py::test_edit_and_reject_exact_results tests/integration/storage/test_owner_memory_mutations.py::test_full_typed_review_all_durable_kinds_and_preference_only_edit tests/integration/memory/test_child_memory_decisions.py::test_changed_authority_denies_and_rolls_back_consumption --tb=short
67 passed, 1 warning in 36.83s
```

Exit 0. This is both RED selections plus the full pre-existing changed-authority
matrix; all first-wave child/guardian/receipt no-body assertions remain green.
The warning remains the same inherited LangChainPendingDeprecationWarning.

### Residual static checks and freeze

```text
.venv/bin/ruff check apps/core/src/tuntun_core/adapters/sqlcipher/child_memory_decisions.py apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py apps/core/src/tuntun_core/adapters/sqlcipher/memory_approval_locators.py tests/integration/memory/test_child_memory_decisions.py tests/integration/storage/test_owner_memory_mutations.py
All checks passed!
.venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/sqlcipher/child_memory_decisions.py apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py apps/core/src/tuntun_core/adapters/sqlcipher/memory_approval_locators.py tests/integration/memory/test_child_memory_decisions.py tests/integration/storage/test_owner_memory_mutations.py
5 files already formatted
.venv/bin/mypy --follow-imports=silent apps/core/src/tuntun_core/adapters/sqlcipher/child_memory_decisions.py apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py apps/core/src/tuntun_core/adapters/sqlcipher/memory_approval_locators.py
pyproject.toml: note: unused section(s): module = ['LocalAuthentication']
Success: no issues found in 3 source files
git diff --check -- apps/core/src/tuntun_core/adapters/sqlcipher/child_memory_decisions.py apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py apps/core/src/tuntun_core/adapters/sqlcipher/memory_approval_locators.py tests/integration/memory/test_child_memory_decisions.py tests/integration/storage/test_owner_memory_mutations.py
```

All exit 0; diff check has no output; strict=true comes from pyproject.toml.
No whole-test-suite typing claim. Root received freeze notice after focused GREEN
and static checks. Exact new SHA-256 values from `shasum -a 256`:

```text
7da381e12b50f2859a2183a6511096408dee9d640e61e5595de195cf44e45058  apps/core/src/tuntun_core/adapters/sqlcipher/child_memory_decisions.py
e8fae4d54c914336011e4694c9e6cc818823c1ef557287fbca2d6494529432bf  apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py
6e9ae61551b2e217dd55b56e18f56560d03c79727cf249b1f6b319d9d6412a3b  apps/core/src/tuntun_core/adapters/sqlcipher/memory_approval_locators.py
2aa3001d29c1f999172d02a133f05762a9e90442c02e15cbdecea02327d09fd0  tests/integration/memory/test_child_memory_decisions.py
4b9953020a86b45438340085211b9bd6290dc333939d57713887084ea57e8f0a  tests/integration/storage/test_owner_memory_mutations.py
```

Self-review: the original policy kind gates access independently of final_content,
so reject and edits away from policy cannot skip actual-owner admission. Approval
write restrictions still follow the exact final kind. Kind comparison, complete
claim HMAC and canonical decision binding all precede persistence. Current child,
guardian, exact original consent, consumed actor and captured evidence remain
conjunctive requirements. No remaining issue identified in this bounded correction.
Fresh covering result will follow when the running required selection completes.

### Root-requested source clarification: corrupted kind metadata

After freeze, root asked whether an already-authenticated original kind is
available before the body if the stored kind disagrees with original content.
Source inspection finds none: ChildMemoryProposalAuthority includes scope,
generations, operation, audience and target but not kind; require_proposal verifies
the complete draft/context/authority HMAC and therefore needs the body.
MemoryActionDraft forbids memory_proposal on decisions; approve/reject carry no
original content, and authenticated edited_content supplies only replacement kind.
The canonical parameter commitment binds the complete original and final content
but is opaque and cannot recover the original kind.

Consequently, the frozen correction enforces owner admission for the stored policy
kind and denies a decoded-kind mismatch before persistence, but does **not** prove
zero policy-body access if a privileged SQL mutation changes stored kind to a
non-policy value. The new stored-kind regression proves the narrower pre-write
integrity requirement in the appended brief. Satisfying a stronger corrupted-row
pre-read guarantee would require independently authenticated admission metadata or
a stricter entry scope; neither exists in the current five-file design. Root was
informed with source references and is including this named risk in final rereview.
No frozen code/test change or covering restart was made. The earlier self-review
no-remaining-issue statement is qualified by this explicit source-grounded limit.

### Residual fresh covering result

```text
.venv/bin/pytest -q tests/integration/memory tests/integration/storage/test_owner_memory_mutations.py tests/integration/storage/test_owner_profile_mutations.py --tb=short
424 passed, 1 warning in 227.99s (0:03:47)
```

Exit 0. All memory integration tests plus actual prepared/P256 owner memory and
owner profile regressions pass. The sole warning is the unchanged inherited
LangChainPendingDeprecationWarning. This run adds 29 cases to the prior 395-case
selection: 22 additional owner-only negatives, 4 current-owner policy edit/reject
positives, 1 real-P256 policy rejection, and 2 stored-kind integrity negatives.
Source and tests remained frozen throughout. No broad/full-repository suite ran.
Post-covering `git diff --check --` over the five paths plus this report exited 0
with no output. Fresh `shasum -a 256` over all five source/test files exactly matches
the residual freeze hashes above.

Status: **DONE_WITH_CONCERNS**. The bounded residual correction is implemented and
verified; the corrupted-kind pre-read limitation above remains explicitly for root
and independent rereview. No commits created, no installs or external/live actions.

## Authenticated original-kind correction after rereview v3

Read the full authenticated-kind brief, final-review-v3 and root's independent
original-kind architecture check. Root authorized a required original_kind in the
existing encrypted/authenticated frozen action, without a new schema migration,
table, signer, purpose or actor restriction. This addresses the prior corrupted-
kind limitation. ChildMemoryDecisionEvidence requires one of six durable kinds,
with no default/null/inference. Adult evidence=None remains valid; old incomplete
child envelopes fail strict parse and need fresh preparation.

The production mapper sources kind from the resolved full-HMAC-authenticated
original proposal, not final content or browser input. Canonical parameters require
equality to the original content kind before signing the existing full decision
mapping; prepared review reuses it. After consumed-grant and exact authenticated
stored-action verification, the writer compares SQL metadata kind to this frozen
original_kind before body access. Owner admission uses authenticated original kind
for policy approve/edit/reject; final-kind owner-write gates remain. Child/guardian/
original receipt, post-body HMAC/kind/parameters, targets/history/CAS, one consuming
UoW and legitimate ordinary guardian non-policy decisions remain unchanged.

### Authenticated-kind RED evidence

Before production changes:

```text
.venv/bin/pytest -q tests/integration/memory/test_child_memory_decisions.py::test_owner_only_content_requires_actual_current_owner -k preference --tb=short
12 failed, 28 deselected, 1 warning in 6.03s
```

All 12 K2/N1 × adult/stale-owner × approve/edit/reject cases change stored policy
kind to preference after preparation. Edit cases also edit away to preference.
Every case proves actual writer entry and completed grant-consumption SQL, then
fails `assert pending_body_selects == []` with one observed pending-body SELECT.
The tests also require exact denial and full grant/action/proposal/record/history/
receipt/audit rollback after the no-body assertion.

An initial unit fixture used nonexistent Sensitivity.PRIVATE, producing six setup
errors. Fixed to Sensitivity.PERSONAL before implementation; setup errors are not
claimed as RED evidence. Clean subsequent behavioral RED:

```text
.venv/bin/pytest -q tests/unit/actions/test_action_validator.py tests/unit/actions/test_parameter_binding.py tests/unit/api/test_memory_action_mapper.py tests/integration/memory/test_child_memory_decisions.py::test_constructed_original_kind_evidence_denies_before_body --tb=short
13 failed, 25 passed, 7 warnings in 3.79s
```

Failures: missing original_kind accepted (DID NOT RAISE ValidationError); three
canonical mappings omit original_kind (KeyError); three mismatched original-kind
cases do not raise PermissionError; six K2/N1 missing/invalid/substituted evidence
cases observe pending-body SELECT. These latter cases use an actual current owner,
real consumed grant and changed SQL metadata, so owner denial cannot hide the
supplied-evidence boundary. Full rollback and unchanged audits are asserted.

That RED included six serializer warnings from malformed fixture construction plus
the inherited LangChain warning. The fixture now retains nested typed commitments.
Warnings only from deliberately missing/invalid original_kind are explicitly
asserted with pytest.warns, not suppressed.

Root independently reported its root-owned test_child_memory_end_to_end.py RED:
2 failed,1 inherited warning,2.25s; actual P256 execution and authenticated stored/
prepared action equality passed, but original_kind was missing. This is root's
evidence, not my command. Its frozen test is included in my covering run.

### Authenticated-kind focused GREEN

```text
.venv/bin/pytest -q tests/unit/actions/test_action_validator.py tests/unit/actions/test_parameter_binding.py tests/unit/api/test_memory_action_mapper.py tests/integration/memory/test_child_memory_decisions.py::test_constructed_original_kind_evidence_denies_before_body tests/integration/memory/test_child_memory_decisions.py::test_owner_only_content_requires_actual_current_owner tests/integration/storage/test_owner_memory_mutations.py::test_full_typed_review_all_durable_kinds_and_preference_only_edit --tb=short
85 passed, 5 warnings in 39.83s
```

Four warnings were intentional malformed-kind serialization, subsequently made
explicit assertions. Focused rerun after that test-only change:

```text
.venv/bin/pytest -q tests/integration/memory/test_child_memory_decisions.py::test_constructed_original_kind_evidence_denies_before_body --tb=short
6 passed, 1 warning in 2.96s
```

Only inherited LangChain warning remains. Real P256 tests now assert frozen original
kind equals reviewed content.kind, covering all six kinds and policy rejection.

### Authenticated-kind generation and statics

All generation commands exit 0; Python generators are quiet:

```text
.venv/bin/python scripts/generate_schemas.py --write
.venv/bin/python scripts/generate_contract_fixtures.py --write
.venv/bin/python scripts/generate_openapi.py --write
node apps/admin/node_modules/openapi-typescript/bin/cli.js packages/contracts/openapi/admin-v1.yaml -o apps/admin/src/api/generated/admin-v1.ts
✨ openapi-typescript 7.9.1
🚀 packages/contracts/openapi/admin-v1.yaml → apps/admin/src/api/generated/admin-v1.ts [421.2ms]
```

Pre/post SHA comparison finds exactly four generated outputs changed: actions.json,
contracts.schema.json, admin-v1.yaml and admin-v1.ts (full paths below). Every other
fixture is byte-identical. No builder or handwritten generated edits.

```text
.venv/bin/python scripts/generate_schemas.py --check
.venv/bin/python scripts/generate_contract_fixtures.py --check
.venv/bin/python scripts/generate_openapi.py --check
```

All exit 0, no output. In apps/admin, `node node_modules/typescript/bin/tsc --noEmit`
exits 0 with no output. No Corepack, installation or network.

```text
.venv/bin/ruff check packages/contracts/src/tuntun_contracts/actions.py apps/core/src/tuntun_core/services/actions/parameter_binding.py apps/core/src/tuntun_core/api/memory_action_mapper.py apps/core/src/tuntun_core/adapters/sqlcipher/child_memory_decisions.py apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py apps/core/src/tuntun_core/adapters/sqlcipher/memory_approval_locators.py tests/integration/memory/test_child_memory_decisions.py tests/integration/storage/test_owner_memory_mutations.py tests/unit/actions/test_action_validator.py tests/unit/actions/test_parameter_binding.py tests/unit/api/test_memory_action_mapper.py
All checks passed!
.venv/bin/ruff format --check packages/contracts/src/tuntun_contracts/actions.py apps/core/src/tuntun_core/services/actions/parameter_binding.py apps/core/src/tuntun_core/api/memory_action_mapper.py apps/core/src/tuntun_core/adapters/sqlcipher/child_memory_decisions.py apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py apps/core/src/tuntun_core/adapters/sqlcipher/memory_approval_locators.py tests/integration/memory/test_child_memory_decisions.py tests/integration/storage/test_owner_memory_mutations.py tests/unit/actions/test_action_validator.py tests/unit/actions/test_parameter_binding.py tests/unit/api/test_memory_action_mapper.py
11 files already formatted
.venv/bin/mypy --follow-imports=silent packages/contracts/src/tuntun_contracts/actions.py apps/core/src/tuntun_core/services/actions/parameter_binding.py apps/core/src/tuntun_core/api/memory_action_mapper.py apps/core/src/tuntun_core/adapters/sqlcipher/child_memory_decisions.py apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py apps/core/src/tuntun_core/adapters/sqlcipher/memory_approval_locators.py
pyproject.toml: note: unused section(s): module = ['LocalAuthentication']
Success: no issues found in 6 source files
```

All exit 0. `git diff --check --` over the 15 paths below exits 0, no output. Typing
is scoped production strict checking, not whole-test-suite typing.

### Authenticated-kind freeze and changed paths

Root notified after focused GREEN/generation/statics. SHA-256 from `shasum -a 256`:

```text
192ef0e8cb1a60eda69aab00903c8ba38eee62bf16ad25b706a54f88f39f1e1f  packages/contracts/src/tuntun_contracts/actions.py
f7bb4249bbed7732cb32bd5ba9e95e5a8ceef4ef63ad08cbb1dac343fdb4439b  apps/core/src/tuntun_core/services/actions/parameter_binding.py
8a5b4164daf9a0a2c1f01ce63008feb92a90fa8065670b9615ece7c2b00ca888  apps/core/src/tuntun_core/api/memory_action_mapper.py
29176230fadce608b64628e4e31cd059b81110318e6d3556896a9a829fc5addf  apps/core/src/tuntun_core/adapters/sqlcipher/child_memory_decisions.py
e8fae4d54c914336011e4694c9e6cc818823c1ef557287fbca2d6494529432bf  apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py
6e9ae61551b2e217dd55b56e18f56560d03c79727cf249b1f6b319d9d6412a3b  apps/core/src/tuntun_core/adapters/sqlcipher/memory_approval_locators.py
a643a103f8bcabf61fff0a1683d3fa8d61f3edc814f115acfd4481766aeb5643  tests/integration/memory/test_child_memory_decisions.py
816ea5d263e73c0c245ee9426afcdfc195c8e6190131eaa097901bcf4a435eff  tests/integration/storage/test_owner_memory_mutations.py
e793ae838ea1332eb32ec07677f9aa78a252f2cc672ed907fe59d10175c529df  tests/unit/actions/test_action_validator.py
6fe2f96dd27d2b24ae73d3c670f47d14132e963afccfb5a1d134515ed1bbab0e  tests/unit/actions/test_parameter_binding.py
955e84445627bfce4309588a22631d4d595b2836209a32e73edd22111651c369  tests/unit/api/test_memory_action_mapper.py
3e05b88da15023fcbeac15f8423001e9666388d55a4bdd3329c4648708592e81  packages/contracts/fixtures/v1/actions.json
de06f6a79a738ae7c57d363350a5ebb62b0188a33ec0842b472dd1e6e9a10989  packages/contracts/schema/v1/contracts.schema.json
ed02991fe85d12930a46c8e1a13fd22354819a0fa8479e940aac4b7c4749ce5b  packages/contracts/openapi/admin-v1.yaml
431a26ef1bdbc6115d64c9e015d4599c54b215ed915d54fa40a8f0a981100f55  apps/admin/src/api/generated/admin-v1.ts
```

The shared loader and locator are unchanged from the previous wave; other listed
paths changed. test_parameter_binding.py is the only new source/test file. Root's
own end-to-end assertion is outside my ownership and hash list.

### Additional unit/contracts result and root-owned oracle issue

```text
.venv/bin/pytest -q tests/unit/actions/test_action_validator.py tests/unit/actions/test_parameter_binding.py tests/unit/api/test_memory_action_mapper.py tests/contract/test_v1_fixtures.py tests/contract/test_v1_types_and_ports.py tests/contract/test_strict_models.py --tb=short
1 failed, 179 passed, 1 warning in 17.13s
```

Exit 1. Sole failure: test_root_exports_registry_and_public_type_families_are_exact
at test_v1_types_and_ports.py:341 expects 184 exports, observes186. This correction
adds a field and no exports; contracts/__init__.py is untouched by this worker.
Reported to root for independent triage of this out-of-ownership oracle. All selected
action-validator/parameters/mapper/v1 fixtures/schema/strict-model cases pass. Do
not claim the complete180-case selection passes until the oracle is resolved and
fresh evidence supplied. Required all-memory covering run is still in progress.

Self-review: original kind is used only after real consumed context and exact
authenticated stored-action equality. SQL kind and replacement kind cannot override
it. Canonical equality precedes signing and all post-body checks remain. Missing
old child evidence fails closed; adult compatibility and ordinary guardian access
are preserved. No new cryptographic authority or source-worker overlap introduced.

### Authenticated-kind fresh covering result

```text
.venv/bin/pytest -q tests/integration/memory tests/integration/storage/test_owner_memory_mutations.py tests/integration/storage/test_owner_profile_mutations.py --tb=short
442 passed, 1 warning in 234.54s (0:03:54)
```

Exit 0. Includes all prior424 cases,12 corrupted policy-kind admission cases and6
constructed/substituted original-kind cases, plus root's strengthened existing
P256 authenticated-action reopen assertions. The sole warning is inherited
LangChainPendingDeprecationWarning. No source/test/generated changes during this
run, and no broad graph scanner/full repository suite was run.

Post-covering SHA-256 over all15 listed files matches the frozen values exactly.
`git diff --check --` over those15 plus this report exits0 without output.
Authenticated-kind correction status: **DONE_WITH_CONCERNS** only for the separately
reported out-of-ownership export-count oracle; no remaining implementation concern
identified in this fix. Root confirmed a separate oracle worker owns that issue.
The earlier corrupted-kind pre-read limitation is now closed by authenticated
action evidence and the SQL-observed regressions. Independent final source review
and acceptance remain root-owned. No commits created.
