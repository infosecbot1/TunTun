# First supervised adult home playtest readiness — 2026-09-20

## Current-source qualification — 2026-09-25

Historical integrated rehearsal acceptance below remains historical. Current-source
audit `home-ptt-current-source-audit.md` finds the production builder now enforces
account-derived installation layout that the unchanged rehearsal fixture does not
provide. Its old setup/readback lifecycle also lacks current allocation custody.
Qualify the private rehearsal harness before rerunning installed native selectors;
do not weaken production layout/currentness/safety checks. No production defect is
yet reproduced by this audit.

Nine separate nonnative protocol/cancellation/composer controls passed on Sept25
(session16550, terminal6fec7a exit0, 0.70s). They are not an integrated installed
or hardware readiness claim. Read-only installed/Reachy check approval is still
unanswered; attended hardware/cloud/credentials/installation authority is separate.
The shortest milestone and real-system gates below remain applicable. Repository
FX expires Sept26 at08:00 Singapore; installed currentness remains unknown.

2026-09-21 regression update: one combined offline run returned SESSION_TIMEOUT
for the installed Guest PTT turn. Its original cause remains unestablished; the
focused rerun, identical756case diagnostic run and final759case run passed. No
production deadline or behavior was changed. Content-free frame diagnostics now
retain evidence if it recurs. Treat the first failure as a remaining delivery
risk, not a claimed repair. All real-system gates below remain unassessed.

## Latest offline status

The integrated offline rehearsal proposed below is now complete and independently
accepted; see installed-ptt-rehearsal-checkpoint.md and the outer recovery handoff.
It uses the real SQLCipher/identity/consent/activation/SDK/budget and core/edge PTT
safety paths with private synthetic and external boundary substitutes. Subsequent
backup migrations also pass this full offline conversation regression. Do not
repeat the proposed engineering step as though it were unimplemented.

The real-system gates and timing statement below remain unchanged: installed
state, provider commissioning and physical Reachy operation have not been checked.
The user must disconnect their VPN for connectivity, and read-only setup/connection
permission remains unanswered. No setup/connection check or VPN change has occurred.
The broader owner backup-list work does not become a prerequisite for first PTT.

## Original source assessment and outstanding physical gates

This is a source-only readiness assessment, not physical evidence or Phase 1 acceptance. The owner reports a physical Reachy connected to the home network, with the current VPN preventing connection until the owner disconnects it. This is a known test-time connectivity dependency, not permission to change the VPN or proof of commissioning. No network, hardware, provider, installed-state, secret, Keychain, installation or git mutation was performed for this assessment.

## Earliest meaningful milestone

One adult supervises one guest-mode push-to-talk conversation using the real Reachy microphone and speaker, with the current physical/control Stop/cancel and cleanup path verified on that device. This is separate from wake-word hands-free use, spoken “Stop TunTun,” face personalization, the staged four-day household trial and full Phase 1 release. Full scope remains active.

The existing shortest entrypoint is `tuntunctl talk --mode live-cloud --transport ssh --activation ptt --turns 1`. It is gated, not currently proven runnable. Its default PTT option can use a commissioned Reachy-local input or the explicitly accepted conditional Core-terminal toggle. `docs/operations/reachy-ptt-a05.md` documents this path. A fake simulated turn or a supplied WAV cloud call is not this milestone.

`cli/commands/talk.py` calls `run_live_cloud_reachy_managed`; `bootstrap/installed_live_cloud_production.py` directly builds/starts `ProductionContainer`, admits an actual guest session with a local terminal cloud-disclosure ceremony, then composes `OpenAILiveVoiceTurnFactory` with budget, privacy, consent and one shared `ReachyLivePttSafetyAuthority`. It does not route through the installed health-only HTTP application. The production identity is explicitly `_GuestOnlyIdentity`, `subject_id=None`, and `identity_mode="guest"`.

There is no source/runbook evidence that all nineteen owner read ports, full backup administration, face matching, or the installed owner HTTP listener must precede this narrow existing guest PTT path. Those are still broader delivery work. Do not turn that distinction into permission to bypass any existing PTT admission/commissioning guard.

## Exact remaining gates before attempting the physical turn

1. Fresh explicit authority for attended hardware/provider/Keychain/installation operations. Hardware presence and network connectivity alone do not confer it. Existing CLI requires exact hardware/cloud opt-ins plus interactive owner confirmation; the guest disclosure/consent step is separate.
2. A real installed Core environment: existing owner-private SQLCipher database, proper keys in Keychain, household/device/session policy, current OpenAI runtime identity and STT/TTS activation evidence. The initial live-cloud gate itself may read Keychain/database, so it was not executed.
3. Current packaged provider/pricing/FX/prompt resources and accepted cloud provider budget/privacy/activation state. Existing guarded factories are implemented; no real credentials or policy receipts have been checked. Repository FX expires on 2026-09-26 and the price catalog on 2026-11-20; installed copies were not checked. `providers commission-openai-speech` already implements bounded STT/TTS probes and signed SQL evidence publication, requiring four explicit owner/probe/commit flags. It must not be run without the required authority.
4. Actual Reachy capability/commissioning evidence, reviewed native runtime inventory and forced dispatcher, exact reviewed project bundle, current ACTIVE deployment generation, and a locally supervising adult. Network connection alone does not establish capture, playback, input controls, Stop, or cleanup.
5. A brief attended local-input/Stop/cancel/cleanup check before a provider-backed turn. An incomplete safety receipt must remain `cleanup_incomplete`; no test-double success is physical proof. `ReachyAntennaPttInput` uses the right antenna position for start/release-submit and the left antenna for Stop. The accepted conditional terminal path uses Space to start/submit and Escape to cancel. These are control inputs, not spoken-word recognition. No Hello/Stop/VAD inference is on this inspected PTT call graph; governed assets/native model runtime remain a separate requirement for wake/spoken-stop operation.

## Next engineering step

Prioritize the direct CLI production PTT readiness chain and its concrete prerequisite creation/commissioning entrypoints. The narrow next coding/verification slice is an integrated offline rehearsal of this existing CLI composition against temporary SQLCipher, synthetic household/device and signed guest/activation evidence, and only the physical/provider boundary adapters substituted. Exercise the actual ProductionContainer lifecycle, guest admission, shared safety authority, cancellation/timeout cleanup, and resource currentness; preserve all admission checks. Existing unit tests substitute installed-access/resource boundaries, and their passing results alone do not establish this full direct-container path or real-device usability. First inspect adjacent integration tests to avoid recreating coverage. Fix a production seam only if this rehearsal or source trace proves a defect.

No exact missing production coding seam has been established by this bounded source audit. The concrete unknowns are installed state and attended commissioning. It would be unsupported to claim the first playtest necessarily needs a new transport, all owner reads, or a wholesale runtime rewrite. Existing provider activation and Reachy prepare/deploy/talk entrypoints already exist. Production installation has its own signed candidate/bootstrap authority requirements (`docs/operations/install-macos.md`); do not improvise database/key provisioning or bypass the installer if the required installed state is absent.

The transport work should preserve persistent lifecycle ownership and separate owner/Edge exposure for broader installed operation, but the current source does not make that HTTP listener a prerequisite for the disposable CLI PTT run.

## Timing statement

No honest hour/day ETA is supported until the installed/provider/commissioning gates above are assessed with owner authority. The first playtest need not wait for the four-day staged trial. That trial (owner 48h, then second adult 48h) and two eight-hour soaks are downstream acceptance requirements, not a first-PTT duration estimate.

Evidence: authoritative outer `RECOVERY_HANDOFF.md`; `docs/operations/reachy-ptt-a05.md`; `docs/operations/install-macos.md`; `apps/core/src/tuntun_core/cli/commands/talk.py` (talk entrypoint line 342, physical path line 423); `apps/core/src/tuntun_core/cli/commands/providers.py` (commissioning line 72); `apps/core/src/tuntun_core/bootstrap/live_cloud_poc.py`; `apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py` (installed gate line 328, direct container start line 623, guest factory line 824); `apps/core/src/tuntun_core/bootstrap/installed_live_cloud_composer.py`; `apps/core/src/tuntun_core/adapters/reachy/production_ptt.py` (physical turn line 356); `apps/edge/src/tuntun_edge/adapters/reachy/local_sdk.py` (antenna PTT line 161); `tests/unit/poc/test_installed_live_cloud_production.py`; `config/providers/prices/openai-2026-08-27.yaml`; `config/providers/fx/bootstrap-safety-factor-2026-08-27.yaml`; `.superpowers/sdd/delivery-remaining-estimate.md`.
