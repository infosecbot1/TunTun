# Owner Search Task4 staged composition-test report

Status: source-only preparation complete; Task4 remains **NOT RELEASED**. No actual
test or production source was edited. Task3 retains sole runtime ownership.

## Owned artifacts

- `.superpowers/sdd/owner-search-task4-staged-composition-tests.patch`
- `.superpowers/sdd/owner-search-task4-staged-composition-report.md`

Patch SHA-256:
`082accdb681d45bc33b7db5dfda14a3475087955ddc5e40107cc35a7401d7838`.
The report SHA-256 is intentionally recorded at handoff because embedding a file's
own digest would change that digest.

## Exact source baseline

| Read-only source | SHA-256 |
| --- | --- |
| `tests/unit/api/test_owner_read_composition.py` | `1bb8542eab38f1bc4e360845e55e51908dc4389d3be01cd68e1b06e0fbfd49a1` |
| `tests/integration/storage/test_owner_read_runtime.py` | `e444792a20aa3137e4cff46008c51f136057afc597011ae2cf3f261eb5697a04` |
| `tests/integration/storage/test_owner_profile_results.py` | `6fbd2f3173b60909a6646dff13c0404e6c18fda00b655fbd0ba07f5b6fc061a1` |
| `tests/integration/storage/test_owner_profile_mutations.py` | `0afd77ba8e3d15446c859a19be75f64a817ea5d3f25fb4d328507e8ebd7d01c9` |
| `tests/integration/storage/test_owner_memory_mutations.py` | `9cb52aa185fede9f9ea991e70817e0672054df77b07c439fda75e00751b112cb` |

The future implementer must re-hash all five files before applying the payload and
stop on any drift. The payload is repository-relative and contains only these five
`*** Update File` sections.

## Prepared assertions and fixture review

- The composition node injects both future composition symbols with
  `monkeypatch.setattr(..., raising=False)`. The `_Search` spy has a real async
  `.search` method, so the pre-binding RED cannot be a missing import, missing
  module attribute, or missing method failure.
- The catalog spy delegates to the real `build_owner_search_catalog`, records the
  identical `provider_budget_read_sources.provider_defaults` object, and returns
  the exact validated catalog instance supplied to `_Search`.
- `_Search` constructor dependencies are checked by identity for household, UoW
  factory, clock, installed `keys`, the one production authority service, and the
  catalog. Its bound instance must own `reads.owner_search_reader`; the provider
  reader must be a different object.
- Search-status and audit remain exact `owner_read_source_unavailable` slots.
- Split authority is rejected before `_Search` construction. A deliberately
  fieldless provider-default document is retained only in the new malformed-input
  rejection node and must raise Pydantic `ValidationError` before `_Search`.
  There is no invented second-key/copy-mismatch assertion.
- Exactly the five pre-existing helper fixtures named by the brief migrate from
  fieldless construction to the supplied strict OpenAI-required/Qwen-absent
  payload. Their price, runtime-identity, and activation-evidence objects and all
  unrelated assertions remain unchanged.
- Runtime binding uses `getattr(callable, "__self__", None)` before its type
  assertion, preventing an `AttributeError` RED while the current unavailable
  function is installed. The provider and search reader objects must differ.
- Runtime query `QZXVJ9371` is valid and unmatched by the immutable route/provider
  catalog or seeded labels. It runs through the real current owner context after
  the owner/adult labels are resealed and the child helper creates its valid
  envelope. The expected view is exact empty 200-domain data with one rollback.
  Creating/failed backups with valid null labels remain in the enumerated corpus
  but cannot become results.
- The payload has no hunk near the malformed FACE consent or the Overview 503
  assertions, preserving both witnesses byte-for-byte in behavior.

## Source-based RED/GREEN rationale

At the inspected baseline, `build_owner_read_ports` neither builds the catalog nor
constructs `SqlOwnerSearchReader`, and binds `owner_search_reader=unavailable`.
Therefore the new composition dependency/callable assertions and runtime concrete
binding fail behaviorally before production binding. After the specified Task4
imports, one catalog construction, one real reader construction, and only the
`owner_search_reader=search_reader.search` slot replacement, the spy identity
checks and healthy runtime query should pass while search-status/audit stay closed.

## Runtime and static commands — NOT RUN

All commands below are copied from the implementation brief and were **NOT RUN**.
No Python, SQL, pytest/import/collection, Node, statics, browser/listener, network,
installation, Git, live/device, VPN, or credential operation was performed.

```bash
# NOT RUN — Step 2 composition RED
.venv/bin/python -m pytest tests/unit/api/test_owner_read_composition.py tests/integration/storage/test_owner_read_runtime.py -q --tb=short

# NOT RUN — Step 5 connected and full HTTP green
.venv/bin/python -m pytest tests/integration/test_owner_search_http.py::test_authenticated_production_owner_search_is_available -q --tb=short
.venv/bin/python -m pytest tests/integration/test_owner_search_http.py tests/unit/api/test_owner_read_composition.py tests/integration/storage/test_owner_read_runtime.py tests/integration/api/test_owner_app_composition.py -q --tb=short

# NOT RUN — Step 6 focused aggregate
.venv/bin/python -m pytest tests/unit/api/test_owner_search_projection.py tests/contract/test_owner_search_catalog.py tests/integration/storage/test_owner_search_views.py tests/integration/test_owner_search_http.py tests/unit/api/test_owner_read_composition.py tests/unit/api/test_owner_profile_composition.py tests/integration/storage/test_owner_read_runtime.py tests/integration/storage/test_owner_profile_results.py tests/integration/storage/test_owner_profile_mutations.py tests/integration/storage/test_owner_memory_mutations.py tests/integration/test_owner_approval_http.py tests/integration/test_owner_overview_http.py tests/integration/test_owner_offline_http.py tests/integration/test_owner_privacy_http.py tests/integration/test_owner_reachy_access_http.py tests/integration/test_owner_provider_budget_http.py tests/integration/api/test_owner_app_composition.py tests/contract/test_owner_admin_dtos.py -q --tb=short

# NOT RUN — Step 6 statics
.venv/bin/ruff format --check apps/core/src/tuntun_core/services/owner_search.py apps/core/src/tuntun_core/bootstrap/owner_search_catalog.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_search_views.py apps/core/src/tuntun_core/bootstrap/owner_read_views.py tests/unit/api/test_owner_search_projection.py tests/contract/test_owner_search_catalog.py tests/integration/storage/test_owner_search_views.py tests/integration/test_owner_search_http.py tests/unit/api/test_owner_read_composition.py tests/integration/storage/test_owner_read_runtime.py tests/integration/storage/test_owner_profile_results.py tests/integration/storage/test_owner_profile_mutations.py tests/integration/storage/test_owner_memory_mutations.py
.venv/bin/ruff check apps/core/src/tuntun_core/services/owner_search.py apps/core/src/tuntun_core/bootstrap/owner_search_catalog.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_search_views.py apps/core/src/tuntun_core/bootstrap/owner_read_views.py tests/unit/api/test_owner_search_projection.py tests/contract/test_owner_search_catalog.py tests/integration/storage/test_owner_search_views.py tests/integration/test_owner_search_http.py tests/unit/api/test_owner_read_composition.py tests/integration/storage/test_owner_read_runtime.py tests/integration/storage/test_owner_profile_results.py tests/integration/storage/test_owner_profile_mutations.py tests/integration/storage/test_owner_memory_mutations.py
.venv/bin/mypy --strict apps/core/src/tuntun_core/services/owner_search.py apps/core/src/tuntun_core/bootstrap/owner_search_catalog.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_search_views.py apps/core/src/tuntun_core/bootstrap/owner_read_views.py
```

## Concrete concerns for release

1. Task3's accepted snapshot may change `SqlOwnerSearchReader`; re-review its final
   constructor and empty-result rollback behavior before applying this staged patch.
2. Re-hash the five source baselines. Do not force-apply if any test file changed.
3. The intentional malformed `model_construct()` is a rejection oracle, not a
   sixth fixture migration candidate.
4. This payload does not bind production, add HTTP coverage, or authorize runtime.
