# Exact enrollment selection witness — bounded correction

## Design and authority

Root source-check confirmed review M1: the original test rebinds enrollment one
to enrollment two's accepted grant. Both grants are in selection[8], so the real
selector's e.auth_receipt_id fallback can still retrieve enrollment one. That is
valid association-rejection evidence, but not proof of signed-ID retrieval.

Adopt a third genuinely prepared/verified, unexecuted enrollment action. Its grant
must be distinct from both accepted grants and absent from create_grants in the
actual authenticated selection. Rebind the first enrollment to that grant inside
the existing rollback-only UoW. Preserve the second accepted enrollment as the
same-subject substitution foil. No production code, authorization, or schema
change is needed. Inventing a grant/FK target or disabling the fallback is not
adopted. This is a small test-evidence correction under delegated authority.

## Exact ownership and baseline

Only modify tests/integration/actions/test_owner_approval_identity_history.py and
write owner-approval-identity-history-selection-fix-report.md in this directory.
The original c164639d06e2ba19d32e3195940ac397990a982561adf2d233756de9a140da98
is preserved in owner-approval-identity-scope-before/ under the full test path.
Four scope repair files and all production dependencies remain frozen.
Root run69219 is terminal5c4f38:244passed/1warning188.62s before this correction.

## Implementation and verification checklist

- [ ] Change the stale authoring-only module header to describe its actual test
  boundary without claiming installed HTTP or biometric readiness.
- [ ] Expose the actual selection from _history_in_uow (alongside existing
  snapshot/supports/keys), updating its two local callers without new public APIs.
- [ ] After the two accepted enrollments, use _prepare for a third legitimate
  P256-verified grant without executing it. Assert all three grants are distinct.
- [ ] On the positive pre-corruption selection, assert first.enrollment_id is in
  selection[7] and third grant is not in selection[8]. Positively verify history.
- [ ] Rebind first enrollment auth_receipt_id to third grant, not the second.
  After the actual reload assert that first exact signed ID remains selected,
  both accepted IDs occur in supports, the first row contains the third grant,
  and the third grant is absent from selection[8]. Require verifier rejection and
  exact unchanged event/enrollment restoration after rollback as before.
- [ ] Run the full three-test module; failures must be diagnosed, not hidden by
  removing current authority or fixture assertions. No production edit is allowed.
- [ ] Run scoped Ruff/format and publish exact final hash, full commands/counts,
  warnings and every session handle through its terminal output. Freeze afterward.

This corrects an existing test of already-implemented production behavior, not a
new production bug. Do not fabricate production RED. The previous real3 RED at
scope guard and shared-scope GREEN remain separate evidence. Root will review the
beforecopy-relative correction and rerun its covering tests before acceptance.
No Git writes, network, installs, real DB/credentials/hardware or other operations.
