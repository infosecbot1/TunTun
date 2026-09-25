# Current-session snapshot prerequisite accepted — 2026-09-20

Full goal **Finish the remaining work!** remains active and incomplete. This turn
made verified progress; it is not a no-progress or whole-goal blocked turn.

## Accepted change

`CurrentReachySessionChannel` now owns a frozen/slotted identity-only
`CurrentReachySessionSnapshot`. `snapshot()` captures it; `revalidate()` requires
the exact current channel-owned object and ready/not-draining state under the
existing lock. Same-session republication after readiness withdrawal mints a new
object, so an old observation cannot revive. Ordinary ready duplicate publication
is still idempotent. Existing exchange generations are unchanged, including final
Stop completing during drain. A snapshot is not a lease or a public/wire DTO.

Production changes are limited to `adapters/reachy/current_session.py` under Core.
Tests are limited to adjacent channel cases in
`tests/integration/reachy/test_production_composition.py`; its earlier dirty edits
are preserved. No WSS/lifecycle, wire/header, camera, model, or activation change.

## Evidence

- Plan: `docs/superpowers/plans/2026-09-20-current-reachy-session-snapshot.md`, all five steps checked.
- Brief/report: `.superpowers/sdd/current-session-snapshot-{brief,report}.md`.
- Task-only packet: `.superpowers/sdd/current-session-snapshot-review-v1.diff`.
- Independent review: `.superpowers/sdd/current-session-snapshot-review-report-v1.md`, **Spec Compliant / Task Quality Approved**, no Critical/Important findings.
- Fresh root evidence: `.superpowers/sdd/current-session-snapshot-root-evidence.md`, **187 passed, 3 existing warnings in 4.05 seconds**, plus Ruff/format, strict mypy, compile and diff checks.
- Unchanged verified SHA256 source/test: `c32f659a63067209f465055aae9b7d19f5d9c6d34aeb3226f7a247cd72087711` / `153a7138ebc2369167668dd22c44ced5e03ec69919dadddc25929be41c2177f7`.
- Pre-task copies: `/private/tmp/tuntun-session-snapshot-before.YfqEha/`.
- Of 87 pre-existing dirty file hashes, 86 are unchanged; the authorized test file is the sole changed one. HEAD remains `f779ee813929fdcf142d4adc681d2704c83f3a09`; index remains empty.

Root resolved the review's cross-scope checks: preservation and HEAD/index are
verified above; `models/blocked/face-yunet-sface.yaml` still explicitly says
`blocked_owner_acceptance` and `production_ready: false`, with no diff. Installed
`_GuestOnlyIdentity` remains in `bootstrap/installed_live_cloud_production.py`.
The warnings (LangChain, pytest fixture rewrite, audioop) and unused platform mypy
overrides remain non-blocking maintenance follow-ups and were not suppressed.

All scoped agents and root verification commands have finished. No staging,
commits, installation, external network, deployment, real database/secrets,
Keychain/model/provider/camera/hardware actions occurred. Existing transport tests
used explicitly approved ephemeral localhost binds only.

## Next work and pending choices

Do not reimplement the accepted durable liveness, encrypted reader, absence tests,
or this current-session prerequisite. Read `active-face-handoff-source-map.md` and
the new `enrolled-matcher-contract-map.md`: actual production template format,
embedding/comparison backend and calibration are absent, not merely unwired.
Internal encrypted-reader/worker/ordinal orchestration can be proven synthetically,
but it is not accepted YuNet/SFace matching or production readiness.

A separate real ownership defect was confirmed with a deterministic synthetic
test: cancellation clears original frames while the worker still reads its
views. Diagnostic: `face-worker-ownership-diagnostic.md`; design:
`face-worker-ownership-design.md`. The scratch regression at
`/private/tmp/tuntun-face-ownership-check.9ALQgG/test_worker_frame_lifetime.py`
fails as expected and is outside normal test discovery. No repair is claimed.
The activation lease is also not currently closed by observation/enrollment;
the same ownership design covers the needed lifetime repair.

Two asynchronous user questions are pending. Do not treat preselection as approval:

1. Draft missing template/comparison and camera-challenge contracts for review, or
   use existing specifications supplied by the user.
2. Choose cancellation retention: A (recommended), transfer original bounded frame
   ownership until real worker completion, then wipe; or B, promptly clear originals
   while retaining bounded private raw copies until native completion. A changes the
   current immediate-clear test; B needs honest additional-copy/retention bounds.

The brainstorming/SDD approval gate pauses that retention change, not the entire
goal. Keep the full active-face, owner/read/recovery/listener, browser/CLI, voice,
model/physical and release scope intact. Browser recovery choice remains unanswered
as before. Do not invent a physical protocol, activate recognition, or mark the
whole goal complete based on this checkpoint.
