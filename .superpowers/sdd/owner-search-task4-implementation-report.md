# Owner Search Task4 implementation report

Status: DONE — Task4 implementation and all required offline gates are complete.
Every owned runtime handle is terminal. Sole Python/SQL runtime is released to root.

Checkout: /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition

## Scope and self-review

Only the seven released Task4 source/test paths were edited, using apply_patch.
The reviewed staged patch 082accdb681d45bc33b7db5dfda14a3475087955ddc5e40107cc35a7401d7838
was applied after all five exact baseline hashes were rechecked (ee86e1).
The staged report remained cdaecf33d7e8ed0b825dd0f6d6e805ab2f59d344578dbaa44d3423108bc32563.
The original HTTP before-copy remains
7d49b84ba6d3cf3cf29f65f6a856ce5c4c1d3689722b1bd431518e604d3e8cfa
(cd3b21), and its original connected node is preserved.

Production now constructs one validated catalog after existing composition checks,
passes the identical provider defaults to its builder, and constructs the real
SqlOwnerSearchReader with the same household/factory/clock/keys/authority dependencies.
Only owner_search_reader changes its unavailable binding. Search status and audit
remain unavailable. There is no public provider reader call, new container input,
capability-path change, DTO/OpenAPI change, or Task2/Task3 edit.

The exact five fieldless fixtures migrated to the specified local strict payload.
The intentional malformed provider-default negative oracle remains fieldless.
Per-file before-copy diffs were reviewed (6a8e03,128abf); runtime FACE-consent and
Overview unavailable witnesses remain unchanged. Existing backup creating/failed
null-label rows remain checked and absent from candidates.

The HTTP module contains the unchanged original test plus all eight required named
nodes (20 parameterized cases in total). It uses real passkey login and signed
loopback DPoP including actual request-body hashes and rotating nonces, entirely via
in-process httpx.ASGITransport/private synthetic SQL fixtures. It verifies:

- Exact four-class response, null descriptions/no device, real current-context
  backup-handle decode and no raw backup UUID.
- Decomposed profile label codepoints, UTF-8 bytes, and actual response.content
  against the original plaintext string, without a normalizing expected DTO helper.
- Exact decoded whitespace query, empty results, and truncated=False.
- Capability registration true before and after source failure, with search 503.
- Nine separate invalid query/body cases cannot invoke OwnerReadPorts.search.
- Persisted malformed profile and backup data yield generic no-store 503, no partial JSON.
- Revoked, generation-rotated, or expired persisted owner cannot reach the reader.
- Final route revalidation invokes real auth after both same-UoW reader authorizations
  and actual reader UoW exit; persisted session revocation produces 401/no results.
- Successful owner search does not enable the separate search-status port.

No cross-task defect was exposed. Root separately source-prechecked the HTTP
helper/oracles/fences and reported no issue (e25f1c/8d2947), not a substitute for the
remaining independent final review.

## Literal runtime commands and results

All commands used installed .venv tools. No install/sync, Git, network/listener,
browser, live/provider/device/VPN/credential or real database action occurred.
The formatter mechanically reformatted only the new HTTP test, before final gates.

### Composition RED (before production binding)

```bash
.venv/bin/python -m pytest tests/unit/api/test_owner_read_composition.py tests/integration/storage/test_owner_read_runtime.py -q --tb=short
```

Start ddee06, handle 47977, terminal c83d25, exit 1:
3 failed, 15 passed, 1 warning in 5.01s. Failures were catalog calls 0 vs 1,
malformed defaults DID NOT RAISE ValidationError, and bound reader NoneType vs
SqlOwnerSearchReader. No missing-import/helper/fixture failure. Root was notified
immediately after this RED.

### Original connected RED and GREEN

```bash
.venv/bin/python -m pytest tests/integration/test_owner_search_http.py::test_authenticated_production_owner_search_is_available -q --tb=short
```

Before binding: start28977f, handle50676, terminal2f392d, exit1, 1 failed,
1 warning in1.37s. Real authenticated response was
{"detail":{"code":"owner_read_unavailable"}} with status503 vs required200.
After binding on final bytes: startfe9d04, handle1510, terminal40bdb5, exit0,
1 passed, 1 warning in1.34s.

### Complete connected HTTP/composition/runtime/app GREEN

```bash
.venv/bin/python -m pytest tests/integration/test_owner_search_http.py tests/unit/api/test_owner_read_composition.py tests/integration/storage/test_owner_read_runtime.py tests/integration/api/test_owner_app_composition.py -q --tb=short
```

Initial run start35494e, handle18871, terminalc73bea, exit0:
181 passed, 1 warning in24.92s. Formatter ran while that initial run existed,
so it was repeated after formatting for unambiguous final-byte evidence.
Final run start03b2ad, handle7723, terminalbe135e, exit0:
181 passed, 1 warning in23.90s.

### Required final focused aggregate

```bash
.venv/bin/python -m pytest tests/unit/api/test_owner_search_projection.py tests/contract/test_owner_search_catalog.py tests/integration/storage/test_owner_search_views.py tests/integration/test_owner_search_http.py tests/unit/api/test_owner_read_composition.py tests/unit/api/test_owner_profile_composition.py tests/integration/storage/test_owner_read_runtime.py tests/integration/storage/test_owner_profile_results.py tests/integration/storage/test_owner_profile_mutations.py tests/integration/storage/test_owner_memory_mutations.py tests/integration/test_owner_approval_http.py tests/integration/test_owner_overview_http.py tests/integration/test_owner_offline_http.py tests/integration/test_owner_privacy_http.py tests/integration/test_owner_reachy_access_http.py tests/integration/test_owner_provider_budget_http.py tests/integration/api/test_owner_app_composition.py tests/contract/test_owner_admin_dtos.py -q --tb=short
```

Startf70db8, exact handle13386, terminal4aca2c, exit0:
416 passed, 1 warning in197.91s (0:03:17). Only that exact handle was polled;
there was no timeout restart.

### Required final statics

```bash
.venv/bin/ruff format --check apps/core/src/tuntun_core/services/owner_search.py apps/core/src/tuntun_core/bootstrap/owner_search_catalog.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_search_views.py apps/core/src/tuntun_core/bootstrap/owner_read_views.py tests/unit/api/test_owner_search_projection.py tests/contract/test_owner_search_catalog.py tests/integration/storage/test_owner_search_views.py tests/integration/test_owner_search_http.py tests/unit/api/test_owner_read_composition.py tests/integration/storage/test_owner_read_runtime.py tests/integration/storage/test_owner_profile_results.py tests/integration/storage/test_owner_profile_mutations.py tests/integration/storage/test_owner_memory_mutations.py
.venv/bin/ruff check apps/core/src/tuntun_core/services/owner_search.py apps/core/src/tuntun_core/bootstrap/owner_search_catalog.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_search_views.py apps/core/src/tuntun_core/bootstrap/owner_read_views.py tests/unit/api/test_owner_search_projection.py tests/contract/test_owner_search_catalog.py tests/integration/storage/test_owner_search_views.py tests/integration/test_owner_search_http.py tests/unit/api/test_owner_read_composition.py tests/integration/storage/test_owner_read_runtime.py tests/integration/storage/test_owner_profile_results.py tests/integration/storage/test_owner_profile_mutations.py tests/integration/storage/test_owner_memory_mutations.py
mktemp -d /private/tmp/owner-search-task4-mypy.XXXXXX
MYPY_CACHE_DIR=/private/tmp/owner-search-task4-mypy.VHkRnK .venv/bin/mypy --strict apps/core/src/tuntun_core/services/owner_search.py apps/core/src/tuntun_core/bootstrap/owner_search_catalog.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_search_views.py apps/core/src/tuntun_core/bootstrap/owner_read_views.py
```

Format terminalfbb76d exit0: 15 files already formatted.
Lint terminalf49d9f exit0: All checks passed.
Fresh private cache creation c7f10a exit0.
Mypy start2e5b89, handle1612, terminald31129 exit0:
Success: no issues found in 6 source files.
Preserved note: pyproject.toml: note: unused section(s): module = ['LocalAuthentication'].

All pytest runs preserve LangChainPendingDeprecationWarning from
langgraph/checkpoint/base/__init__.py:17: default allowed_objects value will change
in a future version. No warning was suppressed.

## Final source manifest

```text
21513bc8d32101dea094a71c3ef56d9742b4339c6f3874d4ea7a986509f40cc9  apps/core/src/tuntun_core/bootstrap/owner_read_views.py
db5d9f7d472dcbbc05d507a3b4a16d3d792bd0a5b2c31e4eabc935b2e26186d7  tests/unit/api/test_owner_read_composition.py
d497614ddb7cd292c56bd1345e7a1d5df0d17afc957a24cbfc490b497aba34cd  tests/integration/storage/test_owner_read_runtime.py
ee55ecebabbed3b3782bbbf9e0df6e75a58e5bea027415b76d6a6f5ee1b4c385  tests/integration/storage/test_owner_profile_results.py
717f2e4e0c1ec548c2842c39181aad1cfede087fa0045861f1956e4f10b82cc5  tests/integration/storage/test_owner_profile_mutations.py
69623d13378f306be4eeb139d930e8802c42b43dc5803bc9ee3613db78cd8bb5  tests/integration/storage/test_owner_memory_mutations.py
5971e99e2d34e324d9a7b7eb6284be6771b4b7e1da833338d600a181842cd0ca  tests/integration/test_owner_search_http.py
```

Frozen Task3 manifest checked with shasum -a256 -c: all four paths OK (036825).
Frozen Task2 production/catalog/contract hashes match its accepted manifest (cd3b21).
The accepted four-overflow-case pure test is preserved at
84c091e811283b9fa916c34a72b354fef60fb01e491dbdff71a8451b10194e78 (036825).

## Acceptance limits and runtime handoff

Task4 implementation evidence only. Independent final review remains for root.
Browser/listener E2E is still held; no full Search, installed readiness, home,
Phase1, release, or Git checkpoint claim is made.
Runtime ownership is RELEASED to root: handles47977,50676,18871,1510,7723,1612,
and13386 are all terminal. No owned test, SQL, typing, or detached process remains.
