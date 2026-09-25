# Approval schema Task2B — root component acceptance

2026-09-21. ACCEPTED SOURCE/OFFLINE, uncommitted/undeployed; no installed DB touched.
Root fully read author report and independent spec/quality review. No Critical/
Important schema findings. Three exact hashes reverified and recorded in
owner-approval-evidence-schema-accepted.sha256.

Fresh root three-module gate:
.venv/bin/pytest tests/integration/storage/test_owner_approval_evidence_migration.py
tests/integration/storage/test_migrations.py
tests/integration/storage/test_child_memory_approval_locator_migration.py -q --tb=short
Session61989→9147e5 terminalexit0:234passed,1 inheritedLangGraphwarning,96.49s.
Fresh3-file Ruff and format checks pass; strictmigration mypy20cb1f passes with
inherited unused LocalAuthentication/Quartz/Security configuration note.
AllROOT schema/pure-v1/display test handles are TERMINAL.

Root accepts the exact isolated migration component: four evidence tables,
default0 markers/no backfill, realizable source/version FKs, immutable event slots,
no-update triggers, canonical representation bounds, source cascades, preserved
populated upgrade/downgrade and failure atomicity. Existingtest_migrations changes
are exacthead/schema expectations, not weakened unrelated assertions.

ReviewM1 remains an explicit Task3 integration obligation: exercise actual profile
soft-closure writer with retained source/request/decision evidence, appropriate
signed closure and rollback. Raw parentDELETE/FK tests are not that witness.
Formal plan now carries this named obligation. This deferral does not markTask2,
Task3, retention integration or endpoint complete.

PureTask2A remains unaccepted pending I1/I2/I3/M1correction and independent rereview.
Next calledrepository/stagingTask2C requires acceptedpureinterface and rootbrief.
Owner reads15/19/fullPhase1ACTIVE. No Git/install/network/live/robot actions.

