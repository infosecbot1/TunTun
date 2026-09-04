# OpenAI Task 06 STT WAV Boundary Report

Worktree:
`/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/openai-stt-wav-boundary`

Branch: `fix/openai-stt-wav-boundary`

Base SHA: `31e9026`

Reviewed commit: `2db0288`

## Source Format

The exact Phase-1 STT source format is the existing Reachy PTT transport shape:

```text
sample_format=s16le
sample_rate_hz=16000
channels=1
interleaved=false
channel_layout=mono
```

The public `AuthorizedTranscriptionRequest.audio_format` contract remains broad.
The OpenAI adapter now enforces this exact Phase-1 shape at its boundary.

The handoff referenced `.superpowers/sdd/openai-task6-boundary-brief.md`, but
that exact file was absent from the worktree and adjacent workspace roots. I used
the handoff text plus the existing Task 06 report at
`.superpowers/sdd/2026-08-27-tuntun-phase1-conversation-reachy-execution/task-06-implementer-report.md`.

## RED Evidence

Command:

```bash
env PYTHONPATH=/private/tmp/openai-stt-red.0bK21Y/apps/core/src:packages/contracts/src:packages/testing/src \
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/phase1-integration/.venv/bin/pytest \
  tests/contract/openai/test_transcribe_request.py -q
```

The temporary source path contained the HEAD version of
`apps/core/src/tuntun_core/adapters/openai/transcribe.py` and the current
neighboring OpenAI modules, while tests came from this worktree.

Result against the pre-fix adapter:

```text
7 failed, 37 passed, 1 warning in 0.92s
```

Expected failures:

- committed PCM was sent as raw bytes under `turn.wav` instead of a real RIFF/WAVE body.
- `float32_le`, 8 kHz, stereo, and `interleaved=true` requests reached the gateway.
- odd-byte PCM reached the gateway.
- max-size PCM reached the gateway even though the derived WAV body would exceed the adapter cap.

An earlier RED command without pinned `PYTHONPATH` resolved `tuntun_core` from
the integration worktree. All GREEN evidence below pins this worktree's `src`
paths first.

## GREEN Evidence

Focused OpenAI STT boundary:

```bash
env PYTHONPATH=apps/core/src:packages/contracts/src:packages/testing/src \
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/phase1-integration/.venv/bin/pytest \
  tests/contract/openai/test_transcribe_request.py -q
```

Result:

```text
44 passed, 1 warning in 1.48s
```

Expanded adapter/security boundary:

```bash
env PYTHONPATH=apps/core/src:packages/contracts/src:packages/testing/src \
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/phase1-integration/.venv/bin/pytest \
  tests/contract/openai/test_transcribe_request.py \
  tests/contract/openai/test_task6_request_capture.py \
  tests/security/test_openai_local_non_retention.py \
  tests/unit/providers/test_gateway_ordering.py -q
```

Result:

```text
95 passed, 2 warnings in 12.40s
```

OpenAI contracts plus cloud boundary/no-telemetry/provider boundary:

```bash
env PYTHONPATH=apps/core/src:packages/contracts/src:packages/testing/src \
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/phase1-integration/.venv/bin/pytest \
  tests/contract/openai \
  tests/security/test_openai_local_non_retention.py \
  tests/security/test_poc_cloud_boundary.py \
  tests/security/test_no_external_telemetry.py \
  tests/security/test_provider_boundary.py \
  tests/unit/providers/test_gateway_ordering.py -q
```

Result:

```text
120 passed, 2 warnings in 13.84s
```

Ruff:

```bash
env PYTHONPATH=apps/core/src:packages/contracts/src:packages/testing/src \
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/phase1-integration/.venv/bin/ruff check \
  apps/core/src/tuntun_core/adapters/openai/transcribe.py \
  tests/contract/openai/test_transcribe_request.py \
  tests/contract/openai/conftest.py \
  tests/security/test_openai_local_non_retention.py
```

Result:

```text
All checks passed!
```

Mypy:

```bash
env PYTHONPATH=apps/core/src:packages/contracts/src:packages/testing/src \
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/phase1-integration/.venv/bin/mypy \
  apps/core/src/tuntun_core/adapters/openai
```

Result:

```text
Success: no issues found in 6 source files
```

Whitespace check:

```bash
git diff --check
```

Result: clean.

## Implementation Notes

- Added adapter-local `OPENAI_STT_SOURCE_FORMAT` and
  `require_openai_stt_source_format`.
- Added a deterministic PCM16 mono RIFF/WAVE builder for committed raw PCM.
- The commitment check remains over the raw PCM bytes supplied by the authorized
  request.
- The WAV payload is built before `ProviderGateway.send`, so bad format,
  alignment, and derived-payload oversize fail before the gateway claim/network
  path.
- Existing cloud-live behavior was not enabled or changed.

## Residual Risk

The full non-live suite was not rerun in this follow-up; prior Task 06 notes
recorded unrelated environment failures for the full suite. This fix was
verified with focused OpenAI contract/security/provider boundary tests plus
adapter package type checking.
