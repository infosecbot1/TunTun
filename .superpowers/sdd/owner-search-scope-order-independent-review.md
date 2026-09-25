# Owner Search scope/order follow-up independent review

Date: 2026-09-22. Bounded source-only review of the test-only follow-up to M1 in
`owner-search-final-independent-review.md`.

## Verdicts

- Specification: APPROVED — Critical 0 / Important 0 / Minor 0.
- Quality: APPROVED — Critical 0 / Important 0 / Minor 0.
- M1 source-proof gap: CLOSED by the twelve added parameterized cases. The actual
  returned-row scope/order guards, whole-read failure, cursor closure, rollback,
  ownership release, and recovery are directly asserted.
- Final runtime acceptance: PENDING. The follow-up report records focused 12-case
  and full-module 66-case success plus scoped Ruff/format success, but its exact
  21-module union handle `40969` was still running at review time. Root's independent
  focused rerun is also pending. This review does not convert either into a pass.
- Required browser/Playwright/a11y gate remains held, NOT RUN, and not waived. No full
  Search, home, Phase 1, merge, release, installation, or live readiness is claimed.

## Scope, identity, and checks performed

Read the released scope/order brief completely, the follow-up report completely,
and every hunk of the supplied follow-up diff. Inspected the actual amended test
with line numbers and directly compared it to the preserved before-copy. Changes
are limited to the Callable import, one cursor wrapper, and the new parameterized
test; all earlier assertions remain unchanged.

Read-only hash verification independently confirmed:

| Artifact | SHA-256 |
| --- | --- |
| Follow-up diff | `4d553d2ac027a766447fcc866531442a611dcc6de7444b255b4b11f3ab8058bf` |
| Preserved test before-copy | `1cb8a616e17ad9bc67749f421265045003b903f046ae0f2e7cb1435d7f53ac12` |
| Final amended test | `118106bc62a8b0ad8ae495cf80e0e3e0e04c6ce97f0ffaeaf409ae0a6ea6f56a` |

The 40 other paths in the original 41-input manifest all verified OK in review
command `98e1de`. Production, frontend, generated contracts, and unrelated test inputs
remain unchanged. Direct diff command `9c6b2d` returned the expected difference
status 1, not a runtime/test failure.

For concrete fixture/seam risks, inspected the existing `_profile` helper at
`tests/integration/storage/test_owner_metadata_views.py:94`, `_insert_complete` at
`tests/integration/storage/test_owner_backup_views.py:155`, and the actual
`UnitOfWork.exec_driver_sql` interface at
`apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py:120`. No unrelated
whole-increment review was reopened. No runtime, test, Python, SQL, Node, Git,
browser, listener, network, credential, or device action was performed by this
reviewer. Only this report was written, via apply_patch.

## Why the new tests close M1

All references in this section are to
`tests/integration/storage/test_owner_search_views.py` unless otherwise stated.

1. Lines 451–454 independently cross two sources, three faults, and two queries:
   twelve cases. The no-match query and valid spaces-only normalized-empty query
   would produce successful empty results if source validation were bypassed, so
   neither filtering nor the projector's empty path can hide an invalid source.

2. Lines 462–473 seed otherwise-valid real database rows. The extra profile has a
   distinct UUID from the existing owner and uses the real label-sealing helper.
   Both backups use valid complete metadata and distinct IDs; the real query supplies
   their canonical order. At lines 496–509, scope injection changes only the canonical
   household UUID scalar and asserts all other fields are unchanged. Duplicate and
   reversed faults operate on two distinct actual returned rows, without corrupting
   crypto envelopes, timestamps, or lifecycle data.

3. Lines 477–482 and 511–524 restrict injection to the new source SQL marker plus its
   exact sentinel limit, after calling the original SQL method. All auth and unrelated
   queries pass through unchanged. Exact household parameters and exactly one
   injection are asserted. The reader, enumerators, authority, UoW, and SQL worker
   are not replaced by a fake function that merely raises the expected exception.

4. Lines 76–96 implement only the cursor interface used by the production helpers.
   The wrapper obtains real row mappings and delegates close to the actual cursor.
   Lines 544–545 require both wrapper and underlying cursor closure, so merely setting
   the wrapper's flag would not satisfy cleanup proof.

5. Lines 483–490 and 536–547 require the concrete reader failure
   `PermissionError("owner_search_unavailable")` and an exact ValueError direct cause
   with the correct scope/order message. A filter fixture failure, decryption/AAD
   rejection, timeout, generic failure, or later duplicate-projector rejection cannot
   satisfy these assertions. Profile scope correctly reaches the existing shared
   parser's `invalid profile metadata scope or time`; profile ordering and backup
   scope/ordering reach the newly added search enumeration guards.

6. Lines 530–549 assert no result escaped, one actual SQLAlchemy rollback occurred,
   and the real factory released transaction ownership. The injection is bounded by
   `monkeypatch.context()`. Lines 551–556 then require a successful unmodified read
   after only that injection is restored, also proving that cleanup did not poison
   the reader/factory. The event listener is removed in finally at lines 557–558;
   the existing runtime fixture retains its real cleanup path.

These oracles directly address M1's stated failure mode. Removing an ordering guard
would either permit the malformed ordering or reach a different later error;
removing a scope guard would similarly permit the row or fail via another check.
Both alternatives fail the exact expected cause/result assertions. No production
guard removal was executed to manufacture a RED.

## Evidence interpretation and brief correction

The report records focused `34837` → `702814`, exit 0, 12 passed; full module
`80448` → `e2fd1e`, exit 0, 66 passed; Ruff `c3a343` and format `afa794`, exit 0.
The only pytest warning remains the inherited LangChainPendingDeprecationWarning.
These are author-provided terminal results, not independent reruns by this reviewer.

The initial tab/newline fixture correctly failed public query validation. Its report
honestly identifies that failure as fixture error and replaces it with legal spaces;
it does not claim a new production TDD RED. The production implementation is unchanged.

Root clarified the brief's initial error-string typo: the concrete reader emits
`owner_search_unavailable`, whereas `owner_read_source_unavailable` belongs to the
unavailable composition slot. The author's assertions use the correct unchanged
reader contract. That clarification is appropriate and is not a source deviation.

## Findings and handoff

No Critical, Important, or Minor findings in this bounded patch. M1 is closed at
source-review level. Preserve this final test identity and the unchanged-input proof,
then append the exact union's terminal result and root's focused verification before
closing final offline runtime acceptance. Keep the separate required browser gate
explicitly open.
