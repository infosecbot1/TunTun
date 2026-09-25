# Search Status schema integration correction — independent re-review

2026-09-23. Reviewer: `/root/search_status_schema_independent_review`.

## Verdict and scope

**Spec PASS / Quality PASS for the reviewed source correction; C0 / I0 / M0.**
The original I1 is closed at prepared-source level. The corrected migration
identity satisfies the unchanged strict release naming/link contract. The
separately released package/deploy changes address the stale current-head
assertion and omitted 0022/0023 wheel mappings without weakening existing gates.

This is not a runtime, built-wheel, full schema acceptance, Task 3 or Phase 1
verdict. No production/test/config payload was applied by this reviewer. No
Python/import, SQL, Node, test/static checker, Makefile, application CLI, Git
write, network/install, installed database, credential, browser or device action
ran. Only this report was written, with `apply_patch`. Root retained sole runtime.

Read the complete correction brief, full final 195-line author report, both
package payloads, complete `apps/core/pyproject.toml`, `apps/core/hatch_build.py`,
`Makefile` and package-smoke unit module, relevant complete graph-test bodies and
the existing graph verifier. A combined initial output was truncated; the
configuration/helper/unit files and complete Makefile were reread separately.
The three larger v2 payloads were checked in their entirety by exact inverse
text comparison against the previously fully reviewed originals, not assumed
equivalent from their names or author report.

## Frozen artifacts verified

| Artifact | SHA-256 |
| --- | --- |
| Integration correction brief | `f3c5115dab2e5d3bf316c6b8325f3db69f653ef18a457d22dacab6f0b9c97709` |
| Migration v2 | `af5291d3048888a55120814e57b3197c7282a8291456dcf60a3c7894eb954bfc` |
| Schema tests v2 | `8fd360eed4f3fcadadb09cb3aad6d45fe235f8bdb487ff79eaa8bde36fcf17ea` |
| Storage callers v2 | `b597bd32e0c7107d0f5a7af9ec7e32e557d42d39f28d1647f5c883cabb2e0b7e` |
| Package/deploy tests patch | `f4be95375eed1ef7c44f6cab0f0ec5dde647b66dedea15a02f761b4a18d58034` |
| Package source patch | `fd6063dbe6061008e3d311821701ed729a8e87a19e73e34fceee3c86abab7bd1` |
| Final author correction report | `c3d5a66ea643c5b06364218d4e3e80ab8f5bba1f48078d2f9dfc4b282fc963b4` |

Original migration/test/caller artifacts remain unchanged at their prior hashes
`211b4efb7a576ef91bda83cf5c02d775d0a84069b22a92c5d55c87ad5ebfe95a`,
`552e677ad6bde605d3d2fa995fcd9f326d32015b5c9e46f019074e03fc91e357`, and
`a7fa4d7028e87d2dc8f135ca0706a7c22665303a57fee49eb84d53d707a8dad9`.
The original reviews were not edited. This report closes I1 from caller review
`77d1f47839519a49df10770c5ea2b178990601cc933c67ac0e7a5c9c1ffdb048` only at the
source level; the original schema review's full DDL/test analysis remains valid.

## I1 closure and unchanged schema/caller contracts

1. Migration v2 patch lines 2 and 8 now use matching filename stem and revision
   `0023_search_status_lifecycle`; parent remains `0022_owner_approval_evidence`
   at line 9. A fresh revision/down-revision source scan still shows the linear
   0001–0022 graph, so the candidate is the next numeric migration.
2. `storage_probe.py:608–634` is unchanged, including sequential prefix,
   filename equality, uniqueness, predecessor and branch/dependency checks.
   Its hash remains
   `b140b1fbd1a65f15fe145bfb05544efc19c11b6b7fd489b3601d2c36b12ec78e`.
   No special case or bypass is introduced to make the candidate acceptable.
3. Full inverse comparisons returned exit 0: migration v2 after undoing only
   the filename and revision substitutions equals its original patch; schema
   tests v2 after undoing only `_HEAD` equals the original; callers v2 after
   undoing the new-head token equals its original two-file patch. These are
   complete byte comparisons through `sed`/`cmp`, not Python parsing or runtime.
4. Consequently the four-table/two-index DDL, exact UUID/time/integer/null/state
   constraints, initial incomplete marker, no-backfill scope and downgrade are
   unchanged. Schema tests retain their complete fixture/assertion matrix and
   0022 predecessor. Storage callers retain the exact 64-table set, historical
   0022→0021 link, historical owner-approval `_HEAD` pins and experimental-search
   separation already reviewed.
5. Package/deploy test patch lines 53–60 update only the actual packaged graph
   test's stale expected head to 0023. The test still invokes the production
   verifier. The surrounding nonlinear-edge rejection and synthetic 0012 graph
   cases, plus real synthetic install/upgrade graph calls, are unchanged.

## Package and helper boundaries

- Package source patch lines 7–8 add exactly the two missing wheel mappings:
  existing `0022_owner_approval_evidence.py` and new
  `0023_search_status_lifecycle.py`, under their corresponding
  `tuntun_core/_migration_assets/migrations/versions/` paths. Dependency lists,
  build-system requirements, script entries and existing resource mappings are
  untouched. Both the old missing predecessor and the new head are included.
- The entire 71-line `hatch_build.py` was inspected. Its hook supplies canonical
  resource files and does not supply missing migrations. It is unchanged at
  `688d0ed3abeda626095b83e6bc6f354ee2e11dc5f4f5fb20a4f5e971b13e7842`.
  Explicit migration force-includes therefore address the actual source gap;
  the review does not assume another helper already repairs it.
- Only Makefile line 100 is replaced. The patch's complete old line matches
  exactly one line of the captured before-image. A source-text inverse check
  removes exactly seven added assertions and reverses the final-head literal;
  the result equals the original full command, preserving the order of all 83
  original semicolon-separated fragments (90 after the seven insertions).
- The seven additions check two packaged migration files, exact equality of the
  four `search_status_` table names, the exact seven-column incomplete coverage
  singleton with NULL counts, and zero rows in household/current/route-index.
  The final revision expectation advances to 0023. These values match the
  reviewed schema and do not imply source installation or complete coverage.
- Existing metadata/version, older migration, consent/guardian, enrollment,
  memory, backup, authentication/action, crypto round-trip, CLI/model and live
  resource checks remain. Shell setup, cleanup, build, environment, venv and
  install recipe steps are unchanged. Their presence in an existing Makefile
  does not authorize running them; the current task's offline/no-install holds
  still apply.
- Package-test patch lines 7–49 require both exact source→wheel mappings, both
  file-presence assertions, the new head and every new schema smoke assertion.
  All previous assertions are retained. These tests inspect source wiring; they
  are not represented as built-artifact or database-migration verification.

## Before images and intentional root adoption

| Source | Captured-before SHA-256 |
| --- | --- |
| `apps/core/pyproject.toml` | `c280755c029b805abbd2d73b0c9abb105706448fc5dc8f43811d1d576cb0d8bd` |
| `Makefile` | `baba6b7972bf9f423cfab50c87a9a4063e5da3c11ee4491a057e00ab940bd228` |
| `tests/unit/test_package_smoke.py` | `a232bbe555b8e7d929e711b228c74b309b0cccebaef7b7e132edefacf36c136e` |
| `tests/integration/deploy/test_core_macos_lifecycle.py` | `b0e18905eba484a67cd076f11c478f7b01de65baafde97fc963002856440fb40` |

These four copies are under `.superpowers/sdd/search-status-schema-package-before/`.
Fresh `cmp` checks confirm pyproject and Makefile still equal their before-images.
Both storage callers also remain equal to their captured-before files at
`4e181fcbe134cbcce1a1f319dc9794666a5bc4c7b8fb7c72dfc13230783387e4` and
`63880a3e0ccb6c9a947b4f7a7435fa35d4cd584232cb197174b335ce6ef837f1`.

Root explicitly adopted the schema and package/deploy TEST payloads during
review. I checked the entire resulting unit/deploy diffs against their captured
before-images; they match the frozen test patch. Current hashes are respectively
`f34c5f939d4eddbabeea703f31fe353413d31667cb679ce1d31d61d8b4d7e163` and
`22a476db927d9c507259fca45ffdc2573997ea793196af8453568cb35c7821c7`.
The actual schema test hashes to
`9b6dcd148a8cb48cf3733829f6b02e251d811d09b7e57ebd45b2477460847230`; decoding the
complete v2 Add File body and comparing it with that file returned exit 0.
These are intentional root-owned edits, not unexplained source drift. Do not
apply those test payloads a second time. Both old and corrected migration paths
remained absent at the review check; source adoption remains root-owned.

## Remaining verification

Root reported the named schema RED, but I neither ran nor polled its runtime;
this report does not independently certify that result. No parser/static/test
result or wheel build was observed here. After the authorized handoff, root
must adopt the corrected migration/caller/package source and verify complete
schema, historical/current migration and actual graph/package gates. A real
offline wheel must separately demonstrate the packaged migration assets and
migration behavior using the approved existing-tool route. Text-presence tests
and this source review cannot substitute for that artifact evidence.

The correction changes no Gate B, source ownership, privacy/retention or product
policy. Full repository installation, producer/recovery/cleanup integration,
owner consumer/UI and Phase 1 acceptance remain open beyond this bounded review.

## Root adoption update received before report freeze

After the source snapshot above, root explicitly reported adopting the frozen
migration-v2, callers-v2 and package-source payloads following its genuine schema
and package/deploy RED checks and fresh graph/before-image verification. The
earlier absence/before-equality statements describe my independently inspected
pre-adoption snapshot, not a claim that those actual sources remain unchanged.
Root now owns the adopted 0023 graph and its running verification. I did not poll
that runtime or convert root's in-progress gate into a PASS claim. Root also
reported that the local hatchling build entry point/package appears absent;
actual built-wheel proof therefore remains explicitly unverified and must not
be inferred from these source approvals or source-wiring assertions.
