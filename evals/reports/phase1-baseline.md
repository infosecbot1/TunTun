# Phase 1 Synthetic Acceptance Baseline

This baseline defines the software-only acceptance closure for
`0.1.0-beta.1`. It is intentionally content-free: suite rows bind only
counts, canonical manifest hashes, evidence hashes, and versioned candidate
hashes. Raw audio, transcripts, provider bodies, model answers, biometric
templates, family facts, and hardware captures are not valid report fields.

The synthetic matrix is not the final production acceptance gate. Checked-in
corpora are deterministic synthetic fixtures only; their manifest is explicitly
unreviewed and production-ineligible. Production GO remains blocked until the
exact candidate artifact, production adapters, reviewed evaluator artifacts,
real signing service, elapsed runs, provider review, household/P1R0 approvals,
and hardware evidence are available as signed subordinate envelopes bound to a
fresh production-tier report. The software report must already reject stale
candidate metadata and substituted security, bilingual-score, corpus, scorer, or
private-data-scan evidence.
