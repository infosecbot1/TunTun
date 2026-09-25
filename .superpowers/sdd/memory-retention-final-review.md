# Integrated memory-expiry repair review

## Assessment

**Approved for bounded offline acceptance.** No Critical or Important finding
remains in the reviewed production implementation. Both Minor findings raised
during review are resolved. This verdict does not establish overall project,
installed-service, owner-action, or home-play readiness.

Reviewed the complete five-file final-v2 slice and independently confirmed the
final-v3 documentation correction and final-v4 test-only correction. Final-v4
hashes match the files on disk; both production files still match frozen task-v2
hashes. The final test hash is
`ae14f2d3483e2bea755a37f1788bf6257fc6d30922e9db46ee8cc33c6b83352d`.
BASE and HEAD remain `f779ee813929fdcf142d4adc681d2704c83f3a09`.

## Strengths and requirements

- The lifecycle rule belongs in the proposal writer. Finally approved episodic
  creates use the existing 180-day authority at
  `apps/core/src/tuntun_core/services/data_lifecycle/retention.py:178`, anchored
  to the single approval timestamp captured at
  `apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py:224` and reused
  for creation and expiry at `:1041`. Edits into/out of episodic are handled by
  the approved content, without a second clock read or occurrence-time default.
- Proposal replacement selects the existing nullable deadline only after target
  scope/version checks, persists it, and returns that same value at
  `apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py:253`,
  `:266`, `:281`, and `:297`. Canonical timestamp parsing rejects malformed
  stored values before mutation. Past deadlines are not revived; historical
  nulls and kind changes do not invent new lifecycle facts.
- `preserve_valid_until` is private, keyword-only, and defaults false. Its only
  production callers are the proposal writer (`local_memory.py:1064`) and
  direct repository replacement (`memory_repository.py:393`). The public
  three-argument port at `packages/contracts/src/tuntun_contracts/ports.py:179`
  and explicit `ApprovedMemory.valid_until` contract remain unchanged.
  Direct insert still persists the supplied nullable value at
  `memory_repository.py:222`; direct replacement still honors finite/null values.
- Authorization and proposal-version checks precede mutation. The memory update
  and proposal status CAS share one callback/commit at `local_memory.py:195`
  and `:232`. The existing UOW obtains `BEGIN IMMEDIATE`
  (`apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py:71`) and rolls
  back unfinished transactions (`:142`). No extra asynchronous lookup, external
  I/O, transaction, or unprotected read/write window is introduced.
- Existing query boundaries enforce strict `valid_until > now` at
  `local_memory.py:309` and `memory_repository.py:450`; profile-export metadata
  and body rechecks also retain their expiry filters. Expiry equality therefore
  remains excluded. Readers do not synthesize missing deadlines.
- Permanent SQLCipher tests exercise ordinary and commitment-bound edit approval,
  future/past/null replacement deadlines, unchanged/changed kind, delayed
  approval, edit-to/from episodic creation, explicit repository replacement,
  rejection/expiration, stale/deleted/cross-subject failures, and proposal-status
  CAS rollback. Assertions inspect durable content/version/deadline/creation
  time and proposal state, plus both query boundaries where applicable. New
  tests close their factories. Fixture state is private and synthetic.
- The source composition is real: `bootstrap/action_memory.py:663` constructs
  and exposes these concrete services with the parameter verifier, and
  `services/providers/proposal_staging.py:278` uses their existing in-UOW staging
  entry point. This establishes composition compatibility, without establishing
  a production decision HTTP/owner-action caller.
- No schema, public DTO, dependency, reader behavior, working-session cleanup,
  annual-review persistence, retention-changing action, backfill, pinning
  inference, or maintenance worker was added. The limited scope agrees with
  the anchor design's existing episodic default and no-silent-extension rule.

## Issues

### Critical

None.

### Important

None.

### Minor

None outstanding.

## Resolved coverage finding

The former all-seven-kinds test supplied `None` for direct episodic creation but
checked only returned kinds/scope, allowing a future insertion default to escape
the claimed compatibility guard. The final-v4 delta strengthens only this
existing test: `tests/integration/memory/test_sql_memory.py:1593` checks the
returned deadline, `:1609` checks reopened deadlines, and `:1614` checks that the
persisted episodic row exists and contains SQL null using `.one() == (None,)`.
I inspected the complete v3/v4 delta and hashes: no production or document change.
The implementer records the exact covering case passing (1 passed, known warning)
and clean Ruff/format checks. The Minor coverage finding is resolved.

## Resolved plan finding

The final-v2 plan example at
`docs/superpowers/plans/2026-09-20-memory-expiry-repair.md:51` unconditionally
bound ordinary approval to a decision HMAC. Production ordinary approval uses
the draft claim commitment (`local_memory.py:967`); only edit approval uses the
decision HMAC. The implementation correctly deviated from that faulty example.
Root corrected the example and added the distinction in final-v3. I compared
v2/v3 packages and all five hashes: this was the only slice delta, with source
and tests unchanged. The plan defect is resolved; it was not a runtime defect
or a reason to change authorization policy.

## Evidence and outstanding finding triage

- Independently read the task report/review, root verification, reproduction,
  compatibility audit, actual changed files, contracts, retention authority,
  composition/staging callers, relevant query/export paths, and UOW behavior.
- Independently compared all 197 baseline hashes: exactly the two authorized
  overlaps (`local_memory.py` and `test_sql_memory.py`) differ; 195 are unchanged.
  Full untracked-path status contains 200 entries. Index is empty; HEAD is
  unchanged. Scoped whitespace validation passed.
- Root's recorded results support **210 distinct selected permanent cases**:
  208 in the broader ten-file batch, then 65 memory/retention cases replacing
  the earlier overlapping 63 after two additions. Four diagnostic cases also
  passed. This is not 273 distinct cases or a whole-repository suite. I did not
  rerun those suites; the reviewed final hashes and covered execution paths
  present no concrete uncovered runtime doubt requiring another private test.
- Root reports source-only strict mypy success and six unchanged test-helper
  findings. I independently compared the affected helper block to the captured
  baseline: it was byte-identical, shifted by 440 lines at v3. The inspected v4
  delta adds 12 lines above that block and does not change it. Full three-file strict
  typing is therefore still not green. This is pre-existing, not a regression.
- The task review's LangChain pending-deprecation warning is pre-existing
  dependency noise, not an introduced finding or reason to alter dependencies
  in this slice. The unused mypy override is likewise existing configuration
  noise. Neither should be described as a new failure or suppressed merely
  to make this repair's output pristine.

## Readiness limit and recommendation

Accept the bounded expiry persistence/read-enforcement repair. Keep explicit
null preservation covered, and retain the recorded limits: historical null
provenance/backfill, explicit pin/retention-change authorization, annual review,
working-memory lifecycle, purge/maintenance execution, production decision
reachability, installed operation, and home-play acceptance remain separate.
This review performed no installed-state, credential/Keychain, provider, robot,
VPN, live listener, subprocess application, installation, staging, or commit
operation. Its only write is this review report.
