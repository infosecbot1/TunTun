# Action-event Task3 — actual identity result integration accepted

ACCEPTED SOURCE/OFFLINE, uncommitted and undeployed. This closes Task3 of
owner-approval-action-event-implementation-brief.md, not the remaining Task4,
other memory closure writers, approval GET, biometric capture, installation or
whole Phase1. See exact three-file Task3 manifest and already accepted Task2,
local-execution, identity-provider and shared-scope manifests for dependencies.

## Requirement-by-requirement evidence

- Actual identity provider maps both enroll and cancellation through only guarded
  in-UoW EnrollmentService methods, validates exact typed result/binding, carries
  the generated ID only for enrollment. The separately accepted pure provider
  report and independent review cover all66 mapping/negative cases. All66 ran
  again in root244 gate69219->5c4f38 on unchanged provider bytes.
- Task2 production registration uses the actual EnrollmentService and receipt
  factory. Its exact instance/provider assembly tests, carrier validation, and
  coordinator event placement are accepted in Task2 root-final; no new factory
  or public receipt field was added here.
- The real3 enrollment-history tests originally failed at the actual active-UoW
  guard57150->e1e679. The independently reviewed shared-scope repair resolves
  task/factory ownership without changing enrollment guards. Scope acceptance
  and its exact4manifest are separate, not a fixture ContextVar injection.
- Actual owner preparation, real P256 verification, current child FACE consent,
  provider/enrollment repository UUID generation and coordinator acceptance are
  exercised together. Authenticated signed event ID equals the returned and
  committed enrollment ID, original consumed grant, receipt and consumed time.
- The transaction-local event-insert fault observes preceding enrollment/grant/
  receipt/proposal/audit writes inside the real caller UoW; unconditional rollback
  restores all recorded state and removes the trigger. This is same-UoW rollback
  evidence, not a claim of an installed endpoint or automatic UI recovery.
- The exact signed-ID selection witness now uses two actual accepted enrollments
  plus a third genuinely verified/unexecuted grant. The third grant is outside
  actual selection[8], so the existing grant fallback cannot retrieve the corrupted
  first enrollment. Actual signed-ID lookup must retrieve it; verifier rejects
  its wrong association, and rollback restores exact enrollment/event rows.
  The original review gap is independently closed in rereviewcbc0bf.

## Final current-byte verification

Root broad fresh gate6873d3/session69219->5c4f38:244passed,1inheritedwarning,
188.62s, including scope, provider66, identity3, consent/profile, owner/action and
dependency regressions. Then only the identity-history TEST changed to close the
review-found selector witness gap; production did not change.

Root current full affected module4b6cc7/session36179->946b8c:

```sh
.venv/bin/python -m pytest tests/integration/actions/test_owner_approval_identity_history.py -q --tb=short
```

3passed,1inheritedLangGraphwarning,5.38s. Exact-test Ruff2ca927/formatd3f947 pass;
hash2720e3 d611b090 matches author report and rereview. Author final3gate56435->
fc3a70 passed8.95s AFTER mechanical formatting; first pre-final run is not used
as current-byte evidence. Root read full author reporte59423, correction packet
679868, full original411line test and independent rereviewcbc0bf. No remaining
Critical/Important/Minor finding in this increment. Original c164639d preserved.
Scope accepted4hashes5a1f7c still match. Provider hashes were covered by strict
accepted-manifest validation0ced58. Scope strict2source5254->4ff439 and existing
provider/carrier strict evidence remain valid on unchanged source.

All root and author test handles terminal. No Git writes, installs, network,
real DB/credentials, VPN, Reachy, provider calls or commissioning occurred.
Task4 remains required; full Phase1 goal ACTIVE.
