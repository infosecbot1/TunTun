# Owner Search corrected design/plan — independent final review

Date: 2026-09-22

## Verdict

- Spec Compliance: PASS for the scoped design and implementation plan.
- Quality: PASS; implementable after the plan's existing approval-increment prerequisite is satisfied.
- Findings: C0 / I0 / M0. No actionable correction remains from this review.

This accepts the planning artifacts only. It does not release a held execution boundary, accept the concurrent approval changes, or certify a search implementation.

## Exact inputs and full-read coverage

Read the complete design (lines 1–461), complete plan (lines 1–851), and then complete previous independent review (lines 1–163), without truncation. The design and plan hashes were checked before and after inspection and remained identical:

- `owner-search-design-draft.md`: `0d931682a1e8e8d02d5bd278a4a24a1238509f372612b4cbee10395ba6d1245a`
- `owner-search-plan-draft.md`: `b2b997f490a96947053d13a66f0235e26173c5aeba5df8b8e96decfe9b701924`
- `owner-search-design-plan-independent-review.md`: `bfe5acf6dcc61b7f5d694e221054dbf52ef98d4d5d3beef9c8c2b22a7f90e7bf`

The previous review concerns older design/plan hashes. Its findings were independently reconciled against the corrected text; author self-review assertions were not treated as proof.

## Correction verification

1. Previous I1 is resolved. Design lines 263–267 explicitly define normalized-empty queries as successful empty results, preserving the exact original query and false truncation. Lines 281–283 exclude tier 3 before deduplication, sorting, limiting, and truncation; lines 287–302 consistently rank only eligible matches. Plan Task 2 names unknown-term, normalized-empty, and nonmatching-corpus cases at lines 220–221 and supplies concrete populated-corpus oracles. Its implementation instructions at lines 285–293 perform the same empty-query branch and eligibility filtering. Task 4 also requires an HTTP witness using decoded `" \u3000 "`. The existing filter accepts length-bounded non-control text (`owner_admin_dtos.py:95–98,145–147`), so this approach needs no DTO validation change.

2. Previous I2 is resolved. Plan lines 632–642 require all twelve route targets in both English and Hindi, poisoned server labels, exact expected labels, and a literal expected table independent of the implementation's route array. This is an independent 24-case presenter witness, in addition to static catalog parity. Task 5 derives the production key from the existing route catalogue instead of adding a second mapping. The design's UI and verification sections agree. Exact record-label fidelity, distinct result identities, navigation, and the separate narrow Hindi browser case remain covered.

## Scoped consistency and concrete interface checks

The full documents retain the closed four-source corpus and exclude Phase 2 devices, private bodies, provenance, provider evidence, and new public/schema surfaces. Configured provider presence is immutable composition data. Profiles and backups use bounded complete enumeration with sentinel overflow failure, not public-page union or partial fallback. Mandatory authority SQL is correctly distinguished from source enumeration.

The specified sequence retains two real sole-owner admissions in the same UoW, explicit rollback, actual async exit, post-exit token issuance, and the final synchronous context/filter/session/time publication fence. Cancellation and cleanup remain required implementation witnesses, rather than assumed from ordinary success cases. Registration remains separate from live health. The plan keeps browser/a11y acceptance explicitly pending until its separate execution boundary is released.

Targeted independent source inspection supports the proposed interfaces:

- `api/owner_admin_dtos.py:80–102,145–168` has the twelve closed targets, existing filter/result shape, bounded results, and unique result IDs.
- `apps/admin/src/app.tsx:168–181` and `apps/admin/src/i18n.ts:452–463,1006–1017` match all twelve proposed route IDs and English/Hindi labels.
- `services/auth/owner_passkeys.py:360–384` exposes exact-factory binding and same-UoW sole-owner authorization returning an equal current context.
- `adapters/sqlcipher/owner_metadata_snapshots.py:95–135` provides the frozen snapshot/scalar tuple and scope/envelope/chronology parser needed by the proposed enumerator.
- `adapters/sqlcipher/owner_backup_snapshots.py:49–73` provides the complete selected-column layout, existing descending ordering, and scalar tuple shape.
- `adapters/sqlcipher/owner_backup_views.py:55–79` derives the current backup codec from `keys.profile`, matching the plan.
- `bootstrap/owner_read_views.py:36–71,198` already receives the provider source bundle and has the search placeholder to replace; no new container input is needed.
- `api/owner_reads.py:264–298,503–545` already checks exact query/body shape, maps ordinary reader failures to no-store 503, and performs final route-layer context revalidation.

No concrete interface conflict or required scope expansion was identified. Existing-caller fixture migration and compatibility gates are explicitly planned; their runtime success remains to be demonstrated.

## Evidence limits

Only shell text reads/searches/hashes and this report write were performed. No Python, project import, collection, tests, SQL, installation, network, browser, Git operation, production/test edit, or draft edit was performed. The six concurrently changing files identified in the assignment were not inspected. Two initial path guesses for the authority module failed; the actual `services/auth/owner_passkeys.py` path was then located and inspected.

This static review does not establish runtime matching, transaction isolation, crypto behavior, cancellation ownership, frontend rendering, generated-contract stability, or browser accessibility. Those require the implementation's named behavioral and static gates on frozen bytes. The report does not reuse the prior review's caller-graph assertions as newly executed evidence.
