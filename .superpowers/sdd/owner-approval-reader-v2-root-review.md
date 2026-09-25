# Owner approval reader — root v2 delta review

2026-09-22. Scope: v1-to-v2 authored-test delta42ace057, final tests4fbbe8f/f805828,
reportd2af99b. Main read complete69ae13/ab456e/ecd9b9; focused source checks
0208f4/59edeb/b4309d and current line inventorya4fd90. No imports/runtime/SQL run.
This is not Task6 acceptance. Authoring-only six-v1-finding closure is not yet proved.

## Resolved source observations

The HTTP fixture installs its actual explicit key-provider bundle; legal evidence
DELETE/reinsert replaces immutable UPDATE; HTTP traversal now authenticates logical
keys and matches the whole canonical sequence; count vocabulary is correctly
separated from genuine producer cohorts. These observations do not prove execution.

## Important remaining corrections

1. Storage pagination (test_owner_approval_views.py:317-338) still accumulates
   randomized approval_id ciphertext and asserts len(set(seen)). The full-page
   ordered tuple is decoded, but the traversed pages are not compared to it.
   Decode every traversed row, assert exact sequence equality to the canonical
   full-page keys and logical uniqueness, including all cursor boundaries.
2. _finish_pending_tasks (same file:133-138) discards every already-done task before
   joining/inspecting outcomes. An early worker failure while the parent waits for
   a gate can therefore be hidden behind the timeout. Join all owned tasks whose
   outcomes have not been deliberately consumed, including already-done ones;
   explicitly track handled expected failures to avoid raising them twice, and
   preserve primary/secondary exceptions. Cover early failure before the gate,
   secondary cleanup failure, and normal expected cancellation under later release.
3. The proposal-version fault (same file:654-667) disables foreign keys and CHECK
   constraints, contrary to the no-schema-bypass fixture boundary. Current
   ApprovalRequestKey and token grammar require version1. Do not create an invalid
   version2 database by PRAGMA. Preserve real schema enforcement: assert a forbidden
   version change fails and leaves the original relational snapshot unchanged;
   retain existing invalid-version key/token rejection evidence separately. This
   is current-grammar negative coverage, not a claim that a version2 producer exists.
4. Consent-boundary equality (same file:751-781) jumps from the initial fixture
   time to h.consent.expires_at, which is 365 days later (ConsentService.grant,
   consent.py:374-378). The owner fixture idle window is15min and absolute8h
   (test_production_owner_passkeys.py:299-310), while pending proposals also expire
   first. The case can pass without checking consent at all. Arrange an actual
   receipt near its genuine expiry plus a current authenticated session and fresh
   staged pending request, and assert every other publication deadline is strictly
   later than the consent boundary. Keep the production365day policy and receipt
   signature intact; do not manufacture a shorter grant by rewriting signed rows.
5. HTTP new-handle resolution (test_owner_approval_http.py:688-700) passes
   harness.context for a handle issued by a distinct HTTP login/runtime.context.
   _child_runtime:271-331 retains both different admin sessions. The codec binds
   admin_session_id, so this positive case will fail at session authentication.
   Issue the legacy handle and resolve both handles with runtime.context (or
   explicitly use each valid issuing context in separately labeled checks).
   Keep mutation/DPoP proof contexts correctly matched; never weaken token binding.
6. HTTP SQL trace attribution (same file:450-501) uses global commit/rollback
   counters. comments assign a rollback to the reader and commits to route auth,
   but no identity proves that assignment. A committing reader plus rollback in
   another UoW can pass. Retain the import-safe first503-to200 witness; add a
   separately deferred reader-aware observation that identifies the actual reader
   call/UoW and proves zero reader commits, explicit reader rollback and actual exit,
   separately from ordinary route auth/nonce persistence, with no forbidden writes.

## Verdict and scope

Spec: Needs fixes. Quality: Needs fixes in the six bounded test oracles above.
No new production, helper module, existing-test or runtime release is implied.
Fix within the two originally owned test modules and report; run their exact Ruff
check/format only until closure handoff. Keep v1/v2 review inputs immutable and
report corrections against this frozen v2 base. Independent bounded reconciliation
and genuine connected behavioral RED still precede production acceptance.
