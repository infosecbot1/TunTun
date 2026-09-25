# Final owner-approval writer review

2026-09-22. Independent senior source review. Authoritative checkout:
`/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.

## Verdict

**Spec Compliance: Not approved — two Important integration findings.**
**Quality: Changes required at the existing enrollment and prepared-replay boundaries.**
Critical: 0. Important: 2. Minor: 0.

The new request/event representation, repository, action coordinator hooks and
local enrollment provider are internally coherent and substantially tested. The
remaining gaps are actual existing entry paths that bypass those new guarantees.
They are not proposals to invent historical facts, weaken the reader, or enlarge
the public contract. Both were reported to root promptly for source adjudication
and focused runtime diagnostics after the now-completed aggregate. Root subsequently
confirmed both through three failing real-factory regression cases, attributed below.

## Important findings

### I1 — Existing enrollment mutation entry can commit a format1 request without its first decision

Primary current source: `apps/core/src/tuntun_core/services/identity/enrollment.py:429`.
The cancellation equivalent is `apps/core/src/tuntun_core/services/identity/enrollment.py:416`.
These unchanged lines are a named cross-component interface risk in this increment,
not unrelated legacy cleanup.

The production builder still constructs `EnrollmentMutationCoordinator` with the
same authentication service and identity scope at
`apps/core/src/tuntun_core/bootstrap/container.py:3854`, and exposes it on
`Task1IdentityMutationServices.enrollment_mutations` at
`apps/core/src/tuntun_core/services/identity/runtime.py:171`. Meanwhile,
`apps/core/src/tuntun_core/bootstrap/action_memory.py:679` injects that exact
authentication service into the new action acceptance path. There is no admission
rule that separates grants for staged format1 identity requests from grants accepted
by the older enrollment coordinator.

A concrete reachable construction uses the existing real fixture in
`tests/integration/actions/test_owner_approval_identity_history.py:167`:

1. Prepare its actual `identity.enroll` draft and verify the actual owner passkey
   (`_prepare` returns `prepared` and the unconsumed grant ID). Staging has already
   committed a format1 action request through `services/actions/proposals.py:446`.
2. Build `RequestEnrollment` from `prepared.proposal.draft.subject_id`, its modality,
   expected profile/consent versions, reenrollment days and `prepared.binding`,
   exactly as `services/actions/providers/identity.py:58` already does.
3. Call `h.identity.identity_services.enrollment_mutations.request(command, grant)`.
   Its `_run` consumes the real grant and commits `EnrollmentService.request` in its
   own valid same-factory scope. `services/auth/local.py:684` checks binding, current
   actor, expiry and nonconsumption, but neither consults the proposal marker nor
   requires the action coordinator. The enrollment service checks current owner,
   exact parameter commitment, profile, consent and fresh passkey; all these facts
   are satisfied by the same prepared request.

That path creates a real enrollment UUID and stores the original grant ID at
`adapters/sqlcipher/identity_repositories.py:1033`, but never reaches the new
`ActionMutationCoordinator` receipt/source transition and decision writer at
`services/actions/executor.py:984`. The action remains `pending`, the prepared
record remains `open`, and no first-decision event or action receipt is emitted.
Cancellation has the analogous independently staged cancellation request problem.

This is observable by the new reader: creation enrollment IDs and grant links are
selected only from signed decisions at
`adapters/sqlcipher/owner_approval_history.py:430`. With no event, there is no
creation-enrollment selector. The otherwise valid format1 pending source passes
`_undecided_source` at that file's line 686, so a committed accepted enrollment
request can still display pending and later expired. The reader reviewer separately
corroborated that selection consequence. No subject/time guess should repair it.

No installed HTTP caller of `enrollment_mutations.request/cancel` was found; this
finding concerns the already exposed, functioning production service entry, not
an installed enrollment-route claim. It is exercised as a direct coordinator API
by existing unit tests and is not inherently limited to marker0 or absent requests.

Smallest compatibility-preserving correction candidates: route direct coordinator
calls for retained staged requests through the same action acceptance transaction,
preserving the generated enrollment result link and legacy behavior for genuinely
unstaged requests; or explicitly reject the alternate format1 execution entry and
require the canonical action path. Cover the exposed direct `EnrollmentService`
wrappers when defining that guard so an equivalent real consumed context cannot
reopen the gap. Do not fabricate a receipt or retrospectively sign a consumed grant.
Add a focused real-factory regression using the construction above, for create and
cancel, proving either complete source/receipt/decision atomicity or rejection
before grant consumption/enrollment mutation. Root's focused reproduction now confirms
the create path commits enrollment with `_events == ()`; cancellation remains a
source-grounded analogous boundary, not an independently executed case here.

### I2 — Prepared replay bypasses required original-decision verification

Primary current source: `apps/core/src/tuntun_core/api/mutations.py:409`.
Related current branches: that file's lines 435 and 571.

`MutationCoordinator._execute_locked` handles `stored.state == 'executed'` before
it calls `self._actions.execute_in_uow`. It reloads the encrypted proposal, compares
prepared scalar scope and receipt fields, then returns the receipt at line 409.
`ActionProposalService.reload_validated_in_uow`/`_open_persisted`
(`services/actions/proposals.py:559` and `:608`) verify draft/provenance and source
fields, but do not authenticate the original approval event. The prepared receipt
validator at `api/mutations.py:717` also does not do so.

Consequently, after a successful actual prepared action, deleting its format1
decision event or replacing it with a bad-MAC envelope still allows the exact
prepared API replay to return a successful receipt. The new mandatory replay
verification at `services/actions/executor.py:882` is bypassed entirely. Existing
new corruption tests in `test_owner_approval_action_history.py:361` call the lower
action coordinator, while its real owner-path test at line 396 only checks initial
acceptance; neither covers this API-level shortcut.

The `external_pending` branch with an already durable receipt goes further: it
calls `_mark_executed` and commits prepared state at `api/mutations.py:435` without
the original-event check. `_finalize_external` contains the same return/mark paths
at lines 565–579. An external completion call normally checked the event earlier,
but the later owned transaction currently does not recheck it before publishing
or transitioning prepared execution. This is a required original-decision proof
gap, not a request to run the full owner read verifier or to require optional
historical support indefinitely.

The executed replay does **not** consume a fresh grant, mint new authorization,
repeat provider effects, or overwrite the original decision. The issue is narrower:
it reports successful execution without the now-required authenticated original
decision, contrary to the increment's immutable first-evidence/replay guarantee.
GET itself still rejects missing/corrupt evidence; it does not launder this state.
The actual profile mutation route calls this coordinator at
`apps/core/src/tuntun_core/api/routes/profiles.py:149`; the same coordinator is used
by the real prepared-memory/enrollment test paths.

Expose a narrow same-UoW original-acceptance check through the existing action
coordinator port (or an equivalent mandatory service port), and invoke it before
all prepared replay returns and receipt-based final state transitions. Match the
original signed grant plus local receipt/external claim to the prepared record;
do not consume another grant or replace the first event. Preserve marker0 behavior
through the existing explicit legacy branch. Add real prepared-path tests for
missing/bad decision evidence and a healthy idempotent replay with byte-identical
first evidence. Root's actual prepared-path reproduction now confirms healthy replay
first succeeds, then both missing and bad-MAC event cases incorrectly return success.

## Positive traces and source checks

- `services/actions/validator.py:34` obtains the actual rule once; staging captures
  its digest/risk, exact actor generation, nullable target/resource, actual assurance,
  version1 and declared descriptive absences. The finite kind registry matches the
  full Phase1 proposal registry. Retry reads original facts rather than signing
  today's policy. Memory intention/reference commitments distinguish an intended
  stage from causal execution, and do not collapse independent delete/export.
- `adapters/sqlcipher/approval_evidence.py:313` and `:323` keep one immutable
  decision and an independent first closure. Existing request/event envelopes and
  current source scalar correspondence are verified before writes. Later legitimate
  closures retain the first bytes; closure before an accepted decision, backwards
  closure time, missing/contradictory marker and conflicting first decision fail.
  Same-UoW staging/event rollback and cancellation tests use real private SQLCipher.
- The new action coordinator writes an external approval at first committed pending
  claim acceptance before provider dispatch; local receipt acceptance records the
  original consumed grant. Issuance, revocation consumption, retries, ambiguity,
  failure and later closure do not replace that event. Finalization and failure
  cleanup in the lower action coordinator both require retained first evidence.
- `providers/identity.py:44` uses the actual service transaction and generated
  `EnrollmentSession.id`, returning an internal result carrier only. The signed
  decision stores that ID, and the verifier checks retained ID and grant associations
  independently; detached original enrollment links cannot be replaced by another
  ceremony. Current owner, passkey, exact parameters, profile and consent admission
  remain in the unchanged `EnrollmentService` methods. I1 is the missed alternate
  entry around this otherwise sound path.
- Migration0022 has real source-owned FKs with action version1 and memory's exact
  source key, immutable-update triggers, and cascades through request-owned events.
  No support FK extends retention. Existing rows remain marker0 without signature
  backfill. The reader requires marker1 and exact request/source sets at
  `owner_approval_history.py:512`; canonical marker0 mutation compatibility does
  not become historical read admission.
- Cross-group `owner_approval_history.py:361`–`:1022` was traced for producer/event
  compatibility: authenticated support selection, original grant-consumed time,
  direct-memory versus action-backed cause, source lifecycle checks, exact retained
  claim/receipt/prepared/enrollment links and decision precedence over closure.
  Retained optional support may disappear; contradictory present support fails.
- Cross-group `memory_approval_locators.py:137`–`:370` was read for mutation authority.
  The new branch requires authenticated memory namespace, pending-at-issuance,
  version1 and exact child target before private-body admission. Both locator forms
  still require current owner/guardian, child class, consent, captured generations,
  whole-draft commitment, supported operation/audience and replacement integrity.
  The read hint is not mutation authority. Expiry is rechecked after awaited new-token
  admission. No new token path issues a legacy locator or writes evidence on read.
- Shared `MutationScopeAuthority` ties both identity and action scopes to exact
  factory/task identity, rejecting copied/nested scopes. The actual enrollment
  service's active-UoW equality check and identity context cleanup were inspected.
  Production builder injection uses the same action-parameter material without
  early identity builders depending on a later action-runtime instance.
- The dependency correction was checked at
  `services/privacy/reconciliation_boundary.py:188` and
  `bootstrap/container.py:1206`: the concrete owner validates exact factory type
  and identity, while the existing graph equality checks remain. No source or test
  was edited to hide a dependency failure during this review.

Unchanged code was inspected only for these named risks: enrollment service and SQL
generated-ID writer, local grant consumption, prepared API execution/replay and its
route caller, persisted proposal reload/current-generation admission, and identity
scope cleanup. Cross-group files were inspected for the producer→verifier and
token→real-resolver contracts above; their entire separate packets are the other
reviewers' responsibility. No acceptance rests solely on previous component reports.

## Full assigned packet coverage and provenance

Read the complete `owner-approval-final-review-packets/writers.diff` once in contiguous
chunks, all 36 file diffs: 10,911 raw diff lines / 11,100 physical packet lines.
SHA256 verified before and after reading:
`13a1f2e6561e9dd1c51c45e7de6f9980e01df5f65c0d1ae1e29562529399d38c`.

Read the full controlling design, read/display plans, root adjudication, reader
implementation brief and both revisions of the final review brief (latest
`f3201196fea0749d7b640eb298a0fee39f3d2df74f431bf4a29c94a6ae8ccdf3`).
HEAD `f779ee813929fdcf142d4adc681d2704c83f3a09` was not used as the dirty diff base.
Base map SHA256 `1f101e95fe50eea4a9694ff45d942702deef50ef6ed8c23ec08702514ab7b875`.
Independently checked **all 55 beforecopy hashes** against that map and **all 95
current-source hashes** against the final candidate manifest; every entry matched.
Candidate manifest SHA256:
`d4597324fa4ecfb52bcb41ebb6626291648b054410c6ba83ce6423ad681c626e`.

The 36 fully read diffs were:

```text
apps/core/migrations/versions/0022_owner_approval_evidence.py
apps/core/src/tuntun_core/adapters/sqlcipher/approval_action_history.py
apps/core/src/tuntun_core/adapters/sqlcipher/approval_evidence.py
apps/core/src/tuntun_core/bootstrap/action_memory.py
apps/core/src/tuntun_core/bootstrap/container.py
apps/core/src/tuntun_core/services/actions/approval_evidence.py
apps/core/src/tuntun_core/services/actions/approval_evidence_port.py
apps/core/src/tuntun_core/services/actions/approval_history.py
apps/core/src/tuntun_core/services/actions/executor.py
apps/core/src/tuntun_core/services/actions/local_execution.py
apps/core/src/tuntun_core/services/actions/proposals.py
apps/core/src/tuntun_core/services/actions/providers/identity.py
apps/core/src/tuntun_core/services/actions/validator.py
apps/core/src/tuntun_core/services/auth/local.py
apps/core/src/tuntun_core/services/identity/runtime.py
apps/core/src/tuntun_core/services/transactions/mutation_scope.py
tests/integration/actions/test_action_repository.py
tests/integration/actions/test_external_execution.py
tests/integration/actions/test_owner_approval_action_history.py
tests/integration/actions/test_owner_approval_identity_history.py
tests/integration/identity/test_production_container_wiring.py
tests/integration/storage/test_migrations.py
tests/integration/storage/test_owner_approval_event_storage.py
tests/integration/storage/test_owner_approval_evidence_migration.py
tests/integration/storage/test_owner_approval_evidence_producers.py
tests/integration/storage/test_owner_approval_locator_compatibility.py
tests/security/test_action_proposal_boundary.py
tests/unit/actions/test_approval_evidence.py
tests/unit/actions/test_approval_history.py
tests/unit/actions/test_approval_history_coordinator.py
tests/unit/actions/test_coordinator.py
tests/unit/actions/test_executor.py
tests/unit/actions/test_external_coordinator.py
tests/unit/actions/test_identity_provider.py
tests/unit/actions/test_local_execution.py
tests/unit/transactions/test_mutation_scope.py
```

## Verification limits and recommendation

No Python imports, tests, collection, SQL, network, browser, installs, credentials,
Git mutations or product changes were performed. Only shell text/search/hash reads
and this report were written. Root's final verification report records terminal
Ruff87/format87/strict36/OpenAPI passes and the existing mypy configuration note.
Its complete 66-module pytest union is terminal: aggregate 65 returned exit 0 with
2808 passes and 2 warnings (1245.23s), plus the separate 36-pass memory unit process,
for 2844 passed cases across all 66 modules. The split preserves the complete union while
avoiding the duplicate test basename. Disclosed warnings are inherited LangGraph
pending deprecation and Pydantic UUID serialization for the explicit adversarial
`nested_binding` test, which passed. No root runtime handle remains. I read the
terminal report, SHA256
`11b89e1aba1ef3f4a1fb875fc353d985ca659159fdc39e966ddd7e7db5752d49`;
its post-terminal 113-input, 95-candidate and 49-frontend checks all matched. These
are root-run results, not independently rerun by this reviewer.

After this review identified both boundaries, root added the separate
`tests/integration/actions/test_owner_approval_final_boundaries.py`; I read it in full
without executing it. Root reports `.venv/bin/python -m pytest` for that path with
`-q --tb=short`, session 76297 → ea7839, exit 1: **3 failed, 1 warning in 2.65s**.
The direct enrollment case committed with no approval event; the two prepared
replay cases passed healthy replay before failing `DID NOT RAISE` after missing/bad
original evidence. This corroborates I1's create path and I2's local replay path;
it does not independently exercise cancellation or external finalization. Root
reports all 95 frozen candidate files remain untouched. Correction and covering
regression gates remain pending.

Source/offline acceptance is **withheld pending I1/I2 adjudication and correction**,
then focused regression and final frozen covering gates. Complete frontend lifecycle
and reader publication-fence review belong to the parallel reports; this writer
report does not substitute for them. A final passing aggregate alone cannot resolve
these untested entry-path gaps. No installed/home operation or full Phase1 completion
is claimed.
