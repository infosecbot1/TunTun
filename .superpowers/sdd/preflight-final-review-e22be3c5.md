# Phase 1 Preflight Final Review - e22be3c5

Candidate reviewed: `e22be3c5cbc6c13a85cc49b32cae8697c754431a`

Parent reviewed against: `856ccbdf6596b9c17c1eb56566f3252485e69716`

Branch/worktree: `feat/phase1-task1-preflight` at `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/phase1-task1-preflight`

Verdict: REJECTED

## Summary

The commit materially improves the previous failure mode by removing the production Keychain target-private-key opener and adding a native CTAP2/WebAuthn path. Static checks, type checks, local Darwin arm64 compilation/linking, source-policy hash parity, schema/fixture checks, and the focused Python suites passed.

I still cannot approve it. The new CTAP2 boundary does not yet meet the Phase 1 trust model: the clean-bootstrap verifier still trusts the owner public key and target public key supplied by the bootstrap kit before validating an independently enrolled owner credential; the CTAP2/WebAuthn target proof is over a kit-supplied prior challenge rather than a verifier-fresh challenge; the Darwin HID implementation is not yet proven or clearly correct for real FIDO CTAPHID interrupt input reports; and the branch does not merge cleanly into current `feat/phase1-integration`.

I found no P0 that demonstrates an automatic public-network or unauthenticated remote fail-open route. The blockers below are P1 because they undermine the production clean-bootstrap authority boundary or integration readiness.

External standards consulted:

- FIDO CTAP 2.3 Proposed Standard, especially CTAPHID USB HID packet/framing and INIT/CBOR behavior: <https://fidoalliance.org/specs/fido-v2.3-ps-20260226/fido-client-to-authenticator-protocol-v2.3-ps-20260226.html>
- W3C WebAuthn Level 3, especially authenticator-data flags, RP ID hash, and assertion-signature verification: <https://www.w3.org/TR/webauthn-3/>
- Apple `IOHIDDeviceGetReport` documentation for report polling behavior: <https://developer.apple.com/documentation/iokit/1588659-iohiddevicegetreport>

## Blocking Findings

### P1 - Clean bootstrap still lacks an independent enrolled owner credential trust root

Requirement checked:

- `docs/superpowers/plans/2026-08-27-tuntun-phase1-release-execution.md:83` says clean bootstrap consumes a separately ceremony-pinned owner public key, and that the verifier validates the owner-passkey/WebAuthn receipt against the already enrolled external owner credential before trusting the supplied key.
- The same line requires a fresh proof from the authorization-bound target-held P-256 key and no Tuntun managed root, Keychain item, installed manifest, CLI, LaunchAgent, DB, CA, backup record, or `tuntunctl`.

Evidence:

- `apps/core/src/tuntun_core/deploy/native_bootstrap.py:1070-1116` defines `_load_external_bootstrap_owner_credential(...)`, but the production CTAP2 authority path does not call it or otherwise load an enrolled credential.
- `apps/core/src/tuntun_core/deploy/native_bootstrap.py:1119-1134` accepts any `BootstrapOwnerTrust` object and builds `ExternalHardwareBootstrapTargetKeySampler` from `owner_trust.target_public_key_der`.
- `apps/core/src/tuntun_core/deploy/native_bootstrap.py:1141-1161` only `fstat()`s the inherited native CTAP2 fd before returning `_NativeCTAP2ExternalOwnerAuthority`; it does not validate a pinned owner credential ID/public key, CTAP credential ID, sign counter, or owner WebAuthn receipt.
- The C pre-Python verifier reads `owner_public_key_b64` from the same `owner_trust_fd` it is validating against at `native/preflight-bootstrap/main.c:1914-1937`.
- The integration helper creates its own owner/target keys and writes them into the kit at `tests/integration/deploy/test_clean_bootstrap_preflight.py:409-490`; the positive native-handoff test accepts that synthetic kit plus a socket-backed synthetic CTAP2 authenticator at `tests/integration/deploy/test_clean_bootstrap_preflight.py:646-670`.

Impact:

The clean-bootstrap path is still circular at the owner-authentication boundary. A kit can supply an owner public key and target public key, sign its own authorization/presence artifacts with the matching private key, and satisfy the new target sampler with a CTAP2-speaking device/emulator for the same supplied target key. That is not the Phase 1 requirement to authenticate the supplied owner key/receipt against an already enrolled external owner credential before trusting it.

Needed fix/tests:

- Make production clean bootstrap load or derive the enrolled external owner credential from an independent trust root, not from the same kit being authenticated.
- Bind the CTAP2 request to the enrolled credential ID via `allowList` or an equivalent pinned authenticator credential selection.
- Validate the owner WebAuthn/passkey receipt, credential ID, owner public key, and sign-counter/UV policy before trusting the owner key in the kit.
- Add a hostile test where an attacker-generated owner-trust/authorization/presence kit and CTAP2-speaking target key is rejected because it is not the enrolled owner credential.

### P1 - The live CTAP2/WebAuthn proof is not verifier-fresh and remains replayable within the kit window

Requirement checked:

- `docs/superpowers/plans/2026-08-27-tuntun-phase1-release-execution.md:83` requires a fresh proof from the authorization-bound target-held P-256 key. The authorization is at most 15 minutes, one-use, and binds target ID, target public-key digest, candidate/source/runtime artifacts, owner-approval commitment, generation, and nonce.
- `docs/superpowers/plans/2026-08-27-tuntun-phase1-release-execution.md:24` separately requires a fresh action-bound owner passkey receipt for P1R0.

Evidence:

- `apps/core/src/tuntun_core/deploy/bootstrap_preflight.py:511-529` calls `sampler.sample(owner_presence.target_proof_challenge)` and then only checks that `sample.challenge == owner_presence.target_proof_challenge`.
- `apps/core/src/tuntun_core/deploy/bootstrap_preflight.py:697-740` loads the owner-presence receipt from descriptor-held kit bytes, then calls `_verify_external_target_key_sample(...)`; no fresh challenge is generated in this path.
- The CTAP2 assertion signs `TARGET_CHALLENGE_DOMAIN + challenge` at `apps/core/src/tuntun_core/deploy/bootstrap_preflight.py:148-159`, but the challenge is the receipt challenge, not a verifier-generated nonce.
- The synthetic kit uses a fixed test challenge at `tests/integration/deploy/test_clean_bootstrap_preflight.py:411`, and the hostile coverage only mutates receipt fields/signatures, not a replaying CTAPHID device that returns a previously captured assertion for the same valid receipt challenge.

Impact:

The CTAP2 proof demonstrates possession of the target key for the receipt's existing challenge, but it does not prove fresh target-key presence at verification time. A CTAPHID-speaking replay device or captured assertion for a still-valid kit challenge can satisfy the current live sampler without another authenticator touch or a verifier-fresh nonce.

Needed fix/tests:

- Generate a new CSPRNG challenge in the verifier/native boundary immediately before CTAP2 assertion.
- Bind that fresh challenge to the candidate manifest hash, source-policy hash, runtime manifest/tar hashes, owner approval commitment, target ID, target-public-key digest, nonce, and action/domain.
- Track one-use challenge consumption for the bootstrap verification attempt.
- Add a hostile test that replays a valid prior CTAP2 assertion for the receipt challenge and verify it fails.

### P1 - Darwin IOHID CTAPHID transport is not yet production-proven and likely uses the wrong read model

Requirement checked:

- `docs/superpowers/specs/2026-08-27-tuntun-phase1-anchor-design.md:20-22` and `docs/architecture/decisions/0001-phase1-host-baseline.md:17-22` make the active household target Darwin arm64, with Intel macOS as a mandatory distribution target.
- CTAPHID is specified as fixed-size HID packets over interrupt endpoints; for 64-byte reports, the maximum payload is 7609 bytes because the sequence number range is 0x00 through 0x7f.

Evidence:

- `native/preflight-bootstrap/main.c:1757-1771` writes with `IOHIDDeviceSetReport(...)` and reads with synchronous `IOHIDDeviceGetReport(device, 0, 0, packet, &length)`, requiring exactly 64 bytes.
- Apple's `IOHIDDeviceGetReport` documentation describes this API as a synchronous report getter and notes that polling input reports is not reliably supported; the usual input-report path is callback-based.
- `native/preflight-bootstrap/main.c:1623-1744` opens the first matching FIDO usage-page/usage device and returns the device pointer after releasing the copied device set and manager, with no explicit retain or real-device validation evidence.
- The positive tests do not exercise IOKit. `tests/integration/deploy/test_clean_bootstrap_preflight.py:104-263` uses a socketpair-backed `SyntheticCTAP2HIDAuthenticator`; `tests/integration/deploy/test_clean_bootstrap_preflight.py:546-643` invokes `native_bootstrap_cli.main()` directly and monkeypatches native process identity and command-runner seams; `tests/unit/deploy/test_native_bootstrap.py:1756-1764` only string-checks that the source contains IOHID symbols.

Impact:

The local code compiles and links on Darwin arm64, but there is no evidence that the production native bootstrap can actually complete CTAPHID INIT/CBOR over a real macOS FIDO authenticator. If `IOHIDDeviceGetReport` does not receive interrupt input reports for common devices, clean bootstrap will fail closed or hang at the exact production authority boundary.

Needed fix/tests:

- Rework Darwin input handling around `IOHIDDeviceRegisterInputReportCallback`/run-loop scheduling or a vetted HID transport abstraction that demonstrably handles CTAPHID interrupt reports.
- Retain/release the selected `IOHIDDeviceRef` explicitly if returning it beyond the copied set/manager lifetime.
- Add bounded read timeouts, cancellation, and child-process cleanup around the HID proxy.
- Add a gated real-hardware Darwin arm64 validation and a separate Intel macOS build/runtime gate; lack of physical FIDO hardware and Intel runtime remains a residual release blocker, not proof.

### P1 - Branch is not directly integrable with current `feat/phase1-integration`

Evidence:

`git merge-tree --write-tree feat/phase1-integration e22be3c5cbc6c13a85cc49b32cae8697c754431a` exited 1. It reported content conflicts in:

- `apps/core/pyproject.toml`
- `scripts/contract_fixture_builders.py`
- `scripts/generate_contract_fixtures.py`
- `tests/contract/test_v1_fixtures.py`

It also auto-merged several package/OpenAPI/schema files and `uv.lock`.

Impact:

The preflight candidate cannot land as-is into the current Phase 1 integration branch. Since Task 1 feeds the integrated Phase 1 release path, this is a deployment-readiness blocker even apart from the CTAP2 security findings.

Needed fix/tests:

- Rebase or merge current `feat/phase1-integration`, resolve the fixture/schema/package conflicts intentionally, regenerate/check schemas and fixtures, and rerun the focused suites after conflict resolution.

### P1 - Native CTAP2 proxy inherits sensitive bootstrap descriptors and has no parent lifecycle management

Requirement checked:

- `docs/superpowers/plans/2026-08-27-tuntun-phase1-release-execution.md:86` says authority is executable rather than structural; before Python import, native verifies candidate/artifacts, materializes exact runtime, reopens descriptors, and retains the tree/entry descriptors.

Evidence:

- `native/preflight-bootstrap/main.c:3337-3470` opens candidate, manifest, authorization, owner-trust, owner-presence, native launcher, runtime root, runtime manifest, source policy, and runtime Python descriptors before opening the CTAP2 transport.
- `native/preflight-bootstrap/main.c:3482-3490` then opens the CTAP2 transport.
- `native/preflight-bootstrap/main.c:1829-1851` implements Darwin transport by `socketpair()` plus `fork()`. In the child, it closes only `endpoints[0]` before entering `tuntun_darwin_ctap2_hid_proxy(endpoints[1])`.
- No `closefrom`/`close_range` equivalent closes unrelated inherited fds in the child, and the parent does not store the child pid for `waitpid`, timeout kill, or cleanup if Python exits early.

Impact:

The HID proxy child inherits descriptors for the candidate, owner kit, and materialized runtime even though it only needs a socket endpoint and HID device handle. That widens the descriptor lifetime and blast radius of the HID proxy. It also risks zombie or stuck proxy processes across timeout/failure paths.

Needed fix/tests:

- Either open the CTAP2 proxy before sensitive descriptors are opened, or close every unrelated fd in the child before touching HID.
- Keep the proxy pid in the parent, kill/reap it on bootstrap exit/failure, and assert no descriptor leakage into the proxy.
- Add a regression test that enumerates child fds during the proxy path and fails if owner-kit/candidate/runtime descriptors are inherited.

## Additional P2 Findings

### P2 - CTAPHID payload and continuation limits are above the protocol's 64-byte-report maximum

Evidence:

- `apps/core/src/tuntun_core/deploy/native_bootstrap.py:53-67` sets `MAX_EXTERNAL_CREDENTIAL_FRAME_BYTES = 65_536`.
- `apps/core/src/tuntun_core/deploy/native_bootstrap.py:275-327` accepts/sends up to that size and increments continuation sequence numbers without enforcing the 0x00-0x7f continuation sequence limit.
- `native/preflight-bootstrap/main.c:1610-1619` computes continuation count from payload length without checking the CTAPHID 64-byte report maximum.

Impact:

Current getAssertion payloads are small, so this is not the main blocker. But hostile or buggy devices can advertise response lengths that require impossible CTAPHID continuation sequences, causing fail-closed confusion or denial at the hardware boundary.

Needed fix/tests:

- Cap request and response payloads to the CTAPHID maximum for the negotiated report size, currently 7609 bytes for 64-byte reports.
- Reject continuation counts above 128 and any sequence value outside 0x00-0x7f.
- Add oversized request/response and sequence-wrap tests.

### P2 - WebAuthn/CTAP2 hardening is incomplete

Evidence:

- `apps/core/src/tuntun_core/deploy/native_bootstrap.py:257-265` validates CTAPHID INIT nonce and assigned CID, but does not check the returned capability flags for CBOR support.
- `apps/core/src/tuntun_core/deploy/native_bootstrap.py:334-347` sends `authenticatorGetAssertion` with RP ID, client-data hash, and `{"up": True}`, but no credential descriptor/allowList and no UV policy.
- `apps/core/src/tuntun_core/deploy/bootstrap_preflight.py:188-193` requires UP and rejects AT, but it does not reject RFU flag bits, parse/reject unexpected extension data, verify UV if the owner-passkey policy requires it, or use the sign counter for clone/replay detection.

Impact:

The happy-path P-256/ECDSA verification is correctly shaped (`authenticator_data + sha256(client_data_json)` at `apps/core/src/tuntun_core/deploy/bootstrap_preflight.py:200-203`), but the boundary is too permissive for a production passkey policy and can select the wrong credential UX if the authenticator has multiple credentials for the RP ID.

Needed fix/tests:

- Verify CTAPHID CBOR capability during INIT.
- Bind the request to the expected credential ID when the enrolled credential is known.
- Define and enforce the UV/sign-counter/extension/RFU policy in code and tests.

### P2 - Formatting gate fails

Evidence:

`.venv/bin/ruff format --check apps/core/src/tuntun_core/deploy/bootstrap_preflight.py apps/core/src/tuntun_core/deploy/native_bootstrap.py apps/core/src/tuntun_core/deploy/native_bootstrap_cli.py tests/integration/deploy/test_clean_bootstrap_preflight.py tests/unit/deploy/test_native_bootstrap.py` exited 1:

- `apps/core/src/tuntun_core/deploy/native_bootstrap.py`
- `tests/integration/deploy/test_clean_bootstrap_preflight.py`
- `tests/unit/deploy/test_native_bootstrap.py`

Impact:

The code passes `ruff check`, but it does not satisfy the repository formatting gate or the Phase 1 task discipline requiring affected/static checks before a reviewable commit.

Needed fix/tests:

- Run `ruff format` on the affected files and rerun the format check.

## Positive Confirmations

- The previous production Keychain target-private-key path appears removed: the new production path rejects caller containers and uses the inherited native CTAP2 context fd instead of a Keychain target signer (`apps/core/src/tuntun_core/deploy/native_bootstrap.py:1141-1161`; `tests/unit/deploy/test_native_bootstrap.py:357-403`).
- The CTAP2/WebAuthn assertion verifier checks local client-data JSON shape, origin, type, challenge, RP ID hash, UP flag, P-256 public key shape, and ECDSA signature over `authenticator_data + sha256(client_data_json)` (`apps/core/src/tuntun_core/deploy/bootstrap_preflight.py:148-212`).
- Source/package parity passed:
  - `native/preflight-bootstrap/main.c` and packaged copy: `08863caf1c284e0af398081416ce547b68dec39d03c93ce0170f945db832021e`
  - `native/preflight-spawn/preflight_spawn.c` and packaged copy: `9c384d8d1934d6ba76f309bc724ccdbeb47be152ffa91cfa70b1c36b5cd29467`
  - `security/phase1-preflight-source-policy-v1.json` and packaged copy: `860e22e13b67827e41956e6da4f3b8e8ffabbabd7630031de7717b7f0a39b757`
- `security/phase1-preflight-source-policy-v1.json:1` contains the matching `native_bootstrap_source_sha256` and `native_spawn_source_sha256` values and retains the three intended inventories: Darwin arm64, Darwin x86_64, and Linux x86_64.
- Local Darwin arm64 full compile/link against CoreFoundation, IOKit, and OpenSSL libcrypto succeeded. `-arch arm64` and `-arch x86_64` syntax-only checks also succeeded. This is not Intel runtime validation.
- I found no entitlement/plist update in this commit. For an unsandboxed CLI that may be fine, but a sandboxed/macOS-app distribution path still needs explicit packaging review and runtime permission evidence.

## Verification Run

- `git rev-parse HEAD`: `e22be3c5cbc6c13a85cc49b32cae8697c754431a`
- `git status --short --branch`: clean before report creation
- `git diff --name-only 856ccbdf6596b9c17c1eb56566f3252485e69716 e22be3c5cbc6c13a85cc49b32cae8697c754431a`: 9 changed files, limited to the native preflight bootstrap, source policy, bootstrap Python, and tests
- `git diff --check 856ccbdf6596b9c17c1eb56566f3252485e69716 e22be3c5cbc6c13a85cc49b32cae8697c754431a`: passed
- `shasum -a 256 ...`: source/package parity matched for native bootstrap, native spawn, and source policy
- `python3 -m json.tool security/phase1-preflight-source-policy-v1.json`: passed
- `.venv/bin/ruff check apps/core/src/tuntun_core/deploy/bootstrap_preflight.py apps/core/src/tuntun_core/deploy/native_bootstrap.py apps/core/src/tuntun_core/deploy/native_bootstrap_cli.py tests/integration/deploy/test_clean_bootstrap_preflight.py tests/unit/deploy/test_native_bootstrap.py`: `All checks passed!`
- `.venv/bin/ruff format --check apps/core/src/tuntun_core/deploy/bootstrap_preflight.py apps/core/src/tuntun_core/deploy/native_bootstrap.py apps/core/src/tuntun_core/deploy/native_bootstrap_cli.py tests/integration/deploy/test_clean_bootstrap_preflight.py tests/unit/deploy/test_native_bootstrap.py`: failed; 3 files would be reformatted
- `.venv/bin/mypy apps/core/src/tuntun_core/deploy/bootstrap_preflight.py apps/core/src/tuntun_core/deploy/native_bootstrap.py apps/core/src/tuntun_core/deploy/native_bootstrap_cli.py`: `Success: no issues found in 3 source files`
- `cc -DTUNTUN_NATIVE_BOOTSTRAP_CLOSED_STATIC_CRYPTO=1 -Wall -Wextra -Werror -fsyntax-only native/preflight-bootstrap/main.c`: passed
- `cc -O2 -g0 -Wall -Wextra -Werror -DTUNTUN_NATIVE_BOOTSTRAP_CLOSED_STATIC_CRYPTO=1 native/preflight-bootstrap/main.c /opt/homebrew/opt/openssl@3/lib/libcrypto.a -framework CoreFoundation -framework IOKit -o /private/tmp/preflight-bootstrap-review-e22`: passed on local Darwin arm64
- `cc -arch arm64 -DTUNTUN_NATIVE_BOOTSTRAP_CLOSED_STATIC_CRYPTO=1 -Wall -Wextra -Werror -fsyntax-only native/preflight-bootstrap/main.c`: passed
- `cc -arch x86_64 -DTUNTUN_NATIVE_BOOTSTRAP_CLOSED_STATIC_CRYPTO=1 -Wall -Wextra -Werror -fsyntax-only native/preflight-bootstrap/main.c`: passed syntax only
- `.venv/bin/python scripts/generate_contract_fixtures.py --check`: passed
- `.venv/bin/python scripts/generate_schemas.py --check`: passed
- `.venv/bin/pytest tests/unit/deploy/test_native_bootstrap.py tests/integration/deploy/test_clean_bootstrap_preflight.py tests/contract/test_preflight_runtime_contract.py tests/contract/test_bootstrap_authorization_contract.py tests/contract/test_host_approval_contract.py tests/security/test_listener_allowlist.py -q`: `128 passed, 1 warning in 118.92s`
- `.venv/bin/pytest tests/integration/deploy/test_descriptor_stable_spawn.py tests/integration/deploy/test_preflight_runtime_build.py tests/unit/deploy/test_host_approval.py tests/unit/deploy/test_trusted_commands.py tests/unit/deploy/test_preflight.py tests/unit/test_cli.py -q`: `58 passed, 1 skipped, 1 warning in 587.03s`
- `git merge-tree --write-tree feat/phase1-integration e22be3c5cbc6c13a85cc49b32cae8697c754431a`: failed with conflicts listed above

Warnings were the existing `LangChainPendingDeprecationWarning` from `langgraph.checkpoint.base`.

## Review Limits and Residual Gates

- No physical FIDO/WebAuthn authenticator was available for this review; all CTAP2 happy-path execution was synthetic socketpair execution. This is an explicit residual gate.
- I did not run on Intel macOS. The x86_64 native bootstrap syntax check passed, but Intel link/runtime/HID behavior remains an explicit residual gate.
- I did not validate macOS TCC/user-permission behavior for the HID path.
- I did not modify implementation files.
