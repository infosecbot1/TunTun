# Owner Search whole-increment independent review

Date: 2026-09-22. Review scope: the complete twenty-path Owner Search increment,
not unrelated dirty-worktree changes or the earlier approval increment.

## Verdict and acceptance boundary

- Source specification: APPROVED, with one nonblocking verification-coverage minor.
- Source quality: APPROVED WITH MINOR FOLLOW-UP. Critical 0 / Important 0 / Minor 1.
- Offline runtime acceptance for the reviewed frozen bytes: APPROVED WITH MINOR
  FOLLOW-UP, based on the complete terminal Node report and root's terminal Python,
  static-analysis, OpenAPI and post-final hash supplement received before report
  delivery. This verdict does not cover a future test-only M1 follow-up patch.
- Full Search acceptance / ready to merge or release: NO. The required browser,
  keyboard, layout, and accessibility gate remains held and NOT RUN. This is not
  waived by source inspection, Vitest, or a successful build. No home or Phase 1
  readiness conclusion follows from this review.

## Reviewed inputs and method

Read the complete design, complete implementation plan, released Task 6 final gate
brief, final verification inventory, and all 3,980 lines of the actual before-relative
review packet. The packet covers seven new files against /dev/null and thirteen
modified files against the preserved post-approval Owner Search before-copies.
Reviewed every changed production/test hunk, including all five fixture migrations,
the direct Task 2 overflow follow-up, and the unexecuted browser fixture.

Independently checked these identities with read-only `shasum`:

- Packet: `095c22dc6bb94d233414dd3f3430af1ad1a4cb8e56d5623794f4609c50cea92d`.
- 41-input manifest: `38305e8f50f217a31ad0dbb7bd2f94d7d6c401ea43f01fe8dcc4b23bdbb63cd2`.
- All 41 inputs matched that manifest, including all twenty changed paths and the
  21 unchanged contract/consumer/gate inputs (review command chunk `eea7b3`).

The reported HEAD is `f779ee813929fdcf142d4adc681d2704c83f3a09`; this reviewer did
not run Git. No Python, SQL, Node, tests, browser, listener, network, installation,
credential, live database, or device action was run. Only this report was written.
Component approvals were read as provenance, not substituted for source review.
The requesting-code-review/code-reviewer.md rubric guided the review.

## Strengths and requirement alignment

1. The pure projector has a deliberately narrow four-source interface. Canonical
   route labels are defined once, providers depend only on the exact reconstructed
   configuration, and query normalization does not rewrite returned record labels.
   Ranking uses the specified tier/source/label/logical-identity order, excludes
   nonmatches before limiting, preserves duplicate display labels, and does not
   rank by randomized backup ciphertext. Corpus bounds precede the empty-query
   return (`services/owner_search.py:142`, `:163`, `:242`, `:265`). The added valid
   17-profile and 257-backup overflow cases isolate the intended size branches
   before both no-match and normalized-empty paths
   (`tests/unit/api/test_owner_search_projection.py:318`, `:326`).

2. Both database sources are fully enumerated inside one run_sync callback and one
   UoW. The 17/257 sentinel queries validate every selected row, including backup
   rows that yield no candidate, and close retained cursors. Active revoked profile
   inconsistencies, malformed envelopes, lifecycle metadata, and overflow fail the
   complete read. The new helpers leave existing paged-read behavior intact
   (`owner_metadata_snapshots.py:215`, `owner_backup_snapshots.py:270`,
   `owner_search_views.py:170`). Source tests prove the post-public-page-100 match,
   accepted 16/256 boundaries, whole-read corruption failures, excluded-profile
   non-decryption, and exactly two permitted source queries.

3. The reader validates exact context/filter types and typed scalar fingerprints,
   copies authority data before awaiting, checks UTC/session/time monotonicity at
   all four samples, performs two real sole-owner admissions in the same UoW, and
   waits for explicit rollback and actual exit before sealing handles or projecting
   results (`owner_search_views.py:43`, `:110`, `:144`, `:160`). Exception conversion
   excludes cancellation and other BaseException identities. Tests exercise
   cancellation during SQL, terminal auth, rollback, exit, and the pre-exit wrapper,
   plus cleanup-secondary preservation, late scalar type mutation, and equal-instant
   non-UTC timestamp replacement.

4. Backup results reuse the real current-context handle codec after exit. Real-codec
   tests decode exact logical IDs, prove randomized ciphertext and UUID absence,
   and reject tampering and different household/session/principal generations.
   Result descriptions are null and targets remain closed route IDs.

5. Composition constructs one catalog from the supplied defaults and one reader
   from the shared production authority/factory/keys; it replaces only the owner
   search slot (`bootstrap/owner_read_views.py:96`, `:209`). Web-search status and
   audit remain unavailable. Exact fixture migrations preserve existing unrelated
   runtime assertions. HTTP tests retain real passkey login and DPoP, verify all
   four result classes and byte-exact decomposed labels through actual serialization,
   distinguish registered capability from corrupt-source availability, and reject
   a late authority revocation after reader exit.

6. UI route labels come from the existing route catalog keyed by target, while
   records remain exact server strings and React keys use result_id
   (`apps/admin/src/app.tsx:183`, `:1190`). The independent 24-case EN/HI matrix
   supplies poisoned server route labels; record and navigation tests check exact
   decomposed strings and duplicate-label identity. Pending/empty copy is truthful
   for the adopted corpus. The browser fixture covers the required combined Hindi,
   forced-colors, 320px, 200% text zoom, mixed-script, keyboard, and axe scenario in
   source, but execution remains outstanding.

## Named cross-task risks checked outside the changed hunks

- Cancellation ownership and worker cleanup: inspected
  `adapters/sqlcipher/async_unit_of_work.py:153`, `:277`, `:302`, `:345`, `:405`,
  `:433`. Terminal worker calls are shielded and drained, secondary failures are
  preserved, and ownership is released only after synchronous closure. The reader
  uses these real methods directly; it adds no detached-task lifecycle.
- Auth sharing and same-UoW admission: inspected
  `services/auth/owner_passkeys.py:360`, `:364`, `:389` and
  `api/owner_auth.py:165`. Factory identity and exact context requirements are
  enforced; current session/passkey and sole-owner checks use the supplied UoW.
- Crypto/AAD/error conversion: inspected the existing `profile_crypto.py` and
  `owner_backup_tokens.py:122`, `:136`, `:158`, `:178`. Profile labels use household,
  subject, version and purpose AAD; envelope/AEAD/UTF-8 failures become
  PermissionError. Backup scope includes current owner/session/profile generations,
  household, subject, session identity, and purpose; the full namespaced result ID
  is not accepted by the raw handle decoder.
- Shared snapshot parser behavior: inspected `_profile_snapshot` and `_snapshot`
  with their complete validation helpers. Search invokes these existing parsers
  before filtering labels and returns only detached scalar/UUID/bytes/tuple data.
- HTTP publication and label fidelity: inspected
  `api/routes/owner_reads.py:351`, `api/owner_reads.py:503`, and the unchanged Search
  DTO definitions. The filtered wrapper checks exact result/item types, maps reader
  exceptions to no-store 503, and revalidates authority after the reader. It does not
  reconstruct Search labels through the normalizing mapping validator. The reader's
  strict reconstruction followed by restoration of previously validated labels is
  covered by the real HTTP decomposed-label test.
- Frontend transport and target safety: inspected
  `apps/admin/src/api/owner-console-client.ts:713`, `:2602`, `:2612`. The validator
  returns the original result object and restricts targets to the closed route set;
  it does not normalize record labels. The changed presenter therefore receives the
  exact strings the HTTP test proves.

## Findings

### Critical

None.

### Important

None. No blocking production correctness, authorization, integration, or scope
defect was found in the reviewed increment.

### Minor M1: Direct regression coverage for returned-row scope/order faults

- References: `tests/integration/storage/test_owner_search_views.py:327` and `:499`;
  new guards at `apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_snapshots.py:238`
  and `apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_snapshots.py:285`.
- The suite proves real SQL filtering excludes foreign profiles and asserts the
  exact ORDER BY clauses. It does not directly inject a wrong-household returned
  row or a duplicate/reversed cursor sequence through the new Search enumerators.
  Those guards are explicitly named in the design's verification matrix, so removal
  of a defensive guard could go unnoticed while the normal database query remains
  correct. This is a narrow test gap, not an observed data leak or ordering bug.
- Suggested follow-up: use a bounded synthetic cursor at the enumeration seam to
  return otherwise-valid wrong-scope or out-of-order rows, assert the whole read
  fails without a result, and assert cursor closure. Preserve real auth/UoW coverage;
  this additional test should isolate the defensive branch rather than duplicate
  the existing happy-path SQL trace.
- Nonblocking for source/offline acceptance. It does not change the required held
  browser gate or authorize edits while final consumers hold the source freeze.

## Terminal test evidence and remaining verification limits

- Read the Task 1 root RED record: original real composed request returned 503
  against the expected 200 after successful setup/login, terminal `20c782`, exit 1.
  The same connected assertion remains in the final HTTP source. This is genuine
  behavior evidence, not an import/setup failure.
- Read the overflow follow-up review and independently reviewed the actual four
  cases. The prior Task 2 overflow minor is closed, not repeated as this review's M1.
- Read complete final Node evidence: 212/212 tests, 3/3 files (`13119a`), TypeScript
  (`9b7097`) and ESLint (`3a2dca`) exit 0, and Vite (`ac67e4`) exit 0 in the fresh
  `/private/tmp/tuntun-owner-search-final-build.2cAXkN`. Five frontend inputs matched
  before and after. This reviewer did not execute these commands.
- Root's final terminal supplement reports the complete 21-module Python union,
  handle `34525` to chunk `237643`, exit 0: 539 passed, one existing warning,
  294.54 seconds. OpenAPI `99190` to `24259c` exited 0 with no output. The 15-file
  Ruff/format checks `4555d5` / `03f7b1` passed. Strict mypy `39373` to `301c97`
  exited 0 for six source files using fresh cache
  `/private/tmp/tuntun-owner-search-final-mypy.DSnm3N`, with the known configuration
  note. Root's post-final check `2d9ade` matched all 41 manifest inputs. These are
  root-supplied terminal results, not new executions by this reviewer; they supersede
  the earlier live/pending status read from the report while root was appending it.
- Existing LangChainPendingDeprecationWarning and unused LocalAuthentication mypy
  configuration note are inherited evidence noise, not new product findings. The
  expected Vite external-output-directory notice is preserved in the Node report;
  no suppression, dependency upgrade, or config expansion is warranted here.
- `tests/e2e/admin-a11y-localization.spec.ts:176` has not been executed in a browser.
  Source-level localization and offline checks cannot establish real keyboard focus,
  320px/200% layout, forced-colors rendering, or zero axe findings. Required gate:
  installed local Playwright execution after its existing authority hold is released.

## Recommendation

Accept the source/offline review of the frozen packet with the nonblocking M1
recorded and preserve the terminal evidence in the final inventory. Keep browser/a11y
acceptance explicitly open and do not present this work as full Search, home, Phase 1,
merge, deployment, or installation readiness.

Root has elected to close M1 with a bounded test-only follow-up after all consuming
gates terminate. That future patch is not reviewed or accepted by this report; retain
the production hashes and issue a separate follow-up review/evidence supplement.
