# Child approved-memory path — final integrated rereview v4

## Scope and evidence

Applied the requesting-code-review final rubric to the approved spec and plan,
including the authenticated-kind clarification. Read all three prior integrated
reviews, the authenticated-kind fix brief, independent architecture check, the
complete authenticated-kind section of the final fix report, and the registry
oracle report and independent review. Compared the supplied dirty-baseline-aware
final-v3/final-v4 packages and inspected the current changed source/test sections.
Unchanged source inspection was limited to the named authentication, caller,
current-owner, transaction and retained-performance boundaries.

Base and HEAD remain `f779ee813929fdcf142d4adc681d2704c83f3a09`. Independent
manifest comparison confirms 78 current paths: 63 unchanged from v3, 13 changed,
and two newly included paths (the parameter-binding test and existing registry
test). All 78 current file hashes match the final-v4 manifest. No suite was rerun;
no production/test/Git edits, installs, network or live-system actions were made.
Only this report was written.

Reported fresh verification, kept distinct because selections overlap:

- Authenticated-kind worker: 442 covering memory/owner-memory/profile integration
  cases pass, after behavioral RED and focused GREEN; frozen hashes retained.
- Root: 410 unit/contracts and 221 complementary integration cases pass, including
  actual P256 end-to-end approval and offline guest rehearsal. This reviewer also
  read the final-v4 JUnit suite summaries: zero failures, errors or skips in both.
- Registry worker: 113 covering cases pass; its independent review is Spec
  Compliant / Quality Approved. Root additionally reports 114 registry/strict
  contract cases passing.
- Root's final controller message reports Ruff/format over 60 files, strict typing
  over 26 production/migration files, all three Python generator checks and
  TypeScript noEmit passing. Quiet exact-head/edge migration graph and ownership
  checks both pass.
- Root reports all 78 hashes stable; the 217-path dirty baseline has 188 unchanged
  paths and 29 intended overlaps, plus 50 newly dirty paths (267 total). The final-v4
  package plus two next-plan documents accounts for every changed/new path. HEAD
  is unchanged and the index is empty. Controller verification documentation is
  being finalized separately.

Each reported pytest selection retains the inherited LangChain pending-deprecation
warning. Strict typing retains the unused LocalAuthentication override note and
does not constitute whole-test-suite strict typing. Built-wheel evidence remains
unavailable because the build backend is absent; source/package checks are not a
wheel build or installation claim.

## Strengths and closure of prior findings

1. **Original-kind admission now has an authenticated source.**
   `packages/contracts/src/tuntun_contracts/actions.py:165` requires a closed,
   six-durable-kind `original_kind` with no default or null. Adult evidence remains
   optional at `:203`. Missing or malformed old child evidence must fail strict
   parsing and requires fresh preparation; no inference was added.

   The actual locator requires current owner/child/guardian/original-receipt
   authority, then authenticates the complete original proposal before returning
   it (`apps/core/src/tuntun_core/adapters/sqlcipher/memory_approval_locators.py:214`,
   `:266`). The mapper copies `proposal.content.kind` at
   `apps/core/src/tuntun_core/api/memory_action_mapper.py:136`.
   `services/actions/parameter_binding.py:34` strictly reconstructs inputs,
   requires exact original-kind equality at `:40`, and includes the full evidence
   and proposal at `:51` and `:56`. Prepared review regenerates that same binding
   (`api/memory_action_mapper.py:233`). Edited/final content cannot substitute for
   the original classification, and public intents cannot supply the field.

2. **The writer uses that source only after real stored-action authentication.**
   `apps/core/src/tuntun_core/adapters/sqlcipher/child_memory_decisions.py:162`
   strictly reconstructs command/action/auth. The real consumed context is checked
   at `:193`, the pending action is authenticated/reloaded at `:198`, and the
   complete supplied action must equal that stored action at `:201`.
   The unchanged reload verifies the encrypted envelope, binding projection and
   persisted provenance (`services/actions/proposals.py:410`), and strict canonical
   envelope parsing follows cryptographic verification
   (`adapters/sqlcipher/action_proposal_crypto.py:108`). A constructed evidence DTO
   therefore gains no authority from its shape or a copied commitment.

   Only after these checks does the writer compare stored metadata kind with the
   authenticated original kind (`child_memory_decisions.py:219`). Current child,
   guardian, generations and exact original receipt remain checked before the
   body. Original policy requires actual current-owner authority for every
   decision at `:268`, including reject and edit-away; the owner repository checks
   `current_owner_authority` and its matching current generation
   (`identity_repositories.py:705`). Pending body selection occurs at `:277`.
   This closes the v3 Important finding and preserves the earlier v1/v2 fixes.

3. **Integrity and atomicity after admission remain intact.**
   The writer compares all admitted metadata with the full row, decoded kind,
   full proposal HMAC and exact canonical parameters
   (`child_memory_decisions.py:278`, `:283`, `:285`, `:291`). The independent
   final-kind owner-write rule, target/version/deadline checks, CAS and retained
   history continue unchanged. The real provider passes the same action/auth/UoW
   (`services/actions/providers/memory.py:50`); the coordinator remains the grant
   consumer (`services/actions/executor.py:893`). No second approval engine,
   cryptographic purpose, table, consume operation, or global owner-only gate was
   introduced by this correction.

4. **Regression evidence exercises the boundary rather than only the outcome.**
   `tests/integration/memory/test_child_memory_decisions.py:680` covers policy
   approve/edit/reject after stored kind changes, for K2/N1 and ordinary-adult or
   stale-owner-class guardians. It observes writer entry and completed grant
   consumption, then requires zero pending-body SELECTs, the exact denial, full
   rollback and unchanged audits (`:746`). Edit-away cases use preference final
   content. Constructed missing/invalid/substituted evidence is tested with an
   actual current owner and an actually consumed grant (`:770`), so owner denial
   cannot mask the evidence boundary. Those direct-service cases explicitly roll
   back their UoW; coordinator rollback is established by the separate execution
   cases, not inferred from the direct-service harness.

   Ordinary guardian preference and current-owner policy successes remain covered
   (`test_child_memory_decisions.py:443`, `:522`). Real P256 prepared coverage
   asserts the original kind for all six kinds and policy rejection
   (`tests/integration/storage/test_owner_memory_mutations.py:917`). Root's real
   end-to-end test reopens the authenticated executed action and compares it with
   preparation before checking the new field
   (`tests/integration/memory/test_child_memory_end_to_end.py:38`).

5. **Generated contracts and the registry remain closed.**
   The schema/OpenAPI/TypeScript changes consistently carry the required closed
   original-kind field, and the generated fixture carries it as well. The separate
   registry correction keeps exact unique export and registry counts and adds
   exact type-identity/membership checks
   (`tests/contract/test_v1_types_and_ports.py:338`). Its independently verified
   185/132 HEAD inventory and 186/133 current inventory explain the stale oracle;
   this is not a relaxed assertion or an unexplained extra export.

## Issues

### Critical

None found.

### Important

None found. The authenticated original-kind finding is closed; no remaining
Critical/Important issue was identified in the v4 delta or its named interactions
with the prior integrated assessment.

### Minor — retained, nonblocking

- `apps/core/src/tuntun_core/adapters/sqlcipher/memory_projection.py:537` still
  materializes all matching recall IDs and metadata before returning at most six
  bodies. Large-namespace cost is unbenchmarked. Future ordered pagination should
  preserve later eligible candidates; applying a naive LIMIT 6 would be incorrect.
- `tests/integration/storage/test_owner_memory_mutations.py:62` and `:79` retain
  broad harness/helper typing. Narrow types would detect fixture/API drift sooner;
  this does not invalidate the scoped production typing result.

The inherited dependency warning, unused typing override note and unavailable
built-wheel evidence remain explicit limitations rather than new source blockers.

## Assessment

**Verdict: Accept the internal source increment.**

The three-task integration and all prior Important findings now satisfy the
approved source contract. Authenticated original-kind admission precedes pending
body access while preserving current child/guardian/original-receipt authority,
actual-owner policy access, ordinary guardian non-policy decisions, full claim
integrity and one consuming transaction. Fresh controller verification and
preservation evidence close the remaining technical source gates.

Root still owns final ledger/checkpoint/delivery/handoff updates. This assessment
does not authorize merge or claim full Phase1 completion, built/installed delivery,
browser discovery/UI, identified-provider recall, trusted new-claim reapproval or
delete, non-owner guardian sessions, or attended home/physical readiness. Those
broader delivery and distribution gates remain open as previously recorded.
