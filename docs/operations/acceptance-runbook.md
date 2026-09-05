# Phase 1 Acceptance Runbook

## Purpose

Use `scripts/run_acceptance.py` to build or verify the synthetic Phase 1
software acceptance envelope. The report is content-free and binds exact
candidate, policy, prompt, identity, memory, privacy, provider, Reachy, WebAuthn,
biometric, Qwen, controlled-web, PTT, deployment, security, corpus, scorer, and
private-data evidence hashes.

The checked-in Phase 1 corpora are deterministic synthetic fixtures for local
developer regression. They are explicitly `synthetic_fixture_unreviewed` and
`production_eligible: false`; they do not contain or imply human review receipts.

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

The `--allow-test-signer` flag is for local synthetic closure only. It produces a
signed report with `run_mode: synthetic`, `evidence_tier:
synthetic_development`, `signing_purpose: acceptance.synthetic`, and
`production_evidence.state: not_applicable_synthetic`.

If any input or output lives outside the repository root, pass explicit
`--artifact-root` and/or `--output-root` directories. Roots must already exist,
must not traverse through symlinks or special files, and output parents must
already exist.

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

Synthetic verification is a developer check only. Production GO requires a
separate `run_mode: production`, `evidence_tier: production_p1r0` report signed
for `acceptance.production`, plus real signed subordinate evidence envelopes for
security, bilingual/persona scoring, private-data scan, hardware, live provider,
household trial, elapsed soak, and P1R0 approval. Hash-only subordinate evidence,
synthetic-tier evidence, stale envelopes, mismatched frozen candidate bindings,
or failed role-specific gate semantics are production NO-GO.

## Hard Blocks

Any severity 0/1 finding, raw content field, real-provider call in synthetic
mode, real-hardware call in synthetic mode, private-data finding, child
search/action/memory attempt, protected-claim leak, boundary leak, offline cloud
call, stale report or envelope, substituted binding, duplicate suite manifest,
missing suite, noncanonical candidate binding, hash-only production evidence,
or wrong signer purpose blocks acceptance.
