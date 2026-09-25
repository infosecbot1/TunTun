# Owner offline readiness Task 1 report

Status: DONE; source and tests frozen for independent spec/quality review. No commits.

## Scope and implementation

Read the Task 1 brief first and the controlling owner-offline-readiness design. Used the subagent-driven-development implementer contract, test-driven development, and verification-before-completion workflow. User restrictions override skill commit instructions.

Changed only:

- `apps/core/src/tuntun_core/offline/local_asr.py`
- `tests/unit/offline/test_local_asr_defensive.py`
- `tests/unit/offline/test_local_asr_readiness.py` (new)
- this report

`tests/unit/offline/test_local_asr.py` was inspected and verified but required no edits. No Git commands, dependency changes, network, real Vosk/model execution, capture, listener, database, Keychain, provider, robot, or VPN actions occurred. Existing dirty baseline and unrelated paths were not edited.

`LocalAsrRecognizer.inspect_readiness()` rejects a running event loop before activation, returns false without side effects for anything other than the exact Vosk decoder, acquires both governed leases before initialization, and returns true only after both initializations and every reverse-order lease close succeed. Primary failures remain primary, including cancellation; cleanup failure adds only a bounded generic note when a primary failure exists.

`VoskZipLocalAsrDecoder._initialized_recognizer()` now owns the shared archive selection, governed runtime loader, bounded retained-descriptor extraction, configured-rate native construction, and temporary cleanup. Both audio decoding and `verify_initialization()` enter this context. Initialization inspection calls no SetWords, AcceptWaveform, FinalResult, or recognize method. Decode retains optional SetWords and existing result processing; its local recognizer and bound-method references are released before context exit. The initializer drops its owned native references before temporary cleanup and preserves an existing primary exception if cleanup also fails.

The shared loader checks distribution metadata for exact `vosk==0.3.44` before import. Existing import fakes explicitly supply approved version metadata.

## RED evidence before production edits

Command (worktree root):

```text
.venv/bin/pytest tests/unit/offline/test_local_asr_readiness.py -q --tb=short
```

Initial run: 15 failed, 4 passed, 1 warning. Self-review found that the first version-test import fake raised an exception that the existing loader wrapped; that could produce a false positive. Replaced it with a recording successful import fake and added the existing audio-path native-reference-lifetime regression before touching production.

Authoritative RED: **20 failed, 1 warning** (exit 1). Fifteen failures were missing `inspect_readiness`; four version cases failed with `DID NOT RAISE`; the existing audio decoder failed the weak-reference assertion during temporary-directory cleanup. These were intended missing behaviors, not environment failures. Production edits followed this witnessed RED.

## GREEN and final verification

The first post-implementation three-module gate passed 115 tests. A cancellation/cleanup regression was added during self-review; no production change was needed. Initial static checks found only one test line-length issue and test quote/wrapping formatting. Ran Ruff format on the new readiness test file, then reran all final gates below.

```text
.venv/bin/pytest tests/unit/offline/test_local_asr.py tests/unit/offline/test_local_asr_defensive.py tests/unit/offline/test_local_asr_readiness.py -q --tb=short
116 passed, 1 warning in 0.38s

.venv/bin/ruff check apps/core/src/tuntun_core/offline/local_asr.py tests/unit/offline/test_local_asr.py tests/unit/offline/test_local_asr_defensive.py tests/unit/offline/test_local_asr_readiness.py
All checks passed!

.venv/bin/ruff format --check apps/core/src/tuntun_core/offline/local_asr.py tests/unit/offline/test_local_asr.py tests/unit/offline/test_local_asr_defensive.py tests/unit/offline/test_local_asr_readiness.py
4 files already formatted

.venv/bin/mypy --strict apps/core/src/tuntun_core/offline/local_asr.py
Success: no issues found in 1 source file
```

All final commands exited 0. The sole pytest warning is the inherited `LangChainPendingDeprecationWarning` from `langgraph/checkpoint/base/__init__.py:17`, concerning the future `allowed_objects` default. Mypy also emitted its existing unused-configuration note for `LocalAuthentication`, `Quartz`, and `Security`. No new warning was observed.

## Coverage and self-review

New tests use the real Vosk ZIP decoder and synthetic private ZIP files, mocking only the native runtime loader for initializer behavior. They cover exact-decoder rejection (including subclass), direct-event-loop rejection, ordered acquire-both-before-initialize behavior, both configured-rate constructor pairs, forbidden recognition/audio methods, either acquisition failure, either model's Model/Kaldi failure, reverse lease closes despite every close failing, temporary cleanup failure with and without a primary failure, primary preservation with lease cleanup failures, cancellation, and owned-reference release before cleanup for inspection and actual decode. Separate loader tests reject wrong/missing metadata before any import; existing loader API/quiet-log tests retain their assertions with approved metadata.

Existing recognition, grammar/confidence, archive-bound, retained-descriptor, audio-zeroization, and close/error tests all remain green. Cleanup notes do not interpolate model content or paths. No expanded readiness/publication/lifecycle claims are made by this bounded Task 1 implementation.

Limit: tests prove release of adapter-owned Python references and cleanup ordering; they do not promise forced release of external/traceback-retained references or arbitrary native state. No real native runtime or device was exercised. No known Task 1 correctness concern remains; independent review is still required.

## Frozen SHA-256

```text
ed30c2e36b05e8fa94b99f8dc77859cefe1c0d8126570b1b52fe340d8fd8e4b4  apps/core/src/tuntun_core/offline/local_asr.py
e594a3fd4b8142a3674b8ba2681a79527a73ba541161f16e6cf6169883c4d13a  tests/unit/offline/test_local_asr.py
fd1d2b33f14918bc1782c418f5b36c0b44507cbe67c79a121d8a4b68aa372875  tests/unit/offline/test_local_asr_defensive.py
4a5e7a43da6d2d88edfb967b35ee9c7df95fc55304629c9aac945ad0b2daea1d  tests/unit/offline/test_local_asr_readiness.py
```
