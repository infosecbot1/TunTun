# Durable child-trial storage checkpoint — 2026-09-20

Task1 is accepted, uncommitted at unchanged HEAD f779ee813929fdcf142d4adc681d2704c83f3a09.
This is verified progress, not completion of the broader goal.

New forward migration0016 adds the already-approved private_beta_child_trial purpose and explicit non-null guardian generation/actor shape without rebuilding the referenced table. Downgrade refuses all child-trial history. ConsentService grant/revoke/current gates now require active K2/N1 and exact current guardian authority. No expiry policy, owner exception, pointer-cap increase, UI/CLI surface or historical-migration changes.

Independent v2 review: Spec Compliant / Quality Approved. No Critical/Important findings. The pointer-cap test now checks the same active transaction before rollback; review confirms the gap is closed. Existing LangChain warning and unused mypy platform-config notes remain tracked maintenance items, not suppressed.

Root final post-review command is recorded in child-trial-storage-root-verification.md:447 passed,1 existing warning in93.55s. All15 changed Python files passed Ruff/format/compile; strict mypy passed migration+service; changed test gates reran after refinement; diff-check passed. Final cached-Hatchling wheel asset proof is in child-trial-wheel-verification.md: byte-identical migration tree, real private SQLCipher0016 upgrade/downgrade/re-upgrade, exact DDL/version/integrity/FKs/cleanup. This is not an isolated installed-wheel or dependency-resolution claim. Forbidden install/new-venv Makefile gates and unrelated invasive scenario-guard tests remain unrun.

Preservation:82 of93 pre-existing dirty files are byte-identical. Only11 explicitly authorized already-dirty head/package/fixture consumers changed. Historical0015 hash remains ae2b16c3c6bab561f4fce10ce5f44705e8528192f59563092b40797989fc3ee4; tracked0001-0014 have no diff. No staged diff or HEAD movement. No installs, external network, real data/secrets, Keychain/providers/camera/hardware or activation.

Final task hashes:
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
6f412c018cdf9798ad65fc6afe43876177a0577be9e8a45ed4b5acf7e077be80  tests/integration/storage/test_child_trial_consent.py

Evidence:
- child-trial-storage-brief.md and child-trial-storage-report.md.
- child-trial-storage-review-v1.diff plus child-trial-storage-review-v2-increment.diff.
- child-trial-storage-review-report-v1.md and -v2.md.
- child-trial-storage-root-verification.md; child-trial-wheel-verification.md.
- child-trial-before.sha256; exact pre-task files at /private/tmp/tuntun-child-consent-before.N0HFvI.
Names above are under .superpowers/sdd unless absolute.

Update: Task2 verifier lifetime repair is now accepted. See family-consent-runtime-checkpoint.md for independent v2 approval, root158 tests, final hashes and five unchanged unrelated mypy errors. All17 Task1 hashes remain unchanged. Do not re-dispatch either accepted repair. The separate pre-existing async P1R0/synchronous evidence-verifier boundary remains next; see p1r0-verifier-loop-boundary-audit.md.

Still outside these repairs: owner-console child-trial visibility, missing receipt-export CLI, public recovery/browser contracts, face retention and native model/camera contracts, physical/release acceptance. Pending user choices remain unanswered; no approval inferred. Goal remains active.
