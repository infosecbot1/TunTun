# Accounting caller gate corrections — 2026-09-23

Status: SOURCE-CORRECTED / returned to accounting runtime owner. No root Python,
SQL, imports, pytest, Ruff or mypy runs. Full gates must be rerun; failures are
not waived as unrelated. Root preserved every production check and test control.

## A gate: two failures

Author terminal c00f49, session88348, exit1: 450 passed / 2 failed in226.77s.
Exact command (author supplied):

```text
.venv/bin/python -m pytest tests/integration/actions/test_action_repository.py tests/integration/actions/test_external_execution.py tests/integration/data_lifecycle/test_export_delete.py tests/integration/identity/test_enrollment_sql.py tests/integration/identity/test_local_authentication.py tests/integration/identity/test_profile_consent_migration.py tests/integration/memory/test_child_memory_proposal_authority.py tests/integration/storage/test_family_consent_release_runtime.py tests/integration/storage/test_enrolled_face_templates.py tests/integration/storage/test_owner_approval_evidence_producers.py tests/integration/storage/test_child_trial_consent.py -q -m 'not live_cloud and not reachy_hardware' --tb=short
```

1. `test_enrolled_face_templates.py::test_reader_scope_filters_and_operations_do_not_write`
   hardcoded migration0021 even though its fixture upgrades to current head0022.
   The identical hardcoded assertion exists in captured A baseline (27e63a).
   Root source-read full-head fixture and0022 migration (1b85ce), then after
   explicit single-file ownership transfer replaced only this assertion with
   exact captured-before vs after revision equality. Reader counts and no-write
   API assertions remain unchanged (899fab).
   Before `6bcbecd39c92f7ad2db217a9d25da4649aae16d576067be46f100ff6351dd57e`;
   after `168ae1b2ab9a62f7c01a4dd09af53180b995f09977ad9f21be294f179d54333a`.
2. `test_local_authentication.py::test_subject_revocation_closes_local_auth_authorities`
   used the synthetic legacy identity fixture whose manual migrations stop0016;
   actual action closure now requires0022 approval_evidence_format. Root traced
   fixture and genuine closure query (df9c85/4d142a). After explicit single-file
   transfer, root imported existing real SQLCipher full-head `migrated_database`
   and changed only this test's fixture argument and three engine references
   (38fb6f). Other legacy/migration tests, auth assertions and global fixture
   remain unchanged. No production fallback or synthetic missing-column patch.
   Before `dcaf866837e2430f83ac65de5b02c01c34eaa86188a785493dd58d6f5bfeb406`;
   after `4e8786b87dcf29ca1c4cd27a3206a8243fdedfff73b5bef584b62e06a4720ae9`.

Both files were returned to the sole runtime owner for focused and combined
verification. Hashes above precede any later authorized formatting.

## B gate: fourteen failures from the same incomplete fixture

Author terminal c52d76, session32301, exit1: 321 passed / 14 failed /
1 warning in252.99s. Terminal output was tool-truncated; the author retained
the fourteen-node enumeration and will supply the exact command in final report.
All fourteen use five parametrized suppression test functions and fail at the
missing approval_evidence_format column. Do not claim an untruncated traceback.

Root inspected the real-head CLI helper and legacy-fixture test consumers
(38fb6f), transferred the exact file to the source-only preparer after the main
author returned it, and FULL-read the result/diff/report (839bb4). The correction
adds one full-head fixture import plus five argument/six reference substitutions;
every existing assertion, parametrization, corruption branch, helper and CLI
test remains unchanged. See
`search-revocation-suppression-fixture-correction-report.md` (`b05667b0`).
Root independently verified final source SHA
`bd59435ee350c8f6f100848cf2592f70a5741103d8f10be8d62ca83cad86f3a8`.
File returned to main owner for all fourteen cases and B gate rerun.

## Release lifetime test seam

Author reports db982e exit1 (4 failed / 9 passed) because the partial-construction
test monkeypatched the removed full-identity builder. The existing approved
services-only production composition calls build_task1_identity_services_container.
Root source e0ec18/ddb050 confirms the dependency-only test seam rename is within
scope; factory drain/dispose ordering and injected failure checks stay required.
Author reports rerun fcbb93 exit0 (13 passed / 1 warning in1.66s).
This added test path must appear with honest baseline provenance in final delta.

## Successful-terminal replay preparation

Root FULL-read the new455-line module and87-line report (328c53/781bef), checked
real usage-attestation/ceiling rules and consume-marker schema, and rehashed the
test (839bb4). Initial source SHA
`f8629264d85712ab97d388bd0c47f06541f47978fdcb338319b837c067f8a89d`.
Five cases exercise authentic exact/conservative succeeded replay, unchanged
target evidence after another authentic monthly commitment, signed-body tampering,
and coherent route/call contradiction. Scoped SQL trace checks real replay;
callbacks return detached primitives and listener/FK restoration uses finally.

The preparation report's phrase "run ... first as RED evidence" is superseded:
this characterizes already-implemented behavior. Record its actual first result,
whether PASS or a genuine behavioral failure; never manufacture a RED. Its small
unrelated commitment changes totals but does not force a cap crossing, so that
test alone is not exhaustive proof against every historical-cap recomputation.
Source inspection separately confirms current terminal verification does not
read monthly totals. Final runtime remains required.

Replay module is explicitly returned to main author for formatting/execution;
no other future-profile/status prepared modules are released for collection.
No full accounting, Phase1 or home-readiness acceptance is made here.
