# Repository mutation v2 — independent correction re-review

2026-09-23. **Scoped spec compliance: approved. Scoped code quality: approved.**
Remaining findings: **Critical 0 / Important 0 / Minor 0**. V1 finding I1 is
closed by the reviewed correction. This is a source-only verdict, not runtime,
merge, full Task3, Phase1, production, installed/home or release acceptance.

## Exact reviewed inputs

- Correction delta `search-status-repository-mutation-implementation-correction.patch`:
  `b1e5bd23e1b7a4ca57c24db0a4ffaf6a0c58f55ab5341852a507d05b0557fbc0`.
- Correction report:
  `3a7ab899a88a401d9557af00592ffbef448027ced7fd80385ee173c3dbad78f8`.
- V2 full dirty-before/final patch:
  `765d06b4103d2e1f1b93c220dab56d18c127dbf0952299cc44e7b508c148bec5`.
  The initial review read the complete v1 full-context patch; this re-review read
  the complete correction and relevant adjacent helper paths without repeating
  the 4,535-line initial review.
- V2 manifest:
  `1faa72c49e52c8f5f7b9603c260b2d1919f0b3e45654afa6a7c15aefa71fea61`.
  All five entries matched on entry. Repository:
  `ba4607bd2a1954b7d8adaedaf4b85b7ad5994e7598e92fc7a2988cbce437ed78`;
  mutation tests:
  `0c57d56c376fb1ea9f6b219f625cb3f234788558e3a0b88ae9f0d343220d875d`;
  persistence tests remain
  `7e71c3c0a90f9c3bc3babb86805e35eb3d45c2a59080cea6e6f0466787fa1fca`.
- Updated implementation report read at SHA
  `79a24c02ec421230c4857659d0d6d766f39e46362abdb2d962ff2a6635a665f4`,
  and root's v1 adjudication47684841. V1 review remains separately preserved at
  `74498da32fd76a9b1f86fd9475eb90fafc8b71191ac80752b99832ee359c75fb`.

## I1 correction and scoped regression checks

At `apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py:323`,
start now materializes the greatest retained new entry for the exact household
using `ORDER BY admission_sequence DESC LIMIT 1`. The existing parser validates
the persisted representation. Exact household matching precedes the existing
index-owner and authentic source checks. All of this executes before the first
INSERT, under the original transaction and already-claimed start permit.

The reused `_validate_index_owner` at :878 checks that the watermark exists and
bounds the retained sequence; it also rejects a retained active operation whose
exact current owner is absent. Thus the missing watermark, lagging watermark
with a would-be sequence collision, and sufficiently high watermark with an
orphaned active retained operation each fail before allocation. `_prove` follows
that metadata check, so a purported terminal entry additionally requires its
actual source proof. Audit-dependent unsupported terminals remain unavailable.
The fix neither reconstructs a watermark nor deletes or relabels retained data.

The new test at
`tests/integration/search/test_search_status_mutations.py:1076` parametrizes
watermark absent/9/10 against retained sequence10 and an unrelated operation ID.
The fixture is explicitly negative active metadata, not fabricated successful
terminal evidence. It specifically expects `coverage_mismatch`, so failure from
the intentionally absent route source cannot masquerade as the required owner
check. Reusing `_reject` at :264 proves immediate whole-database equality before
outer rollback, unchanged acknowledged cursor, terminal rollback acknowledgment,
and whole-database equality after exit. Reported v1 REDs reached DID NOT RAISE
rather than failing in setup.

The correction retains operation-UUID conflicts across current/index ahead of
this new check, exact receipt-by-turn rejection, immutable admission validation,
watermark arithmetic/int64 exhaustion, pointer predicates, and post-SQL candidate
capture. Legacy entries are excluded from the new admission-sequence lookup;
they do not acquire a watermark or new-operation identity. Empty databases and
valid empty watermarks still follow the established path. Transition, bridge,
UoW, installer/read helpers and persistence fixtures are unchanged by this delta.
The bounded check follows the accepted selector's relevant retained candidate;
it is not a new exhaustive historical audit or a replacement for the existing
startup coverage barrier. No new scope, source producer or optional dependency
was introduced.

## Runtime evidence and remaining boundaries

- Author-reported correction evidence: RED17095/1782f0 exit1, three DID NOT RAISE
  failures; complete corrected mutation GREEN99845/239dd9 exit0, 72 passed with
  one inherited warning in 37.03s. Fresh Ruff2ac615 and format5d1cfc pass all three
  owned files; source-aware mypy69451/d31cfb passes the repository. These are
  author results, not independently executed tests.
- V1 persistence35061/d29981 is reported terminal exit0: 62 passed including both
  257-source cases. It is not substituted for corrected-source evidence.
  At re-review dispatch corrected persistence94554 is LIVE; updated report still
  lists corrected full persistence, accepted bridge/transaction gates and final
  post-format mutation verification as pending. No pending gate is called passed
  here; root owns terminal evidence review and proportional fresh verification.
- The inherited LangChain `allowed_objects` warning and mypy unused
  LocalAuthentication/Quartz/Security configuration notes retain their previously
  reviewed provenance. The correction does not suppress them or turn them into
  clean whole-project output.
- Root's reused-turn adjudication is consistent with the independent initial
  review: coexistence of old sources is not itself a second operation-scoped
  repository defect. Actual admission does not prove persistent turn uniqueness.
  The required genuine reused-turn route/reservation and reservation-only tests
  remain mandatory when real writers compose, including source creation/identity,
  no adoption or resurrection, and correct reconciliation. No turn-wide financial
  absence or production zero-cost assurance follows from this review.
- Positive authentic terminal replacement, financial/route/receipt binds,
  validation and terminal events, completion, committed-start read-only replay,
  lifecycle/removal/recovery, real workflow/composition and owner/API/UI remain
  outside this implemented subset. The existing facade39 constructor failures/
  4 passes and Gate B/installed/home/release holds remain in force.

No Python/SQL/Node/import/collection, runtime tests, external activity, Git/source
edits or children were used. The only write was this report via apply_patch.
The corrected subset has no remaining source-review finding; runtime and full
integration acceptance remain explicitly with the controller.
