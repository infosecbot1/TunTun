### Task 1: GET contracts, app-boundary metadata and strict client

**Files:**
- Create `apps/core/src/tuntun_core/api/operational_read_dtos.py`.
- Modify `apps/core/src/tuntun_core/api/owner_dto_registry.py`, `api/route_contract.py`, `api/owner_reads.py`, `api/routes/owner_reads.py`, `api/owner_app.py`.
- Generate `packages/contracts/openapi/admin-v1.yaml`, `apps/admin/src/api/generated/admin-v1.ts`.
- Modify `apps/admin/src/api/owner-console-client.ts` and its `.test.ts`.
- Create `tests/contract/test_owner_operational_read_dtos.py`.
- Modify affected GET expectations in `tests/contract/test_owner_api_contract.py`, `tests/contract/test_owner_admin_dtos.py`, and `tests/integration/api/test_owner_app_composition.py`.
- Modify `tests/unit/admin/client-types.ts` and `owner-console-client-types.ts` only if generated types require GET fixture migration.

**Interfaces:**
```python
class OwnerReachyStatusView(OwnerApiModel):
    state: ReachyState
    transport_configured: bool
    transport_ready: bool | None
    authenticated_session_available: bool | None
    privacy_closed: bool | None
    gesture_tests: tuple[ReachyGestureOptionView, ...]
    observed_at: UtcDatetime

class OwnerAccessStatusView(OwnerApiModel):
    access_mode: Literal["loopback"]
    lan_https: None
    observed_at: UtcDatetime

# Optional provenance metadata on the closed callable bundle:
bound_boundary: OwnerApiBoundaryConfig | None = None
```
DTO field bounds/registry equality/state derivation are those in the spec.
Use `OWNER_OPERATIONAL_READ_DTO_MODELS` to register only the two new models.
GET uses these exact types; legacy mutation models remain separately registered.
`OwnerAppDependencies` compares nonnull `reads.bound_boundary is boundary`.
No source reads occur from DTO validation or app dependency construction.

- [ ] Write Python and client RED tests. Enumerate every meaningful state row
  and illegal state/fact pairing, null-versus-omitted, strict bool, UTC timezone,
  forbidden old fields, wrong gesture registry and malformed datetime cases.
  Capture legacy schemas before editing and assert unchanged afterward.
  ```python
  def test_reachy_get_does_not_reuse_mutation_era_state():
      from tuntun_core.api.route_contract import OWNER_API_V1_ROUTES
      rows = {(r.method, r.path): r.response for r in OWNER_API_V1_ROUTES}
      assert rows["GET", "/api/v1/reachy"] == "OwnerReachyStatusView"
      assert rows["GET", "/api/v1/access"] == "OwnerAccessStatusView"
      assert rows["PATCH", "/api/v1/access"] == "AccessConfigView"
  ```
  Add actual owner-app tests for matching identity, equal-but-distinct boundary
  rejection, wrong-type provenance, ordinary null metadata and no auth bypass.
- [ ] Run intended RED via `.venv/bin/pytest tests/contract/test_owner_operational_read_dtos.py -q --tb=short` and focused Vitest client tests.
- [ ] Implement model state validator with this decision chain:
  ```python
  if not self.transport_configured:
      expected = "not_configured"
      if self.transport_ready is not None or self.authenticated_session_available is not None:
          raise ValueError("unconfigured transport facts must be absent")
  elif self.transport_ready is False:
      expected = "degraded"
  elif self.transport_ready is not True or self.authenticated_session_available is not True or self.privacy_closed is None:
      expected = "unavailable"
  else:
      expected = "privacy_blocked" if self.privacy_closed else "ready"
  if self.state != expected:
      raise ValueError("Reachy observed state is inconsistent")
  ```
  Require exact presentation registry and UTC timestamp. Mirror the same closed
  decision chain and key sets in TS; reuse actual existing canonical UTC parser.
  Update route/port type annotations and model registry, not mutation paths.
  Adapt `OwnerReadPorts.__post_init__` to validate metadata separately, retaining
  callable validation for each actual reader. Add exact-boundary app check.
- [ ] Migrate GET-only `_Reads` fixtures in owner-app composition tests and
  explicitly reject legacy results. Generate with
  `.venv/bin/python scripts/generate_openapi.py --write` and
  `node apps/admin/node_modules/openapi-typescript/bin/cli.js packages/contracts/openapi/admin-v1.yaml -o apps/admin/src/api/generated/admin-v1.ts`.
- [ ] GREEN: new/legacy operational DTO, owner API/admin contract suites,
  owner-app composition and full owner-console-client Vitest file. Run scoped
  Ruff/format/mypy, client ESLint and generator drift. UI typing may be pending
  Task 3; name exact consumers instead of weakening new types. Freeze/report
  and obtain independent spec/quality review before Task 2 production wiring.

