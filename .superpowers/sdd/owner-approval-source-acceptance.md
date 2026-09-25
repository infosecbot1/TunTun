# Owner approval source increment — accepted and frozen

2026-09-22. Root accepts the bounded owner-approval implementation and corrected
shared owner-read composition at HEAD f779ee813929fdcf142d4adc681d2704c83f3a09
plus the exact working-tree inputs recorded below. This is source acceptance,
not a commit, installed acceptance, or full Phase 1 completion.

## Evidence reconciliation

- Final unabridged 69-module aggregate, handle70760, terminal f4396c, exit0:
  **2883 passed, 2 warnings in 1248.09s (0:20:48)**. No deselections.
- Separate required memory gate951344:36 passed; privacy E2E bda899:12 passed.
  Complete 71-module union: **2931 passing tests**, with no current failure.
- Ruff95 b8ff25 and format95 321481 passed on final inputs; OpenAPI d50605 passed.
- Strict39 production gate48012/f3d028 passed on unchanged production bytes.
  The later diagnostic changed only the existing lifecycle test, not production.
  Existing unused LocalAuthentication config note remains recorded.
- Frontend49 exact-input manifest freshly matched8a0b19, preserving the already
  verified484 tests, TypeScript, ESLint and isolated Vite build. No new frontend
  execution is claimed; this reuse is authorized by the final gate inventory.
- Current123-input manifest SHA256:
  cbc5b744cda34835b0847b5a647c98d03949f286206b2aac9d0dc3a9112d46aa.
  All123 inputs matched immediately before818866 and after6612d1 the full run.
- Final correction independent review d6028043, freshly rehashed8a0b19 and fully
  reread7f7c35: Spec PASS, Quality PASS, C0/I0/M0. This closes the original writer
  bypass/replay and reader cleanup findings, including the missed E2E constructor.
  Prior whole-increment writer/reader/memory reviews remain retained, not replaced
  by this bounded correction review. Lifecycle test diagnostics independently
  reviewed C0/I0/M0; root full delta4a08a0 and root review74975631 retained.
- HEAD remains f779ee8 and index empty, verified bfbfc7. Before-copies, historical
  manifests, literal commands, warnings and unsuccessful runs remain preserved.
  Exact commands are in owner-approval-lifecycle-root-gates.md and
  owner-approval-correction-root-verification.md.

## Residual risk, not a claimed repair

The original aggregate29544/36a877 failed at the unchanged two-second startup
barrier before stop assertions. Its cause remains unexplained. Diagnostic probes
and the complete rerun passed without increasing the timeout, weakening assertions
or changing production. In the full rerun, the second factory entered at0.121935s
and cleanup completed at0.124835s with release tuple(True,True,False). A passing
rerun does not prove the original timeout cannot recur. Retain this delivery risk
for subsequent regressions and live commissioning; do not label it a production
repair. The intended earlier expiry-drain lifecycle fix remains separately covered.

## Handoff

All approval runtime handles are terminal; do not poll70760 or29544 again.
The approval source increment is frozen. Owner-read source coverage advances from
15/19 to16/19 (approval); this is not a Phase 1 completion percentage.
Owner Search can now take its own fresh before-copy/hash baseline and start Task1's
connected503 RED. Search is a separate increment and must not be appended to the
closed approval gate. Root retains sole runtime ownership until explicit transfer.
All Git/install/network/browser/listener/live/provider/credential/VPN/Reachy and
major-design holds remain unchanged. Full Phase1 objective remains ACTIVE.
