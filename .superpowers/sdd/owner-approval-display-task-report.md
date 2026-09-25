# Owner approval display compatibility — Task report

Status: **DONE**

Date: 2026-09-21 (Asia/Singapore)

## Scope and freeze

- Read the complete task brief and promoted implementation plan before editing.
- Root confirmed the transitive production/public import graph frozen before RED,
  generation, GREEN, and final covering gates. No concurrent source writer was
  active in that graph during this task.
- Edited exactly the twelve authorized source/test/generated paths listed below
  and this report. No endpoint installation, backend approval binding, schema
  field, mutation route/payload, capability, or authority predicate was added.
- No Git write, install, network, listener, browser, credential, real database,
  provider, robot, VPN, or process-discovery operation was used.

## TDD evidence

### Python contract RED

Command:

```sh
.venv/bin/pytest tests/contract/test_owner_admin_dtos.py tests/contract/test_owner_api_lifecycle_dtos.py tests/contract/test_owner_api_openapi.py -q --tb=short
```

Terminal evidence: session `99354`, chunks `300583` through `506930`, exit 1.
Result: **8 failed, 39 passed, 1 inherited LangGraph warning**. Failures were the
expected missing `unavailable` display literals, `closed` lifecycle support,
null historical review compatibility, and generated OpenAPI enum parity. After
the production change, one deliberately retained adjacent assertion still used
the obsolete pending-lifecycle message (session `31311`, through `db4158`):
**1 failed, 46 passed**. Updating that adopted-contract assertion produced GREEN.

GREEN command: same command as above.

Terminal evidence: session `39242`, through `dd9d44`, exit 0. Result:
**47 passed, 1 inherited LangGraph warning**.

### Generation

Commands:

```sh
.venv/bin/python scripts/generate_openapi.py --write
node apps/admin/node_modules/openapi-typescript/bin/cli.js packages/contracts/openapi/admin-v1.yaml -o apps/admin/src/api/generated/admin-v1.ts
```

Terminal evidence: `2b1f03`, exit 0. Generated artifact hashes immediately after
generation were `313ca0d...` for the DTO before final Ruff formatting,
`3ba5077...` for YAML, and `6f54d97...` for generated TypeScript. The generated
artifacts were not hand-edited.

### TypeScript client RED/GREEN

Command (from `apps/admin`):

```sh
node ../../node_modules/vitest/vitest.mjs run src/api/owner-console-client.test.ts
```

RED terminal evidence: `820b93`, exit 1, **3 failed, 67 passed**. Two failures
proved the missing approval validation behavior. The third was a test-only URL
ordering expectation corrected to the existing client's canonical
`?risk=unavailable&state=closed` order.

GREEN terminal evidence: `5246e0`, exit 0, **70 passed**. After replacing a
lint-disallowed control-character regex with an equivalent exact code-point
check, the focused module was rerun at session `37456` / chunk `6507a3`:
**70 passed**, exit 0.

Coverage includes the four unavailable display bands, closed and nullable review
lifecycle, aware offsets and sub-microsecond ordering, exact handles, NFC/code-
point summary bounds, ASCII controls, exact approval cursors, strict keys, and
the low-level signed risk/state query URL. The approval page uses a dedicated
cursor predicate; unrelated generic pagination validation is unchanged.

### React/i18n RED/GREEN

Command (from `apps/admin`):

```sh
node ../../node_modules/vitest/vitest.mjs run src/app.test.tsx src/i18n.test.ts
```

RED terminal evidence: `cdebd5`, exit 1, **4 failed, 108 passed**. Failures were
the intended missing finite EN/HI vocabulary, raw summary projection, and broad
pending-row controls.

GREEN terminal evidence: session `9611` / chunk `9f4cd2`, exit 0,
**112 passed**. A final coverage addition for unavailable consent, ordinary
pending memory action/create rows, and absent decision-route capability passed
in session `99152` / chunk `0006a6`: **104 app tests passed**.

The UI now renders finite localized kind/state/band/count/consent/summary values,
neutral fallback for unknown or mismatched summary hints, validated review times,
and read-only history. Only exact pending memory guardian-review presentation
shows existing decision controls; route capability and fresh authority remain
required, and the existing prepared mutation paths and payload are unchanged.

## Final covering verification

Python covering command:

```sh
.venv/bin/pytest tests/contract/test_owner_admin_dtos.py tests/contract/test_owner_api_lifecycle_dtos.py tests/contract/test_owner_api_openapi.py tests/contract/test_owner_api_contract.py tests/contract/test_owner_api_dto_registry.py -q --tb=short
```

Session `61286` / chunk `506106`, exit 0: **75 passed, 1 warning in 37.44s**.
The warning is the inherited LangGraph `allowed_objects` pending-deprecation
warning from the installed environment.

Final full admin command (from `apps/admin`):

```sh
node ../../node_modules/vitest/vitest.mjs run
```

Session `15424` / chunk `a94bee`, exit 0: **17 files, 484 tests passed in
18.62s**. (An earlier pre-final-addition full run, session `84853` / chunk
`7ddb4d`, also passed 483 tests.)

Final static/provenance commands and results:

```sh
.venv/bin/python scripts/generate_openapi.py --check
node node_modules/typescript/bin/tsc --noEmit -p apps/admin/tsconfig.json
node apps/admin/node_modules/eslint/bin/eslint.js --config apps/admin/eslint.config.js apps/admin/src apps/admin/vite.config.ts tests/unit/admin tests/e2e tests/ui --max-warnings 0
.venv/bin/ruff check apps/core/src/tuntun_core/api/owner_admin_dtos.py tests/contract/test_owner_admin_dtos.py tests/contract/test_owner_api_lifecycle_dtos.py tests/contract/test_owner_api_openapi.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/api/owner_admin_dtos.py tests/contract/test_owner_admin_dtos.py tests/contract/test_owner_api_lifecycle_dtos.py tests/contract/test_owner_api_openapi.py
```

- OpenAPI check: session `8334` / chunk `926b50`, exit 0.
- TypeScript: session `30234` / chunk `99ac28`, exit 0.
- ESLint: session `73354` / chunk `9ef38d`, exit 0. The first lint run
  (`87322` / `b776db`) identified only `no-control-regex`; the semantically
  equivalent code-point implementation closed it, and no warnings were suppressed.
- Ruff check: `ba416c`, exit 0, `All checks passed!`.
- Ruff format check: `3094d8`, exit 0, `4 files already formatted`.

All listed sessions/handles were terminal before freeze; no live test handle remains.

## Final file hashes

```text
4a3c758b0c3529b12dc5ac1d7664ec9c0f36642124b5b4f2b64a43a45c512cd6  apps/core/src/tuntun_core/api/owner_admin_dtos.py
902a1f32793b7abde01891e075105521fa0f1c6815fb112e638139055d345292  tests/contract/test_owner_admin_dtos.py
7222eea3d186325a9afba552061171fe89f657444f8422e10b6c37524d6f5c35  tests/contract/test_owner_api_lifecycle_dtos.py
303f50b47b336419e1901931f435d62939abf49b0472b6241d071448f66d4e76  tests/contract/test_owner_api_openapi.py
3ba50773523ea143617d7b67711c46a9ae116eec6dc1a19b6a9c3271a9bac11f  packages/contracts/openapi/admin-v1.yaml
6f54d97acf7915d2ad1e756fc78c80e02a07327c13dd2f5e9fc28f3e3a42e3e6  apps/admin/src/api/generated/admin-v1.ts
5205493ff19c90d62f28d5c64d4fcb12ac1f38b3b4c5c1cbe0ccf67b525a150e  apps/admin/src/api/owner-console-client.ts
a5376d118fdae338d916cb5af28edd30d592b41a649358386bff2be05caf4b2a  apps/admin/src/api/owner-console-client.test.ts
d07b85fe18a94ff4bcb7abebac2479e3328abff75fcfb41c301bbcb1a4bf9a22  apps/admin/src/app.tsx
bbab8c6fbf9f059ab245b56a0dcb9909e728d599f8e1c48ba55e304cc847503e  apps/admin/src/app.test.tsx
a892ea6bd9413f87bc9d74b032cc724f22938b87da315060d961b49c98e9f19d  apps/admin/src/i18n.ts
f8143d2108f6aeca1370ccfe356beb2c0b103c84923e88e51c8533447c66a8a9  apps/admin/src/i18n.test.ts
```

## Self-review and concerns

- Confirmed strict Python/OpenAPI/generated-TS/client enum parity and generated
  provenance.
- Confirmed aware timestamp comparisons are semantic, summary bounds use NFC and
  Unicode code points, and only the existing ASCII control range is rejected.
- Confirmed unknown display summary remains structurally accepted by the client
  but is never rendered as trusted text or as an actionable row.
- Confirmed `unavailable` presentation does not disable an otherwise eligible
  guardian row and cannot make another row eligible.
- Confirmed the exact mutation route, path parameter, payload, step-up flow,
  action-authority freshness, and backend resolver authority are unchanged.
- No unresolved implementation concern. This compatibility task does not claim
  that the approval backend endpoint is installed or available.

## Review v1 bounded correction

Root authorized only I1 and M1 from
`.superpowers/sdd/owner-approval-display-review-v1.md`. The imported production
graph remained frozen; the concurrently authored Task2A files were new, isolated,
and not imported by these tests. No generator was run because the correction did
not change the Python DTO or either generated artifact.

### Review RED and witness

Tests were added first for Python's microsecond timestamp behavior and matching
client acceptance/rejection boundaries. The focused client command was:

```sh
node ../../node_modules/vitest/vitest.mjs run src/api/owner-console-client.test.ts -t 'enforces exact approval lifecycle'
```

From `apps/admin`, session `26879` / chunk `c5356c`, exit 1: **1 failed,
69 skipped**. The old full-fraction comparator rejected a Python-equal
creation/review instant. The same matrix also contains creation/expiry and
review/expiry pairs whose post-sixth-digit ordering Python collapses.

The Python source-of-truth witness command was:

```sh
.venv/bin/pytest tests/contract/test_owner_api_lifecycle_dtos.py -q --tb=short -k microsecond_timestamp_precision
```

Session `66603` / chunk `2fc4dd`, exit 0: **1 passed, 16 deselected, 1 inherited
LangGraph warning**. It proves equal-after-truncation rejection where the lifecycle
requires strict ordering, true one-microsecond ordering acceptance, and equal
creation/review instants across offsets.

The client now normalizes only approval lifecycle comparison inputs to six
fractional digits before calling the unchanged shared exact comparator. Original
validated/displayed strings, offsets, submillisecond precision, and every unrelated
route remain unchanged. The stale-cache test now checks absence of the actual
localized guardian-review heading instead of obsolete raw backend text.

Focused GREEN command:

```sh
node ../../node_modules/vitest/vitest.mjs run src/api/owner-console-client.test.ts src/app.test.tsx -t 'enforces exact approval lifecycle|does not let an old approval read'
```

Session `79499` / chunk `025c92`, exit 0: **2 passed, 172 skipped**.

### Review correction final verification

Five-module contract command (same as the original final covering command):
session `69619` / chunk `f4f4a4`, exit 0: **76 passed, 1 inherited LangGraph
warning in 30.95s**. M2 remains disclosed and unsuppressed.

Full admin command, from `apps/admin`:

```sh
node ../../node_modules/vitest/vitest.mjs run
```

Session `11857` / chunk `575c3d`, exit 0: **17 files, 484 tests passed in
16.28s**.

Static commands were the same TypeScript, full scoped ESLint, Ruff check and Ruff
format-check commands recorded above:

- TypeScript: session `58374` / chunk `a4433a`, exit 0.
- ESLint: session `92779` / chunk `617d85`, exit 0.
- Ruff check: chunk `0bf981`, exit 0, `All checks passed!`.
- Ruff format check: chunk `a5fa8e`, exit 0, `4 files already formatted`.

All handles were terminal before the corrected freeze. Final twelve hashes:

```text
4a3c758b0c3529b12dc5ac1d7664ec9c0f36642124b5b4f2b64a43a45c512cd6  apps/core/src/tuntun_core/api/owner_admin_dtos.py
902a1f32793b7abde01891e075105521fa0f1c6815fb112e638139055d345292  tests/contract/test_owner_admin_dtos.py
ca6f8f27c9b74a7fe95887e05f756d59412452dc21fd713e0d74f4cdf63b1295  tests/contract/test_owner_api_lifecycle_dtos.py
303f50b47b336419e1901931f435d62939abf49b0472b6241d071448f66d4e76  tests/contract/test_owner_api_openapi.py
3ba50773523ea143617d7b67711c46a9ae116eec6dc1a19b6a9c3271a9bac11f  packages/contracts/openapi/admin-v1.yaml
6f54d97acf7915d2ad1e756fc78c80e02a07327c13dd2f5e9fc28f3e3a42e3e6  apps/admin/src/api/generated/admin-v1.ts
6f019de79445be4ca8013bb01d9705bac17c4f3a49664053813349cc3e14737c  apps/admin/src/api/owner-console-client.ts
ea5d711ac51543854d762d1a228b65a9bf9cf42a59b79ecbbd96e5840d354459  apps/admin/src/api/owner-console-client.test.ts
d07b85fe18a94ff4bcb7abebac2479e3328abff75fcfb41c301bbcb1a4bf9a22  apps/admin/src/app.tsx
c3a8b431e33cab6661dab43fc5833f8ead79d6e85b869749f4e26b7f4dd6a80c  apps/admin/src/app.test.tsx
a892ea6bd9413f87bc9d74b032cc724f22938b87da315060d961b49c98e9f19d  apps/admin/src/i18n.ts
f8143d2108f6aeca1370ccfe356beb2c0b103c84923e88e51c8533447c66a8a9  apps/admin/src/i18n.test.ts
```

Review v1 I1 and M1 are closed. No new concern was found; the inherited M2 warning
qualification remains as recorded.
