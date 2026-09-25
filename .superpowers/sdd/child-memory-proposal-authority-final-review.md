# Final integrated review — child memory proposal authority

## Scope and verdict

**Approved for the bounded pending-child-proposal authority capture increment.**
No Critical or Important finding remains. This is a technical acceptance gate,
not permission to merge, release, or claim physical-home readiness.

Reviewed the complete 4,421-line, 23-file `final-v1` baseline-relative diff in
bounded chunks, the bounded design and plan, the complete appended Task 1 report,
Task 1 rereview, root verification, and offline PTT timeout diagnosis. Base and
HEAD are `f779ee813929fdcf142d4adc681d2704c83f3a09`; no commit range was
substituted for the captured 206-path dirty baseline.

## Strengths

- **Actual production integration and atomicity.** The runtime explicitly supplies
  the existing real consent service and action-parameter commitment service
  (`apps/core/src/tuntun_core/bootstrap/action_memory.py:670`). The existing
  `AssistantProposalStager.stage` verifies the exact provider receipt/turn,
  constructs the current mapper, stages through the same UoW, and commits once
  (`apps/core/src/tuntun_core/services/providers/proposal_staging.py:222`). Child
  staging checks active scoped profiles, eligible current guardian, exact typed
  consent and permitted draft scope before inserting proposal and authority
  (`apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py:153`, `:270`).
  The targeted transaction check confirmed that async entry owns the transaction
  lock and enters the SQL UoW, whose `BEGIN IMMEDIATE` precedes these reads
  (`apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py:302`;
  `apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py:71`). Separate
  awaits do not create independent consent/capture transactions.

- **Frozen authority has a real consumer.** The purpose-separated HMAC covers the
  complete draft, context and authority snapshot, with exact algorithm/key checks
  and constant-time digest comparison
  (`apps/core/src/tuntun_core/services/memory/child_authority.py:53`, `:74`). Retry
  authenticates stored evidence before current-authority comparison and does not
  rewrite capture time or bind an old proposal to new consent/guardian authority
  (`apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py:202`, `:1020`).
  Historical class remains authenticated while current K2/N1 class transitions
  are permitted without inventing a new reapproval policy. A captured child
  proposal cannot escape retry validation through current adult classification.

- **Incomplete approval paths remain closed.** Direct decisions deny child
  subjects and stored child targets before any status transition; public record
  create/replace/delete similarly deny before mutation
  (`apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py:290`;
  `apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py:148`, `:162`,
  `:349`, `:391`, `:424`). Child replacement capture reads only target metadata.
  There is no allow-child bypass, record-authority scaffolding, or successful
  child-approval fixture disguised as a production write. Existing child
  read/export setup is explicitly labeled legacy SQL data; adult setup and the
  previously accepted expiry assertions are preserved.

- **Migration and packaging align.** Revision 0019 follows 0018, adds the authority
  table and supporting proposal identity index, enforces the planned field/FK
  constraints, and refuses populated downgrade before dropping evidence
  (`apps/core/migrations/versions/0019_child_memory_proposal_auth.py:6`, `:17`,
  `:89`). Upgrade tests compare every existing adult/legacy-child record and
  proposal column and assert no authority backfill
  (`tests/integration/storage/test_child_memory_proposal_authority_migration.py:72`).
  Package inclusion and current-head assertions advance together; historical
  transition coverage is preserved. A targeted lifecycle compatibility inspection
  found existing profile deletion terminalizes proposals by status update, which
  does not conflict with the new side-table foreign key
  (`apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py:2022`).

- **Tests address the meaningful boundaries.** The real composition captures both
  child classes and creates neither memory records nor authentication grants.
  Covering cases exercise unchanged retry, independently current replacement
  consent, guardian and child-generation drift, historical HMAC tampering,
  metadata-only replacement validation, immutable worker transport, and automatic
  rollback after both inserts. The disclosed synthetic consumed-passkey context
  is restricted to consent setup; it is not WebAuthn/grant-consumption or child
  approval evidence (`tests/integration/memory/test_child_memory_proposal_authority.py:386`,
  `:448`, `:562`, `:593`, `:615`, `:638`, `:756`, `:1192`).

## Issues

### Critical

None found in the reviewed increment.

### Important

None found in the reviewed increment. The two prior Important findings are
resolved by the reviewed fixes and their covering tests.

### Minor

- **Disclosed intermittent regression-test timeout; cause remains unknown.**
  `tests/integration/test_installed_guest_ptt_offline.py:578` failed once with
  `SESSION_TIMEOUT` in the original 340-case run. The unchanged isolated test
  and identical 143-case prefix subsequently passed. This is a retained test
  reliability observation, not a demonstrated child-capture defect. If it recurs,
  capture the named monotonic handshake/heartbeat phase timestamps before
  proposing a fix; do not infer SQL contention as the cause or relax deadlines.
- **Inherited diagnostic noise remains nonblocking.** The existing LangChain
  warning and unused LocalAuthentication mypy override note are explicitly
  retained in `.superpowers/sdd/child-memory-proposal-authority-task-1-report.md:314`
  and `.superpowers/sdd/child-memory-proposal-authority-root-verification.md:96`.
  Track cleanup separately; these outputs must not be represented as pristine.

## Verification assessment and preservation

The final 176-case implementer matrix and the root's final static checks provide
proportionate coverage for this increment. Ruff and format checks cover all 19
changed Python files; strict typing passes for the four specified source files.
These are recorded results, not suites rerun by this reviewer. The reports
properly disclose that test-before-guard chronology cannot be reconstructed for
every original negative case.

The original root selection remains **339 passed, one failed**, not a green
340-case invocation. Its remaining 197 cases passed after the guest failure;
the unchanged 143-case prefix subsequently passed, and the guest also passed
alone. Thus all 340 distinct selected cases have passing evidence on the same
frozen source without adding overlapping runs. This evidence is adequate for
bounded increment acceptance while retaining the intermittent timeout above.

The timeout diagnosis identifies existing five-second handshake/liveness
boundaries and accurately leaves the exact phase and causal explanation unknown.
Targeted source inspection confirms the guest response has empty proposal lists
(`tests/integration/test_installed_guest_ptt_offline.py:264`), and the output
pipeline calls staging only for nonempty lists
(`apps/core/src/tuntun_core/services/providers/output_pipeline.py:352`). This
supports the conclusion that the child staging/retry logic is not reached by
that guest turn. Correlated concurrent SQL activity is not proof of causation.

Independent read-only checks during this review confirmed:

- All 23 current files match `final-v1-hashes.json`.
- Compared with tested/reviewed `task-1-v3`, only the plan bookkeeping hash differs.
- Exactly 190 of 206 baseline paths are byte-identical. The 16 differing paths
  are the reviewed, authorized overlaps; there are no unexplained baseline
  mismatches in that check.
- HEAD is unchanged and the index is empty. The root's recorded audit additionally
  reports seven new paths, 213 dirty paths, intact four accepted installed-loop
  and 19 accepted memory-read-contract hashes, and clean `git diff --check`.

No covered suite was rerun. Outside-diff inspection was limited to transaction
ownership, receipt currentness, lifecycle FK compatibility, and guest staging
reachability. No source/test, Git, dependency, installed-state, credential,
provider, live-app, network, robot, or recording operation was performed. The
only authored file is this review, created with `apply_patch`.

## Recommendations and assessment

Complete the controller's checkpoint/progress/recovery bookkeeping and retain
the exact test-outcome caveat. Future approval work must use the real consumed
guardian passkey and atomic action coordinator, persist record-version evidence,
and implement the accepted exact confirmation, recall/export, reapproval,
discovery and consent-revocation boundaries before claiming those capabilities.

**Technical verdict: Approved.** Production capture, retry integrity, migration,
direct-child-write closure and adult/expiry compatibility meet this increment's
requirements, with adequate disclosed regression evidence. Pending capture is
not completed child approval, record authority, recall/export enforcement,
reapproval, browser support, or installed/home readiness; household-all staging
does not establish child-safe approval or provider provenance.
