# Offline wheel asset verification

## Final frozen-source run (supersedes provisional run below)

Final artifact: /private/tmp/tuntun-child-consent-wheel-final.jr8TO8/tuntun_core-0.1.0b1-py3-none-any.whl
Direct cached Hatchling build exited0; no install/new environment/network command. Full extracted migration-tree comparison against source (excluding __pycache__) exited0.
Command: .venv/bin/python .superpowers/sdd/verify-child-trial-wheel-assets.py /private/tmp/tuntun-child-consent-wheel-final.jr8TO8/extracted/tuntun_core/_migration_assets /private/tmp/tuntun-child-consent-wheel-final.jr8TO8/private
Result: exit0; exact0016 head, SQLCipher upgrade/downgrade/re-upgrade, unchanged final DDL, one schema_version increment per rewrite, integrity/FKs and writable_schema OFF at every stage.
Scope remains extracted migration assets with existing dependencies/source runtime, not isolated installed-wheel verification.

a211648808309feb6cc8ce3b92c84d74417f149076723851eaf1e75cc57f87e6  apps/core/migrations/versions/0016_private_beta_child_trial_consent.py
76fb5707bf4d4e93b7e110a5f53dd48d0e59709d9a8f74a73a2a080a42c44dcf  apps/core/pyproject.toml
a16ff2ad208f9187aef392fb766b3c10f08594e5fe4e13380b1246ffec6d37c5  /private/tmp/tuntun-child-consent-wheel-final.jr8TO8/tuntun_core-0.1.0b1-py3-none-any.whl

## Provisional earlier run

Root built a wheel directly with cached Hatchling in the existing .venv; no installer, new environment or network command was used.
Artifact: /private/tmp/tuntun-child-consent-wheel.BEzTzT/tuntun_core-0.1.0b1-py3-none-any.whl
Build used cache paths recorded in child-trial-packaging-audit.md, PYTHONNOUSERSITE=1 and PYTHONDONTWRITEBYTECODE=1.
Initial exact0016 comparison passed immediately after the build. A subsequent tree comparison detected an in-progress0016 source change (diff -qr excluding __pycache__, exit1); this artifact is provisional and must be rebuilt after implementation freezes. No final byte-identity claim is made.

Command: .venv/bin/python .superpowers/sdd/verify-child-trial-wheel-assets.py /private/tmp/tuntun-child-consent-wheel.BEzTzT/extracted/tuntun_core/_migration_assets /private/tmp/tuntun-child-consent-wheel.BEzTzT/private
Result: exit0. Extracted wheel migration assets reach0016 on real private synthetic SQLCipher, downgrade cleanly to0015, and re-upgrade to byte-identical head DDL. Each stage checks exact revision, integrity, foreign keys, writable_schema off; schema_version increments once per rewrite.
No installed-wheel, dependency resolution or source-isolation claim. Normal core-wheel-smoke remains unrun because it creates a venv/installs and may access network. Final source hash must still be compared before acceptance.

dcfd717f84dcfe3370f0d23a39440812fcf37715b40f133fc7f1a4d0bc47f0c9  apps/core/migrations/versions/0016_private_beta_child_trial_consent.py
76fb5707bf4d4e93b7e110a5f53dd48d0e59709d9a8f74a73a2a080a42c44dcf  apps/core/pyproject.toml
bf503ed4ddab99bf71046d052ce16141a43cafc0ba64060e348f5ae7a9490b54  /private/tmp/tuntun-child-consent-wheel.BEzTzT/tuntun_core-0.1.0b1-py3-none-any.whl
