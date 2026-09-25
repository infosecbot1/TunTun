# Wake Handoff Contract/Parser Report

Worktree: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`

## Scope

Finished the uncommitted Edge-to-Core wake-handoff contract/parser slice. The final implementation:

- Encodes a 4-byte big-endian length prefix followed by canonical JSON for post-wake-only PCM16 mono 16 kHz canonical WAV.
- Binds frames to canonical UUID `turn_id` and nonnegative JSON-safe `handoff_generation`.
- Requires Core callers to supply the expected generation and rejects stale/future frames.
- Retains accepted wake handoff generation on the Core `CapturedTurn` result.
- Fails closed for malformed, duplicate-key, noncanonical, oversized, truncated, wrong-format, and extra-data inputs.
- Uses content-free public contract/Core/Edge errors with private causes suppressed at the public boundary.
- Keeps the contract independent from Core/Edge imports and the Core receiver independent from adapters/Edge concrete code.

One narrowly scoped adjacent edit was required outside the brief's initial six-file list: `apps/core/src/tuntun_core/services/poc/ports.py`, because the existing Core-domain `CapturedTurn` result had no place to retain `handoff_generation`.

## TDD Evidence

### Initial environment miss

Command:

```console
pytest tests/contract/test_poc_wake_handoff_contract.py tests/unit/poc/test_wake_handoff_receiver.py tests/integration/test_wake_handoff_contract.py -q
```

Output:

```console
pyenv: cannot rehash: /Users/smishra9/.pyenv/shims isn't writable
ImportError while loading conftest '/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/conftest.py'.
tests/conftest.py:14: in <module>
    from tuntun_contracts.audit import AuditDraft, AuditReceipt
E   ModuleNotFoundError: No module named 'tuntun_contracts'
```

The configured repo runner is `uv run`; because the sandbox cannot write `/Users/smishra9/.cache/uv`, subsequent commands used `UV_CACHE_DIR=/private/tmp/tuntun-wake-handoff-uv-cache` and `--offline`.

### RED

New tests were added for:

- accepting generation `0` and `JCS_MAX_SAFE_INTEGER`;
- retaining the accepted generation on the Core `CapturedTurn`;
- proving the Edge stdio payload decodes into a Core result that still exposes the generation.

Command:

```console
UV_CACHE_DIR=/private/tmp/tuntun-wake-handoff-uv-cache uv run --offline pytest tests/contract/test_poc_wake_handoff_contract.py tests/unit/poc/test_wake_handoff_receiver.py tests/integration/test_wake_handoff_contract.py -q
```

Output:

```console
pyenv: cannot rehash: /Users/smishra9/.pyenv/shims isn't writable
.FF............F........F                                                [100%]
=================================== FAILURES ===================================
_____ test_wake_handoff_frame_accepts_nonnegative_json_safe_generation[0] ______
E           tuntun_contracts.poc.wake_handoff.WakeHandoffContractError: wake-handoff-contract-rejected
_ test_wake_handoff_frame_accepts_nonnegative_json_safe_generation[9007199254740991] _
E           tuntun_contracts.poc.wake_handoff.WakeHandoffContractError: wake-handoff-contract-rejected
___ test_core_receiver_admits_valid_wake_handoff_as_single_use_captured_turn ___
E       AttributeError: 'CapturedTurn' object has no attribute 'handoff_generation'
________ test_edge_stdio_handoff_payload_decodes_to_core_captured_turn _________
E       AttributeError: 'CapturedTurn' object has no attribute 'handoff_generation'
=========================== short test summary info ============================
FAILED tests/contract/test_poc_wake_handoff_contract.py::test_wake_handoff_frame_accepts_nonnegative_json_safe_generation[0]
FAILED tests/contract/test_poc_wake_handoff_contract.py::test_wake_handoff_frame_accepts_nonnegative_json_safe_generation[9007199254740991]
FAILED tests/unit/poc/test_wake_handoff_receiver.py::test_core_receiver_admits_valid_wake_handoff_as_single_use_captured_turn
FAILED tests/integration/test_wake_handoff_contract.py::test_edge_stdio_handoff_payload_decodes_to_core_captured_turn
4 failed, 21 passed, 1 warning in 1.52s
```

### GREEN iteration

After widening generation bounds and retaining `handoff_generation`, the first rerun found one obsolete negative test that still treated generation `0` as invalid. That test was corrected to use `-1`.

Command:

```console
UV_CACHE_DIR=/private/tmp/tuntun-wake-handoff-uv-cache uv run --offline pytest tests/contract/test_poc_wake_handoff_contract.py tests/unit/poc/test_wake_handoff_receiver.py tests/integration/test_wake_handoff_contract.py -q
```

Output:

```console
pyenv: cannot rehash: /Users/smishra9/.pyenv/shims isn't writable
.........F...............                                                [100%]
=================================== FAILURES ===================================
_ test_wake_handoff_payload_rejects_uuid_generation_base64_wav_and_prewake_claims[{"capture_scope":"post_wake_only","handoff_generation":0,"turn_id":"12345678-1234-5678-1234-567812345678","version":1,"wav_b64":"UklGRigAAABXQVZFZm10IBAAAAABAAEAgD4AAAB9AAACABAAZGF0YQQAAAABAAIA"}] _
E       Failed: DID NOT RAISE <class 'tuntun_contracts.poc.wake_handoff.WakeHandoffContractError'>
=========================== short test summary info ============================
FAILED tests/contract/test_poc_wake_handoff_contract.py::test_wake_handoff_payload_rejects_uuid_generation_base64_wav_and_prewake_claims[{"capture_scope":"post_wake_only","handoff_generation":0,"turn_id":"12345678-1234-5678-1234-567812345678","version":1,"wav_b64":"UklGRigAAABXQVZFZm10IBAAAAABAAEAgD4AAAB9AAACABAAZGF0YQQAAAABAAIA"}]
1 failed, 24 passed, 1 warning in 1.57s
```

Final focused GREEN command:

```console
UV_CACHE_DIR=/private/tmp/tuntun-wake-handoff-uv-cache uv run --offline pytest tests/contract/test_poc_wake_handoff_contract.py tests/unit/poc/test_wake_handoff_receiver.py tests/integration/test_wake_handoff_contract.py -q
```

Output:

```console
pyenv: cannot rehash: /Users/smishra9/.pyenv/shims isn't writable
.........................                                                [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17: LangChainPendingDeprecationWarning: The default value of `allowed_objects` will change in a future version. Pass an explicit value (e.g., allowed_objects='messages' or allowed_objects='core') to suppress this warning.
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
25 passed, 1 warning in 1.31s
```

## Verification

Adjacent wake/bootstrap/Core-domain tests:

Command:

```console
UV_CACHE_DIR=/private/tmp/tuntun-wake-handoff-uv-cache uv run --offline pytest tests/contract/test_poc_wake_handoff_contract.py tests/unit/poc/test_wake_handoff_receiver.py tests/integration/test_wake_handoff_contract.py tests/unit/edge/test_wake_runtime_composition.py tests/unit/edge/test_wake_session_coordinator.py tests/unit/poc/test_core_poc_ports.py tests/unit/poc/test_core_poc_dependency_direction.py -q
```

Output:

```console
pyenv: cannot rehash: /Users/smishra9/.pyenv/shims isn't writable
........................................................................ [ 74%]
.........................                                                [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17: LangChainPendingDeprecationWarning: The default value of `allowed_objects` will change in a future version. Pass an explicit value (e.g., allowed_objects='messages' or allowed_objects='core') to suppress this warning.
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

tests/unit/edge/test_wake_runtime_composition.py::test_production_factory_builds_runtime_from_trusted_installed_state
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/edge/src/tuntun_edge/audio/converter.py:4: DeprecationWarning: 'audioop' is deprecated and slated for removal in Python 3.13
    import audioop

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
97 passed, 2 warnings in 2.37s
```

Ruff format:

Command:

```console
UV_CACHE_DIR=/private/tmp/tuntun-wake-handoff-uv-cache uv run --offline ruff format packages/contracts/src/tuntun_contracts/poc/wake_handoff.py apps/core/src/tuntun_core/services/poc/wake_handoff.py apps/core/src/tuntun_core/services/poc/ports.py apps/edge/src/tuntun_edge/bootstrap/wake.py tests/contract/test_poc_wake_handoff_contract.py tests/unit/poc/test_wake_handoff_receiver.py tests/integration/test_wake_handoff_contract.py
```

Output:

```console
pyenv: cannot rehash: /Users/smishra9/.pyenv/shims isn't writable
2 files reformatted, 5 files left unchanged
```

Ruff check:

Command:

```console
UV_CACHE_DIR=/private/tmp/tuntun-wake-handoff-uv-cache uv run --offline ruff check packages/contracts/src/tuntun_contracts/poc/wake_handoff.py apps/core/src/tuntun_core/services/poc/wake_handoff.py apps/core/src/tuntun_core/services/poc/ports.py apps/edge/src/tuntun_edge/bootstrap/wake.py tests/contract/test_poc_wake_handoff_contract.py tests/unit/poc/test_wake_handoff_receiver.py tests/integration/test_wake_handoff_contract.py
```

Output:

```console
pyenv: cannot rehash: /Users/smishra9/.pyenv/shims isn't writable
All checks passed!
```

Strict mypy:

Command:

```console
UV_CACHE_DIR=/private/tmp/tuntun-wake-handoff-uv-cache uv run --offline mypy packages/contracts/src/tuntun_contracts/poc/wake_handoff.py apps/core/src/tuntun_core/services/poc/wake_handoff.py apps/core/src/tuntun_core/services/poc/ports.py apps/edge/src/tuntun_edge/bootstrap/wake.py tests/contract/test_poc_wake_handoff_contract.py tests/unit/poc/test_wake_handoff_receiver.py tests/integration/test_wake_handoff_contract.py
```

Output:

```console
pyenv: cannot rehash: /Users/smishra9/.pyenv/shims isn't writable
pyproject.toml: note: unused section(s): module = ['LocalAuthentication', 'Quartz', 'Security']
Success: no issues found in 7 source files
```

Whitespace:

Command:

```console
git diff --check
```

Output:

```console
pyenv: cannot rehash: /Users/smishra9/.pyenv/shims isn't writable
```

## Notes

- `pyenv: cannot rehash: /Users/smishra9/.pyenv/shims isn't writable` is shell startup noise in this sandbox and appeared on every command.
- Existing unrelated dirty files remain outside this slice: phase1 hardware harness/source/script/test files. They were not staged.
- No network, cloud, Keychain, LAN, or physical Reachy access was used.

## Review Follow-up: EOF Check and WAV Error Causes

The follow-up review identified two issues:

- `read_captured_wake_handoff` returned after reading only the declared frame and did not prove EOF/no-extra bytes.
- Public WAV helpers raised `ValueError` with private `wave`/IO exceptions preserved as causes.

The report file was removed from Git tracking with `git rm --cached -- .superpowers/sdd/wake-handoff-report.md`; this local ignored copy was kept and appended.

### RED

Command:

```console
UV_CACHE_DIR=/private/tmp/tuntun-wake-handoff-uv-cache uv run --offline pytest tests/contract/test_poc_wake_handoff_contract.py tests/unit/poc/test_wake_handoff_receiver.py -q
```

Output:

```console
pyenv: cannot rehash: /Users/smishra9/.pyenv/shims isn't writable
..............FFF......FFFFFFF.                                          [100%]
=================================== FAILURES ===================================
_________ test_public_wav_helpers_suppress_private_wave_causes[encode] _________
E       AssertionError: assert Error('private-wave-detail') is None
E        +  where Error('private-wave-detail') = ValueError('invalid post-wake wav').__cause__
_________ test_public_wav_helpers_suppress_private_wave_causes[decode] _________
E       AssertionError: assert Error('private-wave-detail') is None
E        +  where Error('private-wave-detail') = ValueError('invalid post-wake wav').__cause__
________ test_public_wav_helpers_suppress_private_wave_causes[validate] ________
E       AssertionError: assert Error('private-wave-detail') is None
E        +  where Error('private-wave-detail') = ValueError('invalid post-wake wav').__cause__
___ test_core_receiver_reads_exact_length_prefixed_payload_and_requires_eof ____
E       TypeError: read_captured_wake_handoff() takes 1 positional argument but 2 positional arguments (and 2 keyword-only arguments) were given
_______________ test_core_receiver_rejects_trailing_stream_bytes _______________
E           TypeError: read_captured_wake_handoff() takes 1 positional argument but 2 positional arguments (and 2 keyword-only arguments) were given
________________ test_core_receiver_times_out_during_eof_check _________________
E           TypeError: read_captured_wake_handoff() takes 1 positional argument but 2 positional arguments (and 2 keyword-only arguments) were given
___________ test_core_receiver_suppresses_private_eof_failure_causes ___________
E           TypeError: read_captured_wake_handoff() takes 1 positional argument but 2 positional arguments (and 2 keyword-only arguments) were given
_________ test_core_receiver_propagates_cancellation_during_eof_check __________
E       TypeError: read_captured_wake_handoff() takes 1 positional argument but 2 positional arguments (and 2 keyword-only arguments) were given
__ test_core_receiver_propagates_cancellation_without_wrapping_private_errors __
E       TypeError: read_captured_wake_handoff() takes 1 positional argument but 2 positional arguments (and 2 keyword-only arguments) were given
_________ test_core_receiver_suppresses_private_reader_failure_causes __________
E           TypeError: read_captured_wake_handoff() takes 1 positional argument but 2 positional arguments (and 2 keyword-only arguments) were given
=========================== short test summary info ============================
FAILED tests/contract/test_poc_wake_handoff_contract.py::test_public_wav_helpers_suppress_private_wave_causes[encode]
FAILED tests/contract/test_poc_wake_handoff_contract.py::test_public_wav_helpers_suppress_private_wave_causes[decode]
FAILED tests/contract/test_poc_wake_handoff_contract.py::test_public_wav_helpers_suppress_private_wave_causes[validate]
FAILED tests/unit/poc/test_wake_handoff_receiver.py::test_core_receiver_reads_exact_length_prefixed_payload_and_requires_eof
FAILED tests/unit/poc/test_wake_handoff_receiver.py::test_core_receiver_rejects_trailing_stream_bytes
FAILED tests/unit/poc/test_wake_handoff_receiver.py::test_core_receiver_times_out_during_eof_check
FAILED tests/unit/poc/test_wake_handoff_receiver.py::test_core_receiver_suppresses_private_eof_failure_causes
FAILED tests/unit/poc/test_wake_handoff_receiver.py::test_core_receiver_propagates_cancellation_during_eof_check
FAILED tests/unit/poc/test_wake_handoff_receiver.py::test_core_receiver_propagates_cancellation_without_wrapping_private_errors
FAILED tests/unit/poc/test_wake_handoff_receiver.py::test_core_receiver_suppresses_private_reader_failure_causes
10 failed, 21 passed, 1 warning in 4.70s
```

### GREEN

Command:

```console
UV_CACHE_DIR=/private/tmp/tuntun-wake-handoff-uv-cache uv run --offline pytest tests/contract/test_poc_wake_handoff_contract.py tests/unit/poc/test_wake_handoff_receiver.py -q
```

Output:

```console
pyenv: cannot rehash: /Users/smishra9/.pyenv/shims isn't writable
...............................                                          [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17: LangChainPendingDeprecationWarning: The default value of `allowed_objects` will change in a future version. Pass an explicit value (e.g., allowed_objects='messages' or allowed_objects='core') to suppress this warning.
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
31 passed, 1 warning in 0.79s
```

### Follow-up Verification

Ruff format:

```console
UV_CACHE_DIR=/private/tmp/tuntun-wake-handoff-uv-cache uv run --offline ruff format packages/contracts/src/tuntun_contracts/poc/wake_handoff.py apps/core/src/tuntun_core/services/poc/wake_handoff.py apps/edge/src/tuntun_edge/bootstrap/wake.py tests/contract/test_poc_wake_handoff_contract.py tests/unit/poc/test_wake_handoff_receiver.py tests/integration/test_wake_handoff_contract.py apps/core/src/tuntun_core/services/poc/ports.py
pyenv: cannot rehash: /Users/smishra9/.pyenv/shims isn't writable
7 files left unchanged
```

Ruff check:

```console
UV_CACHE_DIR=/private/tmp/tuntun-wake-handoff-uv-cache uv run --offline ruff check packages/contracts/src/tuntun_contracts/poc/wake_handoff.py apps/core/src/tuntun_core/services/poc/wake_handoff.py apps/edge/src/tuntun_edge/bootstrap/wake.py tests/contract/test_poc_wake_handoff_contract.py tests/unit/poc/test_wake_handoff_receiver.py tests/integration/test_wake_handoff_contract.py apps/core/src/tuntun_core/services/poc/ports.py
pyenv: cannot rehash: /Users/smishra9/.pyenv/shims isn't writable
All checks passed!
```

Strict mypy:

```console
UV_CACHE_DIR=/private/tmp/tuntun-wake-handoff-uv-cache uv run --offline mypy packages/contracts/src/tuntun_contracts/poc/wake_handoff.py apps/core/src/tuntun_core/services/poc/wake_handoff.py apps/edge/src/tuntun_edge/bootstrap/wake.py tests/contract/test_poc_wake_handoff_contract.py tests/unit/poc/test_wake_handoff_receiver.py tests/integration/test_wake_handoff_contract.py apps/core/src/tuntun_core/services/poc/ports.py
pyenv: cannot rehash: /Users/smishra9/.pyenv/shims isn't writable
pyproject.toml: note: unused section(s): module = ['LocalAuthentication', 'Quartz', 'Security']
Success: no issues found in 7 source files
```

py_compile:

```console
UV_CACHE_DIR=/private/tmp/tuntun-wake-handoff-uv-cache uv run --offline python -m py_compile packages/contracts/src/tuntun_contracts/poc/wake_handoff.py apps/core/src/tuntun_core/services/poc/wake_handoff.py apps/edge/src/tuntun_edge/bootstrap/wake.py tests/contract/test_poc_wake_handoff_contract.py tests/unit/poc/test_wake_handoff_receiver.py tests/integration/test_wake_handoff_contract.py apps/core/src/tuntun_core/services/poc/ports.py
pyenv: cannot rehash: /Users/smishra9/.pyenv/shims isn't writable
```

diff check:

```console
git diff --check
pyenv: cannot rehash: /Users/smishra9/.pyenv/shims isn't writable
```

Adjacent wake/Core tests:

```console
UV_CACHE_DIR=/private/tmp/tuntun-wake-handoff-uv-cache uv run --offline pytest tests/contract/test_poc_wake_handoff_contract.py tests/unit/poc/test_wake_handoff_receiver.py tests/integration/test_wake_handoff_contract.py tests/unit/edge/test_wake_runtime_composition.py tests/unit/edge/test_wake_session_coordinator.py tests/unit/poc/test_core_poc_ports.py tests/unit/poc/test_core_poc_dependency_direction.py -q
pyenv: cannot rehash: /Users/smishra9/.pyenv/shims isn't writable
................................FF...................................... [ 66%]
.....................................                                    [100%]
=================================== FAILURES ===================================
__ test_wake_runtime_reblocks_capture_and_hands_off_only_post_wake_audio_once __
E           AssertionError: assert b'wwwwwwwwwww...ttttttttttttt' == b'wwwwwwwwwww...sssssssssssss'
_______ test_post_wake_handoff_carries_core_compatible_wav_turn_payload ________
E           AssertionError: assert b'wwwwwwwwwww...ttttttttttttt' == b'wwwwwwwwwww...sssssssssssss'
=========================== short test summary info ============================
FAILED tests/unit/edge/test_wake_runtime_composition.py::test_wake_runtime_reblocks_capture_and_hands_off_only_post_wake_audio_once
FAILED tests/unit/edge/test_wake_runtime_composition.py::test_post_wake_handoff_carries_core_compatible_wav_turn_payload
2 failed, 107 passed, 2 warnings in 3.50s
```

The adjacent failures occurred with unrelated dirty Edge audio/VAD/model-adapter work present in the shared worktree (`apps/edge/src/tuntun_edge/audio/vad.py`, `apps/edge/src/tuntun_edge/audio/model_adapters.py`, `apps/edge/src/tuntun_edge/audio/session.py`, and related tests). The wake handoff focused tests passed.
