# Phase 1 Synthetic Acceptance Baseline

This baseline defines the software-only acceptance closure for
`0.1.0-beta.1`. It is intentionally content-free: suite rows bind only
counts, canonical manifest hashes, evidence hashes, and versioned candidate
hashes. Raw audio, transcripts, provider bodies, model answers, biometric
templates, family facts, and hardware captures are not valid report fields.

The synthetic matrix is not the final production acceptance gate. Production
GO remains blocked until the exact candidate artifact, production adapters,
reviewed evaluator artifacts, real signing service, elapsed runs, provider
review, and hardware evidence are available and bound to a fresh report. The
software report must already reject stale candidate metadata and substituted
security, bilingual-score, corpus, scorer, or private-data-scan evidence.
