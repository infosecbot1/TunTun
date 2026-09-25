### Spec Compliance

- ✅ Spec compliant. The list contract is opaque-only in the DTO and exact route boundary (`apps/core/src/tuntun_core/api/identity_memory_dtos.py:455`, `apps/core/src/tuntun_core/api/routes/owner_reads.py:330`), while the unchanged detail route still returns `MemoryView` (`apps/core/src/tuntun_core/api/routes/owner_reads.py:268`). Memory-only unavailable states, consent scheduling, handle/action bounds, five-value filtering, exact browser validation, fractional timestamp ordering, and field-specific null rendering are implemented at `apps/core/src/tuntun_core/api/identity_memory_dtos.py:38`, `apps/core/src/tuntun_core/api/identity_memory_dtos.py:381`, `apps/admin/src/api/owner-console-client.ts:1194`, `apps/admin/src/api/owner-console-client.ts:1565`, `apps/admin/src/api/owner-console-client.ts:1970`, and `apps/admin/src/app.tsx:1615`. The focused DTO/OpenAPI/browser/UI tests cover the requested list/detail split and truthful states (`tests/contract/test_owner_api_identity_memory_dtos.py:561`, `tests/contract/test_owner_api_openapi.py:213`, `apps/admin/src/api/owner-console-client.test.ts:564`, `apps/admin/src/app.test.tsx:890`). No extra reader, child-authority, reveal, mutation, or source flow appears in the task diff.
- ⚠️ Cannot verify from diff: the claimed 200-path preservation comparison and absence of prohibited external actions are operational-history claims rather than properties of the incremental patch (`.superpowers/sdd/memory-read-contract-task-1-report.md:5`, `.superpowers/sdd/memory-read-contract-task-1-report.md:104`). The controller's artifact says the full changed-path/HEAD/index acceptance audit is still pending and should complete it in Step 5 (`.superpowers/sdd/memory-read-contract-root-verification.md:33`).

### Strengths

- The implementation closes the contract at every exposed layer instead of relying on generated typing alone: Pydantic list items are `OpaqueAdminMemoryView`, the route exact-type tuple admits only that class, OpenAPI publishes only the opaque list item, and the browser parser dispatches directly to the exact opaque validator (`apps/core/src/tuntun_core/api/identity_memory_dtos.py:455`, `apps/core/src/tuntun_core/api/routes/owner_reads.py:330`, `tests/contract/test_owner_api_openapi.py:213`, `apps/admin/src/api/owner-console-client.ts:1377`).
- The browser lifecycle validator is fail-closed and mirrors the Python predicates, including exact fractional ordering rather than millisecond-rounded `Date.parse` comparisons (`apps/admin/src/api/owner-console-client.ts:1565`, `apps/admin/src/api/owner-console-client.ts:2020`). The regression cases include equivalent offset instants and a same-millisecond ordering failure (`apps/admin/src/api/owner-console-client.test.ts:564`).
- Approval bands remain separate from the new memory-only unavailable bands, with a direct negative regression at the approval read boundary (`apps/admin/src/api/owner-console-client.ts:1194`, `apps/admin/src/api/owner-console-client.test.ts:704`).
- Null review and null expiry are rendered with distinct semantics in both supported locales, and unavailable consent/storage/count bands reuse the existing localized unavailable label (`apps/admin/src/app.tsx:1615`, `apps/admin/src/app.tsx:1639`, `apps/admin/src/app.tsx:1647`, `apps/admin/src/i18n.ts:61`, `apps/admin/src/i18n.ts:390`).
- Reported verification is broad and mutually corroborated: the implementer records 163 Python and 151 admin tests plus type/lint/generator checks (`.superpowers/sdd/memory-read-contract-task-1-report.md:54`), while the controller independently records 197 Python and 151 admin tests and static gates (`.superpowers/sdd/memory-read-contract-root-verification.md:7`).

### Focused outside-diff checks

- Named risk — the changed `read("memories")` dispatch relies on the unchanged generic page validator for the 100-item cap. Checked `isPagedItemsView` and `isArrayOf`; exact page keys are retained and arrays remain capped at 100 (`apps/admin/src/api/owner-console-client.ts:1644`, `apps/admin/src/api/owner-console-client.ts:1655`).
- Named risk — raising the memory consent query maximum to five could accidentally permit duplicate values. Checked the unchanged list encoder; it rejects duplicate normalized values before canonical sorting (`apps/admin/src/api/client.ts:2082`).
- Named risk — narrowing the list route could accidentally narrow detail. Checked the unchanged detail handler; it still returns `MemoryView` through `require_exact_owner_memory_read` (`apps/core/src/tuntun_core/api/routes/owner_reads.py:268`).
- No suites were rerun: the supplied 197-Python/151-admin snapshot and static gates answer the code questions raised by the diff, as required (`.superpowers/sdd/memory-read-contract-root-verification.md:13`, `.superpowers/sdd/memory-read-contract-root-verification.md:21`).

### Issues

#### Critical (Must Fix)

- None.

#### Important (Should Fix)

- None.

#### Minor (Nice to Have)

- `.superpowers/sdd/memory-read-contract-root-verification.md:13`: the otherwise-passing Python gate still emits one inherited LangChain `allowed_objects` pending-deprecation warning. This is outside the changed slice and does not make this task untrustworthy, but it is test-output noise; track and remove it in the owning dependency/configuration work so future gates are pristine.

### Assessment

**Task quality:** Approved

**Reasoning:** The incremental change matches the bounded memory-list contract at the DTO, route, published schema, generated type, browser validator, encoder, and UI layers, with focused regressions for the risky invariants. No Critical or Important issue remains; only an inherited, non-blocking deprecation warning should be cleaned up separately.

### V2 Test-Only Re-review

- ✅ Spec compliance remains Approved. The replacement `authorizedBodyMemory` fixture is a complete generated-detail-schema-checked `authorized_body` value, so rejection now proves the browser list boundary excludes an actually valid body projection rather than merely rejecting an opaque-shaped object with the wrong discriminator (`apps/admin/src/api/owner-console-client.test.ts:67`, `apps/admin/src/api/owner-console-client.test.ts:628`).
- ✅ Quality remains Approved. Separate otherwise-valid opaque responses now carry `content`, `audience`, or exact `sensitivity` as one forbidden top-level field each and assert the precise `memories response is invalid` failure, directly covering exact-shape/private-field rejection (`apps/admin/src/api/owner-console-client.test.ts:628`, `apps/admin/src/api/owner-console-client.test.ts:744`). An otherwise-valid response with `pending_lifecycle_actions: 64` also proves the inclusive upper bound succeeds (`apps/admin/src/api/owner-console-client.test.ts:618`).
- Strength: the fixture uses the generated `MemoryBodyView` contract rather than a cast or hand-waved partial shape, while every new assertion exercises the real `client.read("memories")` response boundary (`apps/admin/src/api/owner-console-client.test.ts:15`, `apps/admin/src/api/owner-console-client.test.ts:67`, `apps/admin/src/api/owner-console-client.test.ts:744`).
- Verification evidence: the fixer reports 32 focused browser-client tests plus passing TypeScript and ESLint checks (`.superpowers/sdd/memory-read-contract-task-1-report.md:133`); root independently confirms that only this test changed across all 19 package hashes and that the fresh integrated admin gate passes 151 tests with no warnings (`.superpowers/sdd/memory-read-contract-root-verification.md:39`). No suite was rerun during this re-review.
- Preservation update: the prior cannot-verify item is resolved for this review stage by the controller's full baseline audit: 187 unchanged baseline paths, 13 expected overlaps, 6 expected additions, 206 total paths, unchanged HEAD, and empty index (`.superpowers/sdd/memory-read-contract-root-verification.md:41`). The planned final post-review repetition remains a controller gate, not a task defect.
- Critical: None. Important: None. New Minor: None. The previously recorded inherited LangChain warning remains the sole non-blocking maintenance item.

**V2 task quality:** Approved

**V2 reasoning:** The test-only delta closes the independent review's concrete coverage gaps without changing production behavior or broadening scope. The task remains spec compliant and well-tested, with no Critical or Important finding.
