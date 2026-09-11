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
