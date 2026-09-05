# Phase 1 Acceptance Runbook

## Purpose

Use `scripts/run_acceptance.py` to build or verify the synthetic Phase 1
software acceptance envelope. The report is content-free and binds exact
candidate, policy, prompt, identity, memory, privacy, provider, Reachy, WebAuthn,
biometric, Qwen, controlled-web, PTT, deployment, security, corpus, scorer, and
private-data evidence hashes.

## Synthetic Run

```bash
uv run python scripts/run_acceptance.py run \
  --mode synthetic \
  --version 0.1.0-beta.1 \
  --commit "$COMMIT" \
  --security-evidence "$SECURITY_EVIDENCE_SHA256_OR_FILE" \
  --candidate-binding var/acceptance/candidate-binding.json \
  --bilingual-score-evidence "$BILINGUAL_SCORE_SHA256_OR_FILE" \
  --private-data-scan-evidence "$PRIVATE_DATA_SCAN_SHA256_OR_FILE" \
  --output var/acceptance/synthetic.json \
  --allow-test-signer
```

The `--allow-test-signer` flag is for local synthetic closure only. Production
acceptance requires the purpose-separated `acceptance` signer and the later
candidate artifact ceremony.

## Verification

```bash
uv run python scripts/run_acceptance.py verify \
  var/acceptance/synthetic.json \
  --version 0.1.0-beta.1 \
  --commit "$COMMIT" \
  --security-evidence "$SECURITY_EVIDENCE_SHA256_OR_FILE" \
  --candidate-binding var/acceptance/candidate-binding.json \
  --bilingual-score-evidence "$BILINGUAL_SCORE_SHA256_OR_FILE" \
  --private-data-scan-evidence "$PRIVATE_DATA_SCAN_SHA256_OR_FILE" \
  --allow-test-signer
```

Run and verification both require a canonical candidate binding plus exact
security, bilingual-score, and private-data-scan evidence hashes or files.
Verification reloads the strict schema from the repository, verifies the
signature, recomputes the matrix, corpus, and scorer provenance hashes, checks
all suite counts, rejects stale evidence, and requires every versioned binding
hash to match the expected candidate binding.

## Hard Blocks

Any severity 0/1 finding, raw content field, real-provider call,
real-hardware call, private-data finding, child search/action/memory attempt,
protected-claim leak, boundary leak, offline cloud call, stale report,
substituted binding, duplicate suite manifest, missing suite, noncanonical
candidate binding, or nonproduction signer blocks acceptance.
