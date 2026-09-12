# Biometric Model Governance

Phase 1 face personalization is offline-only and blocked for production until the owner
accepts complete model, calibration, and presentation-attack evidence.

The `face-yunet-sface` manifest entry records YuNet detector and SFace embedder
metadata without committing weights. It is not production-ready: redistribution is not
accepted, the runtime remains blocked, and activation requires an owner acceptance
record plus calibration evidence showing at least 500 held-out comparisons, zero false
personalizations, at least a 90 percent genuine completion rate for accepted-quality
samples, zero accepted printed/screen/injected-frame attacks, and no raw media in
durable evidence.

Face and voice evidence personalize only. They never authorize actions.

This slice does not activate production face liveness. The current liveness service is
a pure typed foundation over an injected unit-of-work port. Production wiring remains
blocked until a durable adapter stores restart-safe challenge/idempotency state in the
foundation `idempotency_receipts` boundary, derives HMAC-authenticated deterministic
challenge steps/scope, and appends start/consume audit receipts in the same SQLCipher
transaction.
