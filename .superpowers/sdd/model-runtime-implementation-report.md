# Model Runtime Implementation Report

Status: DONE_WITH_CONCERNS

## Scope

Implemented the bounded model-runtime follow-up slice in the reviewed Edge audio/runtime paths:

- `apps/edge/src/tuntun_edge/audio/model_adapters.py`
- `apps/edge/src/tuntun_edge/audio/wakeword.py`
- `apps/edge/src/tuntun_edge/audio/vad.py`
- `apps/edge/src/tuntun_edge/audio/session.py`
- `tests/unit/edge/test_model_adapters.py`
- `tests/unit/edge/test_audio_detectors.py`
- `tests/unit/edge/test_wake_session_coordinator.py`
- `tests/unit/edge/test_wake_runtime_composition.py`

No model assets, native dependencies, network downloads, hardware, LAN/cloud, or Keychain access were added or used. The schemas remain a synthetic signed topology contract only; this does not claim real model compatibility, wake/VAD quality, thresholds, latency, CPU, thermal, memory, or Reachy runtime acceptance.

## Implementation Notes

- Added a sealed reset path through `VerifiedLocalInferenceCapability`, local wake/stop/VAD adapters, `WakeDetector`, `StopDetector`, `VoiceActivityDetector`, and `WakeVadSessionCoordinator`.
- Production and test seams now reject governed stateful inference handles without a callable `reset`.
- openWakeWord profile binding now requires signed v1 topology fields for 480-sample raw context, fixed 1,760-sample melspec input, 8-frame mel increment, rolling 76x32 mel window initialized with ones, embedding input `(1,76,32,1)`, and classifier feature history `(1,16,96)`.
- Corrected the openWakeWord PCM path to preserve signed `int16 -> float32` amplitudes without `/32768` normalization and without `numpy.abs`.
- openWakeWord stage state is transactional: transient/candidate arrays are wiped on stage failure/control-flow, committed only after classifier probability validation, and evicted old mel/feature entries are explicitly wiped.
- Classifier history now strips the embedding batch dimension explicitly with `embedding[0, :]`, validates `(96,)`, and tests reject fake broadcasting from `(1,96)`.
- Silero state/context are instance-local, resettable, fail-closed on bad next-state shape, and now wipe transient audio/probability arrays on success/failure/control-flow.
- `WakeVadSessionCoordinator` now resets detectors on privacy/cancel/finish/limits/faults/control-flow cleanup; idle privacy still resets all detectors.
- Coordinator reset cleanup now attempts every detector even if one reset raises control-flow, and any reset failure poisons the coordinator so future frame processing/turn admission fails closed.
- Stale wake-runtime-composition VAD sequences were updated with a VAD-window-count helper so post-wake payload boundaries are explicit under the 1,024-byte Silero window.
- The governed ONNX runtime inventory digest preimage was updated; the old 6c27 schema/profile fails binding.
- Adapter construction performs the full signed-artifact hash verification, while per-frame inference/reset now use sealed owner/mode/inode/size/mtime/ctime metadata drift checks to avoid hashing all ONNX files every 80 ms / 32 ms frame.
- ONNX Runtime sessions now set deterministic bounded options when supported by pinned ORT: `intra_op_num_threads=1`, `inter_op_num_threads=1`, and sequential execution mode.

## RED Evidence

Initial follow-up RED coverage:

```text
UV_CACHE_DIR=/private/tmp/tuntun-uv-cache PYTHONPATH=apps/edge/src:packages/contracts/src uv run --frozen pytest tests/unit/edge/test_audio_detectors.py::test_wake_detector_reset_clears_consecutive_count_and_backend_state tests/unit/edge/test_audio_detectors.py::test_vad_reset_clears_debounce_hangover_and_backend_state -q
Result: exit 1
- AttributeError: 'WakeDetector' object has no attribute 'reset'
- AttributeError: 'VoiceActivityDetector' object has no attribute 'reset'
```

```text
UV_CACHE_DIR=/private/tmp/tuntun-uv-cache PYTHONPATH=apps/edge/src:packages/contracts/src uv run --frozen pytest tests/unit/edge/test_wake_session_coordinator.py::test_idle_privacy_resets_all_detectors_without_active_turn -q
Result: exit 1
- expected wake.resets == 1, observed 0
```

```text
UV_CACHE_DIR=/private/tmp/tuntun-uv-cache PYTHONPATH=apps/edge/src:packages/contracts/src uv run --frozen pytest tests/unit/edge/test_model_adapters.py::test_local_adapters_reset_wipes_openwakeword_and_silero_runtime_state tests/unit/edge/test_model_adapters.py::test_openwakeword_failure_resets_transactional_state_and_retry_starts_clean -q
Result: exit 1
- LocalInferenceBindingError from the old runtime inventory/profile allowlist
```

Controller correction RED for signed PCM:

```text
UV_CACHE_DIR=/private/tmp/tuntun-uv-cache PYTHONPATH=apps/edge/src:packages/contracts/src uv run --frozen pytest tests/unit/edge/test_model_adapters.py::test_openwakeword_melspec_input_preserves_signed_pcm_amplitudes -q
Result: exit 1
- LocalInferenceRuntimeUnavailable while the WIP still used numpy.abs/magnitude semantics
```

Silero/coordinator lifecycle RED:

```text
UV_CACHE_DIR=/private/tmp/tuntun-uv-cache PYTHONPATH=apps/edge/src:packages/contracts/src uv run --frozen pytest tests/unit/edge/test_model_adapters.py::test_silero_control_flow_resets_state_context_and_wipes_transient_input tests/unit/edge/test_model_adapters.py::test_local_adapters_reset_wipes_openwakeword_and_silero_runtime_state tests/unit/edge/test_model_adapters.py::test_openwakeword_failure_after_committed_state_resets_old_and_candidate_state tests/unit/edge/test_wake_session_coordinator.py::test_idle_privacy_attempts_all_resets_before_propagating_control_flow tests/unit/edge/test_wake_session_coordinator.py::test_reset_failure_during_fault_cleanup_poisons_coordinator -q
Result: exit 1
- Silero control-flow left first recurrent state unwiped
- Silero success left transient audio input unwiped
- coordinator privacy reset stopped after wake reset raised CancelledError, leaving stop/vad unreset
```

Classifier batch-strip RED:

```text
UV_CACHE_DIR=/private/tmp/tuntun-uv-cache PYTHONPATH=apps/edge/src:packages/contracts/src uv run --frozen pytest tests/unit/edge/test_model_adapters.py::test_public_loader_accepts_openwakeword_pipeline_and_silero_stateful_profiles -q
Result: exit 1
- tightened fake rejected assigning (1,96) embedding into classifier history; production raised LocalInferenceRuntimeUnavailable
```

Performance/security RED:

```text
UV_CACHE_DIR=/private/tmp/tuntun-uv-cache PYTHONPATH=apps/edge/src:packages/contracts/src uv run --frozen pytest tests/unit/edge/test_model_adapters.py::test_public_loader_accepts_openwakeword_pipeline_and_silero_stateful_profiles tests/unit/edge/test_model_adapters.py::test_local_adapter_per_frame_checks_metadata_without_rehashing_artifacts -q
Result: exit 1
- fake ONNX runtime rejected unbounded SessionOptions because intra/inter op threads and sequential execution mode were not set
- per-frame wake inference called _hash_exact_fd through capability.activated, proving it rehashed signed artifacts on every inference frame
```

## GREEN / Verification Evidence

Focused/adjacent pytest after final changes:

```text
UV_CACHE_DIR=/private/tmp/tuntun-uv-cache PYTHONPATH=apps/edge/src:packages/contracts/src uv run --frozen pytest tests/unit/edge/test_model_adapters.py tests/unit/edge/test_audio_detectors.py tests/unit/edge/test_wake_session_coordinator.py tests/unit/edge/test_wake_runtime_composition.py tests/unit/edge/test_edge_dependency_lock.py -q
Result: exit 0, 209 passed, 2 warnings
Warnings:
- LangChainPendingDeprecationWarning from langgraph checkpoint serializer import
- DeprecationWarning: audioop is deprecated and slated for removal in Python 3.13
```

Format:

```text
UV_CACHE_DIR=/private/tmp/tuntun-uv-cache uv run --frozen ruff format apps/edge/src/tuntun_edge/audio/model_adapters.py apps/edge/src/tuntun_edge/audio/vad.py apps/edge/src/tuntun_edge/audio/session.py apps/edge/src/tuntun_edge/audio/wakeword.py tests/unit/edge/test_model_adapters.py tests/unit/edge/test_audio_detectors.py tests/unit/edge/test_wake_session_coordinator.py tests/unit/edge/test_wake_runtime_composition.py
Result: exit 0, final run left files formatted
```

Ruff:

```text
UV_CACHE_DIR=/private/tmp/tuntun-uv-cache uv run --frozen ruff check apps/edge/src/tuntun_edge/audio/model_adapters.py apps/edge/src/tuntun_edge/audio/vad.py apps/edge/src/tuntun_edge/audio/session.py apps/edge/src/tuntun_edge/audio/wakeword.py tests/unit/edge/test_model_adapters.py tests/unit/edge/test_audio_detectors.py tests/unit/edge/test_wake_session_coordinator.py tests/unit/edge/test_wake_runtime_composition.py
Result: exit 0, All checks passed!
```

Strict mypy:

```text
UV_CACHE_DIR=/private/tmp/tuntun-uv-cache PYTHONPATH=apps/edge/src:packages/contracts/src uv run --frozen mypy --strict apps/edge/src/tuntun_edge/audio/model_adapters.py apps/edge/src/tuntun_edge/audio/vad.py apps/edge/src/tuntun_edge/audio/session.py apps/edge/src/tuntun_edge/audio/wakeword.py tests/unit/edge/test_model_adapters.py tests/unit/edge/test_audio_detectors.py tests/unit/edge/test_wake_session_coordinator.py tests/unit/edge/test_wake_runtime_composition.py
Result: exit 0, Success: no issues found in 8 source files
Note: pyproject.toml reports unused overrides for LocalAuthentication/Quartz/Security.
```

py_compile:

```text
UV_CACHE_DIR=/private/tmp/tuntun-uv-cache PYTHONPATH=apps/edge/src:packages/contracts/src uv run --frozen python -m py_compile apps/edge/src/tuntun_edge/audio/model_adapters.py apps/edge/src/tuntun_edge/audio/vad.py apps/edge/src/tuntun_edge/audio/session.py apps/edge/src/tuntun_edge/audio/wakeword.py
Result: exit 0
```

Diff whitespace:

```text
git diff --check
Result: exit 0
```

## Concerns

- Verification commands consistently emitted `pyenv: cannot rehash: /Users/smishra9/.pyenv/shims isn't writable` before command output. It did not change exit status.
- Final pytest has two pre-existing/environmental warnings noted above.
- The shared worktree still contains unrelated dirty POC/core Reachy files owned by other work; they were not modified by this slice and must not be staged with this commit.
- This remains synthetic topology qualification only; no real model assets or production quality claims are made.
- Wake and stop still instantiate separate signed openWakeWord melspec+embedding pipelines. Stop detection only runs post-wake while VAD is active, but this duplicates preprocessing during active turns. Without hardware/native-model benchmarking or a separately signed shared-preprocessor artifact contract, this remains a physical CPU budget blocker rather than a runtime-readiness claim.
