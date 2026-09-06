# Phase 1 Release Task 5 final review: 4c5b6d9

Worktree: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/phase1-task5-release-evidence`
Branch: `feat/phase1-task5-release-evidence`
Range reviewed: `e1b8197866ff310b5c48797d193651c1c29e4f0e..4c5b6d91297dd4ab2051fbdf56e1b8614d27af56`

## Verdicts

SPEC COMPLIANCE: approved

TASK QUALITY: approved

No blocking spec or quality findings were found in the reviewed range. The four findings from `.superpowers/sdd/release-task5-rereview-e1b8197.md` are materially repaired by `3620e813180cf904712549b3507d37d50b4fa219`, and the evidence report commit `4c5b6d91297dd4ab2051fbdf56e1b8614d27af56` accurately summarizes those repairs.

## Inputs read completely

- `.superpowers/sdd/task-5-brief.md`
- `.superpowers/sdd/release-task5-rereview-e1b8197.md`
- `.superpowers/sdd/release-task5-repair2-report.md`
- `.superpowers/sdd/review-e1b8197..4c5b6d9.diff`

I also inspected live code and tests in the touched high-risk files:

- `scripts/collect_target_runtime.py`
- `scripts/run_release_ceremony.py`
- `scripts/verify_release_evidence.py`
- `scripts/qualify_release_artifacts.py`
- `scripts/collect_release_evidence.py`
- `tests/release/test_release_ceremony_production.py`
- `tests/security/task5_evidence_support.py`
- `tests/security/test_supply_chain_evidence.py`
- `tests/security/test_target_collectors.py`

## Verification run

Focused regression slice:

```text
UV_CACHE_DIR=/private/tmp/tuntun-task5-final-review-uv-cache /opt/homebrew/bin/uv run pytest \
  tests/release/test_release_ceremony_production.py::test_production_runner_installs_and_verifies_exact_bytes_on_clean_target \
  tests/release/test_release_ceremony_production.py::test_production_packet_capture_runs_around_controlled_turn_and_reaps \
  tests/release/test_release_ceremony_production.py::test_production_unexpected_endpoint_count_reconciles_raw_runtime_facts \
  tests/security/test_target_collectors.py::test_target_collector_executes_real_process_dns_socket_and_packet_sources \
  tests/security/test_supply_chain_evidence.py::test_standalone_verifier_rejects_semantically_unqualified_subordinate_qualification \
  -q -o cache_dir=/private/tmp/tuntun-task5-final-review-pytest-cache \
  --basetemp=/private/tmp/tuntun-task5-final-review-basetemp
```

Result:

```text
9 passed, 1 warning in 18.15s
```

Diff hygiene:

```text
git diff --check e1b8197866ff310b5c48797d193651c1c29e4f0e..4c5b6d91297dd4ab2051fbdf56e1b8614d27af56
```

Result: passed with no output.

Literal secret scan over changed files:

```text
rg -n "BEGIN (RSA|OPENSSH|EC|PRIVATE)|sk-[A-Za-z0-9]|AKIA[0-9A-Z]{16}|password\\s*=|api[_-]?key\\s*=|secret\\s*=" \
  .superpowers/sdd/release-task5-repair2-report.md \
  scripts/collect_target_runtime.py scripts/run_release_ceremony.py scripts/verify_release_evidence.py \
  tests/release/test_release_ceremony_production.py tests/security/task5_evidence_support.py \
  tests/security/test_supply_chain_evidence.py tests/security/test_target_collectors.py
```

Result: no credential material found; only the word `Task` in the repair report heading matched the broad `sk-...` shape.

## Required repair-point review

### Real clean-target exact-byte install/verify

Status: repaired.

Evidence:

- `ProductionReleaseRunner.require_clean_uncommissioned_target()` still fails if `runtime_root` or `config_root` exists (`scripts/run_release_ceremony.py:923-925`).
- `_open_evidence_pending_inputs()` reopens the signed qualification and commissioning envelopes, checks the expected qualification-envelope hash, validates qualified artifacts against the promoted candidate directory, and verifies the commissioning receipt binds the same qualification hash (`scripts/run_release_ceremony.py:944-976`).
- `install_evidence_pending_exact_bytes()` now requires the physical gate, refuses non-clean runtime/config roots, copies regular candidate files into a temporary runtime release, writes a canonical installed-release manifest, creates `runtime/current`, provisions evidence-pending core TLS material, atomically renames temp roots into place, and immediately verifies the installation (`scripts/run_release_ceremony.py:1090-1131`).
- `_verify_evidence_pending_install()` checks the current release link, installed manifest, installed tree excluding `release-manifest.json`, target marker, per-artifact digest/size, and installed core-leaf fingerprint (`scripts/run_release_ceremony.py:1053-1088`).
- `verify_evidence_pending_install()` reopens the signed inputs again before verification (`scripts/run_release_ceremony.py:1133-1150`).
- `require_evidence_pending_install()` verifies the target marker and compares installed files to the qualified role paths before security collection proceeds (`scripts/run_release_ceremony.py:1155-1180`).

Test quality:

- `test_production_runner_installs_and_verifies_exact_bytes_on_clean_target` checks real file installation, manifest binding, core certificate creation, and tamper rejection (`tests/release/test_release_ceremony_production.py:489-571`).
- The test is not tautological: it compares installed bytes against the qualification payload paths and then mutates an installed file to verify failure.

### Bounded tcpdump starts before controlled turn and is reaped without masking errors

Status: repaired.

Evidence:

- `_start_packet_capture()` uses executor `popen` when available, otherwise `subprocess.Popen(..., shell=False, stdin=DEVNULL, stdout=PIPE, stderr=PIPE, text=True)` (`scripts/run_release_ceremony.py:533-545`).
- `packet_header_observation()` starts the process before yielding, so the controlled turn runs while the capture process is live (`scripts/run_release_ceremony.py:570-579`).
- `_stop_packet_capture()` terminates, waits with `PACKET_CAPTURE_SHUTDOWN_SECONDS`, kills on timeout, decodes stdout/stderr safely, bounds both streams at `PACKET_CAPTURE_MAX_BYTES`, and reports non-signal failures (`scripts/run_release_ceremony.py:547-568`).
- The context manager preserves body exceptions and raises cleanup errors only when the body did not already fail (`scripts/run_release_ceremony.py:580-595`).
- `collect_target_runtime()` wraps `runner.run_content_free_controlled_turn()` inside `runner.packet_header_observation(PACKET_FACT_COMMAND)` and reads only `observation.stdout` after the context exits (`scripts/collect_target_runtime.py:276-278`).

Test quality:

- `test_production_packet_capture_runs_around_controlled_turn_and_reaps` asserts event order: start, controlled turn, terminate, communicate with the configured timeout (`tests/release/test_release_ceremony_production.py:611-641`).
- This covers the prior production hang regression because the fake process is live inside the context and executor `.run()` is never called for tcpdump.

### Unexpected endpoint count derives from raw facts

Status: repaired.

Evidence:

- `collect_target_runtime()` passes the raw process/DNS/listener/socket/packet fact map into `runner.unexpected_endpoint_count(..., raw_facts=raw)` (`scripts/collect_target_runtime.py:273-299`).
- `ProductionTargetRuntimeCollector.unexpected_endpoint_count()` derives a unique unexpected endpoint set from DNS nameservers, listener endpoints, socket remote endpoints, and packet-egress destination endpoints (`scripts/run_release_ceremony.py:608-626`).
- The production parser no longer returns a hard-coded zero.

Test quality:

- `test_target_collector_executes_real_process_dns_socket_and_packet_sources` now asserts the endpoint reconciler receives all raw fact roles (`tests/security/test_target_collectors.py:19-27`).
- `test_production_unexpected_endpoint_count_reconciles_raw_runtime_facts` provides DNS, listener, socket, and packet raw facts and expects three unique unexpected endpoints (`tests/release/test_release_ceremony_production.py:644-681`).
- This is not tautological: the expected value is derived from deliberately overlapping raw public endpoints, so duplicate counting and fixed-zero implementations would fail.

### Standalone bundle verification rejects empty/incomplete qualification and checks roles, Reachy sidecars, paths, digests, sizes, reproducibility

Status: repaired.

Evidence:

- `_validate_artifacts()` requires non-empty bounded artifact inventory, exact `QUALIFIED_DISTRIBUTABLE_ROLES`, the three Reachy package roles, unique roles, unique paths, safe relative paths, SHA-256 digest shape, and bounded non-negative sizes (`scripts/qualify_release_artifacts.py:183-203`).
- `open_qualified_artifacts()` still verifies artifact bytes and sizes against a safe root using no-follow path traversal and frozen file reads (`scripts/qualify_release_artifacts.py:233-267`).
- `verify_security_evidence_bundle()` now opens the subordinate qualification envelope and calls `_assert_security_payload_matches_qualification()` before target receipt verification (`scripts/verify_release_evidence.py:557-574`).
- `_qualified_artifacts_from_payload()` applies `_validate_artifacts()` and verifies the qualification reproducibility manifest hash over canonical artifacts (`scripts/verify_release_evidence.py:491-507`).
- `_assert_security_payload_matches_qualification()` requires security-envelope non-qualification artifacts to match the subordinate qualification artifact records exactly and requires the reproducibility block to match exactly (`scripts/verify_release_evidence.py:510-529`).

Test quality:

- `test_standalone_verifier_rejects_semantically_unqualified_subordinate_qualification` signs a forged subordinate qualification envelope and a consistently re-bound security envelope, then verifies rejection for empty artifacts, missing Reachy sidecar, duplicate path, digest mismatch, and size mismatch (`tests/security/test_supply_chain_evidence.py:373-440`).
- This is a good non-tautological regression: it replays the prior exploit shape by keeping signatures and high-level hashes internally consistent while mutating semantic qualification content.

## Findings

No blocking findings.

### SPEC findings

None.

### QUALITY findings

None.

## Residual risks and follow-ups

- The focused review did not rerun the broad Task 5 suite. I relied on `.superpowers/sdd/release-task5-repair2-report.md` for the documented broad-suite evidence and reran the focused high-risk regression slice above.
- The real physical ceremony was not executed in this review because it requires the physical Mac target, Keychain-backed signers, scanner identities, and tcpdump privilege. This review validates the production code paths and fake-backed regressions.
- Packet stdout/stderr are bounded after `communicate()` returns, not streamed with an incremental hard cap (`scripts/run_release_ceremony.py:547-564`). That is acceptable for this controlled-turn path, but a future longer capture should enforce streaming caps.
- Endpoint policy is intentionally narrow and hard-coded in this change (`scripts/run_release_ceremony.py:74-76`, `scripts/run_release_ceremony.py:334-355`). If the allowed production listener/DNS/egress policy evolves, update the allowlist and add raw-fact tests in the same change.
- Standalone bundle verification checks subordinate qualification artifact records and reproducibility semantics, but it cannot check actual artifact bytes unless a verifier also has an artifact root. The official `run_release_ceremony.py verify` path does call `open_qualified_artifacts()` against the candidate directory (`scripts/run_release_ceremony.py:1689-1695`).

## Final assessment

The reviewed range satisfies the Task 5 brief for the previously blocked repair points and is fit to integrate, subject to the residual operational caveats above.
