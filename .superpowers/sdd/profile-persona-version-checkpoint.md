# Persona profile-version coherence checkpoint

2026-09-20. **Bounded prerequisite accepted, uncommitted. Full Phase1 goal remains active and incomplete.**

## Completed

A real active persona replace/clear advanced profile.version but left the encrypted display label bound to the old version. ProfileService now validates current state/version and existing authority/consent, opens the label at its exact current version, reseals it at the next version, and supplies it as a required repository argument. SQL atomically CAS-writes label, traits, version and timestamp in the existing transaction. No encryption format or public API change, no historical-version guessing.

Real migrated SQLCipher tests cover successive replace/clear, genuinely signed consent revocation before authorized clear, new-version decryption, wrong-version rejection, corrupt/swapped labels, authorization/stale/household/consent ordering and rollback of all changed fields after audit failure. Separate real-mapper/in-memory tests prove exact Unicode confirmation works for export/delete preparation after persona changes. They do not claim actual production authentication or export execution.

## Verification and review

- Root final frozen-v2 matrix: **618 passed, 1 existing conditional skip, 1 inherited warning in62.28s**.
- Seven changed Python files: Ruff check/format/compile pass. Three changed production modules: strict mypy pass.
- Task review: spec PASS, quality Approved, no Critical/Important findings. Its Minor rollback-coverage suggestion was implemented and retested.
- Final independent integrated review: Approved, no Critical/Important findings. Only remaining Minor is inherited LangGraph warning cleanup, tracked separately without suppression.
- All nine selected hashes stable across final tests. Full prior dirty baseline121:118 unchanged, three authorized overlapping files changed. Two previously clean production files plus two tests, plan and spec account for the six additional dirty paths;127 total expected paths.
- HEAD remains f779ee813929fdcf142d4adc681d2704c83f3a09; index unchanged/empty. Existing branch feat/live-cloud-production-composition and worktree preserved.

Evidence: profile-persona-version-task-1-report.md, persona-downstream-regression-report.md, profile-persona-version-task-review-v1.md, profile-persona-version-final-review.md, profile-persona-version-root-verification.md, exact review-v2.diff. Exact pre-task backups: /private/tmp/tuntun-persona-version-before.ssFiF6.

## Continue here, not by repeating accepted repairs

Owner-read Group1 is not implemented. Use owner-read-source-map.md, owner-metadata-contract-check.md and owner-read-wiring-check.md. Reuse the exact owner auth instance in the existing owner runtime builder, implement current-authority/household-scoped metadata, keep unsupported ports explicitly unavailable, preserve closed DTOs/routes and do not activate a listener. The metadata and enrollment mapping risks in those reports remain relevant.

Inactive/revoked metadata visibility question remains unanswered. Actual revocation/deletion/tombstone ciphertext version behavior and any historical inconsistent-row recovery are separate from this active-profile repair; do not silently fall back to old versions or change retention. The user authorizes small design choices, not major privacy changes.

This continuation made progress; it is not a blocked or unchanged-wait goal turn. Preserve accepted async repair and all earlier accepted work. Do not mark the goal complete. No installs, network, production DB/keys/Keychain/providers/hardware, staging, commits, activation, merge, push or publication occurred or are newly authorized.

Full delivery still includes remaining owner/runtime/browser/recovery/face/release integrations and external acceptance. The four-calendar-day staged trial and two8-hour soaks are not underway. Remaining integration duration is not yet reliably estimated; original roadmap person-day figures are not remaining-work estimates. See delivery-remaining-estimate.md.

