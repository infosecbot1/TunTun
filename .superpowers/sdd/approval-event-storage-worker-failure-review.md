# Worker/failure exact proposal: independent review

Verdict: ACCEPT for source-level specification and quality. No blocking findings. This is not an applied-source or runtime verdict.

Reviewed the complete proposal against the remaining design and both frozen original bodies. Scope is exactly two replacements, six cases (kind 2; namespace 2 × kind 2). The singleton indirect guest case adds no multiplier. Imports, plugin registration, helpers, cancellation tests, shared custody and production remain unchanged.

All seven original assertions and the single narrow RuntimeError raises scope are retained. The observer captures the exact owned original's real bound run_sync, awaits that callable, records its actual result and checks `[None]` before unconditional rollback. No observed helper/query is inserted. The monkeypatch lifetime remains the original pytest-managed lifetime on that same instance; the post-rollback read uses another owned original.

The failed-insert test stages two genuine requests through the accepted full graph, commits the unrelated closure and captures its bytes before the failing original. Its native callback still performs the actual repository insert, proves its None return and positive row count, then raises the identical deliberate RuntimeError. The raises block encloses run_sync only; finally rollback remains unconditional. Subsequent reads prove target absence and exact unchanged unrelated rows, including payload/key/MAC values.

Existing owner_original, canonical exercise and final custody observation supply the already accepted ownership route without a new factory, task-management capability, timeout, transaction split or unsafe native return. The original worker callbacks remain None-returning or raising. Cancellation is explicitly outside this batch. Native feasibility under the unchanged canonical budget remains for ROOT to verify.

Exact SHA256 pins freshly checked:

- Proposal: `3648c982a9d02813f3fe92e67e839853bf24d3a7f3ec8c450f35386ab4ea036d`.
- Remaining design: `fa9923a3511dbc8cd73279ac1d74beefdc1e4a60710ad34611b2939e6df6368c`.
- Current event source: `68af05889211754af8e736055565537a248b0c4f5988be1107a181c68d8ebf5c`.
- Frozen original: `6a464e96f93cdd7d8acc11503a003f0e184f9120d835884398c207e25bac08e7`.

Evidence method: source reads/comparison and SHA256 only; no Python, imports, static checks, native execution, Git or source edits.
