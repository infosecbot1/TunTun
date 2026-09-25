# Owner profile wire/client alignment report

## Outcome

Implemented the accepted owner-profile wire and generic-client alignment within the assigned
DTO/client/generated-artifact boundary. Existing dirty work was preserved. No files were staged
or committed.

## Changed paths

- `apps/core/src/tuntun_core/api/dtos.py`
- `apps/core/src/tuntun_core/api/profile_consent_dtos.py`
- `apps/admin/src/api/client.ts`
- `packages/contracts/openapi/admin-v1.yaml` (regenerated)
- `apps/admin/src/api/generated/admin-v1.ts` (regenerated with openapi-typescript 7.9.1)
- `tests/contract/test_owner_api_contract.py`
- `tests/contract/test_owner_profile_consent_dtos.py`
- `tests/contract/test_owner_api_openapi.py`
- `tests/unit/admin/client.test.ts`
- `.superpowers/sdd/owner-profile-wire-report.md`

## Implemented behavior

- Added public scoped `ExactLabelMutationRequest(BoundMutationRequest)` and made profile delete and
  export derive from it.
- Overrode the inherited before-validator under the required
  `normalize_and_validate_contract_value` name. Only raw `exact_label` bypasses NFC normalization;
  superclass normalization and strict JSON UUID conversion still apply to every other field.
  The inherited Pydantic validator proxy is narrowed to its runtime bound-callable shape with a
  local typed cast; no validation branch or global contract behavior is bypassed.
- `exact_label` is required, strict string, 1..128 Unicode code points, UTF-8 encodable, and rejects
  C0/C1 controls and surrogates. Model dumping preserves the original composed/decomposed encoding.
- Preserved raw `StepUpRequiredView.display_text` by the same scoped pattern without changing global
  `ContractModel` behavior.
- Closed profile export to exactly `{format: "ttbk", scope: "whole_profile"}` and retained mandatory
  idempotency and required-nullable grant fields.
- Changed `OneTimeDownloadView.expires_in_seconds` to a strict integer in 1..60.
- Updated generic client rules so delete/export require `exact_label`, export accepts only the two
  exact TTBK fields, invalid labels/legacy/extra export values fail before signing or transport, and
  no Unicode normalization is introduced.
- The canonical prepare/retry snapshot continues to reuse identical label bytes and idempotency
  header/key; only `step_up_grant_id` changes.
- Regenerated OpenAPI and generated TypeScript. Profile delete/export request schemas, mandatory
  `Idempotency-Key`, and 428 `StepUpRequiredView` remain published.

## TDD evidence

### Python RED

Command (tests were added before production DTO changes):

```text
UV_CACHE_DIR=/private/tmp/tuntun-owner-wire-uv-cache uv run --offline --no-sync pytest tests/contract/test_owner_api_contract.py tests/contract/test_owner_profile_consent_dtos.py tests/contract/test_owner_api_openapi.py -q
```

Observed expected failure:

```text
8 failed, 35 passed, 1 warning in 16.65s
```

Failures showed the missing exact-label base/fields, NFC-normalized confirmation text, old JSON
export literals, and old fixed-60 expiry contract.

### Client RED

The initial pre-implementation client test invocation could not start because this worktree had no
`apps/admin/node_modules/.bin/vitest`. After locating the already-installed, lock-compatible sibling
Vitest, the new tests were run against an isolated `git archive HEAD` baseline (the temporary checkout
was removed afterward):

```text
.../phase1-integration/apps/admin/node_modules/.bin/vitest run /private/tmp/tuntun-owner-wire-red.Sg4dtS/tests/unit/admin/client.test.ts --environment jsdom --root /private/tmp/tuntun-owner-wire-red.Sg4dtS
```

Observed expected failure:

```text
Test Files  1 failed (1)
Tests       2 failed | 46 passed (48)
TuntunClientProtocolError: request body field is not generated: exact_label
```

### Final GREEN

Strict DTO typing first reproduced the Pydantic decorator-proxy mismatch introduced by the scoped
superclass delegation:

```text
UV_CACHE_DIR=/private/tmp/tuntun-owner-wire-uv-cache uv run --offline --no-sync mypy --strict apps/core/src/tuntun_core/api/dtos.py apps/core/src/tuntun_core/api/profile_consent_dtos.py
apps/core/src/tuntun_core/api/dtos.py:46: error: "PydanticDescriptorProxy[ModelValidatorDecoratorInfo]" not callable  [operator]
apps/core/src/tuntun_core/api/dtos.py:50: error: "PydanticDescriptorProxy[ModelValidatorDecoratorInfo]" not callable  [operator]
apps/core/src/tuntun_core/api/dtos.py:106: error: "PydanticDescriptorProxy[ModelValidatorDecoratorInfo]" not callable  [operator]
apps/core/src/tuntun_core/api/dtos.py:110: error: "PydanticDescriptorProxy[ModelValidatorDecoratorInfo]" not callable  [operator]
Found 4 errors in 1 file (checked 2 source files)
```

After applying a narrow `Callable[[Any, ValidationInfo], Any]` cast to each inherited bound
validator, the identical command passed:

```text
Success: no issues found in 2 source files
```

Affected contract, registry, and generator tests:

```text
UV_CACHE_DIR=/private/tmp/tuntun-owner-wire-uv-cache uv run --offline --no-sync pytest tests/contract/test_owner_api_contract.py tests/contract/test_owner_profile_consent_dtos.py tests/contract/test_owner_api_openapi.py tests/contract/test_owner_api_dto_registry.py tests/contract/test_contract_generators.py -q
172 passed, 3 skipped, 1 warning in 94.20s
```

Client tests:

```text
.../phase1-integration/apps/admin/node_modules/.bin/vitest run tests/unit/admin/client.test.ts --environment jsdom
Test Files  1 passed (1)
Tests       48 passed (48)
```

Changed client and client-test ESLint:

```text
apps/admin/node_modules/.bin/eslint --config apps/admin/eslint.config.js apps/admin/src/api/client.ts tests/unit/admin/client.test.ts --max-warnings 0
exit 0, no findings
```

The exact-label C0/C1/surrogate check uses explicit Unicode code-point comparisons rather than a
control-character regular expression, satisfying `no-control-regex` without disabling the rule.

Changed client and client-test strict typecheck:

```text
.../phase1-integration/apps/admin/node_modules/.bin/tsc --noEmit --strict --target ES2022 --module ESNext --moduleResolution Bundler --lib ES2022,DOM --skipLibCheck --baseUrl .../phase1-integration/apps/admin/node_modules apps/admin/src/api/client.ts tests/unit/admin/client.test.ts
exit 0
```

Ruff and formatting:

```text
uv run --offline --no-sync ruff format --check <five touched Python files>
5 files already formatted
uv run --offline --no-sync ruff check <five touched Python files>
All checks passed!
```

Generated artifacts and whitespace:

```text
uv run --offline --no-sync python scripts/generate_openapi.py --check
openapi-typescript packages/contracts/openapi/admin-v1.yaml -o /private/tmp/tuntun-owner-wire-admin-v1.ts
cmp -s /private/tmp/tuntun-owner-wire-admin-v1.ts apps/admin/src/api/generated/admin-v1.ts
git diff --check
```

All exited 0. The TypeScript generator identified itself as `openapi-typescript 7.9.1`.

## Self-review

- Confirmed the exact-label override removes only the exact raw field before delegating to the
  superclass; it does not weaken strict UUID parsing, extra-field rejection, mapping-key checks, or
  normalization for unrelated contract fields.
- Confirmed both composed `Café` and decomposed `Cafe\u0301` survive actual JSON decoding and model
  dumping as distinct UTF-8 byte sequences for both delete and export requests.
- Confirmed actual JSON C0/C1 controls and lone-surrogate escapes reject, as do direct Python
  surrogate/control/empty/overlong inputs.
- Confirmed the client counts Unicode code points rather than UTF-16 code units, explicitly rejects
  lone surrogates, and checks that export owns exactly `format` and `scope` (not inherited fields).
- Confirmed invalid client values produce zero proof and transport calls.
- Confirmed generated schema limits/literals and route request/header/428 references.
- Confirmed no route names/paths, token transport, global `ContractModel`, higher-level UI, result
  lookup, or root-owned route files were changed by this task.

## Concerns / environment notes

- The worktree initially lacked local dependency links. The integration owner later verified the
  complete admin 117-test suite, full project typecheck, and Vite build using temporary,
  lock-compatible links to already-installed sibling dependencies. This task's directly affected
  client/test ESLint, strict typecheck, and 48-test Vitest suite are independently clean.
- One early `pnpm exec` attempt unexpectedly entered dependency installation and made blocked DNS
  probes. It was interrupted before completion; output showed `downloaded 0` and `added 0`. No lock,
  manifest, source, or installed dependency tree was changed by that attempt.
- The Python runs emit one pre-existing LangGraph pending-deprecation warning.
