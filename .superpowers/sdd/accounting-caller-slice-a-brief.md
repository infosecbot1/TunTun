# Accounting constructor callers — source-only slice a

2026-09-23. This is a mechanical dependency-wiring slice of the active authentic
revocation accounting repair. The implementation author owns production, shared
helper source, and all Python/SQL runtime. Root has explicitly transferred only
the paths below to this worker until handoff.

## Exact ownership

- tests/integration/actions/test_action_repository.py
- tests/integration/actions/test_external_execution.py
- tests/integration/data_lifecycle/test_export_delete.py
- tests/integration/faults/state_boundary_support.py
- tests/integration/identity/test_enrollment_sql.py
- tests/integration/identity/test_local_authentication.py
- tests/integration/identity/test_profile_consent_migration.py
- tests/integration/memory/test_child_memory_proposal_authority.py
- tests/integration/storage/test_child_trial_consent.py
- tests/integration/storage/test_enrolled_face_templates.py
- tests/integration/storage/test_family_consent_release_runtime.py
- tests/integration/storage/test_owner_approval_evidence_producers.py

Also own only your report
`.superpowers/sdd/accounting-caller-slice-a-report.md`, review diff
`.superpowers/sdd/accounting-caller-slice-a-review.diff`, and immutable
before copies under
`.superpowers/sdd/accounting-caller-slice-a-before/` (repository-relative
paths). Preserve the actual dirty pre-edit bytes with apply_patch BEFORE changing
any existing path and verify copy/source hash equality. Never overwrite an
existing before copy.

No production or other test files, shared helper, ledgers, Git writes, installs,
worktree creation, Python/application imports, pytest, static tools, SQL, Node,
network, external services, real state, devices, or child agents. All file writes,
including reports/diffs/copies, use apply_patch. Shell reads, hashes, rg and
read-only diff commands are allowed. This is not runtime verification.

## Exact transformation

The stable helper is already present in `tests/identity_support.py`:
`build_test_task1_accounting_factory(engine, clock, keys) -> (AsyncUnitOfWorkFactory, BudgetGuard)`.
Read its actual source and the full builder signature in bootstrap/container.py.
The helper creates the base factory, one authentic synthetic BudgetGuard with
signed pricing evidence and explicit synthetic catalog/reviews, then immutably
registers the provider_calls/budget_reservations facades before first UoW.

For every full `build_task1_identity_container(...)` in your owned paths:
1. Find its actual factory construction. For full-identity paths replace the
   existing `build_task1_sqlcipher_uow_factory(engine, clock, keys)` use with
   tuple-unpack from the new helper, naming both factory and guard.
2. Pass `budget_guard=<that exact factory's returned guard>` into the full
   identity builder. Preserve clock/key objects, all other keyword arguments,
   authority assertions, and lifecycle cleanup.
3. Add or update imports from tests.identity_support, removing the original
   base-factory import only if no remaining base-only use needs it.
4. Handle reopened/peer factories explicitly: each gets its own matching guard.
   Never reuse a guard bound to another factory, inject a fake, attach an ad hoc
   attribute, or retrieve a guard by private-facade access.
5. Leave factory-only repository tests on the base builder if they do not
   construct full identity. Do not globally replace all factory calls or alter
   test assertions to hide authority requirements.

If a path builds a full identity runtime after its first UoW, or its factory
comes from outside the owned path, report the exact boundary rather than install
facades late or widen scope. A negative test intentionally checking absent
facades/invalid construction needs careful preservation of its target failure:
report such cases if the intended exact setup is unclear.

## Handoff

No tests or static checks in this lane: the primary accounting author will run
the combined affected gates when these files are frozen. Report exact paths,
before/final SHA-256, relevant caller inventory, any unresolved cases, and this
source-only limit. Produce the exact dirty-before diff via apply_patch, not a
whole HEAD diff. Freeze paths on completion and return a short status/report path.
