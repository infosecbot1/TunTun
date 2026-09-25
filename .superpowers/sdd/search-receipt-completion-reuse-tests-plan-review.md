# Receipt completion reuse test plan — independent source review

Status: **changes requested**. One concrete blocking finding. This is a source-only review, not a runtime result or production/test-staging release.

Reviewed the complete 740-line reuse plan, its complete proposed module, the current capture/receipt/native fixture paths, and the selected witness/repository/native-shell/design plans. No Python was edited or imported; no tests, collection, lint, formatting, Git, installation, network or database execution was performed. This Markdown review is the sole edited artifact.

## Finding

### P1 — full same-household B receipt fails in unchanged household-only observation helpers

Plan anchors: `search-receipt-completion-reuse-tests-plan.md:15`, `:37`, `:139`, `:329`, `:732`.

`test_same_graph_a_and_b_each_finish_real_receipt` deliberately retains A's route index and opens B in A's household. It then calls `_finish_receipt(..., record=b)`, which calls the unchanged `_receipt_cursor` genuine producer. This is the correct positive scenario, but the reused producer's observation path assumes only one route index per household:

1. `_receipt_cursor` invokes `test_search_status_receipt_signing._validated`, whose first-pass transition uses `test_search_status_validation_transitions._attempt`.
2. `_attempt` calls `_projections(db, permit._key.household_id)` inside its real transition worker (`test_search_status_validation_transitions.py:191`).
3. `_projections` selects `search_status_route_index WHERE household_id=?` and calls `.one()` (`:151–156`). Once B has started, A and B are both valid retained index rows for this household. The read raises `MultipleResultsFound`; the genuine first-pass transaction rolls back instead of producing B's receipt.
4. Even if that read alone were corrected, `test_search_status_receipt_signing._assert_bound` repeats the household-only index `.one()` (`:251–254`), creating a second failure later in the same genuine producer path.

The plan explicitly requires unchanged helper-file hashes and staging only the new module. It contains no migration for either read. Therefore this case cannot become green solely by implementing the accepted production plans. This is fixture incompatibility, not a meaningful missing-production-behavior RED.

Required correction: provide complete, narrowly scoped operation-key observation migration for both helpers, updating the plan's file ownership/staging/hash constraints with ROOT approval. Use the actual current operation key (household, admission sequence, operation identity) to select its route index, while retaining A and preserving the existing genuine producer, entry audit, transition/write, signed-source verification, and full-exit assertions. A complete local helper variant is also possible, but must preserve those genuine paths explicitly; simply deleting A's index, weakening `.one()` to an arbitrary row, fabricating B's receipt, or skipping the full B case is not an acceptable correction.

The start-only adjacency, rollback and corruption cases do not invoke a B receipt producer, so they do not encounter this specific defect. The interleaved full-receipt case uses different households for A and B and is also unaffected by this specific read ambiguity.

### Exact minimal observation-only correction

ROOT requested the precise signature/caller delta. The following is proposed source text for the revised plan, not an edit to Python. Keep the household-unique current-row query and its explicit key assertions unchanged; scope only the multi-operation historical index read.

Replace `_projections` in `test_search_status_validation_transitions.py` with:

```python
def _projections(db, key):
    current = db.exec_driver_sql(
        "SELECT operation_id,admission_sequence,revision,phase,validation_entered,"
        "reservation_id,route_authorization_id,receipt_id,cleanup_complete "
        "FROM search_status_current WHERE household_id=?",
        (key.household_id.bytes,),
    ).one()
    index = db.exec_driver_sql(
        "SELECT operation_id,admission_sequence,revision,phase,validation_entered,"
        "reservation_id,route_authorization_id,receipt_id "
        "FROM search_status_route_index WHERE household_id=? "
        "AND admission_sequence=? AND operation_id=?",
        (key.household_id.bytes, key.admission_sequence, key.operation_id.bytes),
    ).one()
    assert tuple(current[:8]) == tuple(index)
    assert current[8] == 0
    return tuple(current), tuple(index)
```

Change its single source call in `_attempt.write` from `_projections(db, permit._key.household_id)` to `_projections(db, permit._key)`. A repository-wide text search of `tests` found no other call to this helper. `_attempt`'s public helper signature, original factory/bind/claim/worker/commit/acknowledgment, overrides and assertions remain unchanged.

Inside `test_search_status_receipt_signing._assert_bound.read`, replace only the `index` assignment with:

```python
        index = db.exec_driver_sql(
            f"SELECT {columns} FROM search_status_route_index WHERE household_id=? "
            "AND admission_sequence=? AND operation_id=?",
            (
                household.bytes,
                permit._key.admission_sequence,
                permit._key.operation_id.bytes,
            ),
        ).one()
```

`_assert_bound` already receives the authentic permit; no signature change, extra caller argument, extra import, alternative writer or `_receipt_cursor` migration is necessary. Preserve all following equality assertions and signed-source checks. The bridge's `signed_verification` entry-audit wrapper can remain unchanged because this helper retains its name and signature. The revised plan should list these two narrowly edited helper files alongside the new test module and distinguish their current beforeimage hashes from post-migration identities.

## Other reviewed boundaries

No additional concrete blocking finding was established in this source review:

- The normal adjacent case reuses the same actual handoff, bridge, repository, capture series and household. B receives a real new session/context, genuine captured subject and actual start token. It does not reuse A's context or seed successful authority.
- `_finish_receipt` obtains a genuine signed producer candidate before actual lease finish and the new completion shell; it checks the completed original and retired witness state. The mechanics-only resource hook limitation is explicitly documented rather than offered as ordinary-cleanup proof.
- `_next` waits for actual series finish before admission/capture. The capture fixture's pending-original/body/session gates are not bypassed.
- B-start fault injection is on the real original and worker. The four ignored-write trigger cases and delivered-worker failure preserve exact primitive SQL snapshots after rollback, preserve the pinned predecessor object, and perform explicit same-owner retry. Dropping a trigger does not invalidate the row snapshot comparison: that helper snapshots table contents, not trigger definitions.
- A's retained index, subject sidecar, receipt, route, reservation, provider call, ledger, consume idempotency and budget-turn rows are compared exactly. Positive B-start snapshot allowances are confined to the intended current/watermark/new-sidecar changes, with baselines after genuine B subject preparation.
- Canonical one-bit commitment tampering is negative-only and verifies that the old structural verifier still accepts the mutated receipt before testing the new witness equality. Subject deletion/MAC damage uses the existing scratch-only corruption helper and does not mint positive authority.
- Schema-forbidden corruption is separated from repository rejection evidence. Constraint failures roll back and are followed by a genuine valid B start; they are not mislabeled as witness catches.
- X/Y/X and fresh same-epoch graphs are correctly treated as lost-live-proof boundaries, with no fabricated predecessor and no claim of restart commissioning.
- The UNKNOWN B-start child forwards the actual commit before raising, waits until full native exit before SQL observation, retains the unresolved original/candidate/pin, and checks that visible committed SQL is not acknowledgment authority. The actual capture and database finalizers refuse the retained original; the child retains custody to normal process exit. No blanket test-side `aclose`, fake completion, successful-session flag repair or cleanup replacement appears in this path.
- The finite inventory is 29 cases: adjacent start 1, adjacent full receipts 1, rollback 5, canonical commitment damage 2, structurally representable damage 14, schema-constraint checks 3, interleaving 1, fresh graph 1 and UNKNOWN child 1. The intended division is 28 normal cases plus one held child. Counts are source-derived, not collection evidence.

These observations do not replace ROOT's runtime acceptance, native-fault review, ordinary lifecycle coverage or production-policy adjudication. The P1 finding must be corrected and its revised complete code reviewed before the full-receipt adjacency case is treated as ready for staging.

## Reviewed input identities

SHA-256 values at review completion:

```text
e653cd062ff0797aba63fbee3b9f9e31d439b4ab33b7b46648db3370aae70400  search-receipt-completion-reuse-tests-plan.md
ca5c518f84b99d758121c2af7cf1a58f5ea5e0c94436e514cb0575294f512885  search-receipt-completion-witness-plan.md
cbe946378fbcd42c44dfa64831845f1ab27713f5f7f5957e14d1090d86a372f9  search-receipt-completion-native-shells-plan.md
ece48423245053ed19afc2b99706c5c50c49d97402cb6b9e119dc21fbb1434f7  search-receipt-completion-repository-plan.md
4b094dec81fd0e78c5813c7bc034704e675572d364372331f8a32c3ccce7e169  search-receipt-completion-root-design-adjudication.md
a4f1a062fc07d8e140cacbb64b9b789103cd38fefafdcc2a33b2af513b388515  tests/integration/search/test_search_status_validation_transitions.py
3e15c6d597b5acd933a7e81a808283adec45cc89496d68e50fd5d55cdc128c51  tests/integration/search/test_search_status_receipt_signing.py
501837f9799cf4ab21452e9542c1ae7725e8369944a7c9c6914313c2ad530e41  tests/integration/search/test_search_status_bridge_transactions.py
ec8a488ebf0e058d3433c3bee4d7d2595cadd67b68063a42c203f3173fa33759  tests/fixtures/search_subject_capture.py
2d2aaf4acc28efd112ac40a46aeb7d485ce22c60038fe78a3a0535df61d989ba  tests/integration/search/test_search_status_budget_writes.py
```

## Delta review and P1 closure

Reviewed revised reuse plan SHA-256 `3920f9b3efad048853f06abdd8ec1dd5397a281d91ffc70845124103b235b5cb`. This disposition supersedes the initial changes-requested status for the P1 code-plan defect; the original finding remains above as the review record.

**P1 closed in the revised plan.** The new correction section supplies the exact `_projections(db, key)` body, its sole caller change, and the exact `_assert_bound.read` index assignment requested by this review. Both historical-index observations constrain household, admission sequence and operation ID. The household-unique current-row reads, equality assertions, genuine transition/write path, signing verification, entry-audit wrapper and signing helper signature are preserved. No candidate, source writer, custody result or cleanup result is substituted.

The plan now permits the two helper-file edits, records their exact current beforeimage hashes and requires narrow inverses of the three changes to reconstruct those hashes. Read-only hash checks during this delta review confirmed that both actual helper files still match those beforeimages. The revised final qualification explicitly allows only these three observation edits; the 29-case inventory and actual-original/held-child boundaries remain as reviewed.

One minor prose qualification remains at revised plan line 88: Task 1 still says “stages only the new test file.” ROOT has been notified to replace that phrase with “stages the new test file and the three approved observation edits above,” consistent with the explicit correction section and file scope. This is not a new code/design finding and does not reopen the operation-key correction.

**Test-staging disposition:** source-review ready for ROOT's narrowly scoped staging of the new reuse module plus the two helper migrations, with the preceding prose clarification. Obtain meaningful missing-behavior RED and subsequently qualify the full same-household A/B case plus existing single-operation helper controls under ROOT's established runner. This review does not authorize this reviewer to stage or run anything, does not claim runtime success, and does not release production changes or resolve the separate native-fault review.

Only this review artifact was changed in the delta review; no Python edits/imports, tests, collection, runtime, formatting, Git or network operations occurred.
