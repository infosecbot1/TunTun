# Child approved path — Task1 root verification

Date: 2026-09-20. Scope: the core writer/record authority/assurance integration and
the separately reviewed owner-factor prerequisite. This is not acceptance of the
three-task increment, provider recall, installed-wheel readiness or home delivery.

The preceding user-status turn changed no implementation. Root revalidated its
remaining production-wiring test failure and resumed a bounded correction rather
than repeating the status report or declaring an external blocker.

## Integration failure and correction

The earlier selected SQL run reported **150 passed, 1 failed in36.86s**. Its only
failure was the production registry exact-set oracle omitting the newly required
memory.approve/edit_approve/reject actions. A fresh root reproduction during the
status turn failed in0.81s with precisely those three extra registry entries.

The bounded implementer traced the production registration, reproduced the failure,
updated the exact set without weakening equality, and added real provider/shared
proposal-service/receipt-factory identity assertions. Its complete production
wiring file passed35 tests in12.12s. See child-memory-wiring-oracle-report.md and
the wiring-oracle-v1 incremental review package. Independent task review is a
separate gate; it is not presumed from the test result.

## Fresh root verification after component V2 repairs

Commands used the existing repository .venv; no installation or live systems.

```text
.venv/bin/python -m pytest -q tests/unit/actions tests/unit/policy tests/contract/test_v1_fixtures.py --tb=short
250 passed, 1 warning in18.27s

.venv/bin/python -m pytest -q tests/unit/memory/test_child_authority.py tests/integration/storage/test_child_memory_record_authority_migration.py tests/integration/memory/test_child_memory_decisions.py --tb=short
195 passed, 1 warning in64.30s

.venv/bin/python -m pytest -q tests/integration/identity/test_production_container_wiring.py::test_production_container_builds_against_head_migrated_sqlcipher_database tests/integration/identity/test_production_container_wiring.py::test_production_container_exposes_action_memory_runtime_and_facades --tb=short
2 passed, 1 warning in0.94s
```

These are447 distinct root cases. The complete child-decision file, not only the
earlier selected cases, is included. Do not call the earlier150/1 invocation green.
All runs retain the installed LangChainPendingDeprecationWarning at
langgraph/checkpoint/base/__init__.py:17 about the future allowed_objects default.
No warning filter was added.

Ruff check and format --check passed all35 Python files in the union of the four
component hash manifests (core-writer-v2, record-packaging-v2, assurance-v1 and
owner-assurance-v1). The wiring implementer separately passed its one edited file.
Root strict mypy (configured strict, --follow-imports=silent) passed16 source files:
child_memory_decisions, memory_repository, providers/memory, child_authority,
parameter_binding, local_memory, bootstrap/action_memory, contracts/actions,
assurance, validator, policy_requests, executor, policy/engine, contracts/policy,
owner_passkeys and migration0020. The existing unused LocalAuthentication mypy
override note remains; this is not whole-repository/test-helper typing acceptance.

All three Python generator drift checks passed in one && chain:
scripts/generate_schemas.py --check; scripts/generate_contract_fixtures.py --check;
scripts/generate_openapi.py --check. Admin TypeScript tsc --noEmit passed. The
existing direct openapi-typescript7.9.1 CLI regenerated admin-v1.ts under
/private/tmp/tuntun-child-ts-final.zYtvO4 and cmp confirmed exact tracked-byte match.
No Corepack, package download or dependency modification was used by root.

## Cross-component review closure

Core-writer V2 and migration/packaging V2 independent rereviews are Approved with
no remaining Critical/Important findings. Assurance and owner-factor components
were already independently Approved. The missing assurance warning text was added
to its report; the warning itself is retained as inherited dependency debt.

Root directly checked the current-owner method left outside the core review:
SqlProfileRepository.require_current_owner_guardian_generation joins the canonical
current_owner_authority to the same-household subject, requires owner class,
active/unrevoked state and owner_generation == subject.authority_generation.
The child writer invokes it for procedural/relational/policy after the current
child/guardian/receipt checks. Owner class alone is not the authority check.

The core persistence/row-only assurance-downgrade cases are covered by the fresh
full child-decision file. Exact typed contracts and generated drift are covered
by the core review plus fresh contract suite and generator checks. Task2 shared
read enforcement and Task3 real prepared/passkey issuance remain genuine work,
not review concerns silently treated as already implemented.

The available environment still lacks build/hatchling; source package/head
inventory tests are not actual built/installed-wheel proof. That unavailable
distribution validation remains explicitly outside the source integration gate.

## Preservation

All53 unique frozen component file hashes matched before these runs. Global
child-memory-approved-path baseline remains217 dirty paths; audit now reports
197 prior paths byte-identical,20 intended overlaps and34 newly dirty paths,
251 total. HEAD remains f779ee813929fdcf142d4adc681d2704c83f3a09, index empty;
git diff --check passed. The Task2 four intentionally RED projection cases are
present but not part of these GREEN suites. No whole-tree-green claim is made.

No Git writes, installed database/keys, listener/browser/service activation,
provider calls, robot/SSH, VPN changes or physical/home acceptance occurred.

## Final Task1 gate

Independent wiring-oracle review is now Spec Compliant / Quality Approved, no
Critical/Important findings. The separate root offline guest rehearsal command
`.venv/bin/python -m pytest -q tests/integration/test_installed_guest_ptt_offline.py --tb=short`
passed1 case in7.93s with the same inherited warning. Root total is448 distinct
selected cases; this synthetic rehearsal does not establish live readiness.
All54 unique component-plus-oracle hashes matched after verification. Task1 source
integration is accepted for Tasks2/3 to proceed; the entire increment stays open.
