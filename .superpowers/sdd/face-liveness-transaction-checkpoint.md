# Face-liveness transaction repair checkpoint

2026-09-20. Accepted, unstaged, uncommitted. Base HEAD remains
`f779ee813929fdcf142d4adc681d2704c83f3a09`.

## Outcome

The snapshot binding/expiry denial checks now execute after the read UoW exits.
The existing fresh transaction can therefore re-lock, consume, and commit a
failure without attempting nested ownership of the shared non-reentrant lock.
Binding-before-expiry priority, exact errors, no classifier execution on early
denial, fresh final clock, single-use consumption, and error/cancellation
propagation are unchanged. Only the face-liveness service and its unit test were
modified in this repair; they were clean at HEAD before the task.

The new parameterized synthetic regression rejects nested transaction entry
deterministically, rather than hanging. It asserts the exact permission error,
transaction commit sequence `[1, 0, 1]`, fresh consumed timestamp, failed state,
and zero inference/success. The initial RED run failed both cases at nested entry
(2 failed, 12 deselected); after the minimal dedent, all 14 liveness tests passed.

## Independent review

Reviewer `/root/face_liveness_transaction_review` inspected the two-file diff,
surrounding tests, and actual AsyncUnitOfWorkFactory lock acquisition/release.
Verdict: **Spec Compliant; Quality Approved; no findings**. Reviewer independently
ran all 14 liveness unit cases and scoped diff check. The review scope is this
repair, not the missing durable repository or complete face identity.
Accepted patch snapshot: `face-liveness-transaction-review-v1.diff`.

## Root verification

```text
.venv/bin/python -m pytest \
  tests/unit/identity/test_face_liveness.py \
  tests/unit/identity/test_face_consensus.py \
  tests/unit/identity/test_face_enrollment.py \
  tests/security/test_face_model_governance.py \
  tests/security/test_face_template_crypto.py \
  tests/security/test_face_retention.py \
  tests/security/test_face_presentation_attacks.py \
  tests/security/test_model_governance.py \
  tests/acceptance/test_face_calibration.py -q --tb=short
Final post-review rerun: 387 passed, 1 existing LangChain deprecation warning
in 12.72s; exit 0. The preceding same-version run also passed 387 in 12.82s.
```

Both changed Python files passed Ruff check and format check. The production file
passed strict mypy and compileall. Full current diff whitespace check passed.
The 14 focused cases and the audit agent's earlier 26-case selection overlap the
387 and are not additional unique tests. No production edits followed this run.
Final index was empty, HEAD unchanged, and all test processes completed.

## Remaining work and next action

The new readiness reports are:

- `face-integration-readiness-audit.md`: the approved offline Task 18/Task 4 can
  proceed with a restart-safe binding-aware challenge repository over existing
  idempotency receipts, transactional HMAC/audit, trusted grant/frame/context
  admission, enrolled-template reads, and a current-turn personalization handoff.
  Begin with the durable challenge adapter; preserve the migration chain through
  existing 0015. This checkpoint supersedes only the audit's nested-UoW finding.
- `owner-recovery-integration-readiness-audit.md`: internal RecoveryService
  dependency composition is possible; public recovery outcome, unauthenticated
  local-console entry/handoff, and revocation semantics require explicit design.
  Recovery grants must not substitute for passkey authority.
- `owner-read-integration-readiness-audit.md`: no production nineteen-reader
  OwnerReadPorts bundle exists and the installed application remains health-only.
  Concrete projections and safe separated transport/lifespan composition remain.

No new browser recovery choice was received. Do not infer cross-login replay or
change authentication clearing. No real camera, biometrics, assets, database,
secrets, Keychain, provider, hardware, network install, activation, staging, or
commit occurred. Full Task 18, Task 20, C12/C13, and Phase 1 are still incomplete.
