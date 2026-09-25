# Task 4 report: bounded owner Privacy UI diagnostics

Date: 2026-09-21 (Asia/Singapore)

## Scope and outcome

Implemented the assigned owner Privacy GET UI projection without changing public DTOs, generated clients, schemas, mutation ports, authentication authority, layout, typography or CSS.

- Added the finite ten-entry `effect_id` / `reason_code` / `safe_message_id` registry and neutral fallback.
- Added the exact normative English and Hindi diagnostics, common current-process/local-denial disclosure, and explicit localized four-state labels.
- Rendered diagnostic detail beside the existing effect label and state while preserving the existing system-list structure.
- Added authenticated baseline Privacy reads on every route, deduplicated with route-specific reads and retaining initial-view, current/abort and generation guards.
- Preserved capability-authorized preemptive activation while telemetry is loading or unavailable; known CLOSED still disables activation.
- Treated inactive plus an empty registry as a legitimate OPEN projection while retaining the malformed/absent-registry fail-closed fallback.
- Required actual known CLOSED authority, plus the existing freshness/capability checks, before enabling deactivation.
- Added root-authorized `admin-root.test.tsx` fixture support for the new baseline read, without changing its behavioral assertions.

No backend, wire-client, schema, CSS or dependency file was edited.

## TDD RED evidence

Tests were added before production changes.

Command:

```text
cd apps/admin
node ../../node_modules/vitest/vitest.mjs run src/app.test.tsx --reporter=verbose
```

Observed expected behavioral RED:

```text
Test Files  1 failed (1)
Tests  4 failed | 85 passed (89)
```

The failures were the missing English/Hindi diagnostic detail, missing neutral hostile/mismatched fallback, and missing Home baseline Privacy projection.

The required combined RED was then run:

```text
node ../../node_modules/vitest/vitest.mjs run src/privacy-effect-messages.test.ts src/app.test.tsx src/i18n.test.ts --reporter=verbose
```

Observed:

```text
Test Files  3 failed (3)
Tests  5 failed | 92 passed (97)
```

Failures were attributable to the absent finite-registry module, absent catalog entries, absent rendered details/fallback, and absent baseline read.

After the owned implementation, the first full-admin run exposed the expected integration-fixture RED in the then-unowned AdminRoot suite:

```text
Test Files  1 failed | 16 passed (17)
Tests  4 failed | 466 passed (470)
```

All four failures were existing `admin-root.test.tsx` real-client mock transports rejecting `/api/v1/privacy` and clearing their synthetic authenticated session. Root authorized the narrow seventh-file fixture repair and supplied a hash-verified before-copy. No production capability gate was added.

## GREEN and verification evidence

Focused assigned suites after implementation:

```text
node ../../node_modules/vitest/vitest.mjs run src/privacy-effect-messages.test.ts src/app.test.tsx src/i18n.test.ts

Test Files  3 passed (3)
Tests  110 passed (110)
```

Expanded App behavior suite after all matrix additions:

```text
node ../../node_modules/vitest/vitest.mjs run src/app.test.tsx

Test Files  1 passed (1)
Tests  97 passed (97)
```

Root-authorized AdminRoot fixture repair:

```text
node ../../node_modules/vitest/vitest.mjs run src/admin-root.test.tsx

Test Files  1 passed (1)
Tests  8 passed (8)
```

Final full Admin suite:

```text
cd apps/admin
node ../../node_modules/vitest/vitest.mjs run

Test Files  17 passed (17)
Tests  470 passed (470)
Duration  19.37s
```

Final TypeScript check:

```text
node node_modules/typescript/bin/tsc --noEmit -p apps/admin/tsconfig.json
```

Exit 0; no output.

Final lint:

```text
node apps/admin/node_modules/eslint/bin/eslint.js --config apps/admin/eslint.config.js apps/admin/src apps/admin/vite.config.ts tests/unit/admin tests/e2e tests/ui --max-warnings 0
```

Exit 0; no output.

Final production build:

```text
cd apps/admin
tuntun_privacy_build_dir="$(mktemp -d /private/tmp/tuntun-owner-privacy-read.XXXXXX)"
node ../../node_modules/vite/bin/vite.js build --outDir "$tuntun_privacy_build_dir/admin-build"
```

Observed:

```text
vite v7.1.3 building for production...
✓ 46 modules transformed.
index.html                   0.35 kB │ gzip:   0.25 kB
assets/index-wJ3Y9oxo.css   19.82 kB │ gzip:   4.01 kB
assets/index-KKuEc_1L.js   443.04 kB │ gzip: 120.86 kB
✓ built in 2.21s
```

Final build output: `/private/tmp/tuntun-owner-privacy-read.eHdPbg/admin-build`.

The earlier successful pre-fixture build remains at `/private/tmp/tuntun-owner-privacy-read.BP8zN2/admin-build`; neither temporary build directory is part of the repository.

## Behavioral coverage added

- All ten finite mappings plus unknown code, mismatched message ID and wrong-effect witnesses.
- Exact English/Hindi catalog parity and normative copy.
- Real React rendering in both locales.
- Initial CLOSED incomplete startup wording and actor-neutral activation-close wording.
- Six independent-continuation categories: Home/vendor/physical automation, recorder/storage/export, music, prior transfers/writes and advanced-robot boundaries, VPN/rendered results/remote sessions, and disconnected pixels.
- No raw hostile string rendering, no fabricated physical verification, and no false claim that Phase 1 Reachy is absent.
- Home baseline active and degraded projections; known CLOSED disables activation while effect acknowledgement remains separate.
- Loading and rejected telemetry preserve existing capability-authorized activation; missing capability disables it.
- Privacy-route deduplication, unauthenticated no-fetch behavior, initial-view behavior through existing coverage, and stale baseline response rejection after route invalidation.
- Legitimate inactive/empty registry rendering and preservation of the existing malformed-registry fail-closed guard.
- `failed_local_authority` cannot enable deactivation even with fresh action authority and capability; known CLOSED can.
- AdminRoot synthetic real-client transports advertise and return a valid inactive Privacy projection.

## Before and final hashes

Root-captured before hashes:

```text
af8558a9dd048c266570d64a1ae02e813b5391950cd86cc19847a81c53e8d729  apps/admin/src/app.tsx
f126970f7d4e582e843fc17756bb1606b7691cdb89e48e9fa65df318f2458fee  apps/admin/src/app.test.tsx
a604182defec0d11446d1d2861fd4cb30dc54104e83889f2bece78d3024638af  apps/admin/src/i18n.ts
33b066920bc03a02da76f38516bdc208007b1a4bda143d3d7d7b09dd15351ed8  apps/admin/src/i18n.test.ts
a496e5e859a6d3fdd2b8822b01e2b08d135c0061b0becf20e109d5b96de3e4a9  apps/admin/src/admin-root.test.tsx
```

The two privacy-effect message files were absent before the task.

Final hashes:

```text
001e33054d4964677485e3cf21c2be209814e67654e1ca64ddbcf567380aa09a  apps/admin/src/app.tsx
da270a1073552dcb03d899c64d8b9e7e0698edc1c1e84dcc29189da978da7170  apps/admin/src/app.test.tsx
e616831c7d4250a5904463dbc0cec998071f253adad7debd55678ea9b9fd592a  apps/admin/src/i18n.ts
553d4db5db7b369b247ff46d98a616f1c32b1d86190e8ea798e17fe690ae8e53  apps/admin/src/i18n.test.ts
33a30ddd389d4ff53d435f2bc64fbbaa6b013db288474b5ced291512d173b2b1  apps/admin/src/privacy-effect-messages.ts
0f5109ca315d32c42fb282ed2de8bc407b2534119b211c9f34cfb1ada5b692ba  apps/admin/src/privacy-effect-messages.test.ts
67433d4d85469a744671d34c214fdd4655e972601a8dc6ef5883b1506ad5426d  apps/admin/src/admin-root.test.tsx
```

## Changed files

- `apps/admin/src/app.tsx`
- `apps/admin/src/app.test.tsx`
- `apps/admin/src/i18n.ts`
- `apps/admin/src/i18n.test.ts`
- `apps/admin/src/privacy-effect-messages.ts` (new)
- `apps/admin/src/privacy-effect-messages.test.ts` (new)
- `apps/admin/src/admin-root.test.tsx` (root-authorized fixture-only scope expansion)
- `.superpowers/sdd/owner-privacy-read-task-4-report.md` (this report)

## Cleanup, terminals and concerns

- Owned cleanup: no repository build artifact, generated client, dependency, listener, browser, service or process was created. The two successful Vite build directories are isolated under `/private/tmp` and intentionally retained so the reported outputs remain inspectable.
- Terminal handles: none; every command exited synchronously.
- Git/worktree writes: none. No commit was created.
- Concerns: none within Task 4 scope. Installed `create_owner_app` assembly and other project-wide integration remain root-owned work as stated in the governing design.

## Task 4 review-v1 corrective pass (2026-09-21 17:29 +08)

The independent review identified that the inactive/empty exception inspected the
normalized registry, which made absent and malformed values indistinguishable from
an actual empty array. The bounded correction keeps the raw value long enough to
require `Array.isArray(rawEffects) && rawEffects.length === 0` for that exception.
Missing, `null`, non-array, and nonempty malformed registries retain the fail-closed
unavailable presentation. The valid empty-array inactive projection remains the
control. No client, schema, capability, authority, layout, or localization change
was made.

Two ordinary fixtures were also brought back inside the unchanged wire contract:
the degraded projection keeps `edge_acknowledged: true` when only `llm` is missing,
and `failed_local_authority` uses an empty missing-acknowledgement list.

### Corrective RED

Command:

```text
cd apps/admin
node ../../node_modules/vitest/vitest.mjs run src/app.test.tsx --reporter=verbose
```

Observed before the production correction:

```text
Test Files  1 failed (1)
Tests  4 failed | 97 passed (101)
Duration  17.95s
```

The four failures were precisely the parameterized inactive malformed-registry
witnesses (missing, `null`, non-array, and nonempty malformed). The legitimate
inactive empty-array control passed.

### Corrective GREEN and requested gates

Immediate App GREEN:

```text
cd apps/admin
node ../../node_modules/vitest/vitest.mjs run src/app.test.tsx

Test Files  1 passed (1)
Tests  101 passed (101)
Duration  12.67s
```

Combined covering suites:

```text
cd apps/admin
node ../../node_modules/vitest/vitest.mjs run src/app.test.tsx src/privacy-effect-messages.test.ts src/i18n.test.ts

Test Files  3 passed (3)
Tests  122 passed (122)
Duration  21.51s
```

TypeScript:

```text
node node_modules/typescript/bin/tsc --noEmit -p apps/admin/tsconfig.json
```

Exit 0; no output.

Lint:

```text
node apps/admin/node_modules/eslint/bin/eslint.js --config apps/admin/eslint.config.js apps/admin/src apps/admin/vite.config.ts tests/unit/admin tests/e2e tests/ui --max-warnings 0
```

Exit 0; no output.

Corrective final hashes:

```text
d878c3ed1ccac3fee50ce806e881e1c3bf0eece1088c06ffd330a02423d6931c  apps/admin/src/app.tsx
5e2aca218f4c543061b55c6c830234ef0001622333342699cf0135cdffb46635  apps/admin/src/app.test.tsx
```

No terminal handles remain; all corrective commands exited synchronously. No new
temporary artifact or process was created.

Build evidence qualification: the earlier implementer excerpt recorded the Vite
module and asset summary. Root's separate fresh validation additionally emitted
Vite's `outDir`-outside-project warning explaining that the external output
directory would not be emptied automatically. That warning is expected for the
isolated `/private/tmp` target, does not indicate a source failure, and must not be
described as warning-free. This corrective pass did not rerun the build, per the
review assignment.
