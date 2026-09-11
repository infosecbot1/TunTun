# Reachy A0.5 Fake PTT Loop Runbook

This runbook covers the Task 5 fake end-to-end push-to-talk loop. It is diagnostic evidence for the supervised protocol and cleanup path only. It is not evidence that A0.5, the full POC, Phase 1, cloud voice, or physical Reachy operation is complete.

## Commands

Run one SDK-free fake turn:

```bash
.venv/bin/tuntunctl talk --mode fake --transport simulated
```

Run the Edge simulator directly. This command reserves stdout for binary PTT frames:

```bash
.venv/bin/tuntun-edge simulate-ptt --turn-id 81000000-0000-4000-8000-000000000001 --input-mode core_terminal_toggle
```

## Mode Matrix

| Mode | Transport | Status | Input owner |
| --- | --- | --- | --- |
| `fake` | `simulated` | available in Task 5 | Core terminal toggle |
| `fake` | `ssh` | unavailable until Task 7 hardware commissioning | none |
| `live-cloud` | `simulated` | unavailable until Task 6 cloud gate | none |
| `live-cloud` | `ssh` | unavailable until Tasks 6 and 7 | none |

Unsupported cells fail with `unsupported-talk-mode` before Keychain, budget, audio, network, SSH, or simulator process effects.

## Task 6 OpenAI Gate Snapshot

The Step 1 OpenAI API/SDK refresh was recorded on 2026-09-04 in `docs/provider-sources/openai-2026-08-27.md`. It is a runbook decision only: no live API calls, no secrets, no dependency changes, and no cloud mode enablement were performed.

Keep `live-cloud/simulated` unavailable until the later Task 6 tests prove the exact source-reviewed provider shapes:

- STT: `/v1/audio/transcriptions`, `gpt-transcribe`, bounded WAV input, JSON transcript response, fail-closed provider-reported exact duration usage pending official-doc or owner-capture proof of the exact `gpt-transcribe` usage shape, and no diarization/timestamps/logprobs/chunking/translation/Realtime path.
- Reasoning: `/v1/responses`, `gpt-5.6-sol`, `store=false`, structured output, explicit no-tool payload, bounded timeout, standard-cost service tier rather than an implicit `auto` tier, and a prompt-cache gate because `store=false` alone does not close prompt-cache retention/cost.
- TTS: `/v1/audio/speech`, `tts-1`, `voice="alloy"`, NFC input at or below 4,096 characters, `response_format="pcm"`, default audio stream, request-bound exact character accounting, and no `instructions`.

Fail closed before any live smoke if the current official OpenAI docs or owner-retained capture do not prove request-based TTS raw PCM as exactly `s16le`, 24,000 Hz, mono, `interleaved=False`, raw container. Startup must reject any drift from the Task 3 source format before Keychain access, budget reservation, network, or playback.

Step 2 must also prove `max_retries=0`, bounded per-request timeouts for STT/Responses/TTS, no redirects, no ambient OpenAI base URL or proxy override, no SDK debug logging via `OPENAI_LOG`, empty transport hooks unless reviewed, and the locked `openai==2.54.0`/`httpx==0.28.1` client path actually honoring those settings. Live reasoning additionally requires fail-closed evidence of ZDR/MAM, a documented cache-disable request shape, or explicit owner acceptance and accounting of possible encrypted prompt-cache KV retention for up to 24 hours and cache-write pricing.

## Terminal Toggle

The Core terminal adapter reads one byte at a time while temporarily placing the terminal in cbreak mode. Space toggles `START` then `SUBMIT`; Escape emits `CANCEL`; every other byte is ignored. Repeated Space bytes inside the local debounce interval are ignored. The adapter does not use key-up events, Accessibility APIs, platform keyboard hooks, or key logging, and restores the previous terminal mode in `finally` after success, timeout, error, or Ctrl-C.

## Diagnostic Boundary

The fake loop composes:

- the real Task 1 PTT frame encoding and duplex guard;
- the real Task 2 Edge `ReachyPttSession`;
- the Task 3 `CorePttSessionSupervisor` and ephemeral `VoiceTurnPipeline`;
- an SDK-free Edge simulator with fake media;
- a Core subprocess bridge over bounded stdio.

The fake loop does not import the Edge package into production Core, open a listener, persist audio/transcript/answer content, import a hardware SDK, or make a cloud/provider call. Test code may import Core and Edge together for direct byte-duplex fixtures; production code may not.

## Cleanup And Non-Retention

Each turn is one disposable session. Normal completion performs one session handshake, one capture, one playback, one safety receipt, and one acknowledgement. Failure at capture, STT, LLM, TTS, conversion, or playback closes admission, sends content-free cleanup status, closes provider transport where applicable, restores terminal mode, clears mutable buffers, and tears down owned process/task resources within bounded waits.

The fixed PTT outcome vocabulary is `completed`, `cancelled`, `peer_closed`, `protocol_rejected`, `capture_failed`, `provider_failed`, `playback_failed`, `session_timeout`, and `cleanup_incomplete`. A missing or incomplete safety receipt reports `cleanup_incomplete` even when the original semantic failure was known.

After fake runs, scan only the application-managed test tree for raw sentinel transcript, answer, and PCM bytes. Do not assert brittle global descriptor equality across unrelated runtime activity; use a small bounded-growth check for repeated warm runs.

## Task 7 Offline Scaffold

The Task 7 scaffold adds only reviewable, non-hardware preparation:

- deterministic bundle inspection for the `tuntun-contracts` and `tuntun-edge` `py3-none-any` project wheels;
- a dispatcher-backed stage/activate/remove orchestration service that can be tested with an injected bridge;
- dry-run `tuntunctl reachy deploy-a05|remove-a05|decommission-a05` surfaces that do not open SSH;
- a strict sanitized `reachy-a05-result` evidence schema and verifier.

Build commands must use previously built project wheels and must not download, transfer, or compile native/support dependencies for Reachy:

```bash
.venv/bin/python scripts/build_reachy_a05_bundle.py \
  --wheel dist/tuntun_contracts-0.1.0.dev0-py3-none-any.whl \
  --wheel dist/tuntun_edge-0.1.0.dev0-py3-none-any.whl \
  --out var/hardware/reachy-a05-bundle.zip \
  --runtime-python-executable /venvs/apps_venv/bin/python3 \
  --source-commit <40-hex-commit> \
  --capability-report-sha256 <64-hex-digest> \
  --commissioning-state-sha256 <64-hex-digest> \
  --runtime-inventory-sha256 <64-hex-digest> \
  --runtime-package-manifest var/hardware/reachy-a05-runtime-packages.json \
  --dispatcher-sha256 <64-hex-digest>
```

`--runtime-package-manifest` is an offline, operator-supplied JSON file sourced from the
same reviewed target runtime inventory used to compute `--runtime-inventory-sha256`; do not
query the Reachy host, package indexes, local installed state, credentials, or hardware during
bundle build. The file must contain exactly this shape and package order:

```json
{
  "runtime_packages": [
    {"name": "python", "version": "<python VersionToken from runtime.python_version>"},
    {"name": "reachy-mini", "version": "<reachy-mini VersionToken from runtime.sdk_version>"},
    {"name": "websockets", "version": "<websockets VersionToken from the reviewed inventory>"}
  ]
}
```

Each `version` must use the same ASCII `VersionToken` grammar as commissioning state
(`^[A-Za-z0-9][A-Za-z0-9._+!-]{0,63}$`) and must not contain `xn--` in any case. The runtime
inventory digest is the SHA-256 of
`canonical_mapping_bytes({"runtime_packages": <that exact ordered array>})`. If the reviewed
offline inventory is missing, fail closed rather than guessing versions or hashes.

The canonical sanitized result remains owner-local and ignored:

```bash
.venv/bin/python scripts/verify_reachy_a05_evidence.py \
  var/hardware/reachy-a05-result.json \
  --expected-source-commit <40-hex-commit> \
  --expected-bundle-sha256 <64-hex-digest> \
  --expected-capability-report-sha256 <64-hex-digest> \
  --expected-commissioning-state-sha256 <64-hex-digest> \
  --expected-runtime-inventory-sha256 <64-hex-digest>
```

`--require-complete` also requires
`--expected-active-state-generation <bounded-generation>` and must match the result file's
active deployment generation. `--require-physical` and `--require-complete` intentionally fail
until the supervised hardware run, live-cloud language outcomes, removal, decommission, and
daemon-health checks are all present. A passing offline verifier run reports only partial scaffold
evidence.
