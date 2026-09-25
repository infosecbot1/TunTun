# Local Inference Materializer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:subagent-driven-development` or `superpowers:executing-plans` to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build an offline, transactional Edge-local materializer/verifier that consumes an already pre-signed local-inference bundle and publishes exactly the installed-state tree consumed by `load_verified_local_inference_capabilities()`.

**Architecture:** Keep ownership at the Edge deployment boundary. The new Edge materializer verifies a local ZIP bundle containing the exact signed active config, signed manifest, trust public key, and model artifacts; stages a complete fixed-layout root; then publishes it with descriptor-based atomic no-replace rename for first install or descriptor-based directory exchange for updates. It does not download, train, load native runtimes, call hardware, use Keychain, use network, or claim model quality.

**Tech Stack:** Python 3.11-compatible Edge package, standard-library `zipfile`, descriptor-based `os.open`/`os.fstat`/`os.fsync` filesystem operations, Ed25519 verification via existing `cryptography`, Typer CLI, pytest, Ruff, strict mypy.

## Global Constraints

- Owner package: `apps/edge`, not Core. Core model governance installer patterns are reference material only.
- Fixed loader contract: publish the same tree that `apps/edge/src/tuntun_edge/audio/model_adapters.py` currently reads:
  - `state/active-local-inference.json`
  - `trust/local-inference-ed25519.pub`
  - `manifests/local-inference-manifest.json`
  - `models/<model_id>/<revision>/<artifact>`
- Do not change public loader signatures to accept caller roots, manifests, keys, runtime objects, backends, or paths.
- No network, model download, model training, native runtime installation, hardware, LAN, provider, Keychain, or real model-quality claim.
- Do not generate signatures or accept private signing keys. The input is already signed offline.
- Every public failure is content-free: `local-inference-materializer-rejected`.
- Any write requires an explicit CLI mutation gate and generation/trust-root expectations.
- Files published for loader consumption must be regular owner-owned files with mode `0400`; directories must be owner-owned and not group/world accessible.
- The implementation must use no-follow descriptor reads for local filesystem inputs and outputs wherever the platform supports them.
- Tests must never mutate the real default `/opt/tuntun/edge/local-inference`; every write test must pass an explicit temp `--install-root` or injected root.
- Distinguish ancestry from loader-consumed state: path ancestors such as `/` and `/opt` may be trusted root-owned or Edge-euid-owned if they are not symlinks and are not group/world writable; the installed root and everything the loader consumes beneath it must remain Edge-euid-owned with loader-compatible modes.

---

## Current Context

The current loader already defines the installed-state contract and must remain the source of truth:

- `_FIXED_LOCAL_INFERENCE_ROOT = /opt/tuntun/edge/local-inference`
- `_ACTIVE_CONFIG_RELATIVE_PATH = state/active-local-inference.json`
- `_TRUST_KEY_RELATIVE_PATH = trust/local-inference-ed25519.pub`
- `_MANIFEST_RELATIVE_PATH = manifests/local-inference-manifest.json`
- active config domain: `tuntun.local-inference-active.v1`
- manifest domain: `tuntun.local-inference-manifest.v1`
- runtime receipt domain: `tuntun.runtime-model-loader-receipt.v1`
- loader file bounds:
  - active config: 8 KiB
  - manifest: 65,536 bytes
  - trust key: exactly 32 bytes
  - model file: 32 MiB each
  - total loaded model bytes: 256 MiB

The loader validates:

- active and manifest canonical JSON envelopes;
- no duplicate JSON keys;
- Ed25519 signatures over `domain + b"\0" + canonical_body`;
- fixed active manifest path and trust-key path;
- exactly wake/stop/VAD model bindings, with identities pinned to `hello-tuntun-v1`, `stop-tuntun-v1`, and `vad-local-v1`;
- purpose-specific frame metadata and method names: wake/stop `infer_score` + wake frame bytes, VAD `infer_voice_score` + VAD frame bytes;
- governed ONNX runtime allowlist, import module, factory, version, `runtime_download: false`, and inventory digest;
- calibration report SHA-256 matches both the manifest-level `calibration_report_sha256` and the `calibration-report.json` file entry;
- calibration profile schema and profile-specific artifact sets match the current loader's openWakeWord and Silero rules;
- wake/stop profile files are exactly the current openWakeWord pipeline artifacts referenced by the signed calibration profile plus `calibration-report.json`; VAD profile files are exactly the Silero model artifact referenced by the signed calibration profile plus `calibration-report.json`;
- manifest `loaded_sha256` is the SHA-256 of concatenating model files in signed manifest order, not alphabetical or filesystem order;
- every listed model file size is positive, bounded, exact, and matches the signed SHA-256;
- trust key bytes are exactly 32 bytes and match the active-config trust-key digest;
- model artifact SHA-256, size, owner, mode, inode, mtime/ctime stability;
- generation revalidation after loading.

The missing piece is upstream: no production-local installer currently creates that fixed tree from an offline signed bundle.

## Ownership Decision

Put the implementation in Edge:

- The consumer of the installed state is `tuntun_edge.audio.model_adapters`.
- The operator command should live beside `tuntun-edge wake` and `tuntun-edge wake-playback`.
- The bundle does not install Core model-registry entries and should not reuse Core's downloader.
- Core's model governance code is still useful as a pattern for descriptor ownership, locks, immutable publication, cleanup-on-failure, and activation leases.

Planned package layout:

- Create: `apps/edge/src/tuntun_edge/local_inference/__init__.py`
- Create: `apps/edge/src/tuntun_edge/local_inference/bundle.py`
- Create: `apps/edge/src/tuntun_edge/local_inference/materializer.py`
- Create: `apps/edge/src/tuntun_edge/local_inference/atomic_exchange.py`
- Create: `apps/edge/src/tuntun_edge/cli/local_inference.py`
- Modify: `apps/edge/src/tuntun_edge/cli/main.py`
- Test: `tests/unit/edge/test_local_inference_materializer.py`
- Test: `tests/unit/edge/test_edge_local_inference_cli.py`
- Modify only if needed for command-list expectations: `tests/unit/edge/test_edge_cli_commissioning.py`

## Bundle Contract

The materializer consumes one local ZIP archive. It is not a downloader and it does not accept directories for production CLI use.

Required ZIP members:

```text
state/active-local-inference.json
trust/local-inference-ed25519.pub
manifests/local-inference-manifest.json
models/hello-tuntun-v1/<revision>/<files listed by manifest>
models/stop-tuntun-v1/<revision>/<files listed by manifest>
models/vad-local-v1/<revision>/<files listed by manifest>
```

ZIP constraints:

- Resolve the bundle path as absolute lexical input and descriptor-walk every bundle parent component with `O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW`.
- Bundle parents may be root-owned or Edge-euid-owned, but must be directories, non-symlinks, stable by dev/inode/mode before and after bundle open/read, and not group/world writable.
- Open the bundle leaf once with `os.open(..., O_RDONLY | O_CLOEXEC | O_NOFOLLOW)` and verify descriptor identity, mode, size, mtime/ctime, and parent dev/inode/mode before and after ZIP reading.
- Reject bundle leaf paths that are relative, symlinked, non-regular, not Edge-euid-owned, group/world writable, changed during read, or larger than `258 MiB`.
- Stream the ZIP from the retained descriptor into bounded extraction reads; do not extract by path after validation.
- Reject encrypted entries, unsupported compression methods, data descriptors that hide sizes, inconsistent central-directory/local-header sizes, negative sizes, integer overflow, or aggregate uncompressed bytes over the model/root limits.
- Reject compressed bombs by checking both compressed and uncompressed size before and during streaming extraction.
- Accept only regular stored or deflated file entries; reject ZIP entries marked as directories, symlinks, devices, FIFOs, absolute paths, empty components, `.`, `..`, duplicate names, backslashes, NULs, or names longer than 256 bytes.
- Reject extra members not required by the signed manifest and fixed layout.
- Reject missing members.
- Do not preserve ZIP modes, uid/gid, comments, timestamps, or external attributes.

Signed-state constraints:

- The bundle must include `trust/local-inference-ed25519.pub` as exactly 32 bytes.
- `state/active-local-inference.json` and `manifests/local-inference-manifest.json` must already be canonical JSON signed envelopes.
- The materializer verifies both signatures before staging.
- `active.body.trust_key_sha256` must equal SHA-256 of the bundled public key.
- `active.body.trust_key_path` must equal `trust/local-inference-ed25519.pub`.
- `active.body.manifest_path` must equal `manifests/local-inference-manifest.json`.
- `active.body.manifest_sha256` must equal SHA-256 of the bundled manifest bytes.
- `active.body.generation` must equal `manifest.body.generation`.
- The manifest must satisfy the same model/runtime invariants the loader expects.
- The effective artifact set is pinned by signed state: expected ZIP members are exactly fixed active/trust/manifest paths plus `models/<model_id>/<revision>/<file.path>` for the signed manifest entries. Current openWakeWord/Silero artifact names are therefore not CLI inputs, but they are effectively fixed by the accepted signed calibration profiles and current loader invariants.

Shared signed-state validator:

- Implement one validator that accepts an unpacked root reader interface, not a ZIP-specific object:

  ```python
  class LocalInferenceRootReader(Protocol):
      def read_required_file(self, relative_path: str, *, max_bytes: int, exact_size: int | None = None) -> bytes: ...
  ```

- Use this same validator for ZIP bundle verification, staged-root validation, installed-root snapshots, and final post-publish validation.
- The ZIP verifier adapts ZIP members into the root reader; the stage/final validators adapt descriptor-walk filesystem reads into the same root reader.
- Do not "reuse the ZIP verifier" for staged roots. The shared unit is signed-state validation, while ZIP validation and filesystem validation remain separate transport/storage adapters.

Trust-root handling:

- The CLI requires `--trust-key-sha256 <64-hex>` and rejects a bundle whose public key digest differs.
- A first install requires `--expect-current-generation none`.
- An update requires `--expect-current-generation <positive-int>` and the currently installed active config must match that generation.
- If the installed trust key digest differs from `--trust-key-sha256`, reject unless `--allow-trust-root-rotation` is provided together with `--expect-current-trust-key-sha256 <64-hex>`.
- Trust-root rotation is an explicit local operator approval only; it is not a cryptographic delegation chain in this POC.

## Output Contract

On success, the materializer publishes a complete loader root:

```text
<install-root>/
  state/
    active-local-inference.json        0400
  trust/
    local-inference-ed25519.pub        0400
  manifests/
    local-inference-manifest.json      0400
  models/
    hello-tuntun-v1/
      <revision>/
        melspectrogram.onnx            0400
        embedding_model.onnx           0400
        model.onnx                     0400
        calibration-report.json        0400
    stop-tuntun-v1/
      <revision>/
        melspectrogram.onnx            0400
        embedding_model.onnx           0400
        model.onnx                     0400
        calibration-report.json        0400
    vad-local-v1/
      <revision>/
        model.onnx                     0400
        calibration-report.json        0400
```

Artifact file names are not hardcoded to the current openWakeWord/Silero set in the materializer; they come from the signed manifest after the manifest passes the loader-equivalent invariants. The shape above is the expected current POC shape.

The CLI prints canonical JSON to stdout on success:

```json
{"generation":7,"manifest_sha256":"<64-hex>","materialized":true,"model_quality_claim":"not_made","network":"not_used","runtime_loaded":"not_run","schema_version":"tuntun.local-inference-materialization-result.v1","trust_key_sha256":"<64-hex>"}
```

On verify-only success, `materialized` is `false`; no filesystem mutation occurs.

On rejection:

- stdout is empty;
- stderr is exactly `local-inference-materializer-rejected\n`;
- exit code is `70`;
- no private path, digest mismatch detail, model file name, OS exception text, traceback, key material, manifest body, or ZIP member name is emitted.

Usage errors return `65` through the existing Typer error path.

## Atomicity And Crash Recovery

A file-by-file update is not transactional enough for the current loader. The active config pins a fixed manifest path and the manifest path is not generation-scoped. Replacing `manifests/local-inference-manifest.json` before `state/active-local-inference.json` would break the old active config; replacing active first would point to a not-yet-replaced manifest. Therefore the materializer must stage and publish a complete root.

Use two operation kinds:

- `first_install`: final root must not exist. Publish the staged root with descriptor-based atomic no-replace rename into the opened parent.
- `update_exchange`: final root must exist. Publish with descriptor-based atomic directory exchange between the existing final root and the staged root.

Descriptor-walk parent requirements:

- Resolve the install root as an absolute lexical path before opening anything.
- Walk every parent component from `/` using directory descriptors and `O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW`.
- Treat ancestors above the final loader root as trusted path ancestors, not loader-consumed state: allow root-owned or Edge-euid-owned ancestor directories such as `/` and `/opt`.
- Reject ancestor components that are symlinks, non-directories, neither root-owned nor Edge-euid-owned, group/world writable, have unexpected mode bits, or have link count lower than a normal directory can safely have on the platform.
- Once the final loader root exists or a staged root is created, require that root and every loader-consumed child directory are Edge-euid-owned, not group/world accessible, and mode-compatible with `load_verified_local_inference_capabilities()`.
- Re-stat each opened parent descriptor and component name before journal write and immediately before publish; reject dev/inode/mode changes.
- All publish operations take an opened parent fd plus final/stage component names. Do not pass absolute path strings to the platform rename primitive after the parent is opened.

First install algorithm:

1. Resolve final root. Production default is `/opt/tuntun/edge/local-inference`; tests must provide a temp root.
2. Open or create the final parent through the descriptor walk above.
3. Acquire exclusive parent lock `.local-inference-materialize.lock`, mode `0600`, with a bounded timeout.
4. Run recovery before new work.
5. Take an advisory early installed snapshot before doing expensive ZIP work. This is only for better user-facing policy decisions in memory; it is not authoritative.
6. Verify and stream-unpack the bundle into `.local-inference-stage-<generation>-<token>`.
7. Validate the staged root with the shared unpacked-root signed-state validator.
8. Fsync staged files and directories bottom-up; fsync the parent.
9. Take the final locked CAS snapshot immediately before journal creation. For `first_install`, final root must still be absent and expectation must be `none`.
10. Write a recovery journal with `operation_kind: "first_install"` and fsync it plus parent.
11. Publish with descriptor-based no-replace rename:
    - macOS: use `renameatx_np(parent_fd, stage_name, parent_fd, final_name, RENAME_EXCL)` through `ctypes`.
    - Linux: use `renameat2(parent_fd, stage_name, parent_fd, final_name, RENAME_NOREPLACE)` through `ctypes`.
    - If no no-replace primitive is available, fail closed for production. Tests may inject a fake descriptor operation.
12. Fsync the parent.
13. Reopen the final component from the parent descriptor, require final dev/inode/mode to equal the journal's recorded stage dev/inode/mode, then validate the final root signed state from descriptors.
14. Mark journal `committed`, fsync journal and parent, then remove the journal.

Update algorithm:

1. Resolve final root and walk/open the parent as above.
2. Acquire the same exclusive parent lock.
3. Run recovery before new work.
4. Take an advisory early installed snapshot before ZIP verification.
5. Verify and stream-unpack the bundle into `.local-inference-stage-<generation>-<token>`.
6. Validate the staged root with the shared unpacked-root signed-state validator.
7. Fsync staged files and directories bottom-up; fsync the parent.
8. Take the final locked CAS snapshot immediately before journal creation. For `update_exchange`, final root must exist and match the expected generation/trust policy.
9. Write a recovery journal with `operation_kind: "update_exchange"` and fsync it plus parent.
10. Publish with descriptor-based directory exchange:
    - macOS: use `renameatx_np(parent_fd, final_name, parent_fd, stage_name, RENAME_SWAP)` through `ctypes`.
    - Linux: use `renameat2(parent_fd, final_name, parent_fd, stage_name, RENAME_EXCHANGE)` through `ctypes`.
    - If no directory-exchange primitive is available, fail closed for production. Tests may inject a fake descriptor operation.
11. Fsync the parent.
12. Validate the new final root from descriptors.
13. Mark journal `committed`, fsync it and the parent.
14. Remove the old final root now located at the stage component only after verifying its identity matches the journal's recorded old-final identity, then remove the journal and fsync the parent.

Journal contract:

```json
{
  "schema_version": "tuntun.local-inference-materialization-journal.v1",
  "operation_kind": "first_install|update_exchange",
  "state": "prepared|committed",
  "parent": {"dev": 1, "ino": 2, "mode": 448},
  "final_name": "local-inference",
  "final_before": {"exists": true, "dev": 3, "ino": 4, "mode": 448, "generation": 6, "manifest_sha256": "<64-hex>", "trust_key_sha256": "<64-hex>"},
  "stage_name": ".local-inference-stage-7-<token>",
  "stage": {"dev": 5, "ino": 6, "mode": 448, "generation": 7, "manifest_sha256": "<64-hex>", "trust_key_sha256": "<64-hex>"}
}
```

Rules:

- For `first_install`, `final_before.exists` is false and old-final dev/inode fields are absent.
- For `update_exchange`, journal records parent, old-final, and stage dev/inode/mode before publish.
- Recovery never deletes or renames a path unless the opened descriptor identity matches the journal.
- If a `first_install` journal is still `prepared` and final root exists, recovery must reopen final from the recorded parent, require final dev/inode/mode to equal the recorded stage identity, validate the signed state matches the journal generation/manifest/trust digests, mark the journal committed, fsync, and remove only the journal.
- If final root is new and stage component contains the old final after a committed update, cleanup may remove only the identity-bound old final.
- If final root is missing after an interrupted first install and stage identity still matches, retry no-replace publish.
- If final root is missing after an interrupted update and stage identity is ambiguous, fail closed without deletion.
- Ambiguous parent/final/stage identities fail closed.

This gives the loader either no root/old complete root or the new complete root across the publish point. Recovery handles crashes after publish and before cleanup.

## Generation CAS

Implement a small `InstalledStateSnapshot`:

```python
@dataclass(frozen=True, slots=True)
class InstalledStateSnapshot:
    exists: bool
    generation: int | None
    manifest_sha256: str | None
    trust_key_sha256: str | None
```

Rules:

- If no root exists, `--expect-current-generation none` is required.
- If a root exists, `--expect-current-generation <n>` is required and must match the installed active config.
- Bundle generation must be greater than the existing generation unless `--allow-reinstall-same-generation` is explicitly provided and both manifest/trust digests are identical.
- Downgrades are rejected.
- Trust-key changes are rejected unless the rotation gate described above is provided.
- Take an advisory early snapshot before expensive ZIP verification so the command can fail fast on obviously wrong operator input, but never rely on it for authorization.
- The authoritative CAS check is performed after acquiring the exclusive lock and immediately before writing the publish journal.
- The final locked CAS records parent, final-root descriptor identity, generation, manifest digest, trust digest, and operation kind into the journal.
- The final root is revalidated after exchange and must match the staged bundle generation/digests.

## CLI Surface

Add a Typer subgroup:

```text
tuntun-edge local-inference verify-bundle \
  --bundle /absolute/path/to/local-inference.zip \
  --trust-key-sha256 <64-hex>

tuntun-edge local-inference materialize \
  --bundle /absolute/path/to/local-inference.zip \
  --trust-key-sha256 <64-hex> \
  --expect-current-generation none|<int> \
  --approve-local-state-mutation
```

Additional options:

- `--install-root <absolute-path>`: default `/opt/tuntun/edge/local-inference`; tests use a temp root. The command still writes the fixed layout beneath this root.
- `--install-root` defaults to the real production path only for operator use. Unit tests and CI must assert that materialization refuses to run against the real default unless an explicit test hook is absent and real OS permissions/operator approval are present; ordinary tests must always provide a temp install root.
- `--allow-trust-root-rotation`
- `--expect-current-trust-key-sha256 <64-hex>`
- `--allow-reinstall-same-generation`

The CLI does not expose model IDs, runtime names, manifest paths, active paths, signature domains, backend factories, or native-runtime options as parameters.

## Task 1: Bundle Parser And Signature Verifier

**Files:**

- Create: `apps/edge/src/tuntun_edge/local_inference/__init__.py`
- Create: `apps/edge/src/tuntun_edge/local_inference/bundle.py`
- Test: `tests/unit/edge/test_local_inference_materializer.py`

**Interfaces:**

- Produces:
  - `LocalInferenceBundleError`
  - `VerifiedLocalInferenceBundle`
  - `VerifiedBundleFile`
  - `LocalInferenceRootReader`
  - `validate_signed_local_inference_root(reader: LocalInferenceRootReader) -> VerifiedLocalInferenceBundle`
  - `verify_local_inference_bundle(bundle_path: Path, *, expected_trust_key_sha256: str) -> VerifiedLocalInferenceBundle`
- Consumes no production filesystem root and performs no writes.
- `VerifiedLocalInferenceBundle` returned by `verify_local_inference_bundle(...)` must carry a private immutable source binding for Task 2, not payload bytes and not just hashes. Ordinary public construction must not be able to inject that binding. The binding records the absolute lexical source path, trusted parent component identities, the leaf file identity (`dev`, `inode`, `mode`, `uid`, `size`, `mtime_ns`, `ctime_ns`), and exact ZIP member metadata (`relative_path`, sizes, CRC, header offset, compression, flags, external attributes, signed SHA-256).
- The private Task 2 source-reader helper is a close-explicit descriptor-backed transport only. It reopens and exact-compares the original path identities/member metadata, but it is never staging authority by itself; Task 2 must re-run the shared signed-state validator and exact-compare recomputed generation, signatures, inventory, sizes, and SHA-256 values before writing stage bytes.
- The shared `LocalInferenceRootReader` contract includes exact inventory enumeration as well as bounded file reads, so `validate_signed_local_inference_root(...)` rejects extra files for ZIP, staged, snapshot, and final-root readers.
- ZIP verification must not retain all decompressed model payloads in the public result. Keep only bounded archive/source metadata and read/decompress individual members on demand while validating.

- [ ] **Step 1: Write RED tests for valid bundle verification.**

  Add a test helper that builds a signed ZIP using the same fixture logic already in `tests/unit/edge/test_model_adapters.py`, but keep it local to the new test file instead of importing private test helpers.

  ```python
  def test_verify_bundle_accepts_signed_fixed_layout(tmp_path: Path) -> None:
      bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)

      verified = verify_local_inference_bundle(
          bundle_path,
          expected_trust_key_sha256=expected.trust_key_sha256,
      )

      assert verified.generation == 7
      assert verified.manifest_sha256 == expected.manifest_sha256
      assert verified.trust_key_sha256 == expected.trust_key_sha256
      assert sorted(file.relative_path for file in verified.files) == expected.relative_paths
      assert verified.materialization_claims == {
          "network": "not_used",
          "runtime_loaded": "not_run",
          "model_quality_claim": "not_made",
      }
  ```

- [ ] **Step 2: Run RED.**

  Run:

  ```bash
  PYTHONPATH=apps/edge/src:packages/contracts/src pytest tests/unit/edge/test_local_inference_materializer.py::test_verify_bundle_accepts_signed_fixed_layout -q
  ```

  Expected: import or attribute failure because the module does not exist.

- [ ] **Step 3: Implement minimal bundle verification.**

  In `bundle.py`, define strict dataclasses and constants copied from the loader contract, not imported from private test code:

  ```python
  LOCAL_INFERENCE_ACTIVE_CONFIG_DOMAIN = "tuntun.local-inference-active.v1"
  LOCAL_INFERENCE_MANIFEST_DOMAIN = "tuntun.local-inference-manifest.v1"
  ACTIVE_CONFIG_RELATIVE_PATH = "state/active-local-inference.json"
  TRUST_KEY_RELATIVE_PATH = "trust/local-inference-ed25519.pub"
  MANIFEST_RELATIVE_PATH = "manifests/local-inference-manifest.json"
  MAX_BUNDLE_BYTES = 258 * 1024 * 1024
  MAX_TOTAL_MODEL_BYTES = 256 * 1024 * 1024
  ```

  Implement:

  - descriptor-walk bundle parents with no-follow directory opens, root/euid-owner allowance for trusted ancestors, group/world-writable parent rejection, and before/after parent dev/inode/mode revalidation;
  - stable no-follow bundle leaf open with before/after file identity/mode/size/mtime/ctime revalidation;
  - bounded streaming ZIP reads from the retained descriptor, with central-directory and entry-count bounds before `zipfile` processing;
  - strict ZIP member inventory and unsupported-feature rejection;
  - private source binding sufficient for Task 2 to descriptor-walk/reopen the same bundle and reject path replacement/mutation before staging;
  - canonical JSON parsing with duplicate-key rejection;
  - Ed25519 verification;
  - active-to-manifest digest binding;
  - model file size/SHA binding;
  - fixed runtime allowlist fields matching the loader's governed ONNX runtime values;
  - exact wake/stop/VAD model identities and frame metadata;
  - calibration/profile validation for the current openWakeWord and Silero schemas;
  - artifact-set validation derived from the signed manifest and calibration profiles;
  - manifest-order `loaded_sha256` validation over exact file bytes;
  - shared unpacked-root signed-state validation that can be reused by ZIP, stage, snapshot, and final-root adapters.

- [ ] **Step 4: Run GREEN.**

  Run the focused test above. Expected: pass.

- [ ] **Step 5: Add hostile bundle tests.**

  Add parametrized tests for:

  - relative bundle path;
  - symlinked bundle parent;
  - group/world-writable bundle parent;
  - bundle parent mode or identity changes between open and read;
  - bundle parent component name replacement after read;
  - symlinked bundle path;
  - duplicate ZIP member;
  - absolute ZIP member;
  - `..` ZIP member;
  - ZIP symlink external attributes;
  - encrypted ZIP entry;
  - strong-encryption ZIP flags;
  - ZIP entry count or central-directory size over bound;
  - unsupported ZIP compression method;
  - ZIP central-directory/local-header size mismatch;
  - compressed-size or uncompressed-size overflow;
  - entry that streams more bytes than declared;
  - extra member;
  - missing active config;
  - noncanonical active JSON;
  - duplicate active JSON key;
  - manifest digest mismatch;
  - trust key digest mismatch;
  - wrong signature domain;
  - wrong signature;
  - manifest runtime `runtime_download: true`;
  - model file size/hash mismatch;
  - total model bytes over limit.
  - calibration profile references a model artifact absent from the manifest;
  - manifest includes an extra ONNX artifact not permitted by the current profile;
  - manifest `loaded_sha256` is correct alphabetically but wrong in signed manifest order.
  - shared signed-root validator rejects extra inventory, not only the ZIP adapter;
  - descriptor cleanup on root snapshot, leaf snapshot, read, and final revalidation failures;
  - source binding rejects bundle path replacement/mutation before Task 2 staging.

  All must raise `LocalInferenceBundleError("local-inference-materializer-rejected")`.

- [ ] **Step 6: Run bundle verifier suite.**

  Run:

  ```bash
  PYTHONPATH=apps/edge/src:packages/contracts/src pytest tests/unit/edge/test_local_inference_materializer.py -q -k 'bundle or verify_bundle'
  ```

  Expected: all pass.

- [ ] **Step 7: Commit.**

  ```bash
  git add apps/edge/src/tuntun_edge/local_inference/__init__.py apps/edge/src/tuntun_edge/local_inference/bundle.py tests/unit/edge/test_local_inference_materializer.py
  git commit -m "feat(edge): verify signed local inference bundles"
  ```

## Task 2: Stage Writer With Exact Loader Layout

**Files:**

- Create: `apps/edge/src/tuntun_edge/local_inference/materializer.py`
- Modify: `tests/unit/edge/test_local_inference_materializer.py`

**Interfaces:**

- Consumes: `VerifiedLocalInferenceBundle` from `verify_local_inference_bundle(...)`, including its private source binding. Do not stage from a fresh caller path and do not rely on hashes-only metadata.
- Produces:
  - `MaterializationPaths`
  - `stage_verified_local_inference_root(bundle, *, stage_root: Path) -> MaterializationPaths`
  - `DescriptorRootReader`
  - `validate_materialized_local_inference_root(root: Path, expected: VerifiedLocalInferenceBundle) -> None`

- [ ] **Step 1: Write RED test for exact staged root.**

  ```python
  def test_stage_writer_creates_exact_loader_layout_with_private_modes(tmp_path: Path) -> None:
      bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)
      bundle = verify_local_inference_bundle(
          bundle_path,
          expected_trust_key_sha256=expected.trust_key_sha256,
      )
      stage_root = tmp_path / "stage"

      stage_verified_local_inference_root(bundle, stage_root=stage_root)
      validate_materialized_local_inference_root(stage_root, expected=bundle)

      assert stat.S_IMODE(stage_root.stat(follow_symlinks=False).st_mode) == 0o700
      for relative in expected.relative_paths:
          assert stat.S_IMODE((stage_root / relative).stat(follow_symlinks=False).st_mode) == 0o400
  ```

- [ ] **Step 2: Run RED.**

  Expected: missing materializer module/function.

- [ ] **Step 3: Implement stage writer.**

  Requirements:

  - Create only beneath `stage_root`.
  - Reject existing `stage_root`.
  - Reopen the verified bundle through the private close-explicit source-reader helper: descriptor-walk the recorded absolute lexical source path, exact-compare parent/leaf identity and ZIP member metadata, stream each required member, recompute size and SHA-256, re-run signed-state validation over the reopened reader, exact-compare the recomputed generation/signatures/inventory to the Task 1 result, and revalidate the path/descriptor before and after staging reads.
  - Never trust a fresh path supplied after verification, a constructor-forged public object, or source metadata as authority; source binding is only the transport rebinding. Never write from a public hashes-only object, and never require the public verified result to retain all model payload bytes.
  - Walk the stage parent by descriptor with no-follow opens; trusted ancestors may be root-owned or Edge-euid-owned, but symlinked, neither-root-nor-euid-owned, group/world-writable, wrong-mode, or suspicious-link-count parents are rejected.
  - Require every created stage directory and file that will be loader-consumed to be Edge-euid-owned with loader-compatible modes.
  - Create directories mode `0700`.
  - For each file, write to a sibling temp name, fsync, `fchmod(0400)`, verify hash from descriptor, then publish into the stage.
  - Implement `DescriptorRootReader` for unpacked roots and call `validate_signed_local_inference_root(...)`; do not call a ZIP verifier on filesystem roots.
  - Do not use ZIP path modes or timestamps.
  - Keep all public exceptions content-free by wrapping ordinary exceptions in `LocalInferenceMaterializerError`.
  - Preserve `KeyboardInterrupt`, `SystemExit`, `asyncio.CancelledError`, and `GeneratorExit`.

- [ ] **Step 4: Run GREEN.**

  Run the focused staged-root test. Expected: pass.

- [ ] **Step 5: Add stage safety tests.**

  Cover:

  - pre-existing stage root rejected;
  - symlink in stage parent rejected;
  - group/world-writable stage parent rejected;
  - injected descriptor-walk metadata accepts root-owned safe ancestors above the stage/final root while still requiring Edge-euid-owned loader-consumed directories;
  - write failure leaves no final file;
  - fsync failure cleans temp file;
  - close failure preserves primary error as content-free;
  - staged active/manifest/trust/model files all reopen with `O_NOFOLLOW`;
  - staged root validation rejects a symlink swapped into a file path.
  - staged root validation rejects hard-linked files with unexpected link count;
  - staged root validation rejects parent dev/inode/mode changes between descriptor walk and file publication.

- [ ] **Step 6: Run stage writer tests.**

  ```bash
  PYTHONPATH=apps/edge/src:packages/contracts/src pytest tests/unit/edge/test_local_inference_materializer.py -q -k 'stage or materialized_root'
  ```

  Expected: all pass.

- [ ] **Step 7: Commit.**

  ```bash
  git add apps/edge/src/tuntun_edge/local_inference/materializer.py tests/unit/edge/test_local_inference_materializer.py
  git commit -m "feat(edge): stage local inference installed state"
  ```

## Task 3: Atomic First Install, Update Exchange, And Recovery

**Files:**

- Create: `apps/edge/src/tuntun_edge/local_inference/atomic_exchange.py`
- Modify: `apps/edge/src/tuntun_edge/local_inference/materializer.py`
- Modify: `tests/unit/edge/test_local_inference_materializer.py`

**Interfaces:**

- Produces:
  - `AtomicExchangeUnavailable`
  - `atomic_publish_new_root(parent_fd: int, stage_name: str, final_name: str) -> None`
  - `atomic_exchange_roots(parent_fd: int, final_name: str, stage_name: str) -> None`
  - injectable `RootPublisher` protocol for tests.
  - `materialize_verified_local_inference_bundle(...) -> MaterializationResult`

- [ ] **Step 1: Write RED tests for first-install no-replace and update exchange.**

  Use fake descriptor publishers that record the parent fd and component names. The first-install fake must fail if the final component already exists. The update fake must swap the final and stage components.

  ```python
  def test_first_install_uses_descriptor_no_replace_publish(
      tmp_path: Path,
  ) -> None:
      install_root = tmp_path / "local-inference"
      bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)

      result = materialize_local_inference_bundle_for_test(
          bundle_path,
          install_root=install_root,
          trust_key_sha256=expected.trust_key_sha256,
          expect_current_generation=None,
          publisher=fake_no_replace_publisher,
      )

      assert result.generation == 7
      assert fake_no_replace_publisher.calls == [("parent-fd", "stage-component", "local-inference")]
      validate_materialized_local_inference_root(install_root, expected=result.bundle)

  def test_update_uses_descriptor_exchange_and_loader_can_read_it(
      tmp_path: Path,
      monkeypatch: pytest.MonkeyPatch,
  ) -> None:
      install_root = tmp_path / "local-inference"
      old_bundle_path, old_expected = build_signed_local_inference_bundle(tmp_path / "old", generation=6)
      new_bundle_path, new_expected = build_signed_local_inference_bundle(tmp_path / "new", generation=7)
      materialize_local_inference_bundle_for_test(
          old_bundle_path,
          install_root=install_root,
          trust_key_sha256=old_expected.trust_key_sha256,
          expect_current_generation=None,
      )

      result = materialize_local_inference_bundle_for_test(
          new_bundle_path,
          install_root=install_root,
          trust_key_sha256=new_expected.trust_key_sha256,
          expect_current_generation=6,
          publisher=fake_exchange_publisher,
      )

      assert result.generation == 7
      assert fake_exchange_publisher.calls == [("parent-fd", "local-inference", "stage-component")]
      validate_materialized_local_inference_root(install_root, expected=result.bundle)
      monkeypatch.setattr(model_adapters, "_FIXED_LOCAL_INFERENCE_ROOT", install_root)
      capabilities = model_adapters.load_verified_local_inference_capabilities()
      assert capabilities.state_generation == 7
  ```

- [ ] **Step 2: Run RED.**

  Expected: missing materialization function.

- [ ] **Step 3: Implement atomic exchange abstraction.**

  In `atomic_exchange.py`:

  - Use `ctypes` for macOS `renameatx_np(parent_fd, old_name, parent_fd, new_name, flags)`.
  - Use `RENAME_EXCL` for first-install no-replace and `RENAME_SWAP` for update exchange on macOS.
  - Use `ctypes` for Linux `renameat2(parent_fd, old_name, parent_fd, new_name, flags)` when available.
  - Use `RENAME_NOREPLACE` for first-install no-replace and `RENAME_EXCHANGE` for update exchange on Linux.
  - Require operands to be component names under the same opened parent descriptor; reject absolute paths or names containing `/`.
  - Convert ordinary platform errors to `AtomicExchangeUnavailable` or content-free materializer errors.
  - Do not shell out to `mv`.

- [ ] **Step 4: Implement materialization transaction.**

  In `materializer.py`:

  - acquire parent lock;
  - run recovery;
  - verify bundle;
  - read advisory installed snapshot;
  - enforce CAS/trust/generation rules;
  - stage complete root;
  - take final locked CAS snapshot;
  - write exchange journal;
  - no-replace publish for first install or exchange final/stage roots for update;
  - for first install, validate final descriptor identity equals the journal's recorded stage identity before signed-state validation;
  - validate final root signed state;
  - cleanup old root and journal.

- [ ] **Step 5: Run GREEN for exchange test.**

  Expected: pass.

- [ ] **Step 6: Add crash recovery tests.**

  Tests should inject faults at named points:

  - after stage fsync before journal: final root remains old, stage can be cleaned on next run;
  - after first-install journal before no-replace publish: recovery retries no-replace publish if final is still absent and stage identity matches;
  - after first-install no-replace publish before journal commit/removal: recovery validates final identity equals recorded stage identity, validates final signed state, marks committed, and removes only the journal;
  - after update journal before exchange: recovery retries exchange only if final and stage identities still match the journal;
  - after exchange before cleanup: final root is new, old root remains at stage name, recovery cleans it;
  - journal records parent/old-final/stage dev+inode+mode and rejects mismatches;
  - descriptor-walk metadata accepts root-owned `/` and `/opt`-style ancestors but rejects symlinked or group/world-writable ancestors;
  - ambiguous journal identities or changed parent mode: command fails closed and deletes nothing;
  - exchange unavailable: production materialization fails before modifying final root.

- [ ] **Step 7: Run transaction suite.**

  ```bash
  PYTHONPATH=apps/edge/src:packages/contracts/src pytest tests/unit/edge/test_local_inference_materializer.py -q -k 'exchange or recovery or cas'
  ```

  Expected: all pass.

- [ ] **Step 8: Commit.**

  ```bash
  git add apps/edge/src/tuntun_edge/local_inference/atomic_exchange.py apps/edge/src/tuntun_edge/local_inference/materializer.py tests/unit/edge/test_local_inference_materializer.py
  git commit -m "feat(edge): transactionally publish local inference state"
  ```

## Task 4: Generation CAS And Trust-Root Policy

**Files:**

- Modify: `apps/edge/src/tuntun_edge/local_inference/materializer.py`
- Modify: `tests/unit/edge/test_local_inference_materializer.py`

**Interfaces:**

- Produces:
  - `InstalledStateSnapshot`
  - `MaterializationPolicy`
  - `read_installed_state_snapshot(root: Path) -> InstalledStateSnapshot`
  - `read_advisory_installed_state_snapshot(root: Path) -> InstalledStateSnapshot`
  - `read_locked_installed_state_snapshot(parent_fd: int, final_name: str) -> InstalledStateSnapshot`

- [ ] **Step 1: Write RED tests for CAS policy.**

  Cover:

  ```python
  def test_materializer_requires_none_expectation_for_first_install(...)
  def test_materializer_rejects_missing_expectation_when_root_exists(...)
  def test_materializer_rejects_stale_current_generation(...)
  def test_materializer_rejects_downgrade(...)
  def test_materializer_rejects_same_generation_with_different_manifest(...)
  def test_materializer_allows_same_generation_only_when_digest_identical_and_gate_set(...)
  def test_materializer_rejects_trust_root_change_without_rotation_gate(...)
  def test_materializer_allows_trust_root_rotation_only_with_current_and_new_digests(...)
  def test_advisory_snapshot_never_authorizes_stale_locked_cas(...)
  def test_locked_cas_runs_after_stage_validation_and_immediately_before_journal(...)
  ```

- [ ] **Step 2: Run RED.**

  Expected: policy gaps fail.

- [ ] **Step 3: Implement policy enforcement.**

  Implement the advisory snapshot as a non-authoritative preflight. Implement the locked snapshot with parent fd and final component name, using the descriptor root reader and shared signed-state validator. The locked CAS must run after bundle verification and stage validation, under the exclusive lock, immediately before writing the journal. Snapshot parsing must reuse the same active/trust/manifest verification logic, but it should return content-free unavailable state to public callers.

- [ ] **Step 4: Run GREEN.**

  ```bash
  PYTHONPATH=apps/edge/src:packages/contracts/src pytest tests/unit/edge/test_local_inference_materializer.py -q -k 'generation or trust_root or downgrade or reinstall'
  ```

  Expected: all pass.

- [ ] **Step 5: Commit.**

  ```bash
  git add apps/edge/src/tuntun_edge/local_inference/materializer.py tests/unit/edge/test_local_inference_materializer.py
  git commit -m "feat(edge): enforce local inference generation CAS"
  ```

## Task 5: Operator CLI

**Files:**

- Create: `apps/edge/src/tuntun_edge/cli/local_inference.py`
- Modify: `apps/edge/src/tuntun_edge/cli/main.py`
- Create: `tests/unit/edge/test_edge_local_inference_cli.py`
- Modify if needed: `tests/unit/edge/test_edge_cli_commissioning.py`

**Interfaces:**

- Produces:
  - `tuntun-edge local-inference verify-bundle`
  - `tuntun-edge local-inference materialize`

- [ ] **Step 1: Write RED CLI tests.**

  ```python
  def test_local_inference_verify_bundle_emits_content_minimized_json(tmp_path: Path, capsys):
      bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)
      assert main([
          "local-inference", "verify-bundle",
          "--bundle", str(bundle_path),
          "--trust-key-sha256", expected.trust_key_sha256,
      ]) == 0
      payload = json.loads(capsys.readouterr().out)
      assert payload["materialized"] is False
      assert payload["network"] == "not_used"
      assert payload["runtime_loaded"] == "not_run"
      assert payload["model_quality_claim"] == "not_made"
  ```

  ```python
  def test_local_inference_materialize_requires_explicit_mutation_gate(tmp_path: Path, capsys):
      bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)
      assert main([
          "local-inference", "materialize",
          "--bundle", str(bundle_path),
          "--install-root", str(tmp_path / "root"),
          "--trust-key-sha256", expected.trust_key_sha256,
          "--expect-current-generation", "none",
      ]) == 65
  ```

  ```python
  def test_verify_bundle_never_writes_install_root(
      tmp_path: Path,
      monkeypatch: pytest.MonkeyPatch,
      capsys: pytest.CaptureFixture[str],
  ) -> None:
      bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)
      install_root = tmp_path / "must-not-exist"
      monkeypatch.setattr(local_inference_cli, "DEFAULT_INSTALL_ROOT", install_root)
      assert main([
          "local-inference", "verify-bundle",
          "--bundle", str(bundle_path),
          "--trust-key-sha256", expected.trust_key_sha256,
      ]) == 0
      assert not install_root.exists()

  def test_local_inference_cli_rejection_is_content_free(tmp_path: Path, capsys):
      bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)
      assert main([
          "local-inference", "verify-bundle",
          "--bundle", str(bundle_path),
          "--trust-key-sha256", "0" * 64,
      ]) == 70
      captured = capsys.readouterr()
      assert captured.out == ""
      assert captured.err == "local-inference-materializer-rejected\n"
      assert str(bundle_path) not in captured.err
      assert expected.trust_key_sha256 not in captured.err

  def test_local_inference_cli_keyboard_interrupt_returns_130_content_free(
      tmp_path: Path,
      monkeypatch: pytest.MonkeyPatch,
      capsys: pytest.CaptureFixture[str],
  ) -> None:
      bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)
      monkeypatch.setattr(local_inference_cli, "verify_local_inference_bundle", raise_keyboard_interrupt)
      assert main([
          "local-inference", "verify-bundle",
          "--bundle", str(bundle_path),
          "--trust-key-sha256", expected.trust_key_sha256,
      ]) == 130
      assert capsys.readouterr().err == "local-inference-materializer-rejected\n"
  ```

- [ ] **Step 2: Run RED.**

  Expected: command missing.

- [ ] **Step 3: Implement CLI.**

  Requirements:

  - Use Typer subgroup with `no_args_is_help=True` and `add_completion=False`.
  - Define `DEFAULT_INSTALL_ROOT = Path("/opt/tuntun/edge/local-inference")` in the CLI module so tests can monkeypatch it and prove verify-only commands do not write.
  - Validate absolute bundle and install-root paths.
  - `verify-bundle` performs no writes.
  - `materialize` requires `--approve-local-state-mutation`.
  - Tests must never rely on or mutate `/opt/tuntun/edge/local-inference`; all materialize tests pass a temp `--install-root` and assert the real default is untouched.
  - Catch `LocalInferenceBundleError`, `LocalInferenceMaterializerError`, `AtomicExchangeUnavailable`, and ordinary `Exception`; emit exactly `local-inference-materializer-rejected`.
  - Preserve `KeyboardInterrupt` as exit `130` with the same generic stderr.

- [ ] **Step 4: Run CLI GREEN tests.**

  ```bash
  PYTHONPATH=apps/edge/src:packages/contracts/src pytest tests/unit/edge/test_edge_local_inference_cli.py tests/unit/edge/test_edge_cli_commissioning.py -q
  ```

  Expected: all pass.

- [ ] **Step 5: Commit.**

  ```bash
  git add apps/edge/src/tuntun_edge/cli/local_inference.py apps/edge/src/tuntun_edge/cli/main.py tests/unit/edge/test_edge_local_inference_cli.py tests/unit/edge/test_edge_cli_commissioning.py
  git commit -m "feat(edge): add local inference materializer cli"
  ```

## Task 6: Loader Compatibility And End-To-End Offline Verification

**Files:**

- Modify: `tests/unit/edge/test_local_inference_materializer.py`
- Modify only if a tiny public constant/export is justified: `apps/edge/src/tuntun_edge/audio/model_adapters.py`

**Interfaces:**

- Consumes materialized root.
- Produces proof that the existing loader accepts the published layout.

- [ ] **Step 1: Write RED/compatibility tests.**

  Tests:

  - materialize a signed bundle into a temp root;
  - assert the real default `/opt/tuntun/edge/local-inference` is never opened for write during tests by injecting or passing the temp root explicitly;
  - monkeypatch `_FIXED_LOCAL_INFERENCE_ROOT` to the temp root;
  - install fake `numpy`/`onnxruntime` modules like `test_model_adapters.py`;
  - call `load_verified_local_inference_capabilities()`;
  - assert generation, manifest digest, trust digest, wake/stop/VAD model IDs, and no external surfaces.

- [ ] **Step 2: Run RED if any compatibility issue remains.**

  Expected: if earlier tasks are correct, this may already pass. If it fails, keep the fix minimal and do not loosen loader validation.

- [ ] **Step 3: Implement only necessary compatibility fix.**

  Prefer no production loader changes. If constants must be shared to avoid drift, expose a tiny public helper or duplicate constants in the materializer with tests that assert equality.

- [ ] **Step 4: Run GREEN.**

  ```bash
  PYTHONPATH=apps/edge/src:packages/contracts/src pytest tests/unit/edge/test_local_inference_materializer.py tests/unit/edge/test_model_adapters.py -q
  ```

  Expected: pass with fake runtime modules; no real ONNX runtime is required.

- [ ] **Step 5: Commit.**

  ```bash
  git add tests/unit/edge/test_local_inference_materializer.py apps/edge/src/tuntun_edge/audio/model_adapters.py
  git commit -m "test(edge): prove materialized local inference layout loads"
  ```

## Task 7: Static Verification And Documentation Notes

**Files:**

- Modify: `.superpowers/sdd/progress.md` only if this slice is accepted and the owner wants the local SDD log updated.
- Do not add model cards, model assets, or release claims in this slice.

- [ ] **Step 1: Run focused tests.**

  ```bash
  PYTHONPATH=apps/edge/src:packages/contracts/src pytest tests/unit/edge/test_local_inference_materializer.py tests/unit/edge/test_edge_local_inference_cli.py tests/unit/edge/test_edge_cli_commissioning.py tests/unit/edge/test_model_adapters.py -q
  ```

- [ ] **Step 2: Run static checks on touched files.**

  ```bash
  ruff format --check apps/edge/src/tuntun_edge/local_inference apps/edge/src/tuntun_edge/cli/local_inference.py tests/unit/edge/test_local_inference_materializer.py tests/unit/edge/test_edge_local_inference_cli.py
  ruff check apps/edge/src/tuntun_edge/local_inference apps/edge/src/tuntun_edge/cli/local_inference.py tests/unit/edge/test_local_inference_materializer.py tests/unit/edge/test_edge_local_inference_cli.py
  PYTHONPATH=apps/edge/src:packages/contracts/src mypy --strict apps/edge/src/tuntun_edge/local_inference apps/edge/src/tuntun_edge/cli/local_inference.py tests/unit/edge/test_local_inference_materializer.py tests/unit/edge/test_edge_local_inference_cli.py
  python -m py_compile apps/edge/src/tuntun_edge/local_inference/*.py apps/edge/src/tuntun_edge/cli/local_inference.py
  git diff --check
  ```

- [ ] **Step 3: Self-review.**

  Check:

  - no network imports or transports;
  - no hardware, LAN, provider, or Keychain imports;
  - no real model-quality or readiness claim in CLI output/docs;
  - no private path/detail leakage in public errors;
  - no loader loosening;
  - no final-root mutation without approval gate;
  - no nontransactional production fallback when no-replace rename or directory exchange is unavailable;
  - first install uses no-replace publish, not exchange against a missing final root;
  - update uses directory exchange, not file-by-file replacement;
  - platform rename wrappers use opened parent fds and component names only;
  - journal records parent, old-final, stage dev/inode/mode and operation kind;
  - locked CAS runs immediately before journal creation and advisory snapshot is not authoritative;
  - staged/final validation uses the shared unpacked-root signed-state validator through descriptor readers;
  - ZIP verification is bounded streaming and rejects encrypted/unsupported compression/size mismatch/overflow cases;
  - all temp names are bounded and cleanup only deletes paths whose identities match journal/stage records.

- [ ] **Step 4: Commit.**

  ```bash
  git add apps/edge/src/tuntun_edge/local_inference apps/edge/src/tuntun_edge/cli/local_inference.py apps/edge/src/tuntun_edge/cli/main.py tests/unit/edge/test_local_inference_materializer.py tests/unit/edge/test_edge_local_inference_cli.py tests/unit/edge/test_edge_cli_commissioning.py
  git commit -m "feat(edge): materialize offline local inference bundles"
  ```

## Explicit External Opt-Ins Outside This Slice

These remain outside the local-only POC materializer:

- Creating real `hello-tuntun-v1`, `stop-tuntun-v1`, or `vad-local-v1` model assets.
- Training, converting, downloading, licensing review, notices, SBOM, model cards, calibration evidence, false-accept/false-reject claims, latency, CPU, thermal, or memory qualification.
- Installing native `onnxruntime`/`numpy` on Reachy or the target Edge host.
- Writing to `/opt/tuntun/edge/local-inference` on a real host; the CLI supports it only after explicit local mutation approval and OS permissions.
- Running integration or manual tests that touch the real `/opt/tuntun/edge/local-inference`; all automated tests must use temp roots.
- Hardware/provider/Keychain/network access.
- Reachy physical wake qualification or Phase 1 acceptance evidence.
- Production trust hierarchy beyond explicit local public-key digest pinning and optional local trust-root rotation approval.

## Design Risks

- The current loader's fixed manifest path makes file-by-file updates unsafe. First install must use atomic no-replace root publish and updates must use atomic root exchange; platforms without the required primitive must fail closed for production use.
- macOS/Linux no-replace/exchange wrappers through `ctypes` need careful testing because Python does not expose portable standard-library wrappers.
- Trust-root rotation is only operator-approved in this POC. A future production release should bind rotation to a higher-level release authority instead of relying on local digest approval.
- The materializer verifies signed bytes and layout, not native runtime availability or model quality. A successful materialization must not be treated as wake-word readiness.
- Cleaning old roots after exchange is inherently sensitive. Every cleanup must be identity-bound to the journal so a hostile rename cannot redirect deletion.

## Self-Review Of This Plan

- Spec coverage: ownership, input/output contracts, first-install/update atomicity, crash recovery, descriptor parent walks, path/mode/nlink/no-follow limits, signing/trust-root handling, loader invariants, generation CAS, CLI gate, TDD tasks, files, tests, and external opt-ins are covered.
- Reviewer defect coverage: bundle parent descriptor walk and before/after revalidation are in Bundle Contract and Task 1 tests; first-install post-publish recovery is in Atomicity and Task 3 crash tests; trusted root-owned ancestors versus Edge-euid-owned loader state is in Global Constraints, Atomicity, and Task 2/3 tests.
- Placeholder scan: no placeholder markers are left.
- Scope check: the plan builds one local-only Edge materializer/verifier. It deliberately excludes model acquisition, native runtime installation, and physical qualification.
- Ambiguity resolved: production first install requires descriptor-based atomic no-replace publish; production update requires descriptor-based atomic directory exchange; unsupported platforms fail closed rather than performing a two-file active/manifest update.
