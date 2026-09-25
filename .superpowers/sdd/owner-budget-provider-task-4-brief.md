### Task 4: Production-owned source composition and authenticated route proof

**Files:**
- Create: `apps/core/src/tuntun_core/bootstrap/owner_provider_budget_sources.py`.
- Modify: `apps/core/src/tuntun_core/bootstrap/container.py`, `bootstrap/owner_mutations.py`, `bootstrap/owner_read_views.py`.
- Modify: `tests/unit/api/test_owner_read_composition.py`, `tests/unit/api/test_owner_profile_composition.py`, `tests/integration/providers/test_gateway_runtime_wiring.py`.
- Modify fixtures only: `tests/integration/storage/test_owner_profile_results.py`, `test_owner_memory_mutations.py`, `test_owner_profile_mutations.py`, `test_owner_read_runtime.py`.
- Create: `tests/integration/test_owner_provider_budget_http.py`.

**Interfaces:**
```python
@dataclass(frozen=True, repr=False, slots=True)
class OwnerProviderBudgetReadSources:
    provider_defaults: ProviderDefaultsDocumentV1
    price_catalog: PriceCatalog
    runtime_identities: RuntimeProviderIdentityReader
    activation_evidence: SqlCloudActivationEvidenceStore

# Both owner builders require this keyword (no unavailable default):
provider_budget_read_sources: OwnerProviderBudgetReadSources

# ProductionContainer, internally built only; no constructor override:
def require_owner_provider_budget_read_sources(self) -> OwnerProviderBudgetReadSources: ...
```
The source bundle's structural checks permit a synthetic identity reader offline;
the production construction site requires the existing exact fixed-path reader.
No household/auth/RP is part of this bundle. No production listener is introduced.

- [ ] Write source identity/wiring failures first: accessor denies before real
  build, build exposes exact same catalog/defaults/identity and correct receipt
  key verifiers, no constructor injection surface, owner builders require sources
  and replace exactly two unavailable ports. No constructor performs I/O.
- [ ] Add actual P256/WebAuthn session and ASGI GET tests, using current owner HTTP
  test patterns. Expected success contains real seeded data; revocation is denied;
  malformed source is explicit/unavailable; verify mutation schema/results intact.
- [ ] Run RED; implement internal bundle composition and required propagation.
  This may start in parallel for tests/bundle only, but reader wiring waits for
  Task 3. Fixture updates preserve earlier memory/profile/consent assertions.
- [ ] Run route/composition and affected fixture suites, production provider
  identity ownership tests and offline guest PTT; scoped statics. Report/review.

