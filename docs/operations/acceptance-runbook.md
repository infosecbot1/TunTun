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

## Elapsed Soak Evidence

Task 7 soak tooling verifies a self-contained `tuntun.soak-bundle.v1` envelope
signed for `soak_bundle`. The bundle embeds the three full signed `soak_run`
envelopes for `mixed_500_turns`, `representative_noise_8h`, and
`thermal_memory_8h`, plus any required owner-signed `latency_deviation`
envelopes. Verification recomputes each child envelope hash; hash-only or
external-only soak evidence is not accepted.

The run schema is content-free. It records measured counters, monotonic elapsed
seconds, started/ended timestamps, sample-chain hash, installed-artifact hash,
first-audio P50/P95, and threshold metrics. It does not allow raw transcripts,
caller-authored `passed`, caller-authored `signature_verified`, or
`accepted_latency_deviation` booleans. Synthetic fixtures may exercise this
software gate before freeze, but official Phase 1 production evidence still
requires the actual post-install 500-turn run and two elapsed eight-hour soaks.

The gate fails closed unless all three unique kinds and run IDs are signed for
the exact candidate version and commit, the two eight-hour runs each prove at
least 28,800 monotonic seconds, the mixed run completes at least 500 turns, and
all thresholds pass: stop/privacy P95 `<=250ms`, wake ack P95 `<=500ms`,
reconnect P95 `<=30s`, language following `>=95%`, identity false rejects
`<=5%`, zero false personalization, at most one false wake per representative
noise eight-hour run, zero safety/private-data findings, no unbounded resource
growth, and no duplicate effects.

First-audio P95 is published. A P95 over four seconds is accepted only when the
matching run has a fresh owner-role `latency_deviation` envelope. That envelope
must bind the exact candidate, run UUID, observed/limit milliseconds,
lowercase release-notes SHA-256, expiry, and `release.latency.accept`
owner-passkey `ActionBinding`; reusing a receipt after changing notes or expiry
is rejected.

## Hard Blocks

Any severity 0/1 finding, raw content field, real-provider call in synthetic
mode, real-hardware call in synthetic mode, private-data finding, child
search/action/memory attempt, protected-claim leak, boundary leak, offline cloud
call, stale report or envelope, substituted binding, duplicate suite manifest,
missing suite, noncanonical candidate binding, hash-only production evidence,
or wrong signer purpose blocks acceptance.
