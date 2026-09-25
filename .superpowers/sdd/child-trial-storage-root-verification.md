# Root storage verification

## Final post-review verification

Independent v2 review: Spec Compliant / Quality Approved, no Critical/Important findings; pointer-cap proof gap closed. Root reran the full command below after the test-only refinement:447 passed,1 baseline warning in93.55s, exit0. Changed test Ruff/format/compile and diff checks also passed. Production/migration/package hashes are unchanged, so the final wheel remains byte-current. Final test hash:6f412c018cdf9798ad65fc6afe43876177a0577be9e8a45ed4b5acf7e077be80. Prior verification/hashes below describe v1; only that test hash changed.

## Initial frozen-source verification

Frozen source selection: 447 passed, 1 baseline LangChainPendingDeprecationWarning in68.18s; exit0.
Command: .venv/bin/python -m pytest tests/contract/test_v1_types_and_ports.py::test_prepared_consent_action_schema_has_exact_durable_purposes tests/unit/identity/test_consent.py tests/integration/identity/test_profile_consent_migration.py tests/integration/storage/test_child_trial_consent.py tests/integration/storage/test_migrations.py tests/unit/test_package_smoke.py tests/security/test_scenario_guard.py::test_core_wheel_smoke_uses_private_cache_and_highest_current_ranges tests/security/test_identity_negative_reachability.py tests/integration/deploy/test_core_macos_lifecycle.py tests/integration/storage/test_durable_face_liveness.py tests/integration/storage/test_owner_action_sessions.py tests/integration/storage/test_enrolled_face_templates.py -q --tb=short

Ruff check and format check: all15 changed Python files passed. Compileall for all15 passed. Strict mypy with explicit source MYPYPATH and follow-imports=silent: no issues in consent.py and0016 migration (existing unused platform-module config note). git diff --check passed. Tracked historical migrations unchanged; no staged diff. All17 task-file source hashes recorded below. Root preservation audit:82 of93 pre-existing dirty files byte-identical; remaining11 are exactly authorized already-dirty current-head/package consumers. No accepted recovery/browser source changed.

Final offline wheel asset verification is in child-trial-wheel-verification.md. The actual install/new-venv Makefile gate and unrelated full scenario-guard tests were not run under current constraints. No broader whole-suite/installed-runtime/readiness claim.

95d045c3afb7edc046ec96f3b8fa1d77714855c9ec8d938e0d9cc33e7c18cbf4  apps/core/src/tuntun_core/services/identity/consent.py
c4d8b4ef491bb0a0ab08cdc8740b3a2f7e6d39e5945b0f62a61406000ebd8e7b  tests/contract/test_v1_types_and_ports.py
ee26e69ae6bb99556b6fb9bdea6c5ef181f86f1f2886d855e5bfc60cfa6c51ef  tests/unit/identity/test_consent.py
b4430191cd73b820ec63de97e4cd0eea7c8dd75967ba8e49826309afabed9852  tests/identity_support.py
2f810fcac374f3fb7c5032ea30c775c54fc0214a1ff589b739cefeb7a71d91b2  tests/integration/identity/test_profile_consent_migration.py
99e4443df5238c91ce07de9454f3eb6c0bd1dad0634525e08b049f393234c24e  tests/integration/storage/test_migrations.py
76fb5707bf4d4e93b7e110a5f53dd48d0e59709d9a8f74a73a2a080a42c44dcf  apps/core/pyproject.toml
53733a8c9ddda22a13c537701a91e3f68fdbf488208783218528c1464705877a  Makefile
b798ad12bd81aa679b80b9196f305a46b74f0a8bf471dc4cbb000e42ead29226  tests/unit/test_package_smoke.py
9c0237753b5aba6e84b314839342cc8a9f426049a3dbade8cecdc653a6f4923d  tests/security/test_scenario_guard.py
36f6fa1ef6b18de690a730319d07d083f08089004af03478eb8beb84bfd4908f  tests/integration/deploy/test_core_macos_lifecycle.py
ea715efa70f87464031a80f5618898771a2dee4f3cb58f6467697f698115e793  tests/security/test_identity_negative_reachability.py
666e5ea04cdd42a4ffcdcfcf875b6370cb0bf11f8907b4e97795a796d7371537  tests/integration/storage/test_durable_face_liveness.py
1e56027ed71196f11ed927e0b4d8292276d72364b843e2b2c7c3eca2629aaecf  tests/integration/storage/test_owner_action_sessions.py
2379c72ac92f1248cd3da00bcece666c72235941739a1c285ccba577c0b76c01  tests/integration/storage/test_enrolled_face_templates.py
a211648808309feb6cc8ce3b92c84d74417f149076723851eaf1e75cc57f87e6  apps/core/migrations/versions/0016_private_beta_child_trial_consent.py
03fa906b6b970da9fdeb3102bc9c0e136a1bc6edec97ef6e3308645b2822644a  tests/integration/storage/test_child_trial_consent.py
