# Durable face-liveness checkpoint — 2026-09-20

Status: accepted, independently reviewed and root-verified; uncommitted.
The whole user goal, Task 18 and Phase 1 remain incomplete.

## Exact work boundary

Authoritative worktree: `Project_TunTun/.worktrees/live-cloud-production-composition`.
Branch `feat/live-cloud-production-composition`; HEAD is unchanged at
`f779ee813929fdcf142d4adc681d2704c83f3a09`. Index is empty. All changes remain
uncommitted; unrelated dirty files and the accepted prior transaction repair were
preserved. No install, network, real database/key, Keychain, model, camera, hardware,
service activation, deployment, staging or commit occurred.

This implements only the accepted Task 3 durable storage prerequisite. The existing
`idempotency_receipts` table stores exact `identity.face_liveness` rows with opaque
complete-binding HMAC scope, deterministic keyed ordered steps, authenticated
immutable snapshots and complete row envelopes. Same-key restart is supported;
unknown/rotated receipt keys deny without fallback. Complete-old-row CAS enforces
single use, and controlled start/success/failure audit receipts share the mutation's
SQLCipher transaction. Trusted time is sampled after UoW acquisition; inference is
outside SQL; the previously repaired non-nested denial sequence is preserved.

The internal factory registers the facade on the supplied application UoW factory
before first use. It is not attached to the installed runtime. No migration was
added; the schema remains at `0015_owner_action_sessions`. No raw binding, step,
observation, media, candidate or unknown-person persistence was added.

## Implementation and review artifacts

- Requirements: `durable-face-liveness-brief.md`.
- Plan: `docs/superpowers/plans/2026-09-20-durable-face-liveness.md`.
- Implementer: `/root/durable_face_liveness_impl`, report
  `durable-face-liveness-report.md` (DONE).
- Review package: `durable-face-liveness-review-v1.diff`, seven scoped files with
  full context. Tracked-file deltas are against pre-task snapshots at
  `/private/tmp/tuntun-durable-liveness-before.TZRKZU`, not merely HEAD; the snapshots
  include the accepted prior transaction repair. New files use `/dev/null`.
- Reviewer: `/root/durable_face_liveness_review`; Spec Compliant and Task Quality
  Approved, no Critical/Important findings. Review and controller resolutions are
  recorded in `durable-face-liveness-review-report.md`. One Minor existing
  dependency warning is tracked separately, not suppressed.

## Fresh root evidence

The implementer recorded the initial missing-factory RED, then restart GREEN, then
17 real temporary SQLCipher cases and 93 focused/adjacent cases. Root independently
ran the following on the final source:

```text
.venv/bin/python -m pytest
  tests/unit/identity/test_face_liveness.py
  tests/integration/storage/test_durable_face_liveness.py
  tests/unit/identity/test_face_consensus.py
  tests/unit/identity/test_face_enrollment.py
  tests/security/test_face_model_governance.py
  tests/security/test_face_template_crypto.py
  tests/security/test_face_retention.py
  tests/security/test_face_presentation_attacks.py
  tests/security/test_model_governance.py
  tests/acceptance/test_face_calibration.py
  tests/integration/storage/test_async_transactions.py
  tests/integration/storage/test_migrations.py -q --tb=short

647 passed, 1 warning in 52.63s; exit 0.
```

The single warning is the existing `LangChainPendingDeprecationWarning` from
`langgraph/checkpoint/base/__init__.py:17`. It was also present in the pre-task
14-test baseline. It was not suppressed. The entire application suite was not run.

Root Ruff check and format check passed all six scoped Python files; strict mypy
passed all four scoped production modules (only the existing unused-override note).
Compileall passed all six Python files. Whole-worktree `git diff --check` passed.
No-index whitespace checks on all four new Python files emitted no diagnostics
(exit 1 is their expected nonempty `/dev/null` diff status).
`git diff --cached --stat` was empty and `git rev-parse HEAD` matched the value above.
All root verification commands completed. SHA-256 hashes of all seven scoped
source/test/governance files matched before and after the 647-test run.

## Remaining work and next step

Production activation remains `blocked_owner_acceptance`. Next is the accepted
active-interaction face integration: trusted current grant/session/privacy/turn
admission, exact pre-capture challenge association, real encrypted enrolled-template
read/matching, post-await authority revalidation and ephemeral current-turn
personalization. Use `active-face-handoff-source-map.md` for the actual source seams,
including cancellation/lease lifetime and managed plaintext-buffer limitations.
Do not replace that integration with caller booleans, an unbound frame batch or a
plaintext-only fake. Real governed model/calibration/physical acceptance remains
separate, and face evidence must never authorize actions.

Other unfinished owner/transport/browser/CLI/recovery/release work remains as
documented in the outer `RECOVERY_HANDOFF.md`. The browser recovery design choice
is still unanswered. This turn is verified progress, not a whole-goal blocker.
