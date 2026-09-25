# Child memory approved path — Task1 report

Status: DONE_WITH_CONCERNS (implementation and scoped verification complete; independent Task1 review belongs to root).

## Delivered boundary

The production action-memory registry now installs `MemoryLocalActionProvider` for
exactly approve/edit_approve/reject. It invokes `LocalMemoryProposalService.decide_in_uow`,
which delegates to the focused `SqlChildMemoryDecisionService`. The writer uses the
same real LocalAuthenticationService, consent service, encrypted action proposal
service, parameter verifier, SQL UoW, clock and audit ledger as the consuming action
coordinator. The provider does not commit or consume a second grant.

Typed `ChildMemoryDecisionEvidence` and the canonical decision parameter function
bind the exact original proposal, original child authority commitment, edited and
final content, distinct action/memory proposal IDs, prepared result ID and exact
target deadline. Passkey assurance is immutable through validation, persistence,
policy request/engine and executor. Adult drafts without evidence retain the PIN
rule; standalone adult memory decisions retain their existing behavior.

The writer verifies the actual consumed grant and exact supplied context, the
persisted pending action, current child/guardian/generations, exact original current
consent, proposal HMAC/version/expiry, and target metadata. Owner-only content checks
actual current owner authority. Six durable content kinds support create/replace;
edit and reject execute in the same coordinator transaction. Episodic creates use
one approval timestamp for the existing180-day default. Replacement preserves
finite/past/null stored expiry without selecting an old record body.

Record authority has separate final-claim and metadata HMAC purposes. Its SQL parser
is `child_memory_record_authority(tx, memory_id, memory_version)` and returns an
internal signed model only within the SQL worker. Callers serialize to JSON for the
worker handoff; no adapter allowlist was widened. History is immutable by UPDATE,
has no no-delete rule or cascade, and references memory ID rather than the mutable
current version. Migration0020 creates no backfill and preserves0019 unchanged.

Lower record insert/replace now requires an exact same-transaction internal proof
for child writes. It checks consumed-grant canonical binding bytes, persisted action
parameter key/HMAC and floor, pending action/proposal identity, exact body/result/
audience/sensitivity/sources/retention and the canonical decision parameter HMAC.
Bare ApprovedMemory or signed authority is not permission. Public child guards and
historically child-captured standalone decision guards remain closed.

## RED and focused GREEN evidence

All commands below ran from this linked worktree with the existing `.venv`; no
dependency installation, Git write, credential access, listener or live system use.

1. Initial actual production-stager/provider RED:

   `.venv/bin/pytest -q tests/integration/memory/test_child_memory_decisions.py`

   `2 failed`: both K2/N1 claims staged through real provider provenance, then
   `registry.get("memory.approve")` raised `action_provider_not_registered`.
   After wiring the actual provider: `2 passed`.

2. Real coordinator consumption/write test:

   `.venv/bin/pytest -q tests/integration/memory/test_child_memory_decisions.py -k real_coordinator --tb=short`

   Initial integration caught the wrong action FK target (`action_proposals.proposal_id`);
   corrected to existing `action_proposals.id`. Then `2 passed` with a real consumed
   grant, terminal memory proposal, record, version authority and action receipt.

3. Bare lower-helper RED:

   `.venv/bin/pytest -q tests/integration/memory/test_child_memory_decisions.py -k lower_writer --tb=short`

   `2 failed (DID NOT RAISE)`, followed by same-UoW proof enforcement. The subsequent
   six-kind/lower/guardian subset passed16 tests.

4. Root-identified exact lower-proof substitution RED:

   `.venv/bin/pytest -q tests/integration/memory/test_child_memory_decisions.py -k constructed_lower --tb=short`

   `6 failed (DID NOT RAISE)` for content, result ID and binding substitutions under
   a real consumed grant. Exact stored binding/parameter and final-memory checks
   fixed these. A parameter-commitment substitution was also added; final same
   command: `8 passed,78 deselected`.

5. Replacement/retention/household_all/CAS/persistence subset:

   `.venv/bin/pytest -q tests/integration/memory/test_child_memory_decisions.py -k 'deadline or household_all or races or persistence' --tb=short`

   `18 passed,52 deselected`. The later explicit idempotent action-stage retry plus
   actual writer against frozen0020 were checked with:

   `.venv/bin/pytest -q tests/integration/memory/test_child_memory_decisions.py -k 'persistence or real_coordinator' --tb=short`

   `4 passed,80 deselected`.

## Covering memory batch

```text
.venv/bin/pytest -q tests/unit/memory/test_child_authority.py tests/integration/memory/test_child_memory_decisions.py tests/integration/memory/test_child_memory_proposal_authority.py tests/integration/memory/test_child_memory_consent_revocation.py tests/integration/memory/test_sql_memory.py --tb=short
304 passed,1 warning in141.74s
```

This covers real provider staging/provenance, real ConsentService currentness,
credential-boundary seeded approval grants with real coordinator consumption,
all six kinds/create/replace/edit/reject, actual-owner-only policy kinds, exact
original receipts, PIN/recovery/child/other-adult denial, generation/expiry/HMAC/
content/floor tampering, immutable history, retention, result collision/CAS,
replacement no-body SQL observation, and audit failure after observed real consumed
grant SQL. The failure injection observes the consumed database row, the authority
insert and then raises at decision audit; all writes and consumption roll back.

After this batch only focused test strengthening was added: explicit stage retry and
parameter-commitment substitution (the focused4/8-pass results above). Production
source was unchanged.

Approval grants in these core tests are explicitly credential-boundary fixtures,
not proof of WebAuthn. Consent signing/currentness and action provenance/staging,
encrypted persistence, coordinator, provider, consumption and audit are real.
The provider-response fixture deliberately seeds a production-signed response
receipt while excluding its unrelated provider-call graph, as documented in the
accepted capture fixture. Authority-table foreign keys are checked independently.

## Delegated component verification

- Assurance: `child-memory-assurance-implementation-report.md`:13 initial RED,
  focused83 GREEN, related action/policy216 GREEN; six production files strict mypy,
  Ruff and format clean. Root reports independent component review Approved.
- Migration/package: `child-memory-record-packaging-report.md`:7 migration RED and
 1 missing package-mapping RED; focused27 GREEN; selected storage/package/head/
  deploy/security113 GREEN. Migration strict typing/Ruff/format clean. Historical
  feature revision constants preserved; only actual current-head expectations changed.
- Root's owner-passkey issuance seam is separately owned and verified; this report
  does not claim Task3 ceremony/mapper completion.

## Generated outputs and contract checks

Normal local generators were used, not handwritten generated patches:

```text
.venv/bin/python scripts/generate_schemas.py --write
.venv/bin/python scripts/generate_contract_fixtures.py --write
.venv/bin/python scripts/generate_openapi.py --write
```

Their three `--check` commands returned0. The closed registry is sorted and now133
models, with24 action models and51 schema-only fixture models. Initial contract
verification found the expected outdated count/order/OpenAPI drift; all four
failures were repaired, and the focused registry/partition/CLI recheck passed6.
The initial146-case contract run had139 passes,3 skips and those4 repaired failures;
it was not redundantly repeated in full.

Outputs: `packages/contracts/schema/v1/contracts.schema.json`, the generator-owned
`packages/contracts/fixtures/v1` directory, `packages/contracts/openapi/admin-v1.yaml`,
and `apps/admin/src/api/generated/admin-v1.ts`.

The pnpm shim initially hit a forbidden Corepack cache mkdir before download/install.
Root located the already-installed CLI; the successful commands from `apps/admin` were:

```text
node node_modules/openapi-typescript/bin/cli.js ../../packages/contracts/openapi/admin-v1.yaml -o src/api/generated/admin-v1.ts
node node_modules/typescript/bin/tsc --noEmit
```

Both returned0; no installation or network fallback was used.

## Main writer changed files

- `packages/contracts/src/tuntun_contracts/actions.py`, `__init__.py`
- `apps/core/src/tuntun_core/services/memory/child_authority.py`
- `apps/core/src/tuntun_core/services/actions/parameter_binding.py`
- New `apps/core/src/tuntun_core/services/actions/providers/memory.py`
- New `apps/core/src/tuntun_core/adapters/sqlcipher/child_memory_decisions.py`
- `apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py`, `memory_repository.py`
- `apps/core/src/tuntun_core/bootstrap/action_memory.py`
- New `tests/integration/memory/test_child_memory_decisions.py`
- `tests/unit/memory/test_child_authority.py`, `tests/contract/test_v1_fixtures.py`
- `scripts/contract_fixture_builders.py` and generated outputs above
- This report; delegated file lists are exact in their two reports.

## Final statics, self-review and freeze

Ruff check passed and format check reported13 main-owned Python files already
formatted. `git diff --check` for main-owned source/tests was clean. Strict production
typing command:

```text
.venv/bin/mypy --follow-imports=silent apps/core/src/tuntun_core/adapters/sqlcipher/child_memory_decisions.py apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py apps/core/src/tuntun_core/services/actions/providers/memory.py apps/core/src/tuntun_core/services/memory/child_authority.py apps/core/src/tuntun_core/services/actions/parameter_binding.py apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py apps/core/src/tuntun_core/bootstrap/action_memory.py packages/contracts/src/tuntun_contracts/actions.py
Success:no issues found in8 source files
```

Mypy emitted only the existing unused LocalAuthentication override note. Tests retain
the inherited LangChainPendingDeprecationWarning from langgraph/checkpoint/base:17;
it was not hidden or resolved through dependency changes.

Self-review verified proposal/action/actor separation, exact current-owner semantics,
original receipt identity rather than rebinding to a newer receipt, class membership
rather than K2/N1 equality, scalar/JSON SQL worker transport, no old body reads,
purpose-separated HMACs, one coordinator consume/commit and rollback boundaries.
Root's lower-proof concern was reproduced before fixing and explicitly retested.

SOURCE/TEST/GENERATED FREEZE: all main-owned Task1 files are frozen after the checks
above. The assurance and migration workers are also frozen. No commits were made;
the inherited dirty worktree was preserved. Root owns independent Task1 review,
combined final verification and subsequent Task2/Task3 implementation.

Remaining concerns: full repository suite and an isolated wheel build were not run
under this bounded brief. Existing build/hatchling modules were unavailable; the
packaging worker stopped without installing. Package mapping/head smoke-source tests
passed. This is Task1 only: shared authorized projection, opaque prepared handles,
real WebAuthn approval, browser delivery and physical acceptance remain outside this
completion claim.

## V2 bounded core review fix — actual lower-helper arguments

Independent core review in `child-memory-core-writer-task-review.md` found that the
lower replacement proof covered `memory.memory_id`, while the helper could mutate
its independent `memory_id` argument. The review also required binding the actual
helper operation and expected version. The earlier freeze was reopened only for
this bounded finding; no migration, contract, service, generator or other production
file was changed in this wave.

RED command:

```text
.venv/bin/pytest -q tests/integration/memory/test_child_memory_decisions.py -k lower_helper_binds --tb=short
8 failed,2 passed,86 deselected,1 inherited warning in7.77s
```

With real staged/provenanced decisions and real consumed grants, both K2 and N1
accepted another row as the replacement target, accepted a create decision through
the replacement helper, and accepted boolean `True` as version1. A replace decision
sent to the insert helper reached SQL's unique-key failure instead of authority
denial. Ordinary mismatched integer versions were already denied (the2 RED-run
passes); the new tests preserve that negative case too.

The minimal fix in `memory_repository.py` passes the helper's actual operation,
target and expected version to `_require_child_write_proof`, which compares all
three to the exact persisted proposal before mutation. `_replace_memory_record`
also rejects an actual target different from `memory.memory_id`, non-UUID target,
non-exact integer version (including bool) or nonpositive version before proceeding.
All prior consumed-grant, canonical parameter, record-content, retention and
transaction checks remain in place. Insert explicitly requires a create decision;
replace explicitly requires the exact replacement decision.

Focused negative plus six-kind valid create/replace GREEN:

```text
.venv/bin/pytest -q tests/integration/memory/test_child_memory_decisions.py -k 'lower_helper_binds or all_six' --tb=short
22 passed,74 deselected,1 inherited warning in35.15s
```

The tests assert unchanged stored records and rolled-back grant consumption after
each denied substitution. Covering the entire core decision file plus selected
adult repository/legacy compatibility paths:

```text
.venv/bin/pytest -q tests/integration/memory/test_child_memory_decisions.py tests/integration/memory/test_sql_memory.py::test_memory_repository_replaces_and_soft_deletes_with_bound_auth tests/integration/memory/test_sql_memory.py::test_memory_repository_replacement_honors_explicit_expiry_deadline tests/integration/memory/test_sql_memory.py::test_memory_proposal_service_applies_replace_and_delete_decisions_atomically tests/integration/memory/test_sql_memory.py::test_memory_repository_persists_all_seven_kinds_and_filters_expiry --tb=short
102 passed,1 inherited warning in95.72s
```

V2 statics:

```text
.venv/bin/ruff check apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py tests/integration/memory/test_child_memory_decisions.py
All checks passed!
.venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py tests/integration/memory/test_child_memory_decisions.py
2 files already formatted
.venv/bin/mypy --follow-imports=silent apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py
Success:no issues found in1 source file
git diff --check -- apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py tests/integration/memory/test_child_memory_decisions.py
exit0
```

The inherited LangChain warning and existing unused mypy override note remain as
previously documented. Exactly two source/test files plus this report changed in
the wave. No other interfaces changed; no migration changes, Git writes, installs
or live actions were performed.

V2 SOURCE/TEST FREEZE: refrozen after102 covering passes and the statics above.
Ready for the independent v2 core rereview; the full Task1 gate remains with root
until core and migration rereviews are both approved. Earlier Task2/Task3 and
full-suite/wheel limitations are unchanged.
