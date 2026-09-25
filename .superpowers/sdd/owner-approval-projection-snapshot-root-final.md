# Corrected approval projection and SQL snapshots — root acceptance

ACCEPTED SOURCE/OFFLINE, uncommitted: exact four projection/C2 correction paths
and exact two SQL selector paths in their accepted manifests. This acceptance
does not implement semantic event writers, current-owner GET or home delivery.

## Reviewed behavior

Root previously read the complete selector, test correction packet and all four
beforecopy-relative C2/projection diffs; current reports/reviews were reread in
bec849. Independent selector v2 review is Spec/Quality Approved, conditional only
on the full/combined gates. Author31-module and82-combined SQL runs are terminal;
their full report records those results. Root supplies corrected-dependency
combined evidence below.

Projection correction review I1/I2/M1 is now Spec Compliant/Quality Approved,
all findings closed (root read286311). C2 checks the configured nested key after
outer authentication, and uses complete constant-time commitment equality for
relationships/event ownership. Keyless projection uses complete comparison.
Authenticated completed/expired support cases preserve the underlying memory
lifecycle. Root's final test-only M1 change now checks actual production
partitions, disjointness and exact action-to-kind registry parity.

The SQL selector remains explicit-column, bounded, household-scoped and
keyset-paginated; duplicate pages do not hide a later unique overflow. Snapshot
selection does not itself authenticate history or manufacture enrollment IDs.

## Fresh root gates on final bytes

- c9db2e/session91532 ->7d40e4, exit0: 640 passed in62.49s:
  .venv/bin/pytest --noconftest
  tests/unit/api/test_owner_approval_projection.py
  tests/unit/actions/test_local_execution.py
  tests/unit/actions/test_identity_provider.py
  tests/unit/actions/test_approval_evidence.py
  tests/unit/api/test_owner_approval_history_snapshot.py
  tests/unit/api/test_owner_approval_history_verifier.py -q --tb=short
- 335c2f/session28045 ->8e48ce, exit0: 82 passed in645.35s:
  .venv/bin/pytest tests/integration/storage/test_owner_approval_snapshots.py
  tests/integration/storage/test_owner_approval_evidence_producers.py -q --tb=short
  One inherited LangGraph allowed_objects pending-deprecation warning remains.
  Same exact handle observed to terminal; no restart or quiet-time inference.
- db0a2e ten-file Ruff and442110 format check passed on all six component paths
  plus accepted carrier/provider paths.
- 9211cc/session47575 ->3edcec: strict mypy passed for five production sources
  (history, projection, selector, carrier, provider); inherited unused-config note.
- d5aad4 verifies all four correction beforecopies and the original selector test
  beforecopy b89c22f3. Current final hashes573a1d/81511a match manifests/reviews.
- 0f82ec: git diff --check passed, index empty, HEAD remains f779ee813929fdcf142d4adc681d2704c83f3a09.

All these acceptance handles are terminal. No production source change occurred
during or after consuming gates. The subsequently authored semantic-service and
event-storage test additions are separate, not included in this acceptance.

## Accounting

Advance only C2 history source/verifier-test entries in prior history verifier,
metadata and normalization manifests to these corrected accepted bytes. Keep the
event-storage accepted test at its prior baseline: its Task1 append is static-only
and not yet executed. Domain hash7e37c810 remains unchanged.

Next: Task1 paired original-decision read, semantic service final review, then
mandatory coordinator and actor-closure integration plus actual enrollment-ID
rollback evidence. All remain real deliverables, not waived by this acceptance.
No Git write, installation, network, real database, credentials or robot action.
