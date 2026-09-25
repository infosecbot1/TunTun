# Release-script type-contract repair — independent source review

Date: 2026-09-23  
Reviewer: `/root/release_script_typing_independent_review`  
Scope: the six-file prepared repair in
`/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.

## Verdicts

- **Spec Compliance:** source changes conform to the bounded design and
  implementation brief. Runtime, formatter, lint, and strict typing gates are
  still unverified and remain required before repair acceptance.
- **Code Quality:** no actionable defect found in the reviewed source delta.
  This is a source-review conclusion, not a runtime or type-check PASS.
- **Unique findings:** Critical **0**, Important **0**, Minor **0**.
- **Disposition:** no source correction requested from this review; proceed to
  the explicitly authorized runtime gates when the sole-runtime owner returns
  the lane. The held `jsonschema` dependency diagnostic is still open.

## Inputs and provenance

I read the complete design, implementation brief, implementation report,
diagnosis, and 399-line review package, then inspected the actual changed source
and relevant producer/consumer definitions. The reviewed input hashes are:

| Input | SHA-256 |
|---|---|
| `docs/superpowers/specs/2026-09-23-release-script-type-contracts.md` | `e78e806af18ae386c36160f558b70838f8e78d59246f6509e1508b41cbf45e1b` |
| `.superpowers/sdd/release-script-typing-implementation-brief.md` | `070e03f6ff1c175e00015fda25771b1c56bec535188874f59f498f322adeb1db` |
| `.superpowers/sdd/release-script-typing-implementation-report.md` | `c5fc310294c6df7f5893f7922347320ccf517fff80c314155cbb536258eee293` |
| `.superpowers/sdd/release-script-typing-review.diff` | `5ee7518fe50bc9622baeb9238feafdeee415e5a3d10efc27fbdc8fa2a0a5ac62` |

All six current-file hashes matched the implementation report. All six preserved
before-image hashes also matched its recorded dirty baselines. I independently
recomputed the six labeled unified diffs and compared the concatenation with
the supplied review package; `cmp` exited 0 (source check `2e2155`). The package
therefore describes these actual before/current pairs, not a clean-HEAD diff
that could accidentally include or omit previous dirty work.

| Reviewed file | Current SHA-256 |
|---|---|
| `scripts/record_family_stage.py` | `fc097920d2ca5e472f75a1a9b4afe3f063d5687191d0c7066d89777534954875` |
| `scripts/run_acceptance.py` | `3c324da0f295b75d09228652d9ed66b0f8cd14b71fb0b57070022579b9335aa4` |
| `scripts/release_ceremony_composition.py` | `c6cbb869a32d8cb84f11ed25c9691ac02cf8bed687461281493fd3fbcbfb00ea` |
| `scripts/approve_family_review.py` | `e465265f392895b8aff598d749b8f54293ccd66d6a3ad774c1f8f2c48e5770a7` |
| `scripts/approve_p1r0.py` | `1dca483c158897f4854fff48f24628b17fe4342732a577dc18c50d9f16c39863` |
| `tests/acceptance/test_release_action_approval.py` | `dad33fbdedf9ff35a166dc6b6361afbcbb4e36960d43f4de4ffa39248f1a8e84` |

The second permitted test module is not in the repair delta. Unrelated profile
correction work and other existing dirty changes are outside this review.

## Spec-compliance evidence

### Dependency admission and exact result checks

`scripts/approve_family_review.py:125-166` and
`scripts/approve_p1r0.py:111-150` add the four specified local protocols and four
TypeGuard predicates. Public constructors still accept `object`. The predicates
perform exactly the previous ordered callable lookups: flow first, then
`commitment`, then `verify_owner` or `verify`. Short-circuiting and the original
constructor TypeError text are preserved. There is no runtime protocol-membership
substitution, new fallback, cast, or suppression in the delta.

The family service still checks exact `Commitment`, `ReleaseActionExecution`,
and `AuthContext` classes at lines 169-204. The P1R0 service still checks exact
request/binding, execution, and auth classes at lines 156-182. Both still consult
the used-receipt set before verification, use `execution.consumed_at`, and add
the receipt only after successful verification. P1R0 execution and verification
remain awaited; the family methods remain synchronous.

P1R0's `commitment` return annotation at line 153 matches the actual production
producer, `PersistedReleaseActionReceiptVerifier.commitment` in
`scripts/release_action_approval.py:163-176`. Its body is the unchanged delegated
call. The accepted design deliberately leaves the exact commitment checks at
`scripts/verify_p1r0.py:106` and `:115`; they were not removed or replaced by the
annotation. Callable admission is not runtime validation of arbitrary method
signatures or return types, and this review does not claim that it is. The repair
preserves that existing boundary and the downstream rejection checks.

### Concrete composition contracts

The TYPE_CHECKING imports at
`scripts/release_ceremony_composition.py:70-88` are paired with postponed
annotations. All eight specified return annotations name the classes actually
constructed or returned by the corresponding unchanged builders:

| Builder | Current declaration |
|---|---|
| `latency_receipt_verifier` | line 638, `PersistedLatencyDeviationReceiptVerifier` |
| `family_review_receipt_verifier` | line 715, `PersistedReleaseActionReceiptVerifier` |
| `family_review_approval_service` | line 734, `PersistedFamilyReviewApprovalService` |
| `family_review_binding_context` | line 754, `FamilyReviewBindingContext` |
| `p1r0_approval_service` | line 772, `PersistedP1R0ApprovalService` |
| `p1r0_receipt_verifier` | line 794, `PersistedReleaseActionReceiptVerifier` |
| `p1r0_binding_context` | line 811, `P1R0BindingContext` |
| `_release_receipt_verifier` | line 1067, `PersistedReleaseActionReceiptVerifier` |

The actual verifier methods accept the dictionary payloads and expose the
specified synchronous/asynchronous operations. I checked the relevant producer
definitions in `scripts/release_action_approval.py:163-219` and
`scripts/approve_latency_deviation.py:262-289`, and the consumer contracts in
`scripts/record_family_stage.py:137-147`,
`scripts/release_evidence_gate.py:59-62,83-107`, and
`scripts/verify_p1r0.py:34-42`. The two `cast(Any, verifier)` wrappers are removed
at composition lines 865-870 without changing evaluation or construction order.
Other existing repository-port casts remain outside the change.

### Request narrowing and async ownership

Only the three internal request parameters change to the exact two-member union
at composition lines 1446, 1465, and 1577. Public entry points at lines 1421-1442
still accept `object` and reject non-exact request classes before entering the
shared implementation. Both branch checks and the terminal TypeError remain in
`_draft_for_request` at lines 1595-1614.

The authenticated diff contains no changes to the execute/verify await sites,
`drain` calls, cleanup-failure notes, one-shot state, binding checks, transaction
commit order, or action receipt creation. I inspected the surrounding actual
implementation at composition lines 1408-1632, including cleanup on both normal
and exceptional paths. No runtime ownership change was found in this delta.

### Observation parsing, review tuple, and signed bytes

`scripts/record_family_stage.py:1133-1149` explicitly supplies all eight metrics
and all three booleans, in the same order as `_ZERO_METRICS` and
`_SAFE_START_FIELDS` at lines 72-86. Each uses the unchanged exact-int/exact-bool
parser at lines 1463-1472. Surrounding closed-shape, candidate, time, installed
artifact, prior review, and child parsing remain unchanged. No dataclass field
default is silently substituted for an omitted metric or boolean.

The `tuple[SignedEvidence, ...]` annotation at line 1339 preserves the same
initial owner-review tuple and conditional adult-review append, including the
existing child/adult-review admission conditions.

`scripts/run_acceptance.py:1642-1645` still copies the mapping, removes only
`signature`, and invokes the same canonicalizer with the same payload. The
canonicalizer's actual declaration and implementation at
`packages/contracts/src/tuntun_contracts/base.py:352-358` returns bytes. Removing
the two identity casts introduces no source-level change to signed bytes.

### Tests and repair scope

The added test functions at
`tests/acceptance/test_release_action_approval.py:61-122` enumerate the six
required method positions and both missing/non-callable forms: twelve cases.
Every case mutates only the selected dependency/method, leaves the other
required methods callable, constructs the actual persisted service, and asserts
the exact original TypeError. Existing concrete-service acceptance cases are
preserved, including consumed-at checks at lines 271-330. Existing composition
coverage also constructs and executes the production services and checks factory
closure before disposal in
`tests/acceptance/test_release_ceremony_family_actions.py:266` onward.

These new tests cover compatibility of existing rejection behavior. Neither
their source presence nor this review is a behavioral RED or GREEN result.
The source delta adds no dependency, configuration, stub, schema, core, SQL,
installed-data, key, or policy change. It retains the previously existing
`dict[str, Any]` payload shape and adds no new broad Any escape hatch.

## Cannot verify and remaining gates

1. No Python/import, pytest, Ruff, mypy, SQL, or Node execution was authorized
   or performed by this reviewer. Test collection, all twelve new cases,
   existing acceptance/lifecycle behavior, import behavior, formatting, and
   typing success remain unverified.
2. The historical 19-error static RED is attributed to root terminal `417b6d`;
   I did not reproduce it. Source inspection supports the specified repair
   mapping, but cannot prove that 18 diagnostics disappear or that no new
   diagnostic is exposed. The future full five-script mypy output is required.
3. The `jsonschema` missing-stubs diagnostic remains an explicitly held
   dependency item, not a defect introduced here and not waived. A future run
   reporting only that diagnostic is still nonzero, not whole-script PASS.
4. The brief's exact five-module acceptance command, exact changed-path
   formatting/lint checks, all-five-script strict mypy invocation, and the
   release partial-runtime/evidence-async lifetime regressions must run after
   explicit runtime handoff. Any subsequent source correction or formatting
   change must be checked against these reviewed hashes and re-reviewed in
   proportion to its delta.
5. This review does not establish installed release operation, real signing,
   provider/device connectivity, home readiness, commissioning, or Phase 1
   completion.

Only this report was written, using `apply_patch`. All other reviewer operations
were read-only source inspection, hashing, or diff comparison; no Git mutation,
dependency operation, external action, real credential access, or child agent
was used.
