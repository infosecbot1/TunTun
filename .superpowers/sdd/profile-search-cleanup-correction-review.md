# Profile-search cleanup correction — independent source review

2026-09-23. Independent source-only review of the frozen v2 correction. I did
not author the profile correction. I made no production or test edits and ran
no Python, imports, pytest, mypy, Ruff, SQL, Node, Git, external, installed
database, credential, Keychain, device, provider, or ceremony operation.

## Verdicts

- **Spec Compliance: COMPLIANT.**
- **Code Quality: APPROVED.**
- **Findings: Critical 0 / Important 0 / Minor 0.**

The original Important finding is technically closed by the reviewed source.
This is a source-review verdict on the correction, not runtime acceptance,
whole-branch acceptance, or Phase 1 completion.

## Authenticated review inputs

I read and SHA-256 authenticated:

- Original independent review:
  `.superpowers/sdd/profile-search-cleanup-independent-review.md`
  — `0844da3a643258dcdb9eb12f24cfc8155c2695be2b6ead8e4b6fe1b7d55ddd89`.
- Root adjudication:
  `.superpowers/sdd/profile-search-cleanup-review-adjudication.md`
  — `3e536b477eb3ee306f4bcc2e6cdcdae6e13dcba39ebff9fe02be9e3daf3f5e6c`.
- Complete original 3,783-line review package:
  `.superpowers/sdd/profile-search-cleanup-complete-review.diff`
  — `cf161b748ee1f9e1ab65996ae52921ca6c9c61120636f5e34bff407da27b4cfd`.
- Frozen v1 correction delta:
  `.superpowers/sdd/profile-search-review-fix.diff`
  — `e986bfce2b44e6bb9e1182190e32ed548bead0a16fa106820bfad9dcc083d7b2`.
- Immutable v1 review input:
  `.superpowers/sdd/profile-search-review-fix-review-input.md`
  — `93b496784898485507f3ee14cf6f7477e2fea8c0ead3e983f228fcc7b6d97dfd`.
- V1 20-path manifest:
  `.superpowers/sdd/profile-search-review-fix-final20.sha256`
  — `3be6621b625701ea020469991885cadded2c165e8232177e761626a8da3ce200`.
- Frozen cumulative v2 correction delta:
  `.superpowers/sdd/profile-search-review-fix-v2.diff`
  — `74457293dd01e66be49331b73efd3c498172d740cd7c12e20eff2d4688290d91`.
- Final v2 20-path manifest:
  `.superpowers/sdd/profile-search-review-fix-v2-final20.sha256`
  — `003aa2f592d5177713fb54c8bbd9bd04d06d215df2dc79cb24c955f00f7d83cd`.
- Frozen author v2 report:
  `.superpowers/sdd/profile-search-review-fix-v2-report.md`
  — `b60c763bfa3b4cc88cb0ed4664699e222fa5f9d68e7086baeaae5a76188ae123`.

I read the complete v1 correction and the complete test-only v2 delta, inspected
the current production and relevant tests directly, and independently ran
`shasum -a 256 -c` on the final v2 manifest: all 20 paths reported `OK`.
The original and v1 evidence remain separate and unchanged.

## Spec compliance evidence

### Exact, finalizer-first diagnosis

`SqlProfileDataDestroyer._destroy_profile_search_dependencies` still calls
`finalize_revoked_subject_provider_calls_in_transaction` first in the existing
destruction UoW. It catches only `RuntimeError`, then requires both:

- exact exception class: `type(error) is RuntimeError`;
- exact sole argument:
  `("provider_route_authority_metadata_corrupt",)`.

Every different exception type, RuntimeError subclass, argument shape, and
RuntimeError reason is re-raised unchanged. The correction neither replaces nor
simulates successful finalization.

Only after that exact generic error does the coordinator pass the same active
transaction to
`require_profile_search_graph_integrity_in_transaction`. The helper delegates
to the shared graph reader rather than the cleanup-complete check, so a healthy
retained target route is permitted during diagnosis. Demonstrated search
corruption raises one of the approved pending classifications. If the search
graph is healthy, the following bare `raise` preserves the original generic
provider metadata exception.

### Read-only global graph and missing discovery artifacts

The diagnostic helper creates no nested UoW and performs no writes. The shared
graph reader uses only source SELECTs plus parsing and exact validators. Its
second pass now queries bound calls for every current canonical search route,
independently of receipt and consume-marker discovery:

- a surviving call without an exact consume marker is
  `profile_search_receipt_integrity`;
- a marked route without exactly one matching call is the same integrity
  failure;
- exact call binding remains required;
- receipts remain independently discovered and must reference consumed routes;
- orphan markers remain globally classified regardless of expiry;
- a genuinely unconsumed current route with no call remains valid graph state;
- terminal accounting calls without a current route do not acquire invented
  historical search ownership.

This closes the original marker-dependent blind spot for target and unrelated
routes, including absence of both marker and receipt.

### Error separation and rollback

The correction does not catch `PermissionError`,
`ProviderRevocationEvidenceQuarantined`, settlement/quarantine exceptions, or
the finalizer's other RuntimeError reasons. The existing accounting and
quarantine path therefore remains distinct. A genuine malformed non-search
provider envelope with a healthy search graph retains the exact original
`RuntimeError("provider_route_authority_metadata_corrupt")`.

Diagnosis runs inside the same destruction transaction. Any pending
classification or re-raised provider/accounting error escapes before search
destruction, inventory closure, or commit. The reviewed full-service assertions
compare the complete destruction-UoW snapshot—settings, profiles, owner state,
provider calls, reservations, cost ledger, revocation outbox/effects, and
idempotency rows—while explicitly allowing only the already accepted,
separately committed session clearing. The deletion job remains open. The
correction does not mask or convert the original accounting and quarantine
controls.

### Regression coverage

The 24 full-service corruption cases use authentic
reserve/consume/provider-finish/settlement/receipt chains and cross:

- target and unrelated search ownership;
- cascade and non-cascade destruction;
- SQL-valid malformed route metadata;
- route/call request mismatch;
- complete evidence, missing marker, and missing marker plus receipt;
- a valid bound call missing both marker and receipt.

They require exact `ManagedBackupReconciliationPending`,
`profile_search_receipt_integrity`, open deletion job, accepted session
precommit, and unchanged destruction-UoW state.

The two non-search controls construct real LLM reservations, redaction
evidence, canonical provider envelopes, and provider calls. They prove a
healthy target/unrelated search graph does not translate genuine non-search
metadata corruption.

The standalone graph cases cover valid and mismatched current-route calls with
both discovery artifacts absent, byte-exact source preservation, and scoped
read-only SQL tracing.

V2 correctly changes the existing settled-call/missing-marker expectation from
`profile_search_evidence_retained` to
`profile_search_receipt_integrity`. The fixture has a genuine provider call,
so the old expectation contradicted the strengthened integrity contract. V2
also adds genuine reserve-and-persist-only controls with no consume, call,
marker, receipt, or ledger: the target route remains
`profile_search_evidence_retained`, while the unrelated route passes graph
integrity unchanged. Production did not change between v1 and v2.

## Code quality

The correction is narrow and localized:

- one small public graph-integrity helper exposes the existing reader without
  duplicating graph policy;
- one two-pass graph change separates marker discovery from current-route call
  discovery;
- one exact integration-boundary exception diagnosis preserves finalizer order
  and original exception identity;
- tests use real persisted flows and bounded SQL corruption rather than mocked
  finalizer success.

The code does not add suppression, a fallback success path, mutation during
diagnosis, inferred ownership, source purging, or a shared abstraction beyond
the existing graph contract. I found no separate maintainability, scope,
security, or test-quality defect.

## Runtime evidence disposition and cannot verify

I did not execute any gate. The frozen author report records:

- Pre-v2 affected run `98481`: **413 passed, 1 failed, 6 warnings**. The sole
  failure was the now-corrected old missing-marker expectation; this is
  historical partial evidence, not a final-v2 pass.
- Final-v2 focused run `61439`: **46 passed, 2 warnings**, comprising the
  complete 20-case integrity module plus 26 full-service/control cases.
- Ruff check and format-check on the four correction paths passed.
- Mypy on the two production paths reported no issues, with the existing
  unused-override note.

Those results are author-supplied runtime evidence, not independently executed
by this reviewer. Root's final 18-module gate was still running when this source
review froze; no outcome from it is accepted or implied here.

The SQL trace rejects unclassified statements and observes only reads plus
transaction-control verbs, but it is not a direct assertion of a specific
rollback event. Source `finally` rollback and full snapshot preservation
provide the reviewed rollback evidence. Existing LangChain deprecation,
assertion-rewrite, and multiprocessing-fork warnings remain visible and are not
resolved by this correction.

No claim is made about final root runtime acceptance, release-script gates,
future Search Status tests, installed state, commissioning, home readiness, or
full Phase 1 completion.
