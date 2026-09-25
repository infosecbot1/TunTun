# Applied-source review: explicit identity base

2026-09-25. Read-only review after ROOT applied
`family-accepted-base-delta.md`. Markdown only; no Python/imports/runtime/native
execution, Git writes, or production-source edits by this reviewer.

## Result

No blocking issue or unintended behavior change found in the examined applied
source. The early `identity_base` block and the migrated eight-purpose test body
both match the reviewed proposal exactly by read-only textual `diff` (empty
output, exit 0). Import ordering and spacing remain mechanical formatter work.

## Applied scope and invariants

- `tests/owner_lockout_support.py:1934` adds only the explicit new parameter to
  the existing normalization set. Old parameter normalization is unchanged.
- The fixture retains the full builder result at line 1961 and takes the same
  `identity.identity_services` object. Its early branch starts at line 1971,
  while registration remains open and no original has been allocated.
- The new branch uses the existing exact offline authority, issued layout,
  observed factory, synthetic canonical credential fixture, and existing real
  ownership reconciler. It introduces no new factory/engine/native lifetime,
  action registration, recovery ceremony, or qualification producer.
- For existing parameters the branch is false. The unchanged
  `_compose_action_surfaces` call remains at line 2024, before the existing first
  default-branch original. The old credential/session/reconciliation/recovery
  sequence follows unchanged in the inspected source.
- Early yield/return remains inside the original fixture `try`/`except`/`finally`.
  The terminal `await _close_fixture(custody, primary)` remains at line 2565.
  The new seed original is committed, exited, and positively released before
  reconciliation; observation checks still gate the yield.
- `tests/integration/storage/test_child_trial_consent.py:586` selects only the
  migrated named test into `identity_base`. Its full body equals the proposal,
  including owner-bound pre-existing-child seed, all eight consent purposes,
  ordered current pointers, eight distinct persisted purposes, zero recovery
  rows, unchanged owner ID/generation, always-raise family probe, and final
  observation proof.
- The migrated test has no `migrated_database`, raw engine open, direct factory
  shutdown, or manual cleanup. Its existing neighbors retain their old source
  setup; the two remaining full identity-builder calls in that file are still
  at lines 428 and 538 and remain explicit future migrations.
- Shared `_runtime_grant_command`, `_runtime_auth`, and schema helpers were not
  changed by this proposal. Synthetic direct consent auth and child seed remain
  test inputs, not real passkey issuance or family writer acceptance.

## Comparison and verification limits

Both Python files are currently untracked according to read-only Git status, so
Git has no tracked pre-application baseline for a whole-file diff. This review
compared the targeted applied additions/replacement exactly against the proposal,
and checked neighboring/default/cleanup source against the previous review's
pre-application reads. It does not claim a repository-wide unchanged-file proof.

ROOT reported that the selected test's prior red run reached the old phase
assertion and that the green run was in progress. This reviewer did not execute
or inspect runtime results and makes no native test-success claim. Existing
native custody restrictions and the bounded verification scope remain unchanged.
