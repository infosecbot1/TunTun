# Task 4 report: exact Unicode profile-read label fidelity

## Scope

Owned production source: `apps/core/src/tuntun_core/api/profile_consent_dtos.py`.
Owned test: `tests/contract/test_owner_profile_read_label_fidelity.py`.

The repair preserves `display_label` exactly in `ProfileSummaryView` and its
`ProfileView` subclass while retaining the inherited contract normalization for
all other values. `ProfileListView` removes the raw `profiles` subtree before
parent recursive normalization; JSON inputs are then validated through the
existing rebuilt field annotation and `TypeAdapter.validate_json(strict=True)`.
No unchecked model construction, serializer override, schema change, or global
normalization change was used. A field validator continues to reject labels
that cannot be encoded as UTF-8.

## TDD evidence

Before any production-source edit:

```text
PYTHONPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/testing/src:packages/privacy_atomic/src \
  .venv/bin/python -m pytest -q tests/contract/test_owner_profile_read_label_fidelity.py
```

Result: `6 failed, 17 passed, 1 warning`. All six failures were the expected
behavioral mismatch (`'Café' != 'Cafe\u0301'`) across summary/detail
constructors, Python/JSON validation, nested list publication, and exact-label
reuse for export/delete. The warning was the existing
`LangChainPendingDeprecationWarning` from `langgraph.checkpoint.base`.

After the minimal source repair, the initial focused run produced
`23 passed, 1 warning`. The completed focused test module, including additional
negative JSON cases, produced `28 passed, 1 warning`.

## Final verification

The final combined test/static command was:

```text
PYTHONPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/testing/src:packages/privacy_atomic/src \
  .venv/bin/python -m pytest -q \
    tests/contract/test_owner_profile_read_label_fidelity.py \
    tests/contract/test_owner_profile_consent_dtos.py
.venv/bin/ruff check \
  apps/core/src/tuntun_core/api/profile_consent_dtos.py \
  tests/contract/test_owner_profile_read_label_fidelity.py
.venv/bin/ruff format --check \
  apps/core/src/tuntun_core/api/profile_consent_dtos.py \
  tests/contract/test_owner_profile_read_label_fidelity.py
.venv/bin/python -m py_compile \
  apps/core/src/tuntun_core/api/profile_consent_dtos.py \
  tests/contract/test_owner_profile_read_label_fidelity.py
MYPYPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/testing/src:packages/privacy_atomic/src \
  .venv/bin/python -m mypy --strict \
    apps/core/src/tuntun_core/api/profile_consent_dtos.py
git diff --check -- \
  apps/core/src/tuntun_core/api/profile_consent_dtos.py \
  tests/contract/test_owner_profile_read_label_fidelity.py
```

Results:

- pytest: `50 passed, 1 warning` (the same inherited LangChain warning)
- Ruff: `All checks passed!`
- Ruff format: `2 files already formatted`
- `py_compile`: exit 0
- strict mypy: `Success: no issues found in 1 source file`
- `git diff --check`: exit 0

A one-off, non-checked-in comparison imported the exact pre-task backup and
asserted complete `model_json_schema()` equality for `ProfileSummaryView`,
`ProfileView`, and `ProfileListView`. All three comparisons reported
`schema identical`. No permanent test depends on the transient backup path.

Coverage includes decomposed combining characters, emoji/ZWJ and legal spaces;
summary/detail/list constructors; Python mappings; JSON; nested raw mappings;
prebuilt models; Python/JSON roundtrips; and reuse in existing export/delete
requests. Negative cases cover wrong types, empty/control/overlong labels,
surrogates and invalid JSON UTF-8, unknown fields, strict nested types, and
malformed nested profile values.

## Frozen hashes

```text
65cc35c49ad65dc747ba24d573d9fc0e5bcd7513fdd59c971b4ba8c66310e014  /private/tmp/tuntun-owner-reads-before.YOpkUU/profile_consent_dtos.py
ac733db51bd2ece2fe4032102bba6e6319135f07c73f3e915c530c5a87e7eb69  apps/core/src/tuntun_core/api/profile_consent_dtos.py
8a1c75bdd743358569a3a512a2fb2b27517e0947fef645725aaa0a2ff7c8e5e7  tests/contract/test_owner_profile_read_label_fidelity.py
```

These source/test files are frozen for root integration and independent review.

## Limits

This task changes only profile-read label validation behavior. It does not alter
profile storage, reader policy, route behavior, inactive-profile visibility, or
any other DTO. No network, install, new environment, live data, secret,
hardware, staging, or commit operation was performed.
