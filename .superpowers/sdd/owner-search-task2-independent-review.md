# Owner Search Task 2 independent review

Scope: Task 2's pure catalog/projection boundary only. Base condition: the four
reviewed paths were absent at the Search baseline; the review packet states HEAD
remained `f779ee8`. This is not a full Owner Search or Phase 1 acceptance review.
Per the review brief, I did not rerun Python, SQL, pytest, Ruff, mypy, Node, or Git
commands.

## Spec Compliance

- ✅ **PASS — C0 / I0 / M0.** The four-file packet implements the requested
  interfaces and no broader production binding. The projector signature is exactly
  `filters, catalog, profiles, backups`; its imports and records expose no device,
  body, summary, provenance, authority, SQL, clock, environment, or adapter input
  (`apps/core/src/tuntun_core/services/owner_search.py:3-18,142-147`).
- ✅ The authorized constant-placement amendment is followed: the sole immutable
  twelve-route scalar table is in the pure service, the catalog validator compares
  against it, and bootstrap imports it in the allowed direction to construct the
  frozen route tuple (`apps/core/src/tuntun_core/services/owner_search.py:20-35,80-108`;
  `apps/core/src/tuntun_core/bootstrap/owner_search_catalog.py:5-16`). There is no
  reverse bootstrap dependency or second production label table.
- ✅ Exact validation and canonical membership fail closed. Records require exact
  string/UUID/container/record types, catalog construction accepts only the exact
  twelve routes and either canonical OpenAI or OpenAI/Qwen, and projection rejects
  profile counts above 16, backup counts above 256, and duplicate UUID identities
  (`apps/core/src/tuntun_core/services/owner_search.py:41-49,52-139,148-167`).
- ✅ Provider observation is correct and immutable: bootstrap strictly reconstructs
  `ProviderDefaultsDocumentV1`, always adds OpenAI, and adds Qwen iff the optional row
  exists, independent of `enabled` (`apps/core/src/tuntun_core/bootstrap/owner_search_catalog.py:19-34`;
  `tests/contract/test_owner_search_catalog.py:117-161`).
- ✅ Unicode and label identity semantics are correct. Comparison uses NFC, Unicode
  whitespace split/join, then casefold; empty-normalized input returns the exact
  validated query with no results and no truncation. Profile/backup labels are
  independently strict-validated, and result construction restores the already
  validated original label after DTO validation, preserving a decomposed label's
  bytes (`apps/core/src/tuntun_core/services/owner_search.py:116-139,169-171,267-268,294-300`;
  `tests/unit/api/test_owner_search_projection.py:125-142,182-196`).
- ✅ Matching, ranking, deduplication, bounds, and truncation follow the required
  sequence. Every source is traversed, only tiers 0–2 are retained, eligible logical
  identities are deduplicated, the required `(tier, source priority, normalized
  returned label, logical identity)` key is used, and only then is `limit + 1`
  sliced (`apps/core/src/tuntun_core/services/owner_search.py:173-264,267-279`).
  Nonmatches therefore cannot consume the limit or set `truncated`; duplicate display
  labels with different UUID identities remain distinct.
- ✅ IDs, targets, labels, and null descriptions match the fixed table. Backup IDs
  namespace the opaque 81-character `backh_v1` handle, not the raw UUID
  (`apps/core/src/tuntun_core/services/owner_search.py:184-238,282-300`;
  `tests/unit/api/test_owner_search_projection.py:333-365`).
- ✅ The named behavior and catalog-parity tests are concrete. They cover English,
  Hindi, hyphenated and space route terms; Unicode fidelity; match tiers; empty and
  unknown queries; nonmatch exclusion; source ordering; duplicate labels; limits
  1/8/20; provider presence; IDs/targets/descriptions; invalid catalogs and duplicate
  identities; and the four-argument interface (`tests/unit/api/test_owner_search_projection.py:109-487`;
  `tests/contract/test_owner_search_catalog.py:79-161`).
- ⚠️ Runtime results were intentionally not independently rerun. The implementer report
  records qualifying RED `15 failed, 8 passed`, corrected pure GREEN `23 passed`,
  final dependency-direction GREEN `25 passed`, and passing format, lint, and strict
  mypy gates (`.superpowers/sdd/owner-search-task2-implementation-report.md:50-103`).
  The disclosed expected-DTO fixture correction is consistent with the explicit
  decomposed-label assertion and does not weaken the expected ID/order/target/result
  oracle (`.superpowers/sdd/owner-search-task2-implementation-report.md:61-72`;
  `tests/unit/api/test_owner_search_projection.py:125-142`).

## Focused unchanged-code checks

I inspected unchanged code only for named cross-file risks:

- **Public-contract risk:** `OwnerSearchFilter` remains query plus limit 1–20;
  `OwnerSearchResultView` retains result ID/kind/label/target/optional description;
  `OwnerSearchView` retains at most 20 results and unique result IDs
  (`apps/core/src/tuntun_core/api/owner_admin_dtos.py:80-101,145-168`).
- **Stored-label constraint risk:** profile labels remain 1–128 non-control text and
  backup confirmation labels retain their exact 8–128-character pattern
  (`apps/core/src/tuntun_core/api/profile_consent_dtos.py:58-61`;
  `apps/core/src/tuntun_core/api/lifecycle_dtos.py:45-55`).
- **Opaque-handle fidelity risk:** the current codec uses prefix `backh_v1_` and an
  exact 72-character uppercase Base32 payload, matching the pure record validator
  (`apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_tokens.py:20-32`).
- **Dependency-direction risk:** the focused contract walks domain/services/workflows
  and detects absolute and relative imports from `tuntun_core.adapters`; the new
  service has none (`tests/contract/test_dependency_direction.py:27-80`).
- **Canonical route drift risk:** the twelve route IDs/order and route-key pairs in
  `apps/admin/src/app.tsx:168-181`, and the English/Hindi values in
  `apps/admin/src/i18n.ts:452-463,1006-1017`, match the service constants byte for
  byte.

## Strengths

- The pure service is side-effect free and keeps policy/mechanics distinct from the
  small bootstrap observation boundary.
- Validation is deliberately exact rather than coercive, and output construction
  still passes through the preserved public DTOs.
- Ranking is deterministic across input ordering and considers the complete supplied
  corpus before truncation.
- Tests assert complete DTO tuples rather than only labels or counts, making result
  identity, ordering, target routing, null descriptions, and Unicode fidelity
  observable.

## Issues

### Critical (Must Fix)

None.

### Important (Should Fix)

None.

### Minor (Nice to Have)

- **[M1] Test output is not pristine.** The final pytest evidence still contains one
  third-party `LangChainPendingDeprecationWarning`
  (`.superpowers/sdd/owner-search-task2-implementation-report.md:80-82`). It is not a
  Task 2 semantic failure, but the reviewer rubric treats warning noise as a quality
  finding. A narrowly scoped warning filter or upstream dependency cleanup would make
  the gate clean without suppressing unrelated warnings.
- **[M2] Boundary branches lack direct tests.** The implementation explicitly rejects
  `len(profiles) > 16` and `len(backups) > 256`
  (`apps/core/src/tuntun_core/services/owner_search.py:164-167`), but the limit matrix
  exercises 16 profiles and only 8 backups, not the 17-profile/257-backup rejection
  edges (`tests/unit/api/test_owner_search_projection.py:286-331`). Add focused
  fail-closed assertions for both overflow sentinels; no production change is needed.

## Exact reviewed hashes

The four independently computed source/test hashes exactly match
`.superpowers/sdd/owner-search-task2-final.sha256`:

- `6fb65f5931bdc5bfca86c8659bad3619452eeb11eea4e125850f4b19f4dd5d8f`
  `apps/core/src/tuntun_core/services/owner_search.py`
- `6b9fcc05e46db26d5752545d5575bf9a695aea2e592cb8fdba35161dea511ae6`
  `apps/core/src/tuntun_core/bootstrap/owner_search_catalog.py`
- `886e62658b368f1ba47ebbb242053d8ae54db3d54fbafc5e171375f29871f562`
  `tests/unit/api/test_owner_search_projection.py`
- `a807f146727c3a10465cd14cc2f527b42e292e75076da3d219d996484e0872e1`
  `tests/contract/test_owner_search_catalog.py`

Review artifacts:

- `f67fa3bc77bd4c49355e25a761b6924b13e4a0a9a7e369a9afcb4032952a2a9e`
  `.superpowers/sdd/owner-search-task2-implementation-review.diff`
- `ebb2285805aa3003701660d15567df314e040cb15bbe72d3c751f982ecbeb0bb`
  `.superpowers/sdd/owner-search-task2-implementation-report.md`
- `c08a8f3a7650846e1cef6b5244d613fa6d51dd4b00458f32daa9c1c8f785881e`
  `.superpowers/sdd/owner-search-task2-implementation-brief.md`
- `1e63baeaa2977cbce1372c4fe38e06d975210eb748216fa4780d3596037da750`
  `.superpowers/sdd/owner-search-task2-final.sha256`
- `9e08342460c391342c0d00cee96117cd2c8cd47a765cb4c755426fc5d81c5fcc`
  `.superpowers/sdd/owner-search-catalog-placement-decision.md`

## Assessment

**Spec compliance:** PASS — **C0 / I0 / M0**.

**Task quality:** APPROVED with minor follow-ups — **C0 / I0 / M2**.

**Reasoning:** The implementation matches the Task 2 contract, preserves exact
Unicode labels, validates canonical inputs, ranks the complete eligible corpus in the
specified order, and maintains the intended dependency direction and public DTO
interfaces. The two minor findings concern gate hygiene and explicit boundary-test
coverage, not production correctness. This verdict is limited to Task 2 and does not
accept the full Search feature or Phase 1.
