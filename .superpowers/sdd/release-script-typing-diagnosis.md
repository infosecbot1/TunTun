# Release-script typing diagnosis

Date: 2026-09-23  
Scope: source/offline diagnosis only; no Python/import, mypy, pytest, SQL, Node,
network, dependency install, configuration edit, production edit, or test edit was
performed. The authoritative error inventory is root terminal `417b6d`, as
recorded in `search-revocation-accounting-root-acceptance.md`: 19 errors in the
five scripts below. This report is a repair preflight, not a fix or PASS claim.

## Executive diagnosis

The 19 diagnostics reduce to six causes:

1. Two ordinary inference gaps in `record_family_stage.py`: heterogeneous
   dataclass arguments supplied by dynamic `dict` splats, and a one-element
   fixed tuple later widened to two elements.
2. Concrete production objects are erased to `object` by composition builder
   return annotations, so valid family/P1R0 verifier, binding-context, and
   approval-service calls are rejected statically.
3. The two persisted approval wrappers accept dependencies as `object`; the
   existing callable guards preserve runtime rejection but do not narrow those
   objects for mypy.
4. `_ProductionReleaseActionFlow` deliberately admits `object` at its two
   public entry points and checks exact request classes, but its shared internal
   methods keep the erased `object` type and access three common request fields
   before either exact-class branch.
5. `run_acceptance.py` casts a value already declared as `bytes` back to
   `bytes`; strict mypy correctly reports the cast as redundant.
6. The installed/locked `jsonschema` distribution is untyped and there is no
   installed/locked stub distribution or repository adapter. That one error
   needs dependency approval rather than suppression.

None of these causes justifies widening an authority interface, removing an
exact runtime type check, substituting a fake/default service, or adding
`Any`, `cast`, or `type: ignore` to make the diagnostics disappear.

## Per-error evidence and smallest compatible repair

Line numbers refer to the current working-tree sources inspected for this
report. Root's inventory abbreviated the diagnostic text; the source-level
cause is shown for every one of the 19 entries.

| # | Diagnostic site | Actual source evidence and root cause | Smallest behavior-preserving typed repair |
|---:|---|---|---|
| 1 | `scripts/record_family_stage.py:1133` | `_ConfiguredFamilyStageCollector.collect` splats a runtime `dict[str, int]` and then a `dict[str, bool]` into `FamilyStageObservation`. A dynamic string-keyed mapping cannot prove which dataclass fields receive which value types. All values have already passed `_exact_int`/`_exact_bool`; the problem is keyword-name precision, not validation. | Pass the eight zero metrics and three safe-start booleans as explicit named arguments, retaining the same `_exact_int(raw.get(...))` and `_exact_bool(raw.get(...))` calls. Keep `_ZERO_METRICS`/`_SAFE_START_FIELDS` for the other validation and payload loops. Do not replace validation with a broad typed mapping. |
| 2 | `scripts/record_family_stage.py:1326` | `reviews = (_load_signed(args.owner_review),)` is inferred as fixed `tuple[SignedEvidence]`; `+=` with the adult review produces a two-element tuple. Runtime behavior is already correct. | Declare `reviews: tuple[SignedEvidence, ...]` at initialization. No list conversion is needed. |
| 3 | `scripts/record_family_stage.py:1336` | `composition.family_review_receipt_verifier(...)` is annotated `object`, while `assemble_family_trial` requires `FamilyReviewReceiptVerifier`. The actual builder delegates to `_release_receipt_verifier`, which always constructs `PersistedReleaseActionReceiptVerifier`; that concrete class supplies `commitment` and `verify_owner`. | Give `_release_receipt_verifier` and `family_review_receipt_verifier` the concrete `PersistedReleaseActionReceiptVerifier` return contract (TYPE_CHECKING import is sufficient under postponed annotations). Do not cast the result at the caller. |
| 4 | `scripts/record_family_stage.py:1381` | The same erased builder result is passed to `verify_trial`, which also requires `FamilyReviewReceiptVerifier`. | Same composition return-contract repair as #3; no caller annotation or cast is necessary. |
| 5 | `scripts/run_acceptance.py:16` | Strict mypy sees `jsonschema` as an installed but untyped third-party package. Local evidence is detailed below. | Approval-gated: add the maintained `types-jsonschema` stub distribution to the root dev dependency group and lock it, after an authorized package/version compatibility check. Do not copy the neighboring `# type: ignore[import-untyped]` pattern and do not add a blanket mypy override. |
| 6 | `scripts/run_acceptance.py:1645` | `canonical_mapping_bytes` is declared at `packages/contracts/src/tuntun_contracts/base.py:352` to return `bytes`; `payload` is already `dict[str, Any]`, hence already a `Mapping[str, Any]`. Both casts are unnecessary, and the outer `cast(bytes, ...)` is reported redundant. | Return `canonical_mapping_bytes(payload)` directly. Canonicalization and signature bytes are unchanged. |
| 7 | `scripts/release_ceremony_composition.py:1579` | `_draft_for_request(request: object, ...)` reads `request.expires_at` before the exact `FamilyReviewApprovalRequest` / `P1R0ApprovalRequest` branches. Both real request dataclasses have an aware `datetime expires_at`. | Keep the public `object` admission and exact `type(...)` rejection in `execute_family_review`/`execute_p1r0`, but type the post-check internal chain (`_execute_and_close`, `_execute`, `_draft_for_request`) as `FamilyReviewApprovalRequest | P1R0ApprovalRequest` using TYPE_CHECKING imports. |
| 8 | `scripts/release_ceremony_composition.py:1581` | Same erased internal request; both concrete request types have `candidate_version: str`. | Same exact union repair as #7. |
| 9 | `scripts/release_ceremony_composition.py:1582` | Same erased internal request; both concrete request types have `candidate_commit: str`. Branch-only fields remain accessed only after exact-class checks at 1584 and 1591. | Same exact union repair as #7. Retain both exact checks and the terminal `TypeError`; no permissive structural runtime admission is needed. |
| 10 | `scripts/approve_family_review.py:140` | The constructor verifies that `receipt_verifier.commitment` is callable but stores the value as `object`; mypy cannot infer an attribute contract from `getattr`/`callable`. | Add a private `_FamilyReviewReceiptVerifier` protocol with exactly `commitment(str, dict[str, Any]) -> object` and `verify_owner(UUID, ActionBinding, datetime) -> object`, plus a `TypeGuard` predicate implementing the current two callable checks. Keep the constructor parameter `object`; reject on a false predicate; store only the narrowed value. The wrapper's existing exact `Commitment` and `AuthContext` checks remain authoritative. |
| 11 | `scripts/approve_family_review.py:155` | The same issue affects `action_flow.execute_family_review`; the actual production flow and test flow both implement it. | Add a private `_FamilyReviewActionFlow` protocol with `execute_family_review(FamilyReviewApprovalRequest, ActionBinding) -> object`, narrowed by a `TypeGuard` whose body is the existing callable check. Keep the returned `object` so the existing exact `ReleaseActionExecution` rejection remains meaningful. |
| 12 | `scripts/approve_family_review.py:171` | Same erased receipt verifier as #10, now at `verify_owner`. | Covered by the exact narrow verifier protocol and unchanged exact result check in #10. |
| 13 | `scripts/approve_family_review.py:380` | `family_review_binding_context()` constructs `FamilyReviewBindingContext` but declares `object`; `approve_family_review` requires the concrete context. | Annotate the composition builder as `FamilyReviewBindingContext` using a TYPE_CHECKING import. Retain construction and `__post_init__` validation unchanged. |
| 14 | `scripts/approve_family_review.py:381` | `family_review_approval_service()` constructs `PersistedFamilyReviewApprovalService` but declares `object`; the caller requires `FamilyReviewApprovalService`. | Annotate the builder with the concrete `PersistedFamilyReviewApprovalService` return type. Its public methods structurally satisfy `FamilyReviewApprovalService` after #10-12. No fake/default adapter and no cast. |
| 15 | `scripts/approve_p1r0.py:125` | `receipt_verifier` is stored as `object`; callable checks do not provide a `commitment` attribute. The actual production verifier returns `Commitment`. | Add a private `_P1R0ReceiptVerifier` protocol with `commitment(str, dict[str, Any]) -> Commitment` and async `verify(UUID, ActionBinding, datetime) -> object`, narrowed by a `TypeGuard` that preserves the existing callable checks. Change `PersistedP1R0ApprovalService.commitment` from `Any` to `Commitment`; this is a truthful contract, not suppression, and runtime return behavior remains unchanged. |
| 16 | `scripts/approve_p1r0.py:134` | `action_flow` is stored as `object`; the actual production/test flows both expose async `execute_p1r0`. | Add `_P1R0ActionFlow` with async `execute_p1r0(P1R0ApprovalRequest, ActionBinding) -> object` and narrow with a current-check-equivalent `TypeGuard`. Keep the result as `object` and retain the exact `ReleaseActionExecution` check. |
| 17 | `scripts/approve_p1r0.py:150` | Same erased verifier as #15 at async `verify`; exact `AuthContext` validation follows. | Covered by #15; retain exact result validation. |
| 18 | `scripts/approve_p1r0.py:345` | `p1r0_binding_context()` constructs `P1R0BindingContext` but declares `object`. | Annotate the composition builder as `P1R0BindingContext` via TYPE_CHECKING import; retain concrete construction and fail-closed `__post_init__`. |
| 19 | `scripts/approve_p1r0.py:346` | `p1r0_approval_service()` constructs `PersistedP1R0ApprovalService` but declares `object`. | Annotate the builder with concrete `PersistedP1R0ApprovalService`. After #15-17 it structurally satisfies `P1R0ApprovalService` without a cast. |

## Composition contract cleanup required with the repair

The current dirty composition also contains two adjacent suppressions at
`scripts/release_ceremony_composition.py:856-863`: both latency and family
receipt verifiers are wrapped in `cast(Any, ...)` when building
`VerificationDependencies`. They were not counted among terminal `417b6d`'s
19 errors because they suppress checking. A compliant implementation should
remove them rather than leave a nominally green gate with missing contracts:

- Type `latency_receipt_verifier` with its concrete
  `PersistedLatencyDeviationReceiptVerifier` return.
- Type `_release_receipt_verifier`, `family_review_receipt_verifier`, and
  `p1r0_receipt_verifier` with concrete
  `PersistedReleaseActionReceiptVerifier` returns.
- Pass those results directly to `VerificationDependencies`.

This is annotation cleanup only. It must not alter runtime construction,
registration, closure order, passkey-file requirements, candidate binding, or
the verifier's persisted-authority checks. The unrelated existing `Any` casts
on SQL repository ports are outside this 19-error repair and must not be used as
a precedent for the release-script contracts.

## Why TypeGuard is the compatible approval-wrapper repair

Directly changing the persisted-service constructors from `object` to protocol
parameters would make production calls type-check, but it would no longer
express the present untrusted dependency-admission boundary at the constructor.
Blind casts would hide it. A small `TypeGuard` predicate can perform exactly the
same checks the constructors perform today:

- family action flow: `execute_family_review` is callable;
- family receipt verifier: `commitment` and `verify_owner` are callable;
- P1R0 action flow: `execute_p1r0` is callable;
- P1R0 receipt verifier: `commitment` and `verify` are callable.

The constructor still receives `object`, the same missing/non-callable
dependencies still raise the same `TypeError`, and the method results still
cross the existing exact-class checks before authority is accepted. Do not use
`@runtime_checkable` protocol membership as a replacement: runtime protocol
checks are primarily structural attribute checks and are not a faithful
substitute for the current explicit callable predicates.

## jsonschema dependency finding

Read-only local evidence:

- Root `pyproject.toml` has strict mypy and dev stubs only for PyYAML; it does
  not declare `types-jsonschema` and has no jsonschema mypy override.
- `apps/core/pyproject.toml` declares runtime `jsonschema>=4.25,<5`.
- `uv.lock` resolves `jsonschema==4.26.0`; neither the lock nor installed
  metadata contains `types-jsonschema`.
- Installed metadata is `Name: jsonschema`, `Version: 4.26.0`.
- The installed `jsonschema` package has annotated Python source but no
  `py.typed` marker and no package `.pyi` files, so PEP 561 consumers must treat
  it as untyped.
- `run_acceptance.py` uses only
  `Draft202012Validator(schema).validate(instance)` and
  `ValidationError.message`, but repository search found no existing typed
  adapter for even that narrow surface.

A new local stub/adapter would itself become an unverified contract for a
third-party library and would still need an import strategy; it is not an
existing trusted boundary. The honest repair is therefore approval to add the
maintained stub distribution to root dev dependencies and refresh `uv.lock`.
The exact `types-jsonschema` version constraint remains intentionally
unselected: determining its current compatibility requires the prohibited
package-index/lock operation. If dependency approval is denied, this one error
remains open; an ignore or global override is not a valid repair.

## Exact future implementation ownership

Subject to root adjudication and explicit handoff, the minimal source set is:

- `scripts/record_family_stage.py`
- `scripts/run_acceptance.py`
- `scripts/release_ceremony_composition.py`
- `scripts/approve_family_review.py`
- `scripts/approve_p1r0.py`

Boundary-regression tests, if added, belong only in:

- `tests/acceptance/test_release_action_approval.py`
- `tests/acceptance/test_release_ceremony_family_actions.py`

Dependency files are approval-gated, not implicitly owned:

- `pyproject.toml`
- `uv.lock`

No core production module, SQL migration, release schema, acceptance fixture,
or accounting source needs to change for these 19 diagnostics.

## Test coverage and required verification after handoff

Existing behavior coverage that should be rerun after implementation:

- `tests/acceptance/test_family_trial.py`
  - configured observation CLI exercises every explicit metric/boolean parse;
  - stage/review/trial tests cover exact family bindings and persisted receipt
    reopening;
  - trial assembly covers the variadic stage/review tuple behavior.
- `tests/acceptance/test_report_gate.py`
  - synthetic and production signing/verification exercise
    `_signature_payload` and both schema-validation call sites.
- `tests/acceptance/test_p1r0_approval.py`
  - exact P1R0 commitments, evidence binding, receipt verification, and
    rejection-before-passkey behavior.
- `tests/acceptance/test_release_action_approval.py`
  - real persisted family/P1R0 verifier paths plus concrete action-flow fakes;
  - confirms `ReleaseActionExecution.consumed_at` remains authoritative.
- `tests/acceptance/test_release_ceremony_family_actions.py`
  - concrete composition builders execute both family and P1R0 flows against
    real release runtimes, then reopen their persisted receipts and assert
    runtime/factory closure order.

Add focused constructor-boundary cases in
`tests/acceptance/test_release_action_approval.py` for missing and non-callable
methods on each of the four narrowed dependency roles. These tests should assert
the existing exact constructor `TypeError` messages. Add one composition
contract assertion per builder in
`tests/acceptance/test_release_ceremony_family_actions.py` only if the future
static gate does not itself cover the public return annotations; do not replace
the real-service test with protocol mocks.

The eventual verifier should run a focused strict mypy invocation containing
all five scripts together, then the five acceptance test modules above, then the
broader release/script gate selected by root. This diagnostic did not run any
of those commands and makes no green-gate claim.

## Uncertainties and holds

- The exact full mypy wording was not re-executed; error identity/count/lines
  come from root's accepted terminal `417b6d`, while causes were independently
  traced from current source.
- Adding the approved stub package could expose additional real jsonschema API
  diagnostics in other script files that currently carry import ignores or are
  outside root's seven-file command. Those must be reported, not suppressed.
- The working tree is intentionally dirty. A future implementer must re-check
  line numbers and diff only the explicitly handed-off files.
- No dependency version, runtime result, static PASS, or behavior PASS is
  asserted here.
