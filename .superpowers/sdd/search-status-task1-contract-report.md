# Search Status Task 1B contract implementation report

Date: 2026-09-22

## Outcome and scope

Implemented only the released Task 1B contract boundary:

- `SearchActionDraft` remains the one V1 class and flat-union member for the two
  existing search action names.
- Added semantic profile/session scope, exact session target/revision validation,
  an always-wrap fail-closed compatibility serializer, and a model-local public
  JSON-schema hook.
- Valid profile and historical experimental full serialization omits exactly the
  three new scope fields, preserving the old canonical representation. Valid
  session serialization retains all three fields.
- Added truthful `citation_status="unavailable"` while retaining the existing
  status footprint and inherited owner DTO.
- Did not change canonicalization, cryptography, provenance, registry, validator,
  action union, routes, storage, permissions, generated artifacts, profile/session
  persistence, provider behavior, or frontend code.

`apps/core/src/tuntun_core/api/search_dtos.py` was inspected and remained byte
identical. `tests/integration/actions/test_action_repository.py` also remained byte
identical because the accepted real-service compatibility suite already exercises
reopen, restage, redisplay, durable replay, authenticated projections, write counts,
and dispatch counts.

## Released inputs and preserved evidence

- Contract brief SHA-256:
  `4a1b985878ff3d21b54240ed5e00116a1fc756b1f3306307ddce04ae520d159e`
- Serializer blueprint SHA-256:
  `53d53dfae37ec7311a68326380b3ea667e3baf7c16a8e8b2b250ae3ebf17663a`
- Immutable oracle SHA-256 and size:
  `750e20afcc959f2373e6dd068e441169a8be0cd82aa8aececf8b7842c073e14e`,
  95,192 bytes (unchanged)
- Frozen compatibility helper SHA-256:
  `53d564577b76834db16a9925cf638e5d60a7404b8ea6f76095402922ce857995`
  (unchanged)
- Frozen codec/loader SHA-256:
  `61f6330ddcec5f374f4eb31579582863ff99ded3f23bc123c66cca57851996e7`
  (unchanged)

All nine root before-copies were revalidated before editing. Their hashes remain:

| Before-copy | SHA-256 |
| --- | --- |
| `contracts-actions.py` | `192ef0e8cb1a60eda69aab00903c8ba38eee62bf16ad25b706a54f88f39f1e1f` |
| `contracts-search.py` | `c66b38267b75db9e6cd5a40f55337022e80db5269c1db786f401c3d2f95f1883` |
| `api-search-dtos.py` | `787392a3e5270c786ce91f055c6eaac0a1c305465f5c80f140bc730674e6ef56` |
| `test-search-contracts.py` | `196d6faf5ee55eebd4dc52d608f93a39a73169b42687a84aecb2d40d7ea8c964` |
| `test-search-openapi.py` | `a5f7e144607d4ca3a8ab6cbdeeb3bd63dab1063ab3b8ae47618895dc137a3b70` |
| `test-action-proposal-crypto.py` | `91ea08ef9b2acf6525ced72f5c602ee912d8c8673f3eeef11fa5315bab2c0ef7` |
| `test-action-provenance.py` | `3800ddb21b678193b6a9d8fc4c250e5592147ff0c0cc4307677fa1dfa74d5f3c` |
| `test-search-canonical-compatibility.py` | `b60d386023e9a407f415d5ff602656bffbaa82c531099e1996f1be06bdb30d4a` |
| `test-action-repository.py` | `9aa2e225e4eae4deee5e2d6e574b0aec67816329beec9763c85b11fc61f953fa` |

## TDD evidence

Production source still matched the old frozen hashes when the focused RED ran.

Focused RED command:

```text
.venv/bin/python -m pytest tests/contract/search/test_search_contracts.py::test_search_status_citation_state_can_truthfully_be_unavailable tests/contract/search/test_search_contracts.py::test_search_action_scope_truth_table_and_strict_revision tests/contract/search/test_search_contracts.py::test_search_scope_canonical_bytes_preserve_profile_and_bind_session tests/contract/api/test_search_openapi.py::test_search_status_owner_dto_inherits_truthful_unavailable_citation_state tests/integration/actions/test_search_canonical_compatibility.py::test_legacy_encoder_rejects_every_post_extension_search_draft -q -m "not live_cloud and not reachy_hardware"
```

Result: exit 1, 5 failed, one pre-existing LangChain warning. The failures were
the intended behavioral gaps: `unavailable` absent from the literal; `scope`
absent from the old model; explicit scope/target/revision rejected as extra fields;
and the old historical encoder still accepting an old-shape object. There were no
import, fixture, helper, oracle, or baseline setup failures.

After the minimal production patch, the same focused command was rerun unchanged.
Result: exit 0, 5 passed, one pre-existing LangChain warning.

An expanded iteration over contract/API/security/compatibility tests then produced
227 passed, one expected capture skip, and one warning. Self-review expanded the
session/experimental hostile matrix to both dump modes and all direct/flat/nested/
JSON/canonical paths, and added frozen-oracle noncanonical-profile checks. The final
exact acceptance run below includes that strengthened coverage.

Review follow-up used
`.superpowers/sdd/search-status-task1-contract-review.md`, SHA-256
`d811cb96d03fb8b791f1a97b01ca382ca039d867036ab029aa6cc12e8a473134`.
Root accepted I1 and I2 as bounded test fixes with no demonstrated production
defect. Therefore no artificial behavioral RED was created: the added real-entry
regression verifies the already-implemented guard through the coordinator/UoW,
and I2 only consolidates existing assertions. Focused follow-up command:

```text
.venv/bin/python -m pytest tests/contract/search/test_search_contracts.py::test_invalid_search_cannot_escape_direct_flat_or_nested_serialization tests/contract/search/test_search_contracts.py::test_invalid_session_and_experimental_shapes_always_fail_closed tests/integration/actions/test_search_canonical_compatibility.py::test_malformed_mapper_output_rejects_without_persistence_or_dispatch tests/integration/actions/test_search_canonical_compatibility.py::test_synthetic_uow_rolls_back_rows_but_preserves_dispatch_observation tests/integration/actions/test_search_canonical_compatibility.py::test_frozen_pre_extension_oracle_reopens -q -m "not live_cloud and not reachy_hardware"
```

Result: exit 0; **279 passed, 1 warning in 1.40s**. The positive controls include
genuine historical provider dispatch and the explicit rollback-observation check
that proves provider observations are not erased by synthetic UoW rollback.

## Final acceptance evidence

Exact pytest gate:

```text
.venv/bin/python -m pytest tests/contract/search/test_search_contracts.py tests/contract/api/test_search_openapi.py tests/security/test_action_proposal_crypto.py tests/security/test_action_provenance.py tests/integration/actions/test_search_canonical_compatibility.py tests/integration/actions/test_action_repository.py tests/unit/actions/test_action_validator.py tests/contract/test_v1_types_and_ports.py -q -m "not live_cloud and not reachy_hardware"
```

Result: exit 0; **485 passed, 1 skipped, 1 warning in 12.70s**.

- Skip: only the deliberately opt-in, pre-extension capture test; post-extension
  capture was not enabled or rerun.
- Warning: existing `LangChainPendingDeprecationWarning` from
  `langgraph/checkpoint/base/__init__.py:17` about `allowed_objects`.

Exact Ruff check gate:

```text
.venv/bin/python -m ruff check packages/contracts/src/tuntun_contracts/actions.py packages/contracts/src/tuntun_contracts/search.py tests/contract/search/test_search_contracts.py tests/contract/api/test_search_openapi.py tests/security/test_action_proposal_crypto.py tests/security/test_action_provenance.py tests/integration/actions/test_search_canonical_compatibility.py tests/integration/actions/test_action_repository.py
```

Result: exit 0, `All checks passed!`

Exact Ruff format gate:

```text
.venv/bin/python -m ruff format --check packages/contracts/src/tuntun_contracts/actions.py packages/contracts/src/tuntun_contracts/search.py tests/contract/search/test_search_contracts.py tests/contract/api/test_search_openapi.py tests/security/test_action_proposal_crypto.py tests/security/test_action_provenance.py tests/integration/actions/test_search_canonical_compatibility.py tests/integration/actions/test_action_repository.py
```

Result: exit 0, `8 files already formatted`.

Exact strict mypy gate:

```text
.venv/bin/python -m mypy --strict packages/contracts/src/tuntun_contracts/actions.py packages/contracts/src/tuntun_contracts/search.py
```

Result: exit 0, `Success: no issues found in 2 source files`. Mypy also emitted
the repository's existing note about unused platform override sections.

Independent fresh-cache strict mypy gate:

```text
.venv/bin/python -m mypy --strict --cache-dir /private/tmp/search-status-task1-rereview-mypy.1mNXei packages/contracts/src/tuntun_contracts/actions.py packages/contracts/src/tuntun_contracts/search.py
```

Result: exit 0, `Success: no issues found in 2 source files`, with the same existing
unused-section note. The cache directory was created by `mktemp -d` for this run.

## Exception and fail-closed boundary map

Observed and asserted with malformed unchecked search objects:

| Boundary | Observed exception/result |
| --- | --- |
| Direct `model_dump` in Python/JSON, default warnings | `PydanticSerializationError` |
| Direct `model_dump` in Python/JSON, `warnings=False` | `PydanticSerializationError` |
| Flat `TypeAdapter(ActionProposalDraft)` Python/JSON | `PydanticSerializationError` |
| Nested unchecked `ValidatedActionProposal` Python/JSON/`model_dump_json` | `PydanticSerializationError` |
| Standalone/nested `canonical_bytes` | `PydanticSerializationError` |
| Scope-field display exclusions on standalone/nested malformed objects | `PydanticSerializationError` before exclusion can hide the state |
| Deleted required scope attribute | `PydanticSerializationError` |
| `ActionProposalProvenance.attach` on malformed draft | `PydanticSerializationError`; no attestation accepted |
| Subsequent provenance lookup without accepted attachment | `PermissionError("action_proposal_provenance_mismatch")` |
| `ActionValidator.validate` on malformed exact draft type | `PydanticSerializationError` (not normalized to `PermissionError`) |
| `ActionProposalCrypto.seal` on malformed nested proposal | `PydanticSerializationError`; no envelope produced |
| Real `MutationCoordinator.prepare` with genuinely mapped/attached draft mutated unchecked afterward | `PermissionError("action_proposal_provenance_mismatch")`; all proposal/prepared/receipt/approval/grant/claim stores and write/commit/dispatch counters unchanged |

The I1 entry-point regression uses the frozen synthetic `_Harness`, real mapper,
real provenance, validator/proposal service, crypto, coordinator and UoW. It does
not stub those boundaries: it mutates the mapper's returned draft only after the
real mapper attached provenance, then asserts rejection and an exact empty-state/
counter snapshot. The immutable real-service harness additionally retained original
write counts and provider dispatch counts across historical restage/redisplay/
executed-receipt replay.

## Coverage summary

- Profile omitted defaults and explicit semantic defaults converge to one old
  canonical representation; all old nullable fields remain present.
- Original frozen profile no-web, controlled-with-consent, experimental, and
  unaffected-control draft/proposal bytes reopen unchanged through real crypto,
  provenance, storage projections, restage, prepared redisplay, and durable replay.
- The frozen historical codec rejects every real post-extension search model,
  including a valid `conversation_session` draft, while decoding its pinned old
  field inventory unchanged.
- Authenticated profile plaintext with explicit default scope/null target keys is
  semantically accepted without canonical enforcement, normalizes back to the
  immutable old bytes, and is rejected with `require_canonical=True` for both the
  frozen draft and frozen proposal.
- Profile/session, target S/T, and revision R/R+1 produce distinct actual draft and
  proposal canonical bytes, crypto commitments, and provenance commitments.
- Hostile construction/copy/mutation covers unknown and known-wrong discriminators
  (`timer.create`), scope/action/type attacks, nonpositive/bool/string/float revision,
  invalid/missing targets, experimental/session crossover, default and suppressed
  serializer warnings, and partial display exclusions.
- Both complete hostile matrices now call one narrow seven-path assertion helper,
  retaining every seed/update/construction/mode/warnings combination while removing
  the duplicated direct/flat/nested/JSON/canonical assertion algorithm.
- A malformed unchecked mapper output is driven through the real owner prepare
  entry point. Rejection leaves stored evidence, writes, commits, and provider
  dispatches unchanged; adjacent positive controls prove dispatch-counter wiring
  and rollback visibility.
- Standalone and containing-union validation/serialization schemas remain closed,
  retain the full exact field set and constraints, validate as JSON Schema 2020-12,
  and encode the profile/session dependency in both modes. Both invocation orders
  and repeated generation preserve runtime serialization. JSON Schema's valid
  mathematically integral `1.0` case is tested separately from Pydantic's strict
  Python/JSON identity rejection.
- The owner API DTO field footprint/registration remains unchanged, and both its
  in-memory schema and rendered in-memory OpenAPI expose the new literal.

## Changed paths and final hashes

| Path | Final SHA-256 |
| --- | --- |
| `packages/contracts/src/tuntun_contracts/actions.py` | `9cd980c09b8a9f6e85595631b73e4b50160b627266465a65e9e6271c0d7c7d6f` |
| `packages/contracts/src/tuntun_contracts/search.py` | `9ede8a9a785d6b736bd18dcc53f657fb70c7d8876071192face52ef0bae8bd07` |
| `tests/contract/search/test_search_contracts.py` | `4988472e05268e7b5a5b755b9d8ccb2d35519242e71da3d887a5ccd7ab247066` |
| `tests/contract/api/test_search_openapi.py` | `5e1c5acdbb733c7077bd33cb98012be9f1ea6593550b7855aff842c829ae04e0` |
| `tests/security/test_action_proposal_crypto.py` | `f05527990ea7776791ac2ebe2ede8d043d9568fd6453dead7e88eeee2346e56e` |
| `tests/security/test_action_provenance.py` | `264ff85668307cd7cc67f62fa5ca35b8a2fb0f64effc7329acbbf3559df0f09b` |
| `tests/integration/actions/test_search_canonical_compatibility.py` | `a9a6e3cfb00114798ce5c592075ad7fd486037551941d97d62698cc8ef2678de` |

The two inspected-but-unchanged owned paths retain their before hashes:

- `apps/core/src/tuntun_core/api/search_dtos.py`:
  `787392a3e5270c786ce91f055c6eaac0a1c305465f5c80f140bc730674e6ef56`
- `tests/integration/actions/test_action_repository.py`:
  `9aa2e225e4eae4deee5e2d6e574b0aec67816329beec9763c85b11fc61f953fa`

The complete contextual before-relative review artifact is
`.superpowers/sdd/search-status-task1-contract-review.diff`, SHA-256
`be807c1f9129ac7a0fee7c3e3dbb32c5a1c2abc422cce8e0b1c033af3110b125`.
The remaining changed documentation path is this report itself,
`.superpowers/sdd/search-status-task1-contract-report.md`; its final digest is
recorded in the handoff message to avoid a self-hash cycle.

## Remaining gates and concerns

- Generated schema/OpenAPI/client/fixture writes remain deliberately pending Task 11.
- Fresh `action.parameters` and prepared-intent scope/target/revision binding remains
  Task 6; this report does not claim that representation alone grants authority.
- No live-cloud, browser, Reachy, external provider, installed database, credential,
  VPN, listener, or device gate was run. Task 1B is not complete Search Status or
  full Phase 1 delivery.
- No nested-union fallback or schema-closure issue was observed; no model-local
  scope expansion was needed.
- The baseline LangChain warning and mypy unused-section note remain disclosed;
  neither was suppressed or expanded into package/configuration scope.

## Runtime and handle return

All Python commands completed synchronously. No background terminal session,
listener, database connection, browser, provider, device, or SQL handle was opened.
There are no terminal/session handles to return. Synthetic Python/SQL runtime
ownership is explicitly returned to root with this report. The two temporary mypy
cache directories include `/private/tmp/search-status-task1-rereview-mypy.1mNXei`;
none is a running handle.

No Git write, install, download, network access, external system, or generated
artifact write occurred.
