# Task5 scalar snapshot — parallel tests-first preparation

AUTHORING ONLY while Task3C2 edits the shared history/evidence graph.
Create only tests/integration/storage/test_owner_approval_snapshots.py and
.superpowers/sdd/owner-approval-snapshot-test-note.md via apply_patch. Do not edit
or create production files, import/collect/execute tests, run formatters, SQL or
another gate until root explicitly releases the frozen dependency graph.

Read owner-approval-history-next-boundaries.md for the exact two-stage interfaces,
primitive tuples, selection9tuple,4096+4096 limits,128-ID batches and unique-row
capacity rule. Read formal plan Task5 (not its historical superseded draft).
Use actual existing schemas0022/0004/0005/0008 and actual caller-owned SQLCipher
fixture patterns; never assume a column or bypass a constraint to fit a test.
No shared private fixture imports from tests under active editing. No Git/install/
network/live DB/credentials/Keychain/provider/Reachy/VPN/process operations.

The future selector functions live in adapters/sqlcipher/owner_approval_snapshots.py:
load_approval_evidence_data(tx, household_id, observed_at)->ApprovalHistoryData and
load_approval_support_data(tx, selection)->tuple[tuple[str,HistoryFields],...].
Stage1 has source/request/event rows only. The real pure
approval_history_support_selection outside worker authenticates references before
stage2 in the SAME actual owned UoW. Full verification follows combination; no
mock authenticator or unsigned JSON reference extraction is a valid positive.

Write a bounded concrete test module for these requirements:

1. Real private SQLCipher, production-staged valid action and memory requests,
   canonical scalar aliases, original observed_at, exact UUID/time primitives,
   no active-only/terminal/kind/page-prefix filtering. Both stages reuse the same
   UoW and roll back; factories close in finally. This is selector evidence, not
   a claim that future event writers/providers already exist.
2. Real signed test event rows may be inserted in the synthetic DB to test
   selection semantics. Clearly separate these from called production request
   staging. Include original external claim/reference IDs and later retained
   receipt/grant supports. Pure signed fixtures are not event-producer proof.
3. Relevant supports are UNIONs by candidate proposal IDs and exact authenticated
   IDs, then reached prepared/claim/source IDs. Retain wrong-household/subject/
   proposal links for final verifier denial instead of silently dropping them.
   Missing independently retained support stays absent; unrelated household
   grants/enrollments are not bulk-loaded or charged against the support bound.
4. Enrollment create by signed result ID plus ALL original-grant matches;
   detached signed-result grant still selected and denied by real verifier.
   Cancellation by signed resource ID does not demand original creation grant
   equal cancellation grant. Same-subject unrelated enrollment must not be guessed.
   Left subject association exposes wrong/dangling derived household.
5. Candidate4097 and support4097 reject the whole read; exact4096 boundary and
   mixed-source/support budgets include evidence rows. Test overlaps near capacity:
   same physical row reached via multiple selectors counts once, but a later unseen
   overflow row cannot be hidden behind duplicate fetches. Use bounded bulk scalar
   fixture creation when appropriate; no thousands of costly runtime assemblies.
6. More than128 IDs uses bounded parameterized batches, not N+1 or interpolated
   values. Trace actual SQL, include controls proving the observer sees a selected
   forbidden column/write if deliberately issued separately, then assert the
   selector reads no proposal/enrollment/memory private body and performs no writes.
   A forbidden decrypt/body loader may also be poisoned; SQL assertions are primary.
7. Canonical UUID/time parsing rejects malformed/noncanonical storage; exact
   integer/null/bytes transfer. Wrong outer evidence version, missing mandatory
   request evidence and orphan relationships reach authenticated denial, not a
   successful subset. If orphan scoping is impossible under the actual keyless
   stage1 schema, report that precise source fact rather than invent a hidden
   payload parser, global inventory scan or permissive fallback.
8. Fresh coherent positives pair each corruption; current approval/closed/expiry
   display projection is NOT implemented in this selector task. Do not import
   future public reader/DTO wrappers merely to hide selector errors.

The module is intentionally unexecuted preparation: no missing import/fixture
exception may be called behavioral RED. Root will review/freeze authored tests,
preserve exact before state (new files start absent), and issue a proper selector
source brief after the current pure interface implementation freezes. Report exact
authored paths/hash and any concrete unresolved source facts; no completion claim.
