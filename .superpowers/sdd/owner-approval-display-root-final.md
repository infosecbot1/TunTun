# Approval display Task1 — root source/offline acceptance

2026-09-21. COMPONENT ACCEPTED, uncommitted/undeployed. This closes only the
12-path display contract/client/UI component; approval endpoint remains unavailable
until subsequent producer/history/reader tasks. Owner reads remain15/19.

Root read full author report, independent reviewv1 and corrective reviewv2.
Spec Compliant / Quality Approved. I1 Python microsecond parity and M1 obsolete
stale-row assertion are closed. M2 inherited LangGraph warning stays qualified.
Cross-task reader preflight/token/actual resolver/historical integrity requirements
remain assigned to backend tasks, not asserted by this display acceptance.

## Fresh root verification on v2 frozen bytes

- Five contract modules: test_owner_admin_dtos, test_owner_api_lifecycle_dtos,
  test_owner_api_openapi, test_owner_api_contract, test_owner_api_dto_registry;
  .venv/bin/pytest with full tests/contract/*.py paths and -q --tb=short.
  Session87213→57c7d8 exit0:76passed,1 inherited warning,34.11s.
- Full admin from apps/admin:
  node ../../node_modules/vitest/vitest.mjs run
  Session89666→905b42 exit0:17files/484passed,15.93s.
- .venv/bin/python scripts/generate_openapi.py --check
  Session3636→a95ee2 exit0.
- node node_modules/typescript/bin/tsc --noEmit -p apps/admin/tsconfig.json
  Session67998→b4855f exit0.
- node apps/admin/node_modules/eslint/bin/eslint.js --config
  apps/admin/eslint.config.js apps/admin/src apps/admin/vite.config.ts
  tests/unit/admin tests/e2e tests/ui --max-warnings 0
  Session87017→891fc0 exit0.
- Four Python Task1 files: Ruffcheck324e96 and formatcheck60d0ce pass.
- Exact12-path git diff --check de8045 exit0.
- Vite build from apps/admin:
  node ../../node_modules/vite/bin/vite.js build --config vite.config.ts
  --outDir /private/tmp/tuntun-approval-display-build.N1Gt7g
  Session74014→6639b0 exit0,46modules,859ms. Expected external-outDir warning
  retained; no emptyOutDir override. Build artifacts remain in that owned path.
  Initial invocation from repository root failed because config has no root
  override and index.html lives in apps/admin. Inspected config/package scripts,
  corrected working directory only; formal backend gate command corrected too.
  No product source change was needed for this invocation error.

All root handles above are TERMINAL. No installed listener/browser/live app test.
Generator public graph remained unchanged; concurrent Task2A pure files and
Task2B migration/test expectations were outside these contract/admin imports.

## Preservation and acceptance artifact

All12 final hashes freshly rechecked after root gates; exact manifest
owner-approval-display-accepted.sha256. Review packet v2 is before-relative to
pre-task copies, not HEAD. No unrelated feature bytes overwritten.
489dirtybaseline check54a847:477unchanged,12changed,0missing. Eleven changed paths
are assigned Task1; twelfth is concurrent authorized test_migrations.py.
The initially clean DTO is absent from dirtybaseline but covered by its exact
beforecopy. HEAD remainsf779ee813929fdcf142d4adc681d2704c83f3a09; indexemptyb84177.

Next: independently accept pure/schema components, then actual evidence repository,
staging writers and composition. No new mutation authority or retention change.
Full commissioned Phase1 remains ACTIVE, not complete or blocked.

