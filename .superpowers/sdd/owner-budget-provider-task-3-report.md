# Task 3 report — shared activation and authenticated owner reader

## Scope status

- Complete: bounded pure budget-freeze assessment and its actual `BudgetGuard`
  writer compatibility tests (prepared by root, now owned with this task).
- Complete: shared current OpenAI speech policy helper for a caller-owned
  transaction and already observed immutable runtime identity. It uses the
  existing `ProviderReviewStore` through a frozen no-I/O identity reader.
- Complete: shared `CurrentOpenAISpeechActivation` and exact STT/TTS
  policy/pair binding; installed live-cloud code delegates through compatibility
  aliases/wrappers.
- Complete: `SqlCloudActivationEvidenceStore.read_current_openai_speech_pair_in_uow`
  with no transaction ownership, canonical HMAC/currentness verification, bounded
  SQL reads, typed genuine absence, and generic malformed/unavailable failures.
- Complete: the authenticated `SqlOwnerProviderBudgetReader` and its real
  synthetic SQLCipher fixture. The implementation performs rollback-only initial
  owner authorization, cancellation-safe external identity observation outside
  SQL ownership, same-UoW reauthorization/evidence/accounting/freeze observation,
  terminal reauthorization, rollback, and temporal publication checks. The fixture persists
  owner/passkey/admin/WebAuthn session authority, commissions a current provider
  review, supplies distinct current price/FX records, and stores a genuinely
  signed current speech pair. It now covers happy rollback-only reads, exact cap
  equality, all freeze reasons, malformed freeze, owner/household denial,
  reservation-binding bijection, ambiguous household storage, and missing versus
  malformed speech activation without hiding valid budget totals. It also covers
  ordinary/malformed identity-source failure, missing/invalid review, strict
  catalog representation failures, optional Qwen, unreadable/overflow accounting,
  cancellation, revocation, backwards time, every expiry boundary and Singapore
  month rollover. Multiple canonical reservations may share one turn while the
  reservation/binding bijection remains exact. No permanent unavailable
  substitute was added.

No container, owner-builder, source-bundle, DTO, generated, admin app, or Task 1
review implementation was edited. No real provider, Keychain, installed database,
network or network listener, browser, robot, VPN, Git-write, dependency, signing,
or release operation was used.

## TDD evidence

### Freeze parser (root preparation handed off)

RED:

```text
.venv/bin/pytest tests/unit/budget/test_freeze_assessment.py -q --tb=short
59 intended runtime assertions failed for the missing module; no collection error.
```

Initial GREEN and later actual-writer coverage are recorded in
`.superpowers/sdd/owner-budget-provider-task-3-root-preparation.md`.

### Shared activation and caller-UoW store

RED:

```text
.venv/bin/pytest \
  tests/integration/storage/test_openai_speech_policy_worker_boundary.py::test_caller_transaction_policy_helper_uses_only_observed_identity \
  tests/integration/providers/test_sql_cloud_activation_evidence_store.py::test_sql_cloud_activation_store_reads_pair_in_caller_transaction_without_clock_or_write \
  tests/integration/providers/test_sql_cloud_activation_evidence_store.py::test_caller_transaction_pair_read_distinguishes_genuine_absence \
  tests/integration/providers/test_sql_cloud_activation_evidence_store.py::test_caller_transaction_pair_read_never_relabels_present_malformed_row_as_missing \
  tests/unit/poc/test_installed_live_cloud_production.py::test_shared_current_speech_activation_requires_same_policy_bound_pair \
  -q --tb=short
```

First run: 9 failed as intended for missing interfaces, except the oversize test
fixture itself initially violated the database JSON check. The fixture was
corrected to an oversized but valid JSON value, then its isolated RED was 3/3
expected missing-method assertion failures.

GREEN, exact same focused command:

```text
9 passed, 1 inherited LangChain warning in 1.98s
```

UTC caller-boundary RED was then added for the caller-UoW store, policy
helper, and shared pair binder. Before the implementation check, the three cases
failed because non-UTC observations reached the missing/normal behavior.
After requiring exact UTC in the three new public caller APIs, the unchanged
focused command passed:

```text
.venv/bin/pytest \
  tests/integration/providers/test_sql_cloud_activation_evidence_store.py::test_caller_transaction_pair_read_rejects_non_utc_observation_before_absence \
  tests/integration/storage/test_openai_speech_policy_worker_boundary.py::test_caller_transaction_policy_helper_requires_exact_utc_observation \
  tests/unit/poc/test_installed_live_cloud_production.py::test_shared_current_speech_activation_requires_exact_utc_observation \
  -q --tb=short

3 passed, 1 inherited LangChain warning in 0.82s
```

Full affected activation regression:

```text
.venv/bin/pytest \
  tests/unit/providers/test_openai_speech_activation_commissioning.py \
  tests/integration/storage/test_openai_speech_policy_worker_boundary.py \
  tests/integration/providers/test_sql_cloud_activation_evidence_store.py \
  tests/unit/poc/test_installed_live_cloud_production.py \
  -q --tb=short
```

Final fresh result:
`107 passed, 1 inherited LangChain warning in 16.48s`.

Freeze/accounting compatibility gate:

```text
.venv/bin/pytest tests/unit/budget/test_freeze_assessment.py \
  tests/unit/budget/test_accounting.py -q --tb=short
```

Final fresh result: `98 passed, 1 inherited LangChain warning in 1.20s`.

Offline installed guest PTT regression:

```text
.venv/bin/pytest tests/integration/test_installed_guest_ptt_offline.py -q --tb=short
```

Final fresh result: `1 passed, 1 inherited LangChain warning in 7.32s`.

### Authenticated reader

RED:

```text
.venv/bin/pytest \
  tests/integration/storage/test_owner_provider_budget_views.py::test_reader_interface_red_uses_real_persisted_owner_and_signed_sources \
  -q --tb=short
```

After correcting an unregistered fixture dependency, the setup completed and the
sole failure was:

```text
AssertionError: authenticated SQL owner provider/budget reader required
find_spec("tuntun_core.adapters.sqlcipher.owner_provider_budget_views") is None
```

After root confirmed independently accepted Task 1 v2/Task 2 v2 interfaces and
explicitly authorized production, this missing-interface RED was resolved with
the real reader rather than a permanent-unavailable substitute.

Additional real-fixture RED probes were run for wrong owner/household before
identity, missing/orphan/request/attempt/household binding failures, ambiguous
multi-household storage, and missing versus malformed activation:

```text
.venv/bin/pytest \
  tests/integration/storage/test_owner_provider_budget_views.py::test_wrong_household_and_owner_are_denied_before_runtime_identity \
  tests/integration/storage/test_owner_provider_budget_views.py::test_budget_denies_missing_or_orphan_or_mismatched_reservation_binding \
  tests/integration/storage/test_owner_provider_budget_views.py::test_budget_denies_ambiguous_multi_household_storage \
  tests/integration/storage/test_owner_provider_budget_views.py::test_provider_activation_failure_is_truthful_and_does_not_hide_budget_totals \
  -q --tb=short
```

Result: all 9 parametrized cases completed fixture setup and failed only at the
same explicit missing-module assertion (`9 failed, 1 inherited warning in
5.43s`). The happy test also records SQL statements and combines a no-DML
assertion with a full before/after database snapshot.

The identity/review/pricing independence REDs likewise completed setup and failed
only on the missing reader interface:

```text
.venv/bin/pytest \
  tests/integration/storage/test_owner_provider_budget_views.py::test_runtime_identity_failure_is_unavailable_without_hiding_budget_totals \
  tests/integration/storage/test_owner_provider_budget_views.py::test_missing_review_keeps_budget_totals_and_marks_policy_dependent_activation_unavailable \
  tests/integration/storage/test_owner_provider_budget_views.py::test_missing_route_price_blocks_only_that_route_and_preserves_budget_floor \
  -q --tb=short

3 failed at the explicit missing-module assertion, 1 inherited warning in 4.10s
```

The completed reader then passed the full real-fixture matrix:

```text
.venv/bin/pytest tests/integration/storage/test_owner_provider_budget_views.py \
  -q --tb=short

51 passed, 1 inherited LangChain warning in 33.39s
```

That matrix includes no-DML SQL observation plus whole-database before/after
snapshots, exact cap equality, all nine freeze reasons, malformed and
reservation-mismatched freeze, missing/orphan/mismatched binding denial,
multi-household denial, actual null terminal accounting, synthetic overflow
source failure, source-state independence, activation missing versus malformed,
optional Qwen, strict invalid-representation suppression, cancellation without a
detached identity worker, revocation across identity observation, terminal owner
expiry, backwards clocks, every evidence/owner expiry and month rollover.

Two late compatibility findings received focused RED/GREEN cycles:

```text
# Exact-type but partially initialized RuntimeProviderIdentity
1 failed with raw AttributeError
# after bounded field normalization
1 passed, 1 inherited warning

# Two valid reservation/binding pairs sharing one canonical turn_id
1 failed with owner_provider_budget_unavailable
# after removing only unsupported turn-id uniqueness
1 passed, 1 inherited warning in 1.11s
```

The second fix retains exact reservation/request/attempt/household association and
the reservation-to-binding bijection; it only restores the canonical guard's
supported one-turn-to-many-reservations behavior.

## Static checks

```text
.venv/bin/ruff check <Task 3 production and test paths>
All checks passed.
```

```text
.venv/bin/mypy --strict \
  apps/core/src/tuntun_core/adapters/sqlcipher/owner_provider_budget_views.py \
  apps/core/src/tuntun_core/adapters/sqlcipher/cloud_activation_evidence.py \
  apps/core/src/tuntun_core/services/providers/openai_speech_activation_commissioning.py \
  apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py \
  apps/core/src/tuntun_core/services/budget/freeze_assessment.py \
  --no-error-summary
```

Result: exit 0 with the inherited `pyproject.toml` unused-section note only.
Including the prepared reader test in strict mypy also surfaced pre-existing
errors in imported `tests/identity_support.py` and
`test_production_owner_passkeys.py`; the Task 3 file's one local unused-ignore was
removed before the production-scoped clean run.

Final format/lint/type command covered all ten Task 3 production/test paths:

```text
10 files already formatted
All checks passed!
pyproject.toml: note: unused section(s): module = ['LocalAuthentication']
```

## Frozen Task 3 path hashes

```text
a2c4ec807b51dd8492392f0853acceb01243cfac4275f9fc6972dc2f60545a0d  apps/core/src/tuntun_core/adapters/sqlcipher/owner_provider_budget_views.py
30ce1a9c1b8a11e732f564181f66624765a6a3577988bce3576566a68a11b5ba  apps/core/src/tuntun_core/services/budget/freeze_assessment.py
5b235d738874dd5a9a6eb822dbbe4a354cf6e9d3c345b25ac70a8164768d1c1f  apps/core/src/tuntun_core/adapters/sqlcipher/cloud_activation_evidence.py
7e4efbd81b6da2915438b0bb182d800db84f3b3fb89be9c14b7a319ba403ed6a  apps/core/src/tuntun_core/services/providers/openai_speech_activation_commissioning.py
6d1b5143ae3e25ac7d348851efdcdeb5b2d755e0d5ac5806ec18fcf0ca0efce5  apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py
aa77a97362b123137e0f495ab4cd5b77f7a641b6de3d5a79e7f0a7d7114cbd06  tests/integration/storage/test_owner_provider_budget_views.py
3867cbf3318d44b52642e1659b07e1469ea04d35240cd847091e983de9a06251  tests/unit/budget/test_freeze_assessment.py
b5bcaeb2a3bc18ed1d7384a71ae423c0041d3774ff952e49191af229267c58f9  tests/integration/providers/test_sql_cloud_activation_evidence_store.py
26550578e60b70fbbe215e3f347c319f9c339a97189c0febb706bb8488bd419f  tests/integration/storage/test_openai_speech_policy_worker_boundary.py
092c676400d5aa8dab436e5ea1ba0132c1429b7f7211a9a2a47df01c406e8fbe  tests/unit/poc/test_installed_live_cloud_production.py
```

These whole-path hashes were captured after the final focused gates. The shared
installed-production path also contains unrelated pre-existing dirty-worktree
changes; root's baseline-relative review packet must isolate the narrow Task 3
activation delegation rather than attributing the whole file diff to this task.

## Independent frozen-packet review

Root created the exact baseline-relative packet
`.superpowers/sdd/owner-budget-provider-task-3-v1-diff.md` and hash manifest
`.superpowers/sdd/owner-budget-provider-task-3-v1-hashes.json`. The independent
reviewer read the packet and full Task 3 requirements, independently matched all
ten current hashes, and confirmed unrelated installed-production changes were
excluded by the captured baseline.

Verdict: **READY**; spec compliance **Pass**; code quality **Pass**; zero
Critical, Important, or Minor findings. The reviewer specifically checked owner
authorization ordering, off-lock identity I/O and cancellation, immutable UoW
transfer, reservation/binding bijection plus same-turn compatibility,
accounting/freeze truthfulness, provider evidence and publication boundaries,
activation absence versus malformed evidence, and exception privacy. No further
Task 3 source changes were recommended.
