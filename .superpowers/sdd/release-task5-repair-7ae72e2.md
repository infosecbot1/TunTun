# Phase 1 Release Task 5 repair report

Repair branch: `phase1-task5-release-evidence`

Repair code commit: `7ae72e231c67502acbe06509852e955051de88cc`

Scope read before repair:

- Complete rejected-candidate review:
  `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/phase1-integration/.superpowers/sdd/release-task5-review-b6ad71c.md`
- Global constraints and complete Task 5 section, lines 5314-6519:
  `docs/superpowers/plans/2026-08-27-tuntun-phase1-release-execution.md`

## Findings repaired

1. **Checked-in Make/CI release gates were placeholders.**
   `security-scan`, `sbom`, `license-check`, `listener-scan`, `egress-scan`,
   `fuzz`, `qualify-release-artifacts`, and `verify-release-evidence` now
   invoke real scanners/ceremony commands rather than pytest-only placeholders.
   Release remains manual through `workflow_dispatch`; no tag or publication
   path was added.

2. **Production release ceremony objects were missing.**
   Added `scripts/run_release_ceremony.py` with concrete subprocess-backed
   release runner, target-runtime collector, and LAN/outer network scanners.
   Commands are executed with fixed argv and `shell=False`. The ceremony builds
   two qualification snapshots, compares exact tree manifests, promotes only
   byte-identical snapshots into `dist/release-candidate`, and verifies promoted
   bytes before any upload-capable workflow step can consume them.

3. **Required release gates were not actually executed.**
   Make targets and the production runner now execute the required vulnerability,
   secret, SAST, SBOM, license, model-manifest, private-data, listener, egress,
   and property-fuzz commands. Local missing tools or missing physical inventory
   now fail closed instead of being simulated.

4. **Signer registry allowed placeholder material.**
   `SignerRegistry.load` now rejects invalid Ed25519 public-key length and
   placeholder-looking public-key material. Added `ReleaseEvidenceKeySpec`,
   Keychain signer registry provisioning/rotation, key-role/purpose validation,
   Keychain service/account registry binding, and binding verification. The
   checked-in registry contains public keys only; no private signing seed was
   committed.

5. **Standalone verification did not reopen subordinate envelopes.**
   Added `SignedReleaseEvidenceBundle` and `verify_security_evidence_bundle`.
   The verifier reopens the signed qualification envelope, target commissioning
   envelope, all three collection requests, and all three target receipts, then
   rechecks cryptographic hashes, brackets, run/request/nonces, role ordering,
   qualification hash, target receipt identity, and config/candidate bindings.
   The CLI supports complete subordinate bundle arguments and rejects partial
   bundle input.

6. **Collectors/scanners accepted already-opened commissioning payloads.**
   `collect_target_runtime` and `scan_target` now accept signed commissioning
   envelopes and schemas, reopen them through `open_signed_evidence` at the
   collector/scanner boundary, and authenticate scanner/target evidence identity
   from that verified envelope.

7. **Qualified-artifact verification could traverse through symlinked parents.**
   `open_qualified_artifacts` now hashes files through descriptor-based
   beneath-root traversal with `O_NOFOLLOW`, parent directory fd opens, regular
   file checks, and post-read identity checks. Added an adversarial symlinked
   parent test. Release ceremony CLI paths are also resolved root-relative and
   rejected if outside the release root.

## RED evidence

Baseline focused suite before repair passed, showing the rejected candidate was
not caught by existing tests:

```text
uv run pytest tests/security/test_release_qualification.py tests/security/test_supply_chain_evidence.py tests/security/test_target_host_evidence.py tests/security/test_target_collectors.py tests/security/test_evidence_signature.py tests/release/test_reproducible_build.py -q
104 passed, 1 warning in 21.63s
```

Failing tests were then added for the rejected findings. The focused RED command
failed as intended:

```text
uv run pytest tests/ci/test_release_task5_targets.py \
  tests/security/test_evidence_signature.py::test_signer_registry_rejects_placeholder_public_key_material \
  tests/security/test_evidence_signature.py::test_keychain_signer_provisioning_writes_bound_non_placeholder_registry \
  tests/security/test_target_collectors.py::test_runtime_collector_has_no_candidate_or_caller_fact_payload_seam \
  tests/security/test_supply_chain_evidence.py::test_standalone_verifier_reopens_every_subordinate_signed_envelope \
  tests/release/test_release_ceremony_production.py \
  tests/release/test_reproducible_build.py::test_qualified_artifact_reopen_rejects_symlinked_parent_directory -q
9 failed, 1 warning
```

The failures covered pytest-only Make targets, missing release ceremony module,
placeholder signer acceptance, missing Keychain provisioning API, collectors
accepting caller-opened commissioning dicts, missing subordinate envelope bundle
verification, and symlinked-parent artifact traversal.

## GREEN evidence

Final focused repair suite:

```text
uv run pytest tests/ci/test_release_task5_targets.py \
  tests/security/test_evidence_signature.py::test_signer_registry_rejects_placeholder_public_key_material \
  tests/security/test_evidence_signature.py::test_keychain_signer_provisioning_writes_bound_non_placeholder_registry \
  tests/security/test_target_collectors.py::test_runtime_collector_has_no_candidate_or_caller_fact_payload_seam \
  tests/security/test_supply_chain_evidence.py::test_standalone_verifier_reopens_every_subordinate_signed_envelope \
  tests/release/test_release_ceremony_production.py \
  tests/release/test_reproducible_build.py::test_qualified_artifact_reopen_rejects_symlinked_parent_directory -q
12 passed, 1 warning in 1.01s
```

Broad Task 5 suite on the final code was run and reached the full test set, but
one fixture write failed because `/private/tmp` ran out of space:

```text
uv run pytest tests/ci/test_workflow_policy.py tests/ci/test_release_task5_targets.py \
  tests/security/test_private_data_scanner.py tests/security/test_evidence_signature.py \
  tests/security/test_release_qualification.py tests/security/test_supply_chain_evidence.py \
  tests/security/test_target_host_evidence.py tests/security/test_target_collectors.py \
  tests/release/test_reproducible_build.py tests/release/test_release_ceremony_production.py \
  -q -o cache_dir=/private/tmp/tuntun-task5-repair-wide-cache \
  --basetemp=/private/tmp/tuntun-task5-repair-wide-basetemp
1 failed, 297 passed, 1 warning in 1285.45s
```

Failure was not semantic; it was:

```text
OSError: [Errno 28] No space left on device:
/private/tmp/tuntun-task5-repair-wide-basetemp/.../dist/python_sbom.txt
```

After deleting only the generated broad-suite temp dirs, the failed
parametrized verifier group passed:

```text
uv run pytest tests/security/test_supply_chain_evidence.py::test_security_evidence_verifier_rejects_schema_valid_incomplete_payload \
  --basetemp=/private/tmp/tuntun-task5-repair-rerun-basetemp \
  -o cache_dir=/private/tmp/tuntun-task5-repair-rerun-cache -q
6 passed, 1 warning in 17.38s
```

Earlier broad run before the final parser/type hardening also completed cleanly:

```text
295 passed, 1 warning in 1502.72s (0:25:02)
```

Static/type/policy gates:

```text
uv run ruff check scripts/evidence.py scripts/qualify_release_artifacts.py scripts/collect_target_runtime.py scripts/run_network_vantage_scan.py scripts/collect_release_evidence.py scripts/verify_release_evidence.py scripts/run_release_ceremony.py tests/ci/test_release_task5_targets.py tests/security/test_evidence_signature.py tests/security/test_target_collectors.py tests/security/test_supply_chain_evidence.py tests/security/task5_evidence_support.py tests/release/test_reproducible_build.py tests/release/test_release_ceremony_production.py
All checks passed!
```

```text
uv run mypy scripts/evidence.py scripts/qualify_release_artifacts.py scripts/collect_target_runtime.py scripts/run_network_vantage_scan.py scripts/collect_release_evidence.py scripts/verify_release_evidence.py scripts/run_release_ceremony.py
Success: no issues found in 7 source files
```

```text
make typecheck
Success: no issues found in 289 source files
pnpm --filter @tuntun/admin typecheck
tsc --noEmit
```

```text
git diff --check
PASS
```

Release evidence policy checks:

```text
uv run python scripts/verify_release_evidence.py check-schemas --schema-root security/schemas --registry security/evidence-signers-v1.json
release evidence check-schemas: PASS
```

```text
uv run python scripts/verify_release_evidence.py check-tool-versions --tool-versions security/tool-versions-v1.json
release evidence check-tool-versions: PASS
```

```text
uv run python scripts/verify_release_evidence.py check-license-policy --policy security/license-policy-v1.yaml
release evidence check-license-policy: PASS
```

```text
uv run python scripts/verify_private_data.py . dist var
private-data scan: PASS
```

```text
uv run python scripts/check_model_manifest.py models/manifest.yaml
model manifest: PASS
```

Checked-in Make gates that passed locally:

```text
make model-manifest-check
model manifest: PASS
```

```text
make fuzz
2 passed, 1 warning in 3.89s
```

Checked-in Make gates that executed real commands and failed closed in this
sandbox/local toolchain:

```text
make security-scan
uv run pip-audit
error: Failed to spawn: `pip-audit`
Caused by: No such file or directory (os error 2)
```

```text
make sbom
uv run cyclonedx-py environment --output-file dist/release-candidate/security/python-sbom.cdx.json
error: Failed to spawn: `cyclonedx-py`
Caused by: No such file or directory (os error 2)
```

```text
make license-check
uv run pip-licenses --format=json --output-file dist/release-candidate/security/python-licenses.json
error: Failed to spawn: `pip-licenses`
Caused by: No such file or directory (os error 2)
```

```text
make listener-scan
<network>: inventory-incomplete: service-owner-unresolved
network-surface: INCOMPLETE
```

```text
make egress-scan
<network>: inventory-incomplete: service-owner-unresolved
network-surface: INCOMPLETE
```

Release ceremony physical gates:

```text
uv run python scripts/run_release_ceremony.py qualify --root . --version 0.1.0-beta.1 --source-date-epoch 1777777777 --candidate-dir dist/release-candidate --schema-root security/schemas --signer-registry security/evidence-signers-v1.json
release ceremony qualify: FAIL: physical release ceremony gate is closed: set TUNTUN_RELEASE_PHYSICAL_CEREMONY=1 only on the owner-approved Keychain target
```

```text
make verify-release-evidence
release ceremony verify: FAIL: release candidate directory empty
```

These failures are intentional fail-closed outcomes in the current sandbox:
there is no approved physical release ceremony, no constructed
`dist/release-candidate`, no provisioned Keychain/private signing seeds, no
owner-approved target evidence identity, and the local security toolchain lacks
several external scanners.

## Residual physical/external gates

No success was fabricated for these:

- Provision the release Keychain seeds on the owner-approved macOS target using
  the exact `default_release_evidence_key_specs()` bindings, then verify the
  public registry with `verify_keychain_signer_registry_binding`.
- Run the physical ceremony only with `TUNTUN_RELEASE_PHYSICAL_CEREMONY=1` on
  that approved target.
- Provide exact Reachy package artifacts through `TUNTUN_REACHY_PACKAGE`,
  `TUNTUN_REACHY_PACKAGE_SHA256`, and `TUNTUN_REACHY_PACKAGE_MANIFEST`.
- Run the full external scanner toolchain in a release environment that has
  `pip-audit`, `gitleaks`, `bandit`, `semgrep`, `cyclonedx-py`,
  `cyclonedx-npm`, `pip-licenses`, and pnpm license/audit support installed and
  pinned by the recorded tool policy.
- Run listener/egress scans where service owner inventory is resolvable and the
  expected listener/egress state exists.
- Run LAN and outer `nmap` scans from commissioned scanner identities against
  the owner-approved target.

## Hygiene

- `README.md` was not touched.
- No tag, publication, push, integration, or other worktree mutation was
  performed.
- Ignored verification artifacts (`node_modules`, caches, `.venv`, pytest/mypy
  caches) were left ignored and untracked; generated `/private/tmp` pytest dirs
  and empty `dist/release-candidate` were removed after use.
