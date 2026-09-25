# Owner Consent Reader Task 2 Report

Date: 2026-09-21 (Asia/Singapore)

## Scope and constraints

Implemented only the Task 2 closed consent projection DTO, generated OpenAPI/TypeScript
artifacts, strict browser contract, and session-fenced `profileConsents(profileId)`
facade. Read the Task 2 brief, the complete normative design, and the companion plan's
Global Constraints before editing. No App/i18n/reader/canonical-service files were
edited. No Git writes, installs, network access, listeners, browser sessions, real
database, Keychain, provider, robot, VPN, or credential operations were used.

The public interface published for Task 4 is:

```ts
export type ConsentListView = Omit<
  components["schemas"]["tuntun_core.api.profile_consent_dtos.ConsentListView"],
  "$defs"
>;
export function requireConsentListView(value: unknown, profileId: string): ConsentListView;
profileConsents(profileId: string): Promise<ConsentListView>;
```

The facade uses the existing generated low-level GET only; no low-level transport API
was added.

## RED evidence

1. DTO projection RED after adding the intended contract tests:

   ```text
   .venv/bin/pytest tests/contract/test_owner_profile_consent_dtos.py -q --tb=short
   12 failed, 32 passed, 1 warning
   ```

   Intended failures were the old non-null `updated_at`, absent projection-only states,
   accepted impossible state/date combinations, and accepted duplicate purposes. A
   test-only missing `json` import was found in the first broader run and corrected
   before the recorded feature RED above.

2. Guard RED:

   ```text
   node node_modules/vitest/vitest.mjs run src/api/consent-contract.test.ts
   1 failed suite; import ./consent-contract could not be resolved
   ```

   This was the expected absent focused contract module.

3. Facade RED:

   ```text
   node node_modules/vitest/vitest.mjs run src/api/owner-console-client.test.ts \
     -t 'profile consents|consent request'
   4 failed, 51 skipped
   ```

   Each selected behavior failed because `client.profileConsents` did not exist.

## GREEN and implementation evidence

- DTO now has projection-only `ConsentListState`; `ConsentState` remains the mutation
  receipt state. `ConsentView.updated_at` is required and nullable with no default.
- DTO validators implement the complete six-state/date matrix, strict aware dates,
  grant/updated instant equality, strict expiry ordering, expired-required expiry,
  both authenticated authority-change forms, safe UTF-8 text, and unique purposes.
- Generated nested and standalone `ConsentView` schemas both use
  `ConsentListState`; both emit required nullable `updated_at` without a default.
- Guard validates canonical profile binding, exact plain-object fields, all nine closed
  purposes, all six states, zero through eight unique entries, aware valid timestamps,
  date/state relationships, and bounded safe UTF-8 display copy. It performs no
  browser-clock currentness assessment.
- Facade rejects a noncanonical UUID before I/O, uses exact generated
  `path: {profile_id}`, validates after await, and fences both success and failure from
  a replaced concrete client/session revision. Synthetic nonce transport tests exercise
  the actual facade.

Focused GREEN checkpoints:

```text
node node_modules/vitest/vitest.mjs run src/api/consent-contract.test.ts
39 passed

node node_modules/vitest/vitest.mjs run src/api/consent-contract.test.ts \
  src/api/owner-console-client.test.ts -t 'requireConsentListView|profile consents|consent request'
43 passed, 51 skipped
```

## Generator evidence and exact artifact delta

The installed local generator was verified first at
`apps/admin/node_modules/openapi-typescript/bin/cli.js`; no package runner or installer
was used.

Commands:

```text
.venv/bin/python scripts/generate_openapi.py --write
cd apps/admin
node node_modules/openapi-typescript/bin/cli.js \
  ../../packages/contracts/openapi/admin-v1.yaml \
  -o src/api/generated/admin-v1.ts
```

Exact semantic generator delta:

- `ConsentListView/$defs/ConsentView.state` and standalone `ConsentView.state` now
  reference a closed `ConsentListState` containing `granted`, `revoked`, `expired`,
  `missing`, `not_yet_valid`, and `authority_changed`.
- Nested and standalone `ConsentView.updated_at` are `date-time | null`, are in
  `required`, and have no default.
- Generated TypeScript mirrors both nested and standalone shapes with the six-state
  union and `updated_at: string | null`.
- No wire fields were added.
- `ConsentReceiptView/$defs/ConsentState` remains exactly the four-state union
  `granted | revoked | expired | missing`.

Drift checks:

```text
.venv/bin/python scripts/generate_openapi.py --check
exit 0

node node_modules/openapi-typescript/bin/cli.js \
  ../../packages/contracts/openapi/admin-v1.yaml \
  -o /private/tmp/owner-consent-client-check.49bZbJ/admin-v1.ts
cmp -s src/api/generated/admin-v1.ts \
  /private/tmp/owner-consent-client-check.49bZbJ/admin-v1.ts
exit 0
```

The canonical YAML `ConsentReceiptView` schema SHA-256 was captured before editing and
again after final generation. Both values are:

```text
d2b5d98b1e4747e56951f6498041660c8cb1f0f8350a39a11b77cb49307b8f15
```

Contract tests also assert the mutation receipt rejects `not_yet_valid` and
`authority_changed`.

## Final covering and static evidence

```text
.venv/bin/pytest tests/contract/test_owner_profile_consent_dtos.py \
  tests/contract/test_owner_api_openapi.py -q --tb=short
63 passed, 1 inherited LangGraph pending-deprecation warning

cd apps/admin
node node_modules/vitest/vitest.mjs run \
  src/api/consent-contract.test.ts src/api/owner-console-client.test.ts
94 passed

node node_modules/typescript/bin/tsc --noEmit
exit 0

node apps/admin/node_modules/eslint/bin/eslint.js \
  --config apps/admin/eslint.config.js \
  apps/admin/src/api/consent-contract.ts \
  apps/admin/src/api/consent-contract.test.ts \
  apps/admin/src/api/owner-console-client.ts \
  apps/admin/src/api/owner-console-client.test.ts \
  tests/unit/admin/owner-console-client-types.ts --max-warnings 0
exit 0

.venv/bin/ruff check apps/core/src/tuntun_core/api/profile_consent_dtos.py \
  tests/contract/test_owner_profile_consent_dtos.py \
  tests/contract/test_owner_api_openapi.py
All checks passed

.venv/bin/ruff format --check apps/core/src/tuntun_core/api/profile_consent_dtos.py \
  tests/contract/test_owner_profile_consent_dtos.py \
  tests/contract/test_owner_api_openapi.py
3 files already formatted

MYPYPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src \
  .venv/bin/mypy --strict --follow-imports=silent \
  apps/core/src/tuntun_core/api/profile_consent_dtos.py
Success: no issues found in 1 source file
```

The mypy run retained only its informational note that the platform-specific override
section was unused. The full TypeScript run passed at the Task 2 freeze point; later
concurrent Task 4 edits are outside this report and require root's combined covering run.

## Affected path hashes

```text
1d61ab6490bd8be5fd900a5191bf8a36bac4a24998096ecad8cb328885320cb6  apps/core/src/tuntun_core/api/profile_consent_dtos.py
05032af64eee66cda261344706ff925091b2da4233a520ed9781b02368e85752  tests/contract/test_owner_profile_consent_dtos.py
587ab28f10c93845602ed18de39f2e7bdaf3a1dd41ef7252483f1d16e5a430e6  tests/contract/test_owner_api_openapi.py
5bdd181e08ae3252a7c01a5ef6e032b572c63d64cd1a0141384c2117d09a84ae  packages/contracts/openapi/admin-v1.yaml
83e5ee295ff9f4f1212cacd2caf1871f496bf18823888639ba32b682449ec036  apps/admin/src/api/generated/admin-v1.ts
26fe3201b526670fe81bc05b1b0dfc6e7a4fa08962c997b402616ef648ab2d66  apps/admin/src/api/consent-contract.ts
9515321e094010db5185d442397c6689d9e7974171528cf20450c0cb2771e456  apps/admin/src/api/consent-contract.test.ts
e96bd278d00a7f395dfa7e1511f584572163d153ff24d277855d69702e8b8c7b  apps/admin/src/api/owner-console-client.ts
58e9361326b0eb197f7b9a4572f0947d89fb4c20c8fa644daaa783ab7dfd6f78  apps/admin/src/api/owner-console-client.test.ts
2838aa6018310813e39d6ded414c80825a15e809ec91e2288ee1f26bd9f49431  tests/unit/admin/owner-console-client-types.ts
```

The report itself is intentionally excluded from the source freeze manifest because it
contains that manifest.

## Process handles, temp artifacts, and concerns

- Unified exec session `69453` was the initial broad DTO RED and closed with exit 1.
- Unified exec session `6378` was the initial DTO/OpenAPI GREEN and closed with exit 0.
- All final verification commands completed synchronously with no surviving process
  handles. No server, listener, browser, or watcher was started.
- Byte-for-byte generated-client checking left the private synthetic temp artifact
  `/private/tmp/owner-consent-client-check.49bZbJ/admin-v1.ts`; it contains only the
  generated public contract and is not used by source/runtime.
- No known Task 2 correctness concern remains. Integrated Task 3/Task 4 behavior and
  any later concurrent shared typing changes remain root-owned acceptance work.

## Review follow-up: distinct max-eight coverage

The Task 2 reviewer identified a Minor test-quality issue: the nine-item rejection
fixture repeated `face`, allowing duplicate-purpose rejection to mask a regression in
the independent maximum-eight check. The fixture now uses all nine distinct allowed
purposes, including `private_beta_child_trial`. The separate two-`face` assertion is
retained to cover duplicate rejection. No production, generated, or schema file was
changed.

Fresh verification:

```text
cd apps/admin
node node_modules/vitest/vitest.mjs run \
  src/api/consent-contract.test.ts src/api/owner-console-client.test.ts
94 passed (39 consent-contract, 55 owner-console-client)

node apps/admin/node_modules/eslint/bin/eslint.js \
  --config apps/admin/eslint.config.js \
  apps/admin/src/api/consent-contract.ts \
  apps/admin/src/api/consent-contract.test.ts \
  apps/admin/src/api/owner-console-client.ts \
  apps/admin/src/api/owner-console-client.test.ts \
  tests/unit/admin/owner-console-client-types.ts --max-warnings 0
exit 0, no output
```

Updated test hash:

```text
c67fd8fa37d5f0e25c75fd3ecaf8ec2404c94bce27c1f24f7d6f988bc6dfb44b  apps/admin/src/api/consent-contract.test.ts
```

The other nine Task 2 source/test/generated hashes remain byte-for-byte identical to
the preceding manifest.
