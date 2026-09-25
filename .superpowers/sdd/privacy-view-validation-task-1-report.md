# Privacy view validation task 1 report

Date: 2026-09-21  
Branch HEAD observed: `f779ee813929fdcf142d4adc681d2704c83f3a09`  
Scope: backend `PrivacyEffectStatusView` evidence validation only; this is a contract increment, not completion of the owner Privacy GET.

## Outcome

- `PrivacyEffectStatusView` now requires chronological absolute transition instants, including across same-zone DST folds.
- Positive states require the exact optional evidence presence specified by the design; `unverified` retains every chronological subset.
- A present deadline must be at or after revocation as an absolute instant, but does not cap a real late acknowledgement.
- Equality remains valid, including equal instants represented with different offsets.
- Public fields, enum values, `PrivacyView`, and the generation range `0..9007199254740991` are unchanged.
- Original datetime field values are retained; overflow-safe fixed-offset copies are used only for comparisons.

## TDD evidence

### Initial behavioral RED

Command:

```text
.venv/bin/pytest tests/contract/test_privacy_effect_evidence.py -q
```

Result: exit 1; `34 failed, 17 passed, 1 warning in 1.58s`. Failures were behavioral rather than collection/import errors. They demonstrated acceptance of extra positive-state evidence, reversed transition timestamps (including the required acknowledgement-before-request witness), and a deadline before revocation. Completed exec chunk: `5c3513`.

### Initial GREEN and regressions

Command:

```text
.venv/bin/pytest tests/contract/test_privacy_effect_evidence.py tests/contract/test_owner_operational_dtos.py tests/contract/test_owner_api_contract.py -q
```

Result after the prescribed validator replacement: exit 0; `80 passed, 1 warning in 0.82s`. Completed exec chunk: `427a14`.

### Independent review finding and resolution

Read-only reviewer `/root/privacy_validation_backend/privacy_backend_review` found one low-severity test-coverage gap: three sparse `unverified` reversal shapes were not explicit. Added cases for acknowledgement-before-revocation without request, proof-before-revocation without request/acknowledgement, and proof-before-request without acknowledgement. The resulting scoped gate passed `83 passed, 1 warning in 0.96s` (completed exec chunk `d60d7e`).

### DST-fold behavioral RED

Root supplied a reproduction showing Python same-`tzinfo` comparisons use wall-clock ordering across a fold. Tests were added before the production correction for:

- reversed absolute transition at the `America/New_York` 2026 fall-back fold;
- reversed absolute deadline at that fold;
- a valid forward absolute transition despite the wall clock moving backward.

Command:

```text
.venv/bin/pytest tests/contract/test_privacy_effect_evidence.py -q
```

Result: exit 1; `3 failed, 54 passed, 1 warning in 1.03s`. Both reversed absolute cases were accepted and the valid forward absolute transition was rejected, confirming the root cause. Completed exec chunk: `e8f849`.

Minimal production correction at this stage: compare normalized copies of transition/deadline values while retaining the original DTO field values.

### Aware-datetime boundary behavioral RED

Root then supplied a concrete regression showing that `.astimezone(UTC)` raises an uncaught `OverflowError` for otherwise valid aware values at the year-1/year-9999 boundaries. Public-model tests were added before the production correction for:

- accepted chronological transition/deadline evidence at both aware datetime boundaries;
- reversed absolute transitions near both boundaries;
- reversed absolute deadlines near both boundaries.

Command:

```text
.venv/bin/pytest tests/contract/test_privacy_effect_evidence.py -q
```

Result: exit 1; `6 failed, 57 passed, 1 warning in 1.22s`. All six cases failed through uncaught `OverflowError`, confirming that UTC conversion—not the policy—caused the regression. Completed exec chunk: `a9b7a3`.

Final minimal correction: `_fixed_offset_datetime` obtains and explicitly guards the aware offset, then replaces only the comparison copy's `tzinfo` with `datetime.timezone(offset)`. This preserves original fields, absolute ordering, DST-fold behavior, fractions, offsets, and the full existing datetime range without conversion overflow.

## Final verification

Commands and results after the final production/test edits:

```text
.venv/bin/pytest tests/contract/test_privacy_effect_evidence.py tests/contract/test_owner_operational_dtos.py tests/contract/test_owner_api_contract.py -q
```

Exit 0; `92 passed, 1 warning in 1.15s`. Completed exec chunk: `57607d`.

```text
.venv/bin/ruff check apps/core/src/tuntun_core/api/operational_dtos.py tests/contract/test_privacy_effect_evidence.py
```

Exit 0; `All checks passed!`. Completed exec chunk: `4129ca`.

```text
.venv/bin/ruff format --check apps/core/src/tuntun_core/api/operational_dtos.py tests/contract/test_privacy_effect_evidence.py
```

Exit 0; `2 files already formatted`. Completed exec chunk: `f8f239`.

```text
.venv/bin/mypy apps/core/src/tuntun_core/api/operational_dtos.py
```

Exit 0; `Success: no issues found in 1 source file`. Mypy also noted the pre-existing unused override section for `LocalAuthentication`, `Quartz`, and `Security`. Completed exec chunk: `f8bff2`.

```text
git diff --check -- apps/core/src/tuntun_core/api/operational_dtos.py tests/contract/test_privacy_effect_evidence.py
```

Exit 0 with no output.

The follow-up independent review by `/root/privacy_validation_backend/privacy_backend_review` reported **no findings** after the DST-fold correction. It separately observed `57 passed` for the focused new contract module and passing Ruff/format checks. The final independent review covering the subsequent aware-boundary correction is pending and will be commissioned by root as part of the whole-increment Task 1 spec/quality gate.

All commands completed directly; no persistent terminal sessions or live terminal handles remain.

## Final hashes

```text
0ebe5cadaeaf8cf606bd16ec75bd58368b03413ff2c9bc91cc4da7150bc1a0ad  apps/core/src/tuntun_core/api/operational_dtos.py
0ca4a86317b4b3be7298dd996cc658a0bdc63edd049a00dbd8cc10f4544971fb  tests/contract/test_privacy_effect_evidence.py
e8db805e66cf58823da91da8a31d1d164df4e0afbd910a06d5fa85d305f674e0  tests/contract/test_owner_operational_dtos.py
79b7108ff5bb8c39a37c91633777b1287c26e6434ba70ca27563b3dd8ffb7677  tests/contract/test_owner_api_contract.py
```

The two existing contract modules are included to identify the exact preserved regression inputs; this task did not edit them.

## Self-review

- The validator change is confined to ordering, exact positive-state presence, and deadline ordering.
- Fixed-offset comparison copies enforce absolute-instant order without conversion overflow, serialization, fraction truncation, or field replacement.
- All 40 state/presence combinations are covered, including all eight `unverified` subsets.
- Chronology coverage includes equality, different aware offsets denoting one instant, microsecond reversals, sparse reversals, DST-fold ambiguity, and both aware datetime boundaries.
- Deadline coverage includes absent/equal/after/before, DST-fold reversal, both aware datetime boundaries, and acknowledgement after deadline.
- No schema, registry, route, dependency, generation, updated-at, capability, or physical-verification policy was added.
- Existing dirty worktree content outside the owned files was preserved. No Git write, network, install, browser, listener, process discovery, hardware, provider, installed database, key, or credential action was performed.

## Concerns / remaining work

- Every pytest run emits the inherited LangGraph `allowed_objects` pending-deprecation warning from `.venv`; it is unrelated to these files.
- Final independent review of the aware-boundary correction and the exact baseline-relative diff packet is pending root orchestration after the browser reviewer frees an agent slot.
- The owner Privacy view remains intentionally unfinished in the areas listed by the design (runtime evidence production/provenance, rollback-only authenticated reader, post-auth native revalidation, production composition, and complete owner display).
