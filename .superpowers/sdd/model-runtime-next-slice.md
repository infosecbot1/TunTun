# Model Runtime Next Slice Brief

## Recommendation

Implement one focused slice: **replace the generic single-input governed ONNX scorer with explicit signed ONNX runtime profiles for openWakeWord wake/stop and Silero VAD, including VAD stream framing for Silero's 512-sample stateful windows.**

This is the highest-value next slice because the current loader is security-governed but still semantically wrong for the actual model families. It signs, leases, and allowlists bytes correctly, but `_GovernedOnnxLocalRuntime` loads one `.onnx`, converts the incoming PCM frame directly to one float tensor, calls one input name, and expects one probability output. That can never truthfully represent:

- openWakeWord's melspectrogram -> embedding -> classifier pipeline with retained feature history.
- Silero VAD's ONNX inputs/outputs: audio plus recurrent state plus sample-rate input, with state returned and reused.

This slice can be implemented now with fake ONNX/numpy modules and synthetic byte assets. It must not download models, add model weights, access hardware/cloud/Keychain, or claim real wake/VAD quality.

## Current Evidence

- `apps/edge/src/tuntun_edge/audio/model_adapters.py:843` defines `_GovernedOnnxLocalRuntime` as one ONNX session with one `_input_name` and one `_output_name`.
- `apps/edge/src/tuntun_edge/audio/model_adapters.py:893` converts every frame directly from `int16` PCM to `float32` shape `(1, len(frame)//2)` and calls `session.run([output], {input: input_array})`.
- `apps/edge/src/tuntun_edge/audio/model_adapters.py:910` parses `calibration-report.json` with only `frame_bytes`, `input_name`, `output_name`, `method_name`, and `output_kind`.
- `apps/edge/src/tuntun_edge/audio/wakeword.py:12` to `:14` already matches openWakeWord's outer streaming cadence: 16 kHz, 1,280 samples, 80 ms.
- `apps/edge/src/tuntun_edge/audio/vad.py:8` to `:11` currently fixes VAD to 20 ms / 320 samples, while Silero's ONNX wrapper processes 512 samples at 16 kHz and prepends 64 context samples.
- `apps/edge/src/tuntun_edge/audio/session.py:193` to `:198` assumes `WAKE_FRAME_BYTES % VAD_FRAME_BYTES == 0` and slices one wake frame into equal VAD chunks. That assumption is incompatible with 1,280-sample wake frames and 512-sample Silero windows.
- `tests/unit/edge/test_edge_dependency_lock.py` intentionally keeps `numpy` and `onnxruntime` out of the default Edge install and lock. The runtime must continue using the commissioned onboard environment, not bundled native wheels.
- `docs/operations/reachy-ptt-a05.md` states the Reachy A0.5 bundle rejects extra `numpy` and `onnxruntime` wheels; native runtime availability is an accepted deployment inventory fact, not a package dependency in `apps/edge/pyproject.toml`.

Upstream facts checked without downloading assets:

- openWakeWord's README says models use 16 kHz 16-bit PCM, best with 80 ms multiples, and its architecture has three components: melspectrogram, shared embedding backbone, classifier.
- openWakeWord code is Apache-2.0, but included pretrained models are CC BY-NC-SA 4.0. Do not add those model assets or claim they are Apache-compatible.
- Silero VAD is MIT licensed, supports 8 kHz and 16 kHz, and its ONNX wrapper feeds `input`, `state`, and `sr`, receives output plus new state, and resets state shape `(2, batch, 128)`.

## Files For The Slice

Production files:

- Modify `apps/edge/src/tuntun_edge/audio/model_adapters.py`
  - Add signed calibration profile parsing for `tuntun.openwakeword-onnx-pipeline.v1` and `tuntun.silero-vad-onnx-stateful.v1`.
  - Replace direct one-session `_GovernedOnnxLocalRuntime` behavior with profile-specific runtime objects behind the same sealed `VerifiedLocalInferenceCapability`.
  - Keep public loader signatures unchanged.
- Modify `apps/edge/src/tuntun_edge/audio/vad.py`
  - Change VAD runtime frame constants from 20 ms / 320 samples to Silero's 512 samples at 16 kHz, or add clearly named Silero runtime-window constants and make `VoiceActivityDetector.process()` validate that exact window.
  - Preserve `VoiceActivityDetector.process(frame: bytes) -> VadResult` and content-free `VadDetectionError`.
- Modify `apps/edge/src/tuntun_edge/audio/session.py`
  - Replace the divisibility assumption with a private VAD frame assembler that buffers PCM across 80 ms wake frames and drains exact Silero VAD windows.
  - Wipe and clear the VAD remainder on finish, cancel, privacy, malformed frame, and detector fault.

Test files:

- Modify `tests/unit/edge/test_model_adapters.py`
  - Add fake ONNX sessions for openWakeWord's three-stage profile and Silero's stateful profile.
  - Update production local-inference install fixture to emit profile-specific calibration JSON instead of the current single `input_name`/`output_name` schema.
- Modify `tests/unit/edge/test_audio_detectors.py`
  - Update VAD frame-size tests to the new Silero runtime window.
  - Preserve strict type, score, governance, control-flow, and redaction tests.
- Modify `tests/unit/edge/test_wake_session_coordinator.py`
  - Add non-divisible wake-frame-to-VAD-window buffering tests.
  - Update expected VAD call counts.
- Run existing `tests/unit/edge/test_wake_runtime_composition.py` after the focused changes, but it should not need behavior changes if public ports stay stable.

Do not modify:

- `apps/edge/pyproject.toml` in this slice.
- `models/manifest.yaml` in this slice.
- Reachy commissioning, dispatcher, bundle, or hardware evidence code.
- Release packaging or public model registry entries.

## New Signed Calibration Contracts

The existing `calibration-report.json` remains the signed metadata anchor, but its schema must identify the model family. Keep canonical JSON, exact key validation, bounded size, no duplicate keys, and no unknown fields.

### openWakeWord wake/stop profile

Schema version: `tuntun.openwakeword-onnx-pipeline.v1`

Required shape:

```json
{
  "schema_version": "tuntun.openwakeword-onnx-pipeline.v1",
  "method_name": "infer_score",
  "sample_rate_hz": 16000,
  "pcm_frame_samples": 1280,
  "pcm_frame_bytes": 2560,
  "output_kind": "probability_float32",
  "melspectrogram_model": {
    "path": "melspectrogram.onnx",
    "input_name": "input",
    "output_index": 0,
    "mel_frames": 76,
    "mel_bins": 32
  },
  "embedding_model": {
    "path": "embedding_model.onnx",
    "input_name": "input_1",
    "output_index": 0,
    "embedding_dim": 96
  },
  "classifier_model": {
    "path": "model.onnx",
    "input_name": "input",
    "output_index": 0,
    "feature_frames": 16,
    "positive_output_index": 0
  },
  "initial_zero_prediction_frames": 5
}
```

Invariants:

- `purpose` must be `wake` or `stop`; `model_id` remains exactly `hello-tuntun-v1` or `stop-tuntun-v1`.
- Files listed in the signed production manifest for that model must include exactly one calibration report plus the three ONNX files named by the profile. No extra ONNX files for this profile.
- The runtime must call melspectrogram, embedding, then classifier in that order for each complete 1,280-sample PCM frame.
- It must keep profile-owned feature state per capability instance. Do not share mutable state between wake and stop in this slice.
- It may duplicate the melspectrogram/embedding artifacts under each signed model revision until a separately signed shared-artifact contract exists.
- It must output `float` in `[0.0, 1.0]` only. Non-finite, bool, int-only, wrong-shaped, multi-output, or private runtime exceptions become `LocalInferenceRuntimeUnavailable`.
- First `initial_zero_prediction_frames` predictions return `0.0` to mirror openWakeWord warmup behavior. This is not acceptance evidence and may be revisited only with real model qualification.

### Silero VAD profile

Schema version: `tuntun.silero-vad-onnx-stateful.v1`

Required shape:

```json
{
  "schema_version": "tuntun.silero-vad-onnx-stateful.v1",
  "method_name": "infer_voice_score",
  "sample_rate_hz": 16000,
  "pcm_window_samples": 512,
  "pcm_window_bytes": 1024,
  "context_samples": 64,
  "state_shape": [2, 1, 128],
  "output_kind": "probability_float32",
  "model": {
    "path": "model.onnx",
    "input_name": "input",
    "state_input_name": "state",
    "sample_rate_input_name": "sr",
    "output_name": "output",
    "state_output_name": "stateN"
  }
}
```

Invariants:

- `purpose` must be `vad`; `model_id` remains `vad-local-v1`.
- Files listed in the signed production manifest must include exactly one calibration report plus exactly one `model.onnx` for this profile.
- Runtime initializes state to zeros with shape `(2, 1, 128)` and context to zeros with 64 samples.
- Each inference call feeds one exact 512-sample PCM window plus prior 64-sample context, so ONNX input audio shape is equivalent to `(1, 576)` at 16 kHz.
- Runtime must pass `state` and scalar/int64 `sr=16000`, receive probability output and next state, validate next-state shape, then retain it.
- Returned public score remains integer micros `0..1_000_000`.
- A reset hook is desirable, but not required in this slice unless session lifecycle needs it. If added, keep it private or protocol-gated and call it when the coordinator clears active turn state.

## Session Framing Contract

`WakeVadSessionCoordinator` should continue accepting exact 80 ms wake frames and handing off those exact PCM wake frames. Only the VAD observation path changes.

Required behavior:

- Add a private `_vad_remainder: bytearray` slot.
- `_observe_vad_frame(frame)` appends the 80 ms frame to `_vad_remainder`, drains exact `VAD_FRAME_BYTES` windows, and calls `vad.process(window)` for each drained window.
- If a frame yields no complete VAD window, return `(False, False)`.
- Aggregate `vad_active` across all drained windows with the existing `result.is_voice or result.started` rule.
- If any drained window returns `ended=True`, return immediately with `(True, vad_active)` after wiping the consumed bytes and retaining no unprocessed active-turn audio beyond what is still needed for the next VAD window.
- Clear and wipe `_vad_remainder` in `_clear_active_turn()`, `_finish_turn()`, `_cancel_turn()`, and any detector-fault path.
- Do not change wake/stop detectors or handoff frame size.

This avoids the current `WAKE_FRAME_BYTES % VAD_FRAME_BYTES == 0` constraint and lets 1,280-sample wake frames feed 512-sample Silero windows without discarding audio.

## TDD Test Plan

Write the failing tests first.

1. `tests/unit/edge/test_model_adapters.py::test_public_loader_accepts_openwakeword_pipeline_and_silero_stateful_profiles`
   - Build the fixed local inference install with:
     - wake files: `melspectrogram.onnx`, `embedding_model.onnx`, `model.onnx`, `calibration-report.json`
     - stop files: same names under the stop model revision
     - vad files: `model.onnx`, `calibration-report.json`
   - Fake `onnxruntime.InferenceSession` should route by model bytes and record calls.
   - Fake `numpy` should support only the exact operations the profile needs.
   - Assert wake/stop calls go through melspectrogram -> embedding -> classifier, not raw PCM directly to classifier.
   - Assert VAD calls include `input`, `state`, and `sr`, and state from the first call is reused on the second call.

2. `tests/unit/edge/test_model_adapters.py::test_openwakeword_profile_rejects_single_raw_pcm_model_contract`
   - Use the old calibration schema or a profile with only one `model.onnx`.
   - Expected: `LocalInferenceBindingError("local-inference-binding-rejected")`.

3. `tests/unit/edge/test_model_adapters.py::test_silero_profile_rejects_missing_state_or_wrong_window_contract`
   - Parametrize mutations:
     - missing `state_input_name`
     - `pcm_window_samples` not 512
     - `context_samples` not 64
     - `state_shape` not `[2, 1, 128]`
     - output state has wrong shape
     - `sample_rate_hz` not 16000
   - Expected binding rejection for manifest/calibration defects and runtime-unavailable for bad runtime output.

4. `tests/unit/edge/test_wake_session_coordinator.py::test_vad_stream_buffers_non_divisible_wake_frames_into_silero_windows`
   - Use `VAD_FRAME_BYTES == 1024` and `WAKE_FRAME_BYTES == 2560`.
   - Start a turn, feed two wake frames, and assert the fake VAD sees 2 windows from the first 80 ms frame and 3 windows after the second frame because the 512-byte remainder is reused.
   - Assert no `wake-session-vad-frame-contract` failure.

5. `tests/unit/edge/test_wake_session_coordinator.py::test_vad_stream_remainder_is_wiped_on_cancel_finish_and_fault`
   - Cover stop cancel, privacy/cancel, VAD end, and detector exception.
   - Assert subsequent turns do not receive stale VAD bytes.

6. `tests/unit/edge/test_audio_detectors.py::test_vad_frame_contract_uses_silero_window`
   - Assert constants represent 16 kHz, 512 samples, 1,024 bytes, 32 ms.
   - Preserve strict type and wrong-length rejection.

7. Regression tests to keep:
   - `test_public_loader_rejects_fixture_constant_score_runtime_in_production`
   - generation revalidation and lease mutation tests
   - private error redaction tests
   - `test_edge_default_install_does_not_lock_uninstallable_native_wake_runtime`
   - wake runtime composition tests

Focused verification commands:

```bash
PYTHONPATH=apps/edge/src:packages/contracts/src pytest tests/unit/edge/test_model_adapters.py -q
PYTHONPATH=apps/edge/src:packages/contracts/src pytest tests/unit/edge/test_audio_detectors.py tests/unit/edge/test_wake_session_coordinator.py -q
PYTHONPATH=apps/edge/src:packages/contracts/src pytest tests/unit/edge/test_wake_runtime_composition.py tests/unit/edge/test_edge_dependency_lock.py -q
python3 -m py_compile apps/edge/src/tuntun_edge/audio/model_adapters.py apps/edge/src/tuntun_edge/audio/vad.py apps/edge/src/tuntun_edge/audio/session.py
git diff --check
```

## Implementation Notes

- Keep the public loader fixed-root only. Do not add caller-supplied roots, manifests, keys, sessions, backends, or paths.
- Keep production error messages content-free:
  - binding: `local-inference-binding-rejected`
  - runtime: `local-inference-runtime-unavailable`
  - VAD detector: `vad-inference-rejected`
  - wake runtime: `wake-runtime-rejected`
- Increase calibration JSON max bytes only as needed for explicit profile metadata, for example from 4 KiB to 8 KiB. Keep a hard bound.
- Update `_GOVERNED_ONNX_RUNTIME_INVENTORY_SHA256` because its current digest commits to the old one-schema runtime. Include both new schema names and the unchanged pinned dependency versions in the digest preimage.
- Do not import `openwakeword`, `torch`, `torchaudio`, or `silero_vad` in Edge runtime code. The profile uses ONNX Runtime and numpy only through the commissioned runtime environment.
- Do not add native dependencies to `apps/edge/pyproject.toml`; current tests deliberately reject that.
- Use fake modules in tests instead of real `numpy`/`onnxruntime`.
- Keep Python 3.11 syntax. The Edge package supports `>=3.11,<3.13`.

## Exclusions

This slice does not:

- Download or vendor openWakeWord, Silero, numpy, onnxruntime, or model weights.
- Add `hello-tuntun-v1`, `stop-tuntun-v1`, or `vad-local-v1` entries to `models/manifest.yaml`.
- Certify model quality, thresholds, false accept/reject rates, latency, CPU, thermal, or memory.
- Claim that the current Reachy host has an accepted runtime inventory for the real native ONNX stack.
- Implement shared openWakeWord feature caching across wake and stop.
- Implement model acquisition, conversion, training, notices, SBOM, or release packaging.
- Use openWakeWord bundled pretrained models. Their CC BY-NC-SA model license is not compatible with a simple Apache-2.0 preview claim.

## Licensing And Provenance Constraints

- openWakeWord code concepts are Apache-2.0, but included pretrained models are CC BY-NC-SA 4.0. Treat bundled/community pretrained openWakeWord models as out of scope unless owner explicitly accepts the model license and the public-release boundary is updated.
- A future real `hello-tuntun-v1` / `stop-tuntun-v1` must have its own immutable source, license, training/provenance statement, calibration record, and SHA-256 in the governed model registry and signed local inference manifest.
- Silero VAD is MIT, but the exact ONNX artifact still needs source URL, commit/release, license text, SHA-256, file size, runtime contract, calibration, and redistribution policy before installation.
- onnxruntime and numpy remain native runtime dependencies supplied by the commissioned Reachy environment and bound by runtime inventory. They are not bundled in the project wheel.

## Can This Be Implemented Now?

Yes, for the contract and runtime-shape slice. It can be implemented now using fake ONNX sessions and synthetic byte fixtures, with no real model assets and no network/hardware/cloud/Keychain access.

No, for any claim that wake/stop/VAD actually works on real audio. That remains blocked on accepted model artifacts, signed installation state, target runtime inventory, and physical or hardware-equivalent qualification evidence.
