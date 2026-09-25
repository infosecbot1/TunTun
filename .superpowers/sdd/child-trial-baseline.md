# Child-trial repair baseline

Authoritative worktree: /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition
HEAD f779ee813929fdcf142d4adc681d2704c83f3a09; existing isolated worktree.
Exact copies of 17 selected existing files: /private/tmp/tuntun-child-consent-before.N0HFvI
Full 93-file pre-existing dirty manifest: child-trial-before.sha256.
No production/test changes yet. Historical migrations must remain unchanged.

Root baseline: 1 failed, 239 passed, 1 existing LangChain warning in 17.29 seconds.
Command: .venv/bin/python -m pytest tests/contract/test_v1_types_and_ports.py::test_prepared_consent_action_schema_has_exact_durable_purposes tests/unit/identity/test_consent.py tests/integration/identity/test_profile_consent_migration.py tests/acceptance/test_release_ceremony_family_actions.py tests/integration/storage/test_migrations.py -q --tb=short
Only failure: exact enum expectation omits already-supported private_beta_child_trial.
No staging, commits, network, installs, real secrets/databases or activation.
