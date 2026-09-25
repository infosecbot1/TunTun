# Owner budget/provider reads — Task 1 report

## Status

DONE_WITH_CONCERNS. The pure review and catalog assessment contracts are implemented in the
four owned Task 1 paths. Existing provider enforcement and `ProviderReviewStore` behavior were
not changed, and no store method was added. No Git write, install, dependency, network, listener,
browser, real database, Keychain, provider, robot, or VPN operation was performed.

The only concerns are inherited tooling diagnostics: one pre-existing Ruff formatter preference
in the untouched review persistence code, the existing LangGraph pending-deprecation warning,
and a pytest plugin assert-rewrite warning in the covering selection. Functional verification is
green.

## Files

- Modified `apps/core/src/tuntun_core/services/providers/review.py` only by adding the frozen
  assessment type, pure assessment helpers, and `assess_openai_review`.
- Added `apps/core/src/tuntun_core/services/budget/catalog_assessment.py`.
- Added `tests/unit/providers/test_owner_review_assessment.py`.
- Added `tests/unit/budget/test_catalog_assessment.py`.
- Added this report.

No other path was edited by this task. The captured `owner-budget-provider` 306-path dirty
baseline and parallel work were preserved.

## TDD evidence

Initial RED command:

```text
.venv/bin/pytest tests/unit/providers/test_owner_review_assessment.py tests/unit/budget/test_catalog_assessment.py -q --tb=short
```

Result: exit 1, `49 failed, 1 warning`; each failure was the explicit runtime
`assess_openai_review interface is missing`, `assess_route_prices interface is missing`, or
`assess_fx interface is missing` assertion. A prior collection attempt exposed the absent new
module; the test import was corrected to a runtime interface assertion before accepting RED.

Initial focused GREEN used the same command: exit 0, `49 passed, 1 warning`.

Supplemental self-review RED covered malformed URL ports, partially initialized source objects,
late-year-9999 interval overflow, bounded Unicode compatibility, and malformed identity slots.
After correcting one test-only missing import, the behavioral selection failed in the six expected
classification paths. The subsequent edge GREEN was `10 passed, 44 deselected, 1 warning`.
Control-character handling was separately observed RED (`1 failed`) and GREEN
(`2 passed, 28 deselected, 1 warning`).

Final focused command:

```text
.venv/bin/pytest tests/unit/providers/test_owner_review_assessment.py tests/unit/budget/test_catalog_assessment.py -q --tb=short
```

Pre-review bookkeeping correction: root's fresh run after the control-character test existed was
`55 passed, 1 warning`; the earlier `54` count omitted that already-added test.

## Required covering verification

```text
.venv/bin/pytest tests/unit/providers/test_owner_review_assessment.py tests/unit/budget/test_catalog_assessment.py tests/security/test_provider_review_freshness.py tests/unit/budget/test_pricing.py -q --tb=short
```

Fresh final result: exit 0, `146 passed, 2 warnings in 20.23s`. The warnings were the inherited
LangGraph pending-deprecation warning and pytest's already-imported
`tests.fixtures.provider_routes` assert-rewrite warning.

Static commands and results:

```text
.venv/bin/ruff check apps/core/src/tuntun_core/services/providers/review.py apps/core/src/tuntun_core/services/budget/catalog_assessment.py tests/unit/providers/test_owner_review_assessment.py tests/unit/budget/test_catalog_assessment.py
```

Exit 0: `All checks passed!`

```text
.venv/bin/ruff format --check --range=299-430 apps/core/src/tuntun_core/services/providers/review.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/services/budget/catalog_assessment.py tests/unit/providers/test_owner_review_assessment.py tests/unit/budget/test_catalog_assessment.py
```

Exit 0: the review assessment range and the three wholly owned new files are formatted.

```text
.venv/bin/mypy --strict apps/core/src/tuntun_core/services/providers/review.py apps/core/src/tuntun_core/services/budget/catalog_assessment.py
```

Exit 0: `Success: no issues found in 2 source files` (plus mypy's existing unused-section note).

A full-file formatter check on `review.py` reports one formatter-only join of the existing
`INSERT INTO runtime_settings...` string at current v2 line 542. Running the same check against a
`git show HEAD:` copy reports the identical baseline diagnostic at old line 405. It was left
unchanged to honor Task 1's assessment-only ownership and preserve enforcement source.

## Self-review against the brief

- Review precedence is structure/commitment, time, route coverage, identity availability,
  identity drift, then existing current enforcement. Only missing/invalid omit stored metadata.
- The assessment accepts only the three configured owner-console tuples; unsupported route/time
  inputs raise `TypeError` rather than fabricating evidence state.
- Review storage parsing reuses `_parse_review` and `_parse_storage_timestamp`; the final current
  result calls `_require_current_review_for_identity`. No `BaseException` is caught.
- Identity absence/malformed representation is unavailable; a well-formed binding mismatch is
  drifted. Missing slots and str-subclass fixed Keychain fields fail closed.
- Catalog validation checks exact tuple/dataclass shapes, integer-not-bool rates and tier bounds,
  UTC intervals, bounded non-C0/DEL Unicode version/source text, source URLs/digests, and existing
  full-schedule invariants. Malformed ports and missing slots become invalid, not raw exceptions.
- Current price and FX results reuse `current_prices`/`current_fx`. Price selection operates on
  actual tier schedules, returns no metadata for missing/invalid/ambiguous, chooses unique earliest
  future then unique latest expired schedules, and includes future overlap starts in next-change.
- All three real OpenAI route source digests are retained independently; no aggregate digest is
  synthesized. FX is assessed independently from route prices.

## Independent-review repair

The first independent review returned Needs fixes for two reproduced gaps: price callers accepted
independent provider/model/category slugs rather than only the three configured tuples, and an
ordinary exception from an arbitrary `tzinfo.utcoffset()` callback could escape instead of becoming
an argument error or invalid source evidence.

Repair RED/GREEN command:

```text
.venv/bin/pytest tests/unit/providers/test_owner_review_assessment.py tests/unit/budget/test_catalog_assessment.py -q --tb=short -k 'throwing or time_control_flow or three_configured'
```

RED: exit 1, `6 failed, 2 passed, 55 deselected, 1 warning`. The six failures were the expected
ordinary callback escapes and missing `TypeError` for Qwen/wrong-pair callers. The two control-flow
tests passed before the fix, proving existing `BaseException` propagation.

GREEN: exit 0, `8 passed, 55 deselected, 1 warning`.

The repair now restricts `assess_route_prices` callers to exactly
`(openai,gpt-transcribe,stt)`, `(openai,gpt-5.6-sol,llm)`, and `(openai,tts-1,tts)` while retaining
Qwen/other rows as valid catalog contents. Caller time callback `Exception` becomes `TypeError`;
source callback/comparison `Exception` becomes invalid evidence; `BaseException` is never caught.
Tests cover immediate and re-entrant source callbacks.

Fresh repaired focused command:

```text
.venv/bin/pytest tests/unit/providers/test_owner_review_assessment.py tests/unit/budget/test_catalog_assessment.py -q --tb=short
```

Result: exit 0, `63 passed, 1 warning in 0.55s`.

Fresh repaired covering command:

```text
.venv/bin/pytest tests/unit/providers/test_owner_review_assessment.py tests/unit/budget/test_catalog_assessment.py tests/security/test_provider_review_freshness.py tests/unit/budget/test_pricing.py -q --tb=short
```

Result: exit 0, `154 passed, 2 warnings in 20.49s`; warnings remain the inherited LangGraph
pending-deprecation and pytest provider-routes assert-rewrite warnings.

Fresh repaired static commands:

```text
.venv/bin/ruff check apps/core/src/tuntun_core/services/providers/review.py apps/core/src/tuntun_core/services/budget/catalog_assessment.py tests/unit/providers/test_owner_review_assessment.py tests/unit/budget/test_catalog_assessment.py
.venv/bin/ruff format --check --range=299-435 apps/core/src/tuntun_core/services/providers/review.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/services/budget/catalog_assessment.py tests/unit/providers/test_owner_review_assessment.py tests/unit/budget/test_catalog_assessment.py
.venv/bin/mypy --strict apps/core/src/tuntun_core/services/providers/review.py apps/core/src/tuntun_core/services/budget/catalog_assessment.py
```

All exit 0: Ruff check reports `All checks passed!`; the owned review range and three new files are
formatted; strict mypy reports `Success: no issues found in 2 source files` plus its inherited
unused-section note. The full-file baseline formatter concern documented above is unchanged.

## Cross-task GET-representation follow-up

After component acceptance, root reproduced a strict projection mismatch: C1 controls and all-zero
digests could be classified current by assessment, then rejected by the accepted GET evidence DTOs.
The follow-up tests project assessment results through the real `OwnerPriceEvidenceView`,
`OwnerFxEvidenceView`, and `OwnerReviewEvidenceView` models rather than duplicating DTO rules.

Follow-up RED/GREEN command:

```text
.venv/bin/pytest tests/unit/providers/test_owner_review_assessment.py tests/unit/budget/test_catalog_assessment.py -q --tb=short -k 'controls_never or zero_price or zero_fx or zero_review or nonzero_digest_boundary or nonzero_review_digest'
```

RED: exit 1, `8 failed, 8 passed, 63 deselected, 1 warning`. The eight failures were both review
source/dashboard zero digests, price/FX C1 boundaries U+0085 and U+009F, and price/FX zero source
digests. Existing C0/DEL cases and minimally nonzero/ordinary Unicode boundaries passed.

GREEN: exit 0, `16 passed, 63 deselected, 1 warning`.

The pure-read assessment now rejects C0, C1 and DEL from bounded catalog strings, and rejects only
the all-zero value from exposed price/FX source and review source/dashboard digests. Ordinary
Unicode and the nonzero `00...01` digest boundary remain current and project successfully. Existing
enforcement/admission and accounting were not changed.

Fresh follow-up focused command:

```text
.venv/bin/pytest tests/unit/providers/test_owner_review_assessment.py tests/unit/budget/test_catalog_assessment.py -q --tb=short
```

Result: exit 0, `79 passed, 1 warning in 0.94s`.

Fresh follow-up covering command:

```text
.venv/bin/pytest tests/unit/providers/test_owner_review_assessment.py tests/unit/budget/test_catalog_assessment.py tests/security/test_provider_review_freshness.py tests/unit/budget/test_pricing.py -q --tb=short
```

Result: exit 0, `170 passed, 2 warnings in 31.24s`; only the inherited LangGraph and pytest
assert-rewrite warnings remain.

Fresh follow-up static commands:

```text
.venv/bin/ruff check apps/core/src/tuntun_core/services/providers/review.py apps/core/src/tuntun_core/services/budget/catalog_assessment.py tests/unit/providers/test_owner_review_assessment.py tests/unit/budget/test_catalog_assessment.py
.venv/bin/ruff format --check --range=299-445 apps/core/src/tuntun_core/services/providers/review.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/services/budget/catalog_assessment.py tests/unit/providers/test_owner_review_assessment.py tests/unit/budget/test_catalog_assessment.py
.venv/bin/mypy --strict apps/core/src/tuntun_core/services/providers/review.py apps/core/src/tuntun_core/services/budget/catalog_assessment.py
```

All exit 0 with the same inherited mypy note and full-file formatter concern already documented.

## Frozen four-path hashes

```text
ffb65ab7b38beb7ddcfa2fe06cb06532bea770d7332841dc372df18e023385e6  apps/core/src/tuntun_core/services/providers/review.py
8badd434a5e0ea3cbc41e5dff8c426605a3d7de343fe9bbef6fb19fdb850c175  apps/core/src/tuntun_core/services/budget/catalog_assessment.py
9aa9cae5dcfdc66b1b4f1d8538620a4cc6913864dce02a46f88f096db17244b7  tests/unit/providers/test_owner_review_assessment.py
4af798557ec91fd8a23a92949dcccddd7c4ad1a245ea15f03a5c2f43958de9c9  tests/unit/budget/test_catalog_assessment.py
```

These hashes were captured before this report was written. Root should recalculate them for its
baseline-relative review package because no freeze mechanism prevents concurrent workspace edits.
Per the plan, independent review is intentionally left to root rather than dispatched from this
Task 1 worker.
