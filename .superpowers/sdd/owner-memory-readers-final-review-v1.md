# Owner memory readers — final integrated review v1

## Scope and review basis

Reviewed the complete current owner-memory-readers increment across all five component tasks against the full normative design and implementation plan, including the Task 3 canonical action-row handoff and Task 5 memory-only result reconstruction refinements. Base and HEAD are `f779ee813929fdcf142d4adc681d2704c83f3a09`; this is an uncommitted increment over the captured dirty baseline, not an empty HEAD-to-HEAD review.

Read `.superpowers/sdd/owner-memory-readers-final-v1-diff.md` in bounded chunks through line 10265/EOF, including all 24 packaged paths. The unchanged `test_consent.py` entry is a compatibility anchor, not an invented change. Read all five component implementation reports, the accepted Task 1 v2, Task 2, Task 3 v2, Task 4 v1, and Task 5 v2 reviews, root verification, and complementary compatibility evidence. Earlier pending/failure statements in those chronological records are superseded only by their explicitly recorded later results.

Independently ran the read-only manifest check:

```sh
jq -r '.[] | "\(.sha256)  \(.path)"' .superpowers/sdd/owner-memory-readers-final-v1-hashes.json | shasum -a 256 -c
```

All 24 entries matched. The root static v2 manifest's 22 source/test entries also matched. No source or test was changed, no broad suite was repeated, and no unresolved source doubt required a diagnostic test. This report is the reviewer's only write.

## Strengths

- **Authority stays canonical.** `apps/core/src/tuntun_core/adapters/sqlcipher/memory_projection.py:438` reloads exact metadata, requires actual current owner authority for the browser purpose, validates current active profile scalar shape, and completes historical/current child authority, guardian, exact receipt, and integrity checks before the policy branch at line 639. `apps/core/src/tuntun_core/services/identity/consent.py:455` provides authenticated negative temporal facts through the existing consent service; its shared verification helpers preserve the legacy require-current temporal denial ordering at line 435. No owner-side receipt lookup or replacement consent engine was added.
- **The retained-expiry exception is purpose-specific.** Browser metadata authorization and exact body SQL agree on the exception (`memory_projection.py:509`, `memory_projection.py:692`), while recall/export remain expiry-constrained. Exact body reload, reauthorization, content-kind validation, and final child claim verification still precede return (`memory_projection.py:662`, `memory_projection.py:725`). An authorization object remains an expected snapshot, not a bearer capability.
- **Tokens fit the unchanged contracts and bind the real session.** `apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_tokens.py:80` derives four separate keys; handle and cursor encodings have strict canonical decoding and purpose separation. The common scope at line 300 and complete filter scope at line 337 bind the actual stable session fields, all ten non-cursor filters, and fixed server order. Moving idle expiry is instead enforced by fresh session checks. Related references are parent/session-bound non-resolving HMAC pseudonyms, with no raw related IDs or label lookup.
- **Pending facts preserve canonical action semantics.** `apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_snapshots.py:134` uses exact current-version scalar memory-proposal facts and authenticates direct deletes through the injected proposal service before target/version qualification. Authenticated nullable actors remain distinct from draft targets. Both namespaces count independently, scans use 128-row keyset batches without a raw cap, and the 65th qualifier fails. Future creation and counted expiry bounds are retained. The action repository correction at `apps/core/src/tuntun_core/adapters/sqlcipher/action_repositories.py:272` changes only bounded scalar transport for `lock`; the existing registered repository, parser, query, missing-row error, and service authentication remain in place.
- **The reader consumes the upstream safeguards completely.** `apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_views.py:216` checks exact current session equality and fresh time after authority awaits. Detail at line 301 uses three rollback-only phases for BODY and two for OPAQUE; final comparison includes every canonical decision field except `checked_at`, exact metadata, and pending facts through the fingerprint at line 94. List at line 397 repeats selection from the original boundary, compares returned and eligible-lookahead fingerprints, records transitions before excluding NONE/nonmatching candidates, and mints tokens only for returned rows. Conservative boundary crossing produces retry failure, not a partial page or speculative cursor.
- **Complete content and truthful metadata remain separate.** Explicit seven-kind conversion at `owner_memory_views.py:567` preserves ordered fields and bool-versus-int policy values. Incompatible content fails the request without truncation, coercion, or opaque fallback. List and opaque detail do not call body conversion; storage, related-count, review, and adult consent summaries remain unavailable/null where no authoritative persisted source exists. Exact pending-delete precedence and stored expiry are preserved.
- **Production composition and route publication agree.** `apps/core/src/tuntun_core/bootstrap/owner_read_views.py:21` requires the original exact query/proposal dependencies and one existing production session authority, and binds a single reader to both memory ports. `apps/core/src/tuntun_core/bootstrap/owner_mutations.py:106` forwards the existing runtime objects. `apps/core/src/tuntun_core/api/owner_reads.py:354` strictly rebuilds exact memory results with serializer warnings as errors and protects real equality inside the ordinary-exception boundary. Final owner revalidation stays outside that catch, preserving existing final-auth 401 and request 422 behavior; unrelated read routes and wire models are untouched.
- **Coverage exercises the integrated path.** The tests contain real writer-produced K2/N1 records, all durable child kinds plus adult working, actual P256/production-session ASGI list-to-detail acceptance, canonical action-envelope reload, SQL projection observation, rollback/no-refresh assertions, non-guardian opaque results, and committed/time-driven changes across phase boundaries. Long denied/nonmatching prefixes, eligible lookahead, same-visibility authority changes, future negative-consent activation, exact 64/65 counting, and malformed successful DTOs are covered with substantive assertions.

## Integrated plan alignment and preservation

**Spec compliance: PASS at source-review level.** All five source responsibilities compose into the specified current-owner list/detail behavior. The two normative refinements are implemented within their expanded ownership: canonical action row transport and memory-only exact-result reconstruction. No additional schema, wire field, request sort, mutation grant, second authority service, inactive-profile policy, approval discovery, or permanent unavailable fallback appears in this increment.

The previous component caveats are resolved at the integration level: Task 4 consumes the approved typed decision/time API, exact token types, and authenticated pending source; Task 5 uses that reader with the original runtime services and production sessions. The corrected route equality boundary is present in the hash-verified final package. The permitted child BODY path actually succeeds; it is not merely a wired opaque/unavailable adapter.

Named outside-package integration checks were limited to concrete seams:

- `apps/core/src/tuntun_core/api/owner_auth.py:169`: reconstructing `OwnerRequestContext` rejects non-loopback and non-null LAN generation, including the empty-list path before token minting.
- `apps/core/src/tuntun_core/services/memory/child_authority.py:77` and line 154: the existing strict record authority model validates child-safe audience evidence, and the existing commitment service authenticates that complete model. The canonical body continuation verifies the final claim.
- `apps/core/src/tuntun_core/services/actions/proposals.py:360` and line 410: reload uses the registered lock, authenticated envelope, exact binding/ordinary projections, and persisted provenance. Pending inspection adds no mutation execution policy.
- `apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py:277`, line 433, and `apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py:138`: exceptional exits roll back unfinished transactions before closure. Explicit success rollback is not the only cleanup path.
- The unchanged canonical recall/export continuation retains its own purpose and expiry restrictions; the browser exception does not flow into those consumers.

The incremental package does not alter the accepted child writer, DTOs, migrations, worker allowlists, or retention limits. Root records preservation of the 267-path dirty baseline with 255 unchanged paths, 12 assigned overlaps, and 11 assigned additions, with unchanged HEAD and empty index. That whole-worktree preservation audit is root-provided evidence; the reviewer independently verified the packaged bytes, not every unrelated baseline path.

## Issues

### Critical — must fix

None identified in the complete reviewed increment.

### Important — should fix

None identified in the complete reviewed increment. The outstanding combined execution result below is a verification prerequisite, not a demonstrated source defect.

### Minor — retained tooling noise

- `.superpowers/sdd/owner-memory-readers-task-4-report.md:384` and `.superpowers/sdd/owner-memory-readers-task-5-report.md:296` (warning also at line 303): the recorded passing gates retain the inherited LangChain pending-deprecation warning and unused mypy configuration note. They do not originate in this increment and do not change its correctness verdict, but validation must not be described as warning-free. Track them with the owning dependency/tooling work; do not silently suppress them in this slice.

## Execution evidence and limits

The following are recorded completed component/root evidence, not test runs performed by this reviewer. Counts overlap and must not be added:

- Task 1 v2: seven required suites, **322 passed**, with preserved warning; focused root correction/compatibility checks also passed.
- Task 2: token/profile-cursor suites, **137 passed**, with preserved warning.
- Task 3 v2: snapshot/transaction/repository/action-boundary suites, **220 passed**, with preserved warning; root also exercised the authenticated subjectless regression and existing writer/profile mutation paths.
- Task 4: required four-suite gate, **243 passed**, one warning, session `98309` terminal exit 0. Its three reviewed hashes remain unchanged; this resolves the earlier component review's pending-execution caveat.
- Task 5: original required composition/runtime/writer gate **75 passed** and owner-app suite **110 passed**; the subsequent equality correction has its fresh complete two-file gate **135 passed**, one warning, session `51618` terminal. Root independently reproduced the original failure and corrected uniform 503.
- Complementary public-contract/profile suites: **103 passed**, one warning. These are limited compatibility evidence, not a replacement for runtime tests.
- Root's corrected static gate: Ruff and format-check on all 22 source/test files, and mypy on all nine production files passed. The existing unused-config note remains recorded.

**Unresolved at this report's completion:** corrected full 21-suite root run `84301` is still pending in the supplied evidence. Its intended result artifact is `.superpowers/sdd/owner-memory-readers-root-final-v2.xml`. I did not duplicate or poll that root-owned run and do not claim it passed. Root must record its actual terminal result against the reviewed hashes and resolve any failure before closing final verification.

The obsolete combined run `89779` was deliberately interrupted after a real review defect. Its partial progress and interrupt teardown are expressly excluded from passing evidence. Earlier interrupted/unrecorded Task 4 runs likewise do not substitute for its now-completed required gate.

## Recommendations

1. Record the corrected root combined run's actual result and final preservation audit before closing the final plan gate. Keep this source verdict separate from the still-pending execution evidence.
2. Preserve the frozen hashes and component evidence. Any material source/test change after this snapshot needs review of that new delta and proportionate verification.
3. Retain the documented live-keyset and conservative temporal-retry behavior. Performance optimization should preserve complete eligible selection, exact counts, and final authority checks.

## Assessment

**Integrated Spec Compliance:** PASS at source-review level.

**Integrated Quality:** Approved; no remaining Critical or Important source finding.

**Ready for final acceptance of this offline increment?** Source: yes. Final verification: pending the corrected root combined run and root's final preservation closeout. No source fix is requested by this review.

This verdict covers only the hash-verified uncommitted current-owner memory-reader increment and its local in-process/private synthetic SQLCipher/P256 evidence. It grants no commit/merge authority and makes no installed/home, public listener/browser, historical administration, full-project, or full Phase 1 completion assertion.
