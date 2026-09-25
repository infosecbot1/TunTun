# Child approved-memory path — final integrated review

## Scope and evidence

Reviewed the supplied dirty-baseline-aware `child-memory-approved-path-final-v1-diff.md`
against `child-memory-approved-path-spec.md`, `child-memory-approved-path-plan.md`,
the final-review brief, and root verification report. Base and HEAD are both
`f779ee813929fdcf142d4adc681d2704c83f3a09`; this assessment covers the 76-file
increment, not the pre-existing dirty worktree or the whole Phase1 objective.
Applied the requesting-code-review final rubric. No source edits, Git operations,
installs, network access, live systems, or suite reruns were performed by this review.

Root's latest terminal evidence supplied during review: combined SQL selection
787 passed with one inherited warning in 317.65s; unit/contracts 396 passed;
58-file Ruff/format, 26 production/migration-file strict mypy, Python/TypeScript
generation drift and type checks, and quiet migration graph/ownership checks passed.
These are final-v1 results; they do not cover the correction required below.
Actual wheel build remains unavailable because build/hatchling is absent. Source
graph/package checks are not built-wheel or installation evidence.

## Strengths

- The three tasks use one production composition and authentication authority.
  The local memory provider delegates into the coordinator's consuming unit of work;
  it neither commits nor consumes a second grant. Distinct action/memory proposal
  identities and the child's separate subject identity survive staging, preparation,
  factor issuance, execution, record evidence, and replay.
- The canonical decision payload binds the full proposal, explicit nullable evidence,
  exact final/edited content, version, result identity, target deadline, audience, and
  ordered source receipts. Proposal, final-claim, record-authority, locator digest,
  and locator scope commitments have separate purposes.
- The assurance floor is propagated through validation, persisted/reloaded actions,
  policy requests, policy evaluation, executor checks, and owner factor issuance.
  Child decisions require real passkey assurance while legacy adult drafts retain
  their packaged rule.
- Current-version metadata, retained history, original consent identity, current
  guardian relation/child generation, and current owner authority are enforced by
  the shared recall/export boundary. It reauthorizes before body access and after
  per-record awaits; policy reads require both child authority and actual ownership.
  K2/N1 membership is checked without inventing class equality or a guardian account
  generation snapshot.
- The real P256 prepared-action tests issue the memory approval grant through actual
  verification, check exact complete review, execute and replay the production path,
  and observe post-consumption rollback. Root's cross-task test checks recall after
  factor expiry, then real consent replacement with zero record-body SELECTs and
  unchanged historical authority. Null/past/future replacement deadlines and retained
  version evidence are covered in both writer and prepared/passkey suites.
- Migrations preserve historical version evidence, reject malformed UTC calendar
  values, and do not impose permanent no-delete retention. Generated schema/fixture
  changes align with the new registered evidence contract and optional assurance
  field; reported generator and TypeScript checks support the mechanical outputs.

## Issues

### Critical

None found.

### Important — must fix before accepting this increment

1. **The writer reads the pending child claim before checking current child authority.**

   Location: `apps/core/src/tuntun_core/adapters/sqlcipher/child_memory_decisions.py:202`.
   `_proposal_row` selects `_PROPOSAL_COLUMNS`, including `content_json`
   (`adapters/sqlcipher/local_memory.py:67` and `:352`). The decision service reads
   and parses that body at lines 202–211 before loading the active child and current
   guardian at lines 214–217, verifying current consent at lines 219–226, or matching
   the captured child generation, guardian relation, and exact original receipt at
   lines 238–250.

   A previously prepared action and an authentic consumed passkey grant are not
   sufficient current child authority after consent replacement/revocation or a
   child/guardian authority change. Those cases eventually fail and roll back, but
   the pending body has already been selected. This violates the spec/plan's global
   “no body before authorization” constraint. The locator and record-projection
   paths already follow the required metadata-first ordering, leaving the consuming
   writer as the inconsistent boundary. Root confirmed during review that this
   requirement includes pending claim reads in the writer.

   Required correction: first load only pending proposal metadata and captured
   authority, validate exact household/subject/proposal/version/expiry scope and
   current child/guardian/original-receipt eligibility against the supplied evidence
   and consumed actor, then load the complete proposal within the same unit of work.
   Compare the admitted metadata to the loaded row and retain the full proposal HMAC,
   canonical parameter, target, and atomic-write checks. Preserve current owner rules
   and the single grant consumption boundary.

   Add SQL statement observation to the writer execution negatives, including real
   prepared/P256 execution after consent and child/guardian changes, to assert no
   pending `memory_proposals.content_json` SELECT before denial. Existing tests at
   `tests/integration/memory/test_child_memory_decisions.py:568` and
   `tests/integration/storage/test_owner_memory_mutations.py:609` assert denial and
   rollback but do not inspect this pending-body read. Keep their consumption and
   no-write rollback assertions. Rereview the correction and fresh covering evidence.

### Minor — retained, nonblocking

1. `apps/core/src/tuntun_core/adapters/sqlcipher/memory_projection.py:537` materializes
   all matching recall IDs and per-record metadata before projecting at most six
   bodies. Large namespaces therefore have unbenchmarked memory/query cost.
   Benchmark and, if necessary, use ordered metadata pagination that continues past
   denied candidates. A naive SQL LIMIT 6 would incorrectly hide later eligible rows.

2. `tests/integration/storage/test_owner_memory_mutations.py:79` and its harness at
   `:62` retain untyped helper parameters and broad `Any` fields. Narrowing these
   types would make future fixture/API drift easier to detect. This does not negate
   the reported scoped production typing result; no whole-test-suite strict typing
   claim is supported.

The existing LangChain pending-deprecation warning and unused mypy override note
are recorded verification limitations, not new blockers or a reason to add an
unrelated dependency change to this increment.

## Recommendations and assessment

**Verdict: With fixes — not yet acceptable as the completed internal source increment.**

One Important finding remains: move current child authority admission ahead of the
writer's pending-body SELECT and verify the ordering with real SQL observation.
No other Critical or Important cross-task issue was identified in the reviewed
increment. The remaining design and integration are coherent and supported by the
reported selected verification, subject to fresh checks after that correction.

This is not merge authority or a declaration that the full project is ready. Browser
discovery and delivery, owner memory surfaces, identified provider recall, trusted
new-claim reapproval/delete, non-owner guardian sessions, distribution validation,
and attended home/physical acceptance remain separate unfinished full-goal work.
