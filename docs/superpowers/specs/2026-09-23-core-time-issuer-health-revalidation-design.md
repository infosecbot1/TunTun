# Revalidate Core time health after asynchronous sequence reservation

Adopted minor repair under the user's delegated small-design authority. No change
to trust sources, certificate policy, wire schema, installed composition or real
device authority. Full commissioning and Phase1 remain incomplete.

## Evidence and root cause

`CoreTimeProofIssuer.issue` currently validates clock health, captures its generation,
awaits durable sequence reservation, then signs without checking health again.
Endpoint identity is revalidated across that await, but time authority is not.
Accepted conversation/Reachy plan :14658 requires issuance only while Mac time
authority reports synchronized/no rollback/no excessive forward step.

Root synthetic reproduction calls the real issuer and real Ed25519 signing, with
typed port implementations that change clock health during the sequence await.
First run96882/3a3bff:2ordinary failures,2controls pass. Repeat60675/42e9d5 with
existing issuer tests:2ordinary failures,6pass,79deselected,1inheritedwarning.
Both cases fail because no PermissionError is raised. The source is clean relative
to Git before repair; pinned SHA3fb1538f29ecbda1e2c93961da8a3bfb89561287d9a4e68f52704c0f7ef8d4f9.

## Options and adopted choice

1. Revalidate the existing authority after sequence reservation and require the
   same exact positive integer generation. Selected: closes the observed await
   boundary using the existing authority contract, without adding trust policy.
2. Introduce a new native atomic trusted-clock observation/capability API now.
   Deferred to actual native-authority/producer design: larger scope and not
   required to stop the reproduced stale pre-reservation observation.
3. Trust the pre-reservation health result. Rejected: demonstrated stale issuance.

## Exact behavior

- Preserve existing nonce/client/endpoint/signer validation and initial health check.
- Preserve sequence reservation keyed by exact endpoint, captured health generation,
  client certificate and signer. Do not retry, roll back or reuse a reserved sequence.
- Immediately after reservation returns and existing endpoint revalidation, await
  `require_synchronized_no_step` again. Revalidate endpoint immediately after this
  new await, before clock sampling, proof construction or signature generation.
- Validate the new health generation with the existing exact-positive-integer
  helper and existing invalid-generation error. Require equality to the original
  captured integer, not equality to a mutable old health object's current property.
- If the generation differs, raise PermissionError with code
  `secure_time_authority_generation_changed`. Authority denials and cancellation
  propagate unchanged. No proof may be returned from a failed revalidation.
- Healthy same-generation calls retain the existing UTC sampling, signed bytes,
  sequence use and endpoint checks. Failed post-reservation checks may leave gaps
  in the durable sequence, but no duplicate/resurrected sequence or proof.
- No new clock-health threshold, native adapter, installed clock observation,
  certificate validity/backdating selection, schema or public constructor change.
  This repairs the observed async seam; it does not claim an implemented native
  synchronized-clock authority or complete temporal admission proof.

## Scope and tests

Modify only `apps/core/src/tuntun_core/adapters/reachy/time_issuer.py`; create only
`tests/unit/reachy/test_core_time_issuer_health.py`. Keep existing integration tests
and shared DTO extraction untouched. Current tests for endpoint changes across
authority/reservation awaits and exact datetime types remain covering regressions.

New tests must prove real issuer behavior with synthetic keys and deterministic
awaits: unhealthy after reservation, changed generation, mutable first health
object, malformed second generation, endpoint drift during second health await,
second-check cancellation, healthy repeated proof signatures/sequences, and denial
before reservation when initially unhealthy. No test-only production API or
mocked signature success; verify healthy signatures with the real public key.

Run RED on new behavior before source edits, focused GREEN, existing issuer-focused
integration and Edge secure-time contracts/security coverage, scoped Ruff/format/
strict mypy, independent review and fresh root verification. Preserve inherited
warnings unsuppressed. Source/raw terminal identities must be recorded.

Only existing .venv and private synthetic tests are authorized. No Git write,
install/download/dependency resolution, network/listener/SSH, native/installed clock
execution, installed DB/credentials/Keychain, provider/Reachy/VPN action. Root owns
all runtime until explicit handoff. Edits via apply_patch; preserve other user work.
