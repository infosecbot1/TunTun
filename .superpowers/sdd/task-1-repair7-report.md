# Task 1 repair 7 report

Branch: `feat/phase1-task1-preflight`
Rejected base: `f5e8f2e26ed1328f169b40eb3431883e1f3d8776`

## Scope

- Repaired P0 clean-bootstrap owner authority so production no longer accepts a marker/caller-supplied trust hint. `production_clean_bootstrap_preflight()` now opens a bound external owner credential, verifies it is current, matched to the owner kit, and backed by the same target-held P-256 key before any clean-bootstrap command is opened.
- Repaired P1 release-candidate manifest trust. Python and native bootstrap now require a purpose-separated Ed25519 signature over exact canonical manifest payload bytes, with fixed key id and source-pinned public-key digest, before trusting candidate digests or extracting/executing anything.
- Repaired P1 Darwin initial Python handoff. The native launcher now requires the runtime manifest's `bin/python3.12` `darwin_cdhash`, spawns suspended, compares the child CodeDirectory hash with that manifest-bound value, and only then sends `SIGCONT`.
- Preserved source/packaged parity for the native bootstrap source and source-policy artifact.
- Kept the preflight branch free of Qwen/search/CW01 fixture-registry contamination.

## Key code references

- Production release-manifest signature root and external credential identifiers: `apps/core/src/tuntun_core/deploy/native_bootstrap.py:35`.
- Python signed manifest envelope parsing, canonical-byte binding, key-id/pinned-key check, and Ed25519 verification: `apps/core/src/tuntun_core/deploy/native_bootstrap.py:435`.
- Production external owner credential store, target signer, validity/substitution checks, and target-key sampling: `apps/core/src/tuntun_core/deploy/native_bootstrap.py:739`, `apps/core/src/tuntun_core/deploy/native_bootstrap.py:859`, `apps/core/src/tuntun_core/deploy/native_bootstrap.py:922`.
- Clean bootstrap ordering: owner kit is read, the external authority is opened, and the owner-presence challenge is sampled against the external target key before verifier/runner creation: `apps/core/src/tuntun_core/deploy/bootstrap_preflight.py:620`.
- Native signed manifest verification and exact canonical envelope comparison: `native/preflight-bootstrap/main.c:1050`.
- Native Darwin cdhash-before-`SIGCONT` handoff: `native/preflight-bootstrap/main.c:2162`, `native/preflight-bootstrap/main.c:2212`.
- Native runtime-manifest Python `darwin_cdhash` extraction requirement: `native/preflight-bootstrap/main.c:2393`.

## Hostile coverage

- External owner credential happy path plus missing/stale/substituted record failures: `tests/unit/deploy/test_native_bootstrap.py:343`.
- Clean bootstrap rejects marker-only authority before commands and rejects substituted external target signer before commands: `tests/integration/deploy/test_clean_bootstrap_preflight.py:489`, `tests/integration/deploy/test_clean_bootstrap_preflight.py:537`.
- Python manifest rejects unsigned, mutated-signature, mutated-payload, and wrong-key envelopes: `tests/unit/deploy/test_native_bootstrap.py:1013`, `tests/unit/deploy/test_native_bootstrap.py:1039`.
- Production deploy/native sources do not pin the deterministic test release signer private key's public digest: `tests/unit/deploy/test_native_bootstrap.py:1068`.
- Native manifest signature hostile cases fail before execution: `tests/unit/deploy/test_native_bootstrap.py:1430`.
- Darwin cdhash mismatch fails before `SIGCONT`/sentinel execution: `tests/unit/deploy/test_native_bootstrap.py:1467`.

## RED evidence

Representative failing tests before production changes:

```text
uv run pytest \
  tests/integration/deploy/test_clean_bootstrap_preflight.py::test_clean_bootstrap_requires_bound_external_credential_before_commands \
  tests/integration/deploy/test_clean_bootstrap_preflight.py::test_clean_bootstrap_requires_external_target_key_sampler_match_before_commands \
  tests/unit/deploy/test_native_bootstrap.py::test_candidate_manifest_rejects_unsigned_release_manifest \
  tests/unit/deploy/test_native_bootstrap.py::test_candidate_manifest_rejects_release_signature_or_key_substitution \
  tests/unit/deploy/test_native_bootstrap.py::test_native_release_manifest_signature_is_verified_before_exec \
  tests/unit/deploy/test_native_bootstrap.py::test_native_darwin_rejects_python_cdhash_mismatch_before_sigcont
```

Observed expected RED failures included: marker-only authority accepted without calling `open_bound_credential`, unsigned/flat manifests still parsed as trusted payloads, native signature-hostile manifests reached later bootstrap work, and Darwin materialized Python handoff lacked a CodeDirectory check before `SIGCONT`.

## GREEN evidence

Static:

```text
.venv/bin/ruff check apps/core/src/tuntun_core/deploy/native_bootstrap.py apps/core/src/tuntun_core/deploy/bootstrap_preflight.py tests/unit/deploy/test_native_bootstrap.py tests/integration/deploy/test_clean_bootstrap_preflight.py
All checks passed!

.venv/bin/mypy apps/core/src/tuntun_core/deploy/native_bootstrap.py apps/core/src/tuntun_core/deploy/bootstrap_preflight.py
Success: no issues found in 2 source files

cc -DTUNTUN_NATIVE_BOOTSTRAP_CLOSED_STATIC_CRYPTO=1 -Wall -Wextra -Werror -fsyntax-only native/preflight-bootstrap/main.c
exit 0

cc -DTUNTUN_PREFLIGHT_BRIDGE_LIBRARY=1 -Wall -Wextra -Werror -fsyntax-only native/preflight-spawn/preflight_spawn.c
exit 0
```

Focused trust/native suite:

```text
.venv/bin/pytest tests/unit/deploy/test_native_bootstrap.py tests/integration/deploy/test_clean_bootstrap_preflight.py
75 passed, 1 warning in 104.67s
```

Post-signer-root guard slice:

```text
.venv/bin/ruff check tests/unit/deploy/test_native_bootstrap.py && \
.venv/bin/pytest \
  tests/unit/deploy/test_native_bootstrap.py::test_release_manifest_test_signer_is_not_the_production_pin \
  tests/unit/deploy/test_native_bootstrap.py::test_candidate_manifest_accepts_exact_native_launcher_binding \
  tests/unit/deploy/test_native_bootstrap.py::test_candidate_manifest_rejects_release_signature_or_key_substitution
All checks passed!
5 passed, 1 warning in 1.45s
```

Compatibility/parity/runtime slice:

```text
.venv/bin/pytest \
  tests/integration/deploy/test_preflight_runtime_build.py::test_preflight_package_resources_match_ceremony_sources \
  tests/integration/deploy/test_preflight_runtime_build.py::test_runtime_builder_rejects_source_policy_digest_mismatch \
  tests/contract/test_preflight_runtime_contract.py \
  tests/integration/deploy/test_descriptor_stable_spawn.py
31 passed, 1 skipped, 1 warning in 9.66s
```

Focused Task-1 compatibility sweep:

```text
.venv/bin/pytest \
  tests/contract/test_bootstrap_authorization_contract.py \
  tests/contract/test_host_approval_contract.py \
  tests/contract/test_preflight_runtime_contract.py \
  tests/contract/test_strict_models.py \
  tests/contract/test_v1_fixtures.py \
  tests/unit/deploy/test_host_approval.py \
  tests/unit/deploy/test_preflight.py \
  tests/unit/deploy/test_trusted_commands.py \
  tests/unit/test_cli.py \
  tests/unit/test_package_smoke.py \
  tests/security/test_listener_allowlist.py
153 passed, 1 warning in 79.06s
```

Generator/parity/diff checks:

```text
.venv/bin/python scripts/generate_contract_fixtures.py --check
exit 0

.venv/bin/python scripts/generate_schemas.py --check
exit 0

git diff --check
exit 0

cmp -s native/preflight-bootstrap/main.c apps/core/src/tuntun_core/_preflight_artifacts/native/preflight-bootstrap/main.c
exit 0

cmp -s security/phase1-preflight-source-policy-v1.json apps/core/src/tuntun_core/_preflight_artifacts/security/phase1-preflight-source-policy-v1.json
exit 0

git diff --name-only -G 'Qwen|qwen|search|SEARCH|Search|Brave|Tavily|SERP|serp|google|bing' -- .
exit 0, no output
```

Integration conflict probe:

```text
git merge-tree --write-tree feat/phase1-integration HEAD
exit 1
conflicts:
  scripts/contract_fixture_builders.py
  scripts/generate_contract_fixtures.py
  tests/contract/test_v1_fixtures.py
```

Those are the known fixture-registry/current-integration conflict surfaces. They were not resolved in this preflight repair commit because doing so would require carrying unrelated Qwen/search/CW01 generator/fixture changes into the preflight branch; the staged source/test/artifact paths above remain free of those deltas.

Hashes:

```text
a4ff9cb50348d3ecb4747b567619757291c27ed498fba58befb4983ee5a748e4  native/preflight-bootstrap/main.c
e5c81fe04674006a23fe997c81ecd87fd89e5b9f13943101603761553dd0ba35  security/phase1-preflight-source-policy-v1.json
e5c81fe04674006a23fe997c81ecd87fd89e5b9f13943101603761553dd0ba35  apps/core/src/tuntun_core/_preflight_artifacts/security/phase1-preflight-source-policy-v1.json
```

## Not counted as final evidence

An all-file runtime-build/contract/descriptor run was interrupted after `11 passed, 1 warning in 1403.45s` because the signer-root separation changed code afterward and the full runtime-build loop was materially slower than the decisive affected runtime gates above.

## Residual risk

- The actual production release-manifest signer private key is intentionally not in the repository. This branch enforces a source-pinned signer digest and fails closed unless the release ceremony supplies a manifest key matching that pin. A future production ceremony must provision/rotate that external release signer and update the pinned digest through the normal review path.
- The external owner credential authority currently composes through a narrow production credential-store/target-signer descriptor. It is ready to compose with the final passkey/current-owner service, but that service's signed local-presence/recovery integration remains outside this preflight repair.
- Non-mutating `git merge-tree --write-tree feat/phase1-integration HEAD` still reports the three fixture-registry conflicts listed above. I recommend resolving those in the integration branch or an explicit integration-prep commit, not by mixing current-integration controlled-web/Qwen fixture deltas into this preflight repair.
