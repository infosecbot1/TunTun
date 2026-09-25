# Memory read contract — integrated final review

## Assessment

**Needs fixes (test coverage only).** No production correctness defect was found in the reviewed incremental implementation. The browser acceptance regression does not yet establish the central body-exclusion requirement, and the explicitly required accepted count boundary is absent. Complete the bounded coverage below before accepting this slice.

This assessment concerns the 19-file `memory-read-contract-final-v1-diff.md` package (17 production/generated/test files plus the spec and plan), relative to the captured 200-path dirty baseline and HEAD `f779ee813929fdcf142d4adc681d2704c83f3a09`. It does not assess the entire pre-existing dirty worktree or authorize a commit.

## Strengths

- List/detail separation is consistent through `MemoryListView`, the exact route item-type guard, OpenAPI, generated TypeScript, browser runtime validation and existing card access. The integration test supplies an actual bypass-constructed body list and requires the uniform 503/no-store response without private content; the separate detail-body success test preserves the intended detail contract.
- Both DTO projections share the corrected consent lifecycle checks. The browser mirrors review/expiry ordering, state/erasure/action consistency, exact nested fields, memory-only bands and the 0..64 action-count bound. The timestamp comparator normalizes whole-second instants before comparing padded fractions, preserving microsecond order across timezone offsets without changing backup ordering.
- Approval storage/count sets remain narrow. Unavailable metadata is not treated as proof of consent or write authority. Existing production composition still assigns both memory readers to its unavailable function (`apps/core/src/tuntun_core/bootstrap/owner_read_views.py:80` and `:83`).
- Current cards distinguish unavailable review from non-expiring records and use paired English/Hindi messages. The fixture-only E2E handle repair is appropriate; no browser execution was needed.
- Canonical five-state filter encoding retains the other filter fields, repeated-key transport, sorting and cursor behavior. Generated list definitions shed body-only fields while the separately published detail union remains intact.

## Findings

### Important — P2: cover real body and opaque private-field rejection at the browser boundary

**Location:** `apps/admin/src/api/owner-console-client.test.ts:597`.

The sole body-shaped negative case changes only `projection_kind` on an opaque fixture. It retains `sensitivity_band` and lacks `audience`, exact `sensitivity`, and `content`, so it is not a valid body projection. A regression that restored the former body-or-opaque validator could reject this malformed case while accepting a real body list. The new regression also has no otherwise-valid opaque item with top-level `content`, `audience`, or exact `sensitivity`; its extra-key cases cover only nested impact/consent objects.

**Why it matters:** metadata-only list privacy is this slice's central contract, and the spec and Step 1 explicitly require browser body-bearing list rejection and exact opaque shape coverage. The route regression verifies a different boundary and cannot replace this client test.

**Fix:** exercise `client.read("memories")` with a complete valid body projection in a list, and separately with otherwise-valid opaque entries carrying the forbidden top-level private fields. Require the memory-response validation error. These tests should fail if the old body-union behavior is restored or opaque top-level exact-key checking is removed. Keep the existing backend body-detail success regression.

### Minor — P3: exercise the inclusive valid count boundary

**Location:** `apps/admin/src/api/owner-console-client.test.ts:590`.

The valid cases cover pending action counts 0 and 1, and negative cases cover -1, 65 and a fraction, but none accepts 64. The spec explicitly calls for 0/64/-1/65/fraction coverage. The source correctly implements the inclusive bound; this is a missing planned assertion, not an observed runtime defect.

**Fix:** add an otherwise-valid opaque page with `pending_lifecycle_actions: 64` and require successful `client.read("memories")`. This guards the upper bound against becoming exclusive.

## Verification and scope

- Read the complete design, plan, implementation report and root verification record, and inspected the incremental DTO, route, OpenAPI/TypeScript, low-level encoder, owner-console parser, card/i18n, fixture and test changes.
- Cross-cutting reads were limited to named risks: existing exact route guards for bypass-constructed item handling; generic page/JSON validation for bounds and body transport; production memory-reader bindings for unavailable-source versus authority; existing DTO/browser tests to check whether the missing cases were already covered.
- Reviewed the recorded distinct root gate of 197 Python tests and 151 JavaScript tests, passing TypeScript, ESLint, Ruff/format, strict mypy on the two Python source files, and generator checks. The implementer's overlapping counts are not added to these totals. The inherited LangChain warning and unused mypy override note remain accurately scoped in the verification record.
- Did not rerun known-green suites, start a service/browser/listener, access real data or change source/test/generated files. Only this review report was written. Source preservation and the final HEAD/index/hash gate remain the controller's responsibility after any consolidated fix wave.
- No production reader, reveal client/UI, child guardian/consent/approval binding, or physical readiness was delivered by this slice; none is claimed by this review.

## Unmet acceptance requirements

The browser body-exclusion/exact-private-field regression and accepted count-64 case above remain open. The independent controller acceptance/preservation step also remains pending. No other unmet implementation requirement was identified in the bounded package.

## Final v2 re-review — Approved

**Integrated verdict: Approved.** Both original coverage findings are resolved. The earlier findings and assessment remain above as review history; this assessment supersedes their open status. No additional correctness or acceptance-coverage finding remains in this bounded slice.

- **P2 resolved:** `apps/admin/src/api/owner-console-client.test.ts:19` derives the body fixture type from the generated detail DTO, omitting only schema metadata `$defs`. The concrete fixture at `:67` contains a valid handle, matching semantic kinds, complete content, audience, exact sensitivity, all required lifecycle/impact/consent values, and no opaque-only sensitivity band. The old browser body-union validator would accept this fixture. At `:628`, the test supplies that full body projection plus three independent, otherwise-valid opaque entries carrying exactly one extra `content`, `audience`, or `sensitivity` field. Each travels through the real `client.read("memories")` path and must produce `memories response is invalid` at `:744`; an earlier unrelated parse failure cannot satisfy that assertion. These cases now protect both body exclusion and exact opaque top-level shape.
- **P3 resolved:** the positive case at `:618` supplies `pending_lifecycle_actions: 64` and is included in the successful page comparisons at `:741`. Existing 0/1 positives and -1/65/fraction negatives remain intact, establishing the inclusive boundary.

Reviewed the precise `memory-read-contract-final-fix-delta.md`, the appended implementation-report section, and the current test fixture/assertion lines. The controller's 19-entry manifest comparison reports only this test file changed; production, generated artifacts, spec and plan are unchanged. The report records 32 passing focused client tests, passing TypeScript, ESLint and whitespace checks. The controller additionally reports all four admin suites passing again: **151 tests, 6.10s, no warnings**. Prior 197-case Python and other static/generator results remain same-code evidence; overlapping counts are not accumulated. No suites were rerun during this re-review and no source/test/generated files were modified.

No unmet implementation or regression-coverage requirement remains from this review. The controller still owns its final preservation/checkpoint gate. This approval does not claim a wired memory reader, detail reveal flow, child authority bindings, or physical readiness, and does not authorize staging or committing.
