# Production Local Wake Runtime Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** Replace the fail-closed-only local wake/VAD loader and production wake builder with a deployable, offline, trusted installed-state path.

**Architecture:** The public model loader discovers a fixed installed root, validates owner-only/no-follow ancestry, reads a canonical active config and signed model manifest, imports only pinned allowlisted local runtimes, loads model bytes through verified descriptors, and revalidates state generation before returning sealed capabilities. The wake builder accepts no caller dependencies; it reads trusted installed state, constructs Reachy media/safety from the existing production Reachy SDK binding, constructs wake/stop/VAD detectors from sealed capabilities, and binds local ack plus bounded stdio handoff.

**Tech Stack:** Python 3.11-compatible Edge package, Ed25519 signatures via `cryptography`, strict JSON/canonical byte validation, existing `WakeRuntime`, `WakeDetector`, `StopDetector`, `VoiceActivityDetector`, and `ReachyLocalSdkAdapter` ports.

## Global Constraints

- Work in branch `feat/production-local-wake-runtime-20260911` from `feat/live-cloud-production-composition`.
- Do not use or integrate rejected commit `a31b607`.
- No hardware, network, Keychain, or provider access.
- No production code before the focused test fails for the expected missing behavior.
- Public production APIs must not accept caller-supplied manifests, roots, trust keys, backends, media, handoff, ack, safety, or commissioned flags.
- Every rejection must be content-free and must not expose private paths, manifests, model bytes, transcripts, network identifiers, or runtime exception text.

---

### Task 1: Trusted installed local inference loader

**Files:**
- Modify: `apps/edge/src/tuntun_edge/audio/model_adapters.py`
- Modify: `tests/unit/edge/test_model_adapters.py`

**Interfaces:**
- Consumes: fixed `_FIXED_LOCAL_INFERENCE_ROOT`, owner-only active config at `state/active-local-inference.json`, signed manifest at `manifests/local-inference-manifest.json`, trust root at `trust/local-inference-ed25519.pub`, and model files under `models/<model_id>/<revision>/`.
- Produces: public `load_verified_local_inference_capability(model_id=..., purpose=...) -> VerifiedLocalInferenceCapability` and `load_verified_local_inference_capabilities() -> LocalInferenceCapabilities`.

- [x] **Step 1: Write RED tests.** Added valid signed-install loading plus malicious manifest/config, symlink, wrong runtime, generation drift, mutation, caller self-attestation, and redaction tests.
- [x] **Step 2: Run RED.** Confirmed focused suite failed because `load_verified_local_inference_capabilities` was absent.
- [x] **Step 3: Implement minimal loader.** Added fixed-root discovery, canonical JSON parsing, Ed25519 signature verification, no-follow owner/mode checks, descriptor-backed artifact reads, runtime allowlist, sealed capabilities, and generation revalidation.
- [x] **Step 4: Run GREEN.** `tests/unit/edge/test_model_adapters.py` passes in focused offline mode.

---

### Task 2: Production wake runtime construction

**Files:**
- Modify: `apps/edge/src/tuntun_edge/bootstrap/wake.py`
- Modify: `tests/unit/edge/test_wake_runtime_composition.py`

**Interfaces:**
- Consumes: `load_verified_local_inference_capabilities()`, active Reachy PTT deployment state, and production Reachy SDK/media composition.
- Produces: `build_production_wake_runtime() -> WakeRuntime` with no arbitrary dependency injection.

- [x] **Step 1: Write RED tests.** Added tests for trusted-state construction, caller-supplied dependency rejection, missing installed-state rejection, and private-error redaction.
- [x] **Step 2: Run RED.** Confirmed focused wake suite failed because the builder had no trusted loader seam.
- [x] **Step 3: Implement minimal builder.** Removed public dependency parameters, loaded sealed wake/stop/VAD capabilities, read active Reachy runtime state, composed production media/safety, local ack, and bounded stdio handoff.
- [x] **Step 4: Run GREEN.** `tests/unit/edge/test_wake_runtime_composition.py` passes in focused offline mode with local contract stubs due unavailable repo deps.

---

### Task 3: Verification, review, and commit

**Files:**
- Verify modified files only.

**Interfaces:**
- Consumes: Tasks 1–2.
- Produces: one clean commit.

- [x] **Step 1: Run focused tests and static checks.** Ran focused model tests, focused wake tests, `py_compile`, and `git diff --check`.
- [x] **Step 2: Self-review.** Checked no rejected commit content, no public dependency injection, no network/provider/hardware/Keychain access, signed bounded manifest/config, no-follow/owner/mode checks, generation revalidation, runtime allowlist, and content-free errors.
- [x] **Step 3: Commit.** Completed in the reviewable branch commit for this implementation slice.

---

### Review Repair Task 4: Wake-qualified deployment and SDK gate

**Files:**
- Modify: `apps/edge/src/tuntun_edge/bootstrap/wake.py`
- Modify: `apps/edge/src/tuntun_edge/adapters/reachy/local_sdk.py`
- Modify: `tests/unit/edge/test_wake_runtime_composition.py`
- Modify: `tests/unit/edge/test_reachy_local_sdk.py`

**Interfaces:**
- Consumes: active A0.5 deployment state and production Reachy SDK adapter qualification.
- Produces: production wake construction that accepts only `PttInputMode.REACHY_LOCAL`, calls an explicit wake/unsupervised SDK qualification, and rejects terminal-toggle fallback before media capture.

- [x] **Step 1: Write RED tests.** Added wake builder tests for explicit wake qualification and terminal-toggle rejection before SDK fallback.
- [x] **Step 2: Run focused RED tests.** Confirmed wake qualification was not called and terminal-toggle still reached SDK construction.
- [x] **Step 3: Implement minimal wake qualification path.** Required `PttInputMode.REACHY_LOCAL`, added `qualify_for_wake_unsupervised()`, and called it during production wake construction.
- [x] **Step 4: Run focused GREEN tests.** Focused wake qualification tests pass.

### Review Repair Task 5: Replace production fixture runtime with governed ONNX runtime

**Files:**
- Modify: `apps/edge/src/tuntun_edge/audio/model_adapters.py`
- Modify: `apps/edge/pyproject.toml`
- Modify: `tests/unit/edge/test_model_adapters.py`

**Interfaces:**
- Consumes: signed manifest runtime binding, verified in-memory model bytes, and canonical calibration JSON.
- Produces: a production allowlist containing only the governed ONNX local runtime; fixture constant-score runtime remains test-only and cannot be selected by a signed production manifest.

- [x] **Step 1: Write RED tests.** Added signed-install tests for governed ONNX loading and fixture constant-score runtime rejection.
- [x] **Step 2: Run focused RED tests.** Confirmed governed ONNX was rejected and the fixture runtime was still accepted.
- [x] **Step 3: Implement minimal governed ONNX runtime.** Replaced the production allowlist with the pinned governed ONNX runtime and removed the fixture production runtime path.
- [x] **Step 4: Run focused GREEN tests.** Full model adapter suite passes.

### Review Repair Task 6: Nonblocking wake handoff

**Files:**
- Modify: `apps/edge/src/tuntun_edge/bootstrap/wake.py`
- Modify: `tests/unit/edge/test_wake_runtime_composition.py`

**Interfaces:**
- Consumes: encoded post-wake handoff bytes and stdout fd readiness.
- Produces: deadline-bound nonblocking stdout handoff with cancellation-safe waiter cleanup and no worker-thread `os.write`.

- [x] **Step 1: Write RED tests.** Added a stalled-pipe handoff test that forbids `asyncio.to_thread`.
- [x] **Step 2: Run focused RED tests.** Confirmed the handoff lacked a deadline/nonblocking constructor and retained the worker-thread path.
- [x] **Step 3: Implement minimal nonblocking fd writer.** Added `os.set_blocking(False)`, `add_writer` readiness, bounded timeout, and cancellation-safe waiter cleanup.
- [x] **Step 4: Run focused GREEN tests.** Full wake composition suite passes.

### Review Repair Task 7: Operator CLI command

**Files:**
- Create: `apps/edge/src/tuntun_edge/cli/wake.py`
- Modify: `apps/edge/src/tuntun_edge/cli/main.py`
- Modify: `tests/unit/edge/test_edge_cli_commissioning.py`

**Interfaces:**
- Consumes: `build_production_wake_runtime()`.
- Produces: explicit `tuntun-edge wake` operator command with no public parameters, content-free failure output, `0` for clean runtime exit, `70` for rejected/runtime failures, and `130` for keyboard interrupt shutdown.

- [x] **Step 1: Write RED tests.** Added parameter-free `wake` command surface and exit semantics tests.
- [x] **Step 2: Run focused RED tests.** Confirmed the `wake` command/module did not exist.
- [x] **Step 3: Implement minimal CLI command.** Added `tuntun_edge.cli.wake` and wired `tuntun-edge wake`.
- [x] **Step 4: Run focused GREEN tests.** The new CLI slice passes.
