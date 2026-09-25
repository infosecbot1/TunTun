# Memory read contract Task 1 implementation report

## Status

DONE. Steps 1–4 are complete. Step 5 is intentionally not claimed; the controller owns independent acceptance and preservation review. No commit, staging, install, live application, listener, browser, E2E, robot, provider, credential, installed-database, or VPN action was performed.

## Result

- Memory lists now publish and accept only exact `OpaqueAdminMemoryView` items; memory detail preserves the existing body-or-opaque `MemoryView` union and its body success path.
- Memory-only consent/storage/count metadata adds `unavailable`; approval impact enums remain narrow and reject `unavailable`.
- Consent lifecycle validation accepts `current` with a null review, requires a review for `review_due`/`stale`, forbids one for `blocked`/`unavailable`, and rejects review instants before creation.
- Browser list validation enforces exact nested keys, projection literal, aware RFC 3339 dates, lifecycle ordering, state/action invariants, safe pending-action bounds `0..64`, and memory-handle grammar/length `16..128`.
- Timestamp ordering compares normalized instants without losing fractional precision: offset-equivalent instants pass, while `.000001` before `.000002` in the same millisecond fails.
- Memory query encoding accepts at most five unique consent states and retains canonical sorting/repeated keys and all other filters/cursor behavior.
- The current card renders missing review as the existing localized unavailable label and missing expiry as the new `Does not expire` / `समाप्ति तिथि नहीं है` label. Memory unavailable impact/consent values localize as unavailable; no body/reveal/authority/source flow was added.

## TDD evidence

### RED — Python contract and route slice

Command:

```sh
.venv/bin/python -m pytest -q tests/contract/test_owner_api_identity_memory_dtos.py tests/contract/test_owner_api_openapi.py tests/integration/api/test_owner_app_composition.py -k 'memory_projection_consent_schedule_matches_truthful_state or memory_list_is_opaque_only_and_memory_unavailable_metadata_is_honest or memory_view_is_a_closed_discriminated_safe_projection_union or memory_list_schema_is_opaque_only_while_detail_keeps_both_projections or owner_memory_list_rejects_bypass_constructed_body_without_leakage or owner_memory_detail_still_returns_an_authorized_body_projection or owner_filtered_reads_delegate_exact_canonical_filter or owner_filtered_reads_reject_noncanonical_or_invalid_query_before_reader' --tb=short
```

Expected failing result: exit 1, `11 failed, 36 passed, 109 deselected`, plus one inherited LangChain deprecation warning. The failures demonstrated that body projections were accepted by the list, current/null and unavailable metadata were rejected, blocked/date was accepted, OpenAPI list items referenced the detail union, the five-state query was rejected, and the bypass-constructed body list returned success.

### RED — admin client/card slice

The package-manager wrapper attempted to access the user Corepack cache and failed with sandbox `EPERM`; no install or download was attempted. The equivalent checked-in installed Vitest entry point was then used from `apps/admin`:

```sh
node ../../node_modules/vitest/vitest.mjs run src/api/owner-console-client.test.ts ../../tests/unit/admin/client.test.ts src/app.test.tsx src/i18n.test.ts -t 'accepts only truthful opaque memory list projections|keeps approval impact bands narrower than memory-only unavailable bands|materializes generated route templates and canonical query objects exactly|renders truthful missing memory metadata|formats UI messages and follows supported browser language tags'
```

Expected failing result: exit 1, `5 failed, 1 passed, 145 skipped`. The approval narrow-band regression already passed; failures covered the old four-item encoder limit, current/null and unavailable response rejection, the missing i18n key, and misleading raw/not-scheduled card output.

### Focused GREEN

The same Python selection passed with `47 passed, 109 deselected`, plus the inherited warning. The same admin selection passed with `6 passed, 145 skipped`.

## Generated artifacts

Commands used with the installed runtimes:

```sh
.venv/bin/python scripts/generate_openapi.py --write
node node_modules/openapi-typescript/bin/cli.js ../../packages/contracts/openapi/admin-v1.yaml -o src/api/generated/admin-v1.ts  # from apps/admin
```

The TypeScript generator was rerun after implementation. Its SHA-256 was stable before and after at `f6c22c2cce4aee1dc22c766ef9d2288c5e8da1db881bc60643df509721b210cc`. `.venv/bin/python scripts/generate_openapi.py --check` also exited 0.

## Final bounded verification

- Python: `.venv/bin/python -m pytest -q tests/contract/test_owner_api_identity_memory_dtos.py tests/contract/test_owner_api_openapi.py tests/integration/api/test_owner_app_composition.py tests/unit/api/test_owner_read_composition.py --tb=short` — exit 0, `163 passed`, one inherited `LangChainPendingDeprecationWarning`, 39.42s.
- Admin: `node ../../node_modules/vitest/vitest.mjs run src/api/owner-console-client.test.ts ../../tests/unit/admin/client.test.ts src/app.test.tsx src/i18n.test.ts` from `apps/admin` — exit 0, 4 files and `151 passed`, 6.28s.
- TypeScript: `node node_modules/typescript/bin/tsc --noEmit` from `apps/admin` — exit 0.
- ESLint: `node apps/admin/node_modules/eslint/bin/eslint.js --config apps/admin/eslint.config.js apps/admin/src apps/admin/vite.config.ts tests/unit/admin tests/e2e tests/ui --max-warnings 0` — exit 0.
- Ruff: `.venv/bin/ruff check ...` over the five changed Python files — `All checks passed!`; `.venv/bin/ruff format --check ...` — `5 files already formatted`.
- Generated drift: `.venv/bin/python scripts/generate_openapi.py --check` — exit 0; regenerated TypeScript hash stable as recorded above.
- Whitespace: `git diff --check` — exit 0.
- Repository guard: HEAD remains `f779ee813929fdcf142d4adc681d2704c83f3a09`; `git diff --cached --quiet` exited 0.

The controller independently recorded a broader combined gate of `197 passed` Python (same inherited warning), `151 passed` admin, passing TypeScript/ESLint/Ruff, and passing strict mypy for the two source files.

## File inventory

Production and generated artifacts:

- `apps/core/src/tuntun_core/api/identity_memory_dtos.py`
- `apps/core/src/tuntun_core/api/routes/owner_reads.py`
- `packages/contracts/openapi/admin-v1.yaml`
- `apps/admin/src/api/generated/admin-v1.ts`
- `apps/admin/src/api/client.ts`
- `apps/admin/src/api/owner-console-client.ts`
- `apps/admin/src/app.tsx`
- `apps/admin/src/i18n.ts`

Focused tests and type assertions:

- `tests/contract/test_owner_api_identity_memory_dtos.py`
- `tests/contract/test_owner_api_openapi.py`
- `tests/integration/api/test_owner_app_composition.py`
- `tests/unit/admin/client.test.ts`
- `tests/unit/admin/client-types.ts`
- `apps/admin/src/api/owner-console-client.test.ts`
- `apps/admin/src/app.test.tsx`
- `apps/admin/src/i18n.test.ts`

Tightened-contract fixture repair:

- `tests/e2e/memory.spec.ts` — changed the exposed invalid positive handle `memory_opaque_e2e` to `memh_v1_memory_opaque_e2e`; the E2E test itself was not run, as required.
- The named suites also repaired exposed positive handles in `apps/admin/src/app.test.tsx` and `tests/unit/admin/client.test.ts`; intentional negative fixtures were preserved.

This report is the only additional task artifact: `.superpowers/sdd/memory-read-contract-task-1-report.md`.

## Self-review and preservation notes

- Rechecked list/detail separation in DTOs, route typing, published OpenAPI, generated TypeScript, runtime parser, and UI type narrowing. Detail remains the two-variant union.
- Rechecked approval sets independently from memory sets; only memory metadata accepts `unavailable`.
- Replaced millisecond-only ordering with an exact fractional comparator after identifying Python/JavaScript precision divergence; offset normalization is covered.
- Removed the obsolete body-list validation branch and helpers only after confirming they were unused; no unused detail method was added.
- Compared all 200 baseline dirty-path hashes. Exactly 13 baseline files differ, all listed above and required by this task; every other baseline hash remains unchanged. Four task files that were clean at baseline now differ: `apps/core/src/tuntun_core/api/identity_memory_dtos.py`, `tests/contract/test_owner_api_identity_memory_dtos.py`, `apps/admin/src/i18n.test.ts`, and `tests/e2e/memory.spec.ts`.
- No production/source/test/generated content changed after the controller's final verification snapshot. The post-snapshot TypeScript generation was byte-stable; this report alone was added afterward.

## Concerns

No correctness concern remains within this slice. The Python suites continue to emit one inherited LangChain pending-deprecation warning outside the changed code. The unavailable/opaque contract is deliberately only a truthful list-contract repair; it does not implement a memory reader, authority flow, detail reveal, or child-memory support.

## Consolidated final-review test-only fix

Status: DONE for the bounded P2/P3 coverage correction. Independent acceptance remains with the controller. No production/generated code, validator mock, dependency, live system, browser, VPN, index, or commit was changed.

### Changed cases

- Replaced the malformed projection-literal-only body negative with a complete generated-schema-checked semantic `MemoryBodyView`: valid handle, matching top-level/content `semantic` kinds, typed content, audience, exact sensitivity, lifecycle/impact/consent fields, and no `sensitivity_band`. The former body-or-opaque union validator would have accepted this valid body variant, so its rejection now specifically protects the opaque-only list boundary.
- Added three otherwise-valid `opaque_admin` entries, each carrying exactly one forbidden top-level private field: `content`, `audience`, or exact `sensitivity`. Each is sent in a separate `client.read("memories")` response and must produce `memories response is invalid`; the base opaque fields remain valid, isolating exact top-level shape checking. Existing nested-extra-key cases remain unchanged.
- Added an otherwise-valid opaque success page with `pending_lifecycle_actions: 64`. Existing 0/1 positives and -1/65/fraction negatives remain, covering the inclusive upper bound without coercion or clamping.
- No artificial RED run was created because production was already correct. One intermediate assertion was narrowed after the existing fractional-number case was observed to fail earlier at bounded JSON parsing rather than route response validation; the new body/private-field cases retain the exact generic memory-response assertion.

### Verification

From `apps/admin`:

```sh
node node_modules/vitest/vitest.mjs run --pool=threads --maxWorkers=1 src/api/owner-console-client.test.ts
```

Exit 0: 1 test file passed, 32 tests passed, 0 failed.

```sh
node node_modules/typescript/bin/tsc --noEmit
```

Exit 0 with no output.

From the worktree root:

```sh
node apps/admin/node_modules/eslint/bin/eslint.js --config apps/admin/eslint.config.js apps/admin/src/api/owner-console-client.test.ts --max-warnings 0
```

Exit 0 with no warnings or output.

```sh
git diff --check
```

Exit 0 with no output.

### Self-review and concerns

- The bounded fix edits only `apps/admin/src/api/owner-console-client.test.ts` and this appended report section; prior dirty work is preserved.
- The added body fixture is type-checked against the generated detail DTO rather than cast, and all assertions exercise the real browser client response boundary.
- No correctness concern remains in this test-only fix. Root still owns exact diff/hash regeneration, integrated JavaScript reruns, re-review, and independent acceptance.
