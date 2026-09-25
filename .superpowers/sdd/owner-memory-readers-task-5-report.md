# Owner memory readers Task 5 — production composition and route acceptance

Status: `FROZEN_FOR_V2_REVIEW`

## Scope and ownership

Task 5 completed only its root-approved production composition, route-boundary,
and acceptance files:

- `apps/core/src/tuntun_core/bootstrap/owner_read_views.py`
- `apps/core/src/tuntun_core/bootstrap/owner_mutations.py`
- `apps/core/src/tuntun_core/api/owner_reads.py`
- `tests/unit/api/test_owner_read_composition.py`
- `tests/integration/storage/test_owner_read_runtime.py`
- `tests/integration/storage/test_owner_memory_read_runtime.py`
- `tests/integration/api/test_owner_app_composition.py`
- this report

Tasks 1–4 source/tests, shared fixtures, schema/contracts, migrations, generators,
dependencies, Git state, live systems, listeners, browsers, installed databases,
Keychain, credentials, SSH/VPN, robot/provider, and release/deployment were not
changed. Task 4 reader source/tests remained owned by its independent worker.

## Implemented production boundary

- `build_owner_read_ports` now requires exact `LocalMemoryQueryService` and
  `ActionProposalService` dependencies, validates them before source construction,
  constructs one `SqlOwnerMemoryReader`, and binds that one reader's `memory` and
  `memories` methods to the two existing owner read ports.
- `build_owner_profile_mutation_runtime` forwards the identity-equal existing
  `ActionMemoryRuntime.memory_queries` and `.action_proposals`. It constructs no
  fallback reader, consent/commitment service, or second authentication authority.
- All five auth slots still share the one exact existing
  `ProductionOwnerPasskeyAuthService`, and the memory reader receives its
  `auth.sessions` instance.
- Memory detail and list successful results now retain their exact top-level and
  opaque-list structural allowlists, then pass a private memory-only strict
  reconstruction boundary. It dumps Python values with serializer warnings as
  errors, validates through the exact expected memory model with `strict=True`,
  requires exact class and equality, and rechecks the detail handle/list shape.
- Ordinary reader, result-attribute, dump, serialization, and validation failures
  become the existing exact `503 owner_read_unavailable` response. The final fresh
  owner-context check remains after reconstruction and outside its catch, preserving
  the existing verified-request `401 owner_session_rejected` behavior. Request 422,
  initial-auth 401, other routes, global `ContractModel`, schema, and wire DTOs are
  unchanged.

## TDD evidence

Fresh pre-source composition RED:

```text
.venv/bin/pytest tests/unit/api/test_owner_read_composition.py -q
6 failed, 1 passed, 1 warning in 0.50s
```

The failures were the intended missing exact constructor arguments, dependency
forwarding, shared memory reader, and port bindings.

Fresh pre-source route-boundary RED:

```text
.venv/bin/pytest \
  tests/integration/api/test_owner_app_composition.py::test_owner_memory_detail_rejects_exact_body_with_mismatched_content_kind \
  tests/integration/api/test_owner_app_composition.py::test_owner_memory_list_rejects_exact_item_with_invalid_nested_impact \
  tests/integration/api/test_owner_app_composition.py::test_owner_memory_detail_rejects_exact_body_missing_required_field -q
3 failed, 2 warnings in 1.01s
```

The failures proved an exact-class semantic mismatch could reach response
serialization, an invalid nested impact could return 200, and an exact instance
missing a required detail field could escape the uniform 503 boundary.

Root's later source review identified one additional ordinary access before the
conversion catch. A focused missing-handle regression was added and observed RED:

```text
.venv/bin/pytest \
  tests/integration/api/test_owner_app_composition.py::test_owner_memory_detail_rejects_exact_body_missing_handle -q
1 failed, 1 warning in 0.99s
```

It reproduced the uncaught `memory_handle` access as a 500/protocol failure. The
minimal correction placed that access inside the memory-only uniform-error boundary.
The four exact malformed-result regressions then passed together (`4 passed, 1
warning in 0.58s`).

## Actual production-session acceptance

The in-process runtime suite uses the real child writer path, ephemeral P-256 owner
authenticator and proof key, production owner session authority, the production ASGI
application, private synthetic SQLCipher, and the same canonical memory query/action
proposal objects used by mutation composition.

Its positive prerequisite prepares, signs, verifies, and executes the child memory
decision, checks the persisted full preference body privately, lists metadata-only
`opaque_admin`, and uses the returned handle unchanged for exact authorized detail.
Every negative first establishes a successful real list/detail in the same fixture.
Coverage includes malformed/tampered/cross-session/wrong-scope/stale-version/unknown/
deleted handles, corrupted source/receipt authority, session/credential/owner
revocation, final-route revocation, exact nested malformed successful DTOs, a real
authenticated pending direct delete, and successor-owner opaque detail.

The read-phase observers prove rollback-only UoWs, no DML or session refresh, no
memory/proposal body SQL for list/opaque/denied paths, and only the permitted
authenticated `action_proposals` encrypted-envelope reload for pending direct delete.
The BODY detail path alone selects memory content. Initial auth rejection is asserted
without requiring a nonce; verified responses and post-verification failures retain
strict rotating nonce assertions.

`test_owner_read_runtime.py` now treats only the twelve unrelated/approval read ports
as unavailable and asserts the composed detail/list methods share one reader holding
the exact original factory, clock, session authority, query service, and action
proposal service.

## Fresh final verification

Required Task 5 composition/runtime/writer covering suite after the final production
change:

```text
.venv/bin/pytest tests/unit/api/test_owner_read_composition.py \
  tests/integration/storage/test_owner_read_runtime.py \
  tests/integration/storage/test_owner_memory_read_runtime.py \
  tests/integration/storage/test_owner_memory_mutations.py -q
75 passed, 1 warning in 249.06s
```

Full owner application composition/route suite after the missing-handle repair:

```text
.venv/bin/pytest tests/integration/api/test_owner_app_composition.py -q
110 passed, 1 warning in 7.57s
```

Final owned-file statics:

```text
.venv/bin/ruff check <all seven owned source/test files>
All checks passed!

.venv/bin/ruff format --check <all seven owned source/test files>
7 files already formatted

.venv/bin/mypy --follow-imports=silent \
  apps/core/src/tuntun_core/bootstrap/owner_read_views.py \
  apps/core/src/tuntun_core/bootstrap/owner_mutations.py \
  apps/core/src/tuntun_core/api/owner_reads.py
Success: no issues found in 3 source files
```

The only recurring pytest warning is the preserved third-party
`LangChainPendingDeprecationWarning` from `langgraph/checkpoint/base/__init__.py:17`.
Mypy also reports the preserved informational note that the existing
`LocalAuthentication` pyproject section is unused. Neither warning originates in
Task 5 files.

Per root coordination, the final combined 21-suite owner-memory plan gate is reserved
for root after Tasks 4 and 5 freeze; it was not redundantly run here after freeze.

## Self-review and freeze hashes

Manual source review found no canonical-reader private-field acquisition, owner-side
consent lookup, commit/write path, raw/hidden wire ID conversion, body-to-metadata
fallback, duplicate auth service construction, fixed scan cap/count saturation, or
new request sort/schema field in Task 5 production source. Constructor spies are
limited to wiring tests; actual acceptance uses the real reader and authority.

```text
dc9c4c49933d41c4a3ac342f428f06fed2548bdb980e2ba7e8af091bd887452c  apps/core/src/tuntun_core/bootstrap/owner_read_views.py
c2c0ba66b70a5f8124f057150fb7cac8ee3d02074260bceca6caf08bb285b5b1  apps/core/src/tuntun_core/bootstrap/owner_mutations.py
73f977ba9c013589ba9997ec3497e5a76560f8d82868def091df2e07400d2dd9  apps/core/src/tuntun_core/api/owner_reads.py
14983ca622cb265c4e8fd2a3ef75f6d4ef172c84ad018b63fe80e0620abbe6c8  tests/unit/api/test_owner_read_composition.py
c70cf096f0d1c9a7e1d221c33743ceb6a30e20bd7183d4065afe076b9a0addc7  tests/integration/storage/test_owner_read_runtime.py
eda0e07738ab0350b282f635154ea2beeaabc363acc03f87e427d4084c6829ad  tests/integration/storage/test_owner_memory_read_runtime.py
15a793c886b76d852806634891d43cfc1f7ad7a652ce2cf7e00c81d0aa5a1f79  tests/integration/api/test_owner_app_composition.py
```

This freeze establishes only current-owner in-process memory list/detail production
composition and route acceptance. It does not claim approval-list discovery,
historical inactive/revoked administration, installed/home/UI acceptance, public
listener delivery, mutation ceremony expansion, or full Phase 1 completion.

## V1 review correction — exact-result equality boundary

The v1 review found one verified ordinary-result escape in the memory-only strict
reconstruction helper. `MemoryListView.model_dump(mode="python", warnings="error")`
and strict rebuild can both succeed for an exact instance whose
`__pydantic_extra__` slot has been removed, after which real Pydantic equality
raises `AttributeError`. Equality had been evaluated after the helper's ordinary
exception boundary, so the route escaped instead of returning the existing uniform
503 response.

The correction is deliberately narrow:

- the helper now evaluates both exact class and real exact equality inside its
  existing ordinary-exception boundary;
- an unequal rebuilt result is still rejected rather than normalized, field-compared,
  or repaired;
- the fresh final owner-context revalidation remains after reconstruction and outside
  the conversion catch, preserving existing 401/422 behavior;
- the focused route regression uses an actual exact `MemoryListView`, actual Pydantic
  dump/rebuild/equality, a removed `__pydantic_extra__` slot, and an unexposed private
  sentinel; no equality/serializer/validator monkeypatch is used;
- the real P-256/writer runtime malformed-result matrix now includes the same
  representation failure after the fixture first completes a successful real list
  and detail.

Only `apps/core/src/tuntun_core/api/owner_reads.py`, the two existing covering test
files, and this appended report were changed for the correction. All other dirty
work, including Task 4 source/tests and its covering run, remained untouched.

### Root-cause evidence and focused RED → GREEN

Direct actual-Pydantic reproduction before the source correction:

```text
.venv/bin/python - <<'PY'
from tuntun_core.api.identity_memory_dtos import MemoryListView
m = MemoryListView(items=(), next_cursor=None)
object.__delattr__(m, '__pydantic_extra__')
values = m.model_dump(mode='python', warnings='error')
print(values)
rebuilt = MemoryListView.model_validate(values, strict=True)
print(type(rebuilt) is MemoryListView)
try:
    print(rebuilt == m)
except Exception as error:
    print(type(error).__name__, str(error))
PY
{'items': (), 'next_cursor': None}
True
AttributeError 'MemoryListView' object has no attribute '__pydantic_extra__'
```

Focused route RED, before moving the comparison into the catch:

```text
.venv/bin/pytest \
  tests/integration/api/test_owner_app_composition.py::test_owner_memory_list_rejects_exact_result_when_real_equality_raises -q
FAILED tests/integration/api/test_owner_app_composition.py::test_owner_memory_list_rejects_exact_result_when_real_equality_raises
1 failed, 1 warning in 1.05s
```

The endpoint escaped as `_PublishedOwnerApiResponseProtocolError`; the direct
reproduction above isolates its cause to the real Pydantic equality `AttributeError`
after successful strict dump/rebuild.

Focused route GREEN with the valid non-empty list and authorized BODY controls:

```text
.venv/bin/pytest \
  tests/integration/api/test_owner_app_composition.py::test_owner_memory_list_rejects_exact_result_when_real_equality_raises \
  tests/integration/api/test_owner_app_composition.py::test_owner_filtered_reads_accept_exact_nonempty_item_models \
  tests/integration/api/test_owner_app_composition.py::test_owner_memory_detail_still_returns_an_authorized_body_projection -q
3 passed, 1 warning in 1.65s
```

Positive-first real runtime representation variant:

```text
.venv/bin/pytest \
  tests/integration/storage/test_owner_memory_read_runtime.py::test_malformed_successful_memory_dto_is_uniformly_unavailable\[list_equality\] -q
1 passed, 1 warning in 15.16s
```

Root also independently reran the original exact-`MemoryListView` helper diagnostic
against the corrected source. Strict dump/rebuild succeeded and the helper returned
the exact `503 owner_read_unavailable` contract (`session40503`, terminal exit 0).

### Corrective covering and static gates

The complete two-file covering run was owned as exec session `51618` and completed:

```text
.venv/bin/pytest tests/integration/api/test_owner_app_composition.py \
  tests/integration/storage/test_owner_memory_read_runtime.py -q
135 passed, 1 warning in 244.10s (0:04:04)
```

Final three-owned-file Ruff/format and source mypy gates:

```text
.venv/bin/ruff check apps/core/src/tuntun_core/api/owner_reads.py \
  tests/integration/api/test_owner_app_composition.py \
  tests/integration/storage/test_owner_memory_read_runtime.py
All checks passed!

.venv/bin/ruff format --check apps/core/src/tuntun_core/api/owner_reads.py \
  tests/integration/api/test_owner_app_composition.py \
  tests/integration/storage/test_owner_memory_read_runtime.py
3 files already formatted

.venv/bin/mypy --follow-imports=silent \
  apps/core/src/tuntun_core/api/owner_reads.py
pyproject.toml: note: unused section(s): module = ['LocalAuthentication', 'Quartz', 'Security']
Success: no issues found in 1 source file
```

The first mypy pass after moving the comparison correctly identified that the helper's
generic return needed an explicit post-check `cast` (`1 error in 1 file`); that
type-only correction was applied before the final clean gate above. All pytest runs
retain the same single pre-existing third-party `LangChainPendingDeprecationWarning`
from `langgraph/checkpoint/base/__init__.py:17`. No warning filter or unrelated
dependency/config change was made.

The obsolete original root combined session `89779` is terminal exit 1. Root
deliberately cancelled it only after reproducing this actual defect; its interrupt
teardown noise is not a complete-suite pass claim. No unrelated suite or full plan
gate was rerun for this correction; root retains ownership of the final complete gate.

### Corrective self-review and fresh freeze hashes

Self-review confirmed the exact comparison remains strict, no field-only substitute
or silent repair was introduced, final owner revalidation ordering is unchanged, the
route regression asserts exact 503/no-store/verified nonce/no sentinel, and the
runtime variant remains positive-first with the real writer/P-256/session fixture.

```text
c5423ed08927084d5bb60ece5f5a475b1f2b91ad174fe75c05e00da7b716a530  apps/core/src/tuntun_core/api/owner_reads.py
d99e928a24bcd78996c386aa92ae228627d75ebe6fc940808dfd661c276b8373  tests/integration/api/test_owner_app_composition.py
e51b34d148e490e36e5eb15bc9fa6ac411cab2a73c72d4c44bc9aec49992ffbe  tests/integration/storage/test_owner_memory_read_runtime.py
```

Task 5 is frozen on this corrected snapshot for v2 independent review. Source/task
acceptance remains open until that review and root's final gate.
