# First-home PTT repair checkpoint — accepted, uncommitted

Full goal “Finish the remaining work!” remains active and incomplete. First
supervised guest PTT is a near-term milestone, not a substitute for Phase1.
User permits small design decisions and requests maximum safe parallelism.
Reachy exists on home network; VPN blocks access until user disconnects it.
Pending request for read-only device/setup checks is unanswered. No real-system
authority is inferred from goal continuations. Do not change VPN settings.

## Accepted repairs

1. Activation recheck: unchanged policy/complete STT+TTS/generation/authority now
   permits equal or later truthful observation, rejecting rollback and expiry.
   Task Spec Compliance/Quality approved with no findings. Plan/spec
   2026-09-20-ptt-activation-recheck*. Report ptt-activation-recheck-task-1-report.md;
   review ptt-activation-task-1-review.md.
2. PTT cleanup: one retained shielded/drained owner completes provider finalization,
   bridge close and safety release in order despite repeated caller cancellation.
   Original error/cancellation precedence preserved. Reviewv2 fixed arbitrary
   secondary notes and task-creation control-flow preservation. Task gates approved,
   no findings. Plan/spec2026-09-20-ptt-cleanup-ownership*. Report
   ptt-cleanup-task-1-report.md; review ptt-cleanup-task-1-review-v2.md.
3. Guest consent context: local SQL disclosure/consent no longer opens a synthetic
   physical turn before a bridge exists. New exact GuestVoiceContextAdmission and
   SQL-only open_context/abort_context preserve durable ownership; first actual
   voice still uses unchanged SessionManager/TurnCoordinator/bridge-bound Stop.
   Real SQLCipher/head tests cover consent, decline, scope, commit races, replacement
   witness, actual voice safety and cleanup. Reviewv2 captures owned-task
   BaseException as result to preserve original primary/process control and internal
   cancellation. Task gates approved, no findings. Plan/spec
   2026-09-20-guest-context-admission*. Report ptt-guest-context-task-1-report.md;
   review ptt-guest-context-task-1-review-v2.md.
4. Test-only fixture correction: final broad run exposed14 unchanged HEAD failures
   before CLI invocation because the synthetic edge wheel omitted wake_playback.
   Independent diagnosis tied drift to commit22c1c5e. Root added exactly the existing
   nine-line fixture pattern; production builder/assertions unchanged. Plan
   2026-09-20-ptt-cli-fixture-repair.md. Final integrated review approved this too.

Current schema's staged opened_at/initial activity witness protects differently
stamped foreign replacement rows before context publication. It cannot distinguish
an arbitrary writer recreating every field identically; no stronger ownership,
schema token or general database-writer threat boundary claimed.

## Final evidence

- Root final broad selection:1818 passed,2 skipped,2 warnings in142.20s, exit0.
  No exclusions. Skips: Linux /proc/self/fd descriptor proof on macOS; installed
  OpenSSH loopback proof unavailable in sandbox.
- Root post-v2 covering selection:430 passed,2 warnings in20.46s.
- Root CLI/builder fixture selection:54 passed,1 warning in4.55s.
- Nine Python files Ruff/format and scoped whitespace checks pass; four production
  modules strict mypy with --follow-imports=silent passes. Only unused
  LocalAuthentication configuration note. Warnings: existing LangGraph pending
  deprecation and pytest provider_routes assertion-rewrite warning; not suppressed.
- All nine frozen hashes unchanged.138 initial dirty files byte-identical.
 154 current dirty paths=138 prior+9 Python+7 plan/spec. Index empty, HEAD unchanged:
  f779ee813929fdcf142d4adc681d2704c83f3a09.
- Fresh final integrated reviewer approved with no Critical/Important/Minor finding:
  ptt-first-play-final-integration-review.md. Exact root commands/hashes and initial
  broad failure disclosure: ptt-first-play-root-verification.md and
  ptt-broad-regression-initial.md.

No installs, network/listeners, real database/credentials/Keychain/provider/hardware
access, staging, commits, release, deployment or activation. Existing .venv and
synthetic private SQLCipher/key fixtures only. This goal turn made concrete
progress; it is not an unchanged-wait/blocked turn. All agents are finished.

## Next independent milestone

Full installed one-turn offline rehearsal is still UNPROVEN. Do not equate these
passing repair suites with end-to-end installed readiness. Read
ptt-rehearsal-next-task-plan.md plus ptt-offline-integration-gap.md. The bounded
next task is one new test module retaining real installed container, SQLCipher,
consent/activation, OpenAI SDK/gateway/budget and actual core/edge PTT protocol,
substituting only physical I/O, HTTP, Keychain backend, private paths and time.
No missing production seam or architecture rewrite was identified. Main agent
must turn the design input into the normal task plan before implementation.

Actual installed resources/identity/provider activation/ACTIVE commissioning,
capture/playback/Stop and cleanup remain unverified. Pending read-only approval
does not authorize recording, clouds, Keychain, installation or commissioning.
No defensible first-play or full-project hour/day ETA yet. Owner HTTP/read groups,
other delivery requirements and attended acceptance remain; the first supervised
guest PTT path need not wait for all owner readers or the four-day household trial.
Do not redo previously accepted async/persona/owner-read slices.
