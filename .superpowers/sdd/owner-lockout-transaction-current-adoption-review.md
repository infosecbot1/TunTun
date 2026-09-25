# Owner-lockout transaction: current adoption boundary

2026-09-24. Independent source-only review. ROOT owns all source implementation and runtime. No imports, tests, native operations, Git or network were performed.

## Decision

Do not release the connected transaction from the current large draft. Its own explicit unaccepted status is accurate. This does not prevent finite RED-first staging under a separately complete, narrowly scoped execution plan. In particular, the pure finish-intent verifier is independently separable and has a separate reviewed two-file plan; see `owner-lockout-finish-proof-review.md`.

Schema/record test-only staging is also conceptually compatible with keeping Tasks 1–3 jointly unaccepted. A migration plus model GREEN is not evidence that retired authority is rejected by actual readers and effectful consumers. For now the narrow pure verifier is the lower-coupling executable unit; this review does not authorize partial migration/facade/consumer production integration from the large draft.

No newly established P1/P2 source defect was found that blocks that pure staging unit. Do not interpret the connected evidence gaps below as defects in code that has not yet been implemented, or expand them into a new open-ended matrix.

## Inputs read

Read the adopted `docs/superpowers/specs/2026-09-23-owner-lockout-implementation-design.md`, its authority, retirement, entrypoint and persistence inputs, retirement task seams, the transaction reconciliation, the complete 6,334-line transaction plan, and its complete migration/local-grant test appendices. Reviewed the relevant actual DPoP/parser contracts, migration 0013/0025, existing ownership lease, and browser-wire implementation/acceptance. Main plan SHA-256: `a7e728f05258bc6acd72e1dfbde9088e5c4732a5cf3aca70c87b91980f85c5da`.

This is a staged-adoption review, not an exhaustive line-by-line validation of every eventual existing-file patch or a runtime compatibility claim.

## Concrete connected release gates

1. **Retired authority must reach each existing consumer, not stop at schema or retirement SQL.** Main Task 2 (lines 351–501) correctly distinguishes live authorization from raw/history reads, including direct claim `mark_sent`, unreceipted pending retry, consumed grant CAS and exact completed receipt reconciliation. The main finite gate (lines 781–850) and reconciliation's remaining-body inventory still require actual independent passkey step-up, loopback/session/proof, pending registration and direct child-memory boundaries. The current complete connected examples do not discharge those requirements merely by reading retired rows. Bounded closure: supply the already named consumer test bodies and exact existing-file edits, then demonstrate denial at those real entry points and preservation of authenticated completed history. No new authority policy is needed.

2. **Acceptance must prove the full atomic retirement set and preservation, not infer it from one successful owner replacement.** The adopted retirement design and main finite gate require both all-RP owner credentials and unchanged unrelated/non-admin/child authority, all-family rollback, and exact member/snapshot conservation. The draft includes the right immutable-set, six run-owned additions, capacity and postcondition design, but the reconciliation explicitly leaves part of this connected evidence incomplete. Bounded closure: complete the already enumerated preservation and family-specific failure cases; do not introduce a fresh universal matrix or use the existing subset as full Tasks 1–3 acceptance.

These are reasons to retain the existing connected acceptance hold, not reasons to stop isolated unit work or redo approved design. Task 4 real candidate/factor producers, fresh ordinary login, real DPoP qualification and family writers remain explicitly outside Tasks 1–3; synthetic internal evidence cannot claim those outcomes.

## Prerequisites are present in current source

- Search migration `0025_search_operation_subject_binding.py` exists and declares `down_revision = "0024_installation_ownership"`. Its subject-binding table/guards are present. The package inventory and Makefile head/smoke checks include 0025. Main lines 7 and 109 plus reconciliation still describe the older pending state; this is stale prose, not a missing current prerequisite. The future 0026 tests must use the actual 0025 predecessor and preserve its table/trigger state. No migration runtime was run in this review.
- The browser-wire prerequisite has an explicit narrow ROOT acceptance artifact. Actual `owner-console-client.ts` lines 1135–1190 exports only public JWK fields in the API envelope, signs the server-compatible ordered body including `body_sha256`, and emits `tuntun-dpop-v1`. Its current SHA-256 `8760ee8cdf013974c19e8d6307a4bba3064572a339ad7363cfa5bf4b21a2ef3d` matches `browser-proof-wire-final.sha256`. This satisfies the documented source/offline prerequisite, not browser/native or recovery qualification.

## Minimal next step

Use the complete `2026-09-24-owner-lockout-finish-proof.md` execution unit: tests first, actual missing-module RED, implementation, finite GREEN/regression/static checks and independent actual-source review. Its trusted caller-supplied immutable scope and return of signed intent only do not require SQL, schema, epoch initialization, facade registration or live authority retirement. The existing domain, canonical six-field payload, P-256 signature and time window remain unchanged; no policy/source-producer approval is inferred.

Keep the connected draft unaccepted until its bounded existing gaps are closed. Refresh stale prerequisite/case-count prose when that draft is next revised, without treating such clerical corrections as evidence of connected correctness.
