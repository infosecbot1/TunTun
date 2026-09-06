# Phase 1 Release Task 5 repair 2 report

Repair branch: `feat/phase1-task5-release-evidence`

Repair code commit: `3620e813180cf904712549b3507d37d50b4fa219`

Review repaired: `.superpowers/sdd/release-task5-rereview-e1b8197.md`

Task brief checked: `.superpowers/sdd/task-5-brief.md`

## Findings repaired

1. **Evidence-pending install hooks were physical-gate no-ops.**
   `ProductionReleaseRunner.install_evidence_pending_exact_bytes()` now opens the
   signed qualification and commissioning envelopes, verifies the expected
   qualification-envelope hash, qualifies the signed artifact inventory against
   the promoted candidate directory, copies the candidate bytes into a clean
   runtime release directory, writes a canonical installed-release manifest,
   creates `runtime/current`, provisions evidence-pending core TLS material, and
   writes a canonical target-side install marker.

   `verify_evidence_pending_install()` now reopens the same signed inputs and
   verifies the installed symlink, manifest, copied tree bytes, qualified
   artifact SHA-256/size records, target/qualification marker, and core-leaf
   certificate fingerprint. `require_evidence_pending_install()` now verifies the
   target marker and compares installed files to the qualified role paths before
   security evidence collection proceeds.

2. **Packet header observation blocked before the controlled turn.**
   `ProductionTargetRuntimeCollector.packet_header_observation()` now starts
   tcpdump with `Popen`, yields while capture is running, then terminates and
   reaps the process with a bounded timeout. It accepts expected SIGTERM/SIGINT
   shutdown, preserves body exceptions, and bounds captured stdout/stderr.

3. **Unexpected endpoint count was hard-coded to zero.**
   `collect_target_runtime()` now passes raw process/DNS/listener/socket/packet
   facts into endpoint reconciliation. The production collector derives a unique
   unexpected endpoint set from observed DNS nameservers, listeners, active
   sockets, and packet-egress headers instead of signing a fixed clean count.

4. **Standalone bundle verification trusted a signed but semantically invalid
   subordinate qualification manifest.**
   `verify_security_evidence_bundle()` now reopens the signed qualification
   envelope and semantically qualifies its artifact set: complete qualified role
   coverage, Reachy package sidecar coverage, unique paths, valid paths, digest
   and size fields, and reproducibility manifest binding. It then requires the
   security envelope's non-qualification artifact inventory and reproducibility
   block to match the subordinate qualification payload exactly.

## RED evidence

The new regressions were added before production changes. The focused RED run
failed as expected:

```text
UV_CACHE_DIR=/private/tmp/tuntun-task5-repair3-uv-cache uv run pytest \
  tests/release/test_release_ceremony_production.py::test_production_runner_installs_and_verifies_exact_bytes_on_clean_target \
  tests/release/test_release_ceremony_production.py::test_production_packet_capture_runs_around_controlled_turn_and_reaps \
  tests/release/test_release_ceremony_production.py::test_production_unexpected_endpoint_count_reconciles_raw_runtime_facts \
  tests/security/test_target_collectors.py::test_target_collector_executes_real_process_dns_socket_and_packet_sources \
  tests/security/test_supply_chain_evidence.py::test_standalone_verifier_rejects_semantically_unqualified_subordinate_qualification \
  -q -o cache_dir=/private/tmp/tuntun-task5-repair3-pytest-cache \
  --basetemp=/private/tmp/tuntun-task5-repair3-basetemp
9 failed
```

The failures covered the missing clean-target install/link/verify behavior,
synchronous packet capture, endpoint-count raw-fact bypass, and standalone
acceptance of forged subordinate qualification artifact sets.

## GREEN evidence

Focused repair regression suite after the final test tightening:

```text
UV_CACHE_DIR=/private/tmp/tuntun-task5-repair3-uv-cache /opt/homebrew/bin/uv run pytest \
  tests/release/test_release_ceremony_production.py::test_production_runner_installs_and_verifies_exact_bytes_on_clean_target \
  tests/release/test_release_ceremony_production.py::test_production_packet_capture_runs_around_controlled_turn_and_reaps \
  tests/release/test_release_ceremony_production.py::test_production_unexpected_endpoint_count_reconciles_raw_runtime_facts \
  tests/security/test_target_collectors.py::test_target_collector_executes_real_process_dns_socket_and_packet_sources \
  tests/security/test_supply_chain_evidence.py::test_standalone_verifier_rejects_semantically_unqualified_subordinate_qualification \
  -q -o cache_dir=/private/tmp/tuntun-task5-repair3-pytest-cache \
  --basetemp=/private/tmp/tuntun-task5-repair3-basetemp-focused-final
9 passed, 1 warning in 19.57s
```

Broader Task 5 suite excluding the private-data scanner module that needs a
non-sandbox Unix socket fixture:

```text
UV_CACHE_DIR=/private/tmp/tuntun-task5-repair3-uv-cache uv run pytest \
  tests/security/test_evidence_signature.py tests/security/test_supply_chain_evidence.py \
  tests/security/test_target_host_evidence.py tests/security/test_target_collectors.py \
  tests/security/test_release_qualification.py tests/release/test_reproducible_build.py \
  tests/release/test_release_ceremony_production.py tests/ci/test_workflow_policy.py \
  tests/ci/test_release_task5_targets.py \
  -q -o cache_dir=/private/tmp/tuntun-task5-repair3-pytest-cache \
  --basetemp=/private/tmp/tuntun-task5-repair3-basetemp-broad-final
198 passed, 1 warning in 103.63s
```

Full broader Task 5 suite including `tests/security/test_private_data_scanner.py`
was also run. It reached the full suite and had one sandbox-only fixture failure:

```text
312 passed, 1 failed, 1 warning
tests/security/test_private_data_scanner.py::test_unignored_special_entry_missing_from_git_inventory_blocks[socket]
PermissionError: [Errno 1] Operation not permitted
```

The exact private-data socket regression was rerun with the required sandbox
escalation and passed:

```text
UV_CACHE_DIR=/private/tmp/tuntun-task5-repair3-uv-cache uv run pytest \
  tests/security/test_private_data_scanner.py::test_unignored_special_entry_missing_from_git_inventory_blocks \
  --basetemp=/private/tmp/tuntun-task5-repair3-basetemp-private-rerun \
  -q -o cache_dir=/private/tmp/tuntun-task5-repair3-pytest-cache
2 passed, 1 warning in 53.89s
```

Ruff:

```text
UV_CACHE_DIR=/private/tmp/tuntun-task5-repair3-uv-cache /opt/homebrew/bin/uv run ruff check .
All checks passed!
```

Mypy script slice:

```text
UV_CACHE_DIR=/private/tmp/tuntun-task5-repair3-uv-cache /opt/homebrew/bin/uv run mypy \
  scripts/evidence.py scripts/qualify_release_artifacts.py scripts/collect_target_runtime.py \
  scripts/run_network_vantage_scan.py scripts/collect_release_evidence.py \
  scripts/verify_release_evidence.py scripts/run_release_ceremony.py
Success: no issues found in 7 source files
```

Private-data scan:

```text
TUNTUN_PRIVATE_DATA_GIT_TIMEOUT_SECONDS=300 \
UV_CACHE_DIR=/private/tmp/tuntun-task5-repair3-uv-cache \
/opt/homebrew/bin/uv run python scripts/verify_private_data.py .
private-data scan: PASS
```

Whitespace check:

```text
git diff --check
PASS
```

## Notes

- No merge or publish action was performed.
- The final private-data scan needed the scanner's documented maximum git
  inventory timeout (`300s`) in this worktree. The default-timeout retry failed
  with `git-inventory-timeout`; the extended scan completed cleanly.
