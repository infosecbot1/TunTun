# Owner lockout transaction: current-source reconciliation

Source-only planning, 2026-09-24. No runtime, imports, tests, Git writes, installed
state, credentials, native calls, network or provider actions were performed.

The adopted Tasks 1–3 can proceed independently of the pending local-owner/Edge
application decision. They form one safety boundary: schema, actual consumer
denial and internal final writer must be accepted together. Task 4 remains a
named follow-on. A replacement receipt is not normal-login/DPoP qualification.

## Current-source corrections

- Implemented head remains `0024_installation_ownership`. ROOT's sequencing
  decision reserves search `0025_search_operation_subject_binding` over 0024,
  then `0026_owner_lockout_transaction` over search 0025. Search schema is a
  separately implemented prerequisite, not claimed present now. Main plan and
  authorized migration-test appendix use that exact order; safe lockout downgrade
  preserves search/ownership state and package smoke preserves all three assets.
  No historical migration edits; Tasks 1–3 remain indivisible.
- `OwnershipIntent` contains `installation_epoch`, `database_genesis_id`,
  `install_record_id`, signed target/account/home/source/consumption bindings.
  It contains no setup-request or completed recovery-drill receipt. The canonical
  owner's first credential UUID is the immutable SQL `closure_id`. Use the honest
  name `enrollment_closure_id` in new internal evidence; do not invent a setup
  receipt. `original_setup_request_id` remains absent/None and cannot satisfy a
  future onboarding qualification policy that requires a real setup request.
- Public `require_installed_ownership_ready` and
  `require_installed_records_locked` remain eligible-only. The new narrow closed
  reader authenticates intent/ready directly, requires an existing `enrolled`
  permanent fence with the exact SQL closure ID, and requires strict
  `closed_enrolled` SQL scope plus exact active current owner. It neither writes
  files nor reconciles/publishes fences. No restore/rollback/failure/inconsistent
  fence is accepted, even when an older SQL enrolled row survives underneath.
- `_require_restore_database_in_tx` is already the accepted read-only original
  transaction/qualified connection/path-guard/PRAGMA-main target check. Reuse it
  for target binding only; calling it does not authorize a restored scope.
- Canonical `_insert_webauthn_credential` already calls
  `close_ownership_in_tx` in the same transaction. The replacement must insert
  through that repository and then verify the original closure is unchanged.
- `webauthn_challenges.credential_id` has no credential FK in 0010 or 0013.
  A reserved replacement UUID therefore needs no fake canonical credential.
  Explicit `owner_recovery` SQL shape, parser and authenticated snapshot checks
  are still necessary. Keep only this canonical challenge authority.
- `execute_in_uow` has a pending-claim retry branch returning
  `PreparedExternalExecution` before fresh live-auth checks. Guard that branch in
  addition to `complete_post_commit`'s pending-to-sent boundary. The claim
  repository's direct `mark_sent` must also recheck real claim authority.
- Completed same-grant receipt replay can use existing
  `require_durable_acceptance_in_uow`. Never relax the consumed-context loader.
  Prepared metadata-only reconciliation retains retirement metadata and exact
  authenticated claim/receipt/history checks.
- Existing-owner migration backfill and actual canonical owner-admin credential
  admission initialize the narrow epoch as metadata only. This slice does not
  modify `CurrentOwnerAuthorityRepository.install_in_uow` just for fixtures.
  Future first-owner admission must use the same metadata helper in its writer.
  Missing epoch at head is an integrity failure; no read path silently creates it.
  Initializer follows exact current owner identity, never overwrites another owner
  row or increments an existing recovery epoch, and has no table-absence fallback.
- `tests/identity_support.py` is deliberately partial plain SQLite. Invoke only
  the new additive grant/proposal-column helper there, with matched removal in
  its runner; do not apply the full head or weaken production missing-column checks.
- Frozen retirement membership precedes the dedicated sealed challenge, avoiding
  reservation/snapshot self-reference. The separately validated effective set adds
  exactly six disjoint run-owned rows derived from the canonical challenge plus
  actual PIN/presence/RecoveryService/audit evidence, never caller-supplied locators.
  Receipt capacity includes both before/after representations and those six rows
  before admitting reservation/factor use; 4096 is a ceiling, not a promise that
  every such set fits existing 1MiB/65,536-token canonical evidence limits.
- Authenticated JSON retains the existing ±(2^53−1) domain, distinct from SQL's
  signed-64 stored range. Unsupported authority/generation values deny before
  irreversible effects; no legacy-value rewrite or custom canonicalizer is added.
- Actual local authentication samples its own clock. The final writer resamples
  after grant consumption, does not predate that timestamp, and rechecks original
  deadlines. Exact committed readback never retroactively reapplies those deadlines.
- `admin_sessions.auth_grant_id` is legitimately nullable for legacy sessions.
  Retire those sessions by exact owner scope too; validate referenced grant scope
  when a grant actually exists. Do not invent a canonical/grant link to retire one.
- Existing ownership-store acquisition is nonblocking and returns `ownership_busy`
  to a concurrent contender. Same-run convergence is a retry after release, not a
  new polling/waiting policy. Every proposed event wait is bounded to ten seconds.

## Draft completeness

The main plan now includes concrete repository methods, installation-backed fixture
and thirty-four initial connected finish/rollback/replay cases, plus the independent
migration and local-grant appendices. It remains unaccepted: the wider all-kind
consumer/history/race matrix and whole-plan import/type/source preflight still need
completion. No plan code has been executed. Fixture teardown preserves an existing
primary and retains exact engine/factory/path custody on uncertain close; only known
successful factory and engine close permit exact temporary DB/WAL/SHM deletion.
The fixture now creates actual old open local challenges, unused and consumed PIN
grants, an unconsumed presence receipt and legacy passkey before reservation. Its
fake clock advances one second before reservation so original terminal timestamps
are distinguishable from retirement. The connected gate checks actual lower
consumer denial and exact terminal-history preservation, not only row markers.
Exact raw credential-ID/public-key-byte reuse is rejected; byte inequality is not
claimed to prove cryptographic key novelty. Semantic key validation remains the
Task4 actual attestation producer obligation, without new legacy COSE policy.

## Source-only checkpoint after independent shared-binding review

The shared-binding independent review is complete and approved at its exact
sixteen-file freeze; that does not accept this unfinished lockout plan. Current
complete-code sections are indexed by their headings: capacity gate; concrete SQL
repository; mutation/readback; runnable installation-backed fixture and custody
cleanup; actual old-local producers and genuine same-factory action producers;
connected old-local, lower-claim, coordinator replay and serialized-barrier tests.
The finite connected gate lists thirty-four selected
cases, 180 seconds per process and at most ten seconds per finish/barrier. These
are planned commands, not executed evidence. ROOT still needs a full current-file
read, including the newly integrated action fixture and migration sequencing.

Exact outstanding source/test bodies before dispatch: subject-null canonical
login and pending registration challenge consumers; real loopback proof verification
and independent canonical step-up; direct child-memory boundary; unrelated adult/child/non-admin
preservation; scope-tampering and full row/MAC/key/member/count matrix; SQL-linked
capacity/overflow boundaries; per-family retirement/receipt-write rollback and
remaining terminal-custody/readback conflicts. Existing concrete record unit tests
and the two appendices cover only their stated portions, not these missing bodies.

The bounded action fixture extension now constructs actual `ActionProposalService`,
`ActionExecutionClaimAuthorityService`, `ActionMutationCoordinator`, policy/executor,
production audit mappers/AsyncAuditLedger, `AtomicMutationScope` and authenticated
receipt/claim facades on the **same already-owned factory**, registered before
first entry. Actual coordinator preparation produces local source receipt, staged
encrypted proposal, consumed confirmed grant, authenticated pending claim,
approval decision and prepared audit before reservation. No separate helper
factory/clock, recording-only audit, allow-all authority or unsigned claim is used.
The six additional cases cover coordinator pending retry denial; exact historical
receipt replay after grant retirement and MAC-tamper denial; sent-first successful
or lost synthetic response; and retirement-first before waiting completion opens
its original. The completed-action fixture variant finishes before reservation,
so no frozen pending-member drift is silently accepted. The no-I/O endpoint only
observes committed sent through the same factory and returns a synthetic response
through the real receipt pipeline. No hardware/network/provider operation occurs.

Barrier tasks are retained before their first wait; all waits are at most ten
seconds. Cleanup preserves the primary, retains unresolved task/factory custody,
and prevents database deletion beneath a live worker. Sent-first proves original
release before the endpoint pause; retirement-first proves no competing original
exists before retirement commits and that the later original denies/rolls back.
These do not claim real external completion or hardware idempotency.

The prepared seam now has a complete-code fixture extension and five planned cases:
real open/pending work denial; exact completed external-pending reconciliation;
receipt-MAC denial; and wrong-grant denial. The actual production owner coordinator,
profile mapper, encrypted display, source/approval audit and existing action
coordinator produce the rows before reservation. The fixture explicitly labels its
canonical login-history link as synthetic: it uses the existing insert helper and
already admitted credential, but does not perform or claim a real assertion,
normal login, DPoP or qualification. `ProductionOwnerPasskeyAuthService` performs
the real current-session/credential checks without a bypass. Completed claims and
receipts predate reservation; later reconciliation changes only prepared metadata,
retains the retirement marker, and must pass the lockout committed-effect reader.
The synthetic external endpoint does not produce a profile export or restore live
authority. Raw prepared reads are observation-only, not positive authorization.
All code remains unexecuted and requires ROOT's full source preflight.

Search
0025 must be source-frozen before final full-head fixture/FK preflight; partial
identity fixtures call only 0026's additive marker helper, not full search schema.

## Remaining integration contract

Source fixtures may seal synthetic candidate/factor evidence under isolated keys
to test the internal final writer. They must use actual installation provenance
production for provenance acceptance and actual lower authority consumers for
retirement denial. This does not claim real attestation/factor producer integration.
The later recorder must use RecoveryService's actual code/PIN/presence/audit IDs
and same UoW; no public caller may submit a candidate or retirement list to finish.

The superseding fresh-login-key/DPoP addendum governs future qualification:
ordinary login records its own new proof key, first real DPoP writer qualifies,
and both real family writers enforce the authenticated current-scope receipt.
No normal-login qualification hook, family writer, API/CLI, listener split or
installed exposure is selected by this internal transaction plan.
