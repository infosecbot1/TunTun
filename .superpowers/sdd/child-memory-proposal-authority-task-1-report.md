# Child memory proposal authority Task 1 report

Status: DONE

## Outcome

Implemented the bounded pending-proposal authority capture increment. The real
production `AssistantProposalStager` path now captures the exact current K2/N1
profile generation, primary guardian relation, and HMAC-verified durable-memory
consent receipt in the same SQLCipher unit of work as the pending proposal. The
frozen draft, proposal context, and complete authority snapshot are authenticated
with the existing action-parameter key and purpose
`memory.child.proposal.authority.v1`.

This remains persistence integrity, not consent provenance or guardian approval.
No final child-memory record writer, approval UI, read policy, or record-authority
table was added.

## TDD RED

The new positive integration test uses a disposable private SQLCipher database,
the production identity container and `ConsentService`, a real HMAC-valid typed
receipt, the production action-memory builder, actual provider-receipt verification,
the actual current-turn mapper, and `AssistantProposalStager.stage`.

After correcting two test-fixture setup errors (missing provider-receipt FK fixture
scope and an undersized synthetic encrypted label), the recorded pre-implementation
RED command was:

```text
.venv/bin/python -m pytest -q tests/integration/memory/test_child_memory_proposal_authority.py --tb=short
```

Observed:

```text
2 failed, 1 warning in 1.14s
sqlalchemy.exc.OperationalError: no such table: memory_proposal_child_authorities
```

Both parameterized K2/N1 cases reached the real staging path and failed for the
intended absent authority table, not an import, fixture, or unrelated error.

The packaging worker independently recorded its expected RED in
`.superpowers/sdd/child-memory-proposal-authority-packaging-report.md`:
`1 failed, 7 passed` because the 0019 force-include mapping was absent.

## GREEN verification

Focused child integration matrix:

```text
.venv/bin/python -m pytest -q tests/integration/memory/test_child_memory_proposal_authority.py --tb=short
34 passed, 1 warning in 11.61s
```

Coverage includes both child classes, real positive capture, zero record writes,
missing/expired/revoked/bad-HMAC consent, inactive guardian, generation drift,
working/private/adults/delete draft denial, direct create/replace/delete/decide
closure, stored-target classification, missing/tampered/changed retry evidence,
expired-new zero rows, and caller rollback of proposal plus authority row.

Migration behavior:

```text
.venv/bin/python -m pytest -q tests/integration/storage/test_child_memory_proposal_authority_migration.py --tb=short
3 passed, 1 warning in 0.83s
```

This covers 0018-to-0019 preservation/no backfill, empty downgrade, and refusal to
erase populated authority evidence.

Combined requested memory/migration/provider regression:

```text
.venv/bin/python -m pytest -q tests/integration/memory/test_child_memory_proposal_authority.py tests/integration/memory/test_sql_memory.py tests/integration/storage/test_child_memory_proposal_authority_migration.py tests/integration/storage/test_migrations.py tests/unit/providers/test_output_validator.py --tb=short
235 passed, 1 warning in 46.49s
```

Production wiring and audited export fixture compatibility:

```text
.venv/bin/python -m pytest -q tests/integration/identity/test_production_container_wiring.py::test_production_container_exposes_action_memory_runtime_and_facades tests/integration/data_lifecycle/test_export_delete.py -k 'test_production_container_exposes_action_memory_runtime_and_facades or sql_memory_export_requires_guardian_and_child_durable_consent or sql_profile_export_final_body_revalidation_rechecks_child_consent or profile_export_memory_body_authorization_uses_detached_child_consent or sql_profile_export_child_memory_requires_current_guardian_consent' --tb=short
5 passed, 71 deselected, 1 warning in 2.29s
```

Static verification:

```text
.venv/bin/python -m ruff check <all 10 implementation-owned changed Python files>
All checks passed!

.venv/bin/python -m ruff format --check <all 10 implementation-owned changed Python files>
10 files already formatted

.venv/bin/python -m mypy --strict apps/core/src/tuntun_core/services/memory/child_authority.py apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py
Success: no issues found in 3 source files

git diff --check -- <implementation-owned paths>
exit 0, no output
```

Every pytest run emitted the one inherited third-party
`LangChainPendingDeprecationWarning`; no new warning was introduced.

Additional delegated verification is recorded in:

- `.superpowers/sdd/child-memory-proposal-authority-packaging-report.md`:
  8 package/head tests plus the exact graph-link test passed; Ruff passed.
- `.superpowers/sdd/child-memory-proposal-authority-unit-report.md`:
  43 real-HMAC canonical binding/tamper cases passed; Ruff passed.

No install, dependency download, listener, provider call, live app, installed
database, credential, Keychain, SSH, robot, recording, VPN, commit, staging, merge,
or push operation was performed.

## Changed files

Implementation/runtime:

- `apps/core/migrations/versions/0019_child_memory_proposal_auth.py`
- `apps/core/src/tuntun_core/services/memory/child_authority.py`
- `apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py`
- `apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py`
- `apps/core/src/tuntun_core/bootstrap/action_memory.py`

Behavior/migration/compatibility tests:

- `tests/integration/memory/test_child_memory_proposal_authority.py`
- `tests/integration/storage/test_child_memory_proposal_authority_migration.py`
- `tests/integration/memory/test_sql_memory.py`
- `tests/integration/data_lifecycle/test_export_delete.py`
- `tests/integration/identity/test_production_container_wiring.py`
- `tests/unit/memory/test_child_authority.py` (delegated focused integrity tests)

Packaging/current-head inventory (delegated, separately reported):

- `apps/core/pyproject.toml`
- `Makefile`
- `tests/unit/test_package_smoke.py`
- `tests/security/test_scenario_guard.py`
- `tests/security/test_identity_negative_reachability.py`
- `tests/integration/deploy/test_core_macos_lifecycle.py`
- `tests/integration/storage/test_owner_action_sessions.py`
- `tests/integration/storage/test_migrations.py`
- `tests/integration/storage/test_durable_face_liveness.py`
- `tests/integration/storage/test_enrolled_face_templates.py`

## Self-review

- New proposal and authority inserts are one caller-owned transaction; there is no
  nested unit of work or commit. Immutable primitive snapshots cross worker calls.
- Retry verification authenticates the original draft/context/snapshot, checks
  current authority, and never updates capture time or commitment.
- The commitment comparison checks exact algorithm and key ID and uses
  constant-time digest comparison; recomputation fixes the purpose.
- Child direct writes and legacy decisions deny before record mutation or proposal
  status transition. Replacement policy is based on the stored target, not the
  caller-supplied subject.
- Adult staging, decisions, record mutation, and accepted expiry behavior remain
  covered by the 58-test memory suite.
- Child read/export fixtures now use explicitly named raw-SQL legacy fixture helpers;
  they are not represented as successful public approval paths.
- The migration enforces integer storage classes/ranges, child class/audience/
  operation and target-pairing invariants, UUID/time/JSON shape, compatible foreign
  keys, and populated downgrade refusal. It adds no append-only retention trigger.
- No new guardian subject-authority generation or K2-to-N1 reapproval policy was
  introduced.

No known correctness issue remains within this bounded increment. Follow-on work is
still required for real action-backed guardian approval, record authority, recall/
export enforcement, reapproval, and consent-revocation cancellation.

## Review fix wave — 2026-09-20

Status: DONE. Source and tests frozen after the final covering run below. This
section supersedes the earlier evidence gaps identified by the independent Task 1
review; it does not expand pending proposal capture into child-memory approval.

Changed paths in this fix wave only:

- `apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py`
- `tests/integration/memory/test_child_memory_proposal_authority.py`
- `tests/integration/storage/test_child_memory_proposal_authority_migration.py`
- This appended Task 1 report.

### Production fixes and observed RED/GREEN

The historical class remains inside the original HMAC verification. Current
authority equality now excludes `child_profile_class` along with capture time
and commitment, allowing K2-to-N1 and N1-to-K2 with otherwise unchanged authority.
Both class-transition regressions first established acceptance of the original
receipt by the actual current-consent verifier, then reached the defective
stored/current comparator. Their `finally` assertions proved every proposal,
authority, and record column unchanged even on RED.

```text
.venv/bin/python -m pytest -q tests/integration/memory/test_child_memory_proposal_authority.py -k class_transition --tb=short
RED:   2 failed, 34 deselected, 1 warning in 1.15s
       Both failed at _require_current_stored_child_authority:
       PermissionError: child memory proposal authority changed
GREEN: 2 passed, 34 deselected, 1 warning in 0.89s
```

Inspection also found that current adult classification skipped stored child
authority validation on retry. The controller authorized the bounded additional
fix: a retry through the adult branch denies when the original proposal has child
authority evidence. Ordinary adult proposals with no child authority continue to
retry unchanged. No policy, schema, worker adapter, or authority-model expansion
was needed.

```text
.venv/bin/python -m pytest -q tests/integration/memory/test_child_memory_proposal_authority.py -k 'cannot_bypass_authority' --tb=short
RED: 2 failed, 70 deselected, 1 warning in 1.29s
     Both failed with DID NOT RAISE PermissionError.

.venv/bin/python -m pytest -q tests/integration/memory/test_child_memory_proposal_authority.py -k 'cannot_bypass_authority or ordinary_adult_retry or production_envelope' --tb=short
GREEN: 6 passed, 66 deselected, 1 warning in 2.41s
```

### Completed boundary evidence

- Both allowed class transitions retain every original proposal/authority field,
  including the historical class, capture time, and commitment. Altering only the
  stored historical class fails the actual original-envelope HMAC check.
- An unchanged retry after advancing the shared capture clock by one minute,
  within draft validity, preserves every stored column byte-for-byte.
- New consent receipts pass through real `ConsentService.grant`, real action
  parameter HMAC verification, real receipt signing/persistence, and real
  `require_current` verification. Receipt-only replacement, changed guardian
  relationship generation, and replacement guardian ID each then fail retry with
  the exact `child memory proposal authority changed` error and unchanged rows.
- An isolated child authority-generation change retains the valid original
  receipt and guardian generation, passes actual current-consent verification,
  and fails specifically at frozen authority comparison.
- Wrong-household and ineligible current guardians deny at their intended staging
  boundaries, in addition to the prior inactive-guardian and consent negatives.
- A real mapped draft is reconstructed strictly as an internal replacement.
  Matching target succeeds; missing, deleted, wrong-child, wrong-household, and
  stale-version targets fail at exact target validation. A SQL execution observer
  rejects any target query beyond the metadata-only household/subject/version
  projection. Every denial preserves all target/proposal/authority columns; the
  successful stage also preserves the legacy target exactly. Raw target rows are
  explicitly historical fixture SQL, never evidence of successful child approval.
- Positive staging asserts zero memory records and zero authentication grants.
- An exception raised in the caller UoW after observing both inserted rows causes
  automatic rollback; all three tracked tables match their pre-attempt state.
  The original explicit rollback and accepted expiry checks remain in place.
- The 0018-to-0019 upgrade now seeds both adult and legacy-child records and
  pending replacement proposals, compares every before/after column, and asserts
  zero authority backfill. Empty/populated downgrade checks remain unchanged.

### Worker-boundary adjudication

The initial attempted direct return of the internal
`AuthenticatedChildMemoryProposalAuthority` through `run_sync` was rejected by
the existing worker boundary (two failures). The controller inspected the actual
production flow: that internal BaseModel is only used inside `stage_in_tx`;
production returns the registered `MemoryProposal` contract. Raw internal-model
crossing is intentionally unsupported. The earlier fix brief's direct-crossing
wording was over-prescriptive, and no adapter allowlist or public-contract change
was authorized or made.

The completed test calls the actual production authority-row parser and actual
HMAC verifier inside `run_sync`, returns immutable serialized JSON, and strictly
reconstructs the authenticated internal type after UoW closure. It recursively
checks that all envelope members are frozen models or detached scalar data and
proves assignment to the envelope and nested commitment fails. It also obtains
the actual production `MemoryProposal` result across `run_sync`, verifies its
exact typed draft, and proves both returned contract levels are immutable. No
test dictionary stands in for the production envelope; no unused production
reader was added.

One additional early iteration used a schema-invalid ineligible-guardian fixture;
it was corrected to a schema-valid current guardian with a child profile. That
setup failure is not claimed as production RED evidence. The combined early
iteration reported `4 failed, 44 passed, 1 warning in 17.18s`; all four are
resolved by the adjudicated worker test and corrected fixture.

### Final verification

```text
.venv/bin/python -m pytest -q tests/integration/memory/test_child_memory_proposal_authority.py tests/integration/storage/test_child_memory_proposal_authority_migration.py tests/integration/memory/test_sql_memory.py tests/unit/memory/test_child_authority.py --tb=short
176 passed, 1 warning in 45.00s

.venv/bin/ruff check apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py tests/integration/memory/test_child_memory_proposal_authority.py tests/integration/storage/test_child_memory_proposal_authority_migration.py
All checks passed!

.venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py tests/integration/memory/test_child_memory_proposal_authority.py tests/integration/storage/test_child_memory_proposal_authority_migration.py
3 files already formatted

.venv/bin/python -m mypy --strict apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py
pyproject.toml: note: unused section(s): module = ['LocalAuthentication']
Success: no issues found in 1 source file
```

Additional focused iteration evidence, included in the final coverage rather than
counted again:

```text
.venv/bin/python -m pytest -q tests/integration/memory/test_child_memory_proposal_authority.py -k 'replacement_stage or exception_after or guardian_ineligible' --tb=short
16 passed, 46 deselected, 1 warning in 5.13s

.venv/bin/python -m pytest -q tests/integration/memory/test_child_memory_proposal_authority.py -k real_replacement_consent --tb=short
6 passed, 62 deselected, 1 warning in 2.98s

.venv/bin/python -m pytest -q tests/integration/memory/test_child_memory_proposal_authority.py -k 'not production_envelope' --tb=short
66 passed, 2 deselected, 1 warning in 25.47s

.venv/bin/python -m pytest -q tests/integration/storage/test_child_memory_proposal_authority_migration.py --tb=short
3 passed, 1 warning in 0.94s
```

All pytest warnings above are the inherited
`LangChainPendingDeprecationWarning`; output is not described as pristine. The
existing unused mypy override note remains. Ruff formatting was applied to the
two edited test files before their final checks.

### Limits and preservation

Consent setup uses an explicitly synthetic consumed-passkey `AuthContext` at the
credential boundary, following the existing real-consent integration pattern and
the controller's express adjudication. WebAuthn ceremony/grant consumption is not
verified by these tests. Receipt creation/currentness and parameter commitments
are real. No synthetic child-memory approval or allow-child path was added.

Only private synthetic SQLCipher and in-process tests were used. No Git writes,
dependency installation/change, live apps/listeners/browser subprocess tests,
installed databases/Keychain/credentials, provider calls, SSH, robot, recording,
or VPN actions occurred. Packaging files and unit helper tests were untouched.
Prior unrelated changes and accepted expiry behavior were preserved. There is no
remaining concern within this bounded fix wave; follow-on child approval, record
authority, and read/export policy work remain outside this result.
