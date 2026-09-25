# Overview client validation — root acceptance

2026-09-21. COMPLETE SOURCE/OFFLINE, uncommitted and undeployed. This is the
existing Overview decoder repair, not implementation of the backend Overview
reader and not full Phase 1 completion. Owner-read acceptance remains 14/19.

## Requirement verification

The exact-before packet changes only the route-specific predicate after the
five-key guard and adds real-client synthetic-response tests. Profile counts
are exact safe integers 0..16 with active<=total; pending is 0..128; health is
the unchanged closed enum; generated time is valid aware RFC3339 including
offsets. Zero counts remain accepted. Shared validators, auth/session/nonce,
canonical JSON, generated schema and UI are unchanged.

Main read the complete formal specification/plan, author report including final
M1 correction, full before-image packet, independent review and closure. The
author's actual RED rejected the old negative-count acceptance (15605 exit1).
Retained canonical guards were already passing and are not new RED evidence.
The minimal predicate then passed all68 client tests; the final one-line fixture
correction also passed68 (82965 -> ca344c exit0), scoped lint without warnings.

Independent reviewer: final SpecCompliant, QualityApproved and bounded four-path
increment approved; no outstanding Critical/Important/Minor findings. M1's
active17,total16 case cannot isolate the active upper bound from active<=total;
the author/reviewer/root explicitly retain that qualification.

## Root verification

- Final full admin: `node ../../node_modules/vitest/vitest.mjs run` from apps/admin,
  session32356 -> e1d884 exit0: 478 tests/17 files, 19.59s, no warnings.
- Final TypeScript plus full lint: `node node_modules/typescript/bin/tsc --noEmit
  -p apps/admin/tsconfig.json` and `node apps/admin/node_modules/eslint/bin/eslint.js
  --config apps/admin/eslint.config.js apps/admin/src apps/admin/vite.config.ts
  tests/unit/admin tests/e2e tests/ui --max-warnings 0`, session8195 ->4f3053 exit0,
  no output or warnings.
- Prior root production build retained on byte-identical production code:
  `node ../../node_modules/vite/bin/vite.js build --outDir
  /private/tmp/tuntun-overview-client.3EBr5h/admin-build`, session12665 ->af5948
  exit0,46 modules,1.75s. Expected external-output-directory/not-emptied warning
  retained. M1 changed a test fixture only; no production/build input changed.
- Exact current test reversed in memory from total16 back to total17 reproduces
  reviewed v1 SHA256 `5d0c7d77d85c84a14d9f941f3befe3fa042ea6def574a749a623c38c7e9ec285`.
  This proves the entire post-review source delta is the reported one-line fixture.
- Root3333e4 scoped `git diff --check` passed. Of480 prior paths,478 unchanged,
  only the two authorized client paths changed; zero missing. Independent new
  backend work is outside that preexisting baseline and separately authorized.
- Rootd558b0 verifies unchanged HEAD f779ee813929fdcf142d4adc681d2704c83f3a09,
  empty index, existing linked worktree/named branch, no submodule.

## Final source hashes

- client: d2ae2d30b8ebd5f0ff72a3d3bf76c9ff735042b9dc0a642b12bf579e30e3496e
- tests: 30cbb7d3451f05f23f40efac689646fa746d93ae1b018a7e227fa74fa17778e3

The four-path accepted manifest includes these two paths and the formal mini
specification/closed plan. No commit, new dependency, install, browser, network,
listener, provider, credential, installed-data, VPN or robot action occurred.
The separate real Overview backend is now being implemented task-by-task.
