# Biometric/transactional proposal — independent cross-review

2026-09-25. **Spec: accepted. Quality: no actionable finding.** Reviewed the full 560-line proposal, both complete original definitions from the saved `fc0a6614…` baseline, the five-test plan, and the actual accepted scope/consent/custody dependencies. No Python/import/runtime/native/Git/network execution or Python changes.

## Spec preservation

Independent text-token comparisons, ignoring indentation/comments and joining adjacent string literals, confirm for **both** replacements:

- All original fixed IDs, time calculations, receipt-signing inputs or route-envelope construction remain identical.
- Every seed SQL statement and parameter/value is identical. The biometric template column string is only split at different adjacent-literal boundaries; its concatenated SQL is unchanged.
- The complete biometric `ActionBinding`, `RevokeConsent`, parameter commitment and original `AuthContext` inputs are identical. The added provenance disclaimer accurately identifies that context as existing nonfamily service input, not an issued grant or family qualification.

The biometric replacement retains the actual signed current face receipt and pointer blob, distinct original adult/household, speaker session, face enrollment and both face/voice templates. It calls the exact composed `services.consents.revoke`, not a direct handler or replacement service. Returned `revoked.created_at` remains the time oracle. All six original final assertions remain: cleared speaker; updated activity time; cancelled face enrollment; face template revoked/expired at receipt time; voice template unchanged; exactly one filtered erasure audit. Existing accepted owner/history is neither substituted nor cleared.

The transactional replacement preserves all direct relational inputs, including `b"h" * 32`, exact route JSON and fixed IDs, and invokes the same three real handlers in the same order with `through_generation=1`, reason `test` and original time. Its **first mutation original has no explicit commit or rollback**, preserving implicit exit rollback. Readback still requires capturing/null enrollment, null template timestamps and exact route JSON. The second original explicitly commits and still requires cancelled enrollment, both template timestamps equal now, and route count zero. The later read originals' rollbacks are separate and cannot supply the first mutation's rollback oracle.

## Ownership and quality

Each proposal selects only `identity_base` and has exactly one tracked canonical exercise. Factory/services/guard aliases are checked against the actual accepted objects. Seeding is committed canonically; explicit handler transactions use `owner_original`; the fixture remains the sole factory/engine closer. No new factory, raw engine access, local closer, nested tracked exercise, fake scope, or qualification is introduced.

Biometric revoke is correctly **not** wrapped in an outer original. The real `ConsentService.revoke` checks command binding and supplied auth freshness/actor, opens its existing `InstallationOwnedMutationScope`, commits, and performs its real biometric cascade. This nonfamily path does not consume a grant or call the owner-family qualification guard; retaining the original adult household is compatible with its actual subject-authority checks. The HMAC/parameter work uses the accepted keys, whose deterministic mapping matches the original keys.

All SQL results are consumed inside callbacks. Seed callbacks return `None`; biometric reads return only scalars and exact nested tuples, with the audit generator fully consumed into a count inside the worker. Both transactional reads materialize the two `.one()` rows to tuples and return only those plus a string/count. No Row, RowMapping, Result, generator, service or original crosses `run_sync`.

The module alias import follows the already-reviewed import-cycle-safe pattern. Shared helpers, other tests, malformed constructor cases, fixture and production code remain outside the proposal. No missing import or helper dependency was found.

## Handoff boundary

Accept these exact two decorated replacements for ROOT application and focused runtime/static verification. They remain **two original singleton cases**, not new scenarios. This review establishes source compatibility and predicate preservation only; it makes no runtime, native cleanup, broad-suite, installed/home, WebAuthn-issuance, family-qualification or full-goal acceptance claim.
