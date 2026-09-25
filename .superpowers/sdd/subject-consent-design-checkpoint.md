# Subject consent design checkpoint — 2026-09-21

Full Phase 1 goal remains active. No subject implementation has started.
This continuation follows a status-only/no-progress turn. It produced new
source evidence that changes the next action: subject registration is absent,
existing credential/session storage is owner-shaped, and the normative guardian
flow conflicts with the closed capability contract. Do not repeat those audits.

## Completed source/design work

- Main read the controlling UI section 4.4, UI execution global constraints and
  Task U10, identity/memory Task 7 capability/enrollment contract, and actual
  ConsentService, identity coordinator, credential/challenge storage, verifier,
  profile creation and local-presence sources.
- `subject-privacy-auth-source-map.md`: complete, main read in full.
- `subject-privacy-boundary-source-map.md`: complete, main read in full.
- Proposal: `docs/superpowers/specs/2026-09-21-subject-consent-authority-proposal.md`.
  Self-review complete; independent `subject_authority_proposal_review` approved
  it for presentation, not implementation or acceptance. No blocking corrections.
  Incorrect Task 15 reference was corrected to Task 7 before review completion.
- Main freshly verified all 30 paths in
  `owner-consent-reader-final-v2-hashes.json` remain unchanged. No source, test,
  generated artifact, dependency, migration or Git state was changed this turn.

## Exact design decisions and dependencies

1. Ask approval for a fourth, narrowly scoped `guardian_consent` credential
   capability. Existing `adult_self_consent` remains own-only, `profile_persona`
   remains persona-only and `owner_admin` remains exact-current-owner-only.
   Only one exact current-guardian child consent grant/revoke is proposed.
2. Adult enrollment still needs a concrete trusted participant-to-subject binding.
   The Mac console observation and WebAuthn user verification do not independently
   prove a different named adult. Do not create that trust rule implicitly.
   Guardian-capability approval alone will not close this separate design issue.
3. Subject session/challenge/preparation and generation snapshots need explicit
   source design; they are not existing owner objects with different names.
4. Grant/refuse needs approved disclosure/version provenance. Adult self-revoke
   can preserve the exact current receipt but cannot bypass initial enrollment.

The first item is an approval-gated authorization-model change under the user's
instruction to ask only for major changes. Ordinary DTO layout, schema adapters,
module organization and reuse of existing offline test tools do not independently
require approval. The source-audit assignments were read-only; their references
to later execution authorization do not revoke the standing authority for normal
offline implementation/testing after design approval. No installs or new
dependencies are allowed.

The general guardian mapping remains intended full scope. Do not silently narrow
it to current-owner guardians, call owner bearers subject authentication, treat
offline secret credentials as WebAuthn, or claim a permanently unmounted facade
completes the required production path.

## Continuation

Present the proposal and obtain the major capability decision. Do not start that
new authority implementation while pending. Other independent authorized Phase 1
work remains in the delivery ledger; this is not a whole-goal impasse or grounds
for marking the goal blocked. Preserve completed components and do not rerun their
long suites solely to repeat a status report.

The prior VPN-off read-only installation/Reachy-check question is still unanswered.
Do not repeat it, infer authority from hardware availability, or touch live systems.
All three source-audit/proposal-review agents are terminal. No test process was
started. No new test pass, installed readiness or home qualification is claimed.
