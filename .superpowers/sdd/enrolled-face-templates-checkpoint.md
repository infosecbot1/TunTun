# Enrolled-face templates checkpoint — 2026-09-20

Status: accepted, independently reviewed and root-verified; uncommitted.
The whole user goal, full active-face Task4 and Phase1 remain incomplete.

## Accepted implementation boundary

The reader provides bounded, currently authorized encrypted enrolled-face snapshots
through the application's existing shared SQLCipher UoW factory. The new read-only
facade is registered before first use; construction performs no I/O. Reads select at
most64 eligible templates, deny65 without truncation, bound envelope values in SQL
before driver materialization, and reconstruct exact canonical metadata outside the
worker. The real injected ConsentService authenticates current face consent on the
same UoW; exact enrollment/template/receipt linkage, current profile membership and
current owner guardian authority are required.

Snapshots expire after at most10 seconds, shortened by consent/template expiry.
Revalidation reloads and compares the entire selected set, including ciphertext and
authorization metadata, with trusted time sampled after transaction acquisition.
It preserves the original deadline; successful revalidation is not an expiry lease
across future awaits. Later matcher/persona consumers must check fresh time at use.

The existing codec now offers scoped synchronous context-bound decryption into an
owned bytearray and wipes that managed buffer on normal/exceptional exit. This is
not universal zeroization: immutable/native cryptographic temporaries can exist.
Future matching must keep this context wholly inside bounded worker execution.

One narrow integration amendment was needed for the actual64-subject case:
profiles.get and consent_receipts.latest previously crossed the worker boundary as
mutable dictionaries, exhausting existing source-retention limits. They now carry
owned scalar key/value tuples and reconstruct mappings outside the worker. SQL,
parsing, current-consent calls, transaction ownership and retention caps are unchanged.
Root reproduced the failing64 case, inspected the20-line delta, and verified GREEN.

No new migration, public route, installed runtime wiring, model/matcher, camera,
physical capture protocol, unknown/candidate storage, observer write path, plaintext
persistence/export/logging/cache or action authorization was added. Production
remains blocked_owner_acceptance; schema head remains0015_owner_action_sessions.

## Review and acceptance evidence

- Requirements/plan: enrolled-face-templates-brief.md and
  docs/superpowers/plans/2026-09-20-enrolled-face-templates.md.
- Implementation report: enrolled-face-templates-report.md.
- Parallel protocol tests/report: enrolled-face-reader-contract-test-report.md.
- Original9-file review: enrolled-face-templates-review-v1.diff. Tracked codec,
  crypto test and governance compare against pre-task snapshots at
  /private/tmp/tuntun-enrolled-before.eCAugp, preserving prior accepted liveness work.
  Identity repository compares against its clean pre-task HEAD; new files against
  /dev/null.
- Reviewv1 found no production defect but required missing/replaced consent and
  exact earlier consent/template deadline cases. All were added with real
  SQLCipher/current-consent controls; no production file changed for review fixes.
- Reviewv2 test-only delta: enrolled-face-templates-review-v2.diff, compared against
  a hash-verified copy of the reviewedv1 integration test at
  /private/tmp/tuntun-enrolled-v1-review.PBUBk4/test_enrolled_face_templates.py.
- Final reviewer /root/enrolled_face_templates_review: Spec Compliance Approved,
  Task Quality Approved; no Critical/Important findings. Full findings/resolution:
  enrolled-face-templates-review-report-v2.md.

Fresh root final verification on unchanged scoped source:

```text
.venv/bin/python -m pytest
  tests/integration/storage/test_enrolled_face_templates.py
  tests/unit/identity/test_enrolled_face_template_reader.py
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
  tests/integration/storage/test_migrations.py
  tests/integration/identity/test_enrollment_sql.py
  tests/unit/identity/test_profiles.py
  tests/unit/identity/test_consent.py
  tests/integration/identity/test_consent_revocation.py
  tests/security/test_identity_negative_reachability.py -q --tb=short
878 passed,1 warning in59.98s; exit0.
```

All9 source/test/governance SHA-256 hashes matched before/after the final run.
Root Ruff check/format and compileall passed all8 scoped Python files; strict mypy
passed all5 production modules (only the existing unused-override note). Whole
tracked diff check and no-index checks of newly created Python files were clean.
The one pytest warning is the pre-existing LangChainPendingDeprecationWarning,
tracked as a Minor dependency-maintenance item for eventual whole-branch review,
not suppressed. The entire application suite was not run.

The separately accepted actual-surface negative-reachability subtask has v2 Spec
Compliant / Quality Approved review and root145 adjacent tests. Its13 cases are
included in878 above; do not add overlapping suite counts. It covers actual
action/offline/consent/settings/owner-route/SQLCipher inventories with positive
controls and confirms feature-manifest unavailability, not a fabricated manifest.
See identity-absence-review-report-v2.md.

## Workspace and next step

Authoritative linked worktree:
Project_TunTun/.worktrees/live-cloud-production-composition.
Branch feat/live-cloud-production-composition; HEAD remains
f779ee813929fdcf142d4adc681d2704c83f3a09. Index is empty; no staging or commits.
Of78 recorded pre-task dirty files,76 remain byte-identical; only the authorized
plan/governance documents changed. Other newly scoped changes are listed above.
All scoped agents and test processes are finished.

No install, network, real DB/key/Keychain, provider, model asset, camera, hardware,
activation, deployment or destructive workspace operation occurred.

Continue the accepted active-face integration from active-face-handoff-source-map.md:
trusted active grant/session/privacy/turn admission, exact pre-capture challenge
association, source-bound timed frame admission, template-bound matching, post-await
authority revalidation and ephemeral current-turn persona handoff. CoreReachySession
is the actual WSS-published session; the separate ReachySession camera owner is not
already connected. Current channel readiness withdrawal/drain needs irreversible
snapshot invalidation. The reserved reachy.camera_grant.v1 purpose exists, but its
executable physical payload/handler and frame association are not yet specified.
Do not invent them or activate the installed Guest-only path.

Real governed model/calibration/physical/owner acceptance and the wider owner,
recovery, browser, CLI, transport and release work remain unfinished. Browser
recovery choice remains unanswered. This is verified progress, not a whole-goal
blocker or completion.

