# Independent finish-proof staging review

2026-09-24. Source-only review; ROOT retains all implementation and runtime ownership.

## Verdict

The narrow two-file plan is suitable for RED-first staging. No P1/P2 correctness blocker found. This is plan approval for an uncomposed internal signed-intent verifier, not acceptance of implemented code, passing tests, recovery authority, or connected owner-lockout Tasks 1–3.

Reviewed the entire 416-line `docs/superpowers/plans/2026-09-24-owner-lockout-finish-proof.md`, SHA-256 `f7e2999c9cb4c3c1f3049ec8e455a410b2c29b683167370ff2d2419f362b16c5`, against the adopted owner-lockout design and the source contracts in `services/auth/dpop.py` and `tuntun_contracts/base.py`. No imports, tests, native operations, Git or network were performed.

## Why the boundary is sound

- The only two new files are the internal verifier and its unit tests. No facade, schema, consumer, route, session or runtime composition changes are authorized by this unit.
- Scope construction requires a nonzero exact UUID, immutable 32-byte commitment, exact canonical public-only P-256 JWK and actual on-curve validation through the existing helper. This is shape validation of caller-provided scope, not authentication of a run.
- Verification checks the exact six-field reconstructed canonical payload. The domain-separated raw 64-byte ECDSA signature binds the run, immutable commitment, key hash, action, version and integer issue time. Alternate ordering, extra/duplicate fields and whitespace cannot pass byte equality.
- The bounded parser's hostile-input failures are actually `ContractParseError`, so the proposed mapping to `PermissionError` is valid. The envelope has exact immutable byte types and bounds. Integer timestamp range is checked before the existing symmetric 120-second integer-skew convention.
- Repeated verification deliberately returns no durable capability and performs no effect. The authenticated run lookup, factors, deadline, CAS/replay, final transaction and retirement remain mandatory independent checks in the future caller.

## Finite evidence gate

The complete proposed test module expands to 53 cases by source inspection, using real P-256 signatures and fixed synthetic time. It covers positive/idempotent intent; changed scope and signature; both freshness boundaries; validly signed noncanonical/wrong intents; wrong domains; hostile payloads; timestamp type/range; UTC requirement; invalid scope/key/envelope; and exact-class enforcement. It requests no database fixtures.

ROOT may now create only the test file and capture the missing-module RED, then add the specified implementation and run the finite GREEN/regression/static checks. An environment failure is not the feature RED. Actual source review and terminal evidence remain required before component completion. The plan's assertion that every validation branch has a corresponding case is stronger than necessary (for example, builder non-scope input has no dedicated case); this does not undermine the bounded contracts above or require an expanded matrix.

The larger transaction draft is neither implicitly adopted nor released by this verdict. Its connected writer/readers/consumers and all Task 4 producers remain outside this gate.

## Implemented-source review — 2026-09-24

**Spec compliance: approved for this component. Quality: no P1/P2 findings.** This is an independent source verdict, not an independently executed test result or connected recovery acceptance.

Read the complete source package, both actual new files, and the entire revised narrow plan. Exact reviewed hashes:

- `apps/core/src/tuntun_core/services/auth/owner_lockout_proof.py`: `47e68933620829a4d0629b26ac0130261c1a94d86fa506f4cdae8d88a5093ff9`.
- `tests/unit/auth/test_owner_lockout_proof.py`: `ad48603adb0874e56088efc8cea6d2a146b21cba4b83c973b3a1e7d0323f5ea0`.
- `.superpowers/sdd/owner-lockout-finish-proof-source-package.md`: `1f7467df111c67bf7000993d454e1e02ea7e4743e9c9d9d65b24d0b92a9d3abe`.
- `docs/superpowers/plans/2026-09-24-owner-lockout-finish-proof.md`: `0cd0c12fa4ca21575f52c4047e11e8550e82ee8751e3ff3c525ec7b2add3cdca`.

The actual implementation preserves all reviewed bounds, exact immutable types, canonical payload reconstruction, key validation, domain separation and raw P-256 signature behavior. Splitting dictionary validation from `issued_at = body.get("issued_at")` and then requiring `type(issued_at) is int` is semantically faithful: missing values, booleans and non-integers still deny before arithmetic or payload construction. No cast, coercion or fallback authority was added.

The actual tests retain the 53 finite cases and real ECDSA signing. Added explicit envelope-test IDs and formatter line wrapping do not change inputs or assertions. Existing fixed-domain and independently changed payload tests guard against merely self-consistent builder/verifier acceptance. The module introduces no SQL, facade registration, mutable state, session issuance or effectful caller. Its documentation accurately requires independent final-writer authorization.

ROOT reported genuine absent-module RED (53 failures), subsequent 61-test GREEN (53 component plus eight unchanged DPoP cases), and successful Ruff checks. ROOT also reported an initial strict-type narrowing failure, followed by the exact correction inspected above. Final repeated GREEN and strict mypy results were still pending when this source verdict was written; ROOT must attach terminal evidence before claiming component completion. This reviewer ran no Python, imports, tests or linters and makes no independent runtime-success claim.

No broader transaction, factor, replay/CAS, cleanup-custody, retirement or qualification requirement is waived by this source approval.
