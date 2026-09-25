# Search Status read foundation — review adjudication

2026-09-23. Root fully read independent report8f5e318d93c16b748df2e4c19f13cb781e0bc3b248e908da7e12da2efccb5727 (d2fa1e): C0/I1/M0.

I1 is accepted. The actual repository returns a live CursorResult from `_read` and consumes it after the SQLAlchemyError handler has ended. This violates the accepted content-free source error boundary for deferred fetching, independently of whether positive evidence fails closed. The actual UoW returns the live result; no upstream materialization closes this gap. Existing renamed-table test covers execute failure only.

Bounded correction in the original two owned files: materialize each tuple/mapping single/page read under its execute-and-consume error boundary. Keep every LIMIT/keyset predicate and original source verifier unchanged. Do not swallow installer INSERT/UPDATE exceptions, alter rollback ownership, widen UoW protocols, or create a general result-proxy abstraction in production.

The same implementer proposes four small private read helpers and four genuine-source deferred-fetch regression cases: mapped coverage, exact route, selected mapped index, and installer receipt page after confirmed tentative route-index work. A test-only delegating result fault may isolate successful execution followed by fetch failure. The latter case must prove original caller rollback and complete before/after state equality. Existing write-trigger rollback assertions remain intact.

Root28717 remains live on the exact reviewed v1 source. Author is SOURCE-ONLY until explicit terminal observation/handback; do not edit files under that gate. Then genuine RED/GREEN, full updated persistence and affected regression, statics, correction-only delta and original-baseline full patch, same-reviewer rereview and proportional root check are required. No bounded acceptance yet.

This is an internal bug correction under existing user authority, not a policy/design change. All Git/install/external/installed/home/major-policy holds and full Phase1 objective remain unchanged.
