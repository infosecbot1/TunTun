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

This slice does not activate production face liveness. An internal durable prerequisite
now stores restart-safe, single-use challenge state in the existing
`idempotency_receipts` boundary, derives purpose-separated HMAC-authenticated binding
scope, ordered steps, snapshots, and row envelopes, and appends controlled start and
consume audit receipts in the same SQLCipher transaction. It stores no raw binding,
observations, steps, frames, media, candidate templates, or unknown-person evidence.

Production activation remains `blocked_owner_acceptance`. This prerequisite does not
complete the governed model/calibration/presentation-attack evidence, physical
acceptance, active enrolled-template matching, current-turn handoff, or active
context-admission work, and it grants no authorization authority to face evidence.

The enrolled-template read prerequisite now projects only encrypted, currently
authorized face templates from the existing SQLCipher transaction boundary. Its
snapshots last at most 10 seconds, are shortened by template or consent expiry, and
must be revalidated without deadline renewal against the complete selected set,
current HMAC-valid face consent, profile generation, and child guardian authority.
Scoped decryption exposes plaintext only as an owned managed `bytearray`; that buffer
is overwritten when its synchronous context exits, including exceptional exit. This
is a bounded application-buffer lifetime guarantee, not universal memory
zeroization—cryptographic libraries can create immutable or native temporaries. A
future matcher must keep the context wholly inside its bounded worker execution; this
prerequisite adds no plaintext persistence, export, logging, cache, or observer write
path.
