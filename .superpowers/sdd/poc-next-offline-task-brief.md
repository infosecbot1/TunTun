# POC Next Offline Task Brief

## Conclusion

The next concrete offline software task that most directly shortens time to a physical accepted Hello Tuntun POC is:

**Add the missing `tuntun-edge local-inference` operator CLI over the already accepted offline bundle verifier/materializer.**

This is genuinely implementable offline. It requires no hardware, network, cloud, Keychain, downloads, signing keys, private keys, native runtime installation, real model weights, `/opt` mutation in tests, or production/test source unrelated to the CLI slice.

## Why This Task

The critical POC path needs governed Hello/Stop/VAD assets installed into the fixed Edge loader root before the physical wake path can become meaningful. Recent work already completed the hard library pieces:

- signed local-inference bundle verifier;
- deterministic model-asset metadata and inventory validators;
- external signature import;
- loader-manifest signing request generation;
- signed loader-manifest import and deterministic pre-signed bundle assembly;
- descriptor-oriented staging, atomic publication, journal/recovery, and materialized-root validation.

However, current production `tuntun-edge` command registration exposes `ptt`, `managed`, `verify-install`, `wake`, `wake-playback`, `simulate-ptt`, and `reachy`, but no `local-inference` subgroup. The accepted materializer plan explicitly calls for:

```text
tuntun-edge local-inference verify-bundle --bundle ... --trust-key-sha256 ...
tuntun-edge local-inference materialize --bundle ... --trust-key-sha256 ... --expect-current-generation none|<int> --approve-local-state-mutation
```

Without that operator surface, the code can prove bundles in tests but there is no production-supported, content-free, reviewable path for an owner/operator to validate or install a pre-signed local-inference bundle on the target.

## Already Complete

- A0.5 PTT/wake scaffolding, wake playback composition, SSH dispatch, runtime/bundle binding, and stop/privacy cleanup are locally accepted.
- Physical POC evidence schemas, verifier, hardware harness scaffolding, and acceptance provenance are present and intentionally fail closed until constituent physical evidence exists.
- The governed wake/stop/VAD loader and runtime profile contracts are accepted with synthetic/fake ONNX tests.
- Local-inference bundle verification, asset metadata, inventory signing requests, signature imports, loader manifest import, bundle assembly, staging, atomic publication, and recovery are accepted as library code.

## Offline Missing

Add the production CLI wrapper only:

- `verify-bundle`: verify an absolute owner-private bundle path and expected trust key digest; print canonical content-free JSON; perform no writes.
- `materialize`: verify the same bundle, require `--approve-local-state-mutation`, require `--expect-current-generation none|<positive-int>`, call `materialize_verified_local_inference_bundle`, and print canonical result JSON.
- `--install-root`: default to `/opt/tuntun/edge/local-inference` for operator use, but tests must always pass a temp root and must not mutate `/opt`.
- Content-free rejection: stderr exactly `local-inference-materializer-rejected\n`, stdout empty, exit `70`.
- Usage errors remain Typer/CLI usage errors with exit `65`.
- No parameters for model IDs, runtime names, manifest paths, signature domains, backend factories, native-runtime options, private keys, or signing.

## Owner/External Gates That Remain After This

This task will not and must not claim physical POC acceptance. The remaining gates are external or owner-held:

- real governed Hello/Stop/VAD model assets, model-card/provenance/calibration evidence, and owner/license decisions;
- external signatures over the asset inventory, loader manifest, and active config;
- exact target Reachy runtime inventory with native `onnxruntime`/`numpy` availability and Python-version compatibility;
- target commissioning, `/opt` publication on the actual robot, and hardware opt-in;
- physical wake/stop/VAD qualification, provider/live-cloud run, latency/fault/no-retention evidence, decommission, daemon-health, and owner acceptance.

## Files

Production:

- Create `apps/edge/src/tuntun_edge/cli/local_inference.py`.
- Modify `apps/edge/src/tuntun_edge/cli/main.py` to register `local-inference`.

Tests:

- Modify `tests/unit/edge/test_edge_cli_commissioning.py` for command-surface expectations.
- Create `tests/unit/edge/test_local_inference_cli.py`.
- Reuse existing signed-bundle fixtures/helpers from local-inference tests where possible rather than inventing new bundle semantics.

Docs:

- Update `docs/operations/reachy-ptt-a05.md` or `docs/operations/model-installation.md` with the offline verify/materialize commands and non-acceptance limits.

## TDD Plan

Write these RED tests first:

1. `test_edge_cli_registers_local_inference_subgroup`
   - `tuntun-edge` command list includes `local-inference`.
   - Subcommands are exactly `verify-bundle` and `materialize`.

2. `test_verify_bundle_cli_prints_canonical_non_materialized_result`
   - Build a synthetic signed bundle with existing helpers.
   - Run `main(["local-inference", "verify-bundle", "--bundle", <absolute>, "--trust-key-sha256", <digest>])`.
   - Assert exit `0`, stderr empty, canonical JSON stdout, `materialized: false`, `network: not_used`, `runtime_loaded: not_run`, `model_quality_claim: not_made`.
   - Assert no filesystem install root is created.

3. `test_verify_bundle_cli_rejects_bad_bundle_content_free`
   - Wrong trust digest, relative path, malformed ZIP, or unsigned envelope.
   - Assert exit `70`, stdout empty, stderr exactly `local-inference-materializer-rejected\n`.

4. `test_materialize_cli_requires_explicit_mutation_gate`
   - Omit `--approve-local-state-mutation`.
   - Assert exit `65` or a content-free non-mutation usage rejection, and no install root writes.

5. `test_materialize_cli_first_install_uses_temp_install_root_and_expect_none`
   - Use explicit temp `--install-root`.
   - Use `--expect-current-generation none --approve-local-state-mutation`.
   - Assert exit `0`, canonical JSON stdout, `materialized: true`, published root validates with `validate_materialized_local_inference_root`.

6. `test_materialize_cli_rejects_update_without_expected_generation`
   - Existing installed root but missing or wrong `--expect-current-generation`.
   - Assert content-free rejection and previous root still validates unchanged.

7. `test_materialize_cli_never_accepts_signing_or_model_shape_parameters`
   - Passing unknown signing/model/runtime parameters returns usage error.
   - The CLI module source exposes no private-key, signer, download, network, provider, Keychain, model-id, backend, or native-runtime option names.

## Implementation Notes

- Parse `--expect-current-generation none|<int>` in the CLI wrapper and pass `None` for first install.
- Call `verify_local_inference_bundle` before both subcommands.
- Call `materialize_verified_local_inference_bundle` only after the explicit mutation gate.
- Serialize result JSON with sorted keys and compact separators.
- Preserve cancellation and scalar control-flow behavior; map ordinary verifier/materializer failures to the single public rejection.
- Tests may inject temp install roots only. Do not write the real production root.

## Verification

Focused commands:

```bash
PYTHONPATH=apps/edge/src:packages/contracts/src pytest tests/unit/edge/test_local_inference_cli.py tests/unit/edge/test_edge_cli_commissioning.py -q
PYTHONPATH=apps/edge/src:packages/contracts/src pytest tests/unit/edge/test_local_inference_materializer.py tests/unit/edge/test_local_inference_loader_manifest_import.py tests/integration/test_local_inference_presigned_bundle_pipeline.py -q
ruff check apps/edge/src/tuntun_edge/cli/main.py apps/edge/src/tuntun_edge/cli/local_inference.py tests/unit/edge/test_local_inference_cli.py tests/unit/edge/test_edge_cli_commissioning.py
mypy --strict apps/edge/src/tuntun_edge/cli/main.py apps/edge/src/tuntun_edge/cli/local_inference.py tests/unit/edge/test_local_inference_cli.py tests/unit/edge/test_edge_cli_commissioning.py
python -m py_compile apps/edge/src/tuntun_edge/cli/main.py apps/edge/src/tuntun_edge/cli/local_inference.py
git diff --check
```

The expected outcome is an offline operator command surface for installing an already pre-signed governed local-inference bundle, with no acceptance, readiness, model-quality, physical, provider, signing, or private-key claim.
